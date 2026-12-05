# DS5 Bridge — PS5 DualSense 手柄在 Windows 上的驱动 / 自适应扳机 / 触控板 / 陀螺仪客户端

**DualSense on Windows · Adaptive Triggers · Touchpad · Gyroscope · XInput**
一款让 **PS5 DualSense（DualShock 5 / 无线控制器）** 在 **Windows 10/11** 上完整可用的开源工具：本地游玩、云 / 主机**串流**（Moonlight · Sunshine · Steam Link · PS Remote Play）、**自适应扳机**真实物理阻力、**触控板**当鼠标、**陀螺仪**瞄准。核心为**纯 Python + ctypes**；界面用 Pillow 做平滑缩放（可选，缺失自动降级），打包成**单文件 exe** 双击即用。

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
  <img src="ds5bridge/assets/screenshot.png" alt="DS5 Bridge 手柄测试界面 — 实时按键 / 摇杆 / 扳机 / 触控板可视化" width="760">
</p>

> 🇬🇧 English: see **[README.en.md](README.en.md)** · 觉得有用请点个 **Star ⭐**，这是对本项目最大的支持。

## 它能做什么（功能亮点）

- **自适应扳机（Adaptive Triggers）**：在没有原生 DualSense 支持的游戏里，也能给 L2/R2 下发厂商私有效果块，做出**恒定阻力 / 硬卡点 / 段落曲线 / 震动**等真实物理手感（对标 DSX「Trigger Lab」）。
- **虚拟 XInput 手柄**：只认 Xbox 手柄的游戏、以及**串流**（Moonlight / Sunshine / Steam Link / PS Remote Play）都能识别到标准手柄。
- **触控板（Touchpad）**：当鼠标移动、轻点=左键、双指滚动，而不是一块死面板。
- **陀螺仪（Gyro）瞄准**：体感辅助准星。
- **手柄测试图形界面**：以真实 DualSense 底图实时可视化每个按键 / 摇杆 / 扳机 / 触点，秒判手柄是否被正确识别。
- **一键打包 exe**：双击即用、免装 Python。
- **随窗口自适应缩放**：测试视图按窗口 / 全屏尺寸整体等比放大居中，手柄与面板比例始终一致。

## 为什么选它（横向对比）

| 能力 | **DS5 Bridge** | DS4Windows | DSX / DualSenseX | Steam Input | Windows 原生 |
|---|:---:|:---:|:---:|:---:|:---:|
| 自适应扳机（无原生支持的游戏） | ✅ | ❌ | ✅ | ❌ | ❌ |
| 触控板当鼠标 / 滚动 | ✅ | ⚠️ 有限 | ✅ | ⚠️ | ❌ |
| 陀螺仪瞄准 | ✅ | ❌ | ✅ | ✅ | ❌ |
| 虚拟 XInput（串流可用） | ✅ | ✅ | ✅ | ✅ | ❌ |
| 字节级协议文档 + 可审计源码 | ✅ | ⚠️ | ❌ | ❌ | — |
| 核心零依赖 + 单文件 exe | ✅ | ❌ | ❌ | — | — |

---

## 一、本机实测结果（本仓库代码在你的机器上跑出来的）

| 项目 | 实测值 |
|---|---|
| 手柄识别 | `054C:0CE6`，usage `0001/0005`，输入 64 字节 / 输出 48 字节 |
| 蓝牙 MAC | `48:18:8D:1E:99:BB` |
| 固件 | `272.0.42`，capability `0x0630`（支持震动 v2） |
| 输入采样率 | **250 Hz**（DualSense USB 规格上限，实测稳定 4.00 ms/帧） |
| 自适应扳机 | 固件回报卡点位置 **R2=4 / L2=9**，与下发的 Weapon 效果完全吻合 |
| 光条 / 震动 | 48 字节输出报告写入成功，手柄不中断输入 |
| 设备实例 ID | `HID\VID_054C&PID_0CE6&MI_03\7&3AC7BE52&0&0000`（HidHide 屏蔽用） |
| ViGEmBus | 本机装有 1.17.333，但该版本驱动拒绝了全部 IOCTL（详见第六节） |

