"""Automatic refinement persists independently from manual PID settings."""
import pytest
from homeassistant.util import dt as dt_util
from custom_components.comfort_sense.learning import ThermalModel
from test_first_day_learning import setup


def seed(r):
    now = dt_util.utcnow().timestamp()
    model = ThermalModel(1.2, .04, .1, 1800, .1, .8, now, 800)
    r.models["a"] = model
    r.applied["a"] = now
    base = model.gains()
    a = r.adaptation["a"]
    a.base_gains = base
    a.gains = (base[0]*1.5, base[1]*1.5, 0)
    a.gain_scale = 1.5
    a.stable_seconds = 12*3600
    a.last_change = now
    a.last_evidence = now
    r.pids["a"].tune(*a.gains)
    return a


async def test_refined_gains_survive_real_reload_without_changing_manual_room(hass):
    entry, r = await setup(hass)
    a = seed(r)
    accepted = a.gains
    await r.store.async_save(r.saved())
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    restored = hass.data["comfort_sense"][entry.entry_id]
    assert restored.pids["a"].kp == pytest.approx(accepted[0])
    assert restored.pids["a"].ki == pytest.approx(accepted[1])
    assert restored.adaptation["a"].stage == "fine_tuning"
    assert restored.adaptation["a"].step_limit == .05
    assert not restored.adaptation["a"]._window
    assert restored.pids["b"].kp == .13


async def test_stop_event_saves_accepted_gains_during_trial(hass, monkeypatch):
    # Isolate the integration's stop event while exercising real HA bus dispatch.
    event = "comfort_sense_test_stop"
    monkeypatch.setattr("custom_components.comfort_sense.EVENT_HOMEASSISTANT_STOP", event)
    _, r = await setup(hass, shadow=True)
    a = seed(r)
    accepted = a.gains
    a._trial = {"gains": accepted, "scale": a.gain_scale, "score": .3}
    a.gains = (accepted[0]*1.1, accepted[1]*1.1, 0)
    a.gain_scale *= 1.1
    hass.bus.async_fire(event)
    await hass.async_block_till_done()
    assert r.closed
    state = await r.store.async_load()
    assert state["adaptation"]["a"]["gains"] == pytest.approx(accepted)
    assert state["adaptation"]["a"]["gain_scale"] == pytest.approx(1.5)


async def test_manual_choice_cannot_be_overwritten_by_pending_trial_rollback(hass):
    entry, r = await setup(hass)
    a = seed(r)
    a._trial = {"gains": a.base_gains, "scale": 1.0, "score": .3}
    await r.configure({"tuning_mode": "manual", "kp": .17, "ki": .00002, "kd": 0}, room_id="a")
    await hass.async_block_till_done()
    assert r.pids["a"].kp == .17
    assert r.pids["a"].ki == .00002
    assert r.config["rooms"][0]["tuning_mode"] == "manual"


async def test_automatic_gain_transfer_is_separate_in_diagnostics(hass):
    from custom_components.comfort_sense.diagnostics import async_get_config_entry_diagnostics
    entry, r = await setup(hass)
    p = r.pids["a"]
    p.update(19.5, 20, 0, .25)
    previous = p.integral
    p.tune(p.kp+.1, p.ki*.8, transfer_delay=1200)
    p.update(19.5, 20, 30, .25)
    report = await async_get_config_entry_diagnostics(hass,entry)
    row = report["controllers"]["room_1"]
    assert row["terms"]["gain_transfer"] == pytest.approx(-.05)
    assert row["stored_integral"] > previous
    assert row["terms"]["transfer_hold_seconds"] == 1170


async def test_sensor_reports_refinement_bound_in_its_attributes(hass):
    entry, r = await setup(hass)
    seed(r)
    r.notify()
    await hass.async_block_till_done()
    state = hass.states.get("sensor.first_day_pid_tuning_status")
    evidence = state.attributes["controllers"]["a"]["automatic_adjustment"]
    assert evidence["stage"] == "fine_tuning"
    assert evidence["maximum_adjustment_percent"] == 5
    assert evidence["response_scale"] == 1.5


async def test_explicit_off_discards_trial_without_reintroducing_integral_bias(hass):
    entry, r = await setup(hass)
    a = seed(r)
    a._trial = {"gains": a.base_gains, "scale": 1.0, "score": .3}
    await r.change(mode="off")
    await hass.async_block_till_done()
    assert r.pids["a"].integral == 0
    assert not a._trial
    assert r.saved()["pid_memory"] is None
