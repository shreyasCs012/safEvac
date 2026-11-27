"""Deterministic demonstration scenarios; these are not weather observations."""

from __future__ import annotations

from weather.models import ScenarioName, WeatherInputError, WeatherScenario


class DummyWeatherProvider:
    _PRESETS = {
        ScenarioName.MODERATE: (10.0, 2.0, 27.0, 75.0),
        ScenarioName.HEAVY: (50.0, 3.0, 28.0, 85.0),
        ScenarioName.EXTREME: (100.0, 3.0, 29.0, 90.0),
    }

    def get_scenario(
        self,
        name: ScenarioName | str,
        *,
        rainfall_rate_mm_hr: float | None = None,
        duration_hours: float | None = None,
        temperature_c: float | None = None,
        relative_humidity_pct: float | None = None,
    ) -> WeatherScenario:
        try:
            scenario_name = ScenarioName(name)
        except ValueError as exc:
            raise WeatherInputError(f"Unknown scenario: {name!r}") from exc

        if scenario_name is ScenarioName.CUSTOM:
            fields = {
                "rainfall_rate_mm_hr": rainfall_rate_mm_hr,
                "duration_hours": duration_hours,
                "temperature_c": temperature_c,
                "relative_humidity_pct": relative_humidity_pct,
            }
            missing = [key for key, value in fields.items() if value is None]
            if missing:
                raise WeatherInputError(f"Custom scenario requires: {', '.join(missing)}")
            values = tuple(float(fields[key]) for key in fields)
        else:
            if any(value is not None for value in (rainfall_rate_mm_hr, duration_hours,
                                                    temperature_c, relative_humidity_pct)):
                raise WeatherInputError("Custom values can only be supplied for the custom scenario")
            values = self._PRESETS[scenario_name]
        return WeatherScenario(scenario_name, *values)
