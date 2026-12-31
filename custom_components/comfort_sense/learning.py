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
    sunlight: float = -1.0  # kLux above the room's night baseline; -1 = unknown
    source_levels: tuple = ()  # filtered on/off fractions or kW; -1 = unknown
    reference: float | None = None  # simultaneous unfiltered room estimate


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
    solar_rate: float = 0.0  # independently validated C/hour per observed kLux
    solar_improvement: float = 0.0
    solar_max: float = 0.0  # do not extrapolate beyond validated light levels

    def to_dict(self):
        return asdict(self)

    def gains(self, pwm_seconds=1200):
        return pi_gains(self.heat_rate, self.delay, pwm_seconds, 3600 / self.loss_rate)

    def feedforward(self, target, outdoor, solar=0):
        return max(0, min(1, (self.loss_rate * (target - outdoor) - self.bias - self.solar_rate*max(0,min(solar,self.solar_max))) / self.heat_rate))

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

    def forecast(self, temperature, outdoor, duty, seconds, solar=0):
        equilibrium = outdoor + (self.heat_rate * duty + self.bias + self.solar_rate*max(0,min(solar,self.solar_max))) / self.loss_rate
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
    size=len(rows[0][0])
    matrix = [[sum(x[i] * x[j] for x, _ in rows) for j in range(size)] for i in range(size)]
    vector = [sum(x[i] * y for x, y in rows) for i in range(size)]
    return solve(matrix, vector)


def mse(rows, coefficients):
    return sum((sum(a * b for a, b in zip(x, coefficients)) - y) ** 2
               for x, y in rows) / len(rows)


def gain_offsets(data, gain):
    """Cache external heat and report gaps before searching candidate delays."""
    if gain is None:
        return None
    values, missing = [], [0]
    for sample in data:
        value = gain.predict(sample.source_levels, require_reports=True)
        values.append(value or 0.0)
        missing.append(missing[-1] + (value is None))
    return values, missing


def known_gain(offsets, first, last):
    if offsets is None:
        return 0.0
    values, missing = offsets
    if missing[last + 1] != missing[first]:
        return None
    return (values[first] + values[last]) / 2


def identify_early(samples, source_gain=None):
    """Learn local heating strength in the first day; retain independent holdout.

    Cooling near the observed conditions is an intercept. Do not pretend that
    several hours can independently identify outdoor loss and internal gains.
    No outdoor feedforward or deadline prediction is enabled by this estimate.
    """
    # Early PI estimates must not mistake confirmed solar warming for relay heat.
    data = sorted((s for s in samples if s.sunlight <= 0), key=lambda s: s.time)
    if data:
        data = [s for s in data if s.time >= data[-1].time - 86400]
    if len(data) < 400 or data[-1].time - data[0].time < 6 * 3600:
        return None, "Early tuning: need 6 hours of valid observations"
    if sum(a.heat != b.heat and a.segment == b.segment for a, b in zip(data, data[1:])) < 6:
        return None, "Early tuning: need at least 3 heating cycles"
    times = [s.time for s in data]
    offsets = gain_offsets(data, source_gain)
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
            gain = known_gain(offsets, bisect_right(times, a.time) - 1, current_last)
            if gain is None:
                continue
            slope = (z.temperature - a.temperature) * 3600 / dt
            if abs(slope) > 6 or abs(slope - gain) > 6:
                continue
            slope -= gain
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


