"""Pure ctypes Win32 HID transport for the DualSense.

No third party dependency on purpose: the client must run on a bare
Windows + Python install.  Everything here talks to hid.dll / setupapi.dll
directly.

The DualSense exposes exactly one HID interface over USB (usage page
0x0001 / usage 0x0005), so enumeration is simple: filter GUID_DEVINTERFACE_HID
by vendor/product id.
"""

from __future__ import annotations

import ctypes as C
import ctypes.wintypes as W
import threading
from dataclasses import dataclass
from typing import List, Optional

from protocol import (
    IN_LEN_USB,
    IN_REPORT_USB,
    OUT_LEN_USB,
    PID_DUALSENSE,
    PID_DUALSENSE_EDGE,
    VID_SONY,
)

kernel32 = C.WinDLL("kernel32", use_last_error=True)
setupapi = C.WinDLL("setupapi", use_last_error=True)
hid = C.WinDLL("hid", use_last_error=True)

GENERIC_READ = 0x80000000
GENERIC_WRITE = 0x40000000
FILE_SHARE_READ = 0x00000001
FILE_SHARE_WRITE = 0x00000002
OPEN_EXISTING = 3
FILE_FLAG_OVERLAPPED = 0x40000000
INVALID_HANDLE_VALUE = W.HANDLE(-1).value
ERROR_INSUFFICIENT_BUFFER = 122
ERROR_OPERATION_ABORTED = 995
ERROR_IO_INCOMPLETE = 997
WAIT_OBJECT_0 = 0x00000000
WAIT_TIMEOUT = 0x00000102
WAIT_FAILED = 0xFFFFFFFF
INFINITE = 0xFFFFFFFF

DIGCF_PRESENT = 0x02
DIGCF_DEVICEINTERFACE = 0x10
DIGCF_ALLCLASSES = 0x100
THREAD_TERMINATE = 0x0001


class GUID(C.Structure):
    _fields_ = [
        ("Data1", C.c_ulong),
        ("Data2", C.c_ushort),
        ("Data3", C.c_ushort),
        ("Data4", C.c_ubyte * 8),
    ]

    def __str__(self) -> str:
        return "{%08X-%04X-%04X-%02X%02X-%02X%02X%02X%02X%02X%02X}" % (
            self.Data1, self.Data2, self.Data3,
            self.Data4[0], self.Data4[1], self.Data4[2], self.Data4[3],
            self.Data4[4], self.Data4[5], self.Data4[6], self.Data4[7],
        )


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


class OVERLAPPED(C.Structure):
    _fields_ = [
        ("Internal", C.c_size_t),
        ("InternalHigh", C.c_size_t),
        ("Offset", W.DWORD),
        ("OffsetHigh", W.DWORD),
        ("Pointer", C.c_void_p),
        ("hEvent", W.HANDLE),
    ]


class HIDP_CAPS(C.Structure):
    _fields_ = [
        ("Usage", W.USHORT),
        ("UsagePage", W.USHORT),
        ("InputReportByteLength", W.USHORT),
        ("OutputReportByteLength", W.USHORT),
        ("FeatureReportByteLength", W.USHORT),
        ("Reserved", W.USHORT * 17),
        ("NumberLinkCollectionNodes", W.USHORT),
        ("NumberInputButtonCaps", W.USHORT),
        ("NumberInputValueCaps", W.USHORT),
        ("NumberInputDataIndices", W.USHORT),
        ("NumberOutputButtonCaps", W.USHORT),
        ("NumberOutputValueCaps", W.USHORT),
        ("NumberOutputDataIndices", W.USHORT),
        ("NumberFeatureButtonCaps", W.USHORT),
        ("NumberFeatureValueCaps", W.USHORT),
        ("NumberFeatureDataIndices", W.USHORT),
    ]


class HIDD_ATTRIBUTES(C.Structure):
    _fields_ = [
        ("Size", W.USHORT),
        ("VendorID", W.USHORT),
        ("ProductID", W.USHORT),
        ("VersionNumber", W.USHORT),
    ]


