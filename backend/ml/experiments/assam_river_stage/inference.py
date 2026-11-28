"""Train versioned research artifacts offline and run dependency-light inference."""

from __future__ import annotations

import csv
import hashlib
import json
import math
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Sequence

import numpy as np

from .assam_experiment import FEATURE_COLUMNS, TARGETS, _best_f1_threshold, _number, build_aligned_examples


def predict_probability(artifact: dict[str, Any], features: Sequence[float | None]) -> float:
    """Apply serialized median-imputer, standardizer, and logistic weights."""
    columns = artifact["feature_columns"]
    if len(features) != len(columns):
        raise ValueError(f"Expected {len(columns)} feature values; received {len(features)}.")
    values: list[float] = []
    missing: list[float] = []
    medians = artifact["imputer_medians"]
    for index, value in enumerate(features):
        if value is None:
            values.append(float(medians[index]))
            missing.append(1.0)
        else:
            numeric = float(value)
            if not math.isfinite(numeric):
                raise ValueError("Feature values must be finite or null.")
            values.append(numeric)
            missing.append(0.0)
    expanded = values + [missing[index] for index in artifact["indicator_features"]]
    means = artifact["scaler_mean"]
    scales = artifact["scaler_scale"]
    coefficients = artifact["coefficients"]
    if not (len(expanded) == len(means) == len(scales) == len(coefficients)):
        raise ValueError("Artifact vector dimensions are inconsistent.")
    z = sum(((value - mean) / scale) * coefficient for value, mean, scale, coefficient in zip(expanded, means, scales, coefficients)) + float(artifact["intercept"])
    if z >= 0:
        return 1.0 / (1.0 + math.exp(-min(z, 709.0)))
    ez = math.exp(max(z, -709.0))
    return ez / (1.0 + ez)


