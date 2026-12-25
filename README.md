# VPS Radar Widget — 全平台零探针原生高颜值 VPS 监控组件

[English](./README_EN.md) | 简体中文

> **单台 VPS 一行命令 1 分钟开箱即用，多台 VPS 10 秒零探针安全扩展！**
> 支持 **macOS（桌面磨砂小组件 + 顶栏一键 SSH）**、**Windows 10/11（桌面悬浮卡片 + 任务栏托盘）**，以及 **iOS（Scriptable 现行版，原生 App Store 版本敬请期待）**。

---

## 核心亮点

- **真正零探针（Agentless）**：被监控服务器**不装任何第三方 Agent / Python / Docker**，仅通过 SSH `restrict,command="..."` 物理锁死为单条只读脚本，密钥泄露也无法登录 Shell。
- **单台极简 & 多台无缝扩展**：
  - 只有 **1 台 VPS**？跑一行脚本直接本机采集，**完全不用配 SSH 密钥**！
  - 以后买了第 2、3 台？输入 `vps-radar` 选 `[2]`，10 秒复制一行命令即可接入。
- **小白友好、依赖全自动检查安装**：自动识别 Debian / Ubuntu / CentOS / Rocky / Alma / Alpine 及 `amd64 / arm64` 架构，全自动补齐依赖、注册开机自启与 `vps-radar` 交互式管理菜单。
- **实时上下行网速 + 智能主机名 & IP 隐私脱敏**：
  - 零耗时读取 `/proc/net/dev`，差分计算每台 VPS 的**实时下行（↓）与上行（↑）网速**；
  - 节点名称支持自定义，**留空自动回退到 VPS 真实主机名（`hostname`）**；
  - 自动展示公网 IPv4，支持在管理菜单一键切换 **录屏脱敏模式（`203.0.*.*`）**。
- **全平台全汉化 + 多语言自适应**：macOS、Windows、iOS 小组件全部内置中英双语，默认自动跟随系统语言（中文系统 100% 全中文，英文系统自动切全英文），也支持手动切换。
- **隐藏源站 IP**：原生配合 Cloudflare Tunnel 免费暴露 HTTPS 接口 + 48 位随机 Token 校验。

---

## 快速开始（单台 VPS：2 步完成）

### 第 1 步：在你的 VPS 上运行一键部署脚本

```bash
curl -fsSL https://raw.githubusercontent.com/alexfan0323-spec/VPS-/main/scripts/install-hub.sh | bash
```

按提示回车即可完成安装（支持自定义节点名或默认使用主机名、自动检测已装服务、选择是否开启 IP 脱敏）。

安装完成后，在终端随时输入：

```bash
vps-radar
```

即可打开中文交互式管理菜单：
- 选 **`[6]`** 一键安装并绑定 **Cloudflare Tunnel**（有域名自动 HTTPS，没域名也支持免域名临时链接立刻试玩）；
- 选 **`[7]`** 复制完整 API 地址与 Token；
- 选 **`[5]`** 随时切换完整 IP / 录屏脱敏模式。

### 第 2 步：安装电脑 / 手机端小组件

#### macOS & Windows 10/11（推荐：独立开源 App，零第三方依赖！）
- **小白最推荐（零依赖，双击即用）**：直接前往 [GitHub Releases](../../releases) 下载打包好的：
  - **macOS**：`VPS-Radar-macOS-arm64.dmg`（双击打开拖入「应用程序」即可运行，无 Dock 图标，原生毛玻璃桌面小组件 + 顶部全中文全览菜单栏，**无需安装 Homebrew / Übersicht / SwiftBar**！）
  - **Windows**：`VPS-Radar-Windows.exe`（单文件绿色免安装，**无需安装 Python 或任何运行库**，双击即可运行！）
- **图形化配置**：首次运行点顶部状态栏/托盘图标 → **接口与偏好设置**，粘贴你的 API 地址即可点亮，支持一键切换中英文、始终置顶、隐藏指定服务名。
- **macOS 本机自行打包**：运行 `bash clients/desktop/build_macos_app.sh` 即可一键生成 `VPS实时雷达.app`。
- **极客轻量脚本版（可选）**：仓库仍保留 `clients/macos/`（Übersicht + SwiftBar）和 `clients/windows/` 脚本源码供折腾党自定义。

#### iOS / iPadOS
- **原生 iOS App**：正在筹备上架 App Store，欢迎关注频道获取 TestFlight 与上架通知！
- **现行平替版（免费即用）**：在 App Store 安装免费软件 **Scriptable**，新建脚本粘贴 [`clients/ios/vps_radar_ios.js`](./clients/ios/vps_radar_ios.js)，填入 `API_URL` 后在主屏幕添加中号/大号小组件即可。

---

## 多台 VPS 扩展（每台 10 秒）

1. 在中心聚合 VPS 输入 `vps-radar`，选择 **`[2] 添加远程被监控 VPS`**；
2. 复制脚本自动生成的带公钥一键命令，到目标 VPS 粘贴运行（10 秒配好物理锁死只读探针）；
3. 回到中心机填入目标 IP 和名称（留空自动用对方主机名），脚本会自动验证连通性并重启生效。

---

## 视频教程与更多资源

- **视频教程频道（B 站 / YouTube）**：欢迎关注订阅，获取完整实操演示与 iOS 原生 App 上架进度
- **永久免费云服务器申请指南（Oracle / AWS / Azure）**：https://vpsrouter.dpdns.org/free-vps
- **高性价比 VPS 实时库存与监控看板**：https://vpsrouter.dpdns.org

---

## 开源协议

本项目基于 [MIT License](./LICENSE) 开源，欢迎 Star、Fork 与提交 PR！
