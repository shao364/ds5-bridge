"""Pure ctypes ViGEmBus client - creates a virtual Xbox 360 controller.

The ViGEmBus kernel driver (Nefarius) exposes a PnP device interface; there
is no `\\\\.\\VIGEMBUS` symbolic link.  Only the ten documented IOCTLs are
used here, with the exact codes and struct layouts from
Nefarius/ViGEmClient `include/ViGEm/km/BusShared.h` + `include/ViGEm/Common.h`.

If the driver is not installed the client degrades gracefully: `available`
becomes False and the app keeps running in "direct" mode.
"""

from __future__ import annotations

import ctypes as C
import ctypes.wintypes as W
import threading
from dataclasses import dataclass
from typing import Optional, Tuple

kernel32 = C.WinDLL("kernel32", use_last_error=True)
setupapi = C.WinDLL("setupapi", use_last_error=True)

GENERIC_READ = 0x80000000
GENERIC_WRITE = 0x40000000
FILE_SHARE_READ = 0x00000001
FILE_SHARE_WRITE = 0x00000002
OPEN_EXISTING = 3
FILE_ATTRIBUTE_NORMAL = 0x80
FILE_FLAG_NO_BUFFERING = 0x2000
FILE_FLAG_WRITE_THROUGH = 0x80000000
FILE_FLAG_OVERLAPPED = 0x40000000
INVALID_HANDLE_VALUE = W.HANDLE(-1).value
ERROR_INSUFFICIENT_BUFFER = 122
ERROR_IO_INCOMPLETE = 997
ERROR_OPERATION_ABORTED = 995
WAIT_OBJECT_0 = 0x00000000
WAIT_TIMEOUT = 0x00000102
WAIT_FAILED = 0xFFFFFFFF
DIGCF_PRESENT = 0x02
DIGCF_DEVICEINTERFACE = 0x10

VIGEM_COMMON_VERSION = 0x0001
VIGEM_TARGETS_MAX = 0xFFFF

# target types
XBOX360_WIRED = 0
DUALSHOCK4_WIRED = 2

# virtual device ids
XBOX360_VID, XBOX360_PID = 0x045E, 0x028E
DS4_VID, DS4_PID = 0x054C, 0x05C4

# XInput button bits
XBTN_DPAD_UP = 0x0001
XBTN_DPAD_DOWN = 0x0002
XBTN_DPAD_LEFT = 0x0004
XBTN_DPAD_RIGHT = 0x0008
XBTN_START = 0x0010
XBTN_BACK = 0x0020
XBTN_LEFT_THUMB = 0x0040
XBTN_RIGHT_THUMB = 0x0080
XBTN_LEFT_SHOULDER = 0x0100
XBTN_RIGHT_SHOULDER = 0x0200
XBTN_GUIDE = 0x0400
XBTN_A = 0x1000
XBTN_B = 0x2000
XBTN_X = 0x4000
XBTN_Y = 0x8000


class GUID(C.Structure):
    _fields_ = [
        ("Data1", C.c_ulong),
        ("Data2", C.c_ushort),
        ("Data3", C.c_ushort),
        ("Data4", C.c_ubyte * 8),
    ]


class OVERLAPPED(C.Structure):
    _fields_ = [
        ("Internal", C.c_size_t),
        ("InternalHigh", C.c_size_t),
        ("Offset", W.DWORD),
        ("OffsetHigh", W.DWORD),
        ("Pointer", C.c_void_p),
        ("hEvent", W.HANDLE),
    ]


class SP_DEVICE_INTERFACE_DATA(C.Structure):
    _fields_ = [
        ("cbSize", W.DWORD),
        ("InterfaceClassGuid", GUID),
        ("Flags", W.DWORD),
        ("Reserved", C.c_size_t),
    ]


class SP_DEVINFO_DATA(C.Structure):
    _fields_ = [
        ("cbSize", W.DWORD),
        ("ClassGuid", GUID),
        ("DevInst", W.DWORD),
        ("Reserved", C.POINTER(W.DWORD)),
    ]


