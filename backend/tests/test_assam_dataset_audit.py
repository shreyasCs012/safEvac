from data_pipeline.assam_audit import audit_rows
from ml.experiments.assam_river_stage.assam_experiment import FEATURE_COLUMNS, build_aligned_examples


def _row(day, station_code, level, target24, target48):
    return {
        "date": f"2020-01-0{day}",
        "stationCode": station_code,
        "station": station_code,
        "warning_level": "10",
        "danger_level": "12",
        "level_mean": str(level),
        "level_max": str(level),
        "level_max_lag1": "NA",
        "level_max_lag2": "NA",
        "level_max_lag3": "NA",
        "level_max_lag7": "NA",
        "rise_1d": "NA",
        "margin_to_warning": str(10 - level),
        "target_above_warning_24h": str(target24),
        "target_above_warning_48h": str(target48),
        "target_above_danger_24h": "0",
        "target_above_danger_48h": "0",
        "split": "train",
    }


def test_target_alignment_uses_same_station_and_exact_future_calendar_day():
    rows = [
        _row(1, "A", 8, 1, 0),
        _row(2, "A", 10, 0, 0),
        _row(3, "A", 9, 0, 0),
        _row(1, "B", 5, 0, 0),
        _row(2, "B", 6, 0, 0),
        _row(3, "B", 7, 0, 0),
    ]

    audit = audit_rows(rows)

    assert audit["target_alignment"]["target_above_warning_24h"]["exact_day_matches"] == 4
    assert audit["target_alignment"]["target_above_warning_24h"]["mismatches"] == 0
    assert audit["target_alignment"]["target_above_warning_48h"]["exact_day_matches"] == 2


def test_missing_future_calendar_day_is_unaligned_not_a_negative_label():
    rows = [
        _row(1, "A", 8, 0, 0),
        _row(3, "A", 12, 1, 0),
        _row(4, "A", 13, 0, 0),
    ]

    audit = audit_rows(rows)
    target = audit["target_alignment"]["target_above_warning_24h"]

    assert target["missing_future_observation"] == 2
    assert target["usable_exact_calendar_rows"] == 1
    assert target["mismatches"] == 0


def test_station_name_mapping_does_not_merge_station_codes():
    rows = [
        _row(1, "A", 1, 0, 0),
        _row(2, "A", 1, 0, 0),
        {**_row(1, "B", 1, 0, 0), "station": "Shared name"},
        {**_row(2, "B", 1, 0, 0), "station": "Shared name"},
        {**_row(1, "C", 1, 0, 0), "station": "Shared name"},
        {**_row(2, "C", 1, 0, 0), "station": "Shared name"},
    ]

    audit = audit_rows(rows)

    mapping = audit["station_name_code_ambiguities"]
    assert mapping == [{"station": "Shared name", "station_codes": ["B", "C"]}]


def test_float_rounding_does_not_create_false_level_order_anomaly():
    rows = [_row(1, "A", 10, 0, 0)]
    rows[0]["level_mean"] = "10.00000000000001"
    rows[0]["level_max"] = "10"

    audit = audit_rows(rows)

    assert audit["rows_level_max_below_level_mean"] == 0
    assert audit["rows_level_max_below_mean_within_numeric_tolerance"] == 1


def test_experiment_uses_only_exact_future_observations_and_no_target_features():
    rows = [
        _row(1, "A", 8, 1, 0),
        _row(2, "A", 10, 0, 0),
        _row(3, "A", 9, 0, 0),
        _row(1, "B", 8, 0, 0),
        _row(3, "B", 8, 0, 0),
    ]
    for row in rows:
        row["split"] = "test"

    aligned = build_aligned_examples(rows, "target_above_warning_24h")

    assert aligned["usable_rows"] == 2
    assert aligned["missing_future_observation"] == 3
    assert all("target" not in field for field in FEATURE_COLUMNS)
    assert [item["label"] for item in aligned["examples"]] == [1, 0]


def test_experiment_excludes_future_outcome_from_later_split():
    rows = [
        _row(1, "A", 8, 1, 0),
        _row(2, "A", 10, 0, 0),
    ]
    rows[0]["split"] = "train"
    rows[1]["split"] = "validation"

    aligned = build_aligned_examples(rows, "target_above_warning_24h")

    assert aligned["usable_rows"] == 0
    assert aligned["future_observation_in_different_split_excluded"] == 1
