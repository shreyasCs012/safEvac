import pytest

from app.config import Settings
from app.main import create_app


class FakeCollection:
    def __init__(self):
        self.indexes = []

    def create_index(self, keys, **options):
        self.indexes.append((keys, options))


class FakeDatabase:
    def __init__(self, *, ping_error=None):
        self.ping_error = ping_error
        self.collections = {}

    def command(self, name):
        assert name == "ping"
        if self.ping_error:
            raise self.ping_error
        return {"ok": 1}

    def __getitem__(self, name):
        return self.collections.setdefault(name, FakeCollection())

    def __getattr__(self, name):
        if name.startswith("_"):
            raise AttributeError(name)
        return self[name]


class FakeClient:
    def __init__(self, database):
        self.database = database
        self.closed = False

    def __getitem__(self, name):
        assert name == "city_disaster_twin"
        return self.database

    def close(self):
        self.closed = True


@pytest.mark.anyio
async def test_owned_mongo_client_is_pinged_indexed_and_closed(monkeypatch):
    client = FakeClient(FakeDatabase())
    monkeypatch.setattr("app.main.create_mongo_client", lambda uri: client)
    app = create_app(settings=Settings(mongodb_uri="mongodb://unit.test/city_disaster_twin"))

    async with app.router.lifespan_context(app):
        assert app.state.database_status == "connected"
        assert len(app.state.database["simulations"].indexes) >= 1

    assert client.closed is True


@pytest.mark.anyio
async def test_invalid_mongo_configuration_degrades_without_logging_uri(monkeypatch, caplog):
    marker = "never-log-this-secret"

    def invalid_client(uri):
        raise ValueError(f"invalid URI containing {marker}")

    monkeypatch.setattr("app.main.create_mongo_client", invalid_client)
    app = create_app(settings=Settings(mongodb_uri=f"mongodb://{marker}@unit.test/db"))

    async with app.router.lifespan_context(app):
        assert app.state.database_status == "unavailable"

    assert marker not in caplog.text


@pytest.mark.anyio
async def test_unavailable_mongo_does_not_prevent_application_startup(monkeypatch):
    client = FakeClient(FakeDatabase(ping_error=ConnectionError("unreachable")))
    monkeypatch.setattr("app.main.create_mongo_client", lambda uri: client)
    app = create_app(settings=Settings(mongodb_uri="mongodb://unit.test/city_disaster_twin"))

    async with app.router.lifespan_context(app):
        assert app.state.database_status == "unavailable"
        assert app.state.database is not None

    assert client.closed is True


@pytest.mark.anyio
async def test_unconfigured_mongo_skips_client_construction(monkeypatch):
    def unexpected_client(uri):
        raise AssertionError("client must not be constructed without a URI")

    monkeypatch.setattr("app.main.create_mongo_client", unexpected_client)
    app = create_app(settings=Settings(), mongo_uri=None)

    async with app.router.lifespan_context(app):
        assert app.state.database is None
        assert app.state.database_status == "not_configured"
