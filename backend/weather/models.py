"""Typed rainfall and climate inputs with explicit provenance."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import math


class ScenarioName(str, Enum):
    MODERATE = "moderate"
    HEAVY = "heavy"
    EXTREME = "extreme"
    CUSTOM = "custom"


class WeatherInputError(ValueError):
    pass


@dataclass(frozen=True)
class WeatherScenario:
    name: ScenarioName
    rainfall_rate_mm_hr: float
    duration_hours: float
    temperature_c: float
    relative_humidity_pct: float
    data_kind: str = "synthetic_scenario"
    provider: str = "DummyWeatherProvider"
    observation_time: None = None

    def __post_init__(self) -> None:
        numeric_values = (
            self.rainfall_rate_mm_hr,
            self.duration_hours,
            self.temperature_c,
            self.relative_humidity_pct,
        )
        if not all(math.isfinite(value) for value in numeric_values):
            raise WeatherInputError("Weather scenario values must be finite numbers")
        if self.data_kind != "synthetic_scenario":
            raise WeatherInputError("Dummy weather values must remain labeled synthetic_scenario")
        if self.rainfall_rate_mm_hr <= 0 or self.duration_hours <= 0:
            raise WeatherInputError("Rainfall rate and duration must be greater than zero")
        if not 0 <= self.relative_humidity_pct <= 100:
            raise WeatherInputError("Relative humidity must be between 0 and 100 percent")
        if not -90 <= self.temperature_c <= 65:
            raise WeatherInputError("Temperature is outside supported physical input bounds")
