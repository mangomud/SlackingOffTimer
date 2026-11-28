# 摸鱼计时器 · Slacking Off Timer

> 一个常驻托盘的小工具：记录今天专注了多久、摸鱼了多久，再按真实上下班时间算出你今天赚了多少钱。

<p>
  <img alt="platform" src="https://img.shields.io/badge/platform-Windows%2010%2F11-0fa47a">
  <img alt="python" src="https://img.shields.io/badge/python-3.9%2B-0fa47a">
  <img alt="license" src="https://img.shields.io/badge/license-MIT-ef6a45">
</p>

![计时页](docs/screenshot-timer.png)

---

## 这是什么

一个给「上班 / 自习」用的桌面计时器。它把两件平时分开的事放到了一起：

- **你有多专注** —— 手动切换「专注 / 摸鱼」，环形表盘实时显示今天的占比；
- **你今天赚了多少** —— 按月薪、休息制度、上下班时间和午休时长，按真实时钟结算。

两者互不干扰：**工资只跟真实时间走，跟你在专注还是摸鱼无关**。计时器暂停了，工资照样在涨；你在摸鱼，钱也照发——但环形表盘会诚实地记下来。

不联网、不上传、不统计，所有数据只写在本机的一个 JSON 文件里。

---

## 功能

| 功能 | 说明 |
|---|---|
| **双模式计时** | 专注 / 摸鱼一键切换，环形表盘显示今日两者的真实占比，中间是当前模式的累计时长 |
| **真实工资条** | 月薪 + 双休 / 单休 / 大小周 + 上下班时间 + 午休时长，实时算出今日已赚、日薪进度、距离下班、本月进度与本月累计 |
| **最近 7 天** | 堆叠柱状图（绿=专注、橙=摸鱼），悬停看当天明细，一键复制战绩文案 |
| **上班鼓励器** | 按当前状态（专注 / 摸鱼 / 暂停 / 深夜）自动挑一句，也可以手动「换一句」 |
| **桌面常驻** | 关窗后可选继续在托盘计时；托盘里可以直接开始 / 暂停 / 切换模式 |
| **四个页签** | 计时 · 工资条 · 记录 · 设置，左侧图标栏切换 |
| **统一图标** | 任务栏 / 托盘 / exe / 页签共用一枚环形标，由 `icon_mark.py` 一处绘制，改一处全套跟着变 |

<table>
  <tr>
    <td align="center"><img src="docs/screenshot-salary.png" width="420"><br><sub>工资条：按真实上下班时间结算</sub></td>
    <td align="center"><img src="docs/screenshot-record.png" width="420"><br><sub>记录：最近 7 天的专注与摸鱼</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/screenshot-setting.png" width="420"><br><sub>设置：工资参数与应用行为</sub></td>
    <td align="center" valign="middle"><sub>关窗是否后台运行、删除本地数据，都在设置页</sub></td>
  </tr>
</table>

---

## 直接用

**方式一：自己打包**（需要 Python 3.9+）

```bash
pip install -r requirements.txt
python build.py
# 产物：dist/摸鱼计时器.exe，双击即可
```

**方式二：下现成的 exe**

