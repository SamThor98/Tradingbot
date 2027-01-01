/* Shared Terminal Pro kit — read-only research UI. No order or execution calls. */

export const PAGES = [
  { id: "home", label: "Home", href: "/", key: "1" },
  { id: "ticker", label: "Ticker", href: "/ticker", key: "2" },
  { id: "research", label: "Research", href: "/research", key: "3" },
  { id: "ideas", label: "Ideas", href: "/ideas", key: "4" },
  { id: "journal", label: "Journal", href: "/journal", key: "5" },
  { id: "data", label: "Data", href: "/data", key: "6" },
  { id: "intel", label: "Intel", href: "/intel", key: "7" },
  { id: "lab", label: "Lab", href: "/lab", key: "8" },
  { id: "system", label: "System", href: "/system", key: "9" },
  { id: "classic", label: "Classic", href: "/classic", key: "" },
];

export const BENCH_TICKERS = ["ETON", "KLIC", "USLM", "NTCT", "QNST", "PEGA", "PLAB", "DCTH", "VCEL", "STAA"];

export const PILLAR_KEYS = ["p1_flow", "p2_price", "p3_catalyst", "p4_inflect"];
export const PILLAR_META = {
  p1_flow: { short: "P1", name: "Capital Flows In", desc: "Heavy volume on up days, key levels eaten with ease" },
  p2_price: { short: "P2", name: "Price Action Confirms", desc: "Stage 2 structure, constructive consolidation and breakout" },
  p3_catalyst: { short: "P3", name: "Catalyst Significance", desc: "Tiered business-hitting catalyst (PDUFA > Earnings > PT)" },
  p4_inflect: { short: "P4", name: "Business Inflection", desc: "Fundamental trajectory about to inflect" },
};
export const BRIEF_ID_TO_KEY = {
  capital_flows: "p1_flow",
  price_action_confirms: "p2_price",
  catalyst_significance: "p3_catalyst",
  business_about_to_inflect: "p4_inflect",
  quality_growth_business: "p4_inflect",
};

export const IWM_SEED = {
  close: 262.45,
  sma200: 280.65,
  gap_pct: -6.48,
  gate_open: false,
  state: "CASH",
  as_of: "2026-12-30",
  history: [
    281.34, 277.7, 277.57, 278.94, 277.9, 276.7, 271.37, 275.08, 270.44, 271.28,
    275.78, 276.48, 276.67, 275.75, 276.99, 280.18, 281.29, 284.01, 279.33, 279.14,
    279.79, 284.02, 270.98, 273.67, 282.51, 280.58, 283.09, 278.44, 277.54, 272.94,
    269.05, 270.12, 264.22, 256.61, 265.74, 267.14, 268.87, 273.79, 273.6, 275.52,
    276.97, 276.71, 275.8, 271.44, 270.49, 272.44, 264.13, 263.25, 260.92, 256.57,
    258.54, 264.92, 266.81, 267.59, 265.58, 266.82, 268.07, 267.21, 266.58, 262.45,
  ].map((close) => ({ close })),
};

const LS_PREFIX = "ol_term_cache_v1:";
const _inflight = new Map();
const REDUCED_MOTION = typeof window !== "undefined" && window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

export function escapeHtml(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

export function formatMoney(v, digits = 2) {
  if (v === null || v === undefined || v === "") return "—";
  const n = Number(v);
  if (!Number.isFinite(n)) return "—";
  const a = Math.abs(n);
  if (a >= 1e9) return "$" + (n / 1e9).toFixed(2) + "B";
  if (a >= 1e6) return "$" + (n / 1e6).toFixed(1) + "M";
  if (a >= 1e3 && digits === 0) return "$" + n.toFixed(0);
  return "$" + n.toFixed(digits);
}

export function formatPrice(v) {
  if (v === null || v === undefined || v === "") return "—";
  const n = Number(v);
  return Number.isFinite(n) ? "$" + n.toFixed(2) : "—";
}

export function formatPct(v, digits = 1) {
  if (v === null || v === undefined || !Number.isFinite(Number(v))) return "—";
  const n = Number(v);
  return (n > 0 ? "+" : "") + n.toFixed(digits) + "%";
}

export function formatDate(v) {
  if (!v) return "—";
  const s = String(v);
  if (/^\d{4}-\d{2}-\d{2}/.test(s)) return s.slice(0, 10);
  const d = new Date(s);
  if (Number.isNaN(d.getTime())) return s.slice(0, 10);
  return d.toISOString().slice(0, 10);
}

export function daysUntil(dateStr) {
  if (!dateStr) return null;
  const d = new Date(String(dateStr).slice(0, 10) + "T00:00:00");
  if (Number.isNaN(d.getTime())) return null;
  const now = new Date();
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  return Math.round((d - today) / 86400000);
}

function operatorKey() {
  try {
    return (
      (window.localStorage?.getItem("tradingbot.api_key") || "").trim() ||
      (window.localStorage?.getItem("tb_operator_key") || "").trim()
    );
  } catch {
    return "";
  }
}

export function readCache(path) {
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
    window.localStorage?.setItem(LS_PREFIX + path, JSON.stringify({ ok: out.ok, status: out.status, data: out.data, saved_at: Date.now() }));
  } catch {
    /* quota */
  }
}

export function readApiCache(path) {
  return readCache(path);
}

function unwrapPayload(json, status) {
  if (json && typeof json === "object" && Object.prototype.hasOwnProperty.call(json, "ok")) {
    return { ok: Boolean(json.ok), status, data: json.data ?? null, error: json.error || null };
  }
  return { ok: status >= 200 && status < 300, status, data: json ?? null, error: null };
}

