from contextlib import asynccontextmanager
import logging
from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import Settings, get_settings
from app.database import create_mongo_client, initialize_indexes
from app.health import health_payload

logger = logging.getLogger(__name__)


def create_app(
    *,
    settings: Settings | None = None,
    mongo_client: Any | None = None,
    mongo_uri: str | None = None,
) -> FastAPI:
    resolved_settings = settings or get_settings()
    resolved_uri = mongo_uri if mongo_uri is not None else resolved_settings.mongodb_uri
    owns_client = mongo_client is None and bool(resolved_uri)
    client = mongo_client or (
        create_mongo_client(resolved_uri) if resolved_uri else None
    )
    database = (
        client[resolved_settings.mongodb_database] if client is not None else None
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.database = database
        if database is not None:
            try:
                database.command("ping")
                initialize_indexes(database)
            except Exception as exc:
                # Keep the diagnostic useful while avoiding driver messages that can
                # contain connection details or credentials.
                logger.warning(
                    "MongoDB Atlas initialization failed (%s)", type(exc).__name__
                )
        yield
        if owns_client and client is not None:
            client.close()

    app = FastAPI(
        title="City Disaster Digital Twin API",
        version="0.1.0",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[resolved_settings.frontend_origin],
        allow_credentials=True,
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["Content-Type", "Authorization"],
    )

    @app.get("/api/health", tags=["health"])
    def health() -> dict[str, str]:
        return health_payload(database=database, configured=bool(resolved_uri))

    return app


app = create_app()
