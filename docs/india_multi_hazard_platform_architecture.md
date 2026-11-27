# India-wide Multi-Hazard Disaster Intelligence Platform — Architecture Proposal

**Status:** proposed architecture; no platform implementation authorized by this document  
**Audit date:** 2026-11-14  
**Initial validation region:** Chalakudy, Kerala (pilot only; not a permanent system scope)

## 1. Purpose and guardrails

Design a region-independent backend that integrates trusted observations and official forecasts, runs hazard-specific models when an event or schedule justifies the cost, assesses exposure and uncertainty, and supplies traceable information to response applications. India-wide coverage is a long-term target. The architecture must not imply that every district has equivalent data or validated models.

The system is decision support. It must distinguish observed conditions, provider forecasts, model predictions, official warnings, and hypothetical scenarios. It must never describe an earthquake as precisely predictable in time and place, use an LLM as a physical hazard engine, add hazard percentages into an unvalidated combined score, or label an unverified shelter/route safe.

### Goals

- Reusable regional configuration with separate administrative and physical geographies.
- Seven independent hazard-engine boundaries and a common run/provenance contract.
- Event-driven ingestion and orchestration with scheduled jobs and meaningful-change triggers.
- Explicit data quality, coverage, freshness, uncertainty, and validation state.
- Reproducible spatial and temporal predictions and exposure assessments.
- A path from local prototype to multi-region operation without starting with a distributed platform.

### Non-goals for this architecture milestone

- Implementing the seven hazard engines, national ingestion, a dashboard, mobile clients, notifications, or deployment.
- Selecting the final flood engine. HEC-RAS 2D, LISFLOOD-FP, and the existing NumPy solver remain evaluation candidates.
- Running a flood simulation on the real Chalakudy terrain or accepting C1/C2/C3.
- Training ML models before suitable, provenance-backed labels and evaluation splits exist.
- Certifying evacuation routes, shelter capacity, or public-safety recommendations.

## 2. Repository audit and component status

The audit covered the README and handoff; technical proposal and research analysis; architecture, roadmap, implementation status, data-source, ML, simulation, QGIS, and hydraulic-engine documents; backend, frontend, and GIS source; tests; local run metadata; and Chalakudy candidate-review metadata. Generated rasters, virtual-environment package contents, and QGIS temporary files were inventoried but not treated as source code. No tests were run during this audit.

| Status | Existing component | Architectural use / limitation |
|---|---|---|
| **Implemented** | `backend/floodsim/solver.py`, `raster.py`, `run_flood_demo.py` | Standalone NumPy local-inertial rainfall-on-grid demo, single-band GeoTIFF IO, depth snapshots, max depth, extent, preliminary scenario-relative depth classes, GIF, and closed-domain mass residual. Synthetic fixture only for the default demo. This is not a full SWE engine, not validated for real events, has only closed boundaries, and does not handle NoData masks. Preserve it. |
| **Implemented** | `run_flood_demo.ps1`, `qgis_tools/refresh_project.py`, `qgis_tools/launch_project.ps1` | QGIS generation and launch are separate from the simulation backend. Keep QGIS as an optional inspection layer. |
| **Implemented, provisional** | `backend/config/study_area.json`, `backend/study_area.py`, `backend/gis/candidates.py`, `run_chalakudy_preparation.ps1` and `qgis_tools/*chalakudy*` | Fixed Chalakudy pilot anchor, EPSG:32643, Copernicus GLO-30 DSM preparation, GRASS-derived drainage/catchment candidates, and review QGIS project. C1/C2/C3 are all unaccepted candidates. Terrain-derived drainage is not an authoritative network. |
| **Implemented** | `backend/weather/models.py`, `backend/weather/dummy_provider.py`, `backend/run_hypothetical_scenario.py` | Typed dummy scenarios are now wired to the existing solver through a separate opt-in CLI on the non-geographic synthetic bowl. They remain hypothetical, are not observations/provider forecasts, and do not create an API or real-region simulation. |
| **Implemented** | `backend/app/*`, `backend/pyproject.toml` | FastAPI health endpoint and optional MongoDB connection/index initialization. No region, data, scenario, simulation, hazard, or event APIs exist. MongoDB health does not imply a workflow or database schema is complete. |
| **Implemented shell** | `frontend/src/*`, `frontend/package.json` | React/Cesium prototype with an empty globe and status/placeholder panels. It has no connected geographic or hazard data. It is not a functioning disaster-intelligence client. |
| **Partially implemented** | Tests under `backend/tests/` | 17 tests currently cover configuration, dummy weather, scenario subprocess/provenance, solver sanity, raster round-trip, candidate selection, and health. They do not establish published benchmark performance, event validation, cross-region generalization, missing/stale-feed recovery, or full application behavior. Existing tests must be preserved. |
| **Documented/proposed** | `docs/technical_proposal.md`, `architecture.md`, `implementation_roadmap.md`, `simulation_methodology.md`, `hydraulic_engine_evaluation.md`, `data_sources.md`, `ml_methodology.md` | Research and design constraints exist. Prior architecture material is flood-first and partly reflects earlier Bengaluru/Vrishabhavathi planning; this proposal supersedes that geography as a permanent system assumption, not as a deletion or rewrite of history. |
| **Not implemented / not validated** | Landslide, cyclone, heatwave, wildfire, drought, earthquake engines; shared orchestration; national data catalog; impact/exposure; evacuation; advisory generation; ML training; event backtesting | These are future modules. No prediction accuracy or operational readiness should be inferred. |

