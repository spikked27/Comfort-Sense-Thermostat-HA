"""Real HA executor, entity and storage checks for staged first-day tuning."""
from collections import deque
import math
import pytest
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry
from custom_components.comfort_sense.learning import Sample


def training_data(now):
    temperature=20.0
    lag=deque([0.0]*60)
    rows=[]
    runs=(600,1200,300,900,1500,0,1800,600,900,300,1500,1200)
    for step in range(12*120+1):
        elapsed=step*30
        on=float(elapsed%1800 < runs[(elapsed//1800)%len(runs)])
        rows.append(Sample(now-12*3600+elapsed,round(temperature/.02)*.02,5,on))
        delayed=lag.popleft();lag.append(on)
        equilibrium=5+.8*delayed/.025
        temperature=equilibrium+(temperature-equilibrium)*math.exp(-.025/120)
    return rows


async def setup(hass,shadow=False):
    hass.states.async_set("switch.heat","off")
    hass.states.async_set("sensor.outdoor",5,{"unit_of_measurement":"°C"})
    rooms=[]
    for rid,mode,kp in (("a","auto",.2),("b","manual",.13)):
        hass.states.async_set("sensor."+rid,20,{"unit_of_measurement":"°C"})
        rooms.append({"id":rid,"name":rid.upper(),"temperature_sensors":["sensor."+rid],
                      "occupancy_sensors":[],"tuning_mode":mode,"kp":kp,"ki":.000035,"kd":0})
    entry=MockConfigEntry(domain="comfort_sense",version=3,data={"name":"First day","heater":"switch.heat",
        "outdoor_sensor":"sensor.outdoor","shadow":shadow,"rooms":rooms})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry,hass.data["comfort_sense"][entry.entry_id]


async def test_early_tuning_entity_stage_and_real_restart_preserve_manual_values(hass):
    entry,r=await setup(hass)
    rows=training_data(dt_util.utcnow().timestamp())
    for samples in r.samples.values():samples.extend(rows)
    await r.fit(full=False)
    r.force_tick=True
    await r.tick()
    await hass.async_block_till_done()
    assert not r.models
    assert r.pids["a"].kp==pytest.approx(.25)
    assert r.pids["b"].kp==pytest.approx(.13)
    assert r.pids["_average"].kp==pytest.approx(.25)
    state=hass.states.get("climate.first_day_thermostat")
    assert state.attributes["rooms"]["a"]["tuning_stage"]=="early"
    assert state.attributes["rooms"]["_average"]["tuning_applied"]
    assert state.attributes["outdoor_compensation"]["coefficient"] is None
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    restored=hass.data["comfort_sense"][entry.entry_id]
    assert restored.pids["a"].kp==pytest.approx(.25)
    assert restored.pids["b"].kp==pytest.approx(.13)
    assert restored.pids["_average"].kp==pytest.approx(.25)
    assert restored.mode=="off"
    assert not restored.proposed


async def test_shadow_does_not_fit_or_add_uncontrolled_observations(hass):
    entry,r=await setup(hass,shadow=True)
    for samples in r.samples.values():samples.extend(training_data(dt_util.utcnow().timestamp()))
    before={rid:len(samples) for rid,samples in r.samples.items()}
    await r.fit()
    await r.change(mode="heat")
    await hass.async_block_till_done()
    assert not r.early_models
    assert not r.models
    assert before=={rid:len(samples) for rid,samples in r.samples.items()}
    assert "Shadow" in r.learning_status["a"]
