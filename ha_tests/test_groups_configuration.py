"""Real HA checks for occupancy groups and live device Configuration controls."""
import pytest
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity import EntityCategory
from homeassistant.util.unit_system import US_CUSTOMARY_SYSTEM
from homeassistant.util import dt as dt_util
from custom_components.comfort_sense.learning import ThermalModel
from pytest_homeassistant_custom_component.common import MockConfigEntry

DOMAIN="comfort_sense"


async def setup(hass):
    hass.config.units=US_CUSTOMARY_SYSTEM
    hass.states.async_set("switch.heat","off")
    rooms=[]
    for rid,name,value in [("living","Living Room",68),("bed","Bedroom",72)]:
        hass.states.async_set("sensor."+rid,str(value),{"unit_of_measurement":"°F"})
        hass.states.async_set("binary_sensor."+rid,"on")
        rooms.append({"id":rid,"name":name,"temperature_sensors":["sensor."+rid],
            "occupancy_sensors":["binary_sensor."+rid],"tuning_mode":"manual","kp":0.2,"ki":0.000035,"kd":0})
    entry=MockConfigEntry(domain=DOMAIN,version=3,data={"name":"Test heat","heater":"switch.heat", "shadow":True,
        "rooms":rooms,"comfort_temperature":(70-32)/1.8})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry,hass.data[DOMAIN][entry.entry_id]


async def test_configuration_entities_live_persistence_units_and_no_unload(hass):
    entry,runtime=await setup(hass)
    await runtime.change(mode="heat")
    registry=er.async_get(hass)
    entities=er.async_entries_for_config_entry(registry,entry.entry_id)
    settings=[e for e in entities if "_config_" in e.unique_id]
    assert len(settings)==21
    assert all(e.entity_category==EntityCategory.CONFIG for e in settings)
    assert registry.async_get("select.test_heat_temperature_source").entity_category is None
    duration="number.test_heat_manual_hold_duration"
    assert float(hass.states.get(duration).state)==60
    assert hass.states.get(duration).attributes["unit_of_measurement"]=="min"
    await hass.services.async_call("number","set_value",{"entity_id":duration,"value":90},blocking=True)
    eid="number.test_heat_room_protection_buffer"
    assert hass.states.get(eid).attributes["unit_of_measurement"]=="°F"
    assert float(hass.states.get(eid).state)==pytest.approx(3.6)
    await hass.services.async_call("number","set_value",{"entity_id":eid,"value":4},blocking=True)
    await hass.services.async_call("number","set_value",{"entity_id":"number.test_heat_occupancy_grouping_tolerance","value":25},blocking=True)
    await hass.services.async_call("select","select_option",{"entity_id":"select.test_heat_occupancy_reaction_time","option":"Slow"},blocking=True)
    await hass.services.async_call("number","set_value",{"entity_id":"number.test_heat_temperature_preset_away","value":65},blocking=True)
    await hass.async_block_till_done()
    assert hass.data[DOMAIN][entry.entry_id] is runtime
    assert runtime.mode=="heat"
    assert runtime.config["room_buffer"]==pytest.approx(4/1.8)
    assert runtime.config["away_temperature"]==pytest.approx((65-32)/1.8)
    assert entry.options["occupancy_margin"]==25
    assert entry.options["reaction_time"]=="slow"
    assert runtime.config["manual_hold_minutes"]==90
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    restored=hass.data[DOMAIN][entry.entry_id]
    assert restored.config["reaction_time"]=="slow"
    assert restored.config["room_buffer"]==pytest.approx(4/1.8)
    assert restored.config["manual_hold_minutes"]==90


async def test_guest_switch_persists_and_changes_sleep_source_without_reload(hass):
    entry,runtime=await setup(hass)
    await runtime.configure({"sleep_room":"bed","guest_room":"living","sleep_temperature":21})
    await runtime.change(mode="heat",preset="sleep")
    await hass.async_block_till_done()
    switch="switch.test_heat_guest_mode"
    assert hass.states.get(switch).state=="off"
    assert runtime.active_source=="Bedroom"
    await hass.services.async_call("switch","turn_on",{"entity_id":switch},blocking=True)
    await hass.async_block_till_done()
    assert hass.data[DOMAIN][entry.entry_id] is runtime
    climate=hass.states.get("climate.test_heat_thermostat").attributes
    assert climate["preset_mode"]=="sleep"
    assert climate["guest_mode"] and climate["guest_mode_active"]
    assert climate["guest_room"]=="Living Room"
    assert climate["active_rooms"]==["Living Room","Bedroom"]
    assert climate["current_temperature"]==pytest.approx(70)
    assert entry.options["guest_mode"]
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(switch).state=="on"
    assert hass.states.get(switch).attributes["active"]
    await hass.services.async_call("switch","turn_off",{"entity_id":switch},blocking=True)
    await hass.async_block_till_done()
    assert not entry.options["guest_mode"]
    assert hass.states.get("climate.test_heat_thermostat").attributes["active_room"]=="Bedroom"


