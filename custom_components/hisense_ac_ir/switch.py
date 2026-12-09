"""Function switches for the Hisense AC."""

from dataclasses import dataclass

from homeassistant.components.switch import SwitchEntity, SwitchEntityDescription
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .controller import HisenseAcController
from .entity import HisenseAcBaseEntity

PARALLEL_UPDATES = 1


@dataclass(frozen=True, kw_only=True)
class HisenseAcSwitchDescription(SwitchEntityDescription):
    """Switch description carrying the state flag it controls."""

    flag: str


SWITCHES = (
    HisenseAcSwitchDescription(
        key="quiet",
        translation_key="quiet",
        icon="mdi:volume-off",
        flag="quiet",
    ),
    HisenseAcSwitchDescription(
        key="eco",
        translation_key="eco",
        icon="mdi:leaf",
        flag="eco",
    ),
    HisenseAcSwitchDescription(
        key="sleep",
        translation_key="sleep",
        icon="mdi:power-sleep",
        flag="sleep",
    ),
    HisenseAcSwitchDescription(
        key="super",
        translation_key="super",
        icon="mdi:rocket-launch",
        flag="super_mode",
    ),
    HisenseAcSwitchDescription(
        key="hi",
        translation_key="hi",
        icon="mdi:weather-windy",
        flag="hi",
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the function switches."""
    controller: HisenseAcController = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        HisenseAcSwitch(controller, description) for description in SWITCHES
    )


class HisenseAcSwitch(HisenseAcBaseEntity, SwitchEntity):
    """Switch toggling one Hisense AC function flag."""

    def __init__(
        self,
        controller: HisenseAcController,
        description: HisenseAcSwitchDescription,
    ) -> None:
        super().__init__(controller, description.key)
        self.entity_description = description
        self._attr_translation_key = description.translation_key
        self._attr_icon = description.icon

    @property
    def is_on(self) -> bool:
        """Return the flag value."""
        return bool(getattr(self._controller.state, self.entity_description.flag))

    async def async_turn_on(self, **kwargs) -> None:
        """Enable the flag."""
        await self._controller.async_set_flag(
            self.entity_description.flag, True, self._context
        )
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs) -> None:
        """Disable the flag."""
        await self._controller.async_set_flag(
            self.entity_description.flag, False, self._context
        )
        self.async_write_ha_state()