export async function apiFetch(url, { timeoutMs = 6000, cache = true, signal, method = "GET", body } = {}) {
  method = String(method || "GET").toUpperCase();
  const isGet = method === "GET" || method === "HEAD";
  if (!isGet) cache = false;
  if (!signal && isGet && _inflight.has(url)) return _inflight.get(url);
  const run = (async () => {
    const ctrl = new AbortController();
    const timer = setTimeout(() => ctrl.abort(), timeoutMs);
    const onOuterAbort = () => ctrl.abort();
    if (signal) {
      if (signal.aborted) ctrl.abort();
      else signal.addEventListener("abort", onOuterAbort, { once: true });
    }
    try {
      const headers = { Accept: "application/json" };
      const key = operatorKey();
      if (key) headers["X-API-Key"] = key;
      const init = { method, credentials: "same-origin", headers, signal: ctrl.signal };
      if (!isGet && body !== undefined) {
        if (typeof body === "string" || (typeof FormData !== "undefined" && body instanceof FormData)) init.body = body;
        else { headers["Content-Type"] = "application/json"; init.body = JSON.stringify(body); }
      }
      const res = await fetch(url, init);
      let json = null;
      try {
        json = await res.json();
      } catch {
        json = null;
      }
      if (!res.ok) {
        const un = unwrapPayload(json, res.status);
        return { ok: false, status: res.status, data: un.data, error: un.error || ("HTTP " + res.status) };
      }
      const out = unwrapPayload(json, res.status);
      if (cache && out.ok) writeCache(url, out);
      return out;
    } catch (err) {
      if (signal?.aborted) return { ok: false, status: 0, data: null, error: "AbortError", aborted: true };
      const cached = cache ? readCache(url) : null;
      if (cached && cached.ok !== false) return { ok: true, status: 0, data: cached.data, error: String(err?.name || err), cached: true };
      return { ok: false, status: 0, data: null, error: String(err?.name || err) };
    } finally {
      clearTimeout(timer);
      if (signal) signal.removeEventListener("abort", onOuterAbort);
    }
  })();
  if (!signal && isGet) _inflight.set(url, run);
  try {
    return await run;
  } finally {
    if (!signal && isGet) _inflight.delete(url);
  }
}

export function zoneMeta(status) {
  const map = {
    in_buy_zone: { label: "IN BUY ZONE", cls: "zone-buy", color: "#10b981" },
    above_buy_zone: { label: "ABOVE BUY", cls: "zone-above", color: "#38bdf8" },
    near_stop: { label: "NEAR STOP", cls: "zone-warn", color: "#f59e0b" },
    below_stop: { label: "BELOW STOP", cls: "zone-stop", color: "#f43f5e" },
    at_trim_target: { label: "AT TRIM", cls: "zone-trim", color: "#a78bfa" },
    unmeasured: { label: "ZONE PENDING", cls: "zone-muted", color: "#64748b" },
  };
  return map[status] || map.unmeasured;
}