def train_artifacts(dataset_path: str | Path, output_dir: str | Path) -> dict[str, Any]:
    """Fit train-only models, select cutoffs on validation, and write four new JSON artifacts."""
    try:
        from sklearn.impute import SimpleImputer
        from sklearn.linear_model import LogisticRegression
        from sklearn.pipeline import make_pipeline
        from sklearn.preprocessing import StandardScaler
    except ImportError as exc:
        raise RuntimeError("scikit-learn is required for offline model artifact creation; no installation is attempted.") from exc

    source = Path(dataset_path)
    with source.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    checksum = hashlib.sha256(source.read_bytes()).hexdigest()
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    models: list[dict[str, Any]] = []
    for target in TARGETS:
        aligned = build_aligned_examples(rows, target)
        examples = aligned["examples"]
        split = np.asarray([item["split"] for item in examples])
        x = np.asarray([item["features"] for item in examples], dtype=float)
        y = np.asarray([item["label"] for item in examples], dtype=int)
        train, validation = split == "train", split == "validation"
        if not train.any() or not validation.any() or len(np.unique(y[train])) < 2 or len(np.unique(y[validation])) < 2:
            raise ValueError(f"Insufficient two-class train/validation examples for {target}.")
        model = make_pipeline(
            SimpleImputer(strategy="median", add_indicator=True),
            StandardScaler(),
            LogisticRegression(class_weight="balanced", max_iter=1000, solver="liblinear", random_state=42),
        )
        model.fit(x[train], y[train])
        probability = model.predict_proba(x[validation])[:, 1]
        cutoff, validation_f1 = _best_f1_threshold(y[validation], probability)
        imputer = model.named_steps["simpleimputer"]
        scaler = model.named_steps["standardscaler"]
        logistic = model.named_steps["logisticregression"]
        payload = {
            "model_id": f"assam-stage-logistic-{target}-v1",
            "target": target,
            "target_definition": "same-station daily maximum at the exact next (D+1) or second (D+2) future calendar date reaches the current warning/danger level",
            "horizon_calendar_days": 1 if target.endswith("24h") else 2,
            "feature_columns": list(FEATURE_COLUMNS),
            "imputer_medians": [float(v) for v in imputer.statistics_],
            "indicator_features": [int(v) for v in imputer.indicator_.features_],
            "scaler_mean": [float(v) for v in scaler.mean_],
            "scaler_scale": [float(v) for v in scaler.scale_],
            "coefficients": [float(v) for v in logistic.coef_[0]],
            "intercept": float(logistic.intercept_[0]),
            "decision_threshold": float(cutoff),
            "validation_f1_at_threshold": float(validation_f1),
            "training_period": {"start": min(e["date"] for e in examples if e["split"] == "train"), "end": max(e["date"] for e in examples if e["split"] == "train")},
            "validation_period": {"start": min(e["date"] for e in examples if e["split"] == "validation"), "end": max(e["date"] for e in examples if e["split"] == "validation")},
            "dataset_sha256": checksum,
            "created_at_utc": datetime.now(timezone.utc).isoformat(),
            "data_alignment": {key: value for key, value in aligned.items() if key != "examples"},
            "limitations": ["Retrospective Assam-only classification; not an operational forecast.", "Source publication time is unknown.", "No transfer to Chalakudy.", "Probabilities are not calibrated."],
        }
        (output / f"{target}.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        models.append({"target": target, "model_id": payload["model_id"], "artifact": f"{target}.json", "decision_threshold": cutoff, "validation_f1": validation_f1})
    summary = {"model_type": "median-imputed standardized balanced logistic regression", "feature_columns": list(FEATURE_COLUMNS), "dataset_sha256": checksum, "models": models, "training_policy": "fit supplied chronological train partition only; select decision cutoff on validation; do not use test data for fitting or threshold selection"}
    (output / "index.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def run_backtest(
    dataset_path: str | Path,
    artifact_dir: str | Path,
    station_code: str,
    target: str,
    *,
    date_from: str | None = None,
    date_to: str | None = None,
) -> dict[str, Any]:
    """Score selected station dates in the frozen test partition only."""
    if target not in TARGETS:
        raise ValueError(f"Unsupported target: {target}")
    artifact_path = Path(artifact_dir) / f"{target}.json"
    if not artifact_path.is_file():
        raise FileNotFoundError(f"Model artifact is missing for {target}.")
    artifact = json.loads(artifact_path.read_text(encoding="utf-8"))
    if artifact.get("target") != target or artifact.get("feature_columns") != list(FEATURE_COLUMNS):
        raise ValueError("Model artifact does not match the requested target/features.")
    source = Path(dataset_path)
    if hashlib.sha256(source.read_bytes()).hexdigest() != artifact.get("dataset_sha256"):
        raise ValueError("Model artifact dataset checksum does not match the local source data.")
    with source.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    aligned = build_aligned_examples(rows, target)
    split = {
        (str(row.get("stationCode", "")).strip(), str(row.get("date", ""))): row
        for row in rows if row.get("split") == "test"
    }
    first = date.fromisoformat(date_from) if date_from else None
    last = date.fromisoformat(date_to) if date_to else None
    predictions: list[dict[str, Any]] = []
    for example in aligned["examples"]:
        if example["split"] != "test" or example["stationCode"] != station_code:
            continue
        observation_date = date.fromisoformat(example["date"])
        if first and observation_date < first or last and observation_date > last:
            continue
        current = split.get((station_code, example["date"]))
        if current is None:
            continue
        horizon = int(artifact["horizon_calendar_days"])
        future_date = observation_date + timedelta(days=horizon)
        future = split.get((station_code, future_date.isoformat()))
        if future is None:
            continue
        features = [None if not math.isfinite(float(value)) else float(value) for value in example["features"]]
        probability = predict_probability(artifact, features)
        predictions.append({
            "input_observation_date": example["date"],
            "target_observation_date": future_date.isoformat(),
            "target_horizon_calendar_days": horizon,
            "target": target,
            "threshold": _number(current.get("warning_level" if "warning" in target else "danger_level")),
            "observed_future_level_max": _number(future.get("level_max")),
            "probability": probability,
            "classification_threshold": float(artifact["decision_threshold"]),
            "predicted_exceedance": probability >= float(artifact["decision_threshold"]),
            "observed_exceedance": bool(example["label"]),
            "split": "test",
        })
    tp = sum(item["predicted_exceedance"] and item["observed_exceedance"] for item in predictions)
    fp = sum(item["predicted_exceedance"] and not item["observed_exceedance"] for item in predictions)
    fn = sum(not item["predicted_exceedance"] and item["observed_exceedance"] for item in predictions)
    tn = sum(not item["predicted_exceedance"] and not item["observed_exceedance"] for item in predictions)
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {
        "available": True,
        "prediction_type": "retrospective_backtest",
        "prediction_issue_timestamp": None,
        "station_code": station_code,
        "target": target,
        "target_definition": artifact["target_definition"],
        "model_id": artifact["model_id"],
        "dataset_sha256": artifact["dataset_sha256"],
        "evaluation_partition": "test",
        "metrics": {"rows": len(predictions), "tp": tp, "fp": fp, "fn": fn, "tn": tn, "precision": precision, "recall": recall, "f1": f1},
        "predictions": predictions,
        "limitations": artifact["limitations"],
    }


def run_station_performance(
    dataset_path: str | Path, artifact_dir: str | Path, target: str
) -> dict[str, Any]:
    """Summarize frozen-test predictions by exact station code, without test tuning."""
    if target not in TARGETS:
        raise ValueError(f"Unsupported target: {target}")
    artifact_path = Path(artifact_dir) / f"{target}.json"
    if not artifact_path.is_file():
        raise FileNotFoundError(f"Model artifact is missing for {target}.")
    artifact = json.loads(artifact_path.read_text(encoding="utf-8"))
    source = Path(dataset_path)
    if hashlib.sha256(source.read_bytes()).hexdigest() != artifact.get("dataset_sha256"):
        raise ValueError("Model artifact dataset checksum does not match the local source data.")
    with source.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    aligned = build_aligned_examples(rows, target)["examples"]
    grouped: dict[str, dict[str, list[int]]] = {}
    cutoff = float(artifact["decision_threshold"])
    for example in aligned:
        if example["split"] != "test":
            continue
        features = [None if not math.isfinite(float(value)) else float(value) for value in example["features"]]
        predicted = int(predict_probability(artifact, features) >= cutoff)
        group = grouped.setdefault(example["stationCode"], {"actual": [], "predicted": []})
        group["actual"].append(int(example["label"]))
        group["predicted"].append(predicted)
    stations = []
    for code, values in sorted(grouped.items()):
        actual, predicted = np.asarray(values["actual"]), np.asarray(values["predicted"])
        metrics = _metrics_for_labels(actual, predicted)
        stations.append({"station_code": code, "partition": "test", **metrics})
    return {
        "target": target,
        "target_definition": artifact["target_definition"],
        "model_id": artifact["model_id"],
        "decision_threshold": cutoff,
        "dataset_sha256": artifact["dataset_sha256"],
        "partition": "test",
        "stations": stations,
        "limitations": artifact["limitations"],
    }


def _metrics_for_labels(actual: np.ndarray, predicted: np.ndarray) -> dict[str, Any]:
    tp = int(np.sum((actual == 1) & (predicted == 1)))
    fp = int(np.sum((actual == 0) & (predicted == 1)))
    fn = int(np.sum((actual == 1) & (predicted == 0)))
    tn = int(np.sum((actual == 0) & (predicted == 0)))
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"rows": int(len(actual)), "precision": precision, "recall": recall, "f1": f1, "false_negatives": fn, "true_positives": tp, "false_positives": fp, "true_negatives": tn}
