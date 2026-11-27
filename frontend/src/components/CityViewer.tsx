import { useEffect, useRef } from "react";
import { Color, Viewer } from "cesium";
import "cesium/Build/Cesium/Widgets/widgets.css";

const layers = [
  { name: "Terrain", detail: "Elevation source not configured" },
  { name: "Buildings", detail: "Study area not selected" },
  { name: "Road network", detail: "Study area not selected" },
  { name: "Flood scenario", detail: "No scenario run" }
];

export function CityViewer() {
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!containerRef.current) return;

    const viewer = new Viewer(containerRef.current, {
      baseLayer: false,
      baseLayerPicker: false,
      geocoder: false,
      homeButton: false,
      sceneModePicker: false,
      navigationHelpButton: false,
      animation: false,
      timeline: false,
      fullscreenButton: false,
      infoBox: false,
      selectionIndicator: false,
      requestRenderMode: true
    });
    viewer.scene.globe.baseColor = Color.fromCssColorString("#111b22");
    viewer.scene.backgroundColor = Color.fromCssColorString("#0a1016");
    viewer.scene.globe.showGroundAtmosphere = false;

    return () => viewer.destroy();
  }, []);

  return (
    <section className="map-shell" aria-label="Three dimensional geographical view">
      <div className="map-topline">
        <div>
          <span className="eyebrow">SPATIAL VIEW</span>
          <strong>Study area not selected</strong>
        </div>
        <span className="map-mode">3D GLOBE · NO DATA LOADED</span>
      </div>
      <div className="cesium-frame" ref={containerRef} />
      <div className="map-empty-state">
        <span className="globe-mark" aria-hidden="true">◎</span>
        <strong>Choose a study area to load city layers</strong>
        <span>Terrain, roads, buildings, and scenario results will appear here when real data is connected.</span>
      </div>
      <div className="layer-card">
        <span className="eyebrow">MAP LAYERS</span>
        {layers.map((layer) => (
          <div className="layer-row" key={layer.name}>
            <span className="layer-indicator" />
            <span>{layer.name}</span>
            <small>{layer.detail}</small>
          </div>
        ))}
      </div>
      <span className="map-attribution">CesiumJS globe · No basemap or geographic data loaded</span>
    </section>
  );
}
