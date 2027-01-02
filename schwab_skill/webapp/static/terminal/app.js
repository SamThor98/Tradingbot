function pillarRadarSvg(row, size = 110) {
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
  const labelPos = [[cx, 11], [size - 9, cy + 3], [cx, size - 3], [9, cy + 3]];
  return `<svg width="${size}" height="${size}" viewBox="0 0 ${size} ${size}">
    <polygon points="${outer}" fill="none" stroke="rgba(148,163,184,0.22)" stroke-width="1"/>
    <polygon points="${mid}" fill="none" stroke="rgba(148,163,184,0.12)" stroke-dasharray="2 2"/>
    <line x1="${cx}" y1="${cy-r}" x2="${cx}" y2="${cy+r}" stroke="rgba(148,163,184,0.12)"/>
    <line x1="${cx-r}" y1="${cy}" x2="${cx+r}" y2="${cy}" stroke="rgba(148,163,184,0.12)"/>
    <polygon points="${poly}" fill="rgba(0,208,156,0.24)" stroke="#00D09C" stroke-width="1.8"/>
    ${vals.map((v, i) => {
      const px = cx + dirs[i][0] * r * v, py = cy + dirs[i][1] * r * v;
      const s = pillarInfo(row, PILLAR_KEYS[i]).state;
      const c = s === "pass" ? "#00D09C" : s === "fail" ? "#FF4757" : "#64748B";
      return `<circle cx="${px.toFixed(1)}" cy="${py.toFixed(1)}" r="3.2" fill="${c}"/>`;
    }).join("")}
    ${labels.map((l, i) => `<text x="${labelPos[i][0]}" y="${labelPos[i][1]}" text-anchor="middle" fill="#8FA1BC" font-size="9" font-family="monospace">${l}</text>`).join("")}
  </svg>`;
}

import {
  BENCH_SEED, PILLAR_KEYS, PILLAR_META, apiGet, normalizeBenchRow,
  zoneMeta, zonePositionPct, fmtPrice, fmtPct, esc, humanLabel, renderSvgSparkline, mountLightweightChart,
  readCache, readyRowsOf, healthRowsOf, attachBrief, syncPillarStates, pillarInfo,
  pillarTitle, pillarScoreText, buyDistance, fetchCached, tickPrice, REDUCED_MOTION,
  applySecDerived, compactSec, barDay
} from "/static/terminal/data.js";
import { SNAPSHOT } from "/static/terminal/snapshot.js";
import { countdownChipHtml, nextUpStripHtml, eventTimelineHtml, refreshDays, daysLabel, urgencyForDays, typeLabel, cleanEventText, escHtml as cdEsc, shortDate } from "/static/terminal/countdown.js";
// Bench hydration shared by boot: cached snapshot first, then live ready-bench / bench-health as each resolves.
const benchLive = { health: null, ready: null };
const briefStore = {};
// SEC per-ticker store (fundamentals/XBRL inflection, filed earnings 8-Ks, Form 4). Snapshot seed first, live refresh after.
const secStore = JSON.parse(JSON.stringify(SNAPSHOT.sec || {}));
const SEC_KINDS = ["fundamentals", "earnings", "insiders"];
for (const s0 of BENCH_SEED) {
  for (const kind of SEC_KINDS) {
    const c = readCache("/api/data/" + kind + "/" + s0.ticker);
    if (c && c.data) { secStore[s0.ticker] = secStore[s0.ticker] || {}; const cc = compactSec(kind, c.data); if (cc) secStore[s0.ticker][kind] = cc; }
  }
}
async function loadSecData(rows) {
  const queue = [...rows];
  const worker = async () => {
    while (queue.length) {
      const r = queue.shift();
      for (const kind of SEC_KINDS) {
        const res = await apiGet("/api/data/" + kind + "/" + encodeURIComponent(r.ticker), 180000);
        if (res && res.ok && res.data) {
          const cc = compactSec(kind, res.data);
          if (cc) {
            secStore[r.ticker] = secStore[r.ticker] || {};
            secStore[r.ticker][kind] = cc;
            scheduleBenchRender("sec");
          }
        }
      }
    }
  };
  await Promise.all([worker(), worker()]);
}
let benchApply = null;
async function loadBriefs(rows) {
  const queue = [...rows];
  const worker = async () => {
    while (queue.length) {
      const r = queue.shift();
      await loadOneBrief(r);
    }
  };
  await Promise.all([worker(), worker(), worker()]);
}
function loadOneBrief(r) {
  return new Promise((resolve) => {
    const path = "/api/research-briefs/" + encodeURIComponent(r.ticker);
    fetchCached(path, 240000, (c) => { if (c.data?.pillars) briefStore[r.ticker] = c.data; }).then((res) => {
      if (res.ok && res.data?.pillars) {
        briefStore[r.ticker] = res.data;
        scheduleBenchRender("briefs");
      }
      resolve();
    });
  });
}
// One price per ticker for the bench, mobile cards, preview and conviction card.
// Live API responses always replace seed/cached values; among live values the newest date wins.
const priceBook = {};
function offerPrice(sym, key, value, asOf, live, source, rank) {
  sym = String(sym || "").toUpperCase();
  const v = Number(value);
  if (!sym || value === null || value === undefined || value === "" || !Number.isFinite(v) || v <= 0) return false;
  const day = asOf ? barDay(asOf) : "";
  const book = priceBook[sym] || (priceBook[sym] = {});
  const next = { value: v, asOf: /^\d{4}-\d{2}-\d{2}$/.test(day) ? day : "", live, source, rank };
  const prev = book[key];
  book[key] = next;
  return !prev || prev.value !== next.value || prev.asOf !== next.asOf || prev.live !== next.live;
}
function offerChartPrice(sym, data, live) {
  const arr = (data && (data.candles || data.bars)) || [];
  let best = null;
  for (const c of arr) {
    if (!c || c.close === null || c.close === undefined) continue;
    const v = Number(c.close);
    const day = barDay(c.time ?? c.date);
    if (!Number.isFinite(v) || v <= 0 || !day) continue;
    if (!best || day >= best.day) best = { day, v };
  }
  if (!best) return false;
  const book = priceBook[String(sym).toUpperCase()] || {};
  const prev = book.chart;
  if (prev && prev.live && live && prev.asOf > best.day) return false;
  if (prev && prev.live && !live) return false;
  return offerPrice(sym, "chart", best.v, best.day, live, live ? "Daily chart" : "Saved chart", 3);
}
function bestPrice(sym) {
  const all = Object.values(priceBook[String(sym).toUpperCase()] || {});
  const live = all.filter((x) => x.live);
  const pool = live.length ? live : all;
  pool.sort((a, b) => (b.asOf.localeCompare(a.asOf)) || (b.rank - a.rank));
  return pool[0] || null;
}
function shortDay(day) {
  if (!day) return "";
  const dt = new Date(day + "T12:00:00Z");
  return dt.toLocaleDateString("en-US", { month: "short", day: "numeric", timeZone: "UTC" });
}
function priceStamp() { return ""; }
function priceTitle() { return ""; }
function shortZoneLabel(label) {
  const map = {
    "IN BUY ZONE": "Buy zone",
    "ABOVE BUY": "Above buy",
    "NEAR STOP": "Near stop",
    "BELOW STOP": "Below stop",
    "AT TRIM": "At trim",
  };
  return map[String(label || "").trim()] || String(label || "").trim();
}
function zonePillHtml(status) {
  const zm = zoneMeta(status);
  const label = shortZoneLabel(zm.label);
  return label ? `<span class="zone-pill ${zm.cls}">${esc(label)}</span>` : "";
}
function compactBadge(info) {
  const st = String(info?.state || "");
  const score = info?.score;
  const scored = score !== null && score !== undefined && score !== "";
  if (scored && (st === "pass" || st === "fail")) return `${score}/5 ${st === "pass" ? "Pass" : "Fail"}`;
  if (scored) return `${score}/5`;
  if (st === "pass") return "Pass";
  if (st === "fail") return "Fail";
  return "";
}
function compactEvidenceLine(line) {
  let text = String(line || "").replace(/_/g, " ").replace(/\s+/g, " ").trim();
  if (!text) return "";
  if (/\b(unknown|unmeasured|unclassified|missing|display only|paper only|freshness|provenance|data quality)\b/i.test(text)) return "";
  text = text.replace(/^Passing:\s*/i, "").replace(/^Not yet:\s*/i, "").replace(/^Pass:\s*/i, "").replace(/^Fail:\s*/i, "");
  return text;
}
function evidenceItems(lines) {
  const out = [];
  for (const raw of lines || []) {
    const compact = compactEvidenceLine(raw);
    if (!compact) continue;
    const parts = /^(Passing|Not yet|Pass|Fail):/i.test(String(raw || ""))
      ? compact.split(/\s*,\s*/)
      : (compact.length > 72 && compact.includes(" | ") ? compact.split(/\s*\|\s*/) : [compact]);
    for (const part of parts) {
      const item = part.trim();
      if (item && !out.includes(item)) out.push(item);
    }
  }
  return out.slice(0, 4);
}
function evidenceHtml(lines) {
  const items = evidenceItems(lines);
  if (!items.length) return "";
  return '<ul class="evidence-list">' + items.map((item) => '<li title="' + esc(item) + '">' + esc(item) + "</li>").join("") + "</ul>";
}
function applyPrice(row) {
  const best = bestPrice(row.ticker);
  if (!best) return row;
  const changed = row.last !== best.value;
  row.last = best.value;
  row.priceAsOf = best.asOf;
  row.priceSource = best.source;
  row.priceLive = best.live;
  if (changed || !row.zoneStatus || row.zoneStatus === "unmeasured") {
    const last = best.value, stop = row.stop, lo = row.buyLow, hi = row.buyHigh, trim = row.trim;
    if (last <= stop) row.zoneStatus = "below_stop";
    else if (last <= stop * 1.04) row.zoneStatus = "near_stop";
    else if (last >= lo && last <= hi) row.zoneStatus = "in_buy_zone";
    else if (Number.isFinite(trim) && last >= trim * 0.98) row.zoneStatus = "at_trim_target";
    else if (last > hi) row.zoneStatus = "above_buy_zone";
    else row.zoneStatus = "unmeasured";
    const pct = (t) => (t !== null && Number.isFinite(t) ? ((t - last) / last) * 100 : null);
    row.pctToStop = pct(stop);
    row.pctToBuy = pct(lo);
    row.pctToTrim = pct(trim);
  }
  return row;
}

