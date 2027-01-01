/* Shared Terminal Pro kit. Read-only research UI helpers; journal POST lives in journal.js. */

export const PAGES = [
  { id: "home", label: "Home", href: "/static/proto/dir-ab/index.html", key: "1" },
  { id: "ticker", label: "Ticker", href: "./ticker.html", key: "2" },
  { id: "ideas", label: "Ideas", href: "./ideas.html", key: "3" },
  { id: "journal", label: "Journal", href: "./journal.html", key: "4" },
  { id: "data", label: "Data", href: "./data.html", key: "5" },
];

export const PILLAR_KEYS = ["p1_flow", "p2_price", "p3_catalyst", "p4_inflect"];
export const PILLAR_META = {
  p1_flow: { short: "P1", name: "Capital Flows In" },
  p2_price: { short: "P2", name: "Price Action Confirms" },
  p3_catalyst: { short: "P3", name: "Catalyst Significance" },
  p4_inflect: { short: "P4", name: "Business Inflection" },
};
export const PILLAR_IDS = [
  "capital_flows",
  "price_action_confirms",
  "catalyst_significance",
  "business_about_to_inflect",
];

export const IWM_SEED = {
  status: "ok",
  as_of: "2026-12-30",
  close: 262.45,
  sma200: 280.65,
  gap_pct: -6.48,
  gate_open: false,
  state: "CASH",
  days_in_current_state: 33,
  history: [
    281.34, 277.7, 277.57, 278.94, 277.9, 276.7, 271.37, 275.08, 270.44, 271.28,
    275.78, 276.48, 276.67, 275.75, 276.99, 280.18, 281.29, 284.01, 279.33, 279.14,
    279.79, 284.02, 270.98, 273.67, 282.51, 280.58, 283.09, 278.44, 277.54, 272.94,
    269.05, 270.12, 264.22, 256.61, 265.74, 267.14, 268.87, 273.79, 273.6, 275.52,
    276.97, 276.71, 275.8, 271.44, 270.49, 272.44, 264.13, 263.25, 260.92, 256.57,
    258.54, 264.92, 266.81, 267.59, 265.58, 266.82, 268.07, 267.21, 266.58, 262.45,
  ].map((close) => ({ close })),
};

const LS_PREFIX = "ol_terminal_cache_v1:";
const headerState = {
  activePage: "home",
  paletteOpen: false,
  paletteIdx: 0,
  getTickers: () => [],
  actions: [],
  iwm: IWM_SEED,
};

export function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (ch) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;",
  }[ch]));
}

export function formatMoney(value) {
  if (value === null || value === undefined || value === "") return "—";
  const n = Number(value);
  return Number.isFinite(n) ? `$${n.toFixed(2)}` : "—";
}

export function formatPct(value, digits = 1) {
  if (value === null || value === undefined || value === "") return "—";
  const n = Number(value);
  if (!Number.isFinite(n)) return "—";
  return `${n > 0 ? "+" : ""}${n.toFixed(digits)}%`;
}

export function formatDate(value) {
  if (!value) return "—";
  const text = String(value).slice(0, 10);
  return /^\d{4}-\d{2}-\d{2}$/.test(text) ? text : String(value);
}

export function daysUntil(dateStr) {
  if (!dateStr) return null;
  const raw = String(dateStr).slice(0, 10);
  const d = new Date(`${raw}T00:00:00`);
  if (Number.isNaN(d.getTime())) return null;
  const now = new Date();
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  return Math.round((d - today) / 86400000);
}

export function readCache(path) {
  try {
    const raw = window.localStorage?.getItem(LS_PREFIX + path);
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    return parsed && parsed.data !== undefined ? parsed : null;
  } catch {
    return null;
  }
}

function writeCache(path, out) {
  try {
    window.localStorage?.setItem(
      LS_PREFIX + path,
      JSON.stringify({ ok: out.ok, status: out.status, data: out.data, saved_at: Date.now() }),
    );
  } catch {
    /* quota / private mode */
  }
}

