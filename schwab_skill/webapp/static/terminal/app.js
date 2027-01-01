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
  zoneMeta, zonePositionPct, fmtPrice, fmtPct, esc, renderSvgSparkline, mountLightweightChart,
  readCache, readyRowsOf, healthRowsOf, attachBrief, syncPillarStates, pillarInfo, pillarBadgeText,
  pillarTitle, pillarScoreText, buyDistance, fetchCached, tickPrice, REDUCED_MOTION,
  applySecDerived, compactSec, barDay
} from "/static/terminal/data.js";
import { SNAPSHOT } from "/static/terminal/snapshot.js";
import { countdownChipHtml, nextUpStripHtml, eventTimelineHtml, refreshDays, daysLabel, urgencyForDays, typeLabel, escHtml as cdEsc, shortDate } from "/static/terminal/countdown.js";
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
  const provider = data && data.provider ? " · " + String(data.provider) : "";
  const book = priceBook[String(sym).toUpperCase()] || {};
  const prev = book.chart;
  if (prev && prev.live && live && prev.asOf > best.day) return false;
  if (prev && prev.live && !live) return false;
  return offerPrice(sym, "chart", best.v, best.day, live, (live ? "Daily chart" : "Saved chart snapshot") + provider, 3);
}
function bestPrice(sym) {
  const all = Object.values(priceBook[String(sym).toUpperCase()] || {});
  const live = all.filter((x) => x.live);
  const pool = live.length ? live : all;
  pool.sort((a, b) => (b.asOf.localeCompare(a.asOf)) || (b.rank - a.rank));
  return pool[0] || null;
}
function shortDay(day) {
  if (!day) return "date unknown";
  const dt = new Date(day + "T12:00:00Z");
  return dt.toLocaleDateString("en-US", { month: "short", day: "numeric", timeZone: "UTC" });
}
function priceStamp(r) {
  if (!r || !r.priceSource) return "";
  return (r.priceLive ? "as of " : "Saved ") + shortDay(r.priceAsOf);
}
function priceTitle(r) {
  if (!r || !r.priceSource) return "";
  return r.priceSource + (r.priceAsOf ? " · as of " + r.priceAsOf : "");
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
    offerPrice(sym, kind, v, day, live, (live ? "" : "Saved ") + (kind === "health" ? "bench health" : "ready bench"), kind === "health" ? 2 : 1);
  }
}
function seedPrices() {
  for (const sd of BENCH_SEED) {
    offerPrice(sd.ticker, "seed", sd.last_close, sd.last_date, false, "Saved bench snapshot", 0);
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
    return "veto: instant-pass rule" + (reasons.length ? " (" + reasons.join(", ") + ")" : "");
  }
  return label;
}

function stopVsEntry(row) {
  const stop = Number(row?.stop), basis = Number(row?.buyLow);
  if (!Number.isFinite(stop) || !Number.isFinite(basis) || basis <= 0 || stop <= 0) return null;
  return ((stop - basis) / basis) * 100;
}
function stopRuleLabel(row) {
  const tier = Number(row?.tier);
  return tier === 1 ? "Tier 1 rule -25%" : "Tier " + (tier || "?") + " rule -12%";
}
function stopEntryText(row) {
  const v = stopVsEntry(row);
  if (v === null) return fmtPct(row?.pctToStop);
  return fmtPct(v) + " vs entry";
}
function stopTitle(row) {
  const v = stopVsEntry(row);
  const fromLast = "Distance from last close " + fmtPct(row?.pctToStop);
  if (v === null) return fromLast;
  return "Stop " + fmtPrice(row.stop) + " is " + fmtPct(v) + " from the planned entry " + fmtPrice(row.buyLow) + " (" + stopRuleLabel(row) + "). " + fromLast + ".";
}

