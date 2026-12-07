# -*- coding: utf-8 -*-
"""摸鱼计时器 · 桌面版

架构：
  本进程 = 计时核心 + 本地 HTTP 服务 + 托盘常驻
  窗口   = 用本机 Chrome/Edge 的 --app 模式打开的独立窗口（无地址栏，像原生应用）

为什么这么拆：
  1. 计时和工资的时间完全由本进程持有，关掉窗口进程还在，秒数照走。
  2. 数据落在 %APPDATA%\\MoyuTimer\\data.json，不依赖浏览器 localStorage。
  3. 页面与后端只用 HTTP + JSON 通信，链路简单、可测、单文件打包也小。

单实例：固定端口。第二次双击时端口占用 → 直接把已有窗口叫出来就退出。
"""
import ctypes
import json
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from ctypes import wintypes
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pystray

import icon_mark

APP_NAME = "摸鱼计时器"
PORT = 47821
DATA_DIR = Path(os.environ.get("APPDATA") or Path.home()) / "MoyuTimer"
DATA_FILE = DATA_DIR / "data.json"
PROFILE_DIR = DATA_DIR / "browser"

# 用系统自带的 WebView2 开窗口（不启动浏览器进程），由 MOYU_GUI=webview 打开
USE_WEBVIEW = os.environ.get("MOYU_GUI", "").strip().lower() == "webview"
WEBVIEW = {"win": None}

DEFAULT_SALARY = {"salary": 0, "mode": "double", "start": "09:00", "end": "18:00",
                  "lunch": 1, "payday": 0}
DEFAULT_SETTINGS = {"keepAlive": True}


def resource_path(*parts):
    base = getattr(sys, "_MEIPASS", None)
    root = Path(base) if base else Path(__file__).resolve().parent
    return str(root.joinpath(*parts))


def log(msg):
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        with open(DATA_DIR / "app.log", "a", encoding="utf-8") as fh:
            fh.write(time.strftime("%m-%d %H:%M:%S ") + str(msg) + "\n")
    except Exception:
        pass


def today_key():
    return date.today().isoformat()


