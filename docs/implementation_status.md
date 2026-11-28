# Implementation Status

**Updated:** 2026-11-27 (Asia/Kolkata)

This status was reconciled against the repository code, scripts, local artifacts and tests. The project baseline is committed on `main`; this milestone adds tracked ingestion code, tests, manifests, and small research reports. Raw archive contents remain local and Git-ignored. No simulation outputs or source records were replaced.

## Feature matrix

| Feature | Status | Evidence | Remaining work |
|---|---|---|---|
| Synthetic flood simulation | Implemented and tested | `backend/floodsim/solver.py`, `backend/run_flood_demo.py`, GeoTIFF outputs, numerical unit tests | Benchmark accuracy and convergence; open boundaries, masks and additional physics are not implemented. |
| Hypothetical weather scenarios | Implemented and tested | `backend/run_hypothetical_scenario.py`, `scenario.json`, subprocess tests | Only dummy scenarios on the synthetic bowl; no live observations or forecast provider. |
| QGIS workflow | Implemented; programmatic load verified | Separate PyQGIS project builder and desktop launcher; in-process receipt and layer validity checks | Human visual map-canvas/framing check remains outstanding. |
| Chalakudy geography | Partially implemented; review products verified | Copernicus GLO-30 DSM, EPSG:32643 conditioning, provisional C1/C2/C3 and QGIS review project | No accepted catchment/outlet; independent drainage, suitable DTM and event inputs are missing. |
| Hydraulic benchmark harness | Implemented and tested for limited manufactured checks | `backend/run_hydraulic_benchmarks.py`; JSON result at `outputs/hydraulic_benchmarks/benchmark_20261127T123734Z.json` | Published flood-wave and open-outlet cases unsupported; no HEC-RAS/LISFLOOD comparison yet. |
| Hydraulic engine selection | Not complete; external software unavailable in this workspace | Existing evaluation and software preflight | External-engine acquisition/build, common cases, runtime/accuracy comparison and review. |
| Historical data registry/ingestion | Implemented for the supplied archive; quality-reviewed | `backend/data_pipeline/ingest_archive.py`, manifests, and `research/historical_data/` | Acquire authoritative rainfall units/time convention, river-gauge observations, event extents, and local source metadata; event/rainfall linkage remains withheld. |
| ML | Assam research inference artifacts and retrospective test backtest implemented; not part of Chalakudy | `backend/ml/experiments/assam_river_stage/inference.py`, `research/assam_river_stage/inference_artifacts/`; offline trainer and station-wise performance route | Operational prediction blocked by no current observation feed; publication-time evidence, event-held-out evaluation and calibration remain missing. |
| Backend APIs | Assam research routes exercised locally | FastAPI health, station list/detail/history/prediction/model-info/backtest/station-performance/boundary routes; validation includes unknown station, empty observation day, invalid date filters, and unavailable artifacts/data | Scenario/run APIs, jobs, authorization, spatial/result services, production persistence. |
| Database and spatial storage | Partially implemented | Optional Mongo connection; raster files remain local | No agreed shared Atlas contract, PostGIS or object/raster serving. |
| Frontend | Assam research dashboard implemented; production build verified | Existing React/Cesium/Recharts stack; build passes after installing manifest dependencies and fixing the missing Recharts `Legend` import. | Browser-based visual verification could not connect to the local Vite server here; live feeds and the main flood workflow remain unavailable. |
| Exposure/impact | Not implemented | Proposed in methodology/architecture documents | Verified infrastructure assets and validated geographic flood outputs. |
| Safe-zone/evacuation | Not implemented | Safety constraints and proposed approach are documented | Verified shelters, capacities, road graph, bridge data, flood timing and uncertainty. |
| Academic report | Not updated | Only `research/3d_twin_synopsis.docx` was found; it covers an unrelated indoor building-safety project | Locate the correct flood project report before editing a DOCX. |

## Existing demonstrator

The Python engine is a raster-based local-inertial shallow-water approximation. It uses uniform rain-on-grid, scalar Manning roughness, conservative face-flux updates, a donor-volume limiter, closed boundaries, and adaptive CFL-limited time steps. It omits convective acceleration and does not model infiltration, drains, buildings, culverts, or an open outlet. It is a numerical demonstrator and has not been selected as the project’s production engine.

