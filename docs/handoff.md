# Development Handoff

**Updated:** 2026-11-27 (Asia/Kolkata)

## Current status snapshot — 2026-11-27

- Latest implementation is the manufactured hydraulic benchmark harness, described in the dated section at the end of this handoff. The latest full backend run has 23 passing tests.
- The working NumPy demonstration and hypothetical scenario workflow remain synthetic. The external engine is not selected; HEC-RAS/LISFLOOD comparison is incomplete.
- Chalakudy geography remains a review workflow: no candidate catchment/outlet is accepted and no real-geography flood simulation has been run.
- Historical data ingestion, ML, impact/safe-zone analysis, scenario APIs, PostGIS and functional frontend workflows remain unimplemented.

## Chalakudy terrain and catchment review — prior approved milestone

- Fixed pilot configuration is in `backend/config/study_area.json`: reference point 10.3070° N, 76.3370° E; EPSG:32643 for metric work. The point is explicitly a search anchor, not an outlet or study-area boundary.
- `backend/weather/dummy_provider.py` supplies Moderate (10 mm/h × 2 h; 27°C, 75% RH), Heavy (50 mm/h × 3 h; 28°C, 85% RH), Extreme (100 mm/h × 3 h; 29°C, 90% RH), and Custom scenarios. All values are synthetic; no observations or external weather API are used, and the solver does not consume these scenarios.
- `run_chalakudy_preparation.ps1` downloads the public DEM tile only if its local cache is absent, prepares the local terrain, runs GRASS hydrology, creates review-only candidate outlet/catchment files, writes a styled QGIS project plus a PNG preview, and optionally tries to open it with `-OpenQgis`. It does **not** invoke the flood solver.
- The Copernicus GLO-30 tile is cached at `outputs/chalakudy/source/copernicus_dem_30m/Copernicus_DSM_COG_10_N10_00_E076_00_DEM.tif` (45,925,574 bytes; SHA-256 `ce4fd32bbc9a7e6be9048ffe45aab042de9a857d4c15fbb2bd2fe3741fc7d683`). Source tile CRS is EPSG:4326; it is a 1 arc-second (~30 m) DSM. Processing uses 30 m cells in EPSG:32643 and EGM2008 heights (per product documentation). It includes vegetation/buildings and cannot resolve urban drains, culverts, narrow channels, or street-scale pathways.
- The local GRASS workflow uses `r.fill.dir`, then `r.watershed` single-flow-direction (D8) with a 300-cell stream threshold. The derived local flow network has 5,931 lines covering the projected DEM context. These are **terrain-derived lines**, not a sourced or surveyed drainage inventory.
- Three nearby provisional review candidates were delineated with `r.water.outlet`. All are marked `accepted=false`, and the 2–5 km² interval is only a candidate discovery filter:

  | Candidate | Longitude, latitude (WGS 84) | Easting, northing (EPSG:32643) | Delineated area | Crop-edge contact |
  | --- | --- | --- | ---: | --- |
  | C1 | 76.32554371, 10.30711764 | 645,147.35 m E, 1,139,669.27 m N | 2.2113 km² | No |
  | C2 | 76.32666324, 10.31280958 | 645,267.35 m E, 1,140,299.27 m N | 2.3931 km² | No |
  | C3 | 76.32832613, 10.31741423 | 645,447.35 m E, 1,140,809.27 m N | 4.1085 km² | No |

