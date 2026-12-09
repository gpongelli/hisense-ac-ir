"""Hisense air conditioner IR command (21-byte, three-block frame).

Reverse engineered from a Hisense remote RCH-RZY1-0 used with a HAXU090AG 
indoor unit.  Every frame carries the complete state of the remote 
(power, mode, temperature, fan, active functions), the code of the key 
that was pressed and the remote's clock.  Only what has been captured
is implemented; see ``Unverified`` below.

Frame layout (bytes are sent LSB first)::

    block 1 (6):  83 06 | F2 | TM | 00 | F5
    block 2 (8):  HH MM | G2 | 00 00 | G5 | 00 | CK2
    block 3 (7):  H0 | KEY | DO | HS | PW | 10 | CK3

    F2  = fan bits | 0x04 (POWER key) | 0x08 (sleep active) | 0x80 (SWING_VERTICAL key)
          | DRY offset flags: 0x10 (one step), 0x20 (two or more), 0x40 (negative)
    TM  = (temperature - 16) << 4 | mode; for DRY it is always 0x73 (23 °C)
    F5  = 0x90 when SUPER is active

    HH  = 0x80 | hour        MM = minute        (remote's clock)
    G2  = 0x40 (SWING_VERTICAL key) or 0x80 (SWING_HORIZONTAL key)
    G5  = 0x40 when Hi is active
    CK2 = XOR of block 1 bytes 2..5 and block 2 bytes 0..6

    H0  = 0x04 quiet active | 0x20 eco active
    DO  = 4 * (|DRY offset| - 2) for |offset| >= 3, otherwise 0
    HS  = 0x40 for the intermediate fan steps (2 and 4)
    PW  = 0x38 unit on, 0x28 unit off
    CK3 = XOR of block 3 bytes 0..5

Verified on the unit: the clock bytes, whether any key can be used to set 
the full state (the remote only ever sends the key that was pressed), 
and combinations of active functions (only QUIET + Hi was captured together; 
the flags are independent bits).  Holding a swing key sends
the same frame as a short press, on release, except SWING_VERTICAL which sends
SWING_VERTICAL_LONG after about 5 seconds.
"""

from enum import IntEnum
from typing import Self, override

from infrared_protocols.commands import Command

HEADER_HIGH = 9400
HEADER_LOW = 4760
BIT_HIGH = 590
ZERO_LOW = 590
ONE_LOW = 1800
BLOCK_GAP = 8400  # low period after the end pulse of block 1 and block 2
FRAME_GAP = 109000  # low period between repeated frames
TOLERANCE = 0.4

BLOCK_SIZES = (6, 8, 7)  # bytes per block
PREFIX = (0x83, 0x06)  # constant first two bytes of block 1
TIME_VALID_FLAG = 0x80  # bit 7 of the hour byte
POWER_ON_BYTE = 0x38  # block 3, byte 4 (bit 4 = unit on)
POWER_OFF_BYTE = 0x28
HALF_STEP = 0x40  # block 3, byte 3: intermediate fan step
CONSTANT_BYTE = 0x10  # block 3, byte 5

MIN_TEMPERATURE = 16
MAX_TEMPERATURE = 31  # 4-bit field; the remote itself stops at 30
FIXED_TEMPERATURE = 23  # value the remote sends in FAN mode
DRY_REFERENCE_TEMPERATURE = 23  # DRY sends 23 in the temperature nibble
DRY_OFFSET_MIN = -7
DRY_OFFSET_MAX = 7


class HisenseACMode(IntEnum):
    """Operating mode (low nibble of block 1, byte 3).

    The remote has no AUTO mode; only the fan speed has an AUTO setting.
    """

    HEAT = 0x0
    COOL = 0x2
    DRY = 0x3  # display shows an offset; the frame keeps 23 and encodes it
    FAN = 0x4  # display shows "--"; temperature is always FIXED_TEMPERATURE


class HisenseACFan(IntEnum):
    """Fan speed; FAN_n is n bars on the remote display (AUTO shows 5 bars)."""

    AUTO = 0
    FAN_1 = 1
    FAN_2 = 2
    FAN_3 = 3
    FAN_4 = 4
    FAN_5 = 5


