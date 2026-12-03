"""Passive first-order-plus-delay thermal identification; no relay oscillation test.

Fit dT/dt = h*u(t-delay) - c*(T-T_out) + b from actual relay observations.
Rates use C/hour. Search delay on training only, then score untouched holdout.
"""
from bisect import bisect_right
from dataclasses import asdict, dataclass
import math


def pi_gains(heat_rate, delay, pwm_seconds=1200, time_constant=None):
    """SIMC PI from measured heating strength, including binary actuator resolution.

    Choose a response slower than the effective delay, rather than a fixed
    fraction of the building's potentially multi-day cooling time constant.
    Bounds are numerical safeguards, not a house-specific set of gains.
    """
    delay = max(300, delay, pwm_seconds / 2)
    response = max(1800, 2 * delay)
    kp = min(2.0, max(0.02, 3600 / (heat_rate * (response + delay))))
    ti = min(time_constant, 4 * (response + delay)) if time_constant else 4 * (response + delay)
    return kp, min(0.001, max(0.000001, kp / ti)), 0.0


@dataclass(frozen=True)
class EarlyResponse:
    """Local heat response, not an outdoor-loss or arrival-time model."""
    heat_rate: float
    baseline_rate: float
    delay: float
    validation_rmse: float
    improvement: float
    fitted_at: float
    samples: int

    def gains(self, pwm_seconds=1200):
        return pi_gains(self.heat_rate, self.delay, pwm_seconds)


@dataclass(frozen=True)
class Sample:
    time: float
    temperature: float
    outdoor: float
    heat: float
    segment: int = 0
    controlled: bool = True


@dataclass(frozen=True)
class ThermalModel:
    heat_rate: float
    loss_rate: float
    bias: float
    delay: float
    validation_rmse: float
    improvement: float
    fitted_at: float
    samples: int

    def to_dict(self):
        return asdict(self)

    def gains(self, pwm_seconds=1200):
        return pi_gains(self.heat_rate, self.delay, pwm_seconds, 3600 / self.loss_rate)

    def feedforward(self, target, outdoor):
        return max(0, min(1, (self.loss_rate * (target - outdoor) - self.bias) / self.heat_rate))

    def time_to_target(self, temperature, target, outdoor):
        if temperature >= target:
            return 0.0
        # Conservative cold-start assumption: room can cool during delivery delay.
        temperature = self.forecast(temperature, outdoor, 0.0, self.delay)
        equilibrium = outdoor + (self.heat_rate + self.bias) / self.loss_rate
        if equilibrium <= target:
            return math.inf
        return self.delay + 3600 / self.loss_rate * math.log(
            (equilibrium - temperature) / (equilibrium - target))

    def forecast(self, temperature, outdoor, duty, seconds):
        equilibrium = outdoor + (self.heat_rate * duty + self.bias) / self.loss_rate
        return equilibrium + (temperature - equilibrium) * math.exp(-self.loss_rate * seconds / 3600)

    def duty_to_target(self,temperature,target,outdoor,seconds):
        """Required average duty to reach a deadline, allowing for delivery delay."""
        if temperature>=target:
            return 0.0
        available=max(1,seconds-self.delay)
        initial=self.forecast(temperature,outdoor,0,self.delay)
        low=self.forecast(initial,outdoor,0,available)
        high=self.forecast(initial,outdoor,1,available)
        return max(0,min(1,(target-low)/max(1e-9,high-low)))


def solve(matrix, vector):
    """Small least-squares normal system with partial pivoting; reject singular data."""
    rows = [list(row) + [v] for row, v in zip(matrix, vector)]
    n = len(vector)
    for i in range(n):
        pivot = max(range(i, n), key=lambda j: abs(rows[j][i]))
        rows[i], rows[pivot] = rows[pivot], rows[i]
        if abs(rows[i][i]) < 1e-9:
            raise ValueError("Insufficient independent excitation")
        scale = rows[i][i]
        rows[i] = [x / scale for x in rows[i]]
        for j in range(n):
            if j != i:
                scale = rows[j][i]
                rows[j] = [a - scale * b for a, b in zip(rows[j], rows[i])]
    return [row[-1] for row in rows]