function authHeaders(extra = {}) {
  const headers = { Accept: "application/json", ...extra };
  const key = (
    window.localStorage?.getItem("tradingbot.api_key")
    || window.localStorage?.getItem("tb_operator_key")
    || ""
  ).trim();
  if (key) headers["X-API-Key"] = key;
  return headers;
}

export function unwrapEnvelope(json, httpOk) {
  if (json && typeof json === "object" && Object.prototype.hasOwnProperty.call(json, "ok")) {
    return {
      ok: Boolean(json.ok) && httpOk,
      data: json.data ?? null,
      error: json.error || json.detail || null,
    };
  }
  if (json && typeof json === "object" && json.detail && !httpOk) {
    return { ok: false, data: null, error: String(json.detail) };
  }
  return { ok: httpOk, data: json ?? null, error: httpOk ? null : "request_failed" };
}

export async function apiFetch(url, options = {}) {
  const timeoutMs = Number(options.timeoutMs ?? 6000);
  const method = String(options.method || "GET").toUpperCase();
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), timeoutMs);
  try {
    const headers = authHeaders(options.headers || {});
    let body = options.body;
    if (body && typeof body === "object" && !(body instanceof FormData)) {
      headers["Content-Type"] = "application/json";
      body = JSON.stringify(body);
    }
    const res = await fetch(url, {
      method,
      credentials: "same-origin",
      headers,
      body: method === "GET" || method === "HEAD" ? undefined : body,
      signal: ctrl.signal,
    });
    let json = null;
    try {
      json = await res.json();
    } catch {
      json = null;
    }
    const unwrapped = unwrapEnvelope(json, res.ok);
    const out = {
      ok: unwrapped.ok,
      status: res.status,
      data: unwrapped.data,
      error: unwrapped.error || (!res.ok ? `HTTP ${res.status}` : null),
    };
    if (method === "GET" && out.ok) writeCache(url, out);
    return out;
  } catch (err) {
    const aborted = err && (err.name === "AbortError" || String(err).includes("AbortError"));
    return {
      ok: false,
      status: 0,
      data: null,
      error: aborted ? "timeout" : String(err?.name || err),
    };
  } finally {
    clearTimeout(timer);
  }
}

export function renderSvgSparkline(values, { width = 64, height = 20, color = "#10b981", fill = false } = {}) {
  const nums = (values || []).map(Number).filter(Number.isFinite);
  if (nums.length < 2) {
    return `<svg width="${width}" height="${height}" viewBox="0 0 ${width} ${height}" aria-hidden="true"><line x1="2" y1="${height / 2}" x2="${width - 2}" y2="${height / 2}" stroke="rgba(148,163,184,0.25)" stroke-dasharray="3 3" stroke-width="1.5"/></svg>`;
  }
  const min = Math.min(...nums);
  const max = Math.max(...nums);
  const span = Math.max(1e-6, max - min);
  const pts = nums.map((v, i) => {
    const x = (i / (nums.length - 1)) * (width - 4) + 2;
    const y = height - 3 - ((v - min) / span) * (height - 6);
    return [x.toFixed(1), y.toFixed(1)];
  });
  const line = pts.map((p) => p.join(",")).join(" ");
  const last = pts[pts.length - 1];
  return `<svg width="${width}" height="${height}" viewBox="0 0 ${width} ${height}" class="sparkline" aria-hidden="true">
    ${fill ? `<polygon points="2,${height} ${line} ${width - 2},${height}" fill="${color}" fill-opacity="0.14"/>` : ""}
    <polyline points="${line}" fill="none" stroke="${color}" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"/>
    <circle cx="${last[0]}" cy="${last[1]}" r="2.3" fill="${color}"/>
  </svg>`;
}

