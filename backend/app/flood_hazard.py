"""Real georeferenced flood hazard layer backed by JRC CEMS-GloFAS RP100."""

from __future__ import annotations

import io
import json
import math
import zlib
from dataclasses import dataclass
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
DEFAULT_GLOFAS_DIR = PROJECT_ROOT / "data/historical/raw/glofas"

# Color lookup table (256 x 4 RGBA):
# 1 (<1 m), 2 (1-<3 m) -> Amber (lower modelled depth)
# 3 (3-<10 m), 4 (>10 m) -> Red (high modelled depth)
# 255 -> Subtle green (no flooding mapped in this scenario; never labeled "safe")
_LUT = np.zeros((256, 4), dtype=np.uint8)
_LUT[1] = [242, 184, 56, 150]
_LUT[2] = [234, 144, 42, 170]
_LUT[3] = [224, 62, 54, 188]
_LUT[4] = [184, 28, 32, 205]
_LUT[255] = [44, 178, 108, 40]


def _empty_png() -> bytes:
    buf = io.BytesIO()
    Image.new("RGBA", (256, 256), (0, 0, 0, 0)).save(buf, format="PNG")
    return buf.getvalue()


_EMPTY_TILE_PNG = _empty_png()


@dataclass(frozen=True)
class GeoTiffTileIndex:
    path: Path
    path_str: str
    mtime_ns: int
    width: int
    height: int
    west: float
    south: float
    east: float
    north: float
    sx: float
    sy: float
    origin_lon: float
    origin_lat: float


def _index_geotiff(tif_path: Path) -> GeoTiffTileIndex:
    Image.MAX_IMAGE_PIXELS = None
    mtime_ns = tif_path.stat().st_mtime_ns
    with Image.open(tif_path) as img:
        tags = dict(img.tag_v2)
        w, h = img.size
    sx, sy = float(tags[33550][0]), float(tags[33550][1])
    lon0, lat0 = float(tags[33922][3]), float(tags[33922][4])
    return GeoTiffTileIndex(
        path=tif_path,
        path_str=str(tif_path.resolve()),
        mtime_ns=mtime_ns,
        width=w,
        height=h,
        west=lon0,
        east=lon0 + w * sx,
        north=lat0,
        south=lat0 - h * sy,
        sx=sx,
        sy=sy,
        origin_lon=lon0,
        origin_lat=lat0,
    )


@lru_cache(maxsize=4)
def _decode_geotiff_cached(path_str: str, mtime_ns: int) -> np.ndarray:
    del mtime_ns
    tif_path = Path(path_str)
    Image.MAX_IMAGE_PIXELS = None
    with Image.open(tif_path) as img:
        tags = dict(img.tag_v2)
        w, h = img.size
        tw, th = int(tags[322]), int(tags[323])
        offsets, counts = tags[324], tags[325]
    tiles_x = math.ceil(w / tw)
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
    return arr