# ---- ViGEm wire structures ----------------------------------------------
class VigemCheckVersion(C.Structure):
    _fields_ = [("Size", C.c_ulong), ("Version", C.c_ulong)]


class VigemWaitDeviceReady(C.Structure):
    _fields_ = [("Size", C.c_ulong), ("SerialNo", C.c_ulong)]


class VigemPluginTarget(C.Structure):
    _fields_ = [
        ("Size", C.c_ulong),
        ("SerialNo", C.c_ulong),
        ("TargetType", C.c_int),
        ("VendorId", C.c_ushort),
        ("ProductId", C.c_ushort),
    ]


class VigemUnplugTarget(C.Structure):
    _fields_ = [("Size", C.c_ulong), ("SerialNo", C.c_ulong)]


class XusbReport(C.Structure):
    _fields_ = [
        ("wButtons", C.c_ushort),
        ("bLeftTrigger", C.c_ubyte),
        ("bRightTrigger", C.c_ubyte),
        ("sThumbLX", C.c_short),
        ("sThumbLY", C.c_short),
        ("sThumbRX", C.c_short),
        ("sThumbRY", C.c_short),
    ]


class XusbSubmitReport(C.Structure):
    _fields_ = [("Size", C.c_ulong), ("SerialNo", C.c_ulong), ("Report", XusbReport)]


class XusbRequestNotification(C.Structure):
    _fields_ = [
        ("Size", C.c_ulong),
        ("SerialNo", C.c_ulong),
        ("LargeMotor", C.c_ubyte),
        ("SmallMotor", C.c_ubyte),
        ("LedNumber", C.c_ubyte),
    ]


class XusbGetUserIndex(C.Structure):
    _fields_ = [("Size", C.c_ulong), ("SerialNo", C.c_ulong), ("UserIndex", C.c_ulong)]


# ---- prototypes ----------------------------------------------------------
kernel32.CreateFileW.argtypes = [W.LPCWSTR, W.DWORD, W.DWORD, C.c_void_p,
                                 W.DWORD, W.DWORD, W.HANDLE]
kernel32.CreateFileW.restype = W.HANDLE
kernel32.CloseHandle.argtypes = [W.HANDLE]
kernel32.CloseHandle.restype = W.BOOL
kernel32.CreateEventW.argtypes = [C.c_void_p, W.BOOL, W.BOOL, W.LPCWSTR]
kernel32.CreateEventW.restype = W.HANDLE
kernel32.WaitForSingleObject.argtypes = [W.HANDLE, W.DWORD]
kernel32.WaitForSingleObject.restype = W.DWORD
kernel32.GetOverlappedResult.argtypes = [W.HANDLE, C.POINTER(OVERLAPPED),
                                          C.POINTER(W.DWORD), W.BOOL]
kernel32.GetOverlappedResult.restype = W.BOOL
kernel32.CancelIoEx.argtypes = [W.HANDLE, C.POINTER(OVERLAPPED)]
kernel32.CancelIoEx.restype = W.BOOL
kernel32.DeviceIoControl.argtypes = [W.HANDLE, W.DWORD, C.c_void_p, W.DWORD,
                                      C.c_void_p, W.DWORD, C.POINTER(W.DWORD),
                                      C.POINTER(OVERLAPPED)]
kernel32.DeviceIoControl.restype = W.BOOL

setupapi.SetupDiGetClassDevsW.argtypes = [C.POINTER(GUID), W.LPCWSTR, W.HWND,
                                          W.DWORD]
setupapi.SetupDiGetClassDevsW.restype = W.HANDLE
setupapi.SetupDiEnumDeviceInterfaces.argtypes = [
    W.HANDLE, C.POINTER(SP_DEVINFO_DATA), C.POINTER(GUID), W.DWORD,
    C.POINTER(SP_DEVICE_INTERFACE_DATA)]
