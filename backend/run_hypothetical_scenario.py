"""Run a clearly hypothetical scenario against the synthetic flood fixture.

This command is separate from the preserved ``run_flood_demo.py`` workflow.
Dummy weather values are not observations or forecasts, and temperature and
humidity are provenance/context fields only; the current solver uses rainfall.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import subprocess
import sys
import uuid

from weather.dummy_provider import DummyWeatherProvider
from weather.models import ScenarioName, WeatherInputError


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEMO_RUNNER = PROJECT_ROOT / "backend" / "run_flood_demo.py"


def _finite_nonnegative(value: float, name: str) -> None:
    if not math.isfinite(value) or value < 0:
        raise ValueError(f"{name} must be finite and nonnegative")


def run_hypothetical_scenario(
    scenario: ScenarioName | str,
    *,
    output_root: Path,
    rainfall_rate_mm_hr: float | None = None,
    duration_hours: float | None = None,
    temperature_c: float | None = None,
    relative_humidity_pct: float | None = None,
    post_rainfall_minutes: float = 60.0,
    fixture_size: int = 64,
    cell_size_m: float = 10.0,
    output_interval_minutes: float = 15.0,
) -> Path:
    """Execute one dummy-weather scenario and return its new run directory."""
    _finite_nonnegative(post_rainfall_minutes, "post_rainfall_minutes")
    if fixture_size < 8:
        raise ValueError("fixture_size must be at least 8 cells")
    if not math.isfinite(cell_size_m) or cell_size_m <= 0:
        raise ValueError("cell_size_m must be finite and positive")
    if not math.isfinite(output_interval_minutes) or output_interval_minutes <= 0:
        raise ValueError("output_interval_minutes must be finite and positive")

    weather = DummyWeatherProvider().get_scenario(
        scenario,
        rainfall_rate_mm_hr=rainfall_rate_mm_hr,
        duration_hours=duration_hours,
        temperature_c=temperature_c,
        relative_humidity_pct=relative_humidity_pct,
    )
    rainfall_minutes = weather.duration_hours * 60.0
    simulation_minutes = rainfall_minutes + post_rainfall_minutes
    now = datetime.now(timezone.utc)
    run_id = f"run_{now.strftime('%Y%m%dT%H%M%S%fZ')}_{uuid.uuid4().hex[:8]}"
    run_dir = (Path(output_root).resolve() / run_id)
    run_dir.mkdir(parents=True, exist_ok=False)

    command = [
        sys.executable,
        str(DEMO_RUNNER),
        "--output-dir", str(run_dir),
        "--rain-mm-hr", str(weather.rainfall_rate_mm_hr),
        "--rain-minutes", str(rainfall_minutes),
        "--duration-minutes", str(simulation_minutes),
        "--cell-size-m", str(cell_size_m),
        "--output-interval-minutes", str(output_interval_minutes),
        "--fixture-size", str(fixture_size),
    ]
    try:
        completed = subprocess.run(
            command,
            cwd=PROJECT_ROOT,
            check=True,
            capture_output=True,
            text=True,
        )
    except subprocess.CalledProcessError as exc:
        details = (exc.stderr or exc.stdout or "").strip()
        raise RuntimeError(
            f"synthetic flood runner failed with exit code {exc.returncode}: {details}"
        ) from exc

    run_metadata_path = run_dir / "run_metadata.json"
    if not run_metadata_path.is_file():
        raise RuntimeError("synthetic flood runner did not write run_metadata.json")
    run_metadata = json.loads(run_metadata_path.read_text(encoding="utf-8"))
    snapshot_files = run_metadata.get("snapshot_files")
    if not isinstance(snapshot_files, list) or "depth_t0min.tif" not in snapshot_files:
        raise RuntimeError("synthetic flood runner did not report the initial depth snapshot")
    expected_outputs = (
        "terrain.tif",
        *snapshot_files,
        "maximum_depth.tif",
        "flood_extent.tif",
        "preliminary_relative_risk.tif",
        "flood_progression.gif",
        "run_metadata.json",
    )
    missing = [name for name in expected_outputs if not (run_dir / name).is_file()]
    if missing:
        raise RuntimeError(f"synthetic flood runner omitted expected outputs: {', '.join(missing)}")
    if not run_metadata.get("synthetic_non_geographic_fixture"):
        raise RuntimeError("scenario execution unexpectedly used a non-synthetic terrain input")

    manifest = {
        "run_id": run_id,
        "run_mode": "hypothetical_simulation",
        "data_kind": weather.data_kind,
        "provider": weather.provider,
        "scenario_name": weather.name.value,
        "created_at_utc": now.isoformat().replace("+00:00", "Z"),
        "location": None,
        "forcing": {
            "rainfall_rate_mm_hr": weather.rainfall_rate_mm_hr,
            "rain_duration_minutes": rainfall_minutes,
        },
        "weather_context": {
            "temperature_c": weather.temperature_c,
            "relative_humidity_pct": weather.relative_humidity_pct,
            "used_as_solver_forcing": False,
        },
        "simulation": {
            "engine": "existing NumPy local-inertial demonstration solver",
            "engine_selection_status": "candidate_not_selected",
            "synthetic_non_geographic_fixture": True,
            "fixture_size_cells": fixture_size,
            "cell_size_m": cell_size_m,
            "simulation_duration_minutes": simulation_minutes,
            "post_rainfall_minutes": post_rainfall_minutes,
        },
        "output_files": list(expected_outputs),
        "limitations": [
            "Dummy weather input is hypothetical and is not an observation or forecast.",
            "The synthetic local grid does not represent Chalakudy or another real location.",
            "Temperature and humidity are retained as context and are not used by the flood solver.",
            "The existing NumPy solver is an unselected, unvalidated local-inertial candidate.",
        ],
    }
    (run_dir / "scenario.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return run_dir


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenario", required=True, choices=[name.value for name in ScenarioName])
    parser.add_argument("--rainfall-rate-mm-hr", type=float)
    parser.add_argument("--duration-hours", type=float)
    parser.add_argument("--temperature-c", type=float)
    parser.add_argument("--relative-humidity-pct", type=float)
    parser.add_argument("--post-rainfall-minutes", type=float, default=60.0)
    parser.add_argument("--fixture-size", type=int, default=64)
    parser.add_argument("--cell-size-m", type=float, default=10.0)
    parser.add_argument("--output-interval-minutes", type=float, default=15.0)
    parser.add_argument(
        "--output-root",
        type=Path,
        default=PROJECT_ROOT / "outputs" / "hypothetical_scenarios",
    )
    args = parser.parse_args()
    try:
        run_dir = run_hypothetical_scenario(
            args.scenario,
            output_root=args.output_root,
            rainfall_rate_mm_hr=args.rainfall_rate_mm_hr,
            duration_hours=args.duration_hours,
            temperature_c=args.temperature_c,
            relative_humidity_pct=args.relative_humidity_pct,
            post_rainfall_minutes=args.post_rainfall_minutes,
            fixture_size=args.fixture_size,
            cell_size_m=args.cell_size_m,
            output_interval_minutes=args.output_interval_minutes,
        )
    except (ValueError, RuntimeError, WeatherInputError) as exc:
        parser.exit(2, f"scenario failed: {exc}\n")
    print(f"Scenario outputs: {run_dir}")
    print("Run mode: hypothetical; data kind: synthetic_scenario")
    print("No real location, observation, or forecast was used.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