function zonePositionPct(row) {
  const stop = Number(row.stop);
  const trim = Number(row.trim ?? row.target);
  const buyLow = Number(row.buyLow ?? row.entry ?? stop);
  const buyHigh = Number(row.buyHigh ?? row.entry ?? trim);
  if (!Number.isFinite(stop) || !Number.isFinite(trim)) {
    return { stopPct: 10, buyLowPct: 35, buyHighPct: 52, trimPct: 90, pricePct: null };
  }
  const lo = Math.min(stop, buyLow) * 0.94;
  const hi = Math.max(trim, buyHigh) * 1.05;
  const span = Math.max(0.01, hi - lo);
  const clamp = (v) => Math.max(2, Math.min(98, ((v - lo) / span) * 100));
  const last = Number(row.last ?? row.current);
  return {
    stopPct: clamp(stop),
    buyLowPct: clamp(buyLow),
    buyHighPct: clamp(buyHigh),
    trimPct: clamp(trim),
    pricePct: Number.isFinite(last) ? clamp(last) : null,
  };
}

export function renderZoneBar(row) {
  const pos = zonePositionPct(row || {});
  return `<div class="zone-cell">
    <div class="zone-track">
      <div class="zone-buy-band" style="left:${pos.buyLowPct}%;width:${Math.max(4, pos.buyHighPct - pos.buyLowPct)}%"></div>
      <div class="zone-mark stop" style="left:${pos.stopPct}%" title="Stop ${formatMoney(row?.stop)}"></div>
      <div class="zone-mark trim" style="left:${pos.trimPct}%" title="Target ${formatMoney(row?.trim ?? row?.target)}"></div>
      ${pos.pricePct !== null ? `<div class="zone-price-dot" style="left:${pos.pricePct}%"></div>` : ""}
    </div>
    <div class="zone-meta-row mono">
      <span>S ${formatMoney(row?.stop)}</span>
      <span>E ${formatMoney(row?.entry ?? row?.buyLow)}</span>
      <span>T ${formatMoney(row?.trim ?? row?.target)}</span>
    </div>
  </div>`;
}

function pillarState(info) {
  if (!info) return "unmeasured";
  if (typeof info === "string") return info;
  if (info.state) return info.state;
  if (info.passed === true) return "pass";
  if (info.passed === false && (info.score !== null && info.score !== undefined && info.score !== "")) return "fail";
  if (info.score !== null && info.score !== undefined && info.score !== "") {
    return Number(info.score) >= 4 ? "pass" : "fail";
  }
  return "unmeasured";
}

export function renderPillarChips(pillars) {
  const list = Array.isArray(pillars) ? pillars : [];
  return `<div class="pillar-leds">${PILLAR_KEYS.map((key, i) => {
    const info = list[i] || list.find((p) => p && (p.key === key || p.id === PILLAR_IDS[i])) || {};
    const st = pillarState(info);
    const score = info.score;
    return `<span class="pled ${st}" title="${escapeHtml(PILLAR_META[key].name)}">${PILLAR_META[key].short}${
      score !== null && score !== undefined && score !== "" ? `<i class="pscore">${escapeHtml(score)}</i>` : ""
    }</span>`;
  }).join("")}</div>`;
}

