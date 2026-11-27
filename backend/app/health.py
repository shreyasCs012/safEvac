from typing import Any


def health_payload(*, database: Any | None, configured: bool) -> dict[str, str]:
    """Return a safe health summary without exposing provider error details."""
    if not configured:
        return {"status": "ok", "database": "not_configured"}

    try:
        if database is None:
            raise ConnectionError("database client is unavailable")
        database.command("ping")
    except Exception:
        return {"status": "degraded", "database": "unavailable"}

    return {"status": "ok", "database": "connected"}
