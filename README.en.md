# DS5 Bridge — Use a PS5 DualSense on Windows: Adaptive Triggers · Touchpad · Gyroscope · XInput

**DualSense on Windows · adaptive triggers · touchpad as mouse · gyro aim · virtual XInput gamepad · streaming (Moonlight / Sunshine / Steam Link / PS Remote Play)**

DS5 Bridge is a lightweight tool that makes the PlayStation 5 **DualSense** wireless controller fully usable on **Windows 10/11** — for local play, game streaming, and games that only understand XInput. The core is **pure Python + `ctypes`** with no third-party runtime dependency; the GUI uses **Pillow** only for smooth image scaling (optional, with automatic fallback), and it ships as a **single-file exe**.

🇨🇳 中文文档见 **[README.md](README.md)** · If this helps you, please **Star ⭐** the repo.

<p align="center">
  <a href="https://github.com/shao364/ds5-bridge/stargazers"><img alt="GitHub stars" src="https://img.shields.io/github/stars/shao364/ds5-bridge?style=social"></a>
  <a href="https://github.com/shao364/ds5-bridge/releases"><img alt="release" src="https://img.shields.io/github/v/release/shao364/ds5-bridge?color=blue&label=release"></a>
  <img alt="License MIT" src="https://img.shields.io/badge/License-MIT-yellow.svg">
  <img alt="Platform" src="https://img.shields.io/badge/platform-Windows%2010%20%7C%2011-blue">
  <img alt="Python" src="https://img.shields.io/badge/python-3.8%2B-green">
  <img alt="Single file exe" src="https://img.shields.io/badge/single--file-exe-informational">
  <img alt="Core deps" src="https://img.shields.io/badge/core%20deps-none-brightgreen">
  <img alt="GUI scaling" src="https://img.shields.io/badge/GUI%20scaling-Pillow%20optional-orange">
  <img alt="Controller" src="https://img.shields.io/badge/DualSense-USB%20%7C%20Bluetooth-0070D1">
</p>

<p align="center">
  <img src="ds5bridge/assets/screenshot.png" alt="DS5 Bridge controller test view — live buttons, sticks, triggers and touchpad on a real DualSense image" width="760">
</p>

## Features

- **Adaptive triggers** — send the vendor-private effect block to L2/R2 for real physical resistance (constant force / hard stop / multi-segment curve / vibration) **even in games with no native DualSense support** (comparable to DSX "Trigger Lab").
- **Virtual XInput gamepad** — games that only accept Xbox controllers, and streaming clients (**Moonlight / Sunshine / Steam Link / PS Remote Play**), see a standard gamepad.
- **Touchpad** — acts as a mouse: pointer movement, tap-to-click, two-finger scroll.
- **Gyroscope aiming** — motion-controlled aim assist.
- **Motion sensor view** — live gyroscope + accelerometer (raw and estimated deg/s / g), a roll/pitch attitude ball, still/moving detection and peak-rate stats, plus gyro-zero and accel-level calibration.
- **Live controller test view** — every button / stick / trigger / touch point is visualized on a real DualSense image, so you can instantly confirm the controller is detected.
- **Single-file exe** — double-click to run, no Python install needed.
- **Device info panel** — model, VID:PID, serial, firmware version (A-xxxx), **firmware build date**, hardware version, capability, **board model** (BDM-010~050 decoded from the serial's 2nd digit), estimated colorway, **genuine check** (heuristic: official FW type + Sony VID + serial format), connection type, battery, charging, headphone/mic, BT MAC, report lengths, device instance ID. (Serial requires the device to expose it over HID; when unavailable, board/color show "needs serial" while the rest stays accurate.)
- **Responsive view** — the test view scales and centers proportionally with the window / fullscreen size.

## Why DS5 Bridge

| Capability | **DS5 Bridge** | DS4Windows | DSX / DualSenseX | Steam Input | Windows native |
|---|:---:|:---:|:---:|:---:|:---:|
| Adaptive triggers (non-native games) | ✅ | ❌ | ✅ | ❌ | ❌ |
| Touchpad mouse / scroll | ✅ | ⚠️ limited | ✅ | ⚠️ | ❌ |
| Gyroscope aim | ✅ | ❌ | ✅ | ✅ | ❌ |
| Virtual XInput (works with streaming) | ✅ | ✅ | ✅ | ✅ | ❌ |
| Byte-level protocol docs + auditable source | ✅ | ⚠️ | ❌ | ❌ | — |
| Core zero-deps + single-file exe | ✅ | ❌ | ❌ | — | — |

## Quick start

**Run the exe (recommended):** download `DS5Bridge.exe` from [Releases](../../releases) and double-click it. No Python required.

```
DS5Bridge.exe            # open the GUI (first tab is the live controller test)
DS5Bridge.exe --test     # jump straight to the test view and auto-connect
```

**Build from source:**

```bash
python ds5bridge/app.py            # GUI
python ds5bridge/selftest.py       # verify controller / triggers / touchpad
powershell -ExecutionPolicy Bypass -File build_exe.ps1   # rebuild the exe (PyInstaller)
```

**Optional drivers** (only needed when a game can't see the controller): run `ds5bridge/setup_drivers.ps1` as Administrator to install/upgrade **ViGEmBus 1.22.0** and **HidHide**, then reboot.

## FAQ

**Why can't my game see the DualSense on Windows?**
Windows only exposes DualSense as a DirectInput HID; many games only accept XInput. DS5 Bridge creates a standard Xbox virtual gamepad via ViGEmBus.

**Will I get banned?**
This tool provides **no anti-cheat bypass**. In competitive/online games, keep the virtual gamepad off and use only triggers / touchpad / gyro (virtual gamepad drivers can be flagged by anti-cheat).

**Bluetooth or USB?**
Use USB. Bluetooth drops to ~100 Hz and adaptive-trigger effects may behave inconsistently.

## Keywords / Topics

`DualSense Windows` · `PS5 controller PC` · `adaptive triggers` · `DualSenseX alternative` · `DS4Windows alternative` · `touchpad mouse` · `gyroscope aim` · `ViGEmBus` · `HidHide` · `XInput emulator` · `Moonlight controller` · `Steam Link PS5 controller` · `PS Remote Play`

Suggested GitHub Topics: `dualsense` `ps5` `playstation` `adaptive-triggers` `xinput` `vigem` `hidhide` `windows` `controller` `gamepad` `touchpad` `gyroscope` `moonlight` `steam-link` `python`

## License & disclaimer

- Original source code is licensed under the **MIT License** (see [`LICENSE`](LICENSE)); third-party attributions in [`NOTICE`](NOTICE).
- Protocol/mechanism references: Linux kernel `hid-playstation.c` (GPL-2.0), SDL2 (zlib), DS4Windows / DSX community notes. Optional external drivers **ViGEmBus** and **HidHide** (Nefarius, GPL-3.0) are only *invoked*, not bundled. **Pillow** (HPND/MIT-style license) is used only for optional smooth GUI image scaling.
- The UI base image `dualsense_small.png` is an **AI-generated illustration**, not an official Sony asset.
- Not affiliated with or endorsed by **Sony Interactive Entertainment, Microsoft, or Valve**. PlayStation, PS5, DualSense, DualShock and Xbox are trademarks of their respective owners, used here only to describe compatibility.
- Provided **as is**, without warranty. Use at your own risk; you are responsible for complying with each game's terms of service.
