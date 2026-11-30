# -*- coding: utf-8 -*-
"""WebView2 版入口：不依赖 Chrome / Edge，用 Windows 自带的 WebView2 渲染。"""
import os

os.environ["MOYU_GUI"] = "webview"

import app  # noqa: E402

if __name__ == "__main__":
    app.main()
