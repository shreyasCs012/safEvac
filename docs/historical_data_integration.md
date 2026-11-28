# Historical data ingestion and Assam station experiment

**Status as of 2026-11-27:** local archive ingestion, Chalakudy inventory/quality reporting, and an independent Assam daily river-stage experiment are implemented. No real Chalakudy flood simulation, model calibration, or model integration was performed.

## Reproduce the workflow

The supplied ZIP remains outside the repository at the user-provided Downloads path. Use the archive path available on your machine:

```powershell
backend/.venv-flood/Scripts/python.exe backend/data_pipeline/ingest_archive.py `
  --archive "C:\path\to\New folder.zip" `
  --output data/historical/raw `
  --manifest data/historical/manifests/ingestion_dry_run.json `
  --dry-run
```

Review the JSON inventory and duplicate summary. Then omit `--dry-run` and select `--manifest data/historical/manifests/ingestion_manifest.json` to stage unique approved files. The tool hashes every readable file, inspects nested ZIPs to a bounded depth, rejects unsafe paths and symbolic links, caps expanded content, extracts only inert data/document extensions, and never overwrites an existing raw file. It does not execute archived scripts. Raw files are locally ignored by Git; manifests and derived reports are tracked.

Generate the reports:

```powershell
backend/.venv-flood/Scripts/python.exe backend/data_pipeline/historical_validation.py `
  --raw-root data/historical/raw `
  --manifest data/historical/manifests/ingestion_manifest.json `
  --report-dir research/historical_data

backend/.venv-flood/Scripts/python.exe backend/ml/experiments/assam_river_stage/audit_dataset.py `
  --input "data/historical/raw/New folder/assam_station_day_24h_48h (1).csv" `
  --output-dir research/assam_river_stage

backend/.venv-flood/Scripts/python.exe backend/ml/experiments/assam_river_stage/run_experiment.py `
  --input "data/historical/raw/New folder/assam_station_day_24h_48h (1).csv" `
  --output-dir research/assam_river_stage `
  --reference-baseline "data/historical/raw/New folder/Part2_Assam - Copy/Flood_Prediction_Dataset/02_Assam_Brahmaputra/Training_Ready/persistence_baseline.csv"
```

The optional experiment uses the `ml` dependency extra (`scikit-learn`) if it is not already available. No package was installed for this milestone.

## Archive results

- The outer ZIP had 265 entries. Three unique nested regional ZIPs were inspected; a fourth nested ZIP was checksum-identical to another and was not treated as an independent archive.
- The manifest records 696 total outer and nested entries, 313 unique content hashes, 64 duplicate-content entries, 298 extracted unique approved files, 12 unsupported files, and zero extraction errors. The unsupported entries were not run.
- The two top-level Assam CSV copies have the same SHA-256. Only one copy was staged.
- Full entry-level paths, checksums, sizes, nested provenance, duplicate references, extraction status, and parse errors are in `data/historical/manifests/ingestion_manifest.json`. The reviewed preview is `data/historical/manifests/ingestion_dry_run_2026-11-27.json`.

## Chalakudy historical-data findings

| Dataset | What the files show | Current usability |
|---|---|---|
| Dam-site rainfall | 7,868 daily rows for four dams, 2020-08-13–2025-12-31; 491 `NA` readings; no duplicate dam/date pairs | Partial point observations only. `rainfall_as_reported` unit, accumulation window, and publication time are unresolved, so the series is blocked from rainfall forcing and event linkage. |
| Reservoir records | 7,464 derived daily rows; 101 calendar-day gaps per dam; four original JSON files each contain 2,151 records, with 2,148 parseable DMY dates from 2020-08-13–2026-11-27 and three malformed date strings | Partial. Preserve source values. Poringalkuthu has source-flagged 424.0 (two days) and 41.9 (one day); cause is unknown. Field units/vertical datum and metadata coordinates remain unverified. |
| Hydrological relevance | Poringalkuthu and Sholayar are labeled Chalakudy system; Idamalayar and Idukki are labeled Periyar system | Only the first two are candidate Chalakudy context. Do not feed Periyar dam series into this catchment without verified connectivity. |
| CWC gauge list | Five station metadata rows; no level/discharge time series | Not a substitute for historical gauge observations. |
| Flood events | National inventory contains 6,876 rows, including 91 records listing Thrissur; no latitude/longitude coordinates are populated. Numeric date strings with both day/month values ≤12 remain ambiguous (2,930 start dates). | Coarse regional context only. A Thrissur record does not prove Chalakudy-site inundation. No date order was silently corrected. |
| Terrain/drainage | Existing project has a Copernicus GLO-30 DSM; archive has an administrative boundary, not a verified drainage network | DSM is ~30 m and includes surface objects; candidate C1/C2/C3 remain provisional and no outlet is accepted. |
| Forecasts, flood extent/depth, exposure, shelters | No verified local time series or event-specific spatial observations in this archive | Missing; no historical flood reconstruction, impact totals, or safety claims can be supported. |

