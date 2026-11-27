# System Architecture

## Purpose and boundary

The system is a research-oriented urban flood digital-twin prototype. It has two distinct workflows: a data workflow that reports observed/current conditions and provider forecasts, and a scenario workflow that runs a user-defined hypothetical flood. The two workflows share geography and visualization but never share a label that implies the scenario is a verified prediction.

The first release targets macro and meso scales. The primary deliverable is a standalone Python experiment pipeline; API and visualization are thin layers added after the geospatial and simulation modules work independently. The building-interior BIM, mobile occupant application, and offline evacuation workflow in the supplied synopsis remain later extensions.

## System overview

```mermaid
flowchart LR
  Operator[Experiment config] --> CLI[Python CLI]
  CLI --> Geo[Geospatial preparation]
  Geo --> Baseline[City-condition rasters and vectors]
  CLI --> Scenario[Reproducible scenario]
  Baseline --> Model[2D local-inertial flood solver]
  Scenario --> Model
  Model --> Impact[Impact analysis]
  Impact --> Safety[Relative safety assessment]
  Safety --> Outputs[Versioned spatial outputs]
  Outputs --> Files[(GeoTIFF / NetCDF / vectors)]
  API[FastAPI added later] --> CLI
  API --> DB[(MongoDB Atlas metadata and references)]
  Web[Lightweight React client added later] -->|REST JSON| API
  Web --> Viewer[Cesium or 2D map]
  Outputs --> Viewer
  Geo --> OSM[OpenStreetMap / OSMnx]
  Geo --> DEM[KGIS / Copernicus terrain]
  Geo --> Rain[IMD / IMERG / scenario rainfall]
  Geo -. optional observed extent .-> SAR[Sentinel-1 / NRSC]
```

## Module responsibilities

### Frontend

- React with TypeScript and Vite owns user interaction and presentation.
- CesiumJS owns the 3D globe, camera, terrain, building/road layers, and flood overlays.
- Recharts presents time series and impact summaries.
- The frontend consumes the API; it does not calculate flood physics or impact intersections.
- Layer configuration is independent so terrain, buildings, roads, observed weather, and scenario output can be toggled separately.

### Computational backend

- A standalone Python CLI accepts a versioned scenario configuration, prepares data, runs the solver, analyzes impact, and writes real spatial outputs without a web service.
- Python modules own dataset registry, geospatial preparation, city-condition representation, model adapter, impact calculation, ML/rule-based assessment, and output provenance.
- External data adapters use bounded acquisition requests and explicit failure handling. Offline reproducibility must be possible once source assets are cached.
- FastAPI/Pydantic is introduced after the CLI modules are useful; it validates requests, returns job IDs for long work, and calls the same services. It does not contain the mathematical simulation.
- MongoDB Atlas and a background job manager follow only when the computational workflow and result schema exist.

### Geospatial processing

- Vector data uses GeoJSON at API boundaries and an explicitly tracked projected CRS for metric operations.
- Elevation and simulation grids use GeoTIFF or NumPy arrays on disk. MongoDB stores run metadata and asset references, not raster pixels.
- Shapely/GeoPandas handle vector validation/intersection; Rasterio handles raster I/O; NumPy/SciPy implement grid calculations; NetworkX/OSMnx build road graphs.
- Missing OSM values (including building heights and facility attributes) remain missing or receive an explicitly labelled estimate. No silent completeness assumptions.

### Flood simulation

The candidate model is a rainfall-on-grid, two-dimensional local-inertial shallow-water solver. The numerical solver has not yet been selected. Avoid arbitrary fixed-fraction neighbor spreading. Every solver must expose time-indexed depth, extent, boundary water flux, and mass-balance diagnostics; pass controlled benchmarks; and be evaluated on independent local event data before any real-world accuracy claim. Sewer/storm-drain coupling remains out of initial scope unless data and solver support are established. See `docs/simulation_methodology.md`.

### Data storage

MongoDB Atlas holds scenario definitions, run metadata/status, impact summaries, source metadata, and references to external or local geospatial assets. Suggested collections: `scenarios`, `simulations`, `geo_assets`, and later `events`. Indexes should support owner/created time and scenario/run lookup. Local configuration comes from `.env`; `.env.example` contains placeholders only. Connection failures must not prevent health reporting or unrelated read-only UI startup.

