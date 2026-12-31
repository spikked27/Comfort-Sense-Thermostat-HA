"""Deterministic controls. Time in seconds, temperature in C, duty in [0, 1]."""
from dataclasses import dataclass, field
from collections import deque
import math


def clamp(value, low=0.0, high=1.0):
    return max(low, min(high, value))


def celsius(value, unit):
    value = float(value)
    if not math.isfinite(value):
        raise ValueError("Nonfinite temperature")
    if unit in ("°F", "F"):
        value = (value - 32) * 5 / 9
    elif unit in ("K", "kelvin"):
        value -= 273.15
    elif unit not in ("°C", "C"):
        raise ValueError("Temperature unit required")
    if not -60 <= value <= 70:
        raise ValueError("Implausible temperature")
    return value


def presence(state):
    """Home signal: binary, person/tracker or zone person count. Unknown != away."""
    if state in (None, "unknown", "unavailable"):
        return None
    if state in ("on", "home"):
        return True
    if state in ("off", "not_home"):
        return False
    try:
        value = float(state)
        return value > 0 if math.isfinite(value) else None
    except ValueError:
        return False  # person at a named zone


@dataclass
class Occupancy:
    score: float = 0.0
    history: object = None
    elapsed: float = 0.0

    def restore(self, intervals, now, window=1800):
        """Seed a bounded, timestamped window; never invent time in missing gaps."""
        self.history = deque()
        self.elapsed = now
        cutoff = now - max(3600, window)
        previous = cutoff
        for start, end, value in sorted(intervals):
            start, end = max(start, cutoff, previous), min(end, now)
            if end > start:
                self.history.append((start, end, float(bool(value))))
                previous = end
        return self.moving_average(False, 0, window)

    def moving_average(self, occupied, dt, window=1800):
        """Time-weighted presence over a fixed window, including restored history.

        A fully occupied old room and newly occupied room cross at half a window.
        Repeated events within one tick never add sample-count bias.
        """
        if self.history is None:
            self.history = deque()
        dt = max(0, dt)
        self.elapsed += dt
        if dt:
            start, value = self.elapsed-dt, float(bool(occupied))
            if self.history and self.history[-1][1] == start and self.history[-1][2] == value:
                start = self.history.pop()[0]
            self.history.append((start, self.elapsed, value))
        cutoff = self.elapsed-window
        # Keep an hour so changing reaction time doesn't discard useful history.
        while self.history and self.history[0][1] <= self.elapsed-max(window,3600):
            self.history.popleft()
        self.score = clamp(sum(max(0,end-max(start,cutoff))*value for start,end,value in self.history)/window)
        return self.score

    def update(self, occupied, dt, rise=300, decay=1800):
        # Unavailable occupancy decays; never masquerades as confirmed home absence.
        target = 1.0 if occupied else 0.0
        tau = rise if target > self.score else decay
        self.score = target + (self.score - target) * math.exp(-max(0, dt) / tau)
        return self.score


def occupancy_candidates(scores, valid, minimum=0.05):
    """Each room must meet the minimum on its own; zero history is unoccupied."""
    return [r for r in valid if scores.get(r,0)>0 and scores.get(r,0)+1e-9>=minimum]


def weights(scores, valid, average=False, selected="Auto", previous=None, margin=0.0, previous_members=(), minimum=0.05):
    if not valid:
        return {}
    if selected not in ("Auto", "Average"):
        return {selected: 1.0} if selected in valid else {}
    candidates=occupancy_candidates(scores,valid,minimum)
    if average or selected == "Average" or not candidates:
        return {r: 1 / len(valid) for r in valid}
    maximum = max(scores.get(r, 0) for r in candidates)
    if margin > 0:
        # Symmetric relative difference, matching the original room templates.
        members = [r for r in candidates if
                   2*(maximum-scores[r])/(maximum+scores[r]) <= margin+(0.02 if r in previous_members else 0)+1e-9]
        return {r:1/len(members) for r in members}
    # Keep the current room at a tie instead of oscillating between equal scores.
    winner = previous if previous in candidates and scores.get(previous,0) >= maximum-1e-9 else max(candidates,key=lambda r:scores.get(r,0))
    return {winner: 1.0}


@dataclass
class RoomGuard:
    hot: bool = False
    cold: bool = False

    def update(self, temperature, target, hot_buffer, cold_buffer, hysteresis=0.2):
        if temperature is None:
            self.hot = self.cold = False
            return
        upper, lower = target+hot_buffer, target-cold_buffer
        self.hot = hot_buffer>0 and (temperature>=upper or self.hot and temperature>upper-min(hysteresis,hot_buffer/2))
        self.cold = cold_buffer>0 and (temperature<lower or self.cold and temperature<lower+min(hysteresis,cold_buffer/2))


