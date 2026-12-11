import { useEffect, useMemo, useRef, useState } from "react";
import { Map as MapLibreMap, type GeoJSONSource, type MapLayerMouseEvent, type StyleSpecification } from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import {
  apiUrl,
  getAssamEvacRoute,
  getAssamEvacShelters,
  getAssamFloodHazard,
  type AssamStation,
  type EvacuationRouteResult,
  type EvacuationShelter,
  type FloodHazardInfo,
  type IndiaDangerZone,
} from "../api/assam";

export type MapViewMode = "top" | "tilt3d" | "corridor" | "world";

type Props = {
  stations: AssamStation[];
  selectedCode: string;
  observedState: "normal" | "warning" | "danger" | "unknown";
  onSelect: (code: string) => void;
  zones?: IndiaDangerZone[];
  selectedZoneId?: string;
  onSelectZone?: (zoneId: string) => void;
  externalView?: MapViewMode;
  onViewChange?: (view: MapViewMode) => void;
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

const ROAD_LAYER_IDS = [
  "road-minor-casing",
  "road-minor-line",
  "road-major-casing",
  "road-major-line",
  "road-label-major",
  "road-label-minor",
];

export function AssamMap({
  stations,
  selectedCode,
  observedState,
  onSelect,
  zones = [],
  selectedZoneId = "",
  onSelectZone,
  externalView,
  onViewChange,
}: Props) {
  const container = useRef<HTMLDivElement>(null);
  const mapRef = useRef<MapLibreMap | null>(null);
  const readyRef = useRef(false);
  const [roadsVisible, setRoadsVisible] = useState(true);
  const [floodVisible, setFloodVisible] = useState(true);
  const [evacTapMode, setEvacTapMode] = useState(true);
  const [legendOpen, setLegendOpen] = useState(() =>
    typeof window !== "undefined" ? window.innerWidth >= 720 : true
  );
  const [floodInfo, setFloodInfo] = useState<FloodHazardInfo | null>(null);
  const [shelters, setShelters] = useState<EvacuationShelter[]>([]);
  const [routeResult, setRouteResult] = useState<EvacuationRouteResult | null>(null);
  const [routeBusy, setRouteBusy] = useState(false);
  const [view, setView] = useState<MapViewMode>(externalView ?? "top");
  const evacTapRef = useRef(evacTapMode);
  evacTapRef.current = evacTapMode;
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
    () =>
      activeZone
        ? [activeZone.lon, activeZone.lat]
        : selectedStation
        ? [selectedStation.longitude!, selectedStation.latitude!]
        : GUWAHATI_CENTER,
    [activeZone, selectedStation]
  );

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

  const routeGeoJson = useMemo<GeoJSON.FeatureCollection>(() => {
    const features: GeoJSON.Feature[] = [];
    if (routeResult?.available && routeResult.geojson) {
      features.push(routeResult.geojson);
      if (routeResult.origin) {
        features.push({
          type: "Feature",
          geometry: {
            type: "Point",
            coordinates: [routeResult.origin.snapped_lon, routeResult.origin.snapped_lat],
          },
          properties: { kind: "origin" },
        });
      }
      if (routeResult.shelter) {
        features.push({
          type: "Feature",
          geometry: {
            type: "Point",
            coordinates: [routeResult.shelter.lon, routeResult.shelter.lat],
          },
          properties: { kind: "dest", name: routeResult.shelter.name },
        });
      }
    }
    return { type: "FeatureCollection", features };
  }, [routeResult]);

  const requestRoute = (lat: number, lon: number) => {
    setRouteBusy(true);
    getAssamEvacRoute(lat, lon)
      .then((res) => setRouteResult(res))
      .catch((err: Error) =>
        setRouteResult({
          available: false,
          label: "demo, not official evacuation guidance",
          message: err.message,
        })
      )
      .finally(() => setRouteBusy(false));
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
          "circle-radius": ["interpolate", ["linear"], ["zoom"], 12, 4.5, 15, 7],
          "circle-color": [
            "case",
            ["==", ["get", "outside"], 1],
            "#28cd41",
            "#ff453a",
          ],
          "circle-stroke-color": "#ffffff",
          "circle-stroke-width": 1.8,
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
        id: "evac-route-casing",
        type: "line",
        source: "evac-route",
        filter: ["==", ["geometry-type"], "LineString"],
        layout: { "line-cap": "round", "line-join": "round" },
        paint: { "line-color": "#04261a", "line-width": 9, "line-opacity": 0.92 },
      });
      map.addLayer({
        id: "evac-route-line",
        type: "line",
        source: "evac-route",
        filter: ["==", ["geometry-type"], "LineString"],
        layout: { "line-cap": "round", "line-join": "round" },
        paint: {
          "line-color": "#30d158",
          "line-width": 4.8,
          "line-dasharray": [1.8, 1.1],
        },
      });
      map.addLayer({
        id: "evac-endpoints",
        type: "circle",
        source: "evac-route",
        filter: ["==", ["geometry-type"], "Point"],
        paint: {
          "circle-radius": 10,
          "circle-color": [
            "match",
            ["get", "kind"],
            "origin",
            "#ff3b30",
            "#28cd41",
          ],
          "circle-stroke-color": "#ffffff",
          "circle-stroke-width": 2.6,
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
        if (evacTapRef.current && map.getZoom() >= 10) {
          requestRoute(event.lngLat.lat, event.lngLat.lng);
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
  }, [zonesGeoJson]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !readyRef.current) return;
    const src = map.getSource("assam-stations") as GeoJSONSource | undefined;
    src?.setData(stationsGeoJson);
  }, [stationsGeoJson]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !readyRef.current) return;
    const src = map.getSource("evac-shelters") as GeoJSONSource | undefined;
    src?.setData(sheltersGeoJson);
  }, [sheltersGeoJson]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !readyRef.current) return;
    const src = map.getSource("evac-route") as GeoJSONSource | undefined;
    src?.setData(routeGeoJson);
  }, [routeGeoJson]);

  useEffect(() => {
    const controller = new AbortController();
    getAssamEvacShelters(focusCenter[1], focusCenter[0], controller.signal)
      .then((res) => setShelters(res.shelters))
      .catch(() => setShelters([]));
    return () => controller.abort();
  }, [focusCenter]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !readyRef.current) return;
    const vis = roadsVisible ? "visible" : "none";
    for (const id of ROAD_LAYER_IDS) {
      if (map.getLayer(id)) map.setLayoutProperty(id, "visibility", vis);
    }
  }, [roadsVisible]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !readyRef.current) return;
    if (map.getLayer("glofas-rp100-layer")) {
      map.setLayoutProperty(
        "glofas-rp100-layer",
        "visibility",
        floodVisible ? "visible" : "none"
      );
    }
  }, [floodVisible]);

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
    setRouteResult(null);
    const nextMode = view === "tilt3d" ? "tilt3d" : "top";
    if (view !== "top" && view !== "tilt3d") {
      setView("top");
      onViewChange?.("top");
    }
    map.easeTo({
      center: focusCenter,
      zoom: nextMode === "tilt3d" ? 15.6 : 14.2,
      pitch: nextMode === "tilt3d" ? 58 : 0,
      bearing: nextMode === "tilt3d" ? -26 : 0,
      duration: 950,
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedCode, selectedZoneId]);

  return (
    <section
      className="assam-map"
      aria-label="Interactive satellite and 3D building map"
    >
      <div className="cesium-map" ref={container} />
      <div className="map-view-controls" aria-label="Map viewpoints">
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
        <button
          className={view === "top" ? "active" : ""}
          onClick={() => applyView("top")}
          title="Top-down satellite with road lines and labels"
        >
          ⌖ Top view
        </button>
        <button
          className={view === "tilt3d" ? "active" : ""}
          onClick={() => applyView("tilt3d")}
          title="Tilted 3D view of the same area with extruded buildings"
        >
          ◩ 3D buildings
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
        <button
          className={roadsVisible ? "active roads-toggle" : "roads-toggle"}
          onClick={() => setRoadsVisible((v) => !v)}
        >
          {roadsVisible ? "Roads on" : "Roads off"}
        </button>
        {floodInfo?.available ? (
          <button
            className={floodVisible ? "active roads-toggle" : "roads-toggle"}
            onClick={() => setFloodVisible((v) => !v)}
          >
            {floodVisible ? "Flood RP100 on" : "Flood RP100 off"}
          </button>
        ) : null}
        <button
          className={evacTapMode ? "active roads-toggle" : "roads-toggle"}
          onClick={() => setEvacTapMode((v) => !v)}
          title="Tap any road on the map to route to a shelter avoiding mapped hazard cells"
        >
          {evacTapMode ? "Evac tap on" : "Evac tap off"}
        </button>
        <button
          className="roads-toggle"
          onClick={() => requestRoute(focusCenter[1], focusCenter[0])}
          title="Demo route from current focus to nearest shelter"
        >
          Route demo
        </button>
        <button
          className={legendOpen ? "active roads-toggle" : "roads-toggle"}
          onClick={() => setLegendOpen((v) => !v)}
        >
          {legendOpen ? "Hide key" : "Map key"}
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
          <span>
            <i className="key-dot key-green" />
            Gauge below warning
          </span>
          <span>
            <i className="key-dot key-amber" />
            Gauge at warning
          </span>
          <span>
            <i className="key-dot key-red" />
            Gauge at danger
          </span>
          <small>
            {floodInfo?.available
              ? "JRC CEMS-GloFAS 100-year modelled flood hazard. Green shows unflooded cells in this scenario only."
              : "Archived station readings only."}
          </small>
        </div>
      )}
      <span className="map-context-note">{boundaryMessage}</span>
      {(routeBusy || routeResult) && (
        <div className="evac-route-card" role="status">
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
            <p>Optimizing time &amp; deflecting mapped flood areas…</p>
          ) : routeResult?.available && routeResult.shelter ? (
            <>
              <strong>
                Red origin → {routeResult.shelter.name} ({routeResult.shelter.category})
              </strong>
              <span>
                ~{routeResult.estimated_time_min ?? 1} min ({routeResult.distance_m} m) ·{" "}
                {routeResult.avoids_all_mapped_hazard
                  ? "Deflects every mapped RP100 flood cell"
                  : `Exits mapped flood (${routeResult.hazard_edges_crossed} wet segment(s)) then deflects hazard`}
              </span>
            </>
          ) : (
            <p>{routeResult?.message ?? "No evacuation route found for that point."}</p>
          )}
        </div>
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
