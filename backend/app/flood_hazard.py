"""Real georeferenced flood hazard layer backed by JRC CEMS-GloFAS RP100."""

from __future__ import annotations

import io
import json
import math
import zlib
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_NPZ_PATH = PROJECT_ROOT / "data/processed/assam_glofas_rp100.npz"
DEFAULT_META_PATH = PROJECT_ROOT / "data/processed/assam_glofas_rp100_meta.json"
DEFAULT_RAW_TIF_PATH = (
    PROJECT_ROOT / "data/historical/raw/glofas/ID200_N30_E90_RP100_depth_reclass.tif"
)

# Color lookup table (256 x 4 RGBA):
# 1 (<1 m), 2 (1-<3 m) -> Amber (lower modelled depth)
# 3 (3-<10 m), 4 (>10 m) -> Red (high modelled depth)
# 255 -> Subtle green (no flooding mapped in this scenario; never labeled "safe")
_LUT = np.zeros((256, 4), dtype=np.uint8)
_LUT[1] = [242, 184, 56, 145]
_LUT[2] = [234, 144, 42, 165]
_LUT[3] = [224, 62, 54, 182]
_LUT[4] = [184, 28, 32, 198]
_LUT[255] = [44, 178, 108, 46]


def _empty_png() -> bytes:
    buf = io.BytesIO()
    Image.new("RGBA", (256, 256), (0, 0, 0, 0)).save(buf, format="PNG")
    return buf.getvalue()


_EMPTY_TILE_PNG = _empty_png()


def extract_assam_from_geotiff(
    tif_path: Path,
    npz_path: Path,
    meta_path: Path,
    *,
    bbox: tuple[float, float, float, float] = (89.977085, 24.10, 96.10, 28.30),
) -> tuple[np.ndarray, dict[str, Any]]:
    """Decode tiled Deflate GeoTIFF and save Assam slice as compressed NPZ + metadata."""
    Image.MAX_IMAGE_PIXELS = None
    img = Image.open(tif_path)
    tags = dict(img.tag_v2)
    w, h = img.size
    tw, th = int(tags[322]), int(tags[323])
    offsets, counts = tags[324], tags[325]
    tiles_x = math.ceil(w / tw)
    sx, sy = float(tags[33550][0]), float(tags[33550][1])
    lon0, lat0 = float(tags[33922][3]), float(tags[33922][4])

    arr = np.full((h, w), 255, dtype=np.uint8)
    with tif_path.open("rb") as stream:
        for idx, (off, cnt) in enumerate(zip(offsets, counts)):
            if off == 0 or cnt == 0:
                continue
            stream.seek(int(off))
            tile = np.frombuffer(zlib.decompress(stream.read(int(cnt))), dtype=np.uint8).reshape((th, tw))
            tx, ty = idx % tiles_x, idx // tiles_x
            y0, x0 = ty * th, tx * tw
            y1, x1 = min(y0 + th, h), min(x0 + tw, w)
            arr[y0:y1, x0:x1] = tile[: y1 - y0, : x1 - x0]

    min_lon, min_lat, max_lon, max_lat = bbox
    c0 = max(0, int(math.floor((min_lon - lon0) / sx)))
    c1 = min(w, int(math.ceil((max_lon - lon0) / sx)))
    r0 = max(0, int(math.floor((lat0 - max_lat) / sy)))
    r1 = min(h, int(math.ceil((lat0 - min_lat) / sy)))
    sub = arr[r0:r1, c0:c1]

    west = lon0 + c0 * sx
    east = lon0 + c1 * sx
    north = lat0 - r0 * sy
    south = lat0 - r1 * sy

    npz_path.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(npz_path, grid=sub)
    meta: dict[str, Any] = {
        "source": "JRC CEMS-GloFAS Global river flood hazard maps v2.1.2 (100-year return period)",
        "file": tif_path.name,
        "license": "Open Data Commons Open Database License v1.0 (ODbL)",
        "crs": "EPSG:4326",
        "shape": [int(sub.shape[0]), int(sub.shape[1])],
        "bounds": [west, south, east, north],
        "pixel_scale": [sx, sy],
        "origin": [west, north],
    }
    meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return sub, meta


