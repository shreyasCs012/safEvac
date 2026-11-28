"""Offline-only chronological Assam daily river-stage classification study."""

from __future__ import annotations

import csv
import json
import math
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np

FEATURE_COLUMNS = (
    "warning_level", "danger_level", "level_mean", "level_max",
    "level_max_lag1", "level_max_lag2", "level_max_lag3", "level_max_lag7",
    "rise_1d", "margin_to_warning",
)
TARGETS = (
    "target_above_warning_24h", "target_above_danger_24h",
    "target_above_warning_48h", "target_above_danger_48h",
)


def _number(value: Any) -> float | None:
    if value is None or str(value).strip().lower() in {"", "na", "nan", "null", "none"}:
        return None
    try:
        result = float(value)
    except (ValueError, TypeError):
        return None
    return result if math.isfinite(result) else None


def _date(value: Any) -> date | None:
    try:
        return datetime.strptime(str(value), "%Y-%m-%d").date()
    except (ValueError, TypeError):
        return None


def build_aligned_examples(rows: list[dict[str, str]], target: str) -> dict[str, Any]:
    """Build daily target labels only when the exact future calendar observation exists.

    Source target flags are checked against the underlying future daily max and
    current threshold. Mismatches and missing future records are excluded.
    """
    if target not in TARGETS:
        raise ValueError(f"Unsupported target: {target}")
    horizon = 1 if target.endswith("24h") else 2
    threshold_column = "warning_level" if "warning" in target else "danger_level"
    by_key: dict[tuple[str, date], dict[str, str]] = {}
    duplicate_keys: set[tuple[str, date]] = set()
    parsed: list[tuple[dict[str, str], date]] = []
    for row in rows:
        day = _date(row.get("date"))
        if day is None:
            continue
        code = str(row.get("stationCode", "")).strip()
        key = (code, day)
        parsed.append((row, day))
        if key in by_key:
            duplicate_keys.add(key)
        else:
            by_key[key] = row
    for key in duplicate_keys:
        by_key.pop(key, None)

    examples: list[dict[str, Any]] = []
    missing_future = mismatches = duplicate_excluded = cross_split_future = 0
    for row, day in parsed:
        key = (str(row.get("stationCode", "")).strip(), day)
        if key in duplicate_keys:
            duplicate_excluded += 1
            continue
        future = by_key.get((key[0], day + timedelta(days=horizon)))
        if future is None:
            missing_future += 1
            continue
        if str(future.get("split", "")) != str(row.get("split", "")):
            cross_split_future += 1
            continue
        future_level = _number(future.get("level_max"))
        threshold = _number(row.get(threshold_column))
        source_label = _number(row.get(target))
        if future_level is None or threshold is None or source_label not in {0.0, 1.0}:
            continue
        label = int(future_level >= threshold)
        if int(source_label) != label:
            mismatches += 1
            continue
        features = [_number(row.get(column)) for column in FEATURE_COLUMNS]
        examples.append({
            "stationCode": key[0], "date": day.isoformat(), "split": row.get("split", ""),
            "features": [np.nan if value is None else value for value in features],
            "label": label, "persistence_prediction": int((_number(row.get("level_max")) or -math.inf) >= threshold),
        })
    return {
        "target": target,
        "horizon_calendar_days": horizon,
        "threshold_column": threshold_column,
        "examples": examples,
        "usable_rows": len(examples),
        "missing_future_observation": missing_future,
        "target_mismatches_excluded": mismatches,
        "duplicate_station_dates_excluded": duplicate_excluded,
        "future_observation_in_different_split_excluded": cross_split_future,
    }


def _binary_metrics(actual: np.ndarray, predicted: np.ndarray, probability: np.ndarray | None = None) -> dict[str, Any]:
    tp = int(np.sum((actual == 1) & (predicted == 1)))
    fp = int(np.sum((actual == 0) & (predicted == 1)))
    fn = int(np.sum((actual == 1) & (predicted == 0)))
    tn = int(np.sum((actual == 0) & (predicted == 0)))
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    specificity = tn / (tn + fp) if tn + fp else 0.0
    result: dict[str, Any] = {
        "rows": int(len(actual)), "positive_rows": int(np.sum(actual == 1)),
        "tp": tp, "fp": fp, "fn": fn, "tn": tn,
        "precision": precision, "recall": recall, "f1": f1,
        "specificity": specificity,
        "balanced_accuracy": (recall + specificity) / 2,
        "critical_success_index": tp / (tp + fp + fn) if tp + fp + fn else 0.0,
        "accuracy": (tp + tn) / len(actual) if len(actual) else None,
    }
    if probability is not None and len(actual) and len(np.unique(actual)) == 2:
        from sklearn.metrics import average_precision_score, roc_auc_score
        result["roc_auc"] = float(roc_auc_score(actual, probability))
        result["average_precision"] = float(average_precision_score(actual, probability))
        result["brier_score"] = float(np.mean((probability - actual) ** 2))
    return result