# --------------------------------------------------------------------------
# prototypes
# --------------------------------------------------------------------------
kernel32.CreateFileW.argtypes = [
    W.LPCWSTR, W.DWORD, W.DWORD, C.c_void_p, W.DWORD, W.DWORD, W.HANDLE]
kernel32.CreateFileW.restype = W.HANDLE
kernel32.ReadFile.argtypes = [W.HANDLE, C.c_void_p, W.DWORD,
                              C.POINTER(W.DWORD), C.POINTER(OVERLAPPED)]
kernel32.ReadFile.restype = W.BOOL
kernel32.WriteFile.argtypes = [W.HANDLE, C.c_void_p, W.DWORD,
                               C.POINTER(W.DWORD), C.POINTER(OVERLAPPED)]
kernel32.WriteFile.restype = W.BOOL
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
kernel32.GetCurrentThreadId.argtypes = []
kernel32.GetCurrentThreadId.restype = W.DWORD
kernel32.OpenThread.argtypes = [W.DWORD, W.BOOL, W.DWORD]
kernel32.OpenThread.restype = W.HANDLE
kernel32.CancelSynchronousIo.argtypes = [W.HANDLE]
kernel32.CancelSynchronousIo.restype = W.BOOL
kernel32.ResetEvent.argtypes = [W.HANDLE]
kernel32.ResetEvent.restype = W.BOOL

setupapi.SetupDiGetClassDevsW.argtypes = [C.POINTER(GUID), W.LPCWSTR, W.HWND, W.DWORD]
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
setupapi.SetupDiGetDeviceInstanceIdW.argtypes = [
    W.HANDLE, C.POINTER(SP_DEVINFO_DATA), W.LPWSTR, W.DWORD, C.POINTER(W.DWORD)]
setupapi.SetupDiGetDeviceInstanceIdW.restype = W.BOOL
setupapi.SetupDiEnumDeviceInfo.argtypes = [
    W.HANDLE, W.DWORD, C.POINTER(SP_DEVINFO_DATA)]
setupapi.SetupDiEnumDeviceInfo.restype = W.BOOL

hid.HidD_GetHidGuid.argtypes = [C.POINTER(GUID)]
hid.HidD_GetHidGuid.restype = None
hid.HidD_GetAttributes.argtypes = [C.POINTER(HIDD_ATTRIBUTES), W.HANDLE]
hid.HidD_GetAttributes.restype = W.BOOL
hid.HidD_GetProductString.argtypes = [W.HANDLE, W.LPWSTR, W.ULONG]
hid.HidD_GetProductString.restype = W.BOOL
hid.HidD_GetManufacturerString.argtypes = [W.HANDLE, W.LPWSTR, W.ULONG]
hid.HidD_GetManufacturerString.restype = W.BOOL
hid.HidD_GetSerialNumberString.argtypes = [W.HANDLE, W.LPWSTR, W.ULONG]
hid.HidD_GetSerialNumberString.restype = W.BOOL
hid.HidD_GetFeature.argtypes = [W.HANDLE, C.c_void_p, W.ULONG]
hid.HidD_GetFeature.restype = W.BOOL
hid.HidD_SetFeature.argtypes = [W.HANDLE, C.c_void_p, W.ULONG]
hid.HidD_SetFeature.restype = W.BOOL
hid.HidD_GetPreparsedData.argtypes = [W.HANDLE, C.POINTER(C.c_void_p)]
hid.HidD_GetPreparsedData.restype = W.BOOL
hid.HidD_FreePreparsedData.argtypes = [C.c_void_p]
hid.HidD_FreePreparsedData.restype = W.BOOL
hid.HidP_GetCaps.argtypes = [C.c_void_p, C.POINTER(HIDP_CAPS)]
hid.HidP_GetCaps.restype = C.c_long


def hid_guid() -> GUID:
    g = GUID()
    hid.HidD_GetHidGuid(C.byref(g))
    return g


