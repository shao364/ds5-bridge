"""Sony DualSense (PS5) USB HID wire protocol.

Byte-level spec cross-checked against three independent primary sources:
  * Linux kernel driver  drivers/hid/hid-playstation.c
  * SDL2                src/joystick/hidapi/SDL_hidapi_ps5.c
  * nondebug/dualsense  captured USB report descriptor

Key facts that differ from common belief:
  * Over USB the DualSense exposes exactly ONE HID interface (gamepad,
    usage page 0x0001 / usage 0x0005).  There is no separate "touch"
    interface and no digitizer interface.
  * Touch data is INLINE in the 64 byte input report 0x01 at offsets 33-40.
  * Adaptive triggers are NOT a separate report.  They are 11 byte effect
    blocks embedded in the 48 byte output report 0x02 (R2 at 11..21,
    L2 at 22..32).
"""

from __future__ import annotations

import struct
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

# --------------------------------------------------------------------------
# identity
# --------------------------------------------------------------------------
VID_SONY = 0x054C
PID_DUALSENSE = 0x0CE6
PID_DUALSENSE_EDGE = 0x0DF2

# --------------------------------------------------------------------------
# report ids / sizes
# --------------------------------------------------------------------------
IN_REPORT_USB = 0x01
IN_LEN_USB = 64
OUT_REPORT_USB = 0x02
OUT_LEN_USB = 48

FEAT_CALIBRATION = 0x05
FEAT_CAL_LEN = 41
FEAT_SENSOR_ENABLE = 0x08
FEAT_SENSOR_LEN = 48
FEAT_PAIRING = 0x09
FEAT_PAIR_LEN = 20
FEAT_FIRMWARE = 0x20
FEAT_FW_LEN = 64

# --------------------------------------------------------------------------
# input report 0x01 offsets (absolute, report id included)
# --------------------------------------------------------------------------
OFF_LX, OFF_LY, OFF_RX, OFF_RY = 1, 2, 3, 4
OFF_L2_ANALOG, OFF_R2_ANALOG = 5, 6
OFF_SEQ = 7
OFF_BTN_FACE = 8          # low nibble = hat, high nibble = square/cross/circle/triangle
OFF_BTN_SHOULDER = 9
OFF_BTN_SYS = 10
OFF_GYRO = 16             # 3 x int16
OFF_ACCEL = 22            # 3 x int16
OFF_TIMESTAMP = 28        # uint32, unit 1/3 us
OFF_TOUCH0 = 33
OFF_TOUCH1 = 37
OFF_TRIG_STATUS_R2 = 42
OFF_TRIG_STATUS_L2 = 43
OFF_BATTERY = 53
OFF_STATUS1 = 54

# face buttons live in the high nibble of OFF_BTN_FACE
BTN_SQUARE = 0x10
BTN_CROSS = 0x20
BTN_CIRCLE = 0x40
BTN_TRIANGLE = 0x80

# shoulder / menu row
BTN_L1 = 0x01
BTN_R1 = 0x02
BTN_L2 = 0x04
BTN_R2 = 0x08
BTN_CREATE = 0x10
BTN_OPTIONS = 0x20
BTN_L3 = 0x40
BTN_R3 = 0x80

# system row
BTN_PS = 0x01
BTN_TOUCHPAD = 0x02
BTN_MUTE = 0x04
BTN_FN1 = 0x10          # DualSense Edge
BTN_FN2 = 0x20          # DualSense Edge
BTN_PADDLE_L = 0x40     # DualSense Edge
BTN_PADDLE_R = 0x80     # DualSense Edge

HAT_NEUTRAL = 0x08
HAT_UP = 0x0
HAT_UP_RIGHT = 0x1
HAT_RIGHT = 0x2
HAT_DOWN_RIGHT = 0x3
HAT_DOWN = 0x4
HAT_DOWN_LEFT = 0x5
HAT_LEFT = 0x6
HAT_UP_LEFT = 0x7

HAT_VECTORS = {
    HAT_UP: (0, -1),
    HAT_UP_RIGHT: (1, -1),
    HAT_RIGHT: (1, 0),
    HAT_DOWN_RIGHT: (1, 1),
    HAT_DOWN: (0, 1),
    HAT_DOWN_LEFT: (-1, 1),
    HAT_LEFT: (-1, 0),
    HAT_UP_LEFT: (-1, -1),
}

