import { useEffect, useMemo, useRef, useState } from "react";
import {
  Map as MapLibreMap,
  Marker,
  type GeoJSONSource,
  type MapLayerMouseEvent,
  type StyleSpecification,
} from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import {
  apiUrl,
  getAssamEvacRoute,
  getAssamEvacShelters,
  getAssamFloodHazard,
  type AssamStation,
  type EvacuationRouteAlternative,
  type EvacuationRouteResult,
  type EvacuationShelter,
  type FloodHazardInfo,
  type IndiaDangerZone,
  type LiveWeatherAdvisory,
} from "../api/assam";
import {
  Glass3dIcon,
  GlassBellIcon,
  GlassGpsIcon,
  GlassShieldIcon,
  GlassSpeakerIcon,
  GlassTopViewIcon,
  GlassWeatherIcon,
  PIXEL_MEDIC_COMPANION_SVG,
} from "./LiquidGlassIcons";
import {
  buildTurnByTurnSteps,
  interpolateAlongRoute,
  speakInstruction,
  stopSpeech,
} from "../utils/evacNavigation";

export type MapViewMode = "top" | "tilt3d" | "corridor" | "world";
export type FocusSource = "zone" | "station" | "gps";

export type DeviceLocationPoint = {
  lat: number;
  lon: number;
  accuracy?: number;
};

export type GuidedRouteRequest = {
  lat: number;
  lon: number;
  nonce: number;
  originLabel?: string;
};

type Props = {
  isAppMode?: boolean;
  focusSource?: FocusSource;
  stations: AssamStation[];
  selectedCode: string;
  observedState: "normal" | "warning" | "danger" | "unknown";
  onSelect: (code: string) => void;
  zones?: IndiaDangerZone[];
  selectedZoneId?: string;
  onSelectZone?: (zoneId: string) => void;
  externalView?: MapViewMode;
  onViewChange?: (view: MapViewMode) => void;
  alertActive?: boolean;
  alertReason?: string;
  demoMode?: boolean;
  onToggleDemoMode?: () => void;
  deviceLocation?: DeviceLocationPoint | null;
  recenterGpsNonce?: number;
  locating?: boolean;
  onLocateMe?: () => void;
  onRouteFromGps?: () => void;
  weather?: LiveWeatherAdvisory | null;
  onOpenWeatherAlert?: () => void;
  guidedRouteRequest?: GuidedRouteRequest | null;
};

const GUWAHATI_CENTER: [number, number] = [91.745, 26.1903];

const BASE_STYLE: StyleSpecification = {
  version: 8,
  name: "safEvac-assam-dual",
  glyphs: "https://tiles.openfreemap.org/fonts/{fontstack}/{range}.pbf",
  sources: {
    "esri-satellite": {
      type: "raster",
      tiles: [
        "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
      ],
      tileSize: 256,
      maxzoom: 19,
      attribution:
        "Source: Esri, Vantor, Earthstar Geographics, and the GIS User Community",
    },
    openmaptiles: {
      type: "vector",
      url: "https://tiles.openfreemap.org/planet",
      attribution: "OpenFreeMap © OpenMapTiles · Data from OpenStreetMap",
    },
  },
  layers: [
    {
      id: "background",
      type: "background",
      paint: { "background-color": "#091117" },
    },
    {
      id: "satellite-imagery",
      type: "raster",
      source: "esri-satellite",
      paint: {
        "raster-opacity": 1,
        "raster-contrast": 0.08,
        "raster-saturation": -0.05,
      },
    },
    {
      id: "water-tint",
      type: "fill",
      source: "openmaptiles",
      "source-layer": "water",
      paint: {
        "fill-color": "#113a4f",
        "fill-opacity": 0.28,
      },
    },
    {
      id: "road-minor-casing",
      type: "line",
      source: "openmaptiles",
      "source-layer": "transportation",
      minzoom: 12,
      filter: [
        "in",
        ["get", "class"],
        ["literal", ["minor", "service", "track"]],
      ],
      layout: { "line-cap": "round", "line-join": "round" },
      paint: {
        "line-color": "#0b1a29",
        "line-opacity": 0.85,
        "line-width": ["interpolate", ["linear"], ["zoom"], 12, 1.5, 16, 6],
      },
    },
    {
      id: "road-minor-line",
      type: "line",
      source: "openmaptiles",
      "source-layer": "transportation",
      minzoom: 12,
      filter: [
        "in",
        ["get", "class"],
        ["literal", ["minor", "service", "track"]],
      ],
      layout: { "line-cap": "round", "line-join": "round" },
      paint: {
        "line-color": "#1c405c",
        "line-opacity": 0.86,
        "line-width": ["interpolate", ["linear"], ["zoom"], 12, 0.8, 16, 4],
      },
    },
    {
      id: "road-major-casing",
      type: "line",
      source: "openmaptiles",
      "source-layer": "transportation",
      minzoom: 8,
      filter: [
        "in",
        ["get", "class"],
        ["literal", ["motorway", "trunk", "primary", "secondary", "tertiary"]],
      ],
      layout: { "line-cap": "round", "line-join": "round" },
      paint: {
        "line-color": "#091826",
        "line-opacity": 0.92,
        "line-width": ["interpolate", ["linear"], ["zoom"], 8, 1.8, 15, 9],
      },
    },
    {
      id: "road-major-line",
      type: "line",
      source: "openmaptiles",
      "source-layer": "transportation",
      minzoom: 8,
      filter: [
        "in",
        ["get", "class"],
        ["literal", ["motorway", "trunk", "primary", "secondary", "tertiary"]],
      ],
      layout: { "line-cap": "round", "line-join": "round" },
      paint: {
        "line-color": [
          "match",
          ["get", "class"],
          ["motorway", "trunk"],
          "#33719e",
          ["primary", "secondary"],
          "#275b82",
          "#1f4a6b",
        ],
        "line-opacity": 0.9,
        "line-width": ["interpolate", ["linear"], ["zoom"], 8, 1, 15, 6],
      },
    },
    {
      id: "building-3d",
      type: "fill-extrusion",
      source: "openmaptiles",
      "source-layer": "building",
      minzoom: 13,
      filter: ["!", ["has", "hide_3d"]],
      layout: { visibility: "none" },
      paint: {
        "fill-extrusion-color": [
          "interpolate",
          ["linear"],
          ["coalesce", ["get", "render_height"], 10],
          0,
          "#213948",
          15,
          "#33586e",
          40,
          "#4d819c",
        ],
        "fill-extrusion-height": ["coalesce", ["get", "render_height"], 10],
        "fill-extrusion-base": ["coalesce", ["get", "render_min_height"], 0],
        "fill-extrusion-opacity": 0.88,
      },
    },
    {
      id: "water-label",
      type: "symbol",
      source: "openmaptiles",
      "source-layer": "water_name",
      layout: {
        "text-field": ["coalesce", ["get", "name:en"], ["get", "name"]],
        "text-font": ["Noto Sans Italic"],
        "text-size": ["interpolate", ["linear"], ["zoom"], 8, 10, 14, 13],
      },
      paint: {
        "text-color": "#7ecae8",
        "text-halo-color": "#06111a",
        "text-halo-width": 1.4,
      },
    },
    {
      id: "road-label-major",
      type: "symbol",
      source: "openmaptiles",
      "source-layer": "transportation_name",
      minzoom: 12,
      filter: [
        "in",
        ["get", "class"],
        ["literal", ["motorway", "trunk", "primary", "secondary", "tertiary"]],
      ],
      layout: {
        "symbol-placement": "line",
        "text-field": ["coalesce", ["get", "name:en"], ["get", "name"]],
        "text-font": ["Noto Sans Regular"],
        "text-size": ["interpolate", ["linear"], ["zoom"], 12, 10, 16, 12],
      },
      paint: {
        "text-color": "#edf4f8",
        "text-halo-color": "#08131d",
        "text-halo-width": 1.6,
      },
    },
    {
      id: "road-label-minor",
      type: "symbol",
      source: "openmaptiles",
      "source-layer": "transportation_name",
      minzoom: 14.2,
      filter: [
        "in",
        ["get", "class"],
        ["literal", ["minor", "service"]],
      ],
      layout: {
        "symbol-placement": "line",
        "text-field": ["coalesce", ["get", "name:en"], ["get", "name"]],
        "text-font": ["Noto Sans Regular"],
        "text-size": 10,
      },
      paint: {
        "text-color": "#d3e0e8",
        "text-halo-color": "#08131d",
        "text-halo-width": 1.4,
      },
    },
    {
      id: "place-label-city",
      type: "symbol",
      source: "openmaptiles",
      "source-layer": "place",
      minzoom: 3,
      filter: ["in", ["get", "class"], ["literal", ["city", "town", "village", "suburb"]]],
      layout: {
        "text-field": ["coalesce", ["get", "name:en"], ["get", "name"]],
        "text-font": ["Noto Sans Bold"],
        "text-size": [
          "match",
          ["get", "class"],
          "city",
          14,
          "town",
          12,
          10.5,
        ],
      },
      paint: {
        "text-color": "#f4f7f8",
        "text-halo-color": "#071018",
        "text-halo-width": 1.8,
      },
    },
    {
      id: "poi-label",
      type: "symbol",
      source: "openmaptiles",
      "source-layer": "poi",
      minzoom: 14.5,
      filter: ["<=", ["coalesce", ["get", "rank"], 20], 10],
      layout: {
        "text-field": ["coalesce", ["get", "name:en"], ["get", "name"]],
        "text-font": ["Noto Sans Regular"],
        "text-size": 10,
        "text-anchor": "top",
        "text-offset": [0, 0.4],
      },
      paint: {
        "text-color": "#c9dce6",
        "text-halo-color": "#071018",
        "text-halo-width": 1.4,
      },
    },
  ],
};

