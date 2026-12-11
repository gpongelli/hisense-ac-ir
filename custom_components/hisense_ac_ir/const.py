"""Constants and Home Assistant mappings for the Hisense AC integration."""

from homeassistant.components.climate.const import (
    FAN_AUTO,
    FAN_HIGH,
    FAN_LOW,
    FAN_MEDIUM,
    HVACMode,
)

from .hisense_ac import HisenseACFan, HisenseACKey, HisenseACMode

DOMAIN = "hisense_ac_ir"
CONF_INFRARED_ENTITY_ID = "infrared_entity_id"
CONF_TEMPERATURE_SENSOR_ENTITY_ID = "temperature_sensor_entity_id"
CONF_HUMIDITY_SENSOR_ENTITY_ID = "humidity_sensor_entity_id"
DEVICE_NAME = "Hisense AC"
DEVICE_MANUFACTURER = "Hisense"
DEVICE_MODEL = "RCH-RZY1-0"

FAN_MEDIUM_LOW = "medium_low"
FAN_MEDIUM_HIGH = "medium_high"

HA_TO_MODE = {
    HVACMode.HEAT: HisenseACMode.HEAT,
    HVACMode.COOL: HisenseACMode.COOL,
    HVACMode.DRY: HisenseACMode.DRY,
    HVACMode.FAN_ONLY: HisenseACMode.FAN,
}
MODE_TO_HA = {value: key for key, value in HA_TO_MODE.items()}

HA_TO_FAN = {
    FAN_AUTO: HisenseACFan.AUTO,
    FAN_LOW: HisenseACFan.FAN_1,
    FAN_MEDIUM_LOW: HisenseACFan.FAN_2,
    FAN_MEDIUM: HisenseACFan.FAN_3,
    FAN_MEDIUM_HIGH: HisenseACFan.FAN_4,
    FAN_HIGH: HisenseACFan.FAN_5,
}
FAN_TO_HA = {value: key for key, value in HA_TO_FAN.items()}

FLAG_TO_KEY = {
    "quiet": HisenseACKey.QUIET,
    "eco": HisenseACKey.ECO,
    "sleep": HisenseACKey.SLEEP,
    "super_mode": HisenseACKey.SUPER,
    "hi": HisenseACKey.HI,
}
