"""Unit tests for live weather flood-risk assessment and API endpoint."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app
from app.weather import assess_weather_flood_risk


def test_assess_weather_high_risk_triggers_alert() -> None:
    res = assess_weather_flood_risk(
        next_6h_rain_mm=32.0,
        next_24h_rain_mm=75.0,
        peak_hourly_rain_mm=22.0,
        max_precip_prob_24h=90.0,
        rp100_hazard_level=2,
    )
    assert res["flood_risk_level"] == "high"
    assert res["alert_recommended"] is True
    assert "evacuate" in res["headline"].lower()


def test_assess_weather_low_rain_no_alert() -> None:
    res = assess_weather_flood_risk(
        next_6h_rain_mm=0.0,
        next_24h_rain_mm=1.2,
        peak_hourly_rain_mm=0.4,
        max_precip_prob_24h=15.0,
        rp100_hazard_level=0,
    )
    assert res["flood_risk_level"] == "low"
    assert res["alert_recommended"] is False


def test_weather_endpoint_simulated_storm_drill() -> None:
    client = TestClient(app)
    resp = client.get("/api/assam/weather?lat=26.1903&lon=91.7450&simulate_storm=true")
    assert resp.status_code == 200
    body = resp.json()
    assert body["available"] is True
    assert body["simulated_storm"] is True
    assert body["alert_recommended"] is True
    assert body["flood_risk_level"] == "high"
    assert len(body["guidelines"]) >= 3
    hm = body["historical_model"]
    assert hm["trained_on_historical_data"] is True
    assert hm["dataset_sha256_verified"] is True
    assert hm["historical_rows"] > 90000
    assert hm["trained_models_count"] == 4
    assert hm["nearest_historical_station"] is not None
    va = body["vehicle_advisory"]
    assert va["tier"] == "extreme"
    assert "4x4" in va["recommended_vehicle"] or "boat" in va["recommended_vehicle"].lower()
