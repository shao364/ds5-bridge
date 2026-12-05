"""DS5 Bridge - GUI client for the PlayStation 5 DualSense on Windows."""

from __future__ import annotations

import os
import sys
import threading
import tkinter as tk
from tkinter import colorchooser, messagebox, ttk

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from engine import DualSenseEngine  # noqa: E402
from version import __version__  # noqa: E402
from input_map import ACTION_BITS  # noqa: E402
from protocol import (  # noqa: E402
    BTN_CIRCLE, BTN_CROSS, BTN_CREATE, BTN_L1, BTN_L2, BTN_L3, BTN_MUTE,
    BTN_OPTIONS, BTN_PS, BTN_R1, BTN_R2, BTN_R3, BTN_SQUARE, BTN_TOUCHPAD,
    BTN_TRIANGLE,
)
from triggers import PRESETS, TriggerSide  # noqa: E402

BUTTON_KEYS = [
    ("cross", "✕", BTN_CROSS, 8), ("circle", "◯", BTN_CIRCLE, 8),
    ("triangle", "△", BTN_TRIANGLE, 8), ("square", "□", BTN_SQUARE, 8),
    ("l1", "L1", BTN_L1, 4), ("r1", "R1", BTN_R1, 4),
    ("l2", "L2", BTN_L2, 4), ("r2", "R2", BTN_R2, 4),
    ("create", "创建", BTN_CREATE, 4), ("options", "选项", BTN_OPTIONS, 4),
    ("l3", "L3", BTN_L3, 4), ("r3", "R3", BTN_R3, 4),
    ("ps", "PS", BTN_PS, 0), ("touchpad", "触控板", BTN_TOUCHPAD, 0),
    ("mute", "静音", BTN_MUTE, 0),
]

ACTION_CHOICES = [
    "off", "a", "b", "x", "y", "lb", "rb", "lt", "rt", "back", "start",
    "guide", "l3", "r3", "dpad_up", "dpad_down", "dpad_left", "dpad_right",
]

MODE_CHOICES = ["off", "feedback", "weapon", "vibration", "bow", "machine",
                "galloping", "slope", "custom"]


