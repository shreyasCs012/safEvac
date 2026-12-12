"""Read-only Assam station and retrospective-data API."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import math
from datetime import date, datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Body, HTTPException, Query, Response

from app.evacuation import EvacuationRouter
from app.flood_hazard import FloodHazardRepository
from app.weather import LiveWeatherService

PROJECT_ROOT = Path(__file__).resolve().parents[2]
REGISTRY_PATH = PROJECT_ROOT / "backend/ml/experiments/assam_river_stage/station_geography.csv"
DATASET_PATH = PROJECT_ROOT / "data/historical/raw/New folder/assam_station_day_24h_48h (1).csv"
EXPERIMENT_PATH = PROJECT_ROOT / "research/assam_river_stage/assam_experiment.json"
MODEL_ARTIFACT_DIR = PROJECT_ROOT / "research/assam_river_stage/inference_artifacts"


@lru_cache(maxsize=8)
def _csv_rows(path_string: str, mtime_ns: int) -> tuple[dict[str, str], ...]:
    del mtime_ns
    with Path(path_string).open(encoding="utf-8-sig", newline="") as stream:
        return tuple(dict(row) for row in csv.DictReader(stream))


def _number(raw: Any) -> float | None:
    try:
        value = float(raw)
    except (ValueError, TypeError):
        return None
    return value if math.isfinite(value) else None


@lru_cache(maxsize=8)
def _latest_station_statuses(path_string: str, mtime_ns: int) -> dict[str, str]:
    latest_by_code: dict[str, tuple[str, str]] = {}
    for row in _csv_rows(path_string, mtime_ns):
        code = row.get("stationCode", "").strip()
        obs_date = row.get("date", "")
        if not code or not obs_date:
            continue
        prev = latest_by_code.get(code)
        if prev is not None and prev[0] > obs_date:
            continue
        lmax = _number(row.get("level_max"))
        warn = _number(row.get("warning_level"))
        dang = _number(row.get("danger_level"))
        if lmax is None:
            status = "unknown"
        elif dang is not None and lmax >= dang:
            status = "danger"
        elif warn is not None and lmax >= warn:
            status = "warning"
        else:
            status = "normal"
        latest_by_code[code] = (obs_date, status)
    return {code: pair[1] for code, pair in latest_by_code.items()}


class AssamRepository:
    def __init__(
        self,
        *,
        registry_path: Path = REGISTRY_PATH,
        dataset_path: Path = DATASET_PATH,
        experiment_path: Path = EXPERIMENT_PATH,
        model_artifact_dir: Path = MODEL_ARTIFACT_DIR,
    ) -> None:
        self.registry_path = Path(registry_path)
        self.dataset_path = Path(dataset_path)
        self.experiment_path = Path(experiment_path)
        self.model_artifact_dir = Path(model_artifact_dir)

    @staticmethod
    def _read(path: Path) -> list[dict[str, str]]:
        if not path.is_file():
            return []
        return list(_csv_rows(str(path.resolve()), path.stat().st_mtime_ns))

    def stations(self) -> list[dict[str, Any]]:
        rows = self._read(self.registry_path)
        statuses = (
            _latest_station_statuses(str(self.dataset_path.resolve()), self.dataset_path.stat().st_mtime_ns)
            if self.dataset_path.is_file()
            else {}
        )
        result = []
        for row in rows:
            code = row.get("station_code", "")
            status = row.get("coordinate_verification_status", "unverified")
            verified = status == "cross_checked_plausible"
            result.append({
                "station_code": code,
                "station_name": row.get("station_name", ""),
                "river_name": row.get("river_name") or None,
                "latitude": _number(row.get("latitude")) if verified else None,
                "longitude": _number(row.get("longitude")) if verified else None,
                "coordinate_verification_status": status,
                "coordinate_source": row.get("coordinate_source") or None,
                "coordinate_precision": row.get("coordinate_precision") or None,
                "notes": row.get("notes", ""),
                "mappable": verified and _number(row.get("latitude")) is not None and _number(row.get("longitude")) is not None,
                "latest_status": statuses.get(code, "unknown"),
            })
        return result

    def station(self, station_code: str) -> dict[str, Any] | None:
        return next((row for row in self.stations() if row["station_code"] == station_code), None)

    def history(
        self,
        station_code: str,
        *,
        date_from: date | None = None,
        date_to: date | None = None,
        limit: int = 2000,
    ) -> list[dict[str, Any]]:
        if not self.dataset_path.is_file():
            raise FileNotFoundError("Assam source dataset is not available locally.")
        rows = []
        for row in self._read(self.dataset_path):
            if row.get("stationCode", "").strip() != station_code:
                continue
            try:
                observation_date = date.fromisoformat(row["date"])
            except (ValueError, KeyError):
                continue
            if date_from and observation_date < date_from or date_to and observation_date > date_to:
                continue
            rows.append({
                "date": observation_date.isoformat(),
                "station_code": station_code,
                "station_name": row.get("station", ""),
                "level_mean": _number(row.get("level_mean")),
                "level_max": _number(row.get("level_max")),
                "warning_level": _number(row.get("warning_level")),
                "danger_level": _number(row.get("danger_level")),
                "split": row.get("split", ""),
            })
        rows.sort(key=lambda row: row["date"])
        return rows[-limit:]

    def model_info(self) -> dict[str, Any]:
        if not self.experiment_path.is_file():
            return {"available": False, "reason": "evaluation_artifact_missing"}
        payload = json.loads(self.experiment_path.read_text(encoding="utf-8"))
        artifact_index_path = self.model_artifact_dir / "index.json"
        artifact_index = json.loads(artifact_index_path.read_text(encoding="utf-8")) if artifact_index_path.is_file() else {}
        source_checksum = hashlib.sha256(self.dataset_path.read_bytes()).hexdigest() if self.dataset_path.is_file() else None
        artifacts_match = bool(
            source_checksum
            and artifact_index.get("dataset_sha256") == source_checksum
            and all((self.model_artifact_dir / f"{target}.json").is_file() for target in (
                "target_above_warning_24h", "target_above_danger_24h", "target_above_warning_48h", "target_above_danger_48h"
            ))
        )
        return {
            "available": bool(payload.get("models")),
            "model_type": "median-imputed standardized balanced logistic regression",
            "training_partition": "supplied chronological train partition",
            "validation_partition": "supplied chronological validation partition (decision threshold selection)",
            "test_partition": "supplied chronological test partition",
            "features": payload.get("feature_columns", []),
            "evaluation_metrics": payload.get("models", []),
            "inference_artifacts_available": artifacts_match,
            "dataset_checksum": source_checksum,
            "model_version": "assam-stage-research-v1",
            "target_definition": "same-station daily maximum threshold exceedance on the next or second future calendar date",
            "limitations": [
                "Retrospective Assam experiment only; not an operational forecast.",
                "Source publication time is unknown; exact feature availability at issue time is unverified.",
                "Targets are calendar-day offsets, not guaranteed exact elapsed 24/48-hour forecasts.",
                "No verified river association for stations; no transfer to Chalakudy.",
            ],
        }

    def latest_prediction_status(self, station_code: str) -> dict[str, Any]:
        return {
            "available": False,
            "station_code": station_code,
            "prediction_issue_timestamp": None,
            "input_observation_date": None,
            "prediction_type": "operational",
            "reason": "no_operational_observation_feed",
            "message": "The archive contains historical station-day rows, but no current observation feed is configured.",
        }

    def backtest(
        self, station_code: str, target: str, *, date_from: date | None = None, date_to: date | None = None
    ) -> dict[str, Any]:
        from ml.experiments.assam_river_stage.inference import run_backtest

        return run_backtest(
            self.dataset_path,
            self.model_artifact_dir,
            station_code,
            target,
            date_from=date_from.isoformat() if date_from else None,
            date_to=date_to.isoformat() if date_to else None,
        )

    def station_performance(self, target: str) -> dict[str, Any]:
        from ml.experiments.assam_river_stage.inference import run_station_performance

        return run_station_performance(self.dataset_path, self.model_artifact_dir, target)

    def feature_inventory(self) -> dict[str, Any]:
        from ml.experiments.assam_river_stage.assam_experiment import FEATURE_COLUMNS

        descriptions = {
            "warning_level": ("Warning threshold carried in the source daily row.", "unknown in source data", "source daily dataset"),
            "danger_level": ("Danger threshold carried in the source daily row.", "unknown in source data", "source daily dataset"),
            "level_mean": ("Mean stage for a source daily row.", "unknown in source data", "source daily dataset"),
            "level_max": ("Maximum stage for a source daily row.", "unknown in source data", "source daily dataset"),
            "level_max_lag1": ("Precomputed lagged daily maximum; exact construction is undocumented.", "unknown in source data", "precomputed source feature; availability needs a daily history"),
            "level_max_lag2": ("Precomputed lagged daily maximum; exact construction is undocumented.", "unknown in source data", "precomputed source feature; availability needs a daily history"),
            "level_max_lag3": ("Precomputed lagged daily maximum; exact construction is undocumented.", "unknown in source data", "precomputed source feature; availability needs a daily history"),
            "level_max_lag7": ("Precomputed lagged daily maximum; exact construction is undocumented.", "unknown in source data", "precomputed source feature; availability needs a daily history"),
            "rise_1d": ("Precomputed one-day rise; exact formula is undocumented.", "unknown in source data", "precomputed source feature; formula and daily history required"),
            "margin_to_warning": ("Precomputed margin to warning threshold; exact formula is undocumented.", "unknown in source data", "precomputed source feature; formula and daily aggregation required"),
        }
        return {
            "feature_order": list(FEATURE_COLUMNS),
            "features": [
                {"name": name, "description": descriptions[name][0], "unit": descriptions[name][1], "availability": descriptions[name][2], "position": index + 1}
                for index, name in enumerate(FEATURE_COLUMNS)
            ],
            "model_preprocessing": ["Median imputation", "Missingness indicators for lag1/2/3/7 and rise_1d", "StandardScaler", "Balanced LogisticRegression"],
            "split_policy": "chronological train fit; validation decision-threshold selection; frozen chronological test evaluation",
            "source_semantics": "same-station daily maximum threshold exceedance on the next (D+1) or second future (D+2) calendar date",
            "inference_from_uploaded_observations": "unavailable",
            "inference_unavailable_reason": "The observation CSV contains timestamped point levels, while trained features require daily mean/max and undocumented lag, rise, and margin derivations. Threshold units are also undocumented.",
            "feature_importance": None,
            "feature_importance_note": "No validated feature-importance analysis is available; logistic coefficients are model parameters, not feature importance.",
        }

    def scenario_template(self) -> str:
        return "station_code,observed_at,water_level,water_level_unit,source,quality_flag,rainfall,rainfall_unit,discharge,discharge_unit\n"

    def validate_scenario_csv(self, content: str) -> dict[str, Any]:
        required = ("station_code", "observed_at", "water_level", "water_level_unit", "source", "quality_flag")
        optional_numeric_units = {"rainfall": "rainfall_unit", "discharge": "discharge_unit"}
        try:
            reader = csv.DictReader(io.StringIO(content))
            headers = reader.fieldnames or []
        except csv.Error as exc:
            raise HTTPException(status_code=422, detail=f"Invalid CSV: {exc}") from exc
        normalized = [item.strip() for item in headers]
        if len(set(normalized)) != len(normalized) or any(name not in normalized for name in required):
            missing = [name for name in required if name not in normalized]
            raise HTTPException(status_code=422, detail=f"CSV header must contain unique required columns; missing: {', '.join(missing) or 'duplicate column names'}")
        station_codes = {item["station_code"] for item in self.stations()}
        rows: list[dict[str, Any]] = []
        accepted = 0
        for row_number, raw in enumerate(reader, start=2):
            row = {str(key).strip(): (value or "").strip() for key, value in raw.items() if key is not None}
            errors: list[str] = []
            warnings: list[str] = []
            code = row.get("station_code", "")
            if code not in station_codes:
                errors.append(f"station_code is not present in the exact-code registry: {code or '(blank)'}")
            try:
                observed_at = datetime.fromisoformat(row.get("observed_at", "").replace("Z", "+00:00"))
                if observed_at.tzinfo is None or observed_at.utcoffset() is None:
                    raise ValueError("timezone offset is required")
                normalized_time = observed_at.astimezone(timezone.utc).isoformat()
            except (ValueError, OverflowError):
                normalized_time = None
                errors.append("observed_at must be an ISO-8601 datetime with an explicit timezone offset")
            for column in ("water_level", *optional_numeric_units):
                value = row.get(column, "")
                if column == "water_level" or value:
                    number = _number(value)
                    if number is None:
                        errors.append(f"{column} must be a finite numeric value")
                if column in optional_numeric_units and value and not row.get(optional_numeric_units[column], ""):
                    errors.append(f"{optional_numeric_units[column]} is required when {column} is supplied")
            if not row.get("water_level_unit"):
                errors.append("water_level_unit is required")
            elif row["water_level_unit"].strip().lower() not in {"m", "meter", "meters", "metre", "metres", "cm", "mm", "ft", "foot", "feet"} and not (row["water_level_unit"].strip().lower() == "source_scale_unverified" and row.get("source", "").lower().startswith("synthetic demonstration")):
                errors.append("water_level_unit must be m, cm, mm, or ft (aliases accepted); source_scale_unverified is reserved for labeled synthetic demo rows")
            if not row.get("source"):
                errors.append("source is required")
            for unit_key, value_key, supported in (
                ("rainfall_unit", "rainfall", {"mm", "cm", "m", "in", "inch", "inches"}),
                ("discharge_unit", "discharge", {"m3/s", "m^3/s", "cms", "cfs", "ft3/s", "ft^3/s"}),
            ):
                if row.get(value_key) and row.get(unit_key, "").strip().lower() not in supported:
                    errors.append(f"{unit_key} must use a supported explicit unit when {value_key} is supplied")
            if row.get("quality_flag", "").lower() not in {"good", "suspect", "invalid", "unknown"}:
                errors.append("quality_flag must be good, suspect, invalid, or unknown")
            warnings.append("Threshold units are undocumented; uploaded water levels cannot be compared safely with archived thresholds.")
            warnings.append("This timestamped observation does not supply the saved model's daily and lagged feature vector; model inference was not run.")
            is_stale = bool(normalized_time and (datetime.now(timezone.utc) - observed_at.astimezone(timezone.utc)).total_seconds() > 24 * 3600)
            if is_stale:
                warnings.append("Observation is older than 24 hours relative to validation time; this scenario freshness rule is preliminary.")
            if row.get("quality_flag", "").lower() in {"suspect", "invalid", "unknown"}:
                warnings.append(f"quality_flag={row['quality_flag'].lower()} prevents an observed status assignment.")
            if not errors:
                accepted += 1
            rows.append({
                "row_number": row_number, "station_code": code, "observed_at": normalized_time,
                "water_level": _number(row.get("water_level")), "water_level_unit": row.get("water_level_unit"),
                "source": row.get("source"), "quality_flag": row.get("quality_flag", "").lower(),
                "rainfall": _number(row.get("rainfall")) if row.get("rainfall") else None,
                "rainfall_unit": row.get("rainfall_unit") or None,
                "discharge": _number(row.get("discharge")) if row.get("discharge") else None,
                "discharge_unit": row.get("discharge_unit") or None,
                "status": "invalid" if errors else "unknown", "reason": "; ".join(errors) if errors else "Threshold unit and feature semantics are undocumented.",
                "errors": errors, "warnings": warnings, "record_type": "uploaded observation; unverified source",
                "model_probability": None,
            })
        return {
            "scenario_only": True, "rows": rows, "row_count": len(rows), "accepted_rows": accepted,
            "model_inference": "unavailable", "model_inference_reason": self.feature_inventory()["inference_unavailable_reason"],
            "classification_note": "Uploaded rows remain unknown unless structurally invalid; no unit conversion or threshold comparison is performed.",
        }

    def synthetic_scenario(self, example_name: str) -> dict[str, Any]:
        if example_name not in {"normal", "emergency"}:
            raise HTTPException(status_code=404, detail="Available synthetic scenarios are normal and emergency.")
        code = self.stations()[0]["station_code"] if self.stations() else None
        if code is None:
            raise HTTPException(status_code=503, detail="Station registry is unavailable.")
        if not self.dataset_path.is_file():
            raise HTTPException(status_code=503, detail="Archived threshold context is unavailable.")
        threshold_rows = [r for r in self._read(self.dataset_path) if r.get("stationCode", "").strip() == code]
        threshold_row = max(threshold_rows, key=lambda item: item.get("date", ""), default=None)
        warning = _number(threshold_row.get("warning_level")) if threshold_row else None
        danger = _number(threshold_row.get("danger_level")) if threshold_row else None
        if warning is None or danger is None:
            raise HTTPException(status_code=503, detail="Archived warning/danger thresholds are unavailable.")
        level = warning * 0.5 if example_name == "normal" else danger + max(abs(danger - warning), 1.0)
        status = "danger" if level >= danger else "warning" if level >= warning else "normal"
        now = datetime.now(timezone.utc).isoformat()
        return {
            "scenario_only": True,
            "label": f"Synthetic {example_name} demonstration; not an observation",
            "threshold_reference_date": threshold_row.get("date"),
            "threshold_caveat": "Archived thresholds are used as numeric same-scale examples only; physical units, datum, provenance, and current validity are undocumented.",
            "rows": [{
                "row_number": 1, "station_code": code, "observed_at": now, "water_level": level,
                "water_level_unit": "source_scale_unverified", "source": "synthetic demonstration",
                "quality_flag": "good", "status": status,
                "reason": "Synthetic same-scale comparison against archived threshold values for UI demonstration only.",
                "errors": [], "warnings": ["Not an observation, alert, operational assessment, or ML inference."],
                "record_type": "synthetic scenario", "model_probability": None,
            }],
            "accepted_rows": 1, "row_count": 1, "model_inference": "not_run",
        }

    def synthetic_scenario_csv(self, example_name: str) -> str:
        result = self.synthetic_scenario(example_name)
        row = result["rows"][0]
        output = io.StringIO(newline="")
        fields = ["station_code", "observed_at", "water_level", "water_level_unit", "source", "quality_flag", "rainfall", "rainfall_unit", "discharge", "discharge_unit"]
        writer = csv.DictWriter(output, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerow({
            "station_code": row["station_code"], "observed_at": row["observed_at"],
            "water_level": row["water_level"], "water_level_unit": "source_scale_unverified",
            "source": f"synthetic demonstration - {example_name}; not an observation", "quality_flag": "good",
        })
        return output.getvalue()


def create_assam_router(
    repository: AssamRepository,
    flood_hazard: FloodHazardRepository | None = None,
    evacuation_router: EvacuationRouter | None = None,
) -> APIRouter:
    router = APIRouter(prefix="/api/assam", tags=["assam"])
    hazard_repo = flood_hazard or FloodHazardRepository()
    evac_router = evacuation_router or EvacuationRouter(flood_hazard=hazard_repo)

    @router.get("/stations")
    def list_stations() -> dict[str, Any]:
        stations = []
        for s in repository.stations():
            item = dict(s)
            if item.get("mappable") and item.get("latitude") is not None and item.get("longitude") is not None:
                lat, lon = float(item["latitude"]), float(item["longitude"])
                hmax = hazard_repo.hazard_level_at(lat, lon) or 0
                if hmax < 2:
                    for dlat in (-0.008, 0.0, 0.008):
                        for dlon in (-0.008, 0.0, 0.008):
                            hv = hazard_repo.hazard_level_at(lat + dlat, lon + dlon) or 0
                            if hv > hmax:
                                hmax = hv
                item["rp100_hazard_level"] = hmax
            else:
                item["rp100_hazard_level"] = None
            stations.append(item)
        return {"stations": stations, "count": len(stations), "coordinate_reference": "source latitude/longitude; source datum/CRS is not independently documented"}

    @router.get("/stations/{station_code}")
    def get_station(station_code: str) -> dict[str, Any]:
        station = repository.station(station_code)
        if station is None:
            raise HTTPException(status_code=404, detail="Station code is not present in the Assam registry.")
        return {"station": station}

    @router.get("/stations/{station_code}/history")
    def get_history(
        station_code: str,
        date_from: date | None = Query(default=None),
        date_to: date | None = Query(default=None),
        limit: int = Query(default=2000, ge=1, le=10000),
    ) -> dict[str, Any]:
        station = repository.station(station_code)
        if station is None:
            raise HTTPException(status_code=404, detail="Station code is not present in the Assam registry.")
        if date_from and date_to and date_from > date_to:
            raise HTTPException(status_code=422, detail="date_from must be on or before date_to.")
        try:
            records = repository.history(station_code, date_from=date_from, date_to=date_to, limit=limit)
        except FileNotFoundError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        return {"station": station, "records": records, "count": len(records), "time_basis": "historical source calendar dates"}

    @router.get("/stations/{station_code}/prediction")
    def get_prediction(station_code: str) -> dict[str, Any]:
        if repository.station(station_code) is None:
            raise HTTPException(status_code=404, detail="Station code is not present in the Assam registry.")
        return repository.latest_prediction_status(station_code)

    @router.get("/stations/{station_code}/backtest")
    def get_backtest(
        station_code: str,
        target: str = Query(...),
        date_from: date | None = Query(default=None),
        date_to: date | None = Query(default=None),
    ) -> dict[str, Any]:
        if repository.station(station_code) is None:
            raise HTTPException(status_code=404, detail="Station code is not present in the Assam registry.")
        if date_from and date_to and date_from > date_to:
            raise HTTPException(status_code=422, detail="date_from must be on or before date_to.")
        try:
            return repository.backtest(station_code, target, date_from=date_from, date_to=date_to)
        except FileNotFoundError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @router.get("/model-info")
    def get_model_info() -> dict[str, Any]:
        return repository.model_info()

    @router.get("/models/features")
    def get_model_features() -> dict[str, Any]:
        return repository.feature_inventory()

    @router.get("/scenarios/template")
    def get_scenario_template() -> Any:
        from fastapi.responses import PlainTextResponse
        return PlainTextResponse(repository.scenario_template(), media_type="text/csv", headers={"Content-Disposition": "attachment; filename=assam_scenario_template.csv"})

    @router.get("/scenarios/examples/{example_name}.csv")
    def download_synthetic_scenario(example_name: str) -> Any:
        from fastapi.responses import PlainTextResponse
        if example_name not in {"normal", "emergency"}:
            raise HTTPException(status_code=404, detail="Available synthetic scenarios are normal and emergency.")
        return PlainTextResponse(repository.synthetic_scenario_csv(example_name), media_type="text/csv", headers={"Content-Disposition": f"attachment; filename=assam_{example_name}_synthetic_demo.csv"})

    @router.get("/scenarios/examples/{example_name}")
    def get_synthetic_scenario(example_name: str) -> dict[str, Any]:
        return repository.synthetic_scenario(example_name)

    @router.post("/scenarios/validate")
    def validate_scenario(content: str = Body(..., media_type="text/csv")) -> dict[str, Any]:
        return repository.validate_scenario_csv(content)

    @router.get("/model-performance")
    def get_station_performance(target: str = Query(...)) -> dict[str, Any]:
        try:
            return repository.station_performance(target)
        except FileNotFoundError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @router.get("/boundaries")
    def get_boundaries() -> dict[str, Any]:
        path = PROJECT_ROOT / "data/historical/raw/New folder/Part2_Assam - Copy/Flood_Prediction_Dataset/02_Assam_Brahmaputra/05_Drainage_River_Watersheds/admin_boundary_original/assam_rc_2024-11.geojson"
        if not path.is_file():
            raise HTTPException(status_code=503, detail="Local Assam context geometry is unavailable.")
        payload = json.loads(path.read_text(encoding="utf-8-sig"))
        payload["properties"] = {"source": "supplied archive: assam_rc_2024-11.geojson", "crs": "CRS84", "meaning": "administrative revenue-circle context; not a river network or flood extent"}
        return payload

    @router.get("/flood-hazard")
    def get_flood_hazard() -> dict[str, Any]:
        return hazard_repo.metadata()

    @router.get("/flood-hazard/tiles/{z}/{x}/{y}.png")
    def get_flood_hazard_tile(z: int, x: int, y: int) -> Response:
        meta = hazard_repo.metadata()
        if not meta.get("available"):
            raise HTTPException(status_code=503, detail=meta.get("message", "Flood hazard layer is unavailable."))
        png = hazard_repo.render_tile(z, x, y)
        return Response(content=png, media_type="image/png", headers={"Cache-Control": "public, max-age=3600"})

    @router.get("/evacuation/shelters")
    def get_evacuation_shelters(
        lat: float = Query(default=26.1903, ge=-85.0, le=85.0),
        lon: float = Query(default=91.745, ge=-180.0, le=180.0),
        limit: int = Query(default=80, ge=1, le=200),
    ) -> dict[str, Any]:
        shelters = evac_router.shelters_near(lat, lon, limit=limit)
        return {
            "shelters": shelters,
            "count": len(shelters),
            "label": "demo, not official evacuation guidance",
            "attribution": "OpenStreetMap POIs via OpenFreeMap (ODbL)",
        }

    @router.get("/evacuation/route")
    def get_evacuation_route(
        lat: float = Query(..., ge=-85.0, le=85.0),
        lon: float = Query(..., ge=-180.0, le=180.0),
        max_routes: int = Query(default=3, ge=1, le=5),
    ) -> dict[str, Any]:
        return evac_router.route_to_shelter(lat, lon, max_routes=max_routes)

    weather_service = LiveWeatherService(hazard_repo=hazard_repo)

    @router.get("/weather")
    def get_live_weather_advisory(
        lat: float = Query(..., ge=-85.0, le=85.0),
        lon: float = Query(..., ge=-180.0, le=180.0),
        simulate_storm: bool = Query(default=False),
    ) -> dict[str, Any]:
        return weather_service.get_weather_advisory(lat, lon, simulate_storm=simulate_storm)

    @router.get("/danger-zones")
    def get_india_danger_zones() -> dict[str, Any]:
        zones = [
            {"id": "assam-guwahati", "name": "Guwahati (Brahmaputra)", "state": "Assam", "basin": "Brahmaputra", "lat": 26.1903, "lon": 91.7450, "has_local_gauge_archive": True, "station_code": "001-MBDGHY"},
            {"id": "assam-dibrugarh", "name": "Dibrugarh (Upper Brahmaputra)", "state": "Assam", "basin": "Brahmaputra", "lat": 27.4886, "lon": 94.9097, "has_local_gauge_archive": True, "station_code": "010-UBDDIB"},
            {"id": "assam-dhubri", "name": "Dhubri (Lower Brahmaputra)", "state": "Assam", "basin": "Brahmaputra", "lat": 26.0100, "lon": 89.9900, "has_local_gauge_archive": True, "station_code": "005-LBDJPG"},
            {"id": "bihar-patna", "name": "Patna (Ganga–Gandak)", "state": "Bihar", "basin": "Ganga", "lat": 25.6200, "lon": 85.1400, "has_local_gauge_archive": False, "station_code": None},
            {"id": "bihar-supaul", "name": "Supaul (Kosi Embankment)", "state": "Bihar", "basin": "Kosi", "lat": 26.1260, "lon": 86.6050, "has_local_gauge_archive": False, "station_code": None},
            {"id": "kerala-chalakudy", "name": "Chalakudy (Chalakudy River)", "state": "Kerala", "basin": "Chalakudy", "lat": 10.3070, "lon": 76.3340, "has_local_gauge_archive": False, "station_code": None},
            {"id": "kerala-aluva", "name": "Aluva / Kochi (Periyar)", "state": "Kerala", "basin": "Periyar", "lat": 10.1076, "lon": 76.3516, "has_local_gauge_archive": False, "station_code": None},
            {"id": "delhi-yamuna", "name": "Delhi (Yamuna Floodplain)", "state": "Delhi", "basin": "Yamuna", "lat": 28.6626, "lon": 77.2489, "has_local_gauge_archive": False, "station_code": None},
            {"id": "maharashtra-mumbai", "name": "Mumbai (Mithi / Konkan)", "state": "Maharashtra", "basin": "Mithi", "lat": 19.0760, "lon": 72.8777, "has_local_gauge_archive": False, "station_code": None},
            {"id": "wb-kolkata", "name": "Kolkata (Hooghly Delta)", "state": "West Bengal", "basin": "Hooghly", "lat": 22.5726, "lon": 88.3639, "has_local_gauge_archive": False, "station_code": None},
            {"id": "odisha-cuttack", "name": "Cuttack (Mahanadi Delta)", "state": "Odisha", "basin": "Mahanadi", "lat": 20.4625, "lon": 85.8830, "has_local_gauge_archive": False, "station_code": None},
            {"id": "tn-chennai", "name": "Chennai (Adyar–Cooum)", "state": "Tamil Nadu", "basin": "Adyar", "lat": 13.0827, "lon": 80.2707, "has_local_gauge_archive": False, "station_code": None},
            {"id": "uk-haridwar", "name": "Haridwar (Upper Ganga)", "state": "Uttarakhand", "basin": "Ganga", "lat": 29.9457, "lon": 78.1642, "has_local_gauge_archive": False, "station_code": None},
            {"id": "gujarat-surat", "name": "Surat (Tapi Basin)", "state": "Gujarat", "basin": "Tapi", "lat": 21.1702, "lon": 72.8311, "has_local_gauge_archive": False, "station_code": None},
        ]
        for z in zones:
            lat, lon = float(z["lat"]), float(z["lon"])
            center_h = hazard_repo.hazard_level_at(lat, lon)
            hmax = center_h or 0
            if hmax < 2:
                for dlat in (-0.015, -0.008, 0.0, 0.008, 0.015):
                    for dlon in (-0.015, -0.008, 0.0, 0.008, 0.015):
                        hv = hazard_repo.hazard_level_at(lat + dlat, lon + dlon) or 0
                        if hv > hmax:
                            hmax = hv
            z["center_hazard_level"] = center_h
            z["rp100_hazard_level"] = hmax if hmax > 0 else center_h
        return {
            "zones": zones,
            "count": len(zones),
            "note": "JRC CEMS-GloFAS RP100 flood hazard and OpenStreetMap shelter routing cover all zones; historical river-gauge CSV records exist only for Assam stations.",
        }

    return router
