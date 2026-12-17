# -*- coding: utf-8 -*-
"""
Mi8Gx Unlocker TooL
作者：酷安 @樱花落QAQ
参考工具包维护方：Linuxoid-cn

定位：设备识别 + 本地工具包路由 + 解锁工具调用。
不含任何漏洞利用代码，不重写解锁逻辑，底层完全依赖内置的 Linuxoid-cn 工具包。

注意：本文件必须保存为 UTF-8 编码。打包时把 adb.exe / AdbWinApi.dll /
AdbWinUsbApi.dll 以及五个 Mi8*-Unlocker 文件夹放到本脚本同目录。
"""

import os
import sys
import re
import shutil
import atexit
import tempfile
import threading
import queue
import subprocess
import time
import ctypes

# ---------------------------------------------------------------------------
# 主题库：优先 ttkbootstrap(darkly)，缺失则回退 ttk + clam
# ---------------------------------------------------------------------------
try:
    import ttkbootstrap as tb
    _TB_AVAILABLE = True
except Exception:
    tb = None
    _TB_AVAILABLE = False

import tkinter as tk
from tkinter import ttk
import tkinter.messagebox as mb
from tkinter import simpledialog

_USE_TB = _TB_AVAILABLE


def make_frame(parent, **kw):
    if _USE_TB:
        return tb.Frame(parent, **kw)
    return ttk.Frame(parent, **kw)


def make_label(parent, **kw):
    if _USE_TB:
        return tb.Label(parent, **kw)
    return ttk.Label(parent, **kw)


def make_button(parent, **kw):
    if _USE_TB:
        return tb.Button(parent, **kw)
    return ttk.Button(parent, **kw)


def make_entry(parent, **kw):
    if _USE_TB:
        return tb.Entry(parent, **kw)
    return ttk.Entry(parent, **kw)


def make_progressbar(parent, **kw):
    if _USE_TB:
        return tb.Progressbar(parent, **kw)
    return ttk.Progressbar(parent, **kw)


# ---------------------------------------------------------------------------
# 常量
# ---------------------------------------------------------------------------
APP_NAME = "Mi8Gx Unlocker TooL"
AUTHOR = "作者：酷安 @樱花落QAQ"
REF = "参考工具包维护方：Linuxoid-cn"

TEMP_DIR = os.path.join(tempfile.gettempdir(), "Mi8Gx Unlocker TooL")
KEEP = "--keep" in sys.argv

ADB_FILES = ["adb.exe", "AdbWinApi.dll", "AdbWinUsbApi.dll"]
TOOLPACKS = [
    "Mi8G2-Unlocker",
    "Mi8G3-Unlocker",
    "Mi8E-Unlocker",
    "Mi8sG3orMi7pG3-Unlocker",
    "Mi8sG4-Unlocker",
]

STEPS = [
    "初始化环境",
    "释放 ADB 和工具包",
    "检测设备",
    "读取设备信息",
    "匹配工具包",
    "检查补丁日期",
    "调用解锁工具",
]

# 设备映射表：键 = ro.product.device 的小写值
# 值 = (平台名, 工具包文件夹名, 机型显示名, 是否跳过补丁检查)
DEVICE_MAP = {
    "mi8":      ("8 Gen 2", "Mi8G2-Unlocker", "小米 8 Gen 2 机型", False),
    "mi8pro":   ("8 Gen 2", "Mi8G2-Unlocker", "小米 8 Gen 2 Pro", False),
    "houji":    ("8 Gen 3", "Mi8G3-Unlocker", "小米 14", False),
    "ruyi":     ("8 Gen 3", "Mi8G3-Unlocker", "小米 14 Pro", False),
    "manet":    ("8 Gen 3", "Mi8G3-Unlocker", "Redmi K70 Pro", False),
    "aurora":   ("8 Elite", "Mi8E-Unlocker", "小米 15", False),
    "dada":     ("8 Elite", "Mi8E-Unlocker", "小米 15 Pro", False),
    "shennong": ("8s Gen 3", "Mi8sG3orMi7pG3-Unlocker", "Redmi K70 至尊版", True),
    "zorn":     ("8s Gen 3", "Mi8sG3orMi7pG3-Unlocker", "小米 14T Pro", True),
    "duchamp":  ("7+ Gen 3", "Mi8sG3orMi7pG3-Unlocker", "Redmi Note 13 Pro+", True),
    "haotian":  ("8s Gen 4", "Mi8sG4-Unlocker", "小米 15S Pro", True),
    "popsicle": ("8s Gen 4", "Mi8sG4-Unlocker", "Redmi K80 至尊版", True),
}

