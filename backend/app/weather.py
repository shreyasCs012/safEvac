"""Live weather broadcast (Open-Meteo) and weather-assisted flood alert advisory."""

from __future__ import annotations

import json
import math
import time
import urllib.parse
import urllib.request
from typing import Any

from app.flood_hazard import FloodHazardRepository

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"

WMO_LABELS: dict[int, str] = {
    0: "Clear sky",
    1: "Mainly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Fog",
    48: "Depositing rime fog",
    51: "Light drizzle",
    53: "Moderate drizzle",
    55: "Dense drizzle",
    61: "Slight rain",
    63: "Moderate rain",
    65: "Heavy rain",
    66: "Light freezing rain",
    67: "Heavy freezing rain",
    71: "Slight snow",
    73: "Moderate snow",
    75: "Heavy snow",
    80: "Rain showers",
    81: "Moderate rain showers",
    82: "Violent rain showers",
    95: "Thunderstorm",
    96: "Thunderstorm with slight hail",
    99: "Thunderstorm with heavy hail",
}

EVACUATION_GUIDELINES = [
    "Move early toward higher ground or the highlighted shelter before roads flood.",
    "Never walk or drive through moving floodwater or submerged underpasses.",
    "Carry ID, essential medicines, drinking water, phone charger, and torch.",
    "Follow official IMD, NDMA, SDRF, and local district authority advisories.",
]


def _safe_float(val: Any, default: float = 0.0) -> float:
    try:
        num = float(val)
        return num if math.isfinite(num) else default
    except (TypeError, ValueError):
        return default


def _nearby_rp100(hazard_repo: FloodHazardRepository, lat: float, lon: float) -> tuple[int, int]:
    center = hazard_repo.hazard_level_at(lat, lon) or 0
    best = center
    if best < 2:
        for dlat in (-0.01, 0.0, 0.01):
            for dlon in (-0.01, 0.0, 0.01):
                hv = hazard_repo.hazard_level_at(lat + dlat, lon + dlon) or 0
                if hv > best:
                    best = hv
    return center, best


def assess_weather_flood_risk(
    *,
    next_6h_rain_mm: float,
    next_24h_rain_mm: float,
    peak_hourly_rain_mm: float,
    max_precip_prob_24h: float,
    rp100_hazard_level: int,
    simulated_storm: bool = False,
) -> dict[str, Any]:
    """Compute a transparent weather-assisted flood advisory level."""
    if simulated_storm:
        return {
            "flood_risk_level": "high",
            "alert_recommended": True,
            "headline": "Simulated storm alert: incoming flood risk — prepare to evacuate soon",
            "reason": (
                f"Test storm drill ({next_24h_rain_mm:.0f} mm / 24h, peak {peak_hourly_rain_mm:.1f} mm/h) "
                "to verify live alert guidelines and device-location evacuation routing."
            ),
        }

    if (
        next_24h_rain_mm >= 65.0
        or peak_hourly_rain_mm >= 20.0
        or next_6h_rain_mm >= 30.0
        or (rp100_hazard_level >= 1 and (next_24h_rain_mm >= 35.0 or peak_hourly_rain_mm >= 10.0))
    ):
        return {
            "flood_risk_level": "high",
            "alert_recommended": True,
            "headline": "Incoming flood risk detected — evacuate soon to a safer shelter",
            "reason": (
                f"Live forecast shows heavy rain ({next_24h_rain_mm:.1f} mm in 24h, peak {peak_hourly_rain_mm:.1f} mm/h)"
                + (" near a mapped RP100 flood zone." if rp100_hazard_level >= 1 else ".")
            ),
        }

    if (
        next_24h_rain_mm >= 35.0
        or peak_hourly_rain_mm >= 12.0
        or (rp100_hazard_level >= 1 and next_24h_rain_mm >= 15.0)
    ):
        return {
            "flood_risk_level": "elevated",
            "alert_recommended": True,
            "headline": "Elevated rainfall near flood-prone area — review evacuation route",
            "reason": (
                f"Live forecast predicts {next_24h_rain_mm:.1f} mm in 24h (peak {peak_hourly_rain_mm:.1f} mm/h)"
                + (" with RP100 flood hazard mapped nearby." if rp100_hazard_level >= 1 else ".")
            ),
        }

    if next_24h_rain_mm >= 10.0 or max_precip_prob_24h >= 60.0 or rp100_hazard_level >= 1:
        parts = []
        if rp100_hazard_level >= 1:
            parts.append("RP100 river-flood hazard is mapped nearby")
        if next_24h_rain_mm >= 10.0:
            parts.append(f"{next_24h_rain_mm:.1f} mm rain forecast over 24h")
        elif max_precip_prob_24h >= 60.0:
            parts.append(f"up to {max_precip_prob_24h:.0f}% rain chance in 24h")
        return {
            "flood_risk_level": "watch",
            "alert_recommended": False,
            "headline": "Flood watch — monitor weather and know your evacuation route",
            "reason": "; ".join(parts) + ".",
        }

    return {
        "flood_risk_level": "low",
        "alert_recommended": False,
        "headline": "Low rainfall flood risk right now",
        "reason": f"Live forecast shows {next_24h_rain_mm:.1f} mm rain in the next 24h.",
    }


