"""Climate entity for the Hisense AC."""

from typing import Any

from homeassistant.components.climate import ClimateEntity
from homeassistant.components.climate.const import (
    ATTR_HVAC_MODE,
    FAN_AUTO,
    FAN_HIGH,
    FAN_LOW,
    FAN_MEDIUM,
    ClimateEntityFeature,
    HVACMode,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    ATTR_TEMPERATURE,
    ATTR_UNIT_OF_MEASUREMENT,
    UnitOfTemperature,
)
from homeassistant.core import Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.event import async_track_state_change_event

from .const import (
    DOMAIN,
    FAN_MEDIUM_HIGH,
    FAN_MEDIUM_LOW,
    FAN_TO_HA,
    MODE_TO_HA,
)
from .controller import HisenseAcController
from .entity import HisenseAcBaseEntity
from .sensor_reading import parse_humidity, parse_temperature

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the climate entity."""
    controller: HisenseAcController = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([HisenseAcClimate(controller)])


class HisenseAcClimate(HisenseAcBaseEntity, ClimateEntity):
    """Hisense AC climate entity."""

    _attr_name = None
    _attr_translation_key = "hisense_ac"
    _attr_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_target_temperature_step = 1
    _attr_min_temp = 16
    _attr_max_temp = 30
    _attr_assumed_state = True
    _attr_hvac_modes = [
        HVACMode.OFF,
        HVACMode.HEAT,
        HVACMode.COOL,
        HVACMode.DRY,
        HVACMode.FAN_ONLY,
    ]
    _attr_fan_modes = [
        FAN_AUTO,
        FAN_LOW,
        FAN_MEDIUM_LOW,
        FAN_MEDIUM,
        FAN_MEDIUM_HIGH,
        FAN_HIGH,
    ]
    _attr_supported_features = (
        ClimateEntityFeature.TARGET_TEMPERATURE
        | ClimateEntityFeature.FAN_MODE
        | ClimateEntityFeature.TURN_ON
        | ClimateEntityFeature.TURN_OFF
    )

    def __init__(self, controller: HisenseAcController) -> None:
        super().__init__(controller, "climate")

    async def async_added_to_hass(self) -> None:
        """Also refresh when the room sensors change."""
        await super().async_added_to_hass()
        sensor_ids = [
            entity_id
            for entity_id in (
                self._controller.temperature_sensor_entity_id,
                self._controller.humidity_sensor_entity_id,
            )
            if entity_id
        ]
        if sensor_ids:
            self.async_on_remove(
                async_track_state_change_event(
                    self.hass, sensor_ids, self._async_sensor_changed
                )
            )

    @callback
    def _async_sensor_changed(self, event: Event[EventStateChangedData]) -> None:
        """Write the new room readings."""
        self.async_write_ha_state()

    @property
    def current_temperature(self) -> float | None:
        """Return the room temperature from the configured sensor."""
        if (entity_id := self._controller.temperature_sensor_entity_id) is None:
            return None
        if (state := self.hass.states.get(entity_id)) is None:
            return None
        return parse_temperature(
            state.state, state.attributes.get(ATTR_UNIT_OF_MEASUREMENT)
        )

    @property
    def current_humidity(self) -> float | None:
        """Return the room humidity from the configured sensor."""
        if (entity_id := self._controller.humidity_sensor_entity_id) is None:
            return None
        if (state := self.hass.states.get(entity_id)) is None:
            return None
        return parse_humidity(state.state)

    @property
    def hvac_mode(self) -> HVACMode:
        """Return the operating mode, or OFF when the unit is off."""
        if not self._controller.state.power:
            return HVACMode.OFF
        return MODE_TO_HA[self._controller.state.effective().mode]

    @property
    def target_temperature(self) -> float:
        """Return the effective setpoint."""
        return float(self._controller.state.effective().temperature)

    @property
    def fan_mode(self) -> str:
        """Return the effective fan speed."""
        return FAN_TO_HA[self._controller.state.effective().fan]

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        """Change the operating mode."""
        if hvac_mode not in self.hvac_modes:
            raise ServiceValidationError(f"Unsupported HVAC mode: {hvac_mode}")
        if hvac_mode == HVACMode.OFF:
            await self._controller.async_turn_off(self._context)
            return
        await self._controller.async_set_mode(hvac_mode, self._context)

    async def async_set_temperature(self, **kwargs: Any) -> None:
        """Change the setpoint, applying a mode change first when requested."""
        if (hvac_mode := kwargs.get(ATTR_HVAC_MODE)) is not None:
            await self.async_set_hvac_mode(hvac_mode)
        if (temperature := kwargs.get(ATTR_TEMPERATURE)) is None:
            return
        await self._controller.async_set_temperature(temperature, self._context)

    async def async_set_fan_mode(self, fan_mode: str) -> None:
        """Change the fan speed."""
        if fan_mode not in self.fan_modes:
            raise ServiceValidationError(f"Unsupported fan mode: {fan_mode}")
        await self._controller.async_set_fan(fan_mode, self._context)

    async def async_turn_on(self) -> None:
        """Turn the unit on."""
        await self._controller.async_turn_on(self._context)

    async def async_turn_off(self) -> None:
        """Turn the unit off."""
        await self._controller.async_turn_off(self._context)
