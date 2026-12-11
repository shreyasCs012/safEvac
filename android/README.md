# City Disaster Twin for Android

Open this `android/` folder in Android Studio. Sync Gradle, select the `app` module/run configuration, and run on a phone or emulator. The app hosts the same responsive website in Android WebView, including its interactive Cesium world and Assam map views.

For the emulator, start the API on `127.0.0.1:8010` and the website on `127.0.0.1:5175`, then run `adb reverse tcp:5175 tcp:5175`. The website talks to the API through Vite's `/api` proxy, so the map, station data, and database status use the same backend as the desktop browser.

For a phone on the same tailnet, build with `CITY_TWIN_WEB_APP_URL` set to the private HTTPS website origin. The device must be connected to the same tailnet as the Windows host. The release build does not allow cleartext HTTP and does not ship a Tailscale hostname or credentials.

The map shows OpenStreetMap road and place tiles plus archived gauge points. The supplied checkout has no verified flood extent polygons, evacuation road graph, elevation terrain layer, or live observations, so red/green flood footprint coloring and routed evacuation paths are not displayed. Historical gauge data and four retrospective model artifacts remain research material, not live geographic forecasts. See [`docs/android_app.md`](../docs/android_app.md) for hosting and data limitations.
