/* Old Logan Capital — Shared Real-Data Client (Read-Only, Zero Order Calls) */
export const PILLAR_KEYS = ["p1_flow", "p2_price", "p3_catalyst", "p4_inflect"];
export const PILLAR_META = {
  p1_flow: { short: "P1", name: "Capital Flows In", desc: "Heavy volume on up days, key levels eaten with ease" },
  p2_price: { short: "P2", name: "Price Action Confirms", desc: "Stage 2 structure, constructive consolidation & breakout" },
  p3_catalyst: { short: "P3", name: "Catalyst Significance", desc: "Tiered business-hitting catalyst (PDUFA > Earnings > PT)" },
  p4_inflect: { short: "P4", name: "Business Inflection", desc: "Fundamental trajectory about to inflect" },
};

// Known Ready Bench metadata from config/ready_bench.json used ONLY while live /api/bench-health streams in
export const BENCH_SEED = [
  { ticker: "ETON", last_close: 62.43, last_date: "2026-12-30", catalyst_tier: 1, starter_low: 59.30, starter_high: 62.50, stop: 44.50, adds: [67.50, 75.37], trim_before: "2027-03-19", action_label: "ET-105 PDUFA Jan 18, 2027; Libervant ages 6-11 PDUFA Mar 29, 2027 — trim by Mar 19", tags: ["Tier 1 PDUFA", "Watchlist (IWM < 200d)"], sector: "Biotech / Pharma" },
  { ticker: "KLIC", last_close: 54.6, last_date: "2026-12-30", catalyst_tier: 2, starter_low: 52.99, starter_high: 55.15, stop: 49.30, adds: [62.79, 66.19], earnings_approx: "2027-02-03", action_label: "Earnings ~Feb 3 (est.)", tags: ["Cyclical exception"], sector: "Semiconductors" },
  { ticker: "USLM", last_close: 101.37, last_date: "2026-12-30", catalyst_tier: 2, starter_low: 96.27, starter_high: 100.34, stop: 90.50, adds: [113.50, 117.97], trim_before: "2027-02-03", action_label: "Trim before ~Feb 3 (est.)", tags: [], sector: "Materials" },
  { ticker: "NTCT", last_close: 41.56, last_date: "2026-12-30", catalyst_tier: 2, starter_low: 34.40, starter_high: 35.90, stop: 30.27, adds: [40.88], earnings_approx: "2027-02-04", action_label: "Earnings ~Feb 4 (est.)", tags: [], sector: "Tech / Networking" },
  { ticker: "QNST", last_close: 20.27, last_date: "2026-12-30", catalyst_tier: 2, starter_low: 18.70, starter_high: 19.70, stop: 16.50, adds: [22.64], earnings_approx: "2027-02-05", action_label: "Fiscal Q2 earnings ~early Feb (est.) — pre-earnings trim", tags: ["Watchlist (IWM < 200d)"], sector: "Digital Media" },
  { ticker: "PEGA", last_close: 28.39, last_date: "2026-12-30", catalyst_tier: 2, starter_low: 26.55, starter_high: 27.28, stop: 24.95, adds: [31.17], trim_before: "2027-02-09", action_label: "Trim before ~Feb 9 (est.)", tags: [], sector: "Enterprise AI / SaaS" },
  { ticker: "PLAB", last_close: 19.68, last_date: "2026-12-30", catalyst_tier: 2, starter_low: 18.48, starter_high: 19.60, stop: 16.26, adds: [20.06, 25.38], trim_before: "2027-02-24", action_label: "Trim before ~Feb 24 (est.)", tags: [], sector: "Semiconductors" },
  { ticker: "DCTH", last_close: 18.97, last_date: "2026-12-30", catalyst_tier: 2, starter_low: 18.60, starter_high: 19.20, stop: 16.40, adds: [21.44, 22.51], earnings_approx: "2027-02-25", action_label: "Q4 earnings ~late Feb (est.) — pre-earnings trim", tags: ["Watchlist (IWM < 200d)"], sector: "MedTech / Oncology" },
  { ticker: "VCEL", last_close: 62.51, last_date: "2026-12-30", catalyst_tier: 2, starter_low: 59.10, starter_high: 61.00, stop: 52.00, adds: [64.50], earnings_approx: "2027-02-25", action_label: "Q4 earnings ~late Feb (est.) — pre-earnings trim", tags: ["Extended (+11.7% vs 50d)", "Watchlist (IWM < 200d)"], sector: "Biotech / RegenMed" },
  { ticker: "STAA", last_close: 24.17, last_date: "2026-12-30", catalyst_tier: 2, starter_low: 23.26, starter_high: 23.93, stop: 22.10, adds: [26.48, 29.57], earnings_approx: "2027-03-02", action_label: "Earnings ~Mar 2 (est.)", tags: [], sector: "MedTech" },
];

