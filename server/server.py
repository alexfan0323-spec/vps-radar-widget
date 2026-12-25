"""VPS Radar 中心聚合服务（支持单机开箱即用 & 多机零探针只读扩展）。

特性：
- 节点名称支持自定义，留空自动回退到 VPS 系统主机名（hostname）。
- 自动展示 VPS 公网 IPv4，支持通过 nodes.json 一键开启录屏脱敏模式（mask_ip）。
- 仅在内存中缓存最近一次采集结果，避免前端高频请求打爆服务器。
"""

from __future__ import annotations

import asyncio
import hmac
import ipaddress
import json
import os
import socket
import subprocess
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse

BASE_DIR = Path(os.environ.get("VPS_RADAR_DIR", "/opt/vps-monitor"))
MONITOR_KEY = os.environ.get("VPS_RADAR_KEY", "/root/.ssh/id_ed25519_monitor")
TOKEN_FILE = BASE_DIR / ".monitor_token"
NODES_FILE = BASE_DIR / "nodes.json"
PROBE_SCRIPT = Path("/usr/local/bin/vps-readonly-probe.sh")
CST = timezone(timedelta(hours=8))

_PUBLIC_IP_CACHE: dict[str, Any] = {"ip": "", "fetched_at": 0.0}
_NET_PREV: dict[str, tuple[int, int, float]] = {}
_CACHE: dict[str, Any] = {
    "updated_at": "--:--:--",
    "online_count": 0,
    "total_count": 0,
    "mask_ip": False,
    "nodes": [],
}
scheduler = AsyncIOScheduler()


def load_config() -> dict[str, Any]:
    """读取 nodes.json 配置，缺失时回退到单机本机默认配置。"""
    default_cfg: dict[str, Any] = {
        "mask_ip": False,
        "refresh_interval_minutes": 2,
        "nodes": [
            {
                "alias": "local-main",
                "label": "",
                "host": "127.0.0.1",
                "port": 22,
                "ssh_user": "root",
                "display_ip": "",
                "local": True,
            }
        ],
    }
    if not NODES_FILE.exists():
        return default_cfg
    try:
        raw = json.loads(NODES_FILE.read_text(encoding="utf-8"))
        if isinstance(raw, list):
            return {"mask_ip": False, "refresh_interval_minutes": 2, "nodes": raw}
        if isinstance(raw, dict):
            return {
                "mask_ip": bool(raw.get("mask_ip", False)),
                "refresh_interval_minutes": max(1, int(raw.get("refresh_interval_minutes", 2))),
                "nodes": raw.get("nodes") or default_cfg["nodes"],
            }
    except Exception:
        pass
    return default_cfg


def detect_local_public_ip() -> str:
    """低频获取本机公网 IPv4（缓存 1 小时，避免每次巡检请求外网）。"""
    now = time.monotonic()
    if _PUBLIC_IP_CACHE["ip"] and (now - _PUBLIC_IP_CACHE["fetched_at"]) < 3600:
        return str(_PUBLIC_IP_CACHE["ip"])

    urls = [
        "https://api.ipify.org",
        "https://ipv4.icanhazip.com",
        "https://ifconfig.me/ip",
    ]
    for url in urls:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "VPS-Radar/1.0"})
            with urllib.request.urlopen(req, timeout=3) as resp:
                candidate = resp.read().decode("utf-8").strip()
                ipaddress.IPv4Address(candidate)
                _PUBLIC_IP_CACHE["ip"] = candidate
                _PUBLIC_IP_CACHE["fetched_at"] = now
                return candidate
        except Exception:
            continue

    # 兜底：返回缓存或本机出口网卡 IP
    if _PUBLIC_IP_CACHE["ip"]:
        return str(_PUBLIC_IP_CACHE["ip"])
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("1.1.1.1", 80))
            return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"


def format_ip(ip_str: str, mask_ip: bool) -> str:
    """按配置返回完整 IP 或脱敏 IP（例：203.0.113.45 -> 203.0.*.*）。"""
    ip_str = (ip_str or "").strip()
    if not ip_str:
        return "-"
    if not mask_ip:
        return ip_str
    parts = ip_str.split(".")
    if len(parts) == 4:
        return f"{parts[0]}.{parts[1]}.*.*"
    if ":" in ip_str:
        segs = ip_str.split(":")
        return ":".join(segs[:2]) + ":*:*"
    return "***"