export function renderPillarRadar(pillars, size = 120) {
  const list = Array.isArray(pillars) ? pillars : [];
  const vals = PILLAR_KEYS.map((_, i) => {
    const info = list[i] || {};
    if (info.score !== null && info.score !== undefined && Number.isFinite(Number(info.score))) {
      return Math.max(0.12, Math.min(1, Number(info.score) / 5));
    }
    const st = pillarState(info);
    return st === "pass" ? 1 : st === "fail" ? 0.3 : 0.12;
  });
  const cx = size / 2;
  const cy = size / 2;
  const r = size * 0.36;
  const dirs = [[0, -1], [1, 0], [0, 1], [-1, 0]];
  const poly = vals.map((v, i) => `${(cx + dirs[i][0] * r * v).toFixed(1)},${(cy + dirs[i][1] * r * v).toFixed(1)}`).join(" ");
  const outer = dirs.map(([dx, dy]) => `${(cx + dx * r).toFixed(1)},${(cy + dy * r).toFixed(1)}`).join(" ");
  const mid = dirs.map(([dx, dy]) => `${(cx + dx * r * 0.5).toFixed(1)},${(cy + dy * r * 0.5).toFixed(1)}`).join(" ");
  const labels = ["P1", "P2", "P3", "P4"];
  const labelPos = [[cx, 11], [size - 9, cy + 3], [cx, size - 3], [9, cy + 3]];
  return `<svg width="${size}" height="${size}" viewBox="0 0 ${size} ${size}" class="radar-hero">
    <polygon points="${outer}" fill="none" stroke="rgba(148,163,184,0.22)" stroke-width="1"/>
    <polygon points="${mid}" fill="none" stroke="rgba(148,163,184,0.12)" stroke-dasharray="2 2"/>
    <line x1="${cx}" y1="${cy - r}" x2="${cx}" y2="${cy + r}" stroke="rgba(148,163,184,0.12)"/>
    <line x1="${cx - r}" y1="${cy}" x2="${cx + r}" y2="${cy}" stroke="rgba(148,163,184,0.12)"/>
    <polygon points="${poly}" fill="rgba(16,185,129,0.24)" stroke="#10b981" stroke-width="1.8"/>
    ${vals.map((v, i) => {
      const px = cx + dirs[i][0] * r * v;
      const py = cy + dirs[i][1] * r * v;
      const st = pillarState(list[i] || {});
      const c = st === "pass" ? "#10b981" : st === "fail" ? "#f43f5e" : "#64748b";
      return `<circle cx="${px.toFixed(1)}" cy="${py.toFixed(1)}" r="3.2" fill="${c}"/>`;
    }).join("")}
    ${labels.map((label, i) => `<text x="${labelPos[i][0]}" y="${labelPos[i][1]}" text-anchor="middle" fill="#8b9bb4" font-size="9" font-family="monospace">${label}</text>`).join("")}
  </svg>`;
}

function barDay(t) {
  if (t === null || t === undefined || t === "") return "";
  if (typeof t === "number" || /^\d{9,13}$/.test(String(t))) {
    const n = Number(t);
    return new Date(n > 1e12 ? n : n * 1000).toISOString().slice(0, 10);
  }
  if (typeof t === "object" && t.year) {
    return `${t.year}-${String(t.month).padStart(2, "0")}-${String(t.day).padStart(2, "0")}`;
  }
  return String(t).slice(0, 10);
}

export function renderCandleChart(container, candles, levels = {}, { height = 320 } = {}) {
  if (!container) return null;
  container.innerHTML = "";
  const LWC = window.LightweightCharts;
  if (!LWC) {
    container.innerHTML = '<div class="chart-fallback">Chart library unavailable.</div>';
    return null;
  }
  const chart = LWC.createChart(container, {
    width: container.clientWidth || 640,
    height,
    layout: {
      background: { type: "solid", color: "#0b0f17" },
      textColor: "#94a3b8",
      fontFamily: "'JetBrains Mono', ui-monospace, monospace",
      fontSize: 11,
    },
    grid: {
      vertLines: { color: "rgba(148, 163, 184, 0.06)" },
      horzLines: { color: "rgba(148, 163, 184, 0.07)" },
    },
    rightPriceScale: { borderColor: "rgba(148, 163, 184, 0.14)" },
    timeScale: { borderColor: "rgba(148, 163, 184, 0.14)", timeVisible: false },
  });
  const series = chart.addCandlestickSeries({
    upColor: "#10b981",
    downColor: "#f43f5e",
    borderUpColor: "#10b981",
    borderDownColor: "#f43f5e",
    wickUpColor: "#10b981",
    wickDownColor: "#f43f5e",
  });
  const clean = (candles || [])
    .map((c) => ({
      time: barDay(c.time ?? c.date),
      open: Number(c.open),
      high: Number(c.high),
      low: Number(c.low),
      close: Number(c.close),
    }))
    .filter((c) => c.time && Number.isFinite(c.open) && Number.isFinite(c.close))
    .sort((a, b) => a.time.localeCompare(b.time));
  if (clean.length) series.setData(clean);
  if (levels.stop) series.createPriceLine({ price: Number(levels.stop), color: "#f43f5e", lineWidth: 1.5, lineStyle: 2, axisLabelVisible: true, title: "STOP" });
  if (levels.entry) series.createPriceLine({ price: Number(levels.entry), color: "#10b981", lineWidth: 1.5, lineStyle: 0, axisLabelVisible: true, title: "ENTRY" });
  if (levels.target) series.createPriceLine({ price: Number(levels.target), color: "#f59e0b", lineWidth: 1.5, lineStyle: 2, axisLabelVisible: true, title: "TARGET" });
  chart.timeScale().fitContent();
  const ro = new ResizeObserver(() => {
    if (container.clientWidth > 0) chart.applyOptions({ width: container.clientWidth });
  });
  ro.observe(container);
  return { chart, series, ro };
}

