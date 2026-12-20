"""Real HA setup, alarm flow, units, visibility and shared-plan arbitration."""
import sys
from types import SimpleNamespace

import pytest
from homeassistant.config_entries import SOURCE_USER
from homeassistant.helpers import entity_registry as er
from homeassistant.util.unit_system import US_CUSTOMARY_SYSTEM
from pytest_homeassistant_custom_component.common import MockConfigEntry

DOMAIN="comfort_sense"


def room():
    return {"id":"bed","name":"Bedroom","temperature_sensors":["sensor.bed"],"occupancy_sensors":[]}


async def setup(hass,freezer):
    freezer.move_to("2026-10-27 09:30:00+00:00")
    await hass.config.async_set_time_zone("America/New_York")
    hass.config.units=US_CUSTOMARY_SYSTEM
    hass.states.async_set("switch.heat","off")
    hass.states.async_set("sensor.bed","64",{"unit_of_measurement":"°F"})
    hass.states.async_set("sensor.alarm","2026-10-27T06:00:00-04:00",{"device_class":"timestamp"})
    entry=MockConfigEntry(domain=DOMAIN,version=4,data={"name":"Test heat","heater":"switch.heat","rooms":[room()]})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry,hass.data[DOMAIN][entry.entry_id]


async def test_scheduler_comfort_is_ready_by_live_start_and_follows_edits(hass, freezer, monkeypatch):
    _, runtime = await setup(hass, freezer)
    climate = "climate.test_heat_thermostat"
    schedule = {
        "entity_id": "switch.scheduler_morning",
        "enabled": True,
        "name": "Morning schedule",
        "next_entries": [1, 0],
        "timestamps": ["2026-10-28T00:00:00-04:00", "2026-10-27T06:00:00-04:00"],
        "timeslots": [{
            "actions": [{"entity_id": climate, "service": "climate.set_preset_mode",
                         "service_data": {"preset_mode": "sleep"}}],
        }, {
            "conditions": [{"entity_id": "input_boolean.home", "value": "on"}],
            "condition_type": "or",
            "actions": [{"entity_id": climate, "service": "climate.set_preset_mode",
                         "service_data": {"preset_mode": "comfort"}}],
        }],
    }
    hass.data["scheduler"] = {"coordinator": SimpleNamespace(async_get_schedules=lambda: [schedule])}
    monkeypatch.setitem(sys.modules, "custom_components.scheduler.actions", SimpleNamespace(
        validate_condition=lambda hass, condition: hass.states.is_state(
            condition["entity_id"], condition["value"])))
    hass.states.async_set(schedule["entity_id"], "on")
    hass.states.async_set("input_boolean.home", "on")
    runtime.config["morning_enabled"] = False
    runtime.comfort_temperature = 20
    await runtime.change(mode="heat", preset="sleep")
    ready_by = "sensor.test_heat_ready_by"
    assert hass.states.get(ready_by).state == "2026-10-27T10:00:00+00:00"
    assert runtime.reason == "Schedule preheat"
    assert runtime.target_temperature == 20
    runtime.config["sleep_temperature"] = 22
    await runtime.change()
    assert runtime.target_temperature == 22
    assert runtime.schedule_plans[0]["status"] == "starts_at_deadline"
    assert hass.states.get(ready_by).state == "unknown"
    runtime.config["sleep_temperature"] = 18

    schedule["timestamps"][1] = "2026-10-27T07:16:00-04:00"
    await runtime.change()
    assert hass.states.get(ready_by).state == "2026-10-27T11:16:00+00:00"
    assert runtime.schedule_plans[0]["name"] == "Morning schedule"

    hass.states.async_set("input_boolean.home", "off")
    await runtime.change()
    assert not runtime.schedule_plans
    hass.states.async_set("input_boolean.home", "on")
    hass.states.async_set(schedule["entity_id"], "off")
    await runtime.change()
    assert not runtime.schedule_plans
    hass.states.async_set(schedule["entity_id"], "triggered")
    await runtime.change()
    assert runtime.schedule_plans

    freezer.move_to("2026-10-27 11:16:00+00:00")
    hass.states.async_set("sensor.bed", "66", {"unit_of_measurement": "°F"})
    await runtime.change(preset="comfort")
    assert not runtime.schedule_plans
    assert runtime.target_origin == "Comfort preset"


