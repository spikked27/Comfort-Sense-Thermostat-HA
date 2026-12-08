"""Live configuration controls, one protection buffer and optional manual gains."""
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity import EntityCategory
from homeassistant.components.number import NumberDeviceClass, NumberEntity, NumberMode
from homeassistant.const import UnitOfTemperature
from homeassistant.exceptions import ServiceValidationError
from .const import DOMAIN
from .entity import ComfortSenseEntity
from .units import display_rate, native_rate


async def async_setup_entry(hass, entry, async_add_entities):
    registry = er.async_get(hass)
    for entity in er.async_entries_for_config_entry(registry, entry.entry_id):
        if entity.domain == "number" and entity.platform == "comfort_sense" and entity.unique_id.endswith(("_target","_hot_buffer","_cold_buffer")):
            registry.async_remove(entity.entity_id)
    runtime=hass.data[DOMAIN][entry.entry_id]
    entities=[SettingNumber(runtime,"minimum_occupancy_minutes","Minimum occupied time",0,60,0.5,"min"),
              SettingNumber(runtime,"occupancy_margin","Occupancy grouping tolerance",0,100,1,"%")]
    entities.append(SettingNumber(runtime,"room_buffer","Room protection buffer",0,10,0.1,delta=True))
    entities.append(SettingNumber(runtime,"manual_hold_minutes","Manual hold duration",1,1440,1,"min"))
    for preset in ("comfort","away","sleep","boost"):
        entities.append(SettingNumber(runtime,preset+"_temperature","Temperature Preset "+preset.title(),5,27,0.1,temperature=True))
    for key,low,high,step in [("kp",0,2,0.01),("ki",0,0.001,0.000001),("kd",0,3600,1)]:
        entities.append(SettingNumber(runtime,"average_"+key,"Average manual "+key.upper(),low,high,step))
    for room in runtime.rooms:
        for key,low,high,step in [("kp",0,2,0.01),("ki",0,0.001,0.000001),("kd",0,3600,1)]:
            entities.append(SettingNumber(runtime,key,room["name"]+" manual "+key.upper(),low,high,step,room_id=room["id"]))
    async_add_entities(entities)


class SettingNumber(ComfortSenseEntity, NumberEntity):
    _attr_entity_category=EntityCategory.CONFIG
    _attr_mode=NumberMode.BOX

    def __init__(self,runtime,key,label,low,high,step,unit=None,room_id=None,delta=False,temperature=False):
        self.key,self.room_id,self.delta,self.temperature=key,room_id,delta,temperature
        self.low,self.high=low,high
        self._attr_entity_registry_visible_default=key not in ("kp","ki","kd","average_kp","average_ki","average_kd")
        super().__init__(runtime,f"config_{room_id+'_' if room_id else ''}{key}",label)
        if key=="minimum_occupancy_minutes":self._attr_icon="mdi:account-clock-outline"
        self._attr_native_step=step
        self._attr_native_unit_of_measurement=unit
        if temperature:
            self._attr_device_class=NumberDeviceClass.TEMPERATURE
            self._attr_native_unit_of_measurement=UnitOfTemperature.CELSIUS

    @property
    def unit(self):return str(self.runtime.hass.config.units.temperature_unit)

    @property
    def native_unit_of_measurement(self):
        return self.unit if self.delta else self._attr_native_unit_of_measurement

    @property
    def native_min_value(self):return display_rate(self.low,self.unit) if self.delta else self.low

    @property
    def native_max_value(self):
        high=min(self.high,self.runtime.config["max_temperature"]-0.1) if self.temperature else self.high
        if self.key=="minimum_occupancy_minutes":high=min(high,self.runtime.occupancy_window_minutes)
        return display_rate(high,self.unit) if self.delta else high

    @property
    def native_value(self):
        config=next(r for r in self.runtime.rooms if r["id"]==self.room_id) if self.room_id else self.runtime.config
        value=self.runtime.comfort_temperature if self.key=="comfort_temperature" else config[self.key]
        return display_rate(value,self.unit) if self.delta else value

    @property
    def extra_state_attributes(self):
        if self.key!="minimum_occupancy_minutes":return {}
        return {"history_window_minutes":self.runtime.occupancy_window_minutes,
                "equivalent_percent":round(self.runtime.minimum_occupancy_score*100,3)}

    async def async_set_native_value(self,value):
        try:
            await self.runtime.configure({self.key:native_rate(value,self.unit) if self.delta else value},self.room_id)
        except (ValueError,TypeError) as err:
            raise ServiceValidationError(str(err)) from err
