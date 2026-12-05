"""通过 USB 设备描述符读取序列号（iSerialNumber 字符串描述符）。

WebHID 的 device.serialNumber 走的就是这条路径；HidD_GetSerialNumberString 读的是
HID 字符串描述符，DualSense 上通常为空。本模块用 SetupAPI 定位 HID 设备节点，
向上找到复合 USB 设备与它的 hub，再向 hub 发送 IOCTL 取回设备字符串描述符。
"""
from __future__ import annotations

import ctypes as C
import ctypes.wintypes as W

kernel32 = C.WinDLL("kernel32", use_last_error=True)
setupapi = C.WinDLL("setupapi", use_last_error=True)
cfgmgr32 = C.WinDLL("cfgmgr32", use_last_error=True)

INVALID_HANDLE_VALUE = W.HANDLE(-1).value
DIGCF_PRESENT = 0x00000002
DIGCF_DEVICEINTERFACE = 0x00000010
ERROR_SUCCESS = 0

GENERIC_WRITE = 0x40000000
FILE_ANY_ACCESS = 0
METHOD_BUFFERED = 0
FILE_DEVICE_USB = 0x00000022


class GUID(C.Structure):
    _fields_ = [("Data1", W.DWORD), ("Data2", W.WORD), ("Data3", W.WORD),
                ("Data4", C.c_ubyte * 8)]

    def __str__(self):
        d = self.Data4
        return ("{%08X-%04X-%04X-%02X%02X-%02X%02X%02X%02X%02X%02X}" %
                (self.Data1, self.Data2, self.Data3, d[0], d[1], d[2], d[3],
                 d[4], d[5], d[6], d[7]))


def _guid(s: str) -> GUID:
    s = s.strip("{}")
    p = s.split("-")
    g = GUID()
    g.Data1 = int(p[0], 16)
    g.Data2 = int(p[1], 16)
    g.Data3 = int(p[2], 16)
    tail = p[3] + p[4]
    g.Data4 = (C.c_ubyte * 8)(*[int(tail[i:i + 2], 16) for i in range(0, 16, 2)])
    return g


GUID_DEVINTERFACE_HID = _guid("{4D1E55B2-F16F-11CF-88CB-001111000030}")
GUID_DEVINTERFACE_USB_HUB = _guid("{F18A0E88-C30C-11D0-8815-00A0C906BED1}")


class SP_DEVICE_INTERFACE_DATA(C.Structure):
    _fields_ = [("cbSize", W.DWORD), ("InterfaceClassGuid", GUID),
                ("Flags", W.DWORD), ("Reserved", C.POINTER(C.c_void_p))]


class SP_DEVICE_INTERFACE_DETAIL_DATA_W(C.Structure):
    _fields_ = [("cbSize", W.DWORD), ("DevicePath", C.c_wchar * 1)]


class SP_DEVINFO_DATA(C.Structure):
    _fields_ = [("cbSize", W.DWORD), ("ClassGuid", GUID), ("DevInst", W.DWORD),
                ("Reserved", C.POINTER(C.c_void_p))]


setupapi.SetupDiGetClassDevsW.restype = C.c_void_p
setupapi.SetupDiGetClassDevsW.argtypes = [C.POINTER(GUID), W.LPCWSTR, W.HWND, W.DWORD]
setupapi.SetupDiEnumDeviceInterfaces.restype = W.BOOL
setupapi.SetupDiEnumDeviceInterfaces.argtypes = [C.c_void_p, C.c_void_p,
    C.POINTER(GUID), W.DWORD, C.POINTER(SP_DEVICE_INTERFACE_DATA)]
setupapi.SetupDiGetDeviceInterfaceDetailW.restype = W.BOOL
setupapi.SetupDiGetDeviceInterfaceDetailW.argtypes = [C.c_void_p,
    C.POINTER(SP_DEVICE_INTERFACE_DATA), C.c_void_p, W.DWORD, C.POINTER(W.DWORD),
    C.POINTER(SP_DEVINFO_DATA)]