async def test_scheduler_waits_for_complete_average_after_reload(hass, freezer):
    freezer.move_to("2026-10-27 09:30:00+00:00")
    await hass.config.async_set_time_zone("UTC")
    hass.states.async_set("switch.heat", "off")
    hass.states.async_set("sensor.bed", "18.5", {"unit_of_measurement": "°C"})
    hass.states.async_set("sensor.study", "19", {"unit_of_measurement": "°C"})
    study = {**room(), "name": "Study", "id": "study", "temperature_sensors": ["sensor.study"]}
    entry = MockConfigEntry(domain=DOMAIN, version=4, data={
        "name": "Test heat", "heater": "switch.heat", "rooms": [room(), study],
        "sleep_room": "bed", "sleep_temperature": 18, "comfort_temperature": 20,
        "morning_source": "Average", "shadow": True,
    })
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    await hass.data[DOMAIN][entry.entry_id].change(mode="heat", preset="sleep")
    schedule = {
        "entity_id": "switch.scheduler_morning", "enabled": True, "next_entries": [0],
        "timestamps": ["2026-10-27T10:00:00+00:00"],
        "timeslots": [{"actions": [{"entity_id": "climate.test_heat_thermostat",
                                    "service": "climate.set_preset_mode",
                                    "service_data": {"preset_mode": "comfort"}}]}],
    }
    hass.data["scheduler"] = {"coordinator": SimpleNamespace(async_get_schedules=lambda: [schedule])}
    hass.states.async_set(schedule["entity_id"], "on")
    hass.states.async_set("sensor.study", "unavailable")
    await hass.async_block_till_done()
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    runtime = hass.data[DOMAIN][entry.entry_id]
    ready = hass.states.get("sensor.test_heat_ready_by")
    assert ready.state == "2026-10-27T10:00:00+00:00"
    assert ready.attributes["plan"]["waiting_for"] == ["Study"]
    assert hass.states.get("sensor.test_heat_estimated_heating_start").state == "unknown"
    assert runtime.target_temperature == 18
    assert not runtime.preheat_latches
    freezer.move_to("2026-10-27 09:30:06+00:00")
    hass.states.async_set("sensor.study", "19", {"unit_of_measurement": "°C"})
    await hass.async_block_till_done()
    assert runtime.reason == "Schedule preheat"
    assert runtime.target_temperature == 20
    assert runtime.preheat_latches
    assert hass.states.get("sensor.test_heat_estimated_heating_start").state != "unknown"


async def test_defaults_hidden_manual_global_buffer_and_reveal_persists(hass,freezer):
    entry,runtime=await setup(hass,freezer)
    assert runtime.rooms[0]["tuning_mode"]==runtime.config["average_tuning_mode"]=="auto"
    registry=er.async_get(hass)
    manual=[e for e in er.async_entries_for_config_entry(registry,entry.entry_id)
            if e.unique_id.endswith(("_kp","_ki","_kd"))]
    assert len(manual)==6
    assert all(e.hidden_by==er.RegistryEntryHider.INTEGRATION and e.disabled_by is None for e in manual)
    assert hass.states.get("number.test_heat_room_protection_buffer").attributes["unit_of_measurement"]=="°F"
    assert hass.states.get("number.test_heat_bedroom_warm_buffer") is None
    registry.async_update_entity(manual[0].entity_id,hidden_by=None)
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert registry.async_get(manual[0].entity_id).hidden_by is None


