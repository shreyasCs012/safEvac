"""Fixed pilot-area settings. This module does not define a catchment boundary."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class StudyArea:
    name: str
    state: str
    country: str
    latitude: float
    longitude: float
    projected_crs: str
    candidate_area_range_km2: tuple[float, float]
    candidate_area_range_is_acceptance_rule: bool
    reference_role: str


def load_study_area(config_path: Path | None = None) -> StudyArea:
    path = config_path or Path(__file__).parent / "config" / "study_area.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    reference = data["reference_location"]
    low, high = map(float, data["candidate_area_range_km2"])
    if not (-90 <= float(reference["latitude"]) <= 90):
        raise ValueError("Study-area latitude is outside valid geographic bounds")
    if not (-180 <= float(reference["longitude"]) <= 180):
        raise ValueError("Study-area longitude is outside valid geographic bounds")
    if low <= 0 or high <= low:
        raise ValueError("Candidate area range must be positive and increasing")
    if data.get("candidate_area_range_is_acceptance_rule", False):
        raise ValueError("Area range is advisory and cannot be an automatic acceptance rule")
    return StudyArea(
        name=data["name"],
        state=data["state"],
        country=data["country"],
        latitude=float(reference["latitude"]),
        longitude=float(reference["longitude"]),
        projected_crs=data["projected_crs"],
        candidate_area_range_km2=(low, high),
        candidate_area_range_is_acceptance_rule=False,
        reference_role=reference["role"],
    )
