#!/usr/bin/env python3
"""macOS Übersicht / SwiftBar 共用数据拉取脚本。"""

import os
import urllib.request

# 替换为你的中心聚合接口完整地址与 48 位随机 Token
URL = os.environ.get(
    "VPS_RADAR_API_URL",
    "https://monitor.example.com/api/nodes-status?token=YOUR_48_CHAR_TOKEN",
)

req = urllib.request.Request(URL, headers={"User-Agent": "MacOS-VPS-Radar/1.0"})
with urllib.request.urlopen(req, timeout=8) as resp:
    print(resp.read().decode("utf-8"))