def fit_rows(rows):
    matrix = [[sum(x[i] * x[j] for x, _ in rows) for j in range(3)] for i in range(3)]
    vector = [sum(x[i] * y for x, y in rows) for i in range(3)]
    return solve(matrix, vector)


def mse(rows, coefficients):
    return sum((sum(a * b for a, b in zip(x, coefficients)) - y) ** 2
               for x, y in rows) / len(rows)


def identify_early(samples):
    """Learn local heating strength in the first day; retain independent holdout.

    Cooling near the observed conditions is an intercept. Do not pretend that
    several hours can independently identify outdoor loss and internal gains.
    No outdoor feedforward or deadline prediction is enabled by this estimate.
    """
    data = sorted(samples, key=lambda s: s.time)
    if data:
        data = [s for s in data if s.time >= data[-1].time - 86400]
    if len(data) < 400 or data[-1].time - data[0].time < 6 * 3600:
        return None, "Early tuning: need 6 hours of valid observations"
    if sum(a.heat != b.heat and a.segment == b.segment for a, b in zip(data, data[1:])) < 6:
        return None, "Early tuning: need at least 3 heating cycles"
    times = [s.time for s in data]
    coarse = [data[0]]
    for sample in data[1:]:
        if sample.time - coarse[-1].time >= 300:
            coarse.append(sample)
    split = data[int(len(data) * .75)].time
    best = None
    for delay in range(0, 10801, 300):
        train, holdout = [], []
        for a, z in zip(coarse, coarse[3:]):
            dt = z.time - a.time
            if not 840 <= dt <= 1200 or a.time - data[0].time < 10800 or a.time < split <= z.time:
                continue
            first = bisect_right(times, a.time - delay) - 1
            last = bisect_right(times, z.time - delay) - 1
            current_last = bisect_right(times, z.time) - 1
            if first < 0 or any(data[j].segment != a.segment for j in range(first, current_last + 1)):
                continue
            if any(times[j+1] - times[j] > 420 for j in range(first, current_last)):
                continue
            heat = sum(max(0, min(z.time-delay, times[j+1] if j+1 < len(times) else z.time-delay)
                               - max(a.time-delay, times[j])) * data[j].heat
                       for j in range(first, last+1)) / dt
            slope = (z.temperature - a.temperature) * 3600 / dt
            if abs(slope) > 6:
                continue
            (train if z.time < split else holdout).append(([heat, 1.0], slope))
        if len(train) < 12 or len(holdout) < 12:
            continue
        matrix = [[sum(x[i]*x[j] for x, _ in train) for j in range(2)] for i in range(2)]
        vector = [sum(x[i]*y for x, y in train) for i in range(2)]
        try:
            h, baseline = solve(matrix, vector)
        except ValueError:
            continue
        if not .05 <= h <= 10 or not -6 <= baseline <= .3:
            continue
        score = mse(train, [h, baseline])
        mean_heat = sum(x[0] for x, _ in train)/len(train)
        variance = sum((x[0]-mean_heat)**2 for x, _ in train)
        # Fifteen-minute windows overlap: do not treat every five-minute row
        # as independent evidence when bounding heating-strength uncertainty.
        uncertainty = 3 * math.sqrt(3 * score / max(1e-9, variance))
        if uncertainty > .5 * h:
            continue
        if best is None or score < best[0]:
            best = score, h, baseline, delay, train, holdout
    if best is None:
        return None, "Early tuning: waiting for a clear heating response"
    _, h, baseline, delay, train, holdout = best
    error = mse(holdout, [h, baseline])
    mean = sum(y for _, y in train)/len(train)
    baseline_error = sum((y-mean)**2 for _, y in holdout)/len(holdout)
    improvement = 1 - error/max(1e-9, baseline_error)
    heat = [x[0] for x, _ in holdout]
    if max(heat)-min(heat) < .25 or improvement < .35 or math.sqrt(error) > .35:
        return None, "Early tuning: independent observations did not confirm the response"
    return EarlyResponse(h, baseline, float(delay), math.sqrt(error), improvement,
                         data[-1].time, len(train)+len(holdout)), "Early heating response validated"


