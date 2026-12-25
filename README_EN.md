# VPS Radar Widget — Zero-Agent Native VPS Monitor for macOS, Windows & iOS

[简体中文](./README.md) | English

> **1-minute single-VPS setup, 10-second zero-agent multi-VPS expansion.**
> Native-looking dark glass widgets for **macOS** (Übersicht + SwiftBar with 1-click SSH), **Windows 10/11** (PySide6 floating card + system tray), and **iOS** (Scriptable edition available now; native App Store app coming soon).

---

## Highlights

- **Truly Agentless**: No third-party agent, Python, or Docker required on monitored servers. Remote nodes use SSH `restrict,command="..."` locked to a single read-only POSIX probe script.
- **Single-VPS Ready & Seamless Multi-VPS Scaling**:
  - Only **1 VPS**? Run one command—no SSH key setup needed.
  - Adding more servers later? Run `vps-radar` and pick `[2]` to onboard any Linux VPS in 10 seconds.
- **Auto Dependency Installer**: Supports Debian, Ubuntu, CentOS, Rocky, AlmaLinux, Fedora, and Alpine (`amd64` / `arm64`) with an interactive CLI menu (`vps-radar`).
- **Auto Hostname & IP Masking**:
  - Custom node labels with automatic fallback to system `hostname`.
  - Displays public IPv4 with a 1-click **privacy masking toggle (`203.0.*.*`)** for screenshots and screen recordings.
- **Built-in Multi-Language (i18n)**: All clients (macOS, Windows, iOS) support Chinese & English with automatic OS locale detection (`auto` / `zh` / `en`).
- **Zero Exposed Origin IP**: Designed for Cloudflare Tunnel HTTPS exposure + 48-char random token authentication.

---

## Quick Start (Single VPS in 2 Steps)

### 1. Deploy Server Hub on Your VPS

```bash
curl -fsSL https://raw.githubusercontent.com/alexfan0323-spec/VPS-/main/scripts/install-hub.sh | bash
```

After installation, run `vps-radar` anytime to open the management menu:
- Press **`[6]`** to bind **Cloudflare Tunnel** (or launch a temporary no-domain HTTPS Quick Tunnel).
- Press **`[7]`** to copy your API URL & Token.
- Press **`[5]`** to toggle full IP / masked IP mode.

### 2. Install Desktop / Mobile Clients

- **macOS & Windows (Recommended — Standalone App)**: Download `VPS-Radar-macOS-arm64.dmg` or `VPS-Radar-Windows.exe` from [GitHub Releases](../../releases). Zero dependencies—open and run, click the tray/menu-bar icon → **API & Preferences** to paste your API URL (built-in native vibrancy widget, full metrics dropdown, language toggle, always-on-top, and hidden-service filter).
- **iOS**: Native App Store version is coming soon! Meanwhile, use the free **Scriptable** app with [`clients/ios/vps_radar_ios.js`](./clients/ios/vps_radar_ios.js).

---

## Links & Community

- **Free VPS Guide**: https://vpsrouter.dpdns.org/free-vps
- **VPS Live Stock & Radar**: https://vpsrouter.dpdns.org

## License

[MIT](./LICENSE)
