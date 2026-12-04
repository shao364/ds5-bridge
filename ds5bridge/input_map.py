"""DualSense -> XInput mapping, touchpad/gyro mouse injection, response curves.

Pure ctypes (SendInput) so the client has no third party dependencies.
"""

from __future__ import annotations

import ctypes as C
import ctypes.wintypes as W
import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from protocol import (
    BTN_CIRCLE, BTN_CROSS, BTN_CREATE, BTN_L1, BTN_L2, BTN_L3, BTN_MUTE,
    BTN_OPTIONS, BTN_PS, BTN_R1, BTN_R2, BTN_R3, BTN_SQUARE, BTN_TOUCHPAD,
    BTN_TRIANGLE, DualSenseState, axis8_to_int16,
)

user32 = C.WinDLL("user32", use_last_error=True)

# --------------------------------------------------------------------------
# SendInput plumbing
# --------------------------------------------------------------------------
INPUT_MOUSE = 0
INPUT_KEYBOARD = 1

MOUSEEVENTF_MOVE = 0x0001
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_RIGHTDOWN = 0x0008
MOUSEEVENTF_RIGHTUP = 0x0010
MOUSEEVENTF_WHEEL = 0x0800
MOUSEEVENTF_ABSOLUTE = 0x8000

ULONG_PTR = C.c_size_t


