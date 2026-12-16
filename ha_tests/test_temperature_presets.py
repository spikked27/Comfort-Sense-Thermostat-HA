"""Preset configuration names, bidirectional Comfort updates and persistence."""
from datetime import datetime, timezone

import pytest
from homeassistant.core import Context
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_component import DATA_INSTANCES
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
from homeassistant.util.unit_system import US_CUSTOMARY_SYSTEM
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed

DOMAIN="comfort_sense"


async def setup(hass, **settings):
    hass.config.units=US_CUSTOMARY_SYSTEM
    hass.states.async_set("switch.heat","off")
    hass.states.async_set("sensor.room","68",{"unit_of_measurement":"°F"})
    entry=MockConfigEntry(domain=DOMAIN,version=4,data={"name":"Test heat","heater":"switch.heat",
        "rooms":[{"id":"room","name":"Room","temperature_sensors":["sensor.room"],"occupancy_sensors":[]}], **settings})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry,hass.data[DOMAIN][entry.entry_id]


async def test_saved_comfort_stays_unchanged_during_dial_hold_and_restart(hass):
    entry,runtime=await setup(hass)
    registry=er.async_get(hass)
    for preset in ("comfort","away","sleep","boost"):
        eid="number.test_heat_temperature_preset_"+preset
        entity=registry.async_get(eid)
        assert entity.entity_category==EntityCategory.CONFIG
        assert entity.original_name=="Temperature Preset "+preset.title()
    comfort="number.test_heat_temperature_preset_comfort"
    climate="climate.test_heat_thermostat"
    await runtime.change(mode="heat",preset="away")
    await hass.services.async_call("number","set_value",{"entity_id":comfort,"value":72},blocking=True)
    await hass.async_block_till_done()
    assert runtime.preset=="away"
    assert runtime.target_temperature==18
    assert runtime.comfort_temperature==pytest.approx((72-32)/1.8)
    assert float(hass.states.get(comfort).state)==pytest.approx(72)
    await hass.services.async_call("climate","set_preset_mode",{"entity_id":climate,"preset_mode":"comfort"},blocking=True)
    assert runtime.target_temperature==pytest.approx((72-32)/1.8)
    await hass.services.async_call("climate","set_temperature",{"entity_id":climate,"temperature":70},blocking=True)
    await hass.async_block_till_done()
    assert float(hass.states.get(comfort).state)==pytest.approx(72)
    assert hass.states.get(climate).attributes["preset_mode"]=="manual"
    deadline=hass.states.get(climate).attributes["manual_hold_until"]
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert float(hass.states.get(comfort).state)==pytest.approx(72)
    assert hass.states.get(climate).attributes["preset_mode"]=="manual"
    assert hass.states.get(climate).attributes["temperature"]==pytest.approx(70)
    assert hass.states.get(climate).attributes["manual_hold_until"]==deadline
    assert hass.data[DOMAIN][entry.entry_id].mode=="heat"
    await hass.services.async_call("climate","set_preset_mode",{"entity_id":climate,"preset_mode":"comfort"},blocking=True)
    assert hass.states.get(climate).attributes["temperature"]==pytest.approx(72)
    assert hass.states.get(climate).attributes["manual_hold_until"] is None


@pytest.mark.parametrize("preset", ["comfort", "away", "sleep", "boost"])
@pytest.mark.parametrize("direct", [True, False])
async def test_each_preset_starts_the_same_hold_while_away(hass, freezer, hass_admin_user, preset, direct):
    hass.states.async_set("zone.home", "0")
    _, runtime = await setup(hass, home_sensor="zone.home", away_delay_minutes=0, boost_minutes=30,
                             comfort_temperature=21, sleep_temperature=17, away_temperature=18, boost_temperature=22)
    climate = "climate.test_heat_thermostat"
    context = Context(user_id=hass_admin_user.id) if direct else Context(parent_id="automation")
    await runtime.change(mode="heat")
    assert runtime.target_origin == "Away · home presence"

    await hass.services.async_call("climate", "set_preset_mode", {"entity_id": climate, "preset_mode": preset},
                                   blocking=True, context=context)
    attrs = hass.states.get(climate).attributes
    assert attrs["preset_mode"] == preset
    assert runtime.target_temperature == pytest.approx(runtime.config[f"{preset}_temperature"])
    assert runtime.target_origin == f"{preset.title()} hold"
    assert runtime.manual_until == pytest.approx(dt_util.utcnow().timestamp() + 3600)
    assert attrs["manual_hold_until"] is not None

    freezer.tick(3601)
    runtime.force_tick = True
    await runtime.tick()
    assert not runtime.hold_active()
    assert runtime.target_origin == "Away · home presence"
    assert runtime.target_temperature == runtime.config["away_temperature"]


async def test_latest_preset_replaces_previous_hold_and_survives_reload(hass, freezer):
    hass.states.async_set("zone.home", "0")
    entry, runtime = await setup(hass, home_sensor="zone.home", away_delay_minutes=0, manual_hold_minutes=45)
    climate = "climate.test_heat_thermostat"
    for preset in ("boost", "away"):
        await hass.services.async_call("climate", "set_preset_mode", {"entity_id": climate, "preset_mode": preset},
                                       blocking=True)
        assert runtime.target_origin == f"{preset.title()} hold"
        assert hass.states.get(climate).attributes["preset_mode"] == preset
        freezer.tick(2)
    deadline = hass.states.get(climate).attributes["manual_hold_until"]
    assert runtime.manual_until == pytest.approx(dt_util.utcnow().timestamp() + 45 * 60 - 2)
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    attrs = hass.states.get(climate).attributes
    assert attrs["preset_mode"] == "away"
    assert attrs["manual_hold_until"] == deadline
    assert attrs["target_origin"] == "Away hold"


