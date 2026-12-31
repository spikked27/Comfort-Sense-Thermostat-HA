"""Boundary regression tests using explicit HA fakes; real HA tests live in ha_tests."""
import asyncio
from datetime import datetime, timezone
import importlib.util
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
import unittest

ROOT=Path(__file__).resolve().parents[1]/"custom_components"/"comfort_sense"


def fake(name):
    mod=ModuleType(name)
    sys.modules[name]=mod
    return mod


# Only exercised HA surfaces are faked. These tests do not claim full HA integration.
for name in ["homeassistant", "homeassistant.helpers", "homeassistant.util"]: fake(name)
core=fake("homeassistant.core")
core.callback=lambda f:f
exc=fake("homeassistant.exceptions")
class HomeAssistantError(Exception): pass
exc.HomeAssistantError=HomeAssistantError
events=fake("homeassistant.helpers.event")
events.async_track_state_change_event=lambda *a:lambda:None
events.async_track_time_interval=lambda *a:lambda:None
storage=fake("homeassistant.helpers.storage")
class Store:
    def __init__(self,*a): self.data=None
    async def async_load(self): return self.data
    async def async_save(self,data): self.data=data
    def async_delay_save(self,fn,delay): self.data=fn()
storage.Store=Store
fake("homeassistant.helpers.entity_registry")
dt=fake("homeassistant.util.dt")
dt.utcnow=lambda: datetime(2026,10,11,12,tzinfo=timezone.utc)
dt.utc_from_timestamp=lambda t:datetime.fromtimestamp(t,timezone.utc)
dt.as_local=lambda d:d
dt.as_utc=lambda d:d.astimezone(timezone.utc)
package=fake("comfort_sense_test")
package.__path__=[str(ROOT)]
for name in ["const","settings","control","learning","runtime"]:
    spec=importlib.util.spec_from_file_location(f"comfort_sense_test.{name}",ROOT/f"{name}.py")
    mod=importlib.util.module_from_spec(spec)
    sys.modules[spec.name]=mod
    spec.loader.exec_module(mod)
runtime=sys.modules["comfort_sense_test.runtime"]


class Services:
    def __init__(self):self.calls=[];self.fail=False;self.schedule_response={}
    async def async_call(self,domain,service,data,**kwargs):
        self.calls.append((domain,service,data))
        if self.fail: raise HomeAssistantError("offline")
        if domain=="schedule":return self.schedule_response


class Hass:
    def __init__(self):
        self.data={}
        self.states=SimpleNamespace(get=lambda e:self.values.get(e))
        self.values={}
        self.services=Services()
        self.tasks=[]
    def async_create_task(self,coro):
        task=asyncio.create_task(coro)
        self.tasks.append(task)
        return task
    async def async_add_executor_job(self,fn,*args):return fn(*args)


def room(rid="a"):
    return {"id":rid,"name":rid.upper(),"temperature_sensors":[f"sensor.{rid}"],
        "occupancy_sensors":[f"binary_sensor.{rid}"],"target":21,
        "morning_enabled":False,"morning_time":"07:00","morning_target":22,
        "morning_duration":60,"morning_days":list(range(7))}


class RuntimeTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.now=datetime(2026,10,11,12,tzinfo=timezone.utc)
        dt.utcnow=lambda:self.now
        self.hass=Hass()
        self.entry=SimpleNamespace(entry_id="test",data={"heater":"switch.heat", "rooms":[room(),room("b")],
            "home_sensor":"zone.home", "outdoor_sensor":"sensor.outdoor"},options={})
        self.r=runtime.Runtime(self.hass,self.entry)
        # Synthetic alarm tests use noon deadlines; window filtering is tested separately.
        self.r.config.update(alarm_window_start="00:00",alarm_window_end="23:59")
        self.set("switch.heat","off")
        self.set("sensor.a","68","°F")
        self.set("sensor.b","22","°C")
        self.set("sensor.outdoor","5","°C")
        self.set("zone.home","1")
        self.r.last_fit=self.now.timestamp()

    def set(self,e,state,unit=None,age=0):
        stamp=datetime.fromtimestamp(self.now.timestamp()-age,timezone.utc)
        self.hass.values[e]=SimpleNamespace(state=state,attributes={"unit_of_measurement":unit},
                                           last_reported=stamp,last_updated=stamp)

    def advance(self,seconds):
        self.now=datetime.fromtimestamp(self.now.timestamp()+seconds,timezone.utc)

    async def asyncTearDown(self):
        await asyncio.gather(*self.hass.tasks,return_exceptions=True)

    async def test_guest_mode_uses_only_bedrooms_and_follows_sensor_availability(self):
        self.entry.data["rooms"].append(room("c"))
        self.entry.options={"sleep_room":"a","guest_room":"b","guest_mode":True,
                            "sleep_temperature":21,"room_buffer":4}
        r=runtime.Runtime(self.hass,self.entry)
        self.set("sensor.c","23","°C")
        self.set("binary_sensor.c","on")
        r.occupancy["c"].moving_average(True,1800)
        await r.change(mode="heat",preset="sleep")
        self.assertEqual(r.active_source,"A + B")
        self.assertEqual(r.primary_controller()[0],"_group")
        self.assertEqual(r.current_temperature,21)
        self.assertEqual(r.target_temperature,21)
        self.assertEqual(r.room_data["c"]["weight"],0)
        self.assertTrue(r.guest_active)
        for sensor,remaining,active in (("a","B",True),("b","Unavailable",False)):
            self.set("sensor."+sensor,"unavailable")
            await r.change()
            self.assertEqual(r.active_source,remaining)
            self.assertEqual(r.guest_active,active)
        self.assertFalse(r.proposed)
        self.set("sensor.a","20","°C")
        await r.change()
        self.assertEqual(r.active_source,"A")
        self.assertFalse(r.guest_active)
        self.set("sensor.b","22","°C")
        await r.change()
        self.assertEqual(r.active_source,"A + B")
        await r.change(preset="comfort")
        self.assertEqual(r.active_source,"C")
        self.assertFalse(r.guest_active)
        await r.change(preset="sleep")
        self.assertTrue(r.guest_active)
        self.set("sensor.c","26","°C")
        await r.change()
        self.assertTrue(r.guards["c"].hot)
        self.assertFalse(r.proposed)

    async def test_guest_mode_respects_away_boost_vacation_and_ready_by(self):
        r=self.r
        r.config.update(sleep_room="a",guest_room="b",guest_mode=True,sleep_temperature=18)
        await r.change(mode="heat",preset="sleep")
        self.assertTrue(r.guest_active)
        await r.start_manual_hold(20)
        self.assertEqual(r.target_temperature,20)
        await r.configure({"guest_mode":False},persist=False)
        self.assertEqual(r.active_source,"A")
        self.assertEqual(r.target_temperature,20)
        await r.configure({"guest_mode":True},persist=False)
        for preset in ("away","boost","vacation"):
            await r.select_preset(preset)
            self.assertFalse(r.guest_active)
            self.assertTrue(r.config["guest_mode"])
        await r.change(preset="sleep")
        r.config.update(morning_enabled=True,alarm_sensors=["sensor.alarm"],morning_source="Average",
                        morning_target=23,max_preheat_minutes=180)
        self.set("sensor.alarm",datetime.fromtimestamp(self.now.timestamp()+900,timezone.utc).isoformat())
        await r.change()
        self.assertEqual(r.active_source,"Average")
        self.assertFalse(r.guest_active)
        self.assertEqual(r.target_temperature,23)
        self.set("sensor.alarm","unavailable")
        await r.change()
        self.assertTrue(r.guest_active)
        self.set("zone.home","0")
        await r.change()
        self.advance(1800)
        await r.change()
        self.assertFalse(r.guest_active)
        self.assertEqual(r.active_source,"Average")

    def test_guest_settings_require_two_real_distinct_rooms(self):
        for normal,guest,enabled in (("a","a",True),("","b",True),("a","gone",False),
                                     ("a","",True),("a","b","true")):
            with self.assertRaises(ValueError):
                runtime.validate({**self.entry.data,"sleep_room":normal,"guest_room":guest,"guest_mode":enabled})

    async def test_minimum_occupied_time_validation(self):
        for value in (-1,31,float("nan"),float("inf")):
            with self.assertRaises(ValueError):
                runtime.validate({**self.entry.data,"minimum_occupancy_minutes":value})
        for reaction in ("fast","medium","slow"):
            value=runtime.validate({**self.entry.data,"reaction_time":reaction,"minimum_occupancy_minutes":5})
            self.assertEqual(value["minimum_occupancy_minutes"],5)

    async def test_five_minutes_filters_pet_history_and_uses_average_controller(self):
        now=self.now.timestamp()
        self.r.occupancy["a"].restore([(now-270,now,True)],now)
        self.r.occupancy["b"].restore([],now)
        self.set("binary_sensor.a","off");self.set("binary_sensor.b","off")
        await self.r.change(mode="heat")
        self.assertEqual(self.r.active_source,"Average")
        self.assertFalse(self.r.group_data.get("active",False))
        self.assertAlmostEqual(self.r.room_data["a"]["occupancy"],.15)
        self.assertFalse(self.r.room_data["a"]["occupancy_eligible"])
        self.assertEqual(self.r.room_data["a"]["weight"],.5)
        self.r.config["minimum_occupancy_minutes"]=4
        self.advance(30);await self.r.tick()
        self.assertEqual(self.r.active_source,"A")
        self.assertTrue(self.r.room_data["a"]["occupancy_eligible"])

    async def test_minimum_is_minutes_across_reaction_windows_and_preserves_guards(self):
        now=self.now.timestamp()
        self.set("binary_sensor.a","off");self.set("binary_sensor.b","off")
        self.set("sensor.a","17","°C");self.set("sensor.b","21","°C")
        for reaction,window in (("fast",600),("medium",1800),("slow",3600)):
            self.r.config["reaction_time"]=reaction
            self.r.occupancy["a"].restore([(now-240,now,True)],now,window)
            self.r.occupancy["b"].restore([],now,window)
            await self.r.change(mode="heat")
            self.assertEqual(self.r.active_source,"Average")
            self.assertFalse(self.r.room_data["a"]["occupancy_eligible"])
            self.assertTrue(self.r.guard_data["a"]["cold"])
            self.assertGreater(self.r.duty,0)
        self.r.source="a"
        self.advance(30);await self.r.tick()
        self.assertEqual(self.r.active_source,"A")
        self.assertFalse(self.r.room_data["a"]["occupancy_eligible"])

    async def test_auto_alarm_uses_average_forecast_when_no_room_meets_minimum(self):
        now=self.now.timestamp()
        self.set("binary_sensor.a","off");self.set("binary_sensor.b","off")
        self.r.occupancy["a"].restore([(now-270,now,True)],now)
        self.r.occupancy["b"].restore([(now-270,now,True)],now)
        self.r.models[runtime.AVERAGE]=runtime.ThermalModel(1.8,.06,.15,1800,.1,.9,now,800)
        self.r.config.update(morning_enabled=True,alarm_sensors=["sensor.alarm"],morning_source="Auto",morning_target=23)
        self.set("sensor.alarm",datetime.fromtimestamp(now+1800,timezone.utc).isoformat())
        await self.r.change(mode="heat")
        self.assertEqual(self.r.active_source,"Average")
        self.assertEqual(self.r.morning_plan["confidence"],"learned")
        self.assertTrue(self.r.morning_plan["selected"])
        self.assertGreater(self.r.morning_plan["required_duty"],0)

    async def test_shadow_never_calls_heater(self):
        self.r.mode="heat"
        await self.r.tick()
        self.assertEqual(self.hass.services.calls,[])
        self.assertAlmostEqual(self.r.current_temperature,21)
        await self.r.stop()
        self.assertEqual(self.hass.services.calls,[])

    async def test_away_requires_confirmed_home_absence(self):
        self.r.mode="heat"
        self.set("zone.home","unavailable")
        await self.r.tick()
        self.assertEqual(self.r.reason,"Room control")
        self.set("zone.home","0")
        self.advance(30);await self.r.tick()
        self.advance(1200);await self.r.tick()
        self.assertIn(self.r.reason,("Away average","Warm room protection: A, B"))
        self.assertEqual(self.r.target_temperature,18)

    async def test_missing_room_excluded_but_selected_missing_fails_off(self):
        self.r.mode="heat"
        self.set("sensor.b","unavailable")
        await self.r.tick()
        self.assertEqual(self.r.current_temperature,20)
        self.assertEqual(self.r.room_data["a"]["weight"],1)
        await self.r.change(source="b")
        self.assertEqual(self.r.duty,0)
        self.assertEqual(self.r.reason,"Selected room has no valid temperature")

    async def test_high_temperature_in_unselected_room_forces_off(self):
        self.r.config["shadow"]=False
        self.r.mode="heat"
        self.r.source="a"
        self.set("sensor.b","30","°C")
        self.set("switch.heat","on")
        await self.r.tick()
        self.assertEqual(self.r.reason,"Safety temperature limit")
        self.assertEqual(self.hass.services.calls[-1][1],"turn_off")

    async def test_stale_temperatures_force_off(self):
        self.r.mode="heat"
        self.set("sensor.a","20","°C",age=20000)
        self.set("sensor.b","20","°C",age=20000)
        await self.r.tick()
        self.assertEqual(self.r.reason,"No valid temperatures")
        self.assertFalse(self.r.proposed)

    async def test_unknown_relay_retries_off_and_does_not_train(self):
        self.r.config["shadow"]=False
        self.r.mode="heat"
        self.set("switch.heat","unavailable")
        await self.r.tick()
        self.assertEqual(self.hass.services.calls[-1][1],"turn_off")
        self.assertEqual(self.r.reason,"Heater unavailable")
        self.assertEqual(len(self.r.samples["a"]),0)

    async def test_command_failure_visible_and_not_treated_as_feedback(self):
        self.r.config["shadow"]=False
        self.r.mode="heat"
        self.hass.services.fail=True
        await self.r.tick()
        self.assertEqual(self.r.reason,"Heater command failed")
        self.assertFalse(self.r.actual)

    async def test_boost_expires_and_away_overrides_boost(self):
        self.r.mode="heat"
        await self.r.change(preset="boost",boost_until=self.now.timestamp()+60)
        self.assertEqual(self.r.target_temperature,22)
        self.advance(61);await self.r.tick()
        self.assertEqual(self.r.preset,"comfort")
        self.set("zone.home","0")
        await self.r.change(preset="boost",boost_until=self.now.timestamp()+3600)
        self.advance(1201);await self.r.tick()
        self.assertEqual(self.r.target_temperature,18)

    async def test_manual_hold_preserves_presets_and_expires_to_sleep(self):
        await self.r.change(mode="heat",preset="sleep")
        presets={k:self.r.config[k] for k in ("comfort_temperature","away_temperature","sleep_temperature","boost_temperature")}
        await self.r.start_manual_hold(23)
        self.assertEqual(self.r.target_temperature,23)
        self.assertEqual(self.r.target_origin,"Manual hold")
        self.assertEqual(self.r.preset,"sleep")
        self.assertEqual({k:self.r.config[k]for k in presets},presets)
        self.assertEqual(self.r.comfort_temperature,21)
        self.advance(3600);await self.r.tick()
        self.assertFalse(self.r.manual_active())
        self.assertEqual(self.r.target_temperature,presets["sleep_temperature"])

    async def test_hourly_fit_during_room_or_group_trial_keeps_only_its_models(self):
        from unittest.mock import patch
        r=self.r
        r.config["shadow"]=False
        r.last_tick=now=self.now.timestamp()
        old=runtime.ThermalModel(2,.04,.1,1500,.16,.6,now-7200,500)
        new=runtime.replace(old,heat_rate=2.2,fitted_at=now)
        for rid in r.pids:
            r.models[rid]=old
            r.applied[rid]=old.fitted_at
            r.samples[rid].append(runtime.Sample(now,20,5,1))
        a=r.adaptation["a"]
        a._trial={"gains":old.gains(),"scale":1.0,"score":.3}
        with patch.object(runtime,"identify",return_value=(new,"Accepted")):
            await r.fit()
            self.assertIs(r.models["a"],old)
            self.assertTrue(a.evaluating)
            self.assertIs(r.models["b"],new)
            self.assertIs(r.models["_average"],new)
            r.group_adaptation_members=("a","b")
            r.group_adaptation._trial=dict(a._trial)
            a.pause()
            r.models["b"]=old
            await r.fit()
            self.assertIs(r.models["a"],old)
            self.assertIs(r.models["b"],old)
            r.group_adaptation.pause()
            await r.fit()
            self.assertIs(r.models["a"],new)

    async def test_first_model_and_refit_preserve_real_integral_and_minimum_off(self):
        from unittest.mock import patch
        r=self.r
        r.config["shadow"]=False
        r.mode="heat"
        r.source="a"
        r.last_early_fit=self.now.timestamp()
        self.set("sensor.a","20.4","°C")
        await r.tick()
        pid=r.pids["a"]
        prior=pid.integral
        model=runtime.ThermalModel(2.1,.045,.12,1500,.1,.7,self.now.timestamp(),600)
        with patch.object(runtime,"identify",return_value=(model,"Accepted")):
            await r.fit()
        self.assertAlmostEqual(pid.integral,prior)
        self.assertLess(pid.transfer,0)
        self.advance(30)
        await r.tick()
        self.assertGreater(pid.integral,prior)
        self.assertFalse(r.proposed)
        self.assertGreater(pid.terms["transfer_hold_seconds"],0)
        self.assertEqual(r.control_diagnostics()["terms"]["gain_transfer"],pid.transfer)
        self.advance(30)
        self.set("sensor.a","24","°C")
        await r.tick()
        self.assertFalse(r.proposed)
        self.assertEqual(pid.transfer,0)

    async def test_average_baseline_only_for_unlearned_cold_auto_room(self):
        r=self.r
        r.mode="heat";r.source="a";r.config["shadow"]=False
        r.last_early_fit=self.now.timestamp()
        self.set("sensor.a","20.75","°C")
        model=runtime.ThermalModel(1.8,.04,.05,1200,.1,.6,self.now.timestamp(),500)
        r.models["_average"]=model
        r.applied["_average"]=model.fitted_at
        await r.tick()
        self.assertAlmostEqual(r.pids["a"].terms["feedforward"],.75*model.feedforward(21,5))
        self.assertEqual(r.outdoor_compensation()["status"],"Temporary Average baseline")
        self.assertLessEqual(r.duty,.31)
        self.assertNotIn("a",r.applied)
        for blocked in ("manual","missing","warm","expired","shadow","outdoor"):
            with self.subTest(blocked=blocked):
                r.config["shadow"]=blocked=="shadow"
                r.rooms[0]["tuning_mode"]="manual" if blocked=="manual" else "auto"
                self.set("sensor.a", "21.2" if blocked=="warm" else "20.75","°C")
                self.set("sensor.b","unavailable" if blocked=="missing" else "22","°C")
                self.set("sensor.outdoor","unknown" if blocked=="outdoor" else "5","°C")
                r.models["_average"]=runtime.replace(model,fitted_at=model.fitted_at-15*86400) if blocked=="expired" else model
                self.advance(30);await r.tick()
                self.assertEqual(r.pids["a"].terms["feedforward"],0)
                self.assertFalse(r.fallback)

    async def test_falling_auto_room_brings_a_small_request_forward(self):
        r=self.r
        r.mode="heat";r.source="a";r.config["shadow"]=False
        r.last_early_fit=self.now.timestamp()
        for i in range(21):
            self.set("sensor.a",str(21.06-i*.01),"°C")
            await r.tick()
            if i<20:
                self.assertFalse(r.proposed)
            self.advance(30)
        self.assertTrue(r.proposed)
        self.assertTrue(r.room_data["a"]["falling_room_start"])
        self.assertLess(r.duty,.1)
        self.set("sensor.a","24","°C")
        await r.tick()
        self.assertFalse(r.proposed)

    async def test_blended_room_keeps_raw_protection_and_skips_partial_training(self):
        r=self.r
        r.mode="heat";r.source="a";r.config["shadow"]=False
        r.last_early_fit=self.now.timestamp()
        r.rooms[0]["temperature_sensors"]=["sensor.a","sensor.c"]
        self.set("sensor.a","22.9","°C");self.set("sensor.c","22.9","°C")
        await r.tick()
        self.advance(30);self.set("sensor.a","23.2","°C")
        await r.tick()
        self.assertLess(r.current_temperature,23)
        self.assertTrue(r.guard_data["a"]["hot"])
        self.assertAlmostEqual(r.samples["a"][-1].reference,23.05)
        self.advance(30);self.set("sensor.a","unavailable")
        await r.tick()
        self.assertEqual(r.current_temperature,22.9)
        self.assertEqual(len(r.samples["a"]),2)
        self.assertEqual(len(r.samples["_average"]),2)
        self.advance(30);self.set("sensor.a","31","°C")
        await r.tick()
        self.assertEqual(r.reason,"Safety temperature limit")

    async def test_manual_increase_starts_a_protected_pulse_mid_window(self):
        self.r.mode="heat";self.r.source="a"
        await self.r.tick()
        self.assertFalse(self.r.proposed)
        self.advance(600)
        await self.r.start_manual_hold(21.1)
        self.assertTrue(self.r.proposed)
        self.assertEqual(self.r.comfort_temperature,21)
        self.assertEqual(self.r.manual_until,self.now.timestamp()+3600)

    async def test_manual_hold_restores_original_deadline_and_off_cancels(self):
        await self.r.change(mode="heat",preset="away")
        await self.r.start_manual_hold(23)
        until=self.r.manual_until;saved=self.r.saved()
        self.advance(600)
        self.r=runtime.Runtime(self.hass,self.entry);self.r.store.data=saved
        await self.r.start()
        self.assertEqual(self.r.manual_until,until)
        self.assertEqual(self.r.target_temperature,23)
        self.assertEqual(self.r.preset,"away")
        self.assertFalse(self.r.proposed)  # restart gets a fresh minimum off time
        await self.r.change(mode="off")
        self.assertIsNone(self.r.manual_temperature)
        self.assertEqual(self.r.store.data["manual_hold"]["until"],0)

    async def test_explicit_preset_cancels_hold_and_native_schedule_resumes(self):
        self.r.mode="heat"
        self.r.config["schedules"]=[{"id":"week","entity_id":"","name":"Weekly","source":"Average","target":22,"preheat":False,"priority":0,"data_temperature_unit":"°C","weekly":{"sunday":[{"from":"00:00:00","to":"23:59:59"}]}}]
        await self.r.start_manual_hold(23)
        self.assertEqual(self.r.target_temperature,23)
        self.assertEqual(self.r.schedule_plans,[])
        await self.r.change(preset="comfort")
        self.assertFalse(self.r.manual_active())
        self.assertEqual(self.r.target_temperature,22)

    async def test_legacy_dial_override_migrates_to_hold_not_comfort_preset(self):
        self.r.store.data={"control_signature":self.r.control_signature(),"mode":"heat","preset":"comfort","comfort_temperature":23}
        await self.r.start()
        self.assertEqual(self.r.comfort_temperature,21)
        self.assertEqual(self.r.target_temperature,23)
        self.assertTrue(self.r.manual_active())

    async def test_bad_or_expired_holds_cannot_restore_heat_request(self):
        for hold in ([1],{"temperature":23,"until":self.now.timestamp()-1},
                     {"temperature":float("nan"),"until":self.now.timestamp()+600},
                     {"temperature":23,"until":self.now.timestamp()+90000}):
            r=runtime.Runtime(self.hass,self.entry)
            r.store.data={"control_signature":r.control_signature(),"mode":"heat","preset":"comfort","preset_storage_version":1,"manual_hold":hold}
            await r.start()
            self.assertFalse(r.manual_active())
            self.assertEqual(r.target_temperature,21)
            await r.stop()

    async def test_missing_outdoor_does_not_invent_training_data(self):
        self.set("sensor.outdoor","unavailable")
        await self.r.tick()
        self.assertEqual(len(self.r.samples["a"]),0)

    async def test_manual_off_bypasses_minimum_on_time(self):
        self.r.config["shadow"]=False
        self.r.mode="heat"
        self.set("switch.heat","on")
        await self.r.tick()
        await self.r.change(mode="off")
        self.assertEqual(self.hass.services.calls[-1][1],"turn_off")

    async def test_morning_overrides_sleep_occupancy_but_not_away(self):
        self.r.mode="heat"
        self.r.preset="sleep"
        self.r.config["schedules"]=[{"id":"morning","name":"Morning","entity_id":"",
            "weekly":{"sunday":[{"from":"12:30","to":"13:30"}]},"source":"a","target":22,
            "data_temperature_unit":"°C","priority":0,"preheat":True}]
        await self.r.tick()
        self.assertEqual(self.r.reason,"Schedule preheat")
        self.assertEqual(self.r.target_temperature,22)
        await self.r.change(preset="away")
        self.assertEqual(self.r.target_temperature,18)

    async def test_new_and_legacy_install_without_saved_mode_starts_off(self):
        self.assertEqual(self.r.mode,"off")
        self.r.store.data={"preset":"boost","source":"nonexistent","targets":{},"models":{}}
        await self.r.start()
        self.assertEqual(self.r.preset,"comfort")
        self.assertEqual(self.r.source,"Auto")
        self.assertEqual(self.r.mode,"off")
        await self.r.stop()

    async def test_restart_restores_heat_intent_but_waits_full_minimum_off(self):
        self.set("sensor.a","10","°C");self.set("sensor.b","10","°C")
        self.r.store.data={"mode":"heat","control_signature":self.r.control_signature()}
        await self.r.start()
        self.assertEqual(self.r.mode,"heat")
        self.assertFalse(self.r.proposed)
        self.advance(299);await self.r.tick()
        self.assertFalse(self.r.proposed)
        self.advance(1);await self.r.tick()
        self.assertTrue(self.r.proposed)
        self.assertEqual(self.hass.services.calls,[])  # Shadow remains Shadow.
        await self.r.stop()

    async def test_restored_heat_confirms_on_relay_is_off_before_starting_timer(self):
        self.r.config["shadow"]=False
        self.set("switch.heat","on")
        self.set("sensor.a","10","°C");self.set("sensor.b","10","°C")
        self.r.store.data={"mode":"heat","control_signature":self.r.control_signature()}
        await self.r.start()
        self.assertTrue(self.r.startup_pending)
        self.assertFalse(self.r.proposed)
        self.assertEqual(self.hass.services.calls[-1][1],"turn_off")
        self.advance(30);self.set("switch.heat","off");await self.r.tick()
        self.assertFalse(self.r.startup_pending)
        self.advance(299);await self.r.tick()
        self.assertFalse(self.r.proposed)
        self.advance(1);await self.r.tick()
        self.assertTrue(self.r.proposed)
        await self.r.stop()

    async def test_saved_off_unknown_mode_or_changed_equipment_does_not_resume_heat(self):
        for mode,signature in (("off",self.r.control_signature()),("invalid",self.r.control_signature()),
                               ("heat",["switch.changed",True]),("heat",["switch.heat",False])):
            r=runtime.Runtime(self.hass,self.entry)
            r.store.data={"mode":mode,"control_signature":signature}
            await r.start()
            self.assertEqual(r.mode,"off")
            self.assertFalse(r.proposed)
            await r.stop()

    async def test_mode_changes_are_persisted_immediately(self):
        await self.r.change(mode="heat")
        self.assertEqual(self.r.store.data["mode"],"heat")
        self.assertEqual(self.r.store.data["control_signature"],self.r.control_signature())
        await self.r.change(mode="off")
        self.assertEqual(self.r.store.data["mode"],"off")

    async def test_storage_failure_does_not_prevent_manual_off_command(self):
        self.r.config["shadow"]=False
        self.r.mode="heat"
        self.set("switch.heat","on")
        async def fail_save(data):raise OSError("storage unavailable")
        self.r.store.async_save=fail_save
        with self.assertRaises(OSError):
            await self.r.change(mode="off")
        self.assertFalse(self.r.proposed)
        self.assertEqual(self.hass.services.calls[-1][1],"turn_off")

    async def test_restored_heat_still_obeys_warm_room_cutoff(self):
        self.set("sensor.a","25","°C")
        self.r.store.data={"mode":"heat","control_signature":self.r.control_signature()}
        await self.r.start()
        self.assertEqual(self.r.mode,"heat")
        self.assertFalse(self.r.proposed)
        self.assertIn("Warm room protection",self.r.reason)
        await self.r.stop()

    async def test_restored_heat_does_not_energize_unknown_relay(self):
        self.r.config["shadow"]=False
        self.set("switch.heat","unavailable")
        self.r.store.data={"mode":"heat","control_signature":self.r.control_signature()}
        await self.r.start()
        self.assertEqual(self.r.mode,"heat")
        self.assertEqual(self.r.reason,"Heater unavailable")
        self.assertFalse(self.r.proposed)
        self.assertTrue(all(c[1]=="turn_off" for c in self.hass.services.calls))
        await self.r.stop()

    async def test_each_room_has_independent_manual_gains(self):
        self.entry.data["rooms"][0].update(kp=0.4,ki=0.00002,kd=20,tuning_mode="manual")
        self.entry.data["rooms"][1].update(kp=0.1,ki=0.00001,kd=0,tuning_mode="auto")
        r=runtime.Runtime(self.hass,self.entry)
        self.assertEqual(r.pids["a"].kp,0.4)
        self.assertEqual(r.pids["b"].kp,0.1)

    async def test_average_uses_dedicated_pid_not_mean_room_outputs(self):
        self.r.mode="heat"
        self.r.source="Average"
        self.r.pids["_average"].kp=0.6
        self.r.pids["_average"].ki=0
        self.set("sensor.a","19","°C")
        self.set("sensor.b","21","°C")
        await self.r.tick()
        self.assertAlmostEqual(self.r.duty,0.6)
        self.assertEqual(self.r.room_data["a"]["duty"],0)
        self.assertEqual(self.r.room_data["b"]["duty"],0)
        self.assertTrue(self.r.room_data["_average"]["active"])

    async def test_average_own_tuning_and_incomplete_membership_fallback(self):
        self.r.config["average_tuning_mode"]="auto"
        self.r.plants[-1]["tuning_mode"]="auto"
        model=runtime.ThermalModel(1.8,0.06,0.15,1800,0.1,0.9,self.now.timestamp(),800)
        self.r.models["_average"]=model
        self.r.mode="heat"
        self.r.source="Average"
        await self.r.tick()
        self.assertEqual(self.r.pids["_average"].kp,model.gains()[0])
        self.assertIn("_average",self.r.applied)
        self.set("sensor.b","unknown")
        self.advance(30);await self.r.tick()
        self.assertEqual(self.r.pids["_average"].kp,0.2)
        self.assertNotIn("_average",self.r.applied)
        self.assertFalse(self.r.room_data["_average"]["complete_membership"])

    async def test_average_membership_change_does_not_create_derivative_kick(self):
        self.r.mode="heat"
        self.r.source="Average"
        await self.r.tick()
        self.set("sensor.b","unknown")
        self.advance(30);await self.r.tick()
        self.assertEqual(self.r.pids["_average"].derivative,0)

    async def test_average_does_not_learn_from_partial_membership(self):
        self.r.config["shadow"]=False
        self.r.mode="heat"
        self.set("sensor.b","unknown")
        await self.r.tick()
        self.assertEqual(len(self.r.samples["_average"]),0)
        self.assertEqual(len(self.r.samples["a"]),1)

    async def test_brief_sensor_outage_starts_new_learning_segment(self):
        self.r.config["shadow"]=False
        self.r.mode="heat"
        await self.r.tick()
        self.set("sensor.b","unknown")
        self.advance(30);await self.r.tick()
        self.set("sensor.b","22","°C")
        self.advance(30);await self.r.tick()
        self.assertNotEqual(self.r.samples["b"][0].segment,self.r.samples["b"][-1].segment)
        self.assertNotEqual(self.r.samples["_average"][0].segment,self.r.samples["_average"][-1].segment)

    async def test_average_signature_survives_json_roundtrip(self):
        import json
        signature=self.r.signature(self.r.plants[-1])
        self.assertEqual(json.loads(json.dumps(signature)),signature)

    async def test_validated_tune_applies_only_to_auto_room(self):
        self.r.config["shadow"]=False
        self.r.rooms[0]["tuning_mode"]="manual"
        self.r.rooms[1]["tuning_mode"]="auto"
        model=runtime.ThermalModel(1.8,0.06,0.15,1800,0.1,0.9,self.now.timestamp(),800)
        original=runtime.identify
        runtime.identify=lambda *a:(model,"Validated")
        self.r.samples["b"].append(runtime.Sample(self.now.timestamp(), 20, 5, 0))
        try: await self.r.fit()
        finally:runtime.identify=original
        self.assertEqual(self.r.pids["a"].kp,0.2)
        self.assertAlmostEqual(self.r.pids["b"].kp,.3)
        self.assertNotIn("a",self.r.applied)
        self.assertIn("b",self.r.applied)

    async def test_invalid_cycle_config_rejected(self):
        self.entry.options={"pwm_seconds":120}
        with self.assertRaises(ValueError):runtime.Runtime(self.hass,self.entry)

    async def test_native_schedule_reader_does_not_send_switch_commands_in_shadow(self):
        self.r.mode="heat"
        self.set("schedule.morning","off")
        self.r.config["schedules"]=[{"id":"native","name":"Morning","entity_id":"schedule.morning",
            "source":"Average","target":22,"priority":0,"preheat":True,"data_temperature_unit":"°F"}]
        self.hass.services.schedule_response={"schedule.morning":{"sunday":[{"from":"12:30","to":"13:30",
            "data":{"temperature":72,"source":"A"}}]}}
        await self.r.tick()
        self.assertEqual(self.r.reason,"Schedule preheat")
        self.assertAlmostEqual(self.r.target_temperature,(72-32)/1.8)
        self.assertTrue(self.hass.services.calls)
        self.assertTrue(all(c[0]=="schedule" for c in self.hass.services.calls))

    async def test_unavailable_native_helper_does_not_run_cached_schedule(self):
        self.r.mode="heat"
        self.set("schedule.morning","unavailable")
        self.r.config["schedules"]=[{"id":"native","name":"Morning","entity_id":"schedule.morning",
            "source":"Average","target":25,"priority":0,"preheat":True,"data_temperature_unit":"°F"}]
        self.r.schedule_cache["schedule.morning"]={"sunday":[{"from":"11:00","to":"14:00"}]}
        await self.r.tick()
        self.assertEqual(self.r.reason,"Room control")
        self.assertEqual(self.r.target_temperature,21)
        self.assertIn("unavailable",self.r.schedule_status["native"])

    async def test_observations_restore_before_a_model_exists(self):
        self.entry.data["shadow"]=False
        self.r.config["shadow"]=False
        self.r.mode="heat"
        await self.r.tick()
        data=self.r.saved()
        self.assertFalse(data["models"])
        new=runtime.Runtime(self.hass,self.entry)
        new.store.data=data
        await new.start()
        self.assertGreaterEqual(len(new.samples["a"]),2)
        await new.stop()

    async def test_auto_follows_one_room_with_single_target_and_medium_delay(self):
        self.r.config["occupancy_margin"]=0
        self.r.mode="heat"
        self.r.comfort_temperature=22.5
        self.set("binary_sensor.a","on")
        self.set("binary_sensor.b","off")
        for _ in range(60):
            self.advance(30);await self.r.tick()
        self.assertEqual(self.r.active_source,"A")
        self.assertEqual(self.r.current_temperature,20)
        self.set("binary_sensor.a","off");self.set("binary_sensor.b","on")
        for _ in range(30):
            self.advance(30);await self.r.tick()
        self.assertEqual(self.r.active_source,"A")
        self.advance(30);await self.r.tick()
        self.assertEqual(self.r.active_source,"B")
        self.assertEqual(self.r.target_temperature,22.5)
        self.assertEqual(self.r.current_temperature,22)
        await self.r.change(source="Average")
        self.assertEqual(self.r.active_source,"Average")
        self.assertEqual(self.r.target_temperature,22.5)

    async def test_legacy_saved_target_becomes_one_setpoint_on_restart(self):
        self.r.store.data={"targets":{"a":22,"b":19},"preset":"comfort"}
        await self.r.start()
        self.assertEqual(self.r.comfort_temperature,22)
        self.assertEqual(self.r.target_temperature,22)
        self.assertNotIn("targets",self.r.saved())
        await self.r.stop()

    async def test_group_pid_controls_mean_without_clipped_room_output_bias(self):
        self.r.mode="heat"
        self.r.config["room_buffer"]=0
        self.set("sensor.a","18","°C");self.set("sensor.b","24","°C")
        self.set("binary_sensor.a","on");self.set("binary_sensor.b","on")
        self.r.occupancy["a"].moving_average(True,1800)
        self.r.occupancy["b"].moving_average(True,1800)
        await self.r.tick()
        self.assertEqual(self.r.active_source,"A + B")
        self.assertEqual(self.r.current_temperature,21)
        self.assertEqual(self.r.target_temperature,21)
        self.assertEqual(self.r.duty,0)
        self.assertTrue(self.r.group_data["active"])
        self.assertEqual(self.r.pids["a"].output,0)

    async def test_group_membership_change_does_not_create_derivative_kick(self):
        self.r.mode="heat"
        self.set("binary_sensor.a","on");self.set("binary_sensor.b","on")
        self.r.occupancy["a"].moving_average(True,1800)
        self.r.occupancy["b"].moving_average(True,1800)
        await self.r.tick()
        self.r.group_pid.integral=0.5;self.r.group_pid.derivative=0.1
        self.set("sensor.b","unknown")
        self.advance(30);await self.r.tick()
        self.assertEqual(self.r.group_pid.derivative,0)
        self.assertEqual(self.r.group_pid.integral,0)
        self.assertEqual(self.r.active_source,"A")

    async def test_cold_unselected_room_requests_heat_but_warm_room_wins(self):
        self.r.mode="heat";self.r.source="a"
        self.r.config["room_buffer"]=1
        self.set("sensor.a","21.5","°C");self.set("sensor.b","18","°C")
        await self.r.tick()
        self.assertGreater(self.r.duty,0)
        self.assertIn("Cold room protection",self.r.reason)
        self.set("sensor.a","22.1","°C")
        self.advance(30);await self.r.tick()
        self.assertEqual(self.r.duty,0)
        self.assertFalse(self.r.proposed)
        self.assertIn("Warm room protection",self.r.reason)
        self.assertTrue(self.r.guard_data["b"]["cold"])

    async def test_guards_follow_away_target_and_never_start_an_off_controller(self):
        self.set("sensor.a","15","°C")
        await self.r.change(preset="away")
        self.assertEqual(self.r.guard_data["a"]["lower"],16)
        self.assertEqual(self.r.duty,0)
        self.assertFalse(self.r.proposed)

    async def test_immediate_user_changes_do_not_add_occupancy_history(self):
        self.set("binary_sensor.a","on")
        await self.r.tick()
        previous=self.r.occupancy["a"].score
        await self.r.change(source="Average")
        await self.r.change(source="Auto")
        self.assertEqual(self.r.occupancy["a"].score,previous)

    def morning_block(self, source="Average"):
        self.r.config["schedules"]=[{"id":"morning","name":"Morning","entity_id":"",
            "weekly":{"sunday":[{"from":"15:00","to":"16:00"}]},"source":source,"target":20,
            "data_temperature_unit":"°C","priority":0,"preheat":True}]

    async def test_restart_rejects_partial_average_then_replans_from_learned_model(self):
        self.morning_block()
        self.r.config.update(sleep_room="a",sleep_temperature=18,shadow=False)
        self.r.store.data={"mode":"heat","preset":"sleep","control_signature":self.r.control_signature()}
        self.r.models[runtime.AVERAGE]=runtime.ThermalModel(3,.04,0,600,.1,.9,self.now.timestamp(),800)
        self.set("sensor.a","18.5","°C")
        self.set("sensor.b","unavailable")
        await self.r.start()
        for value,age,restored in (("unknown",0,False),("19",0,True),("19",12000,False)):
            self.assertEqual(self.r.target_temperature,18)
            self.assertEqual(self.r.active_source,"A")
            self.assertFalse(self.r.preheat_latches)
            self.assertFalse(self.r.schedule_plans[0]["active"])
            self.assertIsNone(self.r.schedule_plans[0]["estimated_start"])
            self.assertEqual(self.r.schedule_plans[0]["waiting_for"],["B"])
            self.advance(5)
            self.set("sensor.b",value,"°C",age)
            self.hass.values["sensor.b"].attributes["restored"]=restored
            await self.r.tick()
        self.assertFalse(self.r.preheat_latches)
        self.set("sensor.b","19","°C")
        self.advance(5);await self.r.tick()
        plan=self.r.schedule_plans[0]
        self.assertEqual(plan["confidence"],"learned")
        self.assertGreater(plan["estimated_start"],self.now.timestamp())
        self.assertFalse(self.r.preheat_latches)
        self.assertEqual(self.r.target_temperature,18)
        self.assertFalse(any(call[1]=="turn_on" for call in self.hass.services.calls))
        await self.r.stop()

    async def test_waiting_for_average_keeps_cold_protection_and_relay_interlocks(self):
        self.entry.data["rooms"].append(room("c"))
        self.r=runtime.Runtime(self.hass,self.entry)
        self.morning_block()
        self.r.config.update(sleep_room="a",sleep_temperature=18,room_buffer=2,shadow=False)
        self.r.store.data={"mode":"heat","preset":"sleep","control_signature":self.r.control_signature()}
        self.set("sensor.a","18.2","°C")
        self.set("sensor.b","12","°C")
        await self.r.start()
        self.assertEqual(self.r.target_temperature,18)
        self.assertEqual(self.r.guard_data["b"]["lower"],16)
        self.assertEqual(self.r.reason,"Cold room protection: B")
        self.assertGreater(self.r.duty,0)
        self.assertFalse(self.r.proposed)
        self.advance(self.r.relay.min_off);await self.r.tick()
        self.assertTrue(self.r.proposed)
        self.assertEqual(self.hass.services.calls[-1][1],"turn_on")
        self.assertFalse(self.r.preheat_latches)
        self.set("sensor.a","20.5","°C")
        self.advance(5);await self.r.tick()
        self.assertEqual(self.r.reason,"Warm room protection: A")
        self.assertFalse(self.r.proposed)
        await self.r.stop()

    async def test_alarm_auto_waits_for_all_inputs_then_starts_if_due(self):
        self.r.config.update(morning_enabled=True,alarm_sensors=["sensor.alarm"],morning_source="Auto",
                             morning_target=21,sleep_temperature=18,sleep_room="a",shadow=False)
        self.set("sensor.alarm","2026-10-11T12:30:00+00:00")
        self.r.rooms[1]["temperature_sensors"].append("sensor.extra")
        self.set("sensor.outdoor","unknown")
        self.set("sensor.b","18","°C")
        await self.r.change(mode="heat",preset="sleep")
        self.assertEqual(self.r.morning_plan["status"],"waiting_for_sensors")
        self.assertEqual(self.r.morning_plan["waiting_for"],["B","Outdoor temperature"])
        self.set("sensor.extra","18","°C")
        self.advance(30);await self.r.tick()
        self.assertEqual(self.r.morning_plan["waiting_for"],["Outdoor temperature"])
        self.assertFalse(self.r.preheat_latches)
        self.set("sensor.outdoor","5","°C")
        self.advance(5);await self.r.tick()
        self.assertEqual(self.r.reason,"Schedule preheat")
        self.assertEqual(self.r.morning_plan["confidence"],"fallback")
        self.assertTrue(self.r.preheat_latches)
        self.set("sensor.b","unknown")
        self.advance(5);await self.r.tick()
        self.assertEqual(self.r.reason,"Schedule preheat")

    async def test_startup_wait_does_not_block_scheduled_block_or_unrelated_room(self):
        self.set("sensor.a","18","°C");self.set("sensor.b","unknown")
        self.r.config.update(sleep_temperature=18,outdoor_sensor="")
        self.morning_block()
        await self.r.change(mode="heat",preset="sleep")
        self.assertFalse(self.r.preheat_latches)
        self.advance(3*3600)
        self.set("sensor.a","18","°C")
        await self.r.tick()
        self.assertEqual(self.r.reason,"Scheduled comfort")
        self.assertEqual(self.r.target_temperature,20)
        self.morning_block("a")
        self.r.config["schedules"][0]["weekly"]["sunday"][0].update({"from":"15:30"})
        self.advance(5);await self.r.tick()
        self.assertEqual(self.r.reason,"Schedule preheat")
        self.assertEqual(self.r.active_source,"A")

    async def test_alarm_preheat_latches_target_and_expires_without_changing_comfort(self):
        deadline=self.now.timestamp()+1800
        self.r.config.update(morning_enabled=True,alarm_sensors=["sensor.alarm"],morning_source="a",
                             morning_target=22,morning_duration=60)
        self.set("sensor.alarm",datetime.fromtimestamp(deadline,timezone.utc).isoformat())
        await self.r.change(mode="heat")
        self.assertEqual(self.r.reason,"Schedule preheat")
        self.assertEqual(self.r.target_temperature,22)
        self.assertEqual(self.r.active_source,"A")
        self.assertEqual(self.hass.services.calls,[])
        self.set("sensor.a","22","°C")
        self.advance(30);await self.r.tick()
        self.assertEqual(self.r.target_temperature,22)
        self.assertTrue(self.r.schedule_plans[0]["active"])
        self.advance(1800)
        self.set("sensor.alarm","unknown")
        await self.r.tick()
        self.assertEqual(self.r.reason,"Scheduled comfort")
        self.advance(3600);await self.r.tick()
        self.assertEqual(self.r.target_temperature,21)
        self.assertEqual(self.r.comfort_temperature,21)

    async def test_wake_average_preheats_before_deadline_and_keeps_pid_and_limits(self):
        deadline=self.now.timestamp()+3600
        self.r.config.update(morning_enabled=True,alarm_sensors=["sensor.alarm"],morning_source="Average",
                             morning_target=20,sleep_temperature=18.333333333,morning_duration=60)
        self.set("sensor.a","19","°C");self.set("sensor.b","20.6","°C")
        self.set("sensor.alarm",datetime.fromtimestamp(deadline,timezone.utc).isoformat())
        await self.r.change(mode="heat",preset="sleep")
        self.assertEqual(self.r.reason,"Schedule preheat")
        self.assertAlmostEqual(self.r.target_temperature,20)
        self.assertAlmostEqual(self.r.duty,.8)
        self.assertTrue(self.r.morning_plan["selected"])
        self.assertEqual(self.r.morning_plan["status"],"shadow")
        self.assertFalse(self.hass.services.calls)
        self.assertEqual(self.r.relay.min_on,self.r.config["min_on_seconds"])
        self.assertEqual(self.r.relay.min_off,self.r.config["min_off_seconds"])

    async def test_warm_wake_room_shows_readiness_without_false_start_time(self):
        deadline=self.now.timestamp()+1800
        self.r.config.update(morning_enabled=True,alarm_sensors=["sensor.alarm"],morning_source="b",morning_target=20)
        self.set("sensor.a","19","°C");self.set("sensor.b","20.6","°C")
        self.set("sensor.alarm",datetime.fromtimestamp(deadline,timezone.utc).isoformat())
        await self.r.change(mode="heat",preset="sleep")
        plan=self.r.schedule_plans[0]
        self.assertFalse(plan["heat_needed"])
        self.assertIsNone(plan["estimated_start"])
        self.assertEqual(plan["status"],"at_target")
        self.assertFalse(plan["active"])
        self.assertFalse(self.r.preheat_latches)
        self.assertEqual(self.r.morning_plan["source_name"],"B")

    async def test_alarm_preview_survives_overrides_but_cannot_command_heat(self):
        deadline=self.now.timestamp()+7200
        self.r.config.update(morning_enabled=True,alarm_sensors=["sensor.alarm"],morning_source="a",morning_target=22)
        self.set("sensor.alarm",datetime.fromtimestamp(deadline,timezone.utc).isoformat())
        await self.r.tick()
        self.assertEqual(self.r.morning_plan["status"],"off")
        self.assertFalse(self.r.proposed)
        await self.r.change(mode="heat",preset="away")
        self.assertEqual(self.r.morning_plan["status"],"away")
        self.assertFalse(self.r.schedule_plans)
        await self.r.start_manual_hold(20)
        self.assertEqual(self.r.morning_plan["status"],"manual_hold")
        self.set("sensor.alarm","unknown")
        self.advance(30);await self.r.tick()
        self.assertIsNone(self.r.morning_plan)

    async def test_alarm_cancellation_away_boost_off_and_warm_guard(self):
        deadline=self.now.timestamp()+1800
        self.r.config.update(morning_enabled=True,alarm_sensors=["sensor.alarm"],morning_source="a",morning_target=22)
        self.set("sensor.alarm",datetime.fromtimestamp(deadline,timezone.utc).isoformat())
        await self.r.tick()
        self.assertEqual(self.r.duty,0)
        self.assertFalse(self.r.proposed)
        await self.r.change(mode="heat")
        self.set("sensor.alarm","unknown")
        self.advance(30);await self.r.tick()
        self.assertFalse(self.r.schedule_plans)
        self.assertEqual(self.r.target_temperature,21)
        self.set("sensor.alarm",datetime.fromtimestamp(deadline,timezone.utc).isoformat())
        await self.r.change(preset="away")
        self.assertFalse(self.r.schedule_plans)
        await self.r.change(preset="boost",boost_until=self.now.timestamp()+600)
        self.assertFalse(self.r.schedule_plans)
        self.set("sensor.b","25","°C")
        await self.r.change(preset="comfort")
        self.assertEqual(self.r.reason,"Warm room protection: B")
        self.assertEqual(self.r.duty,0)

    async def test_defaults_auto_and_explicit_manual_survives_global_buffer_migration(self):
        self.assertEqual(self.r.config["average_tuning_mode"],"auto")
        self.assertTrue(all(r["tuning_mode"]=="auto" for r in self.r.rooms))
        self.entry.data["rooms"][0].update(tuning_mode="manual",kp=0.45,hot_buffer=1,cold_buffer=3)
        migrated=runtime.Runtime(self.hass,self.entry)
        self.assertEqual(migrated.rooms[0]["tuning_mode"],"manual")
        self.assertEqual(migrated.pids["a"].kp,0.45)
        self.assertEqual(migrated.config["room_buffer"],1)
        self.assertNotIn("hot_buffer",migrated.rooms[0])

    async def test_learned_alarm_deadline_supplies_needed_heat_and_respects_coast(self):
        deadline=self.now.timestamp()+3600
        self.r.config.update(morning_enabled=True,alarm_sensors=["sensor.alarm"],morning_source="a",morning_target=22)
        self.r.models["a"]=runtime.ThermalModel(1.8,0.06,0.15,1800,0.1,0.9,self.now.timestamp(),800)
        self.set("sensor.alarm",datetime.fromtimestamp(deadline,timezone.utc).isoformat())
        await self.r.change(mode="heat")
        self.assertEqual(self.r.schedule_plans[0]["confidence"],"learned")
        self.assertEqual(self.r.duty,1)
        self.set("sensor.a","21.9","°C")
        self.advance(30);await self.r.tick()
        self.assertEqual(self.r.duty,0)

    async def test_alarm_and_native_schedule_share_priority_arbitration(self):
        deadline=self.now.timestamp()+1800
        self.r.config.update(morning_enabled=True,alarm_sensors=["sensor.alarm"],morning_source="a",morning_target=24)
        self.set("sensor.alarm",datetime.fromtimestamp(deadline,timezone.utc).isoformat())
        self.set("schedule.day","on")
        binding={"id":"day","name":"Day","entity_id":"schedule.day","source":"a",
                 "target":23,"data_temperature_unit":"°C","preheat":True,"priority":0}
        self.r.config["schedules"]=[binding]
        self.hass.services.schedule_response={"schedule.day":{"sunday":[{"from":"00:00","to":"23:59"}]}}
        await self.r.change(mode="heat")
        self.assertEqual(self.r.target_temperature,24)
        binding["priority"]=20
        await self.r.change(mode="heat")
        self.assertEqual(self.r.target_temperature,23)

    async def test_global_buffer_migration_keeps_enabled_protection(self):
        self.entry.data["rooms"][0].update(hot_buffer=0,cold_buffer=0)
        self.entry.data["rooms"][1].update(hot_buffer=1.5,cold_buffer=3)
        self.assertEqual(runtime.Runtime(self.hass,self.entry).config["room_buffer"],1.5)
        self.entry.data["rooms"][1].update(hot_buffer=0,cold_buffer=0)
        self.assertEqual(runtime.Runtime(self.hass,self.entry).config["room_buffer"],0)

    async def test_bedtime_does_not_create_schedule_or_latch_preheat(self):
        self.r.config.update(morning_enabled=True,alarm_sensors=["sensor.alarm"],
                             alarm_window_start="03:00",alarm_window_end="12:00")
        self.set("sensor.alarm","2026-10-11T23:30:03Z")
        await self.r.change(mode="heat")
        self.assertFalse(self.r.schedule_plans)
        self.assertFalse(self.r.preheat_latches)
        self.assertEqual(self.r.target_temperature,self.r.comfort_temperature)
        self.assertIn("Outside wake-up window",self.r.morning.ignored["sensor.alarm"]["reason"])

    async def test_invalid_wake_windows_are_rejected(self):
        for start,end in (("03:00","03:00"),("25:00","12:00"),(None,"12:00"),("03:00+05:00","12:00")):
            self.entry.options={"alarm_window_start":start,"alarm_window_end":end}
            with self.assertRaises(ValueError):
                runtime.Runtime(self.hass,self.entry)

    async def test_valid_wake_deadline_can_preheat_before_allowed_alarm_window(self):
        self.now=self.now.replace(hour=2,minute=0)
        self.r.last_fit=self.now.timestamp()
        self.r.config.update(morning_enabled=True,alarm_sensors=["sensor.alarm"],morning_source="a",morning_target=22,
                             alarm_window_start="03:00",alarm_window_end="12:00")
        self.set("sensor.a","20","°C");self.set("sensor.b","20","°C")
        self.set("sensor.outdoor","5","°C")
        deadline=self.now.timestamp()+3600
        self.set("sensor.alarm",datetime.fromtimestamp(deadline,timezone.utc).isoformat())
        await self.r.change(mode="heat")
        self.assertEqual(self.r.reason,"Schedule preheat")
        self.assertEqual(self.r.schedule_plans[0]["start"],deadline)
        self.assertEqual(self.r.target_temperature,22)


if __name__=="__main__":unittest.main()
