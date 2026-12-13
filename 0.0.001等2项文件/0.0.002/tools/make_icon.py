# -*- coding: utf-8 -*-
"""生成 Aqua Pen 应用图标（纯 PIL，无外部素材）。"""
import os

from PIL import Image, ImageDraw

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "aquapen.ico")
S = 128
img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
d = ImageDraw.Draw(img)

# 深水色圆角底
d.rounded_rectangle((4, 4, S - 4, S - 4), radius=28, fill=(12, 30, 38, 255))
d.rounded_rectangle((4, 4, S - 4, S - 4), radius=28, outline=(72, 150, 168, 255), width=3)

# 羽毛笔：笔杆 + 羽片
d.line((40, 92, 88, 30), fill=(232, 248, 250, 255), width=7)
d.ellipse((34, 86, 48, 100), fill=(143, 227, 242, 255))
d.polygon([(84, 34), (94, 22), (100, 30), (92, 44)], fill=(143, 227, 242, 255))
d.line((60, 70, 86, 36), fill=(92, 176, 194, 255), width=3)
d.line((52, 80, 76, 46), fill=(92, 176, 194, 255), width=3)

# 墨滴
d.ellipse((36, 96, 52, 112), fill=(143, 227, 242, 255))
d.polygon([(44, 94), (36, 106), (52, 106)], fill=(143, 227, 242, 255))

img.save(OUT, format="ICO", sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128)])
print("icon", OUT, os.path.getsize(OUT))