---

## 二、快速开始

### 方式 A：独立 exe（推荐，双击即用，无需安装 Python）

`DS5Bridge.exe` 是用 PyInstaller 打包的单文件版本（约 9 MB，win64，已自带 tkinter/ctypes 全部依赖），**放在哪都能跑，不需要 ds5bridge 文件夹**：

```
双击 DS5Bridge.exe                :: 打开图形客户端（7 个页，首页就是「手柄测试」）
DS5Bridge.exe --test              :: 直接进手柄测试页并自动连接
DS5Bridge.exe --help              :: 看可用参数（部分参数走 cli 逻辑时）
```

> exe 里 `--test` 会自动连接手柄；其余功能都在图形界面点。首次双击若被 SmartScreen 拦，点「仍要运行」即可（未做代码签名）。

### 方式 B：源码运行（改了代码时用）

```bat
:: 1) 自检（验证手柄、协议、扳机效果、触控板解码）
python ds5bridge\selftest.py
python ds5bridge\selftest.py --interactive    :: 交互项，需要你拉一下扳机

:: 2) 安装/升级虚拟手柄驱动（仅当游戏看不到手柄时才需要）
::    右键以管理员身份运行：
powershell -ExecutionPolicy Bypass -File ds5bridge\setup_drivers.ps1
::    装完必须重启

:: 3) 打开图形客户端
python ds5bridge\app.py

:: 4) 直接进「手柄测试」图形界面并自动连接手柄（等价于双击 手柄测试.bat）
python ds5bridge\app.py --test
```

> **如果双击 `.bat` 没反应 / 说找不到 python**：多半是系统里 `python` 命令被 Microsoft Store 的“应用执行别名”占用了。本仓库三个 `.bat` 都已改成优先用 `py -3` 启动器，再退回 `python`。命令行里也可直接用 `py -3 ds5bridge\app.py --test`。

无需图形界面时：

```bat
python ds5bridge\cli.py list                 :: 列出 HID 设备与驱动状态
python ds5bridge\cli.py monitor              :: 实时状态
python ds5bridge\cli.py run --preset hard    :: 无头模式 + 硬卡点扳机
```

---

## 三、界面说明

| 标签页 | 能做什么 |
|---|---|
| **手柄测试**（首页） | **画面就是一张真实的 PS5 DualSense 正视图**（底图 `dualsense_small.png`，已去除生成水印），按键位置与实物完全一致。实时检测以“叠加高亮”方式画在底图上：按下的 **△○✕□** 用对应 PlayStation 配色的发光圈点亮、**十字键**点亮对应方向、**双摇杆**用青色偏移点显示指向、**触控板**显示边界与触点、**Create/Options/PS/静音**按下点亮；正面看不到的 **L1/R1/L2/R2** 在手柄两侧下方用小控件显示（肩键按下变色、扳机按压力度用填充条）。右侧一栏是**映射后的 XInput 输出**——左右摇杆环 + LT/RT 柱 + A/B/X/Y/LB/RB/View/Menu/LS/RS/Guide + 十字键，逐灯点亮，即“游戏实际收到的信号”。底部两行状态栏显示连接、型号、电量、采样率、帧数、虚拟手柄状态。**这个页面完全走直连 HID，ViGEmBus 坏掉也照样能用来确认手柄是否被检测、按键是否正常。** |
| **状态** | 实时按键点亮、摇杆/扳机数值条、触控板触点可视化（1920×1080 坐标系）、电量与充电状态、固件版本、采样率 |
| **设备信息** | 出厂/诊断信息：手柄型号、VID:PID、序列号、固件版本(A-xxxx)、**固件构建日期**、硬件版本、capability、**主板型号**(由序列号第 2 位推导 BDM-010~050)、推测配色、**真伪启发式**(官方固件标识+VID+序列号格式)、连接方式(USB/蓝牙)、电量、充电、耳机/麦克风、蓝牙 MAC、报告长度、设备实例 ID。注：序列号需设备通过 HID 暴露；部分连接/批次读不到时，主板型号与配色显示"需序列号"，其余字段仍准确 |
| **运动传感器** | 陀螺仪 + 加速度计实时检测：三轴 raw 与估算(deg/s、g)、姿态球显示 roll/pitch、静止/运动状态与角速度峰值、可记录陀螺仪静止基线与加速度计水平校准 |
| **自适应扳机** | 左右扳机各自独立配置：模式（关/恒定阻力/硬卡点/震动/弓弦/机枪/马蹄/渐进/自定义曲线）、力度 1–8、起止分区、10 段自定义曲线；另有「离合」——按住某个键临时把另一侧扳机顶到硬卡点（模拟扳机护弓/带阻尼的油门） |
| **触控板** | 当鼠标（相对移动，SendInput 注入）、轻点=左键、双指滚动、滚动速度/方向、陀螺仪瞄准 |
| **映射 / 死区** | 16 个按键逐个改绑 XInput 动作、面键是否与 Xbox 一致、左右摇杆死区、反死区、发夹扳机 |
| **灯光 / 震动** | 光条 RGB、亮度、5 颗玩家指示灯、震动测试、**把游戏震动转发回真实手柄** |
| **系统 / 驱动** | 驱动状态、一键以管理员权限运行安装脚本、一键用 HidHide 屏蔽物理手柄（消除双重输入）、日志区 |