async def test_group_mean_single_target_and_room_protection(hass):
    entry,runtime=await setup(hass)
    for value in runtime.occupancy.values():value.moving_average(True,1800)
    await runtime.change(mode="heat")
    await hass.async_block_till_done()
    climate=hass.states.get("climate.test_heat_thermostat")
    assert climate.attributes["current_temperature"]==pytest.approx(70)
    assert climate.attributes["temperature"]==pytest.approx(70)
    assert climate.attributes["active_room"]=="Living Room + Bedroom"
    assert runtime.group_data["active"]
    assert runtime.duty==pytest.approx(0,abs=1e-9)
    hass.states.async_set("sensor.bed","76",{"unit_of_measurement":"°F"})
    await runtime.change(mode="heat")
    assert runtime.guard_data["bed"]["hot"]
    assert runtime.duty==0
    assert runtime.reason=="Warm room protection: Bedroom"
    assert runtime.config["shadow"]


async def test_configuration_manual_gains_do_not_change_auto_model_selection(hass):
    entry,runtime=await setup(hass)
    await runtime.change(mode="heat")
    await hass.services.async_call("number","set_value",{"entity_id":"number.test_heat_living_room_manual_kp","value":0.4},blocking=True)
    model=ThermalModel(1.8,0.06,0.15,1800,0.1,0.9,dt_util.utcnow().timestamp(),800)
    runtime.models["living"]=model
    await hass.services.async_call("select","select_option",{"entity_id":"select.test_heat_living_room_pid_tuning","option":"Automatic"},blocking=True)
    await hass.async_block_till_done()
    assert runtime.rooms[0]["kp"]==0.4
    assert runtime.rooms[0]["tuning_mode"]=="auto"
    assert runtime.pids["living"].kp==model.gains()[0]
    await hass.services.async_call("number","set_value",{"entity_id":"number.test_heat_living_room_manual_kp","value":0.5},blocking=True)
    assert runtime.pids["living"].kp==model.gains()[0]
    await hass.services.async_call("select","select_option",{"entity_id":"select.test_heat_living_room_pid_tuning","option":"Manual"},blocking=True)
    assert runtime.pids["living"].kp==0.5
    assert runtime.mode=="heat"


async def test_minimum_occupied_minutes_live_control_and_diagnostics(hass):
    entry,runtime=await setup(hass)
    now=dt_util.utcnow().timestamp()
    runtime.occupancy["living"].restore([(now-270,now,True)],now)
    runtime.occupancy["bed"].restore([],now)
    hass.states.async_set("binary_sensor.living","off")
    hass.states.async_set("binary_sensor.bed","off")
    await runtime.change(mode="heat")
    await hass.async_block_till_done()
    entity="number.test_heat_minimum_occupied_time"
    setting=hass.states.get(entity)
    assert float(setting.state)==5
    assert setting.attributes["unit_of_measurement"]=="min"
    assert setting.attributes["max"]==30
    sensor=hass.states.get("sensor.test_heat_living_room_occupancy")
    assert float(sensor.state)==pytest.approx(15,abs=.1)
    assert sensor.attributes["occupied_minutes"]==pytest.approx(4.5,abs=.01)
    assert not sensor.attributes["eligible_for_auto"]
    assert runtime.active_source=="Average"
    model=ThermalModel(1.8,.06,.15,1800,.1,.9,now,800)
    runtime.models["living"]=model
    await hass.services.async_call("number","set_value",{"entity_id":entity,"value":4},blocking=True)
    await hass.async_block_till_done()
    assert runtime.models["living"] is model
    assert float(hass.states.get("sensor.test_heat_living_room_occupancy").state)==pytest.approx(15,abs=.1)
    assert hass.data[DOMAIN][entry.entry_id] is runtime
    assert runtime.active_source=="Living Room"
    assert runtime.mode=="heat"
    assert entry.options["minimum_occupancy_minutes"]==4
    assert hass.states.get("sensor.test_heat_living_room_occupancy").attributes["eligible_for_auto"]
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.data[DOMAIN][entry.entry_id].config["minimum_occupancy_minutes"]==4
