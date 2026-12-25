// VPS 实时雷达 - Mac 桌面小组件（支持自动跟随系统语言 / 手动指定 zh 或 en）
// 可在下方 LANG 设置为 "auto" | "zh" | "en"
const LANG = "auto";

export const command = "/usr/bin/python3 vps-monitor.widget/fetch_vps.py";
export const refreshFrequency = 60000;

export const className = `
  top: 0; left: 0; width: 100%; height: 100%;
  pointer-events: none;
  color: #e2e8f0;
  font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "SF Pro Text", sans-serif;
  user-select: none;
  z-index: 1;
`;

const I18N = {
  zh: {
    title: "VPS 实时雷达",
    connecting: "🔄 正在连接 VPS 实时雷达...",
    parseErr: "⚠️ 接口返回异常，请检查 API 地址与密钥",
    updated: "更新于",
    dragTip: "按住标题栏自由拖动，双击复位",
    offline: "离线",
    cpu: "处理器",
    mem: "内存",
    disk: "磁盘",
  },
  en: {
    title: "VPS Live Radar",
    connecting: "🔄 Connecting to VPS Radar...",
    parseErr: "⚠️ Invalid API response. Check API URL & Token",
    updated: "Updated",
    dragTip: "Drag header to move, double-click to reset",
    offline: "Offline",
    cpu: "CPU",
    mem: "MEM",
    disk: "DISK",
  },
};

function getLocale() {
  if (LANG === "zh" || LANG === "en") return I18N[LANG];
  const sysLang = (typeof navigator !== "undefined" && navigator.language) ? navigator.language.toLowerCase() : "zh";
  return sysLang.startsWith("zh") ? I18N.zh : I18N.en;
}

const STORAGE_KEY = "vps_radar_widget_pos_v1";
const WIDGET_WIDTH = 408;

function getSavedPos() {
  const def = {
    x: Math.max(20, (typeof window !== "undefined" ? window.innerWidth : 1440) - WIDGET_WIDTH - 24),
    y: 44,
  };
  try {
    const p = JSON.parse(localStorage.getItem(STORAGE_KEY) || "null");
    if (p && typeof p.x === "number" && typeof p.y === "number") return p;
  } catch (e) {}
  return def;
}

function resetPos(e) {
  const card = e.currentTarget.closest("[data-vps-card='1']");
  if (!card) return;
  const x = Math.max(20, window.innerWidth - WIDGET_WIDTH - 24);
  const y = 44;
  card.style.left = `${x}px`;
  card.style.top = `${y}px`;
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify({ x, y }));
  } catch (err) {}
}

function handleDragStart(e) {
  if (e.button !== 0) return;
  const card = e.currentTarget.closest("[data-vps-card='1']");
  if (!card) return;
  e.preventDefault();
  const rect = card.getBoundingClientRect();
  const ox = e.clientX - rect.left;
  const oy = e.clientY - rect.top;
  const onMove = (ev) => {
    const nx = Math.min(Math.max(0, window.innerWidth - card.offsetWidth), Math.max(0, ev.clientX - ox));
    const ny = Math.min(Math.max(28, window.innerHeight - card.offsetHeight), Math.max(28, ev.clientY - oy));
    card.style.left = `${nx}px`;
    card.style.top = `${ny}px`;
  };
  const onUp = () => {
    window.removeEventListener("mousemove", onMove);
    window.removeEventListener("mouseup", onUp);
    const r = card.getBoundingClientRect();
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify({ x: Math.round(r.left), y: Math.round(r.top) }));
    } catch (err) {}
  };
  window.addEventListener("mousemove", onMove);
  window.addEventListener("mouseup", onUp);
}

const styles = {
  card: {
    position: "fixed",
    width: `${WIDGET_WIDTH}px`,
    pointerEvents: "auto",
    background: "rgba(22, 22, 24, 0.82)",
    backdropFilter: "blur(28px) saturate(140%)",
    WebkitBackdropFilter: "blur(28px) saturate(140%)",
    borderRadius: "22px",
    border: "1px solid rgba(255, 255, 255, 0.16)",
    boxShadow: "0 12px 32px rgba(0, 0, 0, 0.36)",
    padding: "16px 18px",
  },
  header: {
    display: "flex",
    alignItems: "center",
    justifyContent: "space-between",
    marginBottom: "11px",
    paddingBottom: "9px",
    borderBottom: "1px solid rgba(255, 255, 255, 0.09)",
    cursor: "grab",
  },
  nodeBox: {
    background: "rgba(255, 255, 255, 0.06)",
    borderRadius: "13px",
    padding: "9px 12px",
    border: "1px solid rgba(255, 255, 255, 0.09)",
  },
  barsRow: { display: "grid", gridTemplateColumns: "1fr 1fr 1fr", gap: "10px", marginBottom: "7px" },
};

function barColor(pct) {
  if (pct >= 85) return "#ff453a";
  if (pct >= 65) return "#ffd60a";
  return "rgba(255, 255, 255, 0.78)";
}

