"""Read upcoming Comfort actions from the optional Scheduler integration."""
from datetime import datetime
from sys import modules

from .scheduling import Window


def comfort_slots(hass, climate_entity):
    """Yield the Scheduler records that directly select this thermostat's Comfort preset."""
    scheduler = hass.data.get("scheduler", {})
    coordinator = scheduler.get("coordinator")
    if not climate_entity or not coordinator:
        return
    getter = getattr(coordinator, "async_get_schedules", None)
    if getter is None:
        return
    for schedule in getter():
        entity_id = schedule.get("entity_id")
        state = hass.states.get(entity_id) if entity_id else None
        if not schedule.get("enabled") or state is None or state.state not in ("on", "triggered"):
            continue
        for index, slot in enumerate(schedule.get("timeslots", [])):
            if any(action.get("entity_id") == climate_entity
                   and action.get("service") == "climate.set_preset_mode"
                   and (action.get("service_data") or {}).get("preset_mode") == "comfort"
                   for action in slot.get("actions", [])):
                yield schedule, index, slot


def deadlines(hass, climate_entity, now, source, target):
    """Use Scheduler's calculated timestamps, including calendar and solar rules."""
    actions = modules.get("custom_components.scheduler.actions")
    validate = getattr(actions, "validate_condition", None)
    for schedule, index, slot in comfort_slots(hass, climate_entity):
        conditions = slot.get("conditions") or []
        try:
            if conditions:
                if validate is None:
                    continue
                matches = all if slot.get("condition_type") == "and" else any
                if not matches(validate(hass, condition) for condition in conditions):
                    continue
            timestamps = schedule["timestamps"]
            if index not in schedule["next_entries"] or not timestamps[index]:
                continue
            stamp = timestamps[index]
            if isinstance(stamp, str):
                stamp = datetime.fromisoformat(stamp)
            if stamp.tzinfo is None:
                continue
            start = stamp.timestamp()
        except (AttributeError, IndexError, KeyError, TypeError, ValueError, OverflowError):
            continue
        if start > now:
            entity_id = schedule["entity_id"]
            yield Window(f"scheduler:{entity_id}:{index}", entity_id,
                         schedule.get("name") or entity_id, source, target,
                         start, start, True, 10)
