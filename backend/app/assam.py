"""Read-only Assam station and retrospective-data API."""

from __future__ import annotations

import csv
import hashlib
import json
import math
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Query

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
        result = []
        for row in rows:
            status = row.get("coordinate_verification_status", "unverified")
            verified = status == "cross_checked_plausible"
            result.append({
                "station_code": row.get("station_code", ""),
                "station_name": row.get("station_name", ""),
                "river_name": row.get("river_name") or None,
                "latitude": _number(row.get("latitude")) if verified else None,
                "longitude": _number(row.get("longitude")) if verified else None,
                "coordinate_verification_status": status,
                "coordinate_source": row.get("coordinate_source") or None,
                "coordinate_precision": row.get("coordinate_precision") or None,
                "notes": row.get("notes", ""),
                "mappable": verified and _number(row.get("latitude")) is not None and _number(row.get("longitude")) is not None,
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


def create_assam_router(repository: AssamRepository) -> APIRouter:
    router = APIRouter(prefix="/api/assam", tags=["assam"])

    @router.get("/stations")
    def list_stations() -> dict[str, Any]:
        stations = repository.stations()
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

    return router
