"""Pure Hisense AC state model; no Home Assistant dependencies."""

from dataclasses import dataclass
from typing import Self

from .hisense_ac import HisenseACFan, HisenseACMode

MIN_SETPOINT = 16
MAX_SETPOINT = 30

FLAGS = ("quiet", "eco", "sleep", "super_mode", "hi")


def _validate_temperature(temperature: int) -> None:
    if type(temperature) is not int:
        raise ValueError(f"temperature must be an integer, got {temperature!r}")
    if not MIN_SETPOINT <= temperature <= MAX_SETPOINT:
        raise ValueError(
            f"temperature must be {MIN_SETPOINT}-{MAX_SETPOINT}, got {temperature}"
        )


@dataclass
class EffectiveState:
    """State actually sent to the unit, after applying the function flags."""

    mode: HisenseACMode
    temperature: int
    fan: HisenseACFan


@dataclass
class HisenseAcState:
    """State requested by the user, plus the active function flags."""

    power: bool = False
    mode: HisenseACMode = HisenseACMode.COOL
    temperature: int = 24
    fan: HisenseACFan = HisenseACFan.AUTO
    quiet: bool = False
    eco: bool = False
    sleep: bool = False
    super_mode: bool = False
    hi: bool = False
    swing_vertical: bool = False
    swing_horizontal: bool = False

    def __post_init__(self) -> None:
        _validate_temperature(self.temperature)
        # super beats eco; super/eco beat quiet/sleep; quiet+sleep coexist.
        if self.super_mode and self.eco:
            self.eco = False
        if self.super_mode or self.eco:
            self.quiet = False
            self.sleep = False

    def effective(self) -> EffectiveState:
        """Return the state the unit should be in, applying super and quiet rules."""
        mode = self.mode
        temperature = self.temperature
        fan = self.fan
        if self.super_mode:
            if mode is HisenseACMode.HEAT:
                temperature = MAX_SETPOINT
                fan = HisenseACFan.AUTO
            else:
                mode = HisenseACMode.COOL
                temperature = MIN_SETPOINT
                fan = HisenseACFan.FAN_5
        if self.quiet or self.eco or self.sleep:
            fan = HisenseACFan.FAN_1
        return EffectiveState(mode=mode, temperature=temperature, fan=fan)

    def set_mode(self, mode: HisenseACMode) -> None:
        self.mode = mode
        self.super_mode = False

    def set_temperature(self, temperature: int) -> None:
        _validate_temperature(temperature)
        self.temperature = temperature
        self.super_mode = False

    def set_fan(self, fan: HisenseACFan) -> None:
        self.fan = fan
        self.super_mode = False
        self.quiet = False
        self.eco = False
        self.sleep = False

    def set_flag(self, flag: str, value: bool) -> bool:
        """Apply a function flag; return True only when the state changed."""
        if flag not in FLAGS:
            raise ValueError(f"unknown flag: {flag}")
        value = bool(value)
        if getattr(self, flag) == value:
            return False
        if not value:
            setattr(self, flag, False)
            return True
        if flag == "hi":
            self.hi = True
            return True
        if flag == "super_mode":
            if self.eco:
                return False
            self.super_mode = True
            self.quiet = False
            self.sleep = False
            return True
        if flag == "eco":
            if self.super_mode:
                return False
            self.eco = True
            self.quiet = False
            self.sleep = False
            return True
        # quiet/sleep: clear super/eco, keep the other low-noise flag.
        self.super_mode = False
        self.eco = False
        setattr(self, flag, True)
        return True

    def to_dict(self) -> dict[str, object]:
        """Serialize for persistence; enum fields are stored as integers."""
        return {
            "power": self.power,
            "mode": int(self.mode),
            "temperature": self.temperature,
            "fan": int(self.fan),
            "quiet": self.quiet,
            "eco": self.eco,
            "sleep": self.sleep,
            "super_mode": self.super_mode,
            "hi": self.hi,
            "swing_vertical": self.swing_vertical,
            "swing_horizontal": self.swing_horizontal,
        }

    @classmethod
    def from_dict(cls, data: dict[str, object]) -> Self:
        """Rebuild a state from :meth:`to_dict` output."""
        try:
            values = dict(data)
            values["mode"] = HisenseACMode(values["mode"])
            values["fan"] = HisenseACFan(values["fan"])
            values["temperature"] = int(values["temperature"])
            return cls(**values)  # type: ignore[arg-type]
        except KeyError as err:
            raise ValueError(f"missing state field: {err.args[0]}") from err
