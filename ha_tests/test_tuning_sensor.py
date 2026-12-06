"""Native diagnostic entities follow runtime updates without controlling heat."""
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from homeassistant.util.unit_system import US_CUSTOMARY_SYSTEM
from pytest_homeassistant_custom_component.common import MockConfigEntry
from unittest.mock import AsyncMock, patch

from custom_components.comfort_sense.learning import ThermalModel

DOMAIN = "comfort_sense"


async def setup(hass, freezer, name="Tuning test", room="room"):
    freezer.move_to("2026-12-06T12:00:00+00:00")
    hass.states.async_set("switch.heater", "off")
    hass.states.async_set("sensor.room", "20", {"unit_of_measurement": "°C"})
    hass.states.async_set("sensor.outdoor", "5", {"unit_of_measurement": "°C"})
    entry = MockConfigEntry(domain=DOMAIN, version=4, data={"name": name, "heater": "switch.heater",
        "outdoor_sensor": "sensor.outdoor", "shadow": True,
        "rooms": [{"id": room, "name": "Bedroom", "temperature_sensors": ["sensor.room"], "occupancy_sensors": []}]})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    registry = er.async_get(hass)
    eid = registry.async_get_entity_id("sensor", DOMAIN, f"{entry.entry_id}_pid_tuning_status")
    return entry, hass.data[DOMAIN][entry.entry_id], eid


async def test_native_sensor_is_enabled_diagnostic_and_converts_rate_units(hass, freezer):
    hass.config.units = US_CUSTOMARY_SYSTEM
    entry, runtime, eid = await setup(hass, freezer)
    item = er.async_get(hass).async_get(eid)
    assert item.entity_category == "diagnostic"
    assert item.disabled_by is None
    assert item.config_entry_id == entry.entry_id
    assert hass.states.get(eid).state == "paused"
    # Isolate reporting from the heating loop; notifying must issue no relay call.
    before = (runtime.pids["room"].kp, runtime.pids["room"].ki, runtime.proposed)
    runtime.models["room"] = ThermalModel(2, .08, .1, 1800, .3, .6, dt_util.utcnow().timestamp(), 400)
    runtime.applied["room"] = runtime.models["room"].fitted_at
    runtime.room_data["room"]["weight"] = 1
    runtime.room_data["_average"]["active"] = False
    runtime.config["shadow"] = False
    runtime.mode = "heat"
    with patch.object(type(hass.services), "async_call", new_callable=AsyncMock) as service:
        runtime.notify()
        await hass.async_block_till_done()
        service.assert_not_called()
    state = hass.states.get(eid)
    assert state.state == "establishing"
    assert state.attributes["outdoor_temperature"] == 41
    assert state.attributes["temperature_unit"] == "°F"
    assert state.attributes["controllers"]["room"]["prediction_rate_rmse"] == .54
    assert (runtime.pids["room"].kp, runtime.pids["room"].ki, runtime.proposed) == before
    runtime.learning_status["room"] = "Rejected: next fit failed"
    runtime.notify()
    await hass.async_block_till_done()
    assert hass.states.get(eid).state == "establishing"


async def test_each_entry_has_its_own_sensor_and_reload_reuses_identity(hass, freezer):
    entry, runtime, eid = await setup(hass, freezer)
    other, _, second = await setup(hass, freezer, "Second thermostat", "second_room")
    assert eid != second
    assert len([s for s in hass.states.async_all("sensor") if s.entity_id in (eid, second)]) == 2
    unique_id = er.async_get(hass).async_get(eid).unique_id
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert er.async_get(hass).async_get(eid).unique_id == unique_id
    assert hass.states.get(eid).state == "paused"
    assert await hass.config_entries.async_unload(other.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(eid) is not None
