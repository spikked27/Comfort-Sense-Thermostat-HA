"""Real HA Recorder reconstruction and actual integration reload regressions."""
from unittest.mock import patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.components.recorder.common import async_wait_recording_done

DOMAIN="comfort_sense"


@pytest.fixture
def mock_recorder_before_hass(recorder_db_url):
    """Prepare the database before the shared HA fixture initializes."""


async def setup(hass):
    hass.states.async_set("switch.heat","off")
    for room in ("living","bedroom"):
        hass.states.async_set("sensor."+room,"20",{"unit_of_measurement":"°C"})
    entry=MockConfigEntry(domain=DOMAIN,version=4,data={"name":"Occupancy test","heater":"switch.heat",
        "reaction_time":"medium","occupancy_margin":30,
        "rooms":[{"id":r,"name":r.title(),"temperature_sensors":["sensor."+r],
                  "occupancy_sensors":["binary_sensor."+r]} for r in ("living","bedroom")]})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry,hass.data[DOMAIN][entry.entry_id]


async def test_real_recorder_restores_pre_setup_history_and_room_selection(recorder_mock,hass,freezer):
    freezer.move_to("2026-12-02T18:00:00+00:00")
    hass.states.async_set("binary_sensor.living","on")
    hass.states.async_set("binary_sensor.bedroom","off")
    await async_wait_recording_done(hass)
    freezer.tick(600)
    hass.states.async_set("binary_sensor.living","off")
    await async_wait_recording_done(hass)
    freezer.tick(216)
    hass.states.async_set("binary_sensor.living","on")
    await async_wait_recording_done(hass)
    freezer.tick(6)
    hass.states.async_set("binary_sensor.bedroom","on")
    await async_wait_recording_done(hass)
    freezer.tick(978)
    entry,runtime=await setup(hass)
    await runtime.change(mode="heat")
    assert runtime.room_data["living"]["occupancy"]==pytest.approx(.88,abs=.002)
    assert runtime.room_data["bedroom"]["occupancy"]==pytest.approx(978/1800,abs=.002)
    assert runtime.active_source=="Living"
    assert runtime.occupancy_history=={"living":"Recorder history","bedroom":"Recorder history"}
    assert not runtime.proposed  # reconstruction never restores an energized pulse

    before=runtime.occupancy["living"].score
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    restored=hass.data[DOMAIN][entry.entry_id]
    assert restored is not runtime
    assert restored.occupancy["living"].score==pytest.approx(before,abs=.002)
    assert restored.active_source=="Living"


async def test_saved_window_survives_reload_without_recorder_and_excludes_downtime(hass,freezer):
    freezer.move_to("2026-12-02T18:00:00+00:00")
    hass.states.async_set("binary_sensor.living","on")
    hass.states.async_set("binary_sensor.bedroom","off")
    entry,runtime=await setup(hass)
    await runtime.change(mode="heat")
    for _ in range(60):
        freezer.tick(30)
        await runtime.tick()
    assert runtime.occupancy["living"].score==pytest.approx(1)
    assert await hass.config_entries.async_unload(entry.entry_id)
    freezer.tick(300)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    restored=hass.data[DOMAIN][entry.entry_id]
    assert restored.occupancy["living"].score==pytest.approx(1500/1800)
    assert restored.occupancy_history["living"]=="Saved recent history"
    assert restored.mode=="heat"
    assert not restored.proposed


async def test_database_failure_uses_saved_history_and_changed_sensor_discards_it(hass,freezer,caplog):
    freezer.move_to("2026-12-02T18:00:00+00:00")
    hass.states.async_set("binary_sensor.living","on")
    entry,runtime=await setup(hass)
    for _ in range(20):
        freezer.tick(30)
        await runtime.tick()
    assert runtime.occupancy["living"].score==pytest.approx(1/3)
    hass.config.components.add("recorder")
    with patch("homeassistant.components.recorder.get_instance",side_effect=RuntimeError("database unavailable")):
        await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done()
    restored=hass.data[DOMAIN][entry.entry_id]
    assert restored.occupancy["living"].score==pytest.approx(1/3)
    assert "using saved recent history" in caplog.text
    hass.config.components.remove("recorder")
    assert await hass.config_entries.async_unload(entry.entry_id)
    data=dict(entry.data)
    data["rooms"]=[{**r,"occupancy_sensors":["binary_sensor.replacement"]} if r["id"]=="living" else r for r in data["rooms"]]
    hass.config_entries.async_update_entry(entry,data=data)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.data[DOMAIN][entry.entry_id].occupancy["living"].score==0