const sync = { ready: "pending", health: "pending", charts: {} };
function benchPriceOffers(kind, rows, live) {
  for (const x of rows || []) {
    const sym = String(x.ticker || "").toUpperCase();
    const v = x.last_close ?? x.price;
    const day = x.last_bar_date || x.last_date || "";
    offerPrice(sym, kind, v, day, live, kind === "health" ? "bench health" : "ready bench", kind === "health" ? 2 : 1);
  }
}
function seedPrices() {
  for (const sd of BENCH_SEED) {
    offerPrice(sd.ticker, "seed", sd.last_close, sd.last_date, false, "bench snapshot", 0);
    const ch = readCache("/api/chart/" + sd.ticker + "?days=180");
    if (ch && ch.data) offerChartPrice(sd.ticker, ch.data, false);
    if (!priceBook[sd.ticker]?.chart) offerChartPrice(sd.ticker, { candles: SNAPSHOT.charts[sd.ticker] || [] }, false);
  }
}
// The tier stop rule (Tier 1 -25% at 0.48x, Tiers 2-4 -12%) is measured from the planned entry,
// the buy-zone low. pctToStop is the distance from the latest close, which differs once price moves.

function homeVerdictText(row) {
  const label = String(row.briefVerdict || "");
  const code = String(row.briefVerdictCode || "");
  if (/instant[_ ]pass/i.test(label) || /INSTANT_PASS/i.test(code)) {
    const reasons = (row.instantPassReasons || []).map((r) => String(r).replace(/_/g, " "));
    return "veto" + (reasons.length ? " (" + reasons.join(", ") + ")" : "");
  }
  if (/^[A-Z0-9_]+$/.test(label)) return humanLabel(label);
  if (/not all four/i.test(label) || /NOT_ALL_FOUR/i.test(code)) return "";
  if (/unknown|unmeasured|unclassified/i.test(label)) return "";
  return label.replace(/_/g, " ");
}

function stopVsEntry(row) {
  const stop = Number(row?.stop), basis = Number(row?.buyLow);
  if (!Number.isFinite(stop) || !Number.isFinite(basis) || basis <= 0 || stop <= 0) return null;
  return ((stop - basis) / basis) * 100;
}
function stopRuleLabel(row) {
  const tier = Number(row?.tier);
  return tier === 1 ? "Tier 1 -25%" : "Tier " + (tier || "") + " -12%";
}
function stopEntryText(row) {
  const v = stopVsEntry(row);
  if (v === null) return fmtPct(row?.pctToStop);
  return fmtPct(v) + " vs entry";
}
function stopTitle(row) {
  const v = stopVsEntry(row);
  if (v === null) return fmtPct(row?.pctToStop);
  return fmtPrice(row.stop) + " | " + fmtPct(v) + " vs entry " + fmtPrice(row.buyLow);
}

function renderSyncStatus() {
  const hide = (id) => { const el = document.getElementById(id); if (el) { el.textContent = ""; el.hidden = true; el.removeAttribute("title"); } };
  hide("kpiLive");
  hide("kpiSyncSub");
  hide("liveStatus");
}
function markLive() { sync.lastSuccess = Date.now(); }

