"""safEvac India Flood Research & Evacuation Demo — Apple-inspired Streamlit App."""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

API_BASE = "http://127.0.0.1:8010"

st.set_page_config(
    page_title="safEvac | India Flood Research",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# Inline custom SVGs preserved from PixelIcons.tsx
SHIELD_SVG = """<svg width="22" height="22" viewBox="0 0 16 16" shape-rendering="crispEdges"><rect x="4" y="1" width="8" height="2" fill="#0b151e"/><rect x="2" y="3" width="12" height="2" fill="#0b151e"/><rect x="2" y="5" width="12" height="6" fill="#0b151e"/><rect x="4" y="11" width="8" height="2" fill="#0b151e"/><rect x="6" y="13" width="4" height="2" fill="#0b151e"/><rect x="4" y="2" width="8" height="2" fill="#5ce0cf"/><rect x="3" y="4" width="10" height="5" fill="#2d95c9"/><rect x="3" y="8" width="10" height="2" fill="#5ce0cf"/><rect x="4" y="10" width="8" height="2" fill="#1e6296"/><rect x="6" y="12" width="4" height="2" fill="#1e6296"/><rect x="5" y="5" width="2" height="2" fill="#f7fbff"/><rect x="9" y="5" width="2" height="2" fill="#f7fbff"/><rect x="6" y="8" width="4" height="1" fill="#f5c96b"/></svg>"""
GAUGE_SVG = """<svg width="20" height="20" viewBox="0 0 16 16" shape-rendering="crispEdges"><rect x="2" y="2" width="12" height="12" fill="#12212d"/><rect x="4" y="4" width="8" height="8" fill="#1b3a4f"/><rect x="4" y="9" width="2" height="3" fill="#63d9be"/><rect x="7" y="7" width="2" height="5" fill="#f0c15a"/><rect x="10" y="5" width="2" height="7" fill="#e56d65"/></svg>"""
CUBE_SVG = """<svg width="20" height="20" viewBox="0 0 16 16" shape-rendering="crispEdges"><rect x="5" y="2" width="6" height="2" fill="#89d8f0"/><rect x="3" y="4" width="10" height="2" fill="#5ab2db"/><rect x="3" y="6" width="5" height="6" fill="#2f7ca8"/><rect x="8" y="6" width="5" height="6" fill="#1c4f73"/><rect x="5" y="12" width="6" height="2" fill="#153b57"/><rect x="7" y="6" width="2" height="6" fill="#bfe9f7"/></svg>"""
BEACON_SVG = """<svg width="20" height="20" viewBox="0 0 16 16" shape-rendering="crispEdges"><rect x="6" y="1" width="4" height="2" fill="#09131c"/><rect x="5" y="3" width="6" height="3" fill="#f7cd63"/><rect x="6" y="4" width="4" height="1" fill="#fff5cc"/><rect x="5" y="6" width="6" height="4" fill="#d94f4a"/><rect x="4" y="10" width="8" height="3" fill="#e8eff2"/><rect x="2" y="13" width="12" height="2" fill="#46b9d6"/></svg>"""

# Apple.com light frosted-glass styling
st.markdown(
    """
<style>
  html, body, [data-testid="stAppViewContainer"] {
    background-color: #f5f5f7;
    color: #1d1d1f;
    font-family: -apple-system, BlinkMacSystemFont, "SF Pro Display", "SF Pro Text", "Inter", system-ui, sans-serif;
  }
  [data-testid="stHeader"] {
    background: rgba(245, 245, 247, 0.72);
    backdrop-filter: blur(20px);
  }
  .block-container {
    padding-top: 1.4rem;
    padding-bottom: 2.5rem;
    max-width: 1380px;
  }
  .apple-nav {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 14px;
    padding: 12px 20px;
    border-radius: 999px;
    background: rgba(255, 255, 255, 0.85);
    backdrop-filter: blur(24px) saturate(180%);
    border: 1px solid rgba(0, 0, 0, 0.08);
    box-shadow: 0 10px 30px rgba(0, 0, 0, 0.06);
    margin-bottom: 16px;
    flex-wrap: wrap;
  }
  .apple-brand {
    display: inline-flex;
    align-items: center;
    gap: 10px;
    font-weight: 600;
    font-size: 17px;
    letter-spacing: -0.02em;
    color: #1d1d1f;
  }
  .apple-brand small {
    color: #6e6e73;
    font-weight: 500;
    font-size: 13px;
  }
  .apple-pills {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    flex-wrap: wrap;
  }
  .apple-pill {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 5px 12px;
    border-radius: 999px;
    background: #f5f5f7;
    border: 1px solid rgba(0, 0, 0, 0.08);
    font-size: 12px;
    font-weight: 500;
    color: #1d1d1f;
  }
  .dot-ok { width: 8px; height: 8px; border-radius: 50%; background: #28cd41; display: inline-block; }
  .dot-warn { width: 8px; height: 8px; border-radius: 50%; background: #ff9f0a; display: inline-block; }
  .apple-card {
    background: #ffffff;
    border: 1px solid rgba(0, 0, 0, 0.07);
    border-radius: 20px;
    padding: 18px 20px;
    box-shadow: 0 8px 24px rgba(0, 0, 0, 0.04);
    margin-bottom: 12px;
  }
  .apple-eyebrow {
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 0.06em;
    color: #6e6e73;
    text-transform: uppercase;
  }
  .apple-metric {
    font-size: 28px;
    font-weight: 600;
    letter-spacing: -0.03em;
    color: #1d1d1f;
    margin: 4px 0 2px;
  }
  .apple-caption {
    font-size: 12px;
    color: #6e6e73;
  }
  .stTabs [data-baseweb="tab-list"] {
    gap: 8px;
    background: rgba(255, 255, 255, 0.85);
    padding: 6px;
    border-radius: 999px;
    border: 1px solid rgba(0, 0, 0, 0.07);
    width: fit-content;
  }
  .stTabs [data-baseweb="tab"] {
    border-radius: 999px;
    padding: 6px 16px;
    font-weight: 500;
    color: #1d1d1f;
  }
  .stTabs [aria-selected="true"] {
    background: #0071e3 !important;
    color: #ffffff !important;
  }
</style>
""",
    unsafe_allow_html=True,
)


@st.cache_data(ttl=20)
def api_get(path: str) -> dict[str, Any]:
    req = urllib.request.Request(f"{API_BASE}{path}", headers={"User-Agent": "safEvac-streamlit/0.1"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))


def api_post_csv(path: str, csv_text: str) -> dict[str, Any]:
    req = urllib.request.Request(
        f"{API_BASE}{path}",
        data=csv_text.encode("utf-8"),
        headers={"Content-Type": "text/csv", "User-Agent": "safEvac-streamlit/0.1"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))


def safe_get(path: str) -> dict[str, Any] | None:
    try:
        return api_get(path)
    except Exception:
        return None


health = safe_get("/api/health") or {"status": "offline", "database": "unavailable"}
zones_payload = safe_get("/api/assam/danger-zones") or {"zones": [], "note": ""}
stations_payload = safe_get("/api/assam/stations") or {"stations": [], "count": 0}
hazard_meta = safe_get("/api/assam/flood-hazard") or {"available": False}
model_info = safe_get("/api/assam/model-info") or {"available": False}

zones: list[dict[str, Any]] = zones_payload.get("zones", [])
stations: list[dict[str, Any]] = stations_payload.get("stations", [])

api_ok = health.get("status") == "ok"
db_ok = health.get("database") == "connected"

st.markdown(
    f"""
<div class="apple-nav">
  <div class="apple-brand">
    {SHIELD_SVG}
    <span>safEvac</span>
    <small>India Flood Hazard &amp; Evacuation Research</small>
  </div>
  <div class="apple-pills">
    <span class="apple-pill">{GAUGE_SVG} {len(zones)} India Danger Zones</span>
    <span class="apple-pill">{CUBE_SVG} 3D Buildings + Satellite</span>
    <span class="apple-pill">{BEACON_SVG} <i class="{'dot-ok' if api_ok else 'dot-warn'}"></i> API {health.get('status','offline').upper()}</span>
    <span class="apple-pill"><i class="{'dot-ok' if db_ok else 'dot-warn'}"></i> DB {str(health.get('database','unavailable')).upper()}</span>
  </div>
</div>
""",
    unsafe_allow_html=True,
)

tab_map, tab_stations, tab_models, tab_lab = st.tabs(
    [
        "India Flood Map & Evac Demo",
        "Assam Gauge Stations (33)",
        "Model Backtest & Features",
        "Scenario Lab",
    ]
)

with tab_map:
    c_left, c_right = st.columns([1.2, 2.8], gap="large")
    with c_left:
        st.markdown('<div class="apple-card">', unsafe_allow_html=True)
        st.markdown('<div class="apple-eyebrow">Danger Zone Across India</div>', unsafe_allow_html=True)
        zone_names = [f"{z['state']} — {z['name']}" for z in zones] if zones else ["Guwahati (Assam)"]
        selected_idx = st.selectbox(
            "Select flood basin / danger zone",
            range(len(zone_names)),
            format_func=lambda i: zone_names[i],
            label_visibility="collapsed",
        )
        active_zone = zones[selected_idx] if zones else {
            "id": "assam-guwahati",
            "name": "Guwahati (Brahmaputra)",
            "state": "Assam",
            "basin": "Brahmaputra",
            "lat": 26.1903,
            "lon": 91.7450,
            "has_local_gauge_archive": True,
            "rp100_hazard_level": 1,
        }
        view_mode = st.radio(
            "Camera view",
            ["Top view (Satellite + Roads)", "Tilted 3D (Extruded Buildings)", "All India", "World"],
            horizontal=False,
        )
        show_flood = st.toggle("JRC CEMS-GloFAS RP100 Flood Layer", value=bool(hazard_meta.get("available")))
        run_demo_route = st.button("Compute OSM Shelter Route Demo", type="primary", use_container_width=True)

        haz_lbl = {2: "Red · High modelled depth (>= 3 m)", 1: "Amber · Lower modelled depth (< 3 m)", 0: "Green · No flooding mapped in RP100"}.get(
            active_zone.get("rp100_hazard_level"), "RP100 lookup unavailable"
        )
        st.markdown(
            f"""
            <div style="margin-top:12px;font-size:13px;line-height:1.6;">
              <strong>{active_zone['name']}</strong><br/>
              <span style="color:#6e6e73;">Basin: {active_zone['basin']} · {active_zone['lat']:.4f}°, {active_zone['lon']:.4f}°</span><br/>
              <span style="color:#1d1d1f;">Center RP100 cell: <b>{haz_lbl}</b></span><br/>
              <span style="color:#6e6e73;font-size:12px;">
                {"Local historical river-gauge archive available." if active_zone.get("has_local_gauge_archive") else "JRC RP100 + OSM shelters available; no local river-gauge CSV for this basin."}
              </span>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.markdown("</div>", unsafe_allow_html=True)

        st.markdown(
            """
            <div class="apple-card">
              <div class="apple-eyebrow">RP100 Hazard Key</div>
              <div style="margin-top:8px;font-size:12px;line-height:1.8;">
                <span style="color:#d93830;">●</span> <b>Red</b>: High modelled depth (&ge; 3 m)<br/>
                <span style="color:#d98218;">●</span> <b>Amber</b>: Lower modelled depth (&lt; 3 m)<br/>
                <span style="color:#249e5d;">●</span> <b>Green</b>: No flooding mapped in this scenario (not labeled "safe")<br/>
                <span style="color:#0071e3;">●</span> <b>Cyan path</b>: OSM shelter demo (not official evacuation guidance)
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        route_data = None
        if run_demo_route:
            route_data = safe_get(
                f"/api/assam/evacuation/route?lat={active_zone['lat']}&lon={active_zone['lon']}"
            )
            if route_data and route_data.get("available"):
                sh = route_data["shelter"]
                st.success(
                    f"**DEMO — NOT OFFICIAL EVACUATION GUIDANCE**\n\n"
                    f"Destination: **{sh['name']}** ({sh['category']})\n\n"
                    f"Road distance: **{route_data['distance_m']} m** · "
                    f"{'Avoids all mapped RP100 hazard cells' if route_data.get('avoids_all_mapped_hazard') else 'Escapes mapped hazard cells'}"
                )
            else:
                st.warning((route_data or {}).get("message", "Could not compute OSM evacuation route for this coordinate."))

    with c_right:
        shelters_resp = safe_get(
            f"/api/assam/evacuation/shelters?lat={active_zone['lat']}&lon={active_zone['lon']}&limit=60"
        ) or {"shelters": []}
        shelters_json = json.dumps(shelters_resp.get("shelters", []))
        zones_json = json.dumps(zones)
        route_geojson = json.dumps(route_data["geojson"] if route_data and route_data.get("available") else None)
        mode_key = (
            "tilt3d"
            if "3D" in view_mode
            else "india"
            if "India" in view_mode
            else "world"
            if "World" in view_mode
            else "top"
        )
        center_lon = 82.0 if mode_key == "india" else (20.0 if mode_key == "world" else active_zone["lon"])
        center_lat = 22.2 if mode_key == "india" else (18.0 if mode_key == "world" else active_zone["lat"])
        zoom_val = 4.3 if mode_key == "india" else (1.4 if mode_key == "world" else (15.5 if mode_key == "tilt3d" else 14.2))
        pitch_val = 58 if mode_key == "tilt3d" else 0
        bearing_val = -26 if mode_key == "tilt3d" else 0
        flood_vis = "visible" if (show_flood and hazard_meta.get("available")) else "none"
        b3d_vis = "visible" if mode_key == "tilt3d" else "none"

        map_html = f"""
        <!doctype html>
        <html>
        <head>
          <meta charset="utf-8" />
          <link href="https://unpkg.com/maplibre-gl@5.1.0/dist/maplibre-gl.css" rel="stylesheet" />
          <script src="https://unpkg.com/maplibre-gl@5.1.0/dist/maplibre-gl.js"></script>
          <style>
            html, body, #map {{ margin:0; padding:0; width:100%; height:100%; border-radius:20px; overflow:hidden; font-family:-apple-system,BlinkMacSystemFont,sans-serif; }}
            #toast {{ position:absolute; z-index:9; right:14px; bottom:36px; max-width:310px; background:rgba(255,255,255,0.92); backdrop-filter:blur(16px); border-radius:14px; padding:10px 13px; font-size:12px; color:#1d1d1f; box-shadow:0 12px 30px rgba(0,0,0,0.18); display:none; }}
            #attr {{ position:absolute; z-index:8; right:10px; bottom:8px; background:rgba(255,255,255,0.84); padding:3px 9px; border-radius:999px; font-size:10px; color:#1d1d1f; }}
            #hint {{ position:absolute; z-index:8; left:12px; top:12px; background:rgba(255,255,255,0.88); backdrop-filter:blur(12px); padding:6px 12px; border-radius:999px; font-size:11px; color:#1d1d1f; box-shadow:0 4px 14px rgba(0,0,0,0.12); }}
          </style>
        </head>
        <body>
          <div id="map"></div>
          <div id="hint">Tap anywhere on a road to draw an OSM shelter route demo</div>
          <div id="toast"></div>
          <div id="attr">Esri World Imagery · OpenFreeMap · © OpenStreetMap · JRC CEMS-GloFAS RP100 (ODbL)</div>
          <script>
            const zones = {zones_json};
            const shelters = {shelters_json};
            const initialRoute = {route_geojson};
            const map = new maplibregl.Map({{
              container: 'map',
              attributionControl: false,
              center: [{center_lon}, {center_lat}],
              zoom: {zoom_val},
              pitch: {pitch_val},
              bearing: {bearing_val},
              style: {{
                version: 8,
                glyphs: "https://tiles.openfreemap.org/fonts/{{fontstack}}/{{range}}.pbf",
                sources: {{
                  esri: {{
                    type: "raster",
                    tiles: ["https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{{z}}/{{y}}/{{x}}"],
                    tileSize: 256, maxzoom: 19
                  }},
                  openmaptiles: {{ type: "vector", url: "https://tiles.openfreemap.org/planet" }},
                  glofas: {{
                    type: "raster",
                    tiles: ["{API_BASE}/api/assam/flood-hazard/tiles/{{z}}/{{x}}/{{y}}.png"],
                    tileSize: 256, minzoom: 4, maxzoom: 16
                  }}
                }},
                layers: [
                  {{ id: "bg", type: "background", paint: {{ "background-color": "#091117" }} }},
                  {{ id: "sat", type: "raster", source: "esri" }},
                  {{ id: "glofas-layer", type: "raster", source: "glofas", layout: {{ visibility: "{flood_vis}" }}, paint: {{ "raster-opacity": 0.85, "raster-resampling": "nearest" }} }},
                  {{ id: "roads-casing", type: "line", source: "openmaptiles", "source-layer": "transportation", minzoom: 10, paint: {{ "line-color": "#091826", "line-width": 4, "line-opacity": 0.85 }} }},
                  {{ id: "roads-line", type: "line", source: "openmaptiles", "source-layer": "transportation", minzoom: 10, paint: {{ "line-color": "#275b82", "line-width": 2.2, "line-opacity": 0.9 }} }},
                  {{
                    id: "building-3d", type: "fill-extrusion", source: "openmaptiles", "source-layer": "building", minzoom: 13,
                    filter: ["!", ["has", "hide_3d"]],
                    layout: {{ visibility: "{b3d_vis}" }},
                    paint: {{
                      "fill-extrusion-color": ["interpolate", ["linear"], ["coalesce", ["get", "render_height"], 10], 0, "#d8e1ea", 20, "#9ab8d6", 45, "#5c8ec2"],
                      "fill-extrusion-height": ["coalesce", ["get", "render_height"], 10],
                      "fill-extrusion-base": ["coalesce", ["get", "render_min_height"], 0],
                      "fill-extrusion-opacity": 0.88
                    }}
                  }},
                  {{
                    id: "road-labels", type: "symbol", source: "openmaptiles", "source-layer": "transportation_name", minzoom: 12,
                    layout: {{ "symbol-placement": "line", "text-field": ["coalesce", ["get", "name:en"], ["get", "name"]], "text-font": ["Noto Sans Regular"], "text-size": 11 }},
                    paint: {{ "text-color": "#ffffff", "text-halo-color": "#08131d", "text-halo-width": 1.6 }}
                  }},
                  {{
                    id: "place-labels", type: "symbol", source: "openmaptiles", "source-layer": "place", minzoom: 4,
                    layout: {{ "text-field": ["coalesce", ["get", "name:en"], ["get", "name"]], "text-font": ["Noto Sans Bold"], "text-size": 12 }},
                    paint: {{ "text-color": "#ffffff", "text-halo-color": "#08131d", "text-halo-width": 1.8 }}
                  }}
                ]
              }}
            }});
            map.once("style.load", () => {{
              map.addSource("zones", {{
                type: "geojson",
                data: {{ type: "FeatureCollection", features: zones.map(z => ({{ type: "Feature", geometry: {{ type: "Point", coordinates: [z.lon, z.lat] }}, properties: {{ name: z.name, haz: z.rp100_hazard_level }} }})) }}
              }});
              map.addLayer({{
                id: "zones-dot", type: "circle", source: "zones",
                paint: {{
                  "circle-radius": 7,
                  "circle-color": ["match", ["get", "haz"], 2, "#ff3b30", 1, "#ff9f0a", "#30d158"],
                  "circle-stroke-color": "#ffffff", "circle-stroke-width": 2
                }}
              }});
              map.addLayer({{
                id: "zones-lbl", type: "symbol", source: "zones", maxzoom: 12,
                layout: {{ "text-field": ["get", "name"], "text-font": ["Noto Sans Bold"], "text-size": 11, "text-offset": [0, -1.2], "text-anchor": "bottom" }},
                paint: {{ "text-color": "#ffffff", "text-halo-color": "#091117", "text-halo-width": 1.6 }}
              }});
              map.addSource("shelters", {{
                type: "geojson",
                data: {{ type: "FeatureCollection", features: shelters.map(s => ({{ type: "Feature", geometry: {{ type: "Point", coordinates: [s.lon, s.lat] }}, properties: {{ name: s.name }} }})) }}
              }});
              map.addLayer({{
                id: "shelters-dot", type: "circle", source: "shelters", minzoom: 12,
                paint: {{ "circle-radius": 5.5, "circle-color": "#34c759", "circle-stroke-color": "#ffffff", "circle-stroke-width": 1.6 }}
              }});
              map.addSource("route", {{
                type: "geojson",
                data: initialRoute ? {{ type: "FeatureCollection", features: [initialRoute] }} : {{ type: "FeatureCollection", features: [] }}
              }});
              map.addLayer({{ id: "route-line", type: "line", source: "route", paint: {{ "line-color": "#0a84ff", "line-width": 5, "line-dasharray": [1.5, 1.2] }} }});

              map.on("click", async (e) => {{
                if (map.getZoom() < 10) return;
                const toast = document.getElementById("toast");
                toast.style.display = "block";
                toast.innerHTML = "<b>Computing OSM shelter route…</b>";
                try {{
                  const res = await fetch(`{API_BASE}/api/assam/evacuation/route?lat=${{e.lngLat.lat}}&lon=${{e.lngLat.lng}}`);
                  const d = await res.json();
                  if (d.available && d.geojson) {{
                    map.getSource("route").setData({{ type: "FeatureCollection", features: [d.geojson] }});
                    toast.innerHTML = `<div style="font-size:10px;color:#855800;font-weight:700;">DEMO · NOT OFFICIAL EVACUATION GUIDANCE</div><b>${{d.shelter.name}}</b> (${{d.shelter.category}})<br/>${{d.distance_m}} m · ${{d.avoids_all_mapped_hazard ? "Avoids all mapped RP100 hazard cells" : "Escapes mapped hazard"}}`;
                  }} else {{
                    toast.innerHTML = d.message || "No route found here.";
                  }}
                }} catch (err) {{
                  toast.innerHTML = "Route request failed.";
                }}
              }});
            }});
          </script>
        </body>
        </html>
        """
        components.html(map_html, height=620)

with tab_stations:
    st.markdown(
        '<div class="apple-card"><div class="apple-eyebrow">Scope Note</div>'
        "<div>Historical river-stage records and warning/danger thresholds in this repository exist only for the 33 Assam gauge stations below.</div></div>",
        unsafe_allow_html=True,
    )
    if stations:
        names = [f"{s['station_name']} ({s['station_code']})" for s in stations]
        st_idx = st.selectbox("Select Assam river station", range(len(names)), format_func=lambda i: names[i])
        st_obj = stations[st_idx]
        hist = safe_get(f"/api/assam/stations/{urllib.parse.quote(st_obj['station_code'])}/history?limit=1500") or {"records": []}
        recs = hist.get("records", [])
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Station Code", st_obj["station_code"])
        m2.metric("Coordinates", f"{st_obj['latitude']:.4f}, {st_obj['longitude']:.4f}" if st_obj["mappable"] else "Withheld")
        m3.metric("Archived Rows", str(len(recs)))
        m4.metric("Latest Status", str(st_obj.get("latest_status", "unknown")).upper())
        if recs:
            df = pd.DataFrame(recs)[["date", "level_max", "level_mean", "warning_level", "danger_level"]].set_index("date")
            st.line_chart(df, height=340)

with tab_models:
    st.markdown(
        '<div class="apple-card"><div class="apple-eyebrow">Live Forecast Status</div>'
        "<div><b>Unavailable:</b> No live river-gauge feed is connected. All four saved logistic-regression artifacts evaluate retrospective Assam station-day data only and do not predict spatial flood polygons.</div></div>",
        unsafe_allow_html=True,
    )
    if stations:
        c1, c2, c3 = st.columns(3)
        bt_station = c1.selectbox("Backtest station", [s["station_code"] for s in stations])
        bt_target = c2.selectbox(
            "Target",
            ["target_above_warning_24h", "target_above_danger_24h", "target_above_warning_48h", "target_above_danger_48h"],
        )
        if c3.button("Run Test-Split Backtest", type="primary"):
            bt = safe_get(f"/api/assam/stations/{urllib.parse.quote(bt_station)}/backtest?target={bt_target}")
            if bt and bt.get("available"):
                met = bt["metrics"]
                st.write(f"Precision **{met['precision']:.3f}** · Recall **{met['recall']:.3f}** · F1 **{met['f1']:.3f}** ({met['rows']} test rows)")
                bdf = pd.DataFrame(bt["predictions"])[["input_observation_date", "probability", "observed_exceedance"]].set_index("input_observation_date")
                st.line_chart(bdf, height=280)
    feat = safe_get("/api/assam/models/features")
    if feat and feat.get("features"):
        st.subheader("Saved Model Feature Contract (10 ordered inputs)")
        st.dataframe(pd.DataFrame(feat["features"]), use_container_width=True, hide_index=True)

with tab_lab:
    st.markdown(
        '<div class="apple-card"><div class="apple-eyebrow">Scenario Lab · Synthetic &amp; CSV Validation</div>'
        "<div>Uploaded CSV rows stay status <code>unknown</code> where archived threshold units are undocumented. No ML inference is run on point uploads.</div></div>",
        unsafe_allow_html=True,
    )
    col_a, col_b = st.columns(2)
    if col_a.button("Load Synthetic Normal Demo"):
        st.json(safe_get("/api/assam/scenarios/examples/normal"))
    if col_b.button("Load Synthetic Emergency Demo"):
        st.json(safe_get("/api/assam/scenarios/examples/emergency"))
    uploaded = st.file_uploader("Upload scenario CSV", type=["csv"])
    if uploaded is not None:
        try:
            res = api_post_csv("/api/assam/scenarios/validate", uploaded.getvalue().decode("utf-8"))
            st.dataframe(pd.DataFrame(res["rows"]), use_container_width=True, hide_index=True)
        except Exception as exc:
            st.error(f"Validation failed: {exc}")
