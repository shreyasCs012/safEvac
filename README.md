# safEvac — Civilian Flood Evacuation App (`safevac-app` branch, v0.5.0)

**Live Civilian App (Vercel Production):** https://safevac-ui.vercel.app/?mode=app  
**Research & Simulation Website (`simba` branch):** https://safevac-ui.vercel.app/  
**Repository:** https://github.com/Sharadhi18/safEvac

This branch (`safevac-app`) packages the **safEvac Civilian App** for Android phones (`android/`, APK `v0.5.0` / `versionCode = 5`) and Windows desktop app-window launchers. It loads the live `?mode=app` Liquid Glass interface backed by MapLibre GL JS, JRC CEMS-GloFAS RP100 flood hazard tiles, OpenStreetMap shelters, and live weather broadcasts.

---

## Summary of Changes Made on `safevac-app`

### 1. Liquid Glass Mobile-First UI (`v0.3.0` – `v0.5.0`)
- **Translucent Liquid Glass Controls:** Frosted glass floating header, circular quick-action buttons (GPS recenter, Flood Alert bell, Voice toggle), and an expandable Liquid Glass bottom sheet inspired by clean 2025 mobile travel/map design.
- **Dual Map Viewpoints (`Top` & `3D`):** Both **Top** (Esri World Imagery satellite + OpenFreeMap roads/labels) and tilted **3D** (extruded OpenStreetMap buildings) toggles are built directly into the bottom sheet alongside **Optimised Route** and **Weather**.
- **Civilian-Only Layout:** Removed Demo Mode, the location dropdown, and the `1. GPS | 2. Alert | 3. Green Route` step bar from App Mode so civilians see a clean, live-ready map (while the research website at `/` keeps all simulation and research tabs).

### 2. Always-On Device GPS & Free Map Browsing (`v0.4.0`)
- **Live Device Location:** Uses Android WebView geolocation (`ACCESS_FINE_LOCATION`, `ACCESS_COARSE_LOCATION`) and browser GPS to track the user's real-time position.
- **Zero Snap-Back Browsing:** Fixed the camera snap-back glitch so GPS stays active in the background while users freely pan and inspect flood zones in Assam or anywhere else in India (useful both during emergencies and for property buyers checking flood-prone zones).

### 3. Optimised Shelter Routing & Destination Picker (`v0.5.0`)
- **Hazard-Deflecting Green Routes:** Computes evacuation routes from the user's location to nearby OpenStreetMap shelters (hospitals, schools, colleges, universities, relief shelters, community centres) while deflecting mapped JRC CEMS-GloFAS RP100 flood cells.
- **Selectable Destination Chips:** Highlights the top **`★ Optimised`** shelter and lets users choose among `#1 / #2 / #3` nearby shelter destinations.

### 4. Talking Pixel Medic Guide Character (`v0.5.0`)
- **Pixel Medic Companion:** Displays a pastel-pink pixel medic sprite at the user's location with **all `"you are here"` text removed** for a clean map.
- **Spoken Directions & Speech Bubble:** The character speaks evacuation directions in a friendly companion voice (custom pitch/rate), displays a floating Liquid Glass speech bubble above the sprite, plays a subtle talking bounce animation, and repeats guidance when tapped.

### 5. Live Weather Broadcast & Flood Alert Mode
- **Live Weather Feed:** Connects Open-Meteo live rainfall and weather telemetry directly into the app's Flood Alert mode.
- **Alert-to-Evacuation Flow:** Alerts civilians to incoming flood conditions and guides them onto the optimised green evacuation route once accepted, paired with a rainfall-based **Safer Vehicle Advisor**.

### 6. Android & Desktop App Packaging (`v0.2.0` – `v0.5.0`)
- **Android WebView App (`android/`):** Targets API 35, hosts `https://safevac-ui.vercel.app/?mode=app` directly with geolocation permission bridging and clean Gradle build (`versionCode = 5`, `versionName = "0.5.0"`).
- **Windows Desktop App:** Supports launching the Civilian App as a standalone frameless desktop app window (`safEvac.lnk`).

---

## Build & Run the Android App

Open the `android/` folder in **Android Studio**, sync Gradle, and run the `app` configuration on an API 35 emulator or physical Android phone.

To build and test the debug APK from PowerShell:

```powershell
cd android
$env:JAVA_HOME = 'C:\Program Files\Android\Android Studio\jbr'
.\gradlew.bat assembleDebug testDebugUnitTest --no-daemon
```

The built APK is generated at `android/app/build/outputs/apk/debug/app-debug.apk` (compiled `.apk` binaries are git-ignored). For local emulator testing against a local dev server instead of Vercel, run:

```powershell
adb reverse tcp:8010 tcp:8010
adb reverse tcp:5175 tcp:5175
```