# ---------------------------------------------------------------- 数据
class Store:
    def __init__(self):
        self.lock = threading.RLock()
        self.data = {
            "history": {},
            "mode": "focus",
            "running": False,
            "salary": dict(DEFAULT_SALARY),
            "settings": dict(DEFAULT_SETTINGS),
        }
        self._dirty = False
        self._last_save = 0.0

    def load(self):
        try:
            if not DATA_FILE.exists():
                return
            raw = json.loads(DATA_FILE.read_text("utf-8"))
            if not isinstance(raw, dict):
                return
            hist = raw.get("history")
            if isinstance(hist, dict):
                clean = {}
                for k, v in hist.items():
                    if isinstance(v, dict):
                        clean[str(k)] = {
                            "focus": max(0, int(v.get("focus", 0) or 0)),
                            "slack": max(0, int(v.get("slack", 0) or 0)),
                        }
                self.data["history"] = clean
            if raw.get("mode") in ("focus", "slack"):
                self.data["mode"] = raw["mode"]
            sal = raw.get("salary")
            if isinstance(sal, dict):
                for k, default in DEFAULT_SALARY.items():
                    if k in sal:
                        self.data["salary"][k] = sal[k]
            st = raw.get("settings")
            if isinstance(st, dict) and "keepAlive" in st:
                self.data["settings"]["keepAlive"] = bool(st["keepAlive"])
        except Exception as exc:
            print("[moyu] 读取数据失败：", exc)

    def save(self):
        with self.lock:
            try:
                DATA_DIR.mkdir(parents=True, exist_ok=True)
                tmp = DATA_FILE.with_suffix(".tmp")
                tmp.write_text(json.dumps(self.data, ensure_ascii=False, indent=2), "utf-8")
                os.replace(tmp, DATA_FILE)
                self._dirty = False
                self._last_save = time.time()
            except Exception as exc:
                print("[moyu] 保存失败：", exc)

    def add_seconds(self, n):
        if n <= 0:
            return
        with self.lock:
            key = today_key()
            day = self.data["history"].setdefault(key, {"focus": 0, "slack": 0})
            field = "focus" if self.data["mode"] == "focus" else "slack"
            day[field] = int(day.get(field, 0)) + int(n)
            self._dirty = True

    def start_clock(self):
        threading.Thread(target=self._clock, daemon=True).start()

    def _clock(self):
        last = time.time()
        acc = 0.0
        while True:
            time.sleep(0.2)
            now = time.time()
            delta = now - last
            last = now
            if self.data.get("running"):
                acc += delta
                if acc >= 1.0:
                    whole = int(acc)
                    acc -= whole
                    self.add_seconds(whole)
            else:
                acc = 0.0
            if self._dirty and now - self._last_save > 5:
                self.save()

    # -- 操作
    def toggle(self):
        with self.lock:
            self.data["running"] = not self.data["running"]
        self.save()
        return self.snapshot()

    def switch_mode(self):
        with self.lock:
            self.data["mode"] = "slack" if self.data["mode"] == "focus" else "focus"
        self.save()
        return self.snapshot()

    def reset_today(self):
        with self.lock:
            self.data["history"][today_key()] = {"focus": 0, "slack": 0}
        self.save()
        return self.snapshot()

    def save_salary(self, cfg):
        if isinstance(cfg, dict):
            with self.lock:
                sal = self.data["salary"]
                for k in ("salary", "mode", "start", "end", "lunch", "payday"):
                    if k in cfg:
                        sal[k] = cfg[k]
            self.save()
        return self.snapshot()

    def save_settings(self, cfg):
        if isinstance(cfg, dict) and "keepAlive" in cfg:
            with self.lock:
                self.data["settings"]["keepAlive"] = bool(cfg["keepAlive"])
            self.save()
        return self.snapshot()

    def purge(self):
        """清空今日记录与工资设置，并把本地数据文件删掉。"""
        with self.lock:
            self.data["history"] = {}
            self.data["mode"] = "focus"
            self.data["running"] = False
            self.data["salary"] = dict(DEFAULT_SALARY)
            self._dirty = False
        for path in (DATA_FILE, DATA_FILE.with_suffix(".tmp")):
            try:
                if path.exists():
                    path.unlink()
            except Exception as exc:
                log("purge 删除失败 %s: %r" % (path, exc))
        return self.snapshot()

    def snapshot(self):
        with self.lock:
            return {
                "todayKey": today_key(),
                "mode": self.data["mode"],
                "running": bool(self.data["running"]),
                "history": {k: {"focus": v.get("focus", 0), "slack": v.get("slack", 0)}
                            for k, v in self.data["history"].items()},
                "salary": dict(self.data["salary"]),
                "settings": dict(self.data["settings"]),
                "dataPath": str(DATA_FILE),
            }


# ---------------------------------------------------------------- HTTP
_ASSETS = {}

MANIFEST = {
    "name": "摸鱼计时器",
    "short_name": "摸鱼计时器",
    "description": "专注 / 摸鱼双模式计时，附带按真实时间结算的工资条",
    "start_url": "/",
    "scope": "/",
    "display": "standalone",
    "background_color": "#f4f5f3",
    "theme_color": "#0c7856",
    "icons": [
        {"src": "/icon-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any"},
        {"src": "/icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any"},
    ],
}


def asset_bytes(kind):
    """图标字节按需生成并缓存，避免每次打开窗口都重画。"""
    if kind not in _ASSETS:
        if kind == "ico":
            _ASSETS[kind] = icon_mark.ico_bytes()
        elif kind == "192":
            _ASSETS[kind] = icon_mark.png_bytes(192)
        else:
            _ASSETS[kind] = icon_mark.png_bytes(512)
    return _ASSETS[kind]


