"""Sunrise, artificial-light, forecast-timing and model-identification regressions."""
import importlib.util
import math
from pathlib import Path
import sys
import unittest
from dataclasses import replace

ROOT=Path(__file__).resolve().parents[1]/'custom_components'/'comfort_sense'
def module(name):
    spec=importlib.util.spec_from_file_location('solar_test_'+name,ROOT/(name+'.py'))
    result=importlib.util.module_from_spec(spec);sys.modules[spec.name]=result;spec.loader.exec_module(result);return result
solar=module('solar');learning=module('learning')


class DaylightTests(unittest.TestCase):
    def test_sunrise_is_required_even_with_sunny_forecast_and_bright_lamps(self):
        room=solar.Daylight()
        self.assertEqual(room.observe(1000,2000,-.1,100,True),0)
        self.assertEqual(room.observe(1300,3000,0,100,True),0)
        self.assertEqual(room.observe(1600,4000,-1,100,True,True),0)

    def test_room_must_brighten_after_a_measured_night_baseline(self):
        room=solar.Daylight()
        self.assertEqual(room.observe(1000,400,10,100,True),-1)
        room.observe(1300,5,-1,100,False)
        self.assertEqual(room.observe(1600,12,1,100,True),0)
        self.assertAlmostEqual(room.observe(1900,1005,10,100,True),1)
        self.assertEqual(room.observe(2200,1005,10,100,False),-1)
        self.assertEqual(room.observe(2500,5000,10,100,True,True),-1)
        self.assertEqual(room.observe(2800,None,10,100,True),-1)
        self.assertEqual(room.observe(3100,float('nan'),10,100,True),-1)

    def test_sunset_clears_incoming_gain_and_profiles_do_not_extrapolate(self):
        room=solar.Daylight();room.observe(1000,0,-1,100,False)
        for now in [1300,1600,1900]:room.observe(now,1000,20,103,True)
        self.assertEqual(room.expected(2000,103),1)
        self.assertEqual(room.expected(2000,120),0)
        room.observe(2200,1000,-.1,103,True)
        self.assertEqual(room.feature,0)
        restored=solar.Daylight();restored.restore(room.saved(),2200)
        self.assertEqual(restored.expected(2200,103),1)
        self.assertEqual(restored.expected(2200+15*86400,103),0)

    def test_forecast_cannot_credit_solar_before_arrival_or_after_sunset(self):
        model=learning.ThermalModel(2,.05,0,300,.1,.9,1,1000,solar_rate=.8,solar_max=1)
        arriving=lambda t:1 if 3600<=t<7200 else 0
        forecast=solar.SolarForecast(model,0,arriving)
        self.assertAlmostEqual(forecast.project(18,5,1800,0),model.forecast(18,5,0,1800))
        self.assertGreater(forecast.project(18,5,7200,0),model.forecast(18,5,0,7200))
        after=solar.SolarForecast(model,7200,arriving)
        self.assertAlmostEqual(after.project(18,5,3600,0),model.forecast(18,5,0,3600))
        # The exact same sunny forecast gives no early-night demand reduction.
        self.assertAlmostEqual(forecast.duty_to_target(18,19,5,1800),
                               solar.SolarForecast(model,0,lambda t:0).duty_to_target(18,19,5,1800))

    def test_gain_offsets_feedforward_without_changing_pid_gains(self):
        model=learning.ThermalModel(2,.05,0,300,.1,.9,1,1000,solar_rate=.4,solar_max=1)
        before=model.gains();self.assertLess(model.feedforward(20,0,solar=1),model.feedforward(20,0))
        self.assertEqual(before,model.gains())
        self.assertEqual(model.feedforward(20,0,solar=-1),model.feedforward(20,0))
        self.assertEqual(model.feedforward(20,0,solar=100),model.feedforward(20,0,solar=1))

    def physics(self,solar_gain=.65):
        samples=[];temperature=19.0;dt=30;delay=900
        history=[]
        for t in range(0,5*86400,dt):
            hour=(t%86400)/3600
            daylight=max(0,math.sin((hour-7)/10*math.pi)) if 7<hour<17 else 0
            daylight*=1 if t<2*86400 else .7 if t<3*86400 else 1.2
            heat=float((t//900)%5<2)
            history.append(heat)
            delayed=history[max(0,len(history)-1-delay//dt)]
            outdoor=4+3*math.sin(t/86400*2*math.pi-.8)+t/(5*86400)
            samples.append(learning.Sample(t,temperature,outdoor,heat,sunlight=daylight))
            temperature+=(2*delayed-.07*(temperature-outdoor)+.12+solar_gain*daylight)*dt/3600
        return samples

    def test_joint_identification_separates_sunlight_from_furnace_heat(self):
        samples=self.physics()
        model,status=learning.identify(samples)
        self.assertIsNotNone(model,status)
        self.assertGreater(model.solar_rate,.3)
        self.assertLess(model.solar_rate,.8)
        self.assertAlmostEqual(model.heat_rate,2,delta=.2)
        self.assertGreater(model.solar_improvement,.1)

    def test_daylight_without_a_heat_contribution_retains_ordinary_learning(self):
        model,status=learning.identify(self.physics(solar_gain=0))
        self.assertIsNotNone(model,status)
        self.assertEqual(model.solar_rate,0)
        self.assertAlmostEqual(model.heat_rate,2,delta=.2)

    def test_old_temperature_only_history_does_not_postpone_daylight_learning(self):
        measured=self.physics()
        old=[replace(measured[0],time=t,sunlight=-1) for t in range(-7*86400,0,300)]
        model,status=learning.identify(old+measured)
        self.assertIsNotNone(model,status)
        self.assertGreater(model.solar_rate,.3)

    def test_invalid_saved_profile_does_not_block_startup(self):
        room=solar.Daylight();room.restore({'night':None,'profile':42},1000)
        self.assertEqual(list(room.night),[])
        self.assertEqual(list(room.profile),[])

    def test_unknown_light_periods_are_never_bridged_as_observed_sunlight(self):
        samples=[replace(s,sunlight=-1) if int(s.time)%900==0 else s for s in self.physics()]
        model,_=learning.identify(samples)
        self.assertIsNone(model)

if __name__=='__main__':unittest.main()