export function zonePositionPct(row) {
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

export function classifyZone(row) {
  const last = Number(row.last);
  const stop = Number(row.stop);
  const buyLow = Number(row.buyLow);
  const buyHigh = Number(row.buyHigh);
  const trim = Number(row.trim);
  if (!Number.isFinite(last) || last <= 0) return row.zoneStatus || "unmeasured";
  if (Number.isFinite(stop) && last <= stop) return "below_stop";
  if (Number.isFinite(stop) && last <= stop * 1.04) return "near_stop";
  if (Number.isFinite(buyLow) && Number.isFinite(buyHigh) && last >= buyLow && last <= buyHigh) return "in_buy_zone";
  if (Number.isFinite(trim) && last >= trim * 0.98) return "at_trim_target";
  if (Number.isFinite(buyHigh) && last > buyHigh) return "above_buy_zone";
  return row.zoneStatus || "unmeasured";
}

export function renderZoneBar(row) {
  if (row && !row.stop && !row.buyLow && !row.trim && (row.rsRank !== undefined || row.stage2 !== undefined)) {
    const rs = Number(row.rsRank);
    const stage = row.stage2 ? "STAGE 2" : "STAGE —";
    const pct = Number.isFinite(rs) ? Math.max(4, Math.min(100, 50 + rs)) : (row.stage2 ? 72 : 28);
    return `<div class="zone-cell">
      <div class="rs-bar" title="RS / Stage 2"><span style="width:${pct}%"></span></div>
      <div class="zone-meta-row mono"><span class="zone-pill ${row.stage2 ? "zone-buy" : "zone-muted"}">${stage}</span><span>RS ${Number.isFinite(rs) ? formatPct(rs) : "—"}</span></div>
    </div>`;
  }
  const pos = zonePositionPct(row || {});
  const zm = zoneMeta(row.zoneStatus);
  return `<div class="zone-cell">
    <div class="zone-track">
      <div class="zone-buy-band" style="left:${pos.buyLowPct}%;width:${Math.max(4, pos.buyHighPct - pos.buyLowPct)}%"></div>
      <div class="zone-mark stop" style="left:${pos.stopPct}%" title="Stop ${formatPrice(row.stop)}"></div>
      <div class="zone-mark trim" style="left:${pos.trimPct}%" title="Trim ${formatPrice(row.trim)}"></div>
      ${pos.pricePct !== null ? `<div class="zone-price-dot" style="left:${pos.pricePct}%;border-color:${zm.color};box-shadow:0 0 10px ${zm.color}"></div>` : ""}
    </div>
    <div class="zone-meta-row mono">
      <span class="zone-pill ${zm.cls}">${zm.label}</span>
      <span>S ${formatPrice(row.stop)}</span>
      <span>B ${formatPrice(row.buyLow)}–${formatPrice(row.buyHigh)}</span>
      <span>T ${formatPrice(row.trim)}</span>
    </div>
  </div>`;
}

export const PILLAR_IDS = [
  "capital_flows",
  "price_action_confirms",
  "catalyst_significance",
  "business_about_to_inflect",
];

function pillarStateOfInfo(info) {
  if (!info) return "unmeasured";
  if (typeof info === "string") return info;
  if (typeof info === "boolean") return info ? "pass" : "fail";
  if (info.state) return info.state;
  if (info.passed === true) return "pass";
  const hasScore = info.score !== null && info.score !== undefined && info.score !== "";
  if (info.passed === false && hasScore) return "fail";
  if (hasScore) return Number(info.score) >= 4 ? "pass" : "fail";
  return "unmeasured";
}

function asPillarRow(input) {
  if (!Array.isArray(input)) return input || {};
  const pillars = {};
  PILLAR_KEYS.forEach((k, i) => {
    const info = input[i] && typeof input[i] === "object" ? input[i] : (input.find((p) => p && typeof p === "object" && (p.key === k || p.id === PILLAR_IDS[i])) || {});
    const raw = typeof input[i] === "boolean" || typeof input[i] === "string" ? { state: pillarStateOfInfo(input[i]) } : info;
    const score = raw.score === null || raw.score === undefined || raw.score === "" || !Number.isFinite(Number(raw.score)) ? null : Number(raw.score);
    pillars[k] = { state: pillarStateOfInfo(raw), score, evidence: raw.evidence || [], derived: Boolean(raw.derived) };
  });
  return { pillars };
}

export function pillarInfo(row, k) {
  return row?.pillars?.[k] || { state: row?.pillarStates?.[k] || "unmeasured", score: null, evidence: [], source: "pending" };
}

export function renderPillarChips(input) {
  const row = asPillarRow(input);
  return `<div class="pillar-leds">${PILLAR_KEYS.map((k) => {
    const info = pillarInfo(row, k);
    const st = info.state || "unmeasured";
    return `<span class="pled ${st}${info.derived ? " derived" : ""}">${PILLAR_META[k].short}${info.score !== null && info.score !== undefined ? `<i class="pscore">${info.score}</i>` : ""}</span>`;
  }).join("")}</div>`;
}

export function renderPillarRadar(input, size = 210) {
  const row = asPillarRow(input);
  const cx = size / 2, cy = size / 2, r = size * 0.36;
  const vals = PILLAR_KEYS.map((k) => {
    const info = pillarInfo(row, k);
    if (info.score !== null && info.score !== undefined) return Math.max(0.12, Math.min(1, info.score / 5));
    const s = info.state;
    return s === "pass" ? 1 : s === "fail" ? 0.3 : 0.12;
  });
  const dirs = [[0, -1], [1, 0], [0, 1], [-1, 0]];
  const poly = vals.map((v, i) => `${(cx + dirs[i][0] * r * v).toFixed(1)},${(cy + dirs[i][1] * r * v).toFixed(1)}`).join(" ");
  const outer = dirs.map(([dx, dy]) => `${(cx + dx * r).toFixed(1)},${(cy + dy * r).toFixed(1)}`).join(" ");
  const mid = dirs.map(([dx, dy]) => `${(cx + dx * r * 0.5).toFixed(1)},${(cy + dy * r * 0.5).toFixed(1)}`).join(" ");
  const labels = ["P1", "P2", "P3", "P4"];
  const labelPos = [[cx, 12], [size - 10, cy + 3], [cx, size - 4], [10, cy + 3]];
  return `<svg width="${size}" height="${size}" viewBox="0 0 ${size} ${size}" aria-label="Four pillar radar">
    <polygon points="${outer}" fill="none" stroke="rgba(148,163,184,0.22)" stroke-width="1"/>
    <polygon points="${mid}" fill="none" stroke="rgba(148,163,184,0.12)" stroke-dasharray="2 2"/>
    <line x1="${cx}" y1="${cy - r}" x2="${cx}" y2="${cy + r}" stroke="rgba(148,163,184,0.12)"/>
    <line x1="${cx - r}" y1="${cy}" x2="${cx + r}" y2="${cy}" stroke="rgba(148,163,184,0.12)"/>
    <polygon class="radar-fill" points="${poly}" fill="rgba(16,185,129,0.24)" stroke="#10b981" stroke-width="1.8"/>
    ${vals.map((v, i) => {
      const px = cx + dirs[i][0] * r * v, py = cy + dirs[i][1] * r * v;
      const s = pillarInfo(row, PILLAR_KEYS[i]).state;
      const c = s === "pass" ? "#10b981" : s === "fail" ? "#f43f5e" : "#64748b";
      return `<circle cx="${px.toFixed(1)}" cy="${py.toFixed(1)}" r="3.2" fill="${c}"/>`;
    }).join("")}
    ${labels.map((l, i) => `<text x="${labelPos[i][0]}" y="${labelPos[i][1]}" text-anchor="middle" fill="#8b9bb4" font-size="9" font-family="monospace">${l}</text>`).join("")}
  </svg>`;
}

export function barDay(t) {
  if (t === null || t === undefined || t === "") return "";
  if (typeof t === "number" || /^\d{9,13}$/.test(String(t))) {
    const n = Number(t);
    return new Date(n > 1e12 ? n : n * 1000).toISOString().slice(0, 10);
  }
  if (typeof t === "object" && t.year) return `${t.year}-${String(t.month).padStart(2, "0")}-${String(t.day).padStart(2, "0")}`;
  return String(t).slice(0, 10);
}

export function renderCandleChart(container, candles, row, { height = 420, onCrosshair } = {}) {
  if (!container) return null;
  container.innerHTML = "";
  const LWC = window.LightweightCharts;
  if (!LWC) {
    container.innerHTML = '<div class="chart-fallback">Chart library unavailable. Levels: Stop ' + formatPrice(row?.stop) + " · Buy " + formatPrice(row?.buyLow) + "–" + formatPrice(row?.buyHigh) + " · Trim " + formatPrice(row?.trim) + "</div>";
    return null;
  }
  const chart = LWC.createChart(container, {
    width: container.clientWidth || 720,
    height,
    layout: {
      background: { type: "solid", color: "#070b12" },
      textColor: "#8b9bb4",
      fontFamily: "'JetBrains Mono', 'Cascadia Code', ui-monospace, monospace",
      fontSize: 11,
    },
    grid: {
      vertLines: { color: "rgba(148, 163, 184, 0.06)" },
      horzLines: { color: "rgba(148, 163, 184, 0.07)" },
    },
    crosshair: {
      mode: LWC.CrosshairMode?.Normal ?? 0,
      vertLine: { color: "rgba(56, 189, 248, 0.45)", width: 1, style: 2 },
      horzLine: { color: "rgba(56, 189, 248, 0.45)", width: 1, style: 2 },
    },
    rightPriceScale: { borderColor: "rgba(29, 41, 61, 0.9)" },
    timeScale: { borderColor: "rgba(29, 41, 61, 0.9)", timeVisible: false },
  });
  const candleSeries = chart.addCandlestickSeries({
    upColor: "#10b981",
    downColor: "#f43f5e",
    borderUpColor: "#10b981",
    borderDownColor: "#f43f5e",
    wickUpColor: "#10b981",
    wickDownColor: "#f43f5e",
  });
  const volSeries = chart.addHistogramSeries({ priceFormat: { type: "volume" }, priceScaleId: "" });
  volSeries.priceScale().applyOptions({ scaleMargins: { top: 0.8, bottom: 0 } });

  let clean = (candles || [])
    .map((c) => ({
      time: barDay(c.time ?? c.date),
      open: Number(c.open),
      high: Number(c.high),
      low: Number(c.low),
      close: Number(c.close),
      volume: Number(c.volume || 0),
    }))
    .filter((c) => c.time && Number.isFinite(c.open) && Number.isFinite(c.close))
    .sort((a, b) => a.time.localeCompare(b.time));
  // Lightweight Charts rejects duplicate days (a live partial bar repeating the last close).
  const deduped = [];
  for (const c of clean) {
    if (deduped.length && deduped[deduped.length - 1].time === c.time) deduped[deduped.length - 1] = c;
    else deduped.push(c);
  }
  clean = deduped;

  if (clean.length) {
    candleSeries.setData(clean.map(({ time, open, high, low, close }) => ({ time, open, high, low, close })));
    volSeries.setData(clean.map((c) => ({
      time: c.time,
      value: c.volume,
      color: c.close >= c.open ? "rgba(16, 185, 129, 0.28)" : "rgba(244, 63, 94, 0.28)",
    })));
  }
  if (row) {
    if (row.stop) candleSeries.createPriceLine({ price: row.stop, color: "#f43f5e", lineWidth: 1.5, lineStyle: 2, axisLabelVisible: true, title: "STOP" });
    if (row.buyLow) candleSeries.createPriceLine({ price: row.buyLow, color: "#10b981", lineWidth: 1.5, lineStyle: 0, axisLabelVisible: true, title: "BUY LOW" });
    if (row.buyHigh) candleSeries.createPriceLine({ price: row.buyHigh, color: "#10b981", lineWidth: 1, lineStyle: 2, axisLabelVisible: true, title: "BUY HIGH" });
    if (row.trim) candleSeries.createPriceLine({ price: row.trim, color: "#f59e0b", lineWidth: 1.5, lineStyle: 1, axisLabelVisible: true, title: "TRIM" });
  }
  chart.timeScale().fitContent();
  if (typeof onCrosshair === "function") {
    chart.subscribeCrosshairMove((param) => {
      const dd = param.seriesData ? param.seriesData.get(candleSeries) : null;
      const vol = param.seriesData ? param.seriesData.get(volSeries) : null;
      onCrosshair(param, dd, vol, clean);
    });
  }
  const ro = new ResizeObserver(() => {
    if (container.clientWidth > 0) chart.applyOptions({ width: container.clientWidth });
  });
  ro.observe(container);
  return { chart, candleSeries, volSeries, ro, clean };
}

export function renderTimeline(items, maybeItems, opts = {}) {
  if (items && typeof items === "object" && !Array.isArray(items) && "innerHTML" in items) {
    const container = items;
    const rows = Array.isArray(maybeItems) ? maybeItems : [];
    const { selectedId = null, onSelect = null } = opts || {};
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
    return;
  }
  if (!items || !items.length) {
    return '<div class="empty-panel"><span class="badge-empty">NO CATALYSTS CACHED</span></div>';
  }
  return `<div class="timeline-rail">${items.map((it) => {
    const days = it.days;
    const chip = days === null || days === undefined ? "TBD" : (days >= 0 ? "T-" + days + "d" : "T+" + Math.abs(days) + "d");
    return `<div class="tl-node ${it.tier === 1 ? "t1" : ""} ${it.current ? "current" : ""}">
      <div class="tl-top"><strong class="mono">${escapeHtml(it.ticker || it.form || "")}</strong><span class="tl-days">${escapeHtml(chip)}</span></div>
      <span class="tl-desc">${escapeHtml(it.title || "")}</span>
      <span class="tl-date mono">${escapeHtml(it.date || "")}${it.tier ? " · T" + it.tier : ""}</span>
    </div>`;
  }).join("")}</div>`;
}

export function renderSparkline(values, { width = 64, height = 20, color = "#10b981", fill = false } = {}) {
  if (!values || values.length < 2) {
    return `<svg width="${width}" height="${height}" viewBox="0 0 ${width} ${height}"><line x1="2" y1="${height / 2}" x2="${width - 2}" y2="${height / 2}" stroke="rgba(148,163,184,0.25)" stroke-dasharray="3 3" stroke-width="1.5"/></svg>`;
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
  return `<svg width="${width}" height="${height}" viewBox="0 0 ${width} ${height}">
    ${fill ? `<polygon points="${area}" fill="${color}" fill-opacity="0.14"/>` : ""}
    <polyline points="${line}" fill="none" stroke="${color}" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"/>
    <circle cx="${last[0]}" cy="${last[1]}" r="2.3" fill="${color}"/>
  </svg>`;
}

const n2 = (v) => (v === null || v === undefined || !Number.isFinite(Number(v)) ? null : Number(v));
const f2 = (v, d = 2) => (n2(v) === null ? "—" : Number(v).toFixed(d));
const pctS = (v) => (n2(v) === null ? "—" : (Number(v) > 0 ? "+" : "") + Number(v).toFixed(1) + "%");
const yn = (v) => (v === true ? "yes" : v === false ? "no" : "n/a");
const pctOf = (v) => (n2(v) === null ? "—" : (Number(v) * 100).toFixed(1) + "%");

function evidenceLines(key, p, row) {
  const ev = p?.evidence || {};
  const out = [];
  if (key === "p1_flow") {
    if (n2(ev.up_down_vol_ratio_20d) !== null) out.push(`Up/down volume 20d ${f2(ev.up_down_vol_ratio_20d)}x · 50d ${f2(ev.up_down_vol_ratio_50d)}x`);
    const lv = Array.isArray(ev.absorbed_levels) ? ev.absorbed_levels : [];
    if (lv.length) {
      const ease = lv.filter((l) => /ease/i.test(l.ease_label || "")).length;
      const last = lv[lv.length - 1];
      out.push(`${lv.length} prior key levels broken (${ease} eaten with ease)`);
      if (last) out.push(`Last: $${f2(last.level)} broken ${last.breakout_date} on ${f2(last.breakout_volume_ratio, 1)}x volume, ${last.ease_label || ""}`);
    }
    const sub = ev.sub_item_scores || {};
    const bits = Object.entries(sub).filter(([, v]) => n2(v) !== null).map(([k, v]) => `${k.replace(/_/g, " ")} ${v}/5`);
    if (bits.length) out.push(bits.join(" · "));
  } else if (key === "p2_price") {
    if (n2(ev.close) !== null) out.push(`Close $${f2(ev.close)} · 50d $${f2(ev.sma50)} · 200d $${f2(ev.sma200)}`);
    out.push(`Stage 2 structure: ${ev.stage2 ? "yes" : "no"}`);
    if (n2(ev.excess_20d_vs_spy_pct) !== null) out.push(`20d vs SPY ${pctS(ev.excess_20d_vs_spy_pct)}`);
    const c = ev.checks || {};
    const names = { close_above_sma50: "above 50d", close_above_sma200: "above 200d", sma50_above_sma200: "50d>200d", rs_vs_spy_20d_positive: "RS vs SPY > 0", clv_20d_constructive: "closes near highs", pullback_contained: "contained pullbacks" };
    const ok = Object.keys(names).filter((k) => c[k]).map((k) => names[k]);
    const bad = Object.keys(names).filter((k) => k in c && !c[k]).map((k) => names[k]);
    if (ok.length) out.push("Passing: " + ok.join(", "));
    if (bad.length) out.push("Not yet: " + bad.join(", "));
  } else if (key === "p3_catalyst") {
    for (const line of Array.isArray(ev.scheduled_catalysts) ? ev.scheduled_catalysts : []) out.push(String(line));
    if (row) out.push(`Bench catalyst (Tier ${row.tier}): ${row.actionLabel}`);
    if (p?.catalyst_tier_label) out.push(`${ev.scheduled_catalysts ? "Catalyst" : "Filing"} tier: ${p.catalyst_tier_label}`);
    const hits = Array.isArray(ev.direct_hits) ? ev.direct_hits : [];
    if (ev.event_count) out.push(`${ev.event_count} filing events · ${hits.length} direct hits on revenue/earnings`);
    const top = hits.find((h) => h.counts_as_catalyst) || hits[0];
    if (top) out.push(`${top.event_date} ${top.change_type || ""}: ${String(top.summary || "").slice(0, 120)}`);
    if (p?.status === "unmeasured" && ev.reason) out.push(`Unmeasured: ${ev.reason}`);
  } else if (key === "p4_inflect") {
    if (ev.quarter_count) out.push(`${ev.quarter_count} quarters of history · ${ev.revenue_quarters || 0} revenue quarters`);
    if (ev.hard_catalyst?.hard_catalyst) out.push(`Hard catalyst on file: ${ev.hard_catalyst.catalyst_tier_label || "yes"}`);
    if (p?.status === "unmeasured") out.push(`Unmeasured: ${String(ev.reason || "not scored").replace(/_/g, " ")}`);
    if (ev.note) out.push(ev.note);
  }
  return out;
}

export function pillarsFromBrief(brief, row) {
  const res = {};
  for (const p of brief?.pillars || []) {
    const key = BRIEF_ID_TO_KEY[p.id];
    if (!key) continue;
    const score = n2(p.score);
    let state = "unmeasured";
    if (p.status === "measured" || score !== null) state = p.passed ? "pass" : "fail";
    res[key] = { state, score, status: p.status || state, evidence: evidenceLines(key, p, row), asOf: brief.as_of || null, source: "research brief" };
  }
  return res;
}

function deriveP4(fund) {
  const inf = fund && fund.inflection;
  const qs = (fund && fund.quarters) || [];
  if (!inf || n2(inf.score) === null || !qs.length) return null;
  const max = n2(inf.max_score) || 4;
  const raw = n2(inf.score);
  const score = Math.max(1, Math.min(5, Math.round((raw / max) * 5)));
  const rev = qs.filter((q) => n2(q.revenue) !== null);
  const ev = [];
  if (rev.length) {
    ev.push("Revenue by quarter: " + rev.slice(-4).map((q) => `${String(q.period_end).slice(2, 7)} ${formatMoney(q.revenue)}${n2(q.revenue_yoy) !== null ? " (" + pctS(q.revenue_yoy * 100) + " YoY)" : ""}`).join(" → "));
  } else {
    ev.push(`${qs.length} quarters stored, but no revenue tagged in XBRL`);
  }
  const gm = qs.filter((q) => n2(q.gross_margin) !== null).slice(-4);
  if (gm.length) ev.push("Gross margin: " + gm.map((q) => pctOf(q.gross_margin)).join(" → "));
  const om = qs.filter((q) => n2(q.operating_margin) !== null).slice(-4);
  if (om.length) ev.push("Operating margin: " + om.map((q) => pctOf(q.operating_margin)).join(" → "));
  ev.push(`SEC inflection ${raw}/${max}: revenue growth accelerating ${yn(inf.revenue_growth_accelerating)} · margins turning up ${yn(inf.margins_turning_up)} · losses narrowing ${yn(inf.losses_narrowing)} · dilution ok ${yn(inf.dilution_ok)}`);
  ev.push("Derived from SEC XBRL company facts (brief had no quarterly history).");
  return { state: raw >= 3 ? "pass" : "fail", score, derived: true, status: "derived", evidence: ev, asOf: (fund.as_of || "").slice(0, 10) || null, source: "derived · SEC XBRL" };
}

function deriveP3(row, earn, fund) {
  const hist = (earn && earn.history) || [];
  const tier = Number(row.tier) || null;
  if (!hist.length && !tier) return null;
  const ev = [];
  ev.push(`Bench catalyst (Tier ${tier ?? "?"}): ${row.actionLabel}${row.nextDate ? " · " + row.nextDate : ""}${row.calDays !== null && row.calDays !== undefined ? " (T-" + row.calDays + "d)" : ""}`);
  if (hist.length) {
    const last = hist[hist.length - 1];
    ev.push(`Filed earnings 8-Ks (Item 2.02): ${hist.slice(-4).map((h) => h.date).join(", ")} · last ${last.date}`);
  }
  const rev = ((fund && fund.quarters) || []).filter((q) => n2(q.revenue_yoy) !== null);
  if (rev.length) {
    const q = rev[rev.length - 1];
    ev.push(`Latest filed quarter ${q.period_end}: revenue ${formatMoney(q.revenue)}, ${pctS(q.revenue_yoy * 100)} YoY (${q.form || "SEC"} filed ${q.filed || ""})`);
  }
  let score, state;
  if (tier === 1) { score = 5; state = "pass"; }
  else if (tier === 2) { score = 3; state = "fail"; }
  else { score = 1; state = "fail"; }
  ev.push(tier === 1 ? "Tier 1 filed/dated catalyst → derived pass." : "Tier 2 earnings-type catalyst: eligible, scored like the brief's measured Tier 2 names (3/5, not a pass).");
  return { state, score, derived: true, status: "derived", evidence: ev, asOf: (earn && earn.as_of ? String(earn.as_of).slice(0, 10) : null), source: "derived · SEC filings + bench catalyst" };
}

export function applyBriefAndSec(row, brief, sec) {
  row.pillars = row.pillars || {};
  if (brief) {
    const bp = pillarsFromBrief(brief, row);
    for (const k of PILLAR_KEYS) {
      if (!bp[k]) continue;
      const prev = row.pillars[k];
      const incomingWeak = bp[k].state === "unmeasured" || bp[k].score === null || bp[k].score === undefined;
      const prevStrong = prev && prev.state && prev.state !== "unmeasured" && prev.score !== null && prev.score !== undefined;
      if (incomingWeak && prevStrong) continue;
      row.pillars[k] = bp[k];
    }
    row.briefVerdict = brief.verdict_label || brief.verdict || row.briefVerdict || null;
    if (brief.verdict) row.briefVerdictCode = brief.verdict;
    if (Array.isArray(brief.instant_pass_reasons)) row.instantPassReasons = brief.instant_pass_reasons;
  }
  const p4 = row.pillars.p4_inflect;
  if (!p4 || (p4.state === "unmeasured" && !p4.derived)) {
    const d4 = deriveP4(sec?.fundamentals);
    if (d4) row.pillars.p4_inflect = d4;
  }
  const p3 = row.pillars.p3_catalyst;
  if (!p3 || (p3.state === "unmeasured" && !p3.derived)) {
    const d3 = deriveP3(row, sec?.earnings, sec?.fundamentals);
    if (d3) row.pillars.p3_catalyst = d3;
  }
  let pass = 0;
  row.pillarStates = row.pillarStates || {};
  for (const k of PILLAR_KEYS) {
    if (!row.pillars[k]) row.pillars[k] = { state: "unmeasured", score: null, evidence: [], source: "pending" };
    row.pillarStates[k] = row.pillars[k].state;
    if (row.pillars[k].state === "pass") pass++;
  }
  row.passCount = pass;
  return row;
}

const _lastShown = new WeakMap();
export function tickPrice(el, value, formatter = formatPrice) {
  if (!el) return;
  const txt = formatter(value);
  const prev = _lastShown.get(el);
  el.textContent = txt;
  _lastShown.set(el, txt);
  if (prev !== undefined && prev !== txt && prev !== "—" && txt !== "—" && !REDUCED_MOTION) {
    const up = Number(String(value)) >= Number(String(prev).replace(/[^0-9.-]/g, ""));
    el.classList.remove("tick-up", "tick-down");
    void el.offsetWidth;
    el.classList.add(up ? "tick-up" : "tick-down");
  }
}

function renderRegime(g) {
  const pill = document.getElementById("regimePill");
  if (!pill || !g) return;
  const isOpen = Boolean(g.gate_open);
  pill.classList.toggle("open", isOpen);
  const stateEl = document.getElementById("regimeState");
  const metaEl = document.getElementById("regimeMeta");
  const spark = document.getElementById("regimeSpark");
  if (stateEl) stateEl.textContent = `IWM ${g.state || (isOpen ? "OPEN" : "CASH")}`;
  if (metaEl) metaEl.textContent = `${formatPrice(g.close)} vs ${formatPrice(g.sma200)} (${formatPct(g.gap_pct)})`;
  const closes = (g.history || []).map((h) => Number(h.close)).filter(Number.isFinite);
  if (spark) spark.innerHTML = renderSparkline(closes, { width: 64, height: 20, color: isOpen ? "#10b981" : "#f59e0b", fill: false });
}

export function setSyncState(mode) {
  const el = document.getElementById("liveStatus");
  if (!el) return;
  mode = String(mode || "cached").toLowerCase();
  el.classList.remove("cached", "syncing", "live-flash");
  if (mode === "cached") {
    el.classList.add("cached");
    el.innerHTML = '<span class="live-dot"></span>CACHED';
  } else if (mode === "syncing") {
    el.classList.add("syncing");
    el.innerHTML = '<span class="live-dot"></span>SYNCING';
  } else {
    el.innerHTML = '<span class="live-dot"></span>LIVE';
    if (!REDUCED_MOTION) el.classList.add("live-flash");
  }
}

function headerHtml(activePage) {
  const tabs = PAGES.map((p) => `<a class="mode-tab${p.id === activePage ? " active" : ""}" href="${p.href}" data-page="${p.id}">${p.label}${p.key ? ` <kbd>${p.key}</kbd>` : ""}</a>`).join("");
  return `<header class="cmd-bar">
    <div class="cmd-left">
      <a class="brand-btn" href="/" id="brandHome" title="Home">
        <span class="brand-mark">OL</span>
        <span class="brand-text">OLD LOGAN <span class="brand-sep">//</span> <strong>TERMINAL PRO</strong></span>
      </a>
      <nav class="mode-tabs" role="navigation">${tabs}</nav>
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
      <div class="live-clock mono cached" id="liveStatus" data-sync-pill="syncPill"><span class="live-dot"></span>CACHED</div>
    </div>
  </header>
  <div class="palette-backdrop" id="paletteModal" aria-hidden="true">
    <div class="palette-box" role="dialog" aria-label="Command Palette">
      <div class="palette-input-row">
        <span class="palette-ico">⌘</span>
        <input type="text" id="paletteInput" placeholder="Type ticker (ETON, KLIC, VCEL…) or command…" autocomplete="off" />
        <kbd>Esc</kbd>
      </div>
      <div class="palette-list" id="paletteList"></div>
    </div>
  </div>`;
}

let _headerApi = null;
let _externalPalette = false;
let _paletteTickers = [];
let _paletteActions = [];

export function mountHeader({ activePage = "home", onTicker = null, extraActions = [], getTickers = null, actions = [], bindPalette = true } = {}) {
  if (!bindPalette) _externalPalette = true;
  if (_headerApi && document.getElementById("paletteModal")) return _headerApi;
  const wrap = document.createElement("div");
  wrap.innerHTML = headerHtml(activePage);
  const nodes = Array.from(wrap.childNodes);
  const kitHost = document.getElementById("kitHeader");
  const mountHost = document.getElementById("headerMount");
  const bar = document.getElementById("cmdBar");
  if (kitHost) kitHost.replaceWith(...nodes);
  else if (mountHost) mountHost.replaceWith(...nodes.filter((n) => n.nodeType === 1 && n.tagName === "HEADER"), ...nodes.filter((n) => !(n.nodeType === 1 && n.tagName === "HEADER")));
  else if (bar) {
    const newHeader = nodes.find((n) => n.nodeType === 1 && n.tagName === "HEADER");
    if (newHeader) bar.replaceWith(newHeader);
    nodes.filter((n) => n !== newHeader).forEach((n) => document.body.appendChild(n));
  } else {
    nodes.reverse().forEach((n) => document.body.insertBefore(n, document.body.firstChild));
  }

  const palette = { open: false, idx: 0, remote: [] };
  const $ = (id) => document.getElementById(id);

  renderRegime(IWM_SEED);
  setSyncState("cached");

  apiFetch("/api/iwm-gate", { timeoutMs: 6000 }).then((res) => {
    if (res.ok && res.data?.close) renderRegime(res.data);
  });

  function paletteItems(q) {
    const s = q.trim().toLowerCase();
    const pages = PAGES.map((p) => ({ label: "Go: " + p.label, sub: p.href, run: () => { window.location.href = p.href; } }));
    const extraTickers = [];
    try {
      const fromGetter = typeof getTickers === "function" ? (getTickers() || []) : [];
      for (const r of [...fromGetter, ..._paletteTickers]) {
        const t = String((r && r.ticker) || r || "").toUpperCase();
        if (t) extraTickers.push({ t, sub: (r && (r.sub || r.sector)) || "Idea" });
      }
    } catch (e) { /* ignore */ }
    const bench = [...BENCH_TICKERS.map((t) => ({ t, sub: "Ready Bench" })), ...extraTickers].map(({ t, sub }) => ({
      label: t + " — Ticker research",
      sub,
      run: () => {
        if (typeof onTicker === "function") onTicker(t);
        else window.location.href = tickerHref(t);
      },
    }));
    const remote = (palette.remote || []).map((r) => ({
      label: (r.ticker || "") + (r.name ? " — " + r.name : ""),
      sub: r.source || "search",
      run: () => {
        const t = String(r.ticker || "").toUpperCase();
        if (typeof onTicker === "function") onTicker(t);
        else window.location.href = tickerHref(t);
      },
    }));
    const actions = [
      { label: "Action: Open Journal", sub: "/journal", run: () => { window.location.href = "/journal"; } },
      ...extraActions,
      ...(Array.isArray(actions) ? actions : []),
      ..._paletteActions,
    ];
    const base = [...bench, ...remote, ...pages, ...actions];
    const seen = new Set();
    const uniq = [];
    for (const it of base) {
      const k = it.label;
      if (seen.has(k)) continue;
      seen.add(k);
      uniq.push(it);
    }
    return s ? uniq.filter((x) => (x.label + " " + x.sub).toLowerCase().includes(s)) : uniq.slice(0, 18);
  }

  function renderPalette(q) {
    const items = paletteItems(q);
    if (palette.idx >= items.length) palette.idx = 0;
    $("paletteList").innerHTML = items.map((it, i) =>
      `<div class="pal-item ${i === palette.idx ? "active" : ""}" data-i="${i}"><strong>${escapeHtml(it.label)}</strong><span class="pal-sub">${escapeHtml(it.sub)}</span></div>`
    ).join("") || '<div class="pal-item"><span class="pal-sub">No matches</span></div>';
    $("paletteList").querySelectorAll(".pal-item[data-i]").forEach((el) => {
      el.addEventListener("click", () => { items[Number(el.dataset.i)].run(); closePalette(); });
    });
  }

  function openPalette() {
    palette.open = true;
    palette.idx = 0;
    $("paletteModal").classList.add("open");
    $("paletteInput").value = "";
    renderPalette("");
    setTimeout(() => $("paletteInput").focus(), 20);
  }
  function closePalette() {
    palette.open = false;
    $("paletteModal").classList.remove("open");
  }

  if (!_externalPalette) $("paletteTrigger")?.addEventListener("click", openPalette);
  if (!_externalPalette) $("paletteModal")?.addEventListener("click", (e) => { if (e.target === $("paletteModal")) closePalette(); });
  if (!_externalPalette) $("paletteInput")?.addEventListener("input", (e) => {
    palette.idx = 0;
    const q = e.target.value.trim();
    renderPalette(q);
    if (q.length >= 1) {
      apiFetch("/api/ticker-hub/search?q=" + encodeURIComponent(q) + "&limit=8", { timeoutMs: 4000 }).then((res) => {
        palette.remote = res.ok ? (res.data?.results || []) : [];
        if (palette.open) renderPalette($("paletteInput").value);
      });
    }
  });

  if (!_externalPalette) window.addEventListener("keydown", (e) => {
    const tag = (e.target && e.target.tagName) || "";
    const typing = tag === "INPUT" || tag === "TEXTAREA";
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
      e.preventDefault();
      palette.open ? closePalette() : openPalette();
      return;
    }
    if (palette.open) {
      const items = paletteItems($("paletteInput").value);
      if (e.key === "Escape") closePalette();
      else if (e.key === "ArrowDown") { e.preventDefault(); palette.idx = (palette.idx + 1) % Math.max(1, items.length); renderPalette($("paletteInput").value); }
      else if (e.key === "ArrowUp") { e.preventDefault(); palette.idx = (palette.idx - 1 + items.length) % Math.max(1, items.length); renderPalette($("paletteInput").value); }
      else if (e.key === "Enter" && items[palette.idx]) { e.preventDefault(); items[palette.idx].run(); closePalette(); }
      return;
    }
    if (typing) return;
    if (e.key === "/") { e.preventDefault(); openPalette(); }
    else if (e.key >= "1" && e.key <= "9") {
      const page = PAGES[Number(e.key) - 1];
      if (page && page.id !== activePage) window.location.href = page.href;
    }
  });

  if (_externalPalette) window.addEventListener("keydown", (e) => {
    const tag = (e.target && e.target.tagName) || "";
    if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || e.ctrlKey || e.metaKey || e.altKey) return;
    const modal = document.getElementById("paletteModal");
    if (modal && modal.classList.contains("open")) return;
    if (e.key >= "1" && e.key <= "9") {
      const page = PAGES[Number(e.key) - 1];
      if (page && page.id !== activePage) window.location.href = page.href;
    }
  });

  _headerApi = {
    openPalette,
    closePalette,
    setSyncState,
    setPaletteTickers: (rows) => { _paletteTickers = Array.isArray(rows) ? rows : []; },
    setPaletteActions: (list) => { _paletteActions = Array.isArray(list) ? list : []; },
  };
  return _headerApi;
}

