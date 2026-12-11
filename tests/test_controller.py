"""Tests for the shared controller, using the Home Assistant stubs in conftest."""

import asyncio

import pytest

from homeassistant.components import infrared
from homeassistant.components.climate.const import HVACMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from hisense_ac_ir.const import (
    CONF_HUMIDITY_SENSOR_ENTITY_ID,
    CONF_INFRARED_ENTITY_ID,
    CONF_TEMPERATURE_SENSOR_ENTITY_ID,
)
from hisense_ac_ir.controller import HisenseAcController
from hisense_ac_ir.hisense_ac import HisenseACFan, HisenseACKey, HisenseACMode
from hisense_ac_ir.state import HisenseAcState

EMITTER = "infrared.test_emitter"


def make_controller() -> HisenseAcController:
    """Build a controller with clean IR and storage stubs."""
    infrared.sent.clear()
    infrared.fail_send = False
    entry = ConfigEntry("entry_id", {CONF_INFRARED_ENTITY_ID: EMITTER})
    controller = HisenseAcController(HomeAssistant(), entry)
    controller._store.fail_save = False
    return controller


def test_room_sensors_are_optional() -> None:
    controller = make_controller()
    assert controller.temperature_sensor_entity_id is None
    assert controller.humidity_sensor_entity_id is None

    entry = ConfigEntry(
        "entry_id",
        {
            CONF_INFRARED_ENTITY_ID: EMITTER,
            CONF_TEMPERATURE_SENSOR_ENTITY_ID: "sensor.room_temperature",
            CONF_HUMIDITY_SENSOR_ENTITY_ID: "sensor.room_humidity",
        },
    )
    controller = HisenseAcController(HomeAssistant(), entry)
    assert controller.temperature_sensor_entity_id == "sensor.room_temperature"
    assert controller.humidity_sensor_entity_id == "sensor.room_humidity"


def test_off_updates_do_not_send_and_next_power_carries_them() -> None:
    controller = make_controller()

    asyncio.run(controller.async_set_temperature(26))
    asyncio.run(controller.async_set_fan("high"))
    asyncio.run(controller.async_set_flag("hi", True))

    assert infrared.sent == []
    assert controller.state.temperature == 26
    assert controller.state.fan is HisenseACFan.FAN_5
    assert controller.state.hi is True
    assert controller._store.data is not None
    assert controller._store.data["temperature"] == 26
    assert controller._store.data["hi"] is True

    asyncio.run(controller.async_turn_on())

    assert len(infrared.sent) == 1
    command = infrared.sent[0]["command"]
    assert infrared.sent[0]["entity_id"] == EMITTER
    assert command.key is HisenseACKey.POWER
    assert command.power is True
    assert command.temperature == 26
    assert command.fan is HisenseACFan.FAN_5
    assert command.hi is True
    assert (command.hour, command.minute) == (14, 30)


def test_swing_buttons_always_send_without_persisting_or_notifying() -> None:
    controller = make_controller()
    notified: list[bool] = []
    controller.async_add_listener(lambda: notified.append(True))

    asyncio.run(controller.async_send_swing(True))
    asyncio.run(controller.async_send_swing(True))
    asyncio.run(controller.async_send_swing(False))

    assert [item["command"].key for item in infrared.sent] == [
        HisenseACKey.SWING_VERTICAL,
        HisenseACKey.SWING_VERTICAL,
        HisenseACKey.SWING_HORIZONTAL,
    ]
    assert controller._store.saved == []
    assert notified == []
    assert controller.state == HisenseAcState()


def test_super_plus_eco_is_a_complete_noop() -> None:
    controller = make_controller()
    asyncio.run(controller.async_set_flag("super_mode", True))
    asyncio.run(controller.async_turn_on())
    infrared.sent.clear()
    controller._store.saved.clear()
    controller._store.data = None
    notified: list[bool] = []
    controller.async_add_listener(lambda: notified.append(True))

    asyncio.run(controller.async_set_flag("eco", True))

    assert infrared.sent == []
    assert controller._store.saved == []
    assert controller._store.data is None
    assert notified == []
    assert controller.state.super_mode is True
    assert controller.state.eco is False


def test_quiet_while_super_sends_quiet_and_clears_super() -> None:
    controller = make_controller()
    asyncio.run(controller.async_set_flag("super_mode", True))
    asyncio.run(controller.async_turn_on())
    infrared.sent.clear()

    asyncio.run(controller.async_set_flag("quiet", True))

    command = infrared.sent[-1]["command"]
    assert command.key is HisenseACKey.QUIET
    assert command.super_mode is False
    assert command.quiet is True
    assert controller.state.super_mode is False
    assert controller.state.quiet is True


def test_super_while_quiet_sends_super_and_clears_quiet() -> None:
    controller = make_controller()
    asyncio.run(controller.async_set_flag("quiet", True))
    asyncio.run(controller.async_turn_on())
    infrared.sent.clear()

    asyncio.run(controller.async_set_flag("super_mode", True))

    command = infrared.sent[-1]["command"]
    assert command.key is HisenseACKey.SUPER
    assert command.quiet is False
    assert command.super_mode is True
    assert controller.state.quiet is False
    assert controller.state.super_mode is True


def test_mode_off_and_on_use_expected_keys() -> None:
    controller = make_controller()

    asyncio.run(controller.async_set_mode(HVACMode.HEAT))
    assert infrared.sent[-1]["command"].key is HisenseACKey.MODE
    assert infrared.sent[-1]["command"].power is True
    assert controller.state.power is True
    assert controller.state.mode is HisenseACMode.HEAT

    asyncio.run(controller.async_set_mode(HVACMode.OFF))
    assert infrared.sent[-1]["command"].key is HisenseACKey.POWER
    assert infrared.sent[-1]["command"].power is False
    assert controller.state.power is False


def test_temperature_is_cast_to_int() -> None:
    controller = make_controller()
    asyncio.run(controller.async_turn_on())
    infrared.sent.clear()

    asyncio.run(controller.async_set_temperature(25.9))

    command = infrared.sent[-1]["command"]
    assert command.temperature == 25
    assert type(command.temperature) is int
    assert controller.state.temperature == 25
    assert type(controller.state.temperature) is int


def test_send_failure_leaves_state_unchanged() -> None:
    controller = make_controller()
    infrared.fail_send = True

    with pytest.raises(OSError):
        asyncio.run(controller.async_turn_on())

    assert controller.state.power is False
    assert controller._store.data is None


def test_save_failure_still_updates_state_and_notifies() -> None:
    controller = make_controller()
    notified: list[bool] = []
    controller.async_add_listener(lambda: notified.append(True))
    controller._store.fail_save = True

    asyncio.run(controller.async_turn_on())

    assert controller.state.power is True
    assert notified == [True]
    assert len(infrared.sent) == 1


def test_failing_listener_does_not_block_the_others() -> None:
    controller = make_controller()
    notified: list[bool] = []

    def failing_listener() -> None:
        raise RuntimeError("listener failed")

    controller.async_add_listener(failing_listener)
    controller.async_add_listener(lambda: notified.append(True))

    asyncio.run(controller.async_turn_on())

    assert notified == [True]


def test_dry_temperature_is_sent_with_offset() -> None:
    controller = make_controller()
    asyncio.run(controller.async_set_mode(HVACMode.DRY))
    asyncio.run(controller.async_set_temperature(26))

    command = infrared.sent[-1]["command"]
    assert command.mode is HisenseACMode.DRY
    assert command.temperature == 26
    assert controller.state.temperature == 26
