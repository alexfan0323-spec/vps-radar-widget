#!/usr/bin/env python3
"""Windows 10/11 原生暗黑磨砂 VPS 桌面小组件 + 系统托盘双形态监控（多语言开源版）。

特性：
- 内置简体中文 / English 双语支持，默认自动跟随系统语言（config.json 中可设 lang: auto/zh/en），托盘菜单可一键切换。
- 支持显示自定义名称 / 主机名 + VPS IP（自动适配服务端脱敏模式）。
- 按住卡片自由拖动并自动记住位置，点击右下角托盘显隐卡片。
"""

from __future__ import annotations

import json
import locale
import sys
import urllib.request
import webbrowser
from pathlib import Path

from PySide6.QtCore import QPoint, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QAction, QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMenu,
    QProgressBar,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

APP_DIR = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).parent
CONFIG_FILE = APP_DIR / "config.json"
POS_FILE = Path.home() / ".vps_radar_win_pos.json"

I18N = {
    "zh": {
        "title": "VPS 实时雷达",
        "loading": "加载中...",
        "fetch_fail": "● VPS 监控拉取失败",
        "check_cfg": "请检查 config.json",
        "updated": "更新于",
        "offline": "离线",
        "cpu": "处理器",
        "mem": "内存",
        "disk": "磁盘",
        "toggle_card": "显示 / 隐藏桌面卡片",
        "open_web": "打开实时监控看板",
        "refresh_now": "立即手动刷新",
        "switch_lang": "切换语言：English",
        "quit": "退出",
    },
    "en": {
        "title": "VPS Live Radar",
        "loading": "Loading...",
        "fetch_fail": "● Fetch Failed",
        "check_cfg": "Check config.json",
        "updated": "Updated",
        "offline": "Offline",
        "cpu": "CPU",
        "mem": "MEM",
        "disk": "DISK",
        "toggle_card": "Show / Hide Desktop Widget",
        "open_web": "Open Web Dashboard",
        "refresh_now": "Refresh Now",
        "switch_lang": "Language: 简体中文",
        "quit": "Quit",
    },
}