---

## Important Limitations & Disclaimers
- **Demo Evacuation Guidance:** Evacuation routes are labeled **`demo, not official evacuation guidance`**.
- **RP100 Flood Layer:** Red = high modelled depth (≥ 3 m), Amber = lower modelled depth (< 3 m), Green = no flooding mapped in the 100-year modelled scenario *(never guaranteed safe)*.
- **No Live River Gauge Feed:** Historical Assam river-stage models on the research website do not provide live operational river forecasts.

---

## Legacy Local Flood Simulation Engine (Python / NumPy / QGIS)

Local, backend-first flood simulation demonstrator. The simulation engine uses ordinary Python, NumPy and Pillow; it does not import or require QGIS. The one-command demo optionally creates and opens a QGIS desktop project after the backend run.

## Run the demo

From the repository root in PowerShell:

```powershell
.\run_flood_demo.ps1
```

This runs a 60-minute, 60 mm/hr rainfall scenario, writes outputs into a new immutable `outputs/flood_demo/run_<timestamp>/` folder, prepares its `flood_simulation.qgz`, and opens that exact project in installed QGIS. The launcher verifies the path and layer validity from inside QGIS and writes launch logs in the run folder. The current fixture is a **synthetic, non-geographic closed bowl** and does not represent Chalakudy or another real catchment.

The wrapper uses `backend/.venv-flood` when present. On a machine with local NumPy and Pillow already installed, create it with `python -m venv --system-site-packages backend/.venv-flood`. On a network-enabled machine, install the declared minimal simulation dependencies with `backend/.venv-flood/Scripts/python.exe -m pip install -e "backend[simulation]"`. This environment could not resolve PyPI, so it reused the available local NumPy/Pillow packages instead.

Adjust rain and duration:

```powershell
.\run_flood_demo.ps1 -RainMmHr 90 -RainMinutes 30 -DurationMinutes 45
```

Run the backend alone (QGIS need not be open or installed):

```powershell
python backend/run_flood_demo.py --rain-mm-hr 60 --rain-minutes 45 --duration-minutes 60
```

## Run a hypothetical weather scenario

The separate scenario command connects the existing dummy weather presets to the existing NumPy solver without changing the original demo workflow:

```powershell
python backend/run_hypothetical_scenario.py --scenario moderate
```

Available presets are `moderate`, `heavy`, and `extreme`. Custom inputs must be labeled explicitly:

```powershell
python backend/run_hypothetical_scenario.py --scenario custom `
  --rainfall-rate-mm-hr 30 --duration-hours 0.5 `
  --temperature-c 25 --relative-humidity-pct 60
```

Each run is written to a new `outputs/hypothetical_scenarios/run_<timestamp>_<id>/` folder. It contains the same terrain/depth/extent/risk GeoTIFF products and GIF as the demo, plus `scenario.json` with the synthetic provenance and model assumptions. The raster grid is a **synthetic, non-geographic bowl**; it does not represent Chalakudy. Temperature and humidity are retained as contextual fields but do not enter the current solver. The selected solver remains an unvalidated candidate. The command does not fetch observations or forecasts, call the API/database, or launch QGIS. The rasters can be opened in QGIS, or a project can be generated separately with the QGIS utility described below.

## Run the current hydraulic benchmark checks

```powershell
backend/.venv-flood/Scripts/python.exe backend/run_hydraulic_benchmarks.py --grid-sizes 16 32 64
```

The command writes a new, timestamped JSON report under `outputs/hydraulic_benchmarks/`; it refuses to overwrite an existing report. It checks analytical uniform rainfall on flat terrain, a manufactured still-water plane, and a qualitative downhill-routing diagnostic. It records environment/configuration metadata and explicitly marks open-outlet drainage and published flood-wave comparison as unsupported by the current NumPy solver. These manufactured checks are not a published benchmark, cross-engine comparison, Chalakudy simulation, or real-world validation.

To run a real single-band GeoTIFF DEM:

```powershell
python backend/run_flood_demo.py --dem C:\path\to\projected_dem.tif --output-dir outputs/my_run --cell-size-m 10
```

The current raster reader accepts square-cell, single-band GeoTIFFs with pixel-scale/tiepoint georeferencing and no NoData cells. Use a projected metre CRS; geographic-degree rasters and rotated grids are rejected/unsupported. Do not interpret the built-in synthetic raster as a location.

## QGIS project

The wrapper opens the latest `outputs/flood_demo/run_<timestamp>/flood_simulation.qgz` automatically. It loads terrain, maximum depth, extent, preliminary risk, and each saved time step. Maximum depth and terrain are visible initially; switch time layers in the Layers panel. The risk layer is scenario-dependent. The synthetic fixture uses local engineering coordinates and intentionally has no geographic CRS, so no GeoJSON is emitted for it.