setupapi.SetupDiEnumDeviceInterfaces.restype = W.BOOL
setupapi.SetupDiGetDeviceInterfaceDetailW.argtypes = [
    W.HANDLE, C.POINTER(SP_DEVICE_INTERFACE_DATA), C.c_void_p, W.DWORD,
    C.POINTER(W.DWORD), C.POINTER(SP_DEVINFO_DATA)]
setupapi.SetupDiGetDeviceInterfaceDetailW.restype = W.BOOL
setupapi.SetupDiDestroyDeviceInfoList.argtypes = [W.HANDLE]
setupapi.SetupDiDestroyDeviceInfoList.restype = W.BOOL


def _ctl_code(dev_type: int, func: int, method: int, access: int) -> int:
    return (dev_type << 16) | (access << 14) | (func << 2) | method


def _w_ioctl(func: int) -> int:
    return _ctl_code(0x22, func, 0x0, 0x2)      # METHOD_BUFFERED | FILE_WRITE_DATA


def _rw_ioctl(func: int) -> int:
    return _ctl_code(0x22, func, 0x0, 0x3)      # METHOD_BUFFERED | READ|WRITE


IOCTL_VIGEM_PLUGIN_TARGET = _w_ioctl(0x801)
IOCTL_VIGEM_UNPLUG_TARGET = _w_ioctl(0x802)
IOCTL_VIGEM_CHECK_VERSION = _w_ioctl(0x803)
IOCTL_VIGEM_WAIT_DEVICE_READY = _w_ioctl(0x804)
IOCTL_XUSB_REQUEST_NOTIFICATION = _rw_ioctl(0xA01)
IOCTL_XUSB_SUBMIT_REPORT = _w_ioctl(0xA02)
IOCTL_XUSB_GET_USER_INDEX = _rw_ioctl(0xA07)

# GUID_DEVINTERFACE_BUSENUM_VIGEM
GUID_BUSENUM_VIGEM = GUID()
_guid_TEXT = "{96E42B22-F5E9-42F8-B043-ED0F932F014F}"


def _guid_from_text(text: str) -> GUID:
    g = GUID()
    parts = text.strip("{}").split("-")
    g.Data1 = int(parts[0], 16)
    g.Data2 = int(parts[1], 16)
    g.Data3 = int(parts[2], 16)
    raw = bytes.fromhex(parts[3]) + bytes.fromhex(parts[4])
    for i, b in enumerate(raw):
        g.Data4[i] = b
    return g


GUID_BUSENUM_VIGEM = _guid_from_text(_guid_TEXT)


def find_vigem_bus_path() -> Optional[str]:
    """Enumerate the ViGEmBus PnP device interface."""
    hinfo = setupapi.SetupDiGetClassDevsW(
        C.byref(GUID_BUSENUM_VIGEM), None, None,
        DIGCF_PRESENT | DIGCF_DEVICEINTERFACE)
    if hinfo == INVALID_HANDLE_VALUE:
        return None
    detail_cb = 8 if C.sizeof(C.c_void_p) == 8 else 6
    try:
        index = 0
        while True:
            iface = SP_DEVICE_INTERFACE_DATA()
            iface.cbSize = C.sizeof(SP_DEVICE_INTERFACE_DATA)
            if not setupapi.SetupDiEnumDeviceInterfaces(
                    hinfo, None, C.byref(GUID_BUSENUM_VIGEM), index,
                    C.byref(iface)):
                break
            index += 1
            needed = W.DWORD(0)
            setupapi.SetupDiGetDeviceInterfaceDetailW(
                hinfo, C.byref(iface), None, 0, C.byref(needed), None)
            if needed.value == 0:
                continue
            buf = C.create_string_buffer(needed.value)
            C.memmove(buf, C.byref(C.c_ulong(detail_cb)), C.sizeof(C.c_ulong))
            if not setupapi.SetupDiGetDeviceInterfaceDetailW(
                    hinfo, C.byref(iface), buf, needed, C.byref(needed), None):
                continue
            path = buf.raw[4:].decode("utf-16-le", errors="ignore").split("\x00")[0]
            if path:
                return path
        return None
    finally:
        setupapi.SetupDiDestroyDeviceInfoList(hinfo)


