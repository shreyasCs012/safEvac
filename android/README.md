# safEvac for Android

Open this `android/` folder in Android Studio. Sync Gradle, select the `app` module/run configuration, and run on a phone or emulator. The app hosts the shared `safEvac` responsive website in Android WebView, including its MapLibre GL JS Top/3D/Assam/World map views, JRC CEMS-GloFAS RP100 flood hazard layer, and OSM evacuation routing demo.

For the emulator, start MongoDB (`127.0.0.1:27017`), the API on `127.0.0.1:8010`, and the website on `127.0.0.1:5175`, then run:

```powershell
adb reverse tcp:8010 tcp:8010
adb reverse tcp:5175 tcp:5175
```

The website calls the API through Vite's `/api` proxy, so the map, station data, flood hazard tiles, evacuation routing demo, and MongoDB health status use the same backend as the desktop browser.

For a physical phone on the same tailnet, build with `CITY_TWIN_WEB_APP_URL` set to the private HTTPS website origin. Release builds do not allow cleartext HTTP and do not ship a Tailscale hostname or credentials.

Note: Evacuation routes are labeled **demo, not official evacuation guidance**. Green JRC RP100 cells indicate no flooding mapped in the 100-year modelled scenario only, never guaranteed safety. No live gauge feed or operational forecast is connected. See [`docs/android_app.md`](../docs/android_app.md).
