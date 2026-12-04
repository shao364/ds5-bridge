# Changelog

本项目遵循 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/) 风格。

## [Unreleased]

### Added
- 手柄测试图形界面：以真实 DualSense 底图实时可视化按键 / 摇杆 / 扳机 / 触控板（叠加高亮）。
- 自适应扳机效果块：恒定阻力 / 硬卡点 / 段落曲线 / 震动，可在无原生支持的游戏里下发。
- 触控板当鼠标 / 轻点 / 双指滚动；陀螺仪瞄准。
- 可选 ViGEmBus 虚拟 XInput 手柄、HidHide 一键屏蔽物理手柄。
- 单文件 exe（PyInstaller，免装 Python）。
- 中英双语 README、徽章、对比表、FAQ、`.github` 模板、MIT + NOTICE 来源致谢。

### Fixed
- overlapped 读被 HID 栈吞掉事件导致采样率仅 ~16 Hz → 改同步读，稳定 **250 Hz**。
- 状态页 `ttk.Label.set()` 报错导致触控板/扳机读数不刷新。