### Audit notes that affect design

- Chalakudy has one local Copernicus GLO-30 DSM in EPSG:4326, processed at about 30 m in EPSG:32643. It includes buildings and vegetation and does not supply street-scale drains, culverts, or channel bathymetry.
- The three catchments are D8 terrain-derived review candidates. No outlet is accepted; urban drainage connections are uncertain; depression filling altered material terrain cells.
- The flood solver’s documented benchmark evaluation remains outstanding. The prior hydraulic-engine report says it cannot yet represent an open outlet, NoData mask, boundary flux diagnostics, or directly comparable velocity output.
- `backend/.env.example` contains an identifiable Atlas host/account target where the root `.env.example` is generic. This conflicts with `docs/architecture.md` saying examples contain placeholders only. Sanitize that sample before sharing the repository and rotate the credential if any live secret was ever present. This architecture-only task does not edit it.
- Repository files currently appear as untracked in `git status`; no commit history baseline was available in the inspected workspace. No files other than this architecture document and the handoff are changed by this task.

## 3. Proposed architecture direction

### Approaches considered

1. **Modular monolith with asynchronous job/event boundary — recommended proposal.** Keep one Python/FastAPI codebase with independent domain modules and hazard adapters. Use a durable job/event interface for expensive or scheduled work, initially backed by the simplest local worker arrangement. This follows the prompt’s “simplest architecture that supports the required functionality,” fits the current backend, and can later split modules into services without changing domain contracts.
2. **Distributed microservices and broker from day one.** Deploy ingestion, each hazard, impact, routing, and notification separately behind a durable broker. This provides isolation and independent scale but introduces deployment, observability, retry, schema, and operational burden before the project has reliable feeds, model throughput data, or service-level objectives.

A single shared model for every hazard was rejected because it violates the prompt’s scientific requirement for specialized methods. The recommended modular-monolith direction is a proposal, not approval to implement it. Keep boundaries explicit so a later service split is possible.

### Logical component diagram

