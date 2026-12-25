#!/usr/bin/env bash
# VPS Radar 服务端一键安装脚本（单台开箱即用 & 多台零探针聚合）
# 自动识别系统：Debian / Ubuntu / CentOS / Rocky / AlmaLinux / Fedora / Alpine
# 自动检查并补齐所有系统依赖与 Python 虚拟环境，注册全局管理命令 vps-radar

set -euo pipefail

REPO_RAW_BASE="${VPS_RADAR_RAW_BASE:-https://raw.githubusercontent.com/alexfan0323-spec/vps-radar-widget/main}"
INSTALL_DIR="/opt/vps-monitor"
VENV_DIR="${INSTALL_DIR}/.venv"
KEY_PATH="/root/.ssh/id_ed25519_monitor"
TOKEN_FILE="${INSTALL_DIR}/.monitor_token"
NODES_FILE="${INSTALL_DIR}/nodes.json"
ENV_FILE="${INSTALL_DIR}/.env"
CLI_BIN="/usr/local/bin/vps-radar"
LISTEN_PORT="${VPS_RADAR_PORT:-8088}"

GREEN="\033[32m"
YELLOW="\033[33m"
RED="\033[31m"
CYAN="\033[36m"
BOLD="\033[1m"
RESET="\033[0m"

info()  { printf "${CYAN}[INFO]${RESET} %s\n" "$*"; }
ok()    { printf "${GREEN}[ OK ]${RESET} %s\n" "$*"; }
warn()  { printf "${YELLOW}[WARN]${RESET} %s\n" "$*"; }
err()   { printf "${RED}[ERR ]${RESET} %s\n" "$*" >&2; exit 1; }

if [[ "${EUID:-$(id -u)}" -ne 0 ]]; then
  err "请使用 root 权限运行本脚本！例如：sudo bash $0"
fi

# 获取脚本所在目录（支持本地克隆离线部署，也支持 curl | bash 远程部署）
SCRIPT_DIR=""
if [[ -n "${BASH_SOURCE[0]:-}" && -f "${BASH_SOURCE[0]}" ]]; then
  SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
fi

detect_os() {
  OS_ID="unknown"
  OS_PRETTY="Linux"
  if [[ -f /etc/os-release ]]; then
    # shellcheck disable=SC1091
    . /etc/os-release
    OS_ID="${ID:-unknown}"
    OS_PRETTY="${PRETTY_NAME:-$OS_ID}"
  fi

  if command -v apt-get >/dev/null 2>&1; then
    PKG_MGR="apt"
  elif command -v dnf >/dev/null 2>&1; then
    PKG_MGR="dnf"
  elif command -v yum >/dev/null 2>&1; then
    PKG_MGR="yum"
  elif command -v apk >/dev/null 2>&1; then
    PKG_MGR="apk"
  else
    err "暂不支持的 Linux 发行版包管理器（未找到 apt / dnf / yum / apk）。"
  fi

  if command -v systemctl >/dev/null 2>&1 && [[ -d /run/systemd/system ]]; then
    INIT_SYS="systemd"
  elif command -v rc-service >/dev/null 2>&1; then
    INIT_SYS="openrc"
  else
    INIT_SYS="none"
  fi
}

install_dependencies() {
  info "[1/5] 正在自动检查并安装系统依赖 (${PKG_MGR})..."
  case "$PKG_MGR" in
    apt)
      export DEBIAN_FRONTEND=noninteractive
      apt-get update -y >/dev/null
      apt-get install -y curl ca-certificates openssl openssh-client python3 python3-venv python3-pip procps >/dev/null
      ;;
    dnf)
      dnf install -y curl ca-certificates openssl openssh-clients python3 python3-pip procps-ng >/dev/null
      ;;
    yum)
      yum install -y curl ca-certificates openssl openssh-clients python3 python3-pip procps-ng >/dev/null
      ;;
    apk)
      apk update >/dev/null
      apk add --no-cache bash curl ca-certificates openssl openssh-client python3 py3-pip procps >/dev/null
      ;;
  esac

  # 校验 Python 版本 >= 3.8
  if ! command -v python3 >/dev/null 2>&1; then
    err "Python 3 安装失败，请手动检查系统软件源。"
  fi
  PY_OK="$(python3 -c 'import sys; print(1 if sys.version_info >= (3, 8) else 0)')"
  if [[ "$PY_OK" != "1" ]]; then
    err "检测到 Python 版本低于 3.8（当前：$(python3 --version)），请升级 Python 3.8+ 后重试。"
  fi
  ok "系统依赖检查与安装完成（$(python3 --version)）"
}

