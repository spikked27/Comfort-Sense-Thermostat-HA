"""Validate shared settings for setup, options and stored entry data."""
import math
from datetime import time
from .const import DEFAULTS, HEAT_SOURCE_DOMAINS, HEAT_SOURCE_LIMIT, OCCUPANCY_WINDOWS
from .scheduling import migrate_config


def validate(config):
    config = {**DEFAULTS, **migrate_config(config)}
    if not str(config.get("heater", "")).startswith("switch."):
        raise ValueError("A switch heater is required")
    for key, low, high in [
        ("comfort_temperature", 5, 27), ("away_temperature", 5, 27), ("boost_temperature", 5, 27),
        ("occupancy_margin",0,100), ("minimum_occupancy_minutes",0,60),
        ("room_buffer",0,10), ("morning_target",5,27), ("morning_duration",1,240),
        ("sleep_temperature", 5, 27), ("boost_minutes", 1, 240), ("manual_hold_minutes",1,1440),
        ("occupancy_rise_minutes", 1, 60), ("occupancy_decay_minutes", 1, 180),
        ("away_delay_minutes", 0, 180), ("sensor_timeout_minutes", 5, 1440),
        ("min_on_seconds", 30, 3600), ("min_off_seconds", 30, 3600),
        ("pwm_seconds", 120, 7200), ("max_temperature", 10, 35),
        ("max_preheat_minutes", 15, 480), ("fallback_heat_rate", 0.1, 5),
        ("average_kp", 0, 2), ("average_ki", 0, 0.001), ("average_kd", 0, 3600),
    ]:
        v = float(config[key])
        if not math.isfinite(v) or not low <= v <= high:
            raise ValueError(f"Invalid {key}")
        config[key] = v
    if config["pwm_seconds"] < config["min_on_seconds"] + config["min_off_seconds"]:
        raise ValueError("PWM must cover minimum on and off periods")
    rooms = config.get("rooms", [])
    if not isinstance(config["solar_enabled"],bool):
        raise ValueError("Choose whether solar gain is enabled")
    weather=config["solar_weather_entity"]
    if not isinstance(weather,str) or weather and not weather.startswith("weather."):
        raise ValueError("Select a weather entity for solar gain")
    if config["reaction_time"] not in ("fast","medium","slow"):
        raise ValueError("Choose Fast, Medium or Slow occupancy reaction")
    if config["minimum_occupancy_minutes"] > OCCUPANCY_WINDOWS[config["reaction_time"]]/60:
        raise ValueError("Minimum occupied time must fit within the selected occupancy history window")
    if config["average_tuning_mode"] not in ("manual", "auto"):
        raise ValueError("Choose manual or automatic average tuning")
    if not rooms or len(rooms) > 20:
        raise ValueError("Configure 1 to 20 rooms")
    ids, names = set(), set()
    for room in rooms:
        room.setdefault("solar_sensor", "")
        room.setdefault("solar_sensor_reporting", "periodic")
        if room["solar_sensor_reporting"] not in ("periodic", "on_change"):
            raise ValueError("Choose periodic or change-only light sensor reporting")
        room.setdefault("solar_lights_mode", "auto")
        room.setdefault("solar_lights", [])
        if room["solar_lights_mode"] not in ("auto", "selected"):
            raise ValueError("Choose automatic or selected lights for solar learning")
        if (not isinstance(room["solar_lights"],list) or
            any(not isinstance(e,str) or not e.startswith("light.") for e in room["solar_lights"]) or
            len(set(room["solar_lights"]))!=len(room["solar_lights"] )):
            raise ValueError("Select unique light entities for solar learning")
        if not isinstance(room["solar_sensor"],str) or room["solar_sensor"] and not room["solar_sensor"].startswith("sensor."):
            raise ValueError("Select a room illuminance sensor")
        room.setdefault("tuning_mode", "auto")
        sensors = room.get("temperature_sensors")
        if (not isinstance(sensors, list) or not sensors or
                any(not isinstance(s, str) or not s.startswith("sensor.") for s in sensors)
                or len(sensors) != len(set(sensors))):
            raise ValueError("Choose distinct temperature sensors")
        # Upgrades retain their original calculation. New rooms opt into adaptive blending.
        room.setdefault("temperature_calculation", "median" if len(sensors) > 1 else "adaptive")
        if room["temperature_calculation"] not in ("adaptive", "average", "median"):
            raise ValueError("Choose adaptive, average or median temperature")
        for key, default, high in [("kp", 0.2, 2), ("ki", 0.000035, 0.001), ("kd", 0.0, 3600)]:
            room.setdefault(key, default)
            if not math.isfinite(float(room[key])) or not 0 <= room[key] <= high:
                raise ValueError(f"Invalid room {key}")
        if room["tuning_mode"] not in ("manual", "auto"):
            raise ValueError("Choose manual or automatic room tuning")
        if room["id"] in ids or room["name"] in names or room["name"] in ("Auto", "Average"):
            raise ValueError("Room names must be unique")
        ids.add(room["id"])
        names.add(room["name"])
    heat_sources = config["heat_sources"]
    if not isinstance(heat_sources, list) or len(heat_sources) > HEAT_SOURCE_LIMIT:
        raise ValueError(f"Choose up to {HEAT_SOURCE_LIMIT} other heat sources")
    seen = set()
    for source in heat_sources:
        if not isinstance(source, dict):
            raise ValueError("Invalid heat source settings")
        entity = source.get("entity_id")
        if not isinstance(entity, str) or entity.partition(".")[0] not in HEAT_SOURCE_DOMAINS or not entity.partition(".")[2]:
            raise ValueError("Select an on/off entity or power sensor for each heat source")
        if entity == config["heater"] or entity in seen:
            raise ValueError("Select a different entity for each heat source, separate from the heater relay")
        seen.add(entity)
        assigned = source.get("rooms", [])
        if not isinstance(assigned, list) or any(not isinstance(rid, str) or rid not in ids for rid in assigned):
            raise ValueError("Heat source refers to a missing room")
        source["rooms"] = sorted(set(assigned))
    config["heat_sources"] = sorted(heat_sources, key=lambda source: source["entity_id"])
    schedule_ids=set()
    if config["solar_enabled"] and (not weather or not config["outdoor_sensor"] or not any(r["solar_sensor"] for r in rooms)):
        raise ValueError("Solar gain needs a weather source, outdoor temperature and at least one room light sensor")
    try:
        start=time.fromisoformat(config["alarm_window_start"])
        end=time.fromisoformat(config["alarm_window_end"])
        if start.tzinfo is not None or end.tzinfo is not None or start==end:
            raise ValueError("Wake-up window start and end must differ")
    except (ValueError,TypeError):
        raise ValueError("Choose different valid wake-up window times") from None
    if not isinstance(config["morning_enabled"],bool):
        raise ValueError("Invalid morning enabled setting")
    if not isinstance(config["alarm_sensors"],list) or any(not isinstance(e,str) or not e.startswith("sensor.") for e in config["alarm_sensors"]):
        raise ValueError("Select alarm sensors")
    if len(set(config["alarm_sensors"]))!=len(config["alarm_sensors"]):
        raise ValueError("Duplicate alarm sensors")
    if config["morning_enabled"] and not config["alarm_sensors"]:
        raise ValueError("Morning comfort needs an alarm sensor")
    if not isinstance(config["alarm_owners"],dict) or any(e not in config["alarm_sensors"] or not isinstance(p,str) or not p.startswith("person.") for e,p in config["alarm_owners"].items()):
        raise ValueError("Invalid alarm owner")
    if config["morning_source"] not in {"Auto","Average",*ids} or config["morning_target"]>=config["max_temperature"]:
        raise ValueError("Invalid morning target or room")
    for binding in config["schedules"]:
        if binding["id"] in schedule_ids or not binding["name"].strip():
            raise ValueError("Invalid schedule name or ID")
        schedule_ids.add(binding["id"])
        if not binding.get("weekly") and not str(binding.get("entity_id","")).startswith("schedule."):
            raise ValueError("Select a native Schedule helper")
        if binding["source"] not in {"Auto","Average",*ids}:
            raise ValueError("Schedule refers to a missing room")
        if not math.isfinite(float(binding["target"])) or not 5<=binding["target"]<config["max_temperature"]:
            raise ValueError("Invalid schedule target")
        if binding["data_temperature_unit"] not in ("°C","°F") or not 0<=binding["priority"]<=100:
            raise ValueError("Invalid schedule settings")
    if config["sleep_room"] and config["sleep_room"] not in ids:
        raise ValueError("Sleep room no longer exists")
    guest = config["guest_room"]
    if not isinstance(guest, str) or (guest and (
        guest not in ids or not config["sleep_room"] or guest == config["sleep_room"]
    )):
        raise ValueError("Select two different rooms for Sleep and Guest mode")
    if not isinstance(config["guest_mode"], bool) or (config["guest_mode"] and not guest):
        raise ValueError("Choose a guest room before enabling Guest mode")
    if max(config[k] for k in ("comfort_temperature", "away_temperature", "boost_temperature", "sleep_temperature")) >= config["max_temperature"]:
        raise ValueError("Preset targets must be below safety limit")
    return config