```mermaid
flowchart LR
  Sources[Official forecasts, observations, GIS, sensors] --> Ingest[Source adapters]
  Ingest --> Raw[Immutable raw asset store + provenance]
  Ingest --> QC[Validation and quality service]
  QC --> Catalog[Region and dataset catalog]
  QC --> Events[Event and schedule orchestrator]
  Events --> Jobs[Durable job queue / worker boundary]
  Jobs --> Flood[Flood engine adapter]
  Jobs --> Slide[Landslide engine adapter]
  Jobs --> Storm[Cyclone and storm engine adapter]
  Jobs --> Heat[Heat engine adapter]
  Jobs --> Fire[Wildfire engine adapter]
  Jobs --> Drought[Drought engine adapter]
  Jobs --> Quake[Earthquake impact engine adapter]
  Flood --> Results[Versioned spatial-temporal result store]
  Slide --> Results
  Storm --> Results
  Heat --> Results
  Fire --> Results
  Drought --> Results
  Quake --> Results
  Results --> Impact[Exposure and multi-hazard impact]
  Impact --> Route[Evacuation route/shelter assessment]
  Impact --> Advisory[Evidence-bound advisory composer]
  Catalog --> API[Versioned API]
  Results --> API
  Impact --> API
  Route --> API
  Advisory --> API
```

### Runtime pattern

- Source adapters fetch or receive data. They write immutable raw assets and a manifest before normalized values become current.
- Quality checks label completeness, spatial coverage, units, CRS, valid-time/retrieval-time, provenance, and freshness. Invalid or stale inputs remain visible as errors/warnings; they are not silently filled or passed as reliable.
- Event rules publish compact domain events (e.g., new forecast run for configured region, rainfall threshold change, scheduled forecast cycle, user-requested scenario). They do not start expensive hydraulic jobs for every sensor update.
- An orchestrator evaluates whether an event warrants a run, records the exact input/model/config versions, deduplicates repeated events, and submits an idempotent job. A worker invokes the appropriate engine adapter.
- Result completion emits a result-ready event, after which impact analysis runs only if its required layers and quality gates pass. A new result never silently overwrites an earlier run.
- Retries are bounded and idempotent. Permanent input/model errors become a failed run with diagnostics; transient source errors remain distinct. Queue depth, stale feeds, run latency, and worker health are observable.

The first implementation should use the existing local Python backend and an asynchronous worker boundary. A production message broker, Redis, or service split is a later decision based on job volume, concurrency, recovery requirements, and measured runtime—not an automatic dependency.

## 4. Region and geography configuration

Represent a region as versioned configuration plus references to versioned spatial assets. Do not embed Chalakudy or any other place in a generic engine.

### Region record

Proposed `RegionConfig` fields:

- `region_id`, display name, country, ISO state/UT code, and administrative hierarchy IDs.
- One or more separately identified administrative geometries and physical study geometries (watershed, catchment, coastal zone, urban service area, or model domain). Store geometry version, source, CRS, valid period, and license. No inference that a district is a watershed.
- Analysis CRS, vertical datum, units, timezone, and default raster grid/alignment policy.
- Asset references for DEM/DTM/DSM, catchments, rivers/drains, soils, land cover, roads, buildings, population, critical infrastructure, shelters, and observation/forecast coverage. Each may have version, source, resolution, coverage, temporal validity, quality flags, and checksum.
- Enabled hazard engine IDs and supported operating modes, with explicit `supported`, `limited`, or `unsupported` status by hazard and sub-region.
- Calibration/validation references and current evidence state; configuration must not claim a validated status without a recorded evaluation.
- `config_version`, created/updated times, author/source, and review state.

### Data rules

- Administrative boundaries organize access and reporting; physical hazard domains govern model calculation. Retain both.
- Never store raw large rasters as ordinary MongoDB documents. Store raw/normalized assets in a local filesystem during the prototype and object storage later; databases store URIs, manifests, checksums, and metadata.
- Use explicit CRS transformations with source and target CRS recorded. Preserve vertical datum and raster NoData semantics. Reject unknown units/CRS when they affect computation.
- Region configuration is data, not branching code. The same engine may support multiple regions only where input coverage and validation support it.
- Chalakudy’s current configuration remains a pilot fixture. The reference coordinate is a search anchor; C1/C2/C3 remain unaccepted, provisional evidence.

## 5. Data acquisition, integration, and quality

Create provider-specific adapters with a shared ingestion envelope. An adapter reports source identity, product/model, retrieved time, valid time/forecast issue time, spatial/temporal resolution, CRS, units, license/attribution, coverage, request parameters, checksum, and errors.

### Data categories

