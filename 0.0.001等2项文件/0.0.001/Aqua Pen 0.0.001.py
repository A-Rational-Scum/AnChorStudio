# -*- coding: utf-8 -*-
"""Aqua Pen 0.0.001 — Windows 10 亚克力沉浸式 TXT 写稿器（Tk 验证版）。

设计取向：
- 背景 = Windows 10 系统亚克力玻璃（DWM SetWindowCompositionAttribute）
- 前景 = 纯白正文，深色玻璃保证高对比
- 界面只有：一条 32px 标题、正文、一条极淡状态栏
- F11 全屏沉浸，鼠标移回顶部才出现标题条
"""
from __future__ import annotations

import codecs
import ctypes
import json
import os
import re
import time
from ctypes import wintypes


# ---------------------------------------------------------------- DPI
def _enable_dpi():
    """在创建 Tk 之前声明 Per-Monitor V2，避免文字被系统放大发虚。"""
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
VERSION = "0.0.001"
FONT = "Microsoft YaHei UI"

KEY = "#010203"            # 透明键色（窗口镂空处显示亚克力）
GLASS_TINT = 0x99141414    # AABBGGRR：Win10 亚克力，保留模糊与背景色，同时压暗正文底
INK = "#FFFFFF"
INK_SOFT = "#D3DDE6"
INK_MUTED = "#94A2AF"
ACCENT = "#8FE3F2"
SELECT_BG = "#1F5F6E"
SELECT_FG = "#FFFFFF"
CLOSE_HOVER = "#FF8E8E"

APP_DIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "AquaPen")
DRAFT_TXT = os.path.join(APP_DIR, "draft.txt")
DRAFT_META = os.path.join(APP_DIR, "draft.json")

ACCENT_ENABLE_ACRYLICBLURBEHIND = 4
WCA_ACCENT_POLICY = 19


# ---------------------------------------------------------------- 亚克力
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


