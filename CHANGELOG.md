# Changelog

本项目遵循 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/) 与语义化版本（SemVer）。
版本号唯一来源：`ds5bridge/version.py`。发布新版本时同步更新 `__version__`、打 git tag、发 GitHub Release。

## [1.2.0] - 2026-12-04

### Added
- 新增「运动传感器」页：陀螺仪三轴 + 加速度计三轴实时数值（raw + 估算 deg/s、g），姿态球显示 roll/pitch（比例计算，与量程无关），静止/运动状态与角速度峰值统计，可「记录静止基线（陀螺仪归零）」和「水平校准（加速度计）」。
- 设备信息页序列号增加 USB 描述符回退读取（`usb_serial.py`，经 USB hub 取 iSerialNumber，与 WebHID 同源）；受系统限制读不到时如实说明。

## [1.1.0] - 2026-12-04

### Added
- 新增「设备信息」页：手柄型号、VID:PID、序列号、固件版本(A-xxxx)、**固件构建日期**、硬件版本、capability、主板型号(由序列号第 2 位推导)、推测配色、真伪(基于官方固件标识 + VID + 序列号格式的启发式)、连接方式、电量、充电状态、耳机/麦克风、蓝牙 MAC、报告长度、设备实例 ID。
- HID 后端读取设备序列号（`HidD_GetSerialNumberString`）；解析 0x20 报告的固件构建日期与 FW Type。

### Fixed
- **手柄测试视图：方向键与 △○✕□ 按下时高亮不显示/位置不对** —— 重新按网格标定各部件坐标，并把高亮改为醒目实心 + 双层白环，逐项核对全部精准对齐。

## [1.0.0] - 2026-12-04

首个正式版本。

### Added
- 自适应扳机效果块：恒定阻力 / 硬卡点 / 段落曲线 / 震动，可在无原生 DualSense 支持的游戏里下发。
- 触控板当鼠标 / 轻点 / 双指滚动；陀螺仪瞄准。
- 可选 ViGEmBus 虚拟 XInput 手柄、HidHide 一键屏蔽物理手柄（消除双重输入）。
- 手柄测试图形界面：真实 DualSense 底图 + 实时叠加高亮（按键 / 摇杆 / 扳机 / 触控板）。
- **随窗口 / 全屏尺寸整体等比自适应缩放**（底图用 Pillow 平滑缩放，缺失自动降级）。
- 单文件 exe（PyInstaller，免装 Python）；窗口标题与 exe 文件版本内嵌版本号。
- 中英双语 README、徽章、界面截图、对比表、FAQ、`.github` 模板、MIT + NOTICE 来源致谢。

### Fixed
- overlapped 读被 HID 栈吞掉事件导致采样率仅 ~16 Hz → 改同步读，稳定 **250 Hz**。
- 状态页 `ttk.Label.set()` 报错导致触控板 / 扳机读数不刷新。
