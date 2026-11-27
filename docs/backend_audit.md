# Chalakudy Flood Backend — Phase 0 Audit

**Status:** Phase 0 audit complete; no production engine or real-time source selected  
**Audit date:** 2026-11-14  
**Scope:** repository, existing solver, local GIS products, database/API surface, and Android integration dependencies

This is an implementation audit and phased proposal. It does not approve replacing the current solver, selecting an external engine, accepting an outlet/catchment, running a real-data flood scenario, or creating/changing shared database collections.

## 1. Repository audit

Reviewed the project README and handoff; India-wide architecture proposal; technical proposal; research analysis; data source registry; simulation methodology; hydraulic engine evaluation; QGIS workflow; implementation roadmap/status; backend API and configuration; flood/GIS/weather code; test files; frontend; QGIS preparation utilities; and local Chalakudy/flood-run metadata. No tests were run during this documentation-only phase.

| Area | Actual state | Gap / relevance |
|---|---|---|
| Backend | Python 3.12 project, FastAPI app factory, optional Mongo client, health route. | No scenario, region, source, prediction, run-status, output, impact, or alert API. |
| Flood engine | Standalone NumPy raster local-inertial approximation and script runner. | Not selected/validated for production; closed boundary only; limited raster support. |
| GIS | Separate GRASS/QGIS preparation and PyQGIS project utilities. | Inputs are local review products; no normalized region/data catalog or production GIS service. |
| Data | One cached Copernicus GLO-30 DSM and DEM-derived hydrology; synthetic dummy weather. | No verified local drainage inventory, accepted outlet, real rainfall feed, observed stage/discharge, or event flood label. |
| Persistence | MongoDB client and startup ping/index initialization. | No repositories, document models, CRUD, prediction metadata, object storage, or PostGIS connection. |
| Client | React/Cesium placeholder frontend exists. | No native Android project or Android API client was found in this repository. No actual Android developer contract or schema approval was available to inspect. |
| Tests | 13 tests are present per current test inventory: health, pilot config/dummy weather, candidate selection, GeoTIFF round-trip, and solver sanity. | No engine benchmark, external provider, output persistence/API schema, stale-data, asynchronous job, failure recovery, or scientific validation tests. Preserve all existing tests. |

The working synthetic demonstration must remain available. QGIS remains an optional GIS inspection surface and must not become a runtime dependency of the scientific engine.

## 2. Existing solver analysis

`backend/floodsim/solver.py` stores cell depth and east/north face discharges. It updates face momentum using local water-surface gradients and a semi-implicit Manning-friction term, then updates depth with conservative face-flux divergence and a uniform rainfall source. This is a raster local-inertial approximation: local acceleration is represented; convective acceleration/advection in the full shallow-water equations is omitted. It is not a full SWE solver and not equivalent to a validated external model solely because it shares a model family.

- Rainfall is a single constant spatially uniform effective rate in mm/h during a configured duration. There is no time-varying or spatially varying rain, infiltration, evaporation, antecedent soil state, river inflow, river stage boundary, sewer/drain, building, or channel process.
- One scalar Manning roughness is applied over the whole raster.
- All exterior edges are closed. There is no accepted downstream outlet or external water boundary and no boundary flux product.
- The donor-volume limiter limits per-cell outgoing face volumes; a negative-depth guard and a CFL-based adaptive step are present. The reported mass error is a final closed-domain volume residual against initial volume plus rain input.
- Input elevations must be finite. The GeoTIFF reader rejects declared NoData cells; there is no simulation mask, arbitrary affine/rotated grid support, or variable cell area. The demo accepts square projected cells.
- Solver tests cover closed-domain rainfall volume, downhill movement, nonnegative depth/input rejection, output snapshots, and GeoTIFF round-trip. They do not verify a published analytical benchmark, grid/time convergence, open-boundary mass accounting, local validation, or a real flood event.
- Current synthetic result in `outputs/flood_demo/run_20261114_003700_108/run_metadata.json`: 10 m local non-geographic grid; 60 mm/h for 45 minutes; 60-minute run; global roughness 0.05; 2,758 steps; peak depth 0.586669 m; rainfall input 18,432 m³; final volume 18,432 m³; residual approximately `−6.9e−11 m³`. This verifies one closed synthetic scenario’s arithmetic balance, not Chalakudy prediction accuracy.

