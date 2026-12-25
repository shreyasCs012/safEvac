from contextlib import asynccontextmanager
import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.config import Settings, get_settings
from app.database import create_mongo_client, initialize_indexes
from app.health import health_payload
from app.assam import AssamRepository, create_assam_router
from app.simulation_runs import create_simulation_router

logger = logging.getLogger(__name__)


def create_app(
    *,
    settings: Settings | None = None,
    mongo_client: Any | None = None,
    mongo_uri: str | None = None,
    assam_repository: AssamRepository | None = None,
) -> FastAPI:
    resolved_settings = settings or get_settings()
    resolved_uri = mongo_uri if mongo_uri is not None else resolved_settings.mongodb_uri
    owns_client = mongo_client is None and bool(resolved_uri)
    database_configured = bool(resolved_uri) or mongo_client is not None

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        active_client = mongo_client
        app.state.database = None
        app.state.database_status = "unavailable" if database_configured else "not_configured"
        if database_configured:
            try:
                if active_client is None:
                    active_client = create_mongo_client(resolved_uri)
                database = active_client[resolved_settings.mongodb_database]
                app.state.database = database
                database.command("ping")
                initialize_indexes(database)
                app.state.database_status = "connected"
            except Exception as exc:
                logger.warning(
                    "MongoDB initialization failed (%s)", type(exc).__name__
                )
        try:
            yield
        finally:
            if owns_client and active_client is not None:
                active_client.close()

    app = FastAPI(
        title="City Disaster Digital Twin API",
        version="0.1.0",
        lifespan=lifespan,
    )
    app.include_router(create_assam_router(assam_repository or AssamRepository()))
    app.include_router(create_simulation_router())
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            resolved_settings.frontend_origin,
            "http://127.0.0.1:5175",
            "http://localhost:5175",
            "http://127.0.0.1:8501",
            "http://localhost:8501",
            "null",
        ],
        allow_origin_regex=r"^https://[a-zA-Z0-9-]+\.vercel\.app$",
        allow_credentials=True,
        allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization"],
    )

    @app.middleware("http")
    async def private_network_access(request: Request, call_next: Any) -> Any:
        response = await call_next(request)
        if request.headers.get("access-control-request-private-network") == "true":
            response.headers["Access-Control-Allow-Private-Network"] = "true"
        return response

    @app.get("/api/health", tags=["health"])
    def health(request: Request) -> dict[str, str]:
        payload = health_payload(
            database=request.app.state.database,
            configured=database_configured,
        )
        request.app.state.database_status = payload["database"]
        return payload

    return app


app = create_app()
