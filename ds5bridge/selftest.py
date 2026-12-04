"""DS5 Bridge 自检脚本 —— 逐项验证手柄、协议、扳机效果与触控板。

用法:
    python ds5bridge/selftest.py          # 自动项
    python ds5bridge/selftest.py --interactive   # 交互项（需要你动手拉扳机/摸触控板）
"""

from __future__ import annotations

import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from hid_backend import DualSenseDevice, enumerate_hid_devices  # noqa: E402
from protocol import (  # noqa: E402
    FEAT_FIRMWARE, FEAT_FW_LEN, FEAT_PAIRING, FEAT_PAIR_LEN,
    FEAT_SENSOR_ENABLE, FEAT_SENSOR_LEN,
    OutputState, decode_touch, parse_firmware, parse_input_report, parse_mac,
    trigger_weapon,
)
from vigem import vigem_installed  # noqa: E402

OK = "[ OK ]"
BAD = "[FAIL]"
WARN = "[WARN]"


def head(title: str) -> None:
    print("\n" + "=" * 68)
    print(f" {title}")
    print("=" * 68)


def main() -> int:
    interactive = "--interactive" in sys.argv
    failures = 0

    # ------------------------------------------------------------------
    head("1. 设备枚举")
    devs = enumerate_hid_devices()
    targets = [d for d in devs if d.is_dualsense]
    for d in devs:
        mark = "  <== DualSense" if d.is_dualsense else ""
        print(f"  {d.vendor_id:04X}:{d.product_id:04X} "
              f"usage={d.usage_page:04X}/{d.usage:04X} "
              f"in={d.input_report_len} out={d.output_report_len} "
              f"'{d.product}'{mark}")
    if not targets:
        print(f"{BAD} 未找到 DualSense")
        return 1
    dev_info = targets[0]
    print(f"{OK} 找到 DualSense: {dev_info.product}")
    print(f"     path : {dev_info.path}")
    print(f"     实例 : {dev_info.device_instance_id or '(未取到)'}")

    if dev_info.input_report_len != 64 or dev_info.output_report_len != 48:
        print(f"{WARN} 报告长度异常: in={dev_info.input_report_len} "
              f"out={dev_info.output_report_len}（标准应为 64/48）")
    else:
        print(f"{OK} 报告长度符合 USB DualSense 规范 (64/48)")

    # ------------------------------------------------------------------
    head("2. 打开设备并读取特性报告")
    dev = DualSenseDevice(dev_info).open()
    out = OutputState()
    try:
        mac = dev.get_feature(FEAT_PAIRING, FEAT_PAIR_LEN)
        if mac:
            print(f"{OK} feature 0x09 蓝牙 MAC : {parse_mac(mac)}")
        else:
            print(f"{BAD} feature 0x09 读取失败")
            failures += 1

        fw = dev.get_feature(FEAT_FIRMWARE, FEAT_FW_LEN)
        if fw:
            meta = parse_firmware(fw)
            print(f"{OK} feature 0x20 固件      : {meta.get('fw_text')} "
                  f"(capability 0x{meta.get('update_version', 0):04X})")
            if meta.get("supports_rumble_v2"):
                print(f"{OK} 支持震动 v2 (capability >= 0x0224)")
        else:
            print(f"{BAD} feature 0x20 读取失败")
            failures += 1

        sensor = bytearray(FEAT_SENSOR_LEN)
        sensor[0] = FEAT_SENSOR_ENABLE
        sensor[1] = 0x02
        print(f"{'OK ' if dev.set_feature(bytes(sensor)) else BAD} "
              f"陀螺仪/加速度计已使能 (feature 0x08)")

        # ------------------------------------------------------------------
        head("3. 输入报告速率")
        n = 0
        t0 = time.time()
        last = None
        while time.time() - t0 < 2.0:
            raw = dev.read_report()
            if raw and raw[0] == 0x01:
                n += 1
                last = raw
        rate = n / (time.time() - t0)
        print(f"{OK} 采样率 {rate:.0f} Hz  (USB 规格 250 Hz)")
        if rate < 100:
            print(f"{BAD} 采样率过低，输入会有明显延迟")
            failures += 1

        if last:
            st = parse_input_report(last)
            print(f"     摇杆 L=({st.lx},{st.ly}) R=({st.rx},{st.ry})  "
                  f"L2={st.l2} R2={st.r2}  十字键={st.hat}")
            print(f"     按键位图 0x{st.buttons:04X}  电量 {st.battery_percent}%  "
                  f"充电={'是' if st.is_charging else '否'}")
            print(f"     USB 链路={'有' if st.usb_link else '无'}  "
                  f"触点数 {st.touch_count}")

        # ------------------------------------------------------------------
        head("4. 输出报告（光条 / 震动 / 扳机效果）")
        out.set_lightbar(0, 120, 255)
        n = dev.write_output(out.build())
        print(f"{OK if n == 48 else BAD} 光条输出报告写入 {n} 字节")
        out.set_vibration(160, 90, v2=True)
        dev.write_output(out.build())
        time.sleep(0.3)
        out.stop_vibration()
        dev.write_output(out.build())
        print(f"{OK} 震动输出报告已发送（应能感到轻微震动）")

        block = trigger_weapon(start=2, end=5, strength=8)
        out.set_trigger_r2(block)
        out.set_trigger_l2(block)
        n = dev.write_output(out.build())
        print(f"{OK if n == 48 else BAD} 扳机效果块已下发 (R2/L2 硬卡点)")
        print(f"     效果块: {block.hex(' ')}")
        time.sleep(0.2)
        st = parse_input_report(dev.read_report())
        eff_l, eff_r = st.trigger_effect_state
        stop_l, stop_r = st.trigger_stop_zone
        print(f"     固件回报 效果状态 L2={eff_l} R2={eff_r} / "
              f"卡点位置 L2={stop_l} R2={stop_r}")
        if stop_r in (0, 9) and stop_l in (0, 9):
            print(f"{WARN} 固件未回报卡点位置（可能尚未扣动扳机或固件不回报）")
        else:
            print(f"{OK} 固件已回报扳机卡点位置")

        # 释放
        out.set_trigger_r2(b"\x05" + b"\x00" * 10)
        out.set_trigger_l2(b"\x05" + b"\x00" * 10)
        dev.write_output(out.build())

        # ------------------------------------------------------------------
        head("5. 触控板坐标解码（合成数据）")
        # 12 位坐标: X = (b2 & 0x0F) << 8 | b1 ; Y = b3 << 4 | (b2 >> 4)
        for x, y in ((0, 0), (1919, 1079), (960, 540)):
            b1 = x & 0xFF
            b2 = ((x >> 8) & 0x0F) | ((y & 0x0F) << 4)
            b3 = (y >> 4) & 0xFF
            tp = decode_touch(bytes([0x00, b1, b2, b3]))
            ok = tp.x == x and tp.y == y
            print(f"{OK if ok else BAD} 期望 ({x},{y}) -> 解码 ({tp.x},{tp.y})")
            if not ok:
                failures += 1
        inactive = decode_touch(bytes([0x80, 0, 0, 0]))
        print(f"{OK if not inactive.active else BAD} 触点抬起标志 (bit7) 解析正确")

        # ------------------------------------------------------------------
        head("6. 虚拟手柄 / 驱动状态")
        if vigem_installed():
            print(f"{OK} ViGEmBus 已安装（若游戏仍看不到手柄，运行 setup_drivers.ps1 "
                  f"升级到 1.22.0 并重启）")
        else:
            print(f"{WARN} 未安装 ViGEmBus 虚拟手柄驱动。")
            print("      仅支持 XInput 的游戏与部分串流主机需要它：")
            print("      以管理员运行 setup_drivers.ps1 安装后重启。")
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                                r"SYSTEM\CurrentControlSet\Services\HidHide"):
                print(f"{OK} HidHide 已安装（可用于屏蔽物理手柄避免双重输入）")
        except OSError:
            print(f"{WARN} 未安装 HidHide。出现双重输入（菜单滚两下/视角抖动）时需要它。")

        # ------------------------------------------------------------------
        if interactive:
            head("7. 交互验证（需要你动手）")
            print("A) 硬卡点验证：正在给 R2 下发 40% 行程硬卡点...")
            out.set_trigger_r2(trigger_weapon(start=4, end=4, strength=8))
            dev.write_output(out.build())
            print("   请现在把 R2 扳到底，然后松手。")
            peak = 0
            t0 = time.time()
            while time.time() - t0 < 6.0:
                raw = dev.read_report()
                if raw and raw[0] == 0x01:
                    st = parse_input_report(raw)
                    peak = max(peak, st.r2)
            print(f"   观测到的 R2 峰值 = {peak}/255")
            if 0 < peak < 250:
                print(f"{OK} 硬卡点生效！扳机在 {peak}/255 处被挡住 "
                      f"(正常应为 255)")
            elif peak == 0:
                print(f"{WARN} 没有检测到 R2 被扣动，请确认手柄已连接")
            else:
                print(f"{WARN} R2 达到了满值，卡点可能未生效——"
                      f"确认拉的是右扳机(R2)而不是左扳机(L2)")
            out.set_trigger_r2(b"\x05" + b"\x00" * 10)
            dev.write_output(out.build())

            print("\nB) 触控板验证：用手指在触控板上滑动 3 秒...")
            seen = 0
            t0 = time.time()
            while time.time() - t0 < 3.0:
                raw = dev.read_report()
                if raw and raw[0] == 0x01:
                    st = parse_input_report(raw)
                    if st.touch_count:
                        seen += 1
            print(f"   检测到 {seen} 帧触点数据")
            print(f"{OK if seen else BAD} 触控板数据可用"
                  f"{'' if seen else '（请确认手指真的按在触控板上）'}")
    finally:
        dev.close()

    head("结果")
    if failures:
        print(f"{BAD} {failures} 项检查未通过")
        return 1
    print(f"{OK} 全部检查通过。")
    print("\n下一步：")
    print("  1) 安装/升级驱动:  powershell -ExecutionPolicy Bypass "
          "-File ds5bridge/setup_drivers.ps1")
    print("  2) 打开图形客户端: python ds5bridge/app.py")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
