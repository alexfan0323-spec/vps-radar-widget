#!/usr/bin/env bash
# VPS Radar 交互式管理面板（全局命令: vps-radar）

set -euo pipefail

INSTALL_DIR="/opt/vps-monitor"
VENV_PY="${INSTALL_DIR}/.venv/bin/python3"
NODES_FILE="${INSTALL_DIR}/nodes.json"
TOKEN_FILE="${INSTALL_DIR}/.monitor_token"
ENV_FILE="${INSTALL_DIR}/.env"
KEY_PATH="/root/.ssh/id_ed25519_monitor"
PROBE_PATH="/usr/local/bin/vps-readonly-probe.sh"

LISTEN_PORT=8088
REPO_RAW_BASE="https://raw.githubusercontent.com/alexfan0323-spec/vps-radar-widget/main"
if [[ -f "$ENV_FILE" ]]; then
  # shellcheck disable=SC1090
  . "$ENV_FILE"
fi

GREEN="\033[32m"
YELLOW="\033[33m"
RED="\033[31m"
CYAN="\033[36m"
BOLD="\033[1m"
RESET="\033[0m"

PY_BIN="$VENV_PY"
[[ -x "$PY_BIN" ]] || PY_BIN="python3"

if [[ "${EUID:-$(id -u)}" -ne 0 ]]; then
  echo -e "${RED}请使用 root 权限运行：sudo vps-radar${RESET}"
  exit 1
fi

is_running() {
  if command -v systemctl >/dev/null 2>&1 && [[ -d /run/systemd/system ]]; then
    systemctl is-active --quiet vps-monitor
  elif command -v rc-service >/dev/null 2>&1; then
    rc-service vps-monitor status >/dev/null 2>&1
  else
    pgrep -f "uvicorn server:app" >/dev/null 2>&1
  fi
}

restart_service() {
  if command -v systemctl >/dev/null 2>&1 && [[ -d /run/systemd/system ]]; then
    systemctl restart vps-monitor
  elif command -v rc-service >/dev/null 2>&1; then
    rc-service vps-monitor restart
  else
    pkill -f "uvicorn server:app" || true
    nohup "${INSTALL_DIR}/.venv/bin/uvicorn" server:app --host 127.0.0.1 --port "${LISTEN_PORT}" --app-dir "${INSTALL_DIR}" >/var/log/vps-monitor.log 2>&1 &
  fi
}

get_summary() {
  "$PY_BIN" - "$NODES_FILE" <<'PYEOF'
import json, sys
from pathlib import Path
p = Path(sys.argv[1])
if not p.exists():
    print("0|完整显示")
    sys.exit(0)
cfg = json.loads(p.read_text(encoding="utf-8"))
cnt = len(cfg.get("nodes", []))
mode = "录屏脱敏 (x.x.*.*)" if cfg.get("mask_ip") else "完整显示"
print(f"{cnt}|{mode}")
PYEOF
}

pause() {
  echo ""
  read -r -p "按回车键返回主菜单..." _
}

view_status() {
  local token
  token="$(cat "$TOKEN_FILE")"
  echo -e "\n${CYAN}正在拉取节点实时状态...${RESET}\n"
  local body
  if ! body="$(curl -fsS "http://127.0.0.1:${LISTEN_PORT}/api/nodes-status?token=${token}" 2>/dev/null)"; then
    echo -e "${RED}接口拉取失败，请先检查服务状态（选项 8）。${RESET}"
    return
  fi
  "$PY_BIN" - "$body" <<'PYEOF'
import json, sys
data = json.loads(sys.argv[1])
print(f"更新时间: {data.get('updated_at')}  |  在线: {data.get('online_count')}/{data.get('total_count')}")
print("-" * 72)
for n in data.get("nodes", []):
    st = "● 在线" if n.get("online") else "✕ 离线"
    print(f"{st}  {n.get('label')}  ({n.get('ip')})  延迟: {n.get('rtt_ms')}ms")
    if n.get("online"):
        print(f"       CPU {n.get('cores')}C {n.get('cpu_pct')}% | 内存 {n.get('mem_used')}M/{n.get('mem_total')}M ({n.get('mem_pct')}%) | 磁盘 {n.get('disk_text')} ({n.get('disk_pct')}%)")
        if "net_rx_text" in n or "net_tx_text" in n:
            print(f"       网速: ↓ {n.get('net_rx_text', '0 B/s')}  ↑ {n.get('net_tx_text', '0 B/s')}")
        svcs = n.get("services") or {}
        if svcs:
            s = "  ".join(f"{'●' if ok else '✕'} {k}" for k, ok in svcs.items())
            print(f"       服务: {s}")
print("-" * 72)
PYEOF
}

