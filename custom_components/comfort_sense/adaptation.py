"""Bounded automatic gain adoption and closed-loop PI response refinement.

Model validation and good setpoint tracking are separate evidence. Adjustments
start at up to 50%; successful controlled heating tapers the bound to 5%.
Unoccupied time, outages, Shadow and failed actuation never earn confidence.
No relay experiments or house-specific PID coefficients are required.
"""
from dataclasses import dataclass, field
import math


def bounded(value, low, high):
    return max(low, min(high, value))


@dataclass
class AdaptivePID:
    gains: tuple | None = None
    base_gains: tuple | None = None
    gain_scale: float = 1.0
    stable_seconds: float = 0.0
    qualified_seconds: float = 0.0
    last_evidence: float = 0.0
    last_change: float = 0.0
    adjustments: int = 0
    rejected_trials: int = 0
    reason: str = "Waiting for validated heating response"
    _window: dict = field(default_factory=dict, repr=False)
    _trial: dict = field(default_factory=dict, repr=False)

    @property
    def step_limit(self):
        return max(.05, .5 * math.exp(-self.stable_seconds / 14400) / 2**min(3, self.rejected_trials))

    @property
    def stage(self):
        return "fine_tuning" if self.stable_seconds >= 14400*math.log(10) else "refining" if self.stable_seconds >= 7200 else "establishing"

    @property
    def evaluating(self):
        return bool(self._trial)

    def pause(self):
        # Retain learned gains and confidence, never interpret a gap as control.
        self._window.clear()
        if self._trial:
            self.gains = tuple(self._trial["gains"])
            self.gain_scale = self._trial["scale"]
            self._trial.clear()
            self.reason = "Tracking context interrupted; restored the accepted tune"
            return self.gains
        return None

    def adopt(self, recommended, current, evidence_time, now, delay, pwm):
        """Move towards an accepted model once per new hour of observations."""
        if evidence_time <= 0 or self.last_evidence and evidence_time - self.last_evidence < 3600:
            return None
        if self.evaluating:
            # A new hourly fit can arrive before a slow relay has delivered
            # enough heat to evaluate the previous change. Keep that comparison intact.
            return None
        self.base_gains = tuple(recommended)
        self.gains = tuple(current)
        target = (min(2, recommended[0]*self.gain_scale), min(.001, recommended[1]*self.gain_scale), 0.0)
        limit = self.step_limit
        gains = tuple(bounded(target[i], current[i] * (1-min(.25,limit)), current[i] * (1+limit))
                      if current[i] > 0 else target[i] * limit for i in range(2)) + (0.0,)
        self.last_evidence = evidence_time
        self.gains = gains
        self.last_change = now
        self.adjustments += 1
        self.reason = "Adopting validated model with bounded automatic adjustments"
        return gains

    def observe(self, now, temperature, target, on, duty, delay, pwm, current, *, eligible, feedback=True,
                adjustable=True, outdoor=None):
        """Refine PI response after delay-aware, stable-target windows.

        This is an outer adaptation loop. The ordinary PID continues to run on
        every tick. A source/target change or outage restarts qualification;
        normal PWM edges skip unconfirmed intervals without erasing the window.
        """
        if not eligible or temperature is None or not self.base_gains:
            return self.pause()
        window = self._window
        if (not window or abs(target-window["target"]) > .05 or now-window["last"] > 120
                or now < window["last"] or outdoor is not None and window.get("outdoor") is not None
                and abs(outdoor-window["outdoor"]) > 2):
            rollback = self.pause()
            self._window = window = dict(target=target, last=now, ready=now+delay, previous_feedback=feedback,
                seconds=0.0, error=0.0, absolute=0.0, low=math.inf, high=-math.inf,
                first=temperature, latest=temperature, on=False, off=False, duty=0.0, sign=0, crossings=0, outdoor=outdoor)
            return rollback
        dt = now-window["last"]
        window["last"] = now
        previous_feedback = window["previous_feedback"]
        window["previous_feedback"] = feedback
        if dt <= 0 or not feedback or not previous_feedback or now < window["ready"]:
            return None
        if not window["seconds"]:
            window["first"] = temperature
        error = target-temperature
        sign = 1 if error > .15 else -1 if error < -.15 else window["sign"]
        if sign and window["sign"] and sign != window["sign"]:
            window["crossings"] += 1
        window["sign"] = sign
        window["latest"] = temperature
        window["seconds"] += dt
        window["error"] += error*dt
        window["absolute"] += abs(error)*dt
        window["low"] = min(window["low"], error)
        window["high"] = max(window["high"], error)
        window["on"] |= bool(on)
        window["off"] |= not on
        window["duty"] += duty*dt
        self.qualified_seconds = min(14*86400, self.qualified_seconds + dt)
        period = max(3600, (4 if self._trial else 2)*delay, 3*pwm)
        if window["seconds"] < period:
            return None
        seconds = window["seconds"]
        mean = window["error"]/seconds
        mae = window["absolute"]/seconds
        slope = (window["latest"]-window["first"])*3600/seconds
        has_heat = window["on"] and window["off"]
        score = mae + max(0, -window["low"]-.15)*.5
        self._window = dict(window, seconds=0.0, error=0.0, absolute=0.0, low=math.inf, high=-math.inf,
                            first=temperature, latest=temperature, on=False, off=False, duty=0.0, crossings=0)
        if self._trial and not has_heat:
            rollback = self.pause()
            self.reason = "Incomplete heating cycle; restored the accepted tune"
            return rollback
        if self._trial:
            trial, self._trial = self._trial, {}
            if score <= trial["score"]*.95 or mae <= .15 and max(abs(window["low"]),abs(window["high"])) <= .3:
                self.reason = "Confirmed tracking improvement; keeping automatic adjustment"
                if mae <= .15 and max(abs(window["low"]),abs(window["high"])) <= .3:
                    self.stable_seconds = min(14*86400, self.stable_seconds+seconds)
                return None
            self.gains = tuple(trial["gains"])
            self.gain_scale = trial["scale"]
            self.rejected_trials += 1
            self.reason = "Tracking worsened; restored previous tune and reduced adjustment size"
            self.last_change = now
            self._window["ready"] = now+delay
            return self.gains
        change = 0
        if has_heat and mae <= .15 and max(abs(window["low"]), abs(window["high"])) <= .3:
            self.stable_seconds = min(14*86400, self.stable_seconds + seconds)
            self.reason = "Good setpoint tracking; reducing future adjustment size"
        elif has_heat and (mean < -.15 or window["crossings"] >= 2 and window["low"] < -.25 and window["high"] > .25):
            change = -1
            self.reason = "Overshoot or oscillation; reducing PI response"
        elif has_heat and mean > .15 and window["duty"]/seconds < .9:
            # Let a healthy recovery finish before calling it persistent bias.
            catching_up = slope > .05 and mean/slope <= 2*(delay+period)/3600
            if not catching_up:
                change = 1
                self.reason = "Persistent undershoot; increasing PI response"
            else:
                self.reason = "Temperature is recovering; waiting for delayed response"
        elif not has_heat:
            self.reason = "Waiting for confirmed heating and cooling evidence"
        else:
            self.reason = "Collecting another stable-target tracking window"
        # Independent windows: a callback or repeated curve fit cannot compound
        # the same observation. A new target still has its own warm-up delay.
        if not change or not adjustable:
            return None
        self.stable_seconds = min(self.stable_seconds, 7200)
        rate = self.step_limit
        # Scale P and I together to preserve the model-derived integral time.
        # Increasing I alone on a delayed plant can worsen coast/PWM cycling.
        p, i = self.base_gains[:2]
        factor = (min(1+rate, 2*p/current[0], 2*i/current[1], 2/current[0], .001/current[1]) if change > 0 else
                  max(1/(1+rate), .5*p/current[0], .5*i/current[1]))
        if change > 0 and factor <= 1 or change < 0 and factor >= 1:
            self.reason = "Automatic response adjustment at its model-derived bound"
            return None
        self._trial = {"gains": tuple(current), "scale": self.gain_scale, "score": score}
        self.gain_scale = bounded(current[0]*factor/p, .5, 2)
        self._window["ready"] = now+delay
        self.gains = (current[0]*factor, current[1]*factor, 0.0)
        self.last_change = now
        self.adjustments += 1
        return self.gains

    def summary(self):
        return {"stage": self.stage, "maximum_adjustment_percent": round(self.step_limit*100, 1),
                "successful_tracking_hours": round(self.stable_seconds/3600, 2),
                "qualified_control_hours": round(self.qualified_seconds/3600, 2),
                "response_scale": round(self.gain_scale, 3), "adjustments": self.adjustments,
                "adjustment_under_evaluation": bool(self._trial), "rejected_adjustments": self.rejected_trials, "reason": self.reason}

    def saved(self):
        saved = {key: getattr(self, key) for key in ("gains", "base_gains", "gain_scale", "stable_seconds",
                "qualified_seconds", "last_evidence", "last_change", "adjustments", "rejected_trials", "reason")}
        if self._trial:
            # An incomplete trial cannot become an accepted tune via restart.
            saved.update(gains=self._trial["gains"], gain_scale=self._trial["scale"])
        return saved

    @classmethod
    def restore(cls, saved, now):
        """Restore only bounded recent learned parameters, never a live window."""
        try:
            for key in ("gains", "base_gains"):
                kp, ki, kd = saved[key]
                if not all(math.isfinite(v) for v in (kp,ki,kd)) or not (0 < kp <= 2 and 0 < ki <= .001 and kd == 0):
                    return cls()
            if not .5 <= saved["gain_scale"] <= 2:
                return cls()
            if not 0 <= now-saved["last_change"] < 14*86400:
                return cls()
            if not all(math.isfinite(saved[k]) and 0 <= saved[k] <= 14*86400
                       for k in ("stable_seconds", "qualified_seconds")):
                return cls()
            if not 0 <= saved["last_evidence"] <= now or not 0 <= saved["adjustments"] <= 100000:
                return cls()
            if not isinstance(saved.get("rejected_trials", 0), int) or not 0 <= saved.get("rejected_trials", 0) <= 100000:
                return cls()
            return cls(gains=tuple(saved["gains"]), base_gains=tuple(saved["base_gains"]), rejected_trials=saved.get("rejected_trials", 0),
                       **{k: saved[k] for k in ("gain_scale", "stable_seconds", "qualified_seconds", "last_evidence", "last_change", "adjustments")},
                       reason="Restored learned automatic adjustments; qualifying new tracking window")
        except (KeyError, TypeError, ValueError, OverflowError):
            return cls()
