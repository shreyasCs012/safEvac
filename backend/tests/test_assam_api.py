import csv
import json

from fastapi import HTTPException

from app.assam import AssamRepository, create_assam_router


def _csv(path, fields, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def _router(tmp_path, *, dataset_path=None, model_artifact_dir=None):
    registry = tmp_path / "station_geography.csv"
    dataset = tmp_path / "stations.csv"
    experiment = tmp_path / "experiment.json"
    _csv(registry, ["station_code", "station_name", "river_name", "latitude", "longitude", "coordinate_verification_status", "notes"], [
        {"station_code": "X-1", "station_name": "Matijuri", "river_name": "", "latitude": "24.6", "longitude": "92.6", "coordinate_verification_status": "cross_checked_plausible", "notes": "datum not documented"},
        {"station_code": "X-2", "station_name": "Matijuri", "river_name": "", "latitude": "", "longitude": "", "coordinate_verification_status": "unverified", "notes": "withheld"},
    ])
    _csv(dataset, ["date", "stationCode", "station", "level_mean", "level_max", "warning_level", "danger_level", "split"], [
        {"date": "2020-01-02", "stationCode": "X-1", "station": "Matijuri", "level_mean": "7", "level_max": "8", "warning_level": "10", "danger_level": "12", "split": "test"},
        {"date": "2020-01-01", "stationCode": "X-1", "station": "Matijuri", "level_mean": "5", "level_max": "6", "warning_level": "10", "danger_level": "12", "split": "test"},
    ])
    experiment.write_text(json.dumps({"row_count": 1, "models": []}), encoding="utf-8")
    repo = AssamRepository(
        registry_path=registry,
        dataset_path=dataset_path or dataset,
        experiment_path=experiment,
        model_artifact_dir=model_artifact_dir or (tmp_path / "no-model-artifacts"),
    )
    return create_assam_router(repo)


def test_station_api_preserves_distinct_codes_and_withholds_unverified_coordinates(tmp_path):
    endpoint = next(route.endpoint for route in _router(tmp_path).routes if route.path == "/api/assam/stations")
    stations = endpoint()["stations"]
    assert [station["station_code"] for station in stations] == ["X-1", "X-2"]
    assert stations[0]["latitude"] == 24.6
    assert stations[0]["river_name"] is None
    assert stations[1]["latitude"] is None


def test_history_supports_date_filter_and_unknown_station_is_404(tmp_path):
    routes = _router(tmp_path).routes
    history_endpoint = next(route.endpoint for route in routes if route.path.endswith("/history"))
    station_endpoint = next(route.endpoint for route in routes if route.path == "/api/assam/stations/{station_code}")
    history = history_endpoint("X-1", date_from=__import__("datetime").date(2020, 1, 1), date_to=None, limit=2000)
    assert [row["date"] for row in history["records"]] == ["2020-01-01", "2020-01-02"]
    try:
        station_endpoint("NOPE")
    except HTTPException as error:
        assert error.status_code == 404
    else:
        raise AssertionError("unknown station should be a 404")


def test_latest_prediction_is_explicitly_unavailable_without_current_observation(tmp_path):
    endpoint = next(route.endpoint for route in _router(tmp_path).routes if route.path.endswith("/prediction"))
    result = endpoint("X-1")
    assert result["available"] is False
    assert result["prediction_issue_timestamp"] is None
    assert result["reason"] == "no_operational_observation_feed"


def test_history_returns_503_when_local_observation_file_is_missing(tmp_path):
    endpoint = next(route.endpoint for route in _router(tmp_path, dataset_path=tmp_path / "absent.csv").routes if route.path.endswith("/history"))
    try:
        endpoint("X-1", date_from=None, date_to=None, limit=100)
    except HTTPException as error:
        assert error.status_code == 503
        assert "not available locally" in error.detail
    else:
        raise AssertionError("missing local history data should be unavailable")


def test_backtest_returns_503_when_model_artifact_is_missing(tmp_path):
    endpoint = next(route.endpoint for route in _router(tmp_path).routes if route.path.endswith("/backtest"))
    try:
        endpoint("X-1", target="target_above_warning_24h", date_from=None, date_to=None)
    except HTTPException as error:
        assert error.status_code == 503
        assert "Model artifact is missing" in error.detail
    else:
        raise AssertionError("missing model artifact should not be silently replaced")
