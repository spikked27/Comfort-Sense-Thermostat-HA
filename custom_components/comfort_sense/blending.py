"""Causal room temperature estimates. All temperatures in Celsius, time in seconds."""
from collections import deque
from statistics import median, fmean


class RoomBlend:
    """Measure change cadence, never treating identical states as sensor outages."""

    def __init__(self):
        self.changes = {}
        self.values = {}
        self.last = None
        self.output = None
        self.leader = None
        self.diverged = None
        self.detail = {}
        self.trend = deque()

    def update(self, now, values, method):
        valid = {key: v for key, v in values.items() if v is not None}
        if not valid:
            self.__init__()
            return None
        dt = now - self.last if self.last is not None else 0
        reset = self.last is None or not 0 <= dt <= 420 or valid.keys() != self.values.keys()
        if reset:
            self.diverged = self.leader = None
            self.trend.clear()
        for key, value in valid.items():
            times = self.changes.setdefault(key, deque(maxlen=13))
            if self.values.get(key) is None:
                times.clear()
            elif self.values[key] != value and (not times or now > times[-1]):
                times.append(now)
        rates = {}
        for key in valid:
            recent = [t for t in self.changes[key] if 0 <= now - t <= 86400]
            if len(recent) >= 4:
                rates[key] = median(b-a for a,b in zip(recent, recent[1:]))
        center = median(valid.values())
        raw = fmean(valid.values()) if method == "average" else center
        spread = max(valid.values()) - min(valid.values())
        if len(valid) > 1 and spread >= 1.5:
            if self.diverged is None:
                self.diverged = now
        else:
            self.diverged = None
        leader = None
        result = raw
        if method == "adaptive" and len(valid) > 1:
            # Equal rates give no evidence for favoring either sensor. Reject a
            # lone outlier when three or more sensors can establish a consensus.
            ranked = sorted((rate,k) for k,rate in rates.items()
                            if len(valid) == 2 or abs(valid[k]-center) <= 1.0)
            if len(ranked) >= 2:
                speed, candidate = ranked[0]
                if (speed * 1.5 <= ranked[1][0] and
                        now - self.changes[candidate][-1] <= max(1800, speed * 3)):
                    leader = candidate
            if not reset:
                # One low-pass update per change, independent of HA polling.
                # A leader contributes its change, never its absolute offset.
                result = self.output
                if valid != self.values:
                    delta = valid[leader] - self.values[leader] if leader else 0
                    result = (raw + self.output + .5*delta)/2
                else:
                    # If all devices settle, let the offset expire over minutes
                    # 40–60. The result is independent of the number of polls.
                    last_change = max((self.changes[k][-1] for k in valid if self.changes[k]),
                                      default=now)
                    remaining = last_change + 3600 - now
                    if remaining <= 0:
                        result = raw
                    elif remaining < 1200:
                        result = raw + (result-raw) * remaining/min(1200,remaining+dt)
                # Limit control lag relative to the unsmoothed reading. Clipping
                # to the two sensors' instantaneous range recreates a step when
                # a slow sensor finally catches up with the other one.
                result = min(raw + .6, max(raw - .6, result))
        self.detail = {
            "method": method if len(values) > 1 else "single",
            "available": len(valid), "configured": len(values),
            "reference_c": raw, "spread_c": round(spread, 3),
            "persistent_difference": self.diverged is not None and now-self.diverged >= 1800,
            "trend_sensor": leader,
            "change_minutes": {k:round(v/60, 1) for k,v in rates.items()},
        }
        self.values, self.last, self.output, self.leader = valid, now, result, leader
        if not self.trend or now-self.trend[-1][0] >= 25:
            self.trend.append((now,result,raw))
        while self.trend and now-self.trend[0][0] > 900:
            self.trend.popleft()
        return result

    def falling(self):
        """A net drop across real elapsed time, with no recent rebound."""
        if not self.trend or self.last-self.trend[0][0] < 600:
            return False
        return (self.trend[0][1]-self.output >= .05
                and self.trend[0][2] > self.detail["reference_c"]
                and self.output <= min(v for _,v,_ in self.trend)+.02)

    def save(self):
        return {"time":self.last, "values":self.values, "output":self.output,
                "diverged":self.diverged, "changes":{k:list(v) for k,v in self.changes.items()}}

    def restore(self, saved, now, entities):
        """A recent offset may survive a restart. Never restore a stale reading."""
        if not isinstance(saved, dict):
            return
        try:
            stamp, values, output = saved["time"], saved["values"], saved["output"]
            if not isinstance(values, dict) or set(values) != set(entities) or not 0 <= now-stamp <= 86400:
                return
            if not all(-60 <= v <= 70 for v in [output,*values.values()]):
                return
            changes = {}
            for key in entities:
                rows = saved["changes"][key][-13:]
                changes[key] = deque(sorted({t for t in rows if now-86400 <= t <= stamp}),maxlen=13)
            self.changes, self.values = changes, values
            if now-stamp <= 420:
                self.last, self.output = stamp, output
                since = saved.get("diverged")
                if isinstance(since,(int,float)) and 0 <= since <= stamp:
                    self.diverged = since
        except (KeyError, ValueError, TypeError, OverflowError):
            return