- Catchment area is the count of included 30 m grid cells × 900 m²; the GeoJSON polygons were generated from each GRASS basin raster and use WGS 84 coordinates. The boundaries are provisional because urban drains, culverts, road embankments, and modified watercourses were not verified.
- Depression filling changes terrain inside these candidate masks: 17.54% (C1), 9.85% (C2), and 11.63% (C3) of cells were raised by more than 1 cm; maximum raises within the candidates are 3.155 m, 3.963 m, and 5.287 m. Across the 30 km context, 11.21% of cells were raised by more than 1 cm (maximum 16.11 m). This materially increases boundary uncertainty and should be inspected before accepting any outlet.
- Kerala LRIS advertises drainage-line layers, but the portal timed out during access checks and no exportable vector was acquired. The public OSM Overpass primary endpoint rejected the bounded query (HTTP 406/502); alternate endpoints timed out or were unreachable. Therefore no independent drainage source currently corroborates the derived lines.
- `outputs/chalakudy/chalakudy_candidate_review.qgz` is styled and organized for inspection: terrain background, candidate 1 boundary visible, alternative boundaries and outlet points toggleable, DEM-derived stream lines, accumulation/conditioning layers, and the fixed reference marker. The QGIS project uses EPSG:32643. `outputs/chalakudy/chalakudy_candidate_review.png` is a static preview. `outputs/chalakudy/catchment_review_metadata.json` records provenance and limitations.
- No real-geography flood simulation has been run, no flood solver or existing synthetic demo file was changed, and no candidate outlet is accepted. Wait for user approval after municipal/field drainage evidence is reviewed.

### Current verification

- `run_chalakudy_preparation.ps1` completed end-to-end from the local DEM cache; it rebuilt terrain and hydrology, delineated all three candidates, and created the QGIS project. The source tile was retained.
- PyQGIS reopened the generated project with 12 valid layers in EPSG:32643, and the builder checked that terrain, candidate C1, candidate points, and derived stream lines are visible by default. This verifies project structure/layer validity; it does not replace a human visual check of the canvas.
- The optional desktop launch was attempted with the exact absolute `.qgz` path. The launch utility did not receive its in-QGIS receipt within 100 seconds, and no QGIS process remained afterward. Desktop opening is **not confirmed** in this environment; open the project manually in QGIS if the optional launch does not start there.
- Complete backend test suite from `backend/`: `.venv-flood/Scripts/python.exe -m unittest discover -s tests -v` — **13 tests passed**, including the fixed-area/weather provider and outlet candidate-selection tests.
- PowerShell parser accepted `run_chalakudy_preparation.ps1`.

## Existing synthetic flood-demo milestone

- Standalone NumPy local-inertial rain-on-grid solver in `backend/floodsim/solver.py`. It uses conservative face-flux updates, Manning friction, closed boundaries, adaptive CFL-limited timesteps, and a donor-volume limiter.
- Single-band GeoTIFF reader/writer in `backend/floodsim/raster.py`; the backend does not import QGIS or GDAL.
- `run_flood_demo.ps1` runs the backend, verifies outputs, builds a QGIS project, and launches QGIS. Backend-only runs remain available through `python backend/run_flood_demo.py`.
- Each run writes to a new `outputs/flood_demo/run_<timestamp>` folder, preserving source datasets and earlier runs.
- `qgis_tools/refresh_project.py` creates and reopens a styled project; it now raises if a layer is invalid after reopen. `qgis_tools/launch_project.ps1` is separate from the simulation engine and launches the exact project with the installed QGIS environment.
- QGIS startup verification writes `qgis_open_receipt.json` from inside QGIS with the project path and layer validity. `qgis_launch.json` records the executable, arguments and pre-existing QGIS processes; `qgis_launch.log` records status/errors. Existing QGIS processes are not terminated.

## Verification performed

- The earlier synthetic demo checks remain as previously recorded; the current complete backend suite now contains **13 passing tests**.
- Existing simulation outputs were read without rerunning the solver: `outputs/flood_demo/run_20261114_003700_108/run_metadata.json` reports 2,758 solver steps, 0.586669 m peak depth, 18,432 m³ rainfall input, 18,432 m³ final water volume, and a mass-balance difference of approximately `-6.9e-11 m³`.
- Read-only PyQGIS reopen of `run_20261114_003700_108/flood_simulation.qgz`: project CRS `USER:100000`; 9 expected raster layers present and all 9 valid.
- Desktop launch test with no QGIS process running: QGIS 4.2.3 received the exact absolute `--project` path and its `--code` callback wrote a matching receipt; all 9 project layers were valid.
- Existing-process test: the launcher recorded an existing QGIS PID and left it running; the latest requested project then produced an exact-path receipt with 9 valid layers. The process count remained one, confirming QGIS reused the running desktop rather than adding duplicate layers to it.
- PowerShell parser accepted both `run_flood_demo.ps1` and `qgis_tools/launch_project.ps1`.
- No full wrapper rerun was performed for this launch fix, to preserve the existing simulation outputs. The backend suite and existing artifact checks were used instead.