async def test_morning_flow_fahrenheit_owner_preheat_and_hold(hass,freezer):
    entry,runtime=await setup(hass,freezer)
    flow=await hass.config_entries.options.async_init(entry.entry_id)
    flow=await hass.config_entries.options.async_configure(flow["flow_id"],{"next_step_id":"schedules"})
    flow=await hass.config_entries.options.async_configure(flow["flow_id"],{"action":"morning"})
    assert flow["step_id"]=="morning"
    flow=await hass.config_entries.options.async_configure(flow["flow_id"],{
        "morning_enabled":True,"alarm_sensors":["sensor.alarm"],"morning_target":68,
        "morning_source":"bed","morning_duration":60})
    assert flow["step_id"]=="schedules"
    flow=await hass.config_entries.options.async_configure(flow["flow_id"],{"action":"alarm_owner"})
    hass.states.async_set("person.matt","home")
    flow=await hass.config_entries.options.async_configure(flow["flow_id"],{"alarm_sensor":"sensor.alarm","person":"person.matt"})
    flow=await hass.config_entries.options.async_configure(flow["flow_id"],{"action":"finish"})
    flow=await hass.config_entries.options.async_configure(flow["flow_id"],{})
    assert flow["type"]=="create_entry"
    await hass.async_block_till_done()
    runtime=hass.data[DOMAIN][entry.entry_id]
    assert runtime.config["morning_target"]==pytest.approx(20)
    await runtime.change(mode="heat", preset="sleep")
    assert runtime.reason=="Schedule preheat"
    assert runtime.target_temperature==pytest.approx(20)
    assert hass.states.get("sensor.test_heat_ready_by").state=="2026-10-27T10:00:00+00:00"
    assert hass.states.get("sensor.test_heat_estimated_heating_start").state not in ("unknown","unavailable")
    freezer.move_to("2026-10-27 10:00:30+00:00")
    hass.states.async_set("sensor.alarm","2026-10-28T06:00:00-04:00",{"device_class":"timestamp"})
    await runtime.change(mode="heat")
    assert runtime.reason=="Scheduled comfort"
    assert runtime.target_temperature==pytest.approx(20)
    freezer.move_to("2026-10-27 11:00:30+00:00")
    await runtime.change(mode="heat")
    assert runtime.target_temperature==runtime.config["sleep_temperature"]


async def test_bad_alarm_input_shows_error_and_owner_away_excludes_phone(hass,freezer):
    entry,runtime=await setup(hass,freezer)
    flow=await hass.config_entries.options.async_init(entry.entry_id)
    flow=await hass.config_entries.options.async_configure(flow["flow_id"],{"next_step_id":"schedules"})
    flow=await hass.config_entries.options.async_configure(flow["flow_id"],{"action":"morning"})
    flow=await hass.config_entries.options.async_configure(flow["flow_id"],{
        "morning_enabled":True,"alarm_sensors":["sensor.bed"],"morning_target":68,
        "morning_source":"Average","morning_duration":60})
    assert flow["errors"]["base"]=="invalid_morning"
    runtime.config.update(morning_enabled=True,alarm_sensors=["sensor.alarm"],alarm_owners={"sensor.alarm":"person.matt"})
    hass.states.async_set("person.matt","not_home")
    await runtime.change(mode="heat")
    assert not runtime.schedule_plans


async def test_room_at_target_keeps_deadline_but_has_no_false_heating_start(hass,freezer):
    entry,runtime=await setup(hass,freezer)
    runtime.config.update(morning_enabled=True,alarm_sensors=['sensor.alarm'],morning_source='bed',morning_target=20)
    hass.states.async_set('sensor.bed','69.1',{'unit_of_measurement':'°F'})
    await runtime.change(mode='heat',preset='sleep')
    await hass.async_block_till_done()
    assert runtime.schedule_plans[0]['status']=='at_target'
    assert runtime.schedule_plans[0]['estimated_start'] is None
    assert hass.states.get('sensor.test_heat_ready_by').state=='2026-10-27T10:00:00+00:00'
    assert hass.states.get('sensor.test_heat_estimated_heating_start').state=='unknown'
    attrs=hass.states.get('climate.test_heat_thermostat').attributes
    assert attrs['morning_plan']['source_name']=='Bedroom'
    assert not attrs['morning_plan']['heat_needed']


async def test_average_fallback_preheat_starts_before_alarm_and_publishes_its_plan(hass,freezer):
    entry,runtime=await setup(hass,freezer)
    runtime.config.update(morning_enabled=True,alarm_sensors=['sensor.alarm'],morning_source='Average',morning_target=20)
    hass.states.async_set('sensor.bed','67.6',{'unit_of_measurement':'°F'})
    await runtime.change(mode='heat',preset='sleep')
    await hass.async_block_till_done()
    assert runtime.reason=='Schedule preheat'
    assert runtime.current_temperature<runtime.target_temperature
    assert runtime.duty==1
    assert runtime.morning_plan['source']=='Average'
    assert runtime.morning_plan['selected']
    assert runtime.morning_plan['estimated_start']<runtime.morning_plan['start']
    assert runtime.morning_plan['status']=='shadow'