The prior [hydraulic engine evaluation](hydraulic_engine_evaluation.md) compares the NumPy solver with HEC-RAS 2D and LISFLOOD-FP and defines benchmark work. No engine has been selected. A real-data prediction path must wait for benchmark evidence, a defensible domain/boundary, and explicit approval.

## 3. GIS and geographic data audit

- Local elevation source is Copernicus DEM GLO-30 tile `Copernicus_DSM_COG_10_N10_00_E076_00_DEM`: 1 arc-second (about 30 m) DSM, source EPSG:4326, vertical reference recorded as EGM2008, processed to 30 m EPSG:32643. It includes buildings and vegetation. Product accuracy figures are not local accuracy checks.
- The preprocessing script reprojects a broad context, then uses GRASS `r.fill.dir`, D8 `r.watershed` (stream threshold 300), and `r.water.outlet`. Fill areas and raw/conditioned rasters are retained for inspection.
- Local candidate metadata records C1 2.2113 km², C2 2.3931 km², and C3 4.1085 km², each `accepted=false` and not field/drainage validated. A 2–5 km² filter was used only for candidate discovery. The reference point is a search anchor, not an outlet or model boundary.
- The derived network contains 5,931 lines across the DEM context but is not a surveyed river/drain network. No authoritative urban drainage, culvert, bridge, channel bathymetry, or modified-flow connection was available in the recorded acquisition attempt.
- Depression filling raised more than 1 cm in about 11.21% of the context cells, maximum 16.11 m. Inside candidates, 9.85%–17.54% of cells were raised over 1 cm; maximum candidate raises are 3.155–5.287 m. This is a material sensitivity and boundary uncertainty.
- Current QGIS project and GeoJSON outputs are for human review. Raster results from the flood demo are GeoTIFF; synthetic local coordinates intentionally have no earth CRS and are not GeoJSON/Bengaluru/Chalakudy locations.
- The existing simple raster reader/writer uses Pillow tags rather than Rasterio/GDAL. It is not a production raster-validation/COG or NoData-mask pipeline. `pyproject.toml` lists rasterio/geopandas under optional GIS extras but the flood demo does not use them.

**Geographic gate:** obtain and review a suitable terrain surface, drainage/channel evidence, a model domain, an outlet/boundary source, and a validation event before real-data simulation. Do not infer a river or outlet from the DEM-derived network alone.

## 4. Database integration audit

### What exists

- `backend/app/config.py` reads `MONGODB_URI` and `MONGODB_DATABASE` from settings.
- `backend/app/database.py` creates a PyMongo client and defines indexes on `scenarios.created_at` and unique `simulations.simulation_id`.
- `backend/app/main.py` optionally connects at FastAPI lifespan startup, pings MongoDB, creates those indexes, and closes an owned client at shutdown. The `/api/health` route reports `not_configured`, `connected`, or `unavailable` without exposing connection errors.
- No source code creates scenario or simulation records, defines Pydantic persistence documents, persists output references, or implements a repository layer. The index declarations are not a prediction data model.
- No PostGIS connection, migrations, schema, object storage, Redis, Celery, or queue worker was found in the project configuration.
- Neither root `.env` nor `backend/.env` exists in the workspace. `backend/.env.example` contains an identifiable Atlas host/account target, while root `.env.example` uses generic placeholders. The backend sample should be sanitized before sharing; inspect Git history and rotate credentials only if a real secret was ever committed.

### Shared cluster coordination

The prompt says the Android developer is an Atlas collaborator, but this repository contains no Android project or developer-provided schema contract, and no live cluster inspection was performed. Do not create collections, alter indexes, or write Android-dependent data models until the shared collection ownership, IDs, authorization, retention, and sample records are agreed. The proposed `prediction_runs` collection differs from the current code’s `simulations` index target; this needs explicit migration/schema review rather than parallel creation.

Proposed separation: MongoDB for application/scenario/run/source/advisory metadata; PostGIS for authoritative queryable vectors and spatial relationships; file/object storage for large rasters and model artifacts. This is a proposal; PostGIS and object storage are not configured.

## 5. Android integration dependency audit