# GUID_DEVCLASS_HIDCLASS
GUID_DEVCLASS_HIDCLASS = GUID()
GUID_DEVCLASS_HIDCLASS.Data1 = 0x745A17A0
GUID_DEVCLASS_HIDCLASS.Data2 = 0x74D3
GUID_DEVCLASS_HIDCLASS.Data3 = 0x11D0
GUID_DEVCLASS_HIDCLASS.Data4 = (C.c_ubyte * 8)(0xB6, 0xFE, 0x00, 0xA0,
                                                0xC9, 0x0F, 0x57, 0xDA)


@dataclass
class HidDeviceInfo:
    path: str
    vendor_id: int
    product_id: int
    usage_page: int
    usage: int
    product: str = ""
    manufacturer: str = ""
    serial: str = ""
    instance_id: str = ""
    input_report_len: int = 0
    output_report_len: int = 0

    @property
    def is_dualsense(self) -> bool:
        return (self.vendor_id == VID_SONY and
                self.product_id in (PID_DUALSENSE, PID_DUALSENSE_EDGE))

    @property
    def is_edge(self) -> bool:
        return self.product_id == PID_DUALSENSE_EDGE

    @property
    def is_gamepad(self) -> bool:
        """Usage page Generic Desktop / usage Gamepad."""
        return self.usage_page == 0x0001 and self.usage == 0x0005

    @property
    def device_instance_id(self) -> str:
        """HID\\VID_xxxx&PID_yyyy&MI_zz\\<instance> form used by HidHide."""
        return self.instance_id


def parse_vid_pid_from_path(path: str) -> tuple:
    """Pull VID/PID out of a device interface path.

    Windows device interface paths look like
    ``\\\\?\\hid#vid_054c&pid_0ce6&mi_00#7&1234&0&0000#{4d1e55b2-...}``
    and always carry the ids, even when HidD_GetAttributes reports 0.
    """
    import re
    low = path.lower()
    vid = pid = 0
    m = re.search(r"vid_([0-9a-f]{4})", low)
    if m:
        vid = int(m.group(1), 16)
    m = re.search(r"pid_([0-9a-f]{4})", low)
    if m:
        pid = int(m.group(1), 16)
    return vid, pid


def _instance_id_for_path(path: str, instance_ids: List[str]) -> str:
    """Match a HID interface path against known device instance ids.

    `HID\\VID_054C&PID_0CE6&MI_03\\7&3AC7BE52&0&0000` corresponds to the
    interface path `\\?\\hid#vid_054c&pid_0ce6&mi_03#7&3ac7be52&0&0000#{...}`
    """
    low = path.lower().split("{")[0].rstrip("#")
    for inst in instance_ids:
        if "\\" not in inst:
            continue
        head, tail = inst.split("\\", 1)
        key = f"{head.lower()}\\{tail.lower()}".replace("\\", "#")
        if key in low:
            return inst
    return ""


