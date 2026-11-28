"""Build a conservative Assam station registry from supplied coordinate tables."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

FIELDS = (
    "station_code", "station_name", "river_name", "latitude", "longitude",
    "coordinate_source", "source_file", "coordinate_verification_status",
    "coordinate_precision", "notes",
)
ASSAM_BOUNDS = (89.0, 24.0, 97.0, 28.5)  # coarse plausibility check only


def _read(path: str | Path) -> list[dict[str, str]]:
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def _index(rows: list[dict[str, str]]) -> dict[str, list[dict[str, str]]]:
    result: dict[str, list[dict[str, str]]] = {}
    for row in rows:
        code = str(row.get("stationCode", "")).strip()
        if code:
            result.setdefault(code, []).append(row)
    return result


def _coordinate(row: dict[str, str] | None) -> tuple[float, float] | None:
    if row is None:
        return None
    try:
        lat, lon = float(row["lat"]), float(row["lon"])
    except (KeyError, TypeError, ValueError):
        return None
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None
    return lat, lon


def _precision(value: str) -> str:
    return str(len(value.partition(".")[2])) if "." in value else "0"


def _ring_contains(ring: list[list[float]], lon: float, lat: float) -> bool:
    inside = False
    if len(ring) < 3:
        return False
    previous = ring[-1]
    for current in ring:
        x1, y1 = float(previous[0]), float(previous[1])
        x2, y2 = float(current[0]), float(current[1])
        if (y1 > lat) != (y2 > lat):
            crossing_lon = (x2 - x1) * (lat - y1) / (y2 - y1) + x1
            if lon < crossing_lon:
                inside = not inside
        previous = current
    return inside


def _geometry_contains(geometry: dict[str, Any], lon: float, lat: float) -> bool:
    kind = geometry.get("type")
    coordinates = geometry.get("coordinates", [])
    polygons = [coordinates] if kind == "Polygon" else coordinates if kind == "MultiPolygon" else []
    for polygon in polygons:
        if polygon and _ring_contains(polygon[0], lon, lat) and not any(_ring_contains(hole, lon, lat) for hole in polygon[1:]):
            return True
    return False


def _boundary_contains(path: Path, lon: float, lat: float) -> bool:
    payload = json.loads(path.read_text(encoding="utf-8-sig"))
    return any(
        _geometry_contains(feature.get("geometry") or {}, lon, lat)
        for feature in payload.get("features", [])
    )


def build_station_registry(
    coordinate_path: str | Path,
    gauge_path: str | Path,
    dataset_path: str | Path,
    *,
    boundary_path: str | Path | None = None,
) -> list[dict[str, str]]:
    """Join by exact station code; coordinates require table agreement and plausible bounds."""
    coordinate_rows = _index(_read(coordinate_path))
    gauge_rows = _index(_read(gauge_path))
    data_rows = _read(dataset_path)
    names: dict[str, set[str]] = {}
    for row in data_rows:
        code = str(row.get("stationCode", "")).strip()
        name = str(row.get("station", "")).strip()
        if code and name:
            names.setdefault(code, set()).add(name)

    result: list[dict[str, str]] = []
    for code in sorted(names):
        data_names = names[code]
        coord_matches = coordinate_rows.get(code, [])
        gauge_matches = gauge_rows.get(code, [])
        source_coord = _coordinate(coord_matches[0]) if len(coord_matches) == 1 else None
        gauge_coord = _coordinate(gauge_matches[0]) if len(gauge_matches) == 1 else None
        names_match = (
            len(coord_matches) == len(gauge_matches) == 1
            and str(coord_matches[0].get("name", "")).strip().casefold()
            == str(gauge_matches[0].get("name", "")).strip().casefold()
            and str(coord_matches[0].get("name", "")).strip().casefold()
            in {name.casefold() for name in data_names}
        )
        coords_agree = (
            source_coord is not None
            and gauge_coord is not None
            and abs(source_coord[0] - gauge_coord[0]) <= 1e-6
            and abs(source_coord[1] - gauge_coord[1]) <= 1e-6
        )
        in_assam_bounds = False
        if source_coord:
            lat, lon = source_coord
            min_lon, min_lat, max_lon, max_lat = ASSAM_BOUNDS
            in_assam_bounds = min_lat <= lat <= max_lat and min_lon <= lon <= max_lon
            if in_assam_bounds and boundary_path is not None:
                in_assam_bounds = _boundary_contains(Path(boundary_path), lon, lat)
        verified = bool(names_match and coords_agree and in_assam_bounds)
        source_row = coord_matches[0] if len(coord_matches) == 1 else {}
        status = "cross_checked_plausible" if verified else "unverified"
        if verified:
            location_check = (
                "fall within the supplied Assam administrative polygons. "
                if boundary_path is not None
                else "fall within a coarse Assam plausibility box; no polygon was checked. "
            )
            notes = (
                "Coordinates agree by exact station code and name in both supplied tables and "
                + location_check
                + "Source datum/CRS and independent institutional provenance are not documented. River association is unknown."
            )
        else:
            notes = "Coordinates withheld: source cross-check, exact name/code match, or Assam plausibility check failed. River association is unknown."
        result.append({
            "station_code": code,
            "station_name": " / ".join(sorted(data_names, key=str.casefold)),
            "river_name": "",
            "latitude": str(source_coord[0]) if verified and source_coord else "",
            "longitude": str(source_coord[1]) if verified and source_coord else "",
            "coordinate_source": "station_coordinates.csv + cwc_gauge_list_assam.csv" if verified else "",
            "source_file": "Part2_Assam/Flood_Prediction_Dataset/02_Assam_Brahmaputra/03_River_Levels_Discharge/original/station_coordinates.csv; derived/cwc_gauge_list_assam.csv",
            "coordinate_verification_status": status,
            "coordinate_precision": f"source decimal digits lat={_precision(str(source_row.get('lat', '')))}, lon={_precision(str(source_row.get('lon', '')))}" if verified else "not verified",
            "notes": notes,
        })
    return result


def write_station_registry(rows: list[dict[str, str]], output_path: str | Path) -> None:
    destination = Path(output_path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--coordinates", required=True, type=Path)
    parser.add_argument("--gauge-list", required=True, type=Path)
    parser.add_argument("--dataset", required=True, type=Path)
    parser.add_argument("--boundary", type=Path)
    parser.add_argument("--output", default=Path(__file__).with_name("station_geography.csv"), type=Path)
    args = parser.parse_args()
    rows = build_station_registry(args.coordinates, args.gauge_list, args.dataset, boundary_path=args.boundary)
    write_station_registry(rows, args.output)
    verified = sum(row["coordinate_verification_status"] == "cross_checked_plausible" for row in rows)
    print(f"Wrote {len(rows)} station records; {verified} coordinates cross-checked and plausible; {len(rows)-verified} withheld.")


if __name__ == "__main__":
    main()
