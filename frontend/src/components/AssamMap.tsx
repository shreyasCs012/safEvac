import { useEffect, useRef, useState } from "react";
import { Cartesian2, Cartesian3, Color, GeoJsonDataSource, ScreenSpaceEventHandler, ScreenSpaceEventType, Viewer } from "cesium";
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
  const boundarySource = useRef<GeoJsonDataSource | null>(null);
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
      boundarySource.current = source;
      map.dataSources.add(source);
      map.flyTo(source, { duration: 1.1 });
      setBoundaryMessage("Administrative context boundary · supplied archive");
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

  const resetView = () => {
    if (viewer.current && boundarySource.current) void viewer.current.flyTo(boundarySource.current, { duration: 0.8 });
  };

  return (
    <section className="assam-map" aria-label="Three-dimensional Assam gauge station map">
      <div className="cesium-map" ref={container} />
      <button className="map-reset" onClick={resetView}>Reset Assam view</button>
      <div className="map-mapkey">
        <strong>Station status</strong>
        <span><i className="key-dot key-green" />Observed below warning</span>
        <span><i className="key-dot key-amber" />Observed at warning</span>
        <span><i className="key-dot key-red" />Observed at danger</span>
        <span><i className="key-dot key-gray" />Unknown / not selected</span>
        <small>Only selected station reflects its latest archived observation. No live forecast is shown.</small>
      </div>
      <span className="map-context-note">{boundaryMessage} · no verified river lines or flood polygons</span>
    </section>
  );
}
