/* Shared Terminal Pro kit: header, palette, fetch, render helpers. Read-only. */

export const PILLAR_KEYS = ["p1_flow", "p2_price", "p3_catalyst", "p4_inflect"];
export const PILLAR_META = {
  p1_flow: { short: "P1", name: "Capital Flows In" },
  p2_price: { short: "P2", name: "Price Action Confirms" },
  p3_catalyst: { short: "P3", name: "Catalyst Significance" },
  p4_inflect: { short: "P4", name: "Business Inflection" },
};

export const PAGES = [
  { id: "home", label: "Home", href: "/static/proto/dir-ab/index.html", key: "1" },
  { id: "ticker", label: "Ticker", href: "./ticker.html", key: "2" },
  { id: "ideas", label: "Ideas", href: "./ideas.html", key: "3" },
  { id: "journal", label: "Journal", href: "./journal.html", key: "4" },
  { id: "data", label: "Data", href: "./data.html", key: "5" },
];

export const IWM_SEED = {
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

const ZONE_ALIAS = {
  in_starter_zone: "in_buy_zone",
  between_starter_and_add: "above_buy_zone",
  at_or_above_add: "at_trim_target",
  below_stop: "below_stop",
  near_stop: "near_stop",
};

let paletteState = { open: false, idx: 0, items: [] };
let paletteTickers = [];
let paletteActions = [];
let headerMounted = false;

export function escapeHtml(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;",
  }[c]));
}

export function formatMoney(v) {
  if (v === null || v === undefined || v === "") return "—";
  const n = Number(v);
  return Number.isFinite(n) ? "$" + n.toFixed(2) : "—";
}

export function formatPct(v) {
  if (v === null || v === undefined || !Number.isFinite(Number(v))) return "—";
  const n = Number(v);
  return (n > 0 ? "+" : "") + n.toFixed(1) + "%";
}

export function formatDate(v) {
  if (!v) return "—";
  const s = String(v);
  if (/^\d{4}-\d{2}-\d{2}/.test(s)) return s.slice(0, 10);
  const d = new Date(s);
  if (Number.isNaN(d.getTime())) return s;
  return d.toISOString().slice(0, 10);
}

function authHeaders() {
  const headers = { Accept: "application/json" };
  try {
    const key = (window.localStorage?.getItem("tradingbot.api_key")
      || window.localStorage?.getItem("tb_operator_key")
      || "").trim();
    if (key) headers["X-API-Key"] = key;
  } catch (e) { /* ignore */ }
  return headers;
}

export function unwrapEnvelope(json, status) {
  if (json && typeof json === "object" && ("ok" in json || "data" in json)) {
    const ok = json.ok === undefined ? status >= 200 && status < 300 : Boolean(json.ok);
    return { ok, status, data: json.data !== undefined ? json.data : json, error: json.error || null };
  }
  return { ok: status >= 200 && status < 300, status, data: json, error: null };
}

export async function apiFetch(url, { timeoutMs = 6000, method = "GET", body } = {}) {
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), timeoutMs);
  try {
    const headers = authHeaders();
    const opts = { method, credentials: "same-origin", headers, signal: ctrl.signal };
    if (body !== undefined) {
      headers["Content-Type"] = "application/json";
      opts.body = JSON.stringify(body);
    }
    const res = await fetch(url, opts);
    let json = null;
    try { json = await res.json(); } catch (e) { json = null; }
    if (!res.ok) {
      const un = unwrapEnvelope(json, res.status);
      return { ok: false, status: res.status, data: un.data, error: un.error || ("HTTP " + res.status) };
    }
    return unwrapEnvelope(json, res.status);
  } catch (err) {
    const name = String(err?.name || err);
    return { ok: false, status: 0, data: null, error: name === "AbortError" ? "timeout" : name };
  } finally {
    clearTimeout(timer);
  }
}