export function AssamMap({
  isAppMode = false,
  focusSource = "zone",
  stations,
  selectedCode,
  observedState,
  onSelect,
  zones = [],
  selectedZoneId = "",
  onSelectZone,
  externalView,
  onViewChange,
  alertActive = false,
  alertReason = "",
  demoMode = false,
  onToggleDemoMode,
  deviceLocation = null,
  recenterGpsNonce = 0,
  locating = false,
  onLocateMe,
  onRouteFromGps,
  weather = null,
  onOpenWeatherAlert,
  guidedRouteRequest = null,
}: Props) {
  const container = useRef<HTMLDivElement>(null);
  const mapRef = useRef<MapLibreMap | null>(null);
  const companionMarkerRef = useRef<Marker | null>(null);
  const readyRef = useRef(false);
  const [mapReady, setMapReady] = useState(false);
  const [legendOpen, setLegendOpen] = useState(false);
  const [floodInfo, setFloodInfo] = useState<FloodHazardInfo | null>(null);
  const [shelters, setShelters] = useState<EvacuationShelter[]>([]);
  const [routeResult, setRouteResult] = useState<EvacuationRouteResult | null>(null);
  const [routeOriginLabel, setRouteOriginLabel] = useState("Red zone");
  const [selectedAltIndex, setSelectedAltIndex] = useState(0);
  const [routeBusy, setRouteBusy] = useState(false);
  const [simRunning, setSimRunning] = useState(false);
  const [simProgress, setSimProgress] = useState(0);
  const [voiceEnabled, setVoiceEnabled] = useState(false);
  const [characterSpeaking, setCharacterSpeaking] = useState(false);
  const [characterBubbleText, setCharacterBubbleText] = useState("");
  const [showMapInstructions, setShowMapInstructions] = useState(true);
  const [appSheetExpanded, setAppSheetExpanded] = useState(false);
  const [view, setView] = useState<MapViewMode>(externalView ?? "top");
  const lastAlertRouteKeyRef = useRef("");
  const lastGuidedNonceRef = useRef(0);
  const lastRecenterNonceRef = useRef(0);
  const routeReqIdRef = useRef(0);
  const routeAbortRef = useRef<AbortController | null>(null);
  const lastSpokenStepRef = useRef(-1);
  const [boundaryMessage, setBoundaryMessage] = useState(
    "Checking local Assam administrative context…"
  );

  const selectedStation = useMemo(
    () =>
      stations.find(
        (s) => s.station_code === selectedCode && s.mappable && s.longitude !== null && s.latitude !== null
      ) ?? null,
    [stations, selectedCode]
  );

  const activeZone = useMemo(
    () => zones.find((z) => z.id === selectedZoneId) ?? null,
    [zones, selectedZoneId]
  );

  const focusCenter = useMemo<[number, number]>(
    () => {
      if (focusSource === "gps" && deviceLocation) {
        return [deviceLocation.lon, deviceLocation.lat];
      }
      if (focusSource === "station" && selectedStation) {
        return [selectedStation.longitude!, selectedStation.latitude!];
      }
      if (activeZone) {
        return [activeZone.lon, activeZone.lat];
      }
      if (selectedStation) {
        return [selectedStation.longitude!, selectedStation.latitude!];
      }
      return GUWAHATI_CENTER;
    },
    [focusSource, deviceLocation, activeZone, selectedStation]
  );

  const demoFloodGeoJson = useMemo<GeoJSON.FeatureCollection>(() => {
    // Demo flood simulation overlay is strictly for Website Demo Mode, never shown in Civilian App Mode.
    const showSyntheticHere = !isAppMode && demoMode && (weather?.rp100_nearby_level ?? 0) === 0;
    if (!showSyntheticHere) {
      return { type: "FeatureCollection", features: [] };
    }
    const [lon, lat] = focusCenter;
    const makeRing = (radiusMeters: number, steps = 48): number[][] => {
      const latRad = (lat * Math.PI) / 180;
      const dLat = radiusMeters / 111320;
      const dLon = radiusMeters / (111320 * Math.max(0.2, Math.cos(latRad)));
      const ring: number[][] = [];
      for (let i = 0; i <= steps; i++) {
        const theta = (i / steps) * Math.PI * 2;
        ring.push([lon + Math.cos(theta) * dLon, lat + Math.sin(theta) * dLat]);
      }
      return ring;
    };
    return {
      type: "FeatureCollection",
      features: [
        {
          type: "Feature",
          geometry: { type: "Polygon", coordinates: [makeRing(1450)] },
          properties: { zone: "green", label: "Demo outside flood · shelter zone" },
        },
        {
          type: "Feature",
          geometry: { type: "Polygon", coordinates: [makeRing(460)] },
          properties: { zone: "amber", label: "Demo Flood RP1000 · moderate depth" },
        },
        {
          type: "Feature",
          geometry: { type: "Polygon", coordinates: [makeRing(230)] },
          properties: { zone: "red", label: "Demo Flood RP1000 · red zone" },
        },
      ],
    };
  }, [demoMode, weather?.rp100_nearby_level, focusCenter]);

  const zonesGeoJson = useMemo<GeoJSON.FeatureCollection>(
    () => ({
      type: "FeatureCollection",
      features: zones.map((z) => ({
        type: "Feature",
        geometry: { type: "Point", coordinates: [z.lon, z.lat] },
        properties: {
          id: z.id,
          name: z.name,
          state: z.state,
          selected: z.id === selectedZoneId ? 1 : 0,
          color:
            z.rp100_hazard_level === 2
              ? "#ff453a"
              : z.rp100_hazard_level === 1
              ? "#ff9f0a"
              : "#30d158",
        },
      })),
    }),
    [zones, selectedZoneId]
  );

  const stationsGeoJson = useMemo<GeoJSON.FeatureCollection>(
    () => ({
      type: "FeatureCollection",
      features: stations
        .filter((s) => s.mappable && s.latitude !== null && s.longitude !== null)
        .map((s) => {
          const isSelected = s.station_code === selectedCode;
          const state = isSelected ? observedState : (s.latest_status ?? "unknown");
          const color =
            state === "danger"
              ? "#e5756d"
              : state === "warning"
              ? "#e7bb67"
              : state === "normal"
              ? "#6fd4bd"
              : "#a9b8bd";
          return {
            type: "Feature",
            geometry: {
              type: "Point",
              coordinates: [s.longitude!, s.latitude!],
            },
            properties: {
              stationCode: s.station_code,
              stationName: s.station_name,
              selected: isSelected ? 1 : 0,
              color,
            },
          };
        }),
    }),
    [stations, selectedCode, observedState]
  );

  const sheltersGeoJson = useMemo<GeoJSON.FeatureCollection>(
    () => ({
      type: "FeatureCollection",
      features: shelters.map((sh) => ({
        type: "Feature",
        geometry: { type: "Point", coordinates: [sh.lon, sh.lat] },
        properties: {
          name: sh.name,
          category: sh.category,
          hazard: sh.hazard_level ?? 0,
          outside: sh.outside_mapped_flood !== false ? 1 : 0,
        },
      })),
    }),
    [shelters]
  );

  const alternatives = useMemo<EvacuationRouteAlternative[]>(() => {
    if (!routeResult?.available) return [];
    if (routeResult.alternatives && routeResult.alternatives.length > 0) {
      return routeResult.alternatives;
    }
    if (routeResult.geojson && routeResult.shelter) {
      return [
        {
          rank: 1,
          shelter: routeResult.shelter,
          distance_m: routeResult.distance_m ?? 0,
          estimated_time_min: routeResult.estimated_time_min ?? 0.5,
          avoids_all_mapped_hazard: Boolean(routeResult.avoids_all_mapped_hazard),
          hazard_edges_crossed: routeResult.hazard_edges_crossed ?? 0,
          max_hazard_level_crossed: routeResult.max_hazard_level_crossed ?? 0,
          geojson: routeResult.geojson,
        },
      ];
    }
    return [];
  }, [routeResult]);

  const activeAltIndex = selectedAltIndex < alternatives.length ? selectedAltIndex : 0;
  const activeAlt = alternatives[activeAltIndex] ?? null;

  const routeGeoJson = useMemo<GeoJSON.FeatureCollection>(() => {
    const features: GeoJSON.Feature[] = [];
    if (routeResult?.available && alternatives.length > 0) {
      alternatives.forEach((alt, idx) => {
        const isSelected = idx === activeAltIndex;
        const coords = alt.geojson.geometry.coordinates;
        const endCoord = coords.length > 0 ? coords[coords.length - 1] : [alt.shelter.lon, alt.shelter.lat];
        features.push({
          ...alt.geojson,
          properties: {
            ...(alt.geojson.properties ?? {}),
            selected: isSelected ? 1 : 0,
            rank: alt.rank,
          },
        });
        features.push({
          type: "Feature",
          geometry: {
            type: "Point",
            coordinates: endCoord,
          },
          properties: {
            kind: isSelected ? "dest" : "alt-dest",
            name: alt.shelter.name,
            rank: alt.rank,
          },
        });
      });
      const activeCoords = activeAlt?.geojson.geometry.coordinates ?? [];
      const originCoord =
        activeCoords.length > 0
          ? activeCoords[0]
          : routeResult.origin
          ? [routeResult.origin.snapped_lon, routeResult.origin.snapped_lat]
          : null;
      if (originCoord) {
        features.push({
          type: "Feature",
          geometry: {
            type: "Point",
            coordinates: originCoord,
          },
          properties: { kind: "origin" },
        });
      }
    }
    return { type: "FeatureCollection", features };
  }, [routeResult, alternatives, activeAltIndex, activeAlt]);

  const userLocationGeoJson = useMemo<GeoJSON.FeatureCollection>(
    () => ({
      type: "FeatureCollection",
      features: deviceLocation
        ? [
            {
              type: "Feature",
              geometry: {
                type: "Point",
                coordinates: [deviceLocation.lon, deviceLocation.lat],
              },
              properties: { label: "You are here" },
            },
          ]
        : [],
    }),
    [deviceLocation]
  );

  const activeCoords = useMemo(
    () => activeAlt?.geojson.geometry.coordinates ?? [],
    [activeAlt]
  );

  const navPlan = useMemo(
    () =>
      activeAlt
        ? buildTurnByTurnSteps(activeCoords, activeAlt.shelter.name)
        : { steps: [], totalM: 0 },
    [activeAlt, activeCoords]
  );

  const simState = useMemo(() => {
    if (!activeAlt || activeCoords.length < 2) return null;
    const interp = interpolateAlongRoute(activeCoords, simProgress);
    const totalM = interp.totalM || activeAlt.distance_m || 1;
    const remainingM = Math.max(0, Math.round(totalM - interp.travelledM));
    const remainingMin = Number(
      Math.max(0, activeAlt.estimated_time_min * (1 - simProgress)).toFixed(1)
    );
    const arrived = simProgress >= 0.999;
    let currentStep = navPlan.steps[0] ?? null;
    if (arrived && navPlan.steps.length > 0) {
      currentStep = navPlan.steps[navPlan.steps.length - 1];
    } else {
      for (const st of navPlan.steps) {
        if (interp.travelledM >= st.startM && interp.travelledM <= st.endM + 1) {
          currentStep = st;
          break;
        }
      }
    }
    return {
      coord: interp.coord,
      travelledM: interp.travelledM,
      remainingM,
      remainingMin,
      arrived,
      currentStep,
    };
  }, [activeAlt, activeCoords, simProgress, navPlan.steps]);

  const evacLocatorGeoJson = useMemo<GeoJSON.FeatureCollection>(() => {
    if (!simState || (!simRunning && simProgress <= 0)) {
      return { type: "FeatureCollection", features: [] };
    }
    return {
      type: "FeatureCollection",
      features: [
        {
          type: "Feature",
          geometry: { type: "Point", coordinates: simState.coord },
          properties: {
            label: simState.arrived ? "Arrived" : "Evacuating",
            arrived: simState.arrived ? 1 : 0,
          },
        },
      ],
    };
  }, [simState, simRunning, simProgress]);

  const requestRoute = (lat: number, lon: number, originLabel = "Red zone") => {
    routeAbortRef.current?.abort();
    const controller = new AbortController();
    routeAbortRef.current = controller;
    const reqId = ++routeReqIdRef.current;
    setSimRunning(false);
    setSimProgress(0);
    lastSpokenStepRef.current = -1;
    stopSpeech();
    setRouteBusy(true);
    setSelectedAltIndex(0);
    setRouteOriginLabel(originLabel);
    getAssamEvacRoute(lat, lon, controller.signal)
      .then((res) => {
        if (reqId !== routeReqIdRef.current) return;
        setRouteResult(res);
      })
      .catch((err: Error) => {
        if (reqId !== routeReqIdRef.current || err.name === "AbortError") return;
        setRouteResult({
          available: false,
          label: "demo, not official evacuation guidance",
          message: err.message,
        });
      })
      .finally(() => {
        if (reqId === routeReqIdRef.current) setRouteBusy(false);
      });
  };

  useEffect(() => {
    if (!container.current) return;
    const map = new MapLibreMap({
      container: container.current,
      style: BASE_STYLE,
      center: GUWAHATI_CENTER,
      zoom: 14.8,
      pitch: 0,
      bearing: 0,
      maxPitch: 70,
      attributionControl: false,
    });
    mapRef.current = map;
    const ro = new ResizeObserver(() => map.resize());
    ro.observe(container.current);

    map.once("style.load", () => {
      readyRef.current = true;
      setMapReady(true);

      map.addSource("demo-flood-zone", {
        type: "geojson",
        data: demoFloodGeoJson,
      });
      map.addLayer(
        {
          id: "demo-flood-green",
          type: "fill",
          source: "demo-flood-zone",
          filter: ["==", ["get", "zone"], "green"],
          paint: { "fill-color": "#22c55e", "fill-opacity": 0.14 },
        },
        "road-minor-casing"
      );
      map.addLayer(
        {
          id: "demo-flood-amber",
          type: "fill",
          source: "demo-flood-zone",
          filter: ["==", ["get", "zone"], "amber"],
          paint: { "fill-color": "#f59e0b", "fill-opacity": 0.3 },
        },
        "road-minor-casing"
      );
      map.addLayer(
        {
          id: "demo-flood-red",
          type: "fill",
          source: "demo-flood-zone",
          filter: ["==", ["get", "zone"], "red"],
          paint: { "fill-color": "#ef4444", "fill-opacity": 0.46 },
        },
        "road-minor-casing"
      );
      map.addLayer(
        {
          id: "demo-flood-outline",
          type: "line",
          source: "demo-flood-zone",
          filter: ["==", ["get", "zone"], "red"],
          paint: { "line-color": "#ff3b30", "line-width": 2, "line-dasharray": [3, 2] },
        },
        "road-minor-casing"
      );

      map.addSource("evac-shelters", {
        type: "geojson",
        data: sheltersGeoJson,
      });
      map.addLayer({
        id: "evac-shelters-circle",
        type: "circle",
        source: "evac-shelters",
        minzoom: 12,
        paint: {
          "circle-radius": ["interpolate", ["linear"], ["zoom"], 12, 3.5, 15, 5],
          "circle-color": [
            "case",
            ["==", ["get", "outside"], 1],
            "#28cd41",
            "#ff453a",
          ],
          "circle-opacity": 0.78,
          "circle-stroke-color": "#ffffff",
          "circle-stroke-width": 1.4,
        },
      });
      map.addLayer({
        id: "evac-shelters-label",
        type: "symbol",
        source: "evac-shelters",
        minzoom: 14.3,
        layout: {
          "text-field": ["get", "name"],
          "text-font": ["Noto Sans Regular"],
          "text-size": 10,
          "text-offset": [0, 1.1],
          "text-anchor": "top",
        },
        paint: {
          "text-color": [
            "case",
            ["==", ["get", "outside"], 1],
            "#a8f5b8",
            "#ffb4ad",
          ],
          "text-halo-color": "#061219",
          "text-halo-width": 1.6,
        },
      });

      map.addSource("india-zones", {
        type: "geojson",
        data: zonesGeoJson,
      });
      map.addLayer({
        id: "india-zones-circle",
        type: "circle",
        source: "india-zones",
        maxzoom: 12,
        paint: {
          "circle-radius": ["case", ["==", ["get", "selected"], 1], 9, 6.5],
          "circle-color": ["get", "color"],
          "circle-stroke-color": "#ffffff",
          "circle-stroke-width": 2,
        },
      });
      map.addLayer({
        id: "india-zones-label",
        type: "symbol",
        source: "india-zones",
        maxzoom: 12,
        layout: {
          "text-field": ["get", "name"],
          "text-font": ["Noto Sans Bold"],
          "text-size": 11,
          "text-offset": [0, -1.2],
          "text-anchor": "bottom",
        },
        paint: {
          "text-color": "#ffffff",
          "text-halo-color": "#08121a",
          "text-halo-width": 1.6,
        },
      });

      map.addSource("assam-stations", {
        type: "geojson",
        data: stationsGeoJson,
      });
      map.addLayer({
        id: "assam-stations-circle",
        type: "circle",
        source: "assam-stations",
        paint: {
          "circle-radius": ["case", ["==", ["get", "selected"], 1], 8, 5.5],
          "circle-color": ["get", "color"],
          "circle-stroke-color": "#071017",
          "circle-stroke-width": 2,
        },
      });
      map.addLayer({
        id: "assam-stations-label",
        type: "symbol",
        source: "assam-stations",
        filter: ["==", ["get", "selected"], 1],
        layout: {
          "text-field": ["get", "stationName"],
          "text-font": ["Noto Sans Bold"],
          "text-size": 12,
          "text-offset": [0, -1.3],
          "text-anchor": "bottom",
        },
        paint: {
          "text-color": "#ffffff",
          "text-halo-color": "#071017",
          "text-halo-width": 1.8,
        },
      });

      map.addSource("evac-route", {
        type: "geojson",
        data: routeGeoJson,
      });
      map.addLayer({
        id: "evac-route-alt",
        type: "line",
        source: "evac-route",
        filter: ["all", ["==", ["geometry-type"], "LineString"], ["==", ["get", "selected"], 0]],
        layout: { "line-cap": "round", "line-join": "round" },
        paint: {
          "line-color": "#38bdf8",
          "line-width": 3.2,
          "line-opacity": 0.65,
          "line-dasharray": [2, 1.4],
        },
      });
      map.addLayer({
        id: "evac-route-casing",
        type: "line",
        source: "evac-route",
        filter: ["all", ["==", ["geometry-type"], "LineString"], ["==", ["get", "selected"], 1]],
        layout: { "line-cap": "round", "line-join": "round" },
        paint: { "line-color": "#032612", "line-width": 9.5, "line-opacity": 0.94 },
      });
      map.addLayer({
        id: "evac-route-line",
        type: "line",
        source: "evac-route",
        filter: ["all", ["==", ["geometry-type"], "LineString"], ["==", ["get", "selected"], 1]],
        layout: { "line-cap": "round", "line-join": "round" },
        paint: {
          "line-color": "#28cd41",
          "line-width": 5.5,
        },
      });
      map.addLayer({
        id: "evac-endpoints",
        type: "circle",
        source: "evac-route",
        filter: ["==", ["geometry-type"], "Point"],
        paint: {
          "circle-radius": [
            "match",
            ["get", "kind"],
            "alt-dest",
            6.5,
            10,
          ],
          "circle-color": [
            "match",
            ["get", "kind"],
            "origin",
            "#ff3b30",
            "dest",
            "#28cd41",
            "#38bdf8",
          ],
          "circle-stroke-color": "#ffffff",
          "circle-stroke-width": 2.6,
        },
      });

      map.addSource("user-location", {
        type: "geojson",
        data: userLocationGeoJson,
      });
      map.addLayer({
        id: "user-location-halo",
        type: "circle",
        source: "user-location",
        paint: {
          "circle-radius": 20,
          "circle-color": "#007aff",
          "circle-opacity": 0.24,
        },
      });
      map.addLayer({
        id: "user-location-dot",
        type: "circle",
        source: "user-location",
        paint: {
          "circle-radius": isAppMode ? 6 : 8,
          "circle-color": "#007aff",
          "circle-stroke-color": "#ffffff",
          "circle-stroke-width": 2.4,
        },
      });

      map.addSource("evac-locator", {
        type: "geojson",
        data: evacLocatorGeoJson,
      });
      map.addLayer({
        id: "evac-locator-halo",
        type: "circle",
        source: "evac-locator",
        paint: {
          "circle-radius": 18,
          "circle-color": ["case", ["==", ["get", "arrived"], 1], "#28cd41", "#38bdf8"],
          "circle-opacity": 0.34,
        },
      });
      map.addLayer({
        id: "evac-locator-dot",
        type: "circle",
        source: "evac-locator",
        paint: {
          "circle-radius": 8.5,
          "circle-color": ["case", ["==", ["get", "arrived"], 1], "#28cd41", "#007aff"],
          "circle-stroke-color": "#ffffff",
          "circle-stroke-width": 3,
        },
      });

      map.on("click", (event: MapLayerMouseEvent) => {
        const zoneHits = map.queryRenderedFeatures(event.point, {
          layers: ["india-zones-circle"],
        });
        if (zoneHits.length > 0 && onSelectZone) {
          const zid = zoneHits[0]?.properties?.id;
          if (typeof zid === "string") {
            onSelectZone(zid);
            return;
          }
        }
        const stationHits = map.queryRenderedFeatures(event.point, {
          layers: ["assam-stations-circle"],
        });
        if (stationHits.length > 0) {
          const code = stationHits[0]?.properties?.stationCode;
          if (typeof code === "string") onSelect(code);
          return;
        }
        if (map.getZoom() >= 10) {
          requestRoute(event.lngLat.lat, event.lngLat.lng, "Tapped point");
        }
      });
      map.on("mouseenter", "assam-stations-circle", () => {
        map.getCanvas().style.cursor = "pointer";
      });
      map.on("mouseleave", "assam-stations-circle", () => {
        map.getCanvas().style.cursor = "";
      });

      getAssamFloodHazard()
        .then((info) => {
          if (!mapRef.current) return;
          setFloodInfo(info);
          if (!info.available || !info.tile_url || !info.bounds) return;
          map.addSource("glofas-rp100", {
            type: "raster",
            tiles: [apiUrl(info.tile_url)],
            tileSize: 256,
            bounds: info.bounds,
            minzoom: 5,
            maxzoom: 16,
          });
          map.addLayer(
            {
              id: "glofas-rp100-layer",
              type: "raster",
              source: "glofas-rp100",
              paint: {
                "raster-opacity": 0.85,
                "raster-resampling": "nearest",
              },
            },
            "road-minor-casing"
          );
        })
        .catch(() => {
          setFloodInfo({
            available: false,
            message: "JRC CEMS-GloFAS hazard layer unavailable.",
          });
        });

      fetch(apiUrl("/api/assam/boundaries"))
        .then(async (res) => {
          if (!res.ok) throw new Error("unavailable");
          return res.json();
        })
        .then((geojson) => {
          if (!mapRef.current) return;
          map.addSource("assam-boundaries", { type: "geojson", data: geojson });
          map.addLayer(
            {
              id: "assam-boundaries-fill",
              type: "fill",
              source: "assam-boundaries",
              paint: { "fill-color": "#2d6a62", "fill-opacity": 0.08 },
            },
            "assam-stations-circle"
          );
          map.addLayer(
            {
              id: "assam-boundaries-line",
              type: "line",
              source: "assam-boundaries",
              paint: {
                "line-color": "#65c6b2",
                "line-width": 1.3,
                "line-opacity": 0.75,
              },
            },
            "assam-stations-circle"
          );
          setBoundaryMessage("Assam administrative boundary · context only");
        })
        .catch(() =>
          setBoundaryMessage(
            "Local administrative boundary unavailable; station coordinates remain listed."
          )
        );
    });

    return () => {
      ro.disconnect();
      readyRef.current = false;
      setMapReady(false);
      companionMarkerRef.current?.remove();
      companionMarkerRef.current = null;
      map.remove();
      mapRef.current = null;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [onSelect]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !readyRef.current) return;
    const src = map.getSource("india-zones") as GeoJSONSource | undefined;
    src?.setData(zonesGeoJson);
  }, [zonesGeoJson, mapReady]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !readyRef.current) return;
    const src = map.getSource("assam-stations") as GeoJSONSource | undefined;
    src?.setData(stationsGeoJson);
  }, [stationsGeoJson, mapReady]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !readyRef.current) return;
    const src = map.getSource("evac-shelters") as GeoJSONSource | undefined;
    src?.setData(sheltersGeoJson);
  }, [sheltersGeoJson, mapReady]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !readyRef.current) return;
    const src = map.getSource("evac-route") as GeoJSONSource | undefined;
    src?.setData(routeGeoJson);
  }, [routeGeoJson, mapReady]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !readyRef.current) return;
    const src = map.getSource("user-location") as GeoJSONSource | undefined;
    src?.setData(userLocationGeoJson);
  }, [userLocationGeoJson, mapReady]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !readyRef.current) return;
    const src = map.getSource("evac-locator") as GeoJSONSource | undefined;
    src?.setData(evacLocatorGeoJson);
  }, [evacLocatorGeoJson, mapReady]);

  // Smooth movement simulation along the active green evacuation route (kept stable until arrived or reset)
  useEffect(() => {
    if (!simRunning || !activeAlt) return;
    const durationMs = Math.max(9000, Math.min(20000, activeAlt.distance_m * 14));
    let lastTs = performance.now();
    let rafId = 0;
    const tick = (now: number) => {
      const dt = Math.min(120, now - lastTs);
      lastTs = now;
      setSimProgress((prev) => {
        const next = prev + dt / durationMs;
        if (next >= 1) {
          setSimRunning(false);
          return 1;
        }
        return next;
      });
      rafId = window.requestAnimationFrame(tick);
    };
    rafId = window.requestAnimationFrame(tick);
    return () => window.cancelAnimationFrame(rafId);
  }, [simRunning, activeAlt]);

  const speakAsCompanion = (rawInstruction: string, shelterName?: string) => {
    const clean = shelterName && !rawInstruction.toLowerCase().includes(shelterName.toLowerCase())
      ? `${rawInstruction} toward ${shelterName}.`
      : rawInstruction;
    setCharacterBubbleText(clean);
    speakInstruction(clean, {
      characterStyle: isAppMode,
      onStart: () => setCharacterSpeaking(true),
      onEnd: () => setCharacterSpeaking(false),
    });
  };

  // Voice turn-by-turn announcements when Voice ON is enabled
  useEffect(() => {
    if (!voiceEnabled || !simState?.currentStep) return;
    const idx = simState.currentStep.index;
    if (idx === lastSpokenStepRef.current) return;
    lastSpokenStepRef.current = idx;
    speakAsCompanion(simState.currentStep.instruction, activeAlt?.shelter.name);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [voiceEnabled, simState]);

  useEffect(() => {
    return () => {
      routeAbortRef.current?.abort();
      stopSpeech();
    };
  }, []);

  // In App Mode, render our clean pastel-pink pixel medic companion at live GPS (NO "you are here" text).
  // Tapping the character makes it cheerfully speak the next direction with a floating speech bubble!
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !readyRef.current || !isAppMode || !deviceLocation) {
      companionMarkerRef.current?.remove();
      companionMarkerRef.current = null;
      return;
    }
    const coords: [number, number] = [deviceLocation.lon, deviceLocation.lat];
    if (!companionMarkerRef.current) {
      const el = document.createElement("div");
      el.className = "pixel-medic-pin";
      el.title = "Tap your guide to hear directions";
      el.innerHTML = `<div class="pixel-medic-bubble" style="display:none"></div><div class="pixel-medic-halo"></div><div class="pixel-medic-sprite">${PIXEL_MEDIC_COMPANION_SVG}</div>`;
      companionMarkerRef.current = new Marker({ element: el, anchor: "bottom" })
        .setLngLat(coords)
        .addTo(map);
    } else {
      companionMarkerRef.current.setLngLat(coords);
    }
    const el = companionMarkerRef.current.getElement();
    el.classList.toggle("is-talking", characterSpeaking);
    const bubble = el.querySelector(".pixel-medic-bubble") as HTMLDivElement | null;
    if (bubble) {
      const text = characterBubbleText || (voiceEnabled ? simState?.currentStep?.instruction ?? "" : "");
      if (text && (characterSpeaking || voiceEnabled)) {
        bubble.textContent = text;
        bubble.style.display = "block";
      } else {
        bubble.style.display = "none";
      }
    }
    el.onclick = (ev) => {
      ev.stopPropagation();
      const line =
        simState?.currentStep?.instruction ??
        (activeAlt
          ? `Optimised shelter is ${activeAlt.shelter.name}, about ${activeAlt.estimated_time_min} minutes away.`
          : "Tap any shelter below or any spot on the map and I will guide you there!");
      setVoiceEnabled(true);
      speakAsCompanion(line, activeAlt?.shelter.name);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isAppMode, deviceLocation, mapReady, characterSpeaking, characterBubbleText, voiceEnabled, simState, activeAlt]);

  // Smoothly center on GPS ONLY on initial App lock or explicit GPS button tap — never pull user back while browsing!
  const hasAutoCenteredOnGpsRef = useRef(false);
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !readyRef.current || !deviceLocation) return;
    const isExplicitRecenter =
      Boolean(recenterGpsNonce) && recenterGpsNonce !== lastRecenterNonceRef.current;
    const isFirstAppAutoCenter = isAppMode && !hasAutoCenteredOnGpsRef.current;
    if (!isExplicitRecenter && !isFirstAppAutoCenter) return;
    if (recenterGpsNonce) lastRecenterNonceRef.current = recenterGpsNonce;
    hasAutoCenteredOnGpsRef.current = true;
    map.easeTo({
      center: [deviceLocation.lon, deviceLocation.lat],
      zoom: Math.max(map.getZoom(), 14.5),
      pitch: view === "tilt3d" ? 58 : 0,
      duration: 900,
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [recenterGpsNonce, deviceLocation, mapReady, isAppMode]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !readyRef.current) return;
    const src = map.getSource("demo-flood-zone") as GeoJSONSource | undefined;
    src?.setData(demoFloodGeoJson);
  }, [demoFloodGeoJson, mapReady]);

  useEffect(() => {
    if (!guidedRouteRequest || guidedRouteRequest.nonce === lastGuidedNonceRef.current) return;
    lastGuidedNonceRef.current = guidedRouteRequest.nonce;
    const map = mapRef.current;
    const targetLon = guidedRouteRequest.lon;
    const targetLat = guidedRouteRequest.lat;
    if (map && readyRef.current) {
      map.easeTo({
        center: [targetLon, targetLat],
        zoom: Math.max(map.getZoom(), 14.6),
        pitch: view === "tilt3d" ? 58 : 0,
        duration: 900,
      });
    }
    const controller = new AbortController();
    getAssamEvacShelters(targetLat, targetLon, controller.signal)
      .then((res) => setShelters(res.shelters))
      .catch(() => {});
    requestRoute(targetLat, targetLon, guidedRouteRequest.originLabel ?? "Your device location");
    return () => controller.abort();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [guidedRouteRequest, mapReady]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !readyRef.current || !activeAlt) return;
    const coords = activeAlt.geojson.geometry.coordinates;
    if (!coords.length) return;
    let minLon = coords[0][0];
    let maxLon = coords[0][0];
    let minLat = coords[0][1];
    let maxLat = coords[0][1];
    for (const [lon, lat] of coords) {
      if (lon < minLon) minLon = lon;
      if (lon > maxLon) maxLon = lon;
      if (lat < minLat) minLat = lat;
      if (lat > maxLat) maxLat = lat;
    }
    const pad = 0.0012;
    map.fitBounds(
      [
        [minLon - pad, minLat - pad],
        [maxLon + pad, maxLat + pad],
      ],
      {
        padding: { top: 155, left: 68, right: 24, bottom: 235 },
        maxZoom: 16.0,
        duration: 850,
      }
    );
  }, [activeAlt, mapReady]);

  useEffect(() => {
    if (!alertActive) {
      lastAlertRouteKeyRef.current = "";
      return;
    }
    // Keep locator & active evacuation route stable while evacuation movement is in progress
    if (simRunning || (simProgress > 0 && simProgress < 1)) {
      return;
    }
    const key =
      focusSource === "gps"
        ? `gps:${focusCenter[0].toFixed(3)},${focusCenter[1].toFixed(3)}:${demoMode ? "demo" : "live"}`
        : `${focusSource}:${focusCenter[0].toFixed(4)},${focusCenter[1].toFixed(4)}:${demoMode ? "demo" : "live"}`;
    if (lastAlertRouteKeyRef.current === key) return;
    lastAlertRouteKeyRef.current = key;
    requestRoute(
      focusCenter[1],
      focusCenter[0],
      focusSource === "gps" && deviceLocation
        ? "Your location (Red zone)"
        : focusSource === "station" && selectedStation
        ? selectedStation.station_name
        : activeZone
        ? activeZone.name
        : "Red zone"
    );
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [alertActive, focusCenter, demoMode, focusSource]);

  useEffect(() => {
    const controller = new AbortController();
    getAssamEvacShelters(focusCenter[1], focusCenter[0], controller.signal)
      .then((res) => setShelters(res.shelters))
      .catch(() => setShelters([]));
    return () => controller.abort();
  }, [focusCenter]);

  const applyView = (next: MapViewMode, centerOverride?: [number, number]) => {
    setView(next);
    onViewChange?.(next);
    const map = mapRef.current;
    if (!map) return;

    const currentZoom = map.getZoom();
    const currentCenter = map.getCenter();
    const localCenter: [number, number] =
      centerOverride ??
      (currentZoom >= 12
        ? [currentCenter.lng, currentCenter.lat]
        : focusCenter);

    if (readyRef.current && map.getLayer("building-3d")) {
      map.setLayoutProperty(
        "building-3d",
        "visibility",
        next === "tilt3d" ? "visible" : "none"
      );
    }

    if (next === "top") {
      map.easeTo({
        center: localCenter,
        zoom: Math.max(currentZoom >= 12 ? currentZoom : 15, 14.6),
        pitch: 0,
        bearing: 0,
        duration: 900,
      });
    } else if (next === "tilt3d") {
      map.easeTo({
        center: localCenter,
        zoom: Math.max(currentZoom >= 13 ? currentZoom : 15.6, 15.2),
        pitch: 58,
        bearing: -26,
        duration: 1000,
      });
    } else if (next === "corridor") {
      map.flyTo({
        center: [82.0, 22.2],
        zoom: 4.35,
        pitch: 0,
        bearing: 0,
        duration: 1100,
      });
    } else {
      map.flyTo({
        center: [20, 18],
        zoom: 1.4,
        pitch: 0,
        bearing: 0,
        duration: 1100,
      });
    }
  };

  useEffect(() => {
    if (externalView && externalView !== view) {
      applyView(externalView);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [externalView]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !readyRef.current) return;
    // In App Mode, allow completely free map browsing — only fly when user explicitly clicks GPS or a station
    if (isAppMode && focusSource === "gps") return;
    routeAbortRef.current?.abort();
    routeReqIdRef.current += 1;
    setSimRunning(false);
    setSimProgress(0);
    lastSpokenStepRef.current = -1;
    stopSpeech();
    setRouteResult(null);
    const nextMode = view === "tilt3d" ? "tilt3d" : "top";
    if (view !== "top" && view !== "tilt3d") {
      setView("top");
      onViewChange?.("top");
    }
    map.easeTo({
      center: focusCenter,
      zoom: nextMode === "tilt3d" ? 15.6 : 14.4,
      pitch: nextMode === "tilt3d" ? 58 : 0,
      bearing: nextMode === "tilt3d" ? -26 : 0,
      duration: 900,
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedCode, selectedZoneId, focusSource]);

  return (
    <section
      className="assam-map"
      aria-label="Interactive satellite and 3D building map"
    >
      <div className="cesium-map" ref={container} />

      {isAppMode ? (
        <>
          {/* Minimalist Going / QClay-inspired Civilian App Header (NO Demo Mode, NO crowded toolbar) */}
          <header className="app-minimal-header">
            <button
              className="app-brand-chip"
              onClick={onOpenWeatherAlert}
              title="safEvac Live Flood Hazard & Weather"
            >
              <GlassShieldIcon size={22} />
              <strong>safEvac</strong>
            </button>
            <div className="app-header-actions">
              {onOpenWeatherAlert ? (
                <button
                  className="app-circle-btn"
                  onClick={onOpenWeatherAlert}
                  title="Live weather alerts & evacuation guidelines"
                  aria-label="Live weather alerts and guidelines"
                >
                  <GlassBellIcon size={19} />
                  {(alertActive || weather?.alert_recommended) && (
                    <span className="app-bell-dot" aria-hidden="true" />
                  )}
                </button>
              ) : null}
              {onLocateMe ? (
                <button
                  className={`app-circle-btn ${deviceLocation ? "is-gps-locked" : ""}`}
                  onClick={onLocateMe}
                  disabled={locating}
                  title="Return to my live GPS location"
                  aria-label="Return to my live GPS location"
                >
                  <GlassGpsIcon size={19} />
                </button>
              ) : null}
            </div>
          </header>

          {/* Floating live Flood Alert pill only when a real weather/flood alert is active */}
          {alertActive && onOpenWeatherAlert ? (
            <button
              className="app-floating-alert-pill is-live-alert"
              onClick={onOpenWeatherAlert}
              title="Live flood risk detected — view safety guidelines"
            >
              <GlassBellIcon size={15} />
              <span>Flood alert · View guidelines</span>
            </button>
          ) : null}

          {/* Going / QClay-inspired Liquid Glass Peek ↔ Expand Bottom Sheet (Civilian & Property-Site View) */}
          <section
            className={`app-bottom-sheet liquid-glass-sheet ${appSheetExpanded ? "is-expanded" : ""}`}
            aria-label="Optimised shelter and destination picker"
          >
            <button
              className="app-sheet-handle-btn"
              onClick={() => setAppSheetExpanded((e) => !e)}
              aria-label={appSheetExpanded ? "Collapse details" : "Expand details"}
            >
              <span className="app-sheet-handle" />
            </button>

            <div className="app-sheet-primary-row">
              <button
                className="app-route-pill liquid-glass-pill-inner"
                onClick={() => setAppSheetExpanded((e) => !e)}
              >
                <span className={`app-route-dot ${alertActive ? "is-alert" : ""}`} />
                <span className="app-route-pill-text">
                  <strong>
                    {routeBusy
                      ? "Finding optimised shelter…"
                      : activeAlt
                      ? `${activeAltIndex === 0 ? "★ Optimised · " : ""}${activeAlt.shelter.name}`
                      : "Browse map or choose a shelter"}
                  </strong>
                  <small>
                    {activeAlt
                      ? `~${activeAlt.estimated_time_min} min · ${activeAlt.distance_m} m${
                          weather?.vehicle_advisory
                            ? ` · ${weather.vehicle_advisory.tier === "extreme" ? "4x4 / Boat" : weather.vehicle_advisory.tier === "high" ? "SUV / Bus" : weather.vehicle_advisory.tier === "moderate" ? "Car / SUV" : "Walk / Car"}`
                            : ""
                        }`
                      : "Tap Evac route or tap any site on the map"}
                  </small>
                </span>
                <span className="app-route-chevron">{appSheetExpanded ? "⌄" : "⌃"}</span>
              </button>

              <button
                className={`app-circle-btn app-voice-circle ${voiceEnabled ? "is-voice-on" : ""}`}
                onClick={() => {
                  setVoiceEnabled((v) => {
                    const next = !v;
                    if (next) {
                      const line =
                        simState?.currentStep?.instruction ??
                        (activeAlt
                          ? `Optimised destination is ${activeAlt.shelter.name}, about ${activeAlt.estimated_time_min} minutes away.`
                          : "Choose a destination below or tap the map and I will guide you!");
                      lastSpokenStepRef.current = simState?.currentStep?.index ?? -1;
                      speakAsCompanion(line, activeAlt?.shelter.name);
                    } else {
                      setCharacterSpeaking(false);
                      setCharacterBubbleText("");
                      stopSpeech();
                    }
                    return next;
                  });
                }}
                title="Have the pixel guide speak turn-by-turn directions"
                aria-label={voiceEnabled ? "Mute guide voice" : "Hear guide voice"}
              >
                <GlassSpeakerIcon size={19} muted={!voiceEnabled} />
              </button>
            </div>

            {/* Destination chooser: shows optimised #1 shelter + alternatives so user picks where to travel */}
            {alternatives.length > 0 ? (
              <div className="app-dest-picker" aria-label="Choose destination to travel to">
                {alternatives.map((alt, idx) => (
                  <button
                    key={`${alt.rank}-${alt.shelter.name}`}
                    className={`app-dest-chip ${idx === activeAltIndex ? "is-selected" : ""}`}
                    onClick={() => {
                      setSelectedAltIndex(idx);
                      lastSpokenStepRef.current = -1;
                      if (voiceEnabled) {
                        speakAsCompanion(
                          `Route updated to ${alt.shelter.name}, about ${alt.estimated_time_min} minutes away.`,
                          alt.shelter.name
                        );
                      }
                    }}
                  >
                    <strong>
                      {idx === 0 ? "★ " : `#${alt.rank} `}
                      {alt.shelter.name}
                    </strong>
                    <small>
                      ~{alt.estimated_time_min}m · {alt.shelter.category}
                    </small>
                  </button>
                ))}
              </div>
            ) : null}

            {/* Clean Liquid Glass action row: Top view, 3D view, Evac route, Live Weather */}
            <div className="app-sheet-chips">
              <button
                className={`app-chip ${view === "top" ? "is-active" : ""}`}
                onClick={() => applyView("top")}
              >
                <GlassTopViewIcon size={15} />
                <span>Top</span>
              </button>

              <button
                className={`app-chip ${view === "tilt3d" ? "is-active" : ""}`}
                onClick={() => applyView("tilt3d")}
              >
                <Glass3dIcon size={15} />
                <span>3D</span>
              </button>

              {onRouteFromGps ? (
                <button
                  className={`app-chip ${activeAlt ? "is-active" : ""}`}
                  onClick={onRouteFromGps}
                >
                  <span className="app-chip-dot green" />
                  <span>Optimised route</span>
                </button>
              ) : null}

              {onOpenWeatherAlert ? (
                <button
                  className={`app-chip ${weather?.alert_recommended ? "is-urgent" : ""}`}
                  onClick={onOpenWeatherAlert}
                >
                  <GlassWeatherIcon size={15} urgent={Boolean(weather?.alert_recommended)} />
                  <span>
                    {weather?.available && weather.current
                      ? `${weather.current.temperature_c}°C`
                      : "Weather"}
                  </span>
                </button>
              ) : null}
            </div>

            {appSheetExpanded && (
              <div className="app-sheet-expanded-body">
                {weather?.vehicle_advisory ? (
                  <div className={`route-vehicle-chip tier-${weather.vehicle_advisory.tier}`}>
                    <strong>Safer vehicle: {weather.vehicle_advisory.recommended_vehicle}</strong>
                    <span>
                      {weather.vehicle_advisory.flood_rise_rate} · {weather.vehicle_advisory.avoid}
                    </span>
                  </div>
                ) : null}

                {showMapInstructions && simState?.currentStep && activeAlt ? (
                  <div className="route-turn-banner">
                    <span className="turn-icon">{simState.currentStep.icon}</span>
                    <div>
                      <strong>{simState.currentStep.instruction}</strong>
                      <small>
                        {activeAlt.avoids_all_mapped_hazard
                          ? "Deflects every mapped RP100 flood cell"
                          : `Exits mapped flood (${activeAlt.hazard_edges_crossed} wet segment(s)) then deflects hazard`}
                      </small>
                    </div>
                  </div>
                ) : null}

                <div className="app-property-flood-key">
                  <strong>FLOOD-ZONE GUIDE (FOR CIVILIANS &amp; PROPERTY SITES)</strong>
                  <span><i className="key-dot key-red" /> Red: High RP100 river-flood depth (&ge;3 m)</span>
                  <span><i className="key-dot key-amber" /> Amber: Lower RP100 depth (&lt;3 m)</span>
                  <span><i className="key-dot key-shelter" /> Green dot: OSM shelter outside mapped flood</span>
                </div>

                <div className="app-sheet-footer-row">
                  <span className="evac-demo-badge">ROUTING GUIDANCE · NOT OFFICIAL EVACUATION NOTICE</span>
                </div>
              </div>
            )}
          </section>
        </>
      ) : (
        <>
          <div className="map-view-controls" aria-label="Map controls">
            {zones.length > 0 && onSelectZone ? (
              <select
                className="zone-select-pill"
                aria-label="India flood danger zone"
                value={selectedZoneId}
                onChange={(e) => onSelectZone(e.target.value)}
              >
                {zones.map((z) => (
                  <option key={z.id} value={z.id}>
                    {z.state} · {z.name}
                  </option>
                ))}
              </select>
            ) : null}
            {onLocateMe ? (
              <button
                className={focusSource === "gps" && deviceLocation ? "locate-btn-active" : "roads-toggle"}
                onClick={onLocateMe}
                disabled={locating}
                title="Detect this device's live location and route to the nearest optimised shelter"
              >
                <span>{locating ? "Locating…" : "◎ My GPS"}</span>
              </button>
            ) : null}
            {onOpenWeatherAlert ? (
              <button
                className={
                  weather?.alert_recommended || demoMode
                    ? "weather-pill-alert"
                    : "weather-pill-btn"
                }
                onClick={onOpenWeatherAlert}
                title="Live weather broadcast, historical model baseline & evacuation guidelines"
              >
                <span>
                  {weather?.available && weather.current && weather.forecast
                    ? `${demoMode ? "⛈ Demo " : weather.alert_recommended ? "⛈ Alert " : "☀ "}${weather.current.temperature_c}°C · ${weather.forecast.next_24h_rain_mm}mm`
                    : "☀ Live weather"}
                </span>
              </button>
            ) : null}
            <button
              className={view === "top" ? "active" : ""}
              onClick={() => applyView("top")}
              title="Top-down satellite view"
            >
              <span>⌖ Top</span>
            </button>
            <button
              className={view === "tilt3d" ? "active" : ""}
              onClick={() => applyView("tilt3d")}
              title="Tilted 3D buildings view"
            >
              <span>◩ 3D</span>
            </button>
            <button
              className={view === "corridor" ? "active" : ""}
              onClick={() => applyView("corridor")}
              title="View all India flood danger zones"
            >
              ◈ India
            </button>
            <button
              className={view === "world" ? "active" : ""}
              onClick={() => applyView("world")}
              title="Reach global view"
            >
              ◉ World
            </button>
            {onToggleDemoMode ? (
              <button
                className={demoMode ? "demo-toggle-on" : "demo-toggle-off"}
                onClick={onToggleDemoMode}
                title="Toggle Demo Mode (shows local Flood RP1000 red/green zones, storm alert & evacuation routes)"
              >
                <span>{demoMode ? "● Demo ON" : "Demo OFF"}</span>
              </button>
            ) : null}
            <button
              className={legendOpen ? "active roads-toggle" : "roads-toggle"}
              onClick={() => setLegendOpen((v) => !v)}
            >
              {legendOpen ? "Hide key" : "Key"}
            </button>
          </div>
          {legendOpen && (
            <div className="map-mapkey">
              <strong>MAP LAYERS</strong>
              <span>
                <i className="key-dot key-road" />
                OpenFreeMap roads &amp; 3D buildings
              </span>
              <span>
                <i className="key-dot key-shelter" />
                Green dot: shelter outside mapped flood ({shelters.filter((s) => s.outside_mapped_flood !== false).length})
              </span>
              {floodInfo?.available ? (
                <>
                  <span>
                    <i className="key-dot key-red" />
                    High modelled depth (&ge;3 m)
                  </span>
                  <span>
                    <i className="key-dot key-amber" />
                    Lower modelled depth (&lt;3 m)
                  </span>
                  <span>
                    <i className="key-dot key-green" />
                    No flooding mapped in RP100
                  </span>
                </>
              ) : (
                <small className="hazard-unavailable-note">
                  Hazard layer unavailable — gauges colored by archived warning/danger status.
                </small>
              )}
              <small>
                JRC CEMS-GloFAS 100-year modelled flood hazard. Green shows unflooded cells in this scenario only.
              </small>
            </div>
          )}
          <span className="map-context-note">
            {demoMode
              ? "DEMO MODE · Flood RP100/1000 red zone, green shelter zone & green evacuation routes"
              : boundaryMessage}
          </span>
          {(alertActive || routeBusy || routeResult) && (
            <div className={`evac-route-card ${alertActive ? "is-alert" : ""}`} role="status">
              {alertActive ? (
                <div className="evac-alert-pill">
                  <strong>FLOOD ALERT ACTIVE · GREEN EVACUATION ROUTE</strong>
                  <span>{alertReason || "Showing routes outside mapped flood cells"}</span>
                </div>
              ) : null}
              <div className="evac-route-head">
                <span className="evac-demo-badge">DEMO · NOT OFFICIAL EVACUATION GUIDANCE</span>
                <button
                  className="evac-clear-btn"
                  onClick={() => setRouteResult(null)}
                  title="Clear route"
                >
                  ✕
                </button>
              </div>
              {routeBusy ? (
                <p>Finding fastest green routes &amp; deflecting mapped flood areas…</p>
              ) : activeAlt ? (
                <>
                  <strong>
                    {routeOriginLabel} → {activeAlt.shelter.name} ({activeAlt.shelter.category})
                  </strong>
                  <span>
                    ~{simState && (simRunning || simProgress > 0) ? simState.remainingMin : activeAlt.estimated_time_min} min (
                    {simState && (simRunning || simProgress > 0) ? `${simState.remainingM} m left` : `${activeAlt.distance_m} m`}) ·{" "}
                    {activeAlt.avoids_all_mapped_hazard
                      ? "Deflects every mapped RP100 flood cell"
                      : `Exits mapped flood (${activeAlt.hazard_edges_crossed} wet segment(s)) then deflects hazard`}
                  </span>
                  {weather?.vehicle_advisory ? (
                    <div className={`route-vehicle-chip tier-${weather.vehicle_advisory.tier}`}>
                      <strong>Safer vehicle: {weather.vehicle_advisory.recommended_vehicle}</strong>
                      <span>
                        {weather.vehicle_advisory.flood_rise_rate} · {weather.vehicle_advisory.avoid}
                      </span>
                    </div>
                  ) : null}
                  {showMapInstructions && simState?.currentStep ? (
                    <div className={`route-turn-banner ${simState.arrived ? "is-arrived" : ""}`}>
                      <span className="turn-icon">{simState.currentStep.icon}</span>
                      <div>
                        <strong>{simState.currentStep.instruction}</strong>
                        <small>
                          {simState.arrived
                            ? "Evacuation complete · locator unlocked"
                            : `Step ${simState.currentStep.index + 1} of ${navPlan.steps.length} · ${Math.round(simProgress * 100)}% complete`}
                        </small>
                      </div>
                    </div>
                  ) : null}
                  <div className="route-sim-controls" aria-label="Evacuation movement and voice controls">
                    <button
                      className={simRunning ? "sim-btn active" : "sim-btn"}
                      onClick={() => {
                        if (simProgress >= 0.999) {
                          setSimProgress(0);
                          lastSpokenStepRef.current = -1;
                          setSimRunning(true);
                        } else {
                          setSimRunning((r) => !r);
                        }
                      }}
                    >
                      {simRunning ? "⏸ Pause" : simProgress >= 0.999 ? "↺ Replay move" : simProgress > 0 ? "▶ Resume" : "▶ Simulate move"}
                    </button>
                    {simProgress > 0 ? (
                      <button
                        className="sim-btn"
                        onClick={() => {
                          setSimRunning(false);
                          setSimProgress(0);
                          lastSpokenStepRef.current = -1;
                          stopSpeech();
                        }}
                      >
                        ✕ Reset
                      </button>
                    ) : null}
                    <button
                      className={voiceEnabled ? "sim-btn active" : "sim-btn"}
                      onClick={() => {
                        setVoiceEnabled((v) => {
                          const next = !v;
                          if (next && simState?.currentStep) {
                            lastSpokenStepRef.current = simState.currentStep.index;
                            speakInstruction(simState.currentStep.instruction);
                          } else if (!next) {
                            stopSpeech();
                          }
                          return next;
                        });
                      }}
                      title="Toggle Google Maps-style spoken turn-by-turn instructions"
                    >
                      {voiceEnabled ? "🔊 Voice ON" : "🔇 Voice OFF"}
                    </button>
                    <button
                      className={showMapInstructions ? "sim-btn active" : "sim-btn"}
                      onClick={() => setShowMapInstructions((v) => !v)}
                      title="Show or hide turn-by-turn text instructions on the map"
                    >
                      {showMapInstructions ? "📖 On-map ON" : "📖 On-map OFF"}
                    </button>
                  </div>
                  {alternatives.length > 1 ? (
                    <div className="evac-alt-list" aria-label="Evacuation route possibilities">
                      {alternatives.map((alt, idx) => (
                        <button
                          key={`${alt.rank}-${alt.shelter.name}`}
                          className={`evac-alt-btn ${idx === activeAltIndex ? "active" : ""}`}
                          onClick={() => {
                            setSelectedAltIndex(idx);
                            setSimRunning(false);
                            setSimProgress(0);
                            lastSpokenStepRef.current = -1;
                            stopSpeech();
                          }}
                          title={`${alt.shelter.name} (${alt.shelter.category})`}
                        >
                          <span>#{alt.rank} {alt.shelter.name}</span>
                          <small>~{alt.estimated_time_min}m · {alt.avoids_all_mapped_hazard ? "Dry" : "Exit wet"}</small>
                        </button>
                      ))}
                    </div>
                  ) : null}
                </>
              ) : routeResult ? (
                <p>{routeResult.message ?? "No evacuation route found for that point."}</p>
              ) : (
                <p>Preparing green evacuation route options…</p>
              )}
            </div>
          )}
        </>
      )}
      <div className="map-attribution-link">
        <a
          href="https://www.esri.com/en-us/legal/terms/full-master-agreement"
          target="_blank"
          rel="noreferrer"
        >
          Esri World Imagery
        </a>
        {" · "}
        <a href="https://openfreemap.org" target="_blank" rel="noreferrer">
          OpenFreeMap
        </a>
        {" · "}
        <a
          href="https://www.openstreetmap.org/copyright"
          target="_blank"
          rel="noreferrer"
        >
          © OpenStreetMap
        </a>
        {floodInfo?.available ? (
          <>
            {" · "}
            <a
              href="https://jeodpp.jrc.ec.europa.eu/ftp/jrc-opendata/CEMS-GLOFAS/flood_hazard/README.txt"
              target="_blank"
              rel="noreferrer"
            >
              JRC CEMS-GloFAS (ODbL)
            </a>
          </>
        ) : null}
      </div>
    </section>
  );
}
