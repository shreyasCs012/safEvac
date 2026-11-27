import tempfile
import unittest
from pathlib import Path

import numpy as np

from floodsim.raster import RasterGeo, read_geotiff, write_geotiff


class GeoTiffRoundTripTests(unittest.TestCase):
    def test_float_raster_preserves_values_affine_and_epsg(self):
        values = np.arange(30, dtype=np.float32).reshape(5, 6) / 10
        geo = RasterGeo(x_min=1234.0, y_max=9876.0, pixel_width=10.0, pixel_height=10.0, epsg=32643)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "depth.tif"
            write_geotiff(path, values, geo, description="test depth in meters")
            actual, actual_geo = read_geotiff(path)

        np.testing.assert_allclose(actual, values)
        self.assertEqual(actual_geo, geo)


if __name__ == "__main__":
    unittest.main()
