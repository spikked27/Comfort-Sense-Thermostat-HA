"""Solar GUI validation, saved settings and conservative HA input handling."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import patch
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from homeassistant.util import dt as dt_util
from homeassistant.core import SupportsResponse
from custom_components.comfort_sense.panel import checked_config, snapshot
from custom_components.comfort_sense.learning import ThermalModel, Sample
from custom_components.comfort_sense.const import DOMAIN, AVERAGE


async def setup(hass):
    hass.states.async_set('switch.heat','off')
    hass.states.async_set('sensor.room','20',{'device_class':'temperature','unit_of_measurement':'°C'})
    hass.states.async_set('sensor.outside','7',{'device_class':'temperature','unit_of_measurement':'°C'})
    entry=MockConfigEntry(domain=DOMAIN,version=4,data={'name':'Solar test','heater':'switch.heat',
        'outdoor_sensor':'sensor.outside','rooms':[{'id':'room','name':'Bedroom','temperature_sensors':['sensor.room'],'occupancy_sensors':[]}]})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_solar_is_opt_in_and_rejects_wrong_sensor_types(hass):
    entry=await setup(hass)
    c=snapshot(hass)['entries'][0]['config']
    assert not c['solar_enabled']
    hass.states.async_set('weather.test','sunny',{'cloud_coverage':0})
    hass.states.async_set('sensor.lux','500',{'device_class':'illuminance','unit_of_measurement':'lx'})
    hass.states.async_set('sensor.watts','500',{'device_class':'power','unit_of_measurement':'W'})
    wanted=deepcopy(c);wanted.update(solar_enabled=True,solar_weather_entity='weather.test')
    with pytest.raises(ValueError):checked_config(hass,entry,wanted,'°C')
    wanted['rooms'][0]['solar_sensor']='sensor.watts'
    with pytest.raises(ValueError,match='illuminance'):checked_config(hass,entry,wanted,'°C')
    wanted['rooms'][0]['solar_sensor']='sensor.lux'
    accepted=checked_config(hass,entry,wanted,'°C')
    assert accepted['solar_enabled'] and accepted['rooms'][0]['solar_sensor']=='sensor.lux'


async def test_console_saves_and_disables_without_discarding_sensor_choices(hass,hass_ws_client):
    entry=await setup(hass)
    before=hass.data[DOMAIN][entry.entry_id]
    before.mode='heat'
    await before.store.async_save(before.saved())
    hass.states.async_set('weather.test','sunny',{'cloud_coverage':0})
    hass.states.async_set('sensor.lux','500',{'device_class':'illuminance','unit_of_measurement':'lx'})
    async def forecast(call):
        return {'weather.test':{'forecast':[{'datetime':dt_util.utcnow().replace(minute=0,second=0,microsecond=0).isoformat(),'condition':'sunny','cloud_coverage':0}]}}
    hass.services.async_register('weather','get_forecasts',forecast,supports_response=SupportsResponse.ONLY)
    ws=await hass_ws_client(hass)
    for request_id,enabled in [(1,True),(2,False)]:
        row=snapshot(hass)['entries'][0];c=deepcopy(row['config'])
        c.update(solar_enabled=enabled,solar_weather_entity='weather.test');c['rooms'][0]['solar_sensor']='sensor.lux'
        await ws.send_json({'id':request_id,'type':'comfort_sense/save','entry_id':entry.entry_id,'revision':row['revision'],'unit':'°C','config':c})
        assert (await ws.receive_json())['success']
        await hass.async_block_till_done()
        r=hass.data[DOMAIN][entry.entry_id]
        assert r.config['solar_enabled']==enabled
        assert r.config['rooms'][0]['solar_sensor']=='sensor.lux'
        assert r.config['solar_weather_entity']=='weather.test'
        assert r.config['heater']=='switch.heat' and r.config['shadow']
        assert r.mode=='heat', 'Solar settings must preserve the requested HVAC mode'


async def test_night_weather_failure_and_light_outages_never_reduce_demand(hass):
    entry=await setup(hass);r=hass.data[DOMAIN][entry.entry_id]
    r.config.update(solar_enabled=True,solar_weather_entity='weather.test')
    r.rooms[0]['solar_sensor']='sensor.lux'
    hass.states.async_set('weather.test','sunny',{'cloud_coverage':0})
    hass.states.async_set('sensor.lux','1000',{'device_class':'illuminance','unit_of_measurement':'lx'})
    now=dt_util.utcnow().timestamp()
    r.solar.last_refresh=now;r.solar.forecast_at=now
    r.solar.forecast=[(now-60,now+3600,{'condition':'sunny','cloud_coverage':0})]
    r.solar.rooms['room'].night.append(0)
    r.solar.position=lambda t:(-1,150)
    await r.solar.update(now)
    assert r.solar.control_feature('room')==0
    r.solar.position=lambda t:(20,150)
    await r.solar.update(now+30)
    assert r.solar.control_feature('room')==1
    original_get=hass.states.get
    old=dt_util.utc_from_timestamp(now)-timedelta(hours=3)
    stale=SimpleNamespace(state='sunny',attributes={'cloud_coverage':0},last_updated=old,last_reported=old)
    with patch.object(type(hass.states),'get',side_effect=lambda eid:stale if eid=='weather.test' else original_get(eid)):
        await r.solar.update(now+45)
        assert r.solar.control_feature('room')==0
    old_lux=SimpleNamespace(state='1000',attributes={'device_class':'illuminance'},last_updated=old,last_reported=old)
    with patch.object(type(hass.states),'get',side_effect=lambda eid:old_lux if eid=='sensor.lux' else original_get(eid)):
        await r.solar.update(now+45)
        assert r.solar.control_feature('room')==0
        assert 'too old' in r.solar.rooms['room'].status
        r.rooms[0]['solar_sensor_reporting']='on_change'
        await r.solar.update(now+46)
        assert r.solar.control_feature('room')==1
        old_lux.last_reported=old_lux.last_updated=old-timedelta(days=1)
        await r.solar.update(now+47)
        assert r.solar.features['room']==-1
        old_lux.last_reported=old_lux.last_updated=old
        old_lux.attributes['restored']=True
        await r.solar.update(now+48)
        assert r.solar.features['room']==-1
    # Demand input returns to zero immediately when the light is unavailable.
    hass.states.async_set('sensor.lux','unavailable',{'device_class':'illuminance','unit_of_measurement':'lx'})
    await r.solar.update(now+60)
    assert r.solar.control_feature('room')==0
    assert r.solar.features['room']==-1
    r.solar.forecast_at=now-3601
    await r.solar.update(now+90)
    assert r.solar.control_feature('room')==0


async def test_sensor_change_invalidates_only_its_solar_calibration(hass):
    entry=await setup(hass);r=hass.data[DOMAIN][entry.entry_id];now=dt_util.utcnow().timestamp()
    model=ThermalModel(2,.05,0,900,.1,.9,now,1000,solar_rate=.4,solar_improvement=.5,solar_max=2)
    r.models['room']=model;r.models[AVERAGE]=model
    r.samples['room'].append(Sample(now,20,5,0,sunlight=1))
    saved=r.solar.saved();r.solar.restore(deepcopy(saved),now)
    assert r.models['room'].solar_rate==.4
    r.rooms[0]['solar_sensor']='sensor.replaced_lux'
    r.solar.restore(saved,now)
    assert r.models['room'].solar_rate==0
    assert r.models['room'].heat_rate==2 and r.models['room'].delay==900
    assert r.samples['room'][0].sunlight==-1
    assert r.models[AVERAGE].solar_rate==0


async def test_forecasts_require_today_daylight_confirmation(hass):
    entry=await setup(hass);r=hass.data[DOMAIN][entry.entry_id];now=dt_util.utcnow().timestamp()
    r.config['solar_enabled']=True
    model=ThermalModel(2,.05,0,900,.1,.9,now,1000,solar_rate=.4,solar_improvement=.5,solar_max=2)
    r.solar.features={'room':0,AVERAGE:0}
    assert r.solar.forecast_model('room',model,now) is model
    r.solar.features['room']=1
    r.solar.position=lambda t:(20,150) if t<now+1800 else (-1,150)
    r.solar.forecast_at=now;r.solar.forecast=[(now,now+3600,{'condition':'sunny','cloud_coverage':0})]
    r.solar.rooms['room'].profile.extend([(now-600,15,1),(now-300,15,1),(now,15,1)])
    assert r.solar.prediction('room',now+900,now)==1
    assert r.solar.prediction('room',now+1800,now)==0
    assert r.solar.forecast_model('room',model,now) is not model


async def test_real_sun_position_uses_ha_location_and_utc_times(hass):
    entry=await setup(hass);r=hass.data[DOMAIN][entry.entry_id]
    hass.config.latitude=0;hass.config.longitude=0
    before=datetime(2026,12,9,5,tzinfo=timezone.utc).timestamp()
    after=datetime(2026,12,9,9,tzinfo=timezone.utc).timestamp()
    assert r.solar.position(before)[0]<0
    assert r.solar.position(after)[0]>0


async def test_selected_lights_exclude_unrelated_area_lights_and_fail_closed(hass):
    from homeassistant.helpers import entity_registry as er, area_registry as ar
    entry=await setup(hass);r=hass.data[DOMAIN][entry.entry_id]
    r.config.update(solar_enabled=True,solar_weather_entity='weather.test')
    room=r.rooms[0];room.update(solar_sensor='sensor.lux',solar_lights_mode='selected',solar_lights=['light.ceiling'])
    area=ar.async_get(hass).async_create('Bedroom')
    registry=er.async_get(hass)
    for domain,oid in [('sensor','lux'),('light','ceiling'),('light','grow')]:
        entity=registry.async_get_or_create(domain,'test',oid,suggested_object_id=oid)
        registry.async_update_entity(entity.entity_id,area_id=area.id)
    hass.states.async_set('light.grow','on');hass.states.async_set('light.ceiling','off')
    hass.states.async_set('sensor.lux','1000',{'device_class':'illuminance'})
    hass.states.async_set('weather.test','sunny',{'cloud_coverage':0})
    now=dt_util.utcnow().timestamp();r.solar.last_refresh=r.solar.forecast_at=now
    r.solar.forecast=[(now-60,now+3600,{'condition':'sunny','cloud_coverage':0})]
    r.solar.position=lambda t:(20,150);r.solar.rooms['room'].night.append(0)
    r.solar.discover_lights()
    assert r.solar.lights['room']==['light.ceiling']
    await r.solar.update(now)
    assert r.solar.control_feature('room')==1, 'Unselected grow light must not block sunlight'
    hass.states.async_set('light.ceiling','on');await r.solar.update(now+30)
    assert r.solar.control_feature('room')==0
    hass.states.async_set('light.ceiling','unavailable');await r.solar.update(now+60)
    assert r.solar.features['room']==-1
    room['solar_lights']=[];r.solar.discover_lights();await r.solar.update(now+90)
    assert r.solar.control_feature('room')==1
    room['solar_lights_mode']='auto';r.solar.discover_lights()
    assert set(r.solar.lights['room'])=={'light.grow','light.ceiling'}


async def test_light_selection_validation_and_calibration_invalidation(hass):
    entry=await setup(hass);r=hass.data[DOMAIN][entry.entry_id]
    shown=snapshot(hass)['entries'][0]['config'];room=shown['rooms'][0]
    room.update(solar_lights_mode='selected',solar_lights=['switch.heat'])
    with pytest.raises(ValueError,match='light'):checked_config(hass,entry,shown,'°C')
    room['solar_lights']=['light.missing']
    with pytest.raises(ValueError,match='not found'):checked_config(hass,entry,shown,'°C')
    hass.states.async_set('light.lamp','off');room['solar_lights']=['light.lamp']
    accepted=checked_config(hass,entry,shown,'°C');assert accepted['rooms'][0]['solar_lights']==['light.lamp']
    assert any(e['entity_id']=='light.lamp' for e in snapshot(hass)['entities'])
    now=dt_util.utcnow().timestamp()
    model=ThermalModel(2,.05,0,900,.1,.9,now,1000,solar_rate=.4,solar_improvement=.5,solar_max=2)
    r.models.update({'room':model,AVERAGE:model});saved=r.solar.saved()
    r.rooms[0].update(solar_lights_mode='selected',solar_lights=[])
    r.solar.restore(saved,now)
    assert r.models['room'].solar_rate==0 and r.models[AVERAGE].solar_rate==0
    assert r.models['room'].heat_rate==2


async def test_solar_summary_uses_the_dedicated_average_model(hass):
    entry=await setup(hass);r=hass.data[DOMAIN][entry.entry_id]
    now=dt_util.utcnow().timestamp();r.last_tick=now;r.config['solar_enabled']=True
    r.rooms[0]['solar_sensor']='sensor.lux'
    r.models['room']=ThermalModel(2,.05,0,900,.1,.9,now,1000,solar_rate=.4,solar_max=2)
    r.models[AVERAGE]=ThermalModel(2,.05,0,900,.1,.9,now,1000,solar_rate=.2,solar_max=2)
    r.room_data[AVERAGE]={'active':True};r.solar.features={'room':1,AVERAGE:1}
    summary=r.solar.summary()
    assert summary['active_controller']==AVERAGE and summary['gain_c_per_hour']==.2
    assert summary['rooms'][0]['gain_c_per_hour']==.4
    assert summary['training_confidence']=='Validated'
    r.outdoor=0
    r.config['shadow']=False
    r.applied[AVERAGE]=now
    r.pids[AVERAGE].terms={'active':True}
    demand=r.solar.feedforward(AVERAGE,r.models[AVERAGE],20)
    assert demand==pytest.approx(.4)
    assert r.solar.summary()['baseline_reduction_percent']==10
    r.pids[AVERAGE].terms={'active':False}
    assert r.solar.summary()['baseline_reduction_percent']==0
    r.solar.features[AVERAGE]=-1
    assert r.solar.summary()['gain_c_per_hour']==0
    r.config['solar_enabled']=False
    assert r.solar.summary()['training_confidence']=='Off'