To rebuild a project manually after changing an existing output folder, use the installed PyQGIS interpreter:

```powershell
$env:TEMP = (Resolve-Path outputs/flood_demo/run_<timestamp>).Path
$env:TMP = $env:TEMP
& 'C:\Program Files\QGIS 4.2.3\bin\python-qgis.bat' qgis_tools/refresh_project.py --output-dir outputs/flood_demo/run_<timestamp>
```

The utility writes `flood_simulation.qgz`, reopens it, and fails if any layer is invalid. For DEMs with a real CRS, it also polygonizes flood extent and risk classes into GeoJSON in EPSG:4326. The synthetic local grid is deliberately skipped for GeoJSON to avoid presenting local metre coordinates as longitude/latitude. See [the QGIS workflow](docs/qgis_workflow.md) for launch receipts and CRS details.

More details: [QGIS workflow](docs/qgis_workflow.md), [simulation methodology](docs/simulation_methodology.md), [implementation status](docs/implementation_status.md), [technical architecture](docs/technical_architecture.md), and [hydraulic engine evaluation](docs/hydraulic_engine_evaluation.md).

## Outputs

- `terrain.tif`
- `depth_t*min.tif`, including requested time snapshots
- `maximum_depth.tif`
- `flood_extent.tif` (default wet threshold 0.03 m)
- `preliminary_relative_risk.tif` (depth classes: dry, <0.10 m, 0.10–0.30 m, ≥0.30 m)
- `flood_progression.gif`
- `run_metadata.json` with assumptions and water-balance diagnostics
- `flood_simulation.qgz` and, for real georeferenced input, extent/risk GeoJSON

Risk classes describe modeled depth under the chosen scenario. They are not probabilities, trained ML output, validated impact estimates, or safety guidance.

## Verify

```powershell
Push-Location backend
.venv-flood/Scripts/python.exe -m unittest discover -s tests -v
Pop-Location
```

PyQGIS was verified in the installed QGIS 4.2.3 runtime. The host could not resolve `pypi.org`, so no new package downloads were performed; NumPy and Pillow were already present in the local Python installation.

## Historical dataset ingestion and separate Assam experiment

The archive ingestion pipeline and audit outputs are documented in [historical data integration](docs/historical_data_integration.md). It inventories outer and nested ZIP entries, hashes content to detect duplicates, stages only approved data/document files, and preserves provenance. Raw data are local and Git-ignored. The pipeline does not execute scripts found in an archive.

After reviewing a dry run, ingest an archive with:

```powershell
python backend/data_pipeline/ingest_archive.py `
  --archive "C:\path\to\New folder.zip" `
  --output data/historical/raw `
  --manifest data/historical/manifests/ingestion_manifest.json
```

The Assam station-stage audit and optional logistic-regression experiment live under `backend/ml/experiments/assam_river_stage/`. They use chronological partitions and exact future calendar-day observations; missing future observations are excluded. This research experiment is separate from Chalakudy and does not run the flood solver or feed the API. It does not establish an exact elapsed-hour operational forecast.
## Assam & India flood research application (`safEvac`)

The project includes the `safEvac` flood research web app (React + Vite + MapLibre GL JS, deployed on Vercel at `https://safevac-ui.vercel.app`) and Android WebView wrapper (`android/`). It exposes historical Assam gauge records, source-cross-checked station locations, four reusable offline logistic-regression artifacts, frozen-test backtesting, Scenario Lab CSV validation, and a framed spatial map with:

- Dual viewpoints: Top view (Esri World Imagery + OpenFreeMap road lines and labels) and tilted 3D view (same area with extruded OpenStreetMap buildings), plus India, Assam, and World views.
- JRC CEMS-GloFAS 100-year return period (`RP100`) georeferenced flood hazard layer across 10 India tiles (`backend/data_pipeline/prepare_glofas_assam.py`, 14 India danger zones, and 33 mappable Assam stations; Red = high depth >= 3 m, Amber = lower depth < 3 m, Green = no flooding mapped in this scenario).
- OpenStreetMap road and filtered shelter (hospitals, schools, colleges, universities, relief shelters, community centres) multi-route evacuation demo (`#1/#2/#3`) avoiding mapped hazard cells and automatically highlighting the active green route on flood alert (labeled `demo, not official evacuation guidance`).

Current operational gauge feeds and live forecasts remain unavailable. Full scope, API routes, reproducibility steps, and limitations are in [docs/assam_river_stage_twin.md](docs/assam_river_stage_twin.md) and [docs/android_app.md](docs/android_app.md).

Run the full backend pytest suite from `backend/`:

```powershell
python -m pytest -q
```
