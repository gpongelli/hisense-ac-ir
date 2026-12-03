"""Load the integration package and stub the Home Assistant modules it uses.

Home Assistant is not installed in the test environment: only the modules
imported by ``controller.py`` and ``const.py`` are provided, just enough to
exercise the runtime path.
"""

from collections.abc import Callable
from datetime import datetime
from enum import StrEnum
from pathlib import Path
import sys
import types

INTEGRATION_DIR = (
    Path(__file__).parent.parent / "custom_components" / "hisense_ac_ir"
)
package = types.ModuleType("hisense_ac_ir")
package.__path__ = [str(INTEGRATION_DIR)]
sys.modules["hisense_ac_ir"] = package


class HVACMode(StrEnum):
    """Subset of the Home Assistant HVAC modes used by the integration."""

    OFF = "off"
    HEAT = "heat"
    COOL = "cool"
    DRY = "dry"
    FAN_ONLY = "fan_only"


class ConfigEntry:
    """Minimal config entry: only the fields the controller reads."""

    def __init__(self, entry_id: str = "test_entry", data: dict | None = None) -> None:
        self.entry_id = entry_id
        self.data = data or {}


class HomeAssistant:
    """Placeholder for the Home Assistant instance."""


class Context:
    """Placeholder for a Home Assistant service context."""

    def __init__(self, user_id: str | None = None) -> None:
        self.user_id = user_id


class DeviceInfo(dict):
    """Placeholder for the Home Assistant device info."""

    def __init__(self, **kwargs: object) -> None:
        super().__init__(**kwargs)


def callback(func: Callable[..., object]) -> Callable[..., object]:
    """Identity decorator; Home Assistant only uses it to mark thread safety."""
    return func


CALLBACK_TYPE = Callable[[], None]


class Store:
    """In-memory Store with a save-failure switch."""

    def __init__(self, hass: HomeAssistant, version: int, key: str) -> None:
        self.hass = hass
        self.version = version
        self.key = key
        self.data: dict | None = None
        self.saved: list[dict] = []
        self.fail_save = False

    async def async_load(self) -> dict | None:
        """Return the last saved data, if any."""
        return self.data

    async def async_save(self, data: dict) -> None:
        """Remember the data, or fail when the test asks for it."""
        if self.fail_save:
            raise OSError("store save failed")
        self.data = data
        self.saved.append(data)


_ONE_INSTANT = datetime(2026, 12, 3, 14, 30, 25)


def _install(name: str, **attrs: object) -> types.ModuleType:
    """Register a stub module, linking it to an already-registered parent."""
    module = types.ModuleType(name)
    module.__path__ = []
    for key, value in attrs.items():
        setattr(module, key, value)
    sys.modules[name] = module
    parent_name, _, child = name.rpartition(".")
    if parent := sys.modules.get(parent_name):
        setattr(parent, child, module)
    return module


# Only stdlib dependencies above: the stubs must not import Home Assistant.
_install("homeassistant")
_install("homeassistant.components")
_install("homeassistant.helpers")
_install("homeassistant.util")

infrared = _install("homeassistant.components.infrared", DOMAIN="infrared")
infrared.sent = []
infrared.fail_send = False


async def async_send_command(
    hass: HomeAssistant,
    entity_id: str,
    command: object,
    context: Context | None = None,
) -> None:
    """Record the command, or fail when the test asks for it."""
    if infrared.fail_send:
        raise OSError("IR send failed")
    infrared.sent.append(
        {
            "hass": hass,
            "entity_id": entity_id,
            "command": command,
            "context": context,
        }
    )


infrared.async_send_command = async_send_command

_install("homeassistant.components.climate")
_install(
    "homeassistant.components.climate.const",
    HVACMode=HVACMode,
    FAN_AUTO="auto",
    FAN_LOW="low",
    FAN_MEDIUM="medium",
    FAN_HIGH="high",
)
_install("homeassistant.config_entries", ConfigEntry=ConfigEntry)
_install(
    "homeassistant.core",
    CALLBACK_TYPE=CALLBACK_TYPE,
    Context=Context,
    HomeAssistant=HomeAssistant,
    callback=callback,
)
_install("homeassistant.helpers.device_registry", DeviceInfo=DeviceInfo)
_install("homeassistant.helpers.storage", Store=Store)


def now() -> datetime:
    """Return a fixed instant so frames are deterministic."""
    return _ONE_INSTANT


_install("homeassistant.util.dt", now=now)