add_remote_node() {
  local pubkey
  pubkey="$(cat "${KEY_PATH}.pub")"
  echo ""
  echo -e "${BOLD}=== 步骤 1：在目标被监控 VPS 上执行以下一键命令（10 秒完成）===${RESET}"
  echo -e "${GREEN}curl -fsSL ${REPO_RAW_BASE}/scripts/install-probe.sh | bash -s -- --pubkey \"${pubkey}\"${RESET}"
  echo ""
  echo -e "${BOLD}=== 步骤 2：在目标机执行完成后，填写下方信息接入中心机 ===${RESET}"
  read -r -p "目标 VPS 的公网 IP 或域名 (直接回车取消): " host
  [[ -n "$host" ]] || return
  read -r -p "SSH 端口 [默认 22]: " port
  port="${port:-22}"
  read -r -p "SSH 用户名 [默认 root]: " ssh_user
  ssh_user="${ssh_user:-root}"
  read -r -p "自定义显示名称 [留空则自动使用对方主机名]: " label
  read -r -p "节点唯一英文别名 [例如 vps-jp, 留空自动生成]: " alias_name
  alias_name="${alias_name:-vps-$(echo "$host" | tr '.:' '--')}"

  echo -e "\n${CYAN}正在测试只读 SSH 连通性...${RESET}"
  if ssh -i "$KEY_PATH" -p "$port" -o BatchMode=yes -o StrictHostKeyChecking=accept-new -o ConnectTimeout=6 "${ssh_user}@${host}" probe >/tmp/vps_radar_test.out 2>/dev/null; then
    echo -e "${GREEN}[ OK ] 连通成功！探针返回摘要：${RESET}"
    head -n 4 /tmp/vps_radar_test.out
    rm -f /tmp/vps_radar_test.out
  else
    echo -e "${YELLOW}[WARN] SSH 连通测试未通过，请确认目标机已执行步骤 1 命令且防火墙放行端口 ${port}。${RESET}"
    read -r -p "仍然强行写入配置吗? [y/N]: " force_add
    [[ "${force_add,,}" == "y" ]] || return
  fi

  "$PY_BIN" - "$NODES_FILE" "$alias_name" "$label" "$host" "$port" "$ssh_user" <<'PYEOF'
import json, sys
from pathlib import Path
p = Path(sys.argv[1])
cfg = json.loads(p.read_text(encoding="utf-8"))
cfg.setdefault("nodes", []).append({
    "alias": sys.argv[2],
    "label": sys.argv[3].strip(),
    "host": sys.argv[4].strip(),
    "port": int(sys.argv[5]),
    "ssh_user": sys.argv[6].strip(),
    "display_ip": "",
    "local": False,
})
p.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
PYEOF

  restart_service
  echo -e "${GREEN}🎉 已添加节点并重启服务！${RESET}"
}

manage_nodes() {
  echo ""
  "$PY_BIN" - "$NODES_FILE" <<'PYEOF'
import json, sys
from pathlib import Path
cfg = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
for idx, n in enumerate(cfg.get("nodes", []), 1):
    name = n.get("label") or "(自动主机名)"
    kind = "本机" if n.get("local") else f"{n.get('host')}:{n.get('port', 22)}"
    print(f"  [{idx}] {n.get('alias')}  | 名称: {name}  | 目标: {kind}")
PYEOF
  echo ""
  read -r -p "输入要操作的节点编号 (回车取消): " idx
  [[ -n "$idx" ]] || return
  echo "  a) 修改自定义名称（留空恢复使用主机名）"
  echo "  b) 手动指定展示 IP（留空恢复自动获取）"
  echo "  d) 删除该节点"
  read -r -p "选择操作 [a/b/d]: " act
  case "$act" in
    a)
      read -r -p "新的自定义名称（直接回车表示恢复自动主机名）: " new_label
      "$PY_BIN" - "$NODES_FILE" "$idx" "$new_label" <<'PYEOF'
import json, sys
from pathlib import Path
p = Path(sys.argv[1])
cfg = json.loads(p.read_text(encoding="utf-8"))
i = int(sys.argv[2]) - 1
cfg["nodes"][i]["label"] = sys.argv[3].strip()
p.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
PYEOF
      restart_service
      echo -e "${GREEN}已更新名称并重启服务。${RESET}"
      ;;
    b)
      read -r -p "新的展示 IP（直接回车表示恢复自动获取）: " new_ip
      "$PY_BIN" - "$NODES_FILE" "$idx" "$new_ip" <<'PYEOF'