export function zoneMeta(status) {
  const id = ZONE_ALIAS[status] || status || "unmeasured";
  const map = {
    in_buy_zone: { label: "IN BUY ZONE", cls: "zone-buy", color: "#10b981" },
    above_buy_zone: { label: "ABOVE BUY", cls: "zone-above", color: "#38bdf8" },
    near_stop: { label: "NEAR STOP", cls: "zone-warn", color: "#f59e0b" },
    below_stop: { label: "BELOW STOP", cls: "zone-stop", color: "#f43f5e" },
    at_trim_target: { label: "AT TRIM", cls: "zone-trim", color: "#a78bfa" },
    unmeasured: { label: "ZONE PENDING", cls: "zone-muted", color: "#64748b" },
  };
  return map[id] || map.unmeasured;
}

export function zonePositionPct(row) {
  if (!row?.stop || !row?.trim) {
    return { stopPct: 10, buyLowPct: 35, buyHighPct: 52, trimPct: 90, pricePct: null };
  }
  const lo = Math.min(row.stop, row.buyLow || row.stop) * 0.94;
  const hi = Math.max(row.trim, row.buyHigh || row.trim) * 1.05;
  const span = Math.max(0.01, hi - lo);
  const clamp = (v) => Math.max(2, Math.min(98, ((v - lo) / span) * 100));
  return {
    stopPct: clamp(row.stop),
    buyLowPct: clamp(row.buyLow ?? row.stop),
    buyHighPct: clamp(row.buyHigh ?? row.trim),
    trimPct: clamp(row.trim),
    pricePct: row.last ? clamp(row.last) : null,
  };
}

export function renderZoneBar(row) {
  if (!row || (!row.stop && !row.buyLow && !row.trim)) {
    const rs = Number(row?.rsRank);
    const stage = row?.stage2 ? "STAGE 2" : "STAGE —";
    const pct = Number.isFinite(rs) ? Math.max(4, Math.min(100, 50 + rs)) : (row?.stage2 ? 72 : 28);
    return `<div class="zone-cell">
      <div class="rs-bar" title="RS / Stage 2"><span style="width:${pct}%"></span></div>
      <div class="zone-meta-row mono"><span class="zone-pill ${row?.stage2 ? "zone-buy" : "zone-muted"}">${stage}</span><span>RS ${Number.isFinite(rs) ? formatPct(rs) : "—"}</span></div>
    </div>`;
  }
  const pos = zonePositionPct(row);
  const zm = zoneMeta(row.zoneStatus);
  return `<div class="zone-cell">
    <div class="zone-track">
      <div class="zone-buy-band" style="left:${pos.buyLowPct}%;width:${Math.max(4, pos.buyHighPct - pos.buyLowPct)}%"></div>
      <div class="zone-mark stop" style="left:${pos.stopPct}%" title="Stop ${formatMoney(row.stop)}"></div>
      <div class="zone-mark trim" style="left:${pos.trimPct}%" title="Trim ${formatMoney(row.trim)}"></div>
      ${pos.pricePct !== null ? `<div class="zone-price-dot" style="left:${pos.pricePct}%;border-color:${zm.color};box-shadow:0 0 10px ${zm.color}"></div>` : ""}
    </div>
    <div class="zone-meta-row mono">
      <span class="zone-pill ${zm.cls}">${zm.label}</span>
      <span>S ${formatMoney(row.stop)}</span>
      <span>B ${formatMoney(row.buyLow)}–${formatMoney(row.buyHigh)}</span>
      <span>T ${formatMoney(row.trim)}</span>
    </div>
  </div>`;
}

function pillarStateOf(row, key) {
  const raw = row?.pillarStates?.[key] ?? row?.pillarStates?.[key === "p4_inflect" ? "p4_quality" : key];
  if (raw && typeof raw === "object") return String(raw.state || "unmeasured");
  if (typeof raw === "string") return raw;
  return "unmeasured";
}

function pillarScoreOf(row, key) {
  const scores = row?.pillarScores || {};
  const v = scores[key] ?? scores[key === "p4_inflect" ? "p4_quality" : key];
  return v === null || v === undefined || !Number.isFinite(Number(v)) ? null : Number(v);
}

