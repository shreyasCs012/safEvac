"""Minimal single-band GeoTIFF IO for float32/uint8 simulation rasters.

This uses Pillow and GeoTIFF georeferencing tags; it does not import QGIS/GDAL.
For DEM input, uncompressed or Pillow-readable single-band TIFFs are supported.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image, TiffImagePlugin


@dataclass(frozen=True)
class RasterGeo:
    x_min: float
    y_max: float
    pixel_width: float
    pixel_height: float
    epsg: int | None = None


def read_geotiff(path: str | Path) -> tuple[np.ndarray, RasterGeo]:
    """Read a single-band raster and its GeoTIFF scale/tiepoint/EPSG tags."""
    with Image.open(path) as image:
        if getattr(image, "n_frames", 1) != 1:
            raise ValueError("multi-frame TIFFs are not supported as DEM inputs")
        values = np.asarray(image)
        if values.ndim != 2:
            raise ValueError("expected a single-band elevation GeoTIFF")
        tags = image.tag_v2
        if 42113 in tags:
            try:
                nodata = float(tags[42113])
            except (TypeError, ValueError):
                nodata = None
            if nodata is not None and (np.any(np.isnan(values)) if np.isnan(nodata) else np.any(values == nodata)):
                raise ValueError("DEM contains NoData cells; crop to a complete valid domain before simulation")
        if 33550 not in tags or 33922 not in tags:
            raise ValueError("input GeoTIFF is missing pixel scale or tiepoint georeferencing")
        scale = tuple(float(v) for v in tags[33550])
        tie = tuple(float(v) for v in tags[33922])
        if len(scale) < 2 or len(tie) < 6 or scale[0] <= 0 or scale[1] <= 0:
            raise ValueError("unsupported GeoTIFF scale/tiepoint values")
        x_min = tie[3] - tie[0] * scale[0]
        y_max = tie[4] + tie[1] * scale[1]
        epsg = None
        if 34735 in tags:
            keys = tuple(int(v) for v in tags[34735])
            if len(keys) >= 4:
                count = keys[3]
                for idx in range(count):
                    offset = 4 + idx * 4
                    key_id, location, value_count, value_offset = keys[offset:offset + 4]
                    if location == 0 and value_count == 1 and key_id in (2048, 3072) and value_offset not in (0, 32767):
                        epsg = value_offset
                        break
        geo = RasterGeo(x_min, y_max, scale[0], scale[1], epsg)
    return values.astype(np.float32, copy=False), geo


def write_geotiff(
    path: str | Path,
    values: np.ndarray,
    geo: RasterGeo,
    *,
    description: str,
) -> None:
    """Write one float32 or uint8 band with scale, tiepoint and optional EPSG."""
    arr = np.asarray(values)
    if arr.ndim != 2 or arr.size == 0:
        raise ValueError("GeoTIFF output must be a nonempty 2D array")
    if geo.pixel_width <= 0 or geo.pixel_height <= 0:
        raise ValueError("pixel sizes must be positive")
    if arr.dtype == np.uint8:
        arr = arr.astype(np.uint8, copy=False)
    else:
        arr = arr.astype(np.float32, copy=False)

    ifd = TiffImagePlugin.ImageFileDirectory_v2()
    ifd[33550] = (float(geo.pixel_width), float(geo.pixel_height), 0.0)
    ifd.tagtype[33550] = 12  # TIFF DOUBLE
    ifd[33922] = (0.0, 0.0, 0.0, float(geo.x_min), float(geo.y_max), 0.0)
    ifd.tagtype[33922] = 12
    if geo.epsg is not None:
        is_geographic = geo.epsg in (4326, 4269, 4258, 4230)
        crs_key = 2048 if is_geographic else 3072
        ifd[34735] = (1, 1, 0, 3, 1024, 0, 1, 2 if is_geographic else 1,
                      1025, 0, 1, 1, crs_key, 0, 1, int(geo.epsg))
        ifd.tagtype[34735] = 3  # TIFF SHORT
    ifd[270] = description
    ifd.tagtype[270] = 2
    Image.fromarray(arr).save(Path(path), format="TIFF", tiffinfo=ifd, compression="raw")
