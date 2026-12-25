#!/usr/bin/env python3
"""VPS 实时雷达 - 跨平台独立桌面小组件 + 状态栏监控 App（macOS & Windows 通用）。

特点：
- 零第三方容器依赖：macOS 无需安装 Übersicht / SwiftBar，Windows 无需安装 Python（可打包独立 .app / .exe）。
- 100% 全汉化 + 中英多语言自适应（auto / zh / en），支持在状态栏菜单中一键切换语言。
- 图形化设置弹窗：小白直接粘贴 API 地址即可生效，无需手改 JSON。
- 点击状态栏节点支持一键打开终端 SSH 登录（macOS 自动唤起 Terminal，Windows 自动唤起 PowerShell）。
"""

from __future__ import annotations

import ctypes
import ctypes.util
import json
import locale
import platform
import ssl
import subprocess
import sys
import urllib.request
import webbrowser
from pathlib import Path

try:
    import certifi
except ImportError:
    certifi = None

from PySide6.QtCore import QPoint, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QAction, QColor, QFont, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QProgressBar,
    QSpinBox,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

IS_MAC = platform.system() == "Darwin"
IS_WIN = platform.system() == "Windows"

CONFIG_DIR = Path.home() / ".config" / "vps-radar"
CONFIG_FILE = CONFIG_DIR / "config.json"
POS_FILE = CONFIG_DIR / "window_pos.json"

I18N = {
    "zh": {
        "app_name": "VPS 实时雷达",
        "loading": "加载中...",
        "need_cfg": "● 请先配置接口地址",
        "need_cfg_sub": "点击顶部图标 -> 接口设置",
        "fetch_fail": "● 监控拉取失败",
        "check_cfg": "请检查网络或接口配置",
        "updated": "更新于",
        "offline": "离线",
        "cpu": "处理器",
        "mem": "内存",
        "disk": "磁盘",
        "toggle_card": "显示 / 隐藏桌面卡片",
        "always_on_top": "桌面卡片始终置顶",
        "open_settings": "接口与偏好设置...",
        "open_web": "打开网页监控看板",
        "refresh_now": "立即手动刷新",
        "reset_pos": "复位卡片位置",
        "switch_lang": "切换语言：English",
        "quit": "退出 VPS 实时雷达",
        "dlg_title": "VPS 实时雷达 · 接口设置",
        "dlg_api": "接口完整地址 (含 Token)",
        "dlg_web": "监控看板网址 (可选)",
        "dlg_interval": "刷新间隔 (秒)",
        "dlg_hidden": "隐藏服务名 (逗号分隔)",
    },
    "en": {
        "app_name": "VPS Live Radar",
        "loading": "Loading...",
        "need_cfg": "● API Not Configured",
        "need_cfg_sub": "Click tray icon -> Settings",
        "fetch_fail": "● Fetch Failed",
        "check_cfg": "Check network or API URL",
        "updated": "Updated",
        "offline": "Offline",
        "cpu": "CPU",
        "mem": "MEM",
        "disk": "DISK",
        "toggle_card": "Show / Hide Desktop Widget",
        "always_on_top": "Keep Widget on Top",
        "open_settings": "API && Preferences...",
        "open_web": "Open Web Dashboard",
        "refresh_now": "Refresh Now",
        "reset_pos": "Reset Widget Position",
        "switch_lang": "Language: 简体中文",
        "quit": "Quit VPS Live Radar",
        "dlg_title": "VPS Live Radar · Settings",
        "dlg_api": "API URL (with Token)",
        "dlg_web": "Dashboard URL (Optional)",
        "dlg_interval": "Refresh Interval (sec)",
        "dlg_hidden": "Hidden Services (comma-sep)",
    },
}


def load_config() -> dict:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    default_cfg = {
        "api_url": "",
        "dashboard_url": "",
        "refresh_seconds": 60,
        "lang": "auto",
        "always_on_top": False,
        "hidden_services": [],
    }
    # 若与可执行文件同目录存在 config.json，首次启动自动导入
    app_dir = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).parent
    bundled_cfg = app_dir / "config.json"
    if not CONFIG_FILE.exists() and bundled_cfg.exists():
        try:
            CONFIG_FILE.write_text(bundled_cfg.read_text(encoding="utf-8"), encoding="utf-8")
        except Exception:
            pass

    if CONFIG_FILE.exists():
        try:
            loaded = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                default_cfg.update(loaded)
        except Exception:
            pass
    else:
        save_config(default_cfg)
    return default_cfg