class Handler(BaseHTTPRequestHandler):
    store = None
    server_version = "MoyuTimer"
    def log_message(self, *args):
        pass

    def _send(self, body, ctype):
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            self.wfile.write(body)
        except Exception:
            pass

    def _json(self, obj):
        self._send(json.dumps(obj, ensure_ascii=False).encode("utf-8"),
                   "application/json; charset=utf-8")

    def do_GET(self):
        path = self.path.split("?")[0]
        if path in ("/", "/index.html"):
            try:
                self._send(Path(resource_path("ui", "index.html")).read_bytes(),
                           "text/html; charset=utf-8")
            except Exception as exc:
                self._send(("读取界面失败: %s" % exc).encode("utf-8"),
                           "text/plain; charset=utf-8")
        elif path in ("/favicon.ico", "/icon.ico"):
            self._send(asset_bytes("ico"), "image/x-icon")
        elif path in ("/icon-192.png", "/apple-touch-icon.png",
                      "/apple-touch-icon-precomposed.png"):
            self._send(asset_bytes("192"), "image/png")
        elif path == "/icon-512.png":
            self._send(asset_bytes("512"), "image/png")
        elif path in ("/manifest.webmanifest", "/manifest.json"):
            self._send(json.dumps(MANIFEST, ensure_ascii=False).encode("utf-8"),
                       "application/manifest+json; charset=utf-8")
        elif path.startswith("/api/state"):
            self._json(self.store.snapshot())
        else:
            self._send(b"not found", "text/plain; charset=utf-8")

    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        try:
            payload = json.loads(self.rfile.read(length) or b"{}") if length else {}
        except Exception:
            payload = {}

        path = self.path.split("?")[0]
        try:
            if path == "/api/toggle":
                self._json(self.store.toggle())
            elif path == "/api/switch":
                self._json(self.store.switch_mode())
            elif path == "/api/reset":
                self._json(self.store.reset_today())
            elif path == "/api/salary":
                self._json(self.store.save_salary(payload))
            elif path == "/api/settings":
                self._json(self.store.save_settings(payload))
            elif path == "/api/purge":
                self._json(self.store.purge())
            elif path == "/api/hello":
                cancel_pending_quit()
                self._json({"ok": True})
            elif path == "/api/closing":
                CLOSE_STATE["at"] = time.time()
                schedule_quit(self.store)
                self._json({"ok": True})
            elif path == "/api/open-dir":
                DATA_DIR.mkdir(parents=True, exist_ok=True)
                os.startfile(str(DATA_DIR))
                self._json({"ok": True})
            elif path == "/api/show":
                self._json({"ok": True})
                threading.Timer(0.1, open_window).start()
            elif path == "/api/quit":
                self._json({"ok": True})
                threading.Timer(0.3, shutdown_all).start()
            else:
                self._json({"ok": False})
        except Exception as exc:
            self._json({"ok": False, "error": str(exc)})


# ---------------------------------------------------------------- 窗口
def find_browser():
    candidates = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    ]
    for path in candidates:
        if os.path.exists(path):
            return path
    return None


def app_url():
    return "http://127.0.0.1:%d/" % PORT


def focus_existing():
    """已经有窗口就把它提到前台，不再开第二个（否则任务栏会叠层）。"""
    wins = find_app_windows()
    if not wins:
        return False
    hwnd = wins[0]
    try:
        user32 = ctypes.windll.user32
        user32.GetWindowThreadProcessId.restype = wintypes.DWORD
        user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
        if user32.IsIconic(hwnd):
            user32.ShowWindow(hwnd, 9)          # SW_RESTORE
        # 跨进程前台激活：先把输入队列挂到目标线程上
        cur = ctypes.windll.kernel32.GetCurrentThreadId()
        pid = wintypes.DWORD()
        target = user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        user32.AttachThreadInput(cur, target, True)
        user32.SetForegroundWindow(hwnd)
        user32.BringWindowToTop(hwnd)
        user32.AttachThreadInput(cur, target, False)
    except Exception as exc:
        log("focus failed: %r" % (exc,))
    return True


def open_window():
    win = WEBVIEW.get("win")
    if win is not None:
        try:
            win.show()
            win.restore()
        except Exception as exc:
            log("webview show 失败: %r" % (exc,))
        return
    if focus_existing():
        log("open_window: 已有窗口，直接提到前台")
        return
    url = app_url()
    exe = find_browser()
    log("open_window url=%s browser=%s" % (url, exe))
    if not exe:
        webbrowser.open(url)
        return
    try:
        PROFILE_DIR.mkdir(parents=True, exist_ok=True)
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        proc = subprocess.Popen(
            [
                exe,
                "--app=" + url,
                "--user-data-dir=" + str(PROFILE_DIR),
                "--no-first-run",
                "--no-default-browser-check",
                "--window-size=900,620",
                "--disable-features=CalculateNativeWinOcclusion",
                "--disable-backgrounding-occluded-windows",
                # 关掉最后一个窗口就退出浏览器，不在后台留一个 chrome 进程吃内存
                "--disable-background-mode",
            ],
            creationflags=flags,
        )
        log("spawned pid=%s" % proc.pid)
    except Exception as exc:
        log("spawn failed: %r" % (exc,))
        webbrowser.open(url)


