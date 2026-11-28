from copy import deepcopy

from fastapi.testclient import TestClient
from pymongo.errors import DuplicateKeyError

from app.config import Settings
from app.main import create_app


class Cursor:
    def __init__(self, values):
        self.values = values

    def sort(self, key, direction):
        self.values.sort(key=lambda item: item[key], reverse=direction < 0)
        return self

    def skip(self, count):
        self.values = self.values[count:]
        return self

    def limit(self, count):
        self.values = self.values[:count]
        return self

    def __iter__(self):
        return iter(self.values)


class Collection:
    def __init__(self):
        self.documents = {}
        self.indexes = []

    def create_index(self, keys, **options):
        self.indexes.append((keys, options))

    def insert_one(self, document):
        key = document["simulation_id"]
        if key in self.documents:
            raise DuplicateKeyError("duplicate key")
        self.documents[key] = deepcopy(document)

    def find_one(self, query, projection=None):
        return deepcopy(self.documents.get(query["simulation_id"]))

    def find(self, query, projection=None):
        return Cursor([deepcopy(item) for item in self.documents.values()])


class Database:
    def __init__(self):
        self.collections = {}
        self.unavailable = False

    def command(self, command):
        assert command == "ping"
        if self.unavailable:
            raise ConnectionError("database is unreachable")
        return {"ok": 1}

    def __getitem__(self, name):
        return self.collections.setdefault(name, Collection())

    def __getattr__(self, name):
        if name.startswith("_"):
            raise AttributeError(name)
        return self[name]


class Client:
    def __init__(self, database):
        self.database = database

    def __getitem__(self, name):
        assert name == "city_disaster_twin"
        return self.database


def _payload(simulation_id="api-run-1"):
    return {
        "simulation_id": simulation_id,
        "run_mode": "hypothetical_simulation",
        "data_kind": "synthetic_scenario",
        "scenario_name": "heavy",
        "created_at": "2026-11-27T08:00:00Z",
        "completed_at": "2026-11-27T08:45:00Z",
        "inputs": {
            "rainfall_mm_hr": 45,
            "rain_duration_minutes": 30,
            "simulation_duration_minutes": 45,
            "cell_size_m": 10,
        },
        "model": {"name": "NumPy local-inertial approximation", "version": "candidate"},
        "output_references": [
            {"kind": "maximum_depth", "path": "outputs/hypothetical_scenarios/run_api/maximum_depth.tif"}
        ],
    }


def test_simulation_run_api_creates_lists_and_reads_metadata():
    database = Database()
    app = create_app(
        settings=Settings(), mongo_client=Client(database), mongo_uri=None
    )

    with TestClient(app) as client:
        created = client.post("/api/simulations", json=_payload())
        assert created.status_code == 201, created.text
        assert created.json()["simulation_id"] == "api-run-1"

        listed = client.get("/api/simulations?limit=1&offset=0")
        assert listed.status_code == 200
        assert [item["simulation_id"] for item in listed.json()["items"]] == ["api-run-1"]

        detail = client.get("/api/simulations/api-run-1")
        assert detail.status_code == 200
        assert detail.json()["data_kind"] == "synthetic_scenario"

        duplicate = client.post("/api/simulations", json=_payload())
        assert duplicate.status_code == 409

        invalid = client.post("/api/simulations", json=_payload("../unsafe"))
        assert invalid.status_code == 422

        assert client.get("/api/health").json()["database"] == "connected"


def test_simulation_run_api_returns_503_without_database():
    app = create_app(settings=Settings(), mongo_uri=None)

    with TestClient(app) as client:
        response = client.get("/api/simulations")
        assert response.status_code == 503, response.text
        assert response.json()["detail"] == "MongoDB is not available."
        assert client.get("/api/health").json() == {
            "status": "ok",
            "database": "not_configured",
        }


def test_simulation_run_api_returns_503_when_database_becomes_unavailable():
    database = Database()
    database.unavailable = True
    app = create_app(settings=Settings(), mongo_client=Client(database), mongo_uri=None)

    with TestClient(app) as client:
        response = client.get("/api/simulations")
        assert response.status_code == 503
        assert client.get("/api/health").json()["database"] == "unavailable"
