"""Native climate control and preset actions."""
from homeassistant.components.climate import ClimateEntity, ClimateEntityFeature, HVACAction, HVACMode
from homeassistant.const import UnitOfTemperature
from homeassistant.exceptions import ServiceValidationError
from homeassistant.util import dt as dt_util
from .const import DOMAIN, PRESETS
from .entity import ComfortSenseEntity


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([ComfortSenseClimate(hass.data[DOMAIN][entry.entry_id])])


class ComfortSenseClimate(ComfortSenseEntity, ClimateEntity):
    _attr_hvac_modes = [HVACMode.OFF, HVACMode.HEAT]
    _attr_preset_modes = [*PRESETS, "vacation", "manual"]
    _attr_supported_features = (ClimateEntityFeature.TARGET_TEMPERATURE | ClimateEntityFeature.PRESET_MODE
                                | ClimateEntityFeature.TURN_ON | ClimateEntityFeature.TURN_OFF)
    _attr_native_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_min_temp = 5.0
    _attr_target_temperature_step = 0.1
    _attr_precision = 0.1

    def __init__(self, runtime):
        super().__init__(runtime, "climate", "Thermostat")

    @property
    def hvac_mode(self): return HVACMode(self.runtime.mode)

    @property
    def hvac_action(self):
        if self.runtime.mode == "off": return HVACAction.OFF
        if self.runtime.config["shadow"] or self.runtime.actual is None: return None
        return HVACAction.HEATING if self.runtime.actual else HVACAction.IDLE

    @property
    def preset_mode(self): return "manual" if self.runtime.manual_active() else self.runtime.selected_preset()

    @property
    def current_temperature(self): return self.runtime.current_temperature

    @property
    def native_current_temperature(self): return self.runtime.current_temperature

    @property
    def target_temperature(self): return self.runtime.target_temperature

    @property
    def native_target_temperature(self): return self.runtime.target_temperature

    @property
    def max_temp(self): return min(27.0, self.runtime.config["max_temperature"] - 0.1)

    @property
    def extra_state_attributes(self):
        r = self.runtime
        holding = r.hold_active()
        boost_until = r.manual_until if r.preset_hold == "boost" and holding else r.boost_until
        return {"shadow_mode": r.config["shadow"], "control_reason": r.reason,
                "target_origin":r.target_origin,
                "guest_mode":r.config["guest_mode"],"guest_mode_active":r.guest_active,
                "guest_room":next((room["name"] for room in r.rooms if room["id"]==r.config["guest_room"]),None),
                "active_room":r.active_source,"reaction_time":r.config["reaction_time"],
                "occupancy_window_minutes":r.occupancy_window_minutes,
                "minimum_occupancy_minutes":r.config["minimum_occupancy_minutes"],
                "minimum_occupancy_percent":round(r.minimum_occupancy_score*100,3),
                "active_rooms":[room["name"] for room in r.rooms if r.room_data.get(room["id"],{}).get("weight",0)>0],
                "group_control":r.group_data,"room_protection":r.guard_data,
                "requested_duty_percent": round(r.duty*100, 1), "proposed_relay_on": r.proposed,
                "observed_relay_on": r.actual, "rooms": r.room_data,
                "outdoor_temperature":r.outdoor,"outdoor_temperature_unit":"°C",
                "outdoor_compensation":r.outdoor_compensation(),
                "solar_gain":r.solar_summary(),
                "heat_sources":r.heat_sources.summary() if r.config["heat_sources"] else {},
                "schedules": r.schedule_plans,"schedule_status":r.schedule_status,
                "morning_plan":r.morning_plan,
                "controller_temperature_unit":"°C",
                "manual_hold_until":dt_util.utc_from_timestamp(r.manual_until).isoformat() if holding else None,
                "manual_hold_resume_preset":r.preset if holding else None,
                "boost_until": dt_util.utc_from_timestamp(boost_until).isoformat() if r.selected_preset() == "boost" else None}

    def _vacation_locked(self):
        context = self._context
        return self.runtime.preset == "vacation" and not (context and context.user_id and context.parent_id is None)

    async def async_set_hvac_mode(self, hvac_mode):
        if hvac_mode not in self.hvac_modes:
            raise ServiceValidationError("Only heat and off are supported")
        await self.runtime.change(mode=str(hvac_mode))

    async def async_turn_on(self): await self.runtime.change(mode="heat")

    async def async_turn_off(self): await self.runtime.change(mode="off")

    async def async_set_preset_mode(self, preset_mode):
        if preset_mode not in self.preset_modes:
            raise ServiceValidationError("Unknown preset")
        if self._vacation_locked():
            return
        if preset_mode == "manual":
            resume = "comfort" if self.runtime.preset == "vacation" else None
            await self.runtime.start_manual_hold(self.runtime.target_temperature or self.runtime.comfort_temperature, resume_preset=resume)
            return
        await self.runtime.select_preset(preset_mode)

    async def async_set_temperature(self, **kwargs):
        temperature = kwargs.get("temperature")
        if temperature is None or not self.min_temp <= temperature <= self.max_temp:
            raise ServiceValidationError("Target outside supported range")
        if self._vacation_locked():
            return
        if self.runtime.preset == "vacation":
            await self.runtime.change(vacation_temperature=temperature)
        else:
            await self.runtime.start_manual_hold(temperature)
