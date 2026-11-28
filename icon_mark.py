# -*- coding: utf-8 -*-
"""应用图标：exe 图标、托盘图标、任务栏 / favicon 共用同一份绘制逻辑。

图形是界面里环形表盘的缩小版：深绿圆角底 + 米白主环 + 珊瑚色小段（摸鱼那一段）。
"""

import io

from PIL import Image, ImageDraw

GREEN_TOP = (18, 152, 111)
GREEN_BOT = (11, 118, 86)
CREAM = (253, 251, 246, 255)
CORAL = (239, 112, 64, 255)

_CACHE = {}


def render(size=256, with_bg=True):
    """返回 size×size 的 RGBA 图标。"""
    key = (size, with_bg)
    hit = _CACHE.get(key)
    if hit is not None:
        return hit

    ss = 8 if size <= 32 else (4 if size <= 96 else 2)
    w = size * ss
    img = Image.new("RGBA", (w, w), (0, 0, 0, 0))

    if with_bg:
        grad = Image.linear_gradient("L").resize((w, w))  # 上黑下白
        base = Image.new("RGB", (w, w), GREEN_TOP)
        base.paste(Image.new("RGB", (w, w), GREEN_BOT), (0, 0), grad)
        mask = Image.new("L", (w, w), 0)
        ImageDraw.Draw(mask).rounded_rectangle(
            (0, 0, w - 1, w - 1), radius=round(w * 0.225), fill=255)
        img.paste(base, (0, 0), mask)

    pad = w * 0.185
    stroke = max(2, round(w * 0.132))
    d = ImageDraw.Draw(img)
    box = (pad, pad, w - pad, w - pad)
    d.arc(box, start=-90, end=200, fill=CREAM, width=stroke)   # 主环：专注
    d.arc(box, start=206, end=272, fill=CORAL, width=stroke)   # 小段：摸鱼

    out = img.resize((size, size), Image.LANCZOS)
    _CACHE[key] = out
    return out


def png_bytes(size=192):
    buf = io.BytesIO()
    render(size).save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def ico_bytes():
    buf = io.BytesIO()
    render(256).save(buf, format="ICO",
                     sizes=[(s, s) for s in (16, 24, 32, 48, 64, 128, 256)])
    return buf.getvalue()


def tray_image(size=64):
    return render(size)
