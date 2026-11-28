# Assam daily river-stage classification experiment

- Data rows inspected: 91,623
- Engine: independent from the Chalakudy flood solver and API.
- Model: standardized logistic regression with median imputation, balanced classes, and a threshold selected by validation F1.
- Split: supplied chronological train/validation/test periods; no random row split.
- Feature list: warning_level, danger_level, level_mean, level_max, level_max_lag1, level_max_lag2, level_max_lag3, level_max_lag7, rise_1d, margin_to_warning
- Target fields, station ID, station name, date and split are excluded from predictors.

## Label interpretation

24h labels match the same station’s next-calendar-day daily maximum; 48h labels match the second future calendar day’s daily maximum. These are daily calendar offsets, not proven exact 24/48 elapsed-hour windows. Rows without that exact future observation or whose outcome falls in a different chronological split are excluded; source zeros are not treated as proof of no exceedance.
The provided source targets match the recomputed threshold labels on every exact future observation. The threshold comparison is `>=`.

## Test results

| Target | Logistic F1 | Precision | Recall | AP | Persistence F1 | Persistence recall | rows |
|---|---:|---:|---:|---:|---:|---:|---:|
| target_above_warning_24h | 0.889 | 0.886 | 0.893 | 0.917 | 0.883 | 0.878 | 15,218 |
| target_above_danger_24h | 0.697 | 0.762 | 0.643 | 0.722 | 0.713 | 0.707 | 15,218 |
| target_above_warning_48h | 0.813 | 0.815 | 0.811 | 0.828 | 0.806 | 0.796 | 15,131 |
| target_above_danger_48h | 0.532 | 0.520 | 0.544 | 0.464 | 0.514 | 0.505 | 15,131 |

## Limitations

- Daily record publication/availability time is unknown, so features cannot be proven available at a live forecast issue time.
- The data are one Assam station network; results do not generalize to Chalakudy and are not integrated into the main system.
- The supplied archive does not identify this station-day file's provider, redistribution license, or river-level units.
- Chronological partitions are not documented event-level holdouts; flood episodes may span adjacent partitions.
- Model probabilities are not calibrated, and no operational warning threshold was approved.
- This is a retrospective experiment, not an operational forecast or independently verified flood-impact model.