---

## 四、自适应扳机是怎么做到的（协议细节）

这是本项目最核心的部分，也是绝大多数第三方工具说不清楚的地方。

### 4.1 数据在哪

DualSense 的 USB **只有一个 HID 接口**（Generic Desktop / Gamepad，usage `0x01/0x05`）。网上流传的“触控板是独立报告”“自适应扳机有专门的设置报告”都是错的：

* **输入**：报告 ID `0x01`，64 字节
* **输出**：报告 ID `0x02`，48 字节
* 触控板触点**内嵌在输入报告偏移 33–40**（两个 4 字节触点，12 位无符号坐标）
* **自适应扳机是输出报告里的 11 字节效果块**：`0x02` 的字节 11–21 是 R2，字节 22–32 是 L2

### 4.2 11 字节效果块的格式

```
块偏移  长度  含义
  0      1    模式字节
  1-2    2    生效分区掩码（uint16 LE），bit i = 第 i 段生效（0..9）
  3-6    4    每段力度（uint32 LE），每段占 3 bit，实际值 = 力度-1（0..7 → 1..8）
  7-10   4    模式相关参数
```

扳机行程被等分成 **10 段**（zone 0 = 松开，zone 9 = 到底）。

模式字节：

| 值 | 模式 | 说明 |
|---|---|---|
| `0x05` | Off | 恢复自由行程 |
| `0x21` | Feedback | 从起始分区到行程末端施加恒定阻力（**自定义曲线也用这个模式，靠每段力度不同实现**） |
| `0x25` | Weapon | 起始分区到卡点分区之间有阻力，越过卡点后“崩开”（打枪卡壳手感） |
| `0x26` | Vibration | 从起始分区开始以指定频率抖动 |
| `0x22` / `0x23` / `0x27` | Bow / Galloping / Machine | 非官方扩展，弓弦回弹 / 两拍节奏 / 交替力度 |

### 4.3 输出报告的有效标志（valid flag）

手柄**只会应用被标志位标记的字段组**，所以代码里维护了一份影子状态，只在真正变化时才置位并重发——否则每帧重发扳机块会不断重启效果，手感会“抖”。

```
字节 1  valid_flag0: 0x01 兼容震动  0x02 触觉选择  0x04 R2块  0x08 L2块
字节 2  valid_flag1: 0x01 静音灯  0x02 省电  0x04 光条  0x08 接管LED  0x10 玩家LED
字节 39 valid_flag2: 0x01 LED亮度  0x02 光条设置  0x04 震动v2（需固件 ≥ 0x0224）
```

### 4.4 实测

```
下发给 R2 的 Weapon 效果块: 25 24 00 07 00 00 00 00 00 00 00
                             │  └ 掩码 bit2|bit5 = 起始2 结束5
                             └ 模式 0x25 = Weapon

固件回报: 卡点位置 R2=4, L2=9     ← 手柄确实按我们给的参数建立了卡点
```

