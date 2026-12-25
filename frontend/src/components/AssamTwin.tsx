import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  downloadAssamScenarioExample,
  downloadAssamScenarioTemplate,
  getAssamBacktest,
  getAssamFeatureInventory,
  getAssamHistory,
  getAssamModelInfo,
  getAssamScenarioExample,
  getAssamStationPerformance,
  getAssamStations,
  getIndiaDangerZones,
  getLiveWeather,
  validateAssamScenario,
  type AssamBacktest,
  type AssamFeatureInventory,
  type AssamModelInfo,
  type AssamObservation,
  type AssamScenario,
  type AssamStation,
  type IndiaDangerZone,
  type LiveWeatherAdvisory,
  type StationPerformance,
} from "../api/assam";
import { fetchHealth } from "../api/health";
import {
  AssamMap,
  type DeviceLocationPoint,
  type FocusSource,
  type GuidedRouteRequest,
  type MapViewMode,
} from "./AssamMap";
import {
  BeaconPixelIcon,
  GaugePixelIcon,
  SafevacShieldIcon,
  TabGlyph,
  ViewCubePixelIcon,
} from "./PixelIcons";

type Tab =
  | "Map"
  | "Overview"
  | "River Stations"
  | "Predictions"
  | "Historical Analysis"
  | "Model Performance"
  | "Model Features"
  | "Scenario Lab";

const allTabs: Tab[] = [
  "Map",
  "Overview",
  "River Stations",
  "Predictions",
  "Historical Analysis",
  "Model Performance",
  "Model Features",
  "Scenario Lab",
];

const targets = [
  "target_above_warning_24h",
  "target_above_danger_24h",
  "target_above_warning_48h",
  "target_above_danger_48h",
];

const targetLabel = (target: string) =>
  `${target.includes("warning") ? "Warning" : "Danger"} · D+${target.endsWith("24h") ? "1" : "2"}`;

const VIEW_CYCLE: MapViewMode[] = ["top", "tilt3d", "corridor", "world"];