setupapi.SetupDiDestroyDeviceInfoList.argtypes = [C.c_void_p]
setupapi.SetupDiOpenDevRegKey.restype = W.HKEY
setupapi.SetupDiOpenDevRegKey.argtypes = [C.c_void_p, C.POINTER(SP_DEVINFO_DATA),
    W.DWORD, W.DWORD, W.DWORD, W.DWORD]

cfgmgr32.CM_Get_Parent.restype = C.c_long
cfgmgr32.CM_Get_Parent.argtypes = [C.POINTER(W.DWORD), W.DWORD, W.ULONG]
cfgmgr32.CM_Get_Device_IDW.restype = C.c_long
cfgmgr32.CM_Get_Device_IDW.argtypes = [W.DWORD, C.c_wchar_p, W.DWORD, W.ULONG]
cfgmgr32.CM_Get_Device_Interface_ListW.restype = C.c_long
cfgmgr32.CM_Get_Device_Interface_ListW.argtypes = [C.POINTER(GUID), C.c_wchar_p,
                                                   C.c_wchar_p, W.ULONG, W.ULONG]
cfgmgr32.CM_Get_Device_Interface_List_SizeW.restype = C.c_long
cfgmgr32.CM_Get_Device_Interface_List_SizeW.argtypes = [C.POINTER(W.ULONG),
                                                        C.POINTER(GUID), C.c_wchar_p, W.ULONG]

kernel32.CreateFileW.restype = W.HANDLE
kernel32.CreateFileW.argtypes = [W.LPCWSTR, W.DWORD, W.DWORD, C.c_void_p,
    W.DWORD, W.DWORD, W.HANDLE]
kernel32.DeviceIoControl.restype = W.BOOL
kernel32.DeviceIoControl.argtypes = [W.HANDLE, W.DWORD, C.c_void_p, W.DWORD,
    C.c_void_p, W.DWORD, C.POINTER(W.DWORD), C.c_void_p]
kernel32.CloseHandle.argtypes = [W.HANDLE]


def _ctl_code(device, function, access, method):
    return (device << 16) | (access << 14) | (function << 2) | method


# USB hub IOCTLs
IOCTL_USB_GET_NODE_INFORMATION = _ctl_code(FILE_DEVICE_USB, 0x803, FILE_ANY_ACCESS, METHOD_BUFFERED)
IOCTL_USB_GET_NODE_CONNECTION_INFORMATION_EX = _ctl_code(FILE_DEVICE_USB, 0x804, FILE_ANY_ACCESS, METHOD_BUFFERED)
IOCTL_USB_GET_DESCRIPTOR_FROM_NODE_CONNECTION = _ctl_code(FILE_DEVICE_USB, 0x806, FILE_ANY_ACCESS, METHOD_BUFFERED)

USB_REQUEST_GET_DESCRIPTOR = 0x06
DESC_STRING = 0x03


class USB_NODE_INFORMATION(C.Structure):
    _fields_ = [("NodeType", W.ULONG), ("NodeInfo", C.c_byte * 384)]


class USB_DEVICE_DESCRIPTOR(C.Structure):
    _fields_ = [("bLength", C.c_ubyte), ("bDescriptorType", C.c_ubyte),
                ("bcdUSB", W.WORD), ("bDeviceClass", C.c_ubyte),
                ("bDeviceSubClass", C.c_ubyte), ("bDeviceProtocol", C.c_ubyte),
                ("bMaxPacketSize0", C.c_ubyte), ("idVendor", W.WORD),
                ("idProduct", W.WORD), ("bcdDevice", W.WORD),
                ("iManufacturer", C.c_ubyte), ("iProduct", C.c_ubyte),
                ("iSerialNumber", C.c_ubyte), ("bNumConfigurations", C.c_ubyte)]