def enumerate_hid_devices(sony_only: bool = False) -> List[HidDeviceInfo]:
    """Enumerate present HID device interfaces."""
    out: List[HidDeviceInfo] = []
    guid = hid_guid()
    hinfo = setupapi.SetupDiGetClassDevsW(
        C.byref(guid), None, None, DIGCF_PRESENT | DIGCF_DEVICEINTERFACE)
    if hinfo == INVALID_HANDLE_VALUE:
        return out

    detail_cb = 8 if C.sizeof(C.c_void_p) == 8 else 6

    # Collect device instance ids (HidHide blacklists by instance path).
    # Device instances are enumerated from the HID class device set - the
    # interface enumeration above only yields interfaces, not devnodes.
    instance_ids: List[str] = []
    hdev = setupapi.SetupDiGetClassDevsW(C.byref(GUID_DEVCLASS_HIDCLASS),
                                         None, None, DIGCF_PRESENT)
    if hdev != INVALID_HANDLE_VALUE:
        di_index = 0
        while True:
            devinfo = SP_DEVINFO_DATA()
            devinfo.cbSize = C.sizeof(SP_DEVINFO_DATA)
            if not setupapi.SetupDiEnumDeviceInfo(hdev, di_index, C.byref(devinfo)):
                break
            di_index += 1
            size = W.DWORD(0)
            setupapi.SetupDiGetDeviceInstanceIdW(hdev, C.byref(devinfo), None, 0,
                                                C.byref(size))
            if size.value == 0:
                continue
            idbuf = C.create_unicode_buffer(size.value)
            if setupapi.SetupDiGetDeviceInstanceIdW(hdev, C.byref(devinfo), idbuf,
                                                   size.value, C.byref(size)):
                instance_ids.append(idbuf.value)
        setupapi.SetupDiDestroyDeviceInfoList(hdev)

    index = 0
    try:
        while True:
            iface = SP_DEVICE_INTERFACE_DATA()
            iface.cbSize = C.sizeof(SP_DEVICE_INTERFACE_DATA)
            if not setupapi.SetupDiEnumDeviceInterfaces(
                    hinfo, None, C.byref(guid), index, C.byref(iface)):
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

            raw = buf.raw[4:]
            path = raw.decode("utf-16-le", errors="ignore").split("\x00")[0]
            if not path:
                continue

            handle = kernel32.CreateFileW(
                path, GENERIC_READ | GENERIC_WRITE,
                FILE_SHARE_READ | FILE_SHARE_WRITE, None,
                OPEN_EXISTING, 0, None)
            if handle == INVALID_HANDLE_VALUE:
                handle = kernel32.CreateFileW(
                    path, GENERIC_READ,
                    FILE_SHARE_READ | FILE_SHARE_WRITE, None,
                    OPEN_EXISTING, 0, None)
            if handle == INVALID_HANDLE_VALUE:
                continue
            try:
                attrs = HIDD_ATTRIBUTES()
                attrs.Size = C.sizeof(HIDD_ATTRIBUTES)
                got_attrs = bool(hid.HidD_GetAttributes(C.byref(attrs), handle))
                vid, pid = (attrs.VendorID, attrs.ProductID) if got_attrs else (0, 0)
                if not vid or not pid:
                    vid, pid = parse_vid_pid_from_path(path)
                info = HidDeviceInfo(
                    path=path,
                    vendor_id=vid,
                    product_id=pid,
                    usage_page=0,
                    usage=0,
                    instance_id=_instance_id_for_path(path, instance_ids),
                )
                preparsed = C.c_void_p()
                if hid.HidD_GetPreparsedData(handle, C.byref(preparsed)) and preparsed:
                    caps = HIDP_CAPS()
                    if hid.HidP_GetCaps(preparsed, C.byref(caps)) == 0x00110000:
                        info.usage_page = caps.UsagePage
                        info.usage = caps.Usage
                        info.input_report_len = caps.InputReportByteLength
                        info.output_report_len = caps.OutputReportByteLength
                    hid.HidD_FreePreparsedData(preparsed)
                buf2 = C.create_unicode_buffer(256)
                if hid.HidD_GetProductString(handle, buf2, 512):
                    info.product = buf2.value
                buf3 = C.create_unicode_buffer(256)
                if hid.HidD_GetManufacturerString(handle, buf3, 512):
                    info.manufacturer = buf3.value
                buf4 = C.create_unicode_buffer(256)
                if hid.HidD_GetSerialNumberString(handle, buf4, 512):
                    info.serial = buf4.value.strip()
            finally:
                kernel32.CloseHandle(handle)

            if sony_only and not info.is_dualsense:
                continue
            out.append(info)
    finally:
        setupapi.SetupDiDestroyDeviceInfoList(hinfo)
    return out