check_port() {
  if command -v ss >/dev/null 2>&1 && ss -tln 2>/dev/null | grep -q ":${LISTEN_PORT} "; then
    warn "端口 ${LISTEN_PORT} 似乎已被其他程序占用。"
    read -r -p "请输入新的本地监听端口 [默认 8089]: " custom_port </dev/tty || true
    LISTEN_PORT="${custom_port:-8089}"
  fi
}

detect_common_services() {
  local found=()
  local candidates=(nginx caddy docker postgresql mysql mariadb redis-server)
  for svc in "${candidates[@]}"; do
    if command -v systemctl >/dev/null 2>&1; then
      if systemctl list-unit-files "${svc}.service" 2>/dev/null | grep -q "${svc}.service"; then
        found+=("$svc")
      fi
    elif command -v rc-service >/dev/null 2>&1 && [[ -x "/etc/init.d/${svc}" ]]; then
      found+=("$svc")
    fi
  done
  local IFS=","
  echo "${found[*]}"
}

fetch_asset() {
  local rel_path="$1"
  local dest="$2"
  if [[ -n "$SCRIPT_DIR" && -f "${SCRIPT_DIR}/../${rel_path}" ]]; then
    cp "${SCRIPT_DIR}/../${rel_path}" "$dest"
  else
    curl -fsSL "${REPO_RAW_BASE}/${rel_path}" -o "$dest" || err "下载 ${rel_path} 失败，请检查网络或仓库地址 ${REPO_RAW_BASE}"
  fi
}

setup_venv() {
  info "[2/5] 正在创建独立 Python 虚拟环境并安装 FastAPI / Uvicorn..."
  mkdir -p "$INSTALL_DIR"
  if [[ ! -x "${VENV_DIR}/bin/python3" ]]; then
    python3 -m venv "$VENV_DIR"
  fi
  "${VENV_DIR}/bin/pip" install --upgrade pip >/dev/null 2>&1 || true
  "${VENV_DIR}/bin/pip" install -q fastapi uvicorn apscheduler
  ok "Python 运行环境就绪"
}

setup_local_probe() {
  local svcs="$1"
  info "[3/5] 正在配置本机跨平台只读探针..."
  fetch_asset "scripts/install-probe.sh" "${INSTALL_DIR}/install-probe.sh"
  chmod 755 "${INSTALL_DIR}/install-probe.sh"
  bash "${INSTALL_DIR}/install-probe.sh" --local-only --services "$svcs" >/dev/null
  ok "本机只读探针配置完成"
}

setup_files_and_secrets() {
  local custom_label="$1"
  local mask_ip_bool="$2"
  info "[4/5] 正在生成安全凭据与配置文件..."

  mkdir -p /root/.ssh && chmod 700 /root/.ssh
  if [[ ! -f "$KEY_PATH" ]]; then
    ssh-keygen -t ed25519 -N "" -C "vps-readonly-monitor" -f "$KEY_PATH" >/dev/null
    chmod 600 "$KEY_PATH"
  fi

  if [[ ! -f "$TOKEN_FILE" ]]; then
    openssl rand -hex 24 > "$TOKEN_FILE"
    chmod 600 "$TOKEN_FILE"
  fi

  fetch_asset "server/server.py" "${INSTALL_DIR}/server.py"
  fetch_asset "scripts/vps-radar-cli.sh" "$CLI_BIN"
  chmod 755 "$CLI_BIN"

  cat <<EOF > "$ENV_FILE"
LISTEN_PORT=${LISTEN_PORT}
REPO_RAW_BASE=${REPO_RAW_BASE}
EOF
  chmod 600 "$ENV_FILE"

  if [[ ! -f "$NODES_FILE" ]]; then
    python3 - "$NODES_FILE" "$custom_label" "$mask_ip_bool" <<'PYEOF'
import json, sys
from pathlib import Path

path = Path(sys.argv[1])
label = sys.argv[2].strip()
mask_ip = sys.argv[3].lower() == "true"

cfg = {
    "mask_ip": mask_ip,
    "refresh_interval_minutes": 2,
    "nodes": [
        {
            "alias": "local-main",
            "label": label,
            "host": "127.0.0.1",
            "port": 22,
            "ssh_user": "root",
            "display_ip": "",
            "local": True,
        }
    ],
}
path.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
PYEOF
  fi
  ok "凭据与配置已写入 ${INSTALL_DIR}"
}