1. **Observed:** gauges, stations, remote sensing, sensors, and field reports. Include measurement time, QC flags, and measurement uncertainty.
2. **Official/provider forecast:** preserve provider, model, forecast initialization, lead time, valid interval, ensemble/member if applicable, and product status. Do not rebrand the provider forecast as a project-generated weather forecast.
3. **Static/slow-changing GIS:** terrain, soil, land cover, boundaries, drainage, infrastructure, buildings, population, facilities, and shelters. Include acquisition date/epoch and update policy.
4. **Hypothetical scenarios:** user-controlled or synthetic input, distinctly tagged and never mixed with observations in storage or maps.

### Validation stages

- **Transport:** authentication handled through secret store/environment, timeout, retry policy, response size cap, and source availability.
- **Schema/units:** required attributes, value domains, units, timestamp/timezone, missing-value conventions, and product version.
- **Spatial:** CRS validity, geometry repair/validation policy, extent, pixel alignment/resolution, NoData mask, topology, and coverage of the requested region.
- **Temporal:** retrieval age, observation or valid time, forecast lead, sequence gaps, and stale thresholds by source type.
- **Scientific plausibility:** ranges and cross-field checks appropriate to that hazard. A failed plausibility check is flagged, not silently rewritten.
- **Quality ledger:** per-asset and per-region coverage state including missing, stale, provisional, licensed/restricted, and validation status.

Raw assets remain immutable. Processing creates new versioned assets and records software/config/input checksums. Processing that changes elevation or geometry must preserve before/after evidence and parameters.

## 6. Hazard engines and prediction contract

### Shared engine interface

Each specialized engine implements a versioned contract equivalent to:

```text
describe() -> EngineDescriptor
supports(region_config, mode) -> SupportAssessment
validate(inputs, region_config, scenario) -> ValidationReport
predict(inputs, region_config, scenario, run_context) -> HazardRunResult
```

The descriptor declares engine ID/version, hazard, model family, operating mode, required/optional inputs, spatial/temporal limits, uncertainty method, and validation evidence. The support assessment explains unsupported sub-regions, process assumptions, and required data quality. Validation returns blocking errors separately from warnings and limitations.

Every `HazardRunResult` includes:

- Run ID; hazard and event/scenario ID; engine/version/build; configuration, input asset IDs/checksums, and model parameters.
- Run start/end, simulation valid-time range, output grid/CRS/vertical reference/units, and spatial/temporal coverage.
- Hazard-specific raster/vector/time-series outputs and hazard-specific metrics; no requirement that all engines emit the same physical variables.
- Uncertainty representation (interval, ensemble, confidence or epistemic flag) when scientifically justified; otherwise explicit `not_estimated` and reason.
- Quality flags, missing/unreliable input summary, validation status, warnings, failure diagnostics, and provenance.

The contract standardizes orchestration and traceability, not equations. It must not flatten flood depth, landslide probability, heat index, wildfire spread, drought class, and seismic ground motion into one interchangeable number.

### Independent hazard domains

