"""HA boundary: reads observations, persists learning and arbitrates one heat relay."""
import asyncio
from collections import deque
from copy import deepcopy
from dataclasses import asdict, replace
from datetime import timedelta
import logging
import math

from homeassistant.core import callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import async_track_state_change_event, async_track_time_interval
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import AVERAGE, DOMAIN, OCCUPANCY_WINDOWS, PRESETS
from .control import Occupancy, PID, Relay, RoomGuard, GroupForecast, celsius, deadline_plan, presence, weights, occupancy_candidates
from .learning import Sample, ThermalModel, EarlyResponse, identify, identify_early
from .settings import validate
from .scheduling import windows, choose
from .scheduler import deadlines as scheduler_deadlines
from .morning import MorningAlarms, ArrivalLearning
from .memory import MAX_BIAS, MAX_AGE, recovered_bias
from .occupancy import restore_windows, save_windows
from .adaptation import AdaptivePID
from .blending import RoomBlend
from .temperature_history import compatible_pairs, rebuild, compare
from .solar_runtime import SolarInputs
from .heat_sources import HeatInputs, MODEL_MAX_AGE, learn_heat_gain

_LOGGER = logging.getLogger(__name__)

# These settings use the existing sensors, relay, and room entities.
LIVE_OPTIONS = frozenset({
    "schedules", "morning_enabled", "morning_duration", "morning_target", "morning_source",
    "alarm_sensors", "alarm_owners", "alarm_window_start", "alarm_window_end",
    "max_preheat_minutes", "fallback_heat_rate", "home_sensor", "away_delay_minutes",
    "comfort_temperature", "away_temperature", "sleep_temperature", "boost_temperature",
    "sleep_room", "guest_room", "guest_mode", "boost_minutes", "manual_hold_minutes", "room_buffer", "max_temperature",
    "sensor_timeout_minutes", "reaction_time", "minimum_occupancy_minutes", "occupancy_margin",
    "average_tuning_mode", "average_kp", "average_ki", "average_kd",
})
SCHEDULE_INPUTS = {"schedules", "alarm_sensors", "alarm_owners", "home_sensor"}


