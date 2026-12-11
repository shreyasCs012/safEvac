export function SafevacShieldIcon() {
  return (
    <svg width="24" height="24" viewBox="0 0 16 16" shapeRendering="crispEdges" aria-hidden="true">
      <rect x="4" y="1" width="8" height="2" fill="#0b151e" />
      <rect x="2" y="3" width="12" height="2" fill="#0b151e" />
      <rect x="2" y="5" width="12" height="6" fill="#0b151e" />
      <rect x="4" y="11" width="8" height="2" fill="#0b151e" />
      <rect x="6" y="13" width="4" height="2" fill="#0b151e" />
      <rect x="4" y="2" width="8" height="2" fill="#5ce0cf" />
      <rect x="3" y="4" width="10" height="5" fill="#2d95c9" />
      <rect x="3" y="8" width="10" height="2" fill="#5ce0cf" />
      <rect x="4" y="10" width="8" height="2" fill="#1e6296" />
      <rect x="6" y="12" width="4" height="2" fill="#1e6296" />
      <rect x="5" y="5" width="2" height="2" fill="#f7fbff" />
      <rect x="9" y="5" width="2" height="2" fill="#f7fbff" />
      <rect x="6" y="8" width="4" height="1" fill="#f5c96b" />
    </svg>
  );
}

export function GaugePixelIcon() {
  return (
    <svg width="22" height="22" viewBox="0 0 16 16" shapeRendering="crispEdges" aria-hidden="true">
      <rect x="2" y="2" width="12" height="12" fill="#12212d" />
      <rect x="4" y="4" width="8" height="8" fill="#1b3a4f" />
      <rect x="4" y="9" width="2" height="3" fill="#63d9be" />
      <rect x="7" y="7" width="2" height="5" fill="#f0c15a" />
      <rect x="10" y="5" width="2" height="7" fill="#e56d65" />
    </svg>
  );
}

export function ViewCubePixelIcon() {
  return (
    <svg width="22" height="22" viewBox="0 0 16 16" shapeRendering="crispEdges" aria-hidden="true">
      <rect x="5" y="2" width="6" height="2" fill="#89d8f0" />
      <rect x="3" y="4" width="10" height="2" fill="#5ab2db" />
      <rect x="3" y="6" width="5" height="6" fill="#2f7ca8" />
      <rect x="8" y="6" width="5" height="6" fill="#1c4f73" />
      <rect x="5" y="12" width="6" height="2" fill="#153b57" />
      <rect x="7" y="6" width="2" height="6" fill="#bfe9f7" />
    </svg>
  );
}

export function BeaconPixelIcon() {
  return (
    <svg width="28" height="28" viewBox="0 0 16 16" shapeRendering="crispEdges" aria-hidden="true">
      <rect x="6" y="1" width="4" height="2" fill="#09131c" />
      <rect x="5" y="3" width="6" height="3" fill="#f7cd63" />
      <rect x="6" y="4" width="4" height="1" fill="#fff5cc" />
      <rect x="5" y="6" width="6" height="4" fill="#d94f4a" />
      <rect x="4" y="10" width="8" height="3" fill="#e8eff2" />
      <rect x="2" y="13" width="12" height="2" fill="#46b9d6" />
      <rect x="2" y="4" width="2" height="1" fill="#f7cd63" />
      <rect x="12" y="4" width="2" height="1" fill="#f7cd63" />
    </svg>
  );
}

export function TabGlyph({ kind }: { kind: "map" | "stations" | "hazard" | "models" | "lab" }) {
  if (kind === "map") {
    return (
      <svg width="16" height="16" viewBox="0 0 16 16" shapeRendering="crispEdges" aria-hidden="true">
        <rect x="2" y="3" width="4" height="10" fill="#6ee7cf" />
        <rect x="6" y="4" width="4" height="10" fill="#3a9fd1" />
        <rect x="10" y="2" width="4" height="10" fill="#6ee7cf" />
      </svg>
    );
  }
  if (kind === "stations") {
    return (
      <svg width="16" height="16" viewBox="0 0 16 16" shapeRendering="crispEdges" aria-hidden="true">
        <rect x="7" y="2" width="2" height="2" fill="#92f2b4" />
        <rect x="5" y="4" width="6" height="3" fill="#6be098" />
        <rect x="4" y="7" width="8" height="5" fill="#45bd77" />
        <rect x="6" y="12" width="4" height="2" fill="#45bd77" />
      </svg>
    );
  }
  if (kind === "hazard") {
    return (
      <svg width="16" height="16" viewBox="0 0 16 16" shapeRendering="crispEdges" aria-hidden="true">
        <rect x="7" y="2" width="2" height="2" fill="#f5c96b" />
        <rect x="5" y="4" width="6" height="3" fill="#f0a848" />
        <rect x="3" y="7" width="10" height="5" fill="#e65c55" />
        <rect x="7" y="6" width="2" height="4" fill="#09131c" />
        <rect x="7" y="11" width="2" height="1" fill="#09131c" />
      </svg>
    );
  }
  if (kind === "models") {
    return (
      <svg width="16" height="16" viewBox="0 0 16 16" shapeRendering="crispEdges" aria-hidden="true">
        <rect x="2" y="9" width="3" height="5" fill="#6ac2eb" />
        <rect x="6" y="6" width="3" height="8" fill="#5ce0cf" />
        <rect x="10" y="3" width="3" height="11" fill="#f0c15a" />
      </svg>
    );
  }
  return (
    <svg width="16" height="16" viewBox="0 0 16 16" shapeRendering="crispEdges" aria-hidden="true">
      <rect x="6" y="2" width="4" height="3" fill="#f4a49c" />
      <rect x="5" y="5" width="6" height="3" fill="#e86e66" />
      <rect x="3" y="8" width="10" height="6" fill="#d94b43" />
      <rect x="5" y="10" width="6" height="2" fill="#ffd27d" />
    </svg>
  );
}