PATCH_LIMIT = (2026, 2, 1)

RISKS = [
    "1. 解锁会清除手机全部数据，请提前备份重要资料。",
    "2. 本程序仅做设备识别与本地工具包路由，不含任何漏洞利用代码。",
    "3. 底层解锁逻辑完全依赖 Linuxoid-cn 参考工具包，该项目已归档。",
    "4. 部分机型受安全补丁限制，可能无法解锁或解锁后无法回锁。",
    "5. 使用本程序风险自负，作者不承担刷机造成的任何损失。",
    "6. 仅供个人学习研究，严禁用于商业代刷或非法用途。",
]

CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)

# 黑白两套配色，可随时切换
PALETTES = {
    "dark": {
        "bg": "#222222",
        "fg": "#e6e6e6",
        "muted": "#9aa5b1",
        "text_bg": "#1b1b1b",
        "border": "#3a3a3a",
        "accent": "#ff8fab",
        "hl": "#ffab40",
        "btn": "#333333",
        "btn_active": "#444444",
        "trough": "#333333",
        "log": {
            "info": "#4dd0e1",
            "success": "#66bb6a",
            "warn": "#ffb74d",
            "error": "#ef5350",
            "tool": "#90a4ae",
        },
    },
    "light": {
        "bg": "#f5f5f5",
        "fg": "#1a1a1a",
        "muted": "#5f6b76",
        "text_bg": "#ffffff",
        "border": "#c8c8c8",
        "accent": "#c2185b",
        "hl": "#b26a00",
        "btn": "#e6e6e6",
        "btn_active": "#d0d0d0",
        "trough": "#d8d8d8",
        "log": {
            "info": "#0b7285",
            "success": "#2e7d32",
            "warn": "#b26a00",
            "error": "#c62828",
            "tool": "#4e5d6c",
        },
    },
}

FONT = "Microsoft YaHei UI"
MONO_FONT = "Consolas"


# ---------------------------------------------------------------------------
# 工具函数
# ---------------------------------------------------------------------------
def resource_path(rel):
    """PyInstaller 打包后从 sys._MEIPASS 取资源；开发环境取脚本同目录。"""
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, rel)


def _startupinfo():
    if os.name == "nt":
        si = subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        si.wShowWindow = subprocess.SW_HIDE
        return si
    return None


def run_hidden(args, cwd=None, timeout=30):
    """隐藏窗口运行命令并捕获输出。"""
    try:
        p = subprocess.run(
            args,
            cwd=cwd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            creationflags=CREATE_NO_WINDOW if os.name == "nt" else 0,
            startupinfo=_startupinfo(),
        )
        return p.returncode, p.stdout, p.stderr
    except subprocess.TimeoutExpired:
        return -1, "", "命令执行超时"
    except FileNotFoundError as e:
        return -1, "", "找不到可执行文件：%s" % e
    except Exception as e:
        return -1, "", "执行出错：%s" % e


def adb_get_state(adb):
    """adb get-state 并区分状态。"""
    _rc, out, err = run_hidden([adb, "get-state"])
    text = (out + "\n" + err).strip().lower()
    if "unauthorized" in text:
        return "unauthorized"
    if "offline" in text:
        return "offline"
    if "more than one" in text:
        return "multi"
    if "no devices" in text or "no device" in text or not text:
        return "none"
    if any(k in text for k in ("device", "recovery", "sideload", "bootloader", "rescue")):
        return "device"
    return "unknown"


def adb_getprop(adb, prop):
    rc, out, _err = run_hidden([adb, "shell", "getprop", prop])
    return out.strip() if rc == 0 and out.strip() else ""


def parse_patch(s):
    m = re.search(r"(\d{4})[/\-.](\d{1,2})[/\-.](\d{1,2})", (s or "").strip())
    if m:
        return (int(m.group(1)), int(m.group(2)), int(m.group(3)))
    return None


def _disable_maximize(root):
    """Windows 下移除 WS_MAXIMIZEBOX，真正禁止最大化（不依赖 resizable）。"""
    if os.name != "nt":
        return
    try:
        GWL_STYLE = -16
        WS_MAXIMIZEBOX = 0x00010000
        user32 = ctypes.windll.user32
        user32.GetWindowLongW.restype = ctypes.c_long
        user32.GetWindowLongW.argtypes = [ctypes.c_void_p, ctypes.c_int]
        user32.SetWindowLongW.restype = ctypes.c_long
        user32.SetWindowLongW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_long]
        hwnd = user32.GetParent(root.winfo_id())
        style = user32.GetWindowLongW(hwnd, GWL_STYLE)
        style &= ~WS_MAXIMIZEBOX
        user32.SetWindowLongW(hwnd, GWL_STYLE, style)
    except Exception:
        pass


