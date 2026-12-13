# -*- coding: utf-8 -*-
"""Aqua Pen 0.0.002 — Windows 亚克力沉浸式写稿器。

0.0.001 是 Tk 验证版；0.0.002 补齐「能用」与「好写」：

- 外壳：可缩放 / 最小化 / 最大化 / 任务栏图标 / 拖放打开文件 / F11 沉浸
- 文件：最近文件 / 编码记忆 / 自动保存 / 备份 / 导出 / 草稿恢复
- 编辑：查找替换 / 段落聚焦 / 撤销重做 / 一键排版 / 选中字数
- 写作：字数目标 / 会话统计 / 打字机模式 / 阅读时长
- 偏好：字体字号行距页宽 / 主题强调色 / 全部持久化

设计内核不变：背景是 Windows 系统亚克力，前景是纯白正文，
界面只有一条标题、一张纸、一条几乎透明的状态栏。
"""
from __future__ import annotations

import codecs
import ctypes
import json
import os
import re
import shutil
import sys
import time
import traceback
from ctypes import wintypes


# ---------------------------------------------------------------- DPI
def _enable_dpi():
    """创建 Tk 之前声明 Per-Monitor V2，避免文字被系统放大发虚。"""
    try:
        ctypes.windll.user32.SetProcessDpiAwarenessContext(
            ctypes.c_void_p(0xFFFFFFFFFFFFFFFC))
        return
    except Exception:
        pass
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        pass


_enable_dpi()

import tkinter as tk  # noqa: E402
from tkinter import filedialog, messagebox  # noqa: E402


# ---------------------------------------------------------------- 常量
APP_NAME = "Aqua Pen"
VERSION = "0.0.002"
FONT_DEFAULT = "Microsoft YaHei UI"

APP_DIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "AquaPen")
DRAFT_TXT = os.path.join(APP_DIR, "draft.txt")
DRAFT_META = os.path.join(APP_DIR, "draft.json")
SETTINGS_JSON = os.path.join(APP_DIR, "settings.json")
LOG_FILE = os.path.join(APP_DIR, "aquapen.log")
ICON_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools", "aquapen.ico")

ACCENT_ENABLE_ACRYLICBLURBEHIND = 4
WCA_ACCENT_POLICY = 19
WM_DROPFILES = 0x0233
WM_SETICON = 0x0080
WM_APP = 0x8000
SW_HIDE, SW_SHOW, SW_MINIMIZE = 0, 5, 6
GWL_EXSTYLE, GWL_WNDPROC = -20, -4
WS_EX_APPWINDOW, WS_EX_TOOLWINDOW = 0x00040000, 0x00000080

THEMES = {
    "dark": {
        "bg": "#0B0F12", "ink": "#FFFFFF", "soft": "#D3DDE6",
        "muted": "#94A2AF", "accent": "#8FE3F2", "panel": "#141C22",
        "border": "#30404B", "hover": "#1D2931", "select_bg": "#1F5F6E",
        "select_fg": "#FFFFFF", "dim": "#5B6872", "menu": "#182027",
        "match": "#5E4A18", "match_cur": "#C77800", "tint": 0x99141414,
        "accent_options": {"#8FE3F2": "冰蓝", "#8FE0B4": "浅绿", "#F2C58F": "暖橙"},
    },
    "light": {
        "bg": "#EFF3F5", "ink": "#162027", "soft": "#3C4A53",
        "muted": "#6C7B85", "accent": "#166F86", "panel": "#FBFCFD",
        "border": "#BCCBD3", "hover": "#E4EBEF", "select_bg": "#BFE2E9",
        "select_fg": "#10222A", "dim": "#98A6AE", "menu": "#F7FAFB",
        "match": "#F2D98A", "match_cur": "#E9A226", "tint": 0x99F3F6F7,
        "accent_options": {"#166F86": "冰蓝", "#2C8A5B": "浅绿", "#B26A22": "暖橙"},
    },
}

DEFAULT_PREFS = {
    "theme": "dark", "accent": "#8FE3F2", "font": FONT_DEFAULT,
    "size": 17, "spacing": 10, "page_width": 720,
    "typewriter": True, "focus_mode": False, "goal": 0,
    "autosave": 30, "backup": True, "clock": True,
    "geometry": "", "maximized": False, "recent": [],
}

# 保留旧版本号常量，便于外部脚本识别
KEY = THEMES["dark"]["bg"]
GLASS_TINT = THEMES["dark"]["tint"]
INK, INK_SOFT, INK_MUTED = THEMES["dark"]["ink"], THEMES["dark"]["soft"], THEMES["dark"]["muted"]
ACCENT, SELECT_BG = THEMES["dark"]["accent"], THEMES["dark"]["select_bg"]


# ---------------------------------------------------------------- Win32
class ACCENTPOLICY(ctypes.Structure):
    _fields_ = [
        ("AccentState", ctypes.c_int),
        ("AccentFlags", ctypes.c_int),
        ("GradientColor", ctypes.c_uint32),
        ("AnimationId", ctypes.c_int),
    ]


class WINDOWCOMPOSITIONATTRIBDATA(ctypes.Structure):
    _fields_ = [
        ("Attribute", ctypes.c_int),
        ("Data", ctypes.c_void_p),
        ("SizeOfData", ctypes.c_size_t),
    ]


class RECT(ctypes.Structure):
    _fields_ = [
        ("left", ctypes.c_long), ("top", ctypes.c_long),
        ("right", ctypes.c_long), ("bottom", ctypes.c_long),
    ]


def top_hwnd(win):
    hwnd = int(win.winfo_id())
    parent = ctypes.windll.user32.GetParent(ctypes.c_void_p(hwnd))
    return int(parent) if parent else hwnd


def apply_acrylic(win, tint=GLASS_TINT):
    if os.name != "nt":
        return False
    try:
        policy = ACCENTPOLICY(ACCENT_ENABLE_ACRYLICBLURBEHIND, 2, tint, 0)
        data = WINDOWCOMPOSITIONATTRIBDATA(
            WCA_ACCENT_POLICY,
            ctypes.cast(ctypes.pointer(policy), ctypes.c_void_p),
            ctypes.sizeof(policy),
        )
        fn = ctypes.windll.user32.SetWindowCompositionAttribute
        fn.argtypes = [wintypes.HWND, ctypes.POINTER(WINDOWCOMPOSITIONATTRIBDATA)]
        fn.restype = wintypes.BOOL
        return bool(fn(wintypes.HWND(top_hwnd(win)), ctypes.byref(data)))
    except Exception:
        return False


def dpi_scale(win):
    try:
        fn = ctypes.windll.user32.GetDpiForWindow
        fn.restype = ctypes.c_uint
        value = fn(wintypes.HWND(top_hwnd(win)))
        return value / 96.0 if value else 1.0
    except Exception:
        return 1.0


def workarea():
    """返回去掉任务栏的工作区尺寸，用于最大化。"""
    try:
        rect = RECT()
        if ctypes.windll.user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(rect), 0):
            return rect.right - rect.left, rect.bottom - rect.top
    except Exception:
        pass
    return None, None


def mark_taskbar_app(win):
    """无边框窗口默认不进任务栏：清掉 TOOLWINDOW 并补 APPWINDOW。"""
    if os.name != "nt":
        return False
    try:
        u = ctypes.windll.user32
        hwnd = wintypes.HWND(top_hwnd(win))
        u.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
        u.GetWindowLongW.restype = ctypes.c_long
        u.SetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_long]
        style = u.GetWindowLongW(hwnd, GWL_EXSTYLE)
        style = (style | WS_EX_APPWINDOW) & ~WS_EX_TOOLWINDOW
        u.SetWindowLongW(hwnd, GWL_EXSTYLE, style)
        return True
    except Exception:
        return False


def set_window_icon(win, path=ICON_FILE):
    if os.name != "nt" or not os.path.isfile(path):
        return False
    try:
        u = ctypes.windll.user32
        u.LoadImageW.argtypes = [wintypes.HINSTANCE, wintypes.LPCWSTR, wintypes.UINT,
                                 ctypes.c_int, ctypes.c_int, wintypes.UINT]
        u.LoadImageW.restype = wintypes.HANDLE
        icon = u.LoadImageW(None, path, 1, 0, 0, 0x0010)  # IMAGE_ICON | LR_LOADFROMFILE
        if not icon:
            return False
        u.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
        u.SendMessageW(wintypes.HWND(top_hwnd(win)), WM_SETICON, 1, icon)
        u.SendMessageW(wintypes.HWND(top_hwnd(win)), WM_SETICON, 0, icon)
        return True
    except Exception:
        return False


_WNDPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, wintypes.HWND, wintypes.UINT,
                              wintypes.WPARAM, wintypes.LPARAM)


def install_drop_files(win, on_files):
    """子类化窗口过程接收 WM_DROPFILES（Tk 默认不处理该消息）。"""
    if os.name != "nt":
        return None
    try:
        u, shell = ctypes.windll.user32, ctypes.windll.shell32
        hwnd = top_hwnd(win)
        try:
            get_ptr, set_ptr = u.GetWindowLongPtrW, u.SetWindowLongPtrW
        except AttributeError:
            get_ptr, set_ptr = u.GetWindowLongW, u.SetWindowLongW
        get_ptr.argtypes = [wintypes.HWND, ctypes.c_int]
        get_ptr.restype = ctypes.c_ssize_t
        set_ptr.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t]
        set_ptr.restype = ctypes.c_ssize_t
        u.CallWindowProcW.argtypes = [ctypes.c_ssize_t, wintypes.HWND, wintypes.UINT,
                                      wintypes.WPARAM, wintypes.LPARAM]
        u.CallWindowProcW.restype = ctypes.c_ssize_t
        shell.DragQueryFileW.argtypes = [wintypes.HANDLE, wintypes.UINT,
                                         wintypes.LPWSTR, wintypes.UINT]
        shell.DragQueryFileW.restype = wintypes.UINT
        shell.DragFinish.argtypes = [wintypes.HANDLE]
        old = get_ptr(wintypes.HWND(hwnd), GWL_WNDPROC)

        def proc(h, msg, wp, lp):
            if msg == WM_DROPFILES:
                try:
                    n = shell.DragQueryFileW(wintypes.HANDLE(lp), 0xFFFFFFFF, None, 0)
                    paths = []
                    buf = ctypes.create_unicode_buffer(1024)
                    for i in range(min(n, 16)):
                        shell.DragQueryFileW(wintypes.HANDLE(lp), i, buf, 1024)
                        if buf.value:
                            paths.append(buf.value)
                    if paths:
                        win.after(0, lambda: on_files(paths))
                except Exception:
                    pass
                try:
                    shell.DragFinish(wintypes.HANDLE(lp))
                except Exception:
                    pass
                return 0
            return u.CallWindowProcW(old, h, msg, wp, lp)

        cb = _WNDPROC(proc)  # 必须保持引用
        set_ptr(wintypes.HWND(hwnd), GWL_WNDPROC, ctypes.cast(cb, ctypes.c_void_p).value)
        shell.DragAcceptFiles.argtypes = [wintypes.HWND, wintypes.BOOL]
        shell.DragAcceptFiles(wintypes.HWND(hwnd), True)
        return cb
    except Exception:
        return None


# ---------------------------------------------------------------- 文本工具
def decode_bytes(data: bytes):
    """返回 (文本, 编码名)，编码名用于保存时沿用。"""
    if data.startswith(codecs.BOM_UTF8):
        return data.decode("utf-8-sig"), "utf-8-sig"
    if data.startswith(codecs.BOM_UTF16_LE) or data.startswith(codecs.BOM_UTF16_BE):
        return data.decode("utf-16"), "utf-16"
    for enc in ("utf-8", "gb18030"):
        try:
            return data.decode(enc), enc
        except UnicodeDecodeError:
            pass
    return data.decode("utf-8", errors="replace"), "utf-8"


def count_stats(text):
    chars = len(re.sub(r"\s", "", text))
    lines = text.count("\n") + 1 if text else 1
    paras = len([p for p in re.split(r"\n\s*\n", text.strip()) if p.strip()]) if text.strip() else 0
    return chars, lines, paras


def log_error(exc_type, exc, tb):
    try:
        os.makedirs(APP_DIR, exist_ok=True)
        with open(LOG_FILE, "a", encoding="utf-8") as handle:
            handle.write("\n===== %s =====\n" % time.strftime("%Y-%m-%d %H:%M:%S"))
            traceback.print_exception(exc_type, exc, tb, file=handle)
    except Exception:
        pass


