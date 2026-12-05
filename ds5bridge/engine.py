"""The runtime engine: reads the DualSense and drives everything else."""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field
from typing import Dict, Optional

from hid_backend import DualSenseDevice, HidDeviceInfo, enumerate_hid_devices
from input_map import GyroMouse, Mapper, MappingConfig, TouchpadMouse, move_mouse
from protocol import (
    DualSenseState, OutputState, parse_firmware, parse_input_report, parse_mac,
    FEAT_FIRMWARE, FEAT_FW_LEN, FEAT_PAIRING, FEAT_PAIR_LEN,
    FEAT_SENSOR_ENABLE, FEAT_SENSOR_LEN,
)
from triggers import TriggerEngine
from vigem import VigemBus


@dataclass
class DeviceInfo:
    product: str = ""
    manufacturer: str = ""
    mac: str = ""
    firmware: str = ""
    update_version: int = 0
    hw_version: int = 0
    fw_display: str = ""
    build_time: str = ""
    fw_type: int = 0
    serial: str = ""
    serial_reason: str = ""
    vid: int = 0
    pid: int = 0
    in_len: int = 0
    out_len: int = 0
    path: str = ""
    instance_id: str = ""
    edge: bool = False


@dataclass
class EngineStatus:
    connected: bool = False
    vigem_connected: bool = False
    vigem_error: str = ""
    vigem_user_index: int = -1
    frames: int = 0
    fps: float = 0.0
    error: str = ""
    last_update: float = 0.0
    info: DeviceInfo = field(default_factory=DeviceInfo)


