"""Shared controller: optimistic state, persistence, and IR sending."""

import asyncio
from collections.abc import Callable
from dataclasses import replace
import logging

from homeassistant.components import infrared
from homeassistant.components.climate.const import HVACMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CALLBACK_TYPE, Context, HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import (
    CONF_INFRARED_ENTITY_ID,
    DEVICE_MANUFACTURER,
    DEVICE_MODEL,
    DEVICE_NAME,
    DOMAIN,
    FLAG_TO_KEY,
    HA_TO_FAN,
    HA_TO_MODE,
)
from .hisense_ac import HisenseACCommand, HisenseACKey
from .state import HisenseAcState

_LOGGER = logging.getLogger(__name__)


class HisenseAcController:
    """Single source of truth shared by the climate and switch entities."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self._state = HisenseAcState()
        self._store = Store(hass, 1, f"{DOMAIN}.{entry.entry_id}")
        self._lock = asyncio.Lock()
        self._listeners: set[CALLBACK_TYPE] = set()

    @property
    def entry_id(self) -> str:
        """Return the config entry id."""
        return self.entry.entry_id

    @property
    def emitter_entity_id(self) -> str:
        """Return the configured infrared emitter entity id."""
        return self.entry.data[CONF_INFRARED_ENTITY_ID]

    @property
    def state(self) -> HisenseAcState:
        """Return the current requested state."""
        return self._state

    @property
    def device_info(self) -> DeviceInfo:
        """Return the device info shared by all entities."""
        return DeviceInfo(
            identifiers={(DOMAIN, self.entry.entry_id)},
            name=DEVICE_NAME,
            manufacturer=DEVICE_MANUFACTURER,
            model=DEVICE_MODEL,
        )

    async def async_load(self) -> None:
        """Load persisted state, keeping defaults if it is invalid."""
        data = await self._store.async_load()
        if data is None:
            return
        try:
            self._state = HisenseAcState.from_dict(data)
        except (TypeError, ValueError) as err:
            _LOGGER.warning("Could not restore Hisense AC state: %s", err)

    async def async_save(self) -> None:
        """Persist the current state."""
        async with self._lock:
            await self._store.async_save(self._state.to_dict())

    def async_add_listener(self, update_callback: CALLBACK_TYPE) -> CALLBACK_TYPE:
        """Register a state update callback and return its unsubscriber."""
        self._listeners.add(update_callback)

        @callback
        def remove_listener() -> None:
            self._listeners.discard(update_callback)

        return remove_listener

    def _build_command(
        self, state: HisenseAcState, key: HisenseACKey
    ) -> HisenseACCommand:
        """Build the command for the effective state and the pressed key."""
        effective = state.effective()
        now = dt_util.now()
        return HisenseACCommand(
            key=key,
            mode=effective.mode,
            temperature=effective.temperature,
            fan=effective.fan,
            power=state.power,
            quiet=state.quiet,
            eco=state.eco,
            sleep=state.sleep,
            super_mode=state.super_mode,
            hi=state.hi,
            hour=now.hour,
            minute=now.minute,
        )

    async def _async_apply(
        self,
        mutate: Callable[[HisenseAcState], HisenseAcState | None],
        key: HisenseACKey | None,
        context: Context | None,
        *,
        only_if_powered: bool = False,
    ) -> None:
        """Mutate, send, assign, notify, and save while holding the lock."""
        async with self._lock:
            new_state = mutate(self._state)
            if new_state is None:
                return
            if key is not None and (not only_if_powered or new_state.power):
                # A send failure propagates before the state changes.
                await infrared.async_send_command(
                    self.hass,
                    self.emitter_entity_id,
                    self._build_command(new_state, key),
                    context=context,
                )
            self._state = new_state
            self._notify_listeners()
            try:
                await self._store.async_save(new_state.to_dict())
            except Exception:
                # The unit already changed; keep the state usable for this run.
                _LOGGER.warning("Could not save Hisense AC state", exc_info=True)

    def _notify_listeners(self) -> None:
        for update_callback in list(self._listeners):
            try:
                update_callback()
            except Exception:
                _LOGGER.exception("Error notifying a Hisense AC listener")

    async def async_turn_on(self, context: Context | None = None) -> None:
        """Turn the unit on."""
        await self._async_apply(
            lambda state: replace(state, power=True), HisenseACKey.POWER, context
        )

    async def async_turn_off(self, context: Context | None = None) -> None:
        """Turn the unit off."""
        await self._async_apply(
            lambda state: replace(state, power=False), HisenseACKey.POWER, context
        )

    async def async_set_mode(
        self, mode: HVACMode, context: Context | None = None
    ) -> None:
        """Change the operating mode; any mode but OFF turns the unit on."""
        if mode == HVACMode.OFF:
            await self._async_apply(
                lambda state: replace(state, power=False),
                HisenseACKey.POWER,
                context,
            )
            return

        def mutate(state: HisenseAcState) -> HisenseAcState:
            new_state = replace(state, power=True)
            new_state.set_mode(HA_TO_MODE[mode])
            return new_state

        await self._async_apply(mutate, HisenseACKey.MODE, context)

    async def async_set_temperature(
        self, temperature: float, context: Context | None = None
    ) -> None:
        """Change the setpoint; while off it is only persisted."""

        def mutate(state: HisenseAcState) -> HisenseAcState:
            new_state = replace(state)
            new_state.set_temperature(int(temperature))
            return new_state

        await self._async_apply(
            mutate, HisenseACKey.TEMPERATURE, context, only_if_powered=True
        )

    async def async_set_fan(self, fan: str, context: Context | None = None) -> None:
        """Change the fan speed; while off it is only persisted."""

        def mutate(state: HisenseAcState) -> HisenseAcState:
            new_state = replace(state)
            new_state.set_fan(HA_TO_FAN[fan])
            return new_state

        await self._async_apply(
            mutate, HisenseACKey.FAN_SPEED, context, only_if_powered=True
        )

    async def async_set_flag(
        self, flag: str, value: bool, context: Context | None = None
    ) -> None:
        """Change a function flag; while off it is only persisted."""

        def mutate(state: HisenseAcState) -> HisenseAcState | None:
            new_state = replace(state)
            if not new_state.set_flag(flag, value):
                return None
            return new_state

        await self._async_apply(
            mutate, FLAG_TO_KEY[flag], context, only_if_powered=True
        )

    async def async_send_swing(
        self, vertical: bool, context: Context | None = None
    ) -> None:
        """Send a swing toggle with the current state; never persist or notify."""
        key = (
            HisenseACKey.SWING_VERTICAL
            if vertical
            else HisenseACKey.SWING_HORIZONTAL
        )
        async with self._lock:
            await infrared.async_send_command(
                self.hass,
                self.emitter_entity_id,
                self._build_command(self._state, key),
                context=context,
            )

    async def async_set_swing(
        self, vertical: bool, value: bool, context: Context | None = None
    ) -> None:
        """Send the swing toggle only when the requested value changes."""
        attribute = "swing_vertical" if vertical else "swing_horizontal"

        def mutate(state: HisenseAcState) -> HisenseAcState | None:
            if getattr(state, attribute) == value:
                return None
            new_state = replace(state)
            setattr(new_state, attribute, value)
            return new_state

        key = (
            HisenseACKey.SWING_VERTICAL
            if vertical
            else HisenseACKey.SWING_HORIZONTAL
        )
        await self._async_apply(mutate, key, context)
