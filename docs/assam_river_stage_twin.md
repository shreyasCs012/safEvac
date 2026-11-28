# Assam River-Stage Prediction Twin

**Implementation status: local research application slice implemented; not an operational warning service.**

## Scope and evidence

The Assam interface is separate from the Chalakudy rainfall/flood solver. It reads the locally staged Assam station-day CSV, a station geography registry derived from the supplied archive, and the existing chronological experiment report. It does not create inundation polygons or transfer station results to nearby land.

The 33 exact station codes in the model dataset match rows in both `station_coordinates.csv` and `cwc_gauge_list_assam.csv` by code and source name. All 33 coordinate pairs also fall inside the supplied Assam revenue-circle polygons. The registry preserves the two Matijuri codes independently. The package does not document the coordinate tables' geodetic datum/CRS or independently establish the authoritative upstream source. Accordingly the registry uses `cross_checked_plausible`, records that limitation, and does not label the points independently surveyed or verified. River associations are blank because the sources inspected do not establish them.

The map serves `assam_rc_2024-11.geojson` only as administrative context (the source declares CRS84); it is not a river network, catchment, or flood extent. Gauge markers represent station points. Selected-marker status is calculated from the selected station's latest archived daily maximum against its source warning/danger thresholds and is explicitly labeled historical. Other markers remain unknown until selected. No live condition counts or operational prediction are displayed.

## Backend capabilities

- `GET /api/assam/stations` and `GET /api/assam/stations/{station_code}` expose separate exact station identities, source-coordinate status, and river association only where known.
- `GET /api/assam/stations/{station_code}/history?date_from=YYYY-MM-DD&date_to=YYYY-MM-DD&limit=2000` returns ordered historical rows and source threshold fields.
- `GET /api/assam/model-info` reports the saved evaluation and limitations.
- `GET /api/assam/stations/{station_code}/prediction` returns an explicit unavailable response with a null issue time because no operational observation feed exists.
- `GET /api/assam/stations/{station_code}/backtest?target=target_above_warning_24h&date_from=...&date_to=...` evaluates the selected station within the fixed test partition only.
- `GET /api/assam/model-performance?target=...` reports precision, recall, F1, false negatives, and counts by exact station code on the same held-out test partition.
- `GET /api/assam/boundaries` serves the local administrative context GeoJSON when the supplied raw archive is present.

The model trainer is an explicit offline operation. It uses the existing ten numeric features, the train partition for fitting, and validation F1 for the classification cutoff. It writes four JSON weight artifacts under `research/assam_river_stage/inference_artifacts/`, separate from and without overwriting the original research metrics. Inference is a JSON linear-logistic calculation; no pickle/joblib deserialization is used. Backtests verify that the artifact's dataset SHA-256 matches the current local source before scoring.

```powershell
backend/.venv-flood/Scripts/python.exe -m ml.experiments.assam_river_stage.train_models `
  --input "data/historical/raw/New folder/assam_station_day_24h_48h (1).csv" `
  --output-dir "research/assam_river_stage/inference_artifacts"
```

Start the local API from the project root with:

```powershell
backend/.venv-flood/Scripts/python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

The browser client is under `frontend/` and uses the existing React, Cesium, and Recharts dependencies. It has tabs for overview, 3D map, station directory, prediction availability, historical backtest, and model performance. `typescript` was already declared in `devDependencies` and `tsc -b && vite build` was already the correct script; the initial `tsc` failure occurred because dependencies had not been installed and no lockfile existed. Installing the existing manifest dependencies generated `frontend/package-lock.json`; the first build then exposed a missing `Legend` import, which was corrected. The production build now passes. The local Vite server started, but the available browser tool could not connect to its localhost address, so visual rendering and interaction are not claimed as verified.

## Targets and interpretation

The four targets are warning and danger exceedance for D+1 and D+2. The audited source labels align to the next or second future **calendar date**, not guaranteed exact elapsed 24-hour or 48-hour forecasts. Historical predictions use only current and lagged input fields at each date; the future observation is used only as the evaluation outcome. Exact publication/availability time is unknown, so retrospective feature availability at an operational issue time is not proven. The supplied chronological test partition is not an event-held-out evaluation, and scores are not probability-calibrated.

The existing chronological held-out test comparison below uses the saved model and persistence CSVs without retraining or threshold adjustment. Model cutoffs were selected on validation data; the persistence baseline has no probability score, so its ROC-AUC and PR-AUC are unavailable.

| Target | Rows (positive) | Model accuracy / precision / recall / F1 | Model PR-AUC / ROC-AUC | Model TP/FP/FN/TN | Persistence accuracy / precision / recall / F1 | Persistence TP/FP/FN/TN |
|---|---:|---|---|---|---|---|
| Warning D+1 | 15,218 (1,118) | 0.9837 / 0.8863 / 0.8927 / 0.8895 | 0.9174 / 0.9867 | 998 / 128 / 120 / 13,972 | 0.9830 / 0.8887 / 0.8784 / 0.8835 | 982 / 123 / 136 / 13,977 |
| Danger D+1 | 15,218 (283) | 0.9896 / 0.7615 / 0.6431 / 0.6973 | 0.7221 / 0.9798 | 182 / 57 / 101 / 14,878 | 0.9894 / 0.7194 / 0.7067 / 0.7130 | 200 / 78 / 83 / 14,857 |
| Warning D+2 | 15,131 (1,118) | 0.9724 / 0.8149 / 0.8113 / 0.8131 | 0.8275 / 0.9725 | 907 / 206 / 211 / 13,807 | 0.9716 / 0.8158 / 0.7961 / 0.8058 | 890 / 201 / 228 / 13,812 |
| Danger D+2 | 15,131 (283) | 0.9821 / 0.5203 / 0.5442 / 0.5320 | 0.4638 / 0.9513 | 154 / 142 / 129 / 14,706 | 0.9822 / 0.5238 / 0.5053 / 0.5144 | 143 / 130 / 140 / 14,718 |

The trained model improves F1 over persistence on three targets, but performs worse on danger D+1. High accuracy must be interpreted alongside the low prevalence, especially for danger labels. Serialized model inference reproduces the saved experiment aggregates; that is inference consistency, not independent predictive validation. These remain Assam archive retrospective results only. There is no live forecast, Chalakudy model, rainfall-driven stage forecast, flood-depth/extent, or safety classification.

## Local data dependency

Raw archive contents remain ignored by Git. The station CSV, coordinate table, CWC station list, Assam polygons, and experiment source CSV must be staged using the separately documented safe archive workflow. If those local files are missing, the API returns missing-data errors or no artifact status rather than substituting fabricated values. The generated station registry and model JSON artifacts are small derived files retained with the implementation; their source hashes/provenance remain recorded in the archive and experiment reports.
