# -*- coding: utf-8 -*-
"""截图用高对比背景：全屏彩色条纹，保持 9 秒。"""
import tkinter as tk

root = tk.Tk()
root.overrideredirect(True)
w, h = root.winfo_screenwidth(), root.winfo_screenheight()
root.geometry(f"{w}x{h}+0+0")
canvas = tk.Canvas(root, width=w, height=h, highlightthickness=0, bd=0)
canvas.pack()
colors = ["#E23B3B", "#F2A03D", "#F5E14A", "#54C26A", "#3E9AD6", "#5B5BD6",
          "#B44BD6", "#E04B9A"]
band = h // len(colors)
for i, col in enumerate(colors):
    canvas.create_rectangle(0, i * band, w, (i + 1) * band, fill=col, outline="")
for i in range(0, w, 120):
    canvas.create_line(i, 0, i + h, h, fill="#000000", width=8)
root.after(9000, root.destroy)
root.mainloop()