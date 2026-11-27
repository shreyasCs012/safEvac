import unittest

from study_area import load_study_area
from weather.dummy_provider import DummyWeatherProvider
from weather.models import ScenarioName, WeatherInputError


class ChalakudyStudyAreaTests(unittest.TestCase):
    def test_fixed_location_and_projected_crs_are_explicit(self):
        area = load_study_area()
        self.assertEqual(area.name, "Chalakudy")
        self.assertAlmostEqual(area.latitude, 10.3070)
        self.assertAlmostEqual(area.longitude, 76.3370)
        self.assertEqual(area.projected_crs, "EPSG:32643")
        self.assertEqual(area.candidate_area_range_km2, (2.0, 5.0))
        self.assertFalse(area.candidate_area_range_is_acceptance_rule)


class DummyWeatherProviderTests(unittest.TestCase):
    def setUp(self):
        self.provider = DummyWeatherProvider()

    def test_preset_scenarios_are_labeled_synthetic(self):
        expected = {
            ScenarioName.MODERATE: (10.0, 2.0),
            ScenarioName.HEAVY: (50.0, 3.0),
            ScenarioName.EXTREME: (100.0, 3.0),
        }
        for name, (rate, duration) in expected.items():
            with self.subTest(name=name):
                scenario = self.provider.get_scenario(name)
                self.assertEqual(scenario.rainfall_rate_mm_hr, rate)
                self.assertEqual(scenario.duration_hours, duration)
                self.assertEqual(scenario.data_kind, "synthetic_scenario")
                self.assertIsNone(scenario.observation_time)

    def test_custom_requires_valid_rainfall_and_duration(self):
        scenario = self.provider.get_scenario(
            ScenarioName.CUSTOM,
            rainfall_rate_mm_hr=18,
            duration_hours=1.5,
            temperature_c=26,
            relative_humidity_pct=80,
        )
        self.assertEqual(scenario.rainfall_rate_mm_hr, 18)
        self.assertEqual(scenario.duration_hours, 1.5)
        self.assertEqual(scenario.data_kind, "synthetic_scenario")
        with self.assertRaises(WeatherInputError):
            self.provider.get_scenario(ScenarioName.CUSTOM, rainfall_rate_mm_hr=0, duration_hours=1)


if __name__ == "__main__":
    unittest.main()
