@echo off
chcp 65001 >nul
echo ====================================================
echo    VPS Radar Windows 客户端一键依赖检查与启动
echo ====================================================
echo.

where python >nul 2>nul
if %errorlevel% neq 0 (
    echo [错误] 未检测到 Python，请先下载安装 Python 3.9+（安装时勾选 Add Python to PATH）
    echo 下载地址: https://www.python.org/downloads/
    echo 或者直接去 GitHub Releases 下载免安装 .exe 版本！
    pause
    exit /b 1
)

echo [1/2] 检查并安装 PySide6 依赖...
python -m pip install -q PySide6
if %errorlevel% neq 0 (
    echo [错误] PySide6 安装失败，请检查网络连接。
    pause
    exit /b 1
)

if not exist "%~dp0config.json" (
    copy "%~dp0config.example.json" "%~dp0config.json" >nul
    echo [提示] 已生成 config.json，请先用记事本填入你的 API 地址与 Token 后重新运行！
    notepad "%~dp0config.json"
    exit /b 0
)

echo [2/2] 正在后台静默启动 VPS Radar（无黑框）...
start "" pythonw "%~dp0vps_widget_win.pyw"
echo [完成] 已启动！右下角任务栏托盘与桌面卡片即将出现。
timeout /t 3 >nul