def save_config(cfg: dict) -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    CONFIG_FILE.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def resolve_lang(cfg_lang: str) -> str:
    val = (cfg_lang or "auto").lower()
    if val in ("zh", "en"):
        return val
    if IS_MAC:
        for key in ("AppleLanguages", "AppleLocale"):
            try:
                out = subprocess.check_output(
                    ["defaults", "read", "-g", key], text=True, stderr=subprocess.DEVNULL
                ).lower()
                # 取 AppleLanguages 第一项或 AppleLocale 整体
                first_lang = ""
                for line in out.splitlines():
                    s = line.strip().strip('",() ')
                    if s:
                        first_lang = s
                        break
                if first_lang:
                    return "zh" if first_lang.startswith("zh") else "en"
            except Exception:
                continue
    if IS_WIN:
        try:
            lang_id = ctypes.windll.kernel32.GetUserDefaultUILanguage()
            # 0x04 为主语言 ID LANG_CHINESE（含简中 0x0804 / 繁中 0x0404 等）
            return "zh" if (lang_id & 0xFF) == 0x04 else "en"
        except Exception:
            pass
    sys_loc = (locale.getlocale()[0] or "").lower()
    if sys_loc in ("", "c", "posix"):
        return "zh"
    return "zh" if ("zh" in sys_loc or "chinese" in sys_loc) else "en"


def make_status_icon(online: int, total: int, ok: bool) -> QIcon:
    """绘制标准 22x22pt (@2x Retina) 服务器雷达状态图标（Windows 自动带深色底以适配浅色任务栏）。"""
    size = 22
    scale = 2
    pix = QPixmap(size * scale, size * scale)
    pix.setDevicePixelRatio(scale)
    pix.fill(QColor(0, 0, 0, 0))
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)

    # Windows 下增加深炭黑圆角底，确保在浅色/深色任务栏上都清晰锐利
    if IS_WIN:
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(28, 28, 32, 245))
        p.drawRoundedRect(0, 0, size, size, 5, 5)

    # 双层极简白色服务器机架轮廓（与系统顶栏/托盘图标同尺寸对齐）
    pen = p.pen()
    pen.setColor(QColor(255, 255, 255, 235))
    pen.setWidthF(1.5)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawRoundedRect(3, 4, 15, 5, 1.8, 1.8)
    p.drawRoundedRect(3, 12, 15, 5, 1.8, 1.8)

    # 机架左侧指示小点
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(255, 255, 255, 220))
    p.drawEllipse(6, 5, 2, 2)
    p.drawEllipse(6, 13, 2, 2)

    # 右下角高辨识度绿/红在线状态圆点（带深色描边防融合）
    p.setBrush(QColor(20, 20, 22, 235))
    p.drawEllipse(13, 12, 8, 8)
    p.setBrush(QColor("#30d158") if ok else QColor("#ff453a"))
    p.drawEllipse(14, 13, 6, 6)

    p.end()
    return QIcon(pix)


