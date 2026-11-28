import os
from functools import lru_cache
from pathlib import Path
from dataclasses import dataclass

PROJECT_ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Settings:
    mongodb_uri: str | None = None
    mongodb_database: str = "city_disaster_twin"
    api_host: str = "127.0.0.1"
    api_port: int = 8000
    frontend_origin: str = "http://localhost:5173"


def _dotenv_values(path: Path) -> dict[str, str]:
    if not path.is_file():
        return {}
    values = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        text = line.strip()
        if not text or text.startswith("#"):
            continue
        if text.startswith("export "):
            text = text[7:].lstrip()
        key, separator, value = text.partition("=")
        if not separator:
            continue
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
            value = value[1:-1]
        values[key.strip().upper()] = value
    return values


@lru_cache
def get_settings() -> Settings:
    values = _dotenv_values(PROJECT_ROOT / ".env")
    values.update({key: value for key, value in os.environ.items() if key in {
        "MONGODB_URI", "MONGODB_DATABASE", "API_HOST", "API_PORT", "FRONTEND_ORIGIN"
    }})
    port_text = values.get("API_PORT", "8000")
    try:
        port = int(port_text)
    except ValueError as exc:
        raise ValueError("API_PORT must be an integer.") from exc
    return Settings(
        mongodb_uri=values.get("MONGODB_URI") or None,
        mongodb_database=values.get("MONGODB_DATABASE", "city_disaster_twin"),
        api_host=values.get("API_HOST", "127.0.0.1"),
        api_port=port,
        frontend_origin=values.get("FRONTEND_ORIGIN", "http://localhost:5173"),
    )
