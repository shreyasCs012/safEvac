# safEvac Civilian App Branch (`safevac-app`)

This branch tracks the dedicated mobile (`android/`) and Windows desktop launcher (`android/desktop-launcher/`) app wrappers for **safEvac** (`v0.2.0`).

## What's included in Civilian App Mode (`?mode=app`)
- **Map-only interface for civilians** — hides research tabs, drawers, and manual place dropdowns.
- **Liquid Glass & Opal-inspired UI** — translucent specular glass action dock, iridescent alert card rim, and 3-step evacuation readiness strip (`1. GPS` → `2. Alert` → `3. Green Route`).
- **Original Pixel Medic Companion (`YOU ARE HERE`)** — animated pastel-pink pixel-art medic helper floating at the device's live GPS location.
- **Standalone phone operation** — works on Android phones over mobile data or Wi-Fi without needing a PC connection:
  - Live device GPS (`ACCESS_FINE_LOCATION` / `ACCESS_COARSE_LOCATION` + WebView `onGeolocationPermissionsShowPrompt`)
  - Live **Open-Meteo** weather broadcast + incoming flood alert guidelines
  - **OpenStreetMap Overpass** nearby shelters + **OSRM** road-following green evacuation routes (`#1/#2/#3`)
  - Single **`Demo`** toggle (red/amber/green local Flood RP100/1000 demo zones + storm drill)

## Build the Android Phone APK (`v0.2.0`)
```powershell
cd android
$env:JAVA_HOME = 'C:\Program Files\Android\Android Studio\jbr'
.\gradlew.bat assembleDebug testDebugUnitTest --no-daemon
```
Built APKs are git-ignored; export from `%TEMP%\safevac-android-build\app\outputs\apk\debug\app-debug.apk`.