# fan -> (bits in block 1 byte 2, block 3 byte 3)
FAN_BYTES: dict[HisenseACFan, tuple[int, int]] = {
    HisenseACFan.AUTO: (0, 0),
    HisenseACFan.FAN_1: (3, 0),
    HisenseACFan.FAN_2: (3, HALF_STEP),
    HisenseACFan.FAN_3: (2, 0),
    HisenseACFan.FAN_4: (1, HALF_STEP),
    HisenseACFan.FAN_5: (1, 0),
}


class HisenseACKey(IntEnum):
    """Key that triggered the frame (value = key code in block 3, byte 1).

    Quiet, eco, sleep, super and Hi are state flags in the frame (on and off
    are different frames, sent with the same key).  The swing keys are pure
    toggles: the frame does not carry the swing state.
    """

    POWER = 0x01
    TEMPERATURE = 0x02
    SLEEP = 0x03
    SUPER = 0x04
    MODE = 0x06
    SWING_VERTICAL = 0x07
    SWING_HORIZONTAL = 0x08
    QUIET = 0x0B
    ECO = 0x0C
    FAN_SPEED = 0x11
    HI = 0x24
    SWING_VERTICAL_LONG = 0x3F


def _xor(values: list[int]) -> int:
    result = 0
    for value in values:
        result ^= value
    return result


def _dry_offset_flags(offset: int) -> int:
    """Encode the DRY offset magnitude/sign in block 1 byte 2."""
    magnitude = abs(offset)
    flags = 0
    if magnitude == 1:
        flags |= 0x10
    elif magnitude >= 2:
        flags |= 0x20
    if offset < 0:
        flags |= 0x40
    return flags


def _dry_offset_extra(offset: int) -> int:
    """Encode the part of a DRY offset beyond 2 steps in block 3 byte 2."""
    return (abs(offset) - 2) * 4 if abs(offset) >= 3 else 0


def _decode_dry_offset(flags2: int, extra: int) -> int | None:
    """Decode the DRY offset from block 1 byte 2 and block 3 byte 2."""
    if extra & 0x03 or extra > 0x14:
        return None
    magnitude = (
        (1 if flags2 & 0x10 else 0)
        + (2 if flags2 & 0x20 else 0)
        + (extra >> 2)
    )
    if magnitude > DRY_OFFSET_MAX or (magnitude == 0 and flags2 & 0x40):
        return None
    return -magnitude if flags2 & 0x40 else magnitude