setup_service() {
  info "[5/5] 正在注册后台常驻服务 (${INIT_SYS}) 并启动..."
  if [[ "$INIT_SYS" == "systemd" ]]; then
    cat <<EOF > /etc/systemd/system/vps-monitor.service
[Unit]
Description=VPS Radar Zero-Agent Monitor Hub
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
WorkingDirectory=${INSTALL_DIR}
ExecStart=${VENV_DIR}/bin/uvicorn server:app --host 127.0.0.1 --port ${LISTEN_PORT}
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF
    systemctl daemon-reload
    systemctl enable --now vps-monitor >/dev/null
    sleep 2
    systemctl is-active --quiet vps-monitor || err "vps-monitor 启动失败，请运行 journalctl -u vps-monitor -n 30 排查。"
  elif [[ "$INIT_SYS" == "openrc" ]]; then
    cat <<EOF > /etc/init.d/vps-monitor
#!/sbin/openrc-run
name="vps-monitor"
description="VPS Radar Zero-Agent Monitor Hub"
directory="${INSTALL_DIR}"
command="${VENV_DIR}/bin/uvicorn"
command_args="server:app --host 127.0.0.1 --port ${LISTEN_PORT}"
command_background=true
pidfile="/run/vps-monitor.pid"
depend() { need net; }
EOF
    chmod 755 /etc/init.d/vps-monitor
    rc-update add vps-monitor default >/dev/null 2>&1 || true
    rc-service vps-monitor restart >/dev/null
    sleep 2
  else
    warn "未检测到 systemd/OpenRC，尝试后台 nohup 启动..."
    nohup "${VENV_DIR}/bin/uvicorn" server:app --host 127.0.0.1 --port "${LISTEN_PORT}" --app-dir "${INSTALL_DIR}" >/var/log/vps-monitor.log 2>&1 &
    sleep 2
  fi
  ok "服务已运行在 127.0.0.1:${LISTEN_PORT}"
}

main() {
  detect_os
  CUR_HOST="$(hostname -s 2>/dev/null || hostname 2>/dev/null || echo vps)"
  AUTO_SVCS="$(detect_common_services)"

  echo ""
  echo "===================================================="
  printf "   ${BOLD}VPS Radar 服务端一键部署${RESET} (Debian/Ubuntu/RHEL/Alpine)\n"
  echo "   支持：单台开箱即用 | 多台零探针只读扩展"
  echo "===================================================="
  info "系统: ${OS_PRETTY} | Init: ${INIT_SYS} | 主机名: ${CUR_HOST}"
  echo ""

  local custom_label=""
  local input_svcs="$AUTO_SVCS"
  local mask_ans="n"

  if [[ -t 0 || -e /dev/tty ]]; then
    read -r -p "1. 请输入本机显示名称 [直接回车默认使用主机名 ${CUR_HOST}]: " custom_label </dev/tty || true
    read -r -p "2. 需要监控哪些系统服务? (逗号分隔, 留空跳过) [默认: ${AUTO_SVCS:-无}]: " svcs_in </dev/tty || true
    if [[ -n "${svcs_in:-}" ]]; then
      input_svcs="$svcs_in"
    fi
    read -r -p "3. 是否隐藏/脱敏公网 IP? (录屏推荐选 y) [y/N]: " mask_ans </dev/tty || true
  fi

  local mask_bool="false"
  [[ "${mask_ans,,}" == "y" || "${mask_ans,,}" == "yes" ]] && mask_bool="true"

  echo ""
  install_dependencies
  check_port
  setup_venv
  setup_local_probe "$input_svcs"
  setup_files_and_secrets "$custom_label" "$mask_bool"
  setup_service

  local token
  token="$(cat "$TOKEN_FILE")"
  echo ""
  printf "${GREEN}🎉 单台 VPS 监控部署完成！${RESET}\n"
  echo "----------------------------------------------------"
  echo "本机接口测试 : http://127.0.0.1:${LISTEN_PORT}/api/nodes-status?token=${token}"
  echo "管理面板命令 : 终端随时输入 vps-radar 呼出菜单"
  echo "下一步建议   : 输入 vps-radar 选 [6] 一键绑定 Cloudflare Tunnel 获取 HTTPS 地址"
  echo "扩展更多 VPS : 以后有第 2 台机器时，输入 vps-radar 选 [2] 即可 10 秒接入"
  echo "----------------------------------------------------"
}

main "$@"
