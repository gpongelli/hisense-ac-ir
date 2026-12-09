"""Tests for the pure Hisense AC state model."""

import pytest

from hisense_ac_ir.hisense_ac import HisenseACFan, HisenseACMode
from hisense_ac_ir.state import HisenseAcState


@pytest.mark.parametrize(
    ("initial", "flag", "value", "expected", "changed"),
    [
        ({"super_mode": True}, "eco", True, {"super_mode": True, "eco": False}, False),
        ({"eco": True}, "super_mode", True, {"eco": True, "super_mode": False}, False),
        (
            {"super_mode": True},
            "sleep",
            True,
            {"super_mode": False, "sleep": True, "quiet": False},
            True,
        ),
        (
            {"eco": True},
            "sleep",
            True,
            {"eco": False, "sleep": True, "quiet": False},
            True,
        ),
        (
            {"sleep": True},
            "super_mode",
            True,
            {"sleep": False, "quiet": False, "super_mode": True},
            True,
        ),
        (
            {"sleep": True},
            "eco",
            True,
            {"sleep": False, "quiet": False, "eco": True},
            True,
        ),
        (
            {"super_mode": True},
            "quiet",
            True,
            {"super_mode": False, "quiet": True, "sleep": False},
            True,
        ),
        (
            {"eco": True},
            "quiet",
            True,
            {"eco": False, "quiet": True, "sleep": False},
            True,
        ),
        (
            {"quiet": True},
            "super_mode",
            True,
            {"quiet": False, "sleep": False, "super_mode": True},
            True,
        ),
        (
            {"quiet": True},
            "eco",
            True,
            {"quiet": False, "sleep": False, "eco": True},
            True,
        ),
        (
            {"quiet": True, "sleep": True},
            "super_mode",
            True,
            {"quiet": False, "sleep": False, "super_mode": True},
            True,
        ),
        (
            {"quiet": True, "sleep": True},
            "eco",
            True,
            {"quiet": False, "sleep": False, "eco": True},
            True,
        ),
        ({"sleep": True}, "quiet", True, {"sleep": True, "quiet": True}, True),
        ({"quiet": True}, "sleep", True, {"sleep": True, "quiet": True}, True),
        ({"super_mode": True}, "hi", True, {"super_mode": True, "hi": True}, True),
        ({"hi": True}, "super_mode", True, {"hi": True, "super_mode": True}, True),
        ({"quiet": True}, "quiet", False, {"quiet": False}, True),
        ({}, "quiet", False, {"quiet": False}, False),
        ({"hi": True}, "hi", True, {"hi": True}, False),
    ],
)
def test_set_flag_transitions(
    initial: dict[str, bool],
    flag: str,
    value: bool,
    expected: dict[str, bool],
    changed: bool,
) -> None:
    state = HisenseAcState(**initial)
    assert state.set_flag(flag, value) is changed
    for attribute, expected_value in expected.items():
        assert getattr(state, attribute) is expected_value


def test_invalid_combinations_are_normalized() -> None:
    state = HisenseAcState(super_mode=True, eco=True, quiet=True, sleep=True)
    assert state.super_mode is True
    assert state.eco is False
    assert state.quiet is False
    assert state.sleep is False

    state = HisenseAcState(eco=True, quiet=True, sleep=True)
    assert state.eco is True
    assert state.quiet is False
    assert state.sleep is False


def test_quiet_and_sleep_can_coexist() -> None:
    state = HisenseAcState(quiet=True, sleep=True)
    assert state.quiet is True
    assert state.sleep is True


def test_eco_forces_fan1() -> None:
    state = HisenseAcState(eco=True, fan=HisenseACFan.FAN_3)
    assert state.effective().fan is HisenseACFan.FAN_1


def test_quiet_forces_fan1() -> None:
    state = HisenseAcState(quiet=True, fan=HisenseACFan.FAN_3)
    assert state.effective().fan is HisenseACFan.FAN_1


def test_set_fan_clears_quiet_sleep_and_keeps_hi() -> None:
    state = HisenseAcState(quiet=True, sleep=True, hi=True)
    state.set_fan(HisenseACFan.FAN_4)
    assert state.fan is HisenseACFan.FAN_4
    assert state.quiet is False
    assert state.sleep is False
    assert state.hi is True

    state = HisenseAcState(eco=True, hi=True)
    state.set_fan(HisenseACFan.FAN_4)
    assert state.eco is False
    assert state.hi is True

    state = HisenseAcState(super_mode=True, hi=True)
    state.set_fan(HisenseACFan.FAN_4)
    assert state.super_mode is False
    assert state.hi is True


def test_unknown_flag_raises() -> None:
    with pytest.raises(ValueError):
        HisenseAcState().set_flag("nope", True)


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
    )
    assert HisenseAcState.from_dict(state.to_dict()) == state


def test_from_dict_ignores_legacy_swing_fields() -> None:
    data = HisenseAcState(power=True).to_dict()
    data["swing_vertical"] = True
    data["swing_horizontal"] = True
    assert HisenseAcState.from_dict(data) == HisenseAcState(power=True)
