from app.evacuation import EvacuationRouter


class _StubHazard:
    def __init__(self, blocked: set[tuple[int, int]]):
        self.blocked = blocked

    def hazard_level_at(self, lat: float, lon: float) -> int:
        key = (round(lat * 1000), round(lon * 1000))
        return 2 if key in self.blocked else 0


def test_dijkstra_prefers_dry_route_around_mapped_hazard():
    # Direct path: A -> H -> S (short, crosses hazard at H)
    # Detour path: A -> B -> C -> S (longer, dry)
    nodes = {
        (1, 0): (26.100, 91.700),
        (2, 0): (26.100, 91.702),
        (3, 0): (26.100, 91.704),
        (4, 0): (26.102, 91.700),
        (5, 0): (26.102, 91.704),
    }
    adj = {
        (1, 0): [((2, 0), 200.0, 2), ((4, 0), 220.0, 0)],
        (2, 0): [((1, 0), 200.0, 2), ((3, 0), 200.0, 2)],
        (3, 0): [((2, 0), 200.0, 2), ((5, 0), 220.0, 0)],
        (4, 0): [((1, 0), 220.0, 0), ((5, 0), 400.0, 0)],
        (5, 0): [((4, 0), 400.0, 0), ((3, 0), 220.0, 0)],
    }
    targets = {(3, 0): [{"name": "City High School", "category": "School", "lat": 26.100, "lon": 91.704, "hazard_level": 0}]}

    res = EvacuationRouter._dijkstra(adj, (1, 0), targets, strict_dry=True)
    assert res is not None
    path, shelter, _cost, haz_edges, max_haz = res
    assert path == [(1, 0), (4, 0), (5, 0), (3, 0)]
    assert shelter["name"] == "City High School"
    assert haz_edges == 0
    assert max_haz == 0


def test_route_response_includes_demo_disclaimer(tmp_path):
    haz = _StubHazard(set())
    router = EvacuationRouter(flood_hazard=haz, cache_dir=tmp_path)  # type: ignore[arg-type]
    router._build_region_graph = lambda _tx, _ty: {  # type: ignore[method-assign]
        "nodes": {(1, 0): (26.100, 91.700), (2, 0): (26.101, 91.701)},
        "adj": {(1, 0): [((2, 0), 140.0, 0)], (2, 0): [((1, 0), 140.0, 0)]},
        "shelters": [{"name": "District Hospital", "category": "Hospital", "lat": 26.101, "lon": 91.701, "hazard_level": 0}],
    }
    route = router.route_to_shelter(26.100, 91.700)
    assert route["available"] is True
    assert route["label"] == "demo, not official evacuation guidance"
    assert route["avoids_all_mapped_hazard"] is True
    assert route["estimated_time_min"] >= 0.5
    assert route["geojson"]["geometry"]["type"] == "LineString"
    assert len(route["alternatives"]) == 1


def test_route_returns_multiple_shelter_alternatives(tmp_path):
    haz = _StubHazard(set())
    router = EvacuationRouter(flood_hazard=haz, cache_dir=tmp_path)  # type: ignore[arg-type]
    router._build_region_graph = lambda _tx, _ty: {  # type: ignore[method-assign]
        "nodes": {
            (1, 0): (26.100, 91.700),
            (2, 0): (26.101, 91.701),
            (3, 0): (26.102, 91.702),
            (4, 0): (26.103, 91.703),
        },
        "adj": {
            (1, 0): [((2, 0), 140.0, 15.0, 0)],
            (2, 0): [((1, 0), 140.0, 15.0, 0), ((3, 0), 140.0, 15.0, 0)],
            (3, 0): [((2, 0), 140.0, 15.0, 0), ((4, 0), 140.0, 15.0, 0)],
            (4, 0): [((3, 0), 140.0, 15.0, 0)],
        },
        "shelters": [
            {"name": "Shelter A", "category": "School", "lat": 26.101, "lon": 91.701, "hazard_level": 0, "outside_mapped_flood": True},
            {"name": "Shelter B", "category": "Hospital", "lat": 26.102, "lon": 91.702, "hazard_level": 0, "outside_mapped_flood": True},
            {"name": "Shelter C", "category": "Community centre", "lat": 26.103, "lon": 91.703, "hazard_level": 0, "outside_mapped_flood": True},
        ],
    }
    route = router.route_to_shelter(26.100, 91.700, max_routes=3)
    assert route["available"] is True
    assert [alt["shelter"]["name"] for alt in route["alternatives"]] == ["Shelter A", "Shelter B", "Shelter C"]
    assert route["alternatives"][0]["rank"] == 1
    assert route["alternatives"][2]["rank"] == 3
