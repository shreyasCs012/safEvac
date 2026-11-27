import unittest

import numpy as np

from floodsim.solver import simulate


class LocalInertialSolverTests(unittest.TestCase):
    def test_flat_closed_domain_conserves_rainfall_volume(self):
        dem = np.zeros((12, 12), dtype=np.float64)
        result = simulate(dem, cell_size=10.0, rainfall_mm_hr=30.0,
                          rain_duration_s=60.0, end_time_s=120.0,
                          roughness=0.04, output_interval_s=30.0)

        expected = 0.03 * 60.0 / 3600.0 * dem.size * 100.0
        self.assertAlmostEqual(result.final_volume_m3, expected, places=7)
        self.assertAlmostEqual(result.mass_balance_error_m3, 0.0, places=7)
        self.assertTrue(np.all(result.final_depth_m >= 0.0))

    def test_water_moves_down_slope_without_losing_closed_domain_volume(self):
        dem = np.tile(np.linspace(0.1, 0.0, 20), (12, 1))
        result = simulate(dem, cell_size=10.0, rainfall_mm_hr=0.0,
                          initial_depth_m=np.pad(np.full((4, 4), 0.1), ((4, 4), (2, 14))),
                          rain_duration_s=0.0, end_time_s=60.0,
                          roughness=0.04, output_interval_s=60.0)

        x = np.arange(dem.shape[1], dtype=np.float64)[None, :]
        initial_center = float((np.pad(np.full((4, 4), 0.1), ((4, 4), (2, 14))) * x).sum() / 1.6)
        final_center = float((result.final_depth_m * x).sum() / result.final_depth_m.sum())
        self.assertGreater(final_center, initial_center)
        self.assertAlmostEqual(result.final_volume_m3, 1.6 * 100.0, places=5)

    def test_output_snapshots_include_requested_times_and_max_depth(self):
        dem = np.zeros((8, 8), dtype=np.float64)
        result = simulate(dem, cell_size=10.0, rainfall_mm_hr=20.0,
                          rain_duration_s=60.0, end_time_s=90.0,
                          roughness=0.05, output_interval_s=30.0)

        self.assertEqual([snap.time_s for snap in result.snapshots], [0, 30, 60, 90])
        self.assertTrue(np.all(result.max_depth_m >= result.final_depth_m))
        self.assertGreater(float(result.max_depth_m.max()), 0.0)

    def test_invalid_inputs_are_rejected(self):
        with self.assertRaises(ValueError):
            simulate(np.zeros((3, 3)), cell_size=0, rainfall_mm_hr=10,
                     rain_duration_s=10, end_time_s=10, roughness=0.04)


if __name__ == "__main__":
    unittest.main()
