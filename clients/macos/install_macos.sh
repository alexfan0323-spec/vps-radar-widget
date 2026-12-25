#!/usr/bin/env bash
# macOS 客户端小白一键安装脚本（自动检查 Homebrew、安装 Mac 桌面小组件引擎与顶栏监控，支持中英多语言）

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
UB_WIDGET_DIR="$HOME/Library/Application Support/Übersicht/widgets/vps-monitor.widget"
SB_PLUGIN_DIR="$HOME/Library/Application Support/SwiftBar/Plugins"

echo "===================================================="
echo "   VPS 实时雷达 · macOS 客户端一键安装向导"
echo "===================================================="
echo ""

if ! command -v brew >/dev/null 2>&1; then
  echo "[提示] 未检测到 Homebrew，请先安装 Homebrew（https://brew.sh）后再运行本脚本。"
  exit 1
fi

read -r -p "1. 请输入服务端完整 API 地址 (含 ?token=...): " API_URL
if [[ -z "$API_URL" ]]; then
  echo "[错误] API 地址不能为空。"
  exit 1
fi

read -r -p "2. 请选择界面语言 [auto=自动跟随系统 / zh=简体中文 / en=English] (默认 auto): " LANG_CHOICE
LANG_CHOICE="${LANG_CHOICE:-auto}"

read -r -p "3. 是否安装 Mac 桌面小组件（基于 Übersicht 引擎）? [Y/n]: " inst_ub
read -r -p "4. 是否安装顶部菜单栏下拉监控（SwiftBar）? [Y/n]: " inst_sb
inst_ub="${inst_ub:-Y}"
inst_sb="${inst_sb:-Y}"

mkdir -p "$UB_WIDGET_DIR"
sed "s/const LANG = \"auto\";/const LANG = \"${LANG_CHOICE}\";/" "${SCRIPT_DIR}/ubersicht/index.jsx" > "${UB_WIDGET_DIR}/index.jsx"

cat <<EOF > "${UB_WIDGET_DIR}/fetch_vps.py"
#!/usr/bin/env python3
import urllib.request

URL = "${API_URL}"
req = urllib.request.Request(URL, headers={"User-Agent": "MacOS-VPS-Radar/1.0"})
with urllib.request.urlopen(req, timeout=8) as resp:
    print(resp.read().decode("utf-8"))
EOF
chmod 600 "${UB_WIDGET_DIR}/fetch_vps.py"

if [[ "${inst_ub,,}" == "y" ]]; then
  if [[ ! -d "/Applications/Übersicht.app" ]]; then
    echo "[安装] 正在安装 Mac 桌面小组件引擎（Übersicht）..."
    brew install --cask ubersicht
  fi
  open -a "Übersicht" || true
  echo "[ OK ] Mac 桌面小组件已就绪！提示：在设置中将 Interaction shortcut 设为 None 即可直接拖动卡片。"
fi

if [[ "${inst_sb,,}" == "y" ]]; then
  if [[ ! -d "/Applications/SwiftBar.app" ]]; then
    echo "[安装] 正在安装顶部菜单栏工具（SwiftBar）..."
    brew install --cask swiftbar
  fi
  mkdir -p "$SB_PLUGIN_DIR"
  defaults write com.ameba.SwiftBar PluginDirectory -string "$SB_PLUGIN_DIR"
  sed "s/os.environ.get(\"VPS_RADAR_LANG\", \"auto\")/\"${LANG_CHOICE}\"/" "${SCRIPT_DIR}/swiftbar/vps-radar.1m.py" > "${SB_PLUGIN_DIR}/vps-radar.1m.py"
  chmod 755 "${SB_PLUGIN_DIR}/vps-radar.1m.py"
  open -a "SwiftBar" || true
  echo "[ OK ] 顶部菜单栏监控已就绪！"
fi

echo ""
echo "🎉 macOS 客户端配置完成（语言模式: ${LANG_CHOICE}）！"
