# -*- coding: utf-8 -*-
"""一键打包：生成图标 + PyInstaller 单文件 exe。"""
import os
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
NAME = "摸鱼计时器"
GREEN = (15, 169, 126, 255)
CORAL = (239, 112, 64, 255)


def make_icon():
    """画一个和界面上环形表盘同款的图标。"""
    sizes = [16, 24, 32, 48, 64, 128, 256]
    base = 256
    img = Image.new("RGBA", (base, base), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    box = (28, 28, base - 28, base - 28)
    d.arc(box, start=-90, end=200, fill=GREEN, width=34)
    d.arc(box, start=205, end=272, fill=CORAL, width=34)
    path = HERE / "icon.ico"
    img.save(path, sizes=[(s, s) for s in sizes])
    return path


def main():
    icon = make_icon()
    args = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm",
        "--onefile",
        "--windowed",
        "--name", NAME,
        "--icon", str(icon),
        "--add-data", "ui;ui",
        "--hidden-import", "pystray._win32",
        "app.py",
    ]
    print(" ".join(args))
    subprocess.check_call(args, cwd=str(HERE))
    exe = HERE / "dist" / (NAME + ".exe")
    print("BUILT:", exe, exe.exists(), exe.stat().st_size if exe.exists() else 0)


if __name__ == "__main__":
    main()
