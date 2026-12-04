"""Exercise the output path: lightbar, rumble and adaptive trigger blocks."""

import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from hid_backend import DualSenseDevice, enumerate_hid_devices  # noqa: E402
from protocol import (  # noqa: E402
    OutputState, parse_input_report, trigger_curve, trigger_feedback,
    trigger_weapon,
)


def main() -> int:
    target = [d for d in enumerate_hid_devices() if d.is_dualsense][0]
    dev = DualSenseDevice(target).open()
    out = OutputState()

    def flush():
        if out.dirty:
            data = out.build()
            n = dev.write_output(data)
            print(f"    wrote {n} bytes: {data[:12].hex(' ')} ... "
                  f"valid0=0x{data[1]:02X} valid1=0x{data[2]:02X} "
                  f"valid2=0x{data[39]:02X}")

    try:
        print("1) lightbar -> blue")
        out.set_lightbar(0, 80, 255)
        flush()

        print("2) rumble 0.5s")
        out.set_vibration(200, 120, v2=True)
        flush()
        time.sleep(0.5)
        out.stop_vibration()
        flush()

        print("3) R2 = weapon hard stop (start zone 2, stop zone 5, force 8)")
        print("   L2 = feedback curve (uniform force 4 from zone 1)")
        out.set_trigger_r2(trigger_weapon(start=2, end=5, strength=8))
        out.set_trigger_l2(trigger_curve([0, 4, 4, 4, 4, 4, 4, 4, 4, 4]))
        flush()

        print("4) polling input for 5s - press R2/L2 to see the effect")
        t_end = time.time() + 5.0
        max_r2 = max_l2 = 0
        while time.time() < t_end:
            raw = dev.read_report(timeout_ms=500)
            if raw is None or raw[0] != 0x01:
                continue
            st = parse_input_report(raw)
            max_r2 = max(max_r2, st.r2)
            max_l2 = max(max_l2, st.l2)
            print(f"   L2={st.l2:3d} R2={st.r2:3d} "
                  f"eff(L,R)={st.trigger_effect_state} "
                  f"stop(L,R)={st.trigger_stop_zone}")
        print(f"   peak L2={max_l2} R2={max_r2}  "
              f"(if R2 peak < 255 the hard stop is working)")

        print("5) releasing trigger effects")
        out.set_trigger_r2(trigger_feedback(0, 0))
        out.set_trigger_l2(trigger_feedback(0, 0))
        flush()
        time.sleep(0.2)
        out.set_lightbar(255, 255, 255)
        flush()
        print("done")
    finally:
        dev.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
