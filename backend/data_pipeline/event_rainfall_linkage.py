"""Guarded exploratory event/rainfall linkage; refuses unverified semantics."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any


def analyze_event_rainfall(
    event_rows: list[dict[str, Any]],
    rainfall_rows: list[dict[str, Any]],
    *,
    rainfall_unit_evidence: str = "",
    reporting_window_evidence: str = "",
    station_coordinate_evidence: str = "",
) -> dict[str, Any]:
    """Return withheld status unless metadata evidence is explicitly supplied.

    Supplied evidence is returned for audit. This function intentionally does
    not infer units, reporting windows, or geographic proximity from filenames.
    """
    missing = []
    if not rainfall_unit_evidence.strip():
        missing.append("verified rainfall unit")
    if not reporting_window_evidence.strip():
        missing.append("verified rainfall observation/reporting window")
    if not station_coordinate_evidence.strip():
        missing.append("verified station/dam coordinates for proximity")
    return {
        "status": "withheld_unverified_inputs" if missing else "inputs_reported_but_linkage_not_implemented",
        "calculation_performed": False,
        "event_rows_available": len(event_rows),
        "rainfall_rows_available": len(rainfall_rows),
        "missing_evidence": missing,
        "evidence": {
            "rainfall_unit": rainfall_unit_evidence,
            "reporting_window": reporting_window_evidence,
            "station_coordinates": station_coordinate_evidence,
        },
        "limits": [
            "Dam-site rainfall is a point observation, not catchment-wide rainfall.",
            "Flood inventory non-events are not inferred from absent records.",
            "A Thrissur district event does not establish inundation at a Chalakudy site.",
            "Any historical forecast feature must use only information available by its issue time.",
        ],
    }


def _read(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--events", required=True, type=Path)
    parser.add_argument("--rainfall", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args(argv)
    result = analyze_event_rainfall(_read(args.events), _read(args.rainfall))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"status": result["status"], "calculation_performed": result["calculation_performed"], "missing_evidence": result["missing_evidence"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