def fmt_time(seconds):
    seconds = max(0, int(seconds))
    if seconds < 60:
        return "%d 秒" % seconds
    if seconds < 3600:
        return "%d 分钟" % (seconds // 60)
    return "%d 小时 %d 分" % (seconds // 3600, (seconds % 3600) // 60)


class AquaPen:
    def __init__(self):
        self.prefs = self._load_settings()
        self.P = dict(THEMES.get(self.prefs.get("theme"), THEMES["dark"]))
        accent = self.prefs.get("accent")
        if accent not in self.P["accent_options"]:
            accent = next(iter(self.P["accent_options"]))
        self.P["accent"] = accent
        self.key = self.P["bg"]
        self.font_size = int(self.prefs.get("size", 17))
        self.spacing = int(self.prefs.get("spacing", 10))
        self.typewriter = bool(self.prefs.get("typewriter", True))
        self.focus_mode = bool(self.prefs.get("focus_mode", False))
        self.goal = int(self.prefs.get("goal", 0) or 0)
        self.autosave = int(self.prefs.get("autosave", 30) or 0)
        self.recent = list(self.prefs.get("recent") or [])

        self.root = tk.Tk()
        self.root.withdraw()
        self.root.title(APP_NAME)
        self.root.configure(bg=self.key)
        self.root.overrideredirect(True)
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

        self.path = None
        self.encoding = "utf-8"
        self.dirty = False
        self.fullscreen = False
        self.maximized = False
        self._loading = False
        self._drag = None
        self._resize = None
        self._chrome_timer = None
        self._draft_timer = None
        self._select_chars = 0
        self._goal_done = False
        self._find_query = ""
        self._matches = []
        self._match_idx = -1
        self._session_start = time.time()
        self._session_start_chars = 0
        self._wndproc_ref = None

        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        w, h = min(1040, int(sw * 0.66)), min(700, int(sh * 0.76))
        x, y = (sw - w) // 2, max(24, (sh - h) // 2 - 24)
        self.normal_geo = self.prefs.get("geometry") or f"{w}x{h}+{x}+{y}"
        self.root.geometry(self.normal_geo)

        self._build()
        mark_taskbar_app(self.root)
        set_window_icon(self.root)
        self.root.deiconify()
        self.root.update_idletasks()
        self.root.update()
        self._glass_on()
        self.root.bind("<Map>", lambda e: self.root.after(30, self._glass_on))
        self._wndproc_ref = install_drop_files(
            self.root, lambda paths: self._on_drop(paths))

        self._bind_keys()
        if not self._restore_draft():
            argv = [a for a in sys.argv[1:] if os.path.isfile(a)]
            if argv:
                self.load_path(argv[0])
        self._session_start_chars = count_stats(self._content())[0]
        self._update_title()
        self._update_count()
        self._sync_hint()
        self._apply_focus()
        self.root.after(80, self._relayout)
        self.root.after(120, lambda: self.text.focus_set())
        if self.autosave > 0:
            self.root.after(self.autosave * 1000, self._tick_autosave)

        capture = os.environ.get("AQUAPEN_CAPTURE")
        if capture:
            self._insert_sample()
            panel = os.environ.get("AQUAPEN_PANEL")
            if panel == "find":
                self.root.after(100, self.open_find)
            elif panel == "settings":
                self.root.after(100, self._open_settings)
            elif panel == "help":
                self.root.after(100, self._open_help)
            if os.environ.get("AQUAPEN_FULLSCREEN"):
                self.root.after(150, self.toggle_fullscreen)
            self.root.after(1800, lambda: self._capture(capture))

    # ------------------------------------------------------------ 设置
    def _load_settings(self):
        prefs = dict(DEFAULT_PREFS)
        try:
            with open(SETTINGS_JSON, "r", encoding="utf-8") as handle:
                prefs.update(json.load(handle))
        except (OSError, ValueError):
            pass
        return prefs

    def _save_settings(self):
        try:
            os.makedirs(APP_DIR, exist_ok=True)
            with open(SETTINGS_JSON, "w", encoding="utf-8", newline="\n") as handle:
                json.dump(self.prefs, handle, ensure_ascii=False, indent=2)
            return True
        except OSError:
            return False

    def _remember_window(self):
        if self.fullscreen:
            return
        self.prefs["geometry"] = self.root.geometry()
        self.prefs["maximized"] = self.maximized
        self._save_settings()

    # ------------------------------------------------------------ 界面
    def _build(self):
        root = self.root
        P = self.P

        self.chrome = tk.Frame(root, bg=P["bg"], height=32)
        self.chrome.pack(side="top", fill="x")
        self.chrome.pack_propagate(False)

        self.brand = tk.Label(self.chrome, text="Aqua Pen  ▾", bg=P["bg"],
                              fg=P["accent"], font=(self.prefs["font"], 10), cursor="hand2")
        self.brand.pack(side="left", padx=(18, 12), pady=(7, 0))
        self.brand.bind("<Button-1>", lambda e: self._show_main_menu())

        self.name_lbl = tk.Label(self.chrome, text="未命名", bg=P["bg"], fg=P["ink"],
                                 font=(self.prefs["font"], 10))
        self.name_lbl.pack(side="left", pady=(7, 0))
        self.dot_lbl = tk.Label(self.chrome, text="●", bg=P["bg"], fg=P["bg"],
                                font=(self.prefs["font"], 8))
        self.dot_lbl.pack(side="left", padx=(6, 0), pady=(6, 0))

        self.find_btn = tk.Label(self.chrome, text="⌕", bg=P["bg"], fg=P["muted"],
                                 font=(self.prefs["font"], 14), cursor="hand2", padx=10)
        self.find_btn.pack(side="right", fill="y")
        self.find_btn.bind("<Button-1>", lambda e: self.open_find())
        self.focus_btn = tk.Label(self.chrome, text="◎", bg=P["bg"], fg=P["muted"],
                                  font=(self.prefs["font"], 11), cursor="hand2", padx=10)
        self.focus_btn.pack(side="right", fill="y")
        self.focus_btn.bind("<Button-1>", lambda e: self._toggle_focus_mode())

        self.min_btn = tk.Label(self.chrome, text="–", bg=P["bg"], fg=P["muted"],
                                font=(self.prefs["font"], 15), cursor="hand2", padx=12)
        self.min_btn.pack(side="right", fill="y")
        self.min_btn.bind("<Button-1>", lambda e: self._minimize())
        self.max_btn = tk.Label(self.chrome, text="□", bg=P["bg"], fg=P["muted"],
                                font=(self.prefs["font"], 11), cursor="hand2", padx=12)
        self.max_btn.pack(side="right", fill="y")
        self.max_btn.bind("<Button-1>", lambda e: self._toggle_maximize())
        self.close_btn = tk.Label(self.chrome, text="×", bg=P["bg"], fg=P["muted"],
                                  font=(self.prefs["font"], 15), cursor="hand2", padx=14)
        self.close_btn.pack(side="right", fill="y")
        self.close_btn.bind("<Button-1>", lambda e: self.on_close())

        for widget in (self.close_btn, self.max_btn, self.min_btn, self.focus_btn, self.find_btn):
            widget.bind("<Enter>", lambda e, w=widget: w.config(fg=P["ink"]))
            widget.bind("<Leave>", lambda e, w=widget: w.config(fg=P["muted"]))

        self.status = tk.Frame(root, bg=P["bg"], height=26)
        self.status.pack(side="bottom", fill="x")
        self.status.pack_propagate(False)
        self.count_lbl = tk.Label(self.status, text="", bg=P["bg"], fg=P["muted"],
                                  font=(self.prefs["font"], 9))
        self.count_lbl.pack(side="left", padx=(18, 0), pady=(2, 0))
        self.goal_lbl = tk.Label(self.status, text="", bg=P["bg"], fg=P["muted"],
                                 font=(self.prefs["font"], 9))
        self.goal_lbl.pack(side="left", padx=(18, 0), pady=(2, 0))
        self.clock_lbl = tk.Label(self.status, text="", bg=P["bg"], fg=P["muted"],
                                  font=(self.prefs["font"], 9))
        self.clock_lbl.pack(side="right", padx=(0, 8), pady=(2, 0))
        self.state_lbl = tk.Label(self.status, text="", bg=P["bg"], fg=P["muted"],
                                  font=(self.prefs["font"], 9))
        self.state_lbl.pack(side="right", padx=(0, 18), pady=(2, 0))

        self.text = tk.Text(
            root, bg=self.key, fg=P["ink"], insertbackground=P["accent"],
            insertwidth=2, bd=0, highlightthickness=0, relief="flat", wrap="word",
            undo=True, maxundo=-1, autoseparators=True,
            font=(self.prefs["font"], self.font_size), spacing2=self.spacing,
            padx=120, pady=36,
            selectbackground=P["select_bg"], selectforeground=P["select_fg"],
            inactiveselectbackground=P["select_bg"], cursor="xterm",
        )
        self.text.pack(fill="both", expand=True)
        for tag, color in (("dim", P["dim"]), ("match", P["match"]),
                           ("match_cur", P["match_cur"])):
            self.text.tag_configure(tag, foreground=color)
        self.text.tag_configure("match", background=P["match"])
        self.text.tag_configure("match_cur", background=P["match_cur"], foreground=P["ink"])
        self.text.tag_lower("dim")

        self.hint = tk.Label(root, text="从这里开始写。", bg=self.key, fg=P["muted"],
                             font=(self.prefs["font"], self.font_size), cursor="xterm")
        self.hint.place(in_=self.text, x=122, y=38, anchor="nw")
        self.hint.bind("<Button-1>", lambda e: self.text.focus_set())

        self.text.bind("<<Modified>>", self._on_modified)
        self.text.bind("<<Selection>>", lambda e: self._update_selection_count())
        self.text.bind("<KeyRelease>", lambda e: self._after_type())
        self.text.bind("<ButtonRelease-1>", lambda e: self._after_type())
        self.text.bind("<Button-3>", self._popup)
        self.text.bind("<Control-MouseWheel>", self._wheel_font)
        # 边缘 8px 内的按下/拖动交给窗口缩放，避免同时选中文字
        self.text.bind("<ButtonPress-1>", self._text_press, add="+")
        self.text.bind("<B1-Motion>", self._text_motion, add="+")

        root.bind("<Motion>", self._on_motion)
        root.bind("<ButtonPress-1>", self._global_press, add="+")
        root.bind("<B1-Motion>", self._global_drag, add="+")
        root.bind("<ButtonRelease-1>", self._global_release, add="+")
        root.bind("<Double-Button-1>", self._on_double_click, add="+")

        self._build_search()
        self._build_menus()
        self._apply_theme()
        self._hint_visible = True
        self._tick_clock()

    def _build_search(self):
        P = self.P
        f = self.prefs["font"]
        self.search = tk.Frame(self.root, bg=P["panel"], bd=1,
                               highlightthickness=1, highlightbackground=P["border"])
        self.find_var = tk.StringVar()
        self.repl_var = tk.StringVar()
        self.case_var = tk.IntVar(value=0)
        self.find_entry = tk.Entry(self.search, textvariable=self.find_var, width=24,
                                   bg=P["panel"], fg=P["ink"], bd=0,
                                   insertbackground=P["accent"], highlightthickness=0,
                                   font=(f, 10))
        self.find_entry.grid(row=0, column=0, padx=(10, 4), pady=(8, 2), sticky="w")
        self.find_entry.bind("<Return>", lambda e: self._goto_match(1))
        self.find_entry.bind("<Shift-Return>", lambda e: self._goto_match(-1))
        self.find_entry.bind("<Escape>", lambda e: self.close_find())
        self.find_entry.bind("<KeyRelease>", lambda e: self._refresh_matches())
        for col, text, cmd in ((1, "上一个", lambda: self._goto_match(-1)),
                               (2, "下一个", lambda: self._goto_match(1)),
                               (3, "×", self.close_find)):
            b = tk.Label(self.search, text=text, bg=P["panel"], fg=P["muted"],
                         font=(f, 9), cursor="hand2", padx=6)
            b.grid(row=0, column=col, pady=(8, 2), sticky="w")
            b.bind("<Button-1>", lambda e, c=cmd: c())
        self.repl_entry = tk.Entry(self.search, textvariable=self.repl_var, width=24,
                                   bg=P["panel"], fg=P["ink"], bd=0,
                                   insertbackground=P["accent"], highlightthickness=0,
                                   font=(f, 10))
        self.repl_entry.grid(row=1, column=0, padx=(10, 4), pady=(2, 8), sticky="w")
        self.repl_entry.bind("<Return>", lambda e: self._replace_one())
        for col, text, cmd in ((1, "替换", self._replace_one),
                               (2, "全部", self._replace_all),):
            b = tk.Label(self.search, text=text, bg=P["panel"], fg=P["muted"],
                         font=(f, 9), cursor="hand2", padx=6)
            b.grid(row=1, column=col, pady=(2, 8), sticky="w")
            b.bind("<Button-1>", lambda e, c=cmd: c())
        self.case_btn = tk.Checkbutton(self.search, text="Aa", variable=self.case_var,
                                       bg=P["panel"], fg=P["muted"], selectcolor=P["panel"],
                                       activebackground=P["panel"], activeforeground=P["ink"],
                                       bd=0, font=(f, 9), command=self._refresh_matches)
        self.case_btn.grid(row=1, column=3, pady=(2, 8), sticky="w")
        self.match_lbl = tk.Label(self.search, text="", bg=P["panel"], fg=P["muted"],
                                  font=(f, 9))
        self.match_lbl.grid(row=0, column=4, padx=(8, 10), pady=(8, 2), sticky="w")

    def _build_menus(self):
        P = self.P
        f = self.prefs["font"]
        opts = dict(tearoff=0, bg=P["menu"], fg=P["ink"], bd=0,
                    activebackground=P["select_bg"], activeforeground=P["ink"], font=(f, 10))
        self.menu = tk.Menu(self.root, **opts)
        self.file_menu = tk.Menu(self.menu, **opts)
        self.edit_menu = tk.Menu(self.menu, **opts)
        self.view_menu = tk.Menu(self.menu, **opts)
        self.menu.add_cascade(label="文件", menu=self.file_menu)
        self.menu.add_cascade(label="编辑", menu=self.edit_menu)
        self.menu.add_cascade(label="视图", menu=self.view_menu)
        self.menu.add_separator()
        self.menu.add_command(label="偏好设置…", command=self._open_settings)
        self.menu.add_command(label="快捷键与帮助", command=self._open_help)
        self.menu.add_command(label="退出", command=self.on_close)

        self.file_menu.add_command(label="新建         Ctrl+N", command=self.new_file)
        self.file_menu.add_command(label="打开…       Ctrl+O", command=self.open_file)
        self.file_menu.add_command(label="保存         Ctrl+S", command=self.save_file)
        self.file_menu.add_command(label="另存为…   Ctrl+Shift+S", command=self.save_as)
        self.file_menu.add_separator()
        self.file_menu.add_command(label="导出 UTF-8（带 BOM）", command=lambda: self._export("bom"))
        self.file_menu.add_command(label="导出 Markdown", command=lambda: self._export("md"))
        # 最近文件放在菜单末尾：刷新时从 _recent_start 删到 end 不会误删导出项
        self._recent_start = self.file_menu.index("end") + 1
        self.file_menu.add_separator()
        self.file_menu.add_command(label="（暂无最近文件）", state="disabled")

        self.edit_menu.add_command(label="撤销         Ctrl+Z", command=lambda: self.text.edit_undo())
        self.edit_menu.add_command(label="重做         Ctrl+Y", command=lambda: self.text.edit_redo())
        self.edit_menu.add_separator()
        self.edit_menu.add_command(label="查找         Ctrl+F", command=self.open_find)
        self.edit_menu.add_command(label="替换         Ctrl+H", command=self.open_find)
        self.edit_menu.add_command(label="全选         Ctrl+A", command=lambda: self._select_all())
        self.edit_menu.add_separator()
        self.edit_menu.add_command(label="整理排版", command=self._tidy_text)

        self.view_menu.add_command(label="沉浸全屏   F11", command=self.toggle_fullscreen)
        self.view_menu.add_command(label="打字机模式   F9",
                                   command=self._toggle_typewriter)
        self.view_menu.add_command(label="段落聚焦   F8", command=self._toggle_focus_mode)
        self.view_menu.add_separator()
        self.view_menu.add_command(label="字号增大   Ctrl++", command=lambda: self.set_font_size(1))
        self.view_menu.add_command(label="字号减小   Ctrl+-", command=lambda: self.set_font_size(-1))
        self.view_menu.add_command(label="恢复默认字号   Ctrl+0", command=self._reset_font)

        self.ctx_menu = tk.Menu(self.root, **opts)
        self.ctx_menu.add_command(label="剪切", command=lambda: self.text.event_generate("<<Cut>>"))
        self.ctx_menu.add_command(label="复制", command=lambda: self.text.event_generate("<<Copy>>"))
        self.ctx_menu.add_command(label="粘贴", command=lambda: self.text.event_generate("<<Paste>>"))
        self.ctx_menu.add_separator()
        self.ctx_menu.add_command(label="全选", command=self._select_all)
        self.ctx_menu.add_command(label="查找", command=self.open_find)
        self._refresh_recent_menu()

    def _apply_theme(self):
        P = self.P
        f = self.prefs["font"]
        self.root.configure(bg=P["bg"])
        for w in (self.chrome, self.status, self.name_lbl, self.dot_lbl, self.brand,
                  self.count_lbl, self.goal_lbl, self.state_lbl, self.clock_lbl,
                  self.close_btn, self.max_btn, self.min_btn, self.find_btn, self.focus_btn,
                  self.search, self.find_entry, self.repl_entry, self.match_lbl,
                  self.case_btn, self.hint):
            try:
                w.configure(bg=P["panel"] if w in (self.search, self.find_entry,
                                                   self.repl_entry, self.match_lbl,
                                                   self.case_btn) else P["bg"])
            except tk.TclError:
                pass
        for w in (self.brand,):
            w.configure(fg=P["accent"])
        for w in (self.name_lbl, self.count_lbl, self.goal_lbl, self.state_lbl,
                  self.clock_lbl, self.close_btn, self.max_btn, self.min_btn,
                  self.find_btn, self.focus_btn, self.hint, self.match_lbl,
                  self.case_btn):
            w.configure(fg=P["muted"])
        self.dot_lbl.configure(fg=P["accent"] if self.dirty else P["bg"])
        self.text.configure(bg=self.key, fg=P["ink"], insertbackground=P["accent"],
                            selectbackground=P["select_bg"], selectforeground=P["select_fg"],
                            inactiveselectbackground=P["select_bg"])
        self.text.tag_configure("dim", foreground=P["dim"])
        self.text.tag_configure("match", background=P["match"], foreground=P["ink"])
        self.text.tag_configure("match_cur", background=P["match_cur"], foreground=P["ink"])
        self.focus_btn.configure(fg=P["accent"] if self.focus_mode else P["muted"])
        try:
            for menu in (self.menu, self.file_menu, self.edit_menu, self.view_menu, self.ctx_menu):
                menu.configure(bg=P["menu"], fg=P["ink"],
                               activebackground=P["select_bg"], activeforeground=P["ink"])
        except tk.TclError:
            pass

    def _glass_on(self):
        if os.name != "nt":
            return
        apply_acrylic(self.root, self.P["tint"])
        try:
            self.root.wm_attributes("-transparentcolor", self.key)
        except tk.TclError:
            pass

    # ------------------------------------------------------------ 布局/窗口
    def _relayout(self):
        width = self.text.winfo_width()
        if width < 80:
            self.root.after(60, self._relayout)
            return
        target = int(self.prefs.get("page_width", 720))
        if self.fullscreen:
            target += 100
        pad = max(40, int((width - target) / 2))
        pady = 56 if self.fullscreen else 36
        self.text.configure(padx=pad, pady=pady)
        if self._hint_visible:
            self.hint.place_configure(x=pad + 2, y=pady + 2)

    def _hit_edge(self, x, y):
        w, h = self.root.winfo_width(), self.root.winfo_height()
        m = 8
        l, r = x <= m, x >= w - m
        t, b = y <= m, y >= h - m
        if t and l:
            return "nw"
        if t and r:
            return "ne"
        if b and l:
            return "sw"
        if b and r:
            return "se"
        if t:
            return "n"
        if b:
            return "s"
        if l:
            return "w"
        if r:
            return "e"
        return None

    def _text_press(self, event):
        if self.fullscreen or self.maximized:
            return None
        x = event.x_root - self.root.winfo_rootx()
        y = event.y_root - self.root.winfo_rooty()
        if self._hit_edge(x, y):
            self._global_press(event)
            return "break"
        return None

    def _text_motion(self, event):
        if self._resize:
            self._global_drag(event)
            return "break"
        return None

    def _global_press(self, event):
        if self.fullscreen or self.maximized or event.num != 1:
            return
        root = self.root
        x = event.x_root - root.winfo_rootx()
        y = event.y_root - root.winfo_rooty()
        edge = self._hit_edge(x, y)
        if edge:
            parts = re.findall(r"\d+", root.geometry())
            self._resize = (edge, event.x_root, event.y_root,
                            int(parts[2]), int(parts[3]), int(parts[0]), int(parts[1]))
            return "break"
        if y <= 32:
            self._drag = (event.x_root, event.y_root,
                          root.winfo_x(), root.winfo_y())
            return "break"
        return None

    def _global_drag(self, event):
        if self._resize:
            edge, x0, y0, wx, wy, w, h = self._resize
            dx, dy = event.x_root - x0, event.y_root - y0
            nw, nh = 640, 420
            if "e" in edge:
                w = max(nw, w + dx)
            if "s" in edge:
                h = max(nh, h + dy)
            if "w" in edge:
                nw_w = max(nw, w - dx)
                wx = wx + (w - nw_w)
                w = nw_w
            if "n" in edge:
                nw_h = max(nh, h - dy)
                wy = wy + (h - nw_h)
                h = nw_h
            self.root.geometry(f"{w}x{h}+{wx}+{wy}")
            return "break"
        if self._drag and not self.fullscreen and not self.maximized:
            x0, y0, wx, wy = self._drag
            self.root.geometry(f"+{wx + event.x_root - x0}+{wy + event.y_root - y0}")
            return "break"
        return None

    def _global_release(self, event):
        if self._resize or self._drag:
            self._remember_window()
        self._resize = None
        self._drag = None
        return None

    def _on_double_click(self, event):
        y = event.y_root - self.root.winfo_rooty()
        if y <= 32 and not self.fullscreen:
            self._toggle_maximize()
            return "break"
        return None

    def _on_motion(self, event):
        if not self.fullscreen:
            if not self._resize and not self._drag:
                x = event.x_root - self.root.winfo_rootx()
                y = event.y_root - self.root.winfo_rooty()
                edge = self._hit_edge(x, y)
                cursors = {"n": "ns_resize", "s": "ns_resize", "e": "ew_resize",
                           "w": "ew_resize", "nw": "nwse_resize", "se": "nwse_resize",
                           "ne": "nesw_resize", "sw": "nesw_resize"}
                self.root.configure(cursor=cursors.get(edge, ""))
            return
        h = self.root.winfo_height()
        y = event.y_root - self.root.winfo_rooty()
        if y <= 46 or y >= h - 46:
            self._show_chrome()
        else:
            self.root.configure(cursor="")

    def _minimize(self):
        if os.name == "nt":
            try:
                ctypes.windll.user32.ShowWindowAsync(
                    wintypes.HWND(top_hwnd(self.root)), SW_MINIMIZE)
                return
            except Exception:
                pass
        self.root.iconify()

    def _toggle_maximize(self):
        if self.fullscreen:
            return
        if self.maximized:
            self.maximized = False
            self.root.geometry(self.normal_geo)
            self.max_btn.configure(text="□")
        else:
            self.normal_geo = self.root.geometry()
            aw, ah = workarea()
            sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
            w, h = aw or sw, ah or sh
            self.root.geometry(f"{w}x{h}+0+0")
            self.maximized = True
            self.max_btn.configure(text="❐")
        self._remember_window()
        self.root.after(80, self._relayout)

    def toggle_fullscreen(self, event=None):
        if not self.fullscreen:
            self.normal_geo = self.root.geometry()
            self.fullscreen = True
            self.root.attributes("-topmost", True)
            sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
            self.root.geometry(f"{sw}x{sh}+0+0")
            self.chrome.pack_forget()
            self.status.pack_forget()
            self._show_chrome()
        else:
            self.fullscreen = False
            self.chrome.place_forget()
            self.status.place_forget()
            if self._chrome_timer:
                self.root.after_cancel(self._chrome_timer)
                self._chrome_timer = None
            self.root.attributes("-topmost", False)
            self.root.geometry(self.normal_geo)
            self.chrome.pack(side="top", fill="x", before=self.text)
            self.status.pack(side="bottom", fill="x", before=self.text)
            self.state_lbl.config(text="")
        self.root.after(80, self._relayout)

    def _show_chrome(self):
        if not self.fullscreen:
            return
        self.chrome.place(x=0, y=0, relwidth=1, height=32)
        self.status.place(x=0, y=max(0, self.root.winfo_height() - 26),
                          relwidth=1, height=26)
        self.chrome.lift()
        self.status.lift()
        if self._chrome_timer:
            self.root.after_cancel(self._chrome_timer)
        self._chrome_timer = self.root.after(2600, self._hide_chrome)

    def _hide_chrome(self):
        if not self.fullscreen:
            return
        if self._chrome_timer:
            self.root.after_cancel(self._chrome_timer)
            self._chrome_timer = None
        self.chrome.place_forget()
        self.status.place_forget()

    def _on_drop(self, paths):
        path = next((p for p in paths if os.path.isfile(p)), None)
        if path:
            self.open_file(path)

    # ------------------------------------------------------------ 统计/状态
    def _content(self):
        return self.text.get("1.0", "end-1c")

    def _update_count(self):
        chars, lines, paras = count_stats(self._content())
        self.count_lbl.config(text=f"{chars:,} 字 · {lines:,} 行 · {paras:,} 段")
        if self.goal > 0:
            pct = min(100, chars * 100 // self.goal)
            filled = "█" * (pct // 10) + "░" * (10 - pct // 10)
            self.goal_lbl.config(text=f"目标 {chars:,}/{self.goal:,}  {filled} {pct}%")
            if pct >= 100 and not self._goal_done:
                self._goal_done = True
                self._flash_state("目标达成，写得漂亮。")
            elif pct < 100:
                self._goal_done = False
        else:
            self.goal_lbl.config(text="")

    def _update_selection_count(self):
        try:
            ranges = self.text.tag_ranges("sel")
            if not ranges:
                self._select_chars = 0
                return
            sel = self.text.get(ranges[0], ranges[1])
            self._select_chars = len(re.sub(r"\s", "", sel))
        except tk.TclError:
            self._select_chars = 0

    def _update_title(self):
        name = os.path.basename(self.path) if self.path else "未命名"
        self.name_lbl.config(text=name)
        self.dot_lbl.config(fg=self.P["accent"] if self.dirty else self.P["bg"])
        self.root.title(f"{'● ' if self.dirty else ''}{name} — {APP_NAME}")

    def _sync_hint(self):
        empty = self._content() == ""
        if empty and not self._hint_visible:
            self.hint.place(in_=self.text, x=int(self.text.cget("padx")) + 2,
                            y=int(self.text.cget("pady")) + 2, anchor="nw")
            self._hint_visible = True
        elif not empty and self._hint_visible:
            self.hint.place_forget()
            self._hint_visible = False

    def _tick_clock(self):
        if self.prefs.get("clock", True):
            elapsed = time.time() - self._session_start
            delta = count_stats(self._content())[0] - self._session_start_chars
            self.clock_lbl.config(text=f"+{max(0, delta):,} 字 · {fmt_time(elapsed)}")
        else:
            self.clock_lbl.config(text="")
        self.root.after(30000, self._tick_clock)

    def _after_type(self):
        if not self._loading:
            if self.typewriter:
                self._keep_caret()
            if self.focus_mode:
                self._apply_focus()

    def _keep_caret(self):
        info = self.text.dlineinfo("insert")
        if not info:
            return
        y, height = info[1], info[3]
        view_h = self.text.winfo_height()
        if view_h < 80 or y + height < view_h * 0.62:
            return
        first, last = self.text.yview()
        span = last - first
        if span <= 0:
            return
        target = first + ((y + height / 2) - view_h / 2) / view_h * span
        self.text.yview_moveto(min(max(target, 0.0), 1.0))

    def _apply_focus(self):
        self.text.tag_remove("dim", "1.0", "end")
        if not self.focus_mode:
            return
        try:
            lines = self._content().split("\n")
            cur = int(self.text.index("insert").split(".")[0]) - 1
            cur = max(0, min(cur, len(lines) - 1))
            s, e = cur, cur
            while s > 0 and lines[s - 1].strip():
                s -= 1
            while e < len(lines) - 1 and lines[e + 1].strip():
                e += 1
            if s > 0:
                self.text.tag_add("dim", "1.0", f"{s + 1}.0")
            if e + 2 <= len(lines):
                self.text.tag_add("dim", f"{e + 2}.0", "end")
        except Exception:
            pass

    def _on_modified(self, event=None):
        if self._loading or not self.text.edit_modified():
            return
        self.text.edit_modified(False)
        if not self.dirty:
            self.dirty = True
            self._update_title()
        self._update_count()
        self._sync_hint()
        self._apply_focus()
        self.state_lbl.config(text="编辑中")
        if self.search.winfo_ismapped():
            self._refresh_matches()
        if self._draft_timer:
            self.root.after_cancel(self._draft_timer)
        self._draft_timer = self.root.after(1200, self._save_draft)

    # ------------------------------------------------------------ 字号/字体
    def _apply_font(self):
        self.font_size = max(12, min(36, self.font_size))
        self.spacing = max(4, min(28, self.spacing))
        face = (self.prefs["font"], self.font_size)
        self.text.configure(font=face, spacing2=self.spacing)
        self.hint.configure(font=face)

    def set_font_size(self, delta):
        self.font_size += delta
        self._apply_font()
        self.prefs["size"] = self.font_size
        self._save_settings()
        self._flash_state(f"字号 {self.font_size}")

    def _reset_font(self):
        self.font_size = 17
        self.spacing = 10
        self._apply_font()
        self.prefs["size"] = 17
        self.prefs["spacing"] = 10
        self._save_settings()
        self._flash_state("字号 17")

    def _wheel_font(self, event):
        if event.delta > 0:
            self.set_font_size(1)
        else:
            self.set_font_size(-1)
        return "break"

    def _flash_state(self, msg):
        self.state_lbl.config(text=msg)
        self.root.after(1800, lambda: self.state_lbl.config(
            text="已保存" if not self.dirty else "编辑中"))

    # ------------------------------------------------------------ 查找替换
    def open_find(self):
        self.search.place(in_=self.root, relx=1.0, x=-18, y=38, anchor="ne")
        self.search.lift()
        try:
            ranges = self.text.tag_ranges("sel")
            sel = self.text.get(ranges[0], ranges[1]) if len(ranges) >= 2 else ""
        except (tk.TclError, ValueError, IndexError):
            sel = ""
        if sel and "\n" not in sel and not self.find_var.get():
            self.find_var.set(sel[:80])
        self.find_entry.focus_set()
        self.find_entry.select_range(0, "end")
        self._refresh_matches()

    def close_find(self):
        self.search.place_forget()
        self.text.tag_remove("match", "1.0", "end")
        self.text.tag_remove("match_cur", "1.0", "end")
        self.text.focus_set()

    def _find_ranges(self, query):
        if not query:
            return []
        nocase = not bool(self.case_var.get())
        out = []
        start = "1.0"
        while len(out) < 500:
            pos = self.text.search(query, start, stopindex="end", nocase=nocase)
            if not pos:
                break
            end = f"{pos}+{len(query)}c"
            out.append((pos, end))
            start = end
        return out

    def _refresh_matches(self):
        self.text.tag_remove("match", "1.0", "end")
        self.text.tag_remove("match_cur", "1.0", "end")
        query = self.find_var.get()
        self._find_query = query
        self._matches = self._find_ranges(query)
        self._match_idx = -1
        for s, e in self._matches:
            self.text.tag_add("match", s, e)
        self.match_lbl.config(text=f"{len(self._matches)} 处" if query else "")
        if self._matches:
            self._goto_match(1)

    def _goto_match(self, step):
        if not self._matches:
            self._refresh_matches()
            if not self._matches:
                return
        self._match_idx = (self._match_idx + step) % len(self._matches)
        s, e = self._matches[self._match_idx]
        self.text.tag_remove("match_cur", "1.0", "end")
        self.text.tag_add("match_cur", s, e)
        self.text.mark_set("insert", s)
        self.text.see(s)
        self.match_lbl.config(text=f"{self._match_idx + 1}/{len(self._matches)}")

    def _replace_one(self):
        query = self.find_var.get()
        if not query or not self._matches:
            return
        s, e = self._matches[self._match_idx if self._match_idx >= 0 else 0]
        self.text.replace(s, e, self.repl_var.get())
        self._refresh_matches()

    def _replace_all(self):
        query = self.find_var.get()
        if not query:
            return
        ranges = self._find_ranges(query)
        repl = self.repl_var.get()
        for s, e in reversed(ranges):
            self.text.replace(s, e, repl)
        self._refresh_matches()
        self._flash_state(f"已替换 {len(ranges)} 处")

    # ------------------------------------------------------------ 快捷键
    def _bind_keys(self):
        actions = {
            "<Control-s>": lambda e: self.save_file(),
            "<Control-Shift-S>": lambda e: self.save_as(),
            "<Control-o>": lambda e: self.open_file(),
            "<Control-n>": lambda e: self.new_file(),
            "<Control-w>": lambda e: self.on_close(),
            "<Control-q>": lambda e: self.on_close(),
            "<F11>": lambda e: self.toggle_fullscreen(),
            "<F9>": lambda e: self._toggle_typewriter(),
            "<F8>": lambda e: self._toggle_focus_mode(),
            "<F1>": lambda e: self._open_help(),
            "<Control-f>": lambda e: self.open_find(),
            "<Control-h>": lambda e: self.open_find(),
            "<Control-y>": lambda e: self.text.edit_redo(),
            "<Control-Shift-z>": lambda e: self.text.edit_redo(),
            "<Control-a>": lambda e: self._select_all(),
            "<Control-equal>": lambda e: self.set_font_size(1),
            "<Control-plus>": lambda e: self.set_font_size(1),
            "<Control-minus>": lambda e: self.set_font_size(-1),
            "<Control-0>": lambda e: self._reset_font(),
            "<Alt-F4>": lambda e: self.on_close(),
            "<Escape>": lambda e: self._escape(),
        }
        for seq, fn in actions.items():
            def handler(event, fn=fn):
                fn(event)
                return "break"
            self.root.bind(seq, handler)
            self.text.bind(seq, handler)

    def _select_all(self):
        self.text.tag_add("sel", "1.0", "end-1c")
        self.text.focus_set()

    def _popup(self, event):
        self.ctx_menu.tk_popup(event.x_root, event.y_root)
        return "break"

    def _show_main_menu(self):
        self._refresh_recent_menu()
        x = self.brand.winfo_rootx()
        y = self.brand.winfo_rooty() + self.brand.winfo_height()
        self.menu.tk_popup(x, y)

    def _toggle_typewriter(self):
        self.typewriter = not self.typewriter
        self.prefs["typewriter"] = self.typewriter
        self._save_settings()
        self._flash_state("光标居中：开" if self.typewriter else "光标居中：关")

    def _toggle_focus_mode(self):
        self.focus_mode = not self.focus_mode
        self.prefs["focus_mode"] = self.focus_mode
        self._save_settings()
        self.focus_btn.configure(fg=self.P["accent"] if self.focus_mode else self.P["muted"])
        self._apply_focus()
        self._flash_state("段落聚焦：开" if self.focus_mode else "段落聚焦：关")

    def _escape(self):
        if self.search.winfo_ismapped():
            self.close_find()
        elif self.fullscreen:
            self.toggle_fullscreen()
        else:
            self.text.focus_set()

    # ------------------------------------------------------------ 文件
    def _confirm_discard(self):
        if not self.dirty:
            return True
        answer = messagebox.askyesnocancel(
            APP_NAME, "当前文稿还没有保存，要保存吗？", parent=self.root)
        if answer is None:
            return False
        if answer:
            return self.save_file()
        return True

    def new_file(self):
        if not self._confirm_discard():
            return
        self._loading = True
        self.text.delete("1.0", "end")
        self.text.edit_reset()
        self.text.edit_modified(False)
        self._loading = False
        self.path = None
        self.encoding = "utf-8"
        self.dirty = False
        self._clear_draft()
        self._update_title()
        self._update_count()
        self._sync_hint()
        self._apply_focus()
        self.state_lbl.config(text="新建")
        self.text.focus_set()

    def open_file(self, path=None):
        if not self._confirm_discard():
            return
        if path is None:
            path = filedialog.askopenfilename(
                parent=self.root, title="打开文稿",
                filetypes=[("文本文件", "*.txt *.md *.log"), ("所有文件", "*.*")])
        if not path:
            return
        self.load_path(path)

    def load_path(self, path):
        try:
            with open(path, "rb") as handle:
                content, enc = decode_bytes(handle.read())
        except OSError as exc:
            messagebox.showerror(APP_NAME, f"打不开这个文件：\n{exc}", parent=self.root)
            return False
        self._insert_content(content)
        self.path = path
        self.encoding = enc
        self.dirty = False
        self._add_recent(path)
        self._update_title()
        self._update_count()
        self._sync_hint()
        self._apply_focus()
        self._session_start = time.time()
        self._session_start_chars = count_stats(content)[0]
        self.state_lbl.config(text=f"已打开 · {enc}")
        self.text.focus_set()
        return True

    def _insert_content(self, content):
        self._loading = True
        self.text.delete("1.0", "end")
        self.text.insert("1.0", content)
        self.text.edit_reset()
        self.text.edit_modified(False)
        self._loading = False

    def save_file(self):
        if not self.path:
            return self.save_as()
        content = self._content()
        enc = self.encoding or "utf-8"
        try:
            data = content.encode(enc)
        except UnicodeEncodeError:
            enc = "utf-8"
            data = content.encode(enc)
            self._flash_state("含新字符，已用 UTF-8 保存")
        tmp = self.path + ".aquapen.tmp"
        try:
            if self.prefs.get("backup", True) and os.path.exists(self.path):
                shutil.copy2(self.path, self.path + ".bak")
            with open(tmp, "wb") as handle:
                handle.write(data)
            os.replace(tmp, self.path)
        except OSError as exc:
            try:
                os.remove(tmp)
            except OSError:
                pass
            messagebox.showerror(APP_NAME, f"保存失败：\n{exc}", parent=self.root)
            return False
        self.encoding = enc
        self.dirty = False
        self._clear_draft()
        self._update_title()
        self.state_lbl.config(text="已保存 " + time.strftime("%H:%M"))
        return True

    def save_as(self):
        initial = os.path.basename(self.path) if self.path else "未命名.txt"
        path = filedialog.asksaveasfilename(
            parent=self.root, title="保存为", defaultextension=".txt",
            initialfile=initial,
            filetypes=[("文本文件", "*.txt"), ("Markdown", "*.md"), ("所有文件", "*.*")])
        if not path:
            return False
        self.path = path
        self.encoding = "utf-8"
        self._add_recent(path)
        return self.save_file()

    def _export(self, kind):
        ext = ".md" if kind == "md" else ".txt"
        path = filedialog.asksaveasfilename(
            parent=self.root, title="导出文稿", defaultextension=ext,
            initialfile=os.path.basename(self.path) if self.path else "未命名" + ext,
            filetypes=[("文本文件", "*.txt"), ("Markdown", "*.md")])
        if not path:
            return
        enc = "utf-8-sig" if kind == "bom" else "utf-8"
        try:
            with open(path, "wb") as handle:
                handle.write(self._content().encode(enc))
            self._flash_state("已导出")
        except OSError as exc:
            messagebox.showerror(APP_NAME, f"导出失败：\n{exc}", parent=self.root)

    def _add_recent(self, path):
        path = os.path.abspath(path)
        self.recent = [p for p in self.recent if p != path]
        self.recent.insert(0, path)
        self.recent = self.recent[:12]
        self.prefs["recent"] = self.recent
        self._save_settings()
        self._refresh_recent_menu()

    def _refresh_recent_menu(self):
        # 最近文件位于菜单末尾，先整体撤掉再按新顺序追加
        try:
            while True:
                last = self.file_menu.index("end")
                if last is None or int(last) < self._recent_start:
                    break
                self.file_menu.delete(self._recent_start)
        except (tk.TclError, ValueError):
            pass
        items = [p for p in self.recent if os.path.exists(p)][:8]
        if not items:
            self.file_menu.add_command(label="（暂无最近文件）", state="disabled")
            return
        for path in items:
            label = os.path.basename(path)
            if len(label) > 34:
                label = label[:31] + "…"
            self.file_menu.add_command(label=label,
                                       command=lambda p=path: self._open_recent(p))

    def _open_recent(self, path):
        if not self._confirm_discard():
            return
        self.load_path(path)

    # ------------------------------------------------------------ 草稿/备份
    def _save_draft(self):
        if self.path:
            return self.save_file()
        if not self.dirty:
            return
        try:
            os.makedirs(APP_DIR, exist_ok=True)
            with open(DRAFT_TXT, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(self._content())
            with open(DRAFT_META, "w", encoding="utf-8", newline="\n") as handle:
                json.dump({"path": None, "time": time.time()}, handle)
            return True
        except OSError:
            return False

    def _clear_draft(self):
        for item in (DRAFT_TXT, DRAFT_META):
            try:
                os.remove(item)
            except OSError:
                pass
        if self._draft_timer:
            self.root.after_cancel(self._draft_timer)
        self._draft_timer = None

    def _restore_draft(self):
        try:
            with open(DRAFT_TXT, "r", encoding="utf-8") as handle:
                content = handle.read()
            with open(DRAFT_META, "r", encoding="utf-8") as handle:
                meta = json.load(handle)
        except (OSError, ValueError):
            return False
        if not content.strip():
            return False
        path = meta.get("path")
        if path and os.path.exists(path):
            try:
                with open(path, "rb") as handle:
                    disk, enc = decode_bytes(handle.read())
            except OSError:
                disk, enc = None, "utf-8"
            if disk == content:
                self._insert_content(content)
                self.path = path
                self.encoding = enc
                self.dirty = False
                self._clear_draft()
                return True
            self.path = path
        self._insert_content(content)
        self.dirty = True
        self.state_lbl.config(text="已恢复草稿")
        return True

    def _tick_autosave(self):
        if self.autosave > 0 and self.dirty:
            saved = self.save_file() if self.path else self._save_draft()
            if saved:
                self._flash_state("已自动保存 " + time.strftime("%H:%M"))
        self.root.after(self.autosave * 1000, self._tick_autosave)

    def _tidy_text(self):
        content = self._content()
        lines = [line.rstrip() for line in content.replace("\r\n", "\n").split("\n")]
        out, blank = [], False
        for line in lines:
            if line.strip():
                out.append(line)
                blank = False
            elif not blank:
                out.append("")
                blank = True
        tidied = "\n".join(out).rstrip() + "\n" if out else ""
        if tidied != content:
            self._loading = True
            self.text.delete("1.0", "end")
            self.text.insert("1.0", tidied.rstrip("\n"))
            self.text.edit_modified(True)
            self._loading = False
            self._on_modified()
        self._flash_state("排版已整理")

    # ------------------------------------------------------------ 偏好/帮助
    def _dialog_base(self, title, w, h):
        win = tk.Toplevel(self.root)
        win.title(title)
        win.configure(bg=self.P["panel"])
        win.resizable(False, False)
        win.transient(self.root)
        sw, sh = win.winfo_screenwidth(), win.winfo_screenheight()
        win.geometry(f"{w}x{h}+{(sw - w) // 2}+{max(20, (sh - h) // 2 - 30)}")
        win.bind("<Escape>", lambda e: win.destroy())
        return win

    def _open_settings(self):
        win = self._dialog_base("偏好设置", 470, 590)
        P = self.P
        f = self.prefs["font"]
        v = {
            "theme": tk.StringVar(value=self.prefs["theme"]),
            "accent": tk.StringVar(value=P["accent"]),
            "font": tk.StringVar(value=self.prefs["font"]),
            "size": tk.IntVar(value=self.font_size),
            "spacing": tk.IntVar(value=self.spacing),
            "width": tk.IntVar(value=int(self.prefs.get("page_width", 720))),
            "typewriter": tk.IntVar(value=int(self.typewriter)),
            "focus": tk.IntVar(value=int(self.focus_mode)),
            "goal": tk.IntVar(value=self.goal),
            "autosave": tk.IntVar(value=self.autosave),
            "backup": tk.IntVar(value=int(self.prefs.get("backup", True))),
            "clock": tk.IntVar(value=int(self.prefs.get("clock", True))),
        }

        def section(parent, title):
            lf = tk.LabelFrame(parent, text=title, bg=P["panel"], fg=P["muted"],
                               bd=1, highlightbackground=P["border"], font=(f, 10))
            lf.pack(fill="x", padx=18, pady=8, ipady=6)
            return lf

        def row(parent, label, widget):
            line = tk.Frame(parent, bg=P["panel"])
            line.pack(fill="x", padx=12, pady=3)
            tk.Label(line, text=label, bg=P["panel"], fg=P["soft"],
                     font=(f, 10), width=10, anchor="w").pack(side="left")
            widget.pack(side="left", fill="x", expand=True)

        def menu_widget(parent, var, values):
            om = tk.OptionMenu(parent, var, *values)
            om.configure(bg=P["panel"], fg=P["ink"], activebackground=P["hover"],
                         activeforeground=P["ink"], bd=0, highlightthickness=0, font=(f, 10))
            m = parent.nametowidget(om["menu"])
            m.configure(bg=P["panel"], fg=P["ink"], activebackground=P["select_bg"])
            return om

        look = section(win, "外观")
        row(look, "主题", menu_widget(look, v["theme"], ["dark", "light"]))
        row(look, "强调色", menu_widget(look, v["accent"],
                                    list(P["accent_options"].keys())))
        row(look, "字体", menu_widget(look, v["font"],
                                   [FONT_DEFAULT, "HarmonyOS Sans SC", "DengXian", "Consolas"]))
        row(look, "字号", tk.Spinbox(look, from_=12, to=36, textvariable=v["size"],
                                   bg=P["panel"], fg=P["ink"], bd=0,
                                   highlightthickness=1, highlightbackground=P["border"],
                                   font=(f, 10), width=8))
        row(look, "行距", tk.Spinbox(look, from_=4, to=28, textvariable=v["spacing"],
                                   bg=P["panel"], fg=P["ink"], bd=0,
                                   highlightthickness=1, highlightbackground=P["border"],
                                   font=(f, 10), width=8))
        row(look, "页宽", tk.Spinbox(look, from_=480, to=1200, textvariable=v["width"],
                                   bg=P["panel"], fg=P["ink"], bd=0,
                                   highlightthickness=1, highlightbackground=P["border"],
                                   font=(f, 10), width=8))

        write = section(win, "写作")
        for label, var in (("打字机", v["typewriter"]), ("段落聚焦", v["focus"]),
                           ("显示时钟", v["clock"]), ("保存备份", v["backup"])):
            line = tk.Frame(write, bg=P["panel"])
            line.pack(fill="x", padx=12, pady=2)
            tk.Checkbutton(line, text=label, variable=var, bg=P["panel"], fg=P["soft"],
                           selectcolor=P["panel"], activebackground=P["panel"],
                           activeforeground=P["ink"], bd=0, font=(f, 10)).pack(side="left")
        row(write, "字数目标", tk.Spinbox(write, from_=0, to=999999, increment=1000,
                                      textvariable=v["goal"], bg=P["panel"], fg=P["ink"],
                                      bd=0, highlightthickness=1,
                                      highlightbackground=P["border"], font=(f, 10), width=10))
        row(write, "自动保存", menu_widget(write, v["autosave"], [0, 15, 30, 60, 120]))

        def apply():
            self.prefs.update({
                "theme": v["theme"].get(),
                "accent": v["accent"].get(),
                "font": v["font"].get(),
                "page_width": max(480, min(1200, v["width"].get())),
                "typewriter": bool(v["typewriter"].get()),
                "focus_mode": bool(v["focus"].get()),
                "goal": max(0, v["goal"].get()),
                "autosave": max(0, v["autosave"].get()),
                "backup": bool(v["backup"].get()),
                "clock": bool(v["clock"].get()),
            })
            self.font_size = max(12, min(36, v["size"].get()))
            self.spacing = max(4, min(28, v["spacing"].get()))
            self.goal = self.prefs["goal"]
            self.autosave = self.prefs["autosave"]
            self.typewriter = self.prefs["typewriter"]
            self.focus_mode = self.prefs["focus_mode"]
            self.P = dict(THEMES.get(self.prefs["theme"], THEMES["dark"]))
            if self.prefs["accent"] not in self.P["accent_options"]:
                self.prefs["accent"] = next(iter(self.P["accent_options"]))
            self.P["accent"] = self.prefs["accent"]
            self.key = self.P["bg"]
            self._save_settings()
            self._apply_theme()
            self._glass_on()
            self._apply_font()
            self._relayout()
            self._update_count()
            self._apply_focus()
            win.destroy()
            self._flash_state("偏好已保存")

        bar = tk.Frame(win, bg=P["panel"])
        bar.pack(fill="x", pady=18)
        tk.Button(bar, text="取消", command=win.destroy, bg=P["panel"], fg=P["muted"],
                  bd=0, activebackground=P["hover"], font=(f, 10)).pack(side="right", padx=18)
        tk.Button(bar, text="保存并应用", command=apply, bg=P["select_bg"], fg=P["ink"],
                  bd=0, activebackground=P["accent"], font=(f, 10), padx=16).pack(side="right")

    def _open_help(self):
        win = self._dialog_base("快捷键与关于", 520, 520)
        P = self.P
        f = self.prefs["font"]
        txt = tk.Text(win, bg=P["panel"], fg=P["soft"], bd=0, highlightthickness=0,
                      font=(f, 10), wrap="word", padx=22, pady=18)
        txt.pack(fill="both", expand=True, padx=12, pady=12)
        chars, lines, paras = count_stats(self._content())
        delta = count_stats(self._content())[0] - self._session_start_chars
        content = f"""Aqua Pen {VERSION} — 沉浸式写稿器

【文件】
  Ctrl+N  新建          Ctrl+O  打开
  Ctrl+S  保存          Ctrl+Shift+S  另存为
  拖放 .txt / .md 到窗口即可打开
  自动保存在「偏好设置」里配置（默认 30 秒）

【编辑】
  Ctrl+F  查找          Ctrl+H  查找并替换
  Ctrl+Z / Ctrl+Y      撤销 / 重做
  Ctrl+A  全选          右键  剪贴板菜单

【视图】
  F11  沉浸全屏（鼠标移到顶/底部唤回界面）
  F9   打字机模式（光标保持视觉中心）
  F8   段落聚焦（当前段之外的文字淡出）
  Ctrl+滚轮 / Ctrl+±   调整字号
  Ctrl+0  恢复默认字号

【本次写作】
  会话新增      {max(0, delta):,} 字
  会话时长      {fmt_time(time.time() - self._session_start)}
  全文          {chars:,} 字 · {lines:,} 行 · {paras:,} 段
  估算阅读      {max(1, (chars + 399) // 400)} 分钟

文稿与偏好保存在：{APP_DIR}
"""
        txt.insert("1.0", content)
        txt.configure(state="disabled")

    # ------------------------------------------------------------ 关闭/自检
    def on_close(self):
        if not self._confirm_discard():
            return
        if self.dirty:
            self._save_draft()
        self._remember_window()
        self.root.destroy()

    def _insert_sample(self):
        sample = (
            "雨停之前\n\n"
            "码头的灯一盏一盏亮起来，像有人在很远处，把一天里剩下的句子重新抄了一遍。\n\n"
            "她把纸压在窗边，让风先读第一段。字迹被水汽晕开一点，反而更像是真的发生过。\n\n"
            "「写下来，就不会弄丢了。」他说。\n\n"
            "于是她继续写。写潮水退下去以后，留在台阶上的那层薄薄的光。"
        )
        self._insert_content(sample)
        self.dirty = True
        self._update_title()
        self._update_count()
        self._sync_hint()
        self._apply_focus()

    def _capture(self, path):
        try:
            from PIL import ImageGrab
            self.root.attributes("-topmost", True)
            self.root.lift()
            self.root.update()
            self.root.update_idletasks()
            rect = RECT()
            ctypes.windll.user32.GetWindowRect(
                wintypes.HWND(top_hwnd(self.root)), ctypes.byref(rect))
            box = (rect.left, rect.top, rect.right, rect.bottom)
            ImageGrab.grab(bbox=box, all_screens=True).save(path)
            print("captured", path, box, "dpi", dpi_scale(self.root))
        finally:
            self.root.destroy()

    def run(self):
        self.root.mainloop()


def main():
    sys.excepthook = log_error
    try:
        AquaPen().run()
    except Exception:
        log_error(*sys.exc_info())
        if os.environ.get("AQUAPEN_TEST") != "1":
            messagebox.showerror(APP_NAME, "启动时遇到错误，详情见日志：\n" + LOG_FILE)
        raise


if __name__ == "__main__":
    main()
