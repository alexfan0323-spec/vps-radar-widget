#!/usr/bin/env python3
# <xbar.title>VPS 实时雷达</xbar.title>
# <xbar.version>v1.2</xbar.version>
# <xbar.desc>macOS 顶部菜单栏零探针 VPS 监控（支持中英多语言、IP 展示与一键 SSH）</xbar.desc>
"""macOS 顶部菜单栏下拉监控（支持 auto/zh/en 多语言 + IP 展示 + 通用一键 SSH）。"""

import json
import locale
import os
import subprocess
from pathlib import Path

# 可设置为 "auto"（自动跟随系统语言）| "zh" | "en"
LANG = os.environ.get("VPS_RADAR_LANG", "auto").lower()

I18N = {
    "zh": {
        "title": "VPS 实时雷达",
        "updated": "更新于",
        "offline": "离线",
        "fetch_err": "拉取失败，请检查 fetch_vps.py 中的接口地址与密钥",
        "refresh": "立即手动刷新",
        "cpu": "处理器",
        "mem": "内存",
        "disk": "磁盘",
    },
    "en": {
        "title": "VPS Live Radar",
        "updated": "Updated",
        "offline": "Offline",
        "fetch_err": "Fetch failed. Check API URL & Token in fetch_vps.py",
        "refresh": "Refresh Now",
        "cpu": "CPU",
        "mem": "MEM",
        "disk": "DISK",
    },
}


def get_locale_dict() -> dict[str, str]:
    if LANG in I18N:
        return I18N[LANG]
    sys_lang = (os.environ.get("LANG") or locale.getlocale()[0] or "").lower()
    if not sys_lang:
        try:
            out = subprocess.check_output(
                ["defaults", "read", "-g", "AppleLocale"], text=True, stderr=subprocess.DEVNULL
            ).strip().lower()
            sys_lang = out
        except Exception:
            sys_lang = "zh"
    return I18N["zh"] if sys_lang.startswith("zh") else I18N["en"]


t = get_locale_dict()
FETCH_SCRIPT = Path.home() / "Library/Application Support/Übersicht/widgets/vps-monitor.widget/fetch_vps.py"

try:
    raw = subprocess.check_output(["/usr/bin/python3", str(FETCH_SCRIPT)], text=True, timeout=10)
    data = json.loads(raw)
except Exception:
    print("VPS ! | sfimage=exclamationmark.triangle sfcolor=#ff453a size=12")
    print("---")
    print(f"{t['fetch_err']} | color=#ff453a")
    print(f"{t['refresh']} | refresh=true sfimage=arrow.clockwise")
    raise SystemExit(0)

online, total = data.get("online_count", 0), data.get("total_count", 0)
print(f"{online}/{total} | sfimage=server.rack sfcolor={'#30d158' if online == total else '#ff453a'} size=12")
print("---")
print(f"{t['title']} ({online}/{total})  ·  {t['updated']} {data.get('updated_at', '--')} | size=12 color=#aeaeb2")
print("---")

nodes = data.get("nodes", [])
for idx, n in enumerate(nodes):
    name = n.get("label") or n.get("hostname") or n.get("alias") or "VPS"
    ip_str = n.get("ip") or ""
    ip_part = f"  ({ip_str})" if ip_str and ip_str != "-" else ""

    if not n.get("online"):
        print(f"✕ {name}{ip_part}  ·  {t['offline']} | color=#ff453a size=13")
        if idx < len(nodes) - 1:
            print("---")
        continue

    cores = n.get("cores", 1) or 1
    cpu = min(100.0, ((n.get("load1", 0) or 0) / cores) * 100.0)
    mem_g = max(1, round((n.get("mem_total", 1024) or 1024) / 1024))
    mem = min(100.0, (n.get("mem_used", 0) / max(1, n.get("mem_total", 1))) * 100.0)
    disk_t = (n.get("disk_text", "-/-").split("/") + ["-"])[1]
    svcs = n.get("services", {})
    all_svc_ok = all(svcs.values()) if svcs else True

    ssh_user = n.get("ssh_user", "root")
    ssh_port = str(n.get("ssh_port", 22))
    if ip_str and "*" not in ip_str and ip_str not in ("-", "127.0.0.1"):
        ssh_params = f"bash=/usr/bin/ssh param1=-p param2={ssh_port} param3={ssh_user}@{ip_str} terminal=true"
    else:
        ssh_params = f"bash=/usr/bin/ssh param1={n.get('alias', name)} terminal=true"

    print(f"● {name}{ip_part}   {n.get('rtt_ms', 0)} ms | color=#ffffff size=13 {ssh_params}")
    print(
        f"    {t['cpu']} {cores}C {cpu:.1f}%  ·  {t['mem']} {mem_g}G {mem:.1f}%  ·  {t['disk']} {disk_t} {n.get('disk_pct', 0)}% | font=Menlo size=11 color=#d1d1d6"
    )
    if "net_rx_text" in n or "net_tx_text" in n:
        print(
            f"    ↓ {n.get('net_rx_text', '0 B/s')}   ↑ {n.get('net_tx_text', '0 B/s')} | font=Menlo size=11 color=#64d2ff"
        )
    if svcs:
        svc_line = "  ".join(f"{'●' if ok else '✕'} {k}" for k, ok in svcs.items())
        print(f"    {svc_line} | size=11 color={'#30d158' if all_svc_ok else '#ff453a'}")
    if idx < len(nodes) - 1:
        print("---")

print("---")
print(f"{t['refresh']} | refresh=true sfimage=arrow.clockwise")
