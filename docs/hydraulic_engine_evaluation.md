# Hydraulic engine evaluation — Chalakudy digital twin

**Status:** evaluation only; no final engine selected  
**Research checked:** 2026-11-14  
**Scope:** current NumPy solver, HEC-RAS 2D, and LISFLOOD-FP

This report inspects the current implementation and assesses the two external candidates against documented equations, workflows, and benchmark evidence. It does not change the flood solver, synthetic demo, C1/C2/C3 candidates, or GIS outputs. No real Chalakudy flood run was performed and no hydraulic software was installed.

## 1. Existing Python/NumPy solver

### Architecture and inputs

`backend/floodsim/solver.py` implements a raster-based, explicit-in-time **local-inertial approximation** using NumPy arrays. It stores depth at cells and east/north unit-width discharge at cell faces. `backend/run_flood_demo.py` supplies either its locationally agnostic synthetic bowl or a projected, square-cell, single-band GeoTIFF and writes GeoTIFF snapshots and diagnostics. The solver itself has no QGIS or GDAL dependency.

Rainfall is a single spatially uniform effective intensity in mm/h, applied as a source while `t < rain_duration_s`. It has no rainfall time series or spatially varying rainfall input. There is no infiltration, evaporation, interception, sewer, drain, building, or channel process. Roughness is one scalar Manning `n` for the full domain; the demo passes `n=0.05`.

### Equations and numerical update

The implementation represents mass conservation and the local-inertial momentum approximation:

```text
∂h/∂t + ∂qx/∂x + ∂qy/∂y = r
∂qx/∂t + g h ∂(h+z)/∂x + g n² |qx| qx / h^(7/3) = 0
∂qy/∂t + g h ∂(h+z)/∂y + g n² |qy| qy / h^(7/3) = 0
```

It omits the convective-acceleration/advection terms of the full depth-averaged shallow-water equations. Therefore it is not a full SWE solver. The code updates face discharges using the local water-surface gradient and a semi-implicit Manning-friction denominator, then updates cell depth by face-flux divergence plus rainfall. Its interface depth is the maximum adjacent cell depth with a small floor; this is an implementation approximation, not a sub-grid terrain reconstruction. The scheme should not be described as numerically identical to LISFLOOD-FP ACC merely because both use a local-inertial equation family.

### Boundaries, wetting/drying, data masks, and mass

- **Boundary conditions:** all four exterior edges are closed (zero discharge). There is no open outlet, prescribed inflow, stage boundary, or boundary-flux output. This makes the current implementation unable to represent catchment discharge from an outlet.
- **Wetting/drying:** momentum faces are suppressed only when both adjacent cells have depth at or below `1e-7 m`; depth is clipped to zero after a negative-depth guard. There is no separate calibrated wetting-front parameter or documented well-balanced wet/dry treatment.
- **NoData/mask:** input elevations must all be finite. The GeoTIFF reader rejects a raster containing any declared NoData cells, and `simulate` has no active-cell mask. The solver cannot preserve irregular study-area boundaries or internal NoData holes.
- **Mass:** outgoing face volumes are scaled by a per-cell donor limiter so calculated outflow cannot exceed water available in that cell during the step. Since external edges are closed, the result reports `final volume − (initial volume + integrated rainfall volume)`. This is an end-of-run residual; it does not report a time series of budget terms or boundary discharge. Existing unit tests cover closed-domain rain-volume conservation, downhill movement, nonnegative depth, and snapshots; they do not establish benchmark accuracy.
- **Stability:** steps are bounded by a global estimate using a wave speed based on maximum depth plus the maximum internal-face `|q|/h`, a user CFL (default 0.35), a maximum step, the next rainfall transition, and the next output time. Negative depth below `−1e−9 m` raises. This is a useful safeguard, not a proof of convergence. There is no automated grid/time-step convergence evidence, velocity output, wet-front benchmark, open-boundary balance test, or solver comparison yet.

**Assessment:** suitable as a transparent closed-basin demonstrator and candidate for controlled testing. It is not yet a general rainfall-runoff catchment model, and in its current form it cannot run the proposed outlet benchmark or provide the hydraulic boundary flux, arrival-time, and velocity evidence needed to compare it fully with the other engines.

## 2. HEC-RAS 2D

