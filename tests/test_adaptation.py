"""Adaptation uses controlled tracking evidence, not installation age."""
import copy
import unittest
from test_control import module, control

adaptation = module("adaptation")
AdaptivePID = adaptation.AdaptivePID


def ready():
    return AdaptivePID(gains=(.4, .00001, 0), base_gains=(.4, .00001, 0), last_change=1)


def run_window(adaptive, start=1, error=.4, delay=600, *, eligible=True, duty=.4, feedback=True, rising=0):
    gains = adaptive.gains
    result = None
    period = max(3600, 2*delay, 3600)
    for t in range(start, start+int(delay+period)+91, 30):
        measured = 20-error+rising*(t-start)/3600
        candidate = adaptive.observe(t, measured, 20, (t-start)%1200 < duty*1200, duty,
                                     delay, 1200, gains, eligible=eligible, feedback=feedback)
        if candidate:
            result = candidate
            gains = candidate
    return result


class AdaptationTests(unittest.TestCase):
    def test_large_initial_steps_taper_only_after_successful_heating(self):
        a = ready()
        self.assertEqual(a.step_limit, .5)
        self.assertEqual(a.stage, "establishing")
        for hour in range(0, 12, 2):
            a.pause()
            run_window(a, start=hour*3600+1, error=.05)
        self.assertGreaterEqual(a.stable_seconds, 6*3600)
        self.assertLess(a.step_limit, .12)
        a.stable_seconds = 12*3600
        self.assertEqual(a.stage, "fine_tuning")
        self.assertEqual(a.step_limit, .05)

    def test_model_steps_need_independent_new_observations(self):
        a = AdaptivePID()
        first = a.adopt((1, .0001, 0), (.2, .000035, 0), 10000, 10000, 1800, 1200)
        self.assertAlmostEqual(first[0], .3)
        self.assertIsNone(a.adopt((1, .0001, 0), first, 10000, 20000, 1800, 1200))
        a.stable_seconds = 12*3600
        second = a.adopt((1, .0001, 0), first, 13600, 20000, 1800, 1200)
        self.assertAlmostEqual(second[0], .315)

    def test_persistent_offset_increases_integral_without_fixed_pid_values(self):
        a = ready()
        result = run_window(a)
        self.assertIsNotNone(result)
        self.assertAlmostEqual(result[0], .6)
        self.assertAlmostEqual(result[1], .000015)
        self.assertIn("undershoot", a.reason)

    def test_healthy_recovery_is_not_mistaken_for_settled_undershoot(self):
        a = ready()
        self.assertIsNone(run_window(a, error=.8, rising=.3))
        self.assertEqual(a.gain_scale, 1)

    def test_delayed_response_is_qualified_before_adjusting(self):
        a = ready()
        for t in range(1, 7201, 30):
            self.assertIsNone(a.observe(t, 19.5, 20, t%1200 < 600, .5, 3900, 1200, a.gains, eligible=True))
        self.assertEqual(a.adjustments, 0)

    def test_overshoot_reduces_integral_and_reopens_learning(self):
        a = ready()
        a.stable_seconds = 12*3600
        result = run_window(a, error=-.4)
        self.assertLess(result[1], .00001)
        self.assertGreater(a.step_limit, .2)
        self.assertIn("Overshoot", a.reason)

    def test_inactive_failed_actuation_and_saturated_heat_cannot_increase_gains(self):
        for kwargs in ({"eligible": False}, {"feedback": False}, {"duty": 1.0}):
            a = ready()
            self.assertIsNone(run_window(a, **kwargs))
            self.assertEqual(a.adjustments, 0)
            self.assertEqual(a.stable_seconds, 0)

    def test_setpoint_changes_and_outages_reset_windows_not_learned_parameters(self):
        a = ready()
        run_window(a)
        before = a.saved()
        a.observe(20000, 19.6, 21, False, .5, 600, 1200, a.gains, eligible=True)
        self.assertEqual({k:v for k,v in a.saved().items() if k != "reason"},
                         {k:v for k,v in before.items() if k != "reason"})
        a.observe(20030, 19.6, 21, False, .5, 600, 1200, a.gains, eligible=False)
        self.assertFalse(a._window)
        self.assertEqual({k:v for k,v in a.saved().items() if k != "reason"},
                         {k:v for k,v in before.items() if k != "reason"})

    def test_restart_retains_valid_parameters_but_not_a_live_window(self):
        a = ready()
        run_window(a)
        saved = a.saved()
        b = AdaptivePID.restore(saved, 5000)
        self.assertEqual(b.gains, tuple(saved["gains"]))
        self.assertEqual(b.gain_scale, saved["gain_scale"])
        self.assertFalse(b._window)
        for key, value in (("gain_scale", float("nan")), ("last_change", 6000), ("gains", (3, .1, 0)),
                           ("stable_seconds", float("inf")), ("last_evidence", -1)):
            bad = copy.deepcopy(saved)
            bad[key] = value
            self.assertIsNone(AdaptivePID.restore(bad, 5000).gains)

    def test_worsening_trial_rolls_back_and_reduces_next_adjustment(self):
        a = ready()
        run_window(a)
        self.assertTrue(a._trial)
        result = run_window(a, start=int(a._window["last"])+30, error=.8)
        self.assertEqual(result, (.4, .00001, 0))
        self.assertFalse(a._trial)
        self.assertEqual(a.rejected_trials, 1)
        self.assertEqual(a.step_limit, .25)

    def test_retained_same_model_cannot_interrupt_a_feedback_trial(self):
        a = ready()
        run_window(a)
        self.assertIsNone(a.adopt(a.base_gains, a.gains, 10000, 10000, 600, 1200))
        self.assertTrue(a._trial)

    def test_hourly_model_drift_cannot_cancel_a_slow_trial(self):
        a = ready()
        run_window(a, delay=1500)
        trial = a.gains
        self.assertTrue(a.evaluating)
        for t in range(a._window["last"]+30, 14000, 30):
            if t in (7201, 10801):
                self.assertIsNone(a.adopt((.45, .000012, 0), trial, t, t, 1500, 1200))
                self.assertTrue(a.evaluating)
                self.assertEqual(a.gains, trial)
            a.observe(t, 19.95, 20, t%1200<600, .5, 1500, 1200, trial, eligible=True)
        self.assertFalse(a.evaluating)
        self.assertIn("Confirmed", a.reason)
        self.assertEqual(a.gains, trial)
        self.assertIsNotNone(a.adopt((.45, .000012, 0), trial, 14401, 14401, 1500, 1200))

    def test_trial_without_both_heat_states_cannot_hold_learning_forever(self):
        a = ready()
        run_window(a)
        self.assertTrue(a.evaluating)
        result = run_window(a, start=a._window["last"]+30, duty=1)
        self.assertFalse(a.evaluating)
        self.assertEqual(result, (.4, .00001, 0))
        self.assertEqual(a.rejected_trials, 0)

    def test_auto_retunes_do_not_turn_proportional_changes_into_bias(self):
        for error in (.6, -.6):
            pid = control.PID(.2, .000035, 0, integral=.04)
            initial = pid.update(20-error, 20, 0, .45)
            pid.tune(.3, .000026, transfer_delay=600)
            self.assertAlmostEqual(pid.update(20-error, 20, 0, .45), initial)
            self.assertEqual(pid.integral, .04)
            for _ in range(40):
                before = pid.integral
                pid.update(20-error, 20, 30, .45)
                self.assertAlmostEqual(pid.integral-before, pid.ki*error*30)
            self.assertEqual(pid.terms["transfer_hold_seconds"], 0)
            self.assertLess(abs(pid.transfer), .1*abs(error))
            self.assertAlmostEqual(pid.terms["proportional"], .3*error)
            self.assertGreater((pid.output-initial)*error, 0)
            before = pid.integral
            pid.tune(.38, .000021, transfer_delay=600)
            pid.update(20-error, 20, 30, .45, constrained=True)
            self.assertEqual(pid.integral, before)
            self.assertEqual(pid.terms["transfer_hold_seconds"], 0)
            self.assertAlmostEqual(pid.output, sum(pid.terms[k] for k in (
                "proportional", "integral", "derivative", "gain_transfer", "feedforward")))

    def test_transfer_expires_and_cannot_leak_across_inactivity_or_target_changes(self):
        p = control.PID(.2, .00002)
        p.update(19,20,0,.4)
        p.tune(.4,.00004,transfer_delay=600)
        for _ in range(20):
            p.update(19,20,30,.4,constrained=True)
        self.assertAlmostEqual(p.transfer,-.2)
        for _ in range(200):
            p.update(19,20,120,.4,constrained=True)
        self.assertEqual(p.transfer,0)
        self.assertAlmostEqual(p.output,.8)
        p.tune(.5,.00005,transfer_delay=600)
        self.assertAlmostEqual(p.update(19,20,0,.4),.8)
        self.assertEqual(p.update(19,20,30,.4,active=False),0)
        self.assertEqual(p.integral,0)
        self.assertAlmostEqual(p.update(19,20,0,.4),.9)
        self.assertEqual(p.transfer,0)
        p.tune(.3,.00003,transfer_delay=600)
        self.assertAlmostEqual(p.update(19,19,0,.4),.4)
        self.assertEqual(p.transfer,0)

    def test_feedback_trial_takes_effect_during_the_delivery_delay(self):
        p = control.PID(.3, .00001)
        before = p.update(19.5, 20, 0, .3)
        p.tune(.45,.000015,transfer_delay=1500,trial=True)
        self.assertAlmostEqual(p.update(19.5,20,0,.3),before)
        for _ in range(50):
            p.update(19.5,20,30,.3)
        self.assertLess(abs(p.transfer),.075*.15)
        self.assertAlmostEqual(p.integral,.5*1500*.000015)
        p.tune(.3,.00001,transfer_delay=0)
        self.assertEqual(p.transfer,0)

    def test_explicit_manual_transfer_still_holds_output(self):
        pid = control.PID(.2,.00002)
        initial = pid.update(19,20,0,.3)
        pid.tune(.35,.00001)
        self.assertAlmostEqual(pid.update(19,20,0,.3), initial)

    def test_early_response_can_earn_confidence_without_unvalidated_feedback_changes(self):
        a = ready()
        for t in range(1, 6001, 30):
            self.assertIsNone(a.observe(t, 19.5, 20, t%1200 < 600, .5, 600, 1200, a.gains,
                                       eligible=True, adjustable=False))
        self.assertEqual(a.adjustments, 0)

    def test_coupled_adjustment_preserves_integral_time(self):
        a = ready()
        original = a.gains[0]/a.gains[1]
        result = run_window(a)
        self.assertAlmostEqual(result[0]/result[1], original)

    def test_gain_rollback_cannot_reintroduce_compensation_while_inactive(self):
        pid = control.PID(.6, .000015, 0)
        pid.update(19, 20, 30, active=False)
        pid.tune(.4, .00001, 0)
        self.assertEqual(pid.integral, 0)


if __name__ == "__main__":
    unittest.main()