export function AssamTwin() {
  const isAppMode = useMemo(() => {
    if (typeof window === "undefined") return false;
    return new URLSearchParams(window.location.search).get("mode") === "app";
  }, []);
  const [tab, setTab] = useState<Tab>("Map");
  const [mapView, setMapView] = useState<MapViewMode>("top");
  const [stations, setStations] = useState<AssamStation[]>([]);
  const [zones, setZones] = useState<IndiaDangerZone[]>([]);
  const [selectedZoneId, setSelectedZoneId] = useState("assam-guwahati");
  const [selectedCode, setSelectedCode] = useState("");
  const [focusSource, setFocusSource] = useState<FocusSource>(isAppMode ? "gps" : "zone");
  const [history, setHistory] = useState<AssamObservation[]>([]);
  const [modelInfo, setModelInfo] = useState<AssamModelInfo | null>(null);
  const [featureInventory, setFeatureInventory] = useState<AssamFeatureInventory | null>(null);
  const [scenarioResult, setScenarioResult] = useState<AssamScenario | null>(null);
  const [scenarioHistory, setScenarioHistory] = useState<AssamScenario[]>([]);
  const [scenarioFile, setScenarioFile] = useState("");
  const [scenarioBusy, setScenarioBusy] = useState(false);
  const [backtest, setBacktest] = useState<AssamBacktest | null>(null);
  const [stationPerformance, setStationPerformance] = useState<StationPerformance | null>(null);
  const [performanceTarget, setPerformanceTarget] = useState(targets[0]);
  const [target, setTarget] = useState(targets[0]);
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [search, setSearch] = useState("");
  const [apiState, setApiState] = useState<"loading" | "ready" | "offline">("loading");
  const [databaseState, setDatabaseState] = useState<
    "checking" | "connected" | "not_configured" | "unavailable"
  >("checking");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  // Demo mode is ONLY for the Website simulation; Civilian App Mode (?mode=app) has NO demo mode.
  const [demoMode, setDemoMode] = useState(!isAppMode);
  const effectiveDemoMode = isAppMode ? false : demoMode;
  const [deviceLocation, setDeviceLocation] = useState<DeviceLocationPoint | null>(null);
  const [locating, setLocating] = useState(false);
  const [locationNotice, setLocationNotice] = useState("");
  const [weather, setWeather] = useState<LiveWeatherAdvisory | null>(null);
  const [guidelinesModalOpen, setGuidelinesModalOpen] = useState(false);
  const [guidelinesChecked, setGuidelinesChecked] = useState(true);
  const [guidedRouteRequest, setGuidedRouteRequest] = useState<GuidedRouteRequest | null>(null);
  const [recenterGpsNonce, setRecenterGpsNonce] = useState(0);
  const focusIntentRef = useRef(0);
  const hasInitialGpsCenterRef = useRef(false);

  const selected = stations.find((station) => station.station_code === selectedCode) ?? null;
  const latest = history.at(-1) ?? null;
  const observedState =
    !latest || latest.level_max === null
      ? "unknown"
      : latest.danger_level !== null && latest.level_max >= latest.danger_level
      ? "danger"
      : latest.warning_level !== null && latest.level_max >= latest.warning_level
      ? "warning"
      : "normal";

  const onSelect = useCallback((code: string) => {
    focusIntentRef.current += 1;
    setGuidedRouteRequest(null);
    setFocusSource("station");
    setSelectedCode(code);
    const matchingZone = zones.find((z) => z.station_code === code);
    if (matchingZone) setSelectedZoneId(matchingZone.id);
    else setSelectedZoneId("");
  }, [zones]);

  const onSelectZone = useCallback((zoneId: string) => {
    focusIntentRef.current += 1;
    setGuidedRouteRequest(null);
    setFocusSource("zone");
    setSelectedZoneId(zoneId);
    const z = zones.find((item) => item.id === zoneId);
    if (z?.station_code) setSelectedCode(z.station_code);
  }, [zones]);

  useEffect(() => {
    const controller = new AbortController();
    Promise.all([
      getAssamStations(controller.signal),
      getAssamModelInfo(controller.signal),
      getIndiaDangerZones(controller.signal),
    ])
      .then(([stationResponse, models, zoneResponse]) => {
        setStations(stationResponse.stations);
        setSelectedCode((current) => current || stationResponse.stations[0]?.station_code || "");
        setModelInfo(models);
        setZones(zoneResponse.zones);
        setApiState("ready");
      })
      .catch(() => setApiState("offline"));
    return () => controller.abort();
  }, []);

  useEffect(() => {
    if (tab !== "Model Features") return;
    const controller = new AbortController();
    getAssamFeatureInventory(controller.signal)
      .then(setFeatureInventory)
      .catch((error: Error) => setMessage(error.message));
    return () => controller.abort();
  }, [tab]);

  useEffect(() => {
    const controller = new AbortController();
    fetchHealth(controller.signal)
      .then((health) => setDatabaseState(health.database))
      .catch(() => setDatabaseState("unavailable"));
    return () => controller.abort();
  }, []);

  useEffect(() => {
    if (!selectedCode) return;
    const controller = new AbortController();
    setHistory([]);
    setBacktest(null);
    setMessage("");
    getAssamHistory(selectedCode, controller.signal)
      .then((result) => setHistory(result.records))
      .catch((error: Error) => setMessage(error.message));
    return () => controller.abort();
  }, [selectedCode]);

  useEffect(() => {
    if (tab !== "Model Performance" || !modelInfo?.inference_artifacts_available) return;
    const controller = new AbortController();
    getAssamStationPerformance(performanceTarget, controller.signal)
      .then(setStationPerformance)
      .catch((error: Error) => setMessage(error.message));
    return () => controller.abort();
  }, [tab, performanceTarget, modelInfo?.inference_artifacts_available]);

  const filteredStations = useMemo(
    () =>
      stations.filter((station) =>
        `${station.station_name} ${station.station_code} ${station.river_name ?? ""}`
          .toLowerCase()
          .includes(search.toLowerCase())
      ),
    [stations, search]
  );

  const historyChart = useMemo(
    () => history.map((row) => ({ ...row, shortDate: row.date.slice(0, 10) })),
    [history]
  );

  const runBacktest = async () => {
    if (!selectedCode) return;
    setBusy(true);
    setMessage("");
    try {
      setBacktest(
        await getAssamBacktest(selectedCode, target, dateFrom || undefined, dateTo || undefined)
      );
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Backtest request failed.");
      setBacktest(null);
    } finally {
      setBusy(false);
    }
  };

  const keepScenario = (result: AssamScenario) => {
    setScenarioResult(result);
    setScenarioHistory((current) => [result, ...current].slice(0, 10));
  };

  const runScenarioExample = async (name: "normal" | "emergency") => {
    setScenarioBusy(true);
    setMessage("");
    try {
      keepScenario(await getAssamScenarioExample(name));
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Could not load scenario example.");
    } finally {
      setScenarioBusy(false);
    }
  };

  const uploadScenario = async (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (!file) return;
    setScenarioFile(file.name);
    setScenarioBusy(true);
    setMessage("");
    try {
      keepScenario(await validateAssamScenario(await file.text()));
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Scenario CSV validation failed.");
    } finally {
      setScenarioBusy(false);
      event.target.value = "";
    }
  };

  const cycleView = () => {
    const idx = VIEW_CYCLE.indexOf(mapView);
    const next = VIEW_CYCLE[(idx + 1) % VIEW_CYCLE.length];
    setMapView(next);
    if (tab !== "Map") setTab("Map");
  };

  const activeZone = zones.find((z) => z.id === selectedZoneId) ?? null;
  const activeFocusLat =
    focusSource === "gps" && deviceLocation
      ? deviceLocation.lat
      : focusSource === "station" && selected?.latitude != null
      ? selected.latitude
      : activeZone?.lat ?? selected?.latitude ?? 26.1903;
  const activeFocusLon =
    focusSource === "gps" && deviceLocation
      ? deviceLocation.lon
      : focusSource === "station" && selected?.longitude != null
      ? selected.longitude
      : activeZone?.lon ?? selected?.longitude ?? 91.745;

  const triggerGuidedRoute = useCallback(
    (lat: number, lon: number, originLabel: string) => {
      setTab("Map");
      setGuidedRouteRequest({
        lat,
        lon,
        nonce: Date.now(),
        originLabel,
      });
    },
    []
  );

  const fetchApproxIpLocation = useCallback(async (): Promise<DeviceLocationPoint | null> => {
    const controller = new AbortController();
    const timer = window.setTimeout(() => controller.abort(), 5000);
    try {
      const resp = await fetch("https://ipwho.is/", {
        signal: controller.signal,
      });
      if (resp.ok) {
        const data = (await resp.json()) as { success?: boolean; latitude?: number; longitude?: number };
        const lat = Number(data.latitude);
        const lon = Number(data.longitude);
        if (data.success !== false && Number.isFinite(lat) && Number.isFinite(lon)) {
          return { lat, lon, accuracy: 2500 };
        }
      }
      const resp2 = await fetch("https://get.geojs.io/v1/ip/geo.json", {
        signal: controller.signal,
      });
      if (!resp2.ok) return null;
      const data2 = (await resp2.json()) as { latitude?: string; longitude?: string };
      const lat2 = Number(data2.latitude);
      const lon2 = Number(data2.longitude);
      if (!Number.isFinite(lat2) || !Number.isFinite(lon2)) return null;
      return { lat: lat2, lon: lon2, accuracy: 5000 };
    } catch {
      return null;
    } finally {
      window.clearTimeout(timer);
    }
  }, []);

  const detectDeviceLocation = useCallback(
    (autoRouteAfter = true) => {
      const intentToken = ++focusIntentRef.current;
      const applyResolvedLocation = (
        pt: DeviceLocationPoint,
        notice: string,
        originLabel: string
      ) => {
        setLocating(false);
        setDeviceLocation(pt);
        // Prevent snap-back: if the user clicked Assam or panned away while GPS was locking,
        // keep their chosen location focused and do not pull the camera back!
        if (focusIntentRef.current !== intentToken) {
          return;
        }
        setFocusSource("gps");
        setRecenterGpsNonce(Date.now());
        setLocationNotice(notice);
        if (autoRouteAfter) {
          triggerGuidedRoute(pt.lat, pt.lon, originLabel);
        }
      };

      const runFallback = async (errCode?: number) => {
        const approx = await fetchApproxIpLocation();
        if (approx) {
          applyResolvedLocation(
            approx,
            "Network location active (enable OS/browser GPS for metre-level accuracy)",
            "Your approximate location"
          );
          return;
        }
        setLocating(false);
        if (focusIntentRef.current !== intentToken) {
          return;
        }
        setLocationNotice(
          errCode === 1
            ? "Location permission denied — you can still browse the map and tap any location."
            : "Could not lock GPS right now — you can still browse any location on the map."
        );
      };

      setLocating(true);
      setLocationNotice("");
      if (typeof navigator === "undefined" || !("geolocation" in navigator)) {
        void runFallback();
        return;
      }
      navigator.geolocation.getCurrentPosition(
        (pos) => {
          const pt: DeviceLocationPoint = {
            lat: pos.coords.latitude,
            lon: pos.coords.longitude,
            accuracy: Math.round(pos.coords.accuracy),
          };
          applyResolvedLocation(
            pt,
            `Device GPS active (±${pt.accuracy ?? 0} m)`,
            "Your device location"
          );
        },
        (err) => {
          void runFallback(err.code);
        },
        { enableHighAccuracy: true, timeout: 8000, maximumAge: 60000 }
      );
    },
    [fetchApproxIpLocation, triggerGuidedRoute]
  );

  // Keep GPS live continuously in the background so the companion pin follows your device,
  // while NEVER pulling/redirecting the map camera back to you when browsing other places!
  useEffect(() => {
    let cancelled = false;
    // In App Mode, immediately resolve network location in parallel so the map opens
    // on your live region right away instead of sitting on Assam waiting for GPS timeout.
    if (isAppMode && !hasInitialGpsCenterRef.current) {
      void fetchApproxIpLocation().then((approx) => {
        if (cancelled || !approx) return;
        setDeviceLocation((prev) => prev ?? approx);
        if (!hasInitialGpsCenterRef.current) {
          hasInitialGpsCenterRef.current = true;
          setRecenterGpsNonce(Date.now());
        }
      });
    }
    if (typeof navigator === "undefined" || !("geolocation" in navigator)) {
      return () => {
        cancelled = true;
      };
    }
    const watchId = navigator.geolocation.watchPosition(
      (pos) => {
        const pt: DeviceLocationPoint = {
          lat: pos.coords.latitude,
          lon: pos.coords.longitude,
          accuracy: Math.round(pos.coords.accuracy),
        };
        setDeviceLocation(pt);
        // In App Mode, smoothly center once on initial startup lock only; afterwards let user browse freely!
        if (isAppMode && !hasInitialGpsCenterRef.current) {
          hasInitialGpsCenterRef.current = true;
          setRecenterGpsNonce(Date.now());
        }
      },
      () => {},
      { enableHighAccuracy: true, maximumAge: 5000, timeout: 15000 }
    );
    return () => {
      cancelled = true;
      navigator.geolocation.clearWatch(watchId);
    };
  }, [isAppMode, fetchApproxIpLocation]);

  useEffect(() => {
    const controller = new AbortController();
    getLiveWeather(activeFocusLat, activeFocusLon, effectiveDemoMode, controller.signal)
      .then((res) => {
        setWeather(res);
        if (!effectiveDemoMode && res.alert_recommended) {
          setGuidelinesModalOpen(true);
        }
      })
      .catch(() => {});
    const timer = window.setInterval(() => {
      getLiveWeather(activeFocusLat, activeFocusLon, effectiveDemoMode)
        .then((res) => {
          setWeather(res);
          if (!effectiveDemoMode && res.alert_recommended) setGuidelinesModalOpen(true);
        })
        .catch(() => {});
    }, 300000);
    return () => {
      controller.abort();
      window.clearInterval(timer);
    };
  }, [activeFocusLat, activeFocusLon, effectiveDemoMode]);

  const handleAcceptGuidelinesAndRoute = useCallback(() => {
    setGuidelinesModalOpen(false);
    setTab("Map");
    if (deviceLocation) {
      setFocusSource("gps");
      triggerGuidedRoute(deviceLocation.lat, deviceLocation.lon, "Your location (Red zone)");
    } else {
      detectDeviceLocation(true);
    }
  }, [deviceLocation, detectDeviceLocation, triggerGuidedRoute]);

  const scenarioHasAlert = Boolean(
    scenarioResult?.rows.some((r) => r.status === "warning" || r.status === "danger")
  );
  const zoneHasHazard = Boolean(activeZone && (activeZone.rp100_hazard_level ?? 0) >= 1);
  const stationHasHazard = Boolean(selected && (selected.rp100_hazard_level ?? 0) >= 1);
  const gaugeHasAlert = observedState === "warning" || observedState === "danger";
  const weatherHasAlert = Boolean(weather?.alert_recommended || effectiveDemoMode);
  const alertActive = isAppMode
    ? Boolean(weather?.alert_recommended)
    : effectiveDemoMode ||
      weatherHasAlert ||
      scenarioHasAlert ||
      gaugeHasAlert ||
      (focusSource !== "gps" && (zoneHasHazard || stationHasHazard));
  const alertReason =
    effectiveDemoMode
      ? weather?.headline ?? "Demo mode · Flood RP100/1000 red zone & green evacuation routes shown"
      : weather?.alert_recommended && weather
      ? weather.headline
      : scenarioHasAlert
      ? "Scenario Lab alert · showing green evacuation routes (demo)"
      : gaugeHasAlert
      ? `Archived ${observedState.toUpperCase()} status at ${selected?.station_name ?? "station"}`
      : activeZone && zoneHasHazard
      ? `RP100 flood hazard mapped near ${activeZone.name}`
      : selected && stationHasHazard
      ? `RP100 flood hazard mapped near ${selected.station_name}`
      : "";
  const drawerOpen = !isAppMode && tab !== "Map";
  const weatherSummaryTicker =
    weather?.available && weather.current && weather.forecast
      ? ` · LIVE WEATHER: ${weather.current.condition.toUpperCase()} ${weather.current.temperature_c}°C, ${weather.forecast.next_24h_rain_mm}MM/24H (${weather.flood_risk_level.toUpperCase()} RISK)`
      : "";
  const activePlaceLabel =
    focusSource === "gps" && deviceLocation
      ? `DEVICE GPS (${deviceLocation.lat.toFixed(3)}, ${deviceLocation.lon.toFixed(3)})`
      : focusSource === "station" && selected
      ? selected.station_name.toUpperCase()
      : activeZone
      ? `${activeZone.state.toUpperCase()} — ${activeZone.name.toUpperCase()}`
      : selected?.station_name?.toUpperCase() ?? "INDIA";
  const tickerText = `SAFEVAC FLOOD NAVIGATION · API: ${apiState.toUpperCase()}${weatherSummaryTicker}${alertActive ? " · ALERT: GREEN EVACUATION ROUTES SHOWN (DEMO)" : ""} · LOCATION: ${activePlaceLabel} · JRC CEMS-GLOFAS RP100 · NO LIVE GAUGE FEED · EVACUATION ROUTES ARE DEMO, NOT OFFICIAL GUIDANCE ·`;

  return (
    <main className={`safevac-frame ${isAppMode ? "safevac-app-mode" : ""}`}>
      {!isAppMode && (
        <button
          className={`pixel-corner-btn corner-tl ${drawerOpen ? "active" : ""}`}
          onClick={() => setTab(drawerOpen ? "Map" : "Overview")}
          title={drawerOpen ? "Return to full-screen map" : "Open research & station dashboard"}
          aria-label={drawerOpen ? "Close research drawer" : "Open research drawer"}
        >
          <GaugePixelIcon />
        </button>
      )}

      {!isAppMode && (
        <button
          className="pixel-title-banner"
          onClick={() => setTab("Overview")}
          title="safEvac Flood Research — click for Overview & API status"
        >
          <span className="banner-word">safEvac</span>
          <SafevacShieldIcon />
          <span className="banner-word banner-sub">
            {focusSource === "gps" && deviceLocation
              ? "Live GPS"
              : focusSource === "station" && selected
              ? selected.station_name
              : activeZone
              ? activeZone.state
              : "India"}
          </span>
          <span
            className={`banner-led ${alertActive ? "alert" : apiState === "ready" && databaseState === "connected" ? "ok" : "warn"}`}
            title={`API ${apiState} · DB ${databaseState}${alertActive ? " · ALERT ACTIVE" : ""}`}
          />
        </button>
      )}

      {!isAppMode && (
        <button
          className="pixel-corner-btn corner-tr"
          onClick={cycleView}
          title={`Switch map view (current: ${mapView})`}
          aria-label="Cycle map viewpoint (Top, 3D Buildings, India, World)"
        >
          <ViewCubePixelIcon />
        </button>
      )}

      {!isAppMode && (
        <nav className="pixel-side-tabs" aria-label="Primary sections">
          <button
            className={`side-tab tab-map ${tab === "Map" ? "active" : ""}`}
            onClick={() => setTab("Map")}
            title="Full-screen Map"
            aria-label="Map"
          >
            <TabGlyph kind="map" />
            <span>MAP</span>
          </button>
          <button
            className={`side-tab tab-stations ${tab === "Overview" || tab === "River Stations" ? "active" : ""}`}
            onClick={() => setTab("River Stations")}
            title="River Stations & Overview"
            aria-label="River Stations"
          >
            <TabGlyph kind="stations" />
            <span>GAUGES</span>
          </button>
          <button
            className={`side-tab tab-hazard ${tab === "Predictions" || tab === "Historical Analysis" ? "active" : ""}`}
            onClick={() => setTab("Historical Analysis")}
            title="Predictions & Historical Backtest"
            aria-label="Historical Analysis"
          >
            <TabGlyph kind="hazard" />
            <span>TEST</span>
          </button>
          <button
            className={`side-tab tab-models ${tab === "Model Performance" || tab === "Model Features" ? "active" : ""}`}
            onClick={() => setTab("Model Performance")}
            title="Model Performance & Features"
            aria-label="Model Performance"
          >
            <TabGlyph kind="models" />
            <span>MODEL</span>
          </button>
          <button
            className={`side-tab tab-lab ${tab === "Scenario Lab" ? "active" : ""}`}
            onClick={() => setTab("Scenario Lab")}
            title="Scenario Lab"
            aria-label="Scenario Lab"
          >
            <TabGlyph kind="lab" />
            <span>LAB</span>
          </button>
        </nav>
      )}

      <div className="safevac-viewport">
        <div className="safevac-map-stage">
          <AssamMap
            isAppMode={isAppMode}
            focusSource={focusSource}
            stations={stations}
            selectedCode={selectedCode}
            observedState={observedState}
            onSelect={onSelect}
            zones={zones}
            selectedZoneId={selectedZoneId}
            onSelectZone={onSelectZone}
            externalView={mapView}
            onViewChange={setMapView}
            alertActive={alertActive}
            alertReason={alertReason}
            demoMode={effectiveDemoMode}
            onToggleDemoMode={
              isAppMode
                ? undefined
                : () => {
                    setDemoMode((prev) => {
                      const next = !prev;
                      if (next) setGuidelinesModalOpen(true);
                      return next;
                    });
                  }
            }
            deviceLocation={deviceLocation}
            recenterGpsNonce={recenterGpsNonce}
            locating={locating}
            onLocateMe={() => detectDeviceLocation(!isAppMode)}
            onRouteFromGps={() => {
              if (deviceLocation) {
                setFocusSource("gps");
                triggerGuidedRoute(deviceLocation.lat, deviceLocation.lon, "Your location");
              } else {
                detectDeviceLocation(true);
              }
            }}
            weather={weather}
            onOpenWeatherAlert={() => setGuidelinesModalOpen(true)}
            guidedRouteRequest={guidedRouteRequest}
          />
        </div>

        {!isAppMode && (
          <aside
            className={`safevac-drawer ${drawerOpen ? "open" : ""}`}
            aria-hidden={!drawerOpen}
          >
          <div className="drawer-header">
            <div className="drawer-brand">
              <strong>
                FIELD<span className="brand-light">/TWIN</span> · SAFEVAC
              </strong>
              <small>ASSAM RIVER-STAGE &amp; HAZARD RESEARCH</small>
            </div>
            <div className="drawer-pills">
              <div className={`api-pill ${apiState}`}>
                <span />
                {apiState === "ready"
                  ? "API READY"
                  : apiState === "loading"
                  ? "LOADING"
                  : "API OFFLINE"}
              </div>
              <div className={`api-pill database ${databaseState}`}>
                <span />
                DB {databaseState.replace("_", " ").toUpperCase()}
              </div>
              <button className="drawer-close-btn" onClick={() => setTab("Map")}>
                ✕ Map
              </button>
            </div>
          </div>

          <nav className="assam-nav" aria-label="Assam dashboard sections">
            {allTabs.map((item) => (
              <button
                key={item}
                className={tab === item ? "active" : ""}
                onClick={() => setTab(item)}
              >
                {item}
              </button>
            ))}
          </nav>

          <div className="drawer-scroll">
            <div className="assam-content">
              <div className="assam-heading">
                <div>
                  <span className="eyebrow">
                    ASSAM STATION NETWORK <b>/</b> {tab.toUpperCase()}
                  </span>
                  <h1>{tab === "Overview" ? "Assam river-stage twin" : tab}</h1>
                  <p>
                    Daily river-stage threshold research. Station status applies to its gauge record
                    only, never to nearby land.
                  </p>
                </div>
                <span className="scope-tag">NOT AN OPERATIONAL FORECAST</span>
              </div>

              {apiState === "offline" ? (
                <div className="notice notice-error">
                  The local API is unavailable. Start the backend to load the Assam data and model
                  evaluation.
                </div>
              ) : null}
              {message ? <div className="notice">{message}</div> : null}

              {tab === "Overview" && (
                <section className="overview-grid">
                  <div className="overview-main">
                    <div className="metric-grid">
                      <Metric
                        label="STATION CODES"
                        value={stations.length.toString()}
                        detail="Exact code identities retained"
                      />
                      <Metric
                        label="COORDINATE CHECKS"
                        value={`${stations.filter((s) => s.mappable).length}/${stations.length}`}
                        detail="Source tables agree; datum absent"
                      />
                      <Metric
                        label="LIVE OBSERVATIONS"
                        value="—"
                        detail="No operational feed connected"
                      />
                      <Metric
                        label="LIVE WARNINGS"
                        value="—"
                        detail="Not calculated from archive"
                      />
                    </div>
                    <div className="panel-card">
                      <div className="section-head">
                        <div>
                          <span className="eyebrow">STATION HISTORY</span>
                          <h2>{selected?.station_name ?? "Select a station"}</h2>
                        </div>
                        <button className="text-button" onClick={() => setTab("Map")}>
                          View on full map →
                        </button>
                      </div>
                      {latest && <span className="data-date">ARCHIVE · {latest.date}</span>}
                      <LevelChart rows={historyChart} />
                    </div>
                  </div>
                  <aside className="detail-column">
                    <StationPicker
                      stations={filteredStations}
                      selectedCode={selectedCode}
                      search={search}
                      setSearch={setSearch}
                      onSelect={onSelect}
                    />
                    <StationDetails
                      station={selected}
                      latest={latest}
                      historyCount={history.length}
                      observedState={observedState}
                    />
                    <OperationalCard />
                    <ModelSummary modelInfo={modelInfo} />
                  </aside>
                </section>
              )}

              {tab === "River Stations" && (
                <div className="station-page-grid">
                  <StationPicker
                    stations={filteredStations}
                    selectedCode={selectedCode}
                    search={search}
                    setSearch={setSearch}
                    onSelect={onSelect}
                  />
                  <div className="panel-card station-record-card">
                    <div className="section-head">
                      <span className="eyebrow">STATION RECORD</span>
                      <button className="text-button" onClick={() => setTab("Map")}>
                        Locate on map →
                      </button>
                    </div>
                    <StationDetails
                      station={selected}
                      latest={latest}
                      historyCount={history.length}
                      observedState={observedState}
                    />
                    <h2>Archived daily levels</h2>
                    <LevelChart rows={historyChart} />
                  </div>
                </div>
              )}

              {tab === "Predictions" && (
                <div className="research-grid">
                  <div className="panel-card">
                    <span className="eyebrow">CURRENT INFERENCE</span>
                    <h2>Live prediction unavailable</h2>
                    <p className="body-copy">
                      The source is a retrospective daily archive. No current observation feed or
                      publish-time metadata is available, so the service returns no operational
                      prediction and no issue timestamp.
                    </p>
                    <div className="not-available">
                      <strong>NO LIVE PROBABILITY</strong>
                      <span>
                        Historical model results are shown in the backtest and performance sections.
                      </span>
                    </div>
                  </div>
                  <div className="panel-card">
                    <span className="eyebrow">SUPPORTED RESEARCH TARGETS</span>
                    <h2>Calendar-day threshold exceedance</h2>
                    <div className="target-grid">
                      {targets.map((item) => (
                        <div className="target-card" key={item}>
                          <span>{targetLabel(item)}</span>
                          <strong>
                            {modelInfo?.inference_artifacts_available
                              ? "Artifact ready"
                              : "Artifact missing"}
                          </strong>
                          <small>Next / second future calendar date</small>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              )}

              {tab === "Historical Analysis" && (
                <div className="research-grid">
                  <div className="panel-card">
                    <span className="eyebrow">RETROSPECTIVE ONLY · FROZEN TEST PARTITION</span>
                    <h2>Station backtest</h2>
                    <p className="body-copy">
                      Predictions use only the selected input date’s current and lagged features.
                      Each outcome is paired with the exact future calendar-day record.
                    </p>
                    <div className="backtest-controls">
                      <label>
                        Station
                        <select value={selectedCode} onChange={(e) => onSelect(e.target.value)}>
                          {stations.map((s) => (
                            <option key={s.station_code} value={s.station_code}>
                              {s.station_name} · {s.station_code}
                            </option>
                          ))}
                        </select>
                      </label>
                      <label>
                        Target
                        <select value={target} onChange={(e) => setTarget(e.target.value)}>
                          {targets.map((item) => (
                            <option value={item} key={item}>
                              {targetLabel(item)}
                            </option>
                          ))}
                        </select>
                      </label>
                      <label>
                        From
                        <input
                          type="date"
                          value={dateFrom}
                          onChange={(e) => setDateFrom(e.target.value)}
                        />
                      </label>
                      <label>
                        Through
                        <input
                          type="date"
                          value={dateTo}
                          onChange={(e) => setDateTo(e.target.value)}
                        />
                      </label>
                      <button
                        className="primary-button"
                        disabled={!modelInfo?.inference_artifacts_available || busy}
                        onClick={runBacktest}
                      >
                        {busy ? "Running…" : "Run test-period backtest"}
                      </button>
                    </div>
                    {backtest && (
                      <>
                        <div className="confusion-grid">
                          {(
                            [
                              ["Correct warnings", backtest.metrics.tp],
                              ["Missed events", backtest.metrics.fn],
                              ["False alarms", backtest.metrics.fp],
                              ["Correct non-warnings", backtest.metrics.tn],
                            ] as const
                          ).map(([name, value]) => (
                            <div key={name}>
                              <small>{name}</small>
                              <strong>{value}</strong>
                            </div>
                          ))}
                        </div>
                        <p className="metric-line">
                          Precision {backtest.metrics.precision.toFixed(3)} · Recall{" "}
                          {backtest.metrics.recall.toFixed(3)} · F1{" "}
                          {backtest.metrics.f1.toFixed(3)} · {backtest.metrics.rows} records
                        </p>
                        <BacktestChart result={backtest} />
                      </>
                    )}
                  </div>
                  <aside className="panel-card">
                    <span className="eyebrow">EVALUATION LIMITS</span>
                    <h2>What this result means</h2>
                    <ul className="limit-list">
                      <li>Retrospective Assam station-day classification.</li>
                      <li>Horizon is the next/second calendar day, not an exact 24/48-hour lead.</li>
                      <li>
                        Publication timing is unknown, so historical feature availability cannot be
                        verified.
                      </li>
                      <li>No event-held-out or probability calibration evidence is available.</li>
                      <li>Not a Chalakudy model and not a spatial flood prediction.</li>
                    </ul>
                  </aside>
                </div>
              )}

              {tab === "Model Performance" && (
                <div className="performance-layout">
                  <div className="panel-card performance-card">
                    <div className="section-head">
                      <div>
                        <span className="eyebrow">CHRONOLOGICAL TEST HOLDOUT · BY STATION CODE</span>
                        <h2>Station-level model performance</h2>
                      </div>
                      <label className="performance-target">
                        Target
                        <select
                          value={performanceTarget}
                          onChange={(e) => setPerformanceTarget(e.target.value)}
                        >
                          {targets.map((item) => (
                            <option key={item} value={item}>
                              {targetLabel(item)}
                            </option>
                          ))}
                        </select>
                      </label>
                    </div>
                    <p className="body-copy">
                      Each bar uses predictions on the supplied test partition only. The probability
                      score is not calibrated, and the station codes remain distinct.
                    </p>
                    {stationPerformance && (
                      <>
                        <div className="performance-chart">
                          <ResponsiveContainer
                            width="100%"
                            height={Math.max(420, stationPerformance.stations.length * 28)}
                          >
                            <BarChart
                              data={stationPerformance.stations}
                              layout="vertical"
                              margin={{ top: 10, right: 25, bottom: 10, left: 25 }}
                            >
                              <CartesianGrid stroke="#23323a" strokeDasharray="3 5" />
                              <XAxis
                                type="number"
                                domain={[0, 1]}
                                tick={{ fill: "#829398", fontSize: 9 }}
                              />
                              <YAxis
                                type="category"
                                dataKey="station_code"
                                width={130}
                                tick={{ fill: "#b9c8ca", fontSize: 9 }}
                              />
                              <Tooltip
                                contentStyle={{
                                  background: "#101a21",
                                  border: "1px solid #30434b",
                                  color: "#e4ecee",
                                  fontSize: 11,
                                }}
                              />
                              <Legend />
                              <Bar dataKey="recall" fill="#67cbb7" barSize={7} />
                              <Bar dataKey="precision" fill="#719acb" barSize={7} />
                              <Bar dataKey="f1" fill="#dbb768" barSize={7} />
                            </BarChart>
                          </ResponsiveContainer>
                        </div>
                        <div className="table-scroll">
                          <table>
                            <thead>
                              <tr>
                                <th>Station code</th>
                                <th>Test rows</th>
                                <th>Recall</th>
                                <th>Precision</th>
                                <th>F1</th>
                                <th>False negatives</th>
                              </tr>
                            </thead>
                            <tbody>
                              {stationPerformance.stations.map((row) => (
                                <tr key={row.station_code}>
                                  <td>{row.station_code}</td>
                                  <td>{row.rows}</td>
                                  <td>{row.recall.toFixed(3)}</td>
                                  <td>{row.precision.toFixed(3)}</td>
                                  <td>{row.f1.toFixed(3)}</td>
                                  <td>{row.false_negatives}</td>
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </div>
                      </>
                    )}
                  </div>
                  <aside className="panel-card">
                    <span className="eyebrow">MODEL LEVEL SUMMARY</span>
                    <h2>Completed evaluation</h2>
                    <div className="table-scroll">
                      <table>
                        <thead>
                          <tr>
                            <th>Target</th>
                            <th>F1</th>
                            <th>Recall</th>
                            <th>Rows</th>
                          </tr>
                        </thead>
                        <tbody>
                          {(modelInfo?.evaluation_metrics ?? []).map((row, index) => (
                            <tr key={String(row.target ?? index)}>
                              <td>{targetLabel(String(row.target ?? ""))}</td>
                              <td>{fmt(row.f1)}</td>
                              <td>{fmt(row.recall)}</td>
                              <td>{fmt(row.rows)}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </aside>
                </div>
              )}

              {tab === "Model Features" && (
                <div className="research-grid">
                  <section className="panel-card">
                    <span className="eyebrow">SAVED MODEL INPUT CONTRACT</span>
                    <h2>Ordered features used by all four targets</h2>
                    <p className="body-copy">
                      The inference artifact expects these ten numeric values in this exact order.
                      Missing feature values are median-imputed; missing indicators are appended
                      for the lag and rise fields.
                    </p>
                    {featureInventory ? (
                      <div className="table-scroll">
                        <table>
                          <thead>
                            <tr>
                              <th>#</th>
                              <th>Feature</th>
                              <th>Description</th>
                              <th>Units</th>
                              <th>Availability</th>
                            </tr>
                          </thead>
                          <tbody>
                            {featureInventory.features.map((feature) => (
                              <tr key={feature.name}>
                                <td>{feature.position}</td>
                                <td>
                                  <code>{feature.name}</code>
                                </td>
                                <td>{feature.description}</td>
                                <td>{feature.unit}</td>
                                <td>{feature.availability}</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    ) : (
                      <p className="chart-empty">Loading feature inventory…</p>
                    )}
                    <div className="notice notice-error">
                      Uploaded point observations cannot be converted to the saved daily feature
                      vector: daily aggregation and lag/rise/margin formulas are not documented.
                    </div>
                  </section>
                  <aside className="panel-card">
                    <span className="eyebrow">TRAINING &amp; EVALUATION</span>
                    <h2>Reproducibility notes</h2>
                    <dl className="feature-details">
                      <dt>Model</dt>
                      <dd>
                        {modelInfo?.model_type ??
                          "Median imputation + StandardScaler + balanced logistic regression"}
                      </dd>
                      <dt>Training</dt>
                      <dd>
                        {modelInfo?.training_partition ?? "Chronological train partition only"}
                      </dd>
                      <dt>Threshold selection</dt>
                      <dd>
                        {modelInfo?.validation_partition ??
                          "Chronological validation partition; maximum F1"}
                      </dd>
                      <dt>Evaluation</dt>
                      <dd>{modelInfo?.test_partition ?? "Frozen chronological test partition"}</dd>
                      <dt>Feature importance</dt>
                      <dd>
                        {featureInventory?.feature_importance_note ??
                          "Not calculated. Coefficients are not feature importance."}
                      </dd>
                    </dl>
                  </aside>
                </div>
              )}

              {tab === "Scenario Lab" && (
                <div className="scenario-layout">
                  <section className="panel-card">
                    <span className="eyebrow">CSV INPUT · SCENARIO ONLY</span>
                    <h2>Validate a station scenario</h2>
                    <p className="body-copy">
                      Upload timestamped records with station_code, timezone-aware observed_at,
                      water_level, water_level_unit, source and quality_flag. Uploaded rows remain
                      status unknown when archived threshold units cannot be verified.
                    </p>
                    <div className="scenario-actions">
                      <button
                        className="text-button"
                        onClick={() =>
                          void downloadAssamScenarioTemplate().catch((error: Error) =>
                            setMessage(error.message)
                          )
                        }
                      >
                        Download CSV template
                      </button>
                      <label className="upload-button">
                        Choose CSV
                        <input type="file" accept=".csv,text/csv" onChange={uploadScenario} />
                      </label>
                      <button
                        className="text-button"
                        disabled={scenarioBusy}
                        onClick={() => void runScenarioExample("normal")}
                      >
                        Load normal demo
                      </button>
                      <button
                        className="text-button"
                        disabled={scenarioBusy}
                        onClick={() => void runScenarioExample("emergency")}
                      >
                        Load emergency demo
                      </button>
                      <button
                        className="text-button"
                        onClick={() =>
                          void downloadAssamScenarioExample("normal").catch((error: Error) =>
                            setMessage(error.message)
                          )
                        }
                      >
                        Download normal CSV
                      </button>
                      <button
                        className="text-button"
                        onClick={() =>
                          void downloadAssamScenarioExample("emergency").catch((error: Error) =>
                            setMessage(error.message)
                          )
                        }
                      >
                        Download emergency CSV
                      </button>
                      <button
                        className="text-button"
                        onClick={() => {
                          setScenarioResult(null);
                          setScenarioHistory([]);
                          setScenarioFile("");
                        }}
                      >
                        Reset lab
                      </button>
                    </div>
                    {scenarioFile && <small className="units-note">File: {scenarioFile}</small>}
                    <div className="scenario-warning">
                      <strong>Scientific limits</strong>
                      <span>
                        No unit conversion, stale-as-normal assignment, geographical flood
                        inference, or model inference occurs here.
                      </span>
                    </div>
                    {scenarioResult && (
                      <>
                        <div className="scenario-summary">
                          <strong>
                            {scenarioResult.label ??
                              `Scenario validation · ${scenarioResult.accepted_rows}/${scenarioResult.row_count} valid rows`}
                          </strong>
                          <span>Model inference: {scenarioResult.model_inference}</span>
                          {scenarioResult.threshold_caveat && (
                            <small>{scenarioResult.threshold_caveat}</small>
                          )}
                          {scenarioResult.model_inference_reason && (
                            <small>{scenarioResult.model_inference_reason}</small>
                          )}
                        </div>
                        <div className="table-scroll">
                          <table>
                            <thead>
                              <tr>
                                <th>Station</th>
                                <th>Time (UTC)</th>
                                <th>Water level</th>
                                <th>Source / type</th>
                                <th>Status</th>
                                <th>Validation details</th>
                              </tr>
                            </thead>
                            <tbody>
                              {scenarioResult.rows.map((row) => (
                                <tr key={`${row.row_number}-${row.station_code}`}>
                                  <td>{row.station_code}</td>
                                  <td>{row.observed_at ?? "Invalid timestamp"}</td>
                                  <td>
                                    {row.water_level ?? "—"} {row.water_level_unit}
                                  </td>
                                  <td>{row.record_type}</td>
                                  <td>
                                    <strong className={`scenario-status ${row.status}`}>
                                      {row.status.toUpperCase()}
                                    </strong>
                                  </td>
                                  <td>{[...row.errors, ...row.warnings].join(" · ") || row.reason}</td>
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </div>
                      </>
                    )}
                    {scenarioHistory.length > 0 && (
                      <details className="scenario-history">
                        <summary>In-memory scenario history ({scenarioHistory.length})</summary>
                        {scenarioHistory.map((result, index) => (
                          <p key={`${index}-${result.label ?? result.rows[0]?.observed_at}`}>
                            {result.label ?? `${result.accepted_rows}/${result.row_count} rows`} ·{" "}
                            {result.rows[0]?.status ?? "no status"}
                          </p>
                        ))}
                      </details>
                    )}
                  </section>
                  <aside className="scenario-side">
                    <StationPicker
                      stations={filteredStations}
                      selectedCode={selectedCode}
                      search={search}
                      setSearch={setSearch}
                      onSelect={onSelect}
                    />
                    <button className="primary-button" onClick={() => setTab("Map")}>
                      View selected gauge on map →
                    </button>
                  </aside>
                </div>
              )}
            </div>
          </div>
        </aside>
        )}
      </div>

      {guidelinesModalOpen && (
        <div className="flood-alert-backdrop" role="dialog" aria-modal="true" aria-label="Incoming flood weather alert and evacuation guidelines">
          <div className={`flood-alert-modal ${weather?.alert_recommended || demoMode ? "is-urgent" : ""}`}>
            <div className="flood-alert-top">
              <span className={`flood-risk-badge risk-${weather?.flood_risk_level ?? "watch"}`}>
                {effectiveDemoMode
                  ? "DEMO MODE · INCOMING FLOOD ALERT"
                  : weather?.alert_recommended
                  ? "INCOMING FLOOD ALERT · EVACUATE SOON"
                  : `LIVE WEATHER BROADCAST · ${(weather?.flood_risk_level ?? "WATCH").toUpperCase()} RISK`}
              </span>
              <button
                className="flood-alert-close"
                onClick={() => setGuidelinesModalOpen(false)}
                aria-label="Close weather alert dialog"
              >
                ✕
              </button>
            </div>

            <h2>
              {weather?.headline ??
                "Live weather forecast & incoming flood preparedness"}
            </h2>
            <p className="flood-alert-sub">
              {weather?.reason ??
                "Connects live Open-Meteo weather broadcast to your device location and mapped RP100 flood zones."}
            </p>

            {weather?.available && weather.current && weather.forecast ? (
              <div className="weather-stats-grid">
                <div>
                  <small>CONDITION</small>
                  <strong>{weather.current.condition}</strong>
                </div>
                <div>
                  <small>TEMP / HUMIDITY</small>
                  <strong>
                    {weather.current.temperature_c}°C · {weather.current.humidity_pct}%
                  </strong>
                </div>
                <div>
                  <small>NEXT 24H RAIN</small>
                  <strong>{weather.forecast.next_24h_rain_mm} mm</strong>
                </div>
                <div>
                  <small>PEAK / PROB</small>
                  <strong>
                    {weather.forecast.peak_hourly_rain_mm} mm/h · {weather.forecast.max_precip_prob_24h}%
                  </strong>
                </div>
              </div>
            ) : null}

            {weather?.vehicle_advisory ? (
              <div className={`vehicle-advisory-box tier-${weather.vehicle_advisory.tier}`}>
                <strong>
                  SAFER EVACUATION VEHICLE · {weather.vehicle_advisory.recommended_vehicle}
                </strong>
                <span>
                  {weather.vehicle_advisory.flood_rise_rate} · {weather.vehicle_advisory.rain_threshold_note}
                </span>
                <small>
                  {weather.vehicle_advisory.avoid}. {weather.vehicle_advisory.guidance}
                </small>
              </div>
            ) : null}

            {weather?.historical_model?.trained_on_historical_data ? (
              <div className="historical-model-pill">
                <strong>
                  HISTORICAL TRAINING BASELINE ·{" "}
                  {weather.historical_model.historical_rows.toLocaleString()} RECORDS (
                  {weather.historical_model.date_range ?? "2016–2024"})
                </strong>
                <span>
                  {weather.historical_model.trained_models_count} verified river-stage models
                  {weather.historical_model.best_validation_f1
                    ? ` (best val F1 ${weather.historical_model.best_validation_f1.toFixed(3)})`
                    : ""}
                  {weather.historical_model.dataset_sha256_verified ? " · SHA-256 verified" : ""}
                  {weather.historical_model.nearest_historical_station
                    ? ` · Nearest archive gauge: ${weather.historical_model.nearest_historical_station.station_name} (${weather.historical_model.nearest_historical_station.distance_km} km, ${weather.historical_model.nearest_historical_station.warning_rate_pct}% historical warning days)`
                    : ""}
                </span>
              </div>
            ) : null}

            <div className="flood-guidelines-box">
              <strong>SAFETY &amp; EVACUATION GUIDELINES</strong>
              <ul>
                {(weather?.guidelines ?? [
                  "Move early toward higher ground or the highlighted shelter before roads flood.",
                  "Never walk or drive through moving floodwater or submerged underpasses.",
                  "Carry ID, essential medicines, drinking water, phone charger, and torch.",
                  "Follow official IMD, NDMA, SDRF, and local district authority advisories.",
                ]).map((line) => (
                  <li key={line}>{line}</li>
                ))}
              </ul>
              <label className="guidelines-check">
                <input
                  type="checkbox"
                  checked={guidelinesChecked}
                  onChange={(e) => setGuidelinesChecked(e.target.checked)}
                />
                <span>
                  I accept these evacuation guidelines and want to be guided from my current
                  device location to a safer shelter route (demo, not official guidance).
                </span>
              </label>
            </div>

            {locationNotice ? (
              <p className="flood-location-note">{locationNotice}</p>
            ) : null}

            <div className="flood-alert-actions">
              <button
                className="flood-accept-btn"
                disabled={!guidelinesChecked || locating}
                onClick={handleAcceptGuidelinesAndRoute}
              >
                {locating
                  ? "Detecting device location…"
                  : deviceLocation
                  ? "Accept Guidelines & Guide Me from My Location →"
                  : "Accept Guidelines · Detect Location & Route →"}
              </button>
              {!isAppMode ? (
                <button
                  className="flood-drill-btn"
                  onClick={() => setDemoMode((v) => !v)}
                >
                  {effectiveDemoMode ? "Turn Demo Mode OFF (Live Weather)" : "Turn Demo Mode ON"}
                </button>
              ) : null}
            </div>

            <small className="flood-alert-disclaimer">
              {weather?.disclaimer ??
                "Demo weather-assisted guidance, not an official IMD/NDMA/CWC warning. No live river-gauge feed is connected."}
            </small>
          </div>
        </div>
      )}

      {!isAppMode && (
        <>
          <button
            className="pixel-beacon-badge"
            onClick={() => setTab("Overview")}
            title="safEvac Assam Research Status"
            aria-label="safEvac Status Overview"
          >
            <BeaconPixelIcon />
          </button>

          <div className="pixel-ticker" role="status" aria-label="System ticker">
            <div className="pixel-ticker-track">
              <span>{tickerText}</span>
              <span aria-hidden="true">{tickerText}</span>
            </div>
          </div>
        </>
      )}
    </main>
  );
}

function fmt(value: unknown) {
  return typeof value === "number" ? (value < 1 ? value.toFixed(3) : value.toLocaleString()) : "—";
}

function Metric({ label, value, detail }: { label: string; value: string; detail: string }) {
  return (
    <div className="metric-card">
      <small>{label}</small>
      <strong>{value}</strong>
      <span>{detail}</span>
    </div>
  );
}

function StationPicker({
  stations,
  selectedCode,
  search,
  setSearch,
  onSelect,
}: {
  stations: AssamStation[];
  selectedCode: string;
  search: string;
  setSearch: (value: string) => void;
  onSelect: (code: string) => void;
}) {
  return (
    <section className="panel-card station-picker">
      <div className="section-head">
        <div>
          <span className="eyebrow">GAUGE DIRECTORY</span>
          <h2>River stations</h2>
        </div>
        <span className="count-pill">{stations.length}</span>
      </div>
      <input
        aria-label="Search stations"
        placeholder="Search station or code"
        value={search}
        onChange={(e) => setSearch(e.target.value)}
      />
      <div className="station-list">
        {stations.map((station) => (
          <button
            key={station.station_code}
            className={station.station_code === selectedCode ? "selected" : ""}
            onClick={() => onSelect(station.station_code)}
          >
            <span className="station-initial">{station.station_name[0]?.toUpperCase()}</span>
            <span>
              <strong>{station.station_name}</strong>
              <small>
                {station.station_code} · {station.river_name ?? "River association unknown"}
              </small>
            </span>
            <i>{station.mappable ? "●" : "○"}</i>
          </button>
        ))}
      </div>
    </section>
  );
}

function StationDetails({
  station,
  latest,
  historyCount,
  observedState,
}: {
  station: AssamStation | null;
  latest: AssamObservation | null;
  historyCount: number;
  observedState: string;
}) {
  if (!station)
    return (
      <div className="panel-card">
        <p>Select a station.</p>
      </div>
    );
  return (
    <section className="panel-card station-details">
      <span className="eyebrow">SELECTED GAUGE</span>
      <h2>{station.station_name}</h2>
      <div className="code-chip">{station.station_code}</div>
      <dl>
        <dt>River</dt>
        <dd>{station.river_name ?? "Not established in source"}</dd>
        <dt>Coordinates</dt>
        <dd>
          {station.mappable
            ? `Lat ${station.latitude?.toFixed(5)}°, Lon ${station.longitude?.toFixed(5)}°`
            : "Withheld / unavailable"}
        </dd>
        <dt>Coordinate evidence</dt>
        <dd>{station.coordinate_verification_status}</dd>
        <dt>Latest archived row</dt>
        <dd>{latest?.date ?? "Unavailable"}</dd>
        <dt>River level max</dt>
        <dd>{latest?.level_max ?? "—"}</dd>
        <dt>Warning / danger</dt>
        <dd>
          {latest?.warning_level ?? "—"} / {latest?.danger_level ?? "—"}
        </dd>
        <dt>Archive rows</dt>
        <dd>{historyCount.toLocaleString()}</dd>
      </dl>
      <div className={`observed-status ${observedState}`}>
        <span />
        {observedState === "unknown"
          ? "STATUS UNKNOWN"
          : `ARCHIVED OBSERVATION · ${observedState.toUpperCase()}`}
      </div>
      <small className="units-note">Source units and vertical datum are not documented.</small>
    </section>
  );
}

function OperationalCard() {
  return (
    <div className="panel-card operational-card">
      <span className="eyebrow">OPERATIONAL FEED</span>
      <strong>Not connected</strong>
      <p>No current gauge observation or forecast provider is configured.</p>
    </div>
  );
}

function ModelSummary({ modelInfo }: { modelInfo: AssamModelInfo | null }) {
  return (
    <div className="panel-card model-summary">
      <span className="eyebrow">MODEL STATUS</span>
      <strong>
        {modelInfo?.inference_artifacts_available
          ? "4 local artifacts available"
          : "Evaluation record only"}
      </strong>
      <p>Offline logistic regression · thresholds selected on validation.</p>
    </div>
  );
}

function LevelChart({ rows }: { rows: AssamObservation[] }) {
  if (!rows.length)
    return (
      <div className="chart-empty">Select a station to load the historical daily series.</div>
    );
  const every = Math.max(1, Math.ceil(rows.length / 150));
  const data = rows.filter((_, index) => index % every === 0 || index === rows.length - 1);
  return (
    <div className="chart-wrap">
      <ResponsiveContainer width="100%" height={270}>
        <LineChart data={data} margin={{ top: 12, right: 18, bottom: 4, left: 0 }}>
          <CartesianGrid stroke="#23323a" strokeDasharray="3 5" />
          <XAxis
            dataKey="date"
            tick={{ fill: "#809097", fontSize: 9 }}
            tickFormatter={(v) => String(v).slice(0, 7)}
            minTickGap={35}
          />
          <YAxis tick={{ fill: "#809097", fontSize: 9 }} width={42} />
          <Tooltip
            contentStyle={{
              background: "#101a21",
              border: "1px solid #30434b",
              color: "#e4ecee",
              fontSize: 11,
            }}
          />
          <Line
            type="monotone"
            dataKey="level_max"
            name="Daily max"
            stroke="#66d2bb"
            strokeWidth={1.7}
            dot={false}
            connectNulls={false}
          />
          <Line
            type="monotone"
            dataKey="level_mean"
            name="Daily mean"
            stroke="#7595cb"
            strokeWidth={1.2}
            dot={false}
            connectNulls={false}
          />
          <Line
            type="stepAfter"
            dataKey="warning_level"
            name="Warning threshold"
            stroke="#e5b95e"
            strokeDasharray="5 4"
            dot={false}
          />
          <Line
            type="stepAfter"
            dataKey="danger_level"
            name="Danger threshold"
            stroke="#dd756b"
            strokeDasharray="5 4"
            dot={false}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}

function BacktestChart({ result }: { result: AssamBacktest }) {
  const data = result.predictions.map((row) => ({
    date: row.input_observation_date,
    probability: row.probability,
    observed: row.observed_exceedance ? 1 : 0,
  }));
  return (
    <div className="chart-wrap backtest-chart">
      <ResponsiveContainer width="100%" height={250}>
        <LineChart data={data}>
          <CartesianGrid stroke="#23323a" strokeDasharray="3 5" />
          <XAxis dataKey="date" tick={{ fill: "#809097", fontSize: 9 }} minTickGap={30} />
          <YAxis domain={[0, 1]} tick={{ fill: "#809097", fontSize: 9 }} />
          <Tooltip
            contentStyle={{
              background: "#101a21",
              border: "1px solid #30434b",
              color: "#e4ecee",
              fontSize: 11,
            }}
          />
          <ReferenceLine y={0.5} stroke="#60727a" strokeDasharray="5 4" />
          <Line
            type="monotone"
            dataKey="probability"
            name="Model score (uncalibrated)"
            stroke="#68d1ba"
            dot={false}
          />
          <Line
            type="stepAfter"
            dataKey="observed"
            name="Observed future exceedance"
            stroke="#e5b95e"
            dot={false}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
