// iOS Scriptable 原生暗黑 VPS 监控桌面小组件（现行多语言版）
// 注：原生独立 iOS App 正在筹备上架 App Store，敬请期待！当前可先用免费 Scriptable 零门槛体验。

const API_URL = "https://monitor.example.com/api/nodes-status?token=YOUR_48_CHAR_TOKEN";
const DASHBOARD_URL = "https://monitor.example.com";
// 语言设置: "auto"（自动跟随 iOS 系统语言）| "zh" | "en"
const LANG = "auto";

const I18N = {
  zh: {
    title: "VPS 实时雷达",
    failTitle: "⚠️ VPS 监控拉取失败",
    failHint: "请检查接口地址与密钥",
    offline: "离线",
    cpu: "处理器",
    mem: "内存",
    disk: "磁盘",
  },
  en: {
    title: "VPS Live Radar",
    failTitle: "⚠️ Fetch Failed",
    failHint: "Check API URL & Token",
    offline: "Offline",
    cpu: "CPU",
    mem: "MEM",
    disk: "DISK",
  },
};

function getLocale() {
  if (LANG === "zh" || LANG === "en") return I18N[LANG];
  const devLang = (Device.language() || "zh").toLowerCase();
  return devLang.startsWith("zh") ? I18N.zh : I18N.en;
}

async function fetchStatus() {
  const req = new Request(API_URL);
  req.timeoutInterval = 8;
  req.headers = { "User-Agent": "iOS-VPS-Radar/1.2" };
  return await req.loadJSON();
}

function createWidget(data, errMsg) {
  const t = getLocale();
  const w = new ListWidget();
  w.url = DASHBOARD_URL;
  w.refreshAfterDate = new Date(Date.now() + 5 * 60 * 1000);
  w.setPadding(14, 16, 14, 16);

  const bg = new LinearGradient();
  bg.locations = [0, 1];
  bg.colors = [new Color("#141416"), new Color("#1c1c1e")];
  w.backgroundGradient = bg;

  if (errMsg || !data || !data.nodes) {
    const titleErr = w.addText(t.failTitle);
    titleErr.textColor = new Color("#ff453a");
    titleErr.font = Font.semiboldSystemFont(13);
    w.addSpacer(6);
    const sub = w.addText(String(errMsg || t.failHint));
    sub.textColor = new Color("#8e8e93");
    sub.font = Font.systemFont(11);
    return w;
  }

  const allOk = data.online_count === data.total_count;

  const hdr = w.addStack();
  hdr.centerAlignContent();
  const dot = hdr.addText("● ");
  dot.textColor = new Color(allOk ? "#30d158" : "#ff453a");
  dot.font = Font.boldSystemFont(11);

  const title = hdr.addText(`${t.title} (${data.online_count}/${data.total_count})`);
  title.textColor = new Color("#f2f2f7");
  title.font = Font.semiboldSystemFont(13);

  hdr.addSpacer();
  const tm = hdr.addText(data.updated_at || "");
  tm.textColor = new Color("#8e8e93");
  tm.font = Font.systemFont(10);

  w.addSpacer(8);

  const maxNodes = config.widgetFamily === "medium" ? 3 : 5;
  const nodes = data.nodes.slice(0, maxNodes);

  for (let i = 0; i < nodes.length; i++) {
    const n = nodes[i];
    const card = w.addStack();
    card.layoutVertically();
    card.backgroundColor = new Color("#ffffff", 0.06);
    card.cornerRadius = 10;
    card.setPadding(7, 10, 7, 10);

    const row1 = card.addStack();
    row1.centerAlignContent();
    const nd = row1.addText(n.online ? "● " : "✕ ");
    nd.textColor = new Color(n.online ? "#30d158" : "#ff453a");
    nd.font = Font.boldSystemFont(9);

    const nm = row1.addText(n.label || n.hostname || n.alias || "VPS");
    nm.textColor = new Color("#f2f2f7");
    nm.font = Font.semiboldSystemFont(12);
    nm.lineLimit = 1;

    if (n.ip && n.ip !== "-") {
      row1.addSpacer(5);
      const ipTxt = row1.addText(n.ip);
      ipTxt.textColor = new Color("#8e8e93");
      ipTxt.font = Font.regularMonospacedSystemFont(9.5);
      ipTxt.lineLimit = 1;
    }

    row1.addSpacer();
    const rtt = row1.addText(n.online ? `${n.rtt_ms} ms` : t.offline);
    rtt.textColor = new Color("#aeaeb2");
    rtt.font = Font.systemFont(10);

    if (n.online) {
      card.addSpacer(3);
      const cores = n.cores || 1;
      const cpu = Math.min(100, ((n.load1 || 0) / cores) * 100).toFixed(1);
      const memG = Math.max(1, Math.round((n.mem_total || 1024) / 1024));
      const mem = n.mem_total ? Math.min(100, (n.mem_used / n.mem_total) * 100).toFixed(1) : "0.0";
      const diskT = (n.disk_text || "-/-").split("/")[1] || "-";

      const netSuffix = (n.net_rx_text || n.net_tx_text)
        ? `  ·  ↓${n.net_rx_text || "0 B/s"} ↑${n.net_tx_text || "0 B/s"}`
        : "";
      const mLine = card.addText(
        `${t.cpu} ${cores}C ${cpu}%  ·  ${t.mem} ${memG}G ${mem}%  ·  ${t.disk} ${diskT} ${n.disk_pct}%${netSuffix}`
      );
      mLine.textColor = new Color("#d1d1d6");
      mLine.font = Font.regularMonospacedSystemFont(9.5);
      mLine.lineLimit = 1;
    }

    if (i < nodes.length - 1) w.addSpacer(6);
  }

  return w;
}

let data = null;
let err = null;
try {
  data = await fetchStatus();
} catch (e) {
  err = e;
}

const widget = createWidget(data, err);
if (config.runsInWidget) {
  Script.setWidget(widget);
} else {
  await widget.presentLarge();
}
Script.complete();