export function renderTimeline(container, items, { selectedId = null, onSelect = null } = {}) {
  if (!container) return;
  const rows = Array.isArray(items) ? items : [];
  if (!rows.length) {
    container.innerHTML = '<span class="empty-badge">NO CATALYST DATES</span>';
    return;
  }
  container.innerHTML = rows.map((item) => {
    const days = item.days;
    const resolved = Boolean(item.resolved);
    const dayLabel = resolved ? "RESOLVED" : days === null || days === undefined ? "TBD" : days < 0 ? `T+${Math.abs(days)}d` : `T-${days}d`;
    const alpha = item.alpha;
    const alphaPill = alpha === null || alpha === undefined || !Number.isFinite(Number(alpha))
      ? ""
      : `<span class="status-pill ${Number(alpha) >= 0 ? "status-win" : "status-loss"}">${formatPct(alpha, 1)}</span>`;
    return `<div class="tl-node ${Number(item.tier) === 1 ? "t1" : ""} ${item.id === selectedId ? "current" : ""}" data-id="${escapeHtml(item.id || item.ticker)}" data-ticker="${escapeHtml(item.ticker || "")}">
      <div class="tl-top"><strong class="mono">${escapeHtml(item.ticker || "—")}</strong><span class="tl-days ${resolved ? "resolved" : ""}">${dayLabel}</span></div>
      <span class="tl-desc" title="${escapeHtml(item.title || "")}">${escapeHtml(item.title || "")}</span>
      <span class="tl-date mono">${escapeHtml(formatDate(item.date))} · T${escapeHtml(item.tier ?? "—")} ${alphaPill}</span>
    </div>`;
  }).join("");
  container.querySelectorAll(".tl-node").forEach((node) => {
    node.addEventListener("click", () => {
      if (typeof onSelect === "function") onSelect(node.dataset.id, node.dataset.ticker);
    });
  });
}

export function setStreamStatus(mode) {
  const el = document.getElementById("liveStatus");
  if (!el) return;
  el.classList.remove("cached", "syncing", "flash");
  if (mode === "cached") {
    el.textContent = "CACHED";
    el.classList.add("cached");
  } else if (mode === "syncing") {
    el.textContent = "SYNCING";
    el.classList.add("syncing");
  } else {
    el.textContent = "LIVE";
    el.classList.add("flash");
  }
}

export function showToast(message, kind = "ok") {
  let host = document.getElementById("toastHost");
  if (!host) {
    host = document.createElement("div");
    host.id = "toastHost";
    host.className = "toast-host";
    document.body.appendChild(host);
  }
  const toast = document.createElement("div");
  toast.className = `toast${kind === "err" ? " err" : ""}`;
  toast.textContent = message;
  host.appendChild(toast);
  setTimeout(() => toast.remove(), 3200);
}

