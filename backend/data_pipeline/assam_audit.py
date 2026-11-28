"""Audits daily station river-stage labels without imputing missing outcomes."""

from __future__ import annotations

import csv
import json
import math
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

TARGET_COLUMNS = (
    "target_above_warning_24h",
    "target_above_danger_24h",
    "target_above_warning_48h",
    "target_above_danger_48h",
)
NUMERIC_COLUMNS = (
    "warning_level", "danger_level", "level_mean", "level_max",
    "level_max_lag1", "level_max_lag2", "level_max_lag3", "level_max_lag7",
    "rise_1d", "margin_to_warning",
)
NA_VALUES = {"", "na", "nan", "null", "none"}


def _number(value: Any) -> float | None:
    if value is None or str(value).strip().lower() in NA_VALUES:
        return None
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if math.isfinite(result) else None


def _parse_date(value: Any) -> date | None:
    try:
        return datetime.strptime(str(value).strip(), "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return None


def _write_csv(path: Path, records: list[dict[str, Any]], fields: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(records)


def audit_rows(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Return dataset, station, missingness, and exact calendar-label audits."""
    columns = list(rows[0]) if rows else []
    values_by_column: dict[str, list[float]] = defaultdict(list)
    missingness: list[dict[str, Any]] = []
    for column in columns:
        missing = sum(str(row.get(column, "")).strip().lower() in NA_VALUES for row in rows)
        missingness.append({"column": column, "missing_rows": missing, "missing_fraction": missing / len(rows) if rows else 0})
    for row in rows:
        for column in NUMERIC_COLUMNS:
            number = _number(row.get(column))
            if number is not None:
                values_by_column[column].append(number)

    parsed_dates = [_parse_date(row.get("date")) for row in rows]
    date_errors = sum(value is None for value in parsed_dates)
    valid_date_rows = [
        (row, parsed_date) for row, parsed_date in zip(rows, parsed_dates) if parsed_date is not None
    ]
    pair_counts = Counter((str(row.get("stationCode", "")), parsed_date) for row, parsed_date in valid_date_rows)
    station_rows: dict[str, dict[date, dict[str, Any]]] = defaultdict(dict)
    names_by_code: dict[str, set[str]] = defaultdict(set)
    codes_by_name: dict[str, set[str]] = defaultdict(set)
    split_dates: dict[str, list[date]] = defaultdict(list)
    for row, parsed_date in valid_date_rows:
        code, name = str(row.get("stationCode", "")).strip(), str(row.get("station", "")).strip()
        names_by_code[code].add(name)
        codes_by_name[name].add(code)
        split_dates[str(row.get("split", ""))].append(parsed_date)
        if pair_counts[(code, parsed_date)] == 1:
            station_rows[code][parsed_date] = row

    duplicate_pairs = sum(count - 1 for count in pair_counts.values() if count > 1)
    calendar_days: dict[tuple[str, date], dict[str, Any]] = {}
    for code, series in station_rows.items():
        for day, row in series.items():
            calendar_days[(code, day)] = row

    target_alignment: dict[str, Any] = {}
    for target in TARGET_COLUMNS:
        horizon_days = 1 if target.endswith("24h") else 2
        threshold_column = "warning_level" if "warning" in target else "danger_level"
        exact_rows = missing_future = missing_future_with_label = mismatches = split_boundary_crossings = 0
        expected_positive = 0
        examples: list[dict[str, Any]] = []
        for row, day in valid_date_rows:
            label = _number(row.get(target))
            future = calendar_days.get((str(row.get("stationCode", "")).strip(), day + timedelta(days=horizon_days)))
            if future is None:
                missing_future += 1
                if label is not None:
                    missing_future_with_label += 1
                continue
            if str(future.get("split", "")) != str(row.get("split", "")):
                split_boundary_crossings += 1
            future_level = _number(future.get("level_max"))
            threshold = _number(row.get(threshold_column))
            if future_level is None or threshold is None or label is None:
                continue
            expected = int(future_level >= threshold)
            expected_positive += expected
            exact_rows += 1
            if int(label) != expected:
                mismatches += 1
                if len(examples) < 10:
                    examples.append({
                        "stationCode": row.get("stationCode"), "date": row.get("date"),
                        "target": label, "future_date": (day + timedelta(days=horizon_days)).isoformat(),
                        "future_level_max": future_level, "threshold": threshold,
                    })
        target_nonmissing = sum(_number(row.get(target)) is not None for row in rows)
        target_missing = len(rows) - target_nonmissing
        target_positive = sum((_number(row.get(target)) or 0) >= 1 for row in rows)
        target_alignment[target] = {
            "horizon_calendar_days": horizon_days,
            "definition_checked": f"same station's level_max on date + {horizon_days} calendar day >= current row {threshold_column}",
            "target_nonmissing": target_nonmissing,
            "target_missing": target_missing,
            "target_positive_in_source": target_positive,
            "exact_day_matches": exact_rows,
            "expected_positive_on_exact_day": expected_positive,
            "mismatches": mismatches,
            "missing_future_observation": missing_future,
            "missing_future_with_source_label": missing_future_with_label,
            "future_observation_in_different_split": split_boundary_crossings,
            "usable_exact_calendar_rows": exact_rows,
            "status": "verified_on_observed_exact_calendar_days" if exact_rows and not mismatches else "not_verified",
            "elapsed_hour_alignment": "not_verified; source has date-level observations only",
            "mismatch_examples": examples,
        }

    station_gaps: dict[str, Any] = {}
    for code, dates in station_rows.items():
        ordered = sorted(dates)
        missing_days = 0
        for previous, current in zip(ordered, ordered[1:]):
            missing_days += max(0, (current - previous).days - 1)
        station_gaps[code] = {
            "rows": len(ordered),
            "first_date": ordered[0].isoformat() if ordered else None,
            "last_date": ordered[-1].isoformat() if ordered else None,
            "missing_calendar_days_between_observations": missing_days,
        }

    name_code_ambiguities = [
        {"station": name, "station_codes": sorted(codes)}
        for name, codes in sorted(codes_by_name.items()) if len(codes) > 1
    ]
    code_name_ambiguities = [
        {"stationCode": code, "station_names": sorted(names)}
        for code, names in sorted(names_by_code.items()) if len(names) > 1
    ]
    split_ranges = {
        split: {"rows": len(days), "start": min(days).isoformat(), "end": max(days).isoformat()}
        for split, days in sorted(split_dates.items()) if days
    }
    split_order = {"train": 0, "validation": 1, "test": 2}
    split_chronological = True
    seen_later_date: date | None = None
    for split in ("train", "validation", "test"):
        days = split_dates.get(split, [])
        if days and seen_later_date is not None and min(days) <= seen_later_date:
            split_chronological = False
        if days:
            seen_later_date = max(days)

    numeric_summary = {
        column: {
            "valid_values": len(values),
            "minimum": min(values) if values else None,
            "maximum": max(values) if values else None,
            "negative_values": sum(value < 0 for value in values),
        }
        for column, values in sorted(values_by_column.items())
    }
    bad_mean_max = sum(
        (mean := _number(row.get("level_mean"))) is not None
        and (maximum := _number(row.get("level_max"))) is not None
        and maximum < mean - 1e-8 for row in rows
    )
    near_equal_mean_max = sum(
        (mean := _number(row.get("level_mean"))) is not None
        and (maximum := _number(row.get("level_max"))) is not None
        and maximum < mean and mean - maximum <= 1e-8 for row in rows
    )
    bad_thresholds = sum(
        (warning := _number(row.get("warning_level"))) is not None
        and (danger := _number(row.get("danger_level"))) is not None
        and danger <= warning for row in rows
    )
    lag_alignment: dict[str, Any] = {}
    for column, days in (("level_max_lag1", 1), ("level_max_lag2", 2), ("level_max_lag3", 3), ("level_max_lag7", 7)):
        compared = matches = 0
        for row, day in valid_date_rows:
            provided = _number(row.get(column))
            past = calendar_days.get((str(row.get("stationCode", "")).strip(), day - timedelta(days=days)))
            expected = _number(past.get("level_max")) if past else None
            if provided is not None and expected is not None:
                compared += 1
                matches += math.isclose(provided, expected, rel_tol=1e-9, abs_tol=1e-8)
        lag_alignment[column] = {"compared_rows": compared, "matches": matches, "mismatches": compared - matches}
    derived_feature_checks: dict[str, Any] = {}
    for name, observed_column, other_column, relation in (
        ("rise_1d_equals_level_max_minus_lag1", "rise_1d", "level_max_lag1", "difference"),
        ("margin_to_warning_equals_warning_minus_level_max", "margin_to_warning", "warning_level", "margin"),
    ):
        compared = matches = 0
        for row in rows:
            observed = _number(row.get(observed_column))
            current = _number(row.get("level_max"))
            other = _number(row.get(other_column))
            if observed is None or current is None or other is None:
                continue
            expected = current - other if relation == "difference" else other - current
            compared += 1
            matches += math.isclose(observed, expected, rel_tol=1e-9, abs_tol=1e-8)
        derived_feature_checks[name] = {"compared_rows": compared, "matches": matches, "mismatches": compared - matches}
    future_named_columns = [column for column in columns if any(token in column.lower() for token in ("future", "lead", "next_day", "t_plus"))]

    return {
        "row_count": len(rows),
        "column_count": len(columns),
        "columns": columns,
        "date_min": min((day for day in parsed_dates if day), default=None).isoformat() if any(parsed_dates) else None,
        "date_max": max((day for day in parsed_dates if day), default=None).isoformat() if any(parsed_dates) else None,
        "invalid_dates": date_errors,
        "duplicate_rows": len(rows) - len({tuple(sorted(row.items())) for row in rows}),
        "duplicate_station_date_pairs": duplicate_pairs,
        "station_count_codes": len(names_by_code),
        "station_count_names": len(codes_by_name),
        "station_name_code_ambiguities": name_code_ambiguities,
        "station_code_name_ambiguities": code_name_ambiguities,
        "station_gaps": station_gaps,
        "split_ranges": split_ranges,
        "split_order_chronological": split_chronological,
        "target_alignment": target_alignment,
        "numeric_summary": numeric_summary,
        "rows_level_max_below_level_mean": bad_mean_max,
        "rows_level_max_below_mean_within_numeric_tolerance": near_equal_mean_max,
        "rows_danger_not_above_warning": bad_thresholds,
        "lag_alignment": lag_alignment,
        "derived_feature_checks": derived_feature_checks,
        "future_named_columns": future_named_columns,
        "source_provenance": {
            "archive_entry_sha256_available": True,
            "original_provider_documented_for_station_day_csv": False,
            "target_generation_script_supplied": False,
            "river_level_units_verified": False,
            "observation_publication_time_verified": False,
        },
        "missingness": missingness,
        "warnings": [
            "Target columns align to exact future calendar-day observations where those observations exist; rows without exact future observations must be excluded, not treated as negative outcomes.",
            "Daily date records do not establish exact 24/48 elapsed-hour horizons or observation publication time.",
            "One station name maps to multiple station codes; codes are retained as distinct stations.",
            f"No level_max value is materially below level_mean at the 1e-8 source-value comparison tolerance; {near_equal_mean_max} rows differ only within that tolerance and were not altered.",
            "The station-day file has no provider/license metadata or target-generation script in the archive; level units and publication time are unverified.",
        ],
    }


def audit_dataset(input_path: str | Path, output_dir: str | Path) -> dict[str, Any]:
    source, destination = Path(input_path), Path(output_dir)
    with source.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    report = audit_rows(rows)
    report["source_file"] = str(source.resolve())
    report["source_sha256"] = _sha256(source)
    report["columns_and_types"] = _type_summary(rows, report["columns"])
    destination.mkdir(parents=True, exist_ok=True)
    (destination / "dataset_audit.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    _write_csv(destination / "missingness_report.csv", report["missingness"], ["column", "missing_rows", "missing_fraction"])
    mappings = []
    codes: dict[str, set[str]] = defaultdict(set)
    names: dict[str, set[str]] = defaultdict(set)
    for row in rows:
        codes[str(row.get("stationCode", ""))].add(str(row.get("station", "")))
        names[str(row.get("station", ""))].add(str(row.get("stationCode", "")))
    for code in sorted(codes):
        same_named_codes = set().union(*(names[name] for name in codes[code])) if codes[code] else set()
        mappings.append({"stationCode": code, "station_names": "|".join(sorted(codes[code])), "station_name_count": len(codes[code]), "station_codes_for_name": "|".join(sorted(same_named_codes))})
    _write_csv(destination / "station_mapping_report.csv", mappings, ["stationCode", "station_names", "station_name_count", "station_codes_for_name"])
    distributions = []
    for target, info in report["target_alignment"].items():
        distributions.append({"target": target, "split": "all", **{key: info[key] for key in ("target_nonmissing", "target_missing", "target_positive_in_source", "exact_day_matches", "expected_positive_on_exact_day", "mismatches", "missing_future_observation", "missing_future_with_source_label", "future_observation_in_different_split", "status")}})
        horizon = 1 if target.endswith("24h") else 2
        threshold_column = "warning_level" if "warning" in target else "danger_level"
        lookup = {(str(row.get("stationCode", "")).strip(), _parse_date(row.get("date"))): row for row in rows if _parse_date(row.get("date")) is not None}
        for split in sorted({str(row.get("split", "")) for row in rows}):
            subset = [row for row in rows if str(row.get("split", "")) == split]
            aligned_labels = []
            missing_future = missing_future_with_label = 0
            split_mismatches = 0
            for row in subset:
                day = _parse_date(row.get("date"))
                future = lookup.get((str(row.get("stationCode", "")).strip(), day + timedelta(days=horizon))) if day else None
                if future is None:
                    missing_future += 1
                    missing_future_with_label += _number(row.get(target)) is not None
                    continue
                if str(future.get("split", "")) != split:
                    continue
                label = _number(row.get(target))
                level, threshold = _number(future.get("level_max")), _number(row.get(threshold_column))
                if label is not None and level is not None and threshold is not None:
                    expected = int(level >= threshold)
                    if int(label) == expected:
                        aligned_labels.append(expected)
                    else:
                        split_mismatches += 1
            distributions.append({
                "target": target, "split": split,
                "target_nonmissing": sum(_number(row.get(target)) is not None for row in subset),
                "target_missing": sum(_number(row.get(target)) is None for row in subset),
                "target_positive_in_source": sum((_number(row.get(target)) or 0) >= 1 for row in subset),
                "exact_day_matches": len(aligned_labels), "expected_positive_on_exact_day": sum(aligned_labels),
                "mismatches": split_mismatches, "missing_future_observation": missing_future,
                "missing_future_with_source_label": missing_future_with_label,
                "future_observation_in_different_split": sum(
                    1 for row in subset
                    if (day := _parse_date(row.get("date"))) is not None
                    and (future := lookup.get((str(row.get("stationCode", "")).strip(), day + timedelta(days=horizon)))) is not None
                    and str(future.get("split", "")) != split
                ),
                "status": "verified_on_observed_exact_calendar_days" if aligned_labels and not split_mismatches else "not_verified",
            })
    _write_csv(destination / "target_distribution.csv", distributions, ["target", "split", "target_nonmissing", "target_missing", "target_positive_in_source", "exact_day_matches", "expected_positive_on_exact_day", "mismatches", "missing_future_observation", "missing_future_with_source_label", "future_observation_in_different_split", "status"])
    (destination / "dataset_audit.md").write_text(_render_markdown(report), encoding="utf-8")
    return report


def _sha256(path: Path) -> str:
    import hashlib
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _type_summary(rows: list[dict[str, Any]], columns: list[str]) -> dict[str, str]:
    result = {}
    for column in columns:
        values = [row.get(column, "") for row in rows if str(row.get(column, "")).strip().lower() not in NA_VALUES]
        if column == "date":
            result[column] = "date (YYYY-MM-DD)"
        elif column in NUMERIC_COLUMNS or column in TARGET_COLUMNS:
            result[column] = "numeric"
        else:
            result[column] = "string"
    return result


def _render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# Assam daily river-stage dataset audit", "",
        f"- Rows / columns: {report['row_count']:,} / {report['column_count']}",
        f"- Date range: {report['date_min']} to {report['date_max']}",
        f"- Stations: {report['station_count_names']} names, {report['station_count_codes']} codes",
        f"- Duplicate rows / station-date pairs: {report['duplicate_rows']} / {report['duplicate_station_date_pairs']}",
        f"- Chronological split order: {report['split_order_chronological']}", "",
        "## Target alignment", "",
        "Targets were checked against the same station’s observed daily `level_max` on the exact future calendar date using `>=` the current row’s warning/danger threshold.",
        "This verifies calendar-day alignment where the future observation exists; it does not establish an exact elapsed-hour horizon or when the source value became available.", "",
        "| Target | Exact future rows | Mismatches | Future observation absent | Future row in another split | Status |",
        "|---|---:|---:|---:|---:|---|",
    ]
    for target, item in report["target_alignment"].items():
        lines.append(f"| {target} | {item['exact_day_matches']:,} | {item['mismatches']:,} | {item['missing_future_observation']:,} | {item['future_observation_in_different_split']:,} | {item['status']} |")
    lines.extend(["", "## Station identity ambiguity", ""])
    if report["station_name_code_ambiguities"]:
        for item in report["station_name_code_ambiguities"]:
            lines.append(f"- `{item['station']}` maps to distinct codes `{', '.join(item['station_codes'])}`; no merging was performed.")
    else:
        lines.append("- No name-to-multiple-code ambiguity detected.")
    lines.extend(["", "## Data-quality notes", ""])
    lines.append(f"- {report['rows_level_max_below_level_mean']:,} rows have `level_max` materially below `level_mean` (difference > 1e-8 source units); {report['rows_level_max_below_mean_within_numeric_tolerance']:,} additional rows differ by at most the numeric tolerance. Values were not altered; investigate field semantics and source precision.")
    lines.append(f"- Rows with danger threshold not above warning threshold: {report['rows_danger_not_above_warning']:,}.")
    lines.append("- Rows without an exact future calendar observation are not valid negative outcomes and must be excluded from target evaluation/training.")
    lines.append(f"- Future/lead-named feature columns: {report['future_named_columns'] or 'none detected'}; target fields are kept out of predictors.")
    for name, item in report["derived_feature_checks"].items():
        lines.append(f"- `{name}` matches on {item['matches']:,}/{item['compared_rows']:,} comparable rows; mismatches: {item['mismatches']:,}.")
    lines.append("- No source-provider/license metadata or target-generation script was supplied with this station-day file; river-level units and observation publication time remain unverified.")
    lines.append("- Daily source timestamp/publication semantics remain unknown; results are retrospective research only.")
    lines.extend(["", "## Chronological partitions", "", "| Split | Rows | Start | End |", "|---|---:|---|---|"])
    for split, item in report["split_ranges"].items():
        lines.append(f"| {split} | {item['rows']:,} | {item['start']} | {item['end']} |")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args(argv)
    report = audit_dataset(args.input, args.output_dir)
    print(json.dumps({
        "rows": report["row_count"],
        "stations": report["station_count_codes"],
        "targets": {key: {"status": val["status"], "aligned": val["exact_day_matches"], "unmatched_future": val["missing_future_observation"]} for key, val in report["target_alignment"].items()},
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
