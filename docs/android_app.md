# safEvac web and Android app

## Android Studio and Gradle

Open the `android/` directory as a project in Android Studio, or build from PowerShell with `.\gradlew.bat assembleDebug`. When the repository sits inside a OneDrive-synced folder, `android/build.gradle.kts` automatically redirects Gradle build outputs to `%TEMP%/safevac-android-build/` so OneDrive file locks do not block incremental builds.

For local emulator development:

1. Start MongoDB on `127.0.0.1:27017` (configured in root `.env`).
2. Start the FastAPI backend on `127.0.0.1:8010`.
3. Start the Vite frontend on `127.0.0.1:5175`.
4. Map both ports over ADB:
   ```powershell
   adb reverse tcp:8010 tcp:8010
   adb reverse tcp:5175 tcp:5175
   ```
5. Debug builds (`org.citytwin.mobile.workspace`) load `http://127.0.0.1:5175` inside Android WebView with cleartext HTTP enabled for loopback only.

For a physical phone on the same tailnet, set `CITY_TWIN_WEB_APP_URL` to a private HTTPS origin at build time. Release builds permit HTTPS only and do not ship hostnames or credentials.

## Map, flood hazard, and evacuation demo

- **Dual-view MapLibre GL JS map** (`frontend/src/components/AssamMap.tsx`):
  - **Top view**: Esri World Imagery satellite tiles overlaid with OpenFreeMap road lines and labels (`https://tiles.openfreemap.org/planet`).
  - **Tilted 3D view**: Same area tilted (`pitch: 58°`) with height-extruded OpenStreetMap buildings (`building-3d`).
  - **Assam** and **World** viewpoints remain one tap away, with provider attributions for Esri World Imagery, OpenFreeMap, OpenStreetMap, and JRC CEMS-GloFAS.
- **Flood hazard layer** (`backend/app/flood_hazard.py`, prepared via `backend/data_pipeline/prepare_glofas_assam.py`):
  - Uses real georeferenced JRC CEMS-GloFAS 100-year return period (`RP100`) data (`ID200_N30_E90_RP100_depth_reclass.tif`, ODbL v1.0).
  - Red = high modelled depth (`>= 3 m`), Amber = lower modelled depth (`< 3 m`), Green = no flooding mapped in this scenario (never labeled "safe").
  - If the hazard layer files are absent locally, `/api/assam/flood-hazard` returns `available: false` and the map displays gauge stations colored by their latest archived warning/danger status with an explicit unavailability notice.
- **Evacuation routing demo** (`backend/app/evacuation.py`):
  - Decodes real OpenStreetMap road networks and shelter POIs (hospitals, clinics, schools, colleges, community centres) from OpenFreeMap vector tiles and routes from a tapped point to the nearest reachable shelter avoiding mapped RP100 hazard cells.
  - Explicitly labeled **`demo, not official evacuation guidance`**.
- **Data limitations**:
  - `data/historical/raw/New folder/assam_station_day_24h_48h (1).csv` is present locally, while `assam_rc_2024-11.geojson` is not in the current checkout (`/api/assam/boundaries` returns HTTP 503 and is handled gracefully; ingest `New folder.zip` with `backend/data_pipeline/ingest_archive.py` if boundaries are needed).
  - No live river-gauge feed is connected; historical stage units and datum remain undocumented.

## Local commands

```powershell
# Backend (from backend/)
python -m uvicorn app.main:app --host 127.0.0.1 --port 8010
python -m pytest -q

# Frontend (from frontend/)
npm run dev
npm run build

# Android (from android/)
.\gradlew.bat assembleDebug
```

## Verification log — 2026-12-11

- Verified MongoDB (`127.0.0.1:27017`), FastAPI (`127.0.0.1:8010`), and Vite (`127.0.0.1:5175`); `/api/health` returned `{"status":"ok","database":"connected"}` through the Vite proxy, along with station, history, backtest, model-info/features/performance, scenario, flood-hazard, and evacuation endpoints.
- Verified on `Medium_Phone_API_35` (`emulator-5554`, cold boot with `-no-snapshot-load`, `adb reverse` on `8010` and `5175`) inside `org.citytwin.mobile.workspace`: confirmed `API READY` and `DB CONNECTED` in the framed `safEvac` UI, Esri satellite + OpenFreeMap road lines/labels + JRC GloFAS RP100 overlay in Top view, extruded 3D buildings and OSM hazard-avoiding evacuation route to Cotton University (`demo, not official evacuation guidance`) in 3D view, and the Overview station chart drawer.