# --------------------------------------------------------------------------
# output report 0x02 offsets (absolute)
# --------------------------------------------------------------------------
OUT_VALID0 = 1
OUT_VALID1 = 2
OUT_MOTOR_RIGHT = 3      # weak / high frequency actuator
OUT_MOTOR_LEFT = 4       # strong / low frequency actuator
OUT_HP_VOL = 5
OUT_SP_VOL = 6
OUT_MIC_VOL = 7
OUT_AUDIO_CTRL = 8
OUT_MUTE_LED = 9
OUT_POWER_SAVE = 10
OUT_TRIGGER_R2 = 11      # 11 bytes
OUT_TRIGGER_L2 = 22      # 11 bytes
OUT_MOTOR_POWER = 37
OUT_AUDIO_CTRL2 = 38
OUT_VALID2 = 39
OUT_LED_BRIGHTNESS = 42
OUT_PLAYER_LEDS = 43
OUT_LIGHTBAR_R = 44
OUT_LIGHTBAR_G = 45
OUT_LIGHTBAR_B = 46

# valid flag 0
V0_COMPAT_VIBRATION = 0x01
V0_HAPTICS_SELECT = 0x02
V0_RIGHT_TRIGGER = 0x04
V0_LEFT_TRIGGER = 0x08
V0_HP_VOL = 0x10
V0_SP_VOL = 0x20
V0_MIC_VOL = 0x40
V0_AUDIO_CTRL = 0x80

# valid flag 1
V1_MUTE_LED = 0x01
V1_POWER_SAVE = 0x02
V1_LIGHTBAR = 0x04
V1_RELEASE_LEDS = 0x08
V1_PLAYER_LEDS = 0x10
V1_MOTOR_POWER = 0x40
V1_AUDIO_CTRL2 = 0x80

# valid flag 2
V2_LED_BRIGHTNESS = 0x01
V2_LIGHTBAR_SETUP = 0x02
V2_COMPAT_VIBRATION2 = 0x04

# --------------------------------------------------------------------------
# adaptive trigger effect modes (11 byte blocks)
# --------------------------------------------------------------------------
TRIG_OFF = 0x05
TRIG_FEEDBACK = 0x21
TRIG_WEAPON = 0x25
TRIG_VIBRATION = 0x26
TRIG_BOW = 0x22
TRIG_GALLOPING = 0x23
TRIG_MACHINE = 0x27

TRIG_BLOCK_LEN = 11
TRIG_ZONES = 10          # trigger travel is split into 10 zones (0 = released)
TRIG_MAX_STRENGTH = 8    # wire value is strength-1, 3 bits

# --------------------------------------------------------------------------
# misc constants
# --------------------------------------------------------------------------
TOUCHPAD_W = 1920
TOUCHPAD_H = 1080
GYRO_RES_PER_DEG_S = 1024.0
ACC_RES_PER_G = 8192.0

FIRMWARE_RUMBLE_V2 = 0x0224

BUTTON_LABELS = [
    ("cross", BTN_CROSS, OFF_BTN_FACE),
    ("circle", BTN_CIRCLE, OFF_BTN_FACE),
    ("triangle", BTN_TRIANGLE, OFF_BTN_FACE),
    ("square", BTN_SQUARE, OFF_BTN_FACE),
    ("l1", BTN_L1, OFF_BTN_SHOULDER),
    ("r1", BTN_R1, OFF_BTN_SHOULDER),
    ("l2", BTN_L2, OFF_BTN_SHOULDER),
    ("r2", BTN_R2, OFF_BTN_SHOULDER),
    ("create", BTN_CREATE, OFF_BTN_SHOULDER),
    ("options", BTN_OPTIONS, OFF_BTN_SHOULDER),
    ("l3", BTN_L3, OFF_BTN_SHOULDER),
    ("r3", BTN_R3, OFF_BTN_SHOULDER),
    ("ps", BTN_PS, OFF_BTN_SYS),
    ("touchpad", BTN_TOUCHPAD, OFF_BTN_SYS),
    ("mute", BTN_MUTE, OFF_BTN_SYS),
    ("fn1", BTN_FN1, OFF_BTN_SYS),
    ("fn2", BTN_FN2, OFF_BTN_SYS),
    ("paddle_l", BTN_PADDLE_L, OFF_BTN_SYS),
    ("paddle_r", BTN_PADDLE_R, OFF_BTN_SYS),
]


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
def axis8_to_int16(v: int) -> int:
    """0..255 -> -32767..32767 (128 == centre)."""
    v = max(0, min(255, int(v)))
    if v < 128:
        return -((128 - v) * 256)
    return (v - 128) * 256