### AI boundary

The deterministic simulation and an optional predictive/surrogate model remain separate interfaces. No model is enabled by default until suitable data, a target label, a baseline, and a holdout evaluation are documented. If trained on simulator outputs, it approximates that simulator and is not independent evidence of real flood accuracy.

## Data flows

1. An experiment config identifies a bounded study polygon, input dataset versions, rainfall, duration, solver, and parameters.
2. The CLI validates and aligns inputs, then writes a baseline city-condition bundle with source metadata.
3. The solver runs a hypothetical case and writes actual time-indexed depth/extent files and diagnostics.
4. Impact analysis intersects outputs with real vectors and marks unknown/missing data.
5. The rule/ML safety module generates scenario-relative candidates only where evidence coverage is adequate.
6. Later, FastAPI manages jobs and metadata; the minimal client visualizes the output files and their provenance.

## API boundary

The API is versioned under `/api`. Implemented endpoints must return real outputs or explicit provider/model errors; no fake dashboard metrics.

| Endpoint | Responsibility |
| --- | --- |
| `GET /api/health` | Service status, configuration status, and optional database reachability. |
| `GET /api/geo/area`, `/buildings`, `/roads`, `/terrain` | Retrieve or create normalized spatial data for a bounded study area. |
| `GET /api/weather/current`, `/forecast` | Current/observed and forecast weather kept distinguishable. |
| `POST /api/scenarios`, `GET /api/scenarios`, `GET /api/scenarios/{id}`, `DELETE /api/scenarios/{id}` | Scenario persistence and retrieval. |
| `POST /api/simulations/run`, `GET /api/simulations/{id}`, `GET /api/simulations/{id}/results` | Run and retrieve hypothetical model output. |
| `GET /api/impact/{simulation_id}` | Building/road/facility exposure summaries. |
| `POST /api/routes/safe-route` | Route around configured flood-depth thresholds. |

## Failure and provenance handling

- Provider outages, missing tokens, invalid geometries, empty study areas, and no-data raster cells return explicit errors or degraded states.
- Every external-data response carries source, retrieval time, temporal meaning, spatial/temporal resolution where known, and attribution.
- Every simulation carries input values, units, model version, CRS, cell size, timestep, and limitations.
- Raster results stay in file/object storage. Local prototype outputs may live under an ignored data directory; cloud/object storage is a later deployment decision.

## Architecture decisions

| Decision | Reason |
| --- | --- |
| Start with urban flooding only | The brief prioritizes a functioning flood workflow and warns against shallow multi-hazard support. |
| Build a standalone CLI/data/model pipeline before API or UI | Updated project direction defines the computational engine as the product and the interface as secondary. |
| Prefer local-inertial 2D shallow-water equations over ad hoc neighbor redistribution | This retains continuity and local acceleration and is represented in established raster flood solvers; it still needs local input quality and validation. |
| Keep forecast, observation, and hypothetical scenario products distinct | They have different meanings and must not be conflated in the map or dashboard. |
| Use GeoJSON for vector interchange and GeoTIFF for rasters | These are established GIS formats and separate map rendering from processing. |
| Store large raster files outside MongoDB | The brief explicitly rules out raster storage in the database. |
| Start with transparent relative screening; gate ML on observed labels | No labelled local flood dataset is currently confirmed, and simulator-derived labels do not independently validate prediction. |
| Treat OSM attributes as incomplete | OSM is volunteered geographic data and does not guarantee complete heights or facilities. |
| Use local file storage for prototype raster outputs; retain storage references in MongoDB later | Keeps the computational prototype runnable without purchasing object storage while preserving a migration seam. |

## Security and configuration

Secrets are environment variables only. `.env` is ignored by Git; `.env.example` contains no real credentials. Atlas uses a connection URI, network access rules, and a least-privilege database user. A Cesium ion public client token, if used, must be restricted to public read scopes and local/deployed application origins; private tokens must never reach the frontend. External APIs need timeouts, bounded queries, and useful failure messages.
