# Android app and private hosting

## Android Studio

Open the `android/` directory as a project in Android Studio. Let Gradle sync, select the `app` run configuration, and run it on a phone or emulator. The app opens the responsive website inside Android WebView so both platforms share the interactive Cesium map, station views, research pages, and backend status.

For local emulator development, start the API on `127.0.0.1:8010` and the website on `127.0.0.1:5175`, then run `adb reverse tcp:5175 tcp:5175`. The website calls the API through Vite's `/api` proxy. Recreate the reverse mapping after restarting ADB or the emulator. Debug builds allow HTTP for this loopback-only workflow.

For a physical phone on the same tailnet, set `CITY_TWIN_WEB_APP_URL` to the private HTTPS website origin at build time. Release builds permit HTTPS only and do not include a Tailscale hostname or credentials. Keep development listeners bound to `127.0.0.1`; do not expose them to the LAN.

The site uses `/api/assam/*` station, historical observation, model-info, model-feature inventory, backtest, performance, and prediction-status endpoints, plus `GET /api/simulations`. MongoDB stores simulation metadata; historical stage data and model artifacts remain local files. This checkout has the station-day archive and four retrospective model artifacts, but no Assam boundary GeoJSON, flood extent polygons, elevation raster, or routable evacuation network. The map therefore shows OpenStreetMap road and place tiles with gauge points; it does not paint geographic hazard zones or claim evacuation routes. Historical stage units and vertical datum are undocumented. No live observations or operational predictions are configured.

## Local website and API

Install dependencies once from the repository root:

```powershell
python -m pip install -e .\backend
Push-Location frontend
npm ci
Pop-Location
```

Run the API and frontend in separate PowerShell windows from the repository root:

```powershell
Push-Location backend
python -m uvicorn app.main:app --host 127.0.0.1 --port 8010
```

```powershell
Push-Location frontend
npm run dev
```

The website is at `http://127.0.0.1:5175/`. Vite proxies `/api/*` to the loopback API at `http://127.0.0.1:8010`; port 5175 is fixed and fails clearly if it is already occupied. The API health check is `http://127.0.0.1:8010/api/health`. For the Android WebView preview, run `adb reverse tcp:5175 tcp:5175`.

To stop either service, press `Ctrl+C` in its terminal. Both listeners are bound to `127.0.0.1`; they are not exposed to the LAN or tailnet.

Remote phone access requires a separate private HTTPS deployment and an enrolled phone on the same tailnet. Do not expose these development ports publicly.

## Backend contract and limitations

The Assam endpoints read the supplied local historical archive, station geography registry, experiment report, and hash-matched local model artifacts. The simulation API returns MongoDB run metadata and safe output references only. It does not serve raster bytes; the Android app displays reference paths as metadata. If MongoDB is not configured or unreachable, the simulation list displays the API's unavailable state. `GET /api/health` reports API and database status. No operational gauge feed, prediction, or warning is available.

The Windows host has Tailscale 1.104.7 installed and reports connected at `100.74.126.99`; the other listed tailnet devices are offline. `tailscale serve status` currently reports no Serve configuration. Android Studio and SDK platform 34/build tools are installed.

## Local emulator verification — 2026-12-11

- Updated the workspace clone to fork commit `61d2b3b` (`feat(assam): add model feature inventory and scenario lab`). The Android app now reads `/api/assam/models/features` and renders the feature order, descriptions, and availability in Research.
- The API 35 AVD had an offline ADB transport. A graceful emulator shutdown and a clean boot with `-no-snapshot-load` restored `emulator-5554` to `device`; no AVD data was wiped.
- The website and API run at `127.0.0.1:5175` and `127.0.0.1:8010`. The Android WebView uses `adb reverse tcp:5175 tcp:5175`; Vite proxies its API calls to the backend.
- The Android workspace app now displays the shared website. `CITY_TWIN_WEB_APP_URL` configures a private HTTPS site for a physical phone; debug defaults to loopback port 5175.
- MongoDB is running as a Windows service. After restarting the API with the root `.env` settings, `/api/health` reports `{"status":"ok","database":"connected"}`. All four model-performance endpoints return HTTP 200.
- The rendered site has a global globe and Assam corridor viewpoint with OSM roads and gauge points. The checkout does not contain an Assam boundary/flood polygon layer or routable evacuation graph, so it cannot yet accurately shade flood zones or calculate evacuation routes. There is no live gauge feed.
- The generated APK and emulator screenshot are local review artifacts under `work/private-host/` and are ignored by Git.
