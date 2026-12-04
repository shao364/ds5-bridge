"""End-to-end engine smoke test (no virtual gamepad)."""

import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from engine import DualSenseEngine  # noqa: E402
from triggers import PRESETS  # noqa: E402


def main() -> int:
    engine = DualSenseEngine()
    engine.use_virtual_gamepad = False
    engine.touchpad_as_mouse = True
    engine.triggers.apply_preset("hard")

    ok = engine.start()
    print("start ->", ok, engine.status.error)
    if not ok:
        return 2

    info = engine.status.info
    print(f"device : {info.product} / {info.manufacturer}")
    print(f"mac    : {info.mac}")
    print(f"firmware: {info.firmware} (cap 0x{info.update_version:04X})")

    time.sleep(2.0)
    state, status = engine.snapshot()
    print(f"frames : {status['frames']}  connected={status['connected']}  "
          f"error={status['error']!r}")

    # the trigger effect must have been pushed to the controller
    applied = engine.triggers.blocks({})
    print(f"L2 block: {applied[0].hex(' ')}")
    print(f"R2 block: {applied[1].hex(' ')}")
    print(f"out dirty: {engine.out.dirty}")

    # verify the device still streams after the output writes
    raw = engine.device.read_report(timeout_ms=1000)
    print("post-write read:", "ok" if raw and raw[0] == 0x01 else "FAILED")

    engine.stop()
    print("stopped cleanly")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
