"""Base entity shared by the Hisense AC climate and switch platforms."""

from homeassistant.components.infrared import InfraredEmitterConsumerEntity

from .controller import HisenseAcController


class HisenseAcBaseEntity(InfraredEmitterConsumerEntity):
    """Entity tied to a controller, its emitter, and the integration device."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(
        self, controller: HisenseAcController, unique_id_suffix: str
    ) -> None:
        self._controller = controller
        self._infrared_emitter_entity_id = controller.emitter_entity_id
        self._attr_unique_id = f"{controller.entry_id}_{unique_id_suffix}"
        self._attr_device_info = controller.device_info

    async def async_added_to_hass(self) -> None:
        """Subscribe to controller state changes."""
        await super().async_added_to_hass()
        self.async_on_remove(
            self._controller.async_add_listener(self.async_write_ha_state)
        )