const _cache = new Map();

export async function apiGet(path, timeoutMs = 22000) {
  if (_cache.has(path) && Date.now() - _cache.get(path)._t < 15000) return _cache.get(path);
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), timeoutMs);
  try {
    const headers = { Accept: "application/json" };
    const savedKey = window.localStorage?.getItem("tradingbot.api_key") || window.localStorage?.getItem("tb_operator_key");
    if (savedKey) headers["X-API-Key"] = savedKey;
    const res = await fetch(path, { credentials: "same-origin", headers, signal: ctrl.signal });
    if (!res.ok) return { ok: false, status: res.status, data: null };
    const json = await res.json();
    const out = { ok: Boolean(json?.ok ?? true), status: res.status, data: json?.data ?? json };
    _cache.set(path, out);
    out._t = Date.now();
    if (out.ok) writeCache(path, out);
    return out;
  } catch (err) {
    return { ok: false, status: 0, error: String(err?.name || err), data: null };
  } finally {
    clearTimeout(timer);
  }
}

function todayIsoLocal() {
  try {
    return new Intl.DateTimeFormat("en-CA", { timeZone: "America/Chicago", year: "numeric", month: "2-digit", day: "2-digit" }).format(new Date());
  } catch (e) {
    return new Date().toISOString().slice(0, 10);
  }
}

export function daysUntil(dateStr) {
  if (!dateStr) return null;
  const d = new Date(dateStr + "T00:00:00");
  if (Number.isNaN(d.getTime())) return null;
  const now = new Date(todayIsoLocal() + "T00:00:00");
  return Math.round((d - now) / 86400000);
}