class App(tk.Tk):
    def __init__(self, auto_connect: bool = False, start_test: bool = False) -> None:
        super().__init__()
        self.title(f"DS5 Bridge v{__version__} — PS5 手柄驱动 / 自适应扳机 / 触控板")
        self.geometry("900x700")
        self.minsize(780, 600)

        self.engine = DualSenseEngine()
        # Virtual (ViGEmBus) gamepad is OPTIONAL.  It is off by default so the
        # client and the graphical test view always come up even when the local
        # ViGEmBus install is broken.  Enable it from the 系统 / 驱动 tab.
        self.engine.use_virtual_gamepad = False
        self._auto_connect = auto_connect
        self._start_test = start_test
        self._build_style()
        self._build_ui()
        self._log("准备就绪。点击「连接手柄」开始；「手柄测试」页可实时可视化按键/摇杆/扳机。")
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.after(60, self._tick)

    # ------------------------------------------------------------------
    def _build_style(self) -> None:
        style = ttk.Style()
        try:
            style.theme_use("vista")
        except tk.TclError:
            pass
        style.configure("TNotebook.Tab", padding=(14, 6))
        style.configure("Head.TLabel", font=("Microsoft YaHei UI", 10, "bold"))
        style.configure("Val.TLabel", font=("Consolas", 10))
        style.configure("OK.TLabel", foreground="#0a7d32")
        style.configure("Bad.TLabel", foreground="#c62828")

    def _log(self, text: str) -> None:
        if not hasattr(self, "log_text"):
            return
        self.log_text.configure(state="normal")
        self.log_text.insert("end", text + "\n")
        self.log_text.see("end")
        self.log_text.configure(state="disabled")

    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        self._ready = False
        top = ttk.Frame(self, padding=(10, 8))
        top.pack(fill="x")
        self.btn_connect = ttk.Button(top, text="连接手柄", command=self._on_connect)
        self.btn_connect.pack(side="left")
        self.btn_disconnect = ttk.Button(top, text="断开", command=self._on_disconnect)
        self.btn_disconnect.pack(side="left", padx=6)
        self.btn_quit = ttk.Button(top, text="退出", command=self._on_close)
        self.btn_quit.pack(side="left")
        self.lbl_status = ttk.Label(top, text="未连接", style="Head.TLabel")
        self.lbl_status.pack(side="left", padx=18)

        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        self._tab_test()
        self._tab_status()
        self._tab_device()
        self._tab_sensors()
        self._tab_triggers()
        self._tab_touchpad()
        self._tab_mapping()
        self._tab_lights()
        self._tab_system()
        self._ready = True
        if self._start_test:
            self.nb.select(self.tab_test)
        if self._auto_connect:
            self.after(120, self._on_connect)

    # ------------------------------------------------------------------
    # 手柄测试  (live graphical detection view, joy.cpl / Xbox style)
    # ------------------------------------------------------------------
    def _tab_test(self) -> None:
        f = ttk.Frame(self.nb, padding=6)
        self.nb.add(f, text=" 手柄测试 ")
        self.tab_test = f
        self.test_canvas = tk.Canvas(f, width=860, height=512, bg="#171b22",
                                     highlightthickness=0)
        self.test_canvas.pack(fill="both", expand=True)

    def _draw_test(self, state, frame, status) -> None:
        c = getattr(self, "test_canvas", None)
        if c is None:
            return
        try:
            self._draw_test_inner(c, state, frame, status)
        except Exception:
            pass

    def _ds_photo(self, tw, th):
        """按目标框平滑缩放底图；缓存到 self._ds_cache。返回 (photo, w, h)。"""
        import os as _os
        base = getattr(sys, "_MEIPASS", _os.path.dirname(_os.path.abspath(__file__)))
        key = (int(tw), int(th))
        cache = getattr(self, "_ds_cache", None)
        if cache and cache[0] == key:
            return cache[1], cache[2], cache[3]
        hi = _os.path.join(base, "dualsense.png")
        lo = _os.path.join(base, "dualsense_small.png")
        photo = None
        w = int(tw)
        h = int(th)
        try:
            from PIL import Image, ImageTk
            src = Image.open(hi if _os.path.exists(hi) else lo).convert("RGB")
            sw, sh = src.size
            sc = min(w / sw, h / sh)
            nw, nh = max(1, int(sw * sc)), max(1, int(sh * sc))
            photo = ImageTk.PhotoImage(src.resize((nw, nh), Image.LANCZOS))
            w, h = nw, nh
        except Exception:
            try:
                p = tk.PhotoImage(file=lo if _os.path.exists(lo) else hi)
                bw, bh = p.width(), p.height()
                if bw <= w:
                    z = max(1, int(w // bw))
                    p = p.zoom(z, z)
                    w, h = bw * z, bh * z
                else:
                    d = max(1, int(bw // w))
                    p = p.subsample(d, d)
                    w, h = bw // d, bh // d
                photo = p
            except Exception:
                photo = None
        self._ds_cache = (key, photo, w, h)
        return photo, w, h

    def _draw_test_inner(self, c, state, frame, status) -> None:
        c.delete("all")
        BG = "#020613"
        GLOW = "#4fc3f7"
        PAD_E = "#2f3742"
        SUB, INK = "#8a97a8", "#c8d2dc"
        X_ON = "#66bb6a"
        C_TRI, C_CIR, C_CRS, C_SQR = "#33c46a", "#ff4d6d", "#38a8ff", "#ff6ec7"
        c.configure(bg=BG)

        # 设计基准 860x512：按画布实际尺寸等比缩放并居中
        cw, ch = c.winfo_width(), c.winfo_height()
        if cw < 60 or ch < 60:
            cw, ch = 860, 512
        s = max(0.45, min(cw / 860.0, ch / 512.0, 4.0))
        ox = (cw - 860.0 * s) / 2.0
        oy = (ch - 512.0 * s) / 2.0

        def X(x):
            return ox + x * s
        def Y(y):
            return oy + y * s
        def L(v):
            return v * s
        def FS(pt):
            return max(7, int(round(pt * s)))
        def W(pt):
            return max(1, int(round(pt * s)))

        def text(dx, dy, t, fill=INK, size=10, anchor="w", bold=False, mono=False):
            c.create_text(X(dx), Y(dy), text=t, fill=fill, anchor=anchor,
                          font=("Consolas" if mono else "Microsoft YaHei UI",
                                FS(size), "bold" if bold else "normal"))

        def pressed(key):
            for k, _l, mask, shift in BUTTON_KEYS:
                if k == key:
                    return bool((state.buttons >> shift) & mask)
            return False

        text(24, 22, "手柄实时检测", size=13, bold=True)
        text(24, 42, "PS5 DualSense 实物底图 · 直连 HID · 随窗口自适应缩放",
             fill=SUB, size=9)

        # 底图（设计框 IX,IY,IMG_W,IMG_H）
        IX, IY, IMG_W, IMG_H = 12, 64, 500, 333
        photo, pw, ph = self._ds_photo(IMG_W * s, IMG_H * s)
        if photo is not None:
            img_x0 = X(IX) + (IMG_W * s - pw) / 2.0
            img_y0 = Y(IY) + (IMG_H * s - ph) / 2.0
            c.create_image(img_x0, img_y0, anchor="nw", image=photo)

            def fxy(u, v):
                return img_x0 + u * pw, img_y0 + v * ph
        else:
            c.create_rectangle(X(IX), Y(IY), X(IX + IMG_W), Y(IY + IMG_H),
                               outline=PAD_E)
            text(IX + IMG_W / 2, IY + IMG_H / 2, "底图缺失", fill="#ffb300",
                 anchor="center")

            def fxy(u, v):
                return X(IX + u * IMG_W), Y(IY + v * IMG_H)

        def hl(u, v, r, color=GLOW):
            x, y = fxy(u, v)
            rr = L(r)
            c.create_oval(x - rr, y - rr, x + rr, y + rr, fill=color,
                          outline="#ffffff", width=W(3))
            c.create_oval(x - rr - W(4), y - rr - W(4), x + rr + W(4), y + rr + W(4),
                          outline="#ffffff", width=W(2))

        # 触控板
        tp_on = pressed("touchpad")
        tcx, tcy = fxy(0.45, 0.18)
        hw, hh = 0.11 * pw, 0.085 * ph
        if tp_on:
            c.create_rectangle(tcx - hw, tcy - hh, tcx + hw, tcy + hh,
                               fill=GLOW, stipple="gray25", outline=GLOW, width=W(3))
        else:
            c.create_rectangle(tcx - hw, tcy - hh, tcx + hw, tcy + hh,
                               outline="#5a6472", width=1)
        for p, col in ((state.touch0, "#1e88e5"), (state.touch1, "#fb8c00")):
            if p.active:
                u = 0.34 + max(0.0, min(1.0, p.x / 1920.0)) * 0.22
                v = 0.10 + max(0.0, min(1.0, p.y / 1080.0)) * 0.16
                x, y = fxy(u, v)
                r = L(9)
                c.create_oval(x - r * 1.7, y - r * 1.7, x + r * 1.7, y + r * 1.7,
                              outline=col, width=W(2))
                c.create_oval(x - r, y - r, x + r, y + r, fill=col,
                              outline="#ffffff", width=2)
        text(IX + IMG_W / 2, IY - 12, "触控板 · 触点 %d%s" %
             (state.touch_count, " · 按下" if tp_on else ""),
             fill=SUB, size=9, anchor="center")

        # Create / Options
        if pressed("create"):
            hl(0.24, 0.12, 8)
        if pressed("options"):
            hl(0.65, 0.12, 8)

        # 十字键
        dpx, dpy = state.dpad
        for (ddx, ddy, u, v) in ((0, -1, 0.16, 0.22), (0, 1, 0.16, 0.32),
                                 (-1, 0, 0.11, 0.27), (1, 0, 0.21, 0.27)):
            if dpx == ddx and dpy == ddy and (ddx or ddy):
                hl(u, v, 11)

        # 动作键 △○✕□
        for key, u, v, col in (("triangle", 0.71, 0.18, C_TRI),
                               ("circle", 0.78, 0.28, C_CIR),
                               ("cross", 0.71, 0.38, C_CRS),
                               ("square", 0.64, 0.28, C_SQR)):
            if pressed(key):
                hl(u, v, 13, col)

        # 双摇杆
        def stick(u, v, raw_x, raw_y, click_key, lab):
            sx, sy = fxy(u, v)
            R = L(22)
            c.create_oval(sx - R, sy - R, sx + R, sy + R, outline=SUB, width=1)
            nxn = max(-1.0, min(1.0, (raw_x - 127.5) / 127.5))
            nyn = max(-1.0, min(1.0, (raw_y - 127.5) / 127.5))
            off = abs(nxn) > 0.02 or abs(nyn) > 0.02
            dx, dy = sx + nxn * L(13), sy + nyn * L(13)
            col = GLOW if (off or pressed(click_key)) else "#5a6472"
            r = L(9)
            c.create_oval(dx - r, dy - r, dx + r, dy + r, fill=col,
                          outline="#ffffff", width=2)
            text(IX + IMG_W * u, IY + IMG_H * v + 30,
                 f"{lab} {int(nxn*100)},{int(-nyn*100)}", fill=SUB, size=8,
                 anchor="center", mono=True)
        stick(0.29, 0.47, state.lx, state.ly, "l3", "L3")
        stick(0.60, 0.47, state.rx, state.ry, "r3", "R3")

        # PS / 麦克风
        if pressed("ps"):
            hl(0.45, 0.47, 11)
        if pressed("mute"):
            hl(0.45, 0.38, 7)

        # 肩键 / 扳机（设计坐标，缩放）
        text(IX + 4, 392, "肩键 / 扳机", fill=SUB, size=9)

        def shcell(x, lab, val, key_trig, key_bum):
            w, h = 108, 15
            ty = 400
            r1 = pressed(key_bum)
            c.create_rectangle(X(x), Y(ty), X(x + w), Y(ty + h),
                               fill=GLOW if r1 else "#0f141b", outline=PAD_E, width=W(2))
            c.create_text(X(x + w / 2), Y(ty + h / 2), text=lab + "1",
                          fill="#0c1118" if r1 else SUB, font=("Consolas", FS(9), "bold"))
            ty2 = ty + h + 4
            c.create_rectangle(X(x), Y(ty2), X(x + w), Y(ty2 + h),
                               fill="#0f141b", outline=GLOW if pressed(key_trig) else PAD_E,
                               width=W(2))
            fw = max(0.0, min(1.0, val / 255.0)) * (L(w) - 4)
            c.create_rectangle(X(x) + 2, Y(ty2) + 2, X(x) + 2 + fw, Y(ty2 + h) - 2,
                               fill=GLOW, outline="")
            c.create_text(X(x + w / 2), Y(ty2 + h / 2), text=lab + f"2  {val}",
                          fill="#0c1118" if val > 140 else SUB,
                          font=("Consolas", FS(9), "bold"))
        shcell(IX + 8, "L", state.l2, "l2", "l1")
        shcell(IX + IMG_W - 116, "R", state.r2, "r2", "r1")

        # 右侧 XInput 输出（设计坐标，缩放）
        x0 = 560
        text(x0, 22, "XInput 输出", size=12, bold=True)
        text(x0, 42, "游戏实际收到的虚拟手柄信号", fill=SUB, size=9)

        def nrm(v):
            return max(-1.0, min(1.0, v / 32767.0))

        def xring(cx, cy, r, vx, vy, lab):
            c.create_oval(X(cx - r), Y(cy - r), X(cx + r), Y(cy + r),
                          outline=PAD_E, width=W(2))
            c.create_line(X(cx - r), Y(cy), X(cx + r), Y(cy), fill="#2b3543")
            c.create_line(X(cx), Y(cy - r), X(cx), Y(cy + r), fill="#2b3543")
            mx, my = X(cx + vx * r), Y(cy + vy * r)
            on = abs(vx) > 0.02 or abs(vy) > 0.02
            rr = L(11)
            c.create_oval(mx - rr, my - rr, mx + rr, my + rr,
                          fill=X_ON if on else "#556377",
                          outline="#ffffff" if on else "#7a8798", width=2)
            text(cx, cy + r + 12, lab, fill=SUB, size=9, anchor="center")
        xring(x0 + 44, 104, 34, nrm(frame.lx), nrm(frame.ly), "左摇杆")
        xring(x0 + 150, 104, 34, nrm(frame.rx), nrm(frame.ry), "右摇杆")

        def xbar(cx, lab, val):
            bw, bh, y0 = 22, 108, 70
            c.create_rectangle(X(cx), Y(y0), X(cx + bw), Y(y0 + bh),
                               outline=PAD_E, width=W(2), fill="#0f141b")
            fh = max(0.0, min(1.0, val / 255.0)) * L(bh)
            c.create_rectangle(X(cx) + 1, Y(y0 + bh) - fh, X(cx + bw) - 1, Y(y0 + bh) - 1,
                               fill=X_ON, outline="")
            text(cx + bw / 2, y0 + bh + 12, lab, fill=SUB, size=9, anchor="center")
        xbar(x0 + 232, "LT", frame.lt)
        xbar(x0 + 262, "RT", frame.rt)

        xb = [("A", "a"), ("B", "b"), ("X", "x"), ("Y", "y"),
              ("LB", "lb"), ("RB", "rb"), ("View", "back"), ("Menu", "start"),
              ("LS", "l3"), ("RS", "r3"), ("Guide", "guide")]
        bw = 76
        for i, (lab, act) in enumerate(xb):
            r, col = divmod(i, 4)
            on = bool(frame.buttons & ACTION_BITS[act])
            by = 196 + r * 36
            bx = x0 + col * (bw + 8)
            c.create_rectangle(X(bx), Y(by), X(bx + bw), Y(by + 30),
                               fill=X_ON if on else "#0f141b",
                               outline=X_ON if on else PAD_E, width=W(2))
            c.create_text(X(bx + bw / 2), Y(by + 15), text=lab,
                          fill="#0c1118" if on else SUB, font=("Consolas", FS(10), "bold"))
        for i, (nm, act) in enumerate([("↑", "dpad_up"), ("↓", "dpad_down"),
                                       ("←", "dpad_left"), ("→", "dpad_right")]):
            on = bool(frame.buttons & ACTION_BITS[act])
            bx = x0 + 56 + i * 56
            by = 304
            c.create_rectangle(X(bx), Y(by), X(bx + 48), Y(by + 28),
                               fill="#26a69a" if on else "#0f141b",
                               outline="#26a69a" if on else PAD_E, width=W(2))
            c.create_text(X(bx + 24), Y(by + 14), text="D" + nm,
                          fill="#0c1118" if on else SUB, font=("Consolas", FS(10), "bold"))
        text(x0, 350, f"触控鼠标: {'开' if status.get('touch_as_mouse') else '关'}"
             f"    陀螺仪鼠标: {'开' if status.get('gyro_as_mouse') else '关'}",
             fill=SUB, size=9)

        # 底部状态栏（两行，缩放）
        conn = status.get("connected")
        vigem = "已启用(玩家%d)" % status["vigem_user_index"] \
            if status.get("vigem_connected") else "未启用"
        l1 = (f"状态: {'● 已连接' if conn else '○ 未连接'}        "
              f"型号: {status['info'].product or '-'}        "
              f"电量: {state.battery_percent}%{'(充电)' if state.is_charging else ''}")
        l2 = (f"采样: {status.get('fps', 0):.0f} Hz        "
              f"帧: {status.get('frames', 0)}        "
              f"虚拟手柄: {vigem}")
        c.create_rectangle(X(16), Y(452), X(844), Y(504), fill="#0f141b", outline=PAD_E)
        text(28, 469, l1, fill=(GLOW if conn else SUB), size=10, anchor="w")
        text(28, 489, l2, fill=(GLOW if conn else SUB), size=10, anchor="w")
        if not conn:
            text(700, 478, "← 点上方「连接手柄」开始检测", fill="#ffb300",
                 anchor="center", size=10)

    # ------------------------------------------------------------------
    # 状态
    # ------------------------------------------------------------------
    def _tab_status(self) -> None:
        f = ttk.Frame(self.nb, padding=12)
        self.nb.add(f, text=" 状态 ")

        info = ttk.LabelFrame(f, text="设备信息", padding=8)
        info.pack(fill="x")
        self.info_vars = {}
        for key, label in (("product", "型号"), ("mac", "蓝牙 MAC"),
                           ("firmware", "固件"), ("battery", "电量"),
                           ("fps", "采样率"), ("vigem", "虚拟手柄"),
                           ("error", "状态")):
            row = ttk.Frame(info)
            row.pack(fill="x", pady=1)
            ttk.Label(row, text=f"{label}:", width=10).pack(side="left")
            var = tk.StringVar(value="-")
            self.info_vars[key] = var
            ttk.Label(row, textvariable=var, style="Val.TLabel").pack(side="left")

        btns = ttk.LabelFrame(f, text="按键", padding=8)
        btns.pack(fill="x", pady=(10, 0))
        self.btn_labels = {}
        for idx, (key, label, _mask, _shift) in enumerate(BUTTON_KEYS):
            r, c = divmod(idx, 5)
            lb = tk.Label(btns, text=label, width=8, height=2,
                          relief="ridge", borderwidth=1, bg="#f0f0f0",
                          fg="#333333")
            lb.grid(row=r, column=c, padx=3, pady=3)
            self.btn_labels[key] = lb

        axes = ttk.LabelFrame(f, text="摇杆 / 扳机", padding=8)
        axes.pack(fill="x", pady=(10, 0))
        self.axis_bars = {}
        for name in ("LX", "LY", "RX", "RY", "L2", "R2"):
            row = ttk.Frame(axes)
            row.pack(fill="x", pady=2)
            ttk.Label(row, text=name, width=4).pack(side="left")
            bar = ttk.Progressbar(row, maximum=255, length=360)
            bar.pack(side="left", fill="x", expand=True)
            var = tk.StringVar(value="0")
            ttk.Label(row, textvariable=var, width=6, style="Val.TLabel").pack(side="left")
            self.axis_bars[name] = (bar, var)

        touch = ttk.LabelFrame(f, text="触控板", padding=8)
        touch.pack(fill="both", expand=True, pady=(10, 0))
        self.touch_canvas = tk.Canvas(touch, height=140, bg="#20242b",
                                      highlightthickness=0)
        self.touch_canvas.pack(fill="both", expand=True)
        self.touch_label = ttk.Label(touch, text="无触控", style="Val.TLabel")
        self.touch_label.pack(anchor="w")

    # ------------------------------------------------------------------
    # 自适应扳机
    # ------------------------------------------------------------------
    def _tab_device(self) -> None:
        from protocol import parse_serial_info  # noqa: F401  (在 _update_status 使用)
        f = ttk.Frame(self.nb, padding=12)
        self.nb.add(f, text=" 设备信息 ")
        self.tab_device = f

        box = ttk.LabelFrame(f, text="出厂 / 诊断信息（连接手柄后自动读取）", padding=10)
        box.pack(fill="both", expand=True)
        self.dev_vars = {}
        rows = [
            ("model", "手柄型号"),
            ("vidpid", "设备标识 (VID:PID)"),
            ("serial", "机身序列号"),
            ("fw", "固件版本"),
            ("build", "固件日期"),
            ("hw", "硬件版本"),
            ("cap", "能力标志 (capability)"),
            ("board", "主板型号 (推测)"),
            ("color", "推测出厂配色"),
            ("genuine", "手柄真伪 (启发式)"),
            ("conn", "连接方式"),
            ("battery", "估算电量"),
            ("charging", "充电状态"),
            ("headphone", "耳机状态"),
            ("mic", "麦克风"),
            ("mac", "蓝牙 MAC"),
            ("report", "输入 / 输出报告长度"),
            ("instance", "设备实例 ID"),
        ]
        for key, label in rows:
            row = ttk.Frame(box)
            row.pack(fill="x", pady=1)
            ttk.Label(row, text=f"{label}:", width=18).pack(side="left")
            var = tk.StringVar(value="-")
            self.dev_vars[key] = var
            ttk.Label(row, textvariable=var, style="Val.TLabel").pack(side="left")

        note = ttk.Label(
            f, justify="left", foreground="#8a97a8",
            text=("说明：主板型号由序列号第 2 位数字推导（已多方验证）；"
                  "配色代码取自序列号第 4~5 位，名称表不完整，未收录的仅显示代码；"
                  "真伪为基于 VID/PID + 序列号格式 + 固件报告可读性的启发式判断，非官方验真。"))
        note.pack(anchor="w", pady=(10, 0))

    def _update_device(self, state, status) -> None:
        from protocol import parse_serial_info
        info = status["info"]
        v = self.dev_vars
        connected = status.get("connected")
        if not connected:
            for var in v.values():
                var.set("-")
            return
        si = parse_serial_info(info.serial)
        model = "DualSense Edge" if info.edge else "DualSense"
        if info.product:
            model = f"{model}  ({info.product})"
        v["model"].set(model)
        v["vidpid"].set(f"{info.vid:04X}:{info.pid:04X}" if info.vid else "-")
        v["serial"].set(info.serial or "未读到（DualSense 不在 HID 字符串描述符暴露序列号；需经 USB hub 读取，部分系统受限）")
        v["fw"].set(info.fw_display or (f"A-{info.update_version:04X}"
                    if info.update_version else (info.firmware or "-")))
        v["build"].set(info.build_time or "-")
        v["hw"].set(f"0x{info.hw_version:08X}" if info.hw_version else "-")
        v["cap"].set(f"0x{info.update_version:04X}"
                     f"{'（支持震动 v2）' if info.update_version >= 0x0630 else ''}"
                     if info.update_version else "-")
        v["board"].set(f"{si['board']}（{si['version']}）" if si["board"]
                       else "需序列号")
        v["color"].set(si["color_name"] if si["color_code"] else "需序列号")
        # 真伪：官方固件标识(FW Type 2/3) + 构建日期可读 + VID/PID 为索尼
        official_fw = info.fw_type in (2, 3)
        sony_vid = (info.vid == 0x054C)
        if official_fw and sony_vid and info.build_time:
            verdict = "符合正品特征（官方固件标识 + 索尼 VID）"
        elif sony_vid and (info.serial or info.build_time):
            verdict = "倾向正品（VID 为索尼，固件信息可读）"
        else:
            verdict = "存疑（固件标识/VID 不符）"
        if si["pattern_ok"]:
            verdict += "；序列号格式自洽"
        v["genuine"].set(verdict)
        v["conn"].set("USB" if state.usb_link else "蓝牙")
        v["battery"].set(f"{state.battery_percent}%")
        v["charging"].set("充电中" if (state.charging == 0x1) else
                          ("已充满" if (state.charging == 0x2 or state.battery_percent >= 100)
                           else "未充电"))
        v["headphone"].set("已插入" if state.headphone_present else "未连接")
        muted = "（已静音）" if state.mic_muted_hw else ""
        v["mic"].set(("内置麦克风" if state.mic_present else "无") + muted)
        v["mac"].set(info.mac or "-")
        v["report"].set(f"{info.in_len or 64} / {info.out_len or 48} 字节")
        v["instance"].set(info.instance_id or "-")

    def _tab_sensors(self) -> None:
        f = ttk.Frame(self.nb, padding=6)
        self.nb.add(f, text=" 运动传感器 ")
        self.tab_sensors = f

        top = ttk.Frame(f)
        top.pack(fill="x", pady=(0, 4))
        ttk.Button(top, text="记录静止基线（陀螺仪归零）",
                   command=self._calib_gyro).pack(side="left", padx=4)
        ttk.Button(top, text="水平校准（加速度计）",
                   command=self._calib_accel).pack(side="left", padx=4)
        ttk.Button(top, text="重置统计",
                   command=self._reset_sensor_stats).pack(side="left", padx=4)
        self.sens_hint = ttk.Label(top, text="放平静止后点「记录静止基线」，再缓慢转动测试",
                                   foreground="#8a97a8")
        self.sens_hint.pack(side="left", padx=12)

        self.sens_canvas = tk.Canvas(f, width=820, height=380, bg="#0e1218",
                                     highlightthickness=0)
        self.sens_canvas.pack(fill="both", expand=True)
        self.gyro_bias = [0.0, 0.0, 0.0]
        self.accel_ref = None
        self.gyro_max = 0.0

    def _calib_gyro(self) -> None:
        st, _ = self.engine.snapshot()
        self.gyro_bias = [float(v) for v in st.gyro]
        self.gyro_max = 0.0
        self.sens_hint.configure(text=f"已记录陀螺仪基线 {tuple(int(b) for b in self.gyro_bias)}")

    def _calib_accel(self) -> None:
        st, _ = self.engine.snapshot()
        self.accel_ref = tuple(float(v) for v in st.accel)
        self.sens_hint.configure(text=f"已记录水平加速度基准 {tuple(int(a) for a in self.accel_ref)}")

    def _reset_sensor_stats(self) -> None:
        self.gyro_bias = [0.0, 0.0, 0.0]
        self.accel_ref = None
        self.gyro_max = 0.0
        self.sens_hint.configure(text="已重置")

    def _draw_sensors(self, state) -> None:
        import math
        c = getattr(self, "sens_canvas", None)
        if c is None:
            return
        try:
            self._draw_sensors_inner(c, state)
        except Exception:
            pass

    def _draw_sensors_inner(self, c, state) -> None:
        import math
        c.delete("all")
        INK, SUB = "#c8d2dc", "#8a97a8"
        GLOW, X_ON = "#4fc3f7", "#66bb6a"
        ACC = "#ff8a65"

        def text(x, y, s, fill=INK, size=10, anchor="w", bold=False, mono=False):
            c.create_text(x, y, text=s, fill=fill, anchor=anchor,
                          font=("Consolas" if mono else "Microsoft YaHei UI",
                                size, "bold" if bold else "normal"))

        gx, gy, gz = state.gyro
        ax, ay, az = state.accel
        gxb = gx - self.gyro_bias[0]
        gyb = gy - self.gyro_bias[1]
        gzb = gz - self.gyro_bias[2]
        # 角速度估算：±2000 dps / 32768
        dps = 2000.0 / 32768.0
        gmag = math.sqrt(gxb * gxb + gyb * gyb + gzb * gzb) * dps
        self.gyro_max = max(self.gyro_max, gmag)

        # 姿态（比例，与量程无关）
        roll = math.degrees(math.atan2(ax, az if az else 1))
        pitch = math.degrees(math.atan2(-ay, math.sqrt(ax * ax + az * az) or 1))
        # 加速度估算：±8g / 4096（近似）
        gfac = 8.0 / 4096.0

        text(16, 20, "运动传感器 · 陀螺仪 + 加速度计", size=13, bold=True)
        text(16, 42, "陀螺仪为原始 int16；角速度/重力为估算值，姿态(roll/pitch)与量程无关更可靠",
             fill=SUB, size=9)

        def bar(x, y, w, h, val, vmax, color, label, valtext):
            mid = y + h / 2
            c.create_rectangle(x, y, x + w, y + h, outline="#3a4655", fill="#0f141b")
            c.create_line(x + w / 2, y, x + w / 2, y + h, fill="#2b3543")
            frac = max(-1.0, min(1.0, val / (vmax or 1)))
            if frac >= 0:
                c.create_rectangle(x + w / 2, y + 2, x + w / 2 + frac * w / 2, y + h - 2,
                                   fill=color, outline="")
            else:
                c.create_rectangle(x + w / 2 + abs(frac) * w / 2, y + 2, x + w / 2, y + h - 2,
                                   fill=color, outline="")
            text(x, y - 4, label, fill=INK, size=10, bold=True)
            text(x + w, y - 4, valtext, fill=SUB, size=9, anchor="e", mono=True)

        # 陀螺仪三轴
        text(16, 70, "陀螺仪 Gyro (deg/s)", size=11, bold=True)
        bar(16, 90, 360, 22, gxb, 32768, GLOW, "X", f"{gxb*dps:+8.2f}  raw {int(gxb)}")
        bar(16, 130, 360, 22, gyb, 32768, GLOW, "Y", f"{gyb*dps:+8.2f}  raw {int(gyb)}")
        bar(16, 170, 360, 22, gzb, 32768, GLOW, "Z", f"{gzb*dps:+8.2f}  raw {int(gzb)}")
        text(16, 210, f"角速度合成: {gmag:6.2f} deg/s    峰值(本次): {self.gyro_max:6.2f}",
             fill=SUB, size=10, mono=True)
        moving = "运动中" if gmag > 8 else "近似静止"
        text(16, 232, f"状态: {moving}", fill=(GLOW if gmag > 8 else X_ON), size=10, bold=True)

        # 加速度计三轴
        text(430, 70, "加速度计 Accel (g)", size=11, bold=True)
        bar(430, 90, 360, 22, ax, 32768, ACC, "X", f"{ax*gfac:+7.3f}  raw {int(ax)}")
        bar(430, 130, 360, 22, ay, 32768, ACC, "Y", f"{ay*gfac:+7.3f}  raw {int(ay)}")
        bar(430, 170, 360, 22, az, 32768, ACC, "Z", f"{az*gfac:+7.3f}  raw {int(az)}")

        # 姿态球
        bcx, bcy, br = 510, 300, 70
        c.create_oval(bcx - br, bcy - br, bcx + br, bcy + br, outline="#3a4655", width=2)
        c.create_oval(bcx - br / 2, bcy - br / 2, bcx + br / 2, bcy + br / 2, outline="#2b3543")
        c.create_line(bcx - br, bcy, bcx + br, bcy, fill="#2b3543")
        c.create_line(bcx, bcy - br, bcx, bcy + br, fill="#2b3543")
        # roll→x, pitch→y，映射 ±45° 到半径
        px = bcx + max(-1, min(1, roll / 45.0)) * br
        py = bcy + max(-1, min(1, pitch / 45.0)) * br
        c.create_oval(px - 8, py - 8, px + 8, py + 8, fill=X_ON, outline="#ffffff", width=2)
        text(bcx, bcy + br + 16, "姿态球（重力方向）", fill=SUB, size=9, anchor="center")

        flat = abs(roll) < 3 and abs(pitch) < 3
        text(620, 250, f"Roll  {roll:+7.2f}°", fill=INK, size=11, mono=True)
        text(620, 274, f"Pitch {pitch:+7.2f}°", fill=INK, size=11, mono=True)
        text(620, 300, ("水平 ✓" if flat else "倾斜"), fill=(X_ON if flat else ACC),
             size=11, bold=True)
        if self.accel_ref:
            text(620, 324, f"水平基准 raw={tuple(int(v) for v in self.accel_ref)}",
                 fill=SUB, size=9, mono=True)

    def _tab_triggers(self) -> None:
        f = ttk.Frame(self.nb, padding=12)
        self.nb.add(f, text=" 自适应扳机 ")

        ttk.Label(f, text="预设（同时应用于左右扳机）:").grid(row=0, column=0,
                                                            columnspan=4, sticky="w")
        self.preset_var = tk.StringVar(value="medium")
        cb = ttk.Combobox(f, textvariable=self.preset_var, state="readonly",
                          values=list(PRESETS.keys()),
                          width=22)
        cb.grid(row=1, column=0, sticky="w")
        cb.bind("<<ComboboxSelected>>", self._on_preset)
        ttk.Button(f, text="应用预设", command=self._on_preset).grid(
            row=1, column=1, sticky="w", padx=6)
        self.preset_hint = tk.StringVar(value=PRESETS["medium"].hint)
        ttk.Label(f, textvariable=self.preset_hint).grid(
            row=1, column=2, columnspan=2, sticky="w")

        self.side_widgets = {}
        for col, (side, title) in enumerate((("left", "L2 左扳机"),
                                             ("right", "R2 右扳机"))):
            self._build_trigger_side(f, side, title, col)

        clutch = ttk.LabelFrame(f, text="离合 (Clutch) — 按住按钮临时把另一侧扳机顶到硬卡点",
                                 padding=8)
        clutch.grid(row=3, column=0, columnspan=4, sticky="ew", pady=(12, 0))
        self.clutch_enabled = tk.BooleanVar(value=False)
        ttk.Checkbutton(clutch, text="启用", variable=self.clutch_enabled,
                        command=self._on_trigger_change).grid(row=0, column=0, sticky="w")
        self.clutch_btn = tk.StringVar(value="l1")
        ttk.Combobox(clutch, textvariable=self.clutch_btn, state="readonly",
                     values=["l1", "r1", "cross", "circle"],
                     width=8).grid(row=0, column=1, sticky="w", padx=6)
        ttk.Label(clutch, text="触发按钮").grid(row=0, column=2, sticky="w")
        ttk.Label(clutch, text="硬卡点位置").grid(row=0, column=3, sticky="w")
        self.clutch_zone = tk.IntVar(value=5)
        ttk.Spinbox(clutch, from_=2, to=9, textvariable=self.clutch_zone,
                    width=5, command=self._on_trigger_change).grid(row=0, column=4)
        ttk.Button(clutch, text="复位扳机效果", command=self._on_trigger_reset
                   ).grid(row=0, column=5, padx=12)

        self.trig_state = ttk.Label(f, text="", style="Val.TLabel")
        self.trig_state.grid(row=4, column=0, columnspan=4, sticky="w", pady=(10, 0))

    def _build_trigger_side(self, parent, side, title, col):
        box = ttk.LabelFrame(parent, text=title, padding=8)
        box.grid(row=2, column=col * 2, columnspan=2, sticky="nsew", padx=6,
                 pady=(12, 0))

        w = {}
        ttk.Label(box, text="模式").grid(row=0, column=0, sticky="w")
        mode = ttk.Combobox(box, state="readonly", values=MODE_CHOICES, width=12)
        mode.grid(row=0, column=1, sticky="w", padx=4)
        mode.bind("<<ComboboxSelected>>", lambda e, s=side: self._on_trigger_change())
        w["mode"] = mode

        ttk.Label(box, text="力度").grid(row=1, column=0, sticky="w")
        strength = ttk.Scale(box, from_=1, to=8, orient="horizontal",
                             command=lambda v, s=side: self._on_trigger_change())
        strength.grid(row=1, column=1, sticky="ew", padx=4)
        w["strength"] = strength

        ttk.Label(box, text="起始分区").grid(row=2, column=0, sticky="w")
        start = ttk.Scale(box, from_=0, to=8, orient="horizontal",
                          command=lambda v, s=side: self._on_trigger_change())
        start.grid(row=2, column=1, sticky="ew", padx=4)
        w["start"] = start

        ttk.Label(box, text="结束分区").grid(row=3, column=0, sticky="w")
        end = ttk.Scale(box, from_=1, to=9, orient="horizontal",
                        command=lambda v, s=side: self._on_trigger_change())
        end.grid(row=3, column=1, sticky="ew", padx=4)
        w["end"] = end

        ttk.Label(box, text="频率 Hz").grid(row=4, column=0, sticky="w")
        freq = ttk.Scale(box, from_=5, to=60, orient="horizontal",
                         command=lambda v, s=side: self._on_trigger_change())
        freq.grid(row=4, column=1, sticky="ew", padx=4)
        w["freq"] = freq

        curve_frame = ttk.LabelFrame(box, text="自定义曲线 (10 段分区力度 0-8)",
                                     padding=4)
        curve_frame.grid(row=5, column=0, columnspan=2, sticky="ew", pady=(8, 0))
        w["curve"] = []
        for i in range(10):
            tk.Label(curve_frame, text=str(i + 1)).grid(row=0, column=i)
            var = tk.IntVar(value=0)
            sc = ttk.Scale(curve_frame, from_=0, to=8, orient="horizontal",
                           variable=var, length=60,
                           command=lambda v, s=side, i=i: self._on_curve_change())
            sc.grid(row=1, column=i, padx=1)
            w["curve"].append(var)

        self.side_widgets[side] = w
        box.columnconfigure(1, weight=1)

    # ------------------------------------------------------------------
    # 触控板
    # ------------------------------------------------------------------
    def _tab_touchpad(self) -> None:
        f = ttk.Frame(self.nb, padding=12)
        self.nb.add(f, text=" 触控板 ")

        cfg = self.engine.mapping.touchpad_cfg
        self.tp_mode = tk.StringVar(value=cfg.mode)
        ttk.Label(f, text="触控板行为:").grid(row=0, column=0, sticky="w")
        modes = ttk.Frame(f)
        modes.grid(row=0, column=1, sticky="w")
        for text, value in (("关闭", "off"), ("当鼠标", "mouse"),
                            ("当触摸按钮", "buttons")):
            ttk.Radiobutton(modes, text=text, value=value,
                            variable=self.tp_mode,
                            command=self._on_touchpad_change).pack(side="left",
                                                                   padx=4)

        ttk.Label(f, text="灵敏度").grid(row=1, column=0, sticky="w", pady=6)
        self.tp_sens = ttk.Scale(f, from_=0.2, to=4.0, orient="horizontal",
                                 command=self._on_touchpad_change)
        self.tp_sens.set(cfg.sensitivity)
        self.tp_sens.grid(row=1, column=1, sticky="ew", padx=6)

        self.tp_tap = tk.BooleanVar(value=cfg.tap_to_click)
        ttk.Checkbutton(f, text="轻点 = 左键单击", variable=self.tp_tap,
                        command=self._on_touchpad_change).grid(row=2, column=1,
                                                              sticky="w")
        self.tp_scroll = tk.BooleanVar(value=cfg.two_finger_scroll)
        ttk.Checkbutton(f, text="双指滚动", variable=self.tp_scroll,
                        command=self._on_touchpad_change).grid(row=3, column=1,
                                                              sticky="w")
        self.tp_invert = tk.BooleanVar(value=cfg.invert_scroll)
        ttk.Checkbutton(f, text="反转滚动方向", variable=self.tp_invert,
                        command=self._on_touchpad_change).grid(row=4, column=1,
                                                              sticky="w")
        ttk.Label(f, text="滚动速度").grid(row=5, column=0, sticky="w")
        self.tp_scroll_speed = ttk.Scale(f, from_=0.2, to=4.0,
                                          orient="horizontal",
                                          command=self._on_touchpad_change)
        self.tp_scroll_speed.set(cfg.scroll_speed)
        self.tp_scroll_speed.grid(row=5, column=1, sticky="ew", padx=6)

        ttk.Label(f, text="左键绑定").grid(row=6, column=0, sticky="w", pady=6)
        self.tp_left_bind = ttk.Combobox(
            f, state="readonly", width=14,
            values=["touchpad", "l1", "r1", "off"])
        self.tp_left_bind.set(cfg.left_click_button)
        self.tp_left_bind.grid(row=6, column=1, sticky="w", padx=6)
        self.tp_left_bind.bind("<<ComboboxSelected>>", self._on_touchpad_change)

        self.tp_gyro = tk.BooleanVar(value=False)
        ttk.Checkbutton(f, text="陀螺仪瞄准（鼠标）", variable=self.tp_gyro,
                        command=self._on_touchpad_change).grid(row=7, column=1,
                                                              sticky="w")
        ttk.Label(f, text="陀螺仪灵敏度").grid(row=8, column=0, sticky="w")
        self.gyro_sens = ttk.Scale(f, from_=0.2, to=4.0, orient="horizontal",
                                   command=self._on_touchpad_change)
        self.gyro_sens.set(1.0)
        self.gyro_sens.grid(row=8, column=1, sticky="ew", padx=6)

        ttk.Label(f, text=(
            "说明：Windows 原生不会把 DualSense 触控板当作鼠标；\n"
            "本客户端直接读取 HID 报告里的 12 位触点坐标，\n"
            "用 SendInput 注入相对鼠标移动，延迟低于 1 帧。"),
            style="Val.TLabel").grid(row=9, column=0, columnspan=2,
                                     sticky="w", pady=(14, 0))
        f.columnconfigure(1, weight=1)

    # ------------------------------------------------------------------
    # 映射
    # ------------------------------------------------------------------
    def _tab_mapping(self) -> None:
        f = ttk.Frame(self.nb, padding=12)
        self.nb.add(f, text=" 映射 / 死区 ")

        ttk.Label(f, text="DS5 按键", style="Head.TLabel").grid(row=0, column=0,
                                                                padx=8)
        ttk.Label(f, text="XInput 动作", style="Head.TLabel").grid(row=0, column=1,
                                                                   padx=8)
        self.map_vars = {}
        mapping = self.engine.mapping
        rows = [("cross", "cross"), ("circle", "circle"), ("square", "square"),
                ("triangle", "triangle"), ("l1", "l1"), ("r1", "r1"),
                ("l2", "l2"), ("r2", "r2"), ("create", "create"),
                ("options", "options"), ("l3", "l3"), ("r3", "r3"),
                ("ps", "ps"), ("touchpad", "touchpad"), ("mute", "mute")]
        for i, (key, attr) in enumerate(rows, start=1):
            ttk.Label(f, text=key).grid(row=i, column=0, sticky="w", padx=8)
            var = tk.StringVar(value=getattr(mapping, attr))
            cb = ttk.Combobox(f, textvariable=var, state="readonly",
                              values=ACTION_CHOICES, width=16)
            cb.grid(row=i, column=1, sticky="w", padx=8)
            cb.bind("<<ComboboxSelected>>",
                    lambda e, a=attr, v=var: self._on_mapping_change(a, v))
            self.map_vars[attr] = var

        stick = ttk.LabelFrame(f, text="摇杆死区", padding=8)
        stick.grid(row=0, column=3, columnspan=2, sticky="nsew", padx=16)
        ttk.Label(stick, text="左摇杆死区").grid(row=0, column=0, sticky="w")
        self.ls_dead = ttk.Scale(stick, from_=0.0, to=0.4, orient="horizontal",
                                 command=lambda v: self._refresh_mapping_widgets())
        self.ls_dead.set(mapping.left_stick_cfg.deadzone)
        self.ls_dead.grid(row=0, column=1, sticky="ew", padx=6)
        ttk.Label(stick, text="右摇杆死区").grid(row=1, column=0, sticky="w")
        self.rs_dead = ttk.Scale(stick, from_=0.0, to=0.4, orient="horizontal",
                                 command=lambda v: self._refresh_mapping_widgets())
        self.rs_dead.set(mapping.right_stick_cfg.deadzone)
        self.rs_dead.grid(row=1, column=1, sticky="ew", padx=6)
        ttk.Label(stick, text="反死区").grid(row=2, column=0, sticky="w")
        self.anti_dead = ttk.Scale(stick, from_=0.0, to=0.3,
                                   orient="horizontal",
                                   command=lambda v: self._refresh_mapping_widgets())
        self.anti_dead.set(mapping.left_stick_cfg.anti_deadzone)
        self.anti_dead.grid(row=2, column=1, sticky="ew", padx=6)

        trig = ttk.LabelFrame(f, text="扳机", padding=8)
        trig.grid(row=1, column=3, columnspan=2, sticky="nsew", padx=16,
                  pady=10)
        self.hair = tk.BooleanVar(value=False)
        ttk.Checkbutton(trig, text="发夹扳机（>90% 直接满值）",
                        variable=self.hair,
                        command=self._refresh_mapping_widgets).grid(row=0, column=0,
                                                                    sticky="w")
        self.swap_face = tk.BooleanVar(value=True)
        ttk.Checkbutton(trig, text="面键与 Xbox 一致（✕=A）",
                        variable=self.swap_face,
                        command=self._refresh_mapping_widgets).grid(row=1, column=0,
                                                                    sticky="w")

        self.map_preview = ttk.Label(f, text="", style="Val.TLabel")
        self.map_preview.grid(row=17, column=0, columnspan=2, sticky="w",
                              pady=(12, 0))
        f.columnconfigure(1, weight=1)

    # ------------------------------------------------------------------
    # 灯光 / 震动
    # ------------------------------------------------------------------
    def _tab_lights(self) -> None:
        f = ttk.Frame(self.nb, padding=12)
        self.nb.add(f, text=" 灯光 / 震动 ")

        ttk.Label(f, text="光条颜色").grid(row=0, column=0, sticky="w")
        self.light_color = (0, 120, 255)
        self.color_btn = ttk.Button(f, text="选择颜色", command=self._on_color)
        self.color_btn.grid(row=0, column=1, sticky="w", padx=8)
        self.color_preview = tk.Label(f, text="      ", bg="#0078FF",
                                       width=8, relief="ridge")
        self.color_preview.grid(row=0, column=2, sticky="w")

        ttk.Label(f, text="亮度").grid(row=1, column=0, sticky="w", pady=8)
        self.bright = ttk.Combobox(f, state="readonly", width=10,
                                   values=["高", "中", "低"])
        self.bright.current(0)
        self.bright.grid(row=1, column=1, sticky="w", padx=8)
        self.bright.bind("<<ComboboxSelected>>", self._on_brightness)

        ttk.Label(f, text="玩家指示灯").grid(row=2, column=0, sticky="w")
        self.led_vars = []
        for i in range(5):
            var = tk.BooleanVar(value=(i == 0))
            cb = ttk.Checkbutton(f, text=str(i + 1), variable=var,
                                  command=self._on_leds)
            cb.grid(row=2, column=1 + i, sticky="w")
            self.led_vars.append(var)

        ttk.Label(f, text="震动测试").grid(row=3, column=0, sticky="w", pady=10)
        ttk.Button(f, text="弱马达", command=lambda: self.engine.test_rumble(0, 200)
                   ).grid(row=3, column=1, sticky="w", padx=4)
        ttk.Button(f, text="强马达", command=lambda: self.engine.test_rumble(200, 0)
                   ).grid(row=3, column=2, sticky="w", padx=4)
        ttk.Button(f, text="双马达",
                   command=lambda: self.engine.test_rumble(200, 140)
                   ).grid(row=3, column=3, sticky="w", padx=4)

        self.forward_rumble_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(f, text="把游戏震动转发到真实手柄",
                        variable=self.forward_rumble_var,
                        command=self._on_forward_rumble).grid(row=4, column=0,
                                                              columnspan=2,
                                                              sticky="w",
                                                              pady=(10, 0))
        f.columnconfigure(1, weight=1)

    # ------------------------------------------------------------------
    # 系统
    # ------------------------------------------------------------------
    def _tab_system(self) -> None:
        f = ttk.Frame(self.nb, padding=12)
        self.nb.add(f, text=" 系统 / 驱动 ")

        vpad = ttk.LabelFrame(f, text="虚拟 Xbox 手柄 (ViGEmBus)", padding=8)
        vpad.pack(fill="x", pady=(0, 8))
        self.vpad_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            vpad, text="连接时创建虚拟 Xbox 手柄（串流 / 仅支持 XInput 的游戏需要）",
            variable=self.vpad_var,
            command=self._on_vpad_toggle).pack(anchor="w")
        self.vpad_hint = ttk.Label(
            vpad, style="Val.TLabel",
            text="默认关闭：本机 ViGEmBus 若损坏不影响直连测试与自适应扳机/触控板。"
                 "勾选后重新点「连接手柄」生效。")
        self.vpad_hint.pack(anchor="w", pady=(4, 0))

        self.driver_text = tk.Text(f, height=14, wrap="word", state="disabled",
                                   font=("Consolas", 9))
        sb = ttk.Scrollbar(f, orient="vertical", command=self.driver_text.yview)
        self.driver_text.configure(yscrollcommand=sb.set)
        self.driver_text.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

        btns = ttk.Frame(f)
        btns.pack(fill="x", pady=(8, 0))
        ttk.Button(btns, text="打开驱动安装脚本",
                   command=self._on_open_installer).pack(side="left")
        ttk.Button(btns, text="复制排查命令",
                   command=self._on_copy_help).pack(side="left", padx=6)
        ttk.Button(btns, text="屏蔽物理手柄 (HidHide)",
                   command=self._on_cloak).pack(side="left", padx=6)
        ttk.Button(btns, text="恢复物理手柄可见",
                   command=self._on_uncloak).pack(side="left")

        self.log_text = tk.Text(self, height=6, state="disabled",
                                font=("Consolas", 9))
        self.log_text.pack(fill="x", padx=10, pady=(0, 8))

    # ------------------------------------------------------------------
    # actions
    # ------------------------------------------------------------------
    def _on_connect(self) -> None:
        self.engine.use_virtual_gamepad = bool(self.vpad_var.get())
        self._log("正在连接 DualSense（虚拟手柄: %s）..." %
                  ("开" if self.engine.use_virtual_gamepad else "关"))
        ok = self.engine.start()
        if ok:
            self._log("已连接: " + self.engine.status.info.product)
            if self.engine.use_virtual_gamepad and not self.engine.status.vigem_connected:
                self._log("提示：虚拟手柄未启用（ViGEmBus 不可用）。直连测试、"
                          "自适应扳机与触控板不受影响。可在系统页运行驱动脚本。")
            self.btn_connect.configure(state="disabled")
            self.btn_disconnect.configure(state="normal")
            self.engine.set_lightbar(*self.engine.lightbar_rgb)
        else:
            self._log("连接失败: " + self.engine.status.error)
            messagebox.showwarning("DS5 Bridge", self.engine.status.error)

    def _on_vpad_toggle(self) -> None:
        if self.engine.status.connected:
            self._log("已切换虚拟手柄开关，重新点「连接手柄」后生效。")

    def _on_disconnect(self) -> None:
        self.engine.stop()
        self._log("已断开")
        self.btn_connect.configure(state="normal")
        self.btn_disconnect.configure(state="disabled")

    def _on_preset(self) -> None:
        key = self.preset_var.get()
        if self.engine.triggers.apply_preset(key):
            p = PRESETS[key]
            self.preset_hint.set(p.hint)
            for side, cfg in (("left", p.left), ("right", p.right)):
                self._sync_trigger_widgets(side, cfg)
            self._log(f"已应用扳机预设: {p.label}")
        self._on_trigger_change()

    def _sync_trigger_widgets(self, side, cfg: TriggerSide) -> None:
        w = self.side_widgets[side]
        w["mode"].set(cfg.mode)
        w["strength"].set(cfg.strength)
        w["start"].set(cfg.start_zone)
        w["end"].set(cfg.end_zone)
        w["freq"].set(cfg.frequency)
        for i, var in enumerate(w["curve"]):
            var.set(cfg.curve[i] if i < len(cfg.curve) else 0)

    def _on_curve_change(self) -> None:
        self._on_trigger_change()

    def _on_trigger_change(self) -> None:
        if not getattr(self, "_ready", False):
            return
        for side in ("left", "right"):
            w = self.side_widgets[side]
            cfg = self.engine.triggers.left if side == "left" \
                else self.engine.triggers.right
            cfg.mode = w["mode"].get()
            cfg.strength = int(float(w["strength"].get()))
            cfg.start_zone = int(float(w["start"].get()))
            cfg.end_zone = int(float(w["end"].get()))
            cfg.frequency = int(float(w["freq"].get()))
            cfg.curve = [v.get() for v in w["curve"]]
        self.engine.triggers.clutch.enabled = self.clutch_enabled.get()
        self.engine.triggers.clutch.button = self.clutch_btn.get()
        try:
            self.engine.triggers.clutch.stop_zone = int(self.clutch_zone.get())
        except (tk.TclError, ValueError):
            pass

    def _on_trigger_reset(self) -> None:
        self.engine.triggers.left = TriggerSide()
        self.engine.triggers.right = TriggerSide()
        self._sync_trigger_widgets("left", self.engine.triggers.left)
        self._sync_trigger_widgets("right", self.engine.triggers.right)
        self._log("已复位扳机效果")

    def _on_touchpad_change(self, *args) -> None:
        if not getattr(self, "_ready", False):
            return
        cfg = self.engine.mapping.touchpad_cfg
        cfg.mode = self.tp_mode.get()
        cfg.sensitivity = float(self.tp_sens.get())
        cfg.tap_to_click = bool(self.tp_tap.get())
        cfg.two_finger_scroll = bool(self.tp_scroll.get())
        cfg.invert_scroll = bool(self.tp_invert.get())
        cfg.scroll_speed = float(self.tp_scroll_speed.get())
        cfg.left_click_button = self.tp_left_bind.get()
        self.engine.mapping.gyro_cfg.enabled = bool(self.tp_gyro.get())
        self.engine.mapping.gyro_cfg.sensitivity = float(self.gyro_sens.get())
        self.engine.touchpad_as_mouse = cfg.mode in ("mouse", "buttons")
        self.engine.gyro_as_mouse = self.engine.mapping.gyro_cfg.enabled

    def _on_mapping_change(self, attr=None, var=None) -> None:
        if not getattr(self, "_ready", False):
            return
        m = self.engine.mapping
        if attr is not None and var is not None:
            setattr(m, attr, var.get())
        self._refresh_mapping_widgets()

    def _refresh_mapping_widgets(self) -> None:
        """Apply the stick deadzone / hair trigger widgets to the config."""
        if not getattr(self, "_ready", False):
            return
        m = self.engine.mapping
        for key, v in self.map_vars.items():
            setattr(m, key, v.get())
        m.left_stick_cfg.deadzone = float(self.ls_dead.get())
        m.right_stick_cfg.deadzone = float(self.rs_dead.get())
        m.left_stick_cfg.anti_deadzone = float(self.anti_dead.get())
        m.right_stick_cfg.anti_deadzone = float(self.anti_dead.get())
        m.left_trigger_cfg.hair_trigger = bool(self.hair.get())
        m.right_trigger_cfg.hair_trigger = bool(self.hair.get())
        m.swap_face_buttons = bool(self.swap_face.get())

    def _on_color(self) -> None:
        rgb = colorchooser.askcolor(title="选择光条颜色")
        if rgb and rgb[0]:
            r, g, b = (int(x) for x in rgb[0])
            self.light_color = (r, g, b)
            self.color_preview.configure(bg=f"#{r:02X}{g:02X}{b:02X}")
            self.engine.set_lightbar(r, g, b)

    def _on_brightness(self) -> None:
        idx = self.bright.current()
        self.engine.set_led_brightness(idx)

    def _on_leds(self) -> None:
        mask = 0
        for i, var in enumerate(self.led_vars):
            if var.get():
                mask |= 1 << i
        self.engine.set_player_leds(mask)

    def _on_forward_rumble(self) -> None:
        self.engine.forward_rumble = bool(self.forward_rumble_var.get())

    def _on_open_installer(self) -> None:
        script = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                              "setup_drivers.ps1")
        if os.path.exists(script):
            import subprocess
            subprocess.Popen(["powershell.exe", "-NoProfile", "-Command",
                               f"Start-Process powershell -Verb RunAs "
                               f"-ArgumentList '-NoProfile','-ExecutionPolicy','Bypass','-File','{script}'"])
            self._log("已请求以管理员权限启动驱动安装脚本")
        else:
            self._log("未找到 setup_drivers.ps1")

    def _on_copy_help(self) -> None:
        self.clipboard_clear()
        self.clipboard_append(
            "python ds5bridge/cli.py list\n"
            "python ds5bridge/cli.py monitor\n"
            "powershell -ExecutionPolicy Bypass -File ds5bridge/setup_drivers.ps1")
        self._log("排查命令已复制到剪贴板")

    def _on_cloak(self) -> None:
        import hidhide
        if not hidhide.installed():
            self._log("未安装 HidHide，请先运行 setup_drivers.ps1")
            messagebox.showinfo("DS5 Bridge",
                                "未安装 HidHide 驱动。\n请先运行 setup_drivers.ps1 "
                                "安装后重启。")
            return
        ok, msg = hidhide.cloak()
        self._log(msg)
        if ok:
            messagebox.showinfo("DS5 Bridge",
                                "已屏蔽物理手柄。\n\n注意：屏蔽后需要重新插拔手柄"
                                "（或重启设备管理器中的 USB 设备）才会生效。")

    def _on_uncloak(self) -> None:
        import hidhide
        ok, msg = hidhide.uncloak()
        self._log(msg)

    # ------------------------------------------------------------------
    # live update
    # ------------------------------------------------------------------
    def _tick(self) -> None:
        try:
            self._update_status()
        except Exception:
            pass
        self.after(60, self._tick)

    def _update_status(self) -> None:
        state, status = self.engine.snapshot()
        status["touch_as_mouse"] = self.engine.touchpad_as_mouse
        status["gyro_as_mouse"] = self.engine.gyro_as_mouse
        try:
            frame = self.engine.mapper.to_xinput(state)
        except Exception:
            from input_map import XInputFrame
            frame = XInputFrame()
        self._draw_test(state, frame, status)
        info = status["info"]
        self.info_vars["product"].set(
            f"{info.product} {info.manufacturer}".strip() or "-")
        self.info_vars["mac"].set(info.mac or "-")
        self.info_vars["firmware"].set(
            f"{info.firmware} (cap 0x{info.update_version:04X})"
            if info.firmware else "-")
        self.info_vars["battery"].set(
            f"{state.battery_percent}%  {'充电中' if state.is_charging else ''}")
        self.info_vars["fps"].set(f"{status['frames']} 帧")
        if status["vigem_connected"]:
            self.info_vars["vigem"].set(
                f"已启用 (XInput 玩家 {status['vigem_user_index']})")
        else:
            self.info_vars["vigem"].set(status["vigem_error"] or "未启用")
        self.info_vars["error"].set(status["error"] or
                                    ("已连接" if status["connected"] else "未连接"))
        try:
            self._update_device(state, status)
        except Exception:
            pass
        try:
            self._draw_sensors(state)
        except Exception:
            pass

        for key, _label, mask, shift in BUTTON_KEYS:
            pressed = bool((state.buttons >> shift) & mask)
            lb = self.btn_labels[key]
            lb.configure(bg="#2e7d32" if pressed else "#f0f0f0",
                         fg="#ffffff" if pressed else "#333333")

        for name, value in (("LX", state.lx), ("LY", state.ly),
                            ("RX", state.rx), ("RY", state.ry),
                            ("L2", state.l2), ("R2", state.r2)):
            bar, var = self.axis_bars[name]
            bar["value"] = value
            var.set(str(value))

        canvas = self.touch_canvas
        canvas.delete("all")
        w = max(1, canvas.winfo_width())
        h = max(1, canvas.winfo_height())
        canvas.create_rectangle(0, 0, w, h, outline="#3a4150")
        for p in (state.touch0, state.touch1):
            if p.active:
                cx = p.x / 1920.0 * w
                cy = p.y / 1080.0 * h
                canvas.create_oval(cx - 10, cy - 10, cx + 10, cy + 10,
                                   fill="#4fc3f7", outline="")
        self.touch_label.configure(text=(
            f"触点 {state.touch_count}  "
            f"T0=({state.touch0.x},{state.touch0.y})  "
            f"T1=({state.touch1.x},{state.touch1.y})  "
            f"点击={'是' if (state.buttons & 0x02) else '否'}"))

        eff_l, eff_r = state.trigger_effect_state
        stop_l, stop_r = state.trigger_stop_zone
        self.trig_state.configure(text=(
            f"扳机效果状态  L2: eff={eff_l} stop={stop_l}   "
            f"R2: eff={eff_r} stop={stop_r}   "
            f"(L2 模拟值 {state.l2}/255, R2 模拟值 {state.r2}/255)"))

    def _on_close(self) -> None:
        try:
            self.engine.stop()
        except Exception:
            pass
        self.destroy()


def main() -> int:
    args = sys.argv[1:]
    start_test = "--test" in args or "-t" in args
    auto_connect = "--connect" in args or "-c" in args or start_test
    app = App(auto_connect=auto_connect, start_test=start_test)
    app.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