export function renderPillarChips(row) {
  return `<div class="pillar-leds">${PILLAR_KEYS.map((k) => {
    const st = pillarStateOf(row, k);
    const sc = pillarScoreOf(row, k);
    return `<span class="pled ${escapeHtml(st)}" title="${escapeHtml(PILLAR_META[k].name)}">${PILLAR_META[k].short}${sc !== null ? `<i class="pscore">${sc}</i>` : ""}</span>`;
  }).join("")}</div>`;
}

export function renderPillarRadar(row, size = 140) {
  const cx = size / 2;
  const cy = size / 2;
  const r = size * 0.36;
  const vals = PILLAR_KEYS.map((k) => {
    const sc = pillarScoreOf(row, k);
    if (sc !== null) return Math.max(0.12, Math.min(1, sc / 5));
    const s = pillarStateOf(row, k);
    return s === "pass" ? 1 : s === "fail" ? 0.3 : 0.12;
  });
  const dirs = [[0, -1], [1, 0], [0, 1], [-1, 0]];
  const poly = vals.map((v, i) => `${(cx + dirs[i][0] * r * v).toFixed(1)},${(cy + dirs[i][1] * r * v).toFixed(1)}`).join(" ");
  const outer = dirs.map(([dx, dy]) => `${(cx + dx * r).toFixed(1)},${(cy + dy * r).toFixed(1)}`).join(" ");
  const mid = dirs.map(([dx, dy]) => `${(cx + dx * r * 0.5).toFixed(1)},${(cy + dy * r * 0.5).toFixed(1)}`).join(" ");
  const labels = ["P1", "P2", "P3", "P4"];
  const labelPos = [[cx, 11], [size - 9, cy + 3], [cx, size - 3], [9, cy + 3]];
  return `<svg width="${size}" height="${size}" viewBox="0 0 ${size} ${size}">
    <polygon points="${outer}" fill="none" stroke="rgba(148,163,184,0.22)" stroke-width="1"/>
    <polygon points="${mid}" fill="none" stroke="rgba(148,163,184,0.12)" stroke-dasharray="2 2"/>
    <line x1="${cx}" y1="${cy - r}" x2="${cx}" y2="${cy + r}" stroke="rgba(148,163,184,0.12)"/>
    <line x1="${cx - r}" y1="${cy}" x2="${cx + r}" y2="${cy}" stroke="rgba(148,163,184,0.12)"/>
    <polygon points="${poly}" fill="rgba(16,185,129,0.24)" stroke="#10b981" stroke-width="1.8"/>
    ${vals.map((v, i) => {
      const px = cx + dirs[i][0] * r * v;
      const py = cy + dirs[i][1] * r * v;
      const s = pillarStateOf(row, PILLAR_KEYS[i]);
      const c = s === "pass" ? "#10b981" : s === "fail" ? "#f43f5e" : "#64748b";
      return `<circle cx="${px.toFixed(1)}" cy="${py.toFixed(1)}" r="3.2" fill="${c}"/>`;
    }).join("")}
    ${labels.map((l, i) => `<text x="${labelPos[i][0]}" y="${labelPos[i][1]}" text-anchor="middle" fill="#8b9bb4" font-size="9" font-family="monospace">${l}</text>`).join("")}
  </svg>`;
}

