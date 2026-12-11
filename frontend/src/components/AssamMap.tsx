import { useEffect, useRef, useState } from "react";
import { Cartesian2, Cartesian3, Color, GeoJsonDataSource, OpenStreetMapImageryProvider, ScreenSpaceEventHandler, ScreenSpaceEventType, Viewer } from "cesium";
import "cesium/Build/Cesium/Widgets/widgets.css";
import type { AssamStation } from "../api/assam";

type Props = {
  stations: AssamStation[];
  selectedCode: string;
  observedState: "normal" | "warning" | "danger" | "unknown";
  onSelect: (code: string) => void;
};

export function AssamMap({ stations, selectedCode, observedState, onSelect }: Props) {
  const container = useRef<HTMLDivElement>(null);
  const viewer = useRef<Viewer | null>(null);
  const roadsLayer = useRef<ReturnType<Viewer["imageryLayers"]["addImageryProvider"]> | null>(null);
  const [roadsVisible, setRoadsVisible] = useState(true);
  const [view, setView] = useState<"world" | "corridor">("world");
  const [boundaryMessage, setBoundaryMessage] = useState("Loading supplied Assam administrative context…");

  useEffect(() => {
    if (!container.current) return;
    const map = new Viewer(container.current, {
      baseLayer: false, baseLayerPicker: false, geocoder: false, homeButton: false,
      sceneModePicker: false, navigationHelpButton: false, animation: false,
      timeline: false, fullscreenButton: false, infoBox: false, selectionIndicator: false,
    });
    viewer.current = map;
    map.scene.globe.baseColor = Color.fromCssColorString("#14232a");
    map.scene.backgroundColor = Color.fromCssColorString("#091117");
    map.scene.globe.showGroundAtmosphere = false;
    map.scene.globe.enableLighting = false;
    roadsLayer.current = map.imageryLayers.addImageryProvider(new OpenStreetMapImageryProvider({
      url: "https://tile.openstreetmap.org/",
      credit: "© OpenStreetMap contributors",
    }));
    map.camera.setView({
      destination: Cartesian3.fromDegrees(20, 18, 16_000_000),
      orientation: { heading: 0, pitch: -Math.PI / 2, roll: 0 },
    });
    const click = new ScreenSpaceEventHandler(map.scene.canvas);
    click.setInputAction((event: { position: unknown }) => {
      const picked = map.scene.pick(event.position as never);
      const code = picked?.id?.properties?.stationCode?.getValue?.();
      if (typeof code === "string") onSelect(code);
    }, ScreenSpaceEventType.LEFT_CLICK);
    let active = true;
    GeoJsonDataSource.load("/api/assam/boundaries", {
      stroke: Color.fromCssColorString("#65c6b2").withAlpha(0.82),
      fill: Color.fromCssColorString("#2d6a62").withAlpha(0.10),
      strokeWidth: 1.35,
    }).then((source) => {
      if (!active || map.isDestroyed()) return;
      map.dataSources.add(source);
      setBoundaryMessage("Assam administrative boundary · context only");
    }).catch(() => setBoundaryMessage("Local administrative boundary unavailable; station coordinates remain listed."));
    return () => {
      active = false;
      click.destroy();
      if (!map.isDestroyed()) map.destroy();
      viewer.current = null;
    };
  }, [onSelect]);

  useEffect(() => {
    const map = viewer.current;
    if (!map || map.isDestroyed()) return;
    map.entities.removeAll();
    const idByEntity = new Map<string, string>();
    for (const station of stations.filter((item) => item.mappable && item.latitude !== null && item.longitude !== null)) {
      const selected = station.station_code === selectedCode;
      const state = selected ? observedState : "unknown";
      const color = state === "danger" ? "#e5756d" : state === "warning" ? "#e7bb67" : state === "normal" ? "#6fd4bd" : "#a9b8bd";
      const entity = map.entities.add({
        id: `station:${station.station_code}`,
        name: `${station.station_name} · ${station.station_code}`,
        position: Cartesian3.fromDegrees(station.longitude!, station.latitude!),
        point: { pixelSize: selected ? 11 : 7, color: Color.fromCssColorString(color), outlineColor: Color.fromCssColorString("#091117"), outlineWidth: 2, disableDepthTestDistance: Number.POSITIVE_INFINITY },
        label: selected ? { text: station.station_name, font: "12px sans-serif", fillColor: Color.WHITE, outlineColor: Color.fromCssColorString("#091117"), outlineWidth: 3, pixelOffset: new Cartesian2(0, -15), disableDepthTestDistance: Number.POSITIVE_INFINITY } : undefined,
        properties: { stationCode: station.station_code },
      });
      idByEntity.set(entity.id, station.station_code);
    }
    const handler = map.selectedEntityChanged.addEventListener((entity) => {
      const code = entity ? idByEntity.get(entity.id) : undefined;
      if (code) onSelect(code);
    });
    return () => handler();
  }, [stations, selectedCode, observedState, onSelect]);

  const showWorld = () => {
    setView("world");
    viewer.current?.camera.flyTo({
      destination: Cartesian3.fromDegrees(20, 18, 16_000_000),
      orientation: { heading: 0, pitch: -Math.PI / 2, roll: 0 },
      duration: 1.1,
    });
  };
  const showCorridor = () => {
    setView("corridor");
    viewer.current?.camera.flyTo({
      destination: Cartesian3.fromDegrees(92.5, 26.2, 320_000),
      orientation: { heading: 0, pitch: -1.16, roll: 0 },
      duration: 1.1,
    });
  };
  const toggleRoads = () => {
    setRoadsVisible((visible) => {
      if (roadsLayer.current) roadsLayer.current.show = !visible;
      return !visible;
    });
  };

  return (
    <section className="assam-map" aria-label="Interactive global and Assam map">
      <div className="cesium-map" ref={container} />
      <div className="map-view-controls" aria-label="Map viewpoints">
        <button className={view === "world" ? "active" : ""} onClick={showWorld}>◉ World</button>
        <button className={view === "corridor" ? "active" : ""} onClick={showCorridor}>⌖ Assam corridor</button>
        <button className={roadsVisible ? "active roads-toggle" : "roads-toggle"} onClick={toggleRoads}>{roadsVisible ? "Road map on" : "Road map off"}</button>
      </div>
      <div className="map-mapkey">
        <strong>MAP LAYERS</strong>
        <span><i className="key-dot key-road" />OpenStreetMap roads & places</span>
        <span><i className="key-dot key-green" />Gauge below warning</span>
        <span><i className="key-dot key-amber" />Gauge at warning</span>
        <span><i className="key-dot key-red" />Gauge at danger</span>
        <small>Gauge dots describe archived station readings only. No verified flood polygons or evacuation routes are available in this checkout.</small>
      </div>
      <span className="map-context-note">{boundaryMessage} · terrain and flood-risk overlays not loaded</span>
      <a className="map-attribution-link" href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">© OpenStreetMap contributors</a>
    </section>
  );
}
