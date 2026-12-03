"""Tests for the pure Hisense AC state model."""

import pytest

from hisense_ac_ir.hisense_ac import HisenseACFan, HisenseACMode
from hisense_ac_ir.state import HisenseAcState


def test_super_heat_forces_30_and_auto() -> None:
    state = HisenseAcState(
        mode=HisenseACMode.HEAT,
        temperature=22,
        fan=HisenseACFan.FAN_3,
        super_mode=True,
    )
    effective = state.effective()
    assert effective.mode is HisenseACMode.HEAT
    assert effective.temperature == 30
    assert effective.fan is HisenseACFan.AUTO


def test_super_cool_forces_16_and_fan5() -> None:
    state = HisenseAcState(
        mode=HisenseACMode.COOL,
        temperature=24,
        fan=HisenseACFan.AUTO,
        super_mode=True,
    )
    effective = state.effective()
    assert effective.mode is HisenseACMode.COOL
    assert effective.temperature == 16
    assert effective.fan is HisenseACFan.FAN_5


def test_super_in_dry_switches_to_cool() -> None:
    state = HisenseAcState(
        mode=HisenseACMode.DRY,
        temperature=24,
        fan=HisenseACFan.AUTO,
        super_mode=True,
    )
    effective = state.effective()
    assert effective.mode is HisenseACMode.COOL
    assert effective.temperature == 16
    assert effective.fan is HisenseACFan.FAN_5


def test_super_in_fan_switches_to_cool() -> None:
    state = HisenseAcState(
        mode=HisenseACMode.FAN,
        temperature=26,
        fan=HisenseACFan.FAN_4,
        super_mode=True,
    )
    effective = state.effective()
    assert effective.mode is HisenseACMode.COOL
    assert effective.temperature == 16
    assert effective.fan is HisenseACFan.FAN_5


def test_turning_super_off_restores_base_state() -> None:
    state = HisenseAcState(
        mode=HisenseACMode.FAN,
        temperature=26,
        fan=HisenseACFan.FAN_4,
        super_mode=True,
    )
    state.set_flag("super_mode", False)
    effective = state.effective()
    assert effective.mode is HisenseACMode.FAN
    assert effective.temperature == 26
    assert effective.fan is HisenseACFan.FAN_4


def test_quiet_forces_fan1_even_with_super() -> None:
    state = HisenseAcState(
        mode=HisenseACMode.COOL,
        temperature=24,
        fan=HisenseACFan.AUTO,
        quiet=True,
        super_mode=True,
    )
    assert state.effective().fan is HisenseACFan.FAN_1


def test_set_fan_clears_forcing_flags() -> None:
    state = HisenseAcState(
        quiet=True,
        eco=True,
        sleep=True,
        super_mode=True,
    )
    state.set_fan(HisenseACFan.FAN_4)
    assert state.fan is HisenseACFan.FAN_4
    assert state.quiet is False
    assert state.eco is False
    assert state.sleep is False
    assert state.super_mode is False


def test_set_mode_and_temperature_clear_super() -> None:
    state = HisenseAcState(super_mode=True)
    state.set_mode(HisenseACMode.HEAT)
    assert state.mode is HisenseACMode.HEAT
    assert state.super_mode is False

    state.super_mode = True
    state.set_temperature(25)
    assert state.temperature == 25
    assert state.super_mode is False


def test_temperature_validation() -> None:
    with pytest.raises(ValueError):
        HisenseAcState(temperature=15)
    with pytest.raises(ValueError):
        HisenseAcState(temperature=31)
    with pytest.raises(ValueError):
        HisenseAcState(temperature=24.5)


def test_from_dict_coerces_float_temperature() -> None:
    data = HisenseAcState(temperature=24).to_dict()
    data["temperature"] = 24.0
    restored = HisenseAcState.from_dict(data)
    assert restored.temperature == 24
    assert type(restored.temperature) is int


def test_dict_round_trip() -> None:
    state = HisenseAcState(
        power=True,
        mode=HisenseACMode.HEAT,
        temperature=28,
        fan=HisenseACFan.FAN_2,
        quiet=True,
        hi=True,
        swing_vertical=True,
    )
    assert HisenseAcState.from_dict(state.to_dict()) == state
