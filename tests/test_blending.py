"""Synthetic thermostat boundaries. No household entities or services."""
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from test_runtime import runtime, room, Hass
from comfort_sense_test.blending import RoomBlend
from comfort_sense_test.temperature_history import replay, compatible_pairs, compare
from comfort_sense_test.learning import Sample
from comfort_sense_test.control import Relay


class TemperatureTests(TestCase):
    def test_equal_and_opposite_height_offsets_leave_estimate_unchanged(self):
        level, split = RoomBlend(), RoomBlend()
        for i in range(145):
            a, b = 21-.025*(i//3), 21-.25*(i//30)
            self.assertAlmostEqual(level.update(i*30,dict(a=a,b=b),"adaptive"),
                                   split.update(i*30,dict(a=a+1.5,b=b-1.5),"adaptive"))
        self.assertEqual(split.leader, "a")
        self.assertTrue(split.detail["persistent_difference"])

    def test_modes_and_outlier(self):
        for method,want in [('median',20),('average',23),('adaptive',20)]:
            b=RoomBlend()
            self.assertEqual(b.update(100,dict(a=19,b=20,c=30),method),want)
            self.assertEqual(b.update(200,dict(a=19,b=None,c=None),method),19)
            self.assertIsNone(b.update(210,dict(a=None,b=None,c=None),method))

    def test_cadence_is_based_on_changes_not_repeated_polls(self):
        b=RoomBlend()
        for i in range(500):
            b.update(10000+30*i,dict(a=21-.01*(i//10),b=18-.1*(i//100)),"adaptive")
        self.assertEqual(b.leader,'a')
        self.assertEqual(b.detail['change_minutes'],{'a':5,'b':50})
        self.assertTrue(b.detail['persistent_difference'])
        old=b.output
        value=b.update(25000,dict(a=20.51,b=17),'adaptive')
        self.assertGreater(value, old-.5)
        self.assertLessEqual(abs(value-b.detail['reference_c']),.600001)
        self.assertEqual(b.update(25030,dict(a=20.6,b=None),'adaptive'),20.6)
        self.assertIsNone(b.leader)
        self.assertFalse(b.falling())
        self.assertAlmostEqual(b.update(25060,dict(a=20.6,b=17),'adaptive'),18.8)
        self.assertFalse(b.detail["persistent_difference"])

    def test_slow_sensor_is_not_marked_missing_and_repeated_poll_does_not_refilter(self):
        b=RoomBlend()
        b.update(10,{'a':20,'b':20},'adaptive')
        first=b.update(30,{'a':19.6,'b':20},'adaptive')
        for i in range(1,70):
            self.assertEqual(b.update(30+30*i,{'a':19.6,'b':20},'adaptive'),first)
            if i==22:
                self.assertTrue(b.falling())
        self.assertFalse(b.falling())
        self.assertEqual(b.detail['available'],2)
        saved=b.save()
        other=RoomBlend()
        other.restore(saved,2110,['a','b'])
        self.assertAlmostEqual(other.update(2110,{'a':19.6,'b':20},'adaptive'),first)
        self.assertFalse(other.falling())
        self.assertEqual(other.update(2200,{'a':None,'b':None},'adaptive'),None)
        for i in range(70,121):
            b.update(30+30*i,dict(a=19.6,b=20),'adaptive')
        self.assertAlmostEqual(b.output,19.8)
        self.assertFalse(b.falling())

    def test_converging_readings_do_not_force_a_step(self):
        b=RoomBlend()
        b.update(10,dict(a=19,b=21),'adaptive')
        self.assertAlmostEqual(b.update(40,dict(a=21,b=21),'adaptive'),20.5)
        self.assertEqual(b.detail['reference_c'],21)
        self.assertAlmostEqual(b.update(70,dict(a=24,b=24),'adaptive'),23.4)
        self.assertEqual(b.update(800,dict(a=24,b=24),'adaptive'),24)

    def test_missing_or_replaced_inputs_never_reuse_offset(self):
        for bad in (None,{},{"time":0,"values":None},{"output":float('nan'),"values":{"x":10},"time":5}):
            b=RoomBlend()
            b.restore(bad,10,['x'])
            self.assertIsNone(b.output)
        b=RoomBlend()
        b.update(1,dict(a=17,b=20),'adaptive')
        b.update(31,dict(a=16,b=20),'adaptive')
        after=RoomBlend()
        after.restore(b.save(),61,['new','b'])
        self.assertEqual(after.update(61,dict(new=25,b=21),'adaptive'),23)

    def test_replay_is_causal_and_rejects_wrong_history(self):
        samples=[Sample(t,20,2,0) for t in range(60,6060,30)]
        series={"a":([0,7000],[19,40]),"b":([0],[21])}
        rows,blend=replay(samples,series,9000)
        self.assertEqual(len(rows),len(samples))
        self.assertEqual(blend.output,20)
        self.assertEqual(rows[60].reference,20)
        self.assertEqual(rows[60].heat,samples[0].heat)
        self.assertEqual(replay(samples,series,120),({},None))
        self.assertEqual(replay(samples,{"a":([0],[21]),"b":([0],[21])},9000),({},None))
        self.assertIsNone(compare([],None,None)[0])

    def test_helper_upgrade_only_preserves_equivalent_signatures(self):
        a=room()
        a["temperature_sensors"]=["sensor.y","sensor.x"]
        h=Hass()
        h.values["sensor.mean"]=SimpleNamespace(attributes={"entity_id":["sensor.x","sensor.y"]})
        options={"type":"mean"}
        h.config_entries=SimpleNamespace(async_get_entry=lambda _:SimpleNamespace(data={},options=options))
        r=runtime.Runtime(h,SimpleNamespace(entry_id='test',options={},data={"rooms":[a],"heater":"switch.heat"}))
        old={'a':['switch.heat','',['sensor.mean']], '_average':['switch.heat','',[['a',['sensor.mean']]]]}
        reg=SimpleNamespace(async_get=lambda _:SimpleNamespace(platform='min_max',config_entry_id='helper'))
        with patch.object(runtime.er,"async_get",lambda h:reg,create=True):
            for kind in ('min','max','last','sum'):
                options['type']=kind
                self.assertFalse(compatible_pairs(r,{'signatures':old}))
            options['type']='mean'
            self.assertEqual(compatible_pairs(r,{'signatures':old}),{'a'})
            self.assertEqual(old,{p['id']:r.signature(p) for p in r.plants})

    def test_borrowed_pulse_keeps_cycle_guards_and_debt(self):
        r=Relay(window=1200,min_on=300,min_off=300)
        self.assertFalse(r.decide(0,.06,False,advance=True))
        self.assertFalse(r.decide(299,.06,False,advance=True))
        self.assertTrue(r.decide(300,.06,False,advance=True))
        self.assertTrue(r.decide(301,.06,True))
        self.assertTrue(r.decide(599,.06,True))
        self.assertFalse(r.decide(601,.06,True))
        self.assertLess(r.credit,0)
        self.assertFalse(r.decide(605,.06,False))
        self.assertFalse(r.decide(906,.06,False,advance=True))
        self.assertFalse(r.decide(1201,.06,False,advance=True))
        self.assertFalse(r.decide(2400,.9,True,advance=True,force_off=True))
