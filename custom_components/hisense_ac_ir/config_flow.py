"""Config flow for the Hisense AC IR integration."""

from typing import Any

import voluptuous as vol

from homeassistant.components.infrared import (
    DOMAIN as INFRARED_DOMAIN,
    async_get_emitters,
)
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.selector import EntitySelector, EntitySelectorConfig

from .const import CONF_INFRARED_ENTITY_ID, DOMAIN


class HisenseAcIrConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Hisense AC IR."""

    VERSION = 1

    def _schema(self) -> vol.Schema:
        """Return the infrared emitter selection schema."""
        return vol.Schema(
            {
                vol.Required(CONF_INFRARED_ENTITY_ID): EntitySelector(
                    EntitySelectorConfig(
                        domain=INFRARED_DOMAIN,
                        include_entities=async_get_emitters(self.hass),
                    )
                )
            }
        )

    def _emitter_name(self, entity_id: str) -> str:
        """Return the emitter name, for use in the entry title."""
        if (entry := er.async_get(self.hass).async_get(entity_id)) is None:
            return entity_id
        return entry.name or entry.original_name or entity_id

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle a flow initialized by the user."""
        if not async_get_emitters(self.hass):
            return self.async_abort(reason="no_infrared_emitters")

        if user_input is not None:
            emitter_id = user_input[CONF_INFRARED_ENTITY_ID]
            self._async_abort_entries_match({CONF_INFRARED_ENTITY_ID: emitter_id})
            return self.async_create_entry(
                title=f"Hisense AC via {self._emitter_name(emitter_id)}",
                data=user_input,
            )

        return self.async_show_form(step_id="user", data_schema=self._schema())

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle reconfiguration of the entry."""
        if not async_get_emitters(self.hass):
            return self.async_abort(reason="no_infrared_emitters")

        entry = self._get_reconfigure_entry()

        if user_input is not None:
            emitter_id = user_input[CONF_INFRARED_ENTITY_ID]
            self._async_abort_entries_match({CONF_INFRARED_ENTITY_ID: emitter_id})
            return self.async_update_reload_and_abort(
                entry,
                title=f"Hisense AC via {self._emitter_name(emitter_id)}",
                data={**entry.data, **user_input},
            )

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(self._schema(), entry.data),
        )