def identify(samples, previous=None, source_gain=None, *, scores=None):
    """Return accepted candidate and human-readable status. At least 48h required."""
    data = sorted(samples, key=lambda s: s.time)
    if source_gain:
        first_report = next((sample.time for sample in data
                             if source_gain.predict(sample.source_levels, require_reports=True) is not None), None)
        if first_report is None:
            return None, "Other heat sources: waiting for sensor reports"
        data = [sample for sample in data if sample.time >= first_report]
    measured_light=[s for s in data if s.sunlight>=0]
    if measured_light:
        # Split the measured-light era, not old temperature-only history.
        # Otherwise a long existing buffer could postpone solar training until
        # all new observations move out of its final quarter.
        data=[s for s in data if s.time>=measured_light[0].time]
    if len(data) < 400 or data[-1].time - data[0].time < 48 * 3600:
        return None, "Collecting: need at least 48 hours and 400 valid samples"
    # Distinct on/off transitions, not just hours of unchanged relay state.
    if sum(a.heat != b.heat and a.segment == b.segment for a, b in zip(data, data[1:])) < 12:
        return None, "Collecting: need at least 12 observed heating transitions"
    times = [s.time for s in data]
    offsets = gain_offsets(data, source_gain)
    # Preserve 30-second relay observations while fitting 5-minute temperature slopes.
    coarse = [data[0]]
    for sample in data[1:]:
        if sample.time - coarse[-1].time >= 300:
            coarse.append(sample)
    split_data=measured_light or data
    split = split_data[int(len(split_data) * 0.75)].time
    solar_available=any(s.sunlight>=0 for s in data)
    use_solar=sum(s.sunlight>.02 for s in data)>=120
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
            if solar_available and any(data[j].sunlight<0 for j in range(current_first,current_last+1)):
                continue  # do not interpret unavailable light/forecast as darkness
            if a.time < split <= z.time:
                continue  # no feature windows overlapping the chronological split
            total = 0.0
            for j in range(first, last + 1):
                lo, hi = max(begin, times[j]), min(end, times[j+1] if j+1 < len(times) else end)
                total += max(0, hi-lo) * data[j].heat
            heat = total / dt
            gain = known_gain(offsets, current_first, current_last)
            if gain is None:
                continue
            slope = (z.temperature - a.temperature) * 3600 / dt
            if abs(slope) > 6 or abs(slope - gain) > 6:  # windows, moved sensors, discontinuities
                continue
            slope -= gain
            light=sum(max(0,min(z.time,times[j+1] if j+1<len(times) else z.time)-max(a.time,times[j]))*max(0,data[j].sunlight)
                      for j in range(current_first,current_last+1))/dt if solar_available else 0
            if not use_solar and light>.02:
                continue
            features=[heat, -((a.temperature+z.temperature)/2 - (a.outdoor+z.outdoor)/2), 1.0]
            row = (features+([light] if use_solar else []), slope)
            (train if z.time < split else holdout).append(row)
        if len(train) < 250 or len(holdout) < 100:
            continue
        try:
            coefficients = fit_rows(train)
        except ValueError:
            continue
        h, c, b = coefficients[:3]
        if not (0.05 <= h <= 10 and 0.002 <= c <= 0.5 and abs(b) <= 2):
            continue
        if use_solar and not -.1 <= coefficients[3] <= 10:
            continue
        score = mse(train, coefficients)
        if best is None or score < best[0]:
            best = (score, coefficients, delay, train, holdout)
    if best is None:
        return None, "Rejected: insufficient excitation or implausible thermal model"
    _, coefficients, delay, train, holdout = best
    solar_improvement=0.0
    if use_solar:
        # Sunlight must improve untouched predictions beyond a re-fitted model
        # without it. Require both dark and sunny holdout observations.
        if any(sum((x[3]>.02)==day for x,_ in rows)<(12 if rows is train else 6)
               for rows in (train,holdout) for day in (False,True)):
            return None,"Solar learning: waiting for independent day and night observations"
        try:
            no_solar=fit_rows([(x[:3],y) for x,y in train])
            baseline_error=mse([(x[:3],y) for x,y in holdout],no_solar)
            matrix=[[sum(x[i]*x[j] for x,_ in train) for j in range(4)] for i in range(4)]
            uncertainty=math.sqrt(max(0,3*mse(train,coefficients)*solve(matrix,[0,0,0,1])[3]))
        except ValueError:
            return None,"Solar learning: sunlight cannot yet be separated from heating"
        coefficients[3]=max(0,coefficients[3]-2*uncertainty)
        solar_improvement=1-mse(holdout,coefficients)/max(1e-9,baseline_error)
        if coefficients[3]<=0 or solar_improvement<.1:
            if math.sqrt(baseline_error)>.35:
                return None,"Solar learning: held-out sunlight benefit is not reliable yet"
            # A room can receive daylight without measurable solar heat. Keep
            # validated ordinary thermal learning available for that room.
            coefficients=no_solar
            train=[(x[:3],y) for x,y in train];holdout=[(x[:3],y) for x,y in holdout]
            use_solar=False;solar_improvement=0.0
    if not (0.05<=coefficients[0]<=10 and 0.002<=coefficients[1]<=.5 and abs(coefficients[2])<=2):
        return None,"Rejected: implausible thermal model"
    baseline = sum(y for _, y in train) / len(train)
    baseline_mse = sum((y-baseline)**2 for _, y in holdout) / len(holdout)
    error = mse(holdout, coefficients)
    improvement = 1 - error / max(1e-9, baseline_mse)
    # Holdout must include both heating states and enough temperature response.
    heat = [x[0] for x, _ in holdout]
    gates=[]
    if scores is not None:
        scores.update(rmse=math.sqrt(error), improvement=improvement, windows=len(holdout))
    if max(heat)-min(heat)<.5:gates.append("not enough independent heating variation")
    if improvement<.25:gates.append(f"prediction improvement {improvement:.0%} is below 25%")
    if math.sqrt(error)>.6:gates.append(f"temperature-rate error {math.sqrt(error):.3f} °C/h exceeds 0.60 °C/h")
    if gates:
        return None, "Rejected: held-out prediction did not meet quality gates ("+"; ".join(gates)+")"
    candidate = ThermalModel(*coefficients[:3], float(delay), math.sqrt(error), improvement,
                             data[-1].time, len(train)+len(holdout), coefficients[3] if use_solar else 0,solar_improvement,
                             max(x[3] for x,_ in train) if use_solar else 0)
    old_coefficients=([previous.heat_rate,previous.loss_rate,previous.bias]+([previous.solar_rate] if use_solar else [])) if previous else []
    if previous is not None and mse(holdout, old_coefficients) < error * 0.95 and previous.delay == candidate.delay:
        return None, "Retained: current model predicts held-out data better"
    return candidate, "Validated passive model; PI recommendation available"
