"""Swing buttons for the Hisense AC."""

from dataclasses import dataclass

from homeassistant.components.button import ButtonEntity, ButtonEntityDescription
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .controller import HisenseAcController
from .entity import HisenseAcBaseEntity

PARALLEL_UPDATES = 1


@dataclass(frozen=True, kw_only=True)
class HisenseAcButtonDescription(ButtonEntityDescription):
    """Button description carrying the swing axis it toggles."""

    vertical: bool


BUTTONS = (
    HisenseAcButtonDescription(
        key="swing_vertical",
        translation_key="swing_vertical",
        icon="mdi:arrow-up-down",
        vertical=True,
    ),
    HisenseAcButtonDescription(
        key="swing_horizontal",
        translation_key="swing_horizontal",
        icon="mdi:arrow-left-right",
        vertical=False,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the swing buttons."""
    controller: HisenseAcController = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        HisenseAcSwingButton(controller, description) for description in BUTTONS
    )


class HisenseAcSwingButton(HisenseAcBaseEntity, ButtonEntity):
    """Button sending one swing toggle on press."""

    def __init__(
        self,
        controller: HisenseAcController,
        description: HisenseAcButtonDescription,
    ) -> None:
        super().__init__(controller, description.key)
        self.entity_description = description
        self._attr_translation_key = description.translation_key
        self._attr_icon = description.icon

    async def async_press(self) -> None:
        """Send the swing toggle."""
        await self._controller.async_send_swing(
            self.entity_description.vertical, self._context
        )