The standalone demo produces terrain, depth snapshots, maximum depth, thresholded extent, preliminary depth-bin screening, a GIF, and run/mass-balance metadata. QGIS utilities are separate from the compute path. Synthetic rasters use local engineering coordinates and no earth CRS.

## Hypothetical scenario path

`backend/run_hypothetical_scenario.py` maps DummyWeatherProvider Moderate/Heavy/Extreme/Custom inputs onto the unchanged synthetic demo solver. Each invocation uses a new folder and provenance manifest. Temperature and relative humidity are context only; rainfall rate and duration are the only weather values sent to the current solver. The path makes no external API or database calls.

## Hydraulic benchmark harness — 2026-11-27

`backend/run_hydraulic_benchmarks.py` runs:

- Uniform 30 mm/h rainfall for 60 seconds over a flat 120 m × 120 m domain at 16², 32² and 64² cells. The analytical uniform depth is 0.0005 m and the expected volume is 7.2 m³. All three runs produced a maximum depth of 0.0005 m, maximum absolute depth error of approximately 1.08×10⁻¹⁹ m, and a mass residual of approximately −1.78×10⁻¹⁵ m³.
- A 16² still-water plane with a constant initial water-surface elevation. Maximum depth change was 0 m and mass residual was 0 m³.
- A 16² downhill-routing diagnostic. The water centroid moved 0.681 cells downslope with 0 m³ mass residual. This is a qualitative direction check, not a reference-accuracy result.

The report records Python/NumPy/platform, input configuration, a configuration SHA-256 and runtime. The workspace has no Git commits, so a code revision hash is unavailable. The report explicitly marks an open-outlet drainage case and a published flood-wave comparison as unsupported. It is a small manufactured-check harness, not the full cross-engine benchmark suite requested in the roadmap.

Run it with:

```powershell
backend/.venv-flood/Scripts/python.exe backend/run_hydraulic_benchmarks.py --grid-sizes 16 32 64
```

## Verification

- New benchmark tests: 6 passed.
- The CLI generated `outputs/hydraulic_benchmarks/benchmark_20261127T123734Z.json` and reported configuration SHA-256 `ab62776b85e70dc3ec68f93cc867b3d7029490b989e788a87d7ce9f9e351993f`.
- Complete backend suite after this milestone: **23 tests passed** using `.venv-flood/Scripts/python.exe -m unittest discover -s tests -v` from `backend/`.
- No HEC-RAS or LISFLOOD-FP installation, real-geography flood simulation, catchment change, solver modification, API/data-registry work, ML training, or DOCX edit occurred.

## Geographic and validation limits

The cached Copernicus GLO-30 product is a roughly 30 m DSM, not a local bare-earth urban DTM. C1, C2 and C3 remain DEM-derived candidates only. Their outlets and drainage connections have not been accepted or independently checked. No real Chalakudy hydraulic simulation or independent flood-event validation is complete.

The current DEM simulation reader supports only its documented square-cell, single-band GeoTIFF path and rejects NoData/non-finite cells. It does not support masked boundaries or rotated raster grids.

## Historical ingestion and independent Assam experiment — 2026-11-27

The latest milestone added a hash-based, path-safe archive ingestion utility and generated the required inventory, duplicate, collection-status, provenance, data-dictionary, and quality outputs. The local raw archive payload is Git-ignored; its manifests and reports are tracked. Chalakudy source findings and unresolved inputs are documented in [historical data integration](historical_data_integration.md).

The supplied Assam station-day data were audited and used for a separate offline logistic-regression classification experiment. The persistence baseline was recomputed, and all six reported split/horizon counts and missed-event totals matched the packaged baseline. Exact calendar D+1/D+2 labels match the source target fields where those future observations exist; rows without exact future observations were excluded. This does not verify exact elapsed-hour forecasts, source publication time, or Chalakudy performance. No model is connected to the flood solver or API.

**Verification for this milestone:** 14 new ingestion, audit, parsing, and linkage tests were added; the complete backend result is updated in `docs/handoff.md`. The existing solver and synthetic outputs were not modified. No software was installed. The only repository DOCX remains unrelated to the flood project and was left unchanged.

## Next milestone

The next hydraulic task is to acquire or build a supported HEC-RAS/LISFLOOD version in a reviewable local environment, add a published reference fixture and normalized adapters, and then run the same explicitly matched synthetic case(s). This depends on software acquisition/build and license review. In parallel, historical data registry and event schemas can be implemented without real observations; real-data simulation still waits for geographic/outlet approval.
