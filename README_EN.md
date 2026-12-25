# VPS Radar Widget — Zero-Agent Native VPS Monitor for macOS, Windows & iOS

[简体中文](./README.md) | English

> A zero-agent, native-looking desktop & menu-bar VPS status widget for **macOS (native Cocoa vibrancy `.dmg`)**, **Windows 10/11 (standalone `.exe`)**, and **iOS (Scriptable edition; native App Store app coming soon)**.
> **1-minute single-VPS setup, 10-second zero-agent multi-VPS expansion.**

---

## Preview

<table>
  <tr>
    <td align="center" width="50%">
      <img src="./docs/images/macos-widget.png" alt="macOS Native Vibrancy Widget" width="380" />
      <br />
      <b>macOS Native Vibrancy Widget (.dmg)</b>
    </td>
    <td align="center" width="50%">
      <img src="./docs/images/windows-widget.png" alt="Windows 11 Desktop Widget" width="380" />
      <br />
      <b>Windows 11 Standalone Widget (.exe)</b>
    </td>
  </tr>
</table>

---

## Highlights

- **Zero-Dependency Desktop Apps**: Download `VPS-Radar-macOS-arm64.dmg` or `VPS-Radar-Windows.exe` from Releases—no Python, Homebrew, Übersicht, or SwiftBar required.
- **Truly Agentless**: No third-party agent, Python, or Docker on monitored servers. Remote nodes use SSH `restrict,command="..."` locked to a single read-only POSIX probe script.
- **Single-VPS Ready & 10-Second Multi-VPS Scaling**: Run one command for a single VPS (no SSH key setup needed), or add unlimited servers anytime via the `vps-radar` CLI menu.
- **Real-Time Network Speed, Auto Hostname & IP Masking**: Reads `/proc/net/dev` with zero latency overhead for live `↓ / ↑` network speeds, falls back to system `hostname`, and supports 1-click privacy IP masking (`203.0.*.*`).
- **Built-in Multi-Language (i18n)**: Automatic Chinese / English locale detection with 1-click runtime toggle.

---

## Quick Start (2 Steps)

### 1. Deploy Server Hub on Your VPS

```bash
curl -fsSL https://raw.githubusercontent.com/alexfan0323-spec/vps-radar-widget/main/scripts/install-hub.sh | bash
```

Run `vps-radar` anytime to open the interactive management menu:
- Press **`[6]`** to bind **Cloudflare Tunnel** (or launch a temporary no-domain HTTPS Quick Tunnel).
- Press **`[7]`** to copy your API URL & 48-char random token.
- Press **`[5]`** to toggle full IP / masked IP mode.

### 2. Install Desktop / Mobile Clients

- **macOS & Windows**: Download `VPS-Radar-macOS-arm64.dmg` or `VPS-Radar-Windows.exe` from [GitHub Releases](../../releases), open the app, click the menu-bar / tray icon → **API & Preferences**, and paste your API URL.
- **iOS**: Native App Store version is coming soon! Meanwhile, use the free **Scriptable** app with [`clients/ios/vps_radar_ios.js`](./clients/ios/vps_radar_ios.js).

---

## Links & Resources

- **YouTube Channel (AI白嫖实验室 / CloudPure Radar)**: https://www.youtube.com/@cloudpure_radar
- **Bilibili Channel**: https://space.bilibili.com/40243396
- **Free VPS Guide**: https://vpsrouter.dpdns.org/free-vps
- **VPS Live Stock & Radar**: https://vpsrouter.dpdns.org

## License

[MIT](./LICENSE)