async def test_vacation_holds_target_through_presence_schedules_and_reload(hass, freezer, hass_admin_user):
    freezer.move_to("2026-10-11 06:30:00+00:00")
    await hass.config.async_set_time_zone("UTC")
    assert await async_setup_component(hass, "schedule", {"schedule": {"morning": {
        "name": "Morning", "sunday": [{"from": "07:00:00", "to": "10:00:00"}],
    }}})
    await hass.async_block_till_done()
    hass.states.async_set("zone.home", "0")
    hass.states.async_set("sensor.alarm", "2026-10-11T07:15:00+00:00", {"device_class": "timestamp"})
    climate = "climate.test_heat_thermostat"
    user_context = Context(user_id=hass_admin_user.id)
    automation = Context(user_id=hass_admin_user.id, parent_id="automation")

    async def set_preset(preset, context):
        await hass.services.async_call("climate", "set_preset_mode", {"entity_id": climate, "preset_mode": preset},
                                       blocking=True, context=context)

    async def set_temp(temperature, context):
        await hass.services.async_call("climate", "set_temperature", {"entity_id": climate, "temperature": temperature},
                                       blocking=True, context=context)

    try:
        entry, runtime = await setup(
            hass, home_sensor="zone.home", away_delay_minutes=0,
            morning_enabled=True, alarm_sensors=["sensor.alarm"], morning_source="Average", morning_target=22,
            schedules=[{"id": "morning", "name": "Morning", "entity_id": "schedule.morning",
                        "source": "Average", "target": 23, "preheat": True, "priority": 0,
                        "data_temperature_unit": "°C"}],
        )
        await runtime.change(mode="heat")
        starting_target = runtime.target_temperature
        assert runtime.morning_plan is not None
        await set_preset("vacation", user_context)
        assert runtime.target_temperature == pytest.approx(starting_target)
        await set_temp(62, user_context)
        hass.states.async_set("zone.home", "1")
        await hass.async_block_till_done()
        for preset in ("away", "boost", "comfort", "manual"):
            await set_preset(preset, automation)
        await set_temp(74, automation)
        freezer.move_to("2026-10-11 08:30:00+00:00")
        async_fire_time_changed(hass, datetime(2026, 10, 11, 8, 30, tzinfo=timezone.utc))
        await hass.async_block_till_done()
        assert await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done()
        runtime = hass.data[DOMAIN][entry.entry_id]
        attrs = hass.states.get(climate).attributes
        assert runtime.mode == "heat"
        assert attrs["preset_mode"] == "vacation"
        assert attrs["temperature"] == pytest.approx(62)
        assert attrs["manual_hold_until"] is None
        assert attrs["morning_plan"] is None
        assert attrs["schedules"] == []
        assert runtime.absent_since is None
        assert runtime.schedule_status["morning"] == "Paused for Vacation"
        assert runtime.schedule_status["morning_alarm"] == "Paused for Vacation"

        await set_preset("comfort", user_context)
        assert runtime.target_temperature == pytest.approx(23)
        assert runtime.schedule_status["morning"] == "Connected"
        assert hass.states.get(climate).attributes["preset_mode"] == "comfort"
    finally:
        await hass.data[DATA_INSTANCES]["schedule"].async_remove_entity("schedule.morning")
        await hass.async_block_till_done()


@pytest.mark.parametrize("preset",["comfort","away","sleep","boost"])
async def test_dial_hold_keeps_each_saved_preset_and_expires(hass,freezer,preset):
    _,runtime=await setup(hass)
    climate="climate.test_heat_thermostat"
    await hass.services.async_call("climate","set_preset_mode",{"entity_id":climate,"preset_mode":preset},blocking=True)
    before={p:runtime.config[p+"_temperature"]for p in ("comfort","away","sleep","boost")}
    await hass.services.async_call("climate","set_temperature",{"entity_id":climate,"temperature":72},blocking=True)
    assert runtime.manual_active()
    assert runtime.preset==preset
    assert runtime.config["manual_hold_minutes"]==60
    assert hass.states.get(climate).attributes["preset_mode"]=="manual"
    assert hass.states.get(climate).attributes["temperature"]==pytest.approx(72)
    assert {p:runtime.config[p+"_temperature"]for p in before}==before
    freezer.tick(3601)
    runtime.force_tick=True
    await runtime.tick()
    assert not runtime.manual_active()
    assert hass.states.get(climate).attributes["preset_mode"]==("comfort" if preset=="boost" else preset)
    assert runtime.mode=="off"  # changing temperature never switches an Off thermostat on


async def test_upgraded_preset_entity_ids_remain_stable(hass):
    registry=er.async_get(hass)
    # Seed an existing install's registry name and entity ID.
    entry=MockConfigEntry(domain=DOMAIN,version=4,data={"name":"Test heat","heater":"switch.heat",
        "rooms":[{"id":"room","name":"Room","temperature_sensors":["sensor.room"],"occupancy_sensors":[]}]})
    entry.add_to_hass(hass)
    previous=registry.async_get_or_create("number",DOMAIN,entry.entry_id+"_config_away_temperature",
        suggested_object_id="test_heat_away_temperature",config_entry=entry,original_name="Away temperature")
    hass.states.async_set("switch.heat","off")
    hass.states.async_set("sensor.room","20",{"unit_of_measurement":"°C"})
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert registry.async_get(previous.entity_id).original_name=="Temperature Preset Away"
    assert hass.states.get(previous.entity_id) is not None
    assert registry.async_get("number.test_heat_temperature_preset_away") is None
