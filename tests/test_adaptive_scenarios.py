"""Closed-loop adaptation with model bias, weather, quantization and slow heat."""
from collections import deque
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
import math
import unittest
import test_runtime as boundary


async def simulate(adaptive=True, delay=3900, hours=48, weather=False, source="a", model_bias=.87, kp_factor=1, ki_factor=1):
    now = datetime(2026, 12, 1, tzinfo=timezone.utc)
    hass = boundary.Hass()
    entry = SimpleNamespace(entry_id="adaptive", options={}, data={"heater": "switch.heat", "shadow": False,
        "outdoor_sensor": "sensor.outdoor", "room_buffer": 0, "comfort_temperature": 20,
        "rooms": [boundary.room(), boundary.room("b")] if source == "Group" else [boundary.room()]})
    r = boundary.runtime.Runtime(hass, entry)
    r.mode = "heat"
    r.source = "Auto" if source == "Group" else source
    r.store.async_delay_save = lambda *args: None
    for rid in r.pids:
        model = boundary.runtime.ThermalModel(.83, .095, model_bias, delay, .1, .8, now.timestamp(), 1000)
        r.models[rid] = model
        r.pids[rid].tune(*model.gains())
        r.pids[rid].tune(r.pids[rid].kp*kp_factor, r.pids[rid].ki*ki_factor, 0)
        r.applied[rid] = model.fitted_at
    if not adaptive:
        r.observe_adaptation = lambda *args: None
    temperature = 19.75
    on = False
    lag = deque([0.0]*int(delay/30))
    errors, demands, runs, checkpoints = [], [], [], []
    last_switch = now.timestamp()
    first_change = None
    for step in range(hours*120):
        boundary.dt.utcnow = lambda: now
        outside = 9 if not weather or step < hours*60 else 4
        for eid, value, unit in (("switch.heat", "on" if on else "off", None),
                                 ("sensor.a", round(temperature/.03)*.03, "°C"), ("sensor.outdoor", outside, "°C")):
            hass.values[eid] = SimpleNamespace(state=str(value), attributes={"unit_of_measurement": unit},
                                               last_reported=now, last_updated=now)
        if source == "Group":
            hass.values["sensor.b"] = hass.values["sensor.a"]
            for rid in ("a", "b"):
                hass.values["binary_sensor."+rid] = SimpleNamespace(state="on", attributes={}, last_reported=now, last_updated=now)
        r.last_fit = r.last_early_fit = now.timestamp()
        await r.tick()
        key = "_average" if source == "Average" else "a"
        state = r.group_adaptation if source == "Group" else r.adaptation[key]
        if first_change is None and state.adjustments:
            first_change = step/120
        if on != r.proposed:
            runs.append(now.timestamp()-last_switch)
            last_switch = now.timestamp()
        on = r.proposed
        delivered = lag.popleft()
        lag.append(float(on))
        equilibrium = outside + (.83*delivered + .70)/.095
        temperature = equilibrium+(temperature-equilibrium)*math.exp(-.095/120)
        errors.append(temperature-20)
        demands.append(r.duty)
        if step and step%(6*120) == 0:
            checkpoints.append({"hour": step/120, **state.summary(), "ki": r.pids[key].ki})
        now += timedelta(seconds=30)
    result = {"first_adjustment_hour": first_change, "final_mae_C": sum(abs(e) for e in errors[-720:])/720,
              "first_day_mae_C": sum(abs(e) for e in errors[:2880])/2880,
              "max_overshoot_C": max(errors), "min_error_C": min(errors),
              "shortest_run": min(runs[1:]), "checkpoints": checkpoints,
              "final": state.summary(), "errors": errors}
    await r.stop()
    await boundary.asyncio.gather(*hass.tasks, return_exceptions=True)
    return result


class AdaptiveScenarioTests(unittest.IsolatedAsyncioTestCase):
    async def test_persistent_model_bias_is_corrected_without_manual_values(self):
        base = await simulate(adaptive=False)
        learned = await simulate()
        self.assertIsNotNone(learned["first_adjustment_hour"])
        self.assertLess(learned["first_adjustment_hour"], 24)
        self.assertLess(learned["first_day_mae_C"], base["first_day_mae_C"])
        self.assertLess(learned["final_mae_C"], .25)
        self.assertLess(learned["max_overshoot_C"], .6)
        self.assertGreaterEqual(learned["shortest_run"], 300)

    async def test_average_and_long_delay_weather_changes_remain_bounded(self):
        for source, delay in (("Average", 1800), ("a", 5400), ("Group", 3900)):
            with self.subTest(source=source, delay=delay):
                learned = await simulate(source=source, delay=delay, weather=True)
                self.assertLess(learned["max_overshoot_C"], .75)
                self.assertLess(learned["final_mae_C"], .35)
                self.assertGreaterEqual(learned["shortest_run"], 300)
