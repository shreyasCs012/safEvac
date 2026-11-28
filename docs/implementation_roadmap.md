# Implementation Roadmap

Engineering effort follows the computational workflow: geospatial preparation, simulation, impact analysis, and safety assessment precede API and visualization work. A phase is complete only when its working capability and verification are demonstrated.

## Phase 0 — Repository and technical planning

**Status: Repository, solver, GIS, database, and Android contract audit complete.**

- [x] Read the three supplied research documents and record evidence locators.
- [x] Inspect repository state and current runtime dependencies.
- [x] Document provider options and limitations.
- [x] Record the Chalakudy pilot context, candidate-engine comparison, and unresolved scientific decisions.
- [x] Define the label-dependent ML strategy and validation guardrails.
- [ ] Agree the pilot-area selection rule and flood solver.
- [x] Confirm a local DEM download/cache path for geographic review; suitability for hydraulics remains unverified.

## Phase 1 — Geospatial foundation

**Status: Local review complete; geographic approval gate remains open.**

- [x] Cache one Copernicus GLO-30 DSM tile and produce review rasters/candidate catchments in EPSG:32643.
- [x] Verify raster metadata/alignment and candidate polygon geometry/area arithmetic.
- [ ] Confirm whether the target is a local pluvial catchment or the larger Chalakudy River floodplain.
- [ ] Obtain authoritative/local drainage, channel, culvert, road-embankment, and outlet evidence.
- [ ] Confirm a defensible model extent/outlet and acquire terrain/event inputs suitable for that scale.

**Exit condition:** a reviewable, versioned domain and boundary are supported by authoritative/local evidence. C1/C2/C3 are unaccepted; no real-data flood run is allowed while this gate is open.

## Phase 2 — Flood simulation

**Status: A reproducible, limited NumPy manufactured-check harness is implemented; cross-engine benchmark not run and engine not selected.**

- [ ] Select the numerical implementation after solver/license/build review.
- [ ] Prepare rainfall-on-grid and documented roughness/effective-rainfall inputs.
- [x] Preserve a standalone NumPy local-inertial demonstrator and a separate dummy-weather hypothetical scenario CLI.
- [ ] Select or adapt a solver behind a model interface only after benchmark evidence and approval.
- [x] Existing synthetic demo writes time-indexed depth, extent, maximum depth, and closed-domain mass-balance diagnostics; this is not an open-boundary solver result.
- [x] Add selected flat-rain mass accounting, downhill direction, still-water-plane and output-snapshot tests.
- [ ] Add wet/dry convergence, open-boundary flux balance, velocity/reference error, and published standard benchmark tests.
- [x] Provide a reproducible hypothetical synthetic run command: `python backend/run_hypothetical_scenario.py --scenario moderate`.
- [ ] Complete the published benchmark fixtures/adapters and compare engines on matched configurations.
- [ ] Add a reproducible production CLI driven by a reviewed, engine-specific Chalakudy scenario configuration.
- [ ] Compare with an independently observed event only if suitable data are obtained.

**Exit condition:** independent CLI simulation from scenario config produces physical spatial outputs and passes numerical tests. Real-event validation is reported separately.

## Phase 3 — Spatial impact analysis

- [ ] Overlay model depth/extent with real building, road, water, drainage, and infrastructure vectors.
- [ ] Calculate affected area and depth-category exposure without claiming damage or population totals from absent data.
- [ ] Generate time-specific and maximum exposure outputs with data provenance.

**Exit condition:** impact outputs are reproducible spatial products derived from real geometry and solver results.

## Phase 4 — ML and relative safety assessment

**Assam-only slice implemented:** reusable artifacts and retrospective station-level evaluation are separate from Chalakudy and do not change the safety-assessment gates below.

- [ ] Implement a transparent scenario-relative screening baseline with explicit unknown/no-data classes.
- [ ] Acquire suitable observed flood labels before training a supervised model.
- [ ] Evaluate logistic regression/Random Forest against simple baselines using spatial/event holdouts.
- [ ] Report relevant metrics, explainability, uncertainty/coverage, and model/data versions.
- [ ] Label simulator-trained models as surrogates, not independent prediction.

**Exit condition:** an evaluated model based on independent labels, or a clearly documented rule-based-only output if labels remain unavailable.

## Phase 5 — API and result management

**Assam research API partially implemented:** station metadata/history, model information, retrospective backtesting, and local boundary-context endpoints are available. The flood scenario/run API and persistence roadmap remains open.

- [ ] Add FastAPI over already-working computational modules.
- [ ] Add asynchronous/background execution for measured long jobs.
- [ ] Integrate MongoDB Atlas for scenarios, metadata, status, model versions, and result references.
- [ ] Keep large raster outputs in file/object storage, not MongoDB.

**Exit condition:** API executes and tracks reproducible experiments while leaving the math in independent Python modules.

## Phase 6 — Minimal visualization

**Assam research visualization implemented in source:** Cesium gauge context, station detail/history chart, and historical prediction/model performance views. Production build passes with the existing declared dependencies. Browser-based visual verification could not connect to the local Vite server in the verification environment; Chalakudy simulation layers remain separate and unimplemented in the UI.

- [ ] Select area and configure a scenario.
- [ ] Show progress and render actual terrain/feature/output layers.
- [ ] Show time-indexed flood depth/extent and relative risk/safety with provenance.
- [ ] Support scenario comparison without invented metrics.

**Exit condition:** interface is a thin control/inspection client to a functioning backend.

## Phase 7 — Expansion

Only after the initial flood and safety workflow works: improve hydrology/drainage representation, expand coverage, integrate more observations, benchmark performance, add routing, and consider other hazards.

**Separate research milestone completed:** a local archive registry/quality pipeline and Assam daily station-stage classification experiment were implemented on 2026-11-27. This work does not satisfy the Chalakudy observed-data/calibration gate and is not integrated into the Chalakudy model or API. See [historical data integration](historical_data_integration.md).

## Current blockers and prerequisites

- The Chalakudy model domain and outlet remain unaccepted. C1/C2/C3 are DEM-derived candidates only; local drainage, culverts, channel changes, and outlet connections are not verified.
- The cached Copernicus GLO-30 DSM is about 30 m and includes buildings/vegetation; it cannot support street-scale drainage claims. No suitable local bare-earth DTM has been confirmed.
- Event-level rainfall and independent flood extent/depth data for the intended Chalakudy sub-area have not been confirmed.
- HEC-RAS and LISFLOOD-FP are not installed. The current NumPy solver is closed-boundary only and cannot run the proposed common open-outlet benchmark; no engine is selected. The 2026-11-27 preflight found HEC-RAS/LISFLOOD executables absent; LISFLOOD-FP 8.3's latest published package is not a documented native-Windows build, and WSL access could not be verified in the current shell.
- The local API started and its Assam routes were exercised over HTTP in this verification; the browser tool could not reach the local Vite server, so Cesium rendering/interaction still needs a visual check in a normal local browser. The external package registry could not resolve `pypi.org` in an earlier environment check.
- Android auth/API and shared Atlas schema are uncoordinated. Do not create shared collections or freeze app-facing schemas before agreement.