| Hazard engine | Initial model boundary and output types (proposed; implementation later) | Key evidence gate |
|---|---|---|
| Flood: riverine, flash, urban | Hydraulic/hydrologic model adapter; time-indexed depth, velocity where supported, extent, arrival, discharge/mass diagnostics, and uncertainty. Separate solver selection from data preparation. | Compare HEC-RAS 2D, LISFLOOD-FP, and NumPy on published synthetic benchmarks; verify terrain, outlet, river/drain network, rainfall/inflow, and local validation before real-region claims. |
| Landslide | Rainfall-triggered susceptibility or stability model adapter; susceptibility/probability only where calibrated, affected polygons, trigger input, and uncertainty. | Inventory completeness, conditioning factors, event/time split, spatial holdout, PR-AUC/recall and calibration; avoid presenting susceptibility as a deterministic event forecast. |
| Cyclone/storm impacts | Integrate official IMD/other authorized track, intensity, rainfall/wind and storm-surge products; optional impact transformation for locally available assets. | Preserve official product and issue time; validate local wind/surge/inundation transformations. Do not independently claim national forecast reproduction. |
| Heatwave/extreme heat | Ingest official forecast/observations and compute locally relevant threshold/duration metrics or validated heat-stress indices. | Station/grid coverage, urban heat exposure and threshold definitions; evaluate temperature error and exceedance skill. |
| Wildfire | Fire weather and spread engine driven by appropriate weather, fuels, terrain, ignition/report inputs; outputs include burn probability/spread extent only if the chosen model supports it. | Fuel map epoch, ignition evidence, wind inputs, event perimeters, spread-rate and burned-area validation. |
| Drought | Hydrometeorological/agricultural water-balance or drought-index engine with accumulated time scales and source-specific uncertainty. | Long historical time series, soil/water context, basin scale, drought category agreement and cross-region calibration. |
| Earthquake impacts | Seismic hazard/ground-motion and exposure/damage scenario assessment from accepted seismic inputs; outputs intensity/ground motion and scenario impacts. | Explicitly no precise time/location earthquake prediction. Identify scenario versus probabilistic hazard, ground-motion residuals, exposure completeness, and validated vulnerability functions. |

Engines can initially be implemented as Python modules or subprocess adapters. A heavy external executable does not need to share the API process. Keep input/output conversion in an adapter, preserve native outputs, and record engine build and configuration.

## 7. Event detection and orchestration

### Trigger policy

- Scheduled cycles: per-provider forecast cadence, satellite availability, and hazard-specific monitoring windows.
- Threshold/change events: significant observation/forecast revision, validated threshold crossing, new event report, or relevant infrastructure/data update.
- Explicit analyst/user run: scenario simulations with a visible hypothetical label.
- Recovery/backfill: missing-period repair and delayed data, marked retrospective.

Thresholds and deduplication windows are region/hazard configuration. A trigger can request a low-cost indicator update first and a high-cost model run only if the input and decision gates warrant it. Record suppressed triggers and reasons for auditability.

### Run state lifecycle

`received → quality_check → queued → running → postprocessing → complete | partial | failed | cancelled`.

State transitions are persisted with timestamps and run/event IDs. Jobs are idempotent for the same source issue/config/model/input set. Updated forecasts produce new run versions rather than mutating historical results. Partial outputs carry explicit coverage and missing-data warnings.

## 8. Multi-hazard risk and impact

Create a consequence layer over hazard-specific outputs rather than a universal hazard predictor. Normalize only shared metadata (location, time window, affected asset, exposure type, quality, and provenance). Retain each hazard’s native intensity and uncertainty.

For an asset or population zone, an impact record can contain hazard, intensity/threshold, time window, arrival/duration if supplied, probability only when supported, exposed value/count with source date, vulnerability function/version, estimated consequence, uncertainty, and data-quality limitations.

Assess joint exposure using spatial/temporal overlap and explicit interaction rules. Represent cascading relationships (for example, hazard-induced road closure affecting evacuation) as typed dependencies with direction, time, evidence, and confidence. Do not sum independent risk percentages or assume hazards are independent. If a combined risk score is later proposed, require a documented method, calibration, backtest, and uncertainty analysis before display.

## 9. Population, infrastructure, and evacuation

Exposure joins hazard outputs to versioned buildings, roads, population grids, critical facilities, and service networks. Report raw counts, affected area, and depth/intensity bands only when geometry and attributes are present. Expose the dataset date, coverage gaps, aggregation method, and whether a value is observed, modelled, or estimated. Never imply that a zero count means no exposure when data are missing.

Evacuation assessment is a separate service:

- Road graph is built from a dated road network and connectivity/turn restrictions, with hazard-specific edge cost/closure functions.
- Routes are evaluated against current hazard predictions, forecast validity, uncertainty, road data quality, and travel time. Recompute when an event materially changes.
- Destinations are drawn from verified emergency shelters/facilities with coordinates, operator/source, accessible capacity and availability time. Capacity can be `unknown`; unknown is not infinite.
- Route result includes chosen path, time, hazard exposure summary, assumptions, input run IDs, last-update time, and limitations. If safety cannot be assessed, return `insufficient_evidence`; never label a route guaranteed safe.
- Do not substitute arbitrary high ground or an unverified point as a shelter.