def find_app_windows():
    """找出标题等于 APP_NAME 的可见顶层窗口。"""
    try:
        user32 = ctypes.windll.user32
        found = []

        @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        def enum_proc(hwnd, lparam):
            length = user32.GetWindowTextLengthW(hwnd)
            if length:
                buf = ctypes.create_unicode_buffer(length + 1)
                user32.GetWindowTextW(hwnd, buf, length + 1)
                if buf.value.strip() == APP_NAME and user32.IsWindowVisible(hwnd):
                    found.append(hwnd)
            return True

        user32.EnumWindows(enum_proc, 0)
        return found
    except Exception:
        return []


def close_windows():
    """只关我们自己标题的窗口，不动用户其它的浏览器窗口。"""
    try:
        user32 = ctypes.windll.user32
        for hwnd in find_app_windows():
            user32.PostMessageW(hwnd, WM_CLOSE, 0, 0)
    except Exception:
        pass


def window_watch(store):
    """盯着窗口：该退就退；被外部干掉就开回来。"""
    time.sleep(6)
    seen = bool(find_app_windows())
    misses = 0
    handled = False          # 这次「窗口没了」已经处理过，别反复处理
    while True:
        time.sleep(2)
        if find_app_windows():
            misses = 0
            seen = True
            handled = False
            continue
        if not seen:
            continue         # 还没等到窗口第一次出现
        misses += 1
        if misses < 3 or handled:
            continue         # 瞬断，或者这轮已经处理过了
        handled = True

        if not store.data["settings"].get("keepAlive", True):
            log("窗口消失且 keepAlive=false -> 退出")
            shutdown_all()
            return

        quiet = time.time() - CLOSE_STATE["at"]
        if quiet < 30:
            log("窗口已关（%.0fs 前收到关闭上报）-> 留在托盘" % quiet)
            continue
        if time.time() - REOPEN_STATE["at"] < 180:
            log("窗口又没了，3 分钟内重开过 -> 不再重开")
            continue
        log("窗口自己消失（%.0fs 内没有关闭上报）-> 重新打开" % quiet)
        REOPEN_STATE["at"] = time.time()
        open_window()


# ---------------------------------------------------------------- 托盘
def make_icon_image(size=64):
    """托盘图标与 exe / 任务栏图标同源，见 icon_mark。"""
    return icon_mark.tray_image(size)


TRAY = {"icon": None}