function renderSyncStatus() {
  const charts = Object.values(sync.charts);
  const done = charts.filter((x) => x === "ok").length;
  const failedCharts = charts.filter((x) => x === "failed").length;
  const bench = [sync.ready, sync.health];
  const benchOk = bench.filter((x) => x === "ok").length;
  const anyLive = benchOk > 0 || done > 0;
  const pending = bench.includes("pending") || charts.includes("pending");
  const failed = bench.filter((x) => x === "failed").length + failedCharts;
  let badge, text;
  if (!anyLive) {
    badge = pending ? "LOADING" : "OFFLINE";
    text = pending ? "Showing saved snapshot; loading live data…" : "Live data unavailable; showing saved snapshot";
  } else if (pending) {
    badge = "SYNCING";
    const waiting = [sync.ready === "pending" ? "ready bench" : "", sync.health === "pending" ? "bench health" : "", charts.includes("pending") ? "daily prices" : ""].filter(Boolean);
    text = "Live prices " + done + "/" + charts.length + "; loading " + waiting.join(", ") + "…";
  } else if (failed) {
    badge = "PARTIAL";
    text = "Partial live data: bench " + benchOk + "/2 · prices " + done + "/" + charts.length;
  } else {
    badge = "LIVE";
    const when = sync.lastSuccess ? new Date(sync.lastSuccess).toLocaleTimeString("en-US", { hour: "numeric", minute: "2-digit", timeZone: "America/Chicago" }) + " CT" : "";
    text = ("Live data synced " + when).trim();
  }
  const set = (id, val) => { const el = document.getElementById(id); if (el) el.textContent = val; };
  set("kpiLive", badge);
  set("kpiSyncSub", text);
  const header = document.getElementById("liveStatus");
  if (header) { header.textContent = badge; header.dataset.state = badge.toLowerCase(); header.title = text; }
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

function renderRegime() {
  const g = state.iwm;
  if (!g) return;
  const pill = $("regimePill");
  const isOpen = Boolean(g.gate_open);
  pill.classList.toggle("open", isOpen);
  $("regimeState").textContent = `IWM ${g.state || (isOpen ? "OPEN" : "CASH")}`;
  $("regimeMeta").textContent = `${fmtPrice(g.close)} vs ${fmtPrice(g.sma200)} (${fmtPct(g.gap_pct)})`;
  const closes = (g.history || []).map((h) => Number(h.close)).filter(Number.isFinite);
  $("regimeSpark").innerHTML = renderSvgSparkline(closes, { width: 64, height: 20, color: isOpen ? "#00D09C" : "#FFB020", fill: false });
  $("kpiGap").textContent = fmtPct(g.gap_pct);
  $("kpiGateSub").textContent = `${g.state} • ${g.days_in_current_state ?? "—"}d in state`;
}

function renderKpis() {
  $("kpiTotal").textContent = String(state.rows.length);
  const buyCnt = state.rows.filter((r) => r.zoneStatus === "in_buy_zone").length;
  $("kpiBuy").textContent = String(buyCnt);
  const soon = [...state.rows].map((r) => ({ r, d: cdRowDays(r) })).filter((x) => x.d !== null && x.d !== undefined).sort((a, b) => a.d - b.d)[0];
  if (soon) {
    const ev = cdNext(soon.r.ticker);
    $("kpiCat").textContent = `${soon.r.ticker} • ${soon.d}d`;
    $("kpiCat").className = "kpi-val mono cd-kpi cd-" + urgencyForDays(soon.d);
    $("kpiCatSub").textContent = ev ? `${typeLabel(ev)} · ${ev.event} · ${shortDate(ev.date)}` : soon.r.actionLabel;
  }
}

function renderZoneBar(r) {
  const pos = zonePositionPct(r);
  const zm = zoneMeta(r.zoneStatus);
  return `<div class="zone-cell">
    <div class="zone-track">
      <div class="zone-buy-band" style="left:${pos.buyLowPct}%;width:${Math.max(4, pos.buyHighPct - pos.buyLowPct)}%"></div>
      <div class="zone-mark stop" style="left:${pos.stopPct}%" title="Stop ${fmtPrice(r.stop)}"></div>
      <div class="zone-mark trim" style="left:${pos.trimPct}%" title="Trim ${fmtPrice(r.trim)}"></div>
      ${pos.pricePct !== null ? `<div class="zone-price-dot" style="left:${pos.pricePct}%;border-color:${zm.color};box-shadow:0 0 10px ${zm.color}"></div>` : ""}
    </div>
    <div class="zone-meta-row mono">
      <span class="zone-pill ${zm.cls}">${zm.label}</span>
      <span>S ${fmtPrice(r.stop)}</span>
      <span>B ${fmtPrice(r.buyLow)}–${fmtPrice(r.buyHigh)}</span>
      <span>T ${fmtPrice(r.trim)}</span>
    </div>
  </div>`;
}

// GB-95: 20-day stop-hit odds (MC-Risk v2, calibrated 20d only). Data: /static/terminal/stop_odds_20d.json
let stopOdds20d = null;
function stopOddsHtml(r) {
  const row = stopOdds20d && stopOdds20d.rows ? stopOdds20d.rows[String(r.ticker || "").toUpperCase()] : null;
  if (!row) return "";
  const text = row.available && row.label ? row.label : "20-day stop-hit odds: unavailable (MC-Risk v2, calibrated 20d only, as of " + (stopOdds20d.as_of || "") + ")";
  const pct = row.available && row.pct_display ? row.pct_display + "%" : "n/a";
  return '<span class="stop-odds-20d mono" data-stop-odds="' + esc(r.ticker) + '" title="' + esc(text) + '">20d ' + esc(pct) + "</span>";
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
      return `<span class="pled ${st}${info.derived ? " derived" : ""}" title="${esc(pillarTitle(r, k))}">${PILLAR_META[k].short}${info.score !== null && info.score !== undefined ? `<i class="pscore">${info.score}</i>` : ""}</span>`;
    }).join("");
    return `<tr class="${i === state.selectedIdx ? "selected" : ""}" data-idx="${i}" data-ticker="${esc(r.ticker)}">
      <td>
        <div class="sym-cell">
          <span class="sym-name mono">${esc(r.ticker)}</span>
          <span class="tier-badge ${r.tier === 1 ? "t1" : ""}">T${r.tier}</span>
        </div>
        <span class="sector-sub">${esc(r.sector)}</span>
      </td>
      <td class="num mono"><strong title="${esc(priceTitle(r))}">${fmtPrice(r.last)}</strong><span class="sector-sub bd-${buyDistance(r).kind}">${esc(buyDistance(r).text)}</span>${stopOddsHtml(r)}</td>
      <td>${renderZoneBar(r)}</td>
      <td><div class="pillar-leds">${leds}</div></td>
      <td class="cat-cell">
        <span class="cat-days mono">${r.calDays != null ? esc(r.calDays + "d") : "—"}</span><span class="cat-sub">${esc(r.actionLabel || "")}</span>
      </td>
      <td class="num"><button class="btn-ghost open-hub-btn" data-ticker="${esc(r.ticker)}">Card →</button></td>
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
      return `<span class="pled ${st}${info.derived ? " derived" : ""}" title="${esc(pillarTitle(r, k))}">${PILLAR_META[k].short}${info.score !== null && info.score !== undefined ? `<i class="pscore">${info.score}</i>` : ""}</span>`;
    }).join("");
    const bd = buyDistance(r);
    const zm = zoneMeta(r.zoneStatus);
    return `<article class="bench-card ${i === state.selectedIdx ? "selected" : ""}" data-idx="${i}" data-ticker="${esc(r.ticker)}">
      <div class="bc-top">
        <div class="bc-sym"><span class="sym-name mono">${esc(r.ticker)}</span><span class="tier-badge ${r.tier === 1 ? "t1" : ""}">T${r.tier}</span><span class="zone-pill ${zm.cls}">${zm.label}</span></div>
        <div class="bc-px mono"><strong title="${esc(priceTitle(r))}">${fmtPrice(r.last)}</strong><span class="price-asof" title="${esc(priceTitle(r))}">${esc(priceStamp(r))}</span><span class="bd-${bd.kind}">${esc(bd.text)}</span></div>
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
  const zm = zoneMeta(r.zoneStatus);
  const pillarsHtml = PILLAR_KEYS.map((k) => {
    const info = pillarInfo(r, k);
    const st = info.state || "unmeasured";
    return `<div class="prev-pillar-row" title="${esc(pillarTitle(r, k))}">
      <span>${PILLAR_META[k].short} ${PILLAR_META[k].name}</span>
      <span class="pled ${st}">${esc(pillarBadgeText(info))}</span>
    </div>`;
  }).join("");
  $("previewBody").innerHTML = `
    <div style="display:flex;gap:8px;align-items:center;margin-bottom:10px;">
      <span class="tier-badge ${r.tier === 1 ? "t1" : ""}">TIER ${r.tier}</span>
      <span class="zone-pill ${zm.cls}">${zm.label}</span>
    </div>
    <div class="prev-grid mono">
      <div class="prev-stat"><span>LAST PRICE</span><strong>${fmtPrice(r.last)}</strong><span class="price-asof" title="${esc(priceTitle(r))}">${esc(priceStamp(r))}</span></div>
      <div class="prev-stat" title="${esc(stopTitle(r))}"><span>STOP (${stopEntryText(r)})</span><strong style="color:var(--crimson)">${fmtPrice(r.stop)}</strong></div>
      <div class="prev-stat"><span>BUY ZONE</span><strong style="color:var(--emerald)">${fmtPrice(r.buyLow)}–${fmtPrice(r.buyHigh)}</strong></div>
      <div class="prev-stat"><span>TRIM (${fmtPct(r.pctToTrim)})</span><strong style="color:var(--amber)">${fmtPrice(r.trim)}</strong></div>
    </div>
    <div class="prev-block"><h4>4-Pillar Scorecard</h4>${pillarsHtml}</div>
    <div class="prev-block"><h4>Next Catalyst</h4><p class="stream-txt cd-prev">${cdNext(r.ticker) ? countdownChipHtml(cdNext(r.ticker)) : esc(r.actionLabel)}</p>${cdEventsFor(r.ticker).length > 1 ? '<ul class="cd-prev-list">' + cdEventsFor(r.ticker).map((e) => '<li>' + countdownChipHtml(e) + '</li>').join("") + '</ul>' : ""}</div>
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
  $("dhTier").textContent = "TIER " + row.tier;
  $("dhTier").className = "tier-pill " + (row.tier === 1 ? "t1" : "");
  $("dhZone").textContent = zm.label;
  $("dhZone").className = "zone-pill " + zm.cls;
  $("dhSector").textContent = row.sector;
  $("dhStory").textContent = row.actionLabel;
  tickPrice($("hubPrice"), row.last);
  renderPriceStamp(row);
  $("dhDeltas").textContent = buyDistance(row).text + " • Stop " + fmtPrice(row.stop) + " (" + stopEntryText(row) + ", " + fmtPct(row.pctToStop) + " from last) • Buy " + fmtPrice(row.buyLow) + "–" + fmtPrice(row.buyHigh) + " • Trim " + fmtPrice(row.trim) + " (" + fmtPct(row.pctToTrim) + ")";
  $("dossierZone").innerHTML = renderZoneBar(row);
  $("levelChips").innerHTML =
    '<div class="lv" title="' + esc(stopTitle(row)) + '"><span>STOP</span><strong style="color:var(--crimson)">' + fmtPrice(row.stop) + '</strong><em>' + stopEntryText(row) + '</em></div>' +
    '<div class="lv"><span>BUY ZONE</span><strong style="color:var(--emerald)">' + fmtPrice(row.buyLow) + ' – ' + fmtPrice(row.buyHigh) + '</strong><em>' + esc(buyDistance(row).text) + '</em></div>' +
    '<div class="lv"><span>TRIM</span><strong style="color:var(--amber)">' + fmtPrice(row.trim) + '</strong><em>' + fmtPct(row.pctToTrim) + '</em></div>' +
    (() => { const ev = cdNext(row.ticker); if (ev) return '<div class="lv cd-lv cd-' + esc(ev.urgency || urgencyForDays(ev.days_until)) + '"><span>NEXT CATALYST</span><strong class="cd-strong">' + esc(daysLabel(ev.days_until)) + '</strong><em>' + esc(typeLabel(ev) + " · " + ev.date) + '</em></div>'; return '<div class="lv"><span>NEXT CATALYST</span><strong>' + (row.calDays !== null ? row.calDays + "d" : "—") + '</strong><em>' + esc(row.nextDate || "TBD") + '</em></div>'; })();
  $("hubRadar").innerHTML = pillarRadarSvg(row, 210);
  $("pillarScore").textContent = pillarScoreText(row) + (row.briefVerdict ? " • " + homeVerdictText(row) : "");
  $("hubPillarList").innerHTML = PILLAR_KEYS.map((k) => {
    const info = pillarInfo(row, k);
    const stt = info.state || "unmeasured";
    const ev = (info.evidence || []).map((l) => "<li>" + esc(l) + "</li>").join("");
    return '<div class="info-card pillar-card ' + stt + '" title="' + esc(pillarTitle(row, k)) + '">' +
      '<div class="info-head"><strong>' + PILLAR_META[k].short + ' • ' + PILLAR_META[k].name + '</strong><span class="zone-pill ' + (stt === "pass" ? "zone-buy" : stt === "fail" ? "zone-stop" : "zone-muted") + '">' + esc(pillarBadgeText(info)) + '</span>' + (info.derived ? '<span class="derived-tag">DERIVED</span>' : '') + '</div>' +
      '<p class="info-body">' + PILLAR_META[k].desc + '</p>' +
      (ev ? '<ul class="evidence-list">' + ev + '</ul>' : "") +
      '</div>';
  }).join("");
  renderCatalystTimeline(sym);
}

function renderCatalystTimeline(sym) {
  const sorted = [...state.rows].sort((a, b) => (cdRowDays(a) ?? 999) - (cdRowDays(b) ?? 999));
  const own = cdEventsFor(sym);
  const ownHtml = eventTimelineHtml(own, sym);
  const meta = $("timelineMeta");
  if (meta) meta.textContent = own.length ? sym + " dated catalysts, then Ready Bench by next catalyst" : "Ready Bench catalysts by date";
  $("timelineRail").innerHTML = ownHtml + sorted.filter((r) => !(own.length && r.ticker === sym)).map((r) =>
    (() => { const ev = cdNext(r.ticker); const d = cdRowDays(r); const u = urgencyForDays(d); return '<div class="tl-node cd-node cd-' + u + (r.tier === 1 ? " t1" : "") + (r.ticker === sym ? " current" : "") + '" data-t="' + esc(r.ticker) + '" title="' + esc(ev ? ev.event : r.actionLabel) + '">' +
    '<div class="tl-top"><strong class="mono">' + esc(r.ticker) + '</strong><span class="tl-days cd-days cd-' + u + '">' + (d !== null && d !== undefined ? "T-" + d + "d" : "TBD") + '</span></div>' +
    '<span class="tl-desc">' + (ev ? '<b class="cd-type">' + esc(typeLabel(ev)) + '</b> ' + esc(ev.event) + (ev.estimated ? ' <span class="cd-flag cd-est">EST</span>' : "") : esc(r.actionLabel)) + '</span>' +
    '<span class="tl-date mono">' + esc(ev ? ev.date : (r.nextDate || "")) + ' • T' + r.tier + '</span></div>'; })()).join("");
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
  else el.innerHTML = '<div class="chart-loading mono"><span class="load-ring"></span>Loading live OHLCV candles for ' + esc(row.ticker) + '…</div>';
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
    el.innerHTML = '<div class="chart-loading mono">' + esc(row.ticker) + ' candles unavailable right now (Stop ' + fmtPrice(row.stop) + ' • Buy ' + fmtPrice(row.buyLow) + '–' + fmtPrice(row.buyHigh) + ' • Trim ' + fmtPrice(row.trim) + ')</div>';
  }
}

async function loadTickerStreams(sym) {
  const cached = readCache("/api/ticker-hub/" + encodeURIComponent(sym));
  if (cached?.data?.sections?.length) renderStreams(sym, cached.data.sections);
  else $("hubStreams").innerHTML = '<div class="info-card"><div class="info-head"><strong>Conviction card streams</strong><span class="mono" style="font-size:10px;color:var(--muted)">SYNCING</span></div><p class="info-body">Pulling SEC filings, Form 4 insiders, institutions and short interest…</p></div>';
  const hub = await apiGet("/api/ticker-hub/" + encodeURIComponent(sym), 180000);
  if (state.activeTicker !== sym) return;
  renderStreams(sym, hub.data?.sections || cached?.data?.sections || []);
}

function renderStreams(sym, sections) {
  if (!sections.length) {
    $("hubStreams").innerHTML = '<div class="info-card"><div class="info-head"><strong>Streams</strong></div><p class="info-body">No stream sections cached yet for ' + esc(sym) + '.</p></div>';
    return;
  }
  $("hubStreams").innerHTML = sections.map((x) => '<div class="info-card"><div class="info-head"><strong>' + esc(x.label || x.id) + '</strong><span class="mono" style="font-size:10px;color:var(--cyan)">' + esc(x.as_of || x.status || "wired") + '</span></div><p class="info-body">' + esc(x.summary || x.empty_reason || "Stream wired; awaiting nightly fill.") + '</p></div>').join("");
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
      const ev = (info.evidence || []).map((l) => `<li>${esc(l)}</li>`).join("");
      return `<div class="stream-card pillar-card ${st}" title="${esc(pillarTitle(row, k))}">
        <div class="stream-head"><strong>${PILLAR_META[k].short} • ${PILLAR_META[k].name}</strong><span class="pled ${st}">${esc(pillarBadgeText(info))}</span></div>
        <p class="stream-txt">${PILLAR_META[k].desc}</p>
        ${ev ? `<ul class="evidence-list">${ev}</ul>` : ""}
        <span class="evidence-src mono">${esc(info.source === "research brief" ? "Research brief" + (info.asOf ? " · as of " + info.asOf : "") : info.source === "bench health" ? "Bench health" : "Loading research brief…")}</span>
      </div>`;
    }).join("");
  } else if (state.activeTab === "catalysts") {
    const evs = state.catalysts.filter((e) => e.ticker === sym);
    const imps = state.impacts.filter((e) => e.ticker === sym);
    body.innerHTML = `
      <div class="stream-card"><div class="stream-head"><strong>Bench Catalyst Plan</strong><span class="fresh-badge">TIER ${row.tier}</span></div><p class="stream-txt">${esc(row.actionLabel)}</p></div>
      ${evs.map((e) => `<div class="stream-card"><div class="stream-head"><strong>${esc(e.title || e.short_label)}</strong><span class="fresh-badge">${esc(e.event_date)}</span></div><p class="stream-txt">${esc(e.tier_label || "")} • Source: ${esc(e.source || "filing")}</p></div>`).join("")}
      ${imps.map((e) => `<div class="stream-card"><div class="stream-head"><strong>Impact: ${esc(e.materiality_band || "Measured")}</strong><span class="fresh-badge">${esc(e.confidence || "est")}</span></div><p class="stream-txt">${esc(e.title)}</p></div>`).join("")}
    `;
  } else if (state.activeTab === "streams") {
    const sections = pack.hub?.sections || [];
    if (sections.length) {
      body.innerHTML = sections.map((s) => `<div class="stream-card">
        <div class="stream-head"><strong>${esc(s.label || s.id)}</strong><span class="fresh-badge ${s.status === "ok" ? "" : "empty"}">${esc(s.as_of || s.status || "empty")}</span></div>
        <p class="stream-txt">${esc(s.summary || s.empty_reason || "Stream wired; awaiting nightly fill.")}</p>
      </div>`).join("");
    } else {
      body.innerHTML = '<div class="stream-card"><div class="stream-head"><strong>Conviction card Streams</strong><span class="fresh-badge empty">SYNCING</span></div><p class="stream-txt">Fetching SEC filings, Form 4 insiders, institutional holders, short interest, and stock personality from /api/ticker-hub/' + esc(sym) + '…</p></div>';
    }
  } else {
    const items = pack.syn?.findings || pack.syn?.synapses || state.synapses.filter((x) => x.ticker === sym || x.symbol === sym);
    if (items && items.length) {
      body.innerHTML = items.map((s) => `<div class="stream-card"><div class="stream-head"><strong>${esc(s.kind || s.type || "Synapse")}</strong><span class="fresh-badge">${esc(s.score ?? s.strength ?? "LINK")}</span></div><p class="stream-txt">${esc(s.summary || s.description || JSON.stringify(s).slice(0, 140))}</p></div>`).join("");
    } else {
      body.innerHTML = '<div class="stream-card"><div class="stream-head"><strong>Cross-Stream Synapses</strong><span class="fresh-badge empty">SCANNING</span></div><p class="stream-txt">No cached cross-stream anomalies yet for ' + esc(sym) + '. Peer tickers on Ready Bench share sector and catalyst timing.</p></div>';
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
    ...state.rows.map((r) => ({ label: `${r.ticker} — Conviction card`, sub: `${zoneMeta(r.zoneStatus).label} • ${r.actionLabel}`, run: () => openTickerHub(r.ticker) })),
    { label: "View: Ready Bench Home", sub: "Return to matrix", run: () => setView("home") },
    ...Array.from(document.querySelectorAll(".desk-nav a")).filter((a) => a.getAttribute("href") !== "/").map((a) => ({ label: "Go to: " + a.textContent.trim(), sub: "Dashboard section", run: () => { window.location.href = a.getAttribute("href"); } })),
    { label: "Filter: In Buy Zone Only", sub: "Narrow matrix", run: () => { state.filter = "in_buy_zone"; setView("home"); renderTable(); } },
    { label: "Filter: Show All Ready Bench", sub: "Reset filters", run: () => { state.filter = "all"; setView("home"); renderTable(); } },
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
function renderPriceStamp(row) {
  const el = $("hubPriceAsOf");
  if (!el) return;
  el.textContent = row.priceSource ? "as of " + shortDay(row.priceAsOf) + " · " + row.priceSource : "";
  el.title = priceTitle(row);
  const kicker = document.querySelector(".dh-price-box .kicker");
  if (kicker) kicker.textContent = row.priceLive ? "LATEST DAILY PRICE" : "SNAPSHOT PRICE";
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