class DualSenseEngine:
    """Owns the HID handle, the reader thread and the output pipeline."""

    def __init__(self) -> None:
        self.mapping = MappingConfig()
        self.mapper = Mapper(self.mapping)
        self.triggers = TriggerEngine()
        self.vigem = VigemBus()
        self.out = OutputState()

        self.status = EngineStatus()
        self.state = DualSenseState()
        self.device: Optional[DualSenseDevice] = None
        self._info: Optional[HidDeviceInfo] = None

        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._notify_thread: Optional[threading.Thread] = None
        self._touch: Optional[TouchpadMouse] = None
        self._gyro: Optional[GyroMouse] = None
        self._fps_window: list = []

        # options
        self.use_virtual_gamepad = True
        self.touchpad_as_mouse = True
        self.gyro_as_mouse = False
        self.forward_rumble = True
        self.lightbar_rgb = (0, 120, 255)
        self.player_leds = 0x1F

    # ------------------------------------------------------------------
    # device discovery
    # ------------------------------------------------------------------
    @staticmethod
    def find_device() -> Optional[HidDeviceInfo]:
        for d in enumerate_hid_devices():
            if d.is_dualsense and d.is_gamepad:
                return d
        # fall back to any Sony HID collection
        for d in enumerate_hid_devices():
            if d.is_dualsense:
                return d
        return None

    # ------------------------------------------------------------------
    # lifecycle
    # ------------------------------------------------------------------
    def start(self) -> bool:
        self._stop.clear()
        info = self.find_device()
        if info is None:
            self.status.error = "未找到 DualSense（请确认已用数据线连接并已上电）"
            return False
        self._info = info
        try:
            self.device = DualSenseDevice(info).open()
        except OSError as e:
            self.status.error = f"打开手柄失败：{e}"
            return False

        self._read_device_features()

        if self.use_virtual_gamepad:
            if self.vigem.open():
                try:
                    self.vigem.create_x360()
                    self.status.vigem_connected = True
                    self.status.vigem_user_index = self.vigem.user_index
                except Exception as e:              # pragma: no cover
                    self.status.vigem_error = str(e)
            else:
                self.status.vigem_error = self.vigem.error or ""

        self.status.connected = True
        self.status.error = ""
        self._thread = threading.Thread(target=self._reader_loop, daemon=True)
        self._thread.start()
        if self.status.vigem_connected:
            self._notify_thread = threading.Thread(target=self._rumble_loop,
                                                   daemon=True)
            self._notify_thread.start()
        return True

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=2.0)
        if self._notify_thread:
            self._notify_thread.join(timeout=2.0)
        if self.device:
            try:
                self.out.set_lightbar(*self.lightbar_rgb)
                self.out.set_vibration(0, 0)
                self.out.stop_vibration()
                self.out.set_trigger_l2(b"\x05" + b"\x00" * 10)
                self.out.set_trigger_r2(b"\x05" + b"\x00" * 10)
                if self.out.dirty:
                    self.device.write_output(self.out.build())
            except Exception:
                pass
            self.device.close()
            self.device = None
        try:
            self.vigem.close()
        except Exception:
            pass
        self.status.connected = False
        self.status.vigem_connected = False

    # ------------------------------------------------------------------
    def _read_device_features(self) -> None:
        dev = self.device
        if not dev:
            return
        info = DeviceInfo()
        info.path = self._info.path if self._info else ""
        info.instance_id = self._info.instance_id if self._info else ""
        info.edge = bool(self._info and self._info.is_edge)
        info.product = self._info.product if self._info else ""
        info.manufacturer = self._info.manufacturer if self._info else ""
        info.serial = self._info.serial if self._info else ""
        info.vid = self._info.vendor_id if self._info else 0
        info.pid = self._info.product_id if self._info else 0
        info.in_len = self._info.input_report_len if self._info else 0
        info.out_len = self._info.output_report_len if self._info else 0
        if not info.serial and self._info:
            # 回退：经 USB hub 读取设备字符串描述符（WebHID 同源方法，部分环境可用）
            try:
                from usb_serial import read_usb_serial_diag
                info.serial, info.serial_reason = read_usb_serial_diag(
                    self._info.path, info.vid, info.pid)
            except Exception as e:
                info.serial, info.serial_reason = "", "回退读取异常: %r" % e
        try:
            mac = dev.get_feature(FEAT_PAIRING, FEAT_PAIR_LEN)
            if mac:
                info.mac = parse_mac(mac)
            fw = dev.get_feature(FEAT_FIRMWARE, FEAT_FW_LEN)
            if fw:
                meta = parse_firmware(fw)
                info.firmware = meta.get("fw_text", "")
                info.update_version = meta.get("update_version", 0)
                info.hw_version = meta.get("hw_version", 0)
                info.fw_display = meta.get("fw_display", "")
                info.build_time = meta.get("build_time", "")
                info.fw_type = meta.get("fw_type", 0)
            sensor = bytearray(FEAT_SENSOR_LEN)
            sensor[0] = FEAT_SENSOR_ENABLE
            sensor[1] = 0x02
            dev.set_feature(bytes(sensor))
        except Exception:
            pass
        self.status.info = info

    # ------------------------------------------------------------------
    def _held_buttons(self, state: DualSenseState) -> Dict[str, bool]:
        b = state.buttons
        return {
            "cross": bool(b & (0x20 << 8)),
            "circle": bool(b & (0x40 << 8)),
            "square": bool(b & (0x10 << 8)),
            "triangle": bool(b & (0x80 << 8)),
            "l1": bool(b & (0x01 << 4)),
            "r1": bool(b & (0x02 << 4)),
            "l2": bool(b & (0x04 << 4)),
            "r2": bool(b & (0x08 << 4)),
            "l3": bool(b & (0x40 << 4)),
            "r3": bool(b & (0x80 << 4)),
            "ps": bool(b & 0x01),
            "touchpad": bool(b & 0x02),
        }

    def _reader_loop(self) -> None:
        dev = self.device
        if dev is None:
            return
        dev.mark_reader_thread()
        mapper = self.mapper
        while not self._stop.is_set():
            try:
                raw = dev.read_report()
            except OSError as e:
                self.status.error = f"读取手柄失败：{e}"
                self.status.connected = False
                break
            if raw is None:
                # read cancelled (device closing)
                break
            if len(raw) < 55 or raw[0] != 0x01:
                continue
            try:
                state = parse_input_report(raw)
            except ValueError:
                continue

            with self._lock:
                self.state = state
                self.status.frames += 1
                self.status.last_update = time.time()
                now = time.time()

                # --- touchpad -------------------------------------------
                if self.touchpad_as_mouse:
                    if self._touch is None:
                        from input_map import TouchpadConfig
                        self._touch = TouchpadMouse(mapper.cfg.touchpad_cfg)
                    self._touch.handle(state, now)

                # --- gyro -----------------------------------------------
                if self.gyro_as_mouse:
                    if self._gyro is None:
                        from input_map import GyroConfig
                        self._gyro = GyroMouse(mapper.cfg.gyro_cfg)
                    dx, dy = self._gyro.read(state)
                    if dx or dy:
                        move_mouse(int(dx), int(dy))
                # --- adaptive triggers ---------------------------------
                held = self._held_buttons(state)
                if self.triggers.apply(self.out, held):
                    try:
                        dev.write_output(self.out.build())
                    except OSError:
                        pass

                # --- virtual gamepad ------------------------------------
                if self.status.vigem_connected:
                    frame = mapper.to_xinput(state)
                    try:
                        self.vigem.submit_xinput(
                            frame.buttons, frame.lt, frame.rt,
                            frame.lx, frame.ly, frame.rx, frame.ry)
                    except Exception:
                        pass

            # fps estimate
            if self.status.frames % 30 == 0:
                t = time.time()
                self.status.fps = 30.0 / max(1e-6, t - self._fps_window[-1]) \
                    if self._fps_window else 0.0
                self._fps_window.append(t)
                if len(self._fps_window) > 4:
                    self._fps_window.pop(0)

    def _rumble_loop(self) -> None:
        """Forward rumble from the game (virtual pad) to the real controller."""
        while not self._stop.is_set():
            try:
                out = self.vigem.request_output(timeout_ms=500)
            except Exception:
                return
            if out is None:
                continue
            if not self.forward_rumble:
                continue
            try:
                self.out.set_vibration(out.large_motor, out.small_motor, v2=True)
                if self.out.dirty and self.device:
                    self.device.write_output(self.out.build())
            except OSError:
                pass

    # ------------------------------------------------------------------
    # public controls
    # ------------------------------------------------------------------
    def set_lightbar(self, r: int, g: int, b: int) -> None:
        self.lightbar_rgb = (r, g, b)
        self.out.set_lightbar(r, g, b)
        self._flush()

    def set_player_leds(self, mask: int) -> None:
        self.player_leds = mask
        self.out.set_player_leds(mask)
        self._flush()

    def set_led_brightness(self, level: int) -> None:
        self.out.set_led_brightness(level)
        self._flush()

    def test_rumble(self, large: int = 180, small: int = 120,
                    duration: float = 0.4) -> None:
        def _pulse():
            try:
                self.out.set_vibration(large, small, v2=True)
                if self.out.dirty and self.device:
                    self.device.write_output(self.out.build())
                time.sleep(duration)
                self.out.stop_vibration()
                if self.out.dirty and self.device:
                    self.device.write_output(self.out.build())
            except OSError:
                pass
        threading.Thread(target=_pulse, daemon=True).start()

    def _flush(self) -> None:
        try:
            if self.out.dirty and self.device:
                self.device.write_output(self.out.build())
        except OSError:
            pass

    def snapshot(self):
        with self._lock:
            return self.state, dict(self.status.__dict__)
