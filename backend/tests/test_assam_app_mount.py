from app.config import Settings
from app.main import create_app


def test_main_application_mounts_assam_endpoints():
    app = create_app(settings=Settings(), mongo_client=None, mongo_uri=None)
    paths = set(app.openapi()["paths"])
    assert "/api/assam/stations" in paths
    assert "/api/assam/stations/{station_code}/history" in paths
    assert "/api/assam/stations/{station_code}/backtest" in paths
    assert "/api/assam/model-info" in paths
    assert "/api/assam/model-performance" in paths
    assert "/api/simulations" in paths
    assert "/api/simulations/{simulation_id}" in paths