class USB_NODE_CONNECTION_INFORMATION_EX(C.Structure):
    _fields_ = [("PortNumber", W.ULONG), ("DeviceDescriptor", USB_DEVICE_DESCRIPTOR),
                ("CurrentConfigurationValue", C.c_ubyte), ("Speed", W.ULONG),
                ("DeviceIsHub", W.BOOL), ("DeviceAddress", W.ULONG),
                ("NumberOfOpenPipes", W.ULONG), ("ConnectionStatus", W.ULONG),
                ("PipeList", C.c_byte * (20 * 32))]


class USB_DESCRIPTOR_REQUEST(C.Structure):
    _fields_ = [("Length", W.ULONG), ("InterfaceNumber", W.ULONG),
                ("ConnectionIndex", W.ULONG), ("bmRequest", C.c_ubyte),
                ("bRequest", C.c_ubyte), ("wValue", W.WORD), ("wIndex", W.WORD),
                ("wLength", W.WORD), ("Data", C.c_byte * 4096)]


def _hid_devinst_for_path(hid_path: str):
    hdi = setupapi.SetupDiGetClassDevsW(C.byref(GUID_DEVINTERFACE_HID), None, None,
                                        DIGCF_PRESENT | DIGCF_DEVICEINTERFACE)
    if hdi == C.c_void_p(-1).value or hdi is None:
        return None
    try:
        idx = 0
        ifdata = SP_DEVICE_INTERFACE_DATA()
        ifdata.cbSize = C.sizeof(ifdata)
        while setupapi.SetupDiEnumDeviceInterfaces(hdi, None, C.byref(GUID_DEVINTERFACE_HID),
                                                   idx, C.byref(ifdata)):
            size = W.DWORD(0)
            devinfo = SP_DEVINFO_DATA()
            devinfo.cbSize = C.sizeof(devinfo)
            # 第一次调用取所需大小，通常返回 FALSE + ERROR_INSUFFICIENT_BUFFER
            setupapi.SetupDiGetDeviceInterfaceDetailW(hdi, C.byref(ifdata), None, 0,
                                                      C.byref(size), C.byref(devinfo))
            if size.value:
                buf = C.create_string_buffer(size.value)
                detail = C.cast(buf, C.POINTER(SP_DEVICE_INTERFACE_DETAIL_DATA_W))
                detail.contents.cbSize = C.sizeof(SP_DEVICE_INTERFACE_DETAIL_DATA_W)
                if setupapi.SetupDiGetDeviceInterfaceDetailW(hdi, C.byref(ifdata), detail,
                                                             size.value, C.byref(size),
                                                             C.byref(devinfo)):
                    path = buf.raw[4:size.value].decode("utf-16-le", "ignore").split("\x00")[0]
                    if path.lower() == hid_path.lower():
                        return devinfo.DevInst
            idx += 1
    finally:
        setupapi.SetupDiDestroyDeviceInfoList(hdi)
    return None


def _devinst_id(devinst: int) -> str:
    buf = C.create_unicode_buffer(400)
    if cfgmgr32.CM_Get_Device_IDW(devinst, buf, 400, 0) == ERROR_SUCCESS:
        return buf.value
    return ""


def _open_hub_for(devinst: int):
    """打开 devinst 所属的 hub，返回 (hub_handle, hub_devinst)。"""
    parent = W.DWORD(0)
    if cfgmgr32.CM_Get_Parent(C.byref(parent), devinst, 0) != ERROR_SUCCESS:
        return None, None
    hub_inst = parent.value
    hub_path = _hub_interface_path(hub_inst)
    if not hub_path:
        return None, hub_inst
    h = kernel32.CreateFileW(hub_path, GENERIC_WRITE, 0, None, 3, 0, None)  # OPEN_EXISTING
    if h == INVALID_HANDLE_VALUE:
        h = kernel32.CreateFileW(hub_path, 0, 0, None, 3, 0, None)
    if h == INVALID_HANDLE_VALUE:
        return None, hub_inst
    return h, hub_inst


