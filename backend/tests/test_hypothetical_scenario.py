import json
import math
import tempfile
import unittest
from importlib import import_module, util
from pathlib import Path

from weather.dummy_provider import DummyWeatherProvider
from weather.models import WeatherInputError


def scenario_runner():
    spec = util.find_spec("run_hypothetical_scenario")
    if spec is None:
        raise AssertionError("the hypothetical scenario runner has not been implemented")
    return import_module("run_hypothetical_scenario").run_hypothetical_scenario


class DummyScenarioValidationTests(unittest.TestCase):
    def test_custom_scenarios_reject_non_finite_values(self):
        provider = DummyWeatherProvider()
        values = {
            "rainfall_rate_mm_hr": 10.0,
            "duration_hours": 1.0,
            "temperature_c": 20.0,
            "relative_humidity_pct": 50.0,
        }

        for field in values:
            with self.subTest(field=field):
                invalid = values | {field: math.nan}
                with self.assertRaises(WeatherInputError):
                    provider.get_scenario("custom", **invalid)


class HypotheticalScenarioRunnerTests(unittest.TestCase):
    def test_custom_scenario_runs_and_exports_synthetic_provenance(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            run_dir = scenario_runner()(
                "custom",
                output_root=Path(temp_dir),
                rainfall_rate_mm_hr=30.0,
                duration_hours=0.02,
                temperature_c=25.0,
                relative_humidity_pct=60.0,
                post_rainfall_minutes=0.0,
                fixture_size=8,
                cell_size_m=10.0,
                output_interval_minutes=5.0,
            )

            manifest = json.loads((run_dir / "scenario.json").read_text(encoding="utf-8"))
            run_metadata = json.loads((run_dir / "run_metadata.json").read_text(encoding="utf-8"))

            self.assertEqual(manifest["run_mode"], "hypothetical_simulation")
            self.assertEqual(manifest["data_kind"], "synthetic_scenario")
            self.assertEqual(manifest["provider"], "DummyWeatherProvider")
            self.assertEqual(manifest["scenario_name"], "custom")
            self.assertIsNone(manifest["location"])
            self.assertEqual(manifest["forcing"]["rainfall_rate_mm_hr"], 30.0)
            self.assertEqual(manifest["forcing"]["rain_duration_minutes"], 1.2)
            self.assertFalse(manifest["weather_context"]["used_as_solver_forcing"])
            self.assertEqual(run_metadata["rainfall_mm_hr"], 30.0)
            self.assertAlmostEqual(run_metadata["rainfall_input_m3"], 3.84, places=7)
            self.assertAlmostEqual(run_metadata["mass_balance_error_m3"], 0.0, places=7)
            self.assertEqual(
                manifest["output_files"],
                [
                    "terrain.tif",
                    "depth_t0min.tif",
                    "depth_t1p2min.tif",
                    "maximum_depth.tif",
                    "flood_extent.tif",
                    "preliminary_relative_risk.tif",
                    "flood_progression.gif",
                    "run_metadata.json",
                ],
            )

            for filename in (
                "terrain.tif",
                "depth_t0min.tif",
                "maximum_depth.tif",
                "flood_extent.tif",
                "preliminary_relative_risk.tif",
                "flood_progression.gif",
            ):
                self.assertTrue((run_dir / filename).is_file(), filename)

    def test_separate_scenario_runs_use_distinct_output_directories(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            args = {
                "output_root": Path(temp_dir),
                "rainfall_rate_mm_hr": 10.0,
                "duration_hours": 0.01,
                "temperature_c": 25.0,
                "relative_humidity_pct": 60.0,
                "post_rainfall_minutes": 0.0,
                "fixture_size": 8,
                "output_interval_minutes": 5.0,
            }
            run = scenario_runner()
            first = run("custom", **args)
            second = run("custom", **args)

            self.assertNotEqual(first, second)
            self.assertTrue((first / "scenario.json").is_file())
            self.assertTrue((second / "scenario.json").is_file())

    def test_negative_post_rainfall_time_is_rejected_before_execution(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            run = scenario_runner()
            with self.assertRaises(ValueError):
                run(
                    "moderate",
                    output_root=Path(temp_dir),
                    post_rainfall_minutes=-1.0,
                )


if __name__ == "__main__":
    unittest.main()