def axis8_to_unit(v: int) -> float:
    """0..255 -> -1.0..1.0."""
    return (max(0, min(255, int(v))) - 127.5) / 127.5


def _i16(buf: bytes, off: int) -> int:
    return struct.unpack_from("<h", buf, off)[0]


def _u16(buf: bytes, off: int) -> int:
    return struct.unpack_from("<H", buf, off)[0]


def _u32(buf: bytes, off: int) -> int:
    return struct.unpack_from("<I", buf, off)[0]


# --------------------------------------------------------------------------
# input parsing
# --------------------------------------------------------------------------
@dataclass
class TouchPoint:
    active: bool = False
    contact_id: int = 0
    x: int = 0
    y: int = 0

    @property
    def nx(self) -> float:
        return self.x / float(TOUCHPAD_W - 1)

    @property
    def ny(self) -> float:
        return self.y / float(TOUCHPAD_H - 1)


@dataclass
class DualSenseState:
    """Decoded snapshot of input report 0x01."""

    report_id: int = 0
    lx: int = 0
    ly: int = 0
    rx: int = 0
    ry: int = 0
    l2: int = 0
    r2: int = 0
    seq: int = 0
    buttons: int = 0          # packed 16 bit: face<<8 | shoulder<<4 | sys
    hat: int = HAT_NEUTRAL
    gyro: Tuple[int, int, int] = (0, 0, 0)
    accel: Tuple[int, int, int] = (0, 0, 0)
    timestamp: int = 0
    touch0: TouchPoint = field(default_factory=TouchPoint)
    touch1: TouchPoint = field(default_factory=TouchPoint)
    trigger_status_r2: int = 0
    trigger_status_l2: int = 0
    battery_raw: int = 0
    charging: int = 0
    headphone_present: bool = False
    mic_present: bool = False
    mic_muted_hw: bool = False
    usb_link: bool = False

    # -- convenience --------------------------------------------------
    @property
    def button_mask(self) -> int:
        return self.buttons

    def is_pressed(self, name: str) -> bool:
        for label, mask, byte_off in BUTTON_LABELS:
            if label == name:
                return bool(self.buttons & (mask << (8 if byte_off == OFF_BTN_FACE else 4 if byte_off == OFF_BTN_SHOULDER else 0)))
        return False

    @property
    def dpad(self) -> Tuple[int, int]:
        return HAT_VECTORS.get(self.hat, (0, 0))

    @property
    def touch_count(self) -> int:
        return int(self.touch0.active) + int(self.touch1.active)

    @property
    def battery_percent(self) -> int:
        if self.charging == 0x2:      # full
            return 100
        return min(self.battery_raw * 10 + 5, 100)

    @property
    def is_charging(self) -> bool:
        return self.charging in (0x1, 0x2)

    @property
    def trigger_stop_zone(self) -> Tuple[int, int]:
        """(L2, R2) stop zone nibble reported by the firmware."""
        return (self.trigger_status_l2 & 0x0F, self.trigger_status_r2 & 0x0F)

    @property
    def trigger_effect_state(self) -> Tuple[int, int]:
        """(L2, R2) effect state nibble: 0 none, 1 in effect, 2 past stop."""
        return ((self.trigger_status_l2 >> 4) & 0x0F, (self.trigger_status_r2 >> 4) & 0x0F)


