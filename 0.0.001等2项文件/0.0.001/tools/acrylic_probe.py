# -*- coding: utf-8 -*-
"""Aqua Pen 亚克力探针：验证 Tk 窗口在 Windows 10 上的 Acrylic 模糊。

运行：py -3 tools/acrylic_probe.py
产物：tools/acrylic_probe.png（探针窗口区域截图）、stdout 诊断。
"""
import ctypes
import os
import sys
import tkinter as tk
from ctypes import wintypes

from PIL import ImageGrab

KEY = "#010203"          # 透明键色：只用于背景，不出现在文字里
TINT = int(os.environ.get("AQUAPEN_TINT", "0xCC141210"), 16)

ACCENT_ENABLE_BLURBEHIND = 3
ACCENT_ENABLE_ACRYLICBLURBEHIND = 4
WCA_ACCENT_POLICY = 19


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


def top_hwnd(root):
    hwnd = int(root.winfo_id())
    parent = ctypes.windll.user32.GetParent(ctypes.c_void_p(hwnd))
    return int(parent) if parent else hwnd


def apply_accent(hwnd, state, tint=TINT, flags=2):
    policy = ACCENTPOLICY(state, flags, tint, 0)
    data = WINDOWCOMPOSITIONATTRIBDATA(
        WCA_ACCENT_POLICY,
        ctypes.cast(ctypes.pointer(policy), ctypes.c_void_p),
        ctypes.sizeof(policy),
    )
    fn = ctypes.windll.user32.SetWindowCompositionAttribute
    fn.argtypes = [wintypes.HWND, ctypes.POINTER(WINDOWCOMPOSITIONATTRIBDATA)]
    fn.restype = wintypes.BOOL
    return bool(fn(wintypes.HWND(hwnd), ctypes.byref(data)))


def dpi_scale(root):
    try:
        fn = ctypes.windll.user32.GetDpiForWindow
        fn.restype = ctypes.c_uint
        dpi = fn(wintypes.HWND(top_hwnd(root)))
        if dpi:
            return dpi / 96.0
    except Exception:
        pass
    return 1.0


def build_backdrop(parent):
    """高饱和背景，便于肉眼和像素分析判断模糊是否生效。"""
    w = parent.winfo_screenwidth()
    h = parent.winfo_screenheight()
    win = tk.Toplevel(parent)
    win.overrideredirect(True)
    win.geometry(f"{w}x{h}+0+0")
    c = tk.Canvas(win, width=w, height=h, highlightthickness=0, bd=0)
    c.pack()
    colors = ["#E23B3B", "#F2A03D", "#F5E14A", "#54C26A", "#3E9AD6",
              "#5B5BD6", "#B44BD6", "#E04B9A"]
    band = max(1, h // len(colors))
    for i, col in enumerate(colors):
        c.create_rectangle(0, i * band, w, (i + 1) * band, fill=col, outline="")
    for i in range(0, w, 90):
        c.create_line(i, 0, i + h, h, fill="#000000", width=6)
    c.create_text(w // 2, h // 2, text="ACRYLIC PROBE BACKDROP",
                  fill="#FFFFFF", font=("Segoe UI", 46, "bold"))
    win.update()
    return win


def main():
    root = tk.Tk()
    root.withdraw()
    root.configure(bg=KEY)
    backdrop = build_backdrop(root)

    W, H = 780, 460
    sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
    x, y = (sw - W) // 2, (sh - H) // 2

    win = tk.Toplevel(root)
    win.overrideredirect(True)
    win.geometry(f"{W}x{H}+{x}+{y}")
    win.configure(bg=KEY)
    win.attributes("-topmost", True)

    panel = tk.Frame(win, bg=KEY)
    panel.pack(fill="both", expand=True, padx=1, pady=1)
    tk.Label(panel, text="Aqua Pen", bg=KEY, fg="#FFFFFF",
             font=("Microsoft YaHei UI", 26, "bold")).pack(anchor="w", padx=28, pady=(26, 4))
    tk.Label(panel, text="亚克力验证 · 文字对比度 AA 以上",
             bg=KEY, fg="#E8EEF4", font=("Microsoft YaHei UI", 13)).pack(anchor="w", padx=28)
    tk.Label(panel, text="窗外应是彩色条纹的模糊倒影，而不是纯色块。",
             bg=KEY, fg="#C9D4DF", font=("Microsoft YaHei UI", 11)).pack(anchor="w", padx=28, pady=(10, 0))

    box = tk.Text(panel, height=3, width=30, bg=KEY, fg="#FFFFFF", bd=0,
                  highlightthickness=0, insertbackground="#FFFFFF",
                  font=("Microsoft YaHei UI", 12))
    box.insert("1.0", "Text 控件背景也应是亚克力，\n而不是纯 #010203 色块。")
    box.pack(anchor="w", padx=24, pady=(14, 0))

    win.update_idletasks()
    win.update()

    acr_ok = apply_accent(top_hwnd(win), ACCENT_ENABLE_ACRYLICBLURBEHIND)
    wonce = apply_accent(top_hwnd(win), ACCENT_ENABLE_BLURBEHIND, tint=0x00000000)
    win.update()

    trans_ok = False
    try:
        win.wm_attributes("-transparentcolor", KEY)
        trans_ok = True
    except tk.TclError as exc:
        print("transparentcolor failed:", exc)

    scale = dpi_scale(win)
    print(f"acrylic_api={acr_ok} blur_api={wonce} transparentcolor={trans_ok} "
          f"dpi_scale={scale:.3f}")

    tag = f"{TINT:08X}"[2:4]
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                       f"acrylic_probe_{tag}.png")
    full_out = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            f"acrylic_probe_full_{tag}.png")

    def shoot():
        win.update()
        bbox = (int(x * scale), int(y * scale),
                int((x + W) * scale), int((y + H) * scale))
        try:
            img = ImageGrab.grab(bbox=bbox, all_screens=True)
        except TypeError:
            img = ImageGrab.grab()
            img = img.crop(bbox)
        img.save(out)
        outside = ImageGrab.grab(all_screens=True)
        print("outside samples:", [outside.getpixel(p) for p in
                                   ((80, 80), (300, 100), (900, 700))])

        px = img.convert("RGB")
        samples = [px.getpixel((int(W * scale * 0.5), int(H * scale * a))) for a in (0.18, 0.5, 0.82)]
        text_samples = [px.getpixel((int(W * scale * fx), int(H * scale * 0.72)))
                        for fx in (0.1, 0.3, 0.6)]
        print("center samples:", samples, "text box:", text_samples)
        root.after(150, root.destroy)

    root.after(1400, shoot)
    root.mainloop()


if __name__ == "__main__":
    main()