`selftest.py --interactive` 会让你把 R2 扳到底：如果模拟值停在 <255 而不是 255，就说明硬卡点真的生效了。

---

## 五、触控板方案

Windows 不会把 DualSense 触控板当作鼠标。本客户端的做法是：

1. 从输入报告偏移 33–40 读出触点（12 位坐标，物理尺寸 1920×1080）
2. 维护上一帧坐标，输出相对位移
3. 用 `SendInput(MOUSEEVENTF_MOVE)` 注入到桌面鼠标

因此**触控板是真正的“相对移动”**：手指抬起后重新按下不会跳光标。轻点判定、双指滚动（第二触点的 X 位移）也都基于同一份触点数据。

> 注入动作发生在输入线程里，延迟约等于一帧（4 ms）。

---

## 六、虚拟 XInput 手柄（ViGEmBus）

只支持 XInput 的游戏、Game Pass、以及多数串流主机都需要一个虚拟 Xbox 360 手柄。本客户端用**纯 ctypes** 直接实现 ViGEmBus 协议（不依赖 ViGEmClient.dll），结构体尺寸与上游 ABI 逐字节对齐：

```
XUSB_SUBMIT_REPORT = 20   XUSB_REPORT = 12   VIGEM_PLUGIN_TARGET = 16
VIGEM_CHECK_VERSION = 8   XUSB_REQUEST_NOTIFICATION = 12
```

设备通过 PnP 接口 GUID `{96E42B22-F5E9-42F8-B043-ED0F932F014F}` 枚举（**没有 `\\.\VIGEMBUS` 这个符号链接**，网上很多教程是错的）。

### 本机遇到的问题

这台机器上装的是 **ViGEmBus 1.17.333**（2020 年版本，1.17 之后改用 DMF 框架）。用**上游 1.17 SDK 的原样调用方式**（自动重置事件 + `DeviceIoControl` + `GetOverlappedResult`）去调，所有 IOCTL 一律返回 `ERROR_INVALID_PARAMETER (87)`：

* 扫过 func `0x800–0x820` × access `0–3` × method `0–3` 共 272 种组合，无一命中
* 在沙箱外复测，结果一致（排除沙箱干扰）
* 驱动二进制里能扫到 `0x0022E800`（func `0xA00`），说明编码形态是 `CTL_CODE(0x22, …)`
* 1.17.333 的头文件与当前上游头文件**编码完全相同**，说明不是版本差异

结论指向**该驱动安装本身在这台机器上处于异常状态**。处理办法：

* `setup_drivers.ps1` 会安装/升级到 **ViGEmBus 1.22.0**（最后的正式版，2023 年，微软签名，无需测试模式），装完重启
* 客户端在 ViGEmBus 不可用时**自动降级**，不阻塞自适应扳机与触控板功能（这两项直连真实手柄，完全不依赖虚拟手柄）

### 双重输入（double input）

同时装 VidHide 后游戏可能同时看到真实 DualSense 和虚拟 Xbox 360 手柄，导致菜单滚两下、视角抖动。解决办法是用 HidHide 把**物理手柄**屏蔽掉：

```
HidHideCLI.exe --dev-hide "HID\VID_054C&PID_0CE6&MI_03\7&3AC7BE52&0&0000" --cloak-on
```

客户端「系统 / 驱动」页有一键按钮。**注意：屏蔽后需要重新插拔手柄或在设备管理器里重启 USB 设备才生效**（HidHide 的过滤驱动只对新创建的设备栈起作用）。

---

## 七、串流怎么配