def parse_input_report(buf: bytes) -> DualSenseState:
    """Decode a 64 byte USB input report 0x01."""
    if not buf or len(buf) < 55:
        raise ValueError(f"short input report: {len(buf) if buf else 0} bytes")
    if buf[0] != IN_REPORT_USB:
        raise ValueError(f"unexpected report id 0x{buf[0]:02X}")

    face = buf[OFF_BTN_FACE] & 0xF0
    shoulder = buf[OFF_BTN_SHOULDER]
    sysrow = buf[OFF_BTN_SYS]
    buttons = (face << 8) | (shoulder << 4) | sysrow

    st = DualSenseState()
    st.report_id = buf[0]
    st.lx, st.ly = buf[OFF_LX], buf[OFF_LY]
    st.rx, st.ry = buf[OFF_RX], buf[OFF_RY]
    st.l2, st.r2 = buf[OFF_L2_ANALOG], buf[OFF_R2_ANALOG]
    st.seq = buf[OFF_SEQ]
    st.buttons = buttons
    st.hat = buf[OFF_BTN_FACE] & 0x0F
    st.gyro = (_i16(buf, OFF_GYRO), _i16(buf, OFF_GYRO + 2), _i16(buf, OFF_GYRO + 4))
    st.accel = (_i16(buf, OFF_ACCEL), _i16(buf, OFF_ACCEL + 2), _i16(buf, OFF_ACCEL + 4))
    st.timestamp = _u32(buf, OFF_TIMESTAMP)
    st.touch0 = decode_touch(buf[OFF_TOUCH0:OFF_TOUCH0 + 4])
    st.touch1 = decode_touch(buf[OFF_TOUCH1:OFF_TOUCH1 + 4])
    st.trigger_status_r2 = buf[OFF_TRIG_STATUS_R2]
    st.trigger_status_l2 = buf[OFF_TRIG_STATUS_L2]

    st.battery_raw = buf[OFF_BATTERY] & 0x0F
    st.charging = (buf[OFF_BATTERY] >> 4) & 0x0F
    s1 = buf[OFF_STATUS1]
    st.headphone_present = bool(s1 & 0x01)
    st.mic_present = bool(s1 & 0x02)
    st.mic_muted_hw = bool(s1 & 0x04)
    st.usb_link = bool(s1 & 0x08)
    return st


def decode_touch(block: bytes) -> TouchPoint:
    """4 byte touch point: contact byte, x_lo, x_hi|y_lo, y_hi."""
    if len(block) < 4:
        return TouchPoint()
    contact = block[0]
    x = ((block[2] & 0x0F) << 8) | block[1]
    y = (block[3] << 4) | (block[2] >> 4)
    return TouchPoint(active=not (contact & 0x80), contact_id=contact & 0x7F, x=x, y=y)


# --------------------------------------------------------------------------
# adaptive trigger effect encoders
# --------------------------------------------------------------------------
def trigger_off() -> bytes:
    return bytes([TRIG_OFF]) + b"\x00" * (TRIG_BLOCK_LEN - 1)


def _zones_mask(zone_values: List[int]) -> int:
    mask = 0
    for i, v in enumerate(zone_values):
        if v > 0:
            mask |= 1 << i
    return mask


def _zones_field(zone_values: List[int]) -> int:
    field = 0
    for i, v in enumerate(zone_values):
        if v > 0:
            field |= ((v - 1) & 0x07) << (3 * i)
    return field


def trigger_feedback(position: int, strength: int) -> bytes:
    """Uniform resistance from `position` to the end of travel.

    position 0..9 (zone index), strength 1..8.
    """
    if strength <= 0:
        return trigger_off()
    position = max(0, min(TRIG_ZONES - 1, position))
    values = [0] * position + [min(strength, TRIG_MAX_STRENGTH)] * (TRIG_ZONES - position)
    return trigger_curve(values)


def trigger_curve(zone_values: List[int]) -> bytes:
    """Custom multi-zone resistance curve - the DSX / DS4Windows 'Trigger Lab' model.

    `zone_values` holds 10 entries (one per zone of trigger travel), each 0..8.
    0 leaves that zone free, 1..8 is the resistance force.
    """
    values = [max(0, min(TRIG_MAX_STRENGTH, int(v))) for v in zone_values][:TRIG_ZONES]
    while len(values) < TRIG_ZONES:
        values.append(0)
    mask = _zones_mask(values)
    if mask == 0:
        return trigger_off()
    blk = bytearray(TRIG_BLOCK_LEN)
    blk[0] = TRIG_FEEDBACK
    blk[1:3] = (mask & 0xFFFF).to_bytes(2, "little")
    blk[3:7] = (_zones_field(values) & 0xFFFFFFFF).to_bytes(4, "little")
    return bytes(blk)