# ---------------------------------------------------------------------------
# 主程序
# ---------------------------------------------------------------------------
class UnlockerApp:
    def __init__(self):
        global _USE_TB
        self.q = queue.Queue()
        self.proc = None
        self.worker = None
        self._closing = False
        self._matched = None
        self._device_props = None
        self.waiting_input = False
        self._is_pause = False
        self._child_encoding = "gbk"
        self._last_output_ts = 0.0
        self._pause_ts = 0.0
        self.dark_theme = True
        self._model_event = threading.Event()
        self._model_result = None

        if _TB_AVAILABLE:
            try:
                self.root = tb.Window(themename="darkly")
            except Exception:
                _USE_TB = False
                self.root = tk.Tk()
                self._apply_fallback_theme(self._pal())
        else:
            self.root = tk.Tk()
            self._apply_fallback_theme(self._pal())

        self._build_ui()
        self._apply_palette(True)
        self.root.update_idletasks()
        _disable_maximize(self.root)
        atexit.register(self._cleanup_files)

        self.log("info", "程序已启动。资源将释放到 %TEMP%\\Mi8Gx Unlocker TooL\\（退出时自动清理）。")
        self.log("info", "请用数据线连接手机并开启 USB 调试，然后点击【开始检测】。")

    # -- 配色 / 主题切换 ----------------------------------------------------
    def _pal(self):
        return PALETTES["dark" if self.dark_theme else "light"]

    def _configure_log_tags(self, pal):
        for tag, color in pal["log"].items():
            self.log_text.tag_configure(tag, foreground=color)
        self.log_text.tag_configure("hl", foreground=pal["hl"],
                                    font=(MONO_FONT, 10, "bold"))

    def _apply_fallback_theme(self, pal):
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except Exception:
            pass
        self.root.configure(bg=pal["bg"])
        style.configure(".", background=pal["bg"], foreground=pal["fg"],
                        fieldbackground=pal["text_bg"])
        style.configure("TFrame", background=pal["bg"])
        style.configure("TLabel", background=pal["bg"], foreground=pal["fg"])
        style.configure("TButton", background=pal["btn"], foreground=pal["fg"])
        style.map("TButton",
                  background=[("active", pal["btn_active"]), ("disabled", pal["text_bg"])],
                  foreground=[("disabled", pal["muted"])])
        style.configure("TEntry", fieldbackground=pal["text_bg"], foreground=pal["fg"],
                        insertcolor=pal["fg"])
        style.configure("Horizontal.TProgressbar", background=pal["accent"],
                        troughcolor=pal["trough"], bordercolor=pal["trough"],
                        lightcolor=pal["accent"], darkcolor=pal["accent"])
        style.configure("Vertical.TScrollbar", background=pal["btn"], troughcolor=pal["bg"])

    def _apply_palette(self, dark):
        """切换黑/白主题，同时刷新 tk.Text、标签与日志色。"""
        self.dark_theme = dark
        pal = self._pal()
        if _USE_TB:
            try:
                self.root.style.theme_use("darkly" if dark else "cosmo")
            except Exception:
                pass
        else:
            self._apply_fallback_theme(pal)
            self.root.configure(bg=pal["bg"])
        for tv in (getattr(self, "risk_text", None), getattr(self, "log_text", None)):
            if tv is not None:
                tv.configure(bg=pal["text_bg"], fg=pal["fg"],
                             insertbackground=pal["fg"],
                             highlightbackground=pal["border"],
                             highlightcolor=pal["border"])
        for attr in ("title_label",):
            w = getattr(self, attr, None)
            if w is not None:
                w.configure(foreground=pal["accent"])
        for attr in ("author_label", "ref_label", "step_label"):
            w = getattr(self, attr, None)
            if w is not None:
                w.configure(foreground=pal["muted"])
        if getattr(self, "log_text", None) is not None:
            self._configure_log_tags(pal)
        if getattr(self, "theme_btn", None) is not None:
            self.theme_btn.configure(text="切换为浅色" if dark else "切换为深色")

    def _toggle_theme(self):
        self._apply_palette(not self.dark_theme)

    # -- 界面 ---------------------------------------------------------------
    def _make_text(self, parent, height, font, pack_kw):
        pal = self._pal()
        wrap = make_frame(parent)
        txt = tk.Text(
            wrap, height=height, wrap="word", bg=pal["text_bg"], fg=pal["fg"],
            insertbackground=pal["fg"], relief="flat", borderwidth=1,
            highlightthickness=1, highlightbackground=pal["border"],
            highlightcolor=pal["border"], font=font, padx=6, pady=4,
        )
        sb = ttk.Scrollbar(wrap, orient="vertical", command=txt.yview)
        txt.configure(yscrollcommand=sb.set)
        txt.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        wrap.pack(**pack_kw)
        return txt

    def _build_ui(self):
        pal = self._pal()
        self.root.title(APP_NAME)
        self.root.geometry("720x620")
        self.root.resizable(False, False)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        outer = make_frame(self.root, padding=10)
        outer.pack(fill="both", expand=True)

        header = make_frame(outer)
        header.pack(fill="x")
        self.title_label = make_label(header, text=APP_NAME, font=(FONT, 15, "bold"))
        self.title_label.configure(foreground=pal["accent"])
        self.title_label.pack(side="left", anchor="w")
        self.theme_btn = make_button(header, text="切换为浅色", command=self._toggle_theme)
        self.theme_btn.pack(side="right")

        self.author_label = make_label(outer, text=AUTHOR, font=(FONT, 9))
        self.author_label.configure(foreground=pal["muted"])
        self.author_label.pack(anchor="w")

        self.ref_label = make_label(outer, text=REF, font=(FONT, 9))
        self.ref_label.configure(foreground=pal["muted"])
        self.ref_label.pack(anchor="w")

        risk_hdr = make_label(outer, text="风险声明（请仔细阅读）", font=(FONT, 10, "bold"))
        risk_hdr.pack(anchor="w", pady=(10, 2))

        self.risk_text = self._make_text(outer, height=6, font=(FONT, 9),
                                         pack_kw={"fill": "x"})
        for r in RISKS:
            self.risk_text.insert("end", r + "\n")
        self.risk_text.configure(state="disabled")

        pframe = make_frame(outer)
        pframe.pack(fill="x", pady=(10, 0))
        self.progress = make_progressbar(pframe, maximum=7, value=0)
        self.progress.pack(fill="x")
        self.step_label = make_label(pframe, text="步骤 0/7：等待开始", font=(FONT, 9))
        self.step_label.configure(foreground=pal["muted"])
        self.step_label.pack(anchor="w", pady=(4, 0))

        log_hdr = make_label(outer, text="运行日志", font=(FONT, 10, "bold"))
        log_hdr.pack(anchor="w", pady=(8, 2))
        self.log_text = self._make_text(outer, height=16, font=(MONO_FONT, 10),
                                        pack_kw={"fill": "both", "expand": True})
        self._configure_log_tags(pal)

        bframe = make_frame(outer)
        bframe.pack(fill="x", pady=(8, 0))
        lbl = make_label(bframe, text="输入：", font=(FONT, 9))
        lbl.pack(side="left")
        self.input_var = tk.StringVar()
        self.input_entry = make_entry(bframe, textvariable=self.input_var)
        self.input_entry.pack(side="left", fill="x", expand=True, padx=(0, 6))
        self.input_entry.bind("<Return>", self._on_send)
        self.send_btn = make_button(bframe, text="发送", command=self._on_send,
                                    state="disabled")
        self.send_btn.pack(side="left", padx=(0, 6))
        self.main_btn = make_button(bframe, text="开始检测", command=self._on_main_button)
        self.main_btn.pack(side="left")

        self.input_entry.configure(state="disabled")

    # -- 线程安全的消息入口（供工作线程调用） ---------------------------------
    def log(self, tag, text):
        self.q.put({"type": "log", "tag": tag, "text": text})

    def _set_step(self, idx):
        self.q.put({"type": "step", "index": idx, "label": STEPS[idx - 1]})

    def _set_button(self, text, state):
        self.q.put({"type": "button", "text": text, "state": state})

    def _set_button_direct(self, text, state):
        try:
            self.main_btn.configure(text=text, state=state)
        except Exception:
            pass

    def _set_input_enabled(self, enabled):
        try:
            self.input_entry.configure(state="normal" if enabled else "disabled")
        except Exception:
            pass

    def _set_send_enabled(self, enabled):
        try:
            self.send_btn.configure(state="normal" if enabled else "disabled")
        except Exception:
            pass

    # -- UI 事件循环 / 消息分发 ---------------------------------------------
    def _poll_queue(self):
        try:
            while True:
                self._dispatch(self.q.get_nowait())
        except queue.Empty:
            pass
        if not self._closing:
            self.root.after(50, self._poll_queue)

    def _dispatch(self, msg):
        t = msg.get("type")
        if t == "log":
            self._insert_log(msg.get("tag", "info"), msg["text"])
        elif t == "tool":
            self._insert_log("tool", msg["text"])
            self._last_output_ts = time.time()
        elif t == "step":
            self.progress["value"] = msg["index"]
            self.step_label.configure(text="步骤 %d/7：%s" % (msg["index"], msg["label"]))
        elif t == "button":
            self._set_button_direct(msg["text"], msg["state"])
        elif t == "input":
            self._set_input_enabled(msg["enabled"])
        elif t == "send":
            self._set_send_enabled(msg["enabled"])
        elif t == "prompt":
            self.waiting_input = True
            self._is_pause = bool(msg.get("is_pause", False))
            self._insert_log("hl", "⏳ 工具包正在等待输入，请在下方输入框输入后点击发送")
            self._last_output_ts = time.time()
            try:
                self.input_entry.focus_set()
            except Exception:
                pass
        elif t == "prompt_clear":
            self.waiting_input = False
            self._is_pause = False
        elif t in ("model_confirm", "model_pick"):
            self._handle_model_choice(msg)

    def _insert_log(self, tag, text):
        try:
            self.log_text.configure(state="normal")
            self.log_text.insert("end", text + "\n", tag)
            self.log_text.see("end")
            self.log_text.configure(state="disabled")
        except Exception:
            pass

    # -- 机型确认 / 手动选择 -------------------------------------------------
    def _handle_model_choice(self, msg):
        code = msg.get("code", "")
        entry = msg.get("entry")
        if msg.get("type") == "model_confirm" and entry is not None:
            plat, tp, name, _skip = entry
            try:
                ok = mb.askyesno(
                    "机型确认",
                    "自动识别机型结果：\n\n机型：%s\n代号：%s\n平台：%s\n工具包：%s\n\n"
                    "这是你的机型吗？\n选择“否”可手动从列表中选择。" % (name, code, plat, tp),
                    parent=self.root,
                )
            except Exception:
                ok = True
            if ok:
                self._model_result = entry
                self._model_event.set()
                return
        items = list(DEVICE_MAP.items())
        self._insert_log("warn", "请从以下 %d 个机型中选择正确的一项：" % len(items))
        for i, (c, (plat, tp, name, _skip)) in enumerate(items, 1):
            self._insert_log("info", "  %2d. %s —— 代号 %s，平台 %s，工具包 %s"
                             % (i, name, c, plat, tp))
        try:
            ans = simpledialog.askinteger(
                "选择机型",
                "请输入你的机型编号（1 - %d）：" % len(items),
                parent=self.root, minvalue=1, maxvalue=len(items),
            )
        except Exception:
            ans = None
        if ans is None:
            self._model_result = None
        else:
            self._model_result = items[ans - 1][1]
        self._model_event.set()

    def _ask_model_in_worker(self, mode, **payload):
        self._model_event.clear()
        self._model_result = None
        msg = {"type": mode}
        msg.update(payload)
        self.q.put(msg)
        while not self._model_event.wait(0.2):
            if self._closing:
                return None
        return self._model_result

    # -- 按钮 / 线程调度 ----------------------------------------------------
    def _on_main_button(self):
        if self._closing:
            return
        txt = self.main_btn.cget("text")
        if txt == "开始检测":
            self._start_detection()
        elif txt == "确认解锁":
            self._start_unlock()

    def _start_detection(self):
        if self.worker is not None and self.worker.is_alive():
            return
        self._set_button_direct("执行中...", "disabled")
        self._spawn(self._run_detection)

    def _start_unlock(self):
        if self.worker is not None and self.worker.is_alive():
            return
        self._set_button_direct("执行中...", "disabled")
        self._spawn(self._run_unlock)

    def _spawn(self, fn):
        self.worker = threading.Thread(target=fn, daemon=True)
        self.worker.start()

    # -- 检测流程（后台线程，7 步中的 1~6） ----------------------------------
    def _resources_ok(self):
        missing = []
        for f in ADB_FILES:
            if not os.path.exists(resource_path(f)):
                missing.append(f)
        for tp in TOOLPACKS:
            if not os.path.exists(resource_path(os.path.join(tp, "toUnlock.bat"))):
                missing.append(tp + "\\toUnlock.bat")
        if missing:
            self.log("error", "本地工具包缺失，请重新获取完整版")
            self.log("warn", "缺失项：%s" % "、".join(missing))
            return False
        return True

    def _extract_resources(self):
        for f in ADB_FILES:
            shutil.copy2(resource_path(f), os.path.join(TEMP_DIR, f))
        for tp in TOOLPACKS:
            dst = os.path.join(TEMP_DIR, tp)
            if os.path.exists(dst):
                shutil.rmtree(dst, ignore_errors=True)
            shutil.copytree(resource_path(tp), dst)

    def _run_detection(self):
        try:
            self._matched = None
            adb = os.path.join(TEMP_DIR, "adb.exe")

            # 步骤 1：初始化环境
            self._set_step(1)
            self.log("info", "初始化环境...")
            if self._closing:
                return
            if not self._resources_ok():
                self._set_button("开始检测", "normal")
                return
            try:
                os.makedirs(TEMP_DIR, exist_ok=True)
            except Exception as e:
                self.log("error", "创建临时目录失败：%s" % e)
                self._set_button("开始检测", "normal")
                return
            self.log("success", "环境初始化完成。")

            # 步骤 2：释放 ADB 和工具包
            self._set_step(2)
            self.log("info", "释放 ADB 和工具包...")
            if self._closing:
                return
            try:
                self._extract_resources()
            except Exception as e:
                self.log("error", "释放资源失败：%s" % e)
                self._set_button("开始检测", "normal")
                return
            self.log("success", "ADB 与工具包已释放到 %TEMP%\\Mi8Gx Unlocker TooL\\。")

            # 步骤 3：检测设备
            self._set_step(3)
            self.log("info", "检测设备...")
            if self._closing:
                return
            state = adb_get_state(adb)
            if state == "none":
                self.log("error", "未检测到设备，请用数据线连接手机并开启 USB 调试")
                self._set_button("开始检测", "normal")
                return
            if state == "unauthorized":
                self.log("error", "设备未授权，请在手机上点击“允许 USB 调试”")
                self._set_button("开始检测", "normal")
                return
            if state == "offline":
                self.log("error", "设备处于离线状态，请重新插拔数据线或重启手机后重试")
                self._set_button("开始检测", "normal")
                return
            if state == "multi":
                self.log("error", "检测到多台设备，请只连接一台后重试")
                self._set_button("开始检测", "normal")
                return
            if state == "unknown":
                self.log("error", "无法确定设备状态，请重新插拔数据线后重试")
                self._set_button("开始检测", "normal")
                return
            self.log("success", "检测到设备，连接正常。")

            # 步骤 4：读取设备信息
            self._set_step(4)
            self.log("info", "读取设备信息...")
            if self._closing:
                return
            props = {}
            for key, prop in (("device", "ro.product.device"),
                              ("model", "ro.product.model"),
                              ("marketname", "ro.product.marketname"),
                              ("patch", "ro.build.version.security_patch"),
                              ("osver", "ro.mi.os.version.name")):
                v = adb_getprop(adb, prop)
                props[key] = v
                self.log("info", "  %s = %s" % (prop, v if v else "（空）"))
            device_code = props["device"].strip().lower()
            if not device_code:
                self.log("error", "无法读取设备代号（ro.product.device 为空），请检查 USB 调试授权")
                self._set_button("开始检测", "normal")
                return
            self.log("success", "设备信息读取完成。")
            self._device_props = props

            # 步骤 5：匹配工具包（先自动识别，再让用户确认/手动选择）
            self._set_step(5)
            self.log("info", "匹配工具包...")
            if device_code in DEVICE_MAP:
                entry = DEVICE_MAP[device_code]
                self._matched = entry
                result = self._ask_model_in_worker("model_confirm", code=device_code, entry=entry)
            else:
                self.log("warn", "暂未覆盖该机型代号：%s，请手动选择你的机型。" % device_code)
                result = self._ask_model_in_worker("model_pick", code=device_code)
            if self._closing:
                return
            if result is None:
                self.log("warn", "未选择机型，检测中止。")
                self._set_button("开始检测", "normal")
                return
            plat, tp, name, skip = result
            self._matched = (tp, plat, name, skip)
            self.log("success", "已确认：机型 %s（代号 %s），平台 %s，工具包 %s"
                     % (name, device_code, plat, tp))

            # 步骤 6：检查补丁日期
            self._set_step(6)
            self.log("info", "检查补丁日期...")
            patch = props["patch"].strip()
            if skip:
                self.log("success", "该平台（%s）跳过补丁日期检查。" % plat)
            else:
                t = parse_patch(patch)
                if t is None:
                    self.log("warn", "无法解析补丁日期：%s，请手动确认。" % (patch if patch else "（空）"))
                elif t > PATCH_LIMIT:
                    self.log("warn", "补丁日期晚于 2026-02-01，可能无法解锁")
                else:
                    self.log("success", "补丁日期 %s 在限制范围内。" % patch)

            # 等待用户确认（不自动执行第 7 步）
            self.log("success", "检测完成，将调用工具包：%s（平台 %s，机型 %s）。" % (tp, plat, name))
            self.log("hl", "请点击右下角【确认解锁】按钮开始执行解锁工具。")
            self._set_button("确认解锁", "normal")
        except Exception as e:
            self.log("error", "检测过程中发生异常：%s" % e)
            self._set_button("开始检测", "normal")

    # -- 解锁流程（后台线程，第 7 步） --------------------------------------
    def _run_unlock(self):
        try:
            if not self._matched:
                self.log("error", "尚未完成检测，请先点击“开始检测”。")
                self._set_button("开始检测", "normal")
                return
            tp, plat, name, _skip = self._matched
            self._set_step(7)
            self.log("info", "调用解锁工具：%s" % tp)
            folder = os.path.join(TEMP_DIR, tp)
            bat = os.path.join(folder, "toUnlock.bat")
            if not os.path.exists(bat):
                self.log("error", "本地工具包缺失，请重新获取完整版")
                self._set_button("开始检测", "normal")
                return
            try:
                self.proc = subprocess.Popen(
                    ["cmd.exe", "/c", bat],
                    cwd=folder,
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    creationflags=CREATE_NO_WINDOW,
                    startupinfo=_startupinfo(),
                )
            except Exception as e:
                self.log("error", "启动工具包失败：%s" % e)
                self._set_button("开始检测", "normal")
                return

            self.q.put({"type": "input", "enabled": True})
            self.q.put({"type": "send", "enabled": True})
            self.log("info", "工具包已在后台启动，输出将逐行显示在下方日志区。")

            self._stream_tool_output()

            self.q.put({"type": "input", "enabled": False})
            self.q.put({"type": "send", "enabled": False})
            self.q.put({"type": "prompt_clear"})
            rc = self.proc.poll()
            if rc == 0:
                self.log("success", "工具包执行结束（返回码 0）。")
            else:
                self.log("warn", "工具包执行结束（返回码 %s）。" % rc)
            self.proc = None
            self._set_button("开始检测", "normal")
        except Exception as e:
            self.log("error", "调用解锁工具时发生异常：%s" % e)
            self._set_button("开始检测", "normal")

    # -- 工具包输出流（逐字节读取，支持无换行提示） --------------------------
    def _stream_tool_output(self):
        p = self.proc
        buf = b""
        try:
            while not self._closing:
                try:
                    ch = p.stdout.read(1)
                except Exception as e:
                    self.log("error", "读取工具包输出失败：%s" % e)
                    break
                if ch == b"":
                    break
                buf += ch
                if self._should_flush(buf):
                    line = self._decode_line(buf)
                    buf = b""
                    if line:
                        self._handle_tool_line(line)
            if buf:
                line = self._decode_line(buf)
                if line:
                    self._handle_tool_line(line)
        finally:
            try:
                p.wait(timeout=10)
            except subprocess.TimeoutExpired:
                try:
                    p.kill()
                    p.wait(timeout=5)
                except Exception:
                    pass
            except Exception:
                pass

    def _should_flush(self, data):
        if b"\n" in data or b"\r" in data:
            return True
        low = self._decode_for_detect(data)
        stripped = low.rstrip()
        if stripped.endswith((":", ">", "?", "=", "：", "＞", "？")):
            return True
        for marker in ("[y/n]", "[y,n]", "(y/n)", "(y,n)", "y/n", "按任意键",
                       "请选择", "请输入", "press any key", "continue", "confirm"):
            if marker in low:
                return True
        return False

    def _strip_ansi(self, text):
        return re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", text)

    def _decode_for_detect(self, data):
        for enc in ("utf-8", "gbk"):
            try:
                return self._strip_ansi(data.decode(enc)).lower()
            except UnicodeDecodeError:
                continue
        return self._strip_ansi(data.decode("utf-8", errors="ignore")).lower()

    def _decode_line(self, data):
        for enc in ("utf-8", "gbk"):
            try:
                return self._strip_ansi(data.decode(enc)).rstrip("\r\n")
            except UnicodeDecodeError:
                continue
        return self._strip_ansi(data.decode("utf-8", errors="replace")).rstrip("\r\n")

    def _detect_prompt(self, line):
        low = line.lower()
        if re.search(r"pause|按任意键|press\s+any\s+key", low):
            return True, True
        if re.search(r"\[y/?n\]|\(y/?n\)|\[y,n\]|\(y,n\)|y/n|\byn\b", low):
            return True, False
        if re.search(r"[:：>＞?？]\s*$", line):
            return True, False
        if re.search(r"请选择|请输入|回车|按回车", low):
            return True, False
        return False, False

    def _handle_tool_line(self, line):
        self.q.put({"type": "tool", "text": line})
        waiting, is_pause = self._detect_prompt(line)
        if waiting:
            self.q.put({"type": "prompt", "is_pause": is_pause})

    # -- 输入转发 -----------------------------------------------------------
    def _on_send(self, event=None):
        if self._closing:
            return "break"
        text = self.input_var.get()
        proc = getattr(self, "proc", None)
        # 困惑场景 C：子进程已退出
        if proc is None or proc.poll() is not None:
            self.log("error", "工具包已结束，输入不再转发")
            self._set_input_enabled(False)
            self._set_send_enabled(False)
            self.waiting_input = False
            return "break"
        if text == "":
            if self.waiting_input and self._is_pause:
                payload = "\n"
                shown = "（换行 / 按任意键）"
            else:
                # 困惑场景 D：空发送且非 pause
                self.log("warn", "当前没有等待输入，空发送已忽略")
                return "break"
        else:
            payload = text + "\n"
            shown = text
        try:
            proc.stdin.write(payload.encode(self._child_encoding, errors="replace"))
            proc.stdin.flush()
        except (BrokenPipeError, OSError, ValueError) as e:
            self.log("error", "输入转发失败：%s" % e)
            return "break"
        except Exception as e:
            self.log("error", "输入转发失败：%s" % e)
            return "break"
        self.log("info", "已发送：%s" % shown)
        self.input_var.set("")
        self.waiting_input = False
        self._is_pause = False
        if payload == "\n":
            self._pause_ts = time.time()
            self.root.after(2000, self._check_pause_response)
        return "break"

    def _check_pause_response(self):
        if self._closing:
            return
        proc = getattr(self, "proc", None)
        if proc is not None and proc.poll() is None:
            if getattr(self, "_last_output_ts", 0.0) <= getattr(self, "_pause_ts", 0.0):
                self.log("warn", "已发送换行但工具包未响应，可能需要在该窗口手动按一次键")

    # -- 退出与清理 ---------------------------------------------------------
    def _cleanup_files(self):
        proc = getattr(self, "proc", None)
        if proc is not None:
            if proc.poll() is None:
                try:
                    proc.terminate()
                    proc.wait(timeout=3)
                except Exception:
                    try:
                        proc.kill()
                        proc.wait(timeout=2)
                    except Exception:
                        pass
        adb = os.path.join(TEMP_DIR, "adb.exe")
        if os.path.exists(adb):
            try:
                run_hidden([adb, "kill-server"], timeout=10)
            except Exception:
                pass
        if KEEP:
            return True
        try:
            shutil.rmtree(TEMP_DIR, ignore_errors=True)
        except Exception:
            pass
        return not os.path.exists(TEMP_DIR)

    def _on_close(self):
        if self._closing:
            return
        self._closing = True
        ok = self._cleanup_files()
        w = getattr(self, "worker", None)
        if w is not None and w.is_alive() and w is not threading.current_thread():
            w.join(timeout=3)
        if ok:
            self._final_destroy()
        else:
            # 困惑场景 E：清理失败不弹窗、不阻断退出，仅黄色提示
            try:
                self.log("warn", "临时目录清理失败，可手动删除 %TEMP%\\Mi8Gx Unlocker TooL\\")
            except Exception:
                pass
            try:
                self.root.after(1200, self._final_destroy)
            except Exception:
                self._final_destroy()

    def _final_destroy(self):
        try:
            self.root.destroy()
        except Exception:
            pass

    def run(self):
        self.root.after(50, self._poll_queue)
        self.root.mainloop()


def main():
    try:
        app = UnlockerApp()
        app.run()
    except Exception as e:
        import traceback
        log_path = os.path.join(tempfile.gettempdir(), "Mi8Gx Unlocker TooL_error.log")
        try:
            with open(log_path, "w", encoding="utf-8") as f:
                f.write(traceback.format_exc())
        except Exception:
            pass
        try:
            mb.showerror(APP_NAME, "程序启动失败：%s\n\n错误详情已写入：%s" % (e, log_path))
        except Exception:
            pass


if __name__ == "__main__":
    main()