- Only a React/Cesium placeholder frontend exists. No Android source, API client, authentication mechanism, app package/schema, staging base URL, or integration tests are present in the repository.
- The only implemented route is `GET /api/health` at unversioned `/api/health`. FastAPI currently enables OpenAPI docs, and CORS is configured for the local web frontend origin. Authentication/authorization is not implemented.
- The route names from the master prompt (`/api/v1/regions`, `/scenarios`, `/predictions`, flood/latest and output endpoints) are proposed, not implemented. There is no agreed response schema or Android release compatibility policy.
- The backend—not Android—must own all MongoDB credentials and access. App calls should go through authenticated HTTPS API endpoints in deployment. No FCM send path, token registration, alert collection use, or notification code exists.
- Large GeoTIFFs must not be placed in JSON or ordinary MongoDB documents. A future map contract should return compact summary data plus authorized raster/vector references or map tiles. Choice among COG range requests, raster tiles, vector summaries, or a combination is pending actual Android map SDK and offline/latency requirements.
- No Android developer was contacted; the supplied prompt does not provide a communication channel or authorization to message them. Schema coordination is recorded as a dependency before shared collection/API commitments.

See [Android/backend integration plan](android_backend_integration.md) for the proposed, explicitly unimplemented contract and the decisions required to freeze it.

## 6. Current versus proposed architecture

| Concern | Current implementation | Proposed direction (not implemented) |
|---|---|---|
| Engine boundary | Python function called from CLI; no common prediction contract. | Engine-neutral typed inputs/outputs and separate adapters. Keep HTTP, persistence, and GIS rendering out of numerical solver code. |
| Geographic configuration | One fixed Chalakudy config and fixed CRS. | Versioned region and physical-domain configurations; administrative boundaries distinct from watersheds/model domains. |
| Data sources | Local DEM acquisition/preparation; dummy weather only. | Registry + provider-specific observation/forecast adapters, provenance, QA/freshness, quarantine, and no silent synthetic fallback. |
| Runs | Synchronous standalone CLI; no persisted status. | Asynchronous queue boundary only when justified; queued/running/completed/failed, idempotent input references, retries and history. |
| Results | Local GeoTIFF/GeoJSON/GIF in timestamped run folders. | Immutable result manifests with checksum, units/CRS, temporal coverage, quality/uncertainty and secure map-ready access. |
| Persistence | Optional MongoDB ping and indexes; no writes. | Mongo metadata + PostGIS vectors + object/file storage, after Android schema and deployment choices are agreed. |
| API | Health only. | Stable `/api/v1` Pydantic/OpenAPI contracts for regions, scenarios, predictions, outputs, and later alerts. |
| Alerts | None. | Downstream event consumer; predictor stores validated run then emits completion, never directly sends FCM or invents official alert levels. |

Start with a modular monolith. Keep hazard and source modules independently replaceable. Do not adopt distributed services or queue infrastructure before measured operational need.

## 7. Technical and scientific risks

1. A 30 m DSM and missing/modified drainage may misrepresent urban surface flow and catchment boundaries.
2. No catchment/outlet or boundary condition has been accepted; closed-domain solver behavior is not an outlet-driven Chalakudy forecast.
3. Local-inertial equation omissions may matter for steep, rapidly varying or supercritical flow. No benchmark/convergence or event validation is recorded.
4. Rainfall, river inflow, antecedent conditions, infiltration, roughness, hydraulic structures, and missing/uncertain observations can dominate results.
5. Reprojecting or resampling does not add spatial/vertical information. DEM grid size is not evidence of street-scale detail.
6. Mixing synthetic, observed, forecast and modeled values would create false provenance. Every input and output must retain classification and source time.
7. Mongo index setup can create indexes on app start; shared schema changes could conflict with Android work. No current Atlas data was inspected.
8. Public API/security, authorization, rate limits, asset access, and signed/short-lived URLs are absent. No endpoint should expose file paths or database details.
9. Android map format and offline requirements are unknown, so selecting a tile approach now may create rework.
10. Passing the existing 13 tests demonstrates selected software behavior only; it does not establish model accuracy or operational readiness.

## 8. Phased implementation plan and acceptance criteria

