# -*- coding: utf-8 -*-
"""对照实验：找到 Tk 窗口上真正生效的 Win10 亚克力组合。

用法：py -3 tools/acrylic_modes.py <mode>
mode: key | nokey | normal | alpha
"""
import ctypes
import os
import sys
import tkinter as tk
from ctypes import wintypes

from PIL import ImageGrab

KEY = "#010203"
TINT = 0xB3141210


class ACCENTPOLICY(ctypes.Structure):
    _fields_ = [("AccentState", ctypes.c_int), ("AccentFlags", ctypes.c_int),
                ("GradientColor", ctypes.c_uint32), ("AnimationId", ctypes.c_int)]


class WINDOWCOMPOSITIONATTRIBDATA(ctypes.Structure):
    _fields_ = [("Attribute", ctypes.c_int), ("Data", ctypes.c_void_p),
                ("SizeOfData", ctypes.c_size_t)]


def top_hwnd(root):
    hwnd = int(root.winfo_id())
    parent = ctypes.windll.user32.GetParent(ctypes.c_void_p(hwnd))
    return int(parent) if parent else hwnd


def apply_accent(hwnd, tint=TINT):
    policy = ACCENTPOLICY(4, 2, tint, 0)
    data = WINDOWCOMPOSITIONATTRIBDATA(
        19, ctypes.cast(ctypes.pointer(policy), ctypes.c_void_p),
        ctypes.sizeof(policy))
    fn = ctypes.windll.user32.SetWindowCompositionAttribute
    fn.argtypes = [wintypes.HWND, ctypes.POINTER(WINDOWCOMPOSITIONATTRIBDATA)]
    fn.restype = wintypes.BOOL
    return bool(fn(wintypes.HWND(hwnd), ctypes.byref(data)))


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "key"
    root = tk.Tk()
    root.withdraw()

    # 背景：彩色条纹
    sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
    bd = tk.Toplevel(root)
    bd.overrideredirect(True)
    bd.geometry(f"{sw}x{sh}+0+0")
    c = tk.Canvas(bd, width=sw, height=sh, highlightthickness=0, bd=0)
    c.pack()
    cols = ["#E23B3B", "#F2A03D", "#F5E14A", "#54C26A", "#3E9AD6", "#5B5BD6"]
    band = sh // len(cols)
    for i, col in enumerate(cols):
        c.create_rectangle(0, i * band, sw, (i + 1) * band, fill=col, outline="")

    W, H = 640, 400
    x, y = (sw - W) // 2, (sh - H) // 2
    win = tk.Toplevel(root)
    win.geometry(f"{W}x{H}+{x}+{y}")
    win.configure(bg=KEY)
    if mode != "normal":
        win.overrideredirect(True)
    win.attributes("-topmost", True)
    tk.Label(win, text=f"AQUAPEN MODE={mode}", bg=KEY, fg="#FFFFFF",
             font=("Microsoft YaHei UI", 20, "bold")).pack(pady=30)
    win.update_idletasks()
    win.update()

    ok = apply_accent(top_hwnd(win))
    if mode in ("key", "alpha"):
        try:
            win.wm_attributes("-transparentcolor", KEY)
        except tk.TclError as exc:
            print("key failed:", exc)
    if mode == "alpha":
        win.attributes("-alpha", 0.99)
    win.update()
    root.update()

    def shoot():
        win.update()
        img = ImageGrab.grab()
        crop = img.crop((x, y, x + W, y + H))
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            f"mode_{mode}.png")
        crop.save(path)
        pts = [(W // 2, int(H * 0.85)), (40, H - 40), (W - 40, H - 40), (W // 2, 10)]
        print(mode, "accent", ok, "center/bottom:", [crop.getpixel(p) for p in pts])
        root.after(100, root.destroy)

    root.after(1200, shoot)
    root.mainloop()


if __name__ == "__main__":
    main()