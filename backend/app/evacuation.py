"""Evacuation routing demo using OpenFreeMap OSM roads/shelters and JRC hazard lookups."""

from __future__ import annotations

import gzip
import heapq
import math
import urllib.request
from functools import lru_cache
from pathlib import Path
from typing import Any

from app.flood_hazard import FloodHazardRepository

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_TILE_CACHE_DIR = PROJECT_ROOT / "data/processed/osm_mvt_cache"
OFM_TILE_TEMPLATE = "https://tiles.openfreemap.org/planet/20261122_124456_pt/{z}/{x}/{y}.pbf"

ROUTABLE_ROAD_CLASSES = {
    "motorway",
    "trunk",
    "primary",
    "secondary",
    "tertiary",
    "minor",
    "service",
    "track",
    "path",
}
ROAD_SPEED_MPS = {
    "motorway": 12.5,
    "trunk": 12.5,
    "primary": 10.5,
    "secondary": 9.0,
    "tertiary": 7.5,
    "minor": 6.0,
    "service": 4.2,
    "track": 3.5,
    "path": 1.4,
}
SHELTER_CLASSES = {
    "hospital": "Hospital",
    "clinic": "Clinic",
    "school": "School",
    "college": "College",
    "university": "University",
    "shelter": "Relief shelter",
    "town_hall": "Civic / community hall",
    "community_centre": "Community centre",
}
SHELTER_SUBCLASSES = {
    "hospital",
    "clinic",
    "school",
    "college",
    "university",
    "shelter",
    "community_centre",
    "social_facility",
}


def _read_varint(buf: bytes, pos: int) -> tuple[int, int]:
    res, shift = 0, 0
    while True:
        b = buf[pos]
        pos += 1
        res |= (b & 0x7F) << shift
        if not (b & 0x80):
            return res, pos
        shift += 7


def _zigzag(n: int) -> int:
    return (n >> 1) ^ -(n & 1)


def _parse_msg(buf: bytes) -> list[tuple[int, int, Any]]:
    pos, fields = 0, []
    while pos < len(buf):
        tag, pos = _read_varint(buf, pos)
        fn, wt = tag >> 3, tag & 7
        if wt == 0:
            v, pos = _read_varint(buf, pos)
        elif wt == 2:
            ln, pos = _read_varint(buf, pos)
            v = buf[pos : pos + ln]
            pos += ln
        elif wt == 5:
            v = buf[pos : pos + 4]
            pos += 4
        elif wt == 1:
            v = buf[pos : pos + 8]
            pos += 8
        else:
            raise ValueError(f"Unsupported protobuf wire type {wt}")
        fields.append((fn, wt, v))
    return fields


def _decode_mvt_layers(raw: bytes) -> dict[str, tuple[int, list[tuple[int, dict[str, Any], list[int]]]]]:
    if raw[:2] == b"\x1f\x8b":
        raw = gzip.decompress(raw)
    layers: dict[str, tuple[int, list[tuple[int, dict[str, Any], list[int]]]]] = {}
    for fn, wt, v in _parse_msg(raw):
        if fn != 3 or wt != 2:
            continue
        name, extent, keys, vals, feats_raw = "", 4096, [], [], []
        for lfn, _lwt, lv in _parse_msg(v):
            if lfn == 1:
                name = lv.decode("utf-8", "replace")
            elif lfn == 5:
                extent = int(lv)
            elif lfn == 3:
                keys.append(lv.decode("utf-8", "replace"))
            elif lfn == 4:
                val: Any = None
                for vfn, _vwt, vv in _parse_msg(lv):
                    if vfn == 1:
                        val = vv.decode("utf-8", "replace")
                    elif vfn == 4:
                        val = int(vv)
                    elif vfn == 5:
                        val = _zigzag(int(vv))
                    elif vfn == 7:
                        val = bool(vv)
                vals.append(val)
            elif lfn == 2:
                feats_raw.append(lv)
        if name not in ("transportation", "poi"):
            continue
        feats = []
        for fr in feats_raw:
            tags_idx, gtype, geom = [], 0, []
            for ffn, _fwt, fv in _parse_msg(fr):
                if ffn == 2:
                    p = 0
                    while p < len(fv):
                        idx, p = _read_varint(fv, p)
                        tags_idx.append(idx)
                elif ffn == 3:
                    gtype = int(fv)
                elif ffn == 4:
                    p = 0
                    while p < len(fv):
                        g, p = _read_varint(fv, p)
                        geom.append(g)
            props = {
                keys[tags_idx[i]]: vals[tags_idx[i + 1]]
                for i in range(0, len(tags_idx) - 1, 2)
                if tags_idx[i] < len(keys) and tags_idx[i + 1] < len(vals)
            }
            feats.append((gtype, props, geom))
        layers[name] = (extent, feats)
    return layers


