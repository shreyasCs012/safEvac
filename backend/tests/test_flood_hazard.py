import json
import numpy as np

from app.flood_hazard import FloodHazardRepository


def test_flood_hazard_unavailable_when_files_missing(tmp_path):
    repo = FloodHazardRepository(
        npz_path=tmp_path / "missing.npz",
        meta_path=tmp_path / "missing.json",
        raw_tif_path=tmp_path / "missing.tif",
    )
    meta = repo.metadata()
    assert meta["available"] is False
    assert meta["reason"] == "flood_hazard_layer_unavailable"
    assert repo.hazard_level_at(26.19, 91.74) is None


def test_flood_hazard_lookup_and_tile_rendering(tmp_path):
    npz_path = tmp_path / "grid.npz"
    meta_path = tmp_path / "meta.json"
    grid = np.array(
        [
            [4, 2, 255],
            [3, 1, 255],
        ],
        dtype=np.uint8,
    )
    np.savez_compressed(npz_path, grid=grid)
    meta_path.write_text(
        json.dumps(
            {
                "source": "JRC CEMS-GloFAS test",
                "license": "ODbL",
                "crs": "EPSG:4326",
                "shape": [2, 3],
                "bounds": [91.0, 26.0, 91.3, 26.2],
                "pixel_scale": [0.1, 0.1],
                "origin": [91.0, 26.2],
            }
        ),
        encoding="utf-8",
    )
    repo = FloodHazardRepository(
        npz_path=npz_path,
        meta_path=meta_path,
        raw_tif_path=tmp_path / "missing.tif",
    )
    meta = repo.metadata()
    assert meta["available"] is True
    assert "safe" not in json.dumps(meta).lower()
    assert repo.hazard_level_at(26.15, 91.05) == 2
    assert repo.hazard_level_at(26.15, 91.15) == 1
    assert repo.hazard_level_at(26.15, 91.25) == 0

    png = repo.render_tile(6, 48, 27)
    assert png.startswith(b"\x89PNG\r\n\x1a\n")
