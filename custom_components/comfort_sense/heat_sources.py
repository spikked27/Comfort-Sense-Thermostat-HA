"""Observe and validate room heat gains from equipment outside the thermostat."""
from dataclasses import asdict, dataclass
import math

from .const import AVERAGE
from .learning import fit_rows, mse

POWER_SCALE = {"W": .001, "kW": 1, "mW": .000001}
HEAT_TAIL_SECONDS = 20 * 60
MODEL_MAX_AGE = 14 * 86400


@dataclass(frozen=True)
class HeatGain:
    rates: tuple
    limits: tuple
    fitted_at: float
    samples: int
    improvement: float

    def predict(self, levels, *, require_reports=False):
        if len(levels) != len(self.rates):
            return None if require_reports else 0.0
        if require_reports and any(level < 0 and rate > 0 for level, rate in zip(levels, self.rates)):
            return None
        return min(5.0, sum(rate * max(0.0, min(level, limit))
                            for rate, limit, level in zip(self.rates, self.limits, levels)))

    @classmethod
    def restore(cls, data, count, now):
        try:
            model = cls(tuple(data["rates"]), tuple(data["limits"]), data["fitted_at"],
                        data["samples"], data["improvement"])
            if (len(model.rates) == len(model.limits) == count and any(model.rates)
                    and all(math.isfinite(v) and 0 <= v <= 1000 for v in (*model.rates, *model.limits))
                    and 0 <= now - model.fitted_at < MODEL_MAX_AGE
                    and model.samples >= 36 and .1 <= model.improvement <= 1):
                return model
        except (KeyError, TypeError, ValueError):
            pass
        return None


def passive_rows(samples, count):
    """Use nonoverlapping slopes well after the thermostat's own heat stopped."""
    rows = []
    quiet_since = None
    previous = start = None
    for sample in samples:
        if (previous is None or sample.segment != previous.segment
                or sample.time - previous.time > 120):
            quiet_since = sample.time
            start = None
        previous = sample
        if sample.heat > 0:
            quiet_since = sample.time
        if (sample.time - quiet_since < 90 * 60 or sample.sunlight > .02
                or len(sample.source_levels) != count):
            start = None
            continue
        if start is None:
            start = sample
            totals = list(sample.source_levels)
            observations = 1
            continue
        totals = [a + b if a >= 0 and b >= 0 else -1 for a, b in zip(totals, sample.source_levels)]
        observations += 1
        duration = sample.time - start.time
        if duration < 900:
            continue
        slope = (sample.temperature - start.temperature) * 3600 / duration
        if duration <= 1020 and abs(slope) <= 6:
            gradient = (sample.outdoor + start.outdoor - sample.temperature - start.temperature) / 2
            rows.append(([1.0, gradient], [v / observations if v >= 0 else -1 for v in totals], slope))
        start = None
    return rows


def learn_heat_gain(samples, count):
    rows = passive_rows(samples, count)
    if len(rows) < 48:
        return None
    split = len(rows) * 3 // 4
    active = []
    for i in range(count):
        if all(sum(levels[i] > .02 for _, levels, _ in part) >= 6
               and sum(0 <= levels[i] <= .02 for _, levels, _ in part) >= 6
               for part in (rows[:split], rows[split:])):
            active.append(i)
    while active:
        train, holdout = [
            [(base + [levels[i] for i in active], slope) for base, levels, slope in part
             if all(levels[i] >= 0 for i in active)]
            for part in (rows[:split], rows[split:])
        ]
        if len(train) < 24 or len(holdout) < 12:
            return None
        try:
            coefficients = fit_rows(train)
            baseline = fit_rows([(x[:2], y) for x, y in train])
        except ValueError:
            return None  # coincident sources cannot be independently credited
        rejected = {i for i, rate in zip(active, coefficients[2:]) if not .01 <= rate <= 1000}
        if rejected:
            active = [i for i in active if i not in rejected]
            continue
        error = mse(holdout, coefficients)
        reference = mse([(x[:2], y) for x, y in holdout], baseline)
        improvement = 1 - error / max(1e-9, reference)
        if improvement < .1 or math.sqrt(error) > .6:
            return None
        rates, limits = [0.0] * count, [0.0] * count
        for column, i in enumerate(active, 2):
            rates[i] = coefficients[column]
            limits[i] = max(x[column] for x, _ in train)
            # Each credited input must improve predictions with the other sources present.
            reduced_train = [(x[:column] + x[column+1:], y) for x, y in train]
            reduced_check = [(x[:column] + x[column+1:], y) for x, y in holdout]
            try:
                if error >= .98 * mse(reduced_check, fit_rows(reduced_train)):
                    rates[i] = limits[i] = 0
            except ValueError:
                rates[i] = limits[i] = 0
        retained = [i for i in active if rates[i]]
        if retained != active:
            active = retained
            continue
        return HeatGain(tuple(rates), tuple(limits), samples[-1].time, len(train) + len(holdout), improvement)
    return None