async def test_new_room_flow_defaults_automatic_without_manual_page(hass,freezer):
    await setup(hass,freezer)
    hass.states.async_set("switch.other","off")
    flow=await hass.config_entries.flow.async_init(DOMAIN,context={"source":SOURCE_USER})
    flow=await hass.config_entries.flow.async_configure(flow["flow_id"],{"name":"New","heater":"switch.other","shadow":True})
    flow=await hass.config_entries.flow.async_configure(flow["flow_id"],{"action":"add"})
    flow=await hass.config_entries.flow.async_configure(flow["flow_id"],{"name":"Bedroom","temperature_sensors":["sensor.bed"]})
    assert flow["step_id"]=="manage"
    flow=await hass.config_entries.flow.async_configure(flow["flow_id"],{"action":"finish"})
    flow=await hass.config_entries.flow.async_configure(flow["flow_id"],{})
    assert flow["data"]["rooms"][0]["tuning_mode"]=="auto"
    assert flow["data"]["average_tuning_mode"]=="auto"
    await hass.async_block_till_done()


async def test_wake_window_options_validate_and_persist(hass,freezer):
    entry,runtime=await setup(hass,freezer)
    flow=await hass.config_entries.options.async_init(entry.entry_id)
    flow=await hass.config_entries.options.async_configure(flow["flow_id"],{"next_step_id":"schedules"})
    flow=await hass.config_entries.options.async_configure(flow["flow_id"],{"action":"alarm_window"})
    assert flow["step_id"]=="alarm_window"
    flow=await hass.config_entries.options.async_configure(flow["flow_id"],{"alarm_window_start":"04:00:00","alarm_window_end":"04:00:00"})
    assert flow["errors"]["base"]=="invalid_alarm_window"
    flow=await hass.config_entries.options.async_configure(flow["flow_id"],{"alarm_window_start":"04:00:00","alarm_window_end":"10:00:00"})
    assert flow["step_id"]=="schedules"
    flow=await hass.config_entries.options.async_configure(flow["flow_id"],{"action":"finish"})
    flow=await hass.config_entries.options.async_configure(flow["flow_id"],{})
    assert flow["type"]=="create_entry"
    await hass.async_block_till_done()
    assert entry.options["alarm_window_start"]=="04:00:00"
    assert entry.options["alarm_window_end"]=="10:00:00"


async def test_samsung_sleep_end_clears_preheat_and_allows_real_alarm(hass,freezer):
    _,runtime=await setup(hass,freezer)
    attrs={"device_class":"timestamp","Package":"com.sec.android.app.clockpackage"}
    runtime.config.update(morning_enabled=True,alarm_sensors=["sensor.alarm"],morning_target=20)
    await runtime.change(mode="heat",preset="sleep")
    assert runtime.preheat_latches
    hass.states.async_set("sensor.alarm","2026-10-27T10:00:03+00:00",attrs)
    await runtime.change()
    await hass.async_block_till_done()
    assert not runtime.schedule_plans
    assert not runtime.morning_plan
    assert not runtime.preheat_latches
    assert runtime.target_temperature==runtime.config["sleep_temperature"]
    ready=hass.states.get("sensor.test_heat_ready_by")
    assert ready.state=="unknown"
    ignored=ready.attributes["ignored_alarms"]["sensor.alarm"]
    assert "Samsung Sleep mode" in ignored["reason"]
    assert ignored["local_time"]=="2026-10-27T06:00:03-04:00"
    freezer.move_to("2026-10-27 10:00:04+00:00")
    hass.states.async_set("sensor.alarm","2026-10-27T10:30:00+00:00",attrs)
    await runtime.change()
    await hass.async_block_till_done()
    ready=hass.states.get("sensor.test_heat_ready_by")
    assert ready.state=="2026-10-27T10:30:00+00:00"
    assert not ready.attributes["ignored_alarms"]
    assert runtime.reason=="Schedule preheat"


async def test_bedtime_from_samsung_clock_is_rejected_in_ha_local_time(hass,freezer):
    entry,runtime=await setup(hass,freezer)
    hass.states.async_set("sensor.alarm","2026-10-27T23:30:03-04:00",{"device_class":"timestamp","Package":"com.sec.android.app.clockpackage"})
    runtime.config.update(morning_enabled=True,alarm_sensors=["sensor.alarm"])
    await runtime.change(mode="heat")
    await hass.async_block_till_done()
    assert not runtime.schedule_plans
    assert not runtime.preheat_latches
    assert runtime.target_temperature==21
    assert "03:00" in runtime.schedule_status["morning_alarm"]
    state=hass.states.get("sensor.test_heat_control_status")
    assert state.attributes["ignored_alarms"]["sensor.alarm"]["reason"]=="Outside wake-up window"