export function tickerHref(t) {
  const sym = String(t || "").toUpperCase().replace(/[^A-Z0-9.-]/g, "");
  return sym ? "/ticker/" + encodeURIComponent(sym) : "/ticker";
}

/* ---- Compatibility aliases so every v3 page (and later Research/Intel/Lab/System pages) can share this kit ---- */
export function peekCache(url) {
  return readApiCache(url);
}
export function unwrapEnvelope(json, status) {
  return unwrapPayload(json, typeof status === "boolean" ? (status ? 200 : 500) : status);
}
export function setStreamStatus(kind) {
  setSyncState(kind);
}
export function renderSvgSparkline(values, opts = {}) {
  return renderSparkline(values, opts);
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
  _paletteTickers = Array.isArray(rows) ? rows : [];
}
export function setPaletteActions(list) {
  _paletteActions = Array.isArray(list) ? list : [];
}
export function registerPaletteTickers(tickers) {
  for (const t of tickers || []) {
    const sym = String((t && t.ticker) || t || "").toUpperCase();
    if (sym && !_paletteTickers.some((r) => String((r && r.ticker) || r).toUpperCase() === sym)) _paletteTickers.push({ ticker: sym });
  }
}
export function openPalette() {
  if (_headerApi) _headerApi.openPalette();
}
export function closePalette() {
  if (_headerApi) _headerApi.closePalette();
}
export function isPaletteOpen() {
  const modal = document.getElementById("paletteModal");
  return Boolean(modal && modal.classList.contains("open"));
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
  return Math.round(hrs / 24) + "d ago";
}
export function formatInt(v) {
  const n = Number(v);
  if (!Number.isFinite(n)) return "—";
  return Math.round(n).toLocaleString("en-US");
}