| Topic | Assessment |
|---|---|
| Governing equations / numerics | Current HEC documentation describes a 2D diffusion-wave set and full shallow-water equation options. HEC-RAS 6.6/7 docs distinguish diffusion wave, SWE-ELM (Eulerian-Lagrangian advection), and SWE-EM (Eulerian, more momentum-conservative). HEC-RAS 2D uses a finite-volume mesh that supports polygonal cells; computational cell faces carry flow and cell-center water surfaces are calculated. Equation choice matters: the diffusion-wave default omits local and convective acceleration; HEC recommends full SWE for rapid waves, structures, mixed regimes, and other strongly dynamic flows. |
| 2D, rain, infiltration | Native 2D unsteady flow. Precipitation is supported as gridded or gage-derived input. Loss methods include Deficit and Constant Loss, SCS Curve Number, and Green-Ampt. The official technical reference says infiltration is subtracted from the rainfall hyetograph and is not computed from surface-water depth; that process representation must be judged for the intended case. |
| Boundary conditions | 2D external boundary lines can use flow hydrographs, stage hydrographs, normal depth, or rating curves. Normal depth/rating-curve are outflow-only; flow and stage hydrographs can enter or leave. Internal precipitation and other inputs are also documented. |
| Terrain and CRS | RAS Mapper imports GeoTIFF and other raster formats, builds a project terrain, and derives elevation-volume and face hydraulic-property relationships. Terrain, mesh alignment, breaklines, roads, levees, channels, and projection are explicit modeling decisions. A nominal cell size does not resolve a channel or barrier unless the geometry/face representation captures it. |
| Wetting/drying, resolution, timestep | Dry starts and wetting fronts are supported; official guidance stresses joint cell-size/time-step refinement and suggests Courant near 1 for dry starts or rapidly varying waves. Stable/accurate allowable timestep depends on equation set and case; full SWE generally needs smaller steps than diffusion wave. There is no single defensible resolution for Chalakudy before channel/urban detail and sensitivity tests are known. |
| Automation / Python | Windows is the current supported desktop platform. HEC-RAS has historically exposed a RAS Controller/COM automation interface, and Python can drive Windows automation or process runs, but a current version-specific supported Python API and unattended 2D workflow were not established from the current official documentation checked here. Treat automation as a feasibility item to smoke-test against the exact HEC-RAS release, not as an assumed turnkey API. |
| Outputs | Plan results are stored in HDF5; RAS Mapper creates depth, velocity, and water-surface maps and can export GeoTIFF rasters and vector contours. Dynamic maps can animate configured mapping intervals. HDF5 is machine-readable, though extraction outside HEC requires respecting mesh/result metadata. |
| Installation / licensing | As checked on 2026-11-14, USACE lists HEC-RAS 7.0.2 for Windows 10/11 64-bit; the installer is 184 MB (432 MB for example projects). Use is available without charge to non-USACE users; official support is not provided to non-USACE users. This is a relatively accessible desktop installation, but compatibility and local staff expertise still matter. |
| Performance / evidence | Diffusion wave is documented as faster and inherently more stable than SWE in many applications; SWE-EM may need smaller steps and longer runtime. HEC publishes an updated Verification and Validation document and reports its performance against the Environment Agency 2D benchmarks. These are useful credibility materials, but do not validate a Chalakudy setup or its data. |

HEC-RAS is the broadest equation/boundary-condition candidate here and includes official verification material. Its flexibility increases the need to freeze model choices (equation set, mesh, friction, rainfall losses, and boundary data) so a benchmark does not compare different physics inadvertently.

## 3. LISFLOOD-FP

LISFLOOD-FP is a family of releases and solver formulations, not one equation option. Its current research line includes the older raster ACC/diffusive solvers and the v8.x full shallow-water FV1 and DG2 solvers. A comparison must identify exact version, solver switch, build, precision, and CPU/GPU path.