const chartPriceRequested = new Set();
async function fillPricesFromCharts(rows) {
  const queue = [];
  for (const r of rows) {
    const sym = String(r.ticker || "").toUpperCase();
    if (sym && !chartPriceRequested.has(sym)) {
      chartPriceRequested.add(sym);
      sync.charts[sym] = "pending";
      queue.push(sym);
    }
  }
  const open = new URLSearchParams(window.location.search).get("ticker");
  if (open) queue.sort((a, b) => (b === open.toUpperCase()) - (a === open.toUpperCase()));
  const worker = async () => {
    while (queue.length) {
      const sym = queue.shift();
      const res = await fetchCached("/api/chart/" + encodeURIComponent(sym) + "?days=180", 120000);
      const ok = Boolean(res && res.ok && res.data);
      if (ok) offerChartPrice(sym, res.data, true);
      const book = priceBook[sym] || {};
      const have = Boolean(ok && book.chart && book.chart.live);
      sync.charts[sym] = have ? "ok" : "failed";
      if (have) markLive();
      scheduleBenchRender("chart");
    }
  };
  await Promise.all([worker(), worker(), worker()]);
}
let renderTimer = null;
function pushBench(src) {
  let rows = mergedBenchRows();
  if (!rows) {
    rows = BENCH_SEED.map((sd) => {
      const r = normalizeBenchRow(sd, null, null);
      syncPillarStates(r);
      if (briefStore[sd.ticker]) attachBrief(r, briefStore[sd.ticker]);
      if (secStore[sd.ticker]) applySecDerived(r, secStore[sd.ticker]);
      return applyPrice(r);
    });
  }
  if (benchApply) benchApply(rows, src);
}
function scheduleBenchRender(src) {
  if (renderTimer) return;
  renderTimer = setTimeout(() => { renderTimer = null; pushBench(src); }, 120);
}

function snapshotChart(sym, days) {
  const c = SNAPSHOT.charts[sym];
  if (!c || !c.length) return null;
  return days && days < 180 ? c.slice(-days) : c;
}
function benchRowsFrom(kind, res) {
  if (!res || !res.ok) return null;
  const rows = kind === "ready" ? readyRowsOf(res.data) : healthRowsOf(res.data);
  return rows.length ? rows : null;
}
function mergedBenchRows() {
  const hMap = Object.fromEntries((benchLive.health || []).map((x) => [String(x.ticker).toUpperCase(), x]));
  const rMap = Object.fromEntries((benchLive.ready || []).map((x) => [String(x.ticker).toUpperCase(), x]));
  if (!Object.keys(hMap).length && !Object.keys(rMap).length) return null;
  const syms = [...new Set([...BENCH_SEED.map((s) => s.ticker), ...Object.keys(rMap), ...Object.keys(hMap)])];
  return syms.map((sym) => {
    const row = normalizeBenchRow(BENCH_SEED.find((s) => s.ticker === sym), hMap[sym], rMap[sym]);
    syncPillarStates(row);
    if (briefStore[sym]) attachBrief(row, briefStore[sym]);
    if (secStore[sym]) applySecDerived(row, secStore[sym]);
    return applyPrice(row);
  });
}
function startBenchHydration(apply) {
  seedPrices();
  for (const [kind, path] of [["ready", "/api/ready-bench"], ["health", "/api/bench-health"]]) {
    const rows = benchRowsFrom(kind, readCache(path));
    if (rows) { benchLive[kind] = rows; benchPriceOffers(kind, rows, false); }
  }
  benchApply = apply;
  for (const sd of BENCH_SEED) {
    const c = readCache("/api/research-briefs/" + sd.ticker);
    if (c?.data?.pillars) briefStore[sd.ticker] = c.data;
    else if (SNAPSHOT.briefs[sd.ticker]) briefStore[sd.ticker] = SNAPSHOT.briefs[sd.ticker];
  }
  // Home does not request per-ticker charts, so they are not pending here.
  pushBench("cached");
  // Home uses bench prices. Chart fan-out waits until a conviction card opens.
  let deferredStarted = false;
  const startDeferred = () => {
    if (deferredStarted) return;
    deferredStarted = true;
    const current = mergedBenchRows() || BENCH_SEED;
    loadBriefs(current);
    loadSecData(current);
  };
  // Do not start the per-ticker SEC/brief fan-out on Home. It holds network idle for many seconds.
  for (const [kind, path, src] of [["ready", "/api/ready-bench", "ready-bench"], ["health", "/api/bench-health", "bench-health"]]) {
    apiGet(path, 240000).then((res) => {
      const rows = benchRowsFrom(kind, res);
      if (rows) {
        benchLive[kind] = rows;
        benchPriceOffers(kind, rows, true);
        sync[kind] = "ok";
        markLive();
      } else {
        sync[kind] = "failed";
      }
      pushBench(src);
    });
  }
}
function lastCloseOf(candles) {
  const arr = candles || [];
  const c = arr[arr.length - 1];
  const v = Number(c?.close);
  return Number.isFinite(v) && v > 0 ? v : null;
}


const state = {
  view: "home",
  filter: "all",
  sortKey: "calDays",
  sortAsc: true,
  selectedIdx: 0,
  activeTicker: "ETON",
  activeTab: "pillars",
  chartDays: 180,
  rows: BENCH_SEED.map((s) => normalizeBenchRow(s, null, null)),
  iwm: null,
  catalysts: [],
  countdown: null,
  impacts: [],
  synapses: [],
  hubData: {},
  chartObj: null,
  paletteOpen: false,
  paletteIdx: 0,
};

const $ = (id) => document.getElementById(id);

// Dated catalyst countdown (config/ready_bench.json dated_catalysts via /api/catalyst-countdown).
function cdNext(ticker) {
  const cd = state.countdown;
  return (cd && cd.next_by_ticker && cd.next_by_ticker[String(ticker || "").toUpperCase()]) || null;
}
function cdEventsFor(ticker) {
  const cd = state.countdown;
  if (!cd || !Array.isArray(cd.events)) return [];
  return cd.events.filter((e) => e.ticker === String(ticker || "").toUpperCase());
}
function cdRowDays(r) {
  const ev = cdNext(r.ticker);
  return ev && ev.days_until !== null && ev.days_until !== undefined ? ev.days_until : r.calDays;
}
function renderNextUpStrip() {
  const host = $("nextUpStrip");
  if (!host) return;
  const cd = state.countdown;
  const html = cd ? nextUpStripHtml(cd.next_up, cd.client_as_of || cd.as_of) : "";
  host.innerHTML = html;
  host.hidden = !html;
  host.querySelectorAll(".cd-next-item").forEach((b) => b.addEventListener("click", () => openTickerHub(b.dataset.ticker)));
}

function filteredRows() {
  let list = [...state.rows];
  if (state.filter === "in_buy_zone") list = list.filter((r) => r.zoneStatus === "in_buy_zone");
  else if (state.filter === "tier1") list = list.filter((r) => r.tier === 1);
  else if (state.filter === "urgent") list = list.filter((r) => r.calDays !== null && r.calDays <= 45);
  list.sort((a, b) => {
    const av = a[state.sortKey] ?? 9999;
    const bv = b[state.sortKey] ?? 9999;
    const cmp = typeof av === "string" ? av.localeCompare(bv) : av - bv;
    return state.sortAsc ? cmp : -cmp;
  });
  return list;
}

