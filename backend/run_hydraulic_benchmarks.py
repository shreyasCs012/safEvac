"""Run reproducible manufactured checks for the existing NumPy flood solver.

The report distinguishes exact/analytical checks from qualitative diagnostics
and explicitly lists cases this closed-boundary solver cannot represent.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import platform
from pathlib import Path
import sys
import time

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from floodsim.solver import simulate


BENCHMARK_NAME = "numpy-local-inertial-manufactured-checks"
BENCHMARK_VERSION = "1.0"
DOMAIN_WIDTH_M = 120.0
RAIN_MM_HR = 30.0
RAIN_DURATION_S = 60.0
SIMULATION_DURATION_S = 60.0
ROUGHNESS = 0.05
CFL = 0.35
MAX_TIMESTEP_S = 2.0
OUTPUT_INTERVAL_S = 60.0


def _validate_grid_sizes(grid_sizes: tuple[int, ...]) -> tuple[int, ...]:
    if not isinstance(grid_sizes, tuple) or not grid_sizes:
        raise ValueError("grid_sizes must be a nonempty tuple of unique integers")
    if any(type(size) is not int or size < 4 for size in grid_sizes):
        raise ValueError("each grid size must be an integer of at least 4 cells")
    if len(set(grid_sizes)) != len(grid_sizes):
        raise ValueError("grid_sizes must not contain duplicates")
    return grid_sizes


def _flat_rain_case(size: int) -> dict[str, float | int]:
    cell_size = DOMAIN_WIDTH_M / size
    terrain = np.zeros((size, size), dtype=np.float64)
    started = time.perf_counter()
    result = simulate(
        terrain,
        cell_size=cell_size,
        rainfall_mm_hr=RAIN_MM_HR,
        rain_duration_s=RAIN_DURATION_S,
        end_time_s=SIMULATION_DURATION_S,
        roughness=ROUGHNESS,
        output_interval_s=OUTPUT_INTERVAL_S,
        max_timestep_s=MAX_TIMESTEP_S,
        cfl=CFL,
    )
    elapsed = time.perf_counter() - started
    expected_depth_m = RAIN_MM_HR / 1000.0 / 3600.0 * RAIN_DURATION_S
    expected_volume_m3 = expected_depth_m * DOMAIN_WIDTH_M**2
    max_depth_error = float(np.max(np.abs(result.final_depth_m - expected_depth_m)))
    return {
        "grid_size_cells": size,
        "cell_size_m": cell_size,
        "domain_width_m": DOMAIN_WIDTH_M,
        "rainfall_mm_hr": RAIN_MM_HR,
        "rain_duration_s": RAIN_DURATION_S,
        "expected_uniform_depth_m": expected_depth_m,
        "maximum_depth_m": float(result.max_depth_m.max()),
        "max_abs_depth_error_m": max_depth_error,
        "expected_rainfall_volume_m3": expected_volume_m3,
        "rainfall_input_m3": result.rainfall_input_m3,
        "final_volume_m3": result.final_volume_m3,
        "mass_balance_error_m3": result.mass_balance_error_m3,
        "solver_steps": result.steps,
        "minimum_timestep_s": result.min_timestep_s,
        "elapsed_seconds": elapsed,
    }


def _still_water_plane_case() -> dict[str, float | int | str]:
    size = 16
    cell_size = DOMAIN_WIDTH_M / size
    x = np.linspace(0.0, 0.1, size, dtype=np.float64)
    terrain = np.tile(x, (size, 1))
    stage_m = 0.2
    initial_depth = stage_m - terrain
    started = time.perf_counter()
    result = simulate(
        terrain,
        cell_size=cell_size,
        rainfall_mm_hr=0.0,
        initial_depth_m=initial_depth,
        rain_duration_s=0.0,
        end_time_s=SIMULATION_DURATION_S,
        roughness=ROUGHNESS,
        output_interval_s=OUTPUT_INTERVAL_S,
        max_timestep_s=MAX_TIMESTEP_S,
        cfl=CFL,
    )
    elapsed = time.perf_counter() - started
    return {
        "evidence_level": "manufactured_analytical_rest_state",
        "grid_size_cells": size,
        "cell_size_m": cell_size,
        "terrain_rise_m": 0.1,
        "initial_water_surface_elevation_m": stage_m,
        "max_abs_depth_change_m": float(np.max(np.abs(result.final_depth_m - initial_depth))),
        "mass_balance_error_m3": result.mass_balance_error_m3,
        "solver_steps": result.steps,
        "elapsed_seconds": elapsed,
    }


def _downhill_routing_diagnostic() -> dict[str, float | int | str]:
    size = 16
    cell_size = DOMAIN_WIDTH_M / size
    terrain = np.tile(np.linspace(0.15, 0.0, size, dtype=np.float64), (size, 1))
    initial_depth = np.zeros((size, size), dtype=np.float64)
    initial_depth[6:10, 2:6] = 0.1
    y, x = np.indices(initial_depth.shape, dtype=np.float64)
    initial_center = float((initial_depth * x).sum() / initial_depth.sum())
    started = time.perf_counter()
    result = simulate(
        terrain,
        cell_size=cell_size,
        rainfall_mm_hr=0.0,
        initial_depth_m=initial_depth,
        rain_duration_s=0.0,
        end_time_s=SIMULATION_DURATION_S,
        roughness=ROUGHNESS,
        output_interval_s=OUTPUT_INTERVAL_S,
        max_timestep_s=MAX_TIMESTEP_S,
        cfl=CFL,
    )
    elapsed = time.perf_counter() - started
    final_volume_cells = float(result.final_depth_m.sum())
    final_center = float((result.final_depth_m * x).sum() / final_volume_cells)
    return {
        "evidence_level": "qualitative_diagnostic_not_reference_benchmark",
        "grid_size_cells": size,
        "cell_size_m": cell_size,
        "initial_water_patch": "rows 6:10, columns 2:6",
        "initial_depth_m": 0.1,
        "centroid_initial_x_cells": initial_center,
        "centroid_final_x_cells": final_center,
        "centroid_shift_cells": final_center - initial_center,
        "mass_balance_error_m3": result.mass_balance_error_m3,
        "solver_steps": result.steps,
        "elapsed_seconds": elapsed,
    }


def run_benchmark_suite(grid_sizes: tuple[int, ...] = (16, 32, 64)) -> dict[str, object]:
    """Run closed-domain analytical checks and return a JSON-ready report."""
    sizes = _validate_grid_sizes(grid_sizes)
    configuration = {
        "domain_width_m": DOMAIN_WIDTH_M,
        "grid_sizes_cells": list(sizes),
        "rainfall_mm_hr": RAIN_MM_HR,
        "rain_duration_s": RAIN_DURATION_S,
        "simulation_duration_s": SIMULATION_DURATION_S,
        "roughness_manning_n": ROUGHNESS,
        "cfl": CFL,
        "maximum_timestep_s": MAX_TIMESTEP_S,
        "output_interval_s": OUTPUT_INTERVAL_S,
    }
    config_hash = hashlib.sha256(
        json.dumps(configuration, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()

    return {
        "benchmark_name": BENCHMARK_NAME,
        "benchmark_version": BENCHMARK_VERSION,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "engine": {
            "name": "existing NumPy local-inertial demonstration solver",
            "selection_status": "candidate_not_selected",
        },
        "classification": "manufactured numerical checks; not a published benchmark or local validation",
        "configuration": configuration,
        "configuration_sha256": config_hash,
        "environment": {
            "python_version": platform.python_version(),
            "numpy_version": np.__version__,
            "platform": platform.platform(),
            "repository_revision": None,
            "repository_revision_note": "unavailable: workspace has no Git commits",
        },
        "supported_cases": {
            "flat_uniform_rain": [_flat_rain_case(size) for size in sizes],
            "still_water_plane": _still_water_plane_case(),
            "downhill_routing_diagnostic": _downhill_routing_diagnostic(),
        },
        "unsupported_cases": [
            {
                "case_id": "open_outlet_drainage",
                "status": "unsupported",
                "reason": "The current solver closes all exterior faces and does not report boundary flux.",
            },
            {
                "case_id": "published_flood_wave",
                "status": "unsupported",
                "reason": "No published benchmark fixture/reference adapter is configured; required open-boundary and velocity comparisons are unavailable.",
            },
        ],
        "limitations": [
            "This suite checks selected manufactured behaviors, not cross-engine accuracy.",
            "Runtime values are environment-dependent and are not pass/fail thresholds.",
            "No real Chalakudy terrain or rainfall is used.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="new JSON report path (existing files are never overwritten)")
    parser.add_argument("--grid-sizes", type=int, nargs="+", default=(16, 32, 64))
    args = parser.parse_args()
    output = args.output
    if output is None:
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        output = Path("outputs") / "hydraulic_benchmarks" / f"benchmark_{stamp}.json"
    output = output.resolve()
    if output.exists():
        parser.error(f"refusing to overwrite existing benchmark report: {output}")

    try:
        report = run_benchmark_suite(tuple(args.grid_sizes))
    except ValueError as exc:
        parser.error(str(exc))
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"Benchmark report: {output}")
    print(f"Configuration SHA-256: {report['configuration_sha256']}")
    print("Completed: flat rain, still-water plane, downhill diagnostic")
    print("Unsupported: open-outlet drainage, published flood-wave comparison")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