function renderBar(label, pct, detail) {
  return (
    <div>
      <div style={{ display: "flex", justifyContent: "space-between", fontSize: "10px", color: "rgba(255,255,255,0.78)", marginBottom: "4px" }}>
        <span>{label}</span>
        <span>{detail}</span>
      </div>
      <div style={{ height: "4px", borderRadius: "999px", background: "rgba(255,255,255,0.12)", overflow: "hidden" }}>
        <div style={{ width: `${Math.max(4, Math.min(100, pct))}%`, height: "100%", background: barColor(pct), borderRadius: "999px" }} />
      </div>
    </div>
  );
}

export const render = ({ output, error }) => {
  const t = getLocale();
  const pos = getSavedPos();
  const cardStyle = { ...styles.card, left: `${pos.x}px`, top: `${pos.y}px` };

  if (error || !output) {
    return (
      <div data-vps-card="1" style={cardStyle}>
        <div style={styles.header} onMouseDown={handleDragStart} onDoubleClick={resetPos}>
          {t.connecting}
        </div>
      </div>
    );
  }

  let data;
  try {
    data = JSON.parse(output);
  } catch (e) {
    return (
      <div data-vps-card="1" style={cardStyle}>
        <div style={styles.header} onMouseDown={handleDragStart}>{t.parseErr}</div>
      </div>
    );
  }

  const allOk = data.online_count === data.total_count;

  return (
    <div data-vps-card="1" style={cardStyle}>
      <div style={styles.header} onMouseDown={handleDragStart} onDoubleClick={resetPos} title={t.dragTip}>
        <div style={{ fontSize: "13px", fontWeight: 600, color: "rgba(255,255,255,0.92)", display: "flex", alignItems: "center", gap: "7px" }}>
          <span style={{ width: "7px", height: "7px", borderRadius: "50%", background: allOk ? "#30d158" : "#ff453a", display: "inline-block" }} />
          <span>{t.title} ({data.online_count}/{data.total_count})</span>
        </div>
        <div style={{ fontSize: "11px", color: "rgba(255,255,255,0.62)" }}>{t.updated} {data.updated_at}</div>
      </div>

      {data.nodes.map((n, idx) => {
        const cores = n.cores || 1;
        const cpuPct = Math.min(100, ((n.load1 || 0) / cores) * 100);
        const memG = Math.max(1, Math.round((n.mem_total || 1024) / 1024));
        const memPct = n.mem_total ? Math.min(100, (n.mem_used / n.mem_total) * 100) : 0;
        const diskTotal = (n.disk_text || "-/-").split("/")[1] || "-";
        const svcs = Object.entries(n.services || {});
        const ipText = n.ip && n.ip !== "-" ? n.ip : "";

        return (
          <div key={n.alias || idx} style={{ ...styles.nodeBox, marginBottom: idx === data.nodes.length - 1 ? 0 : "8px" }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline", marginBottom: "6px", gap: "8px" }}>
              <div style={{ display: "flex", alignItems: "baseline", gap: "7px", minWidth: 0 }}>
                <span style={{ fontSize: "12.5px", fontWeight: 600, color: n.online ? "rgba(255,255,255,0.92)" : "#ff6961", whiteSpace: "nowrap" }}>
                  {n.online ? "●" : "✕"} {n.label || n.hostname}
                </span>
                {ipText && (
                  <span style={{ fontSize: "10.5px", fontFamily: "SF Mono, Menlo, monospace", color: "rgba(255,255,255,0.52)", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                    {ipText}
                  </span>
                )}
              </div>
              <span style={{ fontSize: "11px", color: "rgba(255,255,255,0.72)", whiteSpace: "nowrap" }}>
                {n.online ? `${n.rtt_ms} ms` : t.offline}
              </span>
            </div>

            {n.online && (
              <div>
                <div style={{ ...styles.barsRow, marginBottom: (svcs.length > 0 || n.net_rx_text || n.net_tx_text) ? "7px" : 0 }}>
                  {[
                    renderBar(`${t.cpu} ${cores}C`, cpuPct, `${cpuPct.toFixed(1)}%`),
                    renderBar(`${t.mem} ${memG}G`, memPct, `${memPct.toFixed(1)}%`),
                    renderBar(`${t.disk} ${diskTotal}`, n.disk_pct, `${n.disk_pct}%`),
                  ]}
                </div>
                {(svcs.length > 0 || n.net_rx_text || n.net_tx_text) && (
                  <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: "8px", flexWrap: "wrap" }}>
                    <div style={{ display: "flex", flexWrap: "wrap", gap: "5px" }}>
                      {svcs.map(([name, ok]) => (
                        <span
                          key={name}
                          style={{
                            fontSize: "10px",
                            padding: "2px 7px",
                            borderRadius: "999px",
                            background: ok ? "rgba(255,255,255,0.10)" : "rgba(255,69,58,0.22)",
                            color: ok ? "rgba(255,255,255,0.88)" : "#ff6961",
                            border: "1px solid rgba(255,255,255,0.10)",
                          }}
                        >
                          {ok ? "●" : "✕"} {name}
                        </span>
                      ))}
                    </div>
                    {(n.net_rx_text || n.net_tx_text) && (
                      <div style={{ fontSize: "10px", fontFamily: "Menlo, monospace", color: "rgba(255,255,255,0.72)", whiteSpace: "nowrap" }}>
                        ↓ {n.net_rx_text || "0 B/s"} &nbsp; ↑ {n.net_tx_text || "0 B/s"}
                      </div>
                    )}
                  </div>
                )}
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
};
