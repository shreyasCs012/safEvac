# Assam Model Features and Scenario Lab

**Status:** implemented locally; API and backend tests pass. The React build passes. Browser rendering has not been visually verified in this execution environment.

## Model feature inventory

The four saved Assam station-day artifacts use the following ordered numeric input vector:

1. `warning_level`
2. `danger_level`
3. `level_mean`
4. `level_max`
5. `level_max_lag1`
6. `level_max_lag2`
7. `level_max_lag3`
8. `level_max_lag7`
9. `rise_1d`
10. `margin_to_warning`

The API route `GET /api/assam/models/features` supplies this ordered inventory, available source semantics, preprocessing description, and the inference limitation. Source data does not document the level units or vertical datum. The source also does not document exact formulas/construction rules for the precomputed lag, rise, and margin fields. Coefficients stored in the logistic artifacts are not presented as feature importance; no validated feature-importance analysis exists.

Artifacts apply median imputation, missingness indicators for `level_max_lag1`, `level_max_lag2`, `level_max_lag3`, `level_max_lag7`, and `rise_1d`, then standardization and balanced logistic regression. The supplied chronological train partition is used for fitting, validation for decision-threshold selection, and the frozen chronological test partition for evaluation. Targets are the same station's daily maximum reaching the current row's warning/danger threshold on the next (D+1) or second future (D+2) calendar date; the names do not promise exact 24/48-hour elapsed-time lead.

The Scenario Lab does **not** call model inference. A timestamped `water_level` cannot produce the training-time daily mean, daily maximum, lags, rise, and margin using documented rules. Rainfall and discharge are not model features.

## CSV contract

Download the template from the Scenario Lab or `GET /api/assam/scenarios/template`. Required columns:

| Field | Rule |
|---|---|
| `station_code` | Exact code in the local station registry; identities are not merged. |
| `observed_at` | ISO-8601 datetime including an explicit timezone; response normalizes it to UTC. |
| `water_level` | Finite numeric value. |
| `water_level_unit` | `m`, `cm`, `mm`, or `ft`; common meter/foot aliases are accepted. `source_scale_unverified` is allowed only for clearly labeled synthetic demonstration CSV rows. |
| `source` | Required provenance label supplied by the uploader. |
| `quality_flag` | One of `good`, `suspect`, `invalid`, `unknown`. |

Optional `rainfall` must be accompanied by `rainfall_unit` (`mm`, `cm`, `m`, or inch aliases). Optional `discharge` must be accompanied by `discharge_unit` (`m3/s`, `m^3/s`, `cms`, `cfs`, `ft3/s`, or `ft^3/s`). These columns are retained as contextual inputs only; they do not activate model inference or status derivation.

`POST /api/assam/scenarios/validate` accepts the CSV body as `text/csv`. Missing/duplicate headers return HTTP 422. Each data row is returned with its original row number, parse errors, warnings, normalized timestamp, status, and a null model probability. Unknown station codes, naive timestamps, unsupported units, non-finite values, missing required fields, and unsupported quality flags are reported per row. Invalid rows are not silently discarded.

### Status and safety semantics

- Structurally invalid rows receive `invalid` and list validation errors.
- Structurally valid uploaded rows remain `unknown`. This is deliberate: archived threshold units, datum, provenance, and current validity are not documented, so the backend makes no water-level-to-threshold comparison and no unit conversion.
- Rows more than 24 hours old relative to validation time receive a preliminary freshness warning. Stale rows are not labeled normal.
- `GET /api/assam/scenarios/examples/normal` and `/emergency` return one-row synthetic demonstrations. These compare a generated value numerically with the latest archived threshold row for the exact station code, under an explicitly unverified same-scale assumption. The response includes a warning and no model probability. It is a UI demonstration only, not an observation, alert, or validated classification.
- Downloadable examples are served at `GET /api/assam/scenarios/examples/normal.csv` and `/emergency.csv`. Their `source_scale_unverified` sentinel keeps them distinct from physical measurements. Uploading them runs CSV validation and leaves status unknown; use the “Load … demo” controls to inspect the direct synthetic threshold comparison.
- Scenario history is in-memory in the browser only and is cleared by Reset Lab. It is not persisted to MongoDB.
- The Scenario Lab map is station/admin context only. It does not infer an affected area, river connection, or inundation footprint. Map point coloring remains based on the selected station's latest archived row, not the scenario being reviewed.

## Local use

Start the existing FastAPI and Vite development servers using the project instructions. Select **Model Features** to inspect the actual input vector and saved model handling. Select **Scenario Lab** to download a template or demo CSV, load the clearly labeled normal/emergency synthetic cards, upload and validate a CSV, review row-level errors/status, inspect station context, and clear the in-memory history.

## Verification and limits

- `backend/.venv-flood/Scripts/python.exe -m pytest tests/test_assam_scenario_lab.py -q`: **6 passed**.
- Backend regression tests excluding `tests/test_mongodb_lifecycle.py` and `tests/test_simulation_runs_api.py`: **64 passed, 11 subtests passed**. Those two existing files use AnyIO/TestClient and cannot start an asyncio Windows socket pair in the restricted execution environment here; their tests were not reported as passing.
- `npm run build` in `frontend/`: passed. Vite reports its existing ~4.9 MB main bundle advisory.
- No visual browser verification was performed. A local browser/API smoke test could not be established from this restricted runner.
- No observations were added, no model was retrained, and no Chalakudy simulation/solver or station registry was modified.