def resolve_raw_ip(node: dict[str, Any]) -> str:
    """解析节点的原始展示 IP：display_ip > 非回环 host > 本机自动探测公网 IP。"""
    display_ip = str(node.get("display_ip") or "").strip()
    if display_ip:
        return display_ip
    host = str(node.get("host") or "").strip()
    if node.get("local") or host in ("", "127.0.0.1", "localhost", "::1"):
        return detect_local_public_ip()
    return host


def format_rate(bps: float) -> str:
    """将字节/秒格式化为易读速率（B/s、KB/s、MB/s）。"""
    if bps < 0:
        bps = 0.0
    if bps >= 1024 * 1024:
        return f"{bps / (1024 * 1024):.1f} MB/s"
    if bps >= 1024:
        return f"{bps / 1024:.1f} KB/s"
    return f"{int(bps)} B/s"


def parse_output(node: dict[str, Any], out: str, rtt_ms: int, mask_ip: bool) -> dict[str, Any]:
    load1, cores, mem_used, mem_total, disk_pct, disk_text = 0.0, 1, 0, 1, 0, "-"
    hostname = ""
    uptime_str = ""
    net_rx_total: int | None = None
    net_tx_total: int | None = None
    svcs: dict[str, bool] = {}

    for line in out.splitlines():
        line = line.strip()
        if line.startswith("HOSTNAME:"):
            hostname = line.split(":", 1)[1].strip()
        elif line.startswith("LOAD:"):
            try:
                load1 = float(line.split(":", 1)[1])
            except ValueError:
                load1 = 0.0
        elif line.startswith("CORES:"):
            try:
                cores = max(1, int(line.split(":", 1)[1]))
            except ValueError:
                cores = 1
        elif line.startswith("MEM:"):
            parts = line.split(":")
            if len(parts) >= 3:
                mem_used, mem_total = int(parts[1]), max(1, int(parts[2]))
        elif line.startswith("DISK:"):
            parts = line.split(":")
            if len(parts) >= 4:
                disk_text, disk_pct = f"{parts[1]}G/{parts[2]}G", int(parts[3])
        elif line.startswith("UP:"):
            uptime_str = line.split(":", 1)[1].strip()
        elif line.startswith("NET:"):
            parts = line.split(":")
            if len(parts) >= 3:
                try:
                    net_rx_total, net_tx_total = int(float(parts[1])), int(float(parts[2]))
                except ValueError:
                    pass
        elif line.startswith("SVC:"):
            parts = line.split(":")
            if len(parts) >= 3:
                svcs[parts[1]] = parts[2].strip() == "active"

    custom_label = str(node.get("label") or "").strip()
    final_label = custom_label or hostname or str(node.get("alias") or "VPS")
    alias_key = str(node.get("alias") or final_label)
    raw_ip = resolve_raw_ip(node)
    shown_ip = format_ip(raw_ip, mask_ip)

    # 通过前后两次采集差分计算精确实时上下行速率
    net_rx_bps = 0.0
    net_tx_bps = 0.0
    now_ts = time.monotonic()
    if net_rx_total is not None and net_tx_total is not None:
        prev = _NET_PREV.get(alias_key)
        if prev is not None:
            prev_rx, prev_tx, prev_ts = prev
            dt = now_ts - prev_ts
            if dt >= 0.5 and net_rx_total >= prev_rx and net_tx_total >= prev_tx:
                net_rx_bps = (net_rx_total - prev_rx) / dt
                net_tx_bps = (net_tx_total - prev_tx) / dt
        _NET_PREV[alias_key] = (net_rx_total, net_tx_total, now_ts)

    return {
        "alias": alias_key,
        "label": final_label,
        "hostname": hostname or final_label,
        "ip": shown_ip,
        "ssh_user": str(node.get("ssh_user") or "root"),
        "ssh_port": int(node.get("port") or 22),
        "online": True,
        "rtt_ms": rtt_ms,
        "uptime": uptime_str,
        "load1": round(load1, 2),
        "cores": cores,
        "cpu_pct": min(100, int((load1 / cores) * 100)),
        "mem_used": mem_used,
        "mem_total": mem_total,
        "mem_pct": min(100, int((mem_used / mem_total) * 100)),
        "disk_pct": disk_pct,
        "disk_text": disk_text,
        "net_rx_bps": round(net_rx_bps, 1),
        "net_tx_bps": round(net_tx_bps, 1),
        "net_rx_text": format_rate(net_rx_bps),
        "net_tx_text": format_rate(net_tx_bps),
        "services": svcs,
    }