## Existing synthetic demo GUI confirmation status

The in-QGIS receipt proves the desktop process loaded the requested `.qgz` and found valid layers. No screenshot or manual visual inspection was performed because Computer Use was explicitly disallowed for this task. Manually check the QGIS canvas once to confirm the terrain/depth composite is framed as expected and that no CRS warning is visible.

## Data/model limitations

- The existing fixture is synthetic, non-geographic, and does not represent Bengaluru, Chalakudy, or a published benchmark.
- The existing flood backend's real-DEM mode still requires a square-pixel, single-band GeoTIFF with projected metre coordinates and no NoData cells. The new Chalakudy GIS preparation code does not change that solver path, enable real-data simulation, or model drains/buildings/open boundaries.
- Local-inertial shallow-water is a simplified approximation. Uniform rainfall, roughness 0.05, closed boundaries, numerical checks and depth-only risk bins are scenario assumptions. There is no calibration, independent real-world validation, trained ML, population exposure, or safe-zone claim.
- The synthetic grid has no earth CRS and is not exported as GeoJSON. It must not be overlaid on a real basemap.
- PyPI DNS resolution failed earlier; existing system packages and the installed QGIS runtime were used. No deployment occurred.

## Next work — blocked on outlet/drainage evidence and user approval

Obtain a suitable bare-earth or locally surveyed elevation surface and an authoritative/local drainage inventory (including culverts, channels, and altered connections); confirm one of the terrain candidates or provide a sourced outlet; review the depression-fill changes and test sensitivity to hydrologic conditioning; then present the proposed real-data solver integration for approval. **Do not modify the flood solver or run a real-geography flood scenario until the user approves the outlet and model assumptions.** The existing synthetic demo stays available. Keep the simulation engine separate from PyQGIS.

## India-wide multi-hazard architecture audit — proposal only

- Read the India-wide multi-hazard platform prompt and audited the README, handoff, technical/research/simulation/hydraulic-engine/data-source/ML/QGIS/architecture/roadmap/status documents; backend, frontend, QGIS utilities, existing tests, environment examples, and local flood/catchment metadata were reviewed.
- Added `docs/india_multi_hazard_platform_architecture.md`. It records implemented, partial, proposed, and unvalidated components; lays out the region-independent event-driven design, hazard contracts, data quality, storage, API, multi-hazard impacts, evacuation, security, validation strategy, phases, and unresolved questions.
- The architecture recommends a modular monolith with an asynchronous/event-driven job boundary as a **proposal** based on the prompt’s preference for the simplest architecture that supports the requirements. It does not authorize implementation or select the final flood solver.
- Existing reusable components: standalone NumPy flood demonstrator and tests; dummy synthetic weather scenarios; Chalakudy reference configuration; provisional DEM-derived catchment preparation and styled QGIS project; minimal FastAPI health endpoint and MongoDB connection shell; static React/Cesium shell.
- Not implemented: regional asset catalog, data-quality/ingestion pipeline, event orchestration or job workers, flood solver benchmark adapter, six non-flood hazard engines, impact/exposure, multi-hazard interaction, evacuation, verified advisories, or trained/validated ML.
- Local data caveats remain unchanged: Copernicus GLO-30 is a roughly 30 m DSM; drainage is DEM-derived; C1/C2/C3 are provisional and unaccepted; no real-geography flood simulation was performed.
- Security audit found `backend/.env.example` has an identifiable Atlas host/account target, unlike the generic root `.env.example`, and this conflicts with the prior architecture note that examples are placeholders. Sanitize before sharing; rotate credentials if a live secret was ever present. This task did not edit environment examples or inspect remote account state.
- No code, tests, synthetic simulation outputs, candidate catchments, or GIS outputs were changed. Tests were not run during this architecture audit. The architecture document is a proposal for review; implementation remains unstarted and requires separate approval.

