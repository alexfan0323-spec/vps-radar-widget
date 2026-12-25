#!/usr/bin/env bash
# VPS Radar 被监控节点（零探针只读）一键配置脚本
# 兼容：Debian / Ubuntu / CentOS / Rocky / AlmaLinux / Fedora / Alpine Linux
# 特点：不安装 Python、不安装 Docker、不开放额外端口，物理锁死 SSH 单命令只读权限。

set -euo pipefail

PUBKEY=""
SERVICES=""
LOCAL_ONLY=0
PROBE_PATH="/usr/local/bin/vps-readonly-probe.sh"

GREEN="\033[32m"
YELLOW="\033[33m"
RED="\033[31m"
CYAN="\033[36m"
RESET="\033[0m"

info()  { printf "${CYAN}[INFO]${RESET} %s\n" "$*"; }
ok()    { printf "${GREEN}[ OK ]${RESET} %s\n" "$*"; }
warn()  { printf "${YELLOW}[WARN]${RESET} %s\n" "$*"; }
err()   { printf "${RED}[ERR ]${RESET} %s\n" "$*" >&2; exit 1; }

usage() {
  cat <<EOF
用法:
  bash install-probe.sh --pubkey "ssh-ed25519 AAAA..." [--services "nginx,docker"]
  bash install-probe.sh --local-only [--services "nginx,docker"]

参数:
  --pubkey <KEY>        中心聚合机的 SSH 公钥（多机模式必填）
  --services <LIST>     需要监控的服务名，逗号分隔（留空自动检测常见服务）
  --local-only          仅生成本机只读探针脚本，不写入 authorized_keys（单机模式使用）
  -h, --help            显示帮助
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --pubkey)     PUBKEY="${2:-}"; shift 2 ;;
    --services)   SERVICES="${2:-}"; shift 2 ;;
    --local-only) LOCAL_ONLY=1; shift ;;
    -h|--help)    usage; exit 0 ;;
    *)            err "未知参数: $1（使用 --help 查看用法）" ;;
  esac
done

if [[ "${EUID:-$(id -u)}" -ne 0 ]]; then
  err "请使用 root 权限运行本脚本（例如：sudo bash install-probe.sh ...）"
fi

if [[ "$LOCAL_ONLY" -eq 0 && -z "$PUBKEY" ]]; then
  echo -n "请粘贴中心聚合机的 SSH 公钥 (ssh-ed25519 ...): "
  read -r PUBKEY
  [[ -n "$PUBKEY" ]] || err "未提供 SSH 公钥，已退出。"
fi

# 自动检测本机常见服务（当未显式传 --services 且不是强制空时）
detect_common_services() {
  local found=()
  local candidates=(nginx caddy docker postgresql mysql mariadb redis-server)
  for svc in "${candidates[@]}"; do
    if command -v systemctl >/dev/null 2>&1; then
      if systemctl list-unit-files "${svc}.service" >/dev/null 2>&1 && systemctl list-unit-files "${svc}.service" | grep -q "${svc}.service"; then
        found+=("$svc")
      fi
    elif command -v rc-service >/dev/null 2>&1; then
      if [[ -x "/etc/init.d/${svc}" ]]; then
        found+=("$svc")
      fi
    fi
  done
  local IFS=","
  echo "${found[*]}"
}

if [[ -z "$SERVICES" && "$LOCAL_ONLY" -eq 0 ]]; then
  SERVICES="$(detect_common_services)"
fi

# 清理服务列表空格
SERVICES="$(echo "$SERVICES" | tr -d '[:space:]')"

info "正在写入跨平台只读采集脚本: ${PROBE_PATH}"
mkdir -p "$(dirname "$PROBE_PATH")"

cat <<'EOF' > "$PROBE_PATH"
#!/bin/sh
# VPS Radar 跨平台只读探针脚本（POSIX sh，兼容 Debian/Ubuntu/RHEL/Alpine）
set -eu

HOST_NAME="$(hostname -s 2>/dev/null || hostname 2>/dev/null || cat /etc/hostname 2>/dev/null || echo vps)"
printf "HOSTNAME:%s\n" "$HOST_NAME"

awk '{printf "LOAD:%s\n", $1}' /proc/loadavg

if command -v nproc >/dev/null 2>&1; then
  CORES="$(nproc)"
else
  CORES="$(grep -c '^processor' /proc/cpuinfo 2>/dev/null || echo 1)"
fi
printf "CORES:%s\n" "$CORES"