def _decode_geom(geom: list[int], gtype: int) -> list[list[tuple[int, int]]]:
    parts, cur, x, y, i = [], [], 0, 0, 0
    while i < len(geom):
        cmd_int = geom[i]
        i += 1
        cmd, cnt = cmd_int & 7, cmd_int >> 3
        if cmd == 1:
            if cur:
                parts.append(cur)
                cur = []
            for _ in range(cnt):
                x += _zigzag(geom[i])
                y += _zigzag(geom[i + 1])
                i += 2
                cur.append((x, y))
        elif cmd == 2:
            for _ in range(cnt):
                x += _zigzag(geom[i])
                y += _zigzag(geom[i + 1])
                i += 2
                cur.append((x, y))
        elif cmd == 7 and cur and gtype == 3:
            cur.append(cur[0])
    if cur:
        parts.append(cur)
    return parts


def _tile_xy_for_latlon(lat: float, lon: float, z: int = 14) -> tuple[int, int]:
    n = 1 << z
    tx = int((lon + 180.0) / 360.0 * n)
    lat_rad = math.radians(max(-85.05, min(85.05, lat)))
    ty = int((1.0 - math.asinh(math.tan(lat_rad)) / math.pi) / 2.0 * n)
    return tx, ty


def _mvt_px_to_latlon(px: int, py: int, tx: int, ty: int, z: int, extent: int) -> tuple[float, float]:
    n = float(1 << z)
    lon = (tx + px / float(extent)) / n * 360.0 - 180.0
    merc_y = math.pi * (1.0 - 2.0 * (ty + py / float(extent)) / n)
    lat = math.degrees(math.atan(math.sinh(merc_y)))
    return lat, lon


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6_371_000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2.0 * r * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))


