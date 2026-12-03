"""Reconstruct room occupancy from Recorder, with bounded local history fallback."""
import asyncio
from functools import partial
import logging
import math

_LOGGER = logging.getLogger(__name__)
RETENTION = 3600


def recorded_intervals(entity_ids, histories, start, end):
    """Union sensor on-intervals; overlapping occupied sensors count only once."""
    events = []
    for entity_id in sorted(set(entity_ids)):
        for row in histories.get(entity_id, []):
            stamp = row.last_updated.timestamp()
            if math.isfinite(stamp) and stamp <= end:
                events.append((max(start, stamp), entity_id, row.state == "on"))
    states, intervals, cursor = {}, [], start
    for stamp, entity_id, occupied in sorted(events, key=lambda event:event[0]):
        if stamp > cursor:
            intervals.append((cursor, stamp, any(states.values())))
            cursor = stamp
        states[entity_id] = occupied
    if cursor < end:
        intervals.append((cursor, end, any(states.values())))
    return intervals


def saved_intervals(room, saved, now):
    """Only use finite, recent history for the same configured sensor set."""
    if not isinstance(saved, dict) or saved.get("sensors") != sorted(set(room["occupancy_sensors"])):
        return []
    until = saved.get("end")
    if not isinstance(until,(int,float)) or not math.isfinite(until) or not now-RETENTION <= until <= now:
        return []
    result = []
    rows = saved.get("intervals")
    if not isinstance(rows,list):
        return []
    for row in rows:
        if not isinstance(row,(list,tuple)) or len(row) != 3:
            return []
        start,end,value = row
        if (not all(isinstance(v,(int,float)) and math.isfinite(v) for v in row)
                or value not in (0,1) or end < start or end > until):
            return []
        start = max(start, now-RETENTION)
        if end > start:
            result.append((start,end,value))
    # A saved interval ends at the last observation. Downtime stays uncounted.
    return result


def save_windows(rooms, occupancy, observed_at):
    """Persist real observations, without extending them through future downtime."""
    return {room["id"]:{
        "sensors":sorted(set(room["occupancy_sensors"])), "end":observed_at,
        "intervals":[[max(start+observed_at-window.elapsed,observed_at-RETENTION),
                      end+observed_at-window.elapsed,value]
                     for start,end,value in window.history or []
                     if end+observed_at-window.elapsed > observed_at-RETENTION],
    } for room in rooms for window in [occupancy[room["id"]]]}


async def restore_windows(hass, rooms, saved):
    """Load history off the event loop; unavailable Recorder never blocks control."""
    from homeassistant.util import dt as dt_util

    now = dt_util.utcnow().timestamp()
    if not isinstance(saved,dict):
        saved = {}
    result = {r["id"]:saved_intervals(r,saved.get(r["id"]),now) for r in rooms}
    status = {rid:"Saved recent history" if intervals else "No recorded history"
              for rid,intervals in result.items()}
    entities = sorted({e for r in rooms for e in r["occupancy_sensors"]})
    if not entities or "recorder" not in getattr(getattr(hass,"config",None),"components",set()):
        return result,status,now
    try:
        from homeassistant.components.recorder import get_instance, history

        async with asyncio.timeout(10):
            recorder = get_instance(hass)
            if not await asyncio.shield(recorder.async_db_ready):
                raise RuntimeError("Recorder database is not ready")
            histories = await recorder.async_add_executor_job(partial(
                history.get_significant_states,hass,
                dt_util.utc_from_timestamp(now-RETENTION),dt_util.utc_from_timestamp(now),entities,
                include_start_time_state=True,significant_changes_only=False,
                minimal_response=False,no_attributes=True))
        for room in rooms:
            if any(histories.get(e) for e in room["occupancy_sensors"]):
                result[room["id"]] = recorded_intervals(room["occupancy_sensors"],histories,now-RETENTION,now)
                status[room["id"]] = "Recorder history"
    except Exception:  # Recorder is optional; a database failure must not prevent heating.
        _LOGGER.warning("Could not restore occupancy from Recorder; using saved recent history",exc_info=True)
    return result,status,now