## Chalakudy backend Phase 0 audit and Android integration plan

- Completed a documentation-only audit of the actual flood solver, CLI, raster handling, tests, FastAPI surface, MongoDB setup, local GIS scripts/artifacts, and current Android-facing gaps. See [backend_audit.md](backend_audit.md) for the detailed inventory, solver behavior, risks, phased plan, acceptance criteria, and approval gates.
- Added [android_backend_integration.md](android_backend_integration.md) as a draft contract. It distinguishes the implemented `GET /api/health` route from all proposed region/scenario/prediction endpoints, and records proposed units, CRS and timestamp conventions, auth, error/status models, map-output options, alert boundaries, and shared-Atlas coordination needs.
- The existing NumPy engine is confirmed as a closed-boundary raster local-inertial approximation with uniform rainfall and scalar Manning roughness. Existing arithmetic mass balance for the synthetic run is documented in the audit; it is not a Chalakudy validation result. No hydraulic engine is selected.
- The Copernicus GLO-30-derived terrain and DEM-derived drainage/catchments remain provisional; C1/C2/C3 have no accepted outlet. No real-geography flood simulation was run.
- No source code, tests, solver behavior, simulation output, catchment, GIS output, environment file, or database collection was changed. No tests were run because this deliverable is documentation only. The prior test/launch evidence recorded above is not re-reported as a fresh run in this phase.
- No Android project or agreed API/database contract was available in the repository. No Android developer was contacted. Do not alter shared Atlas collections or freeze prediction/map schemas before coordination.
- **Status at the end of Phase 0:** the next work item was the geographic evidence review and benchmark planning. Phase 1 review is recorded below; Android auth/API/database/map coordination, engine selection, solver replacement, outlet acceptance, real-data simulation, and API/database writes remain pending their respective decisions.

## Chalakudy geographic foundation — Phase 1 review

- Reviewed cached Copernicus GLO-30 source and processed terrain using QGIS-bundled GDAL. Verified source tile dimensions/CRS/resolution, projected EPSG:32643 30 m grid, common alignment, bounds, and NoData metadata. The processing context is about 31.89 × 28.89 km and is not an accepted hydraulic domain.
- Independently recomputed raw-to-conditioned terrain changes: 114,741/1,023,669 valid cells (11.2088%) rise by more than 1 cm; maximum rise is 16.110 m. Candidate-level conditioning effects remain material.
- Rechecked C1/C2/C3 GeoJSON validity and areas in EPSG:32643 against raster-cell counts; each matches within 3 m². Areas remain 2.2113, 2.3931, and 4.1085 km²; all candidates remain unaccepted.
- Checked current official evidence leads: Kerala LRIS lists drainage/canal/micro-watershed layers but no inspectable download metadata was available in the page; KSDMA lists statewide return-period rasters, which are contextual hazard data rather than outlet validation; CWC's 2018 report offers larger Chalakudy basin/Arangali context, not small urban subcatchment evidence. Links and scale cautions are in [chalakudy_geographic_foundation.md](chalakudy_geographic_foundation.md).
- No drainage vectors were acquired, no catchment or outlet was accepted, and no real-geography simulation was run. No source raster, existing GIS output, solver, or synthetic demo was modified. No software tests were run; the verification was read-only GIS metadata/geometry arithmetic.
- **Current phase:** Phase 1 review complete; geographic approval gate remains open pending a defined pluvial-versus-riverine target and authoritative/local drainage and boundary evidence. Phase 2 synthetic/analytical benchmark preparation can proceed separately; engine selection and real-data simulation remain gated.

## Hydraulic benchmark Phase 2 — preflight and NumPy checks