| 串流方式 | 手柄怎么走 | 说明 |
|---|---|---|
| **Moonlight / Sunshine（本机串流到电视/手机）** | 主机端跑本客户端 → 生成虚拟 XInput → Sunshine 抓取虚拟手柄 → 客户端端得到标准 XInput | 主机端必须开启本客户端；建议同时开 HidHide 屏蔽物理手柄 |
| **Steam Link / Steam Remote Play** | Steam Input 直接接管 DualSense | **不要**同时让本客户端创建虚拟手柄，否则可能冲突；本客户端只做扳机/触控板增强即可（Steam 不支持自定义扳机曲线） |
| **PS Remote Play（串流 PS5）** | 由 PS5 主机负责 | 本客户端对 PS5 主机无效；它管的是 PC 上的手柄 |
| **手柄直连串流（PS5 手柄直连 PC 再串流出去）** | 本客户端 → 虚拟 XInput → 串流端 | 自适应扳机的**物理阻力在主机端**，客户端只能感受到按键；想要“隔着网络摸到阻力”需要 DSX 的 Virtual DualSense（usbip-win2）路线 |

---

## 八、常见问题

| 症状 | 原因 | 处理 |
|---|---|---|
| 游戏完全看不到手柄 | 只支持 XInput | 装 ViGEmBus 1.22.0（`setup_drivers.ps1`），重启后开客户端 |
| 菜单滚两下 / 视角自己转 | 双重输入 | HidHide 屏蔽物理手柄 + 重新插拔 |
| 手柄已连接但客户端说“未找到” | 用的是充电线不是数据线；或手柄没上电 | 换数据线；PS 键开机 |
| 插上后电脑声音被切走 | DualSense 自带 USB 音频端点，Windows 抢了默认输出 | 任务栏音量图标切回你的扬声器/耳机 |
| 自适应扳机没感觉 | 效果块没被接受；或游戏本身覆盖了扳机状态 | 用 `selftest.py --interactive` 验证；原生支持 DS5 的游戏会自己接管扳机 |
| 扳机效果“抖” | 每帧重发效果块会重启效果 | 客户端已做影子状态，只在变化时重发 |
| 采样率偏低 | 蓝牙连接 | 必须用 USB 线；蓝牙会掉到 100 Hz 上下且易断连 |
| 客户端 UI 卡住 | 读线程异常 | `cli.py monitor` 看是否还在刷新；重启客户端 |
| 双击 `.bat` 打不开 / 秒退 | `python` 被 Microsoft Store 别名占用，或没加 PATH | 直接用 `DS5Bridge.exe`（免装 Python）；或用 `.bat`（已优先 `py -3`）；或去“应用执行别名”关掉 python/python3 |
| 想要免安装的 exe | — | 见仓库根目录 `DS5Bridge.exe`；重新打包：`powershell -ExecutionPolicy Bypass -File _build_exe.ps1`（需 Python 3.10，脚本会自动装 PyInstaller 并输出到 `outputs\DS5Bridge.exe`） |
| 双击 exe 被 SmartScreen 拦 | exe 未做代码签名 | 点「更多信息 → 仍要运行」；这是正常的 |
| 双击 exe 后闪退 | 极少见；多为杀软拦截 onefile 解包 | 加白名单，或改用方式 B 源码运行定位报错 |
| 虚拟手柄“管理员也打不开” | 本机 ViGEmBus 1.17.333 拒绝全部 IOCTL（见第六节），是驱动安装状态问题 | **不用管它也能用**：手柄测试 / 自适应扳机 / 触控板都走直连 HID，客户端已默认关闭虚拟手柄。要用虚拟手柄就跑 `setup_drivers.ps1` 升级到 1.22.0 并重启，然后在「系统」页勾选“连接时创建虚拟 Xbox 手柄”再重连 |
| 反作弊误封风险 | 虚拟手柄驱动会被部分反作弊识别 | 竞技游戏请关掉本客户端的虚拟手柄功能，只用扳机/触控板；或改用 Steam Input |

---

## 九、协议附录（实现依据）

全部来自三个独立一手来源交叉验证：

* Linux 内核驱动 `drivers/hid/hid-playstation.c`
* SDL2 `src/joystick/hidapi/SDL_hidapi_ps5.c`
* `nondebug/dualsense` 抓到的真实 USB 报告描述符（273 字节）

### 输入报告 `0x01`（64 字节）关键偏移

