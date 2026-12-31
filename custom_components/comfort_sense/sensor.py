"""Control and learning diagnostics, accessible to dashboards and automations."""
from homeassistant.components.sensor import SensorEntity, SensorDeviceClass
from homeassistant.const import UnitOfTemperature
from homeassistant.const import EntityCategory
from homeassistant.core import callback
from homeassistant.util import dt as dt_util
from dataclasses import asdict
from datetime import datetime, timezone
from .scheduling import choose
from .const import AVERAGE, DOMAIN
from .entity import ComfortSenseEntity
from .tuning import TUNING_STATES, report


async def async_setup_entry(hass, entry, async_add_entities):
    runtime = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([Status(runtime), Duty(runtime), ActiveRoom(runtime), PIDTuning(runtime),
        ComfortDeadline(runtime), ComfortDeadline(runtime,start=True),
        *[RoomTemperature(runtime,r) for r in runtime.plants], *[RoomOccupancy(runtime,r) for r in runtime.rooms]])


class PIDTuning(ComfortSenseEntity, SensorEntity):
    """One automatically discovered diagnostic per thermostat; never changes PID."""
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = TUNING_STATES
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_translation_key = "pid_tuning_status"
    _attr_icon = "mdi:chart-bell-curve-cumulative"

    def __init__(self, runtime):
        super().__init__(runtime, "pid_tuning_status", "PID tuning status")
        self._report = {}

    async def async_added_to_hass(self):
        self.async_on_remove(self.runtime.subscribe(self._runtime_changed))
        await self.async_update()

    @callback
    def _runtime_changed(self):
        self.async_schedule_update_ha_state(True)

    async def async_update(self):
        r = self.runtime
        key, _, members = r.primary_controller()
        selected = members if key == "_group" else [key] if key else []
        snapshot = {
            "now": dt_util.utcnow().timestamp(),
            "temperature_unit": self.hass.config.units.temperature_unit,
            "plants": [dict(p) for p in r.plants],
            "samples": {rid: list(data) for rid, data in r.samples.items()},
            "models": {rid: asdict(model) for rid, model in r.models.items()},
            "early_models": {rid: asdict(model) for rid, model in getattr(r, "early_models", {}).items()},
            "early_applied": list(getattr(r, "early_gains", {})),
            "applied": dict(r.applied), "learning_status": dict(r.learning_status),
            "average_complete": r.room_data.get(AVERAGE, {}).get("complete_membership", False),
            "selected": selected, "active_source": r.active_source,
            "shadow": r.config["shadow"], "mode": r.mode,
            "actual": r.actual, "reason": r.reason,
            "outdoor_sensor": r.config["outdoor_sensor"], "outdoor": r.outdoor,
            "outdoor_compensation": dict(r.outdoor_compensation()),
            "adaptation": getattr(r, "adaptation_summary", lambda: {})(),
            "group_adaptation": getattr(r, "group_adaptation", None).summary() if getattr(r, "group_adaptation", None) else {},
            "controller": key,
        }
        # A 14-day buffer is too large to scan in HA's event loop.
        self._report = await self.hass.async_add_executor_job(report, snapshot)

    @property
    def native_value(self):
        return self._report.get("status")

    @property
    def extra_state_attributes(self):
        return {k: v for k, v in self._report.items() if k != "status"}


class ActiveRoom(ComfortSenseEntity, SensorEntity):
    """Actual control source, independent of the user's Auto/room selection."""
    def __init__(self,runtime): super().__init__(runtime,"active_room","Active room")

    @property
    def native_value(self): return self.runtime.active_source

    @property
    def extra_state_attributes(self):
        return {"selection":self.runtime.source,"reaction_time":self.runtime.config["reaction_time"],
                "occupancy_grouping_tolerance":self.runtime.config["occupancy_margin"],
                "minimum_occupancy_minutes":self.runtime.config["minimum_occupancy_minutes"],
                "members":[r["name"] for r in self.runtime.rooms if self.runtime.room_data.get(r["id"],{}).get("weight",0)>0]}


