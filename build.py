# -*- coding: utf-8 -*-
"""一键打包：生成图标 + PyInstaller 单文件 exe。"""
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import icon_mark  # noqa: E402  图标与托盘、任务栏同源

NAME = "摸鱼计时器"


def make_icon():
    """把 icon_mark 画出的环形标存成多尺寸 ico。"""
    path = HERE / "icon.ico"
    path.write_bytes(icon_mark.ico_bytes())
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