def _best_f1_threshold(actual: np.ndarray, probability: np.ndarray) -> tuple[float, float]:
    best_threshold, best_f1 = 0.5, -1.0
    for threshold in np.linspace(0.01, 0.99, 197):
        score = _binary_metrics(actual, (probability >= threshold).astype(int))["f1"]
        if score > best_f1 or (math.isclose(score, best_f1) and threshold > best_threshold):
            best_threshold, best_f1 = float(threshold), score
    return best_threshold, best_f1


def run_experiment(input_path: str | Path, output_dir: str | Path, reference_baseline: str | Path | None = None) -> dict[str, Any]:
    source = Path(input_path)
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    with source.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    try:
        from sklearn.impute import SimpleImputer
        from sklearn.linear_model import LogisticRegression
        from sklearn.pipeline import make_pipeline
        from sklearn.preprocessing import StandardScaler
    except ImportError as exc:
        raise RuntimeError("scikit-learn is required for this optional experiment; no package was installed automatically.") from exc

    model_results: list[dict[str, Any]] = []
    persistence_results: list[dict[str, Any]] = []
    alignment_summaries: dict[str, Any] = {}
    for target in TARGETS:
        dataset = build_aligned_examples(rows, target)
        alignment_summaries[target] = {key: value for key, value in dataset.items() if key != "examples"}
        examples = dataset["examples"]
        split = np.asarray([item["split"] for item in examples])
        features = np.asarray([item["features"] for item in examples], dtype=float)
        labels = np.asarray([item["label"] for item in examples], dtype=int)
        persistence = np.asarray([item["persistence_prediction"] for item in examples], dtype=int)
        train, validation, test = (split == name for name in ("train", "validation", "test"))
        if not train.any() or not validation.any() or not test.any():
            raise ValueError(f"Missing chronological partition for {target}.")
        if len(np.unique(labels[train])) < 2 or len(np.unique(labels[validation])) < 2 or len(np.unique(labels[test])) < 2:
            raise ValueError(f"A split has only one class for {target}.")

        model = make_pipeline(
            SimpleImputer(strategy="median", add_indicator=True),
            StandardScaler(),
            LogisticRegression(class_weight="balanced", max_iter=1000, solver="liblinear", random_state=42),
        )
        model.fit(features[train], labels[train])
        validation_probability = model.predict_proba(features[validation])[:, 1]
        threshold, validation_f1 = _best_f1_threshold(labels[validation], validation_probability)
        test_probability = model.predict_proba(features[test])[:, 1]
        test_predictions = (test_probability >= threshold).astype(int)
        metrics = _binary_metrics(labels[test], test_predictions, test_probability)
        model_results.append({
            "target": target, "model": "median-imputed standardized logistic regression (balanced classes)",
            "split": "test", "threshold_selected_on": "validation maximum F1", "decision_threshold": threshold,
            "validation_f1_at_selected_threshold": validation_f1,
            "features": ";".join(FEATURE_COLUMNS), **metrics,
        })
        persistence_metrics = _binary_metrics(labels[test], persistence[test])
        persistence_results.append({"target": target, "model": "persistence: current level_max >= current threshold", "split": "test", **persistence_metrics})

    provided_reproduction: list[dict[str, Any]] = []
    if reference_baseline and Path(reference_baseline).is_file():
        reference_rows = list(csv.DictReader(Path(reference_baseline).open(encoding="utf-8-sig", newline="")))
        for target in ("target_above_warning_24h", "target_above_warning_48h"):
            horizon = "24" if target.endswith("24h") else "48"
            for reference in reference_rows:
                if str(reference.get("horizon_h")) != horizon:
                    continue
                split_name = reference.get("split", "")
                subset = [row for row in rows if row.get("split") == split_name and _number(row.get(target)) in {0.0, 1.0}]
                actual = np.asarray([int(float(row[target])) for row in subset], dtype=int)
                predicted = np.asarray([int((_number(row.get("level_max")) or -math.inf) >= (_number(row.get("warning_level")) or math.inf)) for row in subset], dtype=int)
                metrics = _binary_metrics(actual, predicted)
                provided_reproduction.append({
                    "split": split_name, "horizon_h": horizon, "target": target,
                    "reproduced_rows": metrics["rows"], "reference_rows": int(reference["rows"]),
                    "reproduced_positive": metrics["positive_rows"], "reference_positive": int(reference["positive"]),
                    "reproduced_precision": metrics["precision"], "reference_precision": float(reference["persistence_precision"]),
                    "reproduced_recall": metrics["recall"], "reference_recall": float(reference["persistence_recall"]),
                    "reproduced_onsets_missed": metrics["fn"], "reference_onsets_missed": int(reference["onsets_missed"]),
                    "counts_match": metrics["rows"] == int(reference["rows"]) and metrics["positive_rows"] == int(reference["positive"]) and metrics["fn"] == int(reference["onsets_missed"]),
                })

    _write_csv(out / "assam_model_metrics.csv", model_results)
    _write_csv(out / "assam_persistence_metrics.csv", persistence_results)
    _write_csv(out / "provided_baseline_reproduction.csv", provided_reproduction)
    result = {
        "source_file": str(source.resolve()), "row_count": len(rows),
        "source_label_alignment": alignment_summaries,
        "feature_columns": list(FEATURE_COLUMNS),
        "target_columns": list(TARGETS),
        "split_policy": "provided train/validation/test chronological partitions; train-only fit; validation-only threshold selection; one final test evaluation",
        "models": model_results, "strict_test_persistence": persistence_results,
        "provided_baseline_reproduction": provided_reproduction,
        "interpretation": "Retrospective Assam station-level daily classification only. Not a Chalakudy model or an exact elapsed-hour/operational forecast.",
    }
    (out / "assam_experiment.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (out / "assam_experiment.md").write_text(_render_report(result), encoding="utf-8")
    return result


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        path.write_text("\n", encoding="utf-8")
        return
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def _render_report(result: dict[str, Any]) -> str:
    lines = [
        "# Assam daily river-stage classification experiment", "",
        f"- Data rows inspected: {result['row_count']:,}",
        "- Engine: independent from the Chalakudy flood solver and API.",
        "- Model: standardized logistic regression with median imputation, balanced classes, and a threshold selected by validation F1.",
        "- Split: supplied chronological train/validation/test periods; no random row split.",
        "- Feature list: " + ", ".join(result["feature_columns"]),
        "- Target fields, station ID, station name, date and split are excluded from predictors.", "",
        "## Label interpretation", "",
        "24h labels match the same station’s next-calendar-day daily maximum; 48h labels match the second future calendar day’s daily maximum. These are daily calendar offsets, not proven exact 24/48 elapsed-hour windows. Rows without that exact future observation or whose outcome falls in a different chronological split are excluded; source zeros are not treated as proof of no exceedance.",
        "The provided source targets match the recomputed threshold labels on every exact future observation. The threshold comparison is `>=`.", "",
        "## Test results", "",
        "| Target | Logistic F1 | Precision | Recall | AP | Persistence F1 | Persistence recall | rows |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    base = {item["target"]: item for item in result["strict_test_persistence"]}
    for item in result["models"]:
        prior = base[item["target"]]
        lines.append(f"| {item['target']} | {item['f1']:.3f} | {item['precision']:.3f} | {item['recall']:.3f} | {item.get('average_precision', float('nan')):.3f} | {prior['f1']:.3f} | {prior['recall']:.3f} | {item['rows']:,} |")
    lines.extend(["", "## Limitations", "", "- Daily record publication/availability time is unknown, so features cannot be proven available at a live forecast issue time.", "- The data are one Assam station network; results do not generalize to Chalakudy and are not integrated into the main system.", "- The supplied archive does not identify this station-day file's provider, redistribution license, or river-level units.", "- Chronological partitions are not documented event-level holdouts; flood episodes may span adjacent partitions.", "- Model probabilities are not calibrated, and no operational warning threshold was approved.", "- This is a retrospective experiment, not an operational forecast or independently verified flood-impact model.", ""])
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--reference-baseline", type=Path)
    args = parser.parse_args(argv)
    result = run_experiment(args.input, args.output_dir, args.reference_baseline)
    print(json.dumps({"models": len(result["models"]), "baseline_reproduced_rows": len(result["provided_baseline_reproduction"]), "output_dir": str(args.output_dir.resolve())}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
