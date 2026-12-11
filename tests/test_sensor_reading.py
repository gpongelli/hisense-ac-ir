"""Tests for parsing room sensor states."""

import pytest

from hisense_ac_ir.sensor_reading import parse_humidity, parse_temperature


@pytest.mark.parametrize("state", [None, "unavailable", "unknown", "", "abc"])
def test_unusable_states_return_none(state: str | None) -> None:
    assert parse_temperature(state, "°C") is None
    assert parse_humidity(state) is None


def test_celsius_and_missing_unit_are_returned_as_is() -> None:
    assert parse_temperature("22.6", "°C") == 22.6
    assert parse_temperature("22.6", None) == 22.6


def test_fahrenheit_is_converted_to_celsius() -> None:
    assert parse_temperature("212", "°F") == pytest.approx(100.0)
    assert parse_temperature("32", "°F") == pytest.approx(0.0)


def test_humidity_is_parsed() -> None:
    assert parse_humidity("60.71") == 60.71


@pytest.mark.parametrize("state", ["nan", "inf"])
def test_non_finite_values_return_none(state: str) -> None:
    assert parse_temperature(state, "°C") is None
    assert parse_humidity(state) is None