class HeatInputs:
    def __init__(self, runtime):
        self.runtime = runtime
        self.config = runtime.config["heat_sources"]
        self.entities = [s["entity_id"] for s in self.config]
        self.levels = {}
        self.readings = {}
        self.updated = None
        self.learned = {}
        self.applied = {}
        self.reductions = {}

    def signature(self, room):
        return [entity if room == AVERAGE or not source["rooms"] or room in source["rooms"] else ""
                for entity, source in zip(self.entities, self.config)]

    def get_reading(self, entity, now):
        state = self.runtime.hass.states.get(entity)
        if not state or state.attributes.get("restored"):
            return None
        if not entity.startswith("sensor."):
            return float(state.state == "on") if state.state in ("on", "off") else None
        scale = POWER_SCALE.get(state.attributes.get("unit_of_measurement"))
        stamp = getattr(state, "last_reported", state.last_updated).timestamp()
        if scale is None or now - stamp > self.runtime.config["sensor_timeout_minutes"] * 60:
            return None
        try:
            kilowatts = float(state.state) * scale
        except (TypeError, ValueError):
            return None
        return kilowatts if math.isfinite(kilowatts) and 0 <= kilowatts <= 1000 else None

    def update(self, now):
        if not self.entities:
            return
        elapsed = max(0.0, now - self.updated) if self.updated is not None else 0.0
        blend = 1 - math.exp(-elapsed / HEAT_TAIL_SECONDS)
        for entity in self.entities:
            reading = self.get_reading(entity, now)
            previous = self.readings.get(entity)
            level = self.levels.get(entity, 0)
            self.levels[entity] = 0.0 if reading is None or previous is None else level + blend * (previous - level)
            self.readings[entity] = reading
        self.updated = now
        self.reductions = {}

    def features(self, room):
        return tuple(0.0 if not entity else -1.0 if self.readings.get(entity) is None else self.levels[entity]
                     for entity in self.signature(room))

    def match(self, room, data):
        return isinstance(data, dict) and data.get("signature") == self.signature(room)

    def saved(self):
        return {rid: {"signature": self.signature(rid),
                      "learned": asdict(self.learned[rid]) if rid in self.learned else None,
                      "applied": asdict(self.applied[rid][1]) if rid in self.applied else None,
                      "thermal_fit": self.applied[rid][0] if rid in self.applied else None}
                for rid in set(self.learned) | set(self.applied)}

    def restore(self, room, data, now):
        if not isinstance(data, dict) or not self.match(room, data):
            return
        if learned := HeatGain.restore(data.get("learned"), len(self.entities), now):
            self.learned[room] = learned
        if applied := HeatGain.restore(data.get("applied"), len(self.entities), now):
            self.applied[room] = (data.get("thermal_fit"), applied)

    def feedforward(self, room, model, duty):
        applied = self.applied.get(room)
        if (not model or not applied or applied[0] != model.fitted_at
                or self.updated is None or self.updated - applied[1].fitted_at >= MODEL_MAX_AGE):
            return duty
        gain = applied[1].predict(self.features(room))
        reduction = min(duty, gain / model.heat_rate)
        self.reductions[room] = reduction
        return duty - reduction

    def applied_reduction(self, key, pid, members):
        controllers = members if key == "_group" else [key] if key else []
        return (sum(self.reductions.get(rid, 0.0) for rid in controllers) / max(1, len(controllers))
                if pid and pid.terms.get("active") and not self.runtime.config["shadow"] else 0.0)

    def summary(self):
        runtime = self.runtime
        sources = []
        for i, source in enumerate(self.config):
            entity = source["entity_id"]
            reading = self.readings.get(entity)
            state = runtime.hass.states.get(entity)
            rooms = []
            for plant in runtime.plants:
                rid = plant["id"]
                if not self.signature(rid)[i]:
                    continue
                learned = self.learned.get(rid)
                if learned and runtime.last_tick - learned.fitted_at >= MODEL_MAX_AGE:
                    learned = None
                applied = self.applied.get(rid)
                gain = (learned.rates[i] * min(self.levels.get(entity, 0), learned.limits[i])
                        if learned and reading is not None else 0)
                rooms.append({"id": rid, "name": plant["name"], "gain_c_per_hour": round(gain, 3),
                              "validated": bool(learned and learned.rates[i]),
                              "applied": bool(applied and runtime.applied.get(rid) == applied[0]
                                              and runtime.last_tick - applied[1].fitted_at < MODEL_MAX_AGE
                                              and applied[1].rates[i])})
            sources.append({"entity_id": entity, "name": state.name if state else entity,
                            "status": "Unavailable" if reading is None else "On" if reading > 0 else "Off",
                            "rooms": rooms})
        reduction = self.applied_reduction(*runtime.primary_controller())
        return {"sources": sources, "baseline_reduction_percent": round(100 * reduction, 2)}