function regimeLabel(state, isOpen) {
  const raw = String(state || (isOpen ? "OPEN" : "CASH")).trim().toUpperCase();
  if (raw === "OPEN") return "Open";
  if (raw === "CASH") return "Cash";
  return raw ? raw.charAt(0) + raw.slice(1).toLowerCase() : "";
}
function renderRegime() {
  const g = state.iwm;
  if (!g) return;
  const pill = $("regimePill");
  const isOpen = Boolean(g.gate_open);
  pill.classList.toggle("open", isOpen);
  $("regimeState").textContent = `IWM ${regimeLabel(g.state, isOpen)}`;
  const px = [fmtPrice(g.close), fmtPrice(g.sma200)].filter(Boolean);
  $("regimeMeta").textContent = px.length === 2 ? px[0] + " vs " + px[1] + (fmtPct(g.gap_pct) ? " (" + fmtPct(g.gap_pct) + ")" : "") : "";
  const closes = (g.history || []).map((h) => Number(h.close)).filter(Number.isFinite);
  $("regimeSpark").innerHTML = renderSvgSparkline(closes, { width: 64, height: 20, color: isOpen ? "#00D09C" : "#FFB020", fill: false });
  $("kpiGap").textContent = fmtPct(g.gap_pct);
  const days = g.days_in_current_state;
  $("kpiGateSub").textContent = [regimeLabel(g.state, isOpen), days !== null && days !== undefined ? days + "d" : ""].filter(Boolean).join(" | ");
}

function renderKpis() {
  const buyLbl = $("kpiBuy")?.previousElementSibling;
  if (buyLbl) buyLbl.textContent = "Buy zone";
  $("kpiTotal").textContent = String(state.rows.length);
  const buyCnt = state.rows.filter((r) => r.zoneStatus === "in_buy_zone").length;
  $("kpiBuy").textContent = String(buyCnt);
  const soon = [...state.rows].map((r) => ({ r, d: cdRowDays(r) })).filter((x) => x.d !== null && x.d !== undefined).sort((a, b) => a.d - b.d)[0];
  if (soon) {
    const ev = cdNext(soon.r.ticker);
    $("kpiCat").textContent = `${soon.r.ticker} | ${soon.d}d`;
    $("kpiCat").className = "kpi-val mono cd-kpi cd-" + urgencyForDays(soon.d);
    $("kpiCatSub").textContent = ev ? [cleanEventText(ev), ev.date ? shortDate(ev.date) : ""].filter(Boolean).join(" | ") : (soon.r.actionLabel || "");
  }
}

function renderZoneBar(r, compact) {
  const pos = zonePositionPct(r);
  const zm = zoneMeta(r.zoneStatus);
  const meta = compact ? "" : `<div class="zone-meta-row mono">
      ${zonePillHtml(r.zoneStatus)}
      ${fmtPrice(r.stop) ? `<span>S ${fmtPrice(r.stop)}</span>` : ""}
      ${fmtPrice(r.buyLow) && fmtPrice(r.buyHigh) ? `<span>B ${fmtPrice(r.buyLow)}-${fmtPrice(r.buyHigh)}</span>` : ""}
      ${fmtPrice(r.trim) ? `<span>T ${fmtPrice(r.trim)}</span>` : ""}
    </div>`;
  return `<div class="zone-cell">
    <div class="zone-track">
      <div class="zone-buy-band" style="left:${pos.buyLowPct}%;width:${Math.max(4, pos.buyHighPct - pos.buyLowPct)}%"></div>
      <div class="zone-mark stop" style="left:${pos.stopPct}%" title="Stop ${fmtPrice(r.stop)}"></div>
      <div class="zone-mark trim" style="left:${pos.trimPct}%" title="Trim ${fmtPrice(r.trim)}"></div>
      ${pos.pricePct !== null ? `<div class="zone-price-dot" style="left:${pos.pricePct}%;border-color:${zm.color};box-shadow:0 0 10px ${zm.color}"></div>` : ""}
    </div>
    ${meta}
  </div>`;
}

// GB-95: 20-day stop-hit odds (MC-Risk v2, calibrated 20d only). Data: /static/terminal/stop_odds_20d.json
let stopOdds20d = null;
function stopOddsHtml(r) {
  const row = stopOdds20d && stopOdds20d.rows ? stopOdds20d.rows[String(r.ticker || "").toUpperCase()] : null;
  if (!row || !row.available || !row.pct_display) return "";
  const text = "20d stop-hit " + row.pct_display + "%";
  return '<span class="stop-odds-20d mono" data-stop-odds="' + esc(r.ticker) + '" title="' + esc(text) + '">20d ' + esc(row.pct_display) + "%</span>";
}
fetch("/static/terminal/stop_odds_20d.json", { cache: "no-cache" })
  .then((res) => (res.ok ? res.json() : null))
  .then((data) => {
    if (!data || !data.rows) return;
    stopOdds20d = data;
    try { if (state.rows && state.rows.length) renderTable(); } catch (e) { /* bench not rendered yet; next render picks it up */ }
  })
  .catch(() => {});

function renderTable() {
  const rows = filteredRows();
  if (state.selectedIdx >= rows.length) state.selectedIdx = Math.max(0, rows.length - 1);
  const tbody = $("benchTbody");
  tbody.innerHTML = rows.map((r, i) => {
    const leds = PILLAR_KEYS.map((k) => {
      const info = pillarInfo(r, k);
      const st = info.state || "unmeasured";
      return `<span class="pled ${st}" title="${esc(pillarTitle(r, k))}">${PILLAR_META[k].short}${info.score !== null && info.score !== undefined ? `<i class="pscore">${info.score}</i>` : ""}</span>`;
    }).join("");
    return `<tr class="${i === state.selectedIdx ? "selected" : ""}" data-idx="${i}" data-ticker="${esc(r.ticker)}">
      <td>
        <div class="sym-cell">
          <span class="sym-name mono">${esc(r.ticker)}</span>
          <span class="tier-badge ${r.tier === 1 ? "t1" : ""}">T${r.tier}</span>
        </div>
        <span class="sector-sub">${esc(r.sector)}</span>
      </td>
      <td class="num mono">${fmtPrice(r.last) ? `<strong>${fmtPrice(r.last)}</strong>` : ""}${stopOddsHtml(r)}</td>
      <td>${renderZoneBar(r)}</td>
      <td><div class="pillar-leds">${leds}</div></td>
      <td class="cat-cell">
        ${r.calDays != null ? `<span class="cat-days mono">${esc(r.calDays + "d")}</span>` : ""}${r.actionLabel ? `<span class="cat-sub" title="${esc(cleanEventText(r.actionLabel))}">${esc(cleanEventText(r.actionLabel))}</span>` : ""}
      </td>
      <td class="num"><button class="btn-ghost open-hub-btn" data-ticker="${esc(r.ticker)}">Card</button></td>
    </tr>`;
  }).join("");

  tbody.querySelectorAll("tr").forEach((tr) => {
    tr.addEventListener("mouseenter", () => {
      state.selectedIdx = Number(tr.dataset.idx);
      tbody.querySelectorAll("tr").forEach((el) => el.classList.toggle("selected", el === tr));
      renderPreview(rows[state.selectedIdx]);
    });
    tr.addEventListener("click", (e) => {
      const sym = tr.dataset.ticker;
      openTickerHub(sym);
    });
  });

  renderBenchCards(rows);
  renderPreview(rows[state.selectedIdx] || state.rows[0]);
}

