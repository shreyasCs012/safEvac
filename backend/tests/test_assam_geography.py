import csv

from ml.experiments.assam_river_stage.station_geography import build_station_registry


def _write(path, fieldnames, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def test_registry_cross_checks_exact_codes_and_keeps_same_name_codes_separate(tmp_path):
    source_coords = tmp_path / "coords.csv"
    cwc_coords = tmp_path / "cwc.csv"
    data = tmp_path / "dataset.csv"
    _write(source_coords, ["name", "stationCode", "lat", "lon"], [
        {"name": "Matijuri", "stationCode": "M-1", "lat": "24.6", "lon": "92.6"},
        {"name": "Matijuri", "stationCode": "M-2", "lat": "24.6", "lon": "92.6"},
    ])
    _write(cwc_coords, ["name", "stationCode", "lat", "lon"], [
        {"name": "Matijuri", "stationCode": "M-1", "lat": "24.6", "lon": "92.6"},
        {"name": "Matijuri", "stationCode": "M-2", "lat": "24.6", "lon": "92.6"},
    ])
    _write(data, ["stationCode", "station"], [
        {"stationCode": "M-1", "station": "Matijuri"},
        {"stationCode": "M-2", "station": "Matijuri"},
    ])

    rows = build_station_registry(source_coords, cwc_coords, data)

    assert [row["station_code"] for row in rows] == ["M-1", "M-2"]
    assert all(row["coordinate_verification_status"] == "cross_checked_plausible" for row in rows)
    assert all(row["river_name"] == "" for row in rows)


def test_registry_withholds_mismatched_or_out_of_assam_coordinates(tmp_path):
    source_coords = tmp_path / "coords.csv"
    cwc_coords = tmp_path / "cwc.csv"
    data = tmp_path / "dataset.csv"
    _write(source_coords, ["name", "stationCode", "lat", "lon"], [
        {"name": "Station A", "stationCode": "A", "lat": "24.6", "lon": "92.6"},
        {"name": "Station B", "stationCode": "B", "lat": "24.6", "lon": "92.6"},
    ])
    _write(cwc_coords, ["name", "stationCode", "lat", "lon"], [
        {"name": "Station A", "stationCode": "A", "lat": "24.7", "lon": "92.6"},
        {"name": "Station B", "stationCode": "B", "lat": "10", "lon": "92.6"},
    ])
    _write(data, ["stationCode", "station"], [
        {"stationCode": "A", "station": "Station A"},
        {"stationCode": "B", "station": "Station B"},
    ])

    rows = build_station_registry(source_coords, cwc_coords, data)

    assert all(row["latitude"] == "" and row["longitude"] == "" for row in rows)
    assert all(row["coordinate_verification_status"] == "unverified" for row in rows)


def test_registry_withholds_coordinate_outside_supplied_assam_polygon(tmp_path):
    import json
    source_coords, cwc_coords, data = (tmp_path / name for name in ("coords.csv", "cwc.csv", "dataset.csv"))
    source_row = {"name": "Station", "stationCode": "A", "lat": "24.6", "lon": "92.6"}
    _write(source_coords, ["name", "stationCode", "lat", "lon"], [source_row])
    _write(cwc_coords, ["name", "stationCode", "lat", "lon"], [source_row])
    _write(data, ["stationCode", "station"], [{"stationCode": "A", "station": "Station"}])
    boundary = tmp_path / "boundary.geojson"
    boundary.write_text(json.dumps({"type": "FeatureCollection", "features": [{"type": "Feature", "properties": {}, "geometry": {"type": "Polygon", "coordinates": [[[92.5, 24.5], [92.7, 24.5], [92.7, 24.7], [92.5, 24.7], [92.5, 24.5]]]}}]}), encoding="utf-8")

    inside = build_station_registry(source_coords, cwc_coords, data, boundary_path=boundary)
    boundary.write_text(json.dumps({"type": "FeatureCollection", "features": [{"type": "Feature", "properties": {}, "geometry": {"type": "Polygon", "coordinates": [[[93, 24.5], [93.2, 24.5], [93.2, 24.7], [93, 24.7], [93, 24.5]]]}}]}), encoding="utf-8")
    outside = build_station_registry(source_coords, cwc_coords, data, boundary_path=boundary)

    assert inside[0]["coordinate_verification_status"] == "cross_checked_plausible"
    assert outside[0]["coordinate_verification_status"] == "unverified"