def identify(samples, previous=None):
    """Return accepted candidate and human-readable status. At least 48h required."""
    data = sorted(samples, key=lambda s: s.time)
    if len(data) < 400 or data[-1].time - data[0].time < 48 * 3600:
        return None, "Collecting: need at least 48 hours and 400 valid samples"
    # Distinct on/off transitions, not just hours of unchanged relay state.
    if sum(a.heat != b.heat and a.segment == b.segment for a, b in zip(data, data[1:])) < 12:
        return None, "Collecting: need at least 12 observed heating transitions"
    times = [s.time for s in data]
    # Preserve 30-second relay observations while fitting 5-minute temperature slopes.
    coarse = [data[0]]
    for sample in data[1:]:
        if sample.time - coarse[-1].time >= 300:
            coarse.append(sample)
    split = data[int(len(data) * 0.75)].time
    best = None
    for delay in range(0, 10801, 300):
        train, holdout = [], []
        # Overlapping fifteen-minute slopes reduce quantization noise on slow plants.
        for a, z in zip(coarse, coarse[3:]):
            dt = z.time - a.time
            if not 840 <= dt <= 1200 or a.segment != z.segment:
                continue
            if a.time - data[0].time < 10800:
                continue  # same initial coverage for every candidate delay
            # Require complete contiguous delayed-input coverage, never bridge outages.
            begin, end = a.time - delay, z.time - delay
            first = bisect_right(times, begin) - 1
            last = bisect_right(times, end) - 1
            current_first = bisect_right(times, a.time) - 1
            current_last = bisect_right(times, z.time) - 1
            if first < 0 or any(times[j+1] - times[j] > 420 for j in range(first, last)) or any(times[j+1]-times[j]>420 for j in range(current_first,current_last)):
                continue
            if any(data[j].segment != a.segment for j in range(first,current_last+1)):
                continue
            if a.time < split <= z.time:
                continue  # no feature windows overlapping the chronological split
            total = 0.0
            for j in range(first, last + 1):
                lo, hi = max(begin, times[j]), min(end, times[j+1] if j+1 < len(times) else end)
                total += max(0, hi-lo) * data[j].heat
            heat = total / dt
            slope = (z.temperature - a.temperature) * 3600 / dt
            if abs(slope) > 6:  # windows, moved sensors, discontinuities
                continue
            row = ([heat, -((a.temperature+z.temperature)/2 - (a.outdoor+z.outdoor)/2), 1.0], slope)
            (train if z.time < split else holdout).append(row)
        if len(train) < 250 or len(holdout) < 100:
            continue
        try:
            coefficients = fit_rows(train)
        except ValueError:
            continue
        h, c, b = coefficients
        if not (0.05 <= h <= 10 and 0.002 <= c <= 0.5 and abs(b) <= 2):
            continue
        score = mse(train, coefficients)
        if best is None or score < best[0]:
            best = (score, coefficients, delay, train, holdout)
    if best is None:
        return None, "Rejected: insufficient excitation or implausible thermal model"
    _, coefficients, delay, train, holdout = best
    baseline = sum(y for _, y in train) / len(train)
    baseline_mse = sum((y-baseline)**2 for _, y in holdout) / len(holdout)
    error = mse(holdout, coefficients)
    improvement = 1 - error / max(1e-9, baseline_mse)
    # Holdout must include both heating states and enough temperature response.
    heat = [x[0] for x, _ in holdout]
    if max(heat) - min(heat) < 0.5 or improvement < 0.25 or math.sqrt(error) > 0.6:
        return None, "Rejected: held-out prediction did not meet quality gates"
    candidate = ThermalModel(*coefficients, float(delay), math.sqrt(error), improvement,
                             data[-1].time, len(train)+len(holdout))
    if previous is not None and mse(holdout, [previous.heat_rate, previous.loss_rate, previous.bias]) < error * 0.95 and previous.delay == candidate.delay:
        return None, "Retained: current model predicts held-out data better"
    return candidate, "Validated passive model; PI recommendation available"
