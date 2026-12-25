# VPS Radar Widget — 全平台零探针高颜值 VPS 桌面监控小组件

[English](./README_EN.md) | 简体中文

> **中文简介**：一款开源免费的零探针（Agentless）VPS 实时监控桌面与状态栏小组件。支持 **macOS（原生液态毛玻璃卡片 + 顶栏全览）**、**Windows 10/11（免安装单文件 `.exe`）** 以及 **iOS（Scriptable 现行版，原生 App Store 版本敬请期待）**。单台 VPS 一行命令 1 分钟开箱即用，多台 VPS 10 秒安全扩展。
>
> **English Summary**: A zero-agent, native-looking desktop & menu-bar VPS status widget for **macOS (`.dmg` with native Cocoa vibrancy)**, **Windows 10/11 (standalone `.exe`)**, and **iOS (Scriptable edition; native App Store app coming soon)**. 1-minute single-VPS setup, 10-second multi-VPS expansion via read-only SSH.

---

## 实机效果预览 / Preview

<table>
  <tr>
    <td align="center" width="50%">
      <img src="./docs/images/macos-widget.png" alt="macOS 原生液态毛玻璃桌面小组件" width="380" />
      <br />
      <b>macOS 原生液态毛玻璃卡片（独立 .dmg）</b>
    </td>
    <td align="center" width="50%">
      <img src="./docs/images/windows-widget.png" alt="Windows 11 桌面悬浮监控小组件" width="380" />
      <br />
      <b>Windows 11 桌面悬浮卡片（免安装 .exe）</b>
    </td>
  </tr>
</table>

---

## 核心亮点

- **零依赖开箱即用**：macOS 提供标准 `.dmg` 安装包（无需 Homebrew / Übersicht / SwiftBar），Windows 提供 36MB 绿色单文件 `.exe`（无需 Python），内置权威根证书，双击即用。
- **真正零探针（Agentless）**：被监控服务器**不装任何第三方 Agent / Python / Docker**，仅通过 SSH `restrict,command="..."` 物理锁死为单条只读脚本，密钥泄露也无法登录 Shell。
- **单台极简 & 多台无缝扩展**：
  - 只有 **1 台 VPS**？跑一行脚本直接本机采集，**完全不用配 SSH 密钥**；
  - 以后买了第 2、3 台？输入 `vps-radar` 选 `[2]`，10 秒复制一行命令即可接入。
- **全自动依赖检查安装**：自动识别 Debian / Ubuntu / CentOS / Rocky / Alma / Alpine 及 `amd64 / arm64` 架构，全自动补齐依赖、注册开机自启与 `vps-radar` 中文管理面板。
- **实时上下行网速 + 智能主机名 & IP 脱敏**：
  - 零耗时读取 `/proc/net/dev`，差分计算每台 VPS 的**实时下行（↓）与上行（↑）网速**；
  - 节点名称支持自定义，**留空自动回退到 VPS 真实主机名（`hostname`）**；
  - 自动展示公网 IPv4，支持一键切换 **录屏脱敏模式（`203.0.*.*`）**。
- **全平台中英多语言自适应**：自动跟随系统语言（`auto` / `zh` / `en`），顶部菜单栏/托盘支持一键实时切换中英文。

---

## 图文使用教程（仅需 2 步）

### 第 1 步：在你的 VPS 上运行一键部署脚本（1 分钟）

登录任意一台 Linux VPS（支持 Debian / Ubuntu / CentOS / Rocky / Alma / Alpine），执行：

```bash
curl -fsSL https://raw.githubusercontent.com/alexfan0323-spec/vps-radar-widget/main/scripts/install-hub.sh | bash
```

按提示回车即可完成安装（支持自定义节点名或留空默认使用主机名、自动检测系统服务、可选开启 IP 录屏脱敏）。

安装完成后，在终端随时输入 **`vps-radar`** 打开中文交互式管理面板：
1. 选 **`[6]`** 一键安装并绑定 **Cloudflare Tunnel**（有域名免费自动 HTTPS 且隐藏源站 IP；没域名也支持免域名临时 HTTPS 试玩链接）；
2. 选 **`[7]`** 复制你的完整 API 地址与 48 位随机 Token；
3. 选 **`[5]`** 随时切换完整 IP / 录屏脱敏模式（`203.0.*.*`）。

### 第 2 步：下载并打开电脑 / 手机端小组件

#### macOS & Windows 10/11（零依赖独立客户端）
直接前往本仓库右侧 **[Releases](../../releases)** 下载安装包：
- **macOS (Apple Silicon)**：下载 `VPS-Radar-macOS-arm64.dmg` → 双击打开，将 `VPS实时雷达.app` 拖入 `Applications` 即可运行。
  > 首次打开若 macOS 提示“无法验证开发者”，前往 **系统设置 → 隐私与安全性** 点击“仍要打开”即可。
- **Windows 10 / 11**：下载 `VPS-Radar-Windows.exe` → 绿色单文件，直接双击运行（不占任务栏，支持开机自启）。

**客户端配置（3 秒完成）**：
1. 点击 macOS 顶部菜单栏（或 Windows 右下角任务栏托盘）的**服务器状态图标**；
2. 选择 **接口与偏好设置...**；
3. 粘贴第 1 步复制的 API 完整地址，点击确定，桌面小组件立刻点亮！
4. 支持**按住卡片任意位置自由拖动**（自动记忆位置）、**双击卡片复位**、**始终置顶**、**隐藏指定服务名**以及**一键切换中英文**。

#### iOS / iPadOS
- **原生 iOS App**：正在筹备上架 App Store，敬请期待！
- **现行平替版（免费即用）**：在 App Store 安装免费软件 **Scriptable**，新建脚本粘贴 [`clients/ios/vps_radar_ios.js`](./clients/ios/vps_radar_ios.js)，填入 `API_URL` 后在主屏幕添加中号/大号小组件即可。

---

## 多台 VPS 扩展（每台 10 秒）

1. 在中心聚合 VPS 输入 `vps-radar`，选择 **`[2] 添加远程被监控 VPS`**；
2. 复制脚本自动生成的带公钥一行命令，到目标 VPS 粘贴执行（10 秒配好物理锁死只读探针）；
3. 回到中心机填入目标 IP 和名称（留空自动用对方主机名），脚本会自动验证连通性并重启生效。

---

## 视频教程与更多资源

- **YouTube 官方频道（AI白嫖实验室）**：[https://www.youtube.com/@cloudpure_radar](https://www.youtube.com/@cloudpure_radar)（欢迎订阅观看完整实操演示与 iOS 原生 App 上架进度）
- **B 站官方频道（AI白嫖实验室）**：[https://space.bilibili.com/40243396](https://space.bilibili.com/40243396)
- **永久免费云服务器申请指南（Oracle / AWS / Azure）**：https://vpsrouter.dpdns.org/free-vps
- **高性价比 VPS 实时库存与监控看板**：https://vpsrouter.dpdns.org

---

## 开源协议

本项目基于 [MIT License](./LICENSE) 开源，欢迎 Star、Fork 与提交 PR！
