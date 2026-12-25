"""Live weather broadcast (Open-Meteo) and weather-assisted flood alert advisory."""

from __future__ import annotations

import csv
import hashlib
import json
import math
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from app.flood_hazard import FloodHazardRepository

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATASET_PATH = PROJECT_ROOT / "data/historical/raw/New folder/assam_station_day_24h_48h (1).csv"
DEFAULT_REGISTRY_PATH = PROJECT_ROOT / "backend/ml/experiments/assam_river_stage/station_geography.csv"
DEFAULT_ARTIFACT_INDEX = PROJECT_ROOT / "research/assam_river_stage/inference_artifacts/index.json"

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


def recommend_safer_vehicle(
    *,
    next_6h_rain_mm: float,
    next_24h_rain_mm: float,
    peak_hourly_rain_mm: float,
    rp100_center_level: int,
    rp100_nearby_level: int,
    simulated_storm: bool = False,
) -> dict[str, Any]:
    """Recommend a safer evacuation vehicle based on rainfall thresholds and flood rise rate."""
    if (
        simulated_storm
        or peak_hourly_rain_mm >= 25.0
        or next_6h_rain_mm >= 40.0
        or (rp100_center_level >= 2 and next_24h_rain_mm >= 35.0)
    ):
        return {
            "tier": "extreme",
            "recommended_vehicle": "High-clearance 4x4 truck or rescue boat (SDRF/NDRF)",
            "flood_rise_rate": f"Rapid rise (peak {peak_hourly_rain_mm:.1f} mm/h · {next_6h_rain_mm:.1f} mm in 6h)",
            "rain_threshold_note": f"{next_24h_rain_mm:.1f} mm / 24h (extreme threshold ≥ 65 mm/24h or rapid flash surge)",
            "avoid": "Avoid two-wheelers, auto-rickshaws, and low sedans",
            "guidance": "Fast-rising water can stall or sweep small vehicles. Evacuate on foot only along dry elevated paths, or use high-clearance 4x4 / official rescue boat.",
        }

    if (
        peak_hourly_rain_mm >= 12.0
        or next_24h_rain_mm >= 50.0
        or (rp100_nearby_level >= 1 and next_24h_rain_mm >= 20.0)
    ):
        return {
            "tier": "high",
            "recommended_vehicle": "High-clearance SUV, pickup, or public bus (≥ 200 mm clearance)",
            "flood_rise_rate": f"Moderate-to-fast rise (peak {peak_hourly_rain_mm:.1f} mm/h · {next_6h_rain_mm:.1f} mm in 6h)",
            "rain_threshold_note": f"{next_24h_rain_mm:.1f} mm / 24h (heavy rainfall threshold ≥ 50 mm/24h)",
            "avoid": "Avoid scooters, bikes, and low-slung hatchbacks/sedans",
            "guidance": "Expect deep waterlogging in low-lying stretches; prefer elevated main arteries in high-clearance vehicles.",
        }

    if peak_hourly_rain_mm >= 4.0 or next_24h_rain_mm >= 15.0:
        return {
            "tier": "moderate",
            "recommended_vehicle": "Enclosed car or compact SUV",
            "flood_rise_rate": f"Slow waterlogging rise (peak {peak_hourly_rain_mm:.1f} mm/h · {next_6h_rain_mm:.1f} mm in 6h)",
            "rain_threshold_note": f"{next_24h_rain_mm:.1f} mm / 24h (moderate rain threshold ≥ 15 mm/24h)",
            "avoid": "Avoid two-wheelers on slick or pooling roads and submerged underpasses",
            "guidance": "Use an enclosed four-wheeler along arterial roads and avoid low underpasses.",
        }

    return {
        "tier": "low",
        "recommended_vehicle": "Walking (< 1.2 km), car, or two-wheeler",
        "flood_rise_rate": f"Stable / low rise rate (peak {peak_hourly_rain_mm:.1f} mm/h)",
        "rain_threshold_note": f"{next_24h_rain_mm:.1f} mm / 24h (below heavy-rain threshold)",
        "avoid": "Still avoid entering mapped red river-bank cells if river stage is elevated",
        "guidance": "Roads are currently dry; standard travel or walking to nearby shelters is feasible.",
    }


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


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(min(1.0, math.sqrt(a)))