export function renderSvgSparkline(values, { width = 88, height = 26, color = "#10b981", fill = true } = {}) {
  if (!values || values.length < 2) {
    return `<svg width="${width}" height="${height}" viewBox="0 0 ${width} ${height}" class="spark-empty"><line x1="2" y1="${height / 2}" x2="${width - 2}" y2="${height / 2}" stroke="rgba(148,163,184,0.25)" stroke-dasharray="3 3" stroke-width="1.5"/></svg>`;
  }
  const min = Math.min(...values);
  const max = Math.max(...values);
  const span = Math.max(1e-6, max - min);
  const pts = values.map((v, i) => {
    const x = (i / (values.length - 1)) * (width - 4) + 2;
    const y = height - 3 - ((v - min) / span) * (height - 6);
    return [x.toFixed(1), y.toFixed(1)];
  });
  const line = pts.map((p) => p.join(",")).join(" ");
  const area = `2,${height} ${line} ${width - 2},${height}`;
  const last = pts[pts.length - 1];
  return `<svg width="${width}" height="${height}" viewBox="0 0 ${width} ${height}" class="sparkline">
    ${fill ? `<polygon points="${area}" fill="${color}" fill-opacity="0.14"/>` : ""}
    <polyline points="${line}" fill="none" stroke="${color}" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"/>
    <circle cx="${last[0]}" cy="${last[1]}" r="2.3" fill="${color}"/>
  </svg>`;
}

function barDay(t) {
  if (t === null || t === undefined || t === "") return "";
  if (typeof t === "number" || /^\d{9,13}$/.test(String(t))) {
    const n = Number(t);
    return new Date(n > 1e12 ? n : n * 1000).toISOString().slice(0, 10);
  }
  if (typeof t === "object" && t.year) return `${t.year}-${String(t.month).padStart(2, "0")}-${String(t.day).padStart(2, "0")}`;
  return String(t).slice(0, 10);
}