| 偏移 | 内容 |
|---|---|
| 0 | 报告 ID `0x01` |
| 1–4 | LX, LY, RX, RY（0–255，128 居中，Y 轴向上为 0） |
| 5–6 | L2, R2 模拟量（0–255） |
| 7 | 序列号 |
| 8 | 低 4 位十字键，高 4 位 面键（□0x10 ✕0x20 ◯0x40 △0x80） |
| 9 | L1 0x01, R1 0x02, L2 0x04, R2 0x08, 创建 0x10, 选项 0x20, L3 0x40, R3 0x80 |
| 10 | PS 0x01, 触控板点击 0x02, 静音 0x04（Edge：FN1/FN2/背键在 0x10–0x80） |
| 16–21 | 陀螺仪 X/Y/Z（int16，约 1024 counts per °/s） |
| 22–27 | 加速度计 X/Y/Z（int16，8192 counts per g） |
| 28–31 | 时间戳（1/3 µs） |
| 33–36 | 触点 0（contact, x_lo, x_hi\|y_lo, y_hi） |
| 37–40 | 触点 1 |
| 42 / 43 | R2 / L2 扳机状态（高 4 位效果状态，低 4 位卡点分区） |
| 53 | 电量（低 4 位，百分比 = min(raw*10+5,100)），高 4 位充电状态 |
| 54 | 耳机/麦克风检测、硬件静音、USB 链路 |

### 特性报告

| ID | 长度 | 内容 |
|---|---|---|
| `0x05` | 41 | IMU 校准数据 |
| `0x08` | 48 | 使能传感器（字节 1 = `0x02`） |
| `0x09` | 20 | 蓝牙 MAC（字节 1–6，小端） |
| `0x20` | 64 | 固件/硬件版本；偏移 44 是 capability 版本（≥0x0224 支持震动 v2，≥0x0630 为新版固件门槛） |

---

## 十、文件清单

```
ds5bridge/
├── protocol.py        USB HID 协议：输入解析、输出构造、扳机效果块编码器
├── hid_backend.py     纯 ctypes Win32 HID：枚举 / 同步读 / 写 / 特性报告
├── vigem.py           纯 ctypes ViGEmBus 客户端（虚拟 Xbox 360 手柄）
├── input_map.py       DS5→XInput 映射、SendInput 鼠标/陀螺仪注入
├── triggers.py        自适应扳机预设与 10 段曲线引擎 + 离合逻辑
├── engine.py          读取线程、映射、虚拟手柄提交、震动回传
├── app.py             tkinter 图形客户端（7 个标签页，首页为手柄测试）
├── cli.py             命令行客户端
├── selftest.py        逐项自检（含交互式扳机/触控板验证）
├── hidhide.py         HidHide CLI 封装（一键屏蔽物理手柄）
├── setup_drivers.ps1  ViGEmBus 1.22.0 + HidHide 安装/升级脚本（需管理员）
├── 启动客户端.bat     打开图形客户端（优先 py -3）
├── 手柄测试.bat       一键进手柄测试图形界面并自动连接
├── 环境自检.bat       运行 selftest
├── probe.py           设备枚举 + 实时报告打印
├── test_write.py      输出报告（光条/震动/扳机效果）写入测试
├── test_vigem.py      真实手柄 → 虚拟 XInput 手柄链路测试
├── test_engine.py     引擎端到端测试
├── bench_read.py      读取速率基准
└── README.md          本文档
```

---

## 常见问题（FAQ）

**PS5 手柄能在 Windows 上用吗？为什么游戏看不到 DualSense？**
Windows 只把 DualSense 当成 DirectInput HID，很多游戏只认 XInput。DS5 Bridge 通过可选的 ViGEmBus 创建标准 Xbox 虚拟手柄来解决。

**DS5 Bridge 和 DS4Windows / DSX 有什么区别？**
本项目核心零第三方依赖、纯 Python，打包成单文件 exe（界面平滑缩放可选用 Pillow，已内置），附带**字节级协议文档**，并且能在**没有原生 DualSense 支持**的游戏里做出真实自适应扳机手感（对标 DSX Trigger Lab）。