[Releases](https://github.com/mangomud/SlackingOffTimer/releases) 里如果已经有 `摸鱼计时器.exe`，下载双击运行即可，会弹出一个独立的应用窗口（无地址栏）。

> 首次运行 Windows SmartScreen 可能拦一下，因为 exe 没有代码签名：点「更多信息」→「仍要运行」即可，之后不再提示。
> 仓库本身只放源码，不提交 17 MB 的二进制。

不需要安装 Python，也不会写注册表。想卸载就把 exe 和 `%APPDATA%\MoyuTimer` 删掉。

---

## 从源码跑

```bash
git clone https://github.com/mangomud/SlackingOffTimer.git
cd SlackingOffTimer

python -m venv .venv
.venv\Scripts\activate          # PowerShell / cmd
pip install -r requirements.txt

python app.py
```

只想看看界面？`ui/index.html` 可以直接用浏览器打开——这时它会退化成纯前端模式，数据存在浏览器 localStorage 里，随时可以关掉。

---

## 怎么用

**快捷键**（窗口内）

| 键 | 作用 |
|---|---|
| `空格` | 开始 / 暂停 |
| `S` | 切换 专注 ↔ 摸鱼 |

**设置项**

- **月薪**：不填就不显示金额，只做计时器用。
- **休息制度**：双休 / 单休 / 大小周。工作日按**当月真实日历**推算，大小周以 `2026-01-05`（周一，定为双休周）为锚点按周交替。
- **上班 / 下班时间**：默认 9:00–18:00，支持跨夜班（下班时间早于上班时间时按次日处理）。
- **午休时长**：默认 1 小时，固定从 12:00 起算，只扣与上班时段重叠的部分——13:30 上班的人不会被多扣。
- **关闭窗口后继续运行**：开启（默认）时关窗只是收进托盘，计时不停；关闭时关窗即退出程序。
- **删除本地数据**：清空今日记录与工资设置，并删掉磁盘上的 `data.json`（两步确认）。

---

## 数据与隐私

```
%APPDATA%\MoyuTimer\
├─ data.json      # 你的全部数据
└─ browser\       # 应用窗口专用的浏览器配置（独立，不碰你平时的浏览器）
```

`data.json` 结构：

```json
{
  "history": { "2026-11-28": { "focus": 5820, "slack": 1920 } },
  "mode": "focus",
  "running": false,
  "salary": { "salary": 12000, "mode": "double", "start": "09:00", "end": "18:00", "lunch": 1 },
  "settings": { "keepAlive": true }
}
```

- 只存秒数和设置，没有任何账号、设备信息；
- 不发网络请求（除了本机 `127.0.0.1`）；
- 设置页可以直接打开这个目录，也能一键删除。

---

## 实现方式

```
┌──────────────────────┐        HTTP + JSON        ┌─────────────────────┐
│  Python 进程（常驻）   │ ◀───────────────────────▶ │  Chrome --app 窗口   │
│  · 计时核心 / 工资计算 │     127.0.0.1:47821       │  · 只负责画界面      │
│  · 本地 HTTP 服务      │                            │  · 每秒拉一次状态    │
│  · pystray 托盘图标    │                            └─────────────────────┘
│  · data.json 落盘      │
└──────────────────────┘
```

几个关键取舍：

- **时间归 Python 管**。JS 只负责显示，所以关掉窗口、浏览器被回收都不会丢秒——窗口只是「显示器」。
- **不复用用户的浏览器配置**。用独立的 `--user-data-dir` 打开 `--app` 窗口，不共享书签、插件和登录态。
- **没走 Electron**。一个计时器不值得背 150 MB 的运行时；也没用内嵌 WebView——这台机器上那套桥接的返回值不稳定，改用 HTTP 后链路简单、可测、打包也小（约 17 MB 单文件）。
- **单实例**。固定端口做探测，重复双击只会把已有窗口叫回来，不会起第二个计时器。
- **关窗退出靠页面上报**。`pagehide` 时 `sendBeacon` 通知后端，后端延时 4 秒退出；期间若有新页面报到（刷新）就取消，所以 F5 不会误杀进程。窗口消失的轮询只作为浏览器被强杀时的兜底。
- **任务栏图标走 favicon**。窗口归 Chrome 所有，进程图标改不了它，所以后端把 `/favicon.ico`、`/icon-192.png`、`/manifest.webmanifest` 一起供出去，由页面 `<link rel="icon">` 指定。Chrome 拿到后会把它设成窗口图标，Windows 再据此画任务栏按钮——实测 `WM_GETICON` 返回的就是这枚环形标。图标只有一份来源 `icon_mark.py`，exe 的 ico、托盘、favicon 都从它渲染。
- **唤窗口不新开窗口**。`/api/show`、重复双击、托盘「打开」都先枚举同名窗口，有就 `SetForegroundWindow` 提上来，没有才启动 Chrome。否则任务栏会出现一堆叠起来的按钮。

**接口**（本地，仅监听 127.0.0.1）

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/state` | 取完整状态 |
| POST | `/api/toggle` | 开始 / 暂停 |
| POST | `/api/switch` | 切换专注 / 摸鱼 |
| POST | `/api/reset` | 重置今日 |
| POST | `/api/salary` | 保存工资设置 |
| POST | `/api/settings` | 保存应用设置（如 keepAlive） |
| POST | `/api/purge` | 清空数据并删除本地文件 |
| POST | `/api/show` · `/api/quit` | 打开窗口 / 退出 |

---

## 目录结构

```
SlackingOffTimer/
├─ app.py              # 后端：计时核心、HTTP 服务、托盘、窗口管理
├─ icon_mark.py        # 图标绘制：exe / 托盘 / 任务栏 / favicon 共用同一份
├─ ui/
│  └─ index.html       # 整个前端（HTML + CSS + 原生 JS，无构建步骤）
├─ build.py            # 生成图标 + PyInstaller 打包
├─ requirements.txt
└─ docs/               # README 用截图
```

`ui/index.html` 是个单文件应用：样式、逻辑、四个页面全在里面，改完刷新就生效，没有 npm、没有打包器。

---

## 打包

```bash
pip install -r requirements.txt
python build.py
# 产物：dist/摸鱼计时器.exe
```

`build.py` 会先把 `icon_mark.py` 画出的环形标存成多尺寸 `icon.ico`（16 / 24 / 32 / 48 / 64 / 128 / 256），再调 PyInstaller 打成单文件窗口程序（`--onefile --windowed`，前端通过 `--add-data` 内嵌）。

---

## 已知限制

- 只支持 **Windows**（托盘和窗口管理用了 Win32 API）；
- 应用窗口依赖本机已安装 **Chrome 或 Edge**（会自动查找，找不到则退回默认浏览器）；
- 没有代码签名，首次运行会被 SmartScreen 提示；
- 工作日只按「星期」推算，**不含法定节假日与调休**；
- 记录从第一次运行开始，不会补录历史。

---

## License

[MIT](LICENSE) © 2026 mangomud

随便用、随便改、随便商用，保留版权声明就行。