def _hub_interface_path(hub_devinst: int):
    """枚举 USB hub 接口符号链接，匹配目标 hub 实例；失败再回退到构造路径。"""
    iid = _devinst_id(hub_devinst)
    if not iid:
        return None
    parts = iid.split("\\")
    if len(parts) < 3:
        return None
    tail = parts[-1].lower()  # 例如 4&4fda386&0&0
    buf = C.create_unicode_buffer(16384)
    rc = cfgmgr32.CM_Get_Device_Interface_ListW(C.byref(GUID_DEVINTERFACE_USB_HUB),
                                                None, buf, 16384, 0)
    if rc == ERROR_SUCCESS:
        for link in buf.value.split("\x00"):
            if link and tail in link.lower():
                return link
    # 回退：由实例 ID 构造接口路径
    return "\\\\?\\" + "#".join(parts) + "#" + str(GUID_DEVINTERFACE_USB_HUB).lower()


def read_usb_serial(hid_path: str, vid: int, pid: int) -> str:
    serial, _reason = read_usb_serial_diag(hid_path, vid, pid)
    return serial


def _list_hub_links():
    n = W.ULONG(0)
    cfgmgr32.CM_Get_Device_Interface_List_SizeW(
        C.byref(n), C.byref(GUID_DEVINTERFACE_USB_HUB), None, 0)
    size = n.value if n.value >= 2 else 8192
    buf = C.create_unicode_buffer(size)
    rc = cfgmgr32.CM_Get_Device_Interface_ListW(
        C.byref(GUID_DEVINTERFACE_USB_HUB), None, buf, size, 0)
    if rc != ERROR_SUCCESS:
        return []
    return [s for s in buf.value.split("\x00") if s]


def _scan_hub(h, vid, pid):
    for port in range(1, 32):
        info = USB_NODE_CONNECTION_INFORMATION_EX()
        info.PortNumber = port
        ret = W.DWORD(0)
        ok = kernel32.DeviceIoControl(h, IOCTL_USB_GET_NODE_CONNECTION_INFORMATION_EX,
                                      C.byref(info), C.sizeof(info), C.byref(info),
                                      C.sizeof(info), C.byref(ret), None)
        if not ok:
            continue
        dd = info.DeviceDescriptor
        if dd.idVendor == vid and dd.idProduct == pid and vid != 0:
            if not dd.iSerialNumber:
                return "", "设备 iSerialNumber=0（未提供序列号）"
            s = _read_string_desc(h, port, dd.iSerialNumber)
            if s:
                return s, ""
            return "", "读取字符串描述符失败(错误码 %d)" % C.get_last_error()
    return "", None  # 该 hub 上没有这个设备


def read_usb_serial_diag(hid_path: str, vid: int, pid: int):
    """返回 (serial, reason)。遍历所有 USB hub 接口，逐个扫描端口找该 VID/PID。"""
    try:
        links = _list_hub_links()
        reasons = []
        if links:
            for link in links:
                h = kernel32.CreateFileW(link, GENERIC_WRITE, 0, None, 3, 0, None)
                if h == INVALID_HANDLE_VALUE:
                    h = kernel32.CreateFileW(link, 0, 0, None, 3, 0, None)
                if h == INVALID_HANDLE_VALUE:
                    reasons.append("open=%d" % C.get_last_error())
                    continue
                try:
                    s, why = _scan_hub(h, vid, pid)
                    if s:
                        return s, ""
                    if why:
                        return "", why
                finally:
                    kernel32.CloseHandle(h)
            return "", ("在 %d 个 hub 上未找到该 VID/PID 连接(打开失败码:%s)"
                        % (len(links), ",".join(reasons[:4]) or "无"))
        # 枚举不到 hub 接口：回退到按父节点构造路径
        devinst = _hid_devinst_for_path(hid_path)
        if not devinst:
            return "", "找不到 HID 设备节点"
        p1 = W.DWORD(0)
        if cfgmgr32.CM_Get_Parent(C.byref(p1), devinst, 0) != ERROR_SUCCESS:
            return "", "无法定位 USB 设备父节点"
        usb_device = p1.value
        if "MI_" in _devinst_id(usb_device).upper():
            p2 = W.DWORD(0)
            if cfgmgr32.CM_Get_Parent(C.byref(p2), usb_device, 0) == ERROR_SUCCESS:
                usb_device = p2.value
        hub, hub_inst, hub_reason = _open_hub_diag(usb_device)
        if not hub:
            return "", (hub_reason + "（且 hub 接口枚举为 0）")
        try:
            s, why = _scan_hub(hub, vid, pid)
            if s:
                return s, ""
            return "", (why or "hub 上未匹配到该设备")
        finally:
            kernel32.CloseHandle(hub)
    except Exception as e:
        return "", "异常: %r" % e


