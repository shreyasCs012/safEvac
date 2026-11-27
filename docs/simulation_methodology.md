# Proposed Flood Simulation Methodology

## Decision status

A minimum local-inertial solver is implemented in `backend/floodsim/solver.py`. It is a Python/NumPy raster demonstrator, independent of QGIS. It is not LISFLOOD-FP and has not been benchmarked against a published event/model case. This milestone implements the smallest solver consistent with the proposed 2D local-inertial rainfall-on-grid model instead of arbitrary pixel-neighbor redistribution.

## Why this model family

A rainfall-runoff model with terrain-based routing can give fast spatial output, but a rule such as moving a fixed fraction of each cell's water to the lowest neighbor has no calibrated hydraulic velocity, momentum representation, or defensible timestep. It is not an adequate basis for claims about flood depth or arrival time.

The local-inertial approximation retains mass conservation and local acceleration while omitting convective acceleration from the shallow-water momentum equations. Published LISFLOOD-FP work describes it for gradually propagating fluvial and rainfall-driven pluvial flow, and its rain-on-grid option applies prescribed rainfall to grid cells. It remains an approximation, and it is only defensible with appropriate topography, roughness, boundary assumptions, numerical tests, and independent validation. See Bates et al., “A simple inertial formulation of the shallow water equations for efficient two-dimensional flood inundation modelling,” [Journal of Hydrology](https://doi.org/10.1016/j.jhydrol.2010.07.027), and Sharifian et al. (2023), [LISFLOOD-FP 8.1](https://gmd.copernicus.org/articles/16/2391/2023/).

The research supplied for this project does not select or validate a flood solver. Wang et al. discuss mechanism-based disaster modelling and computation challenges but their cited acceleration example is seismic (PDF pp. 3–4). Ba et al.'s detailed physical case is wind–snow (PDF pp. 9–11). Their methods motivate data/model/validation separation, not a flood-model accuracy claim.

## Governing approximation

For water depth `h` (m), unit-width discharges `q_x`, `q_y` (m²/s), bed elevation `z` (m), effective rainfall rate `r_eff` (m/s), gravity `g` (m/s²), and Manning roughness `n_M` (s/m^(1/3)), the local-inertial equations are:

```text
∂h/∂t + ∂q_x/∂x + ∂q_y/∂y = r_eff

∂q_x/∂t + g h ∂(h + z)/∂x
             + g n_M² |q_x| q_x / h^(7/3) = 0

∂q_y/∂t + g h ∂(h + z)/∂y
             + g n_M² |q_y| q_y / h^(7/3) = 0
```

The demonstrator updates east/north face discharges with a local-inertial pressure-gradient and semi-implicit Manning-friction term. Cell depth is updated by conservative face-flux divergence plus uniform effective rainfall. Closed exterior faces have zero discharge. A per-cell donor-volume limiter scales outgoing faces so no cell exports more water than its available depth; adaptive steps are limited by a wave-speed/velocity CFL estimate and end at requested output/rainfall times. Dry-face discharges are suppressed. These are implementation choices for this milestone, not a claim of numerical equivalence with LISFLOOD-FP.

The default demo verifies closed-domain rainfall volume balance, nonnegative depth, downhill transport, and requested snapshots. Those are software/numerical sanity checks only. A published analytical or standard flood benchmark remains outstanding.

## Candidate inputs

- A projected, hydrologically suitable bare-earth DTM with known vertical datum, resolution, and vertical accuracy. A 30 m global DSM is not suitable for neighborhood street-drainage claims.
- Manning roughness classes from a documented land-cover source, or explicit scenario-wide assumptions with sensitivity runs.
- A spatially and temporally defined rainfall forcing. User-authored rainfall is hypothetical; Open-Meteo/IMERG inputs are kept in separate observation/forecast records. No downscaling coarse rainfall to fine grids without labeling it an assumption.
- Initial water state, boundary conditions, cell size, simulation interval, rainfall duration, solver/version, and any effective infiltration/runoff assumptions.
- Optional drainage-channel geometry, sewer/drain capacity, culvert/bridge data, and observed water levels only if sourced and validated for the pilot. These are not currently present in the repository.

If the chosen solver does not explicitly simulate infiltration, derive effective rainfall with a documented, sourced method and test sensitivity to its parameters. Do not describe a guessed runoff coefficient as calibrated.

## Implemented hypothetical scenario path

`backend/run_hypothetical_scenario.py` connects the deterministic `DummyWeatherProvider` presets (`moderate`, `heavy`, `extreme`) and required-field `custom` input to the existing standalone demo runner. It invokes the current NumPy solver only on the demo's explicitly synthetic bowl. Every invocation writes a new run directory under `outputs/hypothetical_scenarios/` and a `scenario.json` manifest that records `run_mode=hypothetical_simulation`, `data_kind=synthetic_scenario`, provider, rainfall forcing, contextual weather fields, solver selection status, lack of real location, output names, and limitations.

Rainfall duration is the selected scenario duration. The simulation end time is rainfall duration plus the configurable post-rainfall interval (default 60 minutes). Only rainfall rate and duration enter the existing solver. Temperature and relative humidity are context values, not model inputs. The run exports the existing GeoTIFF/GIF products and mass-balance metadata; the solver, default synthetic demo command, and QGIS tooling are unchanged. It does not ingest actual observations/forecasts or invoke HTTP/database services. This is a runnable hypothetical workflow, not a Chalakudy simulation or a selected/validated prediction engine.

## Outputs

At defined output intervals produce depth rasters, wet/dry flood extent, maximum depth, boundary flux or mass-balance diagnostics, and model/time metadata. Flood arrival time is emitted only if the solver output and threshold-crossing definition support it. Outputs use a documented projected CRS and depth unit (meters) and are saved as GeoTIFF/NetCDF or the solver's native format outside MongoDB.

Every run is tied to a complete immutable configuration and a checksum/version for input assets and solver code. The output is a hypothetical scenario unless the system is explicitly running a forecast workflow with a documented forecast source, and even then it is not a verified prediction.

## Required numerical tests

1. Flat, dry domain with zero rain remains dry (up to documented roundoff/tolerance).
2. Closed wet domain conserves total water volume within a predefined numerical tolerance.
3. Open-boundary water losses equal recorded boundary flux within tolerance.
4. Rain-on-grid adds water equal to integrated effective rainfall minus infiltration and reported boundary outflow.
5. Wetting/drying and nonnegative depth remain stable under the selected time-step/CFL settings.
6. A sloped-plane or analytical/standard benchmark reproduces expected direction and hydrograph/extent behavior within published tolerance.
7. Increasing rainfall under the same deterministic setup does not reduce total domain water input or maximum depth without a physical boundary/process explanation.
8. CRS, cell-size, nodata, mask, and unit mismatches fail loudly rather than producing outputs.

The benchmark suite establishes software/numerical behavior, not local real-world validity.

## Calibration and validation

No local event-specific water-depth observations, high-frequency catchment rainfall, or evaluation-ready inundation dataset have been confirmed for the Chalakudy pilot. Therefore no calibration or real-event accuracy claim is currently supportable. Before validation, select a dated Chalakudy event and a matching spatial domain, verify temporal alignment with rainfall, obtain source metadata, and document satellite/geolocation/urban-scene uncertainty. Keep calibration events and validation events separate. Report spatial overlap metrics and depth/timing errors only where the observed data support them.

## Limitations

- Local-inertial equations omit convective acceleration; steep, rapidly varying, shock-like flows may be poorly represented.
- A raster DTM can miss curbs, walls, storm drains, underpasses, building openings, channel cross sections, and buried networks.
- Roughness, effective rainfall, rainfall pattern, initial conditions, and boundary conditions can dominate results and require sensitivity analysis.
- DEM resolution is not the same as vertical accuracy or hydraulic detail. Resampling does not add information.
- The model cannot estimate people exposed or certify safe roads/zones without data and validated thresholds.
- Any no-data/closed-depression behavior, wetting/drying threshold, and boundary treatment must be recorded.

## Upgrade path

Python owns dataset preparation, configuration validation, reproducible experiment execution, result normalization, impact analysis, and metadata. A solver adapter isolates model-specific input/output, enabling a tested local-inertial solver now and a higher-fidelity shallow-water model or LISFLOOD-FP release later. API and frontend work should consume that engine rather than implement physics in the request handler or browser.