class DualSenseDevice:
    """An opened DualSense HID handle.

    Two separate synchronous handles are used:
      * _h_read  - blocking ReadFile (returns as soon as a report arrives)
      * _h_write - WriteFile / feature reports, so a GUI thread never has to
        wait behind the reader thread's blocking read.

    Overlapped reads were avoided on purpose: on several Windows builds the
    HID stack completes the request but never signals the OVERLAPPED event,
    which makes every pending read burn its full timeout.
    """

    def __init__(self, info: HidDeviceInfo) -> None:
        self.info = info
        self._h_read: Optional[W.HANDLE] = None
        self._h_write: Optional[W.HANDLE] = None
        self._reader_tid: Optional[int] = None
        self._closed = False

    # -- lifecycle ----------------------------------------------------
    def open(self) -> "DualSenseDevice":
        h_read = kernel32.CreateFileW(
            self.info.path, GENERIC_READ,
            FILE_SHARE_READ | FILE_SHARE_WRITE, None,
            OPEN_EXISTING, 0, None)
        if h_read == INVALID_HANDLE_VALUE:
            raise OSError(C.get_last_error(),
                          f"CreateFile(read) failed for {self.info.path}")
        self._h_read = h_read

        h_write = kernel32.CreateFileW(
            self.info.path, GENERIC_WRITE,
            FILE_SHARE_READ | FILE_SHARE_WRITE, None,
            OPEN_EXISTING, 0, None)
        self._h_write = h_write if h_write != INVALID_HANDLE_VALUE else h_read
        return self

    def mark_reader_thread(self) -> None:
        """Called from the thread that performs the blocking reads."""
        self._reader_tid = kernel32.GetCurrentThreadId()

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        self._cancel_pending_read()
        for h in (self._h_write, self._h_read):
            if h is not None and h != INVALID_HANDLE_VALUE:
                kernel32.CloseHandle(h)
        self._h_write = None
        self._h_read = None

    def _cancel_pending_read(self) -> None:
        """Unblock a reader thread stuck in ReadFile."""
        if self._reader_tid is None or self._h_read is None:
            return
        thread = kernel32.OpenThread(THREAD_TERMINATE, False, self._reader_tid)
        if thread:
            kernel32.CancelSynchronousIo(thread)
            kernel32.CloseHandle(thread)

    def __enter__(self) -> "DualSenseDevice":
        return self.open()

    def __exit__(self, *exc) -> None:
        self.close()

    # -- io -----------------------------------------------------------
    def read_report(self, timeout_ms: Optional[int] = None) -> Optional[bytes]:
        """Blocking read of one input report.

        Returns as soon as the controller sends the next report (typically
        within a few milliseconds).  Returns None when the read was
        cancelled because the device is closing.
        """
        if self._h_read is None:
            raise OSError("device not open")
        buf = C.create_string_buffer(IN_LEN_USB)
        read = W.DWORD(0)
        ok = kernel32.ReadFile(self._h_read, buf, IN_LEN_USB,
                               C.byref(read), None)
        if not ok:
            err = C.get_last_error()
            if err == ERROR_OPERATION_ABORTED:
                return None
            raise OSError(err, "ReadFile failed")
        if read.value == 0:
            return None
        return buf.raw[:read.value]

    def write_output(self, data: bytes) -> int:
        """Write an output report (48 bytes, report id included)."""
        if self._h_write is None:
            raise OSError("device not open")
        if len(data) > OUT_LEN_USB:
            data = data[:OUT_LEN_USB]
        written = W.DWORD(0)
        ok = kernel32.WriteFile(self._h_write, data, len(data),
                                C.byref(written), None)
        if not ok:
            raise OSError(C.get_last_error(), "WriteFile failed")
        return written.value

    # -- feature reports ----------------------------------------------
    def get_feature(self, report_id: int, length: int) -> Optional[bytes]:
        if self._h_write is None:
            raise OSError("device not open")
        buf = C.create_string_buffer(length)
        buf[0] = report_id
        if not hid.HidD_GetFeature(self._h_write, buf, length):
            return None
        return buf.raw[:length]

    def set_feature(self, data: bytes) -> bool:
        if self._h_write is None:
            raise OSError("device not open")
        return bool(hid.HidD_SetFeature(self._h_write, data, len(data)))


def find_dualsense(sony_only: bool = True) -> List[HidDeviceInfo]:
    return enumerate_hid_devices(sony_only=sony_only)