| Topic | Assessment |
|---|---|
| Governing equations / numerics | The ACC local-inertial solver retains local acceleration and neglects convective acceleration, using a staggered raster arrangement and hybrid finite-difference/finite-volume updates with Manning friction. The diffusive solver omits both acceleration terms. LISFLOOD-FP 8.x also includes first-order finite-volume FV1 and second-order discontinuous Galerkin DG2 solutions of the full 2D SWE. ACC is intended for gradually varying, subcritical flows over sufficiently rough surfaces; published documentation cautions that full SWE is needed for dam breaks, flash floods in steep terrain, supercritical flow, shocks, or very smooth surfaces. |
| 2D, rain, infiltration | 2D floodplain flow is a core function. The v5.9.6 manual documents spatially uniform time-varying rainfall over all cells and spatially uniform infiltration; the 8.1 governing mass equation includes prescribed rainfall. Exact spatially variable rain and infiltration support differs across release/solver; confirm it in the selected 8.1 build and its supplied user guide before a production setup. Do not infer that the catchment-scale LISFLOOD hydrology model and LISFLOOD-FP share the same soil-process capabilities. |
| Boundary conditions | The 5.9.6 manual documents zero-flux `CLOSED`, free/uniform-flow `FREE`, fixed surface elevation `HFIX`, and time-varying `QVAR`, plus point sources and time-varying boundary data. The raster boundary approach aligns well with a small rectangular benchmark. Verify boundary keywords and signs against the 8.1 build. |
| Terrain and CRS | Raster DEM is native. The Bristol manual describes Arc/Info ASCII grid input and advises projected metric coordinates for many use cases; its older manual quotes 25–100 m as typical rural-floodplain resolution and smaller for urban cases, while stressing DEM vertical accuracy and data quality. That is guidance, not a fixed model requirement. CRS, raster header, nodata convention, and coordinate assumptions must be normalized for the exact build. |
| Wetting/drying, resolution, timestep | ACC includes wet/dry optimization and adaptive time stepping; the full FV1/DG2 solvers include a well-balanced wetting/drying treatment. Numerical constraints differ by scheme. Published sources compare solver accuracy and scalability; these do not guarantee stable operation for our DEM/parameters without refinement tests. |
| Automation / Python | The documented workflow is command-line execution using parameter/text files and raster inputs/outputs. Python can orchestrate runs with subprocess and parse or convert outputs; no native Python API was established from the official sources reviewed. This is a clean adapter boundary, but preprocessing, compiler/runtime configuration, and version-specific output parsing are integration work. |
| Outputs | The legacy manual describes ASCII raster results (depth, velocity/discharge at faces, summaries, hydrographs, and mass diagnostics). The 8.x paper describes model and post-processing tools; plan on converting/validating the native grid outputs to GeoTIFF for project GIS products. Do not treat an ASCII grid as fully CRS-aware without preserving its header and an explicit CRS sidecar/metadata. |
| Installation / licensing | The Bristol page calls LISFLOOD-FP a non-commercial research code. v8.1 is published as a 63.9 MB source archive on Zenodo. The 8.1 paper states GPLv3 while describing non-commercial use, wording that should be checked against the exact archive's LICENSE/README before any redistribution or commercial use. Building source requires the applicable C++ toolchain; GPU builds add CUDA/toolchain and compatible hardware requirements. No package was installed in this evaluation. |
| Performance / evidence | Published v8.1 results report the uniform ACC GPU version 2–28× faster than the compared CPU predecessor on tested cases and a non-uniform GPU solver speedup up to 320× versus uniform GPU in selected cases; these are study-specific hardware/case results, not project runtime guarantees. v8.0 papers report Environment Agency benchmark tests and real-event applications. Benchmark suitability is strong, though the exact solver formulation still needs to match the required flow regime. |

LISFLOOD-FP is particularly relevant as a like-family comparator for the current local-inertial solver, while its full-SWE solvers allow a higher-fidelity comparison within the same model family. The main uncertainties are release/build setup, licensing interpretation, modern rainfall/loss details, and how much its raster terrain representation can support the intended urban/channel detail.

## 4. Common benchmark design

Use a **small synthetic 2D plane with a defined free outlet** as the common first benchmark, then add published tests that probe flow regimes outside the plane assumptions. This is verification of numerical behavior, not a model of Chalakudy.

### Defined plane case

- **Domain:** 1,000 m in the downstream x direction by 200 m across y; planar bed `z(x,y) = 0.005 (1000 − x)` m, so the floor drops 5 m toward the downstream edge. This is a deliberately simple, non-geographic fixture.
- **Grid family:** square aligned cells at 20 m, 10 m, and 5 m (50×10, 100×20, 200×40). The across-slope sides and upstream boundary are closed; the downstream edge is a free outfall. The final elevation plane and all cell centers/edges are fixed and written once for all models.
- **Forcing:** dry initial condition, spatially uniform effective rainfall of 30 mm/h, applied long enough to pass the wetting front through the domain (start with 2 h; extend if needed to reach the analytical steady profile). No infiltration, evaporation, or other losses.
- **Roughness:** uniform Manning `n = 0.04 s m^(-1/3)` in all three candidate runs.
- **Outlet:** free outfall at the low-x-gradient downstream boundary (the eastern edge); no imposed stage or incoming discharge. Record actual outlet discharge over time. If an engine's “free” boundary cannot represent the same condition, declare the case non-comparable and configure a matched normal-depth/free-outfall condition with the resulting difference documented.
- **Reference:** analytical steady kinematic-wave plane solution, used only for this gradually varied, uniform-slope rainfall case. With rainfall rate `r` and downstream distance `x`, unit-width discharge is `q(x)=r x`; depth is `h(x)=[n r x / sqrt(S)]^(3/5)` and depth-averaged velocity is `u=q/h`. The wetting-front arrival for the kinematic-wave solution is `t_a(x) = [x n / (sqrt(S) r^(2/3))]^(3/5)` (equivalently derive from its characteristics; independently check units/derivation in the benchmark implementation before treating as a reference value). Domain runoff at steady conditions is `Q_out = r L W`; integrate the spatial depth profile for stored volume. The analytical reference is for the kinematic-wave approximation, so it is a diagnostic for low-inertia behavior, not ground truth for the full SWE. The full-SWE models should be compared to this with that model-form difference explicit.

