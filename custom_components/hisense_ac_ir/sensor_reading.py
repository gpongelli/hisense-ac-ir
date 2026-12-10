"""Parse room sensor states into values for the climate entity."""

import math

_FAHRENHEIT = "°F"


def _to_float(state: str | None) -> float | None:
    """Return the numeric value of a sensor state, or None if unusable."""
    if state is None:
        return None
    try:
        value = float(state)
    except ValueError:
        return None
    return value if math.isfinite(value) else None


def parse_temperature(state: str | None, unit: str | None) -> float | None:
    """Return the temperature in Celsius, converting from Fahrenheit if needed."""
    value = _to_float(state)
    if value is None or unit != _FAHRENHEIT:
        return value
    return (value - 32) * 5 / 9


def parse_humidity(state: str | None) -> float | None:
    """Return the relative humidity percentage."""
    return _to_float(state)