- Checked standard Windows install locations, PATH, uninstall registry entries, and the repository. No HEC-RAS/RAS Mapper or LISFLOOD-FP installation/source was found. Visual Studio 2022 Build Tools, MSVC x64 19.44, and CMake 3.31.6 are installed; they require the VS developer environment rather than ordinary PATH lookup.
- Verified current install/build prerequisites from official sources: HEC-RAS 7.0.2 Windows package is 184 MB (Windows 10/11 x64; free public use, no HEC user support for non-USACE users); LISFLOOD-FP 8.1 source is available from Zenodo and its published Windows build requirements are already present. No packages were installed or downloaded. Full details and license caveat are in [hydraulic_engine_evaluation.md](hydraulic_engine_evaluation.md).
- Checked the analytical kinematic-plane reference formula and calculated baseline values: downstream depth 0.040182 m, arrival 80.37 min, and steady outlet flow 1.666667 m³/s for the proposed forcing and plane. These are analytical references, not hydraulic model outputs.
- Ran two in-memory exact checks with the preserved NumPy solver on 20/10/5 m grids: flat closed-domain 30 mm/h rain for 1 h reached 0.03 m depth with ~`3.6e-10 m³` mass residual; a fully wet plane at constant free-surface elevation remained unchanged for 600 s with zero mass residual. These check source accounting/rest-state only, not dynamic flood-wave accuracy.
- No engine benchmark ran: external engines are unavailable, and the unchanged NumPy solver has closed boundaries and cannot represent the common case's free outfall or report outlet flux/cell velocity. Do not call this a three-engine comparison.
- No solver code, tests, synthetic demo, or GIS output changed. Software test suite was not run; only the two in-memory checks above ran. Phase 2 remains incomplete and requires HEC-RAS availability plus a decision whether to omit the current NumPy candidate from the open-outlet case or separately authorize an isolated benchmark adapter. LISFLOOD-FP still requires its source release to be acquired and built before simulation.

## Hypothetical scenario runner implementation

- Added `backend/run_hypothetical_scenario.py`, a separate CLI that resolves the existing dummy Moderate/Heavy/Extreme/Custom weather scenarios and invokes the existing demo runner on its synthetic bowl. It writes a new timestamp-and-ID directory under `outputs/hypothetical_scenarios/`, including the existing GeoTIFF/GIF outputs and a `scenario.json` manifest. Each manifest distinguishes hypothetical synthetic forcing from observations/forecasts, sets `location: null`, records model selection as pending, and lists all generated snapshots.
- Added finite-number validation to `backend/weather/models.py`; previously NaN rainfall rate/duration passed the positive-only check. Temperature/humidity are retained as context and explicitly marked unused by the solver.
- The existing `backend/floodsim/solver.py`, `backend/run_flood_demo.py`, `run_flood_demo.ps1`, synthetic demo output folders, and QGIS utilities were not changed. The scenario command does not call QGIS, an external weather service, FastAPI, or a database.
- Verification: `.venv-flood/Scripts/python.exe -m unittest discover -s tests -v` from `backend/` — **17 tests passed**. The four new tests cover non-finite custom inputs, actual subprocess output/provenance, distinct run folders, and invalid post-rainfall duration.
- CLI acceptance run: `outputs/hypothetical_scenarios/run_20261114T055600305511Z_dca72c77`; custom 30 mm/h × 30 min on a synthetic 16 × 16 grid at 10 m; 900 steps; 0.061048 m peak depth; 384 m³ rainfall input; residual `−4.89e−12 m³`. All 9 files listed by `scenario.json` were verified present. This confirms execution and artifact generation only, not hydraulic validity or Chalakudy performance.
- Updated `README.md`, `docs/simulation_methodology.md`, `docs/implementation_status.md`, and `docs/implementation_roadmap.md` to describe this implemented path and preserve the pending engine/domain gates. The only `.docx` found is a Review 1 report for a separate indoor building safety/evacuation project, so it was not edited as if it documented the Chalakudy flood system; no matching academic flood report was found in the repository.
- **Current status:** a runnable hypothetical synthetic scenario path is implemented and tested. The solver is still unselected; no real Chalakudy scenario, real weather ingestion, API scenario management, or Atlas/PostGIS result persistence exists. Next engineering work should address the approved hydraulic benchmark/install decision before treating this solver as a production engine.

