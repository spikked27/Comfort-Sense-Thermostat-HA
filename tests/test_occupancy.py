"""Recorder-window reconstruction, sensor unions and timestamped fallback regressions."""
from datetime import datetime, timezone
import importlib.util
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest

ROOT=Path(__file__).resolve().parents[1]/"custom_components/comfort_sense"


def load(name):
    spec=importlib.util.spec_from_file_location("occupancy_test_"+name,ROOT/(name+".py"))
    mod=importlib.util.module_from_spec(spec)
    sys.modules[spec.name]=mod
    spec.loader.exec_module(mod)
    return mod


control,occupancy=load("control"),load("occupancy")


def row(time,state):
    return SimpleNamespace(last_updated=datetime.fromtimestamp(time,timezone.utc),state=state)


class OccupancyHistoryTests(unittest.TestCase):
    def test_recorded_window_keeps_different_scores_and_selects_leading_room(self):
        end=10000;start=end-1800
        history={"binary_sensor.living":[row(start,"on"),row(start+600,"off"),row(start+816,"on")],
                 "binary_sensor.bedroom":[row(start,"off"),row(end-978,"on")]}
        scores={}
        for room in ("living","bedroom"):
            window=control.Occupancy()
            window.restore(occupancy.recorded_intervals(["binary_sensor."+room],history,start,end),end)
            scores[room]=window.score
        self.assertAlmostEqual(scores["living"],.88)
        self.assertAlmostEqual(scores["bedroom"],.5433333333333)
        self.assertEqual(control.weights(scores,["living","bedroom"],margin=.3),{"living":1})

    def test_multiple_sensors_count_overlapping_presence_once_and_missing_as_off(self):
        history={"a":[row(0,"off"),row(100,"on"),row(500,"off")],
                 "b":[row(0,"off"),row(300,"on"),row(700,"unavailable")]}
        intervals=occupancy.recorded_intervals(["a","a","b","missing"],history,0,1000)
        window=control.Occupancy();window.restore(intervals,1000,1000)
        self.assertAlmostEqual(window.score,.6)

    def test_start_boundary_on_state_and_end_boundary_transition(self):
        history={"a":[row(0,"on"),row(1000,"off"),row(1100,"on")]}
        window=control.Occupancy()
        window.restore(occupancy.recorded_intervals(["a"],history,500,1000),1000,500)
        self.assertEqual(window.score,1)

    def test_restored_history_ages_out_and_reaction_change_uses_retained_hour(self):
        window=control.Occupancy();window.restore([(0,3600,True)],3600,600)
        self.assertEqual(window.score,1)
        self.assertAlmostEqual(window.moving_average(False,300,600),.5)
        self.assertAlmostEqual(window.moving_average(False,0,3600),3300/3600)
        self.assertEqual(window.moving_average(False,3600,3600),0)

    def test_restored_room_switch_retains_half_window_buffer(self):
        old,new=control.Occupancy(),control.Occupancy()
        old.restore([(0,1800,True)],1800)
        new.restore([(0,1800,False)],1800)
        old.moving_average(False,900);new.moving_average(True,900)
        self.assertEqual(old.score,new.score)
        self.assertEqual(control.weights({"old":old.score,"new":new.score},["old","new"],previous="old"),{"old":1})
        old.moving_average(False,30);new.moving_average(True,30)
        self.assertEqual(control.weights({"old":old.score,"new":new.score},["old","new"]),{"new":1})

    def test_local_fallback_preserves_history_without_counting_downtime(self):
        room={"id":"room","occupancy_sensors":["a"]}
        window=control.Occupancy();window.moving_average(True,1800)
        saved=occupancy.save_windows([room],{"room":window},10000)["room"]
        intervals=occupancy.saved_intervals(room,saved,10300)
        restored=control.Occupancy();restored.restore(intervals,10300)
        self.assertAlmostEqual(restored.score,1500/1800)
        self.assertEqual(occupancy.saved_intervals({**room,"occupancy_sensors":["b"]},saved,10300),[])
        self.assertEqual(occupancy.saved_intervals(room,saved,14000),[])
        self.assertEqual(occupancy.saved_intervals(room,saved,9900),[])

    def test_fallback_rejects_corrupt_intervals_and_does_not_extend_past_observation(self):
        room={"id":"room","occupancy_sensors":["a"]}
        for intervals in (None,[[1,2]],[[1,float("nan"),1]],[[1,3,2]],[[1,1001,1]],[[3,2,1]]):
            saved={"sensors":["a"],"end":1000,"intervals":intervals}
            self.assertEqual(occupancy.saved_intervals(room,saved,1000),[])

    def test_long_running_sensor_keeps_bounded_compact_saved_history(self):
        room={"id":"room","occupancy_sensors":["a"]}
        window=control.Occupancy()
        for _ in range(10000):window.moving_average(True,30)
        saved=occupancy.save_windows([room],{"room":window},window.elapsed)["room"]
        self.assertEqual(saved["intervals"],[[window.elapsed-3600,window.elapsed,1]])


if __name__=="__main__":unittest.main()
