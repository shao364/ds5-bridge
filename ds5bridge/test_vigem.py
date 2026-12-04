"""End to end test: real DualSense -> virtual XInput controller (ViGEmBus)."""

import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from hid_backend import DualSenseDevice, enumerate_hid_devices  # noqa: E402
from protocol import parse_input_report  # noqa: E402
from vigem import VigemBus, XBTN_A, XBTN_B, XBTN_X, XBTN_Y  # noqa: E402


def main() -> int:
    bus = VigemBus()
    if not bus.open():
        print("ViGEmBus unavailable:", bus.error)
        return 3
    print("ViGEmBus opened OK")
    try:
        serial = bus.create_x360()
    except Exception as e:
        print("创建虚拟手柄失败:", e)
        print("提示: 可能是驱动版本过旧或安装状态异常，"
              "请运行 setup_drivers.ps1 升级到 ViGEmBus 1.22.0 后重启。")
        bus.close()
        return 4
    print(f"virtual Xbox 360 created, serial={serial}, user_index={bus.user_index}")

    target = [d for d in enumerate_hid_devices() if d.is_dualsense][0]
    dev = DualSenseDevice(target).open()
    try:
        print("streaming real controller into the virtual pad for 6s")
        print("press A/B/X/Y, sticks and triggers on the DualSense")
        t_end = time.time() + 6.0
        frames = 0
        last = None
        while time.time() < t_end:
            raw = dev.read_report(timeout_ms=500)
            if raw is None or raw[0] != 0x01:
                continue
            st = parse_input_report(raw)
            buttons = 0
            if st.buttons & 0x2000:   # cross
                buttons |= XBTN_A
            if st.buttons & 0x4000:   # circle
                buttons |= XBTN_B
            if st.buttons & 0x1000:   # square
                buttons |= XBTN_X
            if st.buttons & 0x8000:   # triangle
                buttons |= XBTN_Y
            lx = (st.lx - 128) * 256
            ly = (st.ly - 128) * 256
            ok = bus.submit_xinput(buttons, st.l2, st.r2, lx, ly, 0, 0)
            frames += 1
            if buttons != last:
                print(f"  buttons=0x{buttons:04X} (real=0x{st.buttons:04X}) "
                      f"L2={st.l2} R2={st.r2} submit_ok={ok}")
                last = buttons
        print(f"submitted {frames} frames")

        out = bus.request_output(timeout_ms=1500)
        print("rumble request from game:", out)
    finally:
        dev.close()
        bus.close()
        print("bus closed (virtual pad removed)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