import json, sys
from pathlib import Path
p = Path(sys.argv[1])
cfg = json.loads(p.read_text(encoding="utf-8"))
i = int(sys.argv[2]) - 1
cfg["nodes"][i]["display_ip"] = sys.argv[3].strip()
p.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
PYEOF
      restart_service
      echo -e "${GREEN}已更新展示 IP 并重启服务。${RESET}"
      ;;
    d)
      "$PY_BIN" - "$NODES_FILE" "$idx" <<'PYEOF'
import json, sys
from pathlib import Path
p = Path(sys.argv[1])
cfg = json.loads(p.read_text(encoding="utf-8"))
i = int(sys.argv[2]) - 1
removed = cfg["nodes"].pop(i)
p.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(f"已删除节点: {removed.get('alias')}")
PYEOF
      restart_service
      ;;
  esac
}

edit_local_services() {
  echo ""
  read -r -p "请输入本机要监控的服务名（逗号分隔，如 nginx,docker，留空清空）: " svcs
  bash "${INSTALL_DIR}/install-probe.sh" --local-only --services "$svcs"
  restart_service
  echo -e "${GREEN}本机监控服务已更新！${RESET}"
}

toggle_mask_ip() {
  "$PY_BIN" - "$NODES_FILE" <<'PYEOF'
import json, sys
from pathlib import Path
p = Path(sys.argv[1])
cfg = json.loads(p.read_text(encoding="utf-8"))
cfg["mask_ip"] = not bool(cfg.get("mask_ip", False))
p.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print("当前 IP 显示模式已切换为:", "录屏脱敏 (x.x.*.*)" if cfg["mask_ip"] else "完整显示")
PYEOF
  restart_service
}

install_cloudflared() {
  if command -v cloudflared >/dev/null 2>&1; then
    echo -e "${GREEN}已检测到 cloudflared: $(cloudflared --version | head -n 1)${RESET}"
    return
  fi
  echo -e "${CYAN}正在自动检测架构并安装 cloudflared...${RESET}"
  local arch
  case "$(uname -m)" in
    x86_64|amd64)  arch="amd64" ;;
    aarch64|arm64) arch="arm64" ;;
    *) echo -e "${RED}暂不支持的 CPU 架构: $(uname -m)${RESET}"; return 1 ;;
  esac
  curl -fsSL "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-${arch}" -o /usr/local/bin/cloudflared
  chmod 755 /usr/local/bin/cloudflared
  echo -e "${GREEN}[ OK ] cloudflared (${arch}) 安装完成！${RESET}"
}

setup_https_exposure() {
  echo ""
  echo "请选择公网 HTTPS 暴露方式："
  echo "  1. 绑定 Cloudflare Tunnel（推荐：有域名、免费自动 HTTPS、隐藏源站 IP）"
  echo "  2. 开启免域名临时 HTTPS 试玩链接（Cloudflare Quick Tunnel，适合纯小白先体验）"
  echo "  3. 查看 Caddy / Nginx 反向代理参考配置"
  echo "  0. 返回"
  read -r -p "请选择 [0-3]: " ch
  case "$ch" in
    1)
      install_cloudflared || return
      echo ""
      echo "请在 Cloudflare Zero Trust -> Networks -> Tunnels 新建 Tunnel，"
      echo "将 Public Hostname 指向: http://127.0.0.1:${LISTEN_PORT}"
      read -r -p "粘贴 Cloudflare 提供的 Tunnel Token (eyJ...): " cf_token
      [[ -n "$cf_token" ]] || return
      cloudflared service install "$cf_token"
      echo -e "${GREEN}🎉 Cloudflare Tunnel 已安装为系统服务！稍等 10 秒即可用你的域名访问。${RESET}"
      ;;
    2)
      install_cloudflared || return
      local token
      token="$(cat "$TOKEN_FILE")"
      echo -e "${YELLOW}即将启动临时 HTTPS 隧道（按 Ctrl+C 停止）：${RESET}"
      echo -e "获得 *.trycloudflare.com 链接后，拼接路径即可填入客户端："
      echo -e "${GREEN}<临时域名>/api/nodes-status?token=${token}${RESET}\n"
      cloudflared tunnel --url "http://127.0.0.1:${LISTEN_PORT}"
      ;;
    3)
      cat <<EOF

=== Caddyfile 示例（4 行自动申请免费 HTTPS 证书）===
monitor.example.com {
    reverse_proxy 127.0.0.1:${LISTEN_PORT}
}

=== Nginx 示例 ===
location /api/nodes-status {
    proxy_pass http://127.0.0.1:${LISTEN_PORT};
    proxy_set_header Host \$host;
}
EOF
      ;;
  esac
}

