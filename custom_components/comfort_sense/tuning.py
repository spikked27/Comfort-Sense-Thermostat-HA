"""Read-only learning diagnostics; readiness is not a PID accuracy percentage.

The full identifier needs 48 hours, 400 samples and 12 relay transitions before
attempting a fit. Meeting those prerequisites does not guarantee validation.
RMSE measures fifteen-minute temperature *slopes* in degrees/hour, not room
temperature error or the probability of a correct PID output.
"""
from datetime import datetime, timezone
import math

TUNING_STATES = ["learning", "early_tuning", "validated", "establishing", "refining", "fine_tuning",
                 "manual", "mixed", "paused", "no_active_room"]
MODEL_MAX_AGE = 14 * 86400


def evidence(samples, now, scale=1.0):
    """Summarize the same bounded observations used by the identifier.

    Never bridge outages or segment changes when counting heat transitions or
    observed time. Older runtimes do not have the controlled-sample flag.
    """
    data = sorted((s for s in samples if getattr(s, "controlled", True)
                   and all(math.isfinite(getattr(s, k)) for k in ("time", "temperature", "outdoor", "heat"))
                   and now - MODEL_MAX_AGE <= s.time <= now), key=lambda s: s.time)
    span = data[-1].time - data[0].time if data else 0
    transitions = 0
    observed = 0.0
    for a, b in zip(data, data[1:]):
        if a.segment == b.segment and 0 < b.time - a.time <= 420:
            observed += b.time - a.time
            transitions += a.heat != b.heat
    # These are collection prerequisites, not a convergence estimate or an ETA.
    readiness = min(1.0, span / (48 * 3600), len(data) / 400, transitions / 12)
    remaining = []
    if span < 48 * 3600:
        remaining.append("Need 48 hours of observation span")
    if len(data) < 400:
        remaining.append("Need 400 valid samples")
    if transitions < 12:
        remaining.append("Need 12 observed heating transitions")
    return {
        "data_readiness_percent": round(readiness * 100, 1),
        "sample_count": len(data),
        "daylight_sample_count": sum(getattr(s, "sunlight", -1) > .02 for s in data),
        "observation_span_hours": round(span / 3600, 2),
        "observed_hours": round(observed / 3600, 2),
        "heating_transitions": transitions,
        "outdoor_temperature_range": round((max(s.outdoor for s in data) - min(s.outdoor for s in data)) * scale, 2) if data else None,
        "indoor_outdoor_difference_range": round((max(s.temperature - s.outdoor for s in data)
                                                  - min(s.temperature - s.outdoor for s in data)) * scale, 2) if data else None,
        "remaining_prerequisites": remaining,
    }