**自适应扳机 / 触控板 / 陀螺仪能一起用吗？**
能。扳机与触控板走直连 HID，不依赖虚拟手柄；虚拟手柄可在「系统」页按需开启。

**会不会封号？**
本工具不提供任何反作弊绕过。竞技 / 联机游戏请关闭虚拟手柄（ViGEmBus 可能被反作弊识别），只用扳机 / 触控板 / 陀螺仪。

**蓝牙能用吗？**
建议 USB：蓝牙会掉到约 100 Hz 且易断连，自适应扳机效果也可能异常。

## 搜索关键词 / Topics

`DualSense Windows` · `PS5 controller PC` · `adaptive triggers` · `DualSenseX alternative` · `DS4Windows alternative` · `touchpad mouse` · `gyroscope aim` · `ViGEmBus` · `HidHide` · `XInput emulator` · `Moonlight controller` · `Steam Link PS5 controller` · `PS Remote Play` · `DualSense 自适应扳机` · `PS5 手柄 电脑` · `触控板 鼠标` · `hid-playstation`

建议的 GitHub Topics（在仓库右侧 ⚙️ About → Topics 添加）：
`dualsense` `ps5` `playstation` `adaptive-triggers` `xinput` `vigem` `hidhide` `windows` `controller` `gamepad` `touchpad` `gyroscope` `moonlight` `steam-link` `python`

---

## 许可与免责

### 开源协议

本仓库中的**全部原创源码**（`ds5bridge/` 下的 `.py`、`.bat`、`setup_drivers.ps1`、打包脚本等）以 **MIT License** 授权，详见根目录 [`LICENSE`](LICENSE)。完整第三方许可与归属见 [`NOTICE`](NOTICE)。

### 借助的来源（致谢）

本项目是**独立实现**，没有包含任何厂商私有 SDK、固件或二进制。协议与机制参考了以下公开资料与开源项目：

* **DualSense USB HID 协议**（输入报告 `0x01`、输出报告 `0x02`、触控板偏移、特性报告等）：交叉验证自
  * Linux 内核驱动 `drivers/hid/hid-playstation.c`（GPL-2.0）
  * SDL2 的手柄/HID 支持（zlib license）
  * 社区逆向文档与开源工具 DS4Windows、DSX、DualSense 相关项目
* **自适应扳机 11 字节效果块**（恒定阻力 / 硬卡点 / 震动 / 多段曲线）的实现思路，参考 DSX 的 “Trigger Lab”。
* **虚拟 Xbox 手柄**：依赖外部内核驱动 **ViGEmBus**（Nefarius Software Solutions e.U.，**GPL-3.0**）。本仓库仅通过其公开的客户端 API 调用，**不捆绑、不链接、不包含**该驱动。
* **物理手柄屏蔽**：依赖外部驱动 **HidHide**（Nefarius，**GPL-3.0**）。本仓库仅封装其公开命令行工具。
* **手柄测试底图** `dualsense_small.png`：由 AI 生成的示意图，**仅供界面参考**，并非索尼官方素材。
* 运行环境：Python 3 + 标准库 `tkinter` / `ctypes`；核心零第三方运行时依赖。界面平滑缩放**可选**使用 **Pillow**（MIT/HPND 许可，缺失时自动降级为原生整数缩放），打包 exe 已内置。

ViGEmBus、HidHide 等第三方驱动各自适用其原始许可证，不随本源码分发，也不受 MIT 约束。

### 免责声明

* 本项目与 **Sony Interactive Entertainment、Microsoft、Valve 无任何关联**，也未获其授权。PlayStation、PS5、DualSense、DualShock、Xbox 等均为各自公司的商标，此处仅用于描述兼容性。
* 软件按“**现状（as is）**”提供，**不提供任何明示或暗示的保证**；因使用本工具造成的任何损害（包括但不限于设备、账号、存档、游戏封禁），作者不承担责任，请自行评估风险。
* **虚拟手柄（ViGEmBus）可能被部分反作弊系统识别**。竞技 / 联机游戏请勿开启虚拟手柄功能；本工具**不提供任何反作弊绕过能力**。
* 请遵守各游戏的用户协议与服务条款。