// Mobile: compact cards instead of the wide matrix (CSS shows them under 760px).
function renderBenchCards(rows) {
  const host = $("benchCards");
  if (!host) return;
  host.innerHTML = rows.map((r, i) => {
    const leds = PILLAR_KEYS.map((k) => {
      const info = pillarInfo(r, k);
      const st = info.state || "unmeasured";
      return `<span class="pled ${st}" title="${esc(pillarTitle(r, k))}">${PILLAR_META[k].short}${info.score !== null && info.score !== undefined ? `<i class="pscore">${info.score}</i>` : ""}</span>`;
    }).join("");
    return `<article class="bench-card ${i === state.selectedIdx ? "selected" : ""}" data-idx="${i}" data-ticker="${esc(r.ticker)}">
      <div class="bc-top">
        <div class="bc-sym"><span class="sym-name mono">${esc(r.ticker)}</span><span class="tier-badge ${r.tier === 1 ? "t1" : ""}">T${r.tier}</span>${zonePillHtml(r.zoneStatus)}</div>
        <div class="bc-px mono">${fmtPrice(r.last) ? `<strong>${fmtPrice(r.last)}</strong>` : ""}${stopOddsHtml(r)}</div>
      </div>
      ${renderZoneBar(r)}
      <div class="bc-bottom">
        <div class="pillar-leds">${leds}</div>
        <span class="bc-cat">${countdownChipHtml(cdNext(r.ticker), r.calDays, r.actionLabel)}</span>
      </div>
    </article>`;
  }).join("");
  host.querySelectorAll(".bench-card").forEach((el) => el.addEventListener("click", () => openTickerHub(el.dataset.ticker)));
}

function renderPreview(r) {
  if (!r) return;
  $("prevTicker").textContent = r.ticker;
  $("prevOpenBtn").onclick = () => openTickerHub(r.ticker);
  const pillarsHtml = PILLAR_KEYS.map((k) => {
    const info = pillarInfo(r, k);
    const st = info.state || "unmeasured";
    const badge = compactBadge(info);
    return `<div class="prev-pillar-row" title="${esc(pillarTitle(r, k))}">
      <span>${PILLAR_META[k].short} ${PILLAR_META[k].name}</span>
      ${badge ? `<span class="pled ${st}">${esc(badge)}</span>` : ""}
    </div>`;
  }).join("");
  $("previewBody").innerHTML = `
    <div style="display:flex;gap:8px;align-items:center;margin-bottom:10px;">
      <span class="tier-badge ${r.tier === 1 ? "t1" : ""}">T${r.tier}</span>
      ${zonePillHtml(r.zoneStatus)}
    </div>
    <div class="prev-grid mono">
      ${fmtPrice(r.last) ? `<div class="prev-stat"><span>LAST</span><strong>${fmtPrice(r.last)}</strong></div>` : ""}
      ${fmtPrice(r.stop) ? `<div class="prev-stat" title="${esc(stopTitle(r))}"><span>STOP${stopEntryText(r) ? " " + stopEntryText(r) : ""}</span><strong style="color:var(--crimson)">${fmtPrice(r.stop)}</strong></div>` : ""}
      ${fmtPrice(r.buyLow) && fmtPrice(r.buyHigh) ? `<div class="prev-stat"><span>BUY</span><strong style="color:var(--emerald)">${fmtPrice(r.buyLow)}-${fmtPrice(r.buyHigh)}</strong></div>` : ""}
      ${fmtPrice(r.trim) ? `<div class="prev-stat"><span>TRIM${fmtPct(r.pctToTrim) ? " " + fmtPct(r.pctToTrim) : ""}</span><strong style="color:var(--amber)">${fmtPrice(r.trim)}</strong></div>` : ""}
    </div>
    <div class="prev-block"><h4>Pillars</h4>${pillarsHtml}</div>
    <div class="prev-block"><h4>Catalyst</h4><p class="stream-txt cd-prev">${cdNext(r.ticker) ? countdownChipHtml(cdNext(r.ticker)) : esc(cleanEventText(r.actionLabel || ""))}</p>${cdEventsFor(r.ticker).length > 1 ? '<ul class="cd-prev-list">' + cdEventsFor(r.ticker).map((e) => '<li>' + countdownChipHtml(e) + '</li>').join("") + '</ul>' : ""}</div>
  `;
}

function animateView(el, dir) {
  if (REDUCED_MOTION || !el) return;
  el.classList.remove("gb-enter-right", "gb-enter-left");
  void el.offsetWidth;
  el.classList.add(dir === "back" ? "gb-enter-left" : "gb-enter-right");
}
function setView(view) {
  const changed = state.view !== view;
  state.view = view;
  syncTickerUrl(view);
  if (changed) animateView(view === "home" ? $("viewHome") : $("viewTicker"), view === "home" ? "back" : "fwd");
  $("viewHome").classList.toggle("active", view === "home");
  $("viewTicker").classList.toggle("active", view === "ticker");
  document.querySelectorAll(".mode-tab").forEach((b) => b.classList.toggle("active", b.dataset.view === view));
}

// Keep the conviction card addressable per ticker: /?ticker=ETON.
function syncTickerUrl(view) {
  try {
    const url = new URL(window.location.href);
    if (view === "ticker" && state.activeTicker) url.searchParams.set("ticker", state.activeTicker);
    else url.searchParams.delete("ticker");
    window.history.replaceState(window.history.state, "", url.pathname + url.search + url.hash);
  } catch (e) { /* ignore */ }
}

let convictionExtrasStarted = false;
function loadConvictionExtras() {
  if (convictionExtrasStarted) return;
  convictionExtrasStarted = true;
  const current = mergedBenchRows() || BENCH_SEED;
  loadBriefs(current);
  loadSecData(current);
  fillPricesFromCharts(current);
  apiGet("/api/platform/synapses/", 20000).then((synR) => {
    if (synR && synR.ok) state.synapses = synR.data?.findings || synR.data?.synapses || [];
  });
}

async function openTickerHub(ticker) {
  state.activeTicker = ticker.toUpperCase();
  setView("ticker");
  renderConviction(state.activeTicker);
  const row = state.rows.find((r) => r.ticker === state.activeTicker) || normalizeBenchRow({ ticker: state.activeTicker }, null, null);
  loadConvictionExtras();
  await loadTickerChart(row);
  loadTickerStreams(row.ticker);
}

