"""HidHide integration - hides the physical DualSense from games.

Only the physical controller needs hiding.  The virtual Xbox 360 pad created
by ViGEmBus stays visible, so the game keeps receiving input while no longer
seeing the raw DualSense twice (the classic "double input" bug: menus scroll
twice, the camera drifts).

The official `HidHideCLI.exe` is used when present; the raw IOCTL path is a
fallback for the session-only blacklist.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from typing import List, Optional

from hid_backend import enumerate_hid_devices

HIDHIDE_CLI_CANDIDATES = [
    r"C:\Program Files\HidHide\HidHideCLI.exe",
    r"C:\Program Files (x86)\HidHide\HidHideCLI.exe",
]


def find_cli() -> Optional[str]:
    for path in HIDHIDE_CLI_CANDIDATES:
        if os.path.exists(path):
            return path
    found = shutil.which("HidHideCLI.exe")
    return found


def installed() -> bool:
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                            r"SYSTEM\CurrentControlSet\Services\HidHide"):
            return True
    except OSError:
        return False


def _run_cli(args: List[str]) -> subprocess.CompletedProcess:
    cli = find_cli()
    if not cli:
        raise FileNotFoundError("未找到 HidHideCLI.exe")
    return subprocess.run([cli] + args, capture_output=True, text=True)


def device_list() -> List[dict]:
    """All HID devices as reported by HidHideCLI (JSON)."""
    if not find_cli():
        return []
    res = _run_cli(["--dev-all"])
    if res.returncode != 0:
        return []
    try:
        return json.loads(res.stdout)
    except json.JSONDecodeError:
        return []


def dualsense_instance_paths() -> List[str]:
    """Instance paths of every Sony HID node (the whole composite device)."""
    paths: List[str] = []
    for entry in device_list():
        if not entry.get("present"):
            continue
        vendor = (entry.get("vendor") or "").lower()
        product = (entry.get("product") or "").lower()
        if "054c" in vendor or "sony" in vendor or "dualsense" in product:
            for key in ("deviceInstancePath", "xusbDeviceInstancePath",
                        "baseContainerDeviceInstancePath"):
                value = entry.get(key)
                if value and value not in paths:
                    paths.append(value)
    if paths:
        return paths

    # Fallback: derive the instance id from the HID interface path.
    for d in enumerate_hid_devices():
        if d.is_dualsense and d.device_instance_id:
            paths.append(d.device_instance_id)
    return paths


def cloak() -> tuple:
    """Hide the physical DualSense from applications."""
    if not find_cli():
        return False, "未找到 HidHideCLI.exe（请先安装 HidHide）"
    targets = dualsense_instance_paths()
    if not targets:
        return False, "未找到 DualSense 的设备实例路径"
    args = []
    for path in targets:
        args += ["--dev-hide", path]
    args += ["--cloak-on"]
    res = _run_cli(args)
    if res.returncode != 0:
        return False, (res.stderr or res.stdout or "HidHideCLI 执行失败").strip()
    return True, "已屏蔽物理手柄：" + "; ".join(targets)


def uncloak() -> tuple:
    """Make the physical DualSense visible again."""
    if not find_cli():
        return False, "未找到 HidHideCLI.exe"
    res = _run_cli(["--cloak-off"])
    if res.returncode != 0:
        return False, (res.stderr or res.stdout or "HidHideCLI 执行失败").strip()
    return True, "已恢复物理手柄可见性"


def cloak_state() -> bool:
    if not find_cli():
        return False
    res = _run_cli(["--cloak-state"])
    if res.returncode != 0:
        return False
    text = (res.stdout or "").strip().lower()
    return "on" in text or "enabled" in text or "1" == text
