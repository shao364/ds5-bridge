"""DS5 Bridge - headless command line client."""

from __future__ import annotations

import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from engine import DualSenseEngine  # noqa: E402
from hid_backend import enumerate_hid_devices  # noqa: E402
from triggers import PRESETS  # noqa: E402
from vigem import vigem_installed  # noqa: E402


def cmd_list(args) -> int:
    print("=== HID 设备 ===")
    for d in enumerate_hid_devices():
        mark = "  <== DualSense" if d.is_dualsense else ""
        print(f"  {d.vendor_id:04X}:{d.product_id:04X} "
              f"usage={d.usage_page:04X}/{d.usage:04X} "
              f"in={d.input_report_len} out={d.output_report_len} "
              f"'{d.product}' '{d.manufacturer}'{mark}")
        if d.is_dualsense:
            print(f"      path : {d.path}")
            print(f"      实例 : {d.device_instance_id}")
    print(f"\nViGEmBus 虚拟手柄驱动: {'已安装' if vigem_installed() else '未安装'}")
    return 0


def cmd_monitor(args) -> int:
    engine = DualSenseEngine()
    engine.use_virtual_gamepad = args.vigem
    engine.touchpad_as_mouse = args.touchpad in ("mouse", "buttons")
    if not engine.start():
        print("连接失败:", engine.status.error)
        return 2
    print("已连接，按 Ctrl+C 退出。")
    try:
        while True:
            state, status = engine.snapshot()
            eff_l, eff_r = state.trigger_effect_state
            print(
                f"stick=({state.lx:3d},{state.ly:3d},{state.rx:3d},{state.ry:3d}) "
                f"L2={state.l2:3d} R2={state.r2:3d} "
                f"hat={state.hat} btn=0x{state.buttons:04X} "
                f"touch={state.touch_count} "
                f"t0=({state.touch0.x},{state.touch0.y}) "
                f"trig_eff=({eff_l},{eff_r}) "
                f"bat={state.battery_percent}%",
                end="\r", flush=True)
            time.sleep(0.05)
    except KeyboardInterrupt:
        print()
    finally:
        engine.stop()
    return 0


def cmd_run(args) -> int:
    engine = DualSenseEngine()
    engine.use_virtual_gamepad = args.vigem
    engine.touchpad_as_mouse = args.touchpad in ("mouse", "buttons")
    if args.preset:
        if not engine.triggers.apply_preset(args.preset):
            print(f"未知预设: {args.preset}")
            print("可用:", ", ".join(PRESETS.keys()))
            return 2
        print(f"已应用扳机预设: {PRESETS[args.preset].label}")
    if not engine.start():
        print("连接失败:", engine.status.error)
        return 2
    print("运行中，Ctrl+C 退出。")
    try:
        while True:
            time.sleep(0.5)
    except KeyboardInterrupt:
        print()
    finally:
        engine.stop()
    return 0


def cmd_profile(args) -> int:
    path = args.file
    if args.action == "save":
        data = {
            "touchpad": {
                "mode": "mouse", "sensitivity": 1.0, "tap_to_click": True,
                "two_finger_scroll": True, "scroll_speed": 1.0,
                "invert_scroll": False,
            },
            "triggers": {
                "left": vars(PRESETS[args.preset].left),
                "right": vars(PRESETS[args.preset].right),
            },
        }
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        print(f"已保存配置: {path}")
    else:
        with open(path, "r", encoding="utf-8") as f:
            print(json.dumps(json.load(f), ensure_ascii=False, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="ds5bridge",
        description="PS5 DualSense 驱动/自适应扳机/触控板客户端")
    sub = p.add_subparsers(dest="cmd")

    p_list = sub.add_parser("list", help="列出 HID 设备与驱动状态")
    p_list.set_defaults(func=cmd_list)

    p_mon = sub.add_parser("monitor", help="实时显示手柄状态")
    p_mon.add_argument("--vigem", action="store_true", default=True,
                        help="启用虚拟 XInput 手柄 (默认开)")
    p_mon.add_argument("--no-vigem", dest="vigem", action="store_false")
    p_mon.add_argument("--touchpad", choices=["off", "mouse", "buttons"],
                       default="mouse")
    p_mon.set_defaults(func=cmd_monitor)

    p_run = sub.add_parser("run", help="以无界面模式运行映射与扳机效果")
    p_run.add_argument("--preset", choices=list(PRESETS.keys()),
                        default="medium", help="自适应扳机预设")
    p_run.add_argument("--vigem", action="store_true", default=True)
    p_run.add_argument("--no-vigem", dest="vigem", action="store_false")
    p_run.add_argument("--touchpad", choices=["off", "mouse", "buttons"],
                       default="mouse")
    p_run.set_defaults(func=cmd_run)

    p_prof = sub.add_parser("profile", help="导入/导出配置")
    p_prof.add_argument("action", choices=["save", "load"])
    p_prof.add_argument("file")
    p_prof.add_argument("--preset", choices=list(PRESETS.keys()),
                        default="medium")
    p_prof.set_defaults(func=cmd_profile)

    return p


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    if not getattr(args, "func", None):
        parser.print_help()
        return 1
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
