import csv
import io
import json
from datetime import datetime, timezone

from fastapi import HTTPException
from fastapi import FastAPI

from app.assam import AssamRepository, create_assam_router


FIELDS = ["station_code", "observed_at", "water_level", "water_level_unit", "source", "quality_flag"]


def _csv(path, fields, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def _router(tmp_path):
    registry = tmp_path / "stations.csv"
    dataset = tmp_path / "daily.csv"
    experiment = tmp_path / "experiment.json"
    artifacts = tmp_path / "artifacts"
    artifacts.mkdir()
    _csv(registry, ["station_code", "station_name", "river_name", "latitude", "longitude", "coordinate_verification_status", "notes"], [
        {"station_code": "X-1", "station_name": "Gauge X", "river_name": "", "latitude": "", "longitude": "", "coordinate_verification_status": "unverified", "notes": ""},
    ])
    _csv(dataset, ["stationCode", "date", "warning_level", "danger_level"], [
        {"stationCode": "X-1", "date": "2026-01-01", "warning_level": "10", "danger_level": "12"},
    ])
    experiment.write_text(json.dumps({"feature_columns": ["warning_level", "danger_level"], "models": []}), encoding="utf-8")
    repository = AssamRepository(registry_path=registry, dataset_path=dataset, experiment_path=experiment, model_artifact_dir=artifacts)
    return create_assam_router(repository)


def _endpoint(router, path):
    return next(route.endpoint for route in router.routes if route.path == path)


def test_model_feature_inventory_describes_exact_order_and_unknown_units(tmp_path):
    endpoint = _endpoint(_router(tmp_path), "/api/assam/models/features")
    response = endpoint()
    assert [item["name"] for item in response["features"]] == [
        "warning_level", "danger_level", "level_mean", "level_max", "level_max_lag1",
        "level_max_lag2", "level_max_lag3", "level_max_lag7", "rise_1d", "margin_to_warning",
    ]
    assert response["features"][0]["unit"] == "unknown in source data"
    assert response["inference_from_uploaded_observations"] == "unavailable"


def test_uploaded_csv_retains_rows_but_status_is_unknown_when_units_are_unverified(tmp_path):
    endpoint = _endpoint(_router(tmp_path), "/api/assam/scenarios/validate")
    stamp = datetime.now(timezone.utc).isoformat()
    body = "\n".join([",".join(FIELDS), f"X-1,{stamp},11,m,manual,good"])
    response = endpoint(body)
    row = response["rows"][0]
    assert response["accepted_rows"] == 1
    assert row["status"] == "unknown"
    assert "threshold unit" in row["reason"].lower()
    assert response["model_inference"] == "unavailable"
    assert response["rows"][0]["source"] == "manual"


def test_synthetic_demo_can_exercise_same_scale_threshold_logic_without_claiming_observation(tmp_path):
    endpoint = _endpoint(_router(tmp_path), "/api/assam/scenarios/examples/{example_name}")
    for example_name, expected in (("normal", "normal"), ("emergency", "danger")):
        response = endpoint(example_name)
        assert response["scenario_only"] is True
        assert response["rows"][0]["status"] == expected
        assert response["rows"][0]["record_type"] == "synthetic scenario"
        assert response["rows"][0]["model_probability"] is None


def test_synthetic_csv_examples_are_downloadable_and_remain_unknown_when_uploaded(tmp_path):
    router = _router(tmp_path)
    endpoint = _endpoint(router, "/api/assam/scenarios/examples/{example_name}.csv")
    response = endpoint("emergency")
    assert "text/csv" in response.media_type
    assert "synthetic demonstration - emergency; not an observation" in response.body.decode()
    validation = _endpoint(router, "/api/assam/scenarios/validate")(response.body.decode())
    assert validation["accepted_rows"] == 1
    assert validation["rows"][0]["status"] == "unknown"


def test_scenario_csv_invalid_rows_are_returned_with_errors_and_bad_header_is_422(tmp_path):
    endpoint = _endpoint(_router(tmp_path), "/api/assam/scenarios/validate")
    body = ",".join(FIELDS) + "\nX-1,2026-02-01T12:00:00,abc,m,manual,good\nNOPE,2026-02-01T12:00:00,1,m,manual,good"
    result = endpoint(body)
    assert result["accepted_rows"] == 0
    assert len(result["rows"]) == 2
    assert "timezone" in " ".join(result["rows"][0]["errors"]).lower()
    assert any("water_level" in item for item in result["rows"][0]["errors"])
    assert any("station_code" in item for item in result["rows"][1]["errors"])
    try:
        endpoint("station_code,water_level\nX-1,3")
    except HTTPException as error:
        assert error.status_code == 422
    else:
        raise AssertionError("missing required fields should be rejected")


def test_scenario_route_documents_text_csv_body(tmp_path):
    application = FastAPI()
    router = _router(tmp_path)
    application.include_router(router)
    operation = application.openapi()["paths"]["/api/assam/scenarios/validate"]["post"]
    assert "text/csv" in operation["requestBody"]["content"]
    content = ",".join(FIELDS) + "\nX-1,2026-02-01T12:00:00Z,3,furlong,manual,good"
    result = _endpoint(router, "/api/assam/scenarios/validate")(content)
    assert result["rows"][0]["status"] == "invalid"
    assert any("water_level_unit" in error for error in result["rows"][0]["errors"])
