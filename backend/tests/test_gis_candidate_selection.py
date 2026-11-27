import unittest

import numpy as np

from gis.candidates import select_candidate_outlets


class CandidateOutletSelectionTests(unittest.TestCase):
    def test_returns_distinct_nearby_dem_derived_segments_without_accepting_them(self):
        accumulation = np.zeros((9, 9), dtype=np.int32)
        streams = np.zeros((9, 9), dtype=np.int32)
        # Each center cell has a neighboring segment class, representing a
        # terrain-derived channel junction in this small raster fixture.
        for row, col, segment, cells in ((4, 4, 11, 2500), (2, 6, 22, 3000), (7, 2, 33, 4000)):
            streams[row, col] = segment
            streams[row, col,] = segment
            streams[row, col + 1] = segment + 1
            accumulation[row, col] = cells
        candidates = select_candidate_outlets(
            accumulation,
            streams,
            geotransform=(1000.0, 30.0, 0.0, 2000.0, 0.0, -30.0),
            reference_xy=(1135.0, 1865.0),
            cell_area_m2=900.0,
            minimum_area_km2=2.0,
            maximum_area_km2=5.0,
            maximum_candidates=3,
            minimum_spacing_m=0,
        )
        self.assertEqual([candidate.segment_id for candidate in candidates], [11, 22, 33])
        self.assertEqual([candidate.upstream_area_km2 for candidate in candidates], [2.25, 2.7, 3.6])
        self.assertTrue(all(candidate.status == "provisional_review_candidate" for candidate in candidates))
        self.assertTrue(all(not candidate.accepted for candidate in candidates))

    def test_excludes_cells_outside_advisory_area_range_and_nodata_streams(self):
        accumulation = np.array([[100, 2500, 4500, 3200]], dtype=np.int32)
        streams = np.array([[2, 65535, 2, 0]], dtype=np.int32)
        candidates = select_candidate_outlets(
            accumulation,
            streams,
            geotransform=(0, 30, 0, 0, 0, -30),
            reference_xy=(75, -15),
            cell_area_m2=900,
            minimum_area_km2=2,
            maximum_area_km2=5,
            maximum_candidates=3,
        )
        self.assertEqual(candidates, [])


if __name__ == "__main__":
    unittest.main()
