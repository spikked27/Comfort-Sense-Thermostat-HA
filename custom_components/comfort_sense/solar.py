"""Daylight evidence and time-resolved solar forecasts, independent of HA I/O.

Lux is an explanatory input, never a fixed lux-to-watts conversion. Thermal
identification learns the coefficient alongside heater strength and heat loss.
Unknown inputs use -1; they must never be mistaken for confirmed darkness.
"""
from collections import deque
import math
from statistics import median


def sunny(item):
    if not isinstance(item, dict):
        return False
    cloud = item.get("cloud_coverage")
    if isinstance(cloud, (int, float)) and math.isfinite(cloud):
        return 0 <= cloud <= 30
    return item.get("condition") == "sunny"


class Daylight:
    """Night baseline and observed room exposure, grouped by solar azimuth."""
    def __init__(self):
        self.night = deque(maxlen=96)
        self.profile = deque(maxlen=4032)  # 14 days, at most one point / 5 min
        self.last_recorded = 0.0
        self.feature = -1.0
        self.status = "Waiting for daylight"
        self._expected_at=None
        self._expected={}

    def observe(self, now, lux, elevation, azimuth, clear, artificial=False):
        self.feature = -1.0
        valid = isinstance(lux, (int, float)) and math.isfinite(lux) and 0 <= lux <= 250000
        if elevation is None or not math.isfinite(elevation):
            self.status = "Sun position unavailable"
            return self.feature
        if elevation <= 0:
            self.feature = 0.0  # room lights cannot create solar heat after sunset
            self.status = "Night · no incoming solar gain"
            if valid and not artificial and now-self.last_recorded >= 300:
                self.night.append(float(lux)); self.last_recorded = now
            return self.feature
        if not valid:
            self.status = "Light sensor unavailable"
        elif artificial:
            self.status = "Room lights on · sunlight uncertain"
        elif not clear:
            self.status = "Waiting for a sunny forecast"
        elif not self.night:
            self.status = "Waiting for a night light baseline"
        else:
            baseline = median(sorted(self.night)[:max(1, len(self.night)//2)])
            increase = max(0.0, lux-baseline)
            self.feature = min(10.0, increase/1000) if increase >= max(20, baseline*.2) else 0.0
            self.status = "Daylight confirmed · collecting response" if self.feature else "Sun up · waiting for room daylight"
            if now-self.last_recorded >= 300 and azimuth is not None and math.isfinite(azimuth):
                self.profile.append((now, int(azimuth//10), self.feature))
                self._expected.clear()
                self.last_recorded = now
        return self.feature

    def expected(self, now, azimuth):
        if self._expected_at!=int(now//300):
            self._expected.clear();self._expected_at=int(now//300)
        key=int(azimuth//10)
        if key in self._expected:return self._expected[key]
        values = [v for t, bucket, v in self.profile if now-14*86400 <= t <= now and bucket == key]
        # No extrapolation into an unobserved sunlight window.
        result=median(values) if len(values) >= 3 else 0.0
        self._expected[key]=result
        return result

    def saved(self):
        return {"night": list(self.night), "profile": list(self.profile)}

    def restore(self, value, now):
        if not isinstance(value, dict):
            return
        night=value.get('night',[]);profile=value.get('profile',[])
        if not isinstance(night,(list,tuple)):night=[]
        if not isinstance(profile,(list,tuple)):profile=[]
        self.night.extend(v for v in night[-96:] if isinstance(v, (int,float)) and math.isfinite(v) and 0 <= v <= 250000)
        for row in profile[-4032:]:
            if (isinstance(row, (list,tuple)) and len(row)==3 and all(isinstance(v,(int,float)) and math.isfinite(v) for v in row)
                and now-14*86400 <= row[0] <= now and 0 <= row[1] <= 35 and 0 <= row[2] <= 10):
                self.profile.append(tuple(row))


class SolarForecast:
    """Integrate heat only at the times confirmed/forecast daylight can arrive."""
    def __init__(self, model, now, feature):
        self.model, self.now, self.feature = model, now, feature

    def __getattr__(self, name):
        return getattr(self.model, name)

    def project(self, temperature, outdoor, seconds, duty, heat_start=0):
        elapsed = 0.0
        while elapsed < seconds:
            step = min(300, seconds-elapsed)
            middle = elapsed+step/2
            heat = duty if middle >= heat_start else 0
            solar = self.feature(self.now+middle)
            temperature = self.model.forecast(temperature, outdoor, heat, step, solar=solar)
            elapsed += step
        return temperature

    def time_to_target(self, temperature, target, outdoor):
        if temperature >= target:
            return 0.0
        for seconds in range(300, 28801, 300):
            temperature=self.model.forecast(temperature,outdoor,float(seconds-150>=self.model.delay),300,solar=self.feature(self.now+seconds-150))
            if temperature >= target:
                return float(seconds)
        return math.inf

    def lead_to_deadline(self, temperature, target, outdoor, seconds):
        if seconds <= 0:
            return self.time_to_target(temperature,target,outdoor)
        if self.project(temperature,outdoor,seconds,0) >= target:
            return 0.0
        if self.project(temperature,outdoor,seconds,1,self.model.delay) < target:
            return math.inf
        lo,hi=0.0,seconds
        for _ in range(16):
            lead=(lo+hi)/2
            if self.project(temperature,outdoor,seconds,1,max(0,seconds-lead)+self.model.delay) >= target:
                hi=lead
            else:
                lo=lead
        return hi

    def duty_to_target(self, temperature, target, outdoor, seconds):
        if temperature >= target:
            return 0.0
        low=self.project(temperature,outdoor,seconds,0)
        high=self.project(temperature,outdoor,seconds,1,self.model.delay)
        return max(0,min(1,(target-low)/max(1e-9,high-low)))