class HisenseACCommand(Command):
    """Hisense AC IR command.

    ``mode``, ``temperature``, ``fan``, ``power`` and the function flags
    describe the state the unit should end up in; ``key`` is the key the
    remote reports as pressed.  The remote forces other settings when some
    functions are switched on, and the caller passes the resulting state:

    - SUPER: HEAT -> 30 °C, fan AUTO; COOL -> 16 °C, FAN_5; DRY and FAN switch
      to COOL 16 °C, FAN_5.  Leaving SUPER restores the previous state.
    - QUIET, ECO and SLEEP: fan FAN_1 (leaving restores the previous fan).
    - DRY: the temperature nibble stays at 23; a -7..+7 offset is encoded in
      block 1 byte 2 and block 3 byte 2.
    """

    key: HisenseACKey
    mode: HisenseACMode
    temperature: int
    fan: HisenseACFan
    power: bool
    quiet: bool
    eco: bool
    sleep: bool
    super_mode: bool
    hi: bool
    hour: int
    minute: int

    def __init__(
        self,
        *,
        key: HisenseACKey,
        mode: HisenseACMode,
        temperature: int,
        fan: HisenseACFan = HisenseACFan.AUTO,
        power: bool = True,
        quiet: bool = False,
        eco: bool = False,
        sleep: bool = False,
        super_mode: bool = False,
        hi: bool = False,
        hour: int,
        minute: int,
        modulation: int = 38000,
        repeat_count: int = 0,
    ) -> None:
        """Initialize the Hisense AC IR command."""
        super().__init__(modulation=modulation, repeat_count=repeat_count)
        if not MIN_TEMPERATURE <= temperature <= MAX_TEMPERATURE:
            raise ValueError(
                f"temperature must be {MIN_TEMPERATURE}-{MAX_TEMPERATURE}, "
                f"got {temperature}"
            )
        if mode is HisenseACMode.DRY and not (
            DRY_REFERENCE_TEMPERATURE + DRY_OFFSET_MIN
            <= temperature
            <= DRY_REFERENCE_TEMPERATURE + DRY_OFFSET_MAX
        ):
            raise ValueError(
                f"DRY temperature must be "
                f"{DRY_REFERENCE_TEMPERATURE + DRY_OFFSET_MIN}-"
                f"{DRY_REFERENCE_TEMPERATURE + DRY_OFFSET_MAX}, got {temperature}"
            )
        if not 0 <= hour <= 23:
            raise ValueError(f"hour must be 0-23, got {hour}")
        if not 0 <= minute <= 59:
            raise ValueError(f"minute must be 0-59, got {minute}")
        self.key = key
        self.mode = mode
        # The remote always sends 23 in FAN; DRY keeps the requested temperature
        # but sends the offset from 23 in separate bits.
        self.temperature = (
            FIXED_TEMPERATURE if mode is HisenseACMode.FAN else temperature
        )
        self.fan = fan
        self.power = power
        self.quiet = quiet
        self.eco = eco
        self.sleep = sleep
        self.super_mode = super_mode
        self.hi = hi
        self.hour = hour
        self.minute = minute

    def _frame_bytes(self) -> list[list[int]]:
        """Build the three data blocks."""
        fan_bits, half_step = FAN_BYTES[self.fan]
        flags2 = fan_bits
        if self.key == HisenseACKey.POWER:
            flags2 |= 0x04
        if self.sleep:
            flags2 |= 0x08
        if self.key == HisenseACKey.SWING_VERTICAL:
            flags2 |= 0x80
        dry_offset = 0
        if self.mode is HisenseACMode.DRY:
            dry_offset = self.temperature - DRY_REFERENCE_TEMPERATURE
            flags2 |= _dry_offset_flags(dry_offset)
        frame_temperature = (
            DRY_REFERENCE_TEMPERATURE
            if self.mode is HisenseACMode.DRY
            else self.temperature
        )
        block1 = [
            *PREFIX,
            flags2,
            ((frame_temperature - MIN_TEMPERATURE) << 4) | int(self.mode),
            0x00,
            0x90 if self.super_mode else 0x00,
        ]
        swing_byte = {
            HisenseACKey.SWING_VERTICAL: 0x40,
            HisenseACKey.SWING_HORIZONTAL: 0x80,
        }.get(self.key, 0x00)
        block2 = [
            TIME_VALID_FLAG | self.hour,
            self.minute,
            swing_byte,
            0,
            0,
            0x40 if self.hi else 0x00,
            0,
        ]
        # Block 2 checksum: XOR of block 1 from byte 2 on and block 2 bytes 0-6.
        block2.append(_xor(block1[2:] + block2))
        block3 = [
            (0x04 if self.quiet else 0) | (0x20 if self.eco else 0),
            int(self.key),
            _dry_offset_extra(dry_offset),
            half_step,
            POWER_ON_BYTE if self.power else POWER_OFF_BYTE,
            CONSTANT_BYTE,
        ]
        # Block 3 checksum: XOR of its first six bytes.
        block3.append(_xor(block3))
        return [block1, block2, block3]

    @override
    def get_raw_timings(self) -> list[int]:
        """Get raw timings for the Hisense AC command.

        Frame layout (microseconds, bytes sent LSB first):
        - Leader: 9400 high, 4760 low
        - Block 1 (6 bytes), end pulse, 8400 low
        - Block 2 (8 bytes), end pulse, 8400 low
        - Block 3 (7 bytes), end pulse
        - Logical '0': 590 high, 590 low; logical '1': 590 high, 1800 low
        """
        frame: list[int] = [HEADER_HIGH, -HEADER_LOW]
        blocks = self._frame_bytes()
        for index, block in enumerate(blocks):
            for byte in block:
                for bit in range(8):
                    frame.append(BIT_HIGH)
                    frame.append(-ONE_LOW if (byte >> bit) & 1 else -ZERO_LOW)
            frame.append(BIT_HIGH)  # end pulse
            if index < len(blocks) - 1:
                frame.append(-BLOCK_GAP)

        timings = list(frame)
        for _ in range(self.repeat_count):
            timings.append(-FRAME_GAP)
            timings.extend(frame)
        return timings

    @classmethod
    def from_raw_timings(cls, timings: list[int]) -> Self | None:
        """Decode raw IR timings into a HisenseACCommand.

        Returns None if the timings do not match a known frame (unknown key,
        mode or fan combination, wrong checksum or malformed timings).  The
        frame is rebuilt from the decoded fields and must match bit for bit, so
        frames with unknown bytes are rejected.
        """
        total_bits = sum(BLOCK_SIZES) * 8
        # leader (2) + bit pairs + one end pulse per block + two block gaps
        expected_len = 2 + 2 * total_bits + len(BLOCK_SIZES) + (len(BLOCK_SIZES) - 1)
        if len(timings) < expected_len:
            return None
        if not cls._is_close(timings[0], HEADER_HIGH) or not cls._is_close(
            -timings[1], HEADER_LOW
        ):
            return None

        index = 2
        blocks: list[list[int]] = []
        for block_index, size in enumerate(BLOCK_SIZES):
            block: list[int] = []
            for _ in range(size):
                byte = 0
                for bit in range(8):
                    value = cls._decode_bit(timings[index], -timings[index + 1])
                    if value is None:
                        return None
                    byte |= value << bit
                    index += 2
                block.append(byte)
            if not cls._is_close(timings[index], BIT_HIGH):
                return None
            index += 1
            if block_index < len(BLOCK_SIZES) - 1:
                if not cls._is_close(-timings[index], BLOCK_GAP):
                    return None
                index += 1
            blocks.append(block)

        block1, block2, block3 = blocks
        if tuple(block1[:2]) != PREFIX:
            return None
        if block2[7] != _xor(block1[2:] + block2[:7]):
            return None
        if block3[6] != _xor(block3[:6]):
            return None

        try:
            key = HisenseACKey(block3[1])
            mode = HisenseACMode(block1[3] & 0x0F)
        except ValueError:
            return None
        fan = next(
            (f for f, bits in FAN_BYTES.items() if bits == (block1[2] & 0x03, block3[3])),
            None,
        )
        hour = block2[0] & 0x7F
        if fan is None or not block2[0] & TIME_VALID_FLAG or hour > 23:
            return None
        if block3[4] not in (POWER_ON_BYTE, POWER_OFF_BYTE) or block2[1] > 59:
            return None

        temperature = (block1[3] >> 4) + MIN_TEMPERATURE
        if mode is HisenseACMode.DRY:
            dry_offset = _decode_dry_offset(block1[2], block3[2])
            if dry_offset is None:
                return None
            temperature = DRY_REFERENCE_TEMPERATURE + dry_offset

        try:
            command = cls(
                key=key,
                mode=mode,
                temperature=temperature,
                fan=fan,
                power=block3[4] == POWER_ON_BYTE,
                quiet=bool(block3[0] & 0x04),
                eco=bool(block3[0] & 0x20),
                sleep=bool(block1[2] & 0x08),
                super_mode=block1[5] == 0x90,
                hi=bool(block2[5] & 0x40),
                hour=hour,
                minute=block2[1],
            )
        except ValueError:
            return None
        # Reject frames with bytes we do not understand: rebuild and compare.
        if command._frame_bytes() != blocks:
            return None
        return command

    @staticmethod
    def _is_close(actual: int, expected: int) -> bool:
        """Check if an actual timing value is within tolerance of the expected value."""
        margin = expected * TOLERANCE
        return expected - margin <= actual <= expected + margin

    @staticmethod
    def _decode_bit(high_us: int, low_us: int) -> int | None:
        """Decode one data bit; returns None if the timings are not valid."""
        if not HisenseACCommand._is_close(high_us, BIT_HIGH):
            return None
        if HisenseACCommand._is_close(low_us, ZERO_LOW):
            return 0
        if HisenseACCommand._is_close(low_us, ONE_LOW):
            return 1
        return None