## 10. Advisory generation and LLM boundary

The advisory service accepts only typed, provenance-bearing model and official-warning outputs. Deterministic rules decide whether an advisory can be generated and which verified facts are eligible. An LLM may summarize those facts in plain language or answer questions by retrieval from trusted records, but cannot create hazard estimates, invent missing values, alter official warning levels, or promote a route/shelter to “safe.”

Every advisory retains source run IDs, warning IDs, generated time, valid period, geographic coverage, review/approval state where applicable, and a template/model version. Unknowns and conflicts are shown. Public notification and escalation are not implemented in this milestone.

## 11. API surface (proposed, versioned)

The current API implements only `GET /api/health`. Future API groups should follow explicit access control and asynchronous run state:

| API group | Example operations | Responsibility |
|---|---|---|
| `/api/v1/regions` | list, get config/coverage, get admin and physical geometries | Region registry and quality state. |
| `/api/v1/datasets` | list source assets, coverage, provenance, quality | Dataset catalog, not raw raster transfer by default. |
| `/api/v1/observations` and `/forecasts` | query by region/hazard/valid time/source | Separate measurements from provider forecasts. |
| `/api/v1/events` | list detected events and evidence | Event registry and trigger history. |
| `/api/v1/scenarios` | create, get, list, version | Hypothetical inputs and assumptions. |
| `/api/v1/hazard-runs` | submit permitted run, inspect status/result manifest | Asynchronous job orchestration; run-specific spatial files served by authorized asset endpoints. |
| `/api/v1/impacts` | query by run/event/region/time | Exposure and multi-hazard consequence products. |
| `/api/v1/routes` | assess route/destination with latest eligible inputs | Evidence-limited decision support, not safety guarantee. |
| `/api/v1/advisories` | retrieve verified generated/official advisories | Typed, traceable content. |
| `/api/health` | existing endpoint | Liveness/dependency summary; do not expose secrets or provider connection strings. |

Long-running predictions return a run ID and status resource, not a request that blocks until completion. API responses must include provenance, temporal meaning, units, CRS, quality state, and validation status for spatial results.

## 12. Persistence and storage

Use clear ownership to avoid two competing sources of truth:

- **PostgreSQL/PostGIS (proposed spatial system of record):** versioned region geometries, administrative/physical boundaries, vector infrastructure, spatial relationships, and selected queryable summary layers. Add only when real GIS workflows need transactional/spatial queries; current local GeoTIFF/GeoJSON pipeline remains intact.
- **MongoDB Atlas (application and run metadata):** scenarios, event/run status, source manifests, model descriptors, advisory references, and pointers to large result assets, consistent with the existing connection direction. Do not store large raster or satellite payloads in documents. If PostGIS becomes canonical for asset metadata too, avoid duplicating authoritative geometry in Mongo.
- **File/object storage:** immutable raw and processed raster/satellite assets, native model outputs, maps, and bulky artifacts. Use a storage interface with local disk for development and object storage as a later deployment choice. Store checksums, URI, access policy, format, CRS, units, license, and lifecycle metadata in catalogs.
- **Redis / broker:** not required for this architecture document or current prototype. Evaluate a durable queue/outbox implementation after asynchronous run requirements and recovery guarantees are defined. A production broker is a deployment decision.

Mongo indexes and retention policy must be designed from actual query/access patterns. Maintain a consistent run ID and asset ID across systems; cross-database writes need an outbox/repair strategy rather than assuming a distributed transaction.

## 13. Model evaluation and monitoring

Scientific verification and real-world validation are separate gates.

### Common evaluation practices

- Version input data, engine build, code, configuration, region calibration, and output definitions.
- Split historical data by event and geography to prevent spatial/temporal leakage. Keep calibration and test events separate.
- Establish published analytical/synthetic tests before local historical evaluation.
- Compare against a baseline and report uncertainty, coverage, missingness, subgroup performance, and failure cases.
- Record when no suitable labels exist; use `not validated`, not a fabricated score.
- Monitor input freshness/drift, model run failures, output coverage, warnings, runtime, and disagreement with later observations.