@dataclass
class VigemOutput:
    """Rumble / player LED feedback coming back from the game."""
    large_motor: int = 0
    small_motor: int = 0
    led: int = 0


class VigemError(RuntimeError):
    pass


class VigemBus:
    """Virtual Xbox 360 controller over the ViGEmBus driver."""

    def __init__(self) -> None:
        self._handle: Optional[W.HANDLE] = None
        self._serial = 0
        self._lock = threading.Lock()
        self._user_index = -1
        self.available = False
        self.error: Optional[str] = None

    # -- lifecycle ----------------------------------------------------
    def open(self) -> bool:
        """Try to attach to ViGEmBus.  Never raises."""
        path = find_vigem_bus_path()
        if not path:
            self.error = ("未检测到 ViGEmBus 虚拟手柄总线（内核驱动未安装）。"
                          "请运行 setup_drivers.ps1 以管理员身份安装。")
            return False
        handle = kernel32.CreateFileW(
            path, GENERIC_READ | GENERIC_WRITE,
            FILE_SHARE_READ | FILE_SHARE_WRITE, None, OPEN_EXISTING,
            FILE_ATTRIBUTE_NORMAL | FILE_FLAG_NO_BUFFERING |
            FILE_FLAG_WRITE_THROUGH | FILE_FLAG_OVERLAPPED, None)
        if handle == INVALID_HANDLE_VALUE:
            self.error = f"无法打开 ViGEmBus 设备：{C.get_last_error()}"
            return False
        self._handle = handle

        ver = VigemCheckVersion()
        ver.Size = C.sizeof(VigemCheckVersion)
        ver.Version = VIGEM_COMMON_VERSION
        # METHOD_BUFFERED: the driver returns the negotiated version in the
        # same buffer, so in and out must point at the same structure.
        if not self._ioctl(IOCTL_VIGEM_CHECK_VERSION, ver, ver, C.sizeof(ver)):
            self.error = "ViGEmBus 版本检查失败（驱动过旧或被占用）"
            self.close()
            return False
        self.available = True
        return True

    def close(self) -> None:
        if self._handle is not None:
            try:
                self.unplug()
            except Exception:
                pass
            kernel32.CloseHandle(self._handle)
            self._handle = None
        self.available = False

    # -- low level ----------------------------------------------------
    def _ioctl(self, code: int, inbuf, outbuf, outlen: int = 0,
               timeout_ms: int = 2000) -> bool:
        if self._handle is None:
            raise VigemError("ViGEm bus not open")
        event = kernel32.CreateEventW(None, True, False, None)
        ol = OVERLAPPED()
        ol.hEvent = event
        transferred = W.DWORD(0)
        try:
            ok = kernel32.DeviceIoControl(
                self._handle, code,
                C.byref(inbuf) if inbuf is not None else None,
                C.sizeof(inbuf) if inbuf is not None else 0,
                C.byref(outbuf) if outbuf is not None else None,
                outlen,
                C.byref(transferred), C.byref(ol))
            if not ok:
                err = C.get_last_error()
                if err == ERROR_IO_INCOMPLETE:
                    wait = kernel32.WaitForSingleObject(event, timeout_ms)
                    if wait == WAIT_TIMEOUT:
                        kernel32.CancelIoEx(self._handle, C.byref(ol))
                        kernel32.GetOverlappedResult(self._handle, C.byref(ol),
                                                     C.byref(transferred), True)
                        return False
                    if wait != WAIT_OBJECT_0:
                        return False
                elif err != ERROR_OPERATION_ABORTED:
                    raise VigemError(f"DeviceIoControl 0x{code:08X} failed: {err}")
            if not kernel32.GetOverlappedResult(self._handle, C.byref(ol),
                                                C.byref(transferred), True):
                return False
            return True
        finally:
            kernel32.CloseHandle(event)

    # -- api ----------------------------------------------------------
    def create_x360(self) -> int:
        """Create a virtual Xbox 360 controller, returns the serial number."""
        if not self.available:
            raise VigemError("ViGEmBus not available")
        with self._lock:
            self._serial = (self._serial % VIGEM_TARGETS_MAX) + 1
            serial = self._serial
        req = VigemPluginTarget()
        req.Size = C.sizeof(VigemPluginTarget)
        req.SerialNo = serial
        req.TargetType = XBOX360_WIRED
        req.VendorId = XBOX360_VID
        req.ProductId = XBOX360_PID
        if not self._ioctl(IOCTL_VIGEM_PLUGIN_TARGET, req, None, 0):
            raise VigemError("创建虚拟 Xbox 360 手柄失败")

        ready = VigemWaitDeviceReady()
        ready.Size = C.sizeof(VigemWaitDeviceReady)
        ready.SerialNo = serial
        # Pre-1.17 drivers reject this call; that is not fatal.
        self._ioctl(IOCTL_VIGEM_WAIT_DEVICE_READY, ready, None, 0, 1000)

        idx = XusbGetUserIndex()
        idx.Size = C.sizeof(XusbGetUserIndex)
        idx.SerialNo = serial
        if self._ioctl(IOCTL_XUSB_GET_USER_INDEX, idx, idx, C.sizeof(idx)):
            self._user_index = int(idx.UserIndex)
        return serial

    def unplug(self) -> None:
        if self._handle is None or self._serial == 0:
            return
        req = VigemUnplugTarget()
        req.Size = C.sizeof(VigemUnplugTarget)
        req.SerialNo = self._serial
        try:
            self._ioctl(IOCTL_VIGEM_UNPLUG_TARGET, req, None, 0)
        finally:
            self._serial = 0

    def submit_xinput(self, buttons: int, lt: int, rt: int,
                      lx: int, ly: int, rx: int, ry: int) -> bool:
        """Push one XInput frame to the virtual controller."""
        if self._handle is None or self._serial == 0:
            return False
        rep = XusbSubmitReport()
        rep.Size = C.sizeof(XusbSubmitReport)
        rep.SerialNo = self._serial
        rep.Report.wButtons = buttons & 0xFFFF
        rep.Report.bLeftTrigger = max(0, min(255, int(lt)))
        rep.Report.bRightTrigger = max(0, min(255, int(rt)))
        rep.Report.sThumbLX = max(-32768, min(32767, int(lx)))
        rep.Report.sThumbLY = max(-32768, min(32767, int(ly)))
        rep.Report.sThumbRX = max(-32768, min(32767, int(rx)))
        rep.Report.sThumbRY = max(-32768, min(32767, int(ry)))
        return self._ioctl(IOCTL_XUSB_SUBMIT_REPORT, rep, None, 0, 500)

    def request_output(self, timeout_ms: int = 500) -> Optional[VigemOutput]:
        """Wait for rumble / LED output coming from the game."""
        if self._handle is None or self._serial == 0:
            return None
        req = XusbRequestNotification()
        req.Size = C.sizeof(XusbRequestNotification)
        req.SerialNo = self._serial
        if not self._ioctl(IOCTL_XUSB_REQUEST_NOTIFICATION, req, req,
                           C.sizeof(req), timeout_ms):
            return None
        return VigemOutput(req.LargeMotor, req.SmallMotor, req.LedNumber)

    @property
    def user_index(self) -> int:
        return self._user_index


def vigem_installed() -> bool:
    """True when the ViGEmBus driver exposes its device interface."""
    return find_vigem_bus_path() is not None