def enable_macos_vibrancy(widget: QWidget, corner_radius: float = 22.0) -> bool:
    """通过 ctypes 调用 Cocoa 原生 NSVisualEffectView，实现与 macOS 原生小组件一致的实时毛玻璃效果。"""
    if not IS_MAC:
        return False
    try:
        objc = ctypes.cdll.LoadLibrary(ctypes.util.find_library("objc") or "/usr/lib/libobjc.A.dylib")
        ctypes.cdll.LoadLibrary("/System/Library/Frameworks/AppKit.framework/AppKit")

        objc.objc_getClass.restype = ctypes.c_void_p
        objc.objc_getClass.argtypes = [ctypes.c_char_p]
        objc.sel_registerName.restype = ctypes.c_void_p
        objc.sel_registerName.argtypes = [ctypes.c_char_p]

        def msg(obj, sel_name: bytes, *args, restype=ctypes.c_void_p, argtypes=()):
            fn = ctypes.CFUNCTYPE(restype, ctypes.c_void_p, ctypes.c_void_p, *argtypes)(
                ("objc_msgSend", objc)
            )
            return fn(obj, objc.sel_registerName(sel_name), *args)

        class CGPoint(ctypes.Structure):
            _fields_ = [("x", ctypes.c_double), ("y", ctypes.c_double)]

        class CGSize(ctypes.Structure):
            _fields_ = [("width", ctypes.c_double), ("height", ctypes.c_double)]

        class CGRect(ctypes.Structure):
            _fields_ = [("origin", CGPoint), ("size", CGSize)]

        ns_view = int(widget.winId())
        if not ns_view:
            return False
        ns_window = msg(ns_view, b"window")
        if not ns_window:
            return False

        # 设置窗口透明、深色外观、圆角阴影
        msg(ns_window, b"setOpaque:", ctypes.c_bool(False), restype=None, argtypes=(ctypes.c_bool,))
        ns_color_cls = objc.objc_getClass(b"NSColor")
        clear_color = msg(ns_color_cls, b"clearColor")
        msg(ns_window, b"setBackgroundColor:", clear_color, restype=None, argtypes=(ctypes.c_void_p,))
        msg(ns_window, b"setHasShadow:", ctypes.c_bool(True), restype=None, argtypes=(ctypes.c_bool,))

        # 强制暗黑毛玻璃外观（NSAppearanceNameVibrantDark）
        ns_str_cls = objc.objc_getClass(b"NSString")
        ns_app_cls = objc.objc_getClass(b"NSAppearance")
        dark_name = msg(
            ns_str_cls, b"stringWithUTF8String:", b"NSAppearanceNameVibrantDark", argtypes=(ctypes.c_char_p,)
        )
        dark_appearance = msg(ns_app_cls, b"appearanceNamed:", dark_name, argtypes=(ctypes.c_void_p,))
        if dark_appearance:
            msg(ns_window, b"setAppearance:", dark_appearance, restype=None, argtypes=(ctypes.c_void_p,))

        content_view = msg(ns_window, b"contentView")
        if not content_view:
            return False
        superview = msg(content_view, b"superview")
        if not superview:
            return False

        # 创建 NSVisualEffectView 挂在 superview 中、位于 Qt contentView 正下方（绝不遮挡 Qt 绘制内容）
        frame = msg(content_view, b"frame", restype=CGRect)
        vev_cls = objc.objc_getClass(b"NSVisualEffectView")
        vev = msg(msg(vev_cls, b"alloc"), b"initWithFrame:", frame, argtypes=(CGRect,))
        # material: 13 = HUDWindow (深邃暗黑毛玻璃); blendingMode: 0 = BehindWindow; state: 1 = Active
        msg(vev, b"setMaterial:", ctypes.c_long(13), restype=None, argtypes=(ctypes.c_long,))
        msg(vev, b"setBlendingMode:", ctypes.c_long(0), restype=None, argtypes=(ctypes.c_long,))
        msg(vev, b"setState:", ctypes.c_long(1), restype=None, argtypes=(ctypes.c_long,))
        # 自动跟随窗口大小缩放 (NSViewWidthSizable | NSViewHeightSizable = 2 | 16 = 18)
        msg(vev, b"setAutoresizingMask:", ctypes.c_ulong(18), restype=None, argtypes=(ctypes.c_ulong,))
        msg(vev, b"setWantsLayer:", ctypes.c_bool(True), restype=None, argtypes=(ctypes.c_bool,))
        layer = msg(vev, b"layer")
        if layer:
            msg(layer, b"setCornerRadius:", ctypes.c_double(corner_radius), restype=None, argtypes=(ctypes.c_double,))
            msg(layer, b"setMasksToBounds:", ctypes.c_bool(True), restype=None, argtypes=(ctypes.c_bool,))

        # 插入到 superview 中且位于 contentView 之下（NSWindowBelow = -1）
        msg(
            superview,
            b"addSubview:positioned:relativeTo:",
            vev,
            ctypes.c_long(-1),
            content_view,
            restype=None,
            argtypes=(ctypes.c_void_p, ctypes.c_long, ctypes.c_void_p),
        )
        return True
    except Exception:
        return False


def format_rate_fallback(bps: float) -> str:
    if bps >= 1024 * 1024:
        return f"{bps / (1024 * 1024):.1f} MB/s"
    if bps >= 1024:
        return f"{bps / 1024:.1f} KB/s"
    return f"{int(max(0.0, bps))} B/s"