function renderRegime(gate) {
  const pill = document.getElementById("regimePill");
  if (!pill || !gate) return;
  const isOpen = Boolean(gate.gate_open);
  pill.classList.toggle("open", isOpen);
  const stateEl = document.getElementById("regimeState");
  const metaEl = document.getElementById("regimeMeta");
  const sparkEl = document.getElementById("regimeSpark");
  if (stateEl) stateEl.textContent = `IWM ${gate.state || (isOpen ? "OPEN" : "CASH")}`;
  if (metaEl) metaEl.textContent = `${formatMoney(gate.close)} vs ${formatMoney(gate.sma200)} (${formatPct(gate.gap_pct)})`;
  const closes = (gate.history || []).map((h) => Number(h.close ?? h)).filter(Number.isFinite);
  if (sparkEl) sparkEl.innerHTML = renderSvgSparkline(closes, { color: isOpen ? "#10b981" : "#f59e0b" });
}

function ensureChrome() {
  if (!document.getElementById("cmdBar")) {
    const header = document.createElement("header");
    header.id = "cmdBar";
    header.className = "cmd-bar";
    document.body.prepend(header);
  }
  if (!document.getElementById("paletteModal")) {
    const modal = document.createElement("div");
    modal.id = "paletteModal";
    modal.className = "palette-backdrop";
    modal.setAttribute("aria-hidden", "true");
    modal.innerHTML = `<div class="palette-box" role="dialog" aria-label="Command Palette">
      <div class="palette-input-row">
        <span class="palette-ico">⌘</span>
        <input type="text" id="paletteInput" placeholder="Jump to ticker, page, or action…" autocomplete="off" />
        <kbd>Esc</kbd>
      </div>
      <div class="palette-list" id="paletteList"></div>
    </div>`;
    document.body.appendChild(modal);
  }
  if (!document.getElementById("toastHost")) {
    const host = document.createElement("div");
    host.id = "toastHost";
    host.className = "toast-host";
    document.body.appendChild(host);
  }
}

function paletteItems(query) {
  const q = String(query || "").trim().toLowerCase();
  const tickers = (headerState.getTickers() || []).map((row) => {
    const ticker = typeof row === "string" ? row : row.ticker;
    const sub = typeof row === "string" ? "Open ticker hub" : (row.sub || row.catalyst || "Open ticker hub");
    return {
      label: `${ticker} — Ticker`,
      sub,
      run: () => { window.location.href = `./ticker.html?ticker=${encodeURIComponent(ticker)}`; },
    };
  });
  const pages = PAGES.map((p) => ({
    label: `Go: ${p.label}`,
    sub: p.href,
    run: () => { window.location.href = p.href; },
  }));
  const actions = (headerState.actions || []).map((a) => ({ label: a.label, sub: a.sub || "Action", run: a.run }));
  const base = [...tickers, ...pages, ...actions];
  return q ? base.filter((item) => `${item.label} ${item.sub}`.toLowerCase().includes(q)) : base;
}

function renderPalette(query) {
  const items = paletteItems(query);
  if (headerState.paletteIdx >= items.length) headerState.paletteIdx = 0;
  const list = document.getElementById("paletteList");
  if (!list) return;
  list.innerHTML = items.map((item, i) =>
    `<div class="pal-item ${i === headerState.paletteIdx ? "active" : ""}" data-i="${i}"><strong>${escapeHtml(item.label)}</strong><span class="pal-sub">${escapeHtml(item.sub)}</span></div>`,
  ).join("") || '<div class="pal-item"><span class="pal-sub">No matches</span></div>';
  list.querySelectorAll(".pal-item[data-i]").forEach((el) => {
    el.addEventListener("click", () => {
      items[Number(el.dataset.i)]?.run();
      closePalette();
    });
  });
}

export function openPalette() {
  headerState.paletteOpen = true;
  headerState.paletteIdx = 0;
  const modal = document.getElementById("paletteModal");
  const input = document.getElementById("paletteInput");
  modal?.classList.add("open");
  modal?.setAttribute("aria-hidden", "false");
  if (input) input.value = "";
  renderPalette("");
  setTimeout(() => input?.focus(), 20);
}

export function closePalette() {
  headerState.paletteOpen = false;
  const modal = document.getElementById("paletteModal");
  modal?.classList.remove("open");
  modal?.setAttribute("aria-hidden", "true");
}

function goPage(id) {
  const page = PAGES.find((p) => p.id === id);
  if (page) window.location.href = page.href;
}