class Runtime:
    def __init__(self, hass, entry):
        self.hass, self.entry = hass, entry
        self.config = validate({**entry.data, **entry.options})
        self.rooms = self.config["rooms"]
        self.blends = {room["id"]: RoomBlend() for room in self.rooms}
        self.replay_pairs = set()
        self.blend_scores = {}
        self.fallback = {}
        average = {"id": AVERAGE, "name": "Average",
                   "tuning_mode": self.config["average_tuning_mode"],
                   **{k:self.config[f"average_{k}"] for k in ("kp", "ki", "kd")}}
        self.plants = self.rooms + [average]
        self.pids = {r["id"]: PID(*(r[k] for k in ("kp", "ki", "kd"))) for r in self.plants}
        self.occupancy = {r["id"]: Occupancy() for r in self.rooms}
        self.occupancy_history = {}
        self.samples = {r["id"]: deque(maxlen=40320) for r in self.plants}  # 14 days @ 30sec
        self.heat_sources = HeatInputs(self)
        self.segments = {r["id"]: 0 for r in self.plants}
        self.training_valid = {r["id"]: False for r in self.plants}
        self.models, self.learning_status, self.targets = {}, {}, {}
        self.early_models, self.early_gains = {}, {}
        self.adaptation = {r["id"]: AdaptivePID() for r in self.plants}
        self.group_adaptation = AdaptivePID()
        self.group_adaptation_members = ()
        self.last_early_fit = 0.0
        self.fitting = False
        self.comfort_temperature = self.config["comfort_temperature"]
        self.active_source = "Average"
        self.auto_room = None
        self.auto_members = ()
        self.group_pid = PID()
        self.group_members = ()
        self.group_data = {}
        self.guest_active = False
        self.guards = {r["id"]:RoomGuard() for r in self.rooms}
        self.cold_pids = {r["id"]:PID(*(r[k] for k in ("kp","ki","kd"))) for r in self.rooms}
        self.guard_data = {}
        self.applied = {}
        self.relay = Relay(self.config["pwm_seconds"], self.config["min_on_seconds"], self.config["min_off_seconds"])
        self.mode, self.preset, self.source = "off", "comfort", "Auto"
        self.boost_until = 0.0
        self.manual_temperature = None
        self.preset_hold = None
        self.manual_until = 0.0
        self.vacation_temperature = None
        self.control_request = False
        self.absent_since = None
        self.last_tick = self.last_sample = self.last_fit = self.last_save = 0.0
        self.force_tick = False
        self.outdoor = None
        self.actual = None
        self.duty = 0.0
        self.proposed = False
        self.reason = "Starting"
        self.current_temperature = self.target_temperature = None
        self.target_origin="Comfort preset"
        self.room_data = {}
        self.schedule_cache, self.schedule_status = {}, {}
        self.schedule_plans = []
        self.morning_plan = None
        self.last_schedule_refresh = 0.0
        self.morning=MorningAlarms()
        self.arrivals=ArrivalLearning()
        self.preheat_latches={}
        # Startup readiness is local to this load. Never persist or restore it.
        self.preheat_ready = set()
        self.listeners, self.unsubs = [], []
        self.unsub_inputs = None
        self.lock = asyncio.Lock()
        self.store = Store(hass, 1, f"{DOMAIN}.{entry.entry_id}")
        self.closed = False
        self.startup_pending=False
        self.pending_pid_memory=None
        self.memory_restore_status="No saved compensation"
        self.solar=SolarInputs(self)

    async def start(self):
        saved = await self.store.async_load() or {}
        self.replay_pairs = compatible_pairs(self, saved)
        # Restore user intent, never an energized pulse. Occupancy uses dated history.
        self.mode=saved.get("mode","off") if saved.get("control_signature")==self.control_signature() else "off"
        if self.mode not in ("off","heat"):
            self.mode="off"
        self.startup_pending=self.mode=="heat"
        self.pending_pid_memory=saved.get("pid_memory") if self.mode=="heat" else None
        if self.pending_pid_memory is not None:
            self.memory_restore_status="Awaiting fresh control context"
        self.preset = saved.get("preset", "comfort")
        if self.preset not in ("comfort", "away", "sleep", "vacation"):
            self.preset = "comfort"
        self.source = saved.get("source", "Auto")
        if self.source not in ["Auto", "Average", *(r["id"] for r in self.rooms)]:
            self.source = "Auto"
        self.targets = {k: float(v) for k, v in saved.get("targets", {}).items()
                        if k in self.pids and math.isfinite(float(v)) and 5 <= float(v) < self.config["max_temperature"]}
        now = dt_util.utcnow().timestamp()
        boost_until = saved.get("boost_until")
        if (self.mode == "heat" and saved.get("preset") == "boost"
                and isinstance(boost_until, (int, float)) and now < boost_until <= now + 86400):
            self.preset, self.boost_until = "boost", boost_until
        previous = saved.get("comfort_temperature")
        if previous is None:
            previous = next((self.targets[r["id"]] for r in self.rooms if r["id"] in self.targets), self.comfort_temperature)
        valid_previous = isinstance(previous,(int,float)) and math.isfinite(previous) and 5 <= previous < self.config["max_temperature"]
        if valid_previous and (("comfort_temperature" not in saved and self.targets) or
            saved.get("preset_storage_version") == 1 and saved.get("configured_comfort_temperature") == self.config["comfort_temperature"]):
            self.comfort_temperature = previous
        if self.preset == "vacation":
            target = saved.get("vacation_temperature")
            self.vacation_temperature = self.bounded_target(target)
        if saved.get("control_signature") == self.control_signature():
            if saved.get("preset_storage_version") == 1:
                hold = saved.get("manual_hold")
                if not isinstance(hold,dict): hold = {}
                target, held_preset, until = hold.get("temperature"), hold.get("preset"), hold.get("until")
                valid_until = isinstance(until, (int, float)) and math.isfinite(until) and now < until <= now + 86400
                if self.preset != "vacation" and valid_until:
                    if isinstance(target, (int, float)) and math.isfinite(target) and target == self.bounded_target(target):
                        self.manual_temperature, self.manual_until = target, until
                    elif held_preset in PRESETS:
                        self.preset_hold, self.manual_until = held_preset, until
            elif (self.mode == "heat" and self.preset == "comfort"
                  and isinstance(previous,(int,float)) and math.isfinite(previous)
                  and 5 <= previous < self.config["max_temperature"]
                  and abs(previous-self.comfort_temperature) > .001):
                # Old dial edits changed the runtime-only Comfort value. Keep
                # the requested temperature temporarily, not as a preset edit.
                self.manual_temperature = previous
                self.manual_until = now + self.config["manual_hold_minutes"] * 60
        self.morning.restore(saved.get("morning",{}),now)
        if saved.get("signatures",{})=={r["id"]:self.signature(r) for r in self.plants}:
            self.arrivals.restore(saved.get("arrival_corrections",{}))
        for r in self.plants:
            rid = r["id"]
            if saved.get("signatures", {}).get(rid) != self.signature(r):
                continue  # sensor/actuator changes invalidate plant history and learned gains
            if rid in self.blends:
                self.blends[rid].restore(saved.get("blends", {}).get(rid), now, r["temperature_sensors"])
            heat_settings = saved.get("heat_inputs", {}).get(rid, {})
            self.heat_sources.restore(rid, heat_settings, now)
            observations = saved.get("heat_input_samples", {}).get(rid, {})
            levels_by_sample = observations.get("levels", []) if self.heat_sources.match(rid, observations) else []
            try:
                model_data = saved.get("models",{}).get(rid)
                if model_data:
                    model = ThermalModel(**model_data)
                    if all(math.isfinite(v) for v in asdict(model).values()) and 0.05 <= model.heat_rate <= 10 and 0.002 <= model.loss_rate <= 0.5 and 0 <= model.delay <= 10800 and now-model.fitted_at < 14*86400:
                        self.models[rid] = model
                for index, row in enumerate(saved.get("samples", {}).get(rid, [])):
                    # Previous releases also sampled uncontrolled Shadow/Off
                    # periods. Retain them for diagnostics, not identification.
                    levels = levels_by_sample[index] if index < len(levels_by_sample) else ()
                    if (not isinstance(levels, (list, tuple)) or len(levels) != len(self.heat_sources.entities)
                            or any(not isinstance(v, (int, float)) or not -1 <= v <= 1000 for v in levels)):
                        levels = ()
                    sample = Sample(**{**row, "controlled": row.get("controlled", False), "source_levels": tuple(levels)})
                    measurements = (sample.time, sample.temperature, sample.outdoor, sample.heat, sample.segment, sample.sunlight)
                    if sample.reference is not None and not math.isfinite(sample.reference):
                        continue
                    if all(math.isfinite(v) for v in measurements) and now-14*86400 <= sample.time <= now:
                        self.samples[rid].append(sample)
            except (KeyError, TypeError, ValueError):
                self.models.pop(rid, None)
            self.segments[rid] = max((s.segment for s in self.samples[rid]), default=0) + 1
            if rid in self.models and r["tuning_mode"] == "auto":
                self.pids[rid].tune(*self.models[rid].gains(self.config["pwm_seconds"]))
                self.applied[rid] = self.models[rid].fitted_at
            try:
                early = EarlyResponse(**saved.get("early_models", {}).get(rid, {}))
                gains = tuple(saved.get("early_gains", {}).get(rid, ()))
                if (all(math.isfinite(v) for v in asdict(early).values())
                    and .05 <= early.heat_rate <= 10 and -6 <= early.baseline_rate <= .3
                    and 0 <= early.delay <= 10800 and 0 <= now-early.fitted_at < 86400
                    and 0 <= early.validation_rmse <= .35 and .35 <= early.improvement <= 1 and early.samples >= 24
                    and len(gains)==3 and 0 < gains[0] <= 2 and 0 < gains[1] <= .001 and gains[2]==0):
                    self.early_models[rid], self.early_gains[rid] = early, gains
                    if rid not in self.models and r["tuning_mode"]=="auto":
                        self.pids[rid].tune(*gains)
                        self.learning_status[rid]="Early tuning applied · collecting full heat-loss model"
            except (TypeError, ValueError):
                pass
            if r["tuning_mode"] == "auto" and (self.model(rid, now) or self.early_response(rid, now)):
                adaptive = AdaptivePID.restore(saved.get("adaptation", {}).get(rid, {}), now)
                if adaptive.gains:
                    self.adaptation[rid] = adaptive
                    self.pids[rid].tune(*adaptive.gains)
                    if rid not in self.models:
                        self.early_gains[rid] = adaptive.gains
        group = saved.get("group_adaptation", {})
        if saved.get("signatures", {}) == {r["id"]: self.signature(r) for r in self.plants} and isinstance(group, dict):
            members = group.get("members", [])
            if isinstance(members, list) and len(members) > 1 and set(members) <= {r["id"] for r in self.rooms}:
                self.group_adaptation = AdaptivePID.restore(group.get("state", {}), now)
                self.group_adaptation_members = tuple(sorted(members))
        self.solar.restore(saved.get("solar",{}),now)
        intervals,self.occupancy_history,observed_at = await restore_windows(self.hass,self.rooms,saved.get("occupancy"))
        window = OCCUPANCY_WINDOWS[self.config["reaction_time"]]
        for room in self.rooms:
            self.occupancy[room["id"]].restore(intervals[room["id"]],observed_at,window)
        self.last_tick = observed_at
        self.force_tick = True
        self.watch_inputs()
        self.unsubs.append(async_track_time_interval(self.hass, self.tick, timedelta(seconds=30)))
        await self.tick()

    @callback
    def watch_inputs(self):
        if self.unsub_inputs:
            self.unsub_inputs()
        entities = {self.config["heater"], self.config["outdoor_sensor"], self.config["home_sensor"]}
        entities.update(self.heat_sources.entities)
        entities.update(s["entity_id"] for s in self.config["schedules"])
        entities.update(self.config["alarm_sensors"])
        entities.update(self.config["alarm_owners"].values())
        if self.config['solar_enabled']:
            self.solar.discover_lights()
            entities.add(self.config['solar_weather_entity'])
            for values in self.solar.lights.values():entities.update(values)
        for r in self.rooms:
            entities.update(r["temperature_sensors"] + r["occupancy_sensors"])
            if self.config['solar_enabled'] and r.get('solar_sensor'):entities.add(r['solar_sensor'])
        self.unsub_inputs = async_track_state_change_event(
            self.hass, list(entities - {""}), self.changed)

    def signature(self, room):
        def sources(r):
            sensors = sorted(r["temperature_sensors"])
            # A mean of three or more is a different physical measurement.
            if len(sensors) > 2 and r["temperature_calculation"] == "average":
                sensors.append("@mean")
            return sensors
        sensors = sources(room) if room["id"] != AVERAGE else sorted([r["id"],sources(r)] for r in self.rooms)
        return [self.config["heater"], self.config["outdoor_sensor"], sensors]

    def control_signature(self):
        return [self.config["heater"],self.config["shadow"]]

    def early_response(self, rid, now):
        model = self.early_models.get(rid)
        return model if model and 0 <= now-model.fitted_at < 86400 else None

    def fallback_gains(self, plant, now):
        rid = plant["id"]
        if plant["tuning_mode"]=="auto" and self.early_response(rid, now) and rid in self.early_gains:
            return self.early_gains[rid]
        return tuple(plant[k] for k in ("kp", "ki", "kd"))

    def automatic_gains(self, plant, now):
        rid = plant["id"]
        if plant["tuning_mode"] == "auto" and self.model(rid, now):
            return self.adaptation[rid].gains or self.model(rid, now).gains(self.config["pwm_seconds"])
        return self.fallback_gains(plant, now)

    def transfer_delay(self, delay):
        """Use the effective delay of the automatic PI recommendation."""
        return max(300, delay, self.config["pwm_seconds"]/2)

    def trial_in_progress(self, rid):
        """Freeze only the model(s) supporting a live feedback comparison."""
        return self.model(rid, self.last_tick) is not None and (
            self.adaptation[rid].evaluating or
            (self.group_adaptation.evaluating and rid in self.group_adaptation_members))

    def observe_adaptation(self, now, forced):
        """Only the controller actually driving this relay earns tracking evidence."""
        key, pid, members = self.primary_controller()
        for rid, adaptive in self.adaptation.items():
            if rid != key:
                rollback = adaptive.pause()
                if rollback and next(p for p in self.plants if p["id"] == rid)["tuning_mode"] == "auto" and (
                    self.model(rid, now) or self.early_response(rid, now)):
                    self.pids[rid].tune(*rollback, transfer_delay=0)
        if key != "_group":
            self.group_adaptation.pause()
        if pid is None:
            return
        plants = [p for p in self.plants if p["id"] in (members if key == "_group" else [key])]
        models = [self.model(p["id"], now) or self.early_response(p["id"], now) for p in plants]
        eligible = (not forced and not self.config["shadow"] and self.mode == "heat" and self.outdoor is not None
            and self.reason in ("Room control", "Away average", "Scheduled comfort", "Manual hold")
            and bool(plants) and all(p["tuning_mode"] == "auto" for p in plants) and all(models))
        if ((key == AVERAGE and len(members) != len(self.rooms))
                or any(self.room_data[rid].get("excluded_sensors") for rid in members)):
            eligible = False
        if any(self.solar.control_feature(p['id'])>.02 and not getattr(m,'solar_rate',0) for p,m in zip(plants,models)):
            eligible=False  # do not retune heater authority around unmodelled sun
        if any(any(level < 0 or level > .02 for level in self.heat_sources.features(p["id"])) for p in plants):
            eligible = False  # heat from other equipment is not PID tracking evidence
        adaptive = self.group_adaptation if key == "_group" else self.adaptation[key]
        current = (pid.kp, pid.ki, pid.kd)
        if plants and not all(models) and all(p["tuning_mode"] == "auto" for p in plants):
            adaptive.pause()
            if key == "_group":
                self.group_adaptation = AdaptivePID()
            else:
                self.adaptation[key] = AdaptivePID()
            return
        if eligible:
            if adaptive.base_gains is None:
                adaptive.base_gains = current
            if adaptive.gains is None:
                adaptive.gains = current
                adaptive.last_change = now
        delay = max((m.delay for m in models if m), default=600)
        gains = adaptive.observe(now, self.current_temperature, self.target_temperature, self.actual, self.duty,
            delay, self.config["pwm_seconds"], current,
            eligible=eligible, feedback=self.proposed == self.actual,
            adjustable=all(self.model(p["id"], now) for p in plants), outdoor=self.outdoor)
        if gains and plants and all(models) and all(p["tuning_mode"] == "auto" for p in plants):
            pid.tune(*gains, transfer_delay=self.transfer_delay(delay) if adaptive.evaluating else 0,
                     trial=adaptive.evaluating)
            if key == "_group":
                self.group_data["gains"] = dict(zip(("kp", "ki", "kd"), gains))
            else:
                self.room_data[key]["gains"] = dict(zip(("kp", "ki", "kd"), gains))
                if key in self.early_gains:
                    self.early_gains[key] = gains

    def adaptation_summary(self):
        return {rid: adaptive.summary() for rid, adaptive in self.adaptation.items()}

    def hold_active(self, now=None):
        now = dt_util.utcnow().timestamp() if now is None else now
        return now < self.manual_until and (self.manual_temperature is not None or self.preset_hold is not None)

    def manual_active(self, now=None):
        return self.manual_temperature is not None and self.hold_active(now)

    def selected_preset(self, now=None):
        return self.preset_hold if self.preset_hold and self.hold_active(now) else self.preset

    def bounded_target(self, temperature):
        if not isinstance(temperature, (int, float)) or not math.isfinite(temperature):
            temperature = self.comfort_temperature
        return min(max(5, temperature), 27, self.config["max_temperature"] - .1)

    async def start_manual_hold(self, temperature, *, resume_preset=None):
        if not isinstance(temperature, (int, float)) or temperature != self.bounded_target(temperature):
            raise ValueError("Manual target outside supported range")
        changes = {"manual_temperature": temperature, "preset_hold": None,
                   "manual_until": dt_util.utcnow().timestamp() + self.config["manual_hold_minutes"] * 60}
        if resume_preset is not None:
            changes.update(preset=resume_preset, boost_until=0)
        await self.change(**changes)

    async def select_preset(self, preset):
        now = dt_util.utcnow().timestamp()
        if preset == "vacation":
            if self.preset != "vacation":
                await self.change(preset=preset, boost_until=0,
                                  vacation_temperature=self.bounded_target(self.target_temperature))
        elif self.home() is False:
            changes = {"preset_hold": preset, "manual_temperature": None,
                       "manual_until": now + self.config["manual_hold_minutes"] * 60}
            if self.preset == "vacation":
                changes.update(preset="comfort", boost_until=0)
            await self.change(**changes)
        else:
            until = now + self.config["boost_minutes"] * 60 if preset == "boost" else 0
            await self.change(preset=preset, boost_until=until)

    def primary_controller(self):
        members=sorted(r["id"] for r in self.rooms if self.room_data.get(r["id"],{}).get("weight",0)>0)
        if self.room_data.get(AVERAGE,{}).get("active"):
            return AVERAGE,self.pids[AVERAGE],members
        if self.group_data.get("active"):
            return "_group",self.group_pid,members
        if len(members)==1:
            return members[0],self.pids[members[0]],members
        return None,None,members

    def memory_context(self,key,pid,members,temperature,target,now):
        members=sorted(members)
        fresh=bool(members)
        entities=[]
        for room in self.rooms:
            if room["id"] in members:
                excluded=self.room_data.get(room["id"],{}).get("excluded_sensors",[])
                entities.extend(e for e in room["temperature_sensors"] if e not in excluded)
        if self.config["outdoor_sensor"]:
            entities.append(self.config["outdoor_sensor"])
        for eid in entities:
            state=self.hass.states.get(eid)
            stamp=getattr(state,"last_reported",getattr(state,"last_updated",None)) if state else None
            fresh &= bool(stamp and -5<=now-stamp.timestamp()<=MAX_AGE and state.state not in ("unknown","unavailable"))
        return {"time":now,"controller":key,"members":members,"source":self.source,"preset":self.selected_preset(now),
            "signature":[self.control_signature(),[[r["id"],self.signature(r)] for r in sorted(self.rooms,key=lambda r:r["id"]) if r["id"] in members]],
            "temperature":temperature,"target":target,"outdoor":self.outdoor,"fresh":fresh,
            "gains":[pid.kp,pid.ki,pid.kd]}

    def restore_control_memory(self,key,pid,members,temperature,target,now,allowed):
        if self.pending_pid_memory is None or not allowed or not self.memory_inputs_ready(now):
            return
        saved=self.pending_pid_memory
        bias,status=recovered_bias(saved,self.memory_context(key,pid,members,temperature,target,now))
        self.memory_restore_status=status
        self.pending_pid_memory=None
        if bias is not None:
            pid.integral=bias
            if saved["target"] == target:
                pid.restore_transfer(saved.get("gain_transfer"), now-saved["time"], target)

    def memory_inputs_ready(self,now):
        """Defer validation while startup entities reconnect, without extending age."""
        saved=self.pending_pid_memory
        if saved is None:
            return False
        try:
            age=now-saved["time"]
            if not math.isfinite(age) or not 0<=age<=MAX_AGE:
                raise ValueError("expired")
            members=saved["members"]
            if not isinstance(members,list) or not members or not set(members)<={r["id"] for r in self.rooms}:
                raise ValueError("invalid members")
        except (KeyError,TypeError,ValueError,OverflowError):
            self.pending_pid_memory=None
            self.memory_restore_status="Saved compensation expired or invalid"
            return False
        entities=[self.config["heater"]]
        temperature_entities={eid for room in self.rooms if room["id"] in members for eid in room["temperature_sensors"]}
        temperature_entities.add(self.config["outdoor_sensor"])
        for room in self.rooms:
            if room["id"] in members:
                entities.extend(room["temperature_sensors"])
            if self.source=="Auto":
                entities.extend(room["occupancy_sensors"])
        if self.config["outdoor_sensor"]:
            entities.append(self.config["outdoor_sensor"])
        for eid in entities:
            state=self.hass.states.get(eid)
            if not state or state.state in ("unknown","unavailable") or state.attributes.get("restored"):
                self.memory_restore_status="Waiting for startup entities"
                return False
            if eid in temperature_entities and self.numeric_temperature(eid,now) is None:
                self.memory_restore_status="Waiting for valid startup temperatures"
                return False
            if eid==self.config["heater"]:
                continue
            stamp=getattr(state,"last_reported",getattr(state,"last_updated",None))
            if not stamp or not -5<=now-stamp.timestamp()<=MAX_AGE:
                self.memory_restore_status="Waiting for fresh startup reports"
                return False
        return True

    def pid_memory_snapshot(self):
        if self.mode=="heat" and isinstance(self.pending_pid_memory,dict):
            return deepcopy(self.pending_pid_memory)  # preserve the original timestamp
        key,pid,members=self.primary_controller()
        if self.mode!="heat" or pid is None or not pid.terms.get("active") or pid.ki<=0:
            return None
        context=self.memory_context(key,pid,members,self.current_temperature,self.target_temperature,self.last_tick)
        if not context["fresh"]:
            return None
        context["integral"]=max(-MAX_BIAS,min(MAX_BIAS,pid.integral))
        if pid.transfer:
            context["gain_transfer"]=pid.transfer_state()
        return context

    def limiting_condition(self):
        if self.reason not in ("Room control","Away average","Scheduled comfort","Schedule preheat","Manual hold"):
            return self.reason
        elapsed=self.last_tick-self.relay.changed if self.relay.changed is not None else 0
        if self.actual is False and not self.proposed and self.duty>0:
            return "Minimum off time" if elapsed<self.relay.min_off else "PWM off interval or accumulating minimum pulse"
        if self.actual is True and self.proposed and self.duty<=0:
            return "Minimum on time"
        _,pid,_=self.primary_controller()
        if pid and pid.output>0 and self.duty<=0:
            return "Predictive coast cutoff"
        return "None"

    def control_diagnostics(self):
        key,pid,members=self.primary_controller()
        return {"mode":self.mode,"preset":self.selected_preset(),"controller":key,"members":members,
                "terms_unit":"fraction of available heating duty","temperature_unit":"°C",
                "terms":dict(pid.terms,stored_integral=pid.integral) if pid else {},
                "requested_duty":self.duty,"proposed_relay_on":self.proposed,"observed_relay_on":self.actual,
                "limiting_condition":self.limiting_condition(),"restart_memory":self.memory_restore_status}

    def outdoor_compensation(self):
        """Explain the physical feedforward term without inventing a manual Ke."""
        key,pid,members=self.primary_controller()
        controllers=members if key=="_group" else [key] if key else []
        models=[self.model(rid,self.last_tick) for rid in controllers]
        learned=[model for rid,model in zip(controllers,models) if model and self.applied.get(rid)==model.fitted_at]
        manual=bool(controllers) and all((self.config["average_tuning_mode"] if rid==AVERAGE else
            next(room["tuning_mode"] for room in self.rooms if room["id"]==rid))=="manual" for rid in controllers)
        status=("No outdoor sensor" if not self.config["outdoor_sensor"] else "Outdoor reading unavailable" if self.outdoor is None
                else "Manual PID · compensation off" if manual else "Waiting for accepted model" if not learned
                else "Learned" if len(learned)==len(controllers) else "Partly learned")
        if self.fallback:
            status = "Temporary Average baseline"
        return {"method":"learned heat-loss feedforward","status":status,
            "temporary_baseline":dict(self.fallback),
            "coefficient":sum(model.loss_rate/model.heat_rate for model in learned)/len(controllers) if learned else None,
            "coefficient_unit":"duty fraction per °C","applied_duty_percent":round(pid.terms.get("feedforward",0)*100,2) if pid else 0,
            "baseline_before_solar_percent":round(100*(pid.terms.get("feedforward",0)+
                self.solar.applied_duty_reduction(key,pid,members)),2) if pid and not self.config["shadow"] else 0,
            "baseline_before_compensation_percent":round(100*(pid.terms.get("feedforward",0)+
                self.solar.applied_duty_reduction(key,pid,members)+self.heat_sources.applied_reduction(key,pid,members)),2)
                if pid and not self.config["shadow"] else 0,
            "active":bool(pid and pid.terms.get("active"))}

    @callback
    def changed(self, event):
        if event.data.get("entity_id","").startswith("schedule."):
            self.last_schedule_refresh = 0.0
        self.hass.async_create_task(self.tick())

    @callback
    def notify(self):
        for listener in list(self.listeners):
            listener()

    @callback
    def subscribe(self, listener):
        self.listeners.append(listener)
        return lambda: self.listeners.remove(listener)

    def numeric_temperature(self, entity_id, now):
        state = self.hass.states.get(entity_id)
        if state is None or state.state in ("unknown", "unavailable") or state.attributes.get("restored"):
            return None
        # last_reported includes identical readings on supported HA versions.
        stamp = getattr(state, "last_reported", state.last_updated).timestamp()
        if now - stamp > self.config["sensor_timeout_minutes"] * 60:
            return None
        try:
            return celsius(state.state, state.attributes.get("unit_of_measurement"))
        except (ValueError, TypeError):
            return None

    def home(self):
        state = self.hass.states.get(self.config["home_sensor"])
        return presence(state.state if state else None)

    async def refresh_schedules(self,now):
        if now-self.last_schedule_refresh<60:
            return
        self.last_schedule_refresh=now
        for binding in self.config["schedules"]:
            eid=binding["entity_id"]
            if not eid:
                self.schedule_status[binding["id"]]="Migrated weekly schedule; connect a Schedule helper to edit times"
                continue
            state=self.hass.states.get(eid)
            if not state or state.state not in ("on","off"):
                self.schedule_cache.pop(eid,None)
                self.schedule_status[binding["id"]]="Schedule helper unavailable"
                continue
            try:
                async with asyncio.timeout(5):
                    response=await self.hass.services.async_call("schedule","get_schedule",
                        {"entity_id":eid},blocking=True,return_response=True)
                weekly=response[eid]
                self.schedule_cache[eid]=weekly
                self.schedule_status[binding["id"]]="Connected"
            except (HomeAssistantError,TimeoutError,KeyError,TypeError):
                self.schedule_cache.pop(eid,None)
                self.schedule_status[binding["id"]]="Could not read Schedule helper"

    @property
    def occupancy_window_minutes(self):
        return OCCUPANCY_WINDOWS[self.config["reaction_time"]]/60

    @property
    def minimum_occupancy_score(self):
        return self.config["minimum_occupancy_minutes"]/self.occupancy_window_minutes

    def observe_preheat_inputs(self):
        """Require one complete snapshot before a source can start early heating."""
        if "Average" in self.preheat_ready or (self.config["outdoor_sensor"] and self.outdoor is None):
            return
        complete = {room["id"] for room in self.rooms
                    if not self.room_data[room["id"]]["excluded_sensors"]}
        self.preheat_ready.update(complete)
        # Auto may fall back to Average. Both need all rooms in the same tick.
        if len(complete) == len(self.rooms):
            self.preheat_ready.update(("Auto", "Average"))

    def pending_preheat_inputs(self, source):
        if source in self.preheat_ready:
            return []
        waiting = [room["name"] for room in self.rooms
                   if (source in ("Average", "Auto") or source == room["id"])
                   and self.room_data[room["id"]]["excluded_sensors"]]
        if self.config["outdoor_sensor"] and self.outdoor is None:
            waiting.append("Outdoor temperature")
        return waiting

    def plan_schedules(self,now,valid,scores,away,current_target):
        preset = self.selected_preset(now)
        if preset == "vacation":
            self.morning.status = "Paused for Vacation"
            for binding in self.config["schedules"]:
                self.schedule_status[binding["id"]] = self.morning.status
            self.schedule_status["morning_alarm"] = self.morning.status
            self.morning_plan = None
            self.schedule_plans = []
            self.preheat_latches.clear()
            return []
        occupied_candidates=occupancy_candidates(scores,valid,self.minimum_occupancy_score)
        local=dt_util.as_local(dt_util.utc_from_timestamp(now))
        alarm=self.morning.window(self.config,self.hass.states,now,local.tzinfo)
        self.schedule_status["morning_alarm"]=self.morning.status
        self.morning_plan=({"binding_id":"morning_alarm","entity_id":alarm.entity_id,"name":alarm.name,
            "source":alarm.source,"source_name":next((r["name"] for r in self.rooms if r["id"]==alarm.source),alarm.source),
            "target":alarm.target,"start":alarm.start,"end":alarm.end,"active":False,
            "estimated_start":None,"heat_needed":None,"status":"scheduled","selected":False} if alarm else None)
        if away or preset == "boost" or self.hold_active(now):
            if self.morning_plan:
                self.morning_plan["status"]="manual_hold" if self.hold_active(now) else "boost" if preset=="boost" else "away"
            self.schedule_plans=[]
            self.preheat_latches.clear()
            return []
        plans=[]
        bindings=list(self.config["schedules"])
        if alarm:
            bindings.append({"id":"morning_alarm","entity_id":"","deadline_window":alarm})
        if "scheduler" in self.hass.data:
            climate = er.async_get(self.hass).async_get_entity_id(
                "climate", DOMAIN, f"{self.entry.entry_id}_climate")
            for window in scheduler_deadlines(self.hass, climate, now, self.config["morning_source"],
                                              self.comfort_temperature):
                bindings.append({"id":window.binding_id,"entity_id":"","deadline_window":window})
        for binding in bindings:
            if "deadline_window" in binding:
                candidates=[binding["deadline_window"]]
            else:
                candidates=None
            weekly=binding.get("weekly") if not binding["entity_id"] else self.schedule_cache.get(binding["entity_id"])
            if weekly is None and candidates is None:
                continue
            if binding["entity_id"]:
                state=self.hass.states.get(binding["entity_id"])
                if not state or state.state not in ("on","off"):
                    continue  # never run cached blocks from an unavailable helper
            try:
                if candidates is None:
                    candidates=windows(binding,weekly,local,self.rooms,self.config["max_temperature"])
                candidates=sorted((w for w in candidates if w.end>now),key=lambda w:w.start)
                upcoming=next((w for w in candidates if w.start>now),None)
                for window in candidates:
                    if window.start>now+self.config["max_preheat_minutes"]*60 and window is not upcoming:
                        continue
                    can_preheat=window.preheat and window.target>=current_target
                    waiting = self.pending_preheat_inputs(window.source) if can_preheat and now < window.start else []
                    selection=weights(scores,valid,selected=window.source,previous=self.auto_room,
                        margin=self.config["occupancy_margin"]/100,previous_members=self.auto_members,minimum=self.minimum_occupancy_score)
                    # Never feed a partial startup average into the fallback or latch.
                    temperature=sum(self.room_data[rid]["temperature"]*weight for rid,weight in selection.items()) if selection and not waiting else None
                    model=self.model(next(iter(selection)),now) if window.source=="Auto" and len(selection)==1 and bool(occupied_candidates) else self.model(window.source,now) if window.source not in ("Auto","Average") else (
                        self.model(AVERAGE,now) if len(valid)==len(self.rooms) and (window.source=="Average" or not occupied_candidates) else None)
                    if window.source=="Auto" and len(selection)>1 and bool(occupied_candidates):
                        model=GroupForecast([(self.model(rid,now),self.room_data[rid]["temperature"]) for rid in selection]) if all(self.model(rid,now) for rid in selection) else None
                    if isinstance(model,GroupForecast):
                        model=GroupForecast([(self.solar.forecast_model(rid,self.model(rid,now),now),self.room_data[rid]['temperature']) for rid in selection])
                    elif model:
                        solar_rid=(window.source if window.source not in ('Auto','Average') else
                                   next(iter(selection)) if window.source=='Auto' and len(selection)==1 and bool(occupied_candidates) else AVERAGE)
                        model=self.solar.forecast_model(solar_rid,model,now)
                    prediction=(deadline_plan(now,window.start,window.end-window.start,temperature,
                        window.target,model,self.outdoor,self.config["fallback_heat_rate"],self.config["max_preheat_minutes"]*60)
                        if temperature is not None else {"lead_seconds":0,"reachable":False,"confidence":"input unavailable","heat_needed":None,"required_duty":0})
                    if prediction["confidence"]=="learned" and prediction["heat_needed"]:
                        prediction["lead_seconds"]=max(0,min(self.config["max_preheat_minutes"]*60,
                            prediction["lead_seconds"]+self.arrivals.corrections.get(window.source,0)))
                    prediction["estimated_start"]=(window.start-prediction["lead_seconds"]
                        if can_preheat and prediction["heat_needed"] else None)
                    in_block=window.start<=now<window.end
                    key=(window.binding_id,window.start)
                    preheating=(not in_block and can_preheat and temperature is not None and
                                (key in self.preheat_latches or temperature<window.target and window.start-prediction["lead_seconds"]<=now<window.start))
                    if preheating:
                        self.preheat_latches.setdefault(key,prediction["estimated_start"])
                    if can_preheat and key in self.preheat_latches:
                        prediction["estimated_start"]=self.preheat_latches[key]
                    plans.append({**prediction,"active":in_block or preheating,"phase":"active" if in_block else "preheat",
                        "binding_id":window.binding_id,"entity_id":window.entity_id,"name":window.name,
                        "source_name":next((r["name"] for r in self.rooms if r["id"]==window.source),window.source),
                        "current_temperature":temperature,"preheat_enabled":can_preheat,
                        "waiting_for":waiting,
                        "status":"waiting_for_sensors" if waiting else "unavailable" if temperature is None else "comfort" if in_block else
                                 "starts_at_deadline" if not can_preheat else "preheating" if preheating else
                                 "at_target" if not prediction["heat_needed"] else "scheduled",
                        "source":window.source,"target":window.target,"start":window.start,"end":window.end,
                        "priority":window.priority})
            except (ValueError,TypeError,KeyError,OverflowError):
                self.schedule_status[binding["id"]]="Invalid schedule block data"
        current_plans=choose([p for p in plans if p["phase"]=="active"])
        if current_plans:
            scheduled_target=max(p["target"] for p in current_plans)
            for plan in plans:
                if plan["phase"]=="preheat" and plan["target"]<scheduled_target:
                    plan.update(active=False, preheat_enabled=False, estimated_start=None,
                                status="starts_at_deadline")
        self.schedule_plans=plans
        present={(p["binding_id"],p["start"]) for p in plans if p["preheat_enabled"]}
        self.preheat_latches={k:v for k,v in self.preheat_latches.items() if k in present}
        selected=choose(plans)
        alarm_plan=next((p for p in plans if p["binding_id"]=="morning_alarm"),None)
        if alarm_plan:
            self.morning_plan={**alarm_plan,"selected":any(p["binding_id"]=="morning_alarm" for p in selected)}
            if self.mode!="heat":self.morning_plan["status"]="off"
            elif self.config["shadow"]:self.morning_plan["status"]="shadow"
            elif alarm_plan["active"] and not self.morning_plan["selected"]:self.morning_plan["status"]="overridden"
        return selected

    def model(self, rid, now):
        model = self.models.get(rid)
        return model if model and now - model.fitted_at < 14*86400 else None

    def temporary_baseline(self, rid, row, now):
        """Bound support to a cold, automatically controlled room without a full model."""
        model = self.model(AVERAGE, now)
        if (not model or model.fitted_at > now or self.applied.get(AVERAGE) != model.fitted_at
                or self.config["average_tuning_mode"] != "auto"
                or self.outdoor is None or self.outdoor >= row["target"]
                or any(level < 0 or level > .02 for level in self.heat_sources.features(rid))
                or self.solar.control_feature(rid) > .02):
            return 0.0
        # Require agreement from the unsmoothed measurement. Fade out near
        # target and avoid adding heat to a room that is already recovering.
        reference = row.get("temperature_input",{}).get("reference_c",row["temperature"])
        deficit = row["target"] - max(reference, row["temperature"])
        if deficit <= 0 or self.pids[rid].derivative > .1/3600:
            return 0.0
        baseline = model.feedforward(row["target"], self.outdoor,
                                     solar=self.solar.control_feature(AVERAGE))
        baseline = self.heat_sources.feedforward(AVERAGE,model,baseline)
        support = min(.25, baseline * .75) * min(1.0,deficit/.2)
        if support > 0:
            self.fallback = {"source":"Average","duty_percent":round(100*support,2)}
        return support

    def falling_room_request(self, selected, now):
        """Advance a small earned pulse for a sustained drop, without resetting credit."""
        if (len(selected)!=1 or self.actual is not False or self.duty<=0
                or self.relay.credit < 0 or self.relay.changed is None):
            return False
        rid = next(iter(selected))
        row = self.room_data[rid]
        if (row.get("tuning_mode") != "auto" or not self.blends[rid].falling()
                or self.solar.control_feature(rid)>.02
                or any(level < 0 or level > .02 for level in self.heat_sources.features(rid))):
            return False
        model = self.model(rid,now) or self.model(AVERAGE,now)
        delay = min(3600, max(600,model.delay)) if model else 600
        if now-self.relay.changed < max(self.relay.min_off,delay):
            return False
        reference = row.get("temperature_input",{}).get("reference_c",row["temperature"])
        deficit = row["target"] - max(reference, row["temperature"])
        # A single jump must not imply unlimited continued cooling.
        trend = self.blends[rid].trend
        drop = trend[0][1]-row["temperature"]
        projected = min(.15, drop * delay / (now-trend[0][0]))
        return deficit >= .06 and deficit+projected >= .2

    def solar_summary(self):
        return self.solar.summary()

    async def tick(self, _now=None):
        async with self.lock:
            if self.closed:
                return
            now = dt_util.utcnow().timestamp()
            dt = max(0, min(120, now - self.last_tick)) if self.last_tick else 30
            if self.last_tick and dt < 1 and not self.force_tick:
                return
            self.force_tick=False
            previous_target, previous_source = self.target_temperature, self.active_source
            self.last_tick = now
            if self.preset != "vacation":
                await self.refresh_schedules(now)
            await self.solar.update(now)
            self.heat_sources.update(now)
            state = self.hass.states.get(self.config["heater"])
            self.actual = (state.state == "on") if state and state.state in ("on", "off") and not state.attributes.get("restored") else None
            if self.startup_pending and self.actual is False:
                self.startup_pending=False
                self.relay=Relay(self.config["pwm_seconds"],self.config["min_on_seconds"],self.config["min_off_seconds"])
            self.outdoor = self.numeric_temperature(self.config["outdoor_sensor"], now)
            home = None if self.preset == "vacation" else self.home()
            if home is False:
                self.absent_since = self.absent_since if self.absent_since is not None else now
            else:
                self.absent_since = None
            auto_away = self.absent_since is not None and now-self.absent_since >= self.config["away_delay_minutes"]*60
            if self.preset == "boost" and now >= self.boost_until:
                self.preset = "comfort"
            if self.manual_until and now >= self.manual_until:
                self.manual_temperature = None
                self.preset_hold = None
                self.manual_until = 0.0
                self.save_later()
            preset = self.selected_preset(now)
            away = preset == "away" or (auto_away and self.preset_hold is None)
            target = self.comfort_temperature
            if away:
                target = self.config["away_temperature"]
            elif preset in ("sleep", "boost"):
                target = self.config[f"{preset}_temperature"]
            elif preset == "vacation":
                target = self.bounded_target(self.vacation_temperature)
            if self.manual_active(now):
                target = self.manual_temperature
            self.room_data = {}
            self.fallback = {}
            valid, scores = [], {}
            high_temperature = False
            for room in self.rooms:
                rid = room["id"]
                values = {e: self.numeric_temperature(e, now) for e in room["temperature_sensors"]}
                temperatures = [v for v in values.values() if v is not None]
                high_temperature |= any(v >= self.config["max_temperature"] for v in temperatures)
                temperature = self.blends[rid].update(now, values, room["temperature_calculation"])
                states = [self.hass.states.get(e) for e in room["occupancy_sensors"]]
                occupied = any(s and s.state == "on" for s in states)
                scores[rid] = self.occupancy[rid].moving_average(occupied, dt,
                    OCCUPANCY_WINDOWS[self.config["reaction_time"]])
                self.room_data[rid] = {"temperature": temperature, "target": target,
                    "occupancy": scores[rid], "occupied": occupied, "schedule": {"active":False},
                    "occupancy_history":self.occupancy_history.get(rid,"No recorded history"),
                    "excluded_sensors": [e for e,v in values.items() if v is None],
                    "occupancy_unavailable": [e for e,s in zip(room["occupancy_sensors"],states) if not s or s.state not in ("on", "off")]}
                if len(values)>1 and temperature is not None:
                    self.room_data[rid]["temperature_input"] = dict(self.blends[rid].detail)
                if temperature is not None:
                    valid.append(rid)
            self.observe_preheat_inputs()
            occupied_candidates=occupancy_candidates(scores,valid,self.minimum_occupancy_score)
            for rid,row in self.room_data.items():
                row["occupancy_eligible"]=rid in occupied_candidates
            source = self.source
            auto_selection = weights(scores,valid,previous=self.auto_room,margin=self.config["occupancy_margin"]/100,
                previous_members=self.auto_members,minimum=self.minimum_occupancy_score)
            self.auto_members = tuple(sorted(auto_selection))
            self.auto_room = next(iter(auto_selection)) if len(auto_selection)==1 else None
            sleeping = preset == "sleep" and bool(self.config["sleep_room"]) and not away
            if sleeping:
                source = self.config["sleep_room"]
            scheduled=self.plan_schedules(now,valid,scores,away,target)
            self.target_origin=("Manual hold" if self.manual_active(now) else f"{preset.title()} hold" if self.preset_hold
                else "Away · home presence" if away and preset!="away" else "Away preset" if away
                else " + ".join(p["name"] for p in scheduled) if scheduled else preset.title()+" preset")
            scheduled_rooms=[]
            if scheduled:
                if all(p["source"] not in ("Auto","Average") for p in scheduled):
                    scheduled_rooms=[p["source"] for p in scheduled if p["source"] in valid]
                    for plan in scheduled:
                        self.room_data[plan["source"]]["target"]=plan["target"]
                        self.room_data[plan["source"]]["schedule"]=plan
                else:
                    plan=scheduled[0]
                    source=plan["source"]
                    for rid in self.room_data:
                        if source in ("Auto","Average") or source==rid:
                            self.room_data[rid]["target"]=plan["target"]
                            self.room_data[rid]["schedule"]=plan
            average_preset = away or preset == "boost"
            selected = weights(scores, valid, average=average_preset,
                               selected="Average" if average_preset else source,previous=self.auto_room,
                               margin=self.config["occupancy_margin"]/100,previous_members=self.auto_members,minimum=self.minimum_occupancy_score)
            if scheduled and all(p["source"] not in ("Auto","Average") for p in scheduled):
                selected = {rid: 1/len(scheduled_rooms) for rid in scheduled_rooms}
            # Sleep follows the configured bedrooms even when everyone is still.
            # Keep the normal schedule source during Ready by, including preheat.
            self.guest_active = False
            if sleeping and self.config["guest_mode"] and not scheduled:
                bedrooms = [rid for rid in (source, self.config["guest_room"]) if rid in valid]
                selected = {rid: 1 / len(bedrooms) for rid in bedrooms}
                self.guest_active = self.mode == "heat" and self.config["guest_room"] in selected
            average_control = not scheduled_rooms and (average_preset or source == "Average" or
                              source == "Auto" and not occupied_candidates)
            group_control = not average_control and not scheduled_rooms and len(selected)>1
            self.active_source = "Average" if average_control and selected else " + ".join(r["name"] for r in self.rooms if r["id"] in selected) if selected else "Unavailable"
            self.current_temperature = sum(self.room_data[rid]["temperature"] * w for rid,w in selected.items()) if selected else None
            self.target_temperature = sum(self.room_data[rid]["target"] * w for rid,w in selected.items()) if selected else target
            reason = "Manual hold" if self.manual_active(now) else "Away average" if away else ("Schedule preheat" if any(p["phase"]=="preheat" for p in scheduled)
                else "Scheduled comfort") if scheduled else "Room control"
            self.guard_data = {}
            for room in self.rooms:
                rid=room["id"];row=self.room_data[rid]
                guard=self.guards[rid]
                buffer=self.config["room_buffer"]
                # Both guards must still see the unsmoothed measurement.
                guard.update(row.get("temperature_input",{}).get("reference_c",row["temperature"]),
                             self.target_temperature,buffer,buffer)
                self.guard_data[rid]={"name":room["name"],"hot":guard.hot,"cold":guard.cold,
                    "upper":self.target_temperature+buffer if buffer else None,
                    "lower":self.target_temperature-buffer if buffer else None,
                    "available":row["temperature"] is not None}
            hot_rooms=[row["name"] for row in self.guard_data.values() if row["hot"]]
            forced = self.mode == "off" or self.startup_pending or not selected or high_temperature or bool(hot_rooms) or self.actual is None
            if self.mode == "off": reason = "Off"
            elif high_temperature: reason = "Safety temperature limit"
            elif hot_rooms: reason = "Warm room protection: " + ", ".join(hot_rooms)
            elif self.actual is None: reason = "Heater unavailable"
            elif self.startup_pending: reason = "Startup: waiting for heater off confirmation"
            elif not selected: reason = "Selected room has no valid temperature" if source not in ("Auto", "Average") else "No valid temperatures"
            if self.pending_pid_memory is not None:
                if self.mode=="off" or high_temperature or hot_rooms:
                    self.pending_pid_memory=None
                    self.memory_restore_status="Discarded by Off or temperature protection"
                else:
                    self.memory_inputs_ready(now)
            duties = {}
            complete = len(valid)==len(self.rooms) and not any(row["excluded_sensors"] for row in self.room_data.values())
            for room in self.rooms:
                rid = room["id"]
                row = self.room_data[rid]
                row["weight"] = selected.get(rid, 0)
                pid = self.pids[rid]
                if row["temperature"] is None:
                    pid.previous = None
                    pid.derivative = pid.integral = 0
                    pid.transfer = 0
                    pid.terms={"active":False,"limit":"input unavailable"}
                    row["duty"] = 0
                    continue
                model = self.model(rid, now)
                if not model and rid in self.applied:
                    pid.tune(*self.fallback_gains(room, now), transfer_delay=0)
                    self.applied.pop(rid)
                elif not model and rid in self.early_gains and not self.early_response(rid,now):
                    pid.tune(*self.fallback_gains(room,now), transfer_delay=0)
                    self.early_gains.pop(rid,None)
                    self.learning_status[rid]="Early tuning expired · collecting fresh heating response"
                self.restore_control_memory(rid,pid,[rid],row["temperature"],row["target"],now,
                    not forced and not average_control and not group_control and selected.get(rid,0)>0.01 and len(selected)==1)
                feedforward = self.solar.feedforward(rid, model, row["target"])
                feedforward = self.heat_sources.feedforward(rid, model, feedforward)
                if (complete and not forced and not average_control and not group_control
                        and not scheduled and selected.get(rid) == 1 and not model
                        and room["tuning_mode"] == "auto" and not self.config["shadow"]):
                    feedforward = self.temporary_baseline(rid, row, now)
                duty = pid.update(row["temperature"], row["target"], dt, feedforward,
                                  active=not forced and not average_control and not group_control and selected.get(rid,0)>0.01,
                                  constrained=self.actual is not None and self.proposed != self.actual)
                # Coast prediction from measured slope anticipates delayed heat already in transit.
                coast = row["temperature"] + max(0, pid.derivative) * (model.delay if model else 600)
                if coast >= row["target"] + 0.3:
                    duty = 0.0
                    pid.integral = min(0, pid.integral)
                duties[rid] = row["duty"] = duty
                row["gains"] = {"kp": pid.kp, "ki": pid.ki, "kd": pid.kd}
                row["model"] = model.to_dict() if model else None
                row["tuning_mode"] = room["tuning_mode"]
                early=self.early_response(rid,now)
                row["recommended_gains"] = dict(zip(("kp", "ki", "kd"), (model or early).gains(self.config["pwm_seconds"]))) if model or early else None
                row["tuning_stage"] = "full" if model else "early" if early else "collecting"
                row["tuning_status"] = self.learning_status.get(rid, "Collecting")
                row["tuning_applied"] = bool(model and self.applied.get(rid) == model.fitted_at
                    or early and room["tuning_mode"]=="auto" and rid in self.early_gains)
            self.duty = sum(selected[rid] * duties.get(rid, 0) for rid in selected) if not forced else 0
            average_pid = self.pids[AVERAGE]
            average_model = self.model(AVERAGE, now) if len(valid) == len(self.rooms) else None
            average_temperature = sum(self.room_data[rid]["temperature"] for rid in valid)/len(valid) if valid else None
            average_target = sum(self.room_data[rid]["target"] for rid in valid)/len(valid) if valid else None
            # Average membership changes are source changes; discard derivative and integral history.
            membership = tuple(sorted(valid))
            if membership != getattr(self, "average_membership", None):
                average_pid.previous = None
                average_pid.derivative = average_pid.integral = 0
                average_pid.transfer = 0
                self.average_membership = membership
            if not average_model and AVERAGE in self.applied:
                average_pid.tune(*self.fallback_gains(self.plants[-1],now), transfer_delay=0)
                self.applied.pop(AVERAGE)
            elif not average_model and AVERAGE in self.early_gains and not self.early_response(AVERAGE,now):
                average_pid.tune(*self.fallback_gains(self.plants[-1],now), transfer_delay=0)
                self.early_gains.pop(AVERAGE,None)
                self.learning_status[AVERAGE]="Early tuning expired · collecting fresh heating response"
            elif average_model and self.config["average_tuning_mode"] == "auto" and self.applied.get(AVERAGE) != average_model.fitted_at:
                average_pid.tune(*self.automatic_gains(self.plants[-1], now),
                                 transfer_delay=self.transfer_delay(average_model.delay))
                self.applied[AVERAGE] = average_model.fitted_at
            average_duty = 0.0
            if average_temperature is not None:
                self.restore_control_memory(AVERAGE,average_pid,valid,average_temperature,average_target,now,not forced and average_control)
                feedforward = self.solar.feedforward(AVERAGE, average_model, average_target) if len(valid) == len(self.rooms) else 0
                feedforward = self.heat_sources.feedforward(AVERAGE, average_model, feedforward)
                average_duty = average_pid.update(average_temperature,average_target,dt,feedforward,
                    active=not forced and average_control,
                    constrained=self.actual is not None and self.proposed != self.actual)
                coast = average_temperature + max(0,average_pid.derivative)*(average_model.delay if average_model else 600)
                if coast >= average_target+0.3:
                    average_duty = 0
                    average_pid.integral = min(0,average_pid.integral)
                if average_control and not forced:
                    self.duty = average_duty
            else:
                average_pid.terms={"active":False,"limit":"input unavailable"}
            average_early=self.early_response(AVERAGE,now)
            self.room_data[AVERAGE] = {"temperature":average_temperature,"target":average_target,
                "duty":average_duty,"active":average_control,"gains":{k:getattr(average_pid,k) for k in ("kp","ki","kd")},
                "tuning_mode":self.config["average_tuning_mode"],"model":average_model.to_dict() if average_model else None,
                "recommended_gains":dict(zip(("kp","ki","kd"),(average_model or average_early).gains(self.config["pwm_seconds"]))) if average_model or average_early else None,
                "tuning_stage":"full" if average_model else "early" if average_early else "collecting",
                "tuning_status":self.learning_status.get(AVERAGE,"Collecting"),
                "tuning_applied":bool(average_model and self.applied.get(AVERAGE) == average_model.fitted_at
                    or average_early and self.config["average_tuning_mode"]=="auto" and AVERAGE in self.early_gains),
                "complete_membership":len(valid) == len(self.rooms)}
            # A deadline is a max-demand objective. It is still bounded by safety/cycling.
            if scheduled_rooms and not forced:
                self.duty = max(duties.get(rid, 0) for rid in scheduled_rooms)
            membership=tuple(sorted(selected)) if group_control else ()
            if membership != self.group_members:
                self.group_pid=PID()
                self.group_members=membership
            self.group_data={"active":group_control,"members":list(membership)}
            if group_control:
                # Control the mean measurement, rather than averaging clipped room outputs.
                controllers=[self.pids[rid] for rid in membership]
                gains=(min(p.kp for p in controllers),min(p.ki for p in controllers),max(p.kd for p in controllers))
                if membership != self.group_adaptation_members:
                    self.group_adaptation = AdaptivePID()
                    self.group_adaptation_members = membership
                group_models = [self.model(rid, now) or self.early_response(rid, now) for rid in membership]
                group_auto = all(next(r for r in self.rooms if r["id"] == rid)["tuning_mode"] == "auto" for rid in membership)
                if group_auto and all(group_models):
                    raw = [m.gains(self.config["pwm_seconds"]) for m in group_models]
                    gains = (min(g[0] for g in raw), min(g[1] for g in raw), 0.0)
                    previous = self.group_adaptation.base_gains
                    if previous and any(not math.isclose(a,b,rel_tol=.01,abs_tol=1e-9) for a,b in zip(previous,gains)):
                        self.group_adaptation.pause()
                    self.group_adaptation.base_gains = gains
                    gains = (min(2, gains[0]*self.group_adaptation.gain_scale),
                             min(.001, gains[1]*self.group_adaptation.gain_scale), gains[2])
                delay=max((self.model(rid,now).delay if self.model(rid,now) else 600 for rid in membership))
                if gains != (self.group_pid.kp,self.group_pid.ki,self.group_pid.kd):
                    self.group_pid.tune(*gains, transfer_delay=self.transfer_delay(delay) if group_auto else None)
                self.restore_control_memory("_group",self.group_pid,membership,self.current_temperature,self.target_temperature,now,not forced)
                feedforward = 0.0
                for rid in membership:
                    model = self.model(rid, now)
                    room_feedforward = self.solar.feedforward(rid, model, self.target_temperature)
                    feedforward += self.heat_sources.feedforward(rid, model, room_feedforward) / len(membership)
                group_duty=self.group_pid.update(self.current_temperature,self.target_temperature,dt,feedforward,
                    active=not forced,constrained=self.actual is not None and self.proposed!=self.actual)
                if self.current_temperature+max(0,self.group_pid.derivative)*delay >= self.target_temperature+0.3:
                    group_duty=0
                    self.group_pid.integral=min(0,self.group_pid.integral)
                if not forced:self.duty=group_duty
                self.group_data.update(duty=group_duty,gains=dict(zip(("kp","ki","kd"),gains)))
            cold_demands={}
            # A model's full-output arrival estimate needs corresponding heat delivery.
            # Raise ordinary PID demand only during preheat; coast and room guards win.
            if not forced:
                for plan in scheduled:
                    if plan["phase"]!="preheat" or not plan.get("required_duty"):
                        continue
                    if plan["source"] in valid:
                        measured=self.room_data[plan["source"]]["temperature"]
                        controller=self.pids[plan["source"]]
                        model=self.model(plan["source"],now)
                    else:
                        measured=self.current_temperature
                        controller=average_pid if average_control else self.group_pid if group_control else self.pids[next(iter(selected))]
                        models=[self.model(rid,now) for rid in selected]
                        model=average_model if average_control else max((m for m in models if m),key=lambda m:m.delay,default=None)
                    delay=model.delay if model else 600
                    if measured is not None and measured+max(0,controller.derivative)*delay<plan["target"]:
                        self.duty=max(self.duty,plan["required_duty"])
            for room in self.rooms:
                rid=room["id"];row=self.room_data[rid];pid=self.cold_pids[rid]
                main=self.pids[rid]
                gains=(main.kp,main.ki,main.kd)
                if gains != (pid.kp,pid.ki,pid.kd):pid.tune(*gains)
                if row["temperature"] is None:
                    pid.previous=None;pid.integral=pid.derivative=0
                    continue
                buffer=self.config["room_buffer"]
                floor=self.target_temperature-buffer
                duty=pid.update(row["temperature"],floor+min(0.2,buffer/2),dt,
                    active=not forced and self.guards[rid].cold,
                    constrained=self.actual is not None and self.proposed!=self.actual)
                self.guard_data[rid]["cold_duty"]=duty
                if self.guards[rid].cold:cold_demands[room["name"]]=duty
            if not forced and cold_demands:
                protective=max(cold_demands.values())
                if protective>self.duty:
                    self.duty=protective
                    reason="Cold room protection: " + ", ".join(cold_demands)
            if self.control_request or previous_target is not None and (abs(self.target_temperature-previous_target) > .001
                                               or previous_source != self.active_source):
                # A genuinely cold new target may borrow one minimum pulse.
                # The negative credit is repaid in later windows, not added heat.
                wake = (self.actual is False and self.current_temperature is not None
                        and self.target_temperature-self.current_temperature >= .3)
                self.relay.replan(now, wake=wake)
            self.control_request = False
            advance = (not forced and not scheduled and not average_control and not group_control
                       and not self.config["shadow"] and complete and self.falling_room_request(selected,now))
            self.proposed = self.relay.decide(now, self.duty, bool(self.actual), force_off=forced,
                                              advance=advance)
            if advance and self.proposed:
                self.room_data[next(iter(selected))]["falling_room_start"] = True
            self.reason = reason
            # Only learn timing corrections from uninterrupted, real, learned-model control.
            arrival_eligible=(not forced and not self.config["shadow"] and bool(scheduled)
                and not any(self.solar.control_feature(rid)>.02 for rid in valid)
                and all(p["confidence"]=="learned" for p in scheduled)
                and reason in ("Schedule preheat","Scheduled comfort"))
            rate=self.config["fallback_heat_rate"]
            if scheduled:
                source=scheduled[0]["source"]
                plant_model=self.model(AVERAGE if source=="Average" else source,now)
                if plant_model and self.outdoor is not None and self.current_temperature is not None:
                    rate=plant_model.heat_rate-plant_model.loss_rate*(self.current_temperature-self.outdoor)+plant_model.bias
            if not self.config["shadow"]:
                # Reassert at every tick, both for retry and for ESP relay watchdog keepalive.
                try:
                    await self.hass.services.async_call("switch", "turn_on" if self.proposed else "turn_off",
                        {"entity_id": self.config["heater"]}, blocking=True)
                except HomeAssistantError as err:
                    self.reason = "Heater command failed"
                    _LOGGER.warning("Heater command failed: %s", err)
            self.arrivals.observe(self.schedule_plans,scheduled,now,self.current_temperature,
                                  arrival_eligible and self.reason!="Heater command failed",rate)
            self.observe_adaptation(now, forced)
            if now-self.last_sample >= 29:
                self.last_sample = now
                for plant in self.plants:
                    rid = plant["id"]
                    usable = (not self.config["shadow"] and self.mode=="heat"
                        and self.reason!="Heater command failed" and self.actual is not None and self.outdoor is not None) and (
                        complete if rid == AVERAGE else rid in valid and not self.room_data[rid]["excluded_sensors"])
                    if not usable and self.training_valid[rid]:
                        self.segments[rid] += 1
                    self.training_valid[rid] = usable
                    if usable:
                        blend = self.room_data[rid].get("temperature_input", {})
                        self.samples[rid].append(Sample(now,self.room_data[rid]["temperature"],
                            self.outdoor,float(self.actual),self.segments[rid],sunlight=self.solar.features.get(rid,-1),
                            reference=blend.get("reference_c") if blend.get("method")=="adaptive" else None,
                            source_levels=self.heat_sources.features(rid)))
                if now-self.last_save >= 300:
                    self.last_save = now
                    self.save_later()
            if self.config["shadow"]:
                self.learning_status={r["id"]:"Shadow: learning paused without zone heat feedback" for r in self.plants}
            # Establishing/refining systems revisit their physical model hourly;
            # well tracked systems keep the lower-cost six-hour maintenance fit.
            fit_interval = 3600 if any(r["tuning_mode"] == "auto" and self.adaptation[r["id"]].step_limit > .1
                                      for r in self.plants) else 21600
            full_due=now-self.last_fit >= fit_interval
            early_due=now-self.last_early_fit >= 3600 and any(self.model(r["id"],now) is None for r in self.plants)
            if not self.config["shadow"] and not self.fitting and (full_due or early_due):
                if full_due:self.last_fit = now
                self.last_early_fit=now
                self.fitting=True
                # The executor receives immutable snapshots, never mutable HA state.
                self.hass.async_create_task(self.fit(full=full_due))
            self.notify()

    async def prepare_blending(self):
        """A one-time migration runs after startup, outside relay control."""
        for room in self.rooms:
            rid = room["id"]
            if rid not in self.replay_pairs or room["temperature_calculation"] != "adaptive":
                continue
            self.replay_pairs.discard(rid)
            recent = [s for s in self.samples[rid] if s.controlled and s.reference is None
                      and s.time >= self.last_tick - 8*86400]
            if len(recent) < 400:
                continue
            replayed, blend = await rebuild(self.hass, room["temperature_sensors"], recent,
                                           self.config["sensor_timeout_minutes"]*60)
            if self.closed or self.config["shadow"] or not replayed:
                continue
            # Preserve intervening observations, all other rooms and the original Average.
            history = self.samples[rid]
            self.samples[rid] = deque((replayed.get(s.time,s) for s in history),maxlen=history.maxlen)
            if blend and blend.last and 0 <= self.last_tick-blend.last <= 420:
                self.blends[rid] = blend
            elif blend and blend.last:
                self.blends[rid].restore(blend.save(), self.last_tick, room["temperature_sensors"])

    async def fit(self, full=True):
        try:
            if self.config["shadow"]:return
            if self.replay_pairs:
                await self.prepare_blending()
                if self.closed or self.config["shadow"]:return
            snapshots = {rid: [s if self.config['solar_enabled'] else replace(s,sunlight=-1)
                              for s in data if s.controlled] for rid, data in self.samples.items()}
            segments=dict(self.segments)
            for rid, data in snapshots.items():
                room=next(r for r in self.plants if r["id"]==rid)
                if self.trial_in_progress(rid):
                    continue
                adaptive = (room.get("temperature_calculation") == "adaptive"
                            and len(room.get("temperature_sensors", [])) > 1)
                if adaptive:
                    # Do not use readings from the old measurement method as
                    # evidence that blending works. Never bridge a missing interval.
                    data = [s for s in data if s.reference is not None and math.isfinite(s.reference)]
                elif rid != AVERAGE and len(room["temperature_sensors"]) > 1:
                    # Switching back to the unfiltered signal should also fit
                    # the original observations from the adaptive period.
                    data = [replace(s,temperature=s.reference) if s.reference is not None else s for s in data]
                source_gain = self.heat_sources.learned.get(rid)
                if source_gain and self.last_tick - source_gain.fitted_at >= MODEL_MAX_AGE:
                    source_gain = None
                if any(self.heat_sources.signature(rid)):
                    candidate = await self.hass.async_add_executor_job(learn_heat_gain, data, len(self.heat_sources.entities))
                    if self.closed or self.config["shadow"]:return
                    if self.segments[rid]!=segments[rid] or self.trial_in_progress(rid):continue
                    if candidate:
                        self.heat_sources.learned[rid] = source_gain = candidate
                previous = self.models.get(rid)
                applied = self.heat_sources.applied.get(rid)
                if previous and (applied[1] if applied and applied[0] == previous.fitted_at else None) != source_gain:
                    previous = None  # compare like-for-like corrected observations
                model, status = None, "Collecting full heat-loss model"
                if full and adaptive:
                    model,status,scores = await self.hass.async_add_executor_job(compare, data, previous, source_gain)
                    if self.closed or self.config["shadow"]:return
                    if self.segments[rid]!=segments[rid] or self.trial_in_progress(rid):continue
                    self.blend_scores[rid]=scores
                elif full:
                    args = (data, previous, source_gain) if source_gain else (data, previous)
                    model, status = await self.hass.async_add_executor_job(identify, *args)
                if self.closed or self.config["shadow"]:return
                # A trial can start while the executor is fitting the candidate.
                if self.segments[rid]!=segments[rid] or self.trial_in_progress(rid):continue
                if model:
                    self.models[rid]=model
                    if source_gain:
                        self.heat_sources.applied[rid] = (model.fitted_at, source_gain)
                    else:
                        self.heat_sources.applied.pop(rid, None)
                    self.learning_status[rid]=status
                elif self.model(rid,self.last_tick) is None:
                    args = (data, source_gain) if source_gain else (data,)
                    early,early_status=await self.hass.async_add_executor_job(identify_early,*args)
                    if self.closed or self.config["shadow"]:return
                    if self.segments[rid]!=segments[rid]:continue
                    if early:
                        self.early_models[rid]=early
                        early_status=("Early tuning applied · collecting full heat-loss model" if room["tuning_mode"]=="auto"
                                      else "Early recommendation available · manual gains unchanged")
                    self.learning_status[rid]=(status if full and not early and not status.startswith("Collecting")
                                               else early_status)
                elif full:self.learning_status[rid]=status
                fit_now = dt_util.utcnow().timestamp()
                accepted = self.model(rid, fit_now) or self.early_response(rid, fit_now)
                if accepted and room["tuning_mode"] == "auto" and data:
                    pid = self.pids[rid]
                    gains = self.adaptation[rid].adopt(accepted.gains(self.config["pwm_seconds"]),
                        (pid.kp, pid.ki, pid.kd), data[-1].time, fit_now, accepted.delay, self.config["pwm_seconds"])
                    if gains:
                        pid.tune(*gains, transfer_delay=self.transfer_delay(accepted.delay))
                    if self.model(rid, fit_now):
                        self.applied[rid] = accepted.fitted_at
                    else:
                        self.early_gains[rid] = (pid.kp, pid.ki, pid.kd)
            self.save_later()
            self.notify()
        finally:
            self.fitting=False

    def saved(self):
        samples = {rid: [] for rid in self.samples}
        heat_samples = {}
        for rid, history in self.samples.items():
            signature = self.heat_sources.signature(rid)
            levels = []
            for sample in history:
                row = asdict(sample)
                if row.get("reference") is None:
                    row.pop("reference", None)
                levels.append(tuple(round(level, 4) for level in row.pop("source_levels")))
                samples[rid].append(row)
            if any(signature) and any(levels):
                heat_samples[rid] = {"signature": signature, "levels": levels}
        return {"mode":self.mode,"control_signature":self.control_signature(),
                "blends":{rid:blend.save() for rid,blend in self.blends.items() if len(blend.values)>1},
                "occupancy":save_windows(self.rooms,self.occupancy,self.last_tick),
                "pid_memory":self.pid_memory_snapshot(),
                "preset": self.preset, "source": self.source, "comfort_temperature":self.comfort_temperature,
                "preset_storage_version":1,
                "boost_until":self.boost_until,
                "configured_comfort_temperature":self.config["comfort_temperature"],
                "manual_hold":{"temperature":self.manual_temperature,"preset":self.preset_hold,"until":self.manual_until},
                "vacation_temperature":self.vacation_temperature,
                "morning":self.morning.saved(),"arrival_corrections":self.arrivals.corrections,
                "models": {k:v.to_dict() for k,v in self.models.items()},
                "solar":self.solar.saved(),
                "heat_inputs": self.heat_sources.saved(),
                "heat_input_samples": heat_samples,
                "early_models": {k:asdict(v) for k,v in self.early_models.items()},
                "early_gains":self.early_gains,
                "adaptation": {rid: adaptive.saved() for rid, adaptive in self.adaptation.items()},
                "group_adaptation": {"members": list(self.group_adaptation_members), "state": self.group_adaptation.saved()},
                "samples": samples,
                "signatures": {r["id"]: self.signature(r) for r in self.plants}}

    @callback
    def save_later(self):
        self.store.async_delay_save(self.saved, 30)

    async def change(self, **changes):
        if ("manual_temperature" in changes or "vacation_temperature" in changes
                or changes.get("mode") == "heat" and self.mode != "heat"):
            self.control_request = True
        if changes.get("mode") == "off" or "preset" in changes:
            self.manual_temperature = None
            self.preset_hold = None
            self.manual_until = 0.0
        if "preset" in changes:
            if changes["preset"] != "vacation":
                self.vacation_temperature = None
            if self.preset == "vacation":
                self.last_schedule_refresh = 0.0
        for key, value in changes.items():
            setattr(self, key, value)
        if changes.get("mode")=="off":
            self.pending_pid_memory=None
            self.memory_restore_status="Cleared by Off"
        elif isinstance(self.pending_pid_memory,dict) and ("preset_hold" in changes or any(k in changes and changes[k]!=self.pending_pid_memory.get(k) for k in ("source","preset"))):
            self.pending_pid_memory=None
            self.memory_restore_status="Cleared by source or preset change"
        self.force_tick = True  # act immediately without inventing occupancy time
        if any(k in changes for k in ("mode", "preset", "manual_temperature", "manual_until", "vacation_temperature")):
            # Persist explicit Off/Heat immediately, including before an unexpected restart.
            try:
                await self.store.async_save(self.saved())
            finally:
                # A storage failure must never prevent an explicit Off reaching the relay.
                await self.tick()
        else:
            self.save_later()
            await self.tick()

    async def apply_entry_options(self, candidate):
        """Update settings in place when the same controller can still serve the entry."""
        changes = {key: value for key, value in candidate.items() if self.config.get(key) != value}
        if set(changes) - LIVE_OPTIONS:
            return False
        if changes:
            await self.configure(changes, persist=False)
        return True

    async def configure(self, values, room_id=None, *, persist=True):
        """Persist entity settings immediately, without unloading an active controller."""
        async with self.lock:
            candidate=deepcopy(self.config)
            if room_id:
                next(r for r in candidate["rooms"] if r["id"]==room_id).update(values)
            else:
                candidate.update(values)
            candidate=validate(candidate)
            if not room_id and "comfort_temperature" in values:
                self.comfort_temperature=candidate["comfort_temperature"]
                self.save_later()
            self.config=candidate
            self.rooms=candidate["rooms"]
            if not room_id and values.keys() & SCHEDULE_INPUTS:
                self.watch_inputs()
            if not room_id and "schedules" in values:
                self.last_schedule_refresh = 0
                self.schedule_cache.clear()
                self.schedule_status.clear()
            for room in self.rooms:
                plant=next(p for p in self.plants if p["id"]==room["id"])
                plant.update(room)
            self.plants[-1].update(tuning_mode=candidate["average_tuning_mode"],
                **{k:candidate["average_"+k] for k in ("kp","ki","kd")})
            for plant in self.plants:
                rid=plant["id"];model=self.model(rid,dt_util.utcnow().timestamp())
                gains=self.automatic_gains(plant,dt_util.utcnow().timestamp())
                pid=self.pids[rid]
                if gains != (pid.kp,pid.ki,pid.kd):
                    pid.tune(*gains)
                if model and plant["tuning_mode"]=="auto":self.applied[rid]=model.fitted_at
                else:self.applied.pop(rid,None)
            if persist:
                self.hass.config_entries.async_update_entry(self.entry,options=deepcopy(candidate))
            self.force_tick=True
        await self.tick()

    async def stop(self):
        async with self.lock:
            self.closed = True
            if self.unsub_inputs:
                self.unsub_inputs()
                self.unsub_inputs = None
            for unsub in self.unsubs:
                unsub()
            self.unsubs.clear()
            if not self.config["shadow"]:
                try:
                    await self.hass.services.async_call("switch", "turn_off",
                        {"entity_id": self.config["heater"]}, blocking=True)
                except HomeAssistantError:
                    _LOGGER.warning("Could not confirm heater off during unload")
            await self.store.async_save(self.saved())
