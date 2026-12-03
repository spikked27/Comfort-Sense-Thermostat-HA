"""First-day estimates must generalize to later, independently held-out cycles."""
from collections import deque
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
import math
import random
import unittest
from test_control import control, learning
import test_runtime as boundary


def observations(hours=12, noise=0, delay=1800, heat_rate=.8):
    rng=random.Random(745)
    temperature=20.0
    lag=deque([0.0]*max(1,int(delay/30)))
    rows=[]
    runs=(600,1200,300,900,1500,0,1800,600,900,300,1500,1200)
    for i in range(hours*120+1):
        now=i*30
        on=float(now%1800 < runs[(now//1800)%len(runs)])
        measured=round((temperature+rng.gauss(0,noise))/.02)*.02
        rows.append(learning.Sample(now,measured,5,on))
        delivered=lag.popleft() if delay else on
        lag.append(on)
        equilibrium=5+heat_rate*delivered/.025
        temperature=equilibrium+(temperature-equilibrium)*math.exp(-.025/120)
    return rows


class EarlyLearningTests(unittest.TestCase):
    def test_first_day_learns_slow_heating_strength_and_delay(self):
        for delay in (900,1800,3600):
            with self.subTest(delay=delay):
                model,status=learning.identify_early(observations(12,delay=delay))
                self.assertIsNotNone(model,status)
                self.assertAlmostEqual(model.heat_rate,.8,delta=.18)
                self.assertAlmostEqual(model.delay,delay,delta=600)
                self.assertGreater(model.gains()[0],control.PID().kp*2)
                self.assertGreater(model.improvement,.35)
        self.assertIsNone(learning.identify(observations(12))[0])

    def test_can_progress_before_first_day_ends(self):
        model,status=learning.identify_early(observations(8))
        self.assertIsNotNone(model,status)

    def test_short_unexcited_noisy_and_failed_heat_are_rejected(self):
        self.assertIsNone(learning.identify_early(observations(5))[0])
        self.assertIsNone(learning.identify_early(observations(12,noise=.5))[0])
        self.assertIsNone(learning.identify_early(observations(12,heat_rate=0))[0])
        rows=[learning.Sample(i*30,20,5,1) for i in range(2000)]
        self.assertIsNone(learning.identify_early(rows)[0])

    def test_holdout_heat_failure_is_not_accepted(self):
        rows=observations(12)
        cutoff=int(len(rows)*.75)
        temperature=rows[cutoff].temperature
        rows[cutoff:]=[learning.Sample(r.time,temperature,5,r.heat) for r in rows[cutoff:]]
        self.assertIsNone(learning.identify_early(rows)[0])

    def test_no_usable_windows_across_segments(self):
        rows=observations(12)
        rows=[learning.Sample(r.time,r.temperature,r.outdoor,r.heat,int(r.time//600)) for r in rows]
        self.assertIsNone(learning.identify_early(rows)[0])


class LivePWMTests(unittest.TestCase):
    def test_rising_demand_extends_current_call_and_full_demand_continues(self):
        relay=control.Relay()
        relay.observe(-300,False)
        self.assertTrue(relay.decide(0,.55,False))
        relay.observe(0,True)
        self.assertTrue(relay.decide(600,.65,True))
        self.assertTrue(relay.decide(660,.65,True))
        self.assertTrue(relay.decide(750,.65,True))
        self.assertFalse(relay.decide(780,.65,True))
        relay=control.Relay();relay.observe(-300,False)
        self.assertTrue(relay.decide(0,.55,False));relay.observe(0,True)
        for now in range(30,3600,30):
            self.assertTrue(relay.decide(now,1,True),now)

    def test_falling_demand_stops_after_required_time_and_preserves_dwell(self):
        relay=control.Relay();relay.observe(-300,False)
        self.assertTrue(relay.decide(0,.8,False));relay.observe(0,True)
        self.assertTrue(relay.decide(180,.1,True))
        self.assertFalse(relay.decide(300,.1,True));relay.observe(300,False)
        self.assertFalse(relay.decide(330,1,False))
        self.assertTrue(relay.decide(600,1,False))


class EarlyRuntimeTests(unittest.IsolatedAsyncioTestCase):
    asyncSetUp=boundary.RuntimeTests.asyncSetUp
    asyncTearDown=boundary.RuntimeTests.asyncTearDown
    set=boundary.RuntimeTests.set
    advance=boundary.RuntimeTests.advance

    def prepare(self, controlled=True):
        self.r.config["shadow"]=False
        self.r.mode="heat"
        self.r.last_tick=self.now.timestamp()
        offset=self.now.timestamp()-12*3600
        for rid in self.r.samples:
            self.r.samples[rid].extend(boundary.runtime.Sample(s.time+offset,s.temperature,s.outdoor,s.heat,
                                                             controlled=controlled) for s in observations())

    async def test_first_day_tunes_room_and_average_but_preserves_manual(self):
        self.prepare()
        self.r.rooms[0]["tuning_mode"]="manual"
        await self.r.fit()
        self.assertFalse(self.r.models)
        self.assertEqual(self.r.pids["a"].kp,.2)
        self.assertAlmostEqual(self.r.pids["b"].kp,.25)
        self.assertAlmostEqual(self.r.pids["_average"].kp,.25)
        self.assertEqual(set(self.r.early_models),{"a","b","_average"})
        self.assertFalse(self.r.applied)  # early estimates cannot enable outdoor/deadline models
        await self.r.fit()
        self.assertAlmostEqual(self.r.pids["b"].kp,.25)  # unchanged evidence cannot compound gain steps

    async def test_shadow_and_uncontrolled_legacy_observations_do_not_tune(self):
        self.prepare(controlled=False)
        await self.r.fit()
        self.assertFalse(self.r.early_models)
        self.prepare()
        self.r.config["shadow"]=True
        await self.r.fit()
        self.assertFalse(self.r.early_models)
        self.r.samples["a"].clear()
        self.advance(30)
        await self.r.tick()
        self.assertFalse(self.r.samples["a"])
        self.assertIn("Shadow",self.r.learning_status["a"])

    async def test_early_gains_restore_only_for_matching_sensors(self):
        self.prepare()
        await self.r.fit()
        saved=self.r.saved()
        restored=boundary.runtime.Runtime(self.hass,self.entry)
        # Runtime and entry must have the same active-mode configuration.
        restored.config["shadow"]=False
        restored.store.data=saved
        await restored.start()
        self.assertAlmostEqual(restored.pids["a"].kp,.25)
        self.assertFalse(restored.proposed)
        await restored.stop()
        restored=boundary.runtime.Runtime(self.hass,self.entry)
        restored.config["rooms"][0]["temperature_sensors"]=["sensor.changed"]
        restored.store.data=saved
        await restored.start()
        self.assertNotIn("a",restored.early_models)
        self.assertEqual(restored.pids["a"].kp,.2)
        await restored.stop()


class FirstDayClosedLoopTests(unittest.IsolatedAsyncioTestCase):
    async def simulate(self, learn, heat_rate=1.2, loss=.04, delay_seconds=1800):
        now=datetime(2026,12,1,tzinfo=timezone.utc)
        hass=boundary.Hass()
        entry=SimpleNamespace(entry_id="first_day",data={"heater":"switch.heat","outdoor_sensor":"sensor.outdoor",
            "shadow":False,"rooms":[boundary.room()]},options={})
        r=boundary.runtime.Runtime(hass,entry);r.mode="heat";r.source="a"
        r.store.async_delay_save=lambda *args:None
        temperature=19.0;on=False
        lag=deque([0.0]*int(delay_seconds/30))
        first_update=None;readings=[];runs=[];switched=now.timestamp()
        for step in range(24*120):
            boundary.dt.utcnow=lambda:now
            def set_state(entity,state,unit=None):
                hass.values[entity]=SimpleNamespace(state=str(state),attributes={"unit_of_measurement":unit},
                                                    last_reported=now,last_updated=now)
            set_state("switch.heat","on" if on else "off")
            set_state("sensor.a",round(temperature/.02)*.02,"°C")
            set_state("sensor.outdoor",5,"°C")
            r.last_fit=r.last_early_fit=now.timestamp()
            await r.tick()
            if learn and step and step%120==0:
                await r.fit(full=False)
                if first_update is None and r.early_gains:first_update=step/120
            if r.proposed!=on:
                runs.append((on,now.timestamp()-switched))
                switched=now.timestamp()
            on=r.proposed
            delivered=lag.popleft();lag.append(float(on))
            equilibrium=5+heat_rate*delivered/loss
            temperature=equilibrium+(temperature-equilibrium)*math.exp(-loss/120)
            readings.append(temperature)
            now+=timedelta(seconds=30)
        await r.stop()
        return first_update,r,readings,runs

    async def test_first_day_progress_in_a_closed_loop_with_sensor_steps_and_delay(self):
        for heat,loss,delay in ((1.2,.04,1800),(.8,.025,3600),(1.2,.04,5400)):
            with self.subTest(delay=delay):
                first,r,temperatures,runs=await self.simulate(True,heat,loss,delay)
                self.assertIsNotNone(first)
                self.assertLess(first,24)
                self.assertNotAlmostEqual(r.pids["a"].kp,.2)
                self.assertLess(max(temperatures),22)
                self.assertLess(sum(abs(t-21) for t in temperatures[-6*120:])/(6*120),.5)
                self.assertTrue(all(duration>=300 for _,duration in runs[1:]),runs)


if __name__=="__main__":unittest.main()