Machine-readable outputs are `research/historical_data/data_inventory.csv`, `collection_status.csv`, `data_dictionary.md`, `duplicate_report.csv`, `quality_report.csv`, `provenance_report.md`, `historical_audit_summary.json`, and `validated_event_inventory.csv`. Dates and original values are retained; validation findings do not rewrite raw files. The event-rainfall linkage utility writes a withheld status because units, reporting window, and dam coordinates are not verified.

The bundled catalog attributes the four dam records to a third-party scrape of KSEB Dam Safety/Kerala SDMA and links to a pinned GitHub revision. It lists an MIT repository license but says the upstream source terms are not stated; review redistribution terms before sharing measurements. The flood inventory README identifies HydroSense Lab, IIT Delhi, collaboration with IMD, and links to the Zenodo record and a pinned GitHub dataset revision. The district-boundary README states CC BY 4.0 for the DataMeet map data. The Assam station-day file has no provider, license, unit, or generation-script documentation in the supplied archive; its only established provenance here is the archive path and SHA-256.

## Assam river-stage experiment

The primary CSV contains 91,623 rows, 18 columns, 32 station names and 33 station codes. `Matijuri` maps to two codes (`01-11-01-002` and `015-MBDGHY`); they remain separate station series. There are no duplicate full rows or station/date pairs. Under a 1e-8 comparison tolerance in the source numeric values, no `level_max` is materially below `level_mean`; 1,641 tiny differences fall within tolerance. Original numbers were not changed. River-level units remain undocumented.

The source target flags agree with same-station observed daily `level_max >=` the current threshold on every row with an exact future calendar observation: 91,060 rows at D+1 and 90,529 rows at D+2. Rows without an exact future date are excluded from the research model, even when the source flag says zero. This supports next-calendar-day and second-future-calendar-day daily labels; it does not verify exact elapsed 24/48-hour horizons. No target-generation script was supplied. Daily issue/publication times are also unknown, so predictors cannot be proven available for operational forecasting.

The supplied persistence baseline was recomputed from the primary CSV. All six split/horizon count and missed-onset comparisons match the packaged baseline. A separate strict comparison on exact-future rows was run against a standardized logistic regression. The model was fit on the supplied train years; its probability decision threshold was selected on 2022 validation F1; the 2023–2024 test set was used once for final metrics. Features contain only contemporaneous and lagged numeric fields; target fields, station name/code, date and split are excluded. See `research/assam_river_stage/assam_experiment.md` and CSV/JSON outputs.

These are retrospective Assam station-network results. They do not demonstrate Chalakudy performance and are not wired into the Chalakudy API, flood solver, or real-time prediction system. The packaged split is chronological but not documented as event-held-out; target observations that fall in a different split are excluded. The supplied archive does not identify the Assam dataset provider, license, or river-level units. No operational threshold or calibrated probability claim is made.

## Next acquisition needs

1. Obtain authoritative source metadata for rainfall units, accumulation period, timestamp convention, and publication time.
2. Acquire CWC/India-WRIS historical river stage/discharge time series with gauge ID, datum, units, timestamps, and provenance.
3. Verify dam coordinates and field units against official records; investigate suspect Poringalkuthu readings with the source.
4. Obtain event-specific, time-stamped observed flood extents or depths and local drainage/catchment evidence.
5. Review the district event dates against authoritative source records before using them as event-date labels.
