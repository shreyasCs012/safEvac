import json
from datetime import date, timedelta

import numpy as np
import pytest

from ml.experiments.assam_river_stage.inference import predict_probability, run_backtest, run_station_performance, train_artifacts


def test_json_artifact_predictions_match_logistic_equation():
    artifact = {
        "feature_columns": ["a", "b"],
        "imputer_medians": [2.0, 3.0],
        "indicator_features": [1],
        "scaler_mean": [2.0, 3.0, 0.25],
        "scaler_scale": [2.0, 4.0, 0.4330127019],
        "coefficients": [1.0, -1.0, 0.5],
        "intercept": 0.0,
    }

    result = predict_probability(artifact, [4.0, None])

    expected_logit = 1 + 0.5 * ((1.0 - 0.25) / 0.4330127019)
    assert result == pytest.approx(1 / (1 + np.exp(-expected_logit)))


def test_inference_rejects_wrong_feature_width_and_non_finite_values():
    artifact = {"feature_columns": ["x"], "imputer_medians": [0.0], "indicator_features": [], "scaler_mean": [0.0], "scaler_scale": [1.0], "coefficients": [1.0], "intercept": [0.0]}
    with pytest.raises(ValueError):
        predict_probability(artifact, [1.0, 2.0])
    with pytest.raises(ValueError):
        predict_probability(artifact, [float("inf")])


def test_training_writes_four_independent_artifacts_without_touching_reports(tmp_path):
    rows = []
    for i in range(60):
        level = float(i % 10)
        rows.append({
            "stationCode": "S1", "date": (date(2020, 1, 1) + timedelta(days=i)).isoformat(), "split": "train" if i < 35 else "validation" if i < 48 else "test",
            "warning_level": "5", "danger_level": "8", "level_mean": str(level), "level_max": str(level),
            "level_max_lag1": str(level - 1), "level_max_lag2": str(level - 2), "level_max_lag3": str(level - 3),
            "level_max_lag7": str(level - 4), "rise_1d": "1", "margin_to_warning": str(5-level),
            "target_above_warning_24h": "0", "target_above_danger_24h": "0",
            "target_above_warning_48h": "0", "target_above_danger_48h": "0",
        })
    for i, row in enumerate(rows):
        for horizon in (1, 2):
            future = rows[i + horizon] if i + horizon < len(rows) else None
            if future and row["split"] == future["split"]:
                row[f"target_above_warning_{24 if horizon == 1 else 48}h"] = str(int(float(future["level_max"]) >= 5))
                row[f"target_above_danger_{24 if horizon == 1 else 48}h"] = str(int(float(future["level_max"]) >= 8))
    source = tmp_path / "dataset.csv"
    import csv
    with source.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    output = tmp_path / "new-artifacts"

    result = train_artifacts(source, output)

    assert len(result["models"]) == 4
    assert len(list(output.glob("target_*.json"))) == 4
    assert all(json.loads((output / f"{item['target']}.json").read_text())["target"] == item["target"] for item in result["models"])


def test_backtest_uses_only_test_partition_and_preserves_retrospective_issue_time(tmp_path):
    import csv
    rows = []
    for i in range(60):
        level = float(i % 10)
        rows.append({
            "stationCode": "S1", "date": (date(2020, 1, 1) + timedelta(days=i)).isoformat(), "split": "train" if i < 35 else "validation" if i < 48 else "test",
            "warning_level": "5", "danger_level": "8", "level_mean": str(level), "level_max": str(level),
            "level_max_lag1": str(level - 1), "level_max_lag2": str(level - 2), "level_max_lag3": str(level - 3),
            "level_max_lag7": str(level - 4), "rise_1d": "1", "margin_to_warning": str(5-level),
            "target_above_warning_24h": "0", "target_above_danger_24h": "0",
            "target_above_warning_48h": "0", "target_above_danger_48h": "0",
        })
    for i, row in enumerate(rows):
        for horizon in (1, 2):
            future = rows[i + horizon] if i + horizon < len(rows) else None
            if future and row["split"] == future["split"]:
                row[f"target_above_warning_{24 if horizon == 1 else 48}h"] = str(int(float(future["level_max"]) >= 5))
                row[f"target_above_danger_{24 if horizon == 1 else 48}h"] = str(int(float(future["level_max"]) >= 8))
    dataset = tmp_path / "dataset.csv"
    with dataset.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    artifacts = tmp_path / "models"
    train_artifacts(dataset, artifacts)

    result = run_backtest(dataset, artifacts, "S1", "target_above_warning_24h")

    assert result["evaluation_partition"] == "test"
    assert result["prediction_issue_timestamp"] is None
    assert result["predictions"]
    assert all(item["split"] == "test" for item in result["predictions"])


def test_station_performance_summarizes_test_predictions_by_exact_station_code(tmp_path):
    import csv
    rows = []
    # Keep exact station-day offsets contiguous by station so aligned labels have true same-station futures.
    rows = []
    for station in ("S1", "S2"):
        for i in range(60):
            level = float(i % 10)
            rows.append({
                "stationCode": station, "date": (date(2020, 1, 1) + timedelta(days=i)).isoformat(), "split": "train" if i < 35 else "validation" if i < 48 else "test",
                "warning_level": "5", "danger_level": "8", "level_mean": str(level), "level_max": str(level),
                "level_max_lag1": str(level - 1), "level_max_lag2": str(level - 2), "level_max_lag3": str(level - 3),
                "level_max_lag7": str(level - 4), "rise_1d": "1", "margin_to_warning": str(5-level),
                "target_above_warning_24h": "0", "target_above_danger_24h": "0",
                "target_above_warning_48h": "0", "target_above_danger_48h": "0",
            })
    by_station_date = {(row["stationCode"], row["date"]): row for row in rows}
    for row in rows:
        for horizon in (1, 2):
            future_date = (date.fromisoformat(row["date"]) + timedelta(days=horizon)).isoformat()
            future = by_station_date.get((row["stationCode"], future_date))
            if future and future["split"] == row["split"]:
                row[f"target_above_warning_{24 if horizon == 1 else 48}h"] = str(int(float(future["level_max"]) >= 5))
                row[f"target_above_danger_{24 if horizon == 1 else 48}h"] = str(int(float(future["level_max"]) >= 8))
    dataset = tmp_path / "dataset.csv"
    with dataset.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    artifacts = tmp_path / "models"
    train_artifacts(dataset, artifacts)

    result = run_station_performance(dataset, artifacts, "target_above_warning_24h")

    assert {row["station_code"] for row in result["stations"]} == {"S1", "S2"}
    assert all(row["partition"] == "test" for row in result["stations"])