def extract_assam_from_geotiff(
    tif_path: Path,
    npz_path: Path,
    meta_path: Path,
    *,
    bbox: tuple[float, float, float, float] = (89.977085, 24.10, 96.10, 28.30),
) -> tuple[np.ndarray, dict[str, Any]]:
    """Decode tiled Deflate GeoTIFF and save Assam slice as compressed NPZ + metadata."""
    info = _index_geotiff(tif_path)
    arr = _decode_geotiff_cached(str(tif_path.resolve()), tif_path.stat().st_mtime_ns)
    min_lon, min_lat, max_lon, max_lat = bbox
    c0 = max(0, int(math.floor((min_lon - info.origin_lon) / info.sx)))
    c1 = min(info.width, int(math.ceil((max_lon - info.origin_lon) / info.sx)))
    r0 = max(0, int(math.floor((info.origin_lat - max_lat) / info.sy)))
    r1 = min(info.height, int(math.ceil((info.origin_lat - min_lat) / info.sy)))
    sub = arr[r0:r1, c0:c1]

    west = info.origin_lon + c0 * info.sx
    east = info.origin_lon + c1 * info.sx
    north = info.origin_lat - r0 * info.sy
    south = info.origin_lat - r1 * info.sy

    npz_path.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(npz_path, grid=sub)
    meta: dict[str, Any] = {
        "source": "JRC CEMS-GloFAS Global river flood hazard maps v2.1.2 (100-year return period)",
        "file": tif_path.name,
        "license": "Open Data Commons Open Database License v1.0 (ODbL)",
        "crs": "EPSG:4326",
        "shape": [int(sub.shape[0]), int(sub.shape[1])],
        "bounds": [west, south, east, north],
        "pixel_scale": [info.sx, info.sy],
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
        glofas_dir: Path | None = None,
    ) -> None:
        self.npz_path = Path(npz_path)
        self.meta_path = Path(meta_path)
        self.raw_tif_path = Path(raw_tif_path)
        self.glofas_dir = (
            Path(glofas_dir)
            if glofas_dir is not None
            else (
                DEFAULT_GLOFAS_DIR
                if self.npz_path == DEFAULT_NPZ_PATH and self.raw_tif_path == DEFAULT_RAW_TIF_PATH
                else self.raw_tif_path.parent
            )
        )
        self._tif_tiles: list[GeoTiffTileIndex] = []
        self._arr_cache: dict[str, np.ndarray] = {}
        self._grid: np.ndarray | None = None
        self._meta: dict[str, Any] | None = None
        self._loaded = False

    def _ensure_loaded(self) -> bool:
        if self._loaded:
            return bool(self._tif_tiles) or (self._grid is not None and self._meta is not None)
        self._loaded = True

        # Prefer multi-tile India GeoTIFF coverage when available.
        tif_files = sorted(self.glofas_dir.glob("*_RP100_depth_reclass.tif")) if self.glofas_dir.is_dir() else []
        if tif_files:
            self._tif_tiles = [_index_geotiff(p) for p in tif_files]
            west = max(68.0, min(t.west for t in self._tif_tiles))
            south = max(6.5, min(t.south for t in self._tif_tiles))
            east = min(97.5, max(t.east for t in self._tif_tiles))
            north = min(36.5, max(t.north for t in self._tif_tiles))
            self._meta = {
                "source": "JRC CEMS-GloFAS Global river flood hazard maps v2.1.2 (100-year return period · All-India coverage)",
                "files": [t.path.name for t in self._tif_tiles],
                "license": "Open Data Commons Open Database License v1.0 (ODbL)",
                "crs": "EPSG:4326",
                "bounds": [west, south, east, north],
            }
            return True

        if self.npz_path.is_file() and self.meta_path.is_file():
            with np.load(self.npz_path) as data:
                self._grid = np.array(data["grid"], dtype=np.uint8)
            self._meta = json.loads(self.meta_path.read_text(encoding="utf-8"))
            return True

        if self.raw_tif_path.is_file():
            self._grid, self._meta = extract_assam_from_geotiff(
                self.raw_tif_path, self.npz_path, self.meta_path
            )
            return True

        return False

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
            "tile_count": len(self._tif_tiles) if self._tif_tiles else 1,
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

    def _tile_array(self, tile: GeoTiffTileIndex) -> np.ndarray:
        arr = self._arr_cache.get(tile.path_str)
        if arr is None:
            arr = _decode_geotiff_cached(tile.path_str, tile.mtime_ns)
            self._arr_cache[tile.path_str] = arr
        return arr

    def raw_code_at(self, lat: float, lon: float) -> int | None:
        if not self._ensure_loaded():
            return None
        if self._tif_tiles:
            for tile in self._tif_tiles:
                if tile.west <= lon < tile.east and tile.south <= lat <= tile.north:
                    col = int((lon - tile.origin_lon) / tile.sx)
                    row = int((tile.origin_lat - lat) / tile.sy)
                    arr = self._tile_array(tile)
                    if 0 <= row < arr.shape[0] and 0 <= col < arr.shape[1]:
                        return int(arr[row, col])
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
        assert self._meta is not None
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

        if self._tif_tiles:
            rgba = np.zeros((256, 256, 4), dtype=np.uint8)
            in_lon = (lons >= west) & (lons < east)
            in_lat = (lats >= south) & (lats <= north)
            for t in self._tif_tiles:
                if tile_east < t.west or tile_west > t.east or tile_north < t.south or tile_south > t.north:
                    continue
                valid_c = in_lon & (lons >= t.west) & (lons < t.east)
                valid_r = in_lat & (lats >= t.south) & (lats <= t.north)
                if not (np.any(valid_c) and np.any(valid_r)):
                    continue
                arr = self._tile_array(t)
                cols = np.clip(np.floor((lons - t.origin_lon) / t.sx).astype(np.int64), 0, t.width - 1)
                rows = np.clip(np.floor((t.origin_lat - lats) / t.sy).astype(np.int64), 0, t.height - 1)
                sampled = arr[np.ix_(rows, cols)]
                tile_rgba = _LUT[sampled]
                mask = np.outer(valid_r, valid_c)
                rgba[mask] = tile_rgba[mask]
            buf = io.BytesIO()
            Image.fromarray(rgba, mode="RGBA").save(buf, format="PNG")
            return buf.getvalue()

        assert self._grid is not None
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