def load_app_config() -> dict:
    default_cfg = {
        "api_url": "https://monitor.example.com/api/nodes-status?token=YOUR_48_CHAR_TOKEN",
        "dashboard_url": "https://monitor.example.com",
        "refresh_seconds": 60,
        "lang": "auto",
    }
    if not CONFIG_FILE.exists():
        try:
            CONFIG_FILE.write_text(json.dumps(default_cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        except Exception:
            pass
        return default_cfg
    try:
        data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        default_cfg.update(data)
    except Exception:
        pass
    return default_cfg


def resolve_lang(cfg_lang: str) -> str:
    val = (cfg_lang or "auto").lower()
    if val in ("zh", "en"):
        return val
    sys_loc = (locale.getlocale()[0] or "").lower()
    return "zh" if ("zh" in sys_loc or "chinese" in sys_loc or not sys_loc) else "en"


CFG = load_app_config()
API_URL = CFG["api_url"]
DASHBOARD_URL = CFG["dashboard_url"]
REFRESH_MS = max(15, int(CFG.get("refresh_seconds", 60))) * 1000


class FetchThread(QThread):
    loaded = Signal(dict)
    failed = Signal(str)

    def run(self) -> None:
        try:
            req = urllib.request.Request(API_URL, headers={"User-Agent": "Win-VPS-Radar/1.2"})
            with urllib.request.urlopen(req, timeout=8) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            self.loaded.emit(data)
        except Exception as exc:
            self.failed.emit(str(exc))


def make_dot_icon(color_hex: str) -> QIcon:
    pix = QPixmap(32, 32)
    pix.fill(QColor(0, 0, 0, 0))
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setBrush(QColor(color_hex))
    p.setPen(Qt.PenStyle.NoPen)
    p.drawEllipse(6, 6, 20, 20)
    p.end()
    return QIcon(pix)


class VPSWidget(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self._drag_pos: QPoint | None = None
        self._worker: FetchThread | None = None
        self._last_data: dict | None = None
        self.lang = resolve_lang(CFG.get("lang", "auto"))

        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedWidth(408)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)

        self.card = QFrame()
        self.card.setObjectName("MainCard")
        self.card.setStyleSheet(
            """
            QFrame#MainCard {
                background-color: rgba(22, 22, 24, 218);
                border: 1px solid rgba(255, 255, 255, 42);
                border-radius: 18px;
            }
            QFrame#NodeCard {
                background-color: rgba(255, 255, 255, 16);
                border: 1px solid rgba(255, 255, 255, 24);
                border-radius: 12px;
            }
            QLabel { color: rgba(255, 255, 255, 232); font-family: "Microsoft YaHei UI", "Segoe UI"; }
            QProgressBar {
                background-color: rgba(255, 255, 255, 32);
                border: none;
                border-radius: 2px;
                height: 4px;
            }
            QProgressBar::chunk {
                background-color: rgba(255, 255, 255, 205);
                border-radius: 2px;
            }
            """
        )
        root.addWidget(self.card)

        self.main_layout = QVBoxLayout(self.card)
        self.main_layout.setContentsMargins(16, 14, 16, 14)
        self.main_layout.setSpacing(8)

        t = self.t()
        hdr = QHBoxLayout()
        self.title_lbl = QLabel(f"● {t['title']}")
        self.title_lbl.setStyleSheet("font-size: 13px; font-weight: 600;")
        self.time_lbl = QLabel(t["loading"])
        self.time_lbl.setStyleSheet("font-size: 11px; color: rgba(255,255,255,155);")
        hdr.addWidget(self.title_lbl)
        hdr.addStretch()
        hdr.addWidget(self.time_lbl)
        self.main_layout.addLayout(hdr)

        self.nodes_box = QVBoxLayout()
        self.nodes_box.setSpacing(8)
        self.main_layout.addLayout(self.nodes_box)

        self.tray = QSystemTrayIcon(make_dot_icon("#30d158"), self)
        self.tray_menu = QMenu()
        self.tray.setContextMenu(self.tray_menu)
        self.tray.activated.connect(self._on_tray_click)
        self.tray.show()

        self._restore_pos()
        self._build_tray_menu(None)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh_data)
        self.timer.start(REFRESH_MS)
        self.refresh_data()

    def t(self) -> dict[str, str]:
        return I18N[self.lang]

    def _switch_language(self) -> None:
        self.lang = "en" if self.lang == "zh" else "zh"
        CFG["lang"] = self.lang
        try:
            CONFIG_FILE.write_text(json.dumps(CFG, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        except Exception:
            pass
        if self._last_data:
            self._on_loaded(self._last_data)
        else:
            self._build_tray_menu(None)

    def _restore_pos(self) -> None:
        try:
            pos = json.loads(POS_FILE.read_text(encoding="utf-8"))
            self.move(int(pos["x"]), int(pos["y"]))
            return
        except Exception:
            pass
        screen = QApplication.primaryScreen().availableGeometry()
        self.move(screen.width() - 432, 40)

    def _save_pos(self) -> None:
        try:
            POS_FILE.write_text(json.dumps({"x": self.x(), "y": self.y()}), encoding="utf-8")
        except Exception:
            pass

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, event) -> None:
        if self._drag_pos is not None and bool(event.buttons() & Qt.MouseButton.LeftButton):
            self.move(event.globalPosition().toPoint() - self._drag_pos)

    def mouseReleaseEvent(self, event) -> None:
        if self._drag_pos is not None:
            self._drag_pos = None
            self._save_pos()

    def _on_tray_click(self, reason) -> None:
        if reason in (QSystemTrayIcon.ActivationReason.Trigger, QSystemTrayIcon.ActivationReason.DoubleClick):
            self.setVisible(not self.isVisible())

    def refresh_data(self) -> None:
        if self._worker and self._worker.isRunning():
            return
        self._worker = FetchThread()
        self._worker.loaded.connect(self._on_loaded)
        self._worker.failed.connect(self._on_failed)
        self._worker.start()

    def _clear_nodes(self) -> None:
        while self.nodes_box.count():
            item = self.nodes_box.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def _on_failed(self, _msg: str) -> None:
        t = self.t()
        self.title_lbl.setText(t["fetch_fail"])
        self.time_lbl.setText(t["check_cfg"])
        self.tray.setIcon(make_dot_icon("#ff453a"))

    def _on_loaded(self, data: dict) -> None:
        self._last_data = data
        t = self.t()
        online = data.get("online_count", 0)
        total = data.get("total_count", 0)
        all_ok = online == total
        dot = "#30d158" if all_ok else "#ff453a"
        self.tray.setIcon(make_dot_icon(dot))
        self.tray.setToolTip(f"{t['title']} ({online}/{total}) · {t['updated']} {data.get('updated_at', '')}")

        self.title_lbl.setText(f"<span style='color:{dot}'>●</span> {t['title']} ({online}/{total})")
        self.time_lbl.setText(f"{t['updated']} {data.get('updated_at', '')}")

        self._clear_nodes()
        for n in data.get("nodes", []):
            box = QFrame()
            box.setObjectName("NodeCard")
            lay = QVBoxLayout(box)
            lay.setContentsMargins(11, 8, 11, 8)
            lay.setSpacing(5)

            top = QHBoxLayout()
            ndot = "#e5e5ea" if n.get("online") else "#ff453a"
            name = n.get("label") or n.get("hostname") or n.get("alias") or "VPS"
            ip_str = n.get("ip") or ""
            ip_html = (
                f" <span style='color:rgba(255,255,255,135);font-size:10px;font-family:Consolas;'>{ip_str}</span>"
                if ip_str and ip_str != "-"
                else ""
            )
            name_l = QLabel(f"<span style='color:{ndot}'>●</span> {name}{ip_html}")
            name_l.setStyleSheet("font-size: 12px; font-weight: 600;")
            rtt_l = QLabel(f"{n.get('rtt_ms', 0)} ms" if n.get("online") else t["offline"])
            rtt_l.setStyleSheet("font-size: 11px; color: rgba(255,255,255,180);")
            top.addWidget(name_l)
            top.addStretch()
            top.addWidget(rtt_l)
            lay.addLayout(top)

            if n.get("online"):
                cores = n.get("cores", 1) or 1
                cpu_pct = min(100.0, ((n.get("load1", 0.0) or 0.0) / cores) * 100.0)
                mem_total = n.get("mem_total", 1024) or 1024
                mem_g = max(1, round(mem_total / 1024))
                mem_pct = min(100.0, (n.get("mem_used", 0) / mem_total) * 100.0)
                disk_t = (n.get("disk_text", "-/-").split("/") + ["-"])[1]
                disk_pct = n.get("disk_pct", 0)

                row = QHBoxLayout()
                row.setSpacing(10)
                for lbl, val in [
                    (f"{t['cpu']} {cores}C  {cpu_pct:.1f}%", int(max(4, cpu_pct))),
                    (f"{t['mem']} {mem_g}G  {mem_pct:.1f}%", int(max(4, mem_pct))),
                    (f"{t['disk']} {disk_t}  {disk_pct}%", int(max(4, disk_pct))),
                ]:
                    col = QVBoxLayout()
                    col.setSpacing(3)
                    tl = QLabel(lbl)
                    tl.setStyleSheet("font-size: 10px; color: rgba(255,255,255,195);")
                    bar = QProgressBar()
                    bar.setRange(0, 100)
                    bar.setValue(val)
                    bar.setTextVisible(False)
                    bar.setFixedHeight(4)
                    col.addWidget(tl)
                    col.addWidget(bar)
                    row.addLayout(col)
                lay.addLayout(row)

                has_net = ("net_rx_text" in n) or ("net_tx_text" in n)
                svcs = n.get("services", {})
                if has_net or svcs:
                    frow = QHBoxLayout()
                    if svcs:
                        s_txt = "   ".join(
                            f"<span style='color:{'#30d158' if ok else '#ff453a'}'>●</span> {k}"
                            for k, ok in svcs.items()
                        )
                        s_lbl = QLabel(s_txt)
                        s_lbl.setStyleSheet("font-size: 10px; color: rgba(255,255,255,215);")
                        frow.addWidget(s_lbl)
                    frow.addStretch()
                    if has_net:
                        net_lbl = QLabel(f"↓ {n.get('net_rx_text', '0 B/s')}   ↑ {n.get('net_tx_text', '0 B/s')}")
                        net_lbl.setStyleSheet("font-size: 10px; font-family: Consolas; color: rgba(255,255,255,175);")
                        frow.addWidget(net_lbl)
                    lay.addLayout(frow)

            self.nodes_box.addWidget(box)

        self.adjustSize()
        self._build_tray_menu(data)

    def _build_tray_menu(self, data: dict | None) -> None:
        t = self.t()
        self.tray_menu.clear()
        if data:
            nodes = data.get("nodes", [])
            for idx, n in enumerate(nodes):
                name = n.get("label") or n.get("hostname") or ""
                ip_str = n.get("ip") or ""
                ip_part = f" ({ip_str})" if ip_str and ip_str != "-" else ""
                st = f"{n.get('rtt_ms', 0)} ms" if n.get("online") else t["offline"]
                act = QAction(f"{'🟢' if n.get('online') else '🔴'} {name}{ip_part}  ·  {st}", self)
                act.setEnabled(False)
                self.tray_menu.addAction(act)
                if n.get("online"):
                    cores = n.get("cores", 1) or 1
                    cpu_pct = min(100.0, ((n.get("load1", 0.0) or 0.0) / cores) * 100.0)
                    mem_total = n.get("mem_total", 1024) or 1024
                    mem_g = max(1, round(mem_total / 1024))
                    mem_pct = min(100.0, (n.get("mem_used", 0) / mem_total) * 100.0)
                    disk_t = (n.get("disk_text", "-/-").split("/") + ["-"])[1]
                    disk_pct = n.get("disk_pct", 0)
                    m_line = f"    {t['cpu']} {cores}C {cpu_pct:.1f}%  ·  {t['mem']} {mem_g}G {mem_pct:.1f}%  ·  {t['disk']} {disk_t} {disk_pct}%"
                    m_act = QAction(m_line, self)
                    m_act.setEnabled(False)
                    self.tray_menu.addAction(m_act)
                if idx < len(nodes) - 1:
                    self.tray_menu.addSeparator()
            self.tray_menu.addSeparator()

        toggle_act = QAction(t["toggle_card"], self)
        toggle_act.triggered.connect(lambda: self.setVisible(not self.isVisible()))
        self.tray_menu.addAction(toggle_act)

        web_act = QAction(t["open_web"], self)
        web_act.triggered.connect(lambda: webbrowser.open(DASHBOARD_URL))
        self.tray_menu.addAction(web_act)

        ref_act = QAction(t["refresh_now"], self)
        ref_act.triggered.connect(self.refresh_data)
        self.tray_menu.addAction(ref_act)

        lang_act = QAction(t["switch_lang"], self)
        lang_act.triggered.connect(self._switch_language)
        self.tray_menu.addAction(lang_act)

        self.tray_menu.addSeparator()
        quit_act = QAction(t["quit"], self)
        quit_act.triggered.connect(QApplication.quit)
        self.tray_menu.addAction(quit_act)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    w = VPSWidget()
    w.show()
    sys.exit(app.exec())