## Master prompt audit and hydraulic benchmark harness — 2026-11-27

- Re-audited the repository, tests, CLI workflows, solver/raster code, QGIS tools, FastAPI/Mongo shell, frontend shell, documentation and Git status. The repository currently has no commits; project files are untracked on the existing `main` branch. No files or data were reset, staged, committed, or moved.
- Added `backend/run_hydraulic_benchmarks.py`. It runs three tests without changing `backend/floodsim/solver.py`: (1) uniform rain on flat terrain against exact rainfall depth/volume for a fixed 120 m domain at 16²/32²/64² cells; (2) a constant-free-surface still-water plane; and (3) a qualitative downslope-centroid diagnostic. JSON contains configuration hash, Python/NumPy/platform, runtime, numerical metrics, and explicit unsupported statuses.
- CLI run: `backend/.venv-flood/Scripts/python.exe backend/run_hydraulic_benchmarks.py --grid-sizes 16 32 64`. Output: `outputs/hydraulic_benchmarks/benchmark_20261127T123734Z.json`, configuration SHA-256 `ab62776b85e70dc3ec68f93cc867b3d7029490b989e788a87d7ce9f9e351993f`. Flat-rain depth error was about 1.08e-19 m on each grid; mass residual was about -1.78e-15 m³. Still-water depth change and residual were zero. Downhill centroid moved 0.681 cells with zero mass residual. The two unsupported cases are open-outlet drainage and published flood-wave comparison.
- The output is a manufactured numerical check, not a published benchmark, cross-engine comparison, Chalakudy run, calibration, or validation. The qualitative downslope case does not establish accuracy or convergence.
- Current external-engine acquisition preflight: `vswhere` found Visual Studio 2022 Build Tools and its bundled CMake/MSVC files. HEC-RAS and LISFLOOD executables were not found in their standard program directories/PATH. The LISFLOOD-FP 8.3 record (73.9 MB, accepted 2026-10-13) is the newer release; its published build instructions describe Linux/NVIDIA GPU or macOS Apple Silicon, not this Windows environment. WSL returned access denied and `nvidia-smi` was unavailable. The 8.2 Zenodo source bundle is 348.1 MB. Zenodo software-record license metadata and the linked 8.3 repository's GPL-3.0 statement are inconsistent, so pin/reconcile exact source/license before acquisition. HEC-RAS 7.0.2 offers a native Windows 10/11 64-bit package (184 MB), public use without charge and no HEC support for non-USACE users. No external engine was installed or downloaded.
- **Tests:** 6 focused benchmark tests passed. Full backend suite rerun after the changes with `.venv-flood/Scripts/python.exe -m unittest discover -s tests -v` from `backend/`: **23 tests passed**.
- Updated `README.md`, `docs/implementation_status.md`, `docs/implementation_roadmap.md`, `docs/backend_audit.md`, `docs/hydraulic_engine_evaluation.md`, `docs/data_sources.md`, `docs/ml_methodology.md`, and `docs/technical_proposal.md`; created `docs/technical_architecture.md`. No solver, demo outputs, candidate catchments, or DOCX file changed. The only DOCX remains unrelated to the flood project.
- Remaining: published benchmark fixtures and cross-engine adapters/runs, engine and license selection, complete data registry/ingestion, event schema, hydrology interface, ML infrastructure, real-data gates, APIs, PostGIS, exposure, safe zones, and functional frontend integration.
- Pre-existing configuration follow-up remains: the earlier audit flagged an identifiable Atlas target in `backend/.env.example`; that file was not changed in this milestone. Review/sanitize it before distributing the repository, and rotate credentials only if a real credential was ever used there.