| Phase | Work (approval required where noted) | Acceptance criteria |
|---|---|---|
| 0 — audit/integration planning | This audit, Android contract draft, handoff update. No code/data changes. | Existing vs proposed features verified; gates and limitations documented; no claims of live API or model integration. |
| 1 — geographic foundation | Review source tile/metadata, terrain conditioning, catchment alternatives, drainage evidence, DEM/domain resolution, CRS/vertical datum and model boundaries. Present domain/outlet evidence. | User approves a domain/outlet and data provenance; GIS outputs remain reviewable/versioned; no real simulation until explicit approval. |
| 2 — hydraulic evaluation | Run the common published/analytical benchmark plan for NumPy, HEC-RAS 2D, and LISFLOOD-FP. Record exact builds, forcing, mesh/time-step, mass, depth/extent/arrival/runtime/stability and limitations. | Reproducible benchmark artifacts and comparison; no engine selected without evidence and explicit user approval. |
| 3 — scenario + simulation adapter | After engine approval, define typed model-appropriate scenario schema, internal engine contract, output validation and reproducible execution. Preserve synthetic demo separately. | Deterministic scenario reproduction, validated output metadata, appropriate numerical tests and no impact on synthetic baseline. |
| 4 — real-time source ingestion | Identify authoritative products and access/terms; implement source registry/adapters, unit/time/coverage/freshness QA, raw references and quarantine. | Source failure/stale/missing/conflicting data are explicit; no fabricated data or silent substitution; provenance end-to-end. |
| 5 — orchestration | Scheduled and event-based triggers, async state, idempotency, bounded retry/recovery and logs. | Duplicate events do not duplicate runs; failures recover/terminate visibly; expensive runs are not started for every incoming datum. |
| 6 — prediction API + Android | Agree auth, Mongo schema and API models with Android developer. Implement versioned Pydantic APIs and map output strategy; test compatibility with actual app when available. | Contract fixtures/OpenAPI and integration tests match the app; secure access; no huge raster JSON; breaking changes versioned. |
| 7 — scientific validation/performance | Backtest selected independent local events and measure performance/failure recovery. | Separate numerical verification from event validation; document metrics, uncertainty, coverage and limitations. No accuracy claim without independent evidence. |

No software installation or production implementation was performed for Phase 0.

## 9. Decisions requiring approval or coordination

- Hydraulic engine and exact solver formulation. This is a scientific decision; no selection is made here.
- Whether/how to change the existing NumPy solver after benchmarks. Preserve it until an explicit approved change.
- Chalakudy model domain, candidate outlet/catchment, boundary data, and suitability of available DEM/drainage. C1/C2/C3 remain unaccepted.
- Source datasets for rainfall, river stage/discharge, and forecasts, including access, licensing, latency, and validation use.
- Shared MongoDB collection ownership/schema, specifically `simulations` versus proposed `prediction_runs`, identifier conventions, and migration rules; coordinate with Android developer before writes.
- Authentication/authorization method and user/region permissions.
- Android map framework/offline/latency needs and raster delivery choice (COG, tiles, vector summary, or combination).
- PostGIS deployment and object storage timing; no services are configured now.
- Scenario model-specific fields after engine selection; avoid unsupported rainfall/infiltration/temperature/humidity fields.
- Alert thresholds/authority and who reviews advisories. The predictor will not create official warnings or trigger notifications directly.

## 10. Phase 0 conclusion

The repository currently supports a transparent synthetic closed-bowl flood demo and a provisional Chalakudy GIS review workflow. It does not yet implement a Chalakudy prediction service, live monitoring, shared prediction schema, Android-ready prediction API, or downstream alert workflow. The safe next gate is geographic evidence review and a reproducible engine benchmark. Stop here pending approval for those scientific choices and agreement with the Android developer on shared API/database contracts.


## Post-audit implementation update (2026-11-14)

The snapshot above predates the opt-in hypothetical scenario CLI. `backend/run_hypothetical_scenario.py` now connects the existing dummy Moderate/Heavy/Extreme/Custom rainfall provider to the preserved synthetic-bowl demo, writing per-run raster/GIF outputs and a provenance manifest. This remains a synthetic, closed-bowl demonstration: it does not implement a Chalakudy forecast, live weather ingestion, API, or persisted scenario service. See `docs/handoff.md` and `docs/simulation_methodology.md` for the current details and test evidence.

## Repository audit update (2026-11-27)

The repository was re-inspected against the master implementation prompt. A current feature matrix is in `docs/implementation_status.md`; the current implemented/target architecture is in `docs/technical_architecture.md`. The existing backend remains a standalone solver/demo plus a health-only API shell; the React/Cesium application is still a static prototype, and historical-data, prediction, ML, exposure and safe-zone services are not implemented.

Added `backend/run_hydraulic_benchmarks.py`, a manufactured-check harness that invokes the preserved solver on flat-rain, still-water-plane and qualitative downhill cases. It explicitly reports open-outlet and published-wave comparison as unsupported. This is not the multi-engine or published-benchmark phase completion. Latest recorded full test run for this update is documented in `docs/handoff.md`.
