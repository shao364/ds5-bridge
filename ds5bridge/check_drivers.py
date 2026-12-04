"""Check whether the ViGEmBus / HidHide kernel drivers are present."""

import ctypes as C
import sys
import winreg


def service_exists(name: str) -> bool:
    for hive in (winreg.HKEY_LOCAL_MACHINE,):
        try:
            with winreg.OpenKey(hive, rf"SYSTEM\CurrentControlSet\Services\{name}"):
                return True
        except OSError:
            continue
    return False


def hidhide_installed() -> bool:
    return service_exists("HidHide")


def vigem_installed() -> bool:
    return service_exists("ViGEmBus")


if __name__ == "__main__":
    print("ViGEmBus service:", "installed" if vigem_installed() else "MISSING")
    print("HidHide  service:", "installed" if hidhide_installed() else "MISSING")
    sys.path.insert(0, __file__.rsplit("\\", 1)[0])
    try:
        from vigem import find_vigem_bus_path
        p = find_vigem_bus_path()
        print("ViGEmBus interface:", p or "not found")
    except Exception as e:  # pragma: no cover
        print("interface query failed:", e)
