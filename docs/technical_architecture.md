# Technical Architecture — Implemented State and Target Boundaries

**Updated:** 2026-11-27 (Asia/Kolkata)

This document describes the architecture that exists in the repository and the boundaries required for later development. The proposed final platform is not implemented merely because its target components appear below.

## Current architecture

```text
PowerShell / Python CLI
  ├── run_flood_demo.py ──> NumPy local-inertial solver ──> local GeoTIFF/GIF/JSON
  ├── run_hypothetical_scenario.py ──> dummy weather config ──> demo runner
  ├── run_hydraulic_benchmarks.py ──> manufactured NumPy checks ──> benchmark JSON
  └── run_chalakudy_preparation.ps1 ──> QGIS/GRASS terrain review products

QGIS utilities (separate process/runtime) ──> project refresh / desktop launch

FastAPI ──> GET /api/health ──> optional MongoDB ping/index initialization
React/Cesium shell ──> GET /api/health; no simulation or geographic layers loaded
```

### Computational backend

- `backend/floodsim/solver.py` owns NumPy grid calculations; it does not import QGIS.
- `backend/floodsim/raster.py` reads/writes single-band GeoTIFF metadata and values through Pillow.
- `backend/run_flood_demo.py` supplies the synthetic bowl or a constrained DEM input and writes outputs.
- `backend/run_hypothetical_scenario.py` records synthetic weather provenance and invokes the existing demo path.
- `backend/run_hydraulic_benchmarks.py` runs exact/manufactured checks against the current solver. It does not modify the solver, run another engine, or use local Chalakudy data.

### GIS and QGIS

`run_chalakudy_preparation.ps1` and `qgis_tools/` handle DEM preparation, GRASS terrain hydrology, provisional candidate geometries, and QGIS projects. PyQGIS is in the installed QGIS runtime, not the backend Python environment. Programmatic project load receipts have been verified; a human map-canvas visual check remains outstanding.

### API, persistence and client

FastAPI currently exposes only `/api/health`. MongoDB setup can ping the configured database and create basic indexes; there is no scenario or prediction persistence contract. The React/Cesium UI shows a prototype shell and health state but loads no real map layers or scenario outputs. PostGIS, job queues, raster serving, auth, and Android integration are absent.

## Target modular-monolith boundaries

Keep the first deployable architecture as one Python backend with independently testable packages:

1. `dataset_registry` and import validation: immutable raw assets, metadata, checksums and quality reports.
2. `geography`: CRS/unit/alignment validation, terrain conditioning and versioned geographic candidate artifacts.
3. `hydrology`: rainfall/loss/runoff interfaces, with explicit units and no silent conversion from hypothetical to observed data.
4. `floodsim` adapters: a selected model runs on explicit inputs and returns normalized raster/time/diagnostic metadata. Engine-specific files remain separate from the scientific model interface.
5. `events` and `validation`: observed event records and independent evaluation data are separate from generated scenarios and model output.
6. `exposure` and `safe_zones`: scenario-relative spatial analyses, with unknown-data classes and no guarantee of safety.
7. FastAPI: validates/version-controls requests and schedules long jobs; it does not contain numerical equations.
8. Storage: MongoDB for metadata/references only; PostGIS for spatial feature queries if/when a reviewed schema is agreed; raster and model files remain in file/object storage.
9. Frontend/mobile: consume versioned APIs and authorized map assets; they never access MongoDB directly or implement simulation physics.

## Provenance and data contracts

Every dataset and run should carry a classification (`OBSERVED`, `FORECAST`, `HISTORICAL_FORECAST`, `DERIVED`, `SYNTHETIC`, `HYPOTHETICAL`, or `MODEL_GENERATED`), source/provider, retrieval/valid time, units, CRS, spatial/temporal coverage, processing lineage, checksum/version, and quality status. Unknown values remain unknown. Run output should record the engine/version, immutable configuration hash, input asset IDs, time/grid settings, limitations, and numerical diagnostics.

## Decisions still open

- Hydraulic engine, exact equation set and solver adapter contract.
- Pluvial versus riverine operational scope; approved Chalakudy domain/outlet and drainage representation.
- Historical dataset registry schema and accepted source/licensing policy.
- Shared MongoDB collection/schema ownership and Android authentication/API agreement.
- Job orchestration and output serving after runtime and user needs are measured.
- Safe-zone thresholds and evidence policy; no official warning or evacuation authority is implied.

For tested feature state, see `implementation_status.md`; for detailed numerical constraints, see `hydraulic_engine_evaluation.md` and `simulation_methodology.md`.
