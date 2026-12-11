"""Read-only HA weather/light inputs for the opt-in daylight learning model."""
from dataclasses import replace
from datetime import datetime, timezone
import math
from homeassistant.exceptions import HomeAssistantError

from .const import AVERAGE
from .solar import Daylight, SolarForecast, sunny

CHANGE_ONLY_LIGHT_MAX_AGE = 24 * 3600


class SolarInputs:
    def __init__(self, runtime):
        self.runtime=runtime
        self.rooms={r['id']:Daylight() for r in runtime.rooms}
        self.features={}
        self.forecast=[]
        self.forecast_at=self.last_refresh=0.0
        self.weather_status='No weather source'
        self.positions={}
        self.lights={}
        self.duty_reductions = {}

    def signature(self):
        r=self.runtime
        def source(room):
            # Keep legacy signatures for unchanged automatic area detection.
            return [room.get('solar_sensor','')]+([sorted(room.get('solar_lights',[]))] if room.get('solar_lights_mode')=='selected' else [])
        sources={room['id']:[r.config['solar_weather_entity'],*source(room)] for room in r.rooms}
        sources[AVERAGE]=[r.config['solar_weather_entity'],sorted([room['id'],*source(room)] for room in r.rooms)]
        return sources

    def restore(self, saved, now):
        saved=saved if isinstance(saved,dict) else {}
        previous=saved.get('signature',{})
        previous=previous if isinstance(previous,dict) else {}
        saved_rooms=saved.get('rooms',{})
        saved_rooms=saved_rooms if isinstance(saved_rooms,dict) else {}
        for rid,signature in self.signature().items():
            if previous.get(rid)==signature:
                if rid in self.rooms:self.rooms[rid].restore(saved_rooms.get(rid),now)
                continue
            # Retain heat-loss/PID learning, but never reuse a lux calibration
            # after changing its sensor or weather source.
            model=self.runtime.models.get(rid)
            if model and model.solar_rate:self.runtime.models[rid]=replace(model,solar_rate=0,solar_improvement=0,solar_max=0)
            samples=self.runtime.samples.get(rid)
            if samples is not None:self.runtime.samples[rid]=type(samples)((replace(s,sunlight=-1) for s in samples),maxlen=samples.maxlen)

    def saved(self):
        return {'signature':self.signature(),'rooms':{rid:room.saved() for rid,room in self.rooms.items()}}

    def position(self, timestamp):
        key=int(timestamp//30)*30
        if key in self.positions:return self.positions[key]
        try:
            from astral import Observer
            from astral.sun import elevation, azimuth
            c=self.runtime.hass.config
            observer=Observer(c.latitude,c.longitude)
            when=datetime.fromtimestamp(key,timezone.utc)
            result=(elevation(observer,when),azimuth(observer,when))
            if not all(math.isfinite(v) for v in result):return None,None
        except (ImportError,AttributeError,TypeError,ValueError,OverflowError):
            return None,None
        self.positions[key]=result
        if len(self.positions)>2400:self.positions={key:result}
        return result

    def discover_lights(self):
        """Use explicit sensor-affecting lights, or HA's area assignments."""
        self.lights={room['id']:list(room.get('solar_lights',[])) for room in self.runtime.rooms
                     if room.get('solar_lights_mode')=='selected'}
        try:
            from homeassistant.helpers import entity_registry as er, device_registry as dr
            registry=er.async_get(self.runtime.hass);devices=dr.async_get(self.runtime.hass)
            def area(entity):
                device=devices.async_get(entity.device_id) if entity and entity.device_id else None
                return entity.area_id or (device.area_id if device else None) if entity else None
            for room in self.runtime.rooms:
                if room.get('solar_lights_mode')=='selected':continue
                assigned=area(registry.async_get(room.get('solar_sensor','')))
                self.lights[room['id']]=[e.entity_id for e in registry.entities.values()
                    if assigned and e.domain=='light' and not e.disabled_by and area(e)==assigned]
        except (ImportError,AttributeError,KeyError):
            pass  # Explicit selections still work without area metadata.

    def forecast_item(self, when, now):
        if now-self.forecast_at>3600:return None
        return next((item for start,end,item in self.forecast if start<=when<end),None)

    async def update(self, now):
        r=self.runtime
        self.features={rid:-1.0 for rid in self.rooms}
        self.features[AVERAGE]=-1.0
        self.duty_reductions.clear()
        if not r.config['solar_enabled']:return
        if now-self.last_refresh>=900:
            self.last_refresh=now;self.discover_lights()
            try:
                import asyncio
                async with asyncio.timeout(5):
                    response=await r.hass.services.async_call('weather','get_forecasts',
                        {'entity_id':r.config['solar_weather_entity'],'type':'hourly'},blocking=True,return_response=True)
                rows=response[r.config['solar_weather_entity']]['forecast']
                if not isinstance(rows,list) or not rows:raise ValueError('Empty hourly forecast')
                items=[]
                for row in rows:
                    stamp=datetime.fromisoformat(row['datetime'].replace('Z','+00:00'))
                    if stamp.tzinfo is None:continue
                    start=stamp.timestamp()
                    if math.isfinite(start):items.append((start,row))
                items.sort(key=lambda x:x[0])
                self.forecast=[(t,min(t+3600,items[i+1][0]) if i+1<len(items) else t+3600,row) for i,(t,row) in enumerate(items)]
                self.forecast_at=now;self.weather_status='Hourly forecast connected'
            except (HomeAssistantError,TimeoutError,KeyError,TypeError,ValueError,AttributeError):
                # Cancellation propagates (BaseException); weather failure must
                # not interrupt heating control or pretend the sky is clear.
                self.weather_status='Hourly forecast unavailable'
        elevation,azimuth=self.position(now)
        current=self.forecast_item(now,now)
        weather=r.hass.states.get(r.config['solar_weather_entity'])
        fresh=False
        if weather and not weather.attributes.get('restored'):
            try:
                stamp=max(weather.last_updated.timestamp(),getattr(weather,'last_reported',weather.last_updated).timestamp())
                fresh=0<=now-stamp<=7200
            except (AttributeError,TypeError,ValueError):pass
        clear=bool(current and fresh and weather and weather.state not in ('unknown','unavailable') and sunny(current)
                   and sunny({'condition':weather.state,**dict(weather.attributes)}))
        configured=[]
        for room in r.rooms:
            rid=room['id'];eid=room.get('solar_sensor','')
            if not eid:continue
            configured.append(rid)
            state=r.hass.states.get(eid)
            value=None
            stale=False
            if (state and not state.attributes.get('restored') and state.state not in ('unknown','unavailable')
                and (state.attributes.get('device_class')=='illuminance' or state.attributes.get('unit_of_measurement') in ('lx','lux'))):
                try:
                    stamp=max(state.last_updated.timestamp(),getattr(state,'last_reported',state.last_updated).timestamp())
                    age=now-stamp
                    periodic = room.get("solar_sensor_reporting", "periodic") == "periodic"
                    max_age = min(900, r.config["sensor_timeout_minutes"] * 60) if periodic else CHANGE_ONLY_LIGHT_MAX_AGE
                    stale = age > max_age
                    if age >= 0 and not stale:
                        value = float(state.state)
                except (ValueError,TypeError,AttributeError):pass
            artificial=any(not (s:=r.hass.states.get(e)) or s.state!='off' for e in self.lights.get(rid,[]))
            self.features[rid]=self.rooms[rid].observe(now,value,elevation,azimuth,clear,artificial)
            if stale and elevation is not None and elevation>0:self.rooms[rid].status='Light reading too old · waiting for an update'
        if configured and all(self.features[rid]>=0 for rid in configured):
            self.features[AVERAGE]=sum(self.features[rid] for rid in configured)/len(r.rooms)

    def control_feature(self, rid):
        return max(0,self.features.get(rid,-1)) if self.runtime.config['solar_enabled'] else 0.0

    def feedforward(self, rid, model, target):
        """Record the sunlight reduction in the baseline sent to PID."""
        runtime = self.runtime
        self.duty_reductions[rid] = 0.0
        if model is None or runtime.outdoor is None or runtime.applied.get(rid) != model.fitted_at:
            return 0.0
        feature = self.control_feature(rid)
        demand = model.feedforward(target, runtime.outdoor, solar=feature)
        if feature > 0 and model.solar_rate > 0:
            self.duty_reductions[rid] = max(0.0, model.feedforward(target, runtime.outdoor) - demand)
        return demand

    def applied_duty_reduction(self, key, pid, members):
        if not pid or not pid.terms.get("active") or self.runtime.config["shadow"]:
            return 0.0
        controllers = members if key == "_group" else [key]
        return sum(self.duty_reductions.get(rid, 0.0) for rid in controllers) / max(1, len(controllers))

    def prediction(self, rid, when, now):
        # No speculative reduction of overnight/pre-sunrise heating. Today's
        # room daylight must first be observed, even with an accepted model.
        if self.control_feature(rid)<=0:return 0.0
        elevation,azimuth=self.position(when)
        if elevation is None or elevation<=0 or not sunny(self.forecast_item(when,now)):return 0.0
        if rid==AVERAGE:
            return sum(self.prediction(room['id'],when,now) for room in self.runtime.rooms)/len(self.rooms)
        if rid not in self.rooms:return 0.0
        expected=self.rooms[rid].expected(now,azimuth)
        return min(expected,self.control_feature(rid)) if when-now<900 else expected

    def forecast_model(self, rid, model, now):
        if model and model.solar_rate>0 and self.control_feature(rid)>0:
            return SolarForecast(model,now,lambda when:self.prediction(rid,when,now))
        return model

    def summary(self):
        r=self.runtime;enabled=r.config['solar_enabled'];rooms=[]
        for room in r.rooms:
            rid=room['id'];model=r.model(rid,r.last_tick)
            configured=bool(room.get('solar_sensor'))
            status='Disabled' if not enabled else 'No light sensor' if not configured else self.rooms[rid].status
            if enabled and configured and r.config['shadow']:status='Shadow · thermal learning paused'
            elif enabled and configured and r.mode!='heat':status='Thermostat off · thermal learning paused'
            gain=(model.solar_rate*min(self.control_feature(rid),model.solar_max)) if enabled and model else 0.0
            rooms.append({'id':rid,'name':room['name'],'sensor':room.get('solar_sensor',''),'status':status,
                'model_validated':bool(model and model.solar_rate>0),'gain_c_per_hour':round(gain,3),
                'light_feature':max(0,self.features.get(rid,-1)),
                'sensor_reporting':room.get('solar_sensor_reporting','periodic'),
                'night_baseline_samples':len(self.rooms[rid].night),
                'forecast_improvement':model.solar_improvement if model else 0,
                'room_lights':self.lights.get(rid,[])})
        key,pid,members=r.primary_controller()
        controllers=members if key=='_group' else [key] if key else []
        models=[r.model(rid,r.last_tick) for rid in controllers]
        validated=sum(bool(m and m.solar_rate>0) for m in models)
        gain=sum(m.solar_rate*min(self.control_feature(rid),m.solar_max) if m else 0
                 for rid,m in zip(controllers,models))/max(1,len(controllers))
        confidence=('Off' if not enabled else 'Not configured' if not any(room.get('solar_sensor') for room in r.rooms)
                    else 'Validated' if controllers and validated==len(controllers) else 'Partial' if validated else 'Learning')
        return {'enabled':enabled,'status':'Disabled' if not enabled else self.weather_status,
                'weather_entity':r.config['solar_weather_entity'],'rooms':rooms,
                'active_controller':key,'training_confidence':confidence,
                'baseline_reduction_percent':round(100*self.applied_duty_reduction(key,pid,members),2),
                'gain_c_per_hour':round(gain if enabled else 0,3)}