def _open_hub_diag(devinst: int):
    parent = W.DWORD(0)
    if cfgmgr32.CM_Get_Parent(C.byref(parent), devinst, 0) != ERROR_SUCCESS:
        return None, None, "无法定位 USB hub 父节点"
    hub_inst = parent.value
    hub_path = _hub_interface_path(hub_inst)
    if not hub_path:
        return None, hub_inst, "无法构造/枚举 USB hub 接口路径(当前会话可能无 hub 访问权)"
    h = kernel32.CreateFileW(hub_path, GENERIC_WRITE, 0, None, 3, 0, None)
    if h == INVALID_HANDLE_VALUE:
        err1 = C.get_last_error()
        h = kernel32.CreateFileW(hub_path, 0, 0, None, 3, 0, None)
        if h == INVALID_HANDLE_VALUE:
            return None, hub_inst, "打开 USB hub 失败(错误码 %d，多为权限/会话隔离)" % err1
    return h, hub_inst, ""


def _open_hub_for(devinst: int):
    """打开 devinst 所属的 hub，返回 (hub_handle, hub_devinst)。"""
    h, inst, _reason = _open_hub_diag(devinst)
    return h, inst


def _read_string_desc(hub, port, index: int) -> str:
    req = USB_DESCRIPTOR_REQUEST()
    req.ConnectionIndex = port
    req.wIndex = 0x0409  # en-US
    req.Length = C.sizeof(USB_DESCRIPTOR_REQUEST) - C.sizeof(req.Data) + 256
    req.bmRequest = 0x80  # device-to-host
    req.bRequest = USB_REQUEST_GET_DESCRIPTOR
    req.wValue = (DESC_STRING << 8) | index
    req.wLength = 255
    ret = W.DWORD(0)
    ok = kernel32.DeviceIoControl(hub, IOCTL_USB_GET_DESCRIPTOR_FROM_NODE_CONNECTION,
                                  C.byref(req), req.Length, C.byref(req), req.Length,
                                  C.byref(ret), None)
    if not ok:
        return ""
    # Data 起始为 USB_STRING_DESCRIPTOR: bLength, bDescriptorType, then UTF-16 chars
    data = C.cast(req.Data, C.POINTER(C.c_ubyte))
    total = (ret.value - C.sizeof(USB_DESCRIPTOR_REQUEST) + C.sizeof(req.Data))
    raw = C.string_at(C.addressof(req) + (C.sizeof(USB_DESCRIPTOR_REQUEST) - C.sizeof(req.Data)),
                      max(0, total))
    if len(raw) < 4:
        return ""
    b_len = raw[0]
    payload = raw[2:b_len] if 2 < b_len <= len(raw) else raw[2:]
    try:
        s = payload.decode("utf-16-le", "ignore")
        return "".join(ch for ch in s if ch.isprintable()).strip()
    except Exception:
        return ""