class HistoricalTrainingBaseline:
    """Loads verified historical Assam archive statistics and trained model metadata."""

    def __init__(
        self,
        dataset_path: Path = DEFAULT_DATASET_PATH,
        registry_path: Path = DEFAULT_REGISTRY_PATH,
        artifact_index_path: Path = DEFAULT_ARTIFACT_INDEX,
    ) -> None:
        self.dataset_path = Path(dataset_path)
        self.registry_path = Path(registry_path)
        self.artifact_index_path = Path(artifact_index_path)
        self._summary: dict[str, Any] | None = None
        self._station_stats: list[dict[str, Any]] = []

    def _ensure_loaded(self) -> None:
        if self._summary is not None:
            return
        dataset_exists = self.dataset_path.is_file()
        artifact_exists = self.artifact_index_path.is_file()
        dataset_sha = (
            hashlib.sha256(self.dataset_path.read_bytes()).hexdigest()
            if dataset_exists
            else None
        )
        artifact_index: dict[str, Any] = {}
        if artifact_exists:
            artifact_index = json.loads(self.artifact_index_path.read_text(encoding="utf-8"))
        models = artifact_index.get("models") or []
        sha_verified = bool(
            dataset_sha
            and artifact_index.get("dataset_sha256")
            and dataset_sha == artifact_index.get("dataset_sha256")
        )

        # Aggregate historical warning/danger frequencies per station from the training CSV
        counts: dict[str, dict[str, int]] = {}
        total_rows = 0
        min_date: str | None = None
        max_date: str | None = None
        if dataset_exists:
            with self.dataset_path.open(encoding="utf-8-sig", newline="") as stream:
                for row in csv.DictReader(stream):
                    total_rows += 1
                    d = (row.get("date") or "").strip()
                    if d:
                        if min_date is None or d < min_date:
                            min_date = d
                        if max_date is None or d > max_date:
                            max_date = d
                    code = (row.get("stationCode") or "").strip()
                    if not code:
                        continue
                    bucket = counts.setdefault(code, {"rows": 0, "warn_days": 0, "danger_days": 0})
                    bucket["rows"] += 1
                    lmax = _safe_float(row.get("level_max"), float("nan"))
                    warn = _safe_float(row.get("warning_level"), float("nan"))
                    dang = _safe_float(row.get("danger_level"), float("nan"))
                    if math.isfinite(lmax) and math.isfinite(dang) and lmax >= dang:
                        bucket["danger_days"] += 1
                        bucket["warn_days"] += 1
                    elif math.isfinite(lmax) and math.isfinite(warn) and lmax >= warn:
                        bucket["warn_days"] += 1

        station_stats: list[dict[str, Any]] = []
        if self.registry_path.is_file():
            with self.registry_path.open(encoding="utf-8-sig", newline="") as stream:
                for row in csv.DictReader(stream):
                    if row.get("coordinate_verification_status") != "cross_checked_plausible":
                        continue
                    lat = _safe_float(row.get("latitude"), float("nan"))
                    lon = _safe_float(row.get("longitude"), float("nan"))
                    code = (row.get("station_code") or "").strip()
                    if not (math.isfinite(lat) and math.isfinite(lon) and code):
                        continue
                    st = counts.get(code, {"rows": 0, "warn_days": 0, "danger_days": 0})
                    n = st["rows"]
                    station_stats.append(
                        {
                            "station_code": code,
                            "station_name": row.get("station_name") or code,
                            "lat": lat,
                            "lon": lon,
                            "archived_days": n,
                            "historical_warning_days": st["warn_days"],
                            "historical_danger_days": st["danger_days"],
                            "warning_rate_pct": round((100.0 * st["warn_days"] / n), 2) if n else 0.0,
                            "danger_rate_pct": round((100.0 * st["danger_days"] / n), 2) if n else 0.0,
                        }
                    )

        best_val_f1 = max(
            (_safe_float(m.get("validation_f1"), 0.0) for m in models),
            default=0.0,
        )
        self._station_stats = station_stats
        self._summary = {
            "trained_on_historical_data": bool(dataset_exists and len(models) > 0),
            "dataset_sha256_verified": sha_verified,
            "historical_rows": total_rows,
            "historical_stations": len(counts),
            "date_range": f"{min_date} to {max_date}" if min_date and max_date else None,
            "trained_models_count": len(models),
            "model_type": artifact_index.get("model_type"),
            "best_validation_f1": round(best_val_f1, 4) if best_val_f1 else None,
        }

    def context_for(self, lat: float, lon: float, max_km: float = 60.0) -> dict[str, Any]:
        self._ensure_loaded()
        base = dict(self._summary or {})
        nearest: dict[str, Any] | None = None
        best_dist = float("inf")
        for st in self._station_stats:
            d_km = _haversine_km(lat, lon, st["lat"], st["lon"])
            if d_km < best_dist:
                best_dist = d_km
                nearest = st
        if nearest and best_dist <= max_km:
            base["nearest_historical_station"] = {
                "station_code": nearest["station_code"],
                "station_name": nearest["station_name"],
                "distance_km": round(best_dist, 1),
                "archived_days": nearest["archived_days"],
                "historical_warning_days": nearest["historical_warning_days"],
                "historical_danger_days": nearest["historical_danger_days"],
                "warning_rate_pct": nearest["warning_rate_pct"],
                "danger_rate_pct": nearest["danger_rate_pct"],
            }
        else:
            base["nearest_historical_station"] = None
        return base


class LiveWeatherService:
    def __init__(
        self,
        hazard_repo: FloodHazardRepository,
        cache_ttl_s: float = 300.0,
        historical_baseline: HistoricalTrainingBaseline | None = None,
    ) -> None:
        self.hazard_repo = hazard_repo
        self.cache_ttl_s = cache_ttl_s
        self.historical_baseline = historical_baseline or HistoricalTrainingBaseline()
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
        historical_model = self.historical_baseline.context_for(lat, lon)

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
            vehicle_advisory = recommend_safer_vehicle(
                next_6h_rain_mm=next_6h,
                next_24h_rain_mm=next_24h,
                peak_hourly_rain_mm=peak_hr,
                rp100_center_level=center_h,
                rp100_nearby_level=nearby_h,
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
                "historical_model": historical_model,
                "vehicle_advisory": vehicle_advisory,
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
                "historical_model": historical_model,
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
        vehicle_advisory = recommend_safer_vehicle(
            next_6h_rain_mm=next_6h,
            next_24h_rain_mm=next_24h,
            peak_hourly_rain_mm=peak_hr,
            rp100_center_level=center_h,
            rp100_nearby_level=nearby_h,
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
            "historical_model": historical_model,
            "vehicle_advisory": vehicle_advisory,
            **assessment,
            "guidelines": EVACUATION_GUIDELINES,
            "source": "Open-Meteo live weather broadcast (ECMWF/GFS) + JRC CEMS-GloFAS RP100",
            "disclaimer": "Demo weather-assisted guidance, not an official IMD/NDMA/CWC warning. No live river-gauge feed is connected.",
        }
