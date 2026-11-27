import json
import unittest

from run_hydraulic_benchmarks import run_benchmark_suite


class HydraulicBenchmarkHarnessTests(unittest.TestCase):
    def test_flat_rain_case_matches_analytical_depth_and_volume(self):
        report = run_benchmark_suite(grid_sizes=(8, 12))

        cases = report["supported_cases"]["flat_uniform_rain"]
        self.assertEqual([case["grid_size_cells"] for case in cases], [8, 12])
        for case in cases:
            self.assertLess(case["max_abs_depth_error_m"], 1e-10)
            self.assertLess(abs(case["mass_balance_error_m3"]), 1e-9)
            self.assertGreater(case["solver_steps"], 0)

    def test_still_water_plane_remains_at_its_initial_depth(self):
        report = run_benchmark_suite(grid_sizes=(8,))

        case = report["supported_cases"]["still_water_plane"]
        self.assertLess(case["max_abs_depth_change_m"], 1e-9)
        self.assertLess(abs(case["mass_balance_error_m3"]), 1e-9)

    def test_downhill_case_is_labeled_as_a_diagnostic(self):
        report = run_benchmark_suite(grid_sizes=(8,))

        case = report["supported_cases"]["downhill_routing_diagnostic"]
        self.assertEqual(case["evidence_level"], "qualitative_diagnostic_not_reference_benchmark")
        self.assertGreater(case["centroid_shift_cells"], 0.0)
        self.assertLess(abs(case["mass_balance_error_m3"]), 1e-8)

    def test_unrepresentable_cases_are_reported_as_unsupported(self):
        report = run_benchmark_suite(grid_sizes=(8,))

        unsupported = {case["case_id"]: case for case in report["unsupported_cases"]}
        self.assertEqual(unsupported["open_outlet_drainage"]["status"], "unsupported")
        self.assertEqual(unsupported["published_flood_wave"]["status"], "unsupported")
        self.assertTrue(unsupported["open_outlet_drainage"]["reason"])

    def test_grid_sizes_must_be_unique_and_at_least_four_cells(self):
        for sizes in ((3,), (8, 8), (), (True,)):
            with self.subTest(sizes=sizes), self.assertRaises(ValueError):
                run_benchmark_suite(grid_sizes=sizes)

    def test_report_is_json_serializable_and_identifies_its_configuration(self):
        report = run_benchmark_suite(grid_sizes=(8,))

        encoded = json.dumps(report, sort_keys=True)
        self.assertIn("configuration_sha256", report)
        self.assertEqual(report["engine"]["selection_status"], "candidate_not_selected")
        self.assertIn("unsupported_cases", json.loads(encoded))


if __name__ == "__main__":
    unittest.main()
