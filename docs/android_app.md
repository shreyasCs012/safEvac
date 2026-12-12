# safEvac web and Android app

## Android Studio and Gradle

Open the `android/` directory as a project in Android Studio, or build from PowerShell with `.\gradlew.bat assembleDebug`. When the repository sits inside a OneDrive-synced folder, `android/build.gradle.kts` automatically redirects Gradle build outputs to `%TEMP%/safevac-android-build/` so OneDrive file locks do not block incremental builds.

For local emulator development:

1. Start MongoDB on `127.0.0.1:27017` (configured in root `.env`).
2. Start the FastAPI backend on `127.0.0.1:8010`.
3. Optionally start the Vite frontend on `127.0.0.1:5175`, or point `android/local.properties` (`web.frontendUrl=https://safevac-ui.vercel.app`, `backend.baseUrl=http://127.0.0.1:8010`) at the Vercel production React build (`https://safevac-ui.vercel.app`, built with `VITE_API_BASE_URL=http://127.0.0.1:8010`).
4. Map ports over ADB:
   ```powershell
   adb reverse tcp:8010 tcp:8010
   adb reverse tcp:5175 tcp:5175
   ```
5. Debug builds (`org.citytwin.mobile.workspace`) load `web.frontendUrl` inside Android WebView (`MainActivity.kt`), with loopback cleartext HTTP and debug-only `MIXED_CONTENT_ALWAYS_ALLOW` so the HTTPS Vercel UI can reach `http://127.0.0.1:8010` over ADB reverse.

For a physical phone on the same tailnet, set `CITY_TWIN_WEB_APP_URL` to a private HTTPS origin at build time. Release builds permit HTTPS only and do not ship hostnames or credentials.

## Map, flood hazard, and evacuation demo

- **Dual-view MapLibre GL JS map** (`frontend/src/components/AssamMap.tsx`):
  - **Top view**: Esri World Imagery satellite tiles overlaid with OpenFreeMap road lines and labels (`https://tiles.openfreemap.org/planet`).
  - **Tilted 3D view**: Same area tilted (`pitch: 58°`) with height-extruded OpenStreetMap buildings (`building-3d`).
  - **India**, **Assam**, and **World** viewpoints remain one tap away, with provider attributions for Esri World Imagery, OpenFreeMap, OpenStreetMap, and JRC CEMS-GloFAS.
  - `frontend/vite.config.ts` copies `maplibre-gl-worker.mjs` into `dist/assets/` so MapLibre GL v6 vector/GeoJSON workers load reliably on Vercel production.
- **India-wide flood hazard layer & danger zones** (`backend/app/flood_hazard.py`, `/api/assam/danger-zones`, `/api/assam/stations`):
  - Uses 10 real georeferenced JRC CEMS-GloFAS 100-year return period (`RP100`, ODbL v1.0) GeoTIFF tiles covering major Indian flood basins plus 14 India danger zones and 33 mappable Assam archive stations (with nearby RP100 hazard detection).
  - Red = high modelled depth (`>= 3 m`), Amber = lower modelled depth (`< 3 m`), Green = no flooding mapped in this scenario (never labeled "safe").
  - If the hazard layer files are absent locally, `/api/assam/flood-hazard` returns `available: false` and the map displays gauge stations colored by their latest archived warning/danger status with an explicit unavailability notice.
- **Multi-route alert evacuation demo** (`backend/app/evacuation.py`):
  - Decodes real OpenStreetMap road networks and filtered shelter POIs (prioritizing hospitals, schools, colleges, universities, relief shelters, and community centres, with a 5×5 tile fallback and dry-road-exit fallback for remote rural river crossings).
  - Returns up to 3 alternative evacuation routes (`#1/#2/#3`) from a single consistent snapped origin to exact shelter coordinates, deflecting mapped RP100 flood areas.
  - Automatically renders the primary evacuation route in bright green (`#28cd41`) and secondary alternatives in dashed sky-blue (`#38bdf8`) whenever a flood alert is active across any of the 14 India danger zones or 33 mappable Assam stations.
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

# Android (from android/, using Android Studio's JBR as JAVA_HOME)
$env:JAVA_HOME = 'C:\Program Files\Android\Android Studio\jbr'
.\gradlew.bat assembleDebug testDebugUnitTest
```

## Verification log — 2026-12-12

- Verified MongoDB (`127.0.0.1:27017`), FastAPI (`127.0.0.1:8010`), Vite (`127.0.0.1:5175`), and Vercel production (`https://safevac-ui.vercel.app`, including `/assets/maplibre-gl-worker.mjs?v=6.22.0` returning HTTP 200 `application/javascript`).
- Verified `/api/health` (`{"status":"ok","database":"connected"}`), 14/14 India danger zones with RP100 hazard detection and evacuation routes, and 33/33 mappable Assam archive stations with valid evacuation routes.
- Verified on `Medium_Phone_API_35` (`emulator-5554`, `adb reverse tcp:8010 tcp:8010`) inside `org.citytwin.mobile.workspace` loading `https://safevac-ui.vercel.app`: confirmed light frosted-glass `safEvac` UI, active flood alert banner, single aligned bright green evacuation route from the Red flood zone to Cotton University, dashed sky-blue secondary alternatives (`#2 Latsil Primary School`, `#3 Gauhati High court`), Esri satellite + OpenFreeMap roads + JRC GloFAS RP100 overlay, and `demo, not official evacuation guidance` notices.