export function renderCandleChart(container, candles, row, { height = 280 } = {}) {
  if (!container) return null;
  container.innerHTML = "";
  const LWC = window.LightweightCharts;
  if (!LWC) {
    container.innerHTML = '<div class="chart-fallback">Chart library unavailable.</div>';
    return null;
  }
  const chart = LWC.createChart(container, {
    width: container.clientWidth || 320,
    height,
    layout: {
      background: { type: "solid", color: "#0b111b" },
      textColor: "#8b9bb4",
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
  const candleSeries = chart.addCandlestickSeries({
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
  if (clean.length) candleSeries.setData(clean);
  if (row?.stop) candleSeries.createPriceLine({ price: row.stop, color: "#f43f5e", lineWidth: 1, lineStyle: 2, axisLabelVisible: true, title: "STOP" });
  if (row?.buyLow) candleSeries.createPriceLine({ price: row.buyLow, color: "#10b981", lineWidth: 1, lineStyle: 0, axisLabelVisible: true, title: "BUY" });
  if (row?.trim) candleSeries.createPriceLine({ price: row.trim, color: "#f59e0b", lineWidth: 1, lineStyle: 2, axisLabelVisible: true, title: "TRIM" });
  chart.timeScale().fitContent();
  const ro = new ResizeObserver(() => {
    if (container.clientWidth > 0) chart.applyOptions({ width: container.clientWidth });
  });
  ro.observe(container);
  return { chart, candleSeries, ro, clean };
}

export function renderTimeline(events) {
  const list = Array.isArray(events) ? events : [];
  if (!list.length) return `<span class="empty-badge">NO CATALYST</span>`;
  return `<div class="timeline-rail">${list.map((e) => `
    <div class="tl-node ${e.current ? "current" : ""}">
      <div class="tl-top"><strong class="mono">${escapeHtml(e.ticker || "")}</strong><span class="cat-days">${escapeHtml(e.days || "TBD")}</span></div>
      <span class="cat-txt">${escapeHtml(e.label || "")}</span>
      <span class="sector-sub mono">${escapeHtml(e.date || "")}</span>
    </div>`).join("")}</div>`;
}

export function setStreamStatus(kind) {
  const el = document.getElementById("liveStatus");
  if (!el) return;
  el.classList.remove("cached", "syncing", "flash", "live");
  const label = kind === "live" ? "LIVE" : kind === "syncing" ? "SYNCING" : "CACHED";
  el.textContent = label;
  if (kind === "cached") el.classList.add("cached");
  else if (kind === "syncing") el.classList.add("syncing");
  else {
    el.classList.add("live");
    el.classList.add("flash");
  }
}

export function showToast(message, tone = "ok") {
  let host = document.getElementById("toastHost");
  if (!host) {
    host = document.createElement("div");
    host.id = "toastHost";
    host.className = "toast-host";
    document.body.appendChild(host);
  }
  const el = document.createElement("div");
  el.className = "toast " + tone;
  el.textContent = String(message || "");
  host.appendChild(el);
  setTimeout(() => el.remove(), 4200);
}

export function setPaletteTickers(rows) {
  paletteTickers = (rows || []).map((r) => ({
    ticker: String(r.ticker || r).toUpperCase(),
    sub: r.sector || r.actionLabel || "",
  })).filter((r) => r.ticker);
}

export function setPaletteActions(actions) {
  paletteActions = Array.isArray(actions) ? actions : [];
}

function paletteCatalog() {
  const pages = PAGES.map((p) => ({
    label: p.label,
    sub: "Jump to page · " + p.key,
    run: () => { window.location.href = p.href; },
  }));
  const ticks = paletteTickers.map((t) => ({
    label: t.ticker,
    sub: t.sub || "Open ticker research",
    run: () => { window.location.href = "./ticker.html?ticker=" + encodeURIComponent(t.ticker); },
  }));
  return [...ticks, ...pages, ...paletteActions];
}

function renderPalette(q) {
  const s = String(q || "").trim().toLowerCase();
  const items = paletteCatalog().filter((x) => !s || (x.label + " " + x.sub).toLowerCase().includes(s));
  paletteState.items = items;
  if (paletteState.idx >= items.length) paletteState.idx = 0;
  const list = document.getElementById("paletteList");
  if (!list) return;
  list.innerHTML = items.map((it, i) =>
    `<div class="pal-item ${i === paletteState.idx ? "active" : ""}" data-i="${i}"><strong>${escapeHtml(it.label)}</strong><span class="pal-sub">${escapeHtml(it.sub)}</span></div>`
  ).join("") || `<div class="pal-item"><span class="pal-sub">No matches</span></div>`;
  list.querySelectorAll(".pal-item[data-i]").forEach((el) => {
    el.addEventListener("click", () => {
      const it = items[Number(el.dataset.i)];
      if (it) it.run();
      closePalette();
    });
  });
}

export function openPalette() {
  paletteState.open = true;
  paletteState.idx = 0;
  const modal = document.getElementById("paletteModal");
  const input = document.getElementById("paletteInput");
  if (!modal || !input) return;
  modal.classList.add("open");
  modal.setAttribute("aria-hidden", "false");
  input.value = "";
  renderPalette("");
  setTimeout(() => input.focus(), 20);
}

export function closePalette() {
  paletteState.open = false;
  const modal = document.getElementById("paletteModal");
  if (!modal) return;
  modal.classList.remove("open");
  modal.setAttribute("aria-hidden", "true");
}

export function isPaletteOpen() {
  return paletteState.open;
}

function paintRegime(g) {
  const pill = document.getElementById("regimePill");
  if (!pill || !g) return;
  if (g.close === null || g.close === undefined || g.close === "" || !Number.isFinite(Number(g.close))) return;
  const isOpen = Boolean(g.gate_open);
  pill.classList.toggle("open", isOpen);
  const stateEl = document.getElementById("regimeState");
  const metaEl = document.getElementById("regimeMeta");
  const sparkEl = document.getElementById("regimeSpark");
  if (stateEl) stateEl.textContent = `IWM ${g.state || (isOpen ? "OPEN" : "CASH")}`;
  if (metaEl) metaEl.textContent = `${formatMoney(g.close)} vs ${formatMoney(g.sma200)} (${formatPct(g.gap_pct)})`;
  const closes = (g.history || []).map((h) => Number(h.close ?? h)).filter(Number.isFinite);
  if (sparkEl) sparkEl.innerHTML = renderSvgSparkline(closes, { width: 64, height: 20, color: isOpen ? "#10b981" : "#f59e0b", fill: false });
}

function headerHtml(activePage) {
  const pills = PAGES.map((p) =>
    `<a class="page-pill ${p.id === activePage ? "active" : ""}" href="${p.href}" data-page="${p.id}">${p.label} <kbd>${p.key}</kbd></a>`
  ).join("");
  return `<header class="cmd-bar" id="cmdBar">
    <div class="cmd-left">
      <a class="brand-link" href="/static/proto/dir-ab/index.html" title="Home">
        <span class="brand-mark">OL</span>
        <span class="brand-text">OLD LOGAN <span class="brand-sep">//</span> <strong>TERMINAL PRO</strong></span>
      </a>
      <nav class="page-nav" aria-label="Terminal pages">${pills}</nav>
    </div>
    <div class="cmd-center">
      <button class="palette-trigger" id="paletteTrigger" title="Open Command Palette (Ctrl+K or /)">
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
    </div>
  </header>
  <div class="palette-backdrop" id="paletteModal" aria-hidden="true">
    <div class="palette-box" role="dialog" aria-label="Command Palette">
      <div class="palette-input-row">
        <span class="palette-ico">⌘</span>
        <input type="text" id="paletteInput" placeholder="Type ticker or command…" autocomplete="off" />
        <kbd>Esc</kbd>
      </div>
      <div class="palette-list" id="paletteList"></div>
    </div>
  </div>`;
}

function wireHeaderKeys() {
  window.addEventListener("keydown", (e) => {
    const tag = (e.target && e.target.tagName) || "";
    const typing = tag === "INPUT" || tag === "TEXTAREA" || e.target?.isContentEditable;
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
      e.preventDefault();
      paletteState.open ? closePalette() : openPalette();
      return;
    }
    if (paletteState.open) {
      const items = paletteState.items;
      if (e.key === "Escape") closePalette();
      else if (e.key === "ArrowDown") {
        e.preventDefault();
        paletteState.idx = (paletteState.idx + 1) % Math.max(1, items.length);
        renderPalette(document.getElementById("paletteInput")?.value || "");
      } else if (e.key === "ArrowUp") {
        e.preventDefault();
        paletteState.idx = (paletteState.idx - 1 + items.length) % Math.max(1, items.length);
        renderPalette(document.getElementById("paletteInput")?.value || "");
      } else if (e.key === "Enter" && items[paletteState.idx]) {
        e.preventDefault();
        items[paletteState.idx].run();
        closePalette();
      }
      return;
    }
    if (typing) return;
    if (e.key === "/") { e.preventDefault(); openPalette(); return; }
    const page = PAGES.find((p) => p.key === e.key);
    if (page) window.location.href = page.href;
  });
}

export function mountHeader({ activePage } = {}) {
  if (headerMounted) return;
  headerMounted = true;
  const wrap = document.createElement("div");
  wrap.innerHTML = headerHtml(activePage || "home");
  while (wrap.firstChild) document.body.insertBefore(wrap.firstChild, document.body.firstChild);
  paintRegime(IWM_SEED);
  document.getElementById("paletteTrigger")?.addEventListener("click", openPalette);
  document.getElementById("paletteModal")?.addEventListener("click", (e) => {
    if (e.target === document.getElementById("paletteModal")) closePalette();
  });
  document.getElementById("paletteInput")?.addEventListener("input", (e) => {
    paletteState.idx = 0;
    renderPalette(e.target.value);
  });
  wireHeaderKeys();
  apiFetch("/api/iwm-gate", { timeoutMs: 6000 }).then((res) => {
    if (res.ok && res.data && res.data.close !== null && res.data.close !== undefined && Number.isFinite(Number(res.data.close))) paintRegime(res.data);
  });
}

export function daysUntil(dateStr, asOf = "2026-12-31") {
  if (!dateStr) return null;
  const d = new Date(String(dateStr).slice(0, 10) + "T00:00:00");
  if (Number.isNaN(d.getTime())) return null;
  const now = new Date(asOf + "T00:00:00");
  return Math.round((d - now) / 86400000);
}
