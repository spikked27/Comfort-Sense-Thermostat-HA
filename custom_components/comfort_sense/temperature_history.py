"""Migrate an equivalent two-sensor HA mean without changing the helper."""
import asyncio
from bisect import bisect_right
from dataclasses import replace
import logging

from .blending import RoomBlend
from .control import celsius
from .const import AVERAGE
from .learning import identify

_LOGGER = logging.getLogger(__name__)


def compatible_pairs(runtime, saved):
    """Recognize only the same two members, relay, outdoor sensor and room ID."""
    from homeassistant.helpers import entity_registry as er

    signatures = saved.get("signatures", {})
    migrated = {}
    for room in runtime.rooms:
        rid, sensors = room["id"], sorted(room["temperature_sensors"])
        old = signatures.get(rid)
        if (len(sensors) != 2 or not isinstance(old,list) or len(old)!=3
                or not isinstance(old[2],list) or len(old[2])!=1
                or old[:2] != runtime.signature(room)[:2]):
            continue
        helper = old[2][0]
        state = runtime.hass.states.get(helper)
        if not state or sorted(state.attributes.get("entity_id") or []) != sensors:
            continue
        registered = er.async_get(runtime.hass).async_get(helper)
        if not registered or registered.platform != 'min_max':
            continue
        entry = runtime.hass.config_entries.async_get_entry(registered.config_entry_id)
        if not entry:
            continue
        options = {**entry.data, **entry.options}
        if options.get("type") not in ("mean", "median"):
            continue
        migrated[rid] = old[2]
    if migrated:
        average = runtime.signature(runtime.plants[-1])
        expected = [[rid, migrated.get(rid, sensors)] for rid,sensors in average[2]]
        if signatures.get(AVERAGE) == [*average[:2], expected]:
            signatures[AVERAGE] = average
        for room in runtime.rooms:
            if room["id"] in migrated:
                signatures[room["id"]] = runtime.signature(room)
    return set(migrated)


def replay(samples, series, timeout):
    """Use only preceding observations that reproduce the saved HA mean."""
    blend = RoomBlend()
    rows = {}
    for sample in samples:
        values = {}
        for key, (times, readings) in series.items():
            pos = bisect_right(times, sample.time)-1
            if pos >= 0 and sample.time-times[pos] <= timeout and readings[pos] is not None:
                values[key] = readings[pos]
        if len(values) != 2 or abs(sum(values.values())/2-sample.temperature) > .02:
            blend = RoomBlend()
            continue
        value = blend.update(sample.time, values, "adaptive")
        rows[sample.time] = replace(sample, temperature=value, reference=sample.temperature)
    if len(rows) < .97*len(samples) or not rows:
        return {}, None
    return rows, blend


async def rebuild(hass, sensors, samples, timeout):
    """Optional one-time bounded replay on the learning task, never on the relay path."""
    if not samples or "recorder" not in getattr(getattr(hass,"config",None),"components",set()):
        return {}, None
    from homeassistant.util import dt as dt_util

    def read():
        from homeassistant.components.recorder import history

        rows = history.get_significant_states(
            hass, dt_util.utc_from_timestamp(samples[0].time-timeout),
            dt_util.utc_from_timestamp(samples[-1].time+1), sensors,
            include_start_time_state=True, significant_changes_only=False,
            minimal_response=False, no_attributes=False)
        series = {}
        for sensor in sensors:
            times, values = [], []
            for state in rows.get(sensor, []):
                times.append(state.last_updated.timestamp())
                try:
                    values.append(celsius(state.state, state.attributes.get("unit_of_measurement")))
                except (TypeError, ValueError):
                    values.append(None)
            series[sensor] = times, values
        return replay(samples, series, timeout)

    try:
        from homeassistant.components.recorder import get_instance
        async with asyncio.timeout(45):
            return await get_instance(hass).async_add_executor_job(read)
    except Exception:
        _LOGGER.warning("Temperature replay unavailable. Continuing with live samples", exc_info=True)
        return {}, None


def compare(samples, previous, source_gain):
    """Score both signals on the same dates, with independent validation gates."""
    reference = [replace(s,temperature=s.reference) for s in samples]
    blended_scores, reference_scores = {}, {}
    model, reason = identify(samples, previous, source_gain, scores=blended_scores)
    _, baseline = identify(reference, None, source_gain, scores=reference_scores)
    scores = {"samples":len(samples),"reference_result":baseline,"adaptive_result":reason}
    if "rmse" in blended_scores and "rmse" in reference_scores:
        scores.update(reference_error_c_h=round(reference_scores["rmse"],3),
                      adaptive_error_c_h=round(blended_scores["rmse"],3))
    return model, reason, scores