class FetchThread(QThread):
    loaded = Signal(dict)
    failed = Signal(str)

    def __init__(self, api_url: str) -> None:
        super().__init__()
        self.api_url = api_url

    def run(self) -> None:
        try:
            req = urllib.request.Request(self.api_url, headers={"User-Agent": "VPS-Radar-Desktop/1.3"})
            ctx = ssl.create_default_context(cafile=certifi.where()) if certifi else ssl.create_default_context()
            with urllib.request.urlopen(req, timeout=8, context=ctx) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            self.loaded.emit(data)
        except Exception as exc:
            self.failed.emit(str(exc))


class SettingsDialog(QDialog):
    def __init__(self, cfg: dict, t: dict[str, str], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(t["dlg_title"])
        self.setMinimumWidth(460)

        layout = QFormLayout(self)
        self.api_edit = QLineEdit(cfg.get("api_url", ""))
        self.api_edit.setPlaceholderText("https://monitor.example.com/api/nodes-status?token=...")
        self.web_edit = QLineEdit(cfg.get("dashboard_url", ""))
        self.web_edit.setPlaceholderText("https://monitor.example.com")

        self.interval_spin = QSpinBox()
        self.interval_spin.setRange(15, 600)
        self.interval_spin.setValue(int(cfg.get("refresh_seconds", 60)))

        self.hidden_edit = QLineEdit(",".join(cfg.get("hidden_services", [])))
        self.hidden_edit.setPlaceholderText("nginx,docker")

        layout.addRow(t["dlg_api"], self.api_edit)
        layout.addRow(t["dlg_web"], self.web_edit)
        layout.addRow(t["dlg_interval"], self.interval_spin)
        layout.addRow(t["dlg_hidden"], self.hidden_edit)

        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        layout.addRow(btns)

    def values(self) -> dict:
        hidden = [s.strip() for s in self.hidden_edit.text().split(",") if s.strip()]
        return {
            "api_url": self.api_edit.text().strip(),
            "dashboard_url": self.web_edit.text().strip(),
            "refresh_seconds": int(self.interval_spin.value()),
            "hidden_services": hidden,
        }


class VPSRadarWidget(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.cfg = load_config()
        self.lang = resolve_lang(self.cfg.get("lang", "auto"))
        self._drag_pos: QPoint | None = None
        self._worker: FetchThread | None = None
        self._last_data: dict | None = None

        self._apply_window_flags()
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        if IS_MAC:
            self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setFixedWidth(408)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)

        self.card = QFrame()
        self.card.setObjectName("MainCard")
        self._vibrancy_ready = False
        font_family = '"PingFang SC", "Helvetica Neue", sans-serif' if IS_MAC else '"Microsoft YaHei UI", "Segoe UI"'
        # macOS 下由原生 NSVisualEffectView 提供实时毛玻璃，MainCard 仅叠加极轻暗色膜 + 苹果标准 22px 大圆角高光描边
        card_bg = "rgba(20, 20, 24, 96)" if IS_MAC else "rgba(22, 22, 26, 224)"
        self.card.setStyleSheet(
            f"""
            QFrame#MainCard {{
                background-color: {card_bg};
                border: 1px solid rgba(255, 255, 255, 48);
                border-radius: 22px;
            }}
            QFrame#NodeCard {{
                background-color: rgba(255, 255, 255, 16);
                border: 1px solid rgba(255, 255, 255, 22);
                border-radius: 14px;
            }}
            QLabel {{ color: rgba(255, 255, 255, 238); font-family: {font_family}; }}
            QLabel#SvcBadgeOk {{
                background-color: rgba(255, 255, 255, 22);
                border: 1px solid rgba(255, 255, 255, 26);
                border-radius: 8px;
                padding: 1px 7px;
                font-size: 10px;
                color: rgba(255, 255, 255, 228);
            }}
            QLabel#SvcBadgeErr {{
                background-color: rgba(255, 69, 58, 55);
                border: 1px solid rgba(255, 69, 58, 95);
                border-radius: 8px;
                padding: 1px 7px;
                font-size: 10px;
                color: #ff6961;
            }}
            QProgressBar {{
                background-color: rgba(255, 255, 255, 34);
                border: none;
                border-radius: 2px;
                height: 4px;
            }}
            QProgressBar::chunk {{
                background-color: rgba(255, 255, 255, 212);
                border-radius: 2px;
            }}
            """
        )
        root.addWidget(self.card)

        self.main_layout = QVBoxLayout(self.card)
        self.main_layout.setContentsMargins(16, 15, 16, 15)
        self.main_layout.setSpacing(8)

        t = self.t()
        hdr = QHBoxLayout()
        hdr.setContentsMargins(2, 0, 2, 4)
        self.title_lbl = QLabel(f"● {t['app_name']}")
        self.title_lbl.setStyleSheet("font-size: 13px; font-weight: 600; letter-spacing: 0.2px;")
        self.time_lbl = QLabel(t["loading"])
        self.time_lbl.setStyleSheet("font-size: 11px; color: rgba(255,255,255,155);")
        hdr.addWidget(self.title_lbl)
        hdr.addStretch()
        hdr.addWidget(self.time_lbl)
        self.main_layout.addLayout(hdr)

        sep = QFrame()
        sep.setFixedHeight(1)
        sep.setStyleSheet("background-color: rgba(255, 255, 255, 22); border: none;")
        self.main_layout.addWidget(sep)

        self.nodes_box = QVBoxLayout()
        self.nodes_box.setSpacing(8)
        self.main_layout.addLayout(self.nodes_box)

        self.tray = QSystemTrayIcon(make_status_icon(0, 0, True), self)
        self.tray_menu = QMenu()
        self.tray.setContextMenu(self.tray_menu)
        if not IS_MAC:
            self.tray.activated.connect(self._on_tray_click)
        self.tray.show()

        self._restore_pos()
        self._build_tray_menu(None)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh_data)
        self.timer.start(max(15, int(self.cfg.get("refresh_seconds", 60))) * 1000)
        self.refresh_data()

    def t(self) -> dict[str, str]:
        return I18N[self.lang]

    def _apply_window_flags(self) -> None:
        # macOS 上 Tool 窗口在后台状态栏 App 失焦时会被系统自动隐藏，必须用 Window（LSUIElement 已隐藏 Dock 图标）
        base_flag = Qt.WindowType.Window if IS_MAC else Qt.WindowType.Tool
        flags = Qt.WindowType.FramelessWindowHint | base_flag
        if self.cfg.get("always_on_top"):
            flags |= Qt.WindowType.WindowStaysOnTopHint
        self.setWindowFlags(flags)

    def _default_pos(self) -> QPoint:
        screen = QApplication.primaryScreen().availableGeometry()
        return QPoint(max(20, screen.x() + screen.width() - 432), screen.y() + 20)

    def _restore_pos(self) -> None:
        screen = QApplication.primaryScreen().availableGeometry()
        try:
            pos = json.loads(POS_FILE.read_text(encoding="utf-8"))
            x = min(max(screen.x(), int(pos["x"])), screen.x() + screen.width() - 120)
            y = min(max(screen.y(), int(pos["y"])), screen.y() + screen.height() - 120)
            self.move(x, y)
            return
        except Exception:
            pass
        self.move(self._default_pos())

    def _reset_pos(self) -> None:
        p = self._default_pos()
        self.move(p)
        self._save_pos()

    def _save_pos(self) -> None:
        try:
            CONFIG_DIR.mkdir(parents=True, exist_ok=True)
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

    def mouseDoubleClickEvent(self, _event) -> None:
        self._reset_pos()

    def _on_tray_click(self, reason) -> None:
        if reason in (QSystemTrayIcon.ActivationReason.Trigger, QSystemTrayIcon.ActivationReason.DoubleClick):
            self.setVisible(not self.isVisible())

    def _switch_language(self) -> None:
        self.lang = "en" if self.lang == "zh" else "zh"
        self.cfg["lang"] = self.lang
        save_config(self.cfg)
        if self._last_data:
            self._on_loaded(self._last_data)
        else:
            self._show_unconfigured_or_error()
            self._build_tray_menu(None)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        if IS_MAC and not self._vibrancy_ready:
            self._vibrancy_ready = enable_macos_vibrancy(self, corner_radius=22.0)

    def _toggle_on_top(self) -> None:
        self.cfg["always_on_top"] = not bool(self.cfg.get("always_on_top", False))
        save_config(self.cfg)
        was_visible = self.isVisible()
        self._vibrancy_ready = False
        self._apply_window_flags()
        if was_visible:
            self.show()
        self._build_tray_menu(self._last_data)

    def _open_settings(self) -> None:
        dlg = SettingsDialog(self.cfg, self.t(), self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.cfg.update(dlg.values())
            save_config(self.cfg)
            self.timer.start(max(15, int(self.cfg.get("refresh_seconds", 60))) * 1000)
            self.refresh_data()

    def refresh_data(self) -> None:
        api_url = (self.cfg.get("api_url") or "").strip()
        if not api_url or "YOUR_48_CHAR_TOKEN" in api_url:
            self._show_unconfigured_or_error(unconfigured=True)
            return
        if self._worker and self._worker.isRunning():
            return
        self._worker = FetchThread(api_url)
        self._worker.loaded.connect(self._on_loaded)
        self._worker.failed.connect(self._on_failed)
        self._worker.start()

    def _clear_nodes(self) -> None:
        while self.nodes_box.count():
            item = self.nodes_box.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def _show_unconfigured_or_error(self, unconfigured: bool = False) -> None:
        t = self.t()
        self._clear_nodes()
        self.title_lbl.setText(t["need_cfg"] if unconfigured else t["fetch_fail"])
        self.time_lbl.setText(t["need_cfg_sub"] if unconfigured else t["check_cfg"])
        self.tray.setIcon(make_status_icon(0, 0, False))
        self.adjustSize()

    def _on_failed(self, _msg: str) -> None:
        self._show_unconfigured_or_error(unconfigured=False)

    def _on_loaded(self, data: dict) -> None:
        self._last_data = data
        t = self.t()
        online = data.get("online_count", 0)
        total = data.get("total_count", 0)
        all_ok = online == total
        dot = "#30d158" if all_ok else "#ff453a"
        self.tray.setIcon(make_status_icon(online, total, all_ok))
        self.tray.setToolTip(f"{t['app_name']} ({online}/{total}) · {t['updated']} {data.get('updated_at', '')}")

        self.title_lbl.setText(f"<span style='color:{dot}'>●</span> {t['app_name']} ({online}/{total})")
        self.time_lbl.setText(f"{t['updated']} {data.get('updated_at', '')}")

        hidden_set = {s.lower() for s in self.cfg.get("hidden_services", [])}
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
            mono = "SF Mono, Menlo" if IS_MAC else "Consolas"
            ip_html = (
                f" <span style='color:rgba(255,255,255,135);font-size:10px;font-family:{mono};'>{ip_str}</span>"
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
                    if val >= 85:
                        bar.setStyleSheet("QProgressBar { background-color: rgba(255,255,255,32); border: none; border-radius: 2px; } QProgressBar::chunk { background-color: #ff453a; border-radius: 2px; }")
                    elif val >= 65:
                        bar.setStyleSheet("QProgressBar { background-color: rgba(255,255,255,32); border: none; border-radius: 2px; } QProgressBar::chunk { background-color: #ffd60a; border-radius: 2px; }")
                    col.addWidget(tl)
                    col.addWidget(bar)
                    row.addLayout(col)
                lay.addLayout(row)

                # 实时上下行网速 + 服务状态底栏（兼容旧服务端，无网速字段时自动隐藏）
                has_net = ("net_rx_text" in n) or ("net_tx_text" in n) or ("net_rx_bps" in n)
                svcs = {k: v for k, v in (n.get("services") or {}).items() if k.lower() not in hidden_set}
                if has_net or svcs:
                    footer_row = QHBoxLayout()
                    footer_row.setSpacing(5)
                    footer_row.setContentsMargins(0, 2, 0, 0)
                    if svcs:
                        for k, ok in svcs.items():
                            badge = QLabel(f"<span style='color:{'#30d158' if ok else '#ff453a'};font-size:8px;'>●</span> {k}")
                            badge.setObjectName("SvcBadgeOk" if ok else "SvcBadgeErr")
                            footer_row.addWidget(badge)
                    footer_row.addStretch()
                    if has_net:
                        rx_txt = n.get("net_rx_text") or format_rate_fallback(float(n.get("net_rx_bps") or 0.0))
                        tx_txt = n.get("net_tx_text") or format_rate_fallback(float(n.get("net_tx_bps") or 0.0))
                        rx_bps = float(n.get("net_rx_bps") or 0.0)
                        tx_bps = float(n.get("net_tx_bps") or 0.0)
                        rx_col = "#64d2ff" if rx_bps >= 1024 * 1024 else "rgba(255,255,255,175)"
                        tx_col = "#30d158" if tx_bps >= 1024 * 1024 else "rgba(255,255,255,175)"
                        net_lbl = QLabel(
                            f"<span style='color:{rx_col}'>↓ {rx_txt}</span>   <span style='color:{tx_col}'>↑ {tx_txt}</span>"
                        )
                        net_lbl.setStyleSheet(f"font-size: 10px; font-family: {mono};")
                        footer_row.addWidget(net_lbl)
                    lay.addLayout(footer_row)

            self.nodes_box.addWidget(box)

        self.adjustSize()
        self._build_tray_menu(data)

    def _build_tray_menu(self, data: dict | None) -> None:
        t = self.t()
        self.tray_menu.clear()

        if data and data.get("nodes"):
            hdr = QAction(f"{t['app_name']} ({data.get('online_count', 0)}/{data.get('total_count', 0)})  ·  {t['updated']} {data.get('updated_at', '')}", self)
            hdr.setEnabled(False)
            self.tray_menu.addAction(hdr)
            self.tray_menu.addSeparator()

            hidden_set = {s.lower() for s in self.cfg.get("hidden_services", [])}
            nodes = data.get("nodes", [])
            for idx, n in enumerate(nodes):
                name = n.get("label") or n.get("hostname") or n.get("alias") or "VPS"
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

                    metrics_line = (
                        f"    {t['cpu']} {cores}C {cpu_pct:.1f}%  ·  "
                        f"{t['mem']} {mem_g}G {mem_pct:.1f}%  ·  "
                        f"{t['disk']} {disk_t} {disk_pct}%"
                    )
                    if "net_rx_text" in n or "net_tx_text" in n:
                        metrics_line += f"  ·  ↓{n.get('net_rx_text', '0 B/s')} ↑{n.get('net_tx_text', '0 B/s')}"
                    m_act = QAction(metrics_line, self)
                    m_act.setEnabled(False)
                    self.tray_menu.addAction(m_act)

                    svcs = {k: v for k, v in (n.get("services") or {}).items() if k.lower() not in hidden_set}
                    if svcs:
                        s_line = "    " + "   ".join(f"{'●' if ok else '✕'} {k}" for k, ok in svcs.items())
                        s_act = QAction(s_line, self)
                        s_act.setEnabled(False)
                        self.tray_menu.addAction(s_act)

                if idx < len(nodes) - 1:
                    self.tray_menu.addSeparator()
            self.tray_menu.addSeparator()

        toggle_act = QAction(t["toggle_card"], self)
        toggle_act.triggered.connect(lambda: self.setVisible(not self.isVisible()))
        self.tray_menu.addAction(toggle_act)

        top_act = QAction(t["always_on_top"], self)
        top_act.setCheckable(True)
        top_act.setChecked(bool(self.cfg.get("always_on_top", False)))
        top_act.triggered.connect(self._toggle_on_top)
        self.tray_menu.addAction(top_act)

        reset_act = QAction(t["reset_pos"], self)
        reset_act.triggered.connect(self._reset_pos)
        self.tray_menu.addAction(reset_act)

        self.tray_menu.addSeparator()

        cfg_act = QAction(t["open_settings"], self)
        cfg_act.triggered.connect(self._open_settings)
        self.tray_menu.addAction(cfg_act)

        if self.cfg.get("dashboard_url"):
            web_act = QAction(t["open_web"], self)
            web_act.triggered.connect(lambda: webbrowser.open(self.cfg["dashboard_url"]))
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


    def cleanup(self) -> None:
        self.timer.stop()
        if self._worker and self._worker.isRunning():
            self._worker.quit()
            self._worker.wait(1500)


def main() -> None:
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setApplicationName("VPS 实时雷达")
    w = VPSRadarWidget()
    app.aboutToQuit.connect(w.cleanup)
    w.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
