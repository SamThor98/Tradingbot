/* Old Logan Terminal Pro — shared kit (read-only; no order endpoints). */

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

const BENCH_TICKERS = ["ETON", "KLIC", "USLM", "NTCT", "QNST", "PEGA", "PLAB", "DCTH", "VCEL", "STAA"];
const LS_PREFIX = "ol_terminal_cache_v1:";
const IWM_SEED = {
  status: "ok",
  gate_open: false,
  state: "CASH",
  close: 248.16,
  sma200: 251.4,
  gap_pct: -1.29,
  days_in_current_state: 18,
  history: [
    { close: 244.1 }, { close: 245.8 }, { close: 247.2 }, { close: 246.4 },
    { close: 248.9 }, { close: 249.5 }, { close: 247.8 }, { close: 248.16 },
  ],
};

const _cache = new Map();
const _inflight = new Map();
let _paletteOpen = false;
let _paletteIdx = 0;
let _activePage = "data";
let _extraPalette = [];

export function escapeHtml(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[c]));
}

export function formatMoney(v) {
  if (v === null || v === undefined || v === "") return "—";
  const n = Number(v);
  if (!Number.isFinite(n)) return "—";
  const a = Math.abs(n);
  if (a >= 1e9) return "$" + (n / 1e9).toFixed(2) + "B";
  if (a >= 1e6) return "$" + (n / 1e6).toFixed(1) + "M";
  return "$" + n.toFixed(2);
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
  if (Number.isNaN(d.getTime())) return s.slice(0, 16);
  return d.toISOString().slice(0, 10);
}

export function formatAge(v) {
  if (!v) return "—";
  const d = new Date(String(v).length <= 10 ? String(v) + "T00:00:00" : v);
  if (Number.isNaN(d.getTime())) return "—";
  const ms = Date.now() - d.getTime();
  if (ms < 0) return "now";
  const mins = Math.round(ms / 60000);
  if (mins < 60) return mins + "m ago";
  const hrs = Math.round(mins / 60);
  if (hrs < 48) return hrs + "h ago";
  const days = Math.round(hrs / 24);
  return days + "d ago";
}

export function formatInt(v) {
  const n = Number(v);
  if (!Number.isFinite(n)) return "—";
  return Math.round(n).toLocaleString("en-US");
}

function readCache(path) {
  try {
    const raw = window.localStorage?.getItem(LS_PREFIX + path);
    if (!raw) return null;
    const o = JSON.parse(raw);
    return o && o.data !== undefined ? o : null;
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
    /* quota */
  }
}

function unwrapPayload(json) {
  if (json && typeof json === "object" && !Array.isArray(json) && ("ok" in json || "data" in json)) {
    const ok = json.ok !== false;
    const data = json.data !== undefined ? json.data : json;
    return { ok, data, error: json.error || null };
  }
  return { ok: true, data: json, error: null };
}

export async function apiFetch(url, { timeoutMs = 6000 } = {}) {
  const hit = _cache.get(url);
  if (hit && Date.now() - hit._t < 8000) return hit;
  if (_inflight.has(url)) return _inflight.get(url);

  const run = (async () => {
    const ctrl = new AbortController();
    const timer = setTimeout(() => ctrl.abort(), timeoutMs);
    try {
      const headers = { Accept: "application/json" };
      const savedKey = window.localStorage?.getItem("tb_operator_key");
      if (savedKey) headers["X-API-Key"] = savedKey;
      const res = await fetch(url, { credentials: "same-origin", headers, signal: ctrl.signal });
      if (!res.ok) {
        return { ok: false, status: res.status, data: null, error: "HTTP " + res.status };
      }
      const json = await res.json();
      const unwrapped = unwrapPayload(json);
      const out = { ok: unwrapped.ok, status: res.status, data: unwrapped.data, error: unwrapped.error };
      out._t = Date.now();
      if (out.ok) {
        _cache.set(url, out);
        writeCache(url, out);
      }
      return out;
    } catch (err) {
      const cached = readCache(url);
      if (cached && cached.ok !== false) {
        return { ok: true, status: cached.status || 0, data: cached.data, error: null, fromCache: true };
      }
      return { ok: false, status: 0, data: null, error: String(err?.name || err) };
    } finally {
      clearTimeout(timer);
    }
  })();

  _inflight.set(url, run);
  try {
    return await run;
  } finally {
    _inflight.delete(url);
  }
}