def probe_node(node: dict[str, Any], mask_ip: bool) -> dict[str, Any]:
    t0 = time.monotonic()
    try:
        if node.get("local"):
            out = subprocess.check_output([str(PROBE_SCRIPT)], text=True, timeout=5)
        else:
            ssh_user = str(node.get("ssh_user") or "root")
            port = str(node.get("port") or 22)
            out = subprocess.check_output(
                [
                    "/usr/bin/ssh",
                    "-i",
                    MONITOR_KEY,
                    "-p",
                    port,
                    "-o",
                    "BatchMode=yes",
                    "-o",
                    "StrictHostKeyChecking=accept-new",
                    "-o",
                    "ConnectTimeout=5",
                    f"{ssh_user}@{node['host']}",
                    "probe",
                ],
                stderr=subprocess.DEVNULL,
                text=True,
                timeout=8,
            )
        rtt_ms = max(1, int((time.monotonic() - t0) * 1000))
        return parse_output(node, out, rtt_ms, mask_ip)
    except Exception:
        fallback_label = str(node.get("label") or "").strip() or str(node.get("alias") or node.get("host") or "VPS")
        raw_ip = resolve_raw_ip(node)
        return {
            "alias": str(node.get("alias") or fallback_label),
            "label": fallback_label,
            "hostname": fallback_label,
            "ip": format_ip(raw_ip, mask_ip),
            "ssh_user": str(node.get("ssh_user") or "root"),
            "ssh_port": int(node.get("port") or 22),
            "online": False,
            "rtt_ms": 0,
            "uptime": "",
            "load1": 0.0,
            "cores": 1,
            "cpu_pct": 0,
            "mem_used": 0,
            "mem_total": 1,
            "mem_pct": 0,
            "disk_pct": 0,
            "disk_text": "-",
            "net_rx_bps": 0.0,
            "net_tx_bps": 0.0,
            "net_rx_text": "0 B/s",
            "net_tx_text": "0 B/s",
            "services": {},
        }


def refresh_all() -> dict[str, Any]:
    global _CACHE
    cfg = load_config()
    nodes = cfg["nodes"]
    mask_ip = cfg["mask_ip"]
    max_workers = max(1, min(16, len(nodes)))
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        results = list(pool.map(lambda n: probe_node(n, mask_ip), nodes))
    _CACHE = {
        "updated_at": datetime.now(CST).strftime("%H:%M:%S"),
        "online_count": sum(1 for r in results if r["online"]),
        "total_count": len(results),
        "mask_ip": mask_ip,
        "nodes": results,
    }
    return _CACHE


async def _warmup_refresh():
    await asyncio.to_thread(refresh_all)
    await asyncio.sleep(5)
    await asyncio.to_thread(refresh_all)


@asynccontextmanager
async def lifespan(_: FastAPI):
    cfg = load_config()
    asyncio.create_task(_warmup_refresh())
    scheduler.add_job(
        refresh_all,
        "interval",
        minutes=cfg["refresh_interval_minutes"],
        replace_existing=True,
    )
    scheduler.start()
    try:
        yield
    finally:
        scheduler.shutdown(wait=False)


app = FastAPI(title="VPS Radar API", lifespan=lifespan)


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/api/nodes-status")
async def nodes_status(token: str = ""):
    expected = TOKEN_FILE.read_text(encoding="utf-8").strip() if TOKEN_FILE.exists() else ""
    if not expected or not hmac.compare_digest(token, expected):
        raise HTTPException(status_code=404, detail="Not Found")
    return JSONResponse(_CACHE if _CACHE["nodes"] else refresh_all())