function renderConviction(sym) {
  const idx = state.rows.findIndex((r) => r.ticker === sym);
  const row = state.rows[idx >= 0 ? idx : 0] || normalizeBenchRow({ ticker: sym }, null, null);
  const zm = zoneMeta(row.zoneStatus);
  $("carouselPos").textContent = ((idx >= 0 ? idx : 0) + 1) + " / " + state.rows.length;
  $("dhSym").textContent = row.ticker;
  $("dhTier").textContent = "T" + row.tier;
  $("dhTier").className = "tier-pill " + (row.tier === 1 ? "t1" : "");
  $("dhZone").textContent = shortZoneLabel(zm.label);
  $("dhZone").className = "zone-pill " + zm.cls;
  $("dhZone").hidden = !shortZoneLabel(zm.label);
  $("dhSector").textContent = row.sector || "";
  $("dhSector").hidden = !row.sector;
  const p3HasStory = (pillarInfo(row, "p3_catalyst").evidence || []).some((line) => row.actionLabel && String(line).includes(row.actionLabel));
  $("dhStory").textContent = p3HasStory ? "" : cleanEventText(row.actionLabel || "");
  $("dhStory").title = p3HasStory ? "" : cleanEventText(row.actionLabel || "");
  $("dhStory").hidden = p3HasStory || !row.actionLabel;
  tickPrice($("hubPrice"), row.last);
  renderPriceStamp(row);
  $("dhDeltas").textContent = buyDistance(row).text || "";
  $("dossierZone").innerHTML = renderZoneBar(row, true);
  const catChip = (() => {
    const ev = cdNext(row.ticker);
    if (ev) return '<div class="lv cd-lv cd-' + esc(ev.urgency || urgencyForDays(ev.days_until)) + '"><span>CATALYST</span><strong class="cd-strong">' + esc(daysLabel(ev.days_until)) + '</strong><em>' + esc([typeLabel(ev), ev.date].filter(Boolean).join(" | ")) + '</em></div>';
    if (row.calDays !== null && row.calDays !== undefined) return '<div class="lv"><span>CATALYST</span><strong>' + row.calDays + 'd</strong>' + (row.nextDate ? '<em>' + esc(row.nextDate) + '</em>' : "") + '</div>';
    return "";
  })();
  $("levelChips").innerHTML =
    (fmtPrice(row.stop) ? '<div class="lv" title="' + esc(stopTitle(row)) + '"><span>STOP</span><strong style="color:var(--crimson)">' + fmtPrice(row.stop) + '</strong>' + (stopEntryText(row) ? '<em>' + stopEntryText(row) + '</em>' : "") + '</div>' : "") +
    (fmtPrice(row.buyLow) && fmtPrice(row.buyHigh) ? '<div class="lv"><span>BUY</span><strong style="color:var(--emerald)">' + fmtPrice(row.buyLow) + ' - ' + fmtPrice(row.buyHigh) + '</strong></div>' : "") +
    (fmtPrice(row.trim) ? '<div class="lv"><span>TRIM</span><strong style="color:var(--amber)">' + fmtPrice(row.trim) + '</strong>' + (fmtPct(row.pctToTrim) ? '<em>' + fmtPct(row.pctToTrim) + '</em>' : "") + '</div>' : "") +
    catChip;
  $("hubRadar").innerHTML = pillarRadarSvg(row, 210);
  $("pillarScore").textContent = [pillarScoreText(row), row.briefVerdict ? homeVerdictText(row) : ""].filter(Boolean).join(" | ");
  $("hubPillarList").innerHTML = PILLAR_KEYS.map((k) => {
    const info = pillarInfo(row, k);
    const stt = info.state || "unmeasured";
    const badge = compactBadge(info);
    const ev = evidenceHtml(info.evidence);
    return '<div class="info-card pillar-card ' + stt + '">' +
      '<div class="info-head"><strong>' + PILLAR_META[k].short + ' | ' + PILLAR_META[k].name + '</strong>' + (badge ? '<span class="zone-pill ' + (stt === "pass" ? "zone-buy" : stt === "fail" ? "zone-stop" : "zone-muted") + '">' + esc(badge) + '</span>' : "") + '</div>' +
      ev +
      '</div>';
  }).join("");
  renderCatalystTimeline(sym);
}

function renderCatalystTimeline(sym) {
  const sorted = [...state.rows].sort((a, b) => (cdRowDays(a) ?? 999) - (cdRowDays(b) ?? 999));
  const own = cdEventsFor(sym);
  const ownHtml = eventTimelineHtml(own, sym);
  const meta = $("timelineMeta");
  if (meta) meta.textContent = "";
  $("timelineRail").innerHTML = ownHtml + sorted.filter((r) => !(own.length && r.ticker === sym)).map((r) =>
    (() => { const ev = cdNext(r.ticker); const d = cdRowDays(r); const u = urgencyForDays(d); const evText = ev ? cleanEventText(ev) : cleanEventText(r.actionLabel || ""); const showEst = Boolean(ev && ev.estimated && !/\(est\.?\)|\best\b/i.test(evText)); return '<div class="tl-node cd-node cd-' + u + (r.tier === 1 ? " t1" : "") + (r.ticker === sym ? " current" : "") + '" data-t="' + esc(r.ticker) + '" title="' + esc(evText) + '">' +
    '<div class="tl-top"><strong class="mono">' + esc(r.ticker) + '</strong>' + (d !== null && d !== undefined ? '<span class="tl-days cd-days cd-' + u + '">T-' + d + 'd</span>' : "") + '</div>' +
    '<span class="tl-desc">' + (ev ? '<b class="cd-type">' + esc(typeLabel(ev)) + '</b> ' + esc(evText) + (showEst ? ' <span class="cd-flag cd-est">EST</span>' : "") : esc(evText)) + '</span>' +
    '<span class="tl-date mono">' + esc(ev ? (ev.date || "") : (r.nextDate || "")) + (r.tier ? ' | T' + r.tier : "") + '</span></div>'; })()).join("");
  $("timelineRail").querySelectorAll(".tl-node").forEach((n) => n.addEventListener("click", () => openTickerHub(n.dataset.t)));
  const cur = $("timelineRail").querySelector(".tl-node.current");
  if (cur) $("timelineRail").scrollLeft = Math.max(0, cur.offsetLeft - $("timelineRail").offsetLeft - 20);
}

async function loadTickerChart(row) {
  const el = $("hubChart");
  const chartPath = "/api/chart/" + encodeURIComponent(row.ticker) + "?days=" + state.chartDays;
  let drew = false;
  const draw = (candles) => {
    const mounted = mountLightweightChart(el, candles, row, { height: window.innerWidth < 960 ? 300 : 420 });
    drew = true;
    if (mounted && mounted.chart) {
      mounted.chart.subscribeCrosshairMove((param) => {
        const dd = param.seriesData ? param.seriesData.get(mounted.candleSeries) : null;
        if (dd && $("ohlcBar")) {
          const t = param.time && typeof param.time === "object" ? param.time.year + "-" + String(param.time.month).padStart(2, "0") + "-" + String(param.time.day).padStart(2, "0") : (param.time ?? "");
          $("ohlcBar").textContent = t + "  O " + fmtPrice(dd.open) + "  H " + fmtPrice(dd.high) + "  L " + fmtPrice(dd.low) + "  C " + fmtPrice(dd.close);
        }
      });
    }
  };
  const snapC = snapshotChart(row.ticker, state.chartDays);
  const cachedChart = readCache(chartPath) || (snapC ? { data: { candles: snapC } } : null);
  if (cachedChart && cachedChart.data && cachedChart.data.candles && cachedChart.data.candles.length) draw(cachedChart.data.candles);
  else el.innerHTML = '<div class="chart-loading mono"><span class="load-ring"></span>Loading</div>';
  const res = await apiGet(chartPath, 120000);
  const candles = (res.ok && res.data && (res.data.candles || res.data.bars)) || [];
  if (candles.length) {
    if (offerChartPrice(row.ticker, res.data, true)) scheduleBenchRender("chart");
    const current = state.rows.find((r) => r.ticker === row.ticker);
    if (!current && state.activeTicker === row.ticker) {
      applyPrice(row);
      tickPrice($("hubPrice"), row.last);
      renderPriceStamp(row);
    }
  }
  if (state.activeTicker !== row.ticker || state.chartDays !== Number(chartPath.split("days=")[1])) return;
  if (candles.length) {
    draw(candles);
  } else if (!drew) {
    el.innerHTML = '<div class="chart-loading mono">' + [fmtPrice(row.stop) ? "Stop " + fmtPrice(row.stop) : "", fmtPrice(row.buyLow) && fmtPrice(row.buyHigh) ? "Buy " + fmtPrice(row.buyLow) + "-" + fmtPrice(row.buyHigh) : "", fmtPrice(row.trim) ? "Trim " + fmtPrice(row.trim) : ""].filter(Boolean).join(" | ") + "</div>";
  }
}