### Hazard-specific measures

| Hazard | Candidate evaluation measures (chosen by engine and available reference data) |
|---|---|
| Flood | Mass residual, stability/convergence, extent IoU, depth MAE/RMSE/bias, arrival-time and hydrograph error, runtime; numerical benchmarks before event backtesting. |
| Landslide | Precision/recall, PR-AUC, calibration, event and spatial holdouts; account for inventory bias and unreported failures. |
| Cyclone | Track/intensity/landfall error against authoritative best-track/forecast verification; separate provider forecast skill from local impact-model skill. |
| Heat | Temperature/heat-index error, threshold-exceedance detection, duration and lead-time skill against stations/quality-controlled references. |
| Wildfire | Burned-area overlap, perimeter displacement, spread-rate and ignition/detection metrics against dated perimeters. |
| Drought | Index/category agreement, onset/cessation timing, duration and basin/agricultural subgroup analysis. |
| Earthquake impacts | Ground-motion residuals and intensity classification against event observations; no precise occurrence-time/location prediction metric. |

ML is a later, hazard-specific component for susceptibility, imagery interpretation, historical-pattern detection, forecast correction, or validated simulation surrogates. A model trained on synthetic solver outputs approximates that solver and is not independent flood truth. Record training set, source/license, geographic and temporal coverage, labels, architecture/features, split design, model version, metrics, calibration, and limitations.

## 14. Security, privacy, and reliability

- Keep credentials out of source, examples, logs, run metadata, and frontend bundles. Use local secret files/environment variables during development and a managed secret store in a future deployment. Sanitize the current backend sample connection target before sharing and inspect history if a live secret was ever committed.
- Apply least privilege by role and region; separate public advisories from sensitive infrastructure, personal sensor data, and operational records. Minimize personal data and define retention/legal review before ingesting it.
- Validate/limit upload types, raster dimensions, archive expansion, geometry complexity, query bounds, and provider response sizes. Treat external data and LLM content as untrusted input.
- Use TLS in a deployed system, encrypted storage/backups, audited access, key rotation, and tested restore procedures. None of these deployment controls is currently implemented.
- Authenticate and authorize all future mutation/run endpoints; rate-limit expensive runs; record who requested a scenario and which data/model versions it consumed.
- Separate liveness, dependency health, feed freshness, worker health, and model quality. A healthy API does not mean forecasts or hazard outputs are current.
- Design bounded retries, idempotency, dead-letter/failed-run inspection, reproducible replays, and safe cancellation. Never delete prior immutable result versions as a side effect of rerunning a scenario.
- Provide graceful degradation: report unavailable feeds and unsupported hazards/regions explicitly; do not replace failed data with synthetic values unless a user explicitly selects a hypothetical scenario.

## 15. Implementation phases and exit gates

No phase below is started by creating this architecture document. Each requires a separate approval/implementation plan.

