"""Standalone demo runner: ``python backend/run_flood_demo.py`` from repo root."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))

from floodsim.raster import RasterGeo, read_geotiff, write_geotiff
from floodsim.solver import simulate


def synthetic_bowl(size: int, cell: float) -> np.ndarray:
    """Create a locationally agnostic, clearly synthetic bowl test fixture."""
    yy, xx = np.mgrid[:size, :size]
    radius2 = ((xx - (size - 1) / 2) ** 2 + (yy - (size - 1) / 2) ** 2)
    # Bowl floor, with a low central drainage depression and gently rising rim.
    z = 0.00065 * radius2
    z -= 0.08 * np.exp(-radius2 / (2 * (size * 0.08) ** 2))
    z -= z.min()
    return z.astype(np.float32)


def snapshot_filename(time_s: float) -> str:
    label = f"{time_s / 60:g}".replace(".", "p")
    return f"depth_t{label}min.tif"


def rgba_depth(depth: np.ndarray, max_depth: float) -> Image.Image:
    norm = np.clip(depth / max(max_depth, 1e-6), 0, 1)
    rgba = np.zeros((*depth.shape, 4), dtype=np.uint8)
    wet = depth > 0.005
    rgba[..., 0] = 20
    rgba[..., 1] = 105 + (1 - norm) * 80
    rgba[..., 2] = 255
    rgba[..., 3] = (wet * (100 + norm * 155)).astype(np.uint8)
    return Image.fromarray(rgba, "RGBA")


def build_preview(terrain: np.ndarray, snapshots, max_depth: np.ndarray, output: Path) -> None:
    frame_w, frame_h = 512, 560
    terrain_norm = (terrain - terrain.min()) / max(float(terrain.max() - terrain.min()), 1e-6)
    terrain_rgb = np.stack((45 + 145 * terrain_norm, 105 + 115 * (1 - terrain_norm), 65 + 55 * (1 - terrain_norm)), axis=-1)
    base = Image.fromarray(terrain_rgb.astype(np.uint8), "RGB").resize((frame_w, frame_h - 48), Image.Resampling.NEAREST)
    maximum = max(float(max_depth.max()), 0.01)
    frames = []
    for snap in snapshots:
        scene = base.convert("RGBA")
        scene.alpha_composite(rgba_depth(snap.depth_m, maximum).resize(base.size, Image.Resampling.NEAREST))
        canvas = Image.new("RGB", (frame_w, frame_h), "#f7f8fa")
        canvas.paste(scene.convert("RGB"), (0, 48))
        draw = ImageDraw.Draw(canvas)
        minutes = snap.time_s / 60
        draw.text((14, 14), f"SYNTHETIC FLOOD FIXTURE   |   t = {minutes:g} min", fill="#172b4d")
        draw.text((14, frame_h - 24), f"Peak depth: {snap.depth_m.max():.3f} m   •   blue = modeled water", fill="#172b4d")
        frames.append(canvas)
    if frames:
        frames[0].save(output / "flood_progression.gif", save_all=True, append_images=frames[1:], duration=700, loop=0)


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the local-inertial rain-on-grid flood demo")
    parser.add_argument("--dem", type=Path, help="single-band, georeferenced elevation GeoTIFF in projected metres")
    parser.add_argument("--output-dir", type=Path, default=Path("outputs/flood_demo"))
    parser.add_argument("--rain-mm-hr", type=float, default=60.0)
    parser.add_argument("--rain-minutes", type=float, default=45.0)
    parser.add_argument("--duration-minutes", type=float, default=60.0)
    parser.add_argument("--cell-size-m", type=float, default=10.0)
    parser.add_argument("--output-interval-minutes", type=float, default=15.0)
    parser.add_argument("--wet-threshold-m", type=float, default=0.03)
    parser.add_argument("--fixture-size", type=int, default=64)
    args = parser.parse_args()
    out = args.output_dir.resolve()
    out.mkdir(parents=True, exist_ok=True)

    if args.dem:
        dem, geo = read_geotiff(args.dem)
        if geo.epsg is not None and (4000 <= geo.epsg < 5000 or geo.epsg == 4326):
            parser.error("DEM CRS is geographic; reproject to a metre-based projected CRS before simulation")
        if abs(geo.pixel_width - geo.pixel_height) > max(1e-6, geo.pixel_width * 1e-6):
            parser.error("only square DEM cells are supported in this milestone")
        cell_size = geo.pixel_width
        terrain_path = args.dem.resolve()
        synthetic = False
        if not np.all(np.isfinite(dem)):
            parser.error("DEM contains nodata/non-finite cells; crop/fill a valid square domain first")
    else:
        if args.fixture_size < 8:
            parser.error("fixture size must be at least 8 cells")
        cell_size = args.cell_size_m
        dem = synthetic_bowl(args.fixture_size, cell_size)
        # Affine local metre coordinates only, intentionally without a geographic CRS.
        geo = RasterGeo(0.0, args.fixture_size * cell_size, cell_size, cell_size, None)
        terrain_path = out / "terrain.tif"
        synthetic = True

    result = simulate(
        dem, cell_size=cell_size, rainfall_mm_hr=args.rain_mm_hr,
        rain_duration_s=args.rain_minutes * 60, end_time_s=args.duration_minutes * 60,
        roughness=0.05, output_interval_s=args.output_interval_minutes * 60,
        max_timestep_s=2.0, cfl=0.35,
    )
    write_geotiff(out / "terrain.tif", dem, geo, description="Elevation; metres; source metadata in run_metadata.json")

    for index, snap in enumerate(result.snapshots):
        minute = snap.time_s / 60
        write_geotiff(out / snapshot_filename(snap.time_s), snap.depth_m, geo, description=f"Modeled water depth (m) at t={minute:g} min")
    write_geotiff(out / "maximum_depth.tif", result.max_depth_m, geo, description="Maximum modeled water depth over scenario (m)")
    extent = (result.max_depth_m >= args.wet_threshold_m).astype(np.uint8)
    write_geotiff(out / "flood_extent.tif", extent, geo, description=f"Scenario flood extent; 1=depth >= {args.wet_threshold_m:g} m")
    risk = np.zeros(dem.shape, dtype=np.uint8)
    risk[(result.max_depth_m > 0) & (result.max_depth_m < 0.10)] = 1
    risk[(result.max_depth_m >= 0.10) & (result.max_depth_m < 0.30)] = 2
    risk[result.max_depth_m >= 0.30] = 3
    write_geotiff(out / "preliminary_relative_risk.tif", risk, geo, description="Preliminary scenario-relative depth classes: 0 none, 1 shallow, 2 moderate, 3 deeper")
    build_preview(dem, result.snapshots, result.max_depth_m, out)
    metadata = {
        "model": "2D raster local-inertial shallow-water approximation; closed boundaries; uniform rain-on-grid",
        "terrain": str(terrain_path), "synthetic_non_geographic_fixture": synthetic,
        "crs_epsg": geo.epsg, "local_grid_m": geo.epsg is None,
        "cell_size_m": cell_size, "rainfall_mm_hr": args.rain_mm_hr,
        "rain_duration_minutes": args.rain_minutes, "simulation_duration_minutes": args.duration_minutes,
        "manning_n": 0.05, "wet_threshold_m": args.wet_threshold_m,
        "risk_classes": {"0": "no modeled water", "1": "0-0.10 m", "2": "0.10-0.30 m", "3": ">=0.30 m"},
        "risk_is_preliminary_scenario_relative_not_probability_or_validated_prediction": True,
        "snapshot_files": [snapshot_filename(snap.time_s) for snap in result.snapshots],
        "solver_steps": result.steps, "min_timestep_s": result.min_timestep_s,
        "rainfall_input_m3": result.rainfall_input_m3, "final_volume_m3": result.final_volume_m3,
        "mass_balance_error_m3": result.mass_balance_error_m3, "peak_depth_m": result.peak_depth_m,
    }
    (out / "run_metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    print(f"Outputs: {out}")
    print(f"Model steps: {result.steps}; peak depth: {result.peak_depth_m:.3f} m")
    print(f"Mass balance error: {result.mass_balance_error_m3:.9f} m3")
    print(f"Synthetic non-geographic fixture: {synthetic}")
    print("GeoTIFFs, run_metadata.json, and flood_progression.gif written.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