**Important solver gap:** HEC-RAS and LISFLOOD-FP document open-boundary options. The current NumPy solver has only closed edges and cannot run this test as specified. Do not change it under this evaluation scope. A later approved benchmark step must either add a separately versioned outlet-capable test implementation/adapter or report the existing solver as unable to participate; silently closing the outlet would invalidate the comparison.

### Published test extensions

After the plane sanity case, use the Environment Agency's 2D benchmark suite—especially Test 4 (flood-wave propagation over an extended floodplain) and Test 8A (rainfall-driven urban flooding)—and the documented HEC-RAS verification/validation set. These supply tests for propagation, obstructions, and rainfall beyond the kinematic plane. Confirm the benchmark input package is complete and licenses permit use before implementation. Use only tests that all three candidates can configure with matched conditions.

### Metrics and fairness protocol

1. **Mass budget:** initial volume + rainfall + prescribed inflow − infiltration/other losses − cumulative outlet flux − final volume; report absolute and relative residual per output time and at final time. Rain/inflow/outflow units and signs must be reconciled before comparison.
2. **Depth:** peak depth and RMSE/MAE of depth against the analytical reference at the same physical output times; also compare maximum-depth surfaces after conservative resampling.
3. **Velocity:** maximum depth-averaged velocity and spatial/time error where the benchmark supplies a reference. Do not compare current NumPy velocity until its face fluxes are exposed/normalized to cell-centered velocity.
4. **Extent:** calculate wet area using a predeclared common depth threshold (e.g. 0.01 m), then compare intersection-over-union and boundary displacement on a shared evaluation grid. Repeat at 0.01 and 0.05 m to show threshold sensitivity.
5. **Arrival:** first time depth exceeds the same 0.01 m threshold at fixed cross-sections/cells, sampled/interpolated to common physical time points; report absolute and relative timing error.
6. **Runtime:** same workstation, software versions, compiler/build, precision, CPU core count, warm/cold cache protocol, and output interval. Report preprocessing separately from solver runtime and record peak memory. GPU runs are a separate track; do not compare GPU against CPU as if hardware were equal.
7. **Stability/convergence:** run each model at all three grids; refine the time step along with space resolution. Compare successive-grid change in mass residual, peak depth, extent, arrival, and runtime. Record CFL/max Courant, minimum/maximum internal timestep, negative depths, solver warnings, and failed cells. A stable run is not necessarily an accurate/converged run.
8. **Configuration parity:** identical elevation samples, units/datum, wet/dry threshold interpretation, roughness, rain hyetograph, initial state, boundary segments, output times, and metric definitions. Preserve native outputs and input hashes. Where solvers cannot represent the same formulation/BC, make separate tracks rather than forcing false parity.

## 5. Candidate comparison

| Criterion | Existing NumPy | HEC-RAS 2D | LISFLOOD-FP |
|---|---|---|---|
| Equation level | Local-inertial approximation only | Diffusion wave or full SWE (two SWE schemes) | Diffusive, local-inertial ACC, full-SWE FV1/DG2 and related schemes depending on release |
| Rainfall / loss | Uniform effective rain; no losses | Spatially gridded/gage precipitation; three documented loss methods, with rain-hyetograph loss formulation caveat | Rain-on-grid; older manual documents uniform rain/infiltration; modern build capabilities need exact verification |
| Boundary capability | Closed only | Flow/stage hydrograph, normal depth, rating curve | Raster edge/point boundary types including closed/free/fixed stage/variable flow in documented manual |
| Terrain workflow | Finite, square, single-band projected raster; no NoData | GIS terrain and polygonal mesh with sub-grid cell/face terrain properties | Raster DEM and raster-friction workflow; input/output grid conventions need build-specific checks |
| Numerical diagnostics | Final closed-domain rain mass residual; no velocity/output boundary flux | HDF5 outputs, mapping, built-in diagnostics and official V&V sources | Native depth/velocity/discharge outputs and model diagnostics; published benchmark suites |
| Automation | Native Python, QGIS-independent | Windows desktop; script/COM path needs current-version confirmation | Command-line/model files; Python subprocess adapter is straightforward conceptually |
| Access / burden | Already present, no install | Free download, Windows; 184 MB installer, support caveat | Research source archive; compile/toolchain burden; license wording review |
| Main scientific concern | Simplified, unbenchmarked, closed domain, no masks/outlet | Setup complexity and model-form/configuration choices; not validated for this local dataset | Multiple solvers and version-specific behavior; ACC regime limitations; input/output preprocessing |

## 6. Data limitations and scientific risks