class LiveWeatherService:
    def __init__(self, hazard_repo: FloodHazardRepository, cache_ttl_s: float = 300.0) -> None:
        self.hazard_repo = hazard_repo
        self.cache_ttl_s = cache_ttl_s
        self._cache: dict[tuple[float, float], tuple[float, dict[str, Any]]] = {}

    def _fetch_open_meteo(self, lat: float, lon: float) -> dict[str, Any]:
        key = (round(lat, 2), round(lon, 2))
        now = time.monotonic()
        cached = self._cache.get(key)
        if cached and (now - cached[0]) < self.cache_ttl_s:
            return cached[1]

        params = urllib.parse.urlencode(
            {
                "latitude": f"{lat:.4f}",
                "longitude": f"{lon:.4f}",
                "current": "temperature_2m,relative_humidity_2m,precipitation,rain,weather_code,wind_speed_10m",
                "hourly": "precipitation,rain,precipitation_probability",
                "daily": "precipitation_sum,precipitation_probability_max",
                "forecast_days": 2,
                "timezone": "auto",
            }
        )
        req = urllib.request.Request(
            f"{OPEN_METEO_URL}?{params}",
            headers={"User-Agent": "safEvac/0.1 (flood-research-app)"},
        )
        with urllib.request.urlopen(req, timeout=8.0) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        self._cache[key] = (now, payload)
        return payload

    def get_weather_advisory(
        self,
        lat: float,
        lon: float,
        *,
        simulate_storm: bool = False,
    ) -> dict[str, Any]:
        center_h, nearby_h = _nearby_rp100(self.hazard_repo, lat, lon)

        if simulate_storm:
            next_6h = 38.5
            next_24h = 86.0
            next_48h = 132.0
            peak_hr = 24.5
            max_prob = 95.0
            assessment = assess_weather_flood_risk(
                next_6h_rain_mm=next_6h,
                next_24h_rain_mm=next_24h,
                peak_hourly_rain_mm=peak_hr,
                max_precip_prob_24h=max_prob,
                rp100_hazard_level=nearby_h,
                simulated_storm=True,
            )
            return {
                "available": True,
                "is_live_weather": False,
                "simulated_storm": True,
                "lat": round(lat, 5),
                "lon": round(lon, 5),
                "timezone": "local",
                "observed_at": time.strftime("%Y-%m-%dT%H:%M"),
                "current": {
                    "temperature_c": 24.0,
                    "humidity_pct": 94,
                    "wind_speed_kmh": 34.0,
                    "precipitation_mm": 18.4,
                    "rain_mm": 18.4,
                    "weather_code": 95,
                    "condition": "Simulated heavy storm drill",
                },
                "forecast": {
                    "next_6h_rain_mm": next_6h,
                    "next_24h_rain_mm": next_24h,
                    "next_48h_rain_mm": next_48h,
                    "peak_hourly_rain_mm": peak_hr,
                    "max_precip_prob_24h": max_prob,
                },
                "rp100_center_level": center_h,
                "rp100_nearby_level": nearby_h,
                **assessment,
                "guidelines": EVACUATION_GUIDELINES,
                "source": "Simulated storm drill (demo test) + JRC CEMS-GloFAS RP100",
                "disclaimer": "Demo weather-assisted guidance, not an official IMD/NDMA/CWC warning. No live river-gauge feed is connected.",
            }

        try:
            raw = self._fetch_open_meteo(lat, lon)
        except Exception as exc:  # noqa: BLE001
            return {
                "available": False,
                "is_live_weather": False,
                "simulated_storm": False,
                "lat": round(lat, 5),
                "lon": round(lon, 5),
                "rp100_center_level": center_h,
                "rp100_nearby_level": nearby_h,
                "flood_risk_level": "watch" if nearby_h >= 1 else "low",
                "alert_recommended": False,
                "headline": "Live weather feed temporarily unreachable",
                "reason": f"Could not reach Open-Meteo live forecast ({exc.__class__.__name__}). Showing mapped RP100 hazard only.",
                "guidelines": EVACUATION_GUIDELINES,
                "source": "Open-Meteo live weather broadcast (unavailable)",
                "disclaimer": "Demo weather-assisted guidance, not an official IMD/NDMA/CWC warning. No live river-gauge feed is connected.",
            }

        cur = raw.get("current") or {}
        hourly = raw.get("hourly") or {}
        h_times: list[str] = hourly.get("time") or []
        h_precip: list[Any] = hourly.get("precipitation") or []
        h_prob: list[Any] = hourly.get("precipitation_probability") or []

        cur_time = str(cur.get("time") or "")
        start_idx = 0
        if cur_time and h_times:
            cur_hour_prefix = cur_time[:13]
            for idx, ts in enumerate(h_times):
                if str(ts)[:13] >= cur_hour_prefix:
                    start_idx = idx
                    break

        slice_6 = [_safe_float(v) for v in h_precip[start_idx : start_idx + 6]]
        slice_24 = [_safe_float(v) for v in h_precip[start_idx : start_idx + 24]]
        slice_48 = [_safe_float(v) for v in h_precip[start_idx : start_idx + 48]]
        prob_24 = [_safe_float(v) for v in h_prob[start_idx : start_idx + 24]]

        next_6h = round(sum(slice_6), 2)
        next_24h = round(sum(slice_24), 2)
        next_48h = round(sum(slice_48), 2)
        peak_hr = round(max(slice_24) if slice_24 else 0.0, 2)
        max_prob = round(max(prob_24) if prob_24 else 0.0, 1)

        wmo = int(_safe_float(cur.get("weather_code"), 0))
        assessment = assess_weather_flood_risk(
            next_6h_rain_mm=next_6h,
            next_24h_rain_mm=next_24h,
            peak_hourly_rain_mm=peak_hr,
            max_precip_prob_24h=max_prob,
            rp100_hazard_level=nearby_h,
            simulated_storm=False,
        )

        return {
            "available": True,
            "is_live_weather": True,
            "simulated_storm": False,
            "lat": round(lat, 5),
            "lon": round(lon, 5),
            "timezone": raw.get("timezone") or "auto",
            "observed_at": cur_time,
            "current": {
                "temperature_c": round(_safe_float(cur.get("temperature_2m")), 1),
                "humidity_pct": round(_safe_float(cur.get("relative_humidity_2m")), 0),
                "wind_speed_kmh": round(_safe_float(cur.get("wind_speed_10m")), 1),
                "precipitation_mm": round(_safe_float(cur.get("precipitation")), 2),
                "rain_mm": round(_safe_float(cur.get("rain")), 2),
                "weather_code": wmo,
                "condition": WMO_LABELS.get(wmo, "Weather update"),
            },
            "forecast": {
                "next_6h_rain_mm": next_6h,
                "next_24h_rain_mm": next_24h,
                "next_48h_rain_mm": next_48h,
                "peak_hourly_rain_mm": peak_hr,
                "max_precip_prob_24h": max_prob,
            },
            "rp100_center_level": center_h,
            "rp100_nearby_level": nearby_h,
            **assessment,
            "guidelines": EVACUATION_GUIDELINES,
            "source": "Open-Meteo live weather broadcast (ECMWF/GFS) + JRC CEMS-GloFAS RP100",
            "disclaimer": "Demo weather-assisted guidance, not an official IMD/NDMA/CWC warning. No live river-gauge feed is connected.",
        }