show_client_info() {
  local token
  token="$(cat "$TOKEN_FILE")"
  echo ""
  echo "----------------------------------------------------"
  echo -e "接口路径 : ${GREEN}/api/nodes-status?token=${token}${RESET}"
  echo -e "完整示例 : ${CYAN}https://你的域名/api/nodes-status?token=${token}${RESET}"
  echo -e "本机测试 : http://127.0.0.1:${LISTEN_PORT}/api/nodes-status?token=${token}"
  echo "----------------------------------------------------"
  read -r -p "是否需要重置随机 Token? [y/N]: " reset_t
  if [[ "${reset_t,,}" == "y" ]]; then
    openssl rand -hex 24 > "$TOKEN_FILE"
    chmod 600 "$TOKEN_FILE"
    echo -e "${GREEN}Token 已重置为: $(cat "$TOKEN_FILE")${RESET}"
  fi
}

service_ops() {
  echo ""
  echo "  1. 重启服务"
  echo "  2. 查看最近 30 行运行日志"
  echo "  0. 返回"
  read -r -p "请选择 [0-2]: " op
  case "$op" in
    1) restart_service && echo -e "${GREEN}服务已重启。${RESET}" ;;
    2)
      if command -v journalctl >/dev/null 2>&1; then
        journalctl -u vps-monitor -n 30 --no-pager
      else
        tail -n 30 /var/log/vps-monitor.log 2>/dev/null || echo "暂无日志文件"
      fi
      ;;
  esac
}

uninstall_all() {
  read -r -p "确定要彻底卸载 VPS Radar 服务端吗？(不会删除你的其他数据) [y/N]: " ans
  [[ "${ans,,}" == "y" ]] || return
  if command -v systemctl >/dev/null 2>&1; then
    systemctl disable --now vps-monitor 2>/dev/null || true
    rm -f /etc/systemd/system/vps-monitor.service
    systemctl daemon-reload
  elif command -v rc-service >/dev/null 2>&1; then
    rc-service vps-monitor stop 2>/dev/null || true
    rc-update del vps-monitor default 2>/dev/null || true
    rm -f /etc/init.d/vps-monitor
  fi
  rm -rf "$INSTALL_DIR" "$PROBE_PATH" /usr/local/bin/vps-radar
  echo -e "${GREEN}VPS Radar 服务端已彻底卸载。${RESET}"
  exit 0
}

while true; do
  clear 2>/dev/null || true
  if is_running; then
    ST_STR="${GREEN}● 运行中${RESET}"
  else
    ST_STR="${RED}● 已停止${RESET}"
  fi
  IFS="|" read -r NODE_CNT IP_MODE <<< "$(get_summary)"

  echo "===================================================="
  printf "          ${BOLD}VPS Radar 管理面板  v1.0.0${RESET}\n"
  printf "  状态: %b | 节点数: %s | IP模式: %s\n" "$ST_STR" "$NODE_CNT" "$IP_MODE"
  echo "===================================================="
  echo "  [单机 & 节点管理]"
  echo "  1. 查看所有节点实时状态 (名称 / IP / 负载 / 内存 / 磁盘)"
  echo "  2. 添加远程被监控 VPS (自动生成 10 秒一键探针命令)"
  echo "  3. 修改 / 删除已有节点 (自定义名称 / 手动 IP)"
  echo "  4. 修改本机监控的系统服务 (nginx / docker / caddy 等)"
  echo ""
  echo "  [安全 & 网络接入]"
  echo "  5. 切换 IP 显示模式 (完整 IP <-> 录屏脱敏 x.x.*.*)"
  echo "  6. 配置公网 HTTPS 暴露 (Cloudflare Tunnel / 临时试玩 / Caddy)"
  echo "  7. 查看客户端配置信息 (API 地址 / Token / 重置 Token)"
  echo ""
  echo "  [服务运维]"
  echo "  8. 重启服务 / 查看实时日志"
  echo "  9. 彻底卸载 VPS Radar 服务端"
  echo "  0. 退出"
  echo "===================================================="
  read -r -p "请输入选项 [0-9]: " choice
  case "$choice" in
    1) view_status; pause ;;
    2) add_remote_node; pause ;;
    3) manage_nodes; pause ;;
    4) edit_local_services; pause ;;
    5) toggle_mask_ip; pause ;;
    6) setup_https_exposure; pause ;;
    7) show_client_info; pause ;;
    8) service_ops; pause ;;
    9) uninstall_all ;;
    0) exit 0 ;;
    *) echo -e "${YELLOW}无效选项，请重新输入。${RESET}"; sleep 1 ;;
  esac
done