# 直接从 /proc/meminfo 计算内存（MB），避免 Alpine/BusyBox free 参数差异
awk '
  /^MemTotal:/     { total = $2 }
  /^MemAvailable:/ { avail = $2 }
  /^MemFree:/      { free = $2 }
  /^Buffers:/      { buf = $2 }
  /^Cached:/       { cached = $2 }
  END {
    if (avail == 0) avail = free + buf + cached;
    used = total - avail;
    if (used < 0) used = 0;
    printf "MEM:%d:%d\n", int(used / 1024), int(total / 1024);
  }
' /proc/meminfo

# 使用 POSIX 标准 df -Pk / 换算 GB，通吃 GNU coreutils 与 BusyBox
df -Pk / | awk 'NR==2 {
  used_g  = int(($3 + 524288) / 1048576);
  total_g = int(($2 + 524288) / 1048576);
  if (total_g < 1) total_g = 1;
  gsub("%", "", $5);
  printf "DISK:%d:%d:%s\n", used_g, total_g, $5;
}'

# 运行时长（天/小时）
awk '{
  sec = int($1);
  days = int(sec / 86400);
  hrs  = int((sec % 86400) / 3600);
  if (days > 0) printf "UP:%dd %dh\n", days, hrs;
  else printf "UP:%dh\n", hrs;
}' /proc/uptime

# 累计网卡收发字节数（汇总所有非 lo 网卡，零耗时，由中心机差分计算实时上下行速率）
awk -F '[: ]+' 'NR>2 {
  iface = ($1 == "" ? $2 : $1);
  if (iface == "lo") next;
  if ($1 == "") { rx += $3; tx += $11; }
  else          { rx += $2; tx += $10; }
} END { printf "NET:%.0f:%.0f\n", rx, tx; }' /proc/net/dev

check_svc() {
  svc="$1"
  if command -v systemctl >/dev/null 2>&1; then
    st="$(systemctl is-active "$svc" 2>/dev/null || echo inactive)"
  elif command -v rc-service >/dev/null 2>&1; then
    if rc-service "$svc" status >/dev/null 2>&1; then st="active"; else st="inactive"; fi
  else
    if pgrep -x "$svc" >/dev/null 2>&1; then st="active"; else st="inactive"; fi
  fi
  printf "SVC:%s:%s\n" "$svc" "$st"
}
EOF

if [[ -n "$SERVICES" ]]; then
  IFS="," read -r -a svc_arr <<< "$SERVICES"
  for s in "${svc_arr[@]}"; do
    [[ -n "$s" ]] && printf 'check_svc "%s"\n' "$s" >> "$PROBE_PATH"
  done
fi

chmod 755 "$PROBE_PATH"
ok "只读采集脚本已就绪（监控服务: ${SERVICES:-无}）"

if [[ "$LOCAL_ONLY" -eq 0 ]]; then
  # 检查 SSH 服务状态（友好提示）
  if ! pgrep -x sshd >/dev/null 2>&1; then
    warn "未检测到运行中的 sshd 进程，请确认本机已安装并启动 openssh-server。"
  fi

  SSH_DIR="/root/.ssh"
  AUTH_KEYS="${SSH_DIR}/authorized_keys"
  mkdir -p "$SSH_DIR"
  chmod 700 "$SSH_DIR"
  touch "$AUTH_KEYS"
  chmod 600 "$AUTH_KEYS"

  LOCKED_LINE="restrict,command=\"${PROBE_PATH}\" ${PUBKEY}"
  # 提取公钥主体防止重复写入
  KEY_BODY="$(echo "$PUBKEY" | awk '{print $2}')"
  if [[ -n "$KEY_BODY" ]] && grep -Fq "$KEY_BODY" "$AUTH_KEYS"; then
    # 替换为最新锁定行
    grep -Fv "$KEY_BODY" "$AUTH_KEYS" > "${AUTH_KEYS}.tmp" || true
    printf "%s\n" "$LOCKED_LINE" >> "${AUTH_KEYS}.tmp"
    mv "${AUTH_KEYS}.tmp" "$AUTH_KEYS"
    chmod 600 "$AUTH_KEYS"
    ok "已更新 authorized_keys 中的物理锁死只读公钥"
  else
    printf "%s\n" "$LOCKED_LINE" >> "$AUTH_KEYS"
    ok "已以物理锁死只读模式写入 ${AUTH_KEYS}"
  fi
fi

info "正在自检探针输出："
echo "----------------------------------------"
"$PROBE_PATH"
echo "----------------------------------------"
ok "配置完成！当前节点可被安全只读巡检。"