| Phase | Deliverable | Exit gate |
|---|---|---|
| 0. Architecture and repository hygiene | Review this proposal, settle data ownership, security sample issue, region schema, and run/event terminology. Preserve flood demo and candidate GIS assets. | Architecture decisions accepted; no claim that proposed services exist. |
| 1. Region and asset registry | Region schema with independent admin/physical geometries, asset manifests, CRS/unit/NoData/quality validation, and local-first storage interface. | A non-Chalakudy fixture plus Chalakudy pilot config load without engine-specific geographic code; all assets have provenance/coverage state. |
| 2. Flood-engine verification | Implement isolated benchmark harness; evaluate HEC-RAS 2D, LISFLOOD-FP, NumPy under shared compatible cases; record solver/build and data. | Numerical benchmark evidence, documented solver gaps, and explicit approval before real-data flood run. No automatic engine selection. |
| 3. Observations, forecast adapters, event loop | One or two authorized source adapters, quality ledger, scheduler/meaningful-change triggers, idempotent async run state. | Stale, missing, revised, duplicate, and unavailable inputs behave as documented; no heavy run per sensor tick. |
| 4. Flood impact products | Versioned flood result contract, local dataset overlay, exposure metrics and event-specific backtest if observations permit. | Numerical verification and separate real-event validation with known limitations; no calibrated labels means no accuracy claim. |
| 5. Hazard modules incrementally | Add the other six engines one at a time behind the shared orchestration contract, starting with a data/validation feasibility study per hazard. | Each engine has suitable science/input sources, hazard-specific validation plan, and demonstrated supported coverage before advisory use. |
| 6. Multi-hazard impact and evacuation | Typed interaction/cascade assessment, verified assets/shelters, hazard-aware road graph and route evidence. | Route and shelter provenance, failure cases, uncertainty and data freshness demonstrated; no guaranteed-safe label. |
| 7. Advisory/API/client | Versioned APIs, evidence-grounded advisory generation, auth and appropriate client workflow. | Security, accessibility, failure-recovery, model provenance, and user comprehension reviews. |
| 8. India-scale operations | Cross-state data licensing/coverage, performance, service ownership, durable event infrastructure, backups and regional validation. | Per-region support matrix and measured load/cost/reliability targets; no extrapolation of one region’s validation to all India. |

## 16. Technical risks and unresolved decisions

1. **Scope versus evidence:** seven hazard names do not imply seven predictive capabilities. Which hazards and user decisions are first, and what is the support/quality bar to show any output?
2. **Spatial unit:** should the first region configuration represent a district, urban service boundary, watershed, or multiple linked geographies? These must remain distinct even if APIs expose one “region.”
3. **Flood engine and local evidence:** final engine is unselected; Chalakudy outlet/drainage is unverified; DEM is a 30 m DSM; event rainfall and independent inundation observations have not been confirmed.
4. **Forecast sources and authority:** define which official products are permitted for each hazard, their licensing/access, freshness, and exact distinction from project-derived impact estimates.
5. **Data governance:** determine licensing, attribution, retention, residency, public/private classification, and sharing rules for Indian administrative, population, critical infrastructure, shelter, and sensor data.
6. **Database ownership:** confirm PostGIS versus Mongo responsibilities, local-first dataset catalog format, IDs/transactions, and when a database is warranted over files.
7. **Queue and runtime:** measure run duration/volume before selecting Redis, Celery, Kafka, or another broker. Define job priority, cancellation, retry, and recovery targets.
8. **Uncertainty semantics:** define how each engine communicates uncertainty and how downstream impact/advisory modules avoid false precision.
9. **Multi-hazard coupling:** decide which interactions have defensible causal models and data. Do not create a combined score before that evidence exists.
10. **Evacuation operations:** identify authoritative road closures, route accessibility, shelter operators/capacity/freshness, and who is responsible for review.
11. **Security and user identity:** choose roles, region access, audit needs, retention, and whether personal/app telemetry is collected before designing authentication and data schema.
12. **Evaluation resources:** identify benchmark datasets, local event records, compute hardware, and expert reviewers for each hazard.

## 17. Proposed decisions for review

- Use a **modular monolith with asynchronous, event-driven run orchestration** as the initial design proposal; keep interfaces suitable for later service extraction.
- Treat **region configuration as versioned data** and administrative, watershed, urban, coastal, and model-domain geometries as different entities.
- Use **PostGIS for authoritative queryable spatial records**, MongoDB for application/run metadata if its operational role remains useful, and file/object storage for raster/model assets. Avoid duplicate geometry ownership.
- Keep source ingestion, official warnings, forecasts, observations, hypothetical scenarios, model outputs, and LLM-generated text as distinct records with provenance.
- Preserve the existing synthetic flood demo, QGIS workflow, tests, and provisional Chalakudy candidate outputs. No real-data solver invocation or outlet acceptance occurs under this proposal.
- Require a hazard-specific verification and real-world validation gate before labeling an engine predictive or enabling public advisories.