export function mountHeader({ activePage = "home", getTickers = () => [], actions = [] } = {}) {
  headerState.activePage = activePage;
  headerState.getTickers = getTickers;
  headerState.actions = actions;
  ensureChrome();
  const bar = document.getElementById("cmdBar");
  bar.className = "cmd-bar";
  bar.innerHTML = `
    <div class="cmd-left">
      <a class="brand-btn" href="/static/proto/dir-ab/index.html" title="Home">
        <span class="brand-mark">OL</span>
        <span class="brand-text">OLD LOGAN <span class="brand-sep">//</span> <strong>TERMINAL PRO</strong></span>
      </a>
      <nav class="mode-tabs" role="tablist">
        ${PAGES.map((p) => `<a class="mode-tab ${p.id === activePage ? "active" : ""}" href="${p.href}" data-page="${p.id}">${p.label} <kbd>${p.key}</kbd></a>`).join("")}
      </nav>
    </div>
    <div class="cmd-center">
      <button class="palette-trigger" id="paletteTrigger" type="button" title="Open Command Palette (Ctrl+K or /)">
        <span class="search-ico">⌘</span>
        <span>Jump to ticker, page, or action…</span>
        <kbd>Ctrl K</kbd>
      </button>
    </div>
    <div class="cmd-right">
      <div class="regime-pill" id="regimePill">
        <span class="pulse-dot"></span>
        <span class="regime-state" id="regimeState">IWM GATE</span>
        <span class="regime-meta mono" id="regimeMeta">CACHED</span>
        <span id="regimeSpark"></span>
      </div>
      <div class="live-clock mono cached" id="liveStatus">CACHED</div>
    </div>`;

  renderRegime(headerState.iwm);
  const cachedIwm = readCache("/api/iwm-gate");
  if (cachedIwm?.ok && cachedIwm.data) {
    headerState.iwm = cachedIwm.data;
    renderRegime(headerState.iwm);
  }

  document.getElementById("paletteTrigger")?.addEventListener("click", openPalette);
  document.getElementById("paletteModal")?.addEventListener("click", (e) => {
    if (e.target.id === "paletteModal") closePalette();
  });
  document.getElementById("paletteInput")?.addEventListener("input", (e) => {
    headerState.paletteIdx = 0;
    renderPalette(e.target.value);
  });

  window.addEventListener("keydown", (e) => {
    const tag = (e.target && e.target.tagName) || "";
    const typing = tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || e.target?.isContentEditable;
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
      e.preventDefault();
      headerState.paletteOpen ? closePalette() : openPalette();
      return;
    }
    if (headerState.paletteOpen) {
      const items = paletteItems(document.getElementById("paletteInput")?.value || "");
      if (e.key === "Escape") closePalette();
      else if (e.key === "ArrowDown") {
        e.preventDefault();
        headerState.paletteIdx = (headerState.paletteIdx + 1) % Math.max(1, items.length);
        renderPalette(document.getElementById("paletteInput")?.value || "");
      } else if (e.key === "ArrowUp") {
        e.preventDefault();
        headerState.paletteIdx = (headerState.paletteIdx - 1 + items.length) % Math.max(1, items.length);
        renderPalette(document.getElementById("paletteInput")?.value || "");
      } else if (e.key === "Enter" && items[headerState.paletteIdx]) {
        e.preventDefault();
        items[headerState.paletteIdx].run();
        closePalette();
      }
      return;
    }
    if (typing) return;
    if (e.key === "/") {
      e.preventDefault();
      openPalette();
      return;
    }
    const page = PAGES.find((p) => p.key === e.key);
    if (page) {
      e.preventDefault();
      goPage(page.id);
    }
  });

  apiFetch("/api/iwm-gate", { timeoutMs: 6000 }).then((res) => {
    if (res.ok && res.data) {
      headerState.iwm = res.data;
      renderRegime(res.data);
    }
  });
}

export function isPaletteOpen() {
  return headerState.paletteOpen;
}
