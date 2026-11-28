from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from pymongo.errors import DuplicateKeyError

from app.simulation_runs import (
    SimulationRunCreate,
    SimulationRunRepository,
    create_simulation_router,
    get_database,
)


def _run(simulation_id="demo-001", *, started_at=None):
    started_at = started_at or datetime(2026, 11, 27, 8, tzinfo=timezone.utc)
    return SimulationRunCreate(
        simulation_id=simulation_id,
        run_mode="hypothetical_simulation",
        data_kind="synthetic_scenario",
        scenario_name="moderate",
        created_at=started_at,
        completed_at=started_at + timedelta(minutes=45),
        inputs={
            "rainfall_mm_hr": 30,
            "rain_duration_minutes": 30,
            "simulation_duration_minutes": 45,
            "cell_size_m": 10,
        },
        model={"name": "NumPy local-inertial approximation", "version": "candidate"},
        output_references=[
            {
                "kind": "maximum_depth",
                "path": "outputs/hypothetical_scenarios/run_demo/maximum_depth.tif",
            }
        ],
    )


class FakeCursor:
    def __init__(self, rows):
        self.rows = rows

    def sort(self, field, direction):
        self.rows.sort(key=lambda row: row[field], reverse=direction < 0)
        return self

    def skip(self, offset):
        self.rows = self.rows[offset:]
        return self

    def limit(self, limit):
        self.rows = self.rows[:limit]
        return self

    def __iter__(self):
        return iter(self.rows)


class FakeCollection:
    def __init__(self):
        self.rows = {}

    def insert_one(self, row):
        key = row["simulation_id"]
        if key in self.rows:
            raise DuplicateKeyError("duplicate simulation_id")
        self.rows[key] = dict(row)

    def find_one(self, query, projection=None):
        row = self.rows.get(query["simulation_id"])
        return dict(row) if row else None

    def find(self, query, projection=None):
        return FakeCursor(list(self.rows.values()))


class FakeDatabase:
    def __init__(self):
        self.collection = FakeCollection()

    def __getitem__(self, name):
        assert name == "simulations"
        return self.collection


def test_run_schema_normalizes_offset_timestamps_to_utc():
    run = _run(started_at=datetime(2026, 11, 27, 13, 30, tzinfo=timezone(timedelta(hours=5, minutes=30))))

    assert run.created_at == datetime(2026, 11, 27, 8, tzinfo=timezone.utc)
    assert run.completed_at.tzinfo is not None


def test_run_schema_rejects_naive_timestamps_negative_rain_and_path_traversal():
    with pytest.raises(ValueError, match="timezone"):
        _run(started_at=datetime(2026, 11, 27, 8))

    bad_rain = _run().model_dump()
    bad_rain["inputs"]["rainfall_mm_hr"] = -1
    with pytest.raises(ValueError):
        SimulationRunCreate.model_validate(bad_rain)

    bad_path = _run().model_dump()
    bad_path["output_references"][0]["path"] = "outputs/../secrets.txt"
    with pytest.raises(ValueError, match="relative to the project outputs directory"):
        SimulationRunCreate.model_validate(bad_path)


def test_repository_inserts_reads_and_paginates_without_merging_runs():
    repository = SimulationRunRepository(FakeDatabase()["simulations"])
    first = _run("demo-001")
    second = _run("demo-002", started_at=datetime(2026, 11, 27, 9, tzinfo=timezone.utc))

    created_first = repository.create(first)
    repository.create(second)

    assert repository.get("demo-001")["simulation_id"] == "demo-001"
    assert created_first["created_at"].tzinfo is not None
    assert [row["simulation_id"] for row in repository.list(limit=1, offset=0)] == ["demo-002"]
    assert [row["simulation_id"] for row in repository.list(limit=1, offset=1)] == ["demo-001"]


def test_repository_leaves_duplicate_ids_to_the_unique_index():
    repository = SimulationRunRepository(FakeDatabase()["simulations"])
    repository.create(_run("duplicate"))

    with pytest.raises(DuplicateKeyError):
        repository.create(_run("duplicate"))


def test_api_returns_503_when_database_is_not_configured():
    request = SimpleNamespace(
        app=SimpleNamespace(
            state=SimpleNamespace(database=None, database_status="not_configured")
        )
    )

    with pytest.raises(HTTPException) as raised:
        get_database(request)

    assert raised.value.status_code == 503


def test_simulation_routes_include_create_paginated_list_and_detail():
    paths = {route.path for route in create_simulation_router().routes}

    assert paths == {"/api/simulations", "/api/simulations/{simulation_id}"}