def decode_bytes(data: bytes) -> str:
    if data.startswith(codecs.BOM_UTF8):
        return data.decode("utf-8-sig")
    if data.startswith(codecs.BOM_UTF16_LE) or data.startswith(codecs.BOM_UTF16_BE):
        return data.decode("utf-16")
    for enc in ("utf-8", "gb18030"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            pass
    return data.decode("utf-8", errors="replace")


class AquaPen:
    def __init__(self):
        self.root = tk.Tk()
        self.root.withdraw()
        self.root.title(APP_NAME)
        self.root.configure(bg=KEY)
        self.root.overrideredirect(True)
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

        self.path = None
        self.dirty = False
        self.fullscreen = False
        self.typewriter = True
        self.font_size = 17
        self._loading = False
        self._drag = None
        self._chrome_timer = None
        self._draft_timer = None

        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        w, h = min(1040, int(sw * 0.66)), min(700, int(sh * 0.76))
        x, y = (sw - w) // 2, max(24, (sh - h) // 2 - 24)
        self.normal_geo = f"{w}x{h}+{x}+{y}"
        self.root.geometry(self.normal_geo)

        self._build()
        self.root.deiconify()
        self.root.update_idletasks()
        self.root.update()

        self._glass_on()
        self.root.bind("<Map>", lambda e: self.root.after(30, self._glass_on))

        self._bind_keys()
        self._restore_draft()
        self._update_title()
        self._update_count()
        self._sync_hint()
        self.root.after(80, self._relayout)
        self.root.after(120, lambda: self.text.focus_set())

        capture = os.environ.get("AQUAPEN_CAPTURE")
        if capture:
            self._insert_sample()
            if os.environ.get("AQUAPEN_FULLSCREEN"):
                self.root.after(150, self.toggle_fullscreen)
            self.root.after(1500, lambda: self._capture(capture))
        elif os.environ.get("AQUAPEN_SAMPLE"):
            self._insert_sample()

    # ------------------------------------------------------------ UI
    def _build(self):
        root = self.root

        self.chrome = tk.Frame(root, bg=KEY, height=32)
        self.chrome.pack(side="top", fill="x")
        self.chrome.pack_propagate(False)

        self.brand = tk.Label(self.chrome, text="Aqua Pen", bg=KEY, fg=ACCENT,
                              font=(FONT, 10))
        self.brand.pack(side="left", padx=(18, 10), pady=(7, 0))

        self.name_lbl = tk.Label(self.chrome, text="未命名", bg=KEY, fg=INK,
                                 font=(FONT, 10))
        self.name_lbl.pack(side="left", pady=(7, 0))

        self.dot_lbl = tk.Label(self.chrome, text="●", bg=KEY, fg=KEY,
                                font=(FONT, 8))
        self.dot_lbl.pack(side="left", padx=(6, 0), pady=(6, 0))

        self.close_btn = tk.Label(self.chrome, text="×", bg=KEY, fg=INK_MUTED,
                                  font=(FONT, 15), cursor="hand2", padx=14)
        self.close_btn.pack(side="right", fill="y")
        self.close_btn.bind("<Button-1>", lambda e: self.on_close())
        self.close_btn.bind("<Enter>", lambda e: self.close_btn.config(fg=CLOSE_HOVER))
        self.close_btn.bind("<Leave>", lambda e: self.close_btn.config(fg=INK_MUTED))

        for widget in (self.chrome, self.brand, self.name_lbl, self.dot_lbl):
            widget.bind("<ButtonPress-1>", self._drag_start)
            widget.bind("<B1-Motion>", self._drag_move)
            widget.bind("<Double-Button-1>", lambda e: self.toggle_fullscreen())

        self.status = tk.Frame(root, bg=KEY, height=26)
        self.status.pack(side="bottom", fill="x")
        self.status.pack_propagate(False)

        self.count_lbl = tk.Label(self.status, text="", bg=KEY, fg=INK_MUTED,
                                  font=(FONT, 9))
        self.count_lbl.pack(side="left", padx=(18, 0), pady=(2, 0))

        self.state_lbl = tk.Label(self.status, text="", bg=KEY, fg=INK_MUTED,
                                  font=(FONT, 9))
        self.state_lbl.pack(side="right", padx=(0, 18), pady=(2, 0))

        self.text = tk.Text(
            root, bg=KEY, fg=INK, insertbackground=ACCENT, insertwidth=2,
            bd=0, highlightthickness=0, relief="flat", wrap="word",
            undo=True, maxundo=-1, autoseparators=True,
            font=(FONT, self.font_size), spacing2=10,
            padx=120, pady=36,
            selectbackground=SELECT_BG, selectforeground=SELECT_FG,
            inactiveselectbackground=SELECT_BG, cursor="xterm",
        )
        self.text.pack(fill="both", expand=True)
        self.text.tag_configure("sel", background=SELECT_BG, foreground=SELECT_FG)

        self.hint = tk.Label(root, text="从这里开始写。", bg=KEY, fg=INK_MUTED,
                             font=(FONT, self.font_size), cursor="xterm")
        self.hint.place(in_=self.text, x=122, y=38, anchor="nw")
        self.hint.bind("<Button-1>", lambda e: self._focus_text())

        self.menu = tk.Menu(root, tearoff=0, bg="#182027", fg=INK,
                            activebackground=SELECT_BG, activeforeground=INK,
                            bd=0, font=(FONT, 10))
        self.menu.add_command(label="剪切", command=lambda: self.text.event_generate("<<Cut>>"))
        self.menu.add_command(label="复制", command=lambda: self.text.event_generate("<<Copy>>"))
        self.menu.add_command(label="粘贴", command=lambda: self.text.event_generate("<<Paste>>"))
        self.menu.add_separator()
        self.menu.add_command(label="全选", command=lambda: self.text.tag_add("sel", "1.0", "end-1c"))

        self.text.bind("<<Modified>>", self._on_modified)
        self.text.bind("<KeyRelease>", lambda e: self._after_type())
        self.text.bind("<Button-3>", self._popup)
        self.root.bind("<Motion>", self._on_motion)

        self._hint_visible = True

    def _glass_on(self):
        if os.name != "nt":
            return
        apply_acrylic(self.root)
        try:
            self.root.wm_attributes("-transparentcolor", KEY)
        except tk.TclError:
            pass

    # ------------------------------------------------------------ 布局
    def _relayout(self):
        width = self.text.winfo_width()
        if width < 80:
            self.root.after(60, self._relayout)
            return
        target = 820 if self.fullscreen else 720
        pad = max(40, int((width - target) / 2))
        pady = 56 if self.fullscreen else 36
        self.text.configure(padx=pad, pady=pady)
        if self._hint_visible:
            self.hint.place_configure(x=pad + 2, y=pady + 2)

    def _focus_text(self):
        self.text.focus_set()

    # ------------------------------------------------------------ 拖动
    def _drag_start(self, event):
        if self.fullscreen:
            return
        self._drag = (event.x_root, event.y_root,
                      self.root.winfo_x(), self.root.winfo_y())

    def _drag_move(self, event):
        if not self._drag or self.fullscreen:
            return
        x0, y0, wx, wy = self._drag
        self.root.geometry(f"+{wx + event.x_root - x0}+{wy + event.y_root - y0}")

    # ------------------------------------------------------------ 全屏
    def toggle_fullscreen(self, event=None):
        if not self.fullscreen:
            self.normal_geo = self.root.geometry()
            self.fullscreen = True
            sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
            self.root.attributes("-topmost", True)
            self.root.geometry(f"{sw}x{sh}+0+0")
            self.chrome.pack_forget()
            self.status.pack_forget()
            self._show_chrome()
        else:
            self.fullscreen = False
            self.chrome.place_forget()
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
        self.chrome.lift()
        if self._chrome_timer:
            self.root.after_cancel(self._chrome_timer)
        self._chrome_timer = self.root.after(2600, self._hide_chrome)

    def _hide_chrome(self, reset=True):
        if not self.fullscreen:
            if reset:
                self.chrome.place_forget()
            return
        if self._chrome_timer:
            self.root.after_cancel(self._chrome_timer)
            self._chrome_timer = None
        self.chrome.place_forget()

    def _on_motion(self, event):
        if not self.fullscreen:
            return
        if event.y_root - self.root.winfo_rooty() <= 42:
            self._show_chrome()

    # ------------------------------------------------------------ 统计
    def _content(self):
        return self.text.get("1.0", "end-1c")

    def _update_count(self):
        content = self._content()
        chars = len(re.sub(r"\s", "", content))
        lines = content.count("\n") + 1 if content else 1
        self.count_lbl.config(text=f"{chars:,} 字 · {lines:,} 行")

    def _update_title(self):
        name = os.path.basename(self.path) if self.path else "未命名"
        self.name_lbl.config(text=name)
        self.dot_lbl.config(fg=ACCENT if self.dirty else KEY)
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

    def _after_type(self):
        if self.typewriter and not self._loading:
            self._keep_caret()

    def _keep_caret(self):
        if self.fullscreen:
            pass
        info = self.text.dlineinfo("insert")
        if not info:
            return
        y, height = info[1], info[3]
        view_h = self.text.winfo_height()
        if view_h < 80:
            return
        if y + height < view_h * 0.62:
            return
        first, last = self.text.yview()
        span = last - first
        if span <= 0:
            return
        target = first + ((y + height / 2) - view_h / 2) / view_h * span
        self.text.yview_moveto(min(max(target, 0.0), 1.0))

    # ------------------------------------------------------------ 修改
    def _on_modified(self, event=None):
        if self._loading:
            return
        if not self.text.edit_modified():
            return
        self.text.edit_modified(False)
        if not self.dirty:
            self.dirty = True
            self._update_title()
        self._update_count()
        self._sync_hint()
        self.state_lbl.config(text="编辑中")
        if self._draft_timer:
            self.root.after_cancel(self._draft_timer)
        self._draft_timer = self.root.after(1600, self._save_draft)

    # ------------------------------------------------------------ 字号
    def set_font_size(self, delta):
        self.font_size = max(13, min(30, self.font_size + delta))
        face = (FONT, self.font_size)
        self.text.configure(font=face, spacing2=max(6, int(self.font_size * 0.6)))
        self.hint.configure(font=face)
        self._flash_state(f"字号 {self.font_size}")

    def _flash_state(self, msg):
        self.state_lbl.config(text=msg)
        self.root.after(1800, lambda: self.state_lbl.config(
            text="已保存" if not self.dirty else "编辑中"))

    # ------------------------------------------------------------ 剪贴板菜单
    def _popup(self, event):
        self.menu.tk_popup(event.x_root, event.y_root)
        return "break"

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
            "<Escape>": lambda e: self._escape(),
            "<F9>": lambda e: self._toggle_typewriter(),
            "<Control-equal>": lambda e: self.set_font_size(1),
            "<Control-plus>": lambda e: self.set_font_size(1),
            "<Control-minus>": lambda e: self.set_font_size(-1),
            "<Control-0>": lambda e: self._reset_font(),
            "<Alt-F4>": lambda e: self.on_close(),
        }
        for seq, fn in actions.items():
            def handler(event, fn=fn):
                fn(event)
                return "break"
            self.root.bind(seq, handler)
            self.text.bind(seq, handler)
        self.text.bind("<Control-MouseWheel>", self._wheel_font)

    def _wheel_font(self, event):
        self.set_font_size(1 if event.delta > 0 else -1)
        return "break"

    def _reset_font(self):
        self.font_size = 17
        face = (FONT, self.font_size)
        self.text.configure(font=face, spacing2=10)
        self.hint.configure(font=face)
        self._flash_state("字号 17")

    def _toggle_typewriter(self):
        self.typewriter = not self.typewriter
        self._flash_state("光标居中：开" if self.typewriter else "光标居中：关")

    def _escape(self):
        if self.fullscreen:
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
        self.dirty = False
        self._clear_draft()
        self._update_title()
        self._update_count()
        self._sync_hint()
        self.state_lbl.config(text="新建")
        self.text.focus_set()

    def open_file(self, path=None):
        if not self._confirm_discard():
            return
        if path is None:
            path = filedialog.askopenfilename(
                parent=self.root, title="打开文稿",
                filetypes=[("文本文件", "*.txt"), ("所有文件", "*.*")])
        if not path:
            return
        self.load_path(path)

    def load_path(self, path):
        try:
            with open(path, "rb") as handle:
                content = decode_bytes(handle.read())
        except OSError as exc:
            messagebox.showerror(APP_NAME, f"打不开这个文件：\n{exc}", parent=self.root)
            return
        self._insert_content(content)
        self.path = path
        self.dirty = False
        self._update_title()
        self._update_count()
        self._sync_hint()
        self.state_lbl.config(text="已打开")
        self.text.focus_set()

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
        tmp = self.path + ".aquapen.tmp"
        try:
            with open(tmp, "w", encoding="utf-8", newline="") as handle:
                handle.write(content)
            os.replace(tmp, self.path)
        except OSError as exc:
            try:
                os.remove(tmp)
            except OSError:
                pass
            messagebox.showerror(APP_NAME, f"保存失败：\n{exc}", parent=self.root)
            return False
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
            filetypes=[("文本文件", "*.txt"), ("所有文件", "*.*")])
        if not path:
            return False
        self.path = path
        return self.save_file()

    # ------------------------------------------------------------ 草稿
    def _save_draft(self):
        if not self.dirty:
            return
        try:
            os.makedirs(APP_DIR, exist_ok=True)
            with open(DRAFT_TXT, "w", encoding="utf-8") as handle:
                handle.write(self._content())
            with open(DRAFT_META, "w", encoding="utf-8") as handle:
                json.dump({"path": self.path, "time": time.time()}, handle)
        except OSError:
            pass

    def _clear_draft(self):
        for item in (DRAFT_TXT, DRAFT_META):
            try:
                os.remove(item)
            except OSError:
                pass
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
                    disk = decode_bytes(handle.read())
            except OSError:
                disk = None
            if disk == content:
                self._insert_content(content)
                self.path = path
                self.dirty = False
                self._clear_draft()
                return True
            self.path = path
        self._insert_content(content)
        self.dirty = True
        self.state_lbl.config(text="已恢复草稿")
        return True

    # ------------------------------------------------------------ 关闭
    def on_close(self):
        if not self._confirm_discard():
            return
        self._save_draft()
        self.root.destroy()

    # ------------------------------------------------------------ 自检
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

    def _capture(self, path):
        try:
            from PIL import ImageGrab
            self.root.attributes("-topmost", True)
            self.root.lift()
            self.root.update()
            self.root.update_idletasks()
            rect = wintypes.RECT()
            ctypes.windll.user32.GetWindowRect(
                wintypes.HWND(top_hwnd(self.root)), ctypes.byref(rect))
            box = (rect.left, rect.top, rect.right, rect.bottom)
            ImageGrab.grab(bbox=box, all_screens=True).save(path)
            print("captured", path, box, "dpi", dpi_scale(self.root),
                  "tk_screen", self.root.winfo_screenwidth(),
                  self.root.winfo_screenheight())
        finally:
            self.root.destroy()

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    AquaPen().run()