def report(snapshot):
    """Build a serializable diagnostic report from an immutable runtime snapshot."""
    now = snapshot["now"]
    unit = snapshot["temperature_unit"]
    scale = 1.8 if unit == "°F" else 1.0
    offset = 32 if unit == "°F" else 273.15 if unit == "K" else 0
    selected = snapshot["selected"]
    controllers = {}
    for plant in snapshot["plants"]:
        rid = plant["id"]
        row = evidence(snapshot["samples"].get(rid, ()), now, scale)
        model = snapshot["models"].get(rid)
        if model and not 0 <= now - model["fitted_at"] < MODEL_MAX_AGE:
            model = None
        early = snapshot["early_models"].get(rid)
        if early and not 0 <= now - early["fitted_at"] < 86400:
            early = None
        applied = bool(model and snapshot["applied"].get(rid) == model["fitted_at"]
                       and plant["tuning_mode"] == "auto")
        early_applied = bool(not model and early and rid in snapshot["early_applied"]
                             and plant["tuning_mode"] == "auto")
        # A partial Average cannot use its learned controller, even if a valid
        # model is retained for when all of its rooms become available again.
        if rid == "_average" and not snapshot["average_complete"]:
            applied = early_applied = False
        fit = model or early
        row.update({
            "name": plant["name"], "selected": rid in selected,
            "tuning_mode": plant["tuning_mode"],
            "stage": "full" if model else "early" if early else "collecting",
            "status": "manual" if plant["tuning_mode"] == "manual" else
                      "validated" if applied else "early_tuning" if early_applied else "learning",
            "model_applied": applied or early_applied,
            "last_fit_result": snapshot["learning_status"].get(rid, "Collecting observations"),
            "fit_explanation": ("Latest update was not accepted; the previous validated model remains available and learning continues"
                if model and snapshot["learning_status"].get(rid, "").startswith("Rejected:") else
                "No validated full model yet; automatic control continues with available early or fallback tuning"
                if not model else "Accepted model remains available; learning continues"),
            "prediction_rate_rmse": round(fit["validation_rmse"] * scale, 3) if fit else None,
            "prediction_rate_unit": f"{unit}/h",
            "validation_improvement_percent": round(fit["improvement"] * 100, 1) if fit else None,
            "model_age_hours": round((now - fit["fitted_at"]) / 3600, 2) if fit else None,
            "last_validated": datetime.fromtimestamp(fit["fitted_at"], timezone.utc).isoformat() if fit else None,
            "outdoor_model_validated": model is not None,
            "outdoor_coefficient": round(model["loss_rate"] / model["heat_rate"], 6) if model else None,
            "outdoor_coefficient_unit": "duty fraction per °C",
            "automatic_adjustment": snapshot.get("adaptation", {}).get(rid, {}),
        })
        if row["automatic_adjustment"].get("adjustment_under_evaluation"):
            row["next_step"] = "Checking the new gains across heating and idle periods before the next model update"
        elif fit:
            row["next_step"] = ("Accepted full model remains available; new candidates must pass validation" if model else
                                "Collect and validate the full outdoor heat-loss model")
        elif row["remaining_prerequisites"]:
            row["next_step"] = "; ".join(row["remaining_prerequisites"])
        else:
            row["next_step"] = "Collection prerequisites met; waiting for a model to pass independent validation"
        if rid == "_average" and not snapshot["average_complete"]:
            row["next_step"] = "Waiting for valid temperatures from every configured room"
        controllers[rid] = row

    active = [controllers[rid] for rid in selected if rid in controllers]
    modes = {r["tuning_mode"] for r in active}
    pause = ("Shadow mode" if snapshot["shadow"] else "Thermostat is off" if snapshot["mode"] == "off" else
             "Heating relay unavailable" if snapshot["actual"] is None else
             "Heater command failed" if snapshot["reason"] == "Heater command failed" else
             "No outdoor sensor configured" if not snapshot["outdoor_sensor"] else
             "Outdoor temperature unavailable" if snapshot["outdoor"] is None else None)
    status = ("no_active_room" if not active else "manual" if modes == {"manual"} else
              "paused" if pause else "mixed" if len(modes) > 1 else
              "validated" if all(r["status"] == "validated" for r in active) else
              "early_tuning" if all(r["status"] in ("validated", "early_tuning") for r in active) else "learning")
    outdoor = snapshot["outdoor_compensation"]
    adjustment = ([snapshot.get("group_adaptation", {})] if snapshot.get("controller") == "_group" else
                  [r["automatic_adjustment"] for r in active if r["tuning_mode"] == "auto"])
    adjustment = [a for a in adjustment if a]
    phase = next((stage for stage in ("establishing", "refining", "fine_tuning")
                  if any(a["stage"] == stage for a in adjustment)), None)
    if status == "validated" and phase:
        status = phase
    return {
        "status": status,
        "active_source": snapshot["active_source"],
        "control_reason": snapshot["reason"],
        "automatic_adjustment_stage": phase,
        "automatic_step_limit_percent": max((a["maximum_adjustment_percent"] for a in adjustment), default=None),
        "active_controllers": [r["name"] for r in active],
        "data_readiness_percent": min((r["data_readiness_percent"] for r in active if r["tuning_mode"] == "auto"), default=None),
        "readiness_meaning": "Collection prerequisites only; 100% does not mean validated or 100% PID accuracy",
        "validated_controllers": sum(r["stage"] == "full" for r in controllers.values()),
        "total_controllers": len(controllers),
        "learning_paused_reason": pause,
        "outdoor_sensor": snapshot["outdoor_sensor"] or None,
        "outdoor_temperature": round(snapshot["outdoor"] * scale + offset, 2) if snapshot["outdoor"] is not None else None,
        "temperature_unit": unit,
        "outdoor_compensation_status": outdoor["status"],
        "outdoor_coefficient": outdoor["coefficient"],
        "outdoor_coefficient_unit": outdoor["coefficient_unit"],
        "outdoor_applied_duty_percent": outdoor["applied_duty_percent"],
        "controllers": controllers,
    }
