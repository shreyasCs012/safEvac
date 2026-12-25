# safEvac for Android (`v0.5.0`)

Open this `android/` folder in Android Studio. Sync Gradle, select the `app` module/run configuration, and run on a phone or API 35 emulator.

The Android app wraps the live **safEvac Civilian App** (`https://safevac-ui.vercel.app/?mode=app`) in Android WebView with native GPS geolocation permission bridging (`ACCESS_FINE_LOCATION`, `ACCESS_COARSE_LOCATION`). It includes:
- Translucent **Liquid Glass UI** with **Top** (satellite + roads) and **3D** (extruded buildings) viewpoints
- Always-on background GPS with free map browsing (no camera snap-back)
- JRC CEMS-GloFAS RP100 flood hazard layer and live Open-Meteo weather / Flood Alert mode
- Optimised shelter routing (`★ Optimised`) with selectable `#1 / #2 / #3` destination chips
- Talking **pixel medic companion** with floating speech bubble and tap-to-speak directions (no `"you are here"` text clutter)

For local emulator development against a local API/frontend instead of Vercel, start MongoDB (`127.0.0.1:27017`), the API on `127.0.0.1:8010`, and the website on `127.0.0.1:5175`, then run:

```powershell
adb reverse tcp:8010 tcp:8010
adb reverse tcp:5175 tcp:5175
```

The website calls the API through Vite's `/api` proxy, so the map, station data, flood hazard tiles, evacuation routing demo, and MongoDB health status use the same backend as the desktop browser.

For a physical phone on the same tailnet, build with `CITY_TWIN_WEB_APP_URL` set to the private HTTPS website origin. Release builds do not allow cleartext HTTP and do not ship a Tailscale hostname or credentials.

Note: Evacuation routes are labeled **demo, not official evacuation guidance**. Green JRC RP100 cells indicate no flooding mapped in the 100-year modelled scenario only, never guaranteed safety. No live gauge feed or operational forecast is connected. See [`docs/android_app.md`](../docs/android_app.md).