class EvacuationRouter:
    """Builds local OSM road graphs + shelter lists from cached/fetched MVT tiles."""

    def __init__(
        self,
        *,
        flood_hazard: FloodHazardRepository,
        cache_dir: Path = DEFAULT_TILE_CACHE_DIR,
        tile_template: str = OFM_TILE_TEMPLATE,
    ) -> None:
        self.flood_hazard = flood_hazard
        self.cache_dir = Path(cache_dir)
        self.tile_template = tile_template

    def _load_tile_bytes(self, z: int, x: int, y: int) -> bytes | None:
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        cache_file = self.cache_dir / f"{z}_{x}_{y}.pbf"
        if cache_file.is_file():
            return cache_file.read_bytes()
        url = self.tile_template.format(z=z, x=x, y=y)
        req = urllib.request.Request(url, headers={"User-Agent": "safEvac-research/0.1"})
        try:
            with urllib.request.urlopen(req, timeout=12) as response:
                data = response.read()
        except Exception:
            return None
        cache_file.write_bytes(data)
        return data

    @lru_cache(maxsize=24)
    def _build_region_graph(self, center_tx: int, center_ty: int) -> dict[str, Any]:
        z = 14
        nodes: dict[tuple[int, int], tuple[float, float]] = {}
        adj: dict[tuple[int, int], list[tuple[tuple[int, int], float, int]]] = {}
        shelters: list[dict[str, Any]] = []
        seen_shelters: set[tuple[str, int, int]] = set()

        def snap(lat: float, lon: float) -> tuple[int, int]:
            key = (int(round(lat * 10_000)), int(round(lon * 10_000)))
            if key not in nodes:
                nodes[key] = (lat, lon)
            return key

        def add_edge(u: tuple[int, int], v: tuple[int, int], road_class: str = "minor") -> None:
            if u == v:
                return
            lat1, lon1 = nodes[u]
            lat2, lon2 = nodes[v]
            dist = haversine_m(lat1, lon1, lat2, lon2)
            if dist <= 0.1:
                return
            steps = max(2, int(math.ceil(dist / 30.0)))
            eh = 0
            for s in range(steps + 1):
                t = s / float(steps)
                slat = lat1 + (lat2 - lat1) * t
                slon = lon1 + (lon2 - lon1) * t
                hl = self.flood_hazard.hazard_level_at(slat, slon) or 0
                if hl > eh:
                    eh = hl
                    if eh == 2:
                        break
            speed = ROAD_SPEED_MPS.get(road_class, 6.0)
            travel_sec = dist / speed
            # Mild preference away from edges immediately bordering Red (>=3m) cells
            if eh == 0:
                mid_lat, mid_lon = (lat1 + lat2) / 2.0, (lon1 + lon2) / 2.0
                for dlat, dlon in ((0.0007, 0.0), (-0.0007, 0.0), (0.0, 0.0007), (0.0, -0.0007)):
                    if (self.flood_hazard.hazard_level_at(mid_lat + dlat, mid_lon + dlon) or 0) == 2:
                        travel_sec *= 1.35
                        break
            adj.setdefault(u, []).append((v, dist, travel_sec, eh))
            adj.setdefault(v, []).append((u, dist, travel_sec, eh))

        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                tx, ty = center_tx + dx, center_ty + dy
                raw = self._load_tile_bytes(z, tx, ty)
                if not raw:
                    continue
                layers = _decode_mvt_layers(raw)

                if "transportation" in layers:
                    ext, feats = layers["transportation"]
                    for gtype, props, geom in feats:
                        rclass = str(props.get("class") or "")
                        if gtype != 2 or rclass not in ROUTABLE_ROAD_CLASSES:
                            continue
                        for line in _decode_geom(geom, gtype):
                            if len(line) < 2:
                                continue
                            prev_k = snap(*_mvt_px_to_latlon(line[0][0], line[0][1], tx, ty, z, ext))
                            for px, py in line[1:]:
                                cur_k = snap(*_mvt_px_to_latlon(px, py, tx, ty, z, ext))
                                add_edge(prev_k, cur_k, rclass)
                                prev_k = cur_k

                if "poi" in layers:
                    ext, feats = layers["poi"]
                    for gtype, props, geom in feats:
                        if gtype != 1:
                            continue
                        pclass = str(props.get("class") or "")
                        psub = str(props.get("subclass") or "")
                        if pclass not in SHELTER_CLASSES and psub not in SHELTER_SUBCLASSES:
                            continue
                        pts = _decode_geom(geom, gtype)
                        if not pts or not pts[0]:
                            continue
                        lat, lon = _mvt_px_to_latlon(pts[0][0][0], pts[0][0][1], tx, ty, z, ext)
                        name = str(props.get("name:en") or props.get("name") or "").strip()
                        if not name:
                            continue
                        dedup_key = (name.lower(), int(round(lat * 2000)), int(round(lon * 2000)))
                        if dedup_key in seen_shelters:
                            continue
                        seen_shelters.add(dedup_key)
                        category = SHELTER_CLASSES.get(psub) or SHELTER_CLASSES.get(pclass) or "Shelter"
                        haz = self.flood_hazard.hazard_level_at(lat, lon)
                        near_red = False
                        if (haz or 0) == 0:
                            for dlat, dlon in ((0.0008, 0.0), (-0.0008, 0.0), (0.0, 0.0008), (0.0, -0.0008)):
                                if (self.flood_hazard.hazard_level_at(lat + dlat, lon + dlon) or 0) == 2:
                                    near_red = True
                                    break
                        shelters.append({
                            "name": name,
                            "category": category,
                            "lat": lat,
                            "lon": lon,
                            "hazard_level": haz,
                            "outside_mapped_flood": (haz or 0) == 0 and not near_red,
                        })

        # Bridge tiny MVT vertex-snapping gaps (<= 22 m) and T-junctions across road classes.
        buckets: dict[tuple[int, int], list[tuple[int, int]]] = {}
        for k, (lat, lon) in nodes.items():
            bk = (int(math.floor(lat / 0.00025)), int(math.floor(lon / 0.00025)))
            buckets.setdefault(bk, []).append(k)
        for bk, keys in buckets.items():
            nbrs = []
            for dlat in (-1, 0, 1):
                for dlon in (-1, 0, 1):
                    nbrs.extend(buckets.get((bk[0] + dlat, bk[1] + dlon), ()))
            for u in keys:
                ulat, ulon = nodes[u]
                existing = {edge[0] for edge in adj.get(u, ())}
                for v in nbrs:
                    if v <= u or v in existing:
                        continue
                    vlat, vlon = nodes[v]
                    if haversine_m(ulat, ulon, vlat, vlon) <= 30.0:
                        add_edge(u, v)

        # Snap degree-1 endpoints onto nearby passing road edges (T-junctions within 25 m).
        endpoints = [u for u, nbrs in adj.items() if len(nbrs) == 1]
        for u in endpoints:
            ulat, ulon = nodes[u]
            bk = (int(math.floor(ulat / 0.00025)), int(math.floor(ulon / 0.00025)))
            best_v: tuple[int, int] | None = None
            best_d = 35.0
            for dlat in (-1, 0, 1):
                for dlon in (-1, 0, 1):
                    for v in buckets.get((bk[0] + dlat, bk[1] + dlon), ()):
                        if v == u or any(edge[0] == u for edge in adj.get(v, ())):
                            continue
                        d = haversine_m(ulat, ulon, nodes[v][0], nodes[v][1])
                        if d < best_d:
                            best_d = d
                            best_v = v
            if best_v is not None:
                add_edge(u, best_v)

        return {"nodes": nodes, "adj": adj, "shelters": shelters}

    def shelters_near(self, lat: float, lon: float, *, limit: int = 80) -> list[dict[str, Any]]:
        tx, ty = _tile_xy_for_latlon(lat, lon, 14)
        graph = self._build_region_graph(tx, ty)
        ranked = sorted(
            graph["shelters"],
            key=lambda s: haversine_m(lat, lon, s["lat"], s["lon"]),
        )
        return ranked[:limit]

    @staticmethod
    def _nearest_nodes(nodes: dict[tuple[int, int], tuple[float, float]], lat: float, lon: float, max_dist_m: float = 2000.0, limit: int = 8) -> list[tuple[tuple[int, int], float]]:
        candidates: list[tuple[float, tuple[int, int]]] = []
        for k, (nlat, nlon) in nodes.items():
            if abs(nlat - lat) > 0.025 or abs(nlon - lon) > 0.025:
                continue
            d = haversine_m(lat, lon, nlat, nlon)
            if d < max_dist_m:
                candidates.append((d, k))
        candidates.sort(key=lambda item: item[0])
        return [(k, d) for d, k in candidates[:limit]]

    @staticmethod
    def _nearest_node(nodes: dict[tuple[int, int], tuple[float, float]], lat: float, lon: float, max_dist_m: float = 2000.0) -> tuple[tuple[int, int], float] | None:
        hits = EvacuationRouter._nearest_nodes(nodes, lat, lon, max_dist_m=max_dist_m, limit=1)
        return hits[0] if hits else None

    @staticmethod
    def _dijkstra_multi(
        adj: dict[tuple[int, int], list[tuple[Any, ...]]],
        start: tuple[int, int],
        targets: dict[tuple[int, int], list[dict[str, Any]]],
        *,
        strict_dry: bool,
        max_routes: int = 3,
    ) -> list[tuple[list[tuple[int, int]], dict[str, Any], float, int, int]]:
        pq: list[tuple[float, tuple[int, int]]] = [(0.0, start)]
        best_cost: dict[tuple[int, int], float] = {start: 0.0}
        prev: dict[tuple[int, int], tuple[int, int] | None] = {start: None}
        edge_haz: dict[tuple[int, int], int] = {start: 0}
        found: list[tuple[list[tuple[int, int]], dict[str, Any], float, int, int]] = []
        seen_names: set[str] = set()

        while pq:
            cost, u = heapq.heappop(pq)
            if cost > best_cost.get(u, float("inf")):
                continue
            if u in targets and u != start:
                sh = targets[u][0]
                sh_key = str(sh.get("name", "")).strip().lower()
                if sh_key not in seen_names:
                    seen_names.add(sh_key)
                    path = []
                    cur: tuple[int, int] | None = u
                    haz_edges = 0
                    max_haz = 0
                    while cur is not None:
                        path.append(cur)
                        eh = edge_haz.get(cur, 0)
                        if eh > 0:
                            haz_edges += 1
                        if eh > max_haz:
                            max_haz = eh
                        cur = prev[cur]
                    path.reverse()
                    found.append((path, sh, cost, haz_edges, max_haz))
                    if len(found) >= max_routes:
                        return found
            for edge in adj.get(u, ()):
                if len(edge) == 4:
                    v, _dist, travel_sec, eh = edge
                else:
                    v, dist, eh = edge
                    travel_sec = dist / 6.0
                if strict_dry and eh > 0:
                    continue
                mult = 1.0 if eh == 0 else (30.0 if eh == 1 else 600.0)
                nc = cost + travel_sec * mult
                if nc < best_cost.get(v, float("inf")):
                    best_cost[v] = nc
                    prev[v] = u
                    edge_haz[v] = eh
                    heapq.heappush(pq, (nc, v))
        return found

    @staticmethod
    def _dijkstra(
        adj: dict[tuple[int, int], list[tuple[Any, ...]]],
        start: tuple[int, int],
        targets: dict[tuple[int, int], list[dict[str, Any]]],
        *,
        strict_dry: bool,
    ) -> tuple[list[tuple[int, int]], dict[str, Any], float, int, int] | None:
        hits = EvacuationRouter._dijkstra_multi(adj, start, targets, strict_dry=strict_dry, max_routes=1)
        return hits[0] if hits else None

    @staticmethod
    def _build_route_option(
        nodes: dict[tuple[int, int], tuple[float, float]],
        adj: dict[tuple[int, int], list[tuple[Any, ...]]],
        path_nodes: list[tuple[int, int]],
        shelter: dict[str, Any],
        haz_edges: int,
        max_haz: int,
        rank: int,
    ) -> dict[str, Any]:
        coords = [[nodes[k][1], nodes[k][0]] for k in path_nodes]
        distance_m = sum(
            haversine_m(nodes[path_nodes[i]][0], nodes[path_nodes[i]][1], nodes[path_nodes[i + 1]][0], nodes[path_nodes[i + 1]][1])
            for i in range(len(path_nodes) - 1)
        )
        est_seconds = 0.0
        for i in range(len(path_nodes) - 1):
            u, v = path_nodes[i], path_nodes[i + 1]
            edge = next((e for e in adj.get(u, ()) if e[0] == v), None)
            if edge and len(edge) == 4:
                est_seconds += edge[2]
            else:
                est_seconds += haversine_m(nodes[u][0], nodes[u][1], nodes[v][0], nodes[v][1]) / 6.0
        est_minutes = max(0.5, round(est_seconds / 60.0, 1))
        return {
            "rank": rank,
            "shelter": shelter,
            "distance_m": round(distance_m, 1),
            "estimated_time_min": est_minutes,
            "avoids_all_mapped_hazard": haz_edges == 0 and (shelter.get("hazard_level") or 0) == 0,
            "hazard_edges_crossed": haz_edges,
            "max_hazard_level_crossed": max_haz,
            "geojson": {
                "type": "Feature",
                "properties": {
                    "rank": rank,
                    "label": "demo, not official evacuation guidance",
                    "shelter_name": shelter["name"],
                    "shelter_category": shelter["category"],
                    "distance_m": round(distance_m, 1),
                    "estimated_time_min": est_minutes,
                },
                "geometry": {
                    "type": "LineString",
                    "coordinates": coords,
                },
            },
        }

    def route_to_shelter(self, lat: float, lon: float, *, max_routes: int = 3) -> dict[str, Any]:
        tx, ty = _tile_xy_for_latlon(lat, lon, 14)
        graph = self._build_region_graph(tx, ty)
        nodes = graph["nodes"]
        adj = graph["adj"]
        shelters = graph["shelters"]

        if not nodes or not shelters:
            return {
                "available": False,
                "label": "demo, not official evacuation guidance",
                "reason": "osm_network_or_shelters_unavailable",
                "message": "OpenStreetMap road network or shelter POIs are unavailable for this location.",
            }

        start_candidates = self._nearest_nodes(nodes, lat, lon, max_dist_m=2000.0, limit=10)
        if not start_candidates:
            return {
                "available": False,
                "label": "demo, not official evacuation guidance",
                "reason": "no_nearby_osm_road",
                "message": "No OpenStreetMap road segment found within 2 km of the tapped point.",
            }

        dry_targets: dict[tuple[int, int], list[dict[str, Any]]] = {}
        fallback_dry_targets: dict[tuple[int, int], list[dict[str, Any]]] = {}
        all_targets: dict[tuple[int, int], list[dict[str, Any]]] = {}
        for sh in shelters:
            m = self._nearest_node(nodes, sh["lat"], sh["lon"], max_dist_m=600.0)
            if m is None:
                continue
            s_node = m[0]
            all_targets.setdefault(s_node, []).append(sh)
            if sh.get("outside_mapped_flood", (sh.get("hazard_level") or 0) == 0):
                dry_targets.setdefault(s_node, []).append(sh)
            elif (sh.get("hazard_level") or 0) == 0:
                fallback_dry_targets.setdefault(s_node, []).append(sh)

        targets = dry_targets or fallback_dry_targets or all_targets
        start_node, snap_dist = start_candidates[0]
        raw_hits: list[tuple[list[tuple[int, int]], dict[str, Any], float, int, int]] = []
        seen_names: set[str] = set()

        for strict_flag in (True, False):
            for cand_node, cand_dist in start_candidates:
                res = self._dijkstra_multi(adj, cand_node, targets, strict_dry=strict_flag, max_routes=max_routes)
                if not res:
                    continue
                if not raw_hits:
                    start_node, snap_dist = cand_node, cand_dist
                for item in res:
                    sh_key = str(item[1].get("name", "")).strip().lower()
                    if sh_key not in seen_names:
                        seen_names.add(sh_key)
                        raw_hits.append(item)
                        if len(raw_hits) >= max_routes:
                            break
                if raw_hits and len(raw_hits) >= max_routes:
                    break
                # Once we have routes from the closest viable component, stop scanning further snap nodes
                if raw_hits:
                    break
            if len(raw_hits) >= max_routes:
                break

        if not raw_hits:
            return {
                "available": False,
                "label": "demo, not official evacuation guidance",
                "reason": "no_connected_route",
                "message": "No connected OpenStreetMap road path found to a nearby shelter.",
            }

        alternatives = [
            self._build_route_option(nodes, adj, path_nodes, shelter, haz_edges, max_haz, idx + 1)
            for idx, (path_nodes, shelter, _total_cost, haz_edges, max_haz) in enumerate(raw_hits)
        ]
        primary = alternatives[0]
        start_haz = self.flood_hazard.hazard_level_at(lat, lon)

        return {
            "available": True,
            "label": "demo, not official evacuation guidance",
            "origin": {
                "lat": lat,
                "lon": lon,
                "snapped_lat": nodes[start_node][0],
                "snapped_lon": nodes[start_node][1],
                "snap_distance_m": round(snap_dist, 1),
                "hazard_level": start_haz,
            },
            "shelter": primary["shelter"],
            "distance_m": primary["distance_m"],
            "estimated_time_min": primary["estimated_time_min"],
            "avoids_all_mapped_hazard": primary["avoids_all_mapped_hazard"],
            "hazard_edges_crossed": primary["hazard_edges_crossed"],
            "max_hazard_level_crossed": primary["max_hazard_level_crossed"],
            "geojson": primary["geojson"],
            "alternatives": alternatives,
            "attribution": "OpenStreetMap roads & shelters via OpenFreeMap (ODbL); flood hazard via JRC CEMS-GloFAS RP100",
        }
