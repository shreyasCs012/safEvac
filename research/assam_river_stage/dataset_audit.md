# Assam daily river-stage dataset audit

- Rows / columns: 91,623 / 18
- Date range: 2016-01-01 to 2024-05-30
- Stations: 32 names, 33 codes
- Duplicate rows / station-date pairs: 0 / 0
- Chronological split order: True

## Target alignment

Targets were checked against the same station’s observed daily `level_max` on the exact future calendar date using `>=` the current row’s warning/danger threshold.
This verifies calendar-day alignment where the future observation exists; it does not establish an exact elapsed-hour horizon or when the source value became available.

| Target | Exact future rows | Mismatches | Future observation absent | Future row in another split | Status |
|---|---:|---:|---:|---:|---|
| target_above_warning_24h | 91,060 | 0 | 563 | 0 | verified_on_observed_exact_calendar_days |
| target_above_danger_24h | 91,060 | 0 | 563 | 0 | verified_on_observed_exact_calendar_days |
| target_above_warning_48h | 90,529 | 0 | 1,094 | 0 | verified_on_observed_exact_calendar_days |
| target_above_danger_48h | 90,529 | 0 | 1,094 | 0 | verified_on_observed_exact_calendar_days |

## Station identity ambiguity

- `Matijuri` maps to distinct codes `01-11-01-002, 015-MBDGHY`; no merging was performed.

## Data-quality notes

- 0 rows have `level_max` materially below `level_mean` (difference > 1e-8 source units); 1,641 additional rows differ by at most the numeric tolerance. Values were not altered; investigate field semantics and source precision.
- Rows with danger threshold not above warning threshold: 0.
- Rows without an exact future calendar observation are not valid negative outcomes and must be excluded from target evaluation/training.
- Future/lead-named feature columns: none detected; target fields are kept out of predictors.
- `rise_1d_equals_level_max_minus_lag1` matches on 91,122/91,122 comparable rows; mismatches: 0.
- `margin_to_warning_equals_warning_minus_level_max` matches on 91,623/91,623 comparable rows; mismatches: 0.
- No source-provider/license metadata or target-generation script was supplied with this station-day file; river-level units and observation publication time remain unverified.
- Daily source timestamp/publication semantics remain unknown; results are retrospective research only.

## Chronological partitions

| Split | Rows | Start | End |
|---|---:|---|---|
| test | 15,306 | 2023-01-01 | 2024-05-30 |
| train | 64,768 | 2016-01-01 | 2021-12-29 |
| validation | 11,549 | 2022-01-01 | 2022-12-29 |