def trigger_weapon(start: int, end: int, strength: int) -> bytes:
    """Resistance between start and stop zone, then the trigger breaks free."""
    if strength <= 0:
        return trigger_off()
    start = max(0, min(TRIG_ZONES - 2, start))
    end = max(start + 1, min(TRIG_ZONES - 1, end))
    blk = bytearray(TRIG_BLOCK_LEN)
    blk[0] = TRIG_WEAPON
    blk[1:3] = (((1 << start) | (1 << end)) & 0xFFFF).to_bytes(2, "little")
    blk[3] = (min(strength, TRIG_MAX_STRENGTH) - 1) & 0x07
    return bytes(blk)


def trigger_vibration(position: int, amplitude: int, frequency: int) -> bytes:
    """Trigger oscillates from `position` onwards at `frequency` Hz."""
    if amplitude <= 0 or frequency <= 0:
        return trigger_off()
    position = max(0, min(TRIG_ZONES - 1, position))
    values = [0] * position + [min(amplitude, TRIG_MAX_STRENGTH)] * (TRIG_ZONES - position)
    blk = bytearray(TRIG_BLOCK_LEN)
    blk[0] = TRIG_VIBRATION
    blk[1:3] = (_zones_mask(values) & 0xFFFF).to_bytes(2, "little")
    blk[3:7] = (_zones_field(values) & 0xFFFFFFFF).to_bytes(4, "little")
    blk[9] = min(255, int(frequency))
    return bytes(blk)


def trigger_bow(start: int, end: int, strength: int, snap: int) -> bytes:
    """Bow style: constant pull with a strong snap back at the stop."""
    if strength <= 0:
        return trigger_off()
    start = max(0, min(TRIG_ZONES - 2, start))
    end = max(start + 1, min(TRIG_ZONES - 1, end))
    blk = bytearray(TRIG_BLOCK_LEN)
    blk[0] = TRIG_BOW
    blk[1:3] = (((1 << start) | (1 << end)) & 0xFFFF).to_bytes(2, "little")
    blk[3] = ((min(strength, 8) - 1) & 0x07) | (((min(snap, 8) - 1) & 0x07) << 3)
    return bytes(blk)


def trigger_machine(start: int, end: int, amp_a: int, amp_b: int, frequency: int, period: int) -> bytes:
    """Alternating two amplitudes, e.g. a machine gun."""
    if amp_a <= 0 or frequency <= 0:
        return trigger_off()
    start = max(0, min(TRIG_ZONES - 2, start))
    end = max(start + 1, min(TRIG_ZONES - 1, end))
    blk = bytearray(TRIG_BLOCK_LEN)
    blk[0] = TRIG_MACHINE
    blk[1:3] = (((1 << start) | (1 << end)) & 0xFFFF).to_bytes(2, "little")
    blk[3] = (amp_a & 0x07) | ((amp_b & 0x07) << 3)
    blk[4] = min(255, int(frequency))
    blk[5] = min(255, int(period))
    return bytes(blk)


def trigger_galloping(start: int, end: int, foot_a: int, foot_b: int, frequency: int) -> bytes:
    """Two beat rhythm."""
    if foot_a <= 0 or frequency <= 0:
        return trigger_off()
    start = max(0, min(TRIG_ZONES - 2, start))
    end = max(start + 1, min(TRIG_ZONES - 1, end))
    blk = bytearray(TRIG_BLOCK_LEN)
    blk[0] = TRIG_GALLOPING
    blk[1:3] = (((1 << start) | (1 << end)) & 0xFFFF).to_bytes(2, "little")
    blk[3] = (foot_b & 0x07) | ((foot_a & 0x07) << 3)
    blk[4] = min(255, int(frequency))
    return bytes(blk)