export function peekCache(url) {
  return readCache(url);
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

function zonePositionPct(row) {
  if (!row.stop || !row.trim) return { stopPct: 10, buyLowPct: 35, buyHighPct: 52, trimPct: 90, pricePct: null };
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
  const pos = zonePositionPct(row || {});
  return `<div class="zone-cell">
    <div class="zone-track">
      <div class="zone-buy-band" style="left:${pos.buyLowPct}%;width:${Math.max(4, pos.buyHighPct - pos.buyLowPct)}%"></div>
      <div class="zone-mark stop" style="left:${pos.stopPct}%" title="Stop ${formatMoney(row?.stop)}"></div>
      <div class="zone-mark trim" style="left:${pos.trimPct}%" title="Trim ${formatMoney(row?.trim)}"></div>
      ${pos.pricePct !== null ? `<div class="zone-price-dot" style="left:${pos.pricePct}%"></div>` : ""}
    </div>
    <div class="zone-meta-row mono">
      <span>S ${formatMoney(row?.stop)}</span>
      <span>B ${formatMoney(row?.buyLow)}–${formatMoney(row?.buyHigh)}</span>
      <span>T ${formatMoney(row?.trim)}</span>
    </div>
  </div>`;
}

export function renderPillarChips(states = {}) {
  return `<div class="pillar-leds">${PILLAR_KEYS.map((k) => {
    const raw = states[k];
    const st = typeof raw === "object" && raw ? String(raw.state || "unmeasured") : String(raw || "unmeasured");
    return `<span class="pled ${escapeHtml(st)}">${PILLAR_META[k].short}</span>`;
  }).join("")}</div>`;
}

export function renderPillarRadar(row, size = 110) {
  const cx = size / 2;
  const cy = size / 2;
  const r = size * 0.36;
  const vals = PILLAR_KEYS.map((k) => {
    const info = row?.pillars?.[k] || {};
    if (info.score !== null && info.score !== undefined) return Math.max(0.12, Math.min(1, Number(info.score) / 5));
    const s = info.state || row?.pillarStates?.[k];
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
      return `<circle cx="${px.toFixed(1)}" cy="${py.toFixed(1)}" r="3.2" fill="#10b981"/>`;
    }).join("")}
    ${labels.map((l, i) => `<text x="${labelPos[i][0]}" y="${labelPos[i][1]}" text-anchor="middle" fill="#8b9bb4" font-size="9" font-family="monospace">${l}</text>`).join("")}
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

export function renderCandleChart(container, candles, row, { height = 360 } = {}) {
  if (!container) return null;
  container.innerHTML = "";
  const LWC = window.LightweightCharts;
  if (!LWC) {
    container.innerHTML = '<div class="chart-fallback">Chart library unavailable.</div>';
    return null;
  }
  const chart = LWC.createChart(container, {
    width: container.clientWidth || 720,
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
  if (row?.stop) candleSeries.createPriceLine({ price: row.stop, color: "#f43f5e", lineWidth: 1.5, lineStyle: 2, axisLabelVisible: true, title: "STOP" });
  if (row?.buyLow) candleSeries.createPriceLine({ price: row.buyLow, color: "#10b981", lineWidth: 1.5, lineStyle: 0, axisLabelVisible: true, title: "BUY LOW" });
  if (row?.buyHigh) candleSeries.createPriceLine({ price: row.buyHigh, color: "#10b981", lineWidth: 1, lineStyle: 2, axisLabelVisible: true, title: "BUY HIGH" });
  if (row?.trim) candleSeries.createPriceLine({ price: row.trim, color: "#f59e0b", lineWidth: 1.5, lineStyle: 2, axisLabelVisible: true, title: "TRIM" });
  chart.timeScale().fitContent();
  const ro = new ResizeObserver(() => {
    if (container.clientWidth > 0) chart.applyOptions({ width: container.clientWidth });
  });
  ro.observe(container);
  return { chart, candleSeries, ro, clean };
}

export function renderTimeline(nodes) {
  const list = Array.isArray(nodes) ? nodes : [];
  if (!list.length) return '<span class="empty-badge">NO CATALYSTS</span>';
  return `<div class="timeline-rail">${list.map((n) => `
    <div class="tl-node ${n.current ? "current" : ""}" data-t="${escapeHtml(n.ticker || "")}">
      <div class="tl-top"><strong class="mono">${escapeHtml(n.ticker || n.label || "")}</strong><span class="tl-days">${escapeHtml(n.days || "")}</span></div>
      <span class="tl-desc">${escapeHtml(n.desc || n.summary || "")}</span>
      <span class="tl-date mono">${escapeHtml(n.date || "")}</span>
    </div>`).join("")}</div>`;
}

function $(id) {
  return document.getElementById(id);
}

function applyIwm(g) {
  const pill = $("regimePill");
  if (!pill || !g) return;
  const isOpen = Boolean(g.gate_open);
  pill.classList.toggle("open", isOpen);
  const stateEl = $("regimeState");
  const metaEl = $("regimeMeta");
  const sparkEl = $("regimeSpark");
  if (stateEl) stateEl.textContent = "IWM " + (g.state || (isOpen ? "RISK_ON" : "CASH"));
  if (metaEl) {
    metaEl.textContent = g.close != null
      ? `${formatMoney(g.close)} vs ${formatMoney(g.sma200)} (${formatPct(g.gap_pct)})`
      : (g.reason || "cache");
  }
  const closes = (g.history || []).map((h) => Number(h.close ?? h)).filter(Number.isFinite);
  if (sparkEl) {
    sparkEl.innerHTML = renderSvgSparkline(closes, {
      width: 64,
      height: 20,
      color: isOpen ? "#10b981" : "#f59e0b",
      fill: false,
    });
  }
}

export function setSyncState(mode) {
  const el = $("liveStatus");
  if (!el) return;
  const next = String(mode || "CACHED").toUpperCase();
  el.textContent = next;
  el.classList.toggle("is-live", next === "LIVE");
  if (next === "LIVE") {
    el.classList.remove("flash-live");
    void el.offsetWidth;
    el.classList.add("flash-live");
  }
}

function headerHtml(activePage) {
  const tabs = PAGES.map((p) =>
    `<a class="mode-tab${p.id === activePage ? " active" : ""}" href="${p.href}" data-page="${p.id}">${p.label} <kbd>${p.key}</kbd></a>`,
  ).join("");
  return `<header class="cmd-bar" id="cmdBar">
    <div class="cmd-left">
      <a class="brand-btn" href="/static/proto/dir-ab/index.html" title="Home">
        <span class="brand-mark">OL</span>
        <span class="brand-text">OLD LOGAN <span class="brand-sep">//</span> <strong>TERMINAL PRO</strong></span>
      </a>
      <nav class="mode-tabs" role="navigation" aria-label="Terminal pages">${tabs}</nav>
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
      <div class="live-clock mono" id="liveStatus">CACHED</div>
    </div>
  </header>
  <div class="palette-backdrop" id="paletteModal" aria-hidden="true">
    <div class="palette-box" role="dialog" aria-label="Command Palette">
      <div class="palette-input-row">
        <span class="palette-ico">⌘</span>
        <input type="text" id="paletteInput" placeholder="Type ticker (ETON, KLIC…) or page…" autocomplete="off" />
        <kbd>Esc</kbd>
      </div>
      <div class="palette-list" id="paletteList"></div>
    </div>
  </div>`;
}

function paletteItems(q) {
  const s = String(q || "").trim().toLowerCase();
  const tickers = [...new Set([...BENCH_TICKERS, ..._extraPalette.filter((x) => x.kind === "ticker").map((x) => x.ticker)])];
  const base = [
    ...PAGES.map((p) => ({ label: "Go: " + p.label, sub: p.href, run: () => { window.location.href = p.href; } })),
    ...tickers.map((t) => ({
      label: t + " — Ticker",
      sub: "Open conviction / filing context",
      run: () => { window.location.href = "./ticker.html?ticker=" + encodeURIComponent(t); },
    })),
    { label: "Action: Refresh streams", sub: "Re-fetch data health APIs", run: () => window.dispatchEvent(new CustomEvent("ol-refresh")) },
    ..._extraPalette.filter((x) => x.kind !== "ticker").map((x) => ({ label: x.label, sub: x.sub || "", run: x.run })),
  ];
  return s ? base.filter((x) => (x.label + " " + x.sub).toLowerCase().includes(s)) : base;
}

function renderPalette(q) {
  const items = paletteItems(q);
  if (_paletteIdx >= items.length) _paletteIdx = 0;
  const list = $("paletteList");
  if (!list) return;
  if (!items.length) {
    list.innerHTML = '<div class="pal-item"><strong>No matches</strong><span class="pal-sub">Try a ticker or page name</span></div>';
    return;
  }
  list.innerHTML = items.map((it, i) =>
    `<div class="pal-item ${i === _paletteIdx ? "active" : ""}" data-i="${i}"><strong>${escapeHtml(it.label)}</strong><span class="pal-sub">${escapeHtml(it.sub)}</span></div>`,
  ).join("");
  list.querySelectorAll(".pal-item").forEach((el) => {
    el.addEventListener("click", () => {
      items[Number(el.dataset.i)]?.run();
      closePalette();
    });
  });
}

function openPalette() {
  _paletteOpen = true;
  _paletteIdx = 0;
  $("paletteModal")?.classList.add("open");
  const input = $("paletteInput");
  if (input) {
    input.value = "";
    renderPalette("");
    setTimeout(() => input.focus(), 20);
  }
}

function closePalette() {
  _paletteOpen = false;
  $("paletteModal")?.classList.remove("open");
}

export function registerPaletteTickers(tickers) {
  for (const t of tickers || []) {
    const sym = String(t || "").toUpperCase();
    if (sym) _extraPalette.push({ kind: "ticker", ticker: sym });
  }
}

function bindHeaderKeys() {
  window.addEventListener("keydown", (e) => {
    const tag = (e.target && e.target.tagName) || "";
    const typing = tag === "INPUT" || tag === "TEXTAREA" || e.target?.isContentEditable;
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
      e.preventDefault();
      _paletteOpen ? closePalette() : openPalette();
      return;
    }
    if (_paletteOpen) {
      const items = paletteItems($("paletteInput")?.value || "");
      if (e.key === "Escape") closePalette();
      else if (e.key === "ArrowDown") {
        e.preventDefault();
        _paletteIdx = (_paletteIdx + 1) % Math.max(1, items.length);
        renderPalette($("paletteInput")?.value || "");
      } else if (e.key === "ArrowUp") {
        e.preventDefault();
        _paletteIdx = (_paletteIdx - 1 + items.length) % Math.max(1, items.length);
        renderPalette($("paletteInput")?.value || "");
      } else if (e.key === "Enter" && items[_paletteIdx]) {
        e.preventDefault();
        items[_paletteIdx].run();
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
    if (page && page.id !== _activePage) window.location.href = page.href;
  });
}

export function mountHeader({ activePage = "data" } = {}) {
  _activePage = activePage;
  const mount = document.getElementById("headerMount");
  const html = headerHtml(activePage);
  if (mount) mount.outerHTML = html;
  else document.body.insertAdjacentHTML("afterbegin", html);

  applyIwm(IWM_SEED);
  const cached = readCache("/api/iwm-gate");
  if (cached?.data) applyIwm(cached.data);

  $("paletteTrigger")?.addEventListener("click", openPalette);
  $("paletteModal")?.addEventListener("click", (e) => {
    if (e.target === $("paletteModal")) closePalette();
  });
  $("paletteInput")?.addEventListener("input", (e) => {
    _paletteIdx = 0;
    renderPalette(e.target.value);
  });
  bindHeaderKeys();

  apiFetch("/api/iwm-gate", { timeoutMs: 6000 }).then((res) => {
    if (res.ok && res.data) applyIwm(res.data);
  });
}