- The current Chalakudy terrain is Copernicus GLO-30 **DSM**, approximately 30 m, processed in EPSG:32643. It includes surface objects and is not a surveyed bare-earth channel/city DTM. It cannot resolve many curbs, drains, culverts, narrow channels, road embankments, underpasses, or building openings.
- The terrain-derived flow lines and C1/C2/C3 are provisional hydrologic products, not an authoritative drainage inventory. No outlet has been accepted. Do not use one as a hydraulic outfall until verified.
- No local high-frequency rain gauge/validated hyetograph, discharge hydrograph, channel survey, infiltration/soil/land-cover parameterization, sewer network, observed flood depth, or independently mapped flood extent has been established in this project. Dummy weather scenarios remain hypothetical.
- Resolution does not equal vertical accuracy. DEM vertical datum, channel bathymetry, surface-to-bed correction, and hydro-conditioning need review. Altered or missing urban drainage may change both catchment and flood routing materially.
- Manning roughness, initial moisture/effective rainfall, boundary stage/flow, wet/dry threshold, buildings, and drainage structures can dominate modeled depth and arrival. Sensitivity ranges and provenance are required.
- A benchmark pass verifies numerical behavior for specified cases; it does not prove performance on a local event. Calibration and independent event validation remain essential before impact prediction claims.

## 7. Recommendation and next action

**Do not select a final hydraulic engine yet.** The candidates represent different governing equations and data/automation workflows; an integration convenience or a benchmark win on one flow regime would not settle suitability across Chalakudy's fluvial and pluvial hazards.

Recommended next step: approve and implement the small plane benchmark harness and a published benchmark subset as an isolated evaluation package, with immutable inputs and normalized result metrics. First resolve the current solver's inability to represent an outlet and export velocities/boundary flux; keep this as a separate proposed change to the preserved demo solver. Then install/run HEC-RAS and LISFLOOD-FP only after their current license/build and exact automation workflows are confirmed. Compare the NumPy local-inertial version only on tests it can physically represent, and use HEC-RAS full SWE plus LISFLOOD-FP FV1/DG2 as full-SWE reference candidates where appropriate. After code verification, acquire reliable local drainage, terrain, rainfall, and validation evidence before any real-data simulation.

Questions to resolve before selection:

- Is the intended first operational hazard pluvial street flooding, riverine flooding, or both? What processes must be represented (rainfall runoff, river inflow, infiltration, drains, culverts, buildings)?
- Can a surveyed/authoritative downstream stage or flow hydrograph and outlet be obtained? Who will verify candidate catchments and channel/drain connections?
- What bare-earth terrain resolution/vertical accuracy and channel bathymetry are available for the pilot?
- Which historical flood event has sufficiently timed rainfall, discharge/stage, and mapped flood extent/depth for independent validation?
- What local hardware and operational runtime target are required, and are Windows-only or source-build workflows acceptable?
- Which solver-specific license terms apply to the exact build and intended use?

## 8. Sources checked

Access date for the web sources below: **2026-11-14**. Product-version pages can change; preserve downloaded manuals/release numbers when the benchmark is implemented.

### USACE HEC-RAS