@dataclass
class GroupForecast:
    """Conservative arrival estimate: allow each selected room to reach the target."""
    rooms: list

    def time_to_target(self, temperature, target, outdoor):
        return max(model.time_to_target(measured,target,outdoor) for model,measured in self.rooms)

    def duty_to_target(self,temperature,target,outdoor,seconds):
        return max(model.duty_to_target(measured,target,outdoor,seconds) for model,measured in self.rooms)

    def lead_to_deadline(self,temperature,target,outdoor,seconds):
        return max(model.lead_to_deadline(measured,target,outdoor,seconds) if hasattr(model,'lead_to_deadline')
                   else model.time_to_target(measured,target,outdoor) for model,measured in self.rooms)


@dataclass
class PID:
    kp: float = 0.2
    ki: float = 0.000035
    kd: float = 0.0
    integral: float = 0.0
    previous: float | None = None
    derivative: float = 0.0
    output: float = 0.0
    last_target: float | None = None
    terms: dict = field(default_factory=dict)
    # Temporary output matching belongs to the transfer, never to error memory.
    transfer: float = field(default=0.0, init=False)
    _hold: float = field(default=0.0, init=False, repr=False)
    _decay: float = field(default=1.0, init=False, repr=False)

    def _age_transfer(self, dt):
        if self.transfer:
            held = min(dt, self._hold)
            self._hold -= held
            self.transfer *= math.exp(-(dt-held)/self._decay)
            if abs(self.transfer) < .0001:
                self.transfer = self._hold = 0.0

    def transfer_state(self):
        return [self.transfer, self._hold, self._decay]

    def restore_transfer(self, saved, elapsed, target):
        """Called only after the existing short-restart context checks succeed."""
        if not isinstance(saved, list) or len(saved) != 3:
            return
        if not all(type(v) in (int, float) and math.isfinite(v) for v in saved):
            return
        offset, hold, decay = saved
        if not (-.5 <= offset <= .5 and 0 <= hold <= 10800 and 1800 <= decay <= 32400):
            return
        self.transfer, self._hold, self._decay = saved
        self.last_target = target
        self._age_transfer(elapsed)

    def update(self, temperature, target, dt, feedforward=0.0, active=True,
               constrained=False):
        dt = clamp(dt, 0, 120)
        if not active or target != self.last_target:
            self.transfer = self._hold = 0.0
        elif self.previous is not None:
            self._age_transfer(dt)
        if self.previous is not None and dt > 0:
            slope = (temperature - self.previous) / dt
            alpha = 1 - math.exp(-dt / 600)
            self.derivative += alpha * (slope - self.derivative)
        self.previous = temperature
        if not active:
            self.integral = 0.0
            self.output = 0.0
            self.last_target = target
            self.terms={"active":False,"proportional":0.0,"integral":0.0,"derivative":0.0,
                        "feedforward":0.0,"gain_transfer":0.0,"transfer_hold_seconds":0.0,
                        "unclamped":0.0,"output":0.0,"limit":"inactive"}
            return 0.0
        error = target - temperature
        base = feedforward + self.kp * error - self.kd * self.derivative + self.transfer
        if self.last_target is not None and self.last_target-target > 0.2 and temperature>=target:
            # Shed excess heat after a setback already reached by the room.
            # Keep maintenance bias if a reduced target is still above the room.
            # Raising the same source's target
            # retains its maintenance compensation and produces a proportional response.
            self.integral = min(self.integral,0.0)
        raw = base + self.integral
        if not constrained and (0 < raw < 1 or raw >= 1 and error < 0 or raw <= 0 and error > 0):
            self.integral = clamp(self.integral + self.ki * error * dt, -0.5, 1)
        self.output = clamp(base + self.integral)
        self.last_target = target
        self.terms={"active":True,"proportional":self.kp*error,"integral":self.integral,
                    "gain_transfer":self.transfer, "transfer_hold_seconds":self._hold,
                    "derivative":-self.kd*self.derivative,"feedforward":feedforward,
                    "unclamped":base+self.integral,"output":self.output,
                    "limit":"actuator" if constrained else "high" if base+self.integral>=1 else "low" if base+self.integral<=0 else "none"}
        return self.output

    def tune(self, kp, ki, kd=0.0, *, transfer_delay=None, trial=False):
        """Match output at automatic gain changes without overwriting the integral.

        The measured delivery delay allows existing heat to arrive. Release the
        offset over the same response + delay time used for the PI recommendation.
        Further fits cannot keep restarting the hold on an existing offset.
        """
        if self.terms.get("active") is False:
            self.integral = self.transfer = self._hold = 0.0
        elif self.previous is not None and self.last_target is not None:
            delta = (self.kp - kp) * (self.last_target - self.previous)
            if transfer_delay is None:
                self.integral += self.transfer + delta  # explicit manual transfer
                self.transfer = self._hold = 0.0
            elif transfer_delay <= 0:
                self.transfer = self._hold = 0.0  # expired model or rollback
            elif delta:
                previous = self.transfer
                self.transfer = clamp(previous + delta, -.5, .5)
                if trial:
                    # An observed tracking error has already survived the delay.
                    # Expose most of the trial change before scoring begins.
                    self._hold = 0.0
                    self._decay = transfer_delay/2
                else:
                    if self.transfer * previous <= 0:
                        self._hold = transfer_delay if self.transfer else 0
                    self._decay = max(1800, 2*transfer_delay) + transfer_delay
        self.kp, self.ki, self.kd = kp, ki, kd
        self.integral = clamp(self.integral, -0.5, 1)


