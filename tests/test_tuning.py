"""Diagnostics must distinguish evidence, accepted models, and applied tuning."""
import copy
from dataclasses import dataclass
import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location("tuning", Path(__file__).resolve().parents[1] /
                                            "custom_components/comfort_sense/tuning.py")
tuning = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tuning)


@dataclass(frozen=True)
class Sample:
    time: float
    temperature: float = 20
    outdoor: float = 5
    heat: float = 0
    segment: int = 0
    controlled: bool = True


def fixture():
    now = 2_000_000.0
    data = [Sample(now - (600 - i) * 300, outdoor=5 + i / 100, heat=float(i % 30 < 15)) for i in range(601)]
    model = dict(heat_rate=2, loss_rate=.08, bias=.1, delay=1800, validation_rmse=.3,
                 improvement=.6, fitted_at=now - 3600, samples=400)
    return dict(now=now, temperature_unit="°C", plants=[dict(id="room", name="Bedroom", tuning_mode="auto"),
                dict(id="_average", name="Average", tuning_mode="auto")],
                samples={"room": data, "_average": data}, models={"room": model}, early_models={}, early_applied=[],
                applied={"room": model["fitted_at"]}, learning_status={"room": "Rejected: newer candidate failed"},
                average_complete=True, selected=["room"], active_source="Bedroom", shadow=False,
                mode="heat", actual=False, reason="Room control", outdoor_sensor="sensor.outdoor", outdoor=5,
                outdoor_compensation=dict(status="Learned", coefficient=.04,
                                          coefficient_unit="duty fraction per °C", applied_duty_percent=25))


class TuningTests(unittest.TestCase):
    def test_accepted_model_survives_rejected_candidate_and_is_read_only(self):
        state = fixture()
        before = copy.deepcopy(state)
        result = tuning.report(state)
        self.assertEqual(result["status"], "validated")
        self.assertEqual(result["validated_controllers"], 1)
        self.assertEqual(result["controllers"]["room"]["validation_improvement_percent"], 60)
        self.assertEqual(result["controllers"]["room"]["last_fit_result"], "Rejected: newer candidate failed")
        self.assertEqual(state, before)

    def test_collection_completion_does_not_mean_pid_accuracy(self):
        state = fixture()
        state["selected"] = ["_average"]
        result = tuning.report(state)
        self.assertEqual(result["data_readiness_percent"], 100)
        self.assertEqual(result["status"], "learning")
        self.assertIsNone(result["controllers"]["_average"]["prediction_rate_rmse"])

    def test_gaps_segments_and_legacy_uncontrolled_data_are_not_cycles(self):
        data = [Sample(0), Sample(30, heat=1, segment=1), Sample(600, heat=0, segment=1),
                Sample(630, heat=1, segment=1), Sample(660, heat=0, segment=1, controlled=False)]
        result = tuning.evidence(data, 660)
        self.assertEqual(result["sample_count"], 4)
        self.assertEqual(result["heating_transitions"], 1)
        self.assertEqual(result["observed_hours"], .01)
        self.assertLess(result["data_readiness_percent"], 1)

    def test_fahrenheit_uses_offset_only_for_temperature_not_rate_error(self):
        state = fixture()
        state["temperature_unit"] = "°F"
        result = tuning.report(state)
        self.assertEqual(result["outdoor_temperature"], 41)
        row = result["controllers"]["room"]
        self.assertEqual(row["prediction_rate_rmse"], .54)
        self.assertEqual(row["prediction_rate_unit"], "°F/h")
        self.assertEqual(row["outdoor_coefficient"], .04)
        self.assertEqual(row["outdoor_coefficient_unit"], "duty fraction per °C")

    def test_expired_or_future_models_are_not_validated(self):
        for fitted in (2_000_001, 2_000_000 - 14 * 86400):
            state = fixture()
            state["models"]["room"]["fitted_at"] = fitted
            state["applied"]["room"] = fitted
            result = tuning.report(state)
            self.assertEqual(result["status"], "learning")
            self.assertEqual(result["validated_controllers"], 0)

    def test_group_requires_all_active_controllers_to_be_validated(self):
        state = fixture()
        state["selected"] = ["room", "_average"]
        self.assertEqual(tuning.report(state)["status"], "learning")
        state["plants"][1]["tuning_mode"] = "manual"
        self.assertEqual(tuning.report(state)["status"], "mixed")
        state["selected"] = ["_average"]
        self.assertEqual(tuning.report(state)["status"], "manual")
        self.assertIsNone(tuning.report(state)["data_readiness_percent"])

    def test_average_incomplete_cannot_claim_applied_tuning(self):
        state = fixture()
        state["models"]["_average"] = state["models"]["room"]
        state["applied"]["_average"] = state["applied"]["room"]
        state["selected"] = ["_average"]
        state["average_complete"] = False
        result = tuning.report(state)
        self.assertEqual(result["status"], "learning")
        self.assertFalse(result["controllers"]["_average"]["model_applied"])

    def test_pauses_keep_validation_evidence(self):
        for changes, reason in (({"shadow": True}, "Shadow mode"), ({"mode": "off"}, "Thermostat is off"),
                                ({"outdoor": None}, "Outdoor temperature unavailable"),
                                ({"outdoor_sensor": ""}, "No outdoor sensor configured"),
                                ({"actual": None}, "Heating relay unavailable"),
                                ({"reason": "Heater command failed"}, "Heater command failed")):
            state = fixture()
            state.update(changes)
            result = tuning.report(state)
            self.assertEqual(result["status"], "paused")
            self.assertEqual(result["learning_paused_reason"], reason)
            self.assertEqual(result["validated_controllers"], 1)

    def test_early_tuning_does_not_claim_outdoor_model_is_learned(self):
        state = fixture()
        early = state["models"].pop("room")
        state["early_models"]["room"] = {k: v for k, v in early.items() if k not in ("loss_rate", "bias")}
        state["early_applied"] = ["room"]
        result = tuning.report(state)
        self.assertEqual(result["status"], "early_tuning")
        self.assertFalse(result["controllers"]["room"]["outdoor_model_validated"])
        self.assertIsNone(result["controllers"]["room"]["outdoor_coefficient"])

    def test_added_renamed_removed_and_empty_controllers(self):
        state = fixture()
        state["plants"][0]["name"] = "New room name"
        self.assertEqual(tuning.report(state)["active_controllers"], ["New room name"])
        state["plants"] = [state["plants"][1]]
        state["selected"] = []
        result = tuning.report(state)
        self.assertEqual(result["status"], "no_active_room")
        self.assertEqual(result["total_controllers"], 1)
        self.assertNotIn("room", result["controllers"])


if __name__ == "__main__":
    unittest.main()