class FloodHazardRepository:
    """Serves JRC CEMS-GloFAS RP100 metadata, raster tiles, and point hazard lookups."""

    def __init__(
        self,
        *,
        npz_path: Path = DEFAULT_NPZ_PATH,
        meta_path: Path = DEFAULT_META_PATH,
        raw_tif_path: Path = DEFAULT_RAW_TIF_PATH,
    ) -> None:
        self.npz_path = Path(npz_path)
        self.meta_path = Path(meta_path)
        self.raw_tif_path = Path(raw_tif_path)
        self._grid: np.ndarray | None = None
        self._meta: dict[str, Any] | None = None
        self._loaded = False

    def _ensure_loaded(self) -> bool:
        if self._loaded:
            return self._grid is not None and self._meta is not None
        self._loaded = True
        if not (self.npz_path.is_file() and self.meta_path.is_file()):
            if self.raw_tif_path.is_file():
                self._grid, self._meta = extract_assam_from_geotiff(
                    self.raw_tif_path, self.npz_path, self.meta_path
                )
                return True
            return False
        with np.load(self.npz_path) as data:
            self._grid = np.array(data["grid"], dtype=np.uint8)
        self._meta = json.loads(self.meta_path.read_text(encoding="utf-8"))
        return True

    def metadata(self) -> dict[str, Any]:
        if not self._ensure_loaded():
            return {
                "available": False,
                "reason": "flood_hazard_layer_unavailable",
                "message": "JRC CEMS-GloFAS RP100 flood hazard layer could not be loaded locally.",
            }
        assert self._meta is not None
        return {
            "available": True,
            "source": self._meta.get("source"),
            "license": self._meta.get("license"),
            "citation": "Baugh et al. (2024), European Commission Joint Research Centre (JRC) CEMS-GloFAS",
            "crs": self._meta.get("crs", "EPSG:4326"),
            "bounds": self._meta["bounds"],
            "tile_url": "/api/assam/flood-hazard/tiles/{z}/{x}/{y}.png",
            "classes": [
                {
                    "color": "red",
                    "codes": [3, 4],
                    "label": "High modelled depth (>= 3 m)",
                },
                {
                    "color": "amber",
                    "codes": [1, 2],
                    "label": "Lower modelled depth (< 3 m)",
                },
                {
                    "color": "green",
                    "codes": [255],
                    "label": "No flooding mapped in this scenario",
                },
            ],
        }

    def raw_code_at(self, lat: float, lon: float) -> int | None:
        if not self._ensure_loaded():
            return None
        assert self._grid is not None and self._meta is not None
        west, south, east, north = self._meta["bounds"]
        if not (west <= lon < east and south <= lat <= north):
            return None
        sx, sy = self._meta["pixel_scale"]
        origin_lon, origin_lat = self._meta["origin"]
        col = int((lon - origin_lon) / sx)
        row = int((origin_lat - lat) / sy)
        if 0 <= row < self._grid.shape[0] and 0 <= col < self._grid.shape[1]:
            return int(self._grid[row, col])
        return None

    def hazard_level_at(self, lat: float, lon: float) -> int | None:
        """Return 0 (no flooding mapped), 1 (amber <3m), 2 (red >=3m), or None if unavailable."""
        code = self.raw_code_at(lat, lon)
        if code is None:
            return None
        if code in (3, 4):
            return 2
        if code in (1, 2):
            return 1
        return 0

    @lru_cache(maxsize=512)
    def render_tile(self, z: int, x: int, y: int) -> bytes:
        if not self._ensure_loaded() or z < 0 or z > 20:
            return _EMPTY_TILE_PNG
        assert self._grid is not None and self._meta is not None
        n = float(1 << z)
        if x < 0 or y < 0 or x >= n or y >= n:
            return _EMPTY_TILE_PNG

        west, south, east, north = self._meta["bounds"]
        tile_west = x / n * 360.0 - 180.0
        tile_east = (x + 1) / n * 360.0 - 180.0
        tile_north = math.degrees(math.atan(math.sinh(math.pi * (1.0 - 2.0 * y / n))))
        tile_south = math.degrees(math.atan(math.sinh(math.pi * (1.0 - 2.0 * (y + 1) / n))))

        if tile_east < west or tile_west > east or tile_north < south or tile_south > north:
            return _EMPTY_TILE_PNG

        px = np.arange(256, dtype=np.float64) + 0.5
        lons = (x + px / 256.0) / n * 360.0 - 180.0
        merc_y = math.pi * (1.0 - 2.0 * (y + px / 256.0) / n)
        lats = np.degrees(np.arctan(np.sinh(merc_y)))

        sx, sy = self._meta["pixel_scale"]
        origin_lon, origin_lat = self._meta["origin"]
        cols = np.floor((lons - origin_lon) / sx).astype(np.int64)
        rows = np.floor((origin_lat - lats) / sy).astype(np.int64)

        h, w = self._grid.shape
        valid_c = (cols >= 0) & (cols < w)
        valid_r = (rows >= 0) & (rows < h)
        if not (np.any(valid_c) and np.any(valid_r)):
            return _EMPTY_TILE_PNG

        safe_c = np.clip(cols, 0, w - 1)
        safe_r = np.clip(rows, 0, h - 1)
        sampled = self._grid[np.ix_(safe_r, safe_c)]
        rgba = _LUT[sampled]

        mask = np.outer(valid_r, valid_c)
        rgba[~mask] = 0

        buf = io.BytesIO()
        Image.fromarray(rgba, mode="RGBA").save(buf, format="PNG")
        return buf.getvalue()
