"""Regression coverage for supplemental heat identification and sensor failures."""
import math
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
import unittest

package = ModuleType("comfort_sense_sources_test")
package.__path__ = [str(Path(__file__).resolve().parents[1] / "custom_components" / "comfort_sense")]
sys.modules[package.__name__] = package
from comfort_sense_sources_test.heat_sources import HeatGain, HeatInputs, learn_heat_gain
from comfort_sense_sources_test.learning import Sample
from comfort_sense_sources_test.settings import validate


def observations(*, constant=False):
    temperature = 19.0
    samples = []
    for i in range(24 * 120 * 4):
        now = i * 30
        outdoor = 6 + math.sin(now / 4500) * 5
        source = 1.0 if constant else float(now // 5400 % 2)
        samples.append(Sample(now, temperature, outdoor, 0.0, source_levels=(source,)))
        temperature += (.03 * (outdoor - temperature) + .01 + .9 * source) / 120
    return samples


class HeatSourceTests(unittest.TestCase):
    def test_learns_incidental_gains_without_any_zone_calls(self):
        model = learn_heat_gain(observations(), 1)
        self.assertIsNotNone(model)
        self.assertAlmostEqual(model.rates[0], .9, delta=.04)
        self.assertGreater(model.improvement, .95)
        self.assertEqual(model.predict((0.0,)), 0)
        self.assertEqual(model.predict((-1.0,)), 0)
        self.assertIsNone(model.predict((-1.0,), require_reports=True))
        self.assertEqual(model.predict((2.0,)), model.predict((1.0,)))

    def test_unchanging_heat_has_no_independent_evidence(self):
        self.assertIsNone(learn_heat_gain(observations(constant=True), 1))

    def test_room_scope_lingering_heat_and_offline_reports(self):
        entities = {
            "binary_sensor.furnace": SimpleNamespace(state="on", attributes={}),
            "sensor.fireplace": SimpleNamespace(state="900", attributes={"unit_of_measurement": "W"},
                                                last_updated=SimpleNamespace(timestamp=lambda: 0)),
        }
        runtime = SimpleNamespace(config={"sensor_timeout_minutes": 30, "heat_sources": [
            {"entity_id": "binary_sensor.furnace", "rooms": []},
            {"entity_id": "sensor.fireplace", "rooms": ["living"]},
        ]}, hass=SimpleNamespace(states=entities))
        sources = HeatInputs(runtime)
        sources.update(0)
        sources.update(600)
        self.assertGreater(sources.features("living")[1], .3)
        self.assertEqual(sources.features("bedroom")[1], 0)
        entities["binary_sensor.furnace"].state = "off"
        sources.update(601)
        previous = sources.features("living")[0]
        sources.update(1200)
        self.assertLess(sources.features("living")[0], previous)
        self.assertGreater(sources.features("living")[0], 0)
        entities["binary_sensor.furnace"].state = "unavailable"
        sources.update(1860)
        self.assertEqual(sources.features("living"), (-1.0, -1.0))

    def test_feedforward_requires_matching_fit_and_preserves_offline_demand(self):
        config = {"heat_sources": [{"entity_id": "binary_sensor.furnace", "rooms": []}]}
        sources = HeatInputs(SimpleNamespace(config=config))
        gain = HeatGain((.8,), (1.0,), 1000, 50, .4)
        sources.applied["living"] = (1200, gain)
        sources.updated = 1300
        sources.readings["binary_sensor.furnace"] = 1.0
        sources.levels["binary_sensor.furnace"] = .5
        model = SimpleNamespace(heat_rate=2.0, fitted_at=1200)
        self.assertAlmostEqual(sources.feedforward("living", model, .6), .4)
        model.fitted_at = 1100
        self.assertAlmostEqual(sources.feedforward("living", model, .6), .6)
        model.fitted_at = 1200
        sources.readings["binary_sensor.furnace"] = None
        self.assertAlmostEqual(sources.feedforward("living", model, .6), .6)

    def test_learned_gain_survives_reload_but_does_not_follow_a_different_source(self):
        runtime = SimpleNamespace(config={"heat_sources": [{"entity_id": "binary_sensor.furnace", "rooms": []}]})
        original = HeatInputs(runtime)
        gain = HeatGain((.8,), (1.0,), 1000, 50, .4)
        original.learned["living"] = gain
        original.applied["living"] = (1200, gain)
        saved = original.saved()["living"]
        restored = HeatInputs(runtime)
        restored.restore("living", saved, 1300)
        self.assertEqual(restored.learned["living"], gain)
        self.assertEqual(restored.applied["living"], (1200, gain))
        runtime.config["heat_sources"] = [{"entity_id": "switch.fireplace", "rooms": []}]
        replaced = HeatInputs(runtime)
        replaced.restore("living", saved, 1300)
        self.assertFalse(replaced.learned)
        self.assertFalse(replaced.applied)

    def test_heater_relay_cannot_also_be_an_observed_source(self):
        with self.assertRaisesRegex(ValueError, "separate from the heater relay"):
            validate({"heater": "switch.heat", "heat_sources": [{"entity_id": "switch.heat"}],
                      "rooms": [{"id": "office", "name": "Office", "temperature_sensors": ["sensor.office"]}]})
