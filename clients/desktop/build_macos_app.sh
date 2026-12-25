#!/usr/bin/env bash
# 本机一键打包 macOS 独立原生 App（VPS实时雷达.app，无 Dock 图标，纯顶部菜单栏 + 桌面小组件）

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BUILD_VENV="${SCRIPT_DIR}/.build-venv"

echo "===================================================="
echo "   VPS 实时雷达 · macOS 独立 .app 一键打包工具"
echo "===================================================="

if command -v uv >/dev/null 2>&1; then
  echo "[1/4] 检查 Python 3.12 构建环境 (uv)..."
  if [[ ! -x "${BUILD_VENV}/bin/python" ]]; then
    uv venv --python 3.12 --clear "$BUILD_VENV" >/dev/null
  fi
  uv pip install --python "${BUILD_VENV}/bin/python" PySide6-Essentials certifi pyinstaller
else
  echo "[1/4] 检查 Python 3 构建环境..."
  if [[ ! -x "${BUILD_VENV}/bin/python" ]]; then
    python3 -m venv "$BUILD_VENV"
  fi
  "${BUILD_VENV}/bin/pip" install --upgrade pip
  "${BUILD_VENV}/bin/pip" install PySide6-Essentials certifi pyinstaller
fi

echo "[2/4] 正在打包 VPS实时雷达.app ..."
cd "$SCRIPT_DIR"
"${BUILD_VENV}/bin/pyinstaller" --noconfirm --clean --windowed --collect-data certifi --name "VPS实时雷达" vps_radar_app.py

echo "[3/4] 写入 LSUIElement=true（隐藏 Dock 图标，纯状态栏+桌面运行）..."
PLIST="${SCRIPT_DIR}/dist/VPS实时雷达.app/Contents/Info.plist"
/usr/libexec/PlistBuddy -c "Add :LSUIElement bool true" "$PLIST" 2>/dev/null || \
  /usr/libexec/PlistBuddy -c "Set :LSUIElement true" "$PLIST"

echo "[4/4] 正在制作标准 macOS 安装镜像 VPS-Radar-macOS-arm64.dmg ..."
DMG_STAGE="${SCRIPT_DIR}/dist/dmg_stage"
DMG_OUT="${SCRIPT_DIR}/dist/VPS-Radar-macOS-arm64.dmg"
rm -rf "$DMG_STAGE" "$DMG_OUT"
mkdir -p "$DMG_STAGE"
cp -R "${SCRIPT_DIR}/dist/VPS实时雷达.app" "${DMG_STAGE}/"
ln -s /Applications "${DMG_STAGE}/Applications"
hdiutil create -volname "VPS实时雷达" -srcfolder "$DMG_STAGE" -ov -format UDZO "$DMG_OUT" >/dev/null
rm -rf "$DMG_STAGE"

echo ""
echo "🎉 打包完成！"
echo "DMG 镜像: ${DMG_OUT}"
echo "可直接上传到 GitHub Releases，用户双击打开拖入 Applications 即可使用！"