def trigger_slope(start: int, end: int, start_strength: int, end_strength: int) -> bytes:
    """Linear ramp between two strengths (bowstring / pedal feel)."""
    if end_strength <= 0:
        return trigger_off()
    start = max(0, min(TRIG_ZONES - 1, start))
    end = max(start + 1, min(TRIG_ZONES - 1, end))
    values = [0] * TRIG_ZONES
    span = end - start
    for i in range(start, end + 1):
        if start_strength == end_strength:
            values[i] = start_strength
        else:
            t = (i - start) / float(span)
            values[i] = int(round(start_strength + (end_strength - start_strength) * t))
    for i in range(end + 1, TRIG_ZONES):
        values[i] = end_strength
    return trigger_curve(values)


# --------------------------------------------------------------------------
# output report builder
# --------------------------------------------------------------------------
class OutputState:
    """Shadow copy of the controller output state.

    The DualSense only applies a group whose "valid flag" bit is set, and
    re-sending a trigger block restarts the effect.  We therefore keep a
    shadow and only flag groups that actually changed.
    """

    def __init__(self) -> None:
        self._buf = bytearray(OUT_LEN_USB)
        self._buf[0] = OUT_REPORT_USB
        self._motor_right = 0
        self._motor_left = 0
        self._rumble = False
        self._rumble_v2 = False
        self._lightbar: Optional[Tuple[int, int, int]] = None
        self._player_leds: Optional[int] = None
        self._led_brightness: Optional[int] = None
        self._trig_r2: Optional[bytes] = None
        self._trig_l2: Optional[bytes] = None
        self._dirty = True

    # -- vibration ---------------------------------------------------
    def set_vibration(self, large: int = 0, small: int = 0, v2: bool = True) -> None:
        large = max(0, min(255, int(large)))
        small = max(0, min(255, int(small)))
        if (large, small, v2) == (self._motor_left, self._motor_right, self._rumble_v2) and self._rumble:
            return
        self._motor_left, self._motor_right = large, small
        self._rumble_v2 = v2
        self._rumble = True
        self._dirty = True

    def stop_vibration(self) -> None:
        """Stop rumble and hand the actuators back to HD haptics."""
        if self._motor_left == 0 and self._motor_right == 0 and not self._rumble:
            return
        self._motor_left = self._motor_right = 0
        self._rumble = False
        self._dirty = True

    # -- lights ------------------------------------------------------
    def set_lightbar(self, r: int, g: int, b: int) -> None:
        rgb = (max(0, min(255, r)), max(0, min(255, g)), max(0, min(255, b)))
        if rgb == self._lightbar:
            return
        self._lightbar = rgb
        self._dirty = True

    def set_player_leds(self, mask: int, instant: bool = True) -> None:
        mask = max(0, min(0x1F, int(mask)))
        value = mask | (0x20 if instant else 0)
        if value == self._player_leds:
            return
        self._player_leds = value
        self._dirty = True

    def set_led_brightness(self, level: int) -> None:
        level = max(0, min(2, int(level)))
        if level == self._led_brightness:
            return
        self._led_brightness = level
        self._dirty = True

    # -- adaptive triggers -------------------------------------------
    def set_trigger_r2(self, block: bytes) -> None:
        self._trig_r2 = bytes(block)
        self._dirty = True

    def set_trigger_l2(self, block: bytes) -> None:
        self._trig_l2 = bytes(block)
        self._dirty = True

    @property
    def dirty(self) -> bool:
        return self._dirty

    def build(self) -> bytes:
        """Serialise the current state into a 48 byte output report."""
        buf = bytearray(OUT_LEN_USB)
        buf[0] = OUT_REPORT_USB
        v0 = v1 = v2 = 0

        if self._rumble:
            v0 |= V0_COMPAT_VIBRATION | V0_HAPTICS_SELECT
            if self._rumble_v2:
                v2 |= V2_COMPAT_VIBRATION2
            buf[OUT_MOTOR_LEFT] = self._motor_left
            buf[OUT_MOTOR_RIGHT] = self._motor_right
        if self._lightbar is not None:
            v1 |= V1_LIGHTBAR | V1_RELEASE_LEDS
            buf[OUT_LIGHTBAR_R] = self._lightbar[0]
            buf[OUT_LIGHTBAR_G] = self._lightbar[1]
            buf[OUT_LIGHTBAR_B] = self._lightbar[2]
        if self._player_leds is not None:
            v1 |= V1_PLAYER_LEDS
            buf[OUT_PLAYER_LEDS] = self._player_leds
        if self._led_brightness is not None:
            v2 |= V2_LED_BRIGHTNESS
            buf[OUT_LED_BRIGHTNESS] = self._led_brightness
        if self._trig_r2 is not None:
            v0 |= V0_RIGHT_TRIGGER
            buf[OUT_TRIGGER_R2:OUT_TRIGGER_R2 + TRIG_BLOCK_LEN] = self._trig_r2
        if self._trig_l2 is not None:
            v0 |= V0_LEFT_TRIGGER
            buf[OUT_TRIGGER_L2:OUT_TRIGGER_L2 + TRIG_BLOCK_LEN] = self._trig_l2

        buf[OUT_VALID0] = v0
        buf[OUT_VALID1] = v1
        buf[OUT_VALID2] = v2
        self._dirty = False
        return bytes(buf)


