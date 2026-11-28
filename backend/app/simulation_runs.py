from datetime import datetime, timezone
from pathlib import PurePosixPath
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from pymongo import DESCENDING
from pymongo.errors import DuplicateKeyError, PyMongoError

from app.database import Database


class SimulationInputs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rainfall_mm_hr: float = Field(ge=0, allow_inf_nan=False)
    rain_duration_minutes: float = Field(ge=0, allow_inf_nan=False)
    simulation_duration_minutes: float = Field(gt=0, allow_inf_nan=False)
    cell_size_m: float = Field(gt=0, allow_inf_nan=False)


class SimulationModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=160)
    version: str = Field(min_length=1, max_length=80)


class SimulationOutputReference(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal[
        "run_metadata",
        "terrain",
        "depth",
        "maximum_depth",
        "flood_extent",
        "risk",
        "animation",
        "qgis_project",
    ]
    path: str = Field(min_length=1, max_length=500)

    @field_validator("path")
    @classmethod
    def validate_relative_output_path(cls, value: str) -> str:
        normalized = value.replace("\\", "/")
        path = PurePosixPath(normalized)
        if (
            path.is_absolute()
            or ":" in normalized
            or ".." in path.parts
            or not path.parts
            or path.parts[0].casefold() != "outputs"
        ):
            raise ValueError("output path must be relative to the project outputs directory")
        return path.as_posix()


class SimulationRunCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    simulation_id: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$")
    run_mode: Literal["synthetic_demo", "hypothetical_simulation"]
    data_kind: Literal["synthetic_scenario"]
    scenario_name: str | None = Field(default=None, max_length=80)
    created_at: datetime
    completed_at: datetime
    inputs: SimulationInputs
    model: SimulationModel
    output_references: list[SimulationOutputReference] = Field(min_length=1, max_length=100)

    @field_validator("created_at", "completed_at")
    @classmethod
    def normalize_utc_timestamp(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("timestamp must include a timezone")
        return value.astimezone(timezone.utc)

    @model_validator(mode="after")
    def completed_after_created(self):
        if self.completed_at < self.created_at:
            raise ValueError("completed_at must be at or after created_at")
        return self


class SimulationRunRepository:
    def __init__(self, collection: Any):
        self.collection = collection

    def create(self, run: SimulationRunCreate) -> dict[str, Any]:
        document = run.model_dump(mode="python")
        self.collection.insert_one(document)
        return self.get(run.simulation_id) or document

    def get(self, simulation_id: str) -> dict[str, Any] | None:
        return self.collection.find_one({"simulation_id": simulation_id}, {"_id": 0})

    def list(self, *, limit: int, offset: int) -> list[dict[str, Any]]:
        cursor = (
            self.collection.find({}, {"_id": 0})
            .sort("created_at", DESCENDING)
            .skip(offset)
            .limit(limit)
        )
        return list(cursor)


def get_database(request: Request) -> Database:
    app = request.app
    database = getattr(app.state, "database", None)
    if database is None:
        raise HTTPException(status_code=503, detail="MongoDB is not available.")
    try:
        database.command("ping")
    except Exception as exc:
        app.state.database_status = "unavailable"
        raise HTTPException(status_code=503, detail="MongoDB is not available.") from exc
    app.state.database_status = "connected"
    return database


def create_simulation_router() -> APIRouter:
    router = APIRouter(prefix="/api/simulations", tags=["simulations"])

    @router.post("", response_model=SimulationRunCreate, status_code=201)
    def create_run(
        run: SimulationRunCreate,
        database: Database = Depends(get_database),
    ) -> dict[str, Any]:
        repository = SimulationRunRepository(database["simulations"])
        try:
            return repository.create(run)
        except DuplicateKeyError as exc:
            raise HTTPException(status_code=409, detail="simulation_id already exists.") from exc
        except PyMongoError as exc:
            raise HTTPException(status_code=503, detail="MongoDB is not available.") from exc

    @router.get("")
    def list_runs(
        limit: int = Query(default=50, ge=1, le=200),
        offset: int = Query(default=0, ge=0, le=1000000),
        database: Database = Depends(get_database),
    ) -> dict[str, Any]:
        try:
            items = SimulationRunRepository(database["simulations"]).list(
                limit=limit, offset=offset
            )
        except PyMongoError as exc:
            raise HTTPException(status_code=503, detail="MongoDB is not available.") from exc
        return {"items": items, "limit": limit, "offset": offset}

    @router.get("/{simulation_id}", response_model=SimulationRunCreate)
    def get_run(
        simulation_id: str,
        database: Database = Depends(get_database),
    ) -> dict[str, Any]:
        try:
            run = SimulationRunRepository(database["simulations"]).get(simulation_id)
        except PyMongoError as exc:
            raise HTTPException(status_code=503, detail="MongoDB is not available.") from exc
        if run is None:
            raise HTTPException(status_code=404, detail="Simulation run was not found.")
        return run

    return router