export function normalizeBenchRow(seed, healthRow, readyRow) {
  const ticker = (healthRow?.ticker || readyRow?.ticker || seed?.ticker || "").toUpperCase();
  const buyLow = Number(healthRow?.entry_zone_low ?? healthRow?.entry_zone?.low ?? readyRow?.starter_low ?? seed?.starter_low);
  const buyHigh = Number(healthRow?.entry_zone_high ?? healthRow?.entry_zone?.high ?? readyRow?.starter_high ?? seed?.starter_high);
  const stop = Number(healthRow?.stop_price ?? readyRow?.stop ?? readyRow?.stop_used ?? readyRow?.stop_low ?? seed?.stop ?? (Number.isFinite(buyLow) ? buyLow * 0.88 : NaN));
  const adds = readyRow?.adds || readyRow?.adds_zone || seed?.adds || [];
  const trim = Number(healthRow?.trim_target ?? healthRow?.target_price ?? (adds.length ? adds[adds.length - 1] : buyHigh * 1.18));
  const last = Number(healthRow?.last_close ?? readyRow?.last_close ?? readyRow?.price ?? seed?.last_close);
  const hasLivePrice = Number.isFinite(last) && last > 0;

  const zoneId = (z) => (z && typeof z === "object" ? (z.id || z.label || "") : z) || "";
  const ZONE_ALIAS = { in_starter_zone: "in_buy_zone", between_starter_and_add: "above_buy_zone", at_or_above_add: "at_trim_target", below_stop: "below_stop", near_stop: "near_stop" };
  const rawZone = zoneId(healthRow?.zone_status) || zoneId(readyRow?.zone_status);
  let zoneStatus = ZONE_ALIAS[rawZone] || rawZone || "unmeasured";
  if (zoneStatus === "unmeasured" && hasLivePrice && Number.isFinite(stop) && Number.isFinite(buyLow) && Number.isFinite(buyHigh)) {
    if (last <= stop) zoneStatus = "below_stop";
    else if (last <= stop * 1.04) zoneStatus = "near_stop";
    else if (last >= buyLow && last <= buyHigh) zoneStatus = "in_buy_zone";
    else if (Number.isFinite(trim) && last >= trim * 0.98) zoneStatus = "at_trim_target";
    else if (last > buyHigh) zoneStatus = "above_buy_zone";
  }

  const pctTo = (target) => (hasLivePrice && Number.isFinite(target) ? ((target - last) / last) * 100 : null);
  const rawStates = healthRow?.pillar_states || readyRow?.pillar_states || {};
  const pillarStates = {};
  let passCount = 0;
  for (const k of PILLAR_KEYS) {
    const v = rawStates[k];
    const st = typeof v === "object" && v ? String(v.state || "unmeasured") : typeof v === "string" ? v : "unmeasured";
    pillarStates[k] = st;
    if (st === "pass") passCount++;
  }

  const nextDate = readyRow?.trim_before || readyRow?.earnings_approx || seed?.trim_before || seed?.earnings_approx || null;
  const calDays = healthRow?.calendar_days_to_trim ?? daysUntil(nextDate);

  return {
    ticker,
    tier: Number(readyRow?.catalyst_tier ?? seed?.catalyst_tier ?? 2),
    sector: readyRow?.sector || seed?.sector || "Equities",
    last: hasLivePrice ? last : null,
    stop: Number.isFinite(stop) ? stop : null,
    buyLow: Number.isFinite(buyLow) ? buyLow : null,
    buyHigh: Number.isFinite(buyHigh) ? buyHigh : null,
    trim: Number.isFinite(trim) ? trim : null,
    adds,
    zoneStatus,
    pctToStop: healthRow?.pct_to_stop ?? pctTo(stop),
    pctToBuy: healthRow?.pct_to_buy_low ?? pctTo(buyLow),
    pctToTrim: healthRow?.pct_to_trim_target ?? pctTo(trim),
    pillarStates,
    passCount,
    anyFlipped: Boolean(healthRow?.any_pillar_flipped),
    flips: healthRow?.pillar_flips || [],
    nextDate,
    calDays,
    countdownState: healthRow?.countdown_state || (calDays !== null && calDays <= 10 ? "urgent_le_5d" : calDays !== null ? "scheduled" : "unscheduled"),
    actionLabel: readyRow?.action_label || seed?.action_label || "Monitoring catalyst window",
    tags: readyRow?.tags || seed?.tags || [],
    liveHydrated: Boolean(healthRow || readyRow),
  };
}