async function loadTickerStreams(sym) {
  const cached = readCache("/api/ticker-hub/" + encodeURIComponent(sym));
  if (cached?.data?.sections?.length) renderStreams(sym, cached.data.sections);
  else $("hubStreams").innerHTML = "";
  const hub = await apiGet("/api/ticker-hub/" + encodeURIComponent(sym), 180000);
  if (state.activeTicker !== sym) return;
  renderStreams(sym, hub.data?.sections || cached?.data?.sections || []);
}

function renderStreams(sym, sections) {
  const cards = (sections || []).filter((x) => x && x.summary).map((x) => {
    const label = x.label || humanLabel(x.id);
    return '<div class="info-card"><div class="info-head"><strong>' + esc(label) + '</strong></div><p class="info-body">' + esc(x.summary) + '</p></div>';
  });
  $("hubStreams").innerHTML = cards.join("");
  const kicker = $("hubStreamsKicker");
  if (kicker) {
    kicker.hidden = !cards.length;
    kicker.style.display = cards.length ? "block" : "none";
  }
}

function renderIntelTab() {
  const sym = state.activeTicker;
  const row = state.rows.find((r) => r.ticker === sym) || normalizeBenchRow({ ticker: sym }, null, null);
  const pack = state.hubData[sym] || {};
  const body = $("intelBody");
  if (state.activeTab === "pillars") {
    body.innerHTML = PILLAR_KEYS.map((k) => {
      const info = pillarInfo(row, k);
      const st = info.state || "unmeasured";
      const ev = evidenceHtml(info.evidence);
      const badge = compactBadge(info);
      return `<div class="stream-card pillar-card ${st}">
        <div class="stream-head"><strong>${PILLAR_META[k].short} | ${PILLAR_META[k].name}</strong>${badge ? `<span class="pled ${st}">${esc(badge)}</span>` : ""}</div>
        ${ev}
      </div>`;
    }).join("");
  } else if (state.activeTab === "catalysts") {
    const evs = state.catalysts.filter((e) => e.ticker === sym);
    const imps = state.impacts.filter((e) => e.ticker === sym);
    body.innerHTML = `
      <div class="stream-card"><div class="stream-head"><strong>Catalyst</strong><span class="fresh-badge">T${row.tier}</span></div><p class="stream-txt" title="${esc(cleanEventText(row.actionLabel || ""))}">${esc(cleanEventText(row.actionLabel || ""))}</p></div>
      ${evs.map((e) => `<div class="stream-card"><div class="stream-head"><strong>${esc(cleanEventText(e.title || e.short_label || ""))}</strong>${e.event_date ? `<span class="fresh-badge">${esc(e.event_date)}</span>` : ""}</div>${e.tier_label && !/unclassified/i.test(e.tier_label) ? `<p class="stream-txt">${esc(e.tier_label)}</p>` : ""}</div>`).join("")}
      ${imps.map((e) => `<div class="stream-card"><div class="stream-head"><strong>${esc(humanLabel(e.materiality_band || "Impact"))}</strong></div><p class="stream-txt">${esc(e.title || "")}</p></div>`).join("")}
    `;
  } else if (state.activeTab === "streams") {
    const sections = pack.hub?.sections || [];
    if (sections.length) {
      body.innerHTML = sections.filter((s) => s && s.summary).map((s) => `<div class="stream-card">
        <div class="stream-head"><strong>${esc(s.label || humanLabel(s.id))}</strong></div>
        <p class="stream-txt">${esc(s.summary)}</p>
      </div>`).join("");
    } else {
      body.innerHTML = "";
    }
  } else {
    const items = pack.syn?.findings || pack.syn?.synapses || state.synapses.filter((x) => x.ticker === sym || x.symbol === sym);
    if (items && items.length) {
      body.innerHTML = items.map((s) => `<div class="stream-card"><div class="stream-head"><strong>${esc(humanLabel(s.kind || s.type || "Link"))}</strong>${s.score ?? s.strength ? `<span class="fresh-badge">${esc(s.score ?? s.strength)}</span>` : ""}</div><p class="stream-txt">${esc(s.summary || s.description || "")}</p></div>`).join("");
    } else {
      body.innerHTML = "";
    }
  }
}

/* COMMAND PALETTE */
function openPalette() {
  state.paletteOpen = true;
  state.paletteIdx = 0;
  $("paletteModal").classList.add("open");
  $("paletteInput").value = "";
  renderPalette("");
  setTimeout(() => $("paletteInput").focus(), 20);
}
function closePalette() {
  state.paletteOpen = false;
  $("paletteModal").classList.remove("open");
}
function paletteItems(q) {
  const s = q.trim().toLowerCase();
  const base = [
    ...state.rows.map((r) => ({ label: r.ticker, sub: [shortZoneLabel(zoneMeta(r.zoneStatus).label), cleanEventText(r.actionLabel || "")].filter(Boolean).join(" | "), run: () => openTickerHub(r.ticker) })),
    { label: "Ready Bench", sub: "", run: () => setView("home") },
    ...Array.from(document.querySelectorAll(".desk-nav a")).filter((a) => a.getAttribute("href") !== "/" && a.getAttribute("href") !== "/data").map((a) => ({ label: a.textContent.trim(), sub: "", run: () => { window.location.href = a.getAttribute("href"); } })),
    { label: "In Buy Zone", sub: "", run: () => { state.filter = "in_buy_zone"; setView("home"); renderTable(); } },
    { label: "All names", sub: "", run: () => { state.filter = "all"; setView("home"); renderTable(); } },
  ];
  return s ? base.filter((x) => (x.label + " " + x.sub).toLowerCase().includes(s)) : base;
}
function renderPalette(q) {
  const items = paletteItems(q);
  if (state.paletteIdx >= items.length) state.paletteIdx = 0;
  $("paletteList").innerHTML = items.map((it, i) =>
    `<div class="pal-item ${i === state.paletteIdx ? "active" : ""}" data-i="${i}"><strong>${esc(it.label)}</strong><span class="pal-sub">${esc(it.sub)}</span></div>`
  ).join("");
  $("paletteList").querySelectorAll(".pal-item").forEach((el) => {
    el.addEventListener("click", () => { items[Number(el.dataset.i)].run(); closePalette(); });
  });
}