def parse_mac(feature_09: bytes) -> str:
    """Bluetooth MAC from feature report 0x09 (little endian on the wire)."""
    if not feature_09 or len(feature_09) < 7:
        return ""
    raw = feature_09[1:7][::-1]
    return ":".join(f"{b:02X}" for b in raw)


def parse_firmware(feature_20: bytes) -> dict:
    """Firmware / capability info from feature report 0x20."""
    if not feature_20 or len(feature_20) < 46:
        return {}
    fw = _u32(feature_20, 28)
    hw = _u32(feature_20, 24)
    update_version = _u16(feature_20, 44)
    # 构建日期字符串位于报告偏移 1~19（ASCII，如 "Jul  4 202510:10:32"）
    build_time = ""
    try:
        build_time = bytes(feature_20[1:20]).decode("ascii", "ignore").strip("\x00").strip()
    except Exception:
        build_time = ""
    fw_type = feature_20[20] if len(feature_20) > 20 else 0
    return {
        "hw_version": hw,
        "fw_version": fw,
        "fw_text": f"{fw >> 16}.{(fw >> 8) & 0xFF}.{fw & 0xFF}",
        "update_version": update_version,
        "fw_display": f"A-{update_version:04X}",
        "build_time": build_time,
        "fw_type": fw_type,
        "supports_rumble_v2": update_version >= FIRMWARE_RUMBLE_V2,
    }


# 主板版本：序列号第 2 位数字 1~5 → BDM-010…050（多方验证：iFixit / 维修站 / dualsense-tester）
BOARD_BY_VERSION = {
    "1": "BDM-010", "2": "BDM-020", "3": "BDM-030",
    "4": "BDM-040", "5": "BDM-050",
}

# 配色代码 → 官方名称（仅收录已确证的条目，其余显示代码本身；非完整官方表）
COLOR_CODES = {
    "05": "星光蓝 Starlight Blue",
}


def parse_serial_info(serial: str) -> dict:
    """从 DualSense 17 位序列号推导主板版本 / 配色代码 / 真伪特征。

    规则（已查证）：序列号以字母开头，第 2 位数字 = 硬件版本 V1~V5 → BDM-010~050；
    第 4~5 位为配色代码。配色名称表不完整，未收录的代码只给出代码本身。
    """
    out = {"serial": "", "board": "", "version": "", "color_code": "",
           "color_name": "", "pattern_ok": False, "genuine": ""}
    s = (serial or "").strip().upper()
    out["serial"] = s
    if not s:
        out["genuine"] = "无序列号，无法判断"
        return out
    pattern_ok = len(s) >= 15 and s[0].isalpha() and len(s) > 1 and s[1].isdigit()
    out["pattern_ok"] = pattern_ok
    if len(s) > 1 and s[1] in BOARD_BY_VERSION:
        out["version"] = "V" + s[1]
        out["board"] = BOARD_BY_VERSION[s[1]]
    if len(s) >= 6:
        cc = s[4:6]
        out["color_code"] = cc
        out["color_name"] = COLOR_CODES.get(cc, f"未知（代码 {cc}）")
    if pattern_ok and out["board"]:
        out["genuine"] = "符合正品特征（序列号格式自洽）"
    else:
        out["genuine"] = "存疑（序列号不符合已知正品格式）"
    return out
