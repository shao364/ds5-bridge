"""Probe: enumerate HID devices, open the DualSense and dump live reports."""

import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from hid_backend import DualSenseDevice, enumerate_hid_devices  # noqa: E402
from protocol import (  # noqa: E402
    FEAT_FIRMWARE, FEAT_FW_LEN, FEAT_PAIRING, FEAT_PAIR_LEN,
    FEAT_SENSOR_ENABLE, FEAT_SENSOR_LEN,
    parse_firmware, parse_input_report, parse_mac,
)


def main() -> int:
    print("=== enumerating HID interfaces ===")
    t0 = time.time()
    devs = enumerate_hid_devices()
    print(f"total HID interfaces: {len(devs)}  ({time.time() - t0:.2f}s)")
    for d in devs:
        mark = "  <== DUALSENSE" if d.is_dualsense else ""
        print(f"  {d.vendor_id:04X}:{d.product_id:04X} "
              f"usage={d.usage_page:04X}/{d.usage:04X} "
              f"inlen={d.input_report_len} outlen={d.output_report_len} "
              f"'{d.product}' '{d.manufacturer}'{mark}")
        if d.is_dualsense:
            print(f"      path: {d.path}")

    targets = [d for d in devs if d.is_dualsense]
    if not targets:
        print("\n!! No DualSense found via HID interface enumeration.")
        print("   Trying the raw USB parent node instead (winusb style).")
        return 2

    for t in targets:
        print(f"\n=== opening {t.product} ===")
        try:
            dev = DualSenseDevice(t).open()
        except OSError as e:
            print(f"  open failed: {e}")
            continue
        try:
            mac = dev.get_feature(FEAT_PAIRING, FEAT_PAIR_LEN)
            print(f"  feature 0x09 (MAC): {parse_mac(mac) if mac else 'n/a'}")

            fw = dev.get_feature(FEAT_FIRMWARE, FEAT_FW_LEN)
            info = parse_firmware(fw) if fw else {}
            print(f"  feature 0x20 (firmware): {info}")

            # enable gyro / accelerometer
            sensor = bytearray(FEAT_SENSOR_LEN)
            sensor[0] = FEAT_SENSOR_ENABLE
            sensor[1] = 0x02
            print(f"  sensor enable: {dev.set_feature(bytes(sensor))}")

            print("  reading 20 input reports:")
            for i in range(20):
                raw = dev.read_report(timeout_ms=1000)
                if raw is None:
                    print(f"    [{i}] timeout")
                    continue
                if raw[0] != 0x01:
                    print(f"    [{i}] report id 0x{raw[0]:02X} len {len(raw)}")
                    continue
                st = parse_input_report(raw)
                if i == 0:
                    print(f"    raw hex: {raw[:12].hex(' ')} ...")
                print(f"    [{i}] sticks=({st.lx},{st.ly},{st.rx},{st.ry}) "
                      f"L2={st.l2} R2={st.r2} hat={st.hat} "
                      f"btns=0x{st.buttons:04X} "
                      f"touch={st.touch_count} "
                      f"t0=({st.touch0.x},{st.touch0.y}) "
                      f"batt={st.battery_percent}% chg={st.charging} "
                      f"gyro={st.gyro} usb={st.usb_link}")
                time.sleep(0.02)
        finally:
            dev.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