class MOUSEINPUT(C.Structure):
    _fields_ = [
        ("dx", W.LONG),
        ("dy", W.LONG),
        ("mouseData", W.DWORD),
        ("dwFlags", W.DWORD),
        ("time", W.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class KEYBDINPUT(C.Structure):
    _fields_ = [
        ("wVk", W.WORD),
        ("wScan", W.WORD),
        ("dwFlags", W.DWORD),
        ("time", ULONG_PTR),
        ("dwExtraInfo", ULONG_PTR),
    ]


class HARDWAREINPUT(C.Structure):
    _fields_ = [("uMsg", W.DWORD), ("wParamL", W.WORD), ("wParamH", W.WORD)]


class _INPUTUNION(C.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT), ("hi", HARDWAREINPUT)]


class INPUT(C.Structure):
    _anonymous_ = ("u",)
    _fields_ = [("type", W.DWORD), ("u", _INPUTUNION)]


user32.SendInput.argtypes = [W.UINT, C.POINTER(INPUT), C.c_int]
user32.SendInput.restype = W.UINT


def send_mouse(dx: int = 0, dy: int = 0, flags: int = 0, data: int = 0) -> int:
    """Inject one mouse event.  Returns the number of events inserted."""
    inp = INPUT()
    inp.type = INPUT_MOUSE
    inp.mi = MOUSEINPUT(dx, dy, data, flags, 0, 0)
    return int(user32.SendInput(1, C.byref(inp), C.sizeof(INPUT)))


def move_mouse(dx: int, dy: int) -> int:
    return send_mouse(dx, dy, MOUSEEVENTF_MOVE)


def mouse_button(button: str, down: bool) -> int:
    flags = {"left": (MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP),
             "right": (MOUSEEVENTF_RIGHTDOWN, MOUSEEVENTF_RIGHTUP),
             "middle": (0x0020, 0x0040)}[button]
    return send_mouse(0, 0, flags[0] if down else flags[1])


def mouse_wheel(notches: int) -> int:
    return send_mouse(0, 0, MOUSEEVENTF_WHEEL, int(notches) * 120)


# --------------------------------------------------------------------------
# configuration
# --------------------------------------------------------------------------
@dataclass
class StickConfig:
    deadzone: float = 0.08          # 0..0.5
    anti_deadzone: float = 0.0     # 0..0.5
    max: float = 1.0
    expo: float = 0.0              # 0..1  (exponential curve)
    inverted_y: bool = False
    response: str = "linear"       # linear | expo | quadratic


@dataclass
class TriggerConfig:
    deadzone: float = 0.02
    inverted: bool = False
    hair_trigger: bool = False     # snap to 255 past 90 %
    digital_threshold: int = 128   # used for "click" emulation


@dataclass
class TouchpadConfig:
    """Touchpad behaviour."""

    mode: str = "mouse"            # off | mouse | touch | buttons
    sensitivity: float = 1.0
    acceleration: bool = False
    tap_to_click: bool = True
    two_finger_scroll: bool = True
    scroll_speed: float = 1.0
    invert_scroll: bool = False
    left_click_button: str = "touchpad"   # touchpad | l1 | r1 | off
    right_click_button: str = "off"
    double_tap_ms: int = 250


@dataclass
class GyroConfig:
    enabled: bool = False
    target: str = "mouse"          # mouse | right_stick | off
    sensitivity: float = 1.0
    deadzone: float = 0.05


@dataclass
class MappingConfig:
    """Which DS5 button becomes which XInput button."""

    # DS5 label -> XInput action name
    cross: str = "a"
    circle: str = "b"
    square: str = "x"
    triangle: str = "y"
    l1: str = "lb"
    r1: str = "rb"
    l2: str = "lt"
    r2: str = "rt"
    create: str = "back"
    options: str = "start"
    l3: str = "l3"
    r3: str = "r3"
    ps: str = "guide"
    mute: str = "off"
    touchpad: str = "touchpad_click"

    left_stick: str = "left_stick"
    right_stick: str = "right_stick"

    # "swap_ps_xbox" flips the face buttons so the physical layout matches Xbox
    swap_face_buttons: bool = True

    left_stick_cfg: StickConfig = field(default_factory=StickConfig)
    right_stick_cfg: StickConfig = field(default_factory=StickConfig)
    left_trigger_cfg: TriggerConfig = field(default_factory=TriggerConfig)
    right_trigger_cfg: TriggerConfig = field(default_factory=TriggerConfig)
    touchpad_cfg: TouchpadConfig = field(default_factory=TouchpadConfig)
    gyro_cfg: GyroConfig = field(default_factory=GyroConfig)


# XInput action names -> bits
ACTION_BITS: Dict[str, int] = {
    "a": 0x1000, "b": 0x2000, "x": 0x4000, "y": 0x8000,
    "lb": 0x0100, "rb": 0x0200, "lt": 0x0800, "rt": 0x0900,
    "back": 0x0020, "start": 0x0010, "guide": 0x0400,
    "l3": 0x0040, "r3": 0x0080,
    "dpad_up": 0x0001, "dpad_down": 0x0002, "dpad_left": 0x0004,
    "dpad_right": 0x0008,
    "off": 0,
}


def apply_response(value: float, cfg: StickConfig) -> float:
    """Deadzone + response curve for a normalised stick value."""
    v = max(-1.0, min(1.0, value))
    mag = abs(v)
    if mag < cfg.deadzone:
        return 0.0
    # rescale so the usable range still reaches 1.0
    scaled = (mag - cfg.deadzone) / (1.0 - cfg.deadzone) if cfg.deadzone < 1 else 0.0
    if cfg.anti_deadzone > 0 and scaled > 0:
        scaled = min(1.0, scaled + cfg.anti_deadzone)
    if cfg.response == "quadratic":
        scaled = scaled * scaled
    elif cfg.response == "expo":
        scaled = math.copysign(math.pow(mag, 2.2) / (mag + 0.0001), v) * 0.6 + \
            math.copysign(scaled * 0.4, v)
    scaled = max(0.0, min(1.0, scaled)) * cfg.max
    return math.copysign(scaled, v)


def trigger_value(raw: int, cfg: TriggerConfig) -> int:
    """0..255 analog trigger value after deadzone / hair trigger."""
    v = raw
    if cfg.inverted:
        v = 255 - v
    if v < cfg.deadzone * 255:
        return 0
    v = int(round((v - cfg.deadzone * 255) / (1.0 - cfg.deadzone)))
    v = max(0, min(255, v))
    if cfg.hair_trigger and v > 230:
        v = 255
    return v


class TouchpadMouse:
    """Turns touchpad movement into relative mouse motion."""

    def __init__(self, cfg: TouchpadConfig) -> None:
        self.cfg = cfg
        self._active = False
        self._last: Optional[Tuple[int, int]] = None
        self._last_time = 0.0
        self._tap_candidate = False
        self._left_down = False
        self._right_down = False
        self._scroll_accum = 0.0

    def reset(self) -> None:
        self._active = False
        self._last = None
        self._tap_candidate = False
        if self._left_down:
            mouse_button("left", False)
            self._left_down = False
        if self._right_down:
            mouse_button("right", False)
            self._right_down = False

    def handle(self, state: DualSenseState, now: float) -> None:
        cfg = self.cfg
        if cfg.mode == "off":
            self.reset()
            return

        points = [p for p in (state.touch0, state.touch1) if p.active]
        count = len(points)

        if cfg.mode == "buttons":
            # map touch 0/1 to left/right mouse buttons
            want_left = count >= 1
            want_right = count >= 2
            if want_left != self._left_down:
                mouse_button("left", want_left)
                self._left_down = want_left
            if want_right != self._right_down:
                mouse_button("right", want_right)
                self._right_down = want_right
            self._active = count > 0
            self._last = None
            return

        if count == 0:
            # finger lifted
            if (cfg.tap_to_click and self._tap_candidate and
                    (now - self._last_time) * 1000 <= cfg.double_tap_ms):
                mouse_button("left", True)
                mouse_button("left", False)
            self._tap_candidate = False
            self._last = None
            self._active = False
            if cfg.two_finger_scroll:
                self._scroll_accum = 0.0
            return

        self._active = True
        primary = points[0]

        if cfg.tap_to_click and not self._tap_candidate:
            self._tap_candidate = True
            self._last_time = now

        # two finger scroll
        if cfg.two_finger_scroll and count >= 2:
            second = points[1]
            if self._last is not None:
                dx = second.x - self._last[1]
                self._scroll_accum += dx
                if abs(self._scroll_accum) >= 40:
                    notches = int(self._scroll_accum / 40)
                    self._scroll_accum -= notches * 40
                    sign = -1 if cfg.invert_scroll else 1
                    mouse_wheel(sign * notches)
            self._last = (primary.x, second.x)
            return

        if self._last is not None:
            dx = primary.x - self._last[0]
            dy = primary.y - self._last[1]
            sens = cfg.sensitivity
            if not cfg.acceleration:
                move_mouse(int(dx * sens * 0.22), int(dy * sens * 0.22))
        self._last = (primary.x, primary.y)


class GyroMouse:
    """Gyro rate -> relative mouse motion."""

    def __init__(self, cfg: GyroConfig) -> None:
        self.cfg = cfg

    def read(self, state: DualSenseState) -> Tuple[float, float]:
        """Returns (dx, dy) in mouse units."""
        if not self.cfg.enabled:
            return (0.0, 0.0)
        gx = state.gyro[1] / 1024.0     # yaw
        gy = state.gyro[0] / 1024.0     # pitch
        if abs(gx) < self.cfg.deadzone * 30:
            gx = 0.0
        if abs(gy) < self.cfg.deadzone * 30:
            gy = 0.0
        return (gx * self.cfg.sensitivity * 0.5,
                gy * self.cfg.sensitivity * 0.5)


@dataclass
class XInputFrame:
    buttons: int = 0
    lt: int = 0
    rt: int = 0
    lx: int = 0
    ly: int = 0
    rx: int = 0
    ry: int = 0


class Mapper:
    """Converts a DualSenseState into an XInput frame."""

    def __init__(self, cfg: MappingConfig) -> None:
        self.cfg = cfg

    def _action_bit(self, name: str) -> int:
        return ACTION_BITS.get(name, 0)

    def to_xinput(self, state: DualSenseState) -> XInputFrame:
        cfg = self.cfg
        buttons = 0
        b = state.buttons

        def pressed(mask: int, shift: int) -> bool:
            return bool((b >> shift) & mask)

        # face buttons: byte 8 high nibble -> bits 8..11 of the packed mask
        face_map = {
            "cross": cfg.cross, "circle": cfg.circle,
            "square": cfg.square, "triangle": cfg.triangle,
        }
        if not cfg.swap_face_buttons:
            # swap the pairs: ✕->B, ◯->A, □->Y, △->X
            face_map = {"cross": cfg.circle, "circle": cfg.cross,
                        "square": cfg.triangle, "triangle": cfg.square}
        if pressed(BTN_CROSS, 8):
            buttons |= self._action_bit(face_map["cross"])
        if pressed(BTN_CIRCLE, 8):
            buttons |= self._action_bit(face_map["circle"])
        if pressed(BTN_SQUARE, 8):
            buttons |= self._action_bit(face_map["square"])
        if pressed(BTN_TRIANGLE, 8):
            buttons |= self._action_bit(face_map["triangle"])
        if pressed(BTN_L1, 4):
            buttons |= self._action_bit(cfg.l1)
        if pressed(BTN_R1, 4):
            buttons |= self._action_bit(cfg.r1)
        if pressed(BTN_CREATE, 4):
            buttons |= self._action_bit(cfg.create)
        if pressed(BTN_OPTIONS, 4):
            buttons |= self._action_bit(cfg.options)
        if pressed(BTN_L3, 4):
            buttons |= self._action_bit(cfg.l3)
        if pressed(BTN_R3, 4):
            buttons |= self._action_bit(cfg.r3)
        if pressed(BTN_PS, 0):
            buttons |= self._action_bit(cfg.ps)
        if pressed(BTN_MUTE, 0):
            buttons |= self._action_bit(cfg.mute)
        if pressed(BTN_TOUCHPAD, 0):
            buttons |= self._action_bit(cfg.touchpad)

        dx, dy = state.dpad
        if dx < 0:
            buttons |= self._action_bit("dpad_left")
        if dx > 0:
            buttons |= self._action_bit("dpad_right")
        if dy < 0:
            buttons |= self._action_bit("dpad_up")
        if dy > 0:
            buttons |= self._action_bit("dpad_down")

        lx = apply_response(axis8_to_int16(state.lx) / 32767.0,
                            cfg.left_stick_cfg)
        ly = apply_response(axis8_to_int16(state.ly) / 32767.0,
                            cfg.right_stick_cfg if False else cfg.left_stick_cfg)
        if cfg.left_stick_cfg.inverted_y:
            ly = -ly
        rx = apply_response(axis8_to_int16(state.rx) / 32767.0,
                            cfg.right_stick_cfg)
        ry = apply_response(axis8_to_int16(state.ry) / 32767.0,
                            cfg.right_stick_cfg)
        if cfg.right_stick_cfg.inverted_y:
            ry = -ry

        return XInputFrame(
            buttons=buttons,
            lt=trigger_value(state.l2, cfg.left_trigger_cfg),
            rt=trigger_value(state.r2, cfg.right_trigger_cfg),
            lx=int(max(-1.0, min(1.0, lx)) * 32767),
            ly=int(max(-1.0, min(1.0, ly)) * 32767),
            rx=int(max(-1.0, min(1.0, rx)) * 32767),
            ry=int(max(-1.0, min(1.0, ry)) * 32767),
        )