/* BOOT & LIVE HYDRATION */
async function hydrate() {
  if (!state.iwm && SNAPSHOT.iwm) { state.iwm = SNAPSHOT.iwm; renderRegime(); }
  renderKpis();
  renderTable();
  const qs = new URLSearchParams(window.location.search);
  if (qs.get("ticker")) openTickerHub(qs.get("ticker"));

  const [iwmR, cdR, calR, impR] = await Promise.allSettled([
    fetchCached("/api/iwm-gate", 120000, (c) => { if (c.data?.close) { state.iwm = c.data; renderRegime(); } }),
    apiGet("/api/catalyst-countdown", 15000),
    apiGet("/api/catalyst-calendar", 15000),
    apiGet("/api/catalyst-impact", 15000),
  ]);

  if (iwmR.status === "fulfilled" && iwmR.value.ok) { state.iwm = iwmR.value.data; renderRegime(); }
  else if (!state.iwm) { const rb = readCache("/api/ready-bench")?.data?.iwm_gate; if (rb) { state.iwm = { ...rb, close: rb.last_close, gap_pct: rb.pct_gap }; renderRegime(); } }
  if (calR.status === "fulfilled" && calR.value.ok) state.catalysts = calR.value.data?.events || [];
  if (cdR.status === "fulfilled" && cdR.value.ok && cdR.value.data) {
    state.countdown = refreshDays(cdR.value.data);
    renderNextUpStrip();
    renderKpis();
    renderTable();
    if (state.view === "ticker") renderConviction(state.activeTicker);
  }
  if (impR.status === "fulfilled" && impR.value.ok) state.impacts = impR.value.data?.items || [];

  if (!state.rows.some((r) => r.last)) renderSyncStatus();
}
startBenchHydration((rows, src) => {
  state.rows = rows;
  renderSyncStatus();
  renderKpis();
  renderTable();
  if (state.activeTicker && $("viewTicker").classList.contains("active")) { refreshHubHeader(); }
});
function renderPriceStamp() {
  const el = $("hubPriceAsOf");
  if (el) { el.textContent = ""; el.hidden = true; el.removeAttribute("title"); }
  const kicker = document.querySelector(".dh-price-box .kicker");
  if (kicker) kicker.textContent = "LAST";
}
function refreshHubHeader() {
  const row = state.rows.find((r) => r.ticker === state.activeTicker);
  if (!row) return;
  renderConviction(row.ticker);
}

/* EVENTS */
$("brandHome").addEventListener("click", () => setView("home"));
$("backHomeBtn").addEventListener("click", () => setView("home"));
$("prevBtn").addEventListener("click", () => {
  const i = state.rows.findIndex((r) => r.ticker === state.activeTicker);
  openTickerHub(state.rows[(i - 1 + state.rows.length) % state.rows.length].ticker);
});
$("nextBtn").addEventListener("click", () => {
  const i = state.rows.findIndex((r) => r.ticker === state.activeTicker);
  openTickerHub(state.rows[(i + 1) % state.rows.length].ticker);
});
$("previewRail").addEventListener("click", (e) => {
  if (e.target.closest("button")) return;
  const t = $("prevTicker").textContent.trim();
  if (t) openTickerHub(t);
});
$("paletteTrigger").addEventListener("click", openPalette);
$("paletteModal").addEventListener("click", (e) => { if (e.target === $("paletteModal")) closePalette(); });
$("paletteInput").addEventListener("input", (e) => { state.paletteIdx = 0; renderPalette(e.target.value); });
document.querySelectorAll(".mode-tab").forEach((b) => b.addEventListener("click", () => b.dataset.view === "ticker" ? openTickerHub(state.activeTicker) : setView("home")));
$("zoneFilters").querySelectorAll(".chip").forEach((c) => c.addEventListener("click", () => {
  $("zoneFilters").querySelectorAll(".chip").forEach((x) => x.classList.remove("active"));
  c.classList.add("active");
  state.filter = c.dataset.filter;
  renderTable();
}));

$("tfGroup").querySelectorAll(".tf-btn").forEach((b) => b.addEventListener("click", () => {
  $("tfGroup").querySelectorAll(".tf-btn").forEach((x) => x.classList.remove("active"));
  b.classList.add("active");
  state.chartDays = Number(b.dataset.days);
  const row = state.rows.find((r) => r.ticker === state.activeTicker);
  if (row) loadTickerChart(row);
}));

window.addEventListener("keydown", (e) => {
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") { e.preventDefault(); state.paletteOpen ? closePalette() : openPalette(); return; }
  if (state.paletteOpen) {
    const items = paletteItems($("paletteInput").value);
    if (e.key === "Escape") closePalette();
    else if (e.key === "ArrowDown") { e.preventDefault(); state.paletteIdx = (state.paletteIdx + 1) % Math.max(1, items.length); renderPalette($("paletteInput").value); }
    else if (e.key === "ArrowUp") { e.preventDefault(); state.paletteIdx = (state.paletteIdx - 1 + items.length) % Math.max(1, items.length); renderPalette($("paletteInput").value); }
    else if (e.key === "Enter" && items[state.paletteIdx]) { e.preventDefault(); items[state.paletteIdx].run(); closePalette(); }
    return;
  }
  if (e.key === "/") { e.preventDefault(); openPalette(); }
  else if (e.key === "Escape" && state.view === "ticker") setView("home");
  else if (e.key === "1") setView("home");
  else if (e.key === "2") openTickerHub(state.activeTicker);
  else if (state.view === "home") {
    const rows = filteredRows();
    if (e.key === "j" || e.key === "ArrowDown") { state.selectedIdx = Math.min(rows.length - 1, state.selectedIdx + 1); renderTable(); }
    else if (e.key === "k" || e.key === "ArrowUp") { state.selectedIdx = Math.max(0, state.selectedIdx - 1); renderTable(); }
    else if (e.key === "Enter" && rows[state.selectedIdx]) openTickerHub(rows[state.selectedIdx].ticker);
  }
});

hydrate();

import("/static/proto/terminal/callForm.js").then((mod) => {
  const selected = () => {
    const rows = typeof filteredRows === "function" ? filteredRows() : state.rows;
    const row = (rows && rows[state.selectedIdx]) || state.rows[0];
    return (row && row.ticker) || state.activeTicker || "";
  };
  const api = mod.mountCallForm("discretionaryCallHost", { ticker: selected(), formId: "benchCallForm" });
  const details = document.getElementById("discretionaryCallDetails");
  details?.addEventListener("toggle", () => {
    if (details.open && api) api.syncIfUntouched(selected());
  });
  document.getElementById("benchCards")?.addEventListener("click", () => {
    if (api && details?.open) api.syncIfUntouched(selected());
  }, true);
  void mod.mountScorecard("discretionaryScoreHost");
}).catch(() => {});

/* Mobile navigation menu */
(function initMobileNav() {
  const btn = $("mobileNavToggle");
  const nav = $("deskNav");
  if (!btn || !nav) return;
  const setOpen = (open) => {
    nav.classList.toggle("mobile-open", open);
    btn.setAttribute("aria-expanded", open ? "true" : "false");
  };
  btn.addEventListener("click", () => setOpen(btn.getAttribute("aria-expanded") !== "true"));
  const search = $("mobileSearch");
  if (search) search.addEventListener("click", () => { setOpen(false); openPalette(); });
  document.addEventListener("click", (e) => {
    if (!nav.contains(e.target) && !btn.contains(e.target)) setOpen(false);
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && nav.classList.contains("mobile-open")) { setOpen(false); btn.focus(); }
  });
})();