class RoomOccupancy(ComfortSenseEntity, SensorEntity):
    _attr_native_unit_of_measurement = "%"

    def __init__(self,runtime,room):
        self.room=room
        super().__init__(runtime,f"{room['id']}_occupancy",f"{room['name']} occupancy")

    @property
    def native_value(self): return round(self.runtime.room_data.get(self.room["id"],{}).get("occupancy",0)*100,1)

    @property
    def extra_state_attributes(self):
        r=self.runtime
        row=r.room_data.get(self.room["id"],{})
        return {"history_window_minutes":r.occupancy_window_minutes,
                "occupied_minutes":round(row.get("occupancy",0)*r.occupancy_window_minutes,2),
                "minimum_occupied_minutes":r.config["minimum_occupancy_minutes"],
                "minimum_occupancy_percent":round(r.minimum_occupancy_score*100,3),
                "eligible_for_auto":row.get("occupancy_eligible",False)}


class Status(ComfortSenseEntity, SensorEntity):
    def __init__(self, runtime): super().__init__(runtime, "status", "Control status")

    @property
    def native_value(self): return self.runtime.reason

    @property
    def extra_state_attributes(self):
        return {"shadow": self.runtime.config["shadow"], "learning": self.runtime.learning_status,
                "schedules":self.runtime.schedule_status,"room_protection":self.runtime.guard_data,
                "group_control":self.runtime.group_data,"ignored_alarms":self.runtime.morning.ignored}


class ComfortDeadline(ComfortSenseEntity, SensorEntity):
    _attr_device_class=SensorDeviceClass.TIMESTAMP

    def __init__(self,runtime,start=False):
        self.start=start
        super().__init__(runtime,"heating_start" if start else "ready_by",
                         "Estimated heating start" if start else "Ready by")

    def plan(self):
        plans=[plan for plan in self.runtime.schedule_plans if plan["preheat_enabled"]]
        selected=choose(plans)
        return min(selected or plans,key=lambda p:p["start"],default=None)

    @property
    def native_value(self):
        plan=self.plan()
        stamp=plan.get("estimated_start" if self.start else "start") if plan else None
        return datetime.fromtimestamp(stamp,timezone.utc) if stamp is not None else None

    @property
    def extra_state_attributes(self):
        plan=self.plan()
        return {"plan":plan,"thermostat_mode":self.runtime.mode,
                "morning_plan":self.runtime.morning_plan,
                "morning_status":self.runtime.morning.status,"ignored_alarms":self.runtime.morning.ignored,
                "alarm_window_start":self.runtime.config["alarm_window_start"],"alarm_window_end":self.runtime.config["alarm_window_end"],
                "last_arrival":self.runtime.arrivals.last_arrival}


class Duty(ComfortSenseEntity, SensorEntity):
    _attr_native_unit_of_measurement = "%"

    def __init__(self, runtime): super().__init__(runtime, "duty", "Heat demand")

    @property
    def native_value(self): return round(self.runtime.duty*100, 1)

    @property
    def extra_state_attributes(self):
        r=self.runtime
        return {"cycle_minutes":r.config["pwm_seconds"]/60,
                "nominal_on_minutes":round(r.duty*r.config["pwm_seconds"]/60,2),
                "temporary_baseline_percent":r.fallback.get("duty_percent",0),
                "falling_room_start":any(row.get("falling_room_start") for row in r.room_data.values()),
                "minimum_on_minutes":r.config["min_on_seconds"]/60,
                "minimum_off_minutes":r.config["min_off_seconds"]/60,
                "proposed_relay_on":r.proposed,"observed_relay_on":r.actual,
                "limiting_condition":r.limiting_condition(),"restart_memory":r.memory_restore_status,
                "shadow_mode":r.config["shadow"]}


class RoomTemperature(ComfortSenseEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS

    def __init__(self, runtime, room):
        self.room = room
        super().__init__(runtime, f"{room['id']}_temperature", f"{room['name']} temperature")

    @property
    def native_value(self): return self.runtime.room_data.get(self.room["id"], {}).get("temperature")

    @property
    def extra_state_attributes(self): return self.runtime.room_data.get(self.room["id"], {})