export function zoneMeta(status) {
  const map = {
    in_buy_zone: { label: "IN BUY ZONE", cls: "zone-buy", color: "#00D09C" },
    above_buy_zone: { label: "ABOVE BUY", cls: "zone-above", color: "#38BDF8" },
    near_stop: { label: "NEAR STOP", cls: "zone-warn", color: "#FFB020" },
    below_stop: { label: "BELOW STOP", cls: "zone-stop", color: "#FF4757" },
    at_trim_target: { label: "AT TRIM", cls: "zone-trim", color: "#A78BFA" },
    unmeasured: { label: "ZONE PENDING", cls: "zone-muted", color: "#64748B" },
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

export function fmtPrice(v) {
  if (v === null || v === undefined || v === "") return "—";
  const n = Number(v);
  return Number.isFinite(n) ? "$" + n.toFixed(2) : "—";
}
export function fmtPct(v) {
  if (v === null || v === undefined || !Number.isFinite(Number(v))) return "—";
  const n = Number(v);
  return (n > 0 ? "+" : "") + n.toFixed(1) + "%";
}
export function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

export function renderSvgSparkline(values, { width = 88, height = 26, color = "#00D09C", fill = true } = {}) {
  if (!values || values.length < 2) {
    return `<svg width="${width}" height="${height}" viewBox="0 0 ${width} ${height}" class="spark-empty"><line x1="2" y1="${height/2}" x2="${width-2}" y2="${height/2}" stroke="rgba(148,163,184,0.25)" stroke-dasharray="3 3" stroke-width="1.5"/></svg>`;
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

// /api/chart returns UNIX seconds; Lightweight Charts v4 needs yyyy-mm-dd strings.
export function barDay(t) {
  if (t === null || t === undefined || t === "") return "";
  if (typeof t === "number" || /^\d{9,13}$/.test(String(t))) {
    const n = Number(t);
    return new Date(n > 1e12 ? n : n * 1000).toISOString().slice(0, 10);
  }
  if (typeof t === "object" && t.year) return `${t.year}-${String(t.month).padStart(2, "0")}-${String(t.day).padStart(2, "0")}`;
  return String(t).slice(0, 10);
}

const LS_PREFIX = "ol_proto_cache_v1:";
export function readCache(path) {
  try {
    const raw = window.localStorage?.getItem(LS_PREFIX + path);
    if (!raw) return null;
    const o = JSON.parse(raw);
    return o && o.data !== undefined ? o : null;
  } catch (e) { return null; }
}
function writeCache(path, out) {
  try { window.localStorage?.setItem(LS_PREFIX + path, JSON.stringify({ ok: out.ok, status: out.status, data: out.data, saved_at: Date.now() })); } catch (e) {}
}
export function readyRowsOf(data) {
  if (!data) return [];
  if (Array.isArray(data)) return data;
  return data.rows || data.bench || [];
}

export function mountLightweightChart(container, candles, row, { height = 400 } = {}) {
  container.innerHTML = "";
  const LWC = window.LightweightCharts;
  if (!LWC) {
    container.innerHTML = '<div class="chart-fallback">TradingView Lightweight Charts library unavailable.</div>';
    return null;
  }
  const chart = LWC.createChart(container, {
    width: container.clientWidth || 720,
    height,
    layout: {
      background: { type: "solid", color: "#0B0F17" },
      textColor: "#94A3B8",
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
    rightPriceScale: { borderColor: "rgba(148, 163, 184, 0.14)" },
    timeScale: { borderColor: "rgba(148, 163, 184, 0.14)", timeVisible: false },
  });

  const candleSeries = chart.addCandlestickSeries({
    upColor: "#00D09C",
    downColor: "#FF4757",
    borderUpColor: "#00D09C",
    borderDownColor: "#FF4757",
    wickUpColor: "#00D09C",
    wickDownColor: "#FF4757",
  });

  const volSeries = chart.addHistogramSeries({
    priceFormat: { type: "volume" },
    priceScaleId: "",
  });
  volSeries.priceScale().applyOptions({ scaleMargins: { top: 0.80, bottom: 0 } });

  const clean = (candles || [])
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
  // Lightweight Charts rejects duplicate days (e.g. a live partial bar repeating the last close).
  const deduped = [];
  for (const c of clean) {
    if (deduped.length && deduped[deduped.length - 1].time === c.time) deduped[deduped.length - 1] = c;
    else deduped.push(c);
  }
  clean.length = 0;
  clean.push(...deduped);

  if (clean.length) {
    candleSeries.setData(clean.map(({ time, open, high, low, close }) => ({ time, open, high, low, close })));
    volSeries.setData(
      clean.map((c) => ({
        time: c.time,
        value: c.volume,
        color: c.close >= c.open ? "rgba(0, 208, 156, 0.28)" : "rgba(255, 71, 87, 0.28)",
      }))
    );
  }

  if (row) {
    if (row.stop) {
      candleSeries.createPriceLine({ price: row.stop, color: "#FF4757", lineWidth: 1.5, lineStyle: 2, axisLabelVisible: true, title: "STOP" });
    }
    if (row.buyLow) {
      candleSeries.createPriceLine({ price: row.buyLow, color: "#00D09C", lineWidth: 1.5, lineStyle: 0, axisLabelVisible: true, title: "BUY LOW" });
    }
    if (row.buyHigh) {
      candleSeries.createPriceLine({ price: row.buyHigh, color: "#00D09C", lineWidth: 1, lineStyle: 2, axisLabelVisible: true, title: "BUY HIGH" });
    }
    if (row.trim) {
      candleSeries.createPriceLine({ price: row.trim, color: "#FFB020", lineWidth: 1.5, lineStyle: 2, axisLabelVisible: true, title: "TRIM" });
    }
  }

  chart.timeScale().fitContent();
  const ro = new ResizeObserver(() => {
    if (container.clientWidth > 0) chart.applyOptions({ width: container.clientWidth });
  });
  ro.observe(container);
  return { chart, candleSeries, volSeries, ro, clean };
}

/* ===== GB-85: real pillar data, buy distance, cached-first fetch ===== */
export const BRIEF_ID_TO_KEY = {
  capital_flows: "p1_flow",
  price_action_confirms: "p2_price",
  catalyst_significance: "p3_catalyst",
  business_about_to_inflect: "p4_inflect",
  quality_growth_business: "p4_inflect",
};

const n2 = (v) => (v === null || v === undefined || !Number.isFinite(Number(v)) ? null : Number(v));
const f2 = (v, d = 2) => (n2(v) === null ? "—" : Number(v).toFixed(d));
const pctS = (v) => (n2(v) === null ? "—" : (Number(v) > 0 ? "+" : "") + Number(v).toFixed(1) + "%");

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
    if (sub.insider_form4 === null || sub.insider_form4 === undefined) out.push("Insider Form 4: no scored buys (usually noise)");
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
    if (ev.pullback_20d?.pullback_class) out.push(`Pullbacks: ${ev.pullback_20d.pullback_class}`);
  } else if (key === "p3_catalyst") {
    for (const line of Array.isArray(ev.scheduled_catalysts) ? ev.scheduled_catalysts : []) out.push(String(line));
    if (row) out.push(`Bench catalyst (Tier ${row.tier}): ${row.actionLabel}`);
    if (p?.catalyst_tier_label) out.push(`${ev.scheduled_catalysts ? "Catalyst" : "Filing"} tier: ${p.catalyst_tier_label}`);
    const hits = Array.isArray(ev.direct_hits) ? ev.direct_hits : [];
    if (ev.event_count) out.push(`${ev.event_count} filing events · ${hits.length} direct hits on revenue/earnings`);
    const top = hits.find((h) => h.counts_as_catalyst) || hits[0];
    if (top) out.push(`${top.event_date} ${top.change_type || ""}: ${String(top.summary || "").slice(0, 120)}`);
    if (p?.status === "unmeasured" && ev.reason) out.push(`Unmeasured: ${ev.reason}`);
    if (p?.rule_note && p?.status !== "measured") out.push(p.rule_note);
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

export function attachBrief(row, brief) {
  if (!row || !brief) return row;
  const bp = pillarsFromBrief(brief, row);
  row.pillars = row.pillars || {};
  for (const k of PILLAR_KEYS) {
    if (bp[k]) row.pillars[k] = bp[k];
  }
  row.briefVerdict = brief.verdict_label || brief.verdict || null;
  row.briefVerdictCode = brief.verdict || null;
  row.instantPassReasons = Array.isArray(brief.instant_pass_reasons) ? brief.instant_pass_reasons : [];
  row.briefReason = brief.verdict_reason || null;
  syncPillarStates(row);
  return row;
}

export function syncPillarStates(row) {
  row.pillars = row.pillars || {};
  let pass = 0;
  for (const k of PILLAR_KEYS) {
    if (!row.pillars[k]) {
      const st = row.pillarStates?.[k] || "unmeasured";
      row.pillars[k] = { state: st, score: null, evidence: [], source: st === "unmeasured" ? "pending" : "bench health" };
    } else if (row.pillars[k].source !== "research brief" && row.pillarStates?.[k] && row.pillarStates[k] !== "unmeasured") {
      row.pillars[k].state = row.pillarStates[k];
      row.pillars[k].source = "bench health";
    }
    row.pillarStates[k] = row.pillars[k].state;
    if (row.pillars[k].state === "pass") pass++;
  }
  row.passCount = pass;
  return row;
}

export function pillarInfo(row, k) {
  return row?.pillars?.[k] || { state: row?.pillarStates?.[k] || "unmeasured", score: null, evidence: [], source: "pending" };
}

export function pillarBadgeText(info) {
  const st = (info.state || "unmeasured").toUpperCase();
  if (info.score !== null && info.score !== undefined) return `${info.score}/5 ${st}${info.derived ? " · DERIVED" : ""}`;
  if (info.state === "unmeasured" && info.source === "pending") return "SCORING…";
  return st;
}

export function pillarTitle(row, k) {
  const info = pillarInfo(row, k);
  const head = `${PILLAR_META[k].short} ${PILLAR_META[k].name}: ${pillarBadgeText(info)}${info.source && info.source !== "pending" ? " (" + info.source + (info.asOf ? ", as of " + info.asOf : "") + ")" : ""}`;
  const lines = info.evidence && info.evidence.length ? info.evidence : [PILLAR_META[k].desc];
  return [head, ...lines].join("\n");
}

export function pillarScoreText(row) {
  const measured = PILLAR_KEYS.filter((k) => pillarInfo(row, k).state !== "unmeasured").length;
  return `${row.passCount || 0}/4 pass · ${measured}/4 scored`;
}

// Distance from last price to the buy (starter) zone.
export function buyDistance(row) {
  const last = n2(row?.last);
  if (last === null || last <= 0) return { text: "—", pct: null, kind: "na" };
  const lo = n2(row.buyLow), hi = n2(row.buyHigh);
  if (lo !== null && hi !== null && last >= lo && last <= hi) return { text: "in buy zone", pct: 0, kind: "in" };
  if (hi !== null && last > hi) {
    const pct = ((hi - last) / last) * 100;
    return { text: `${pct.toFixed(1)}% to buy zone`, pct, kind: "above" };
  }
  if (lo !== null && last < lo) {
    const pct = ((lo - last) / last) * 100;
    return { text: `+${pct.toFixed(1)}% to buy zone`, pct, kind: "below" };
  }
  return { text: "—", pct: null, kind: "na" };
}

// Cached-first fetch: returns the saved snapshot immediately via onCached, then the live result.
const _inflight = new Map();
export function fetchCached(path, timeoutMs, onCached) {
  const c = readCache(path);
  if (c && c.ok !== false && typeof onCached === "function") {
    try { onCached(c); } catch (e) { console.warn("cached apply failed", path, e); }
  }
  if (_inflight.has(path)) return _inflight.get(path);
  const p = apiGet(path, timeoutMs).finally(() => _inflight.delete(path));
  _inflight.set(path, p);
  return p;
}

export function healthRowsOf(data) {
  if (!data) return [];
  if (Array.isArray(data)) return data;
  return data.items || data.rows || [];
}

export const REDUCED_MOTION = typeof window !== "undefined" && window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

// Live-feel price tick: flash green/red when the displayed value changes.
const _lastShown = new WeakMap();
export function tickPrice(el, value, formatter = fmtPrice) {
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



/* ===== GB-85 polish: P3/P4 derived from the local SEC per-ticker store ===== */
const money = (v) => {
  const n = n2(v);
  if (n === null) return "—";
  const a = Math.abs(n);
  if (a >= 1e9) return "$" + (n / 1e9).toFixed(2) + "B";
  if (a >= 1e6) return "$" + (n / 1e6).toFixed(1) + "M";
  return "$" + n.toFixed(0);
};
const pctOf = (v) => (n2(v) === null ? "—" : (Number(v) * 100).toFixed(1) + "%");
const yn = (v) => (v === true ? "yes" : v === false ? "no" : "n/a");

export function compactSec(kind, data) {
  if (!data) return null;
  if (kind === "fundamentals") {
    const qs = (data.quarters || []).slice(-8).map((q) => ({ period_end: q.period_end, revenue: q.revenue, revenue_yoy: q.revenue_yoy, revenue_qoq: q.revenue_qoq, gross_margin: q.gross_margin, operating_margin: q.operating_margin, net_income: q.net_income, form: q.form, filed: q.filed }));
    return { status: data.status, as_of: data.as_of, quarters: qs, inflection: data.inflection || null };
  }
  if (kind === "earnings") {
    return { as_of: data.as_of, history: (data.history || []).slice(-6).map((h) => ({ date: h.date, form: h.form, items: h.items })), next_earnings_date: data.next_earnings_date, next_earnings_status: data.next_earnings_status };
  }
  if (kind === "insiders") {
    const tx = data.transactions || [];
    const buys = tx.filter((x) => x.code === "P");
    return { as_of: data.as_of, buys: buys.length, sells: tx.filter((x) => x.code === "S").length, cluster_buy: Boolean(data.cluster_buy && data.cluster_buy.detected), latest_buy: buys.length ? buys.map((x) => x.transaction_date).sort().pop() : null };
  }
  return null;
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
    ev.push("Revenue by quarter: " + rev.slice(-4).map((q) => `${q.period_end.slice(2, 7)} ${money(q.revenue)}${n2(q.revenue_yoy) !== null ? " (" + pctS(q.revenue_yoy * 100) + " YoY)" : ""}`).join(" → "));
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
    ev.push(`Latest filed quarter ${q.period_end}: revenue ${money(q.revenue)}, ${pctS(q.revenue_yoy * 100)} YoY (${q.form || "SEC"} filed ${q.filed || ""})`);
  }
  let score, state;
  if (tier === 1) { score = 5; state = "pass"; }
  else if (tier === 2) { score = 3; state = "fail"; }
  else { score = 1; state = "fail"; }
  ev.push(tier === 1 ? "Tier 1 filed/dated catalyst → derived pass." : "Tier 2 earnings-type catalyst: eligible, scored like the brief's measured Tier 2 names (3/5, not a pass).");
  return { state, score, derived: true, status: "derived", evidence: ev, asOf: (earn && earn.as_of ? String(earn.as_of).slice(0, 10) : null), source: "derived · SEC filings + bench catalyst" };
}

export function applySecDerived(row, sec) {
  if (!row) return row;
  if (sec) row.sec = sec;
  const s = row.sec;
  if (!s) return row;
  row.pillars = row.pillars || {};
  const p4 = row.pillars.p4_inflect;
  if (!p4 || (p4.state === "unmeasured" && !p4.derived)) {
    const d4 = deriveP4(s.fundamentals);
    if (d4) row.pillars.p4_inflect = d4;
  }
  const p3 = row.pillars.p3_catalyst;
  if (!p3 || (p3.state === "unmeasured" && !p3.derived)) {
    const d3 = deriveP3(row, s.earnings, s.fundamentals);
    if (d3) row.pillars.p3_catalyst = d3;
  }
  let pass = 0;
  for (const k of PILLAR_KEYS) {
    if (row.pillars[k]) row.pillarStates[k] = row.pillars[k].state;
    if (row.pillars[k] && row.pillars[k].state === "pass") pass++;
  }
  row.passCount = pass;
  return row;
}
