"""Adaptive trigger engine for the DualSense.

The DualSense exposes the trigger effect as an 11 byte block inside output
report 0x02.  The block holds a mode byte, a 10 bit "active zone" mask and
one 3 bit force value per zone of the trigger travel.  That is exactly the
mechanism DSX / DS4Windows call "Trigger Lab", and it is what lets us fake
adaptive trigger resistance in games that have no DualSense support at all.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional

from protocol import (
    TRIG_BOW, TRIG_FEEDBACK, TRIG_GALLOPING, TRIG_MACHINE, TRIG_OFF,
    TRIG_VIBRATION, TRIG_WEAPON, TRIG_ZONES,
    trigger_bow, trigger_curve, trigger_feedback, trigger_galloping,
    trigger_machine, trigger_off, trigger_slope, trigger_vibration, trigger_weapon,
)


@dataclass
class TriggerSide:
    """Configuration of one trigger (L2 or R2)."""

    mode: str = "off"          # off | feedback | weapon | vibration | bow
                                # | machine | galloping | slope | custom
    strength: int = 4          # 1..8
    start_zone: int = 0        # 0..9
    end_zone: int = 4          # 1..9
    frequency: int = 20        # Hz for vibration modes
    period: int = 10           # 0.1 s units for machine mode
    curve: List[int] = field(default_factory=lambda: [0] * TRIG_ZONES)

    def build(self) -> bytes:
        m = self.mode
        if m == "off":
            return trigger_off()
        if m == "feedback":
            return trigger_feedback(self.start_zone, self.strength)
        if m == "weapon":
            return trigger_weapon(self.start_zone, self.end_zone, self.strength)
        if m == "vibration":
            return trigger_vibration(self.start_zone, self.strength, self.frequency)
        if m == "bow":
            return trigger_bow(self.start_zone, self.end_zone, self.strength, 8)
        if m == "machine":
            return trigger_machine(self.start_zone, self.end_zone,
                                   self.strength, max(1, self.strength - 2),
                                   self.frequency, self.period)
        if m == "galloping":
            return trigger_galloping(self.start_zone, self.end_zone,
                                     self.strength, max(1, self.strength - 3),
                                     self.frequency)
        if m == "slope":
            return trigger_slope(self.start_zone, self.end_zone,
                                 min(self.strength, 8), max(1, self.strength))
        if m == "custom":
            return trigger_curve(self.curve)
        return trigger_off()


# --------------------------------------------------------------------------
# presets
# --------------------------------------------------------------------------
@dataclass
class Preset:
    key: str
    label: str
    left: TriggerSide
    right: TriggerSide
    hint: str = ""


def _side(mode: str, **kw) -> TriggerSide:
    return TriggerSide(mode=mode, **kw)


PRESETS: Dict[str, Preset] = {
    "off": Preset(
        "off", "关闭 (Off)",
        _side("off"), _side("off"),
        "扳机完全自由，不施加任何阻力"),
    "soft": Preset(
        "soft", "轻微阻力 (Soft)",
        _side("feedback", strength=2, start_zone=1),
        _side("feedback", strength=2, start_zone=1),
        "从行程 10% 起施加 2 级恒定阻力"),
    "medium": Preset(
        "medium", "标准阻力 (Normal)",
        _side("feedback", strength=4, start_zone=1),
        _side("feedback", strength=4, start_zone=1),
        "从行程 10% 起施加 4 级恒定阻力"),
    "hard": Preset(
        "hard", "硬卡点 (Hard stop)",
        _side("weapon", start_zone=1, end_zone=5, strength=8),
        _side("weapon", start_zone=1, end_zone=5, strength=8),
        "像扳机被机械卡住，越往后阻力越大"),
    "bow": Preset(
        "bow", "弓弦 (Bow)",
        _side("bow", start_zone=2, end_zone=8, strength=6),
        _side("bow", start_zone=2, end_zone=8, strength=6),
        "拉弓张力 + 松手回弹"),
    "slope": Preset(
        "slope", "渐进刹车 (Slope)",
        _side("slope", start_zone=1, end_zone=7, strength=7),
        _side("slope", start_zone=1, end_zone=7, strength=7),
        "踩刹车式渐进阻力"),
    "pulse": Preset(
        "pulse", "脉冲震动 (Pulse)",
        _side("vibration", start_zone=1, strength=3, frequency=25),
        _side("vibration", start_zone=1, strength=3, frequency=25),
        "扳机在行程中持续抖动"),
    "machine": Preset(
        "machine", "机枪后坐 (Machine)",
        _side("machine", start_zone=1, end_zone=8, strength=5,
              frequency=30, period=5),
        _side("machine", start_zone=1, end_zone=8, strength=5,
              frequency=30, period=5),
        "交替两个力度，模拟连射后坐"),
    "gallop": Preset(
        "gallop", "马蹄节奏 (Gallop)",
        _side("galloping", start_zone=1, end_zone=8, strength=4, frequency=12),
        _side("galloping", start_zone=1, end_zone=8, strength=4, frequency=12),
        "两拍节奏"),
    "r2only": Preset(
        "r2only", "仅 R2 开火阻力",
        _side("off"),
        _side("feedback", strength=6, start_zone=2),
        "只有右扳机有阻力，左扳机自由"),
    "l2only": Preset(
        "l2only", "仅 L2 瞄准阻力",
        _side("feedback", strength=6, start_zone=2),
        _side("off"),
        "只有左扳机有阻力"),
}


@dataclass
class ClutchConfig:
    """Hold a button to temporarily force the opposite trigger to a hard stop."""

    enabled: bool = False
    button: str = "l1"          # l1 | r1 | l2 | r2 | cross | circle
    stop_zone: int = 5
    strength: int = 8


class TriggerEngine:
    """Builds and applies the trigger effect blocks."""

    def __init__(self) -> None:
        self.left = TriggerSide()
        self.right = TriggerSide()
        self.clutch = ClutchConfig()
        self._applied_l: Optional[bytes] = None
        self._applied_r: Optional[bytes] = None

    # -- configuration -------------------------------------------------
    def apply_preset(self, key: str) -> bool:
        p = PRESETS.get(key)
        if not p:
            return False
        self.left = TriggerSide(**vars(p.left))
        self.right = TriggerSide(**vars(p.right))
        return True

    def set_side(self, side: str, cfg: TriggerSide) -> None:
        if side == "left":
            self.left = cfg
        else:
            self.right = cfg

    # -- effect blocks --------------------------------------------------
    def _clutch_overrides(self, held: Dict[str, bool]) -> List[Optional[bytes]]:
        """Returns the block to use for (left, right), honouring the clutch."""
        left = self.left.build()
        right = self.right.build()
        if not self.clutch.enabled:
            return [left, right]

        btn = self.clutch.button
        if not held.get(btn, False):
            return [left, right]

        hard = trigger_weapon(start=1, end=self.clutch.stop_zone,
                              strength=self.clutch.strength)
        if btn in ("l1", "l2", "cross", "circle"):
            return [left, hard]
        return [hard, right]

    def blocks(self, held: Optional[Dict[str, bool]] = None) -> tuple:
        return tuple(self._clutch_overrides(held or {}))

    def apply(self, out_state, held: Optional[Dict[str, bool]] = None) -> bool:
        """Push the current effect blocks to the controller.

        Returns True when something was actually written (i.e. the block
        changed - re-sending the same block would restart the effect).
        """
        left, right = self.blocks(held)
        changed = False
        if left != self._applied_l:
            out_state.set_trigger_l2(left)
            self._applied_l = left
            changed = True
        if right != self._applied_r:
            out_state.set_trigger_r2(right)
            self._applied_r = right
            changed = True
        return changed

    def reset_applied(self) -> None:
        self._applied_l = None
        self._applied_r = None