def fmt_short(v):
    if v >= 3600:
        return "%dh%02dm" % (v // 3600, v % 3600 // 60)
    return "%dm" % (v // 60)


def update_tip(store):
    icon = TRAY.get("icon")
    if not icon:
        return
    try:
        rec = store.snapshot()["history"].get(today_key(), {"focus": 0, "slack": 0})
        icon.title = "%s · 专注 %s / 摸鱼 %s" % (
            APP_NAME, fmt_short(rec.get("focus", 0)), fmt_short(rec.get("slack", 0)))
    except Exception:
        pass


def build_tray(store):
    def on_open(icon, item):
        open_window()

    def on_toggle(icon, item):
        store.toggle()

    def on_switch(icon, item):
        store.switch_mode()

    def on_quit(icon, item):
        shutdown_all()

    menu = pystray.Menu(
        pystray.MenuItem("打开窗口", on_open, default=True),
        pystray.MenuItem("开始 / 暂停", on_toggle),
        pystray.MenuItem("切换 专注 / 摸鱼", on_switch),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("退出", on_quit),
    )
    return pystray.Icon("moyu_timer", make_icon_image(), APP_NAME, menu)


# ---------------------------------------------------------------- 生命周期
HTTPD = {"server": None}
PENDING = {"token": None}       # 挂着的退出任务，用 token 判断有没有被取消
CLOSE_STATE = {"at": 0.0}       # 最近一次「页面说我要关了」的时刻
REOPEN_STATE = {"at": 0.0}      # 最近一次自动把窗口开回来的时刻


def cancel_pending_quit():
    PENDING["token"] = None


def schedule_quit(store):
    """页面报告自己要关了。

    不能照做。pagehide 不只在关窗时触发：页面进 bfcache、被 Chrome 丢弃、
    系统休眠唤醒，都会走一遍。所以先等 4 秒（给刷新留缓冲），再确认窗口
    真的没了才退，窗口还在就当没这回事。
    """
    if store.data["settings"].get("keepAlive", True):
        return
    token = object()
    PENDING["token"] = token

    def worker():
        time.sleep(4.0)
        if PENDING.get("token") is not token:
            return
        for _ in range(3):              # 关窗动画有几百毫秒，多给几次机会
            if not find_app_windows():
                break
            time.sleep(1.0)
        if PENDING.get("token") is not token:
            return
        if find_app_windows():
            log("收到关闭上报，但窗口还在 -> 不退出")
            PENDING["token"] = None
            return
        log("窗口确已关闭 -> 退出")
        shutdown_all()

    threading.Thread(target=worker, daemon=True).start()


def shutdown_all():
    win = WEBVIEW.get("win")
    if win is not None:
        try:
            win.destroy()
        except Exception:
            pass
    else:
        close_windows()
    try:
        if TRAY.get("icon"):
            TRAY["icon"].stop()
    except Exception:
        pass
    try:
        if HTTPD.get("server"):
            HTTPD["server"].shutdown()
    except Exception:
        pass
    time.sleep(0.2)
    os._exit(0)


def run_webview(store):
    """用系统自带的 WebView2 开窗口。

    窗口归本进程所有：不会因为有浏览器进程被关掉而消失，任务栏图标也直接是 exe 的。
    必须在主线程调用，它会一直阻塞到窗口被销毁。
    """
    # 用 importlib 而不是 import 语句：避免 PyInstaller 把 webview / pythonnet
    # 一并打进默认的浏览器版 exe（那会让体积从 17MB 涨到 20MB 以上）。
    import importlib
    webview = importlib.import_module("webview")

    os.environ.setdefault(
        "WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS",
        "--disable-features=CalculateNativeWinOcclusion"
        " --disable-backgrounding-occluded-windows"
        " --disable-background-timer-throttling",
    )
    win = webview.create_window(
        APP_NAME, app_url(), width=900, height=620,
        background_color="#f4f5f3", text_select=True,
    )
    WEBVIEW["win"] = win

    def on_closing():
        CLOSE_STATE["at"] = time.time()
        if store.data["settings"].get("keepAlive", True):
            log("窗口关闭 -> 收进托盘（webview 模式）")
            try:
                win.hide()
            except Exception:
                pass
            return False          # 取消这次关闭
        log("窗口关闭且 keepAlive=false -> 退出（webview 模式）")
        threading.Thread(target=shutdown_all, daemon=True).start()
        return True

    win.events.closing += on_closing
    log("webview 模式启动 %s" % app_url())
    try:
        webview.start(gui="edgechromium", debug=False)
    finally:
        WEBVIEW["win"] = None
        log("webview 主循环结束")


class Server(ThreadingHTTPServer):
    # Windows 下 SO_REUSEADDR 会允许两个进程绑同一端口，必须关掉
    allow_reuse_address = False


def already_running():
    """端口上已经有我们的服务在跑？（Windows 的 SO_REUSEADDR 允许多次绑定，不能只看 bind 是否报错）"""
    try:
        with socket.create_connection(("127.0.0.1", PORT), timeout=0.6) as conn:
            conn.sendall(b"GET /api/state HTTP/1.0\r\nHost: 127.0.0.1\r\n\r\n")
            return b"todayKey" in conn.recv(512)
    except OSError:
        return False


def request_show():
    """请已经在跑的实例把窗口叫出来（比再拉一个浏览器进程更稳）。"""
    try:
        req = urllib.request.Request(
            app_url() + "api/show", data=b"{}", method="POST",
            headers={"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=3).read()
        return True
    except Exception as exc:
        log("request_show failed: %r" % (exc,))
        return False


def main():
    store = Store()
    store.load()
    store.start_clock()

    if already_running():
        log("already running -> ask running instance to show window")
        if not request_show():
            open_window()
        return

    Handler.store = store
    try:
        httpd = Server(("127.0.0.1", PORT), Handler)
    except OSError:
        open_window()
        return
    HTTPD["server"] = httpd
    threading.Thread(target=httpd.serve_forever, daemon=True).start()

    icon = build_tray(store)
    TRAY["icon"] = icon
    threading.Thread(target=icon.run, daemon=True).start()

    def tip_loop():
        while True:
            time.sleep(20)
            update_tip(store)

    threading.Thread(target=tip_loop, daemon=True).start()

    # 自动化测试时不弹窗
    if not os.environ.get("MOYU_NO_WINDOW"):
        if USE_WEBVIEW:
            try:
                run_webview(store)          # 阻塞到窗口销毁
            except Exception as exc:
                log("webview 起不来（%r），退回浏览器窗口" % (exc,))
                open_window()
                threading.Thread(target=window_watch, args=(store,), daemon=True).start()
        else:
            open_window()
            threading.Thread(target=window_watch, args=(store,), daemon=True).start()

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        shutdown_all()


if __name__ == "__main__":
    main()