@dataclass
class Relay:
    """Live PWM budget charged against observed relay time.

    A 5% demand can earn one 5-minute pulse over several 20-minute windows.
    Output decisions are based on observed relay state, never command success alone.
    """
    window: float = 1200
    min_on: float = 300
    min_off: float = 300
    credit: float = 0.0
    pulse_end: float = 0.0
    changed: float | None = None
    observed: bool | None = None
    start: float | None = None
    wake: bool = False
    accounted_at: float | None = None
    budget_duty: float = 0.0

    def observe(self, now, on):
        if self.accounted_at is not None and self.observed:
            self.credit -= max(0, now-self.accounted_at)
        self.accounted_at = now
        if self.observed is None or self.observed != on:
            self.changed = now
            self.observed = on

    def replan(self, now, wake=False):
        """Replace the old target's budget without resetting observed dwell."""
        if self.observed is not None:
            self.observe(now,self.observed)
        self.start = None
        self.credit = 0.0
        self.budget_duty = 0.0
        self.pulse_end = now
        self.wake = wake

    def decide(self, now, duty, on, force_off=False, *, advance=False):
        self.observe(now, on)
        if force_off:
            self.wake = False
            self.credit = 0.0
            self.pulse_end = now
            self.start = now
            self.budget_duty = 0.0
            return False
        duty=clamp(duty)
        if self.start is None:
            self.start = now - self.window
        if now - self.start >= self.window:
            self.start = now
            self.credit = min(max(-self.window,self.credit) + duty*self.window, 2*self.window)
        else:
            # Revise the running allocation, rather than waiting for another
            # window. Delivered time has already been debited by observe().
            self.credit=min(self.credit+(duty-self.budget_duty)*self.window,2*self.window)
        self.budget_duty=duty
        if duty<=0:
            self.credit=min(0,self.credit)
        if on:self.wake=False
        wanted = duty>0 and (self.credit>0 if on else self.credit>=self.min_on or self.wake
                             or (advance and self.credit>0))
        begin=now if on else max(now,self.changed+self.min_off)
        self.pulse_end=begin+max(0,self.credit)
        if wanted != on and now - self.changed < (self.min_on if on else self.min_off):
            return on
        return wanted


def deadline_plan(now, deadline, duration, temperature, target, model=None,
                  outdoor=None, fallback_rate=0.5, maximum=14400):
    """Return preheat status and feasibility. Caller supplies timezone-aware epochs."""
    heat_needed = temperature < target
    lead = ((target - temperature) / fallback_rate) * 3600 + 1800 if heat_needed else 0
    confidence = "fallback"
    if model is not None and outdoor is not None:
        lead = (model.lead_to_deadline(temperature,target,outdoor,max(0,deadline-now)) if hasattr(model,'lead_to_deadline')
                else model.time_to_target(temperature, target, outdoor))
        confidence = "learned"
    reachable = math.isfinite(lead) and lead <= maximum
    lead = min(maximum, lead * 1.15)  # conservative allowance; bounded energy budget
    remaining=deadline-now
    required_duty=0.0
    if heat_needed and remaining>0:
        if model is not None and outdoor is not None:
            required_duty=model.duty_to_target(temperature,target,outdoor,remaining)
        else:
            # The fallback lead assumes this full-output warming rate plus the
            # existing 30-minute delivery allowance. Ordinary low PID demand
            # alone cannot deliver the heat on which that estimate depends.
            required_duty=clamp((target-temperature)/fallback_rate*3600/max(1,remaining-1800))
    active = deadline - lead <= now < deadline + duration
    return {"active": active, "lead_seconds": lead, "reachable": reachable,"heat_needed":heat_needed,
            "confidence": confidence, "deadline": deadline,"required_duty":required_duty}