- [HEC-RAS hydraulic equations and technical reference](https://www.hec.usace.army.mil/confluence/rasdocs/hecras/latest/technical-reference/hydraulic-equations) — equation family and technical theory.
- [HEC-RAS 2D computation options (6.6)](https://www.hec.usace.army.mil/confluence/rasdocs/r2dum/6.6/running-a-model-with-2d-flow-areas/2d-computation-options-and-tolerances) — DWE, SWE-ELM, SWE-EM and computational tradeoffs.
- [HEC-RAS 2D external boundary conditions (6.4)](https://www.hec.usace.army.mil/confluence/rasdocs/r2dum/6.4/boundary-and-initial-conditions-for-2d-flow-areas/external-boundary-conditions) — 2D boundary types and directionality.
- [HEC-RAS precipitation and infiltration](https://www.hec.usace.army.mil/confluence/rasdocs/ras1dtechref/latest/overview-of-optional-capabilities/modeling-precipitation-and-infiltration) — rainfall inputs and infiltration model caveat.
- [HEC-RAS mesh development (6.6)](https://www.hec.usace.army.mil/confluence/rasdocs/r2dum/6.6/development-of-a-2d-or-combined-1d-2d-model/development-of-the-2d-computational-mesh) and [grid size/time step guidance](https://www.hec.usace.army.mil/confluence/rasdocs/r2dum/latest/running-a-model-with-2d-flow-areas/selecting-an-appropriate-grid-size-and-time-step) — finite-volume mesh, sub-grid hydraulic properties, convergence guidance.
- [HEC-RAS downloads](https://www.hec.usace.army.mil/software/hec-ras/download.aspx) — current release, platform, installer size, fee/support terms.
- [HEC-RAS 2D result/GeoTIFF documentation](https://www.hec.usace.army.mil/software/hec-ras/documentation/HEC-RAS_Mapper_Users_Manual_v6.5.pdf) — HDF5 and GeoTIFF map outputs.
- [HEC-RAS verification and validation document](https://www.hec.usace.army.mil/software/hec-ras/documentation/RD-52_HEC-RAS%20Verification%20and%20Validation.pdf) and [HEC 2D benchmark overview](https://www.hec.usace.army.mil/confluence/rasdocs/hgt/latest/reference-documents) — model verification/validation references.

### LISFLOOD-FP

- [University of Bristol LISFLOOD-FP project page](https://www.bristol.ac.uk/geography/research/hydrology/models/lisflood/) — purpose, scope, and non-commercial research-code characterization.
- [LISFLOOD-FP 8.1 technical paper (Geoscientific Model Development, 2023)](https://gmd.copernicus.org/articles/16/2391/2023/) — equations, ACC/diffusive/full-SWE solvers, wet/dry optimization, GPU/non-uniform grid results, source availability and license statement.
- [LISFLOOD-FP 8.0 technical paper (2021)](https://gmd.copernicus.org/articles/14/3577/2021/) — DG2/FV1/ACC formulations, stability/regime discussion, Environment Agency tests and GPLv3 publication statement.
- [LISFLOOD-FP v8.1 Zenodo source record](https://zenodo.org/records/6912932) — published source archive (63.9 MB), release record, and linked researchers.
- [Bristol LISFLOOD-FP user manual v5.9.6](https://www.bristol.ac.uk/media-library/sites/geography/migrated/documents/lisflood-manual-v5.9.6.pdf) — older release's raster formats, rainfall, infiltration, boundaries, command-line use, and output conventions. Version-specific claims above are labeled accordingly.
- [Bates et al. 2010, simple inertial SWE formulation](https://doi.org/10.1016/j.jhydrol.2010.07.027) — foundational local-inertial formulation and benchmark performance.

### Benchmark sources

- [Environment Agency: Benchmarking the latest generation of 2D hydraulic flood modelling packages](https://www.gov.uk/government/publications/benchmarking-the-latest-generation-of-2d-hydraulic-flood-modelling-packages) — eight synthetic/physical test cases including flood-wave propagation and rainfall-driven urban flooding.

## 9. 2026-11-27 harness and acquisition-plan update

### Limited harness now implemented

`backend/run_hydraulic_benchmarks.py` runs repeatable checks against the preserved NumPy solver and emits a timestamped JSON report. It keeps a 120 m × 120 m flat domain constant while testing 16², 32² and 64² cells. With 30 mm/h rainfall for 60 s, the exact depth is 0.0005 m and the exact volume is 7.2 m³. In the recorded run, maximum depth error was approximately 1.08e-19 m on each grid, mass residual approximately -1.78e-15 m³, and runtimes about 0.009, 0.009, and 0.017 seconds respectively. A 16² still-water plane had zero depth change and zero mass residual. A qualitative downhill diagnostic moved the water centroid 0.681 cells downslope with zero mass residual.

The flat case is an exact rain-source/accounting check, not a hydrodynamic resolution-convergence test. The still-water plane is a manufactured rest-state check. The downhill case has only a qualitative expectation and no reference solution. The JSON expressly marks open-outlet drainage and a published flood-wave comparison unsupported. No HEC-RAS/LISFLOOD comparison or accepted engine selection has occurred.

Run:

```powershell
backend/.venv-flood/Scripts/python.exe backend/run_hydraulic_benchmarks.py --grid-sizes 16 32 64
```

The run preserves the configuration hash, environment, run time and numerical measurements. It refuses to overwrite an existing JSON report. The workspace contains no Git commits, so this run cannot record a code revision hash.

### Current external engine acquisition/build assessment

Checks performed 2026-11-27 in this Windows workspace:

- `vswhere` located Visual Studio 2022 Build Tools under `C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools`; `VsDevCmd.bat`, MSVC `cl.exe`, and bundled CMake exist there, but are not exposed on the current shell PATH.
- HEC-RAS and LISFLOOD executables were not found in their standard program directories or PATH.
- `wsl --status` returned access denied in this shell; `nvidia-smi` was not found. This does not prove WSL is absent, but the current process cannot verify or use it.

**HEC-RAS acquisition plan:** pin stable HEC-RAS 7.0.2 and its release notes from the official downloads page, record the installer checksum/version, install only after explicit approval, and smoke-test using an included example before creating a small isolated synthetic 2D case. The current official page lists an 184 MB Windows setup for Windows 10/11 64-bit; public use is free, while HEC user assistance is not provided to non-USACE users. The HEC-RAS 2025 preview/beta is not a baseline candidate while its own quick-start identifies unfinished/unstable areas. A later harness adapter must capture equation set (diffusion-wave vs SWE), mesh, boundary/rain setup, output interval, and HDF5/maps; do not assume COM/Python automation until a version-specific smoke test succeeds.

**LISFLOOD-FP acquisition plan:** the latest release record found is 8.3, published 2026-10-13 (73.9 MB). Its release README describes CMake builds for Linux with NVIDIA CUDA or macOS Apple Silicon and notes that the packaged source omits Windows/Intel bundles; it does not document a supported native Windows build. The 8.2 Zenodo archive is 348.1 MB and is an older possible compatibility route, but Windows compilation and exact solver configuration need validation before choosing it. The 8.3 Zenodo record metadata says GPL-2.0-only, while its linked repository LICENSE/README says GPL-3.0; reconcile the exact release's licensing before using or redistributing it. Do not download or build until the execution path and license are resolved. If using 8.3, first verify WSL2/Linux and a supported GPU/toolchain; the present shell cannot verify WSL access or a GPU. If CPU-only Windows is required, perform a small source/version feasibility review of the pinned CPU-capable release before acquiring the 348.1 MB archive.

**Recommended order for an approved feasibility run (not engine selection):**

1. Approve which exact source versions may be acquired and whether license terms permit the project’s academic/future use.
2. Install HEC-RAS 7.0.2 in its supported Windows setup path and pass an included-example smoke test.
3. Resolve LISFLOOD-FP license/version/build path independently; do not equate “source downloadable” with “usable in this Windows runtime.”
4. For each available engine, pin versions, archive source/manual references and checksums, and run a tiny synthetic case to verify input/output automation.
5. Build adapters only for matched cases, beginning with a published reference fixture. Keep the current NumPy solver on its closed-boundary manufactured checks; never force it into the open-outlet comparison.
6. Compare depth, mass balance, extent, arrival, velocity where genuinely exposed, runtime and stability under documented parity/refinement rules. Do not run Chalakudy data before domain/outlet approval.

No installer, source archive, or large software package was downloaded in this update.

### Sources checked 2026-11-27

- [USACE HEC-RAS downloads and support terms](https://www.hec.usace.army.mil/software/hec-ras/download.aspx) — stable 7.0.2 package size, supported Windows versions, public-use terms and support caveat.
- [USACE HEC-RAS quick-start](https://www.hec.usace.army.mil/confluence/rasdocs/hecras/latest/quick-start-guide) — 2025 preview status and installation notes.
- [LISFLOOD-FP 8.3 Zenodo release record](https://zenodo.org/records/13121119) — release date and archive size.
- [LISFLOOD-FP 8.3 source repository](https://github.com/ihaseeburrehman/LISFLOOD-FP-8.3) — source layout, CMake build platforms, supplied tests, and GPL-3.0 license file.
- [LISFLOOD-FP 8.2 Zenodo release record](https://zenodo.org/records/13121102) — archive size and version.
- [LISFLOOD-FP 8.1 Zenodo record](https://zenodo.org/records/6912932) and [8.1 technical paper](https://gmd.copernicus.org/articles/16/2391/2023/) — archived release/license-metadata context; versions and licenses must be pinned to the exact archive.
- [Néelz and Pender 2013 benchmark report (PDF)](https://consult.environment-agency.gov.uk/engagement/bostonbarriertwao/results/appendix-6---neelz--s.---pender--g.--2013--benchmarking-the-latest-generation-of-2d-hydraulic-modelling-packages.-bristol_environment-agency.pdf) — benchmark definitions and test purposes.
- [SWASHES analytic shallow-water benchmark compilation](https://doi.org/10.1002/fld.3741) — analytic solutions across 1D/2D flows, rainfall, friction, transient and steady conditions.
- [Néelz and Pender 2009 HEC-RAS V&V reference overview](https://www.hec.usace.army.mil/confluence/rasdocs/hgt/latest/reference-documents) — official HEC links to verification/validation and UK benchmark reports.

## 9. Phase 2 benchmark preflight — 2026-11-14

### Local availability

The Windows PATH, standard `Program Files` directories, uninstall registry entries, and repository file inventory were checked for HEC-RAS/RAS Mapper and LISFLOOD-FP. No installation or source checkout was found through those checks. Visual Studio 2022 Build Tools are present, including the MSVC x64 toolchain and CMake 3.31.6; `cl` and `cmake` are available after activating the VS developer environment but are not on the ordinary PATH. No software or data package was installed or downloaded.

### Current release/build requirements to review before installation

| Candidate | Verified public package/source | Requirements and constraints | Local status |
|---|---|---|---|
| HEC-RAS | Official download page lists HEC-RAS 7.0.2 Windows setup at 184 MB; example projects are a separate 432 MB download. | Windows 10/11 64-bit. USACE states public use is without charge, with users responsible for their use and no HEC user support for non-USACE users. A 7.0.2 installation would add a desktop application and compute components; package disk footprint after installation was not published on the checked page. | Not found; not installed. |
| LISFLOOD-FP | Official project materials link 8.0–8.1 source and test datasets via Zenodo. The 8.1 paper describes the source as GPLv3; the project page states “for any non-commercial use”, so the exact applicable license terms should be reviewed before use. | Windows compilation requires Microsoft Visual Studio with C++ tooling and CMake; official build guidance says CMake 3.13 or later. This machine has VS 2022 Build Tools, MSVC x64 19.44, and CMake 3.31.6, so the published compiler prerequisites are present. Dataset/source archive sizes were not established during this preflight. | No binary or source checkout found; not installed. Build prerequisites are present. |

Sources checked on 2026-11-14: [USACE HEC-RAS downloads and public-use statement](https://www.hec.usace.army.mil/software/hec-ras/download.aspx), [SEAMLESS-WAVE LISFLOOD-FP source/build instructions](https://www.seamlesswave.com/LISFLOOD8.0), [Windows compilation instructions](https://www.seamlesswave.com/compile_win.html), and [LISFLOOD-FP 8.1 paper/code availability](https://gmd.copernicus.org/articles/16/2391/2023/).

### Benchmarkability ruling

The proposed 1,000 m × 200 m rainfall plane requires a free downstream outfall. The current NumPy implementation enforces closed exterior faces and exposes neither outlet discharge nor cell-centered velocity. It therefore cannot participate in that common case without a separate outlet-capable implementation or a separately approved solver change. Closing the outlet only for NumPy would invalidate configuration parity.

The kinematic-wave reference itself was checked dimensionally and evaluated for the proposed `S=0.005`, `n=0.04`, `r=30 mm/h` case. It gives downstream steady depth **0.040182 m**, unit discharge **0.008333 m²/s**, depth-averaged velocity **0.207387 m/s**, wetting-front arrival at the downstream edge **4,821.9 s (80.37 min)**, steady outlet flow **1.666667 m³/s**, and steady kinematic storage **5,022.8 m³**. Two hours of rain over this 1,000 m × 200 m plane supplies **12,000 m³**. These are analytical reference values, not outputs from any hydraulic engine; the kinematic solution is not ground truth for full SWE.

### Existing NumPy solver — closed-domain manufactured checks

Because the NumPy engine cannot run the open-outlet plane, two exact closed-domain checks were run in memory at all three grid spacings. They did not write outputs or alter code.

| Case | 20 m grid | 10 m grid | 5 m grid | Exact target / interpretation |
|---|---:|---:|---:|---|
| Flat domain, 30 mm/h rainfall for 1 h; peak-depth absolute error | 1.32×10⁻¹⁵ m | 1.32×10⁻¹⁵ m | 1.32×10⁻¹⁵ m | Uniform depth 0.03 m |
| Same rainfall case; final volume residual | 3.63×10⁻¹⁰ m³ | 3.62×10⁻¹⁰ m³ | 3.62×10⁻¹⁰ m³ | Expected rainfall volume 6,000 m³ |
| Closed plane `z=0.0005x`, initial `η=1 m`, no rain for 600 s; max depth change | 0 m | 0 m | 0 m | Fully wet lake-at-rest state |
| Same still-water case; final volume residual | 0 m³ | 0 m³ | 0 m³ | No boundary flux or source |

Rainfall case used 1,800 steps at each grid. Still-water case used 300, 537, and 1,074 steps at 20, 10, and 5 m respectively. These narrow manufactured checks support uniform source integration, closed-domain volume accounting, and rest-state preservation for this setup. They do **not** test propagating flood waves, wetting/drying fronts, open boundaries, outlet flux, velocity accuracy, or convergence of a nontrivial hydraulic solution. They are not a substitute for the common outfall benchmark or published benchmarks.

### Phase 2 execution status

Only the two limited NumPy closed-domain manufactured checks above were executed. HEC-RAS and LISFLOOD-FP remain unavailable locally, and the preserved NumPy solver does not support the common open-outlet case. The design and reference calculations are ready for review, but the cross-engine comparison is **not complete**. No changes were made to the solver, synthetic demo, tests, or GIS outputs.

To continue, first choose which software installation route to authorize. A fair comparison of all three candidates also requires deciding whether to (a) record the current NumPy engine as unable to run the open-outlet benchmark, or (b) separately approve development of an isolated outlet-capable benchmark adapter without replacing the demo solver. No installation or solver work should begin until that decision is made.

