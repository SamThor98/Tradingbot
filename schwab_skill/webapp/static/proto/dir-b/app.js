import {
  BENCH_SEED, PILLAR_KEYS, PILLAR_META, apiGet, normalizeBenchRow,
  zoneMeta, zonePositionPct, fmtPrice, fmtPct, esc, renderSvgSparkline, mountLightweightChart,
  readCache, readyRowsOf, healthRowsOf, attachBrief, syncPillarStates, pillarInfo, pillarBadgeText,
  pillarTitle, pillarScoreText, buyDistance, fetchCached, tickPrice, REDUCED_MOTION
} from "./data.js";
import { SNAPSHOT } from "./snapshot.js";
// Bench hydration shared by boot: cached snapshot first, then live ready-bench / bench-health as each resolves.
const benchLive = { health: null, ready: null };
const briefStore = {};
const chartLast = {};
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
        const m = mergedBenchRows();
        if (m && benchApply) benchApply(m, "briefs");
      }
      resolve();
    });
  });
}
// Fill missing last prices from cached daily bars (fast, ~1-4s) instead of waiting on slow bench calls.
async function fillPricesFromCharts(rows) {
  for (const r of rows) {
    const path = "/api/chart/" + encodeURIComponent(r.ticker) + "?days=180";
    const res = await fetchCached(path, 120000);
    const v = res && res.ok ? lastCloseOf(res.data?.candles) : null;
    if (v && !r.last) { chartLast[r.ticker] = v; const m = mergedBenchRows(); if (m && benchApply) benchApply(m, "chart"); }
  }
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
    if (!row.last && chartLast[sym]) row.last = chartLast[sym];
    return row;
  });
}
function startBenchHydration(apply) {
  for (const [kind, path] of [["ready", "/api/ready-bench"], ["health", "/api/bench-health"]]) {
    const rows = benchRowsFrom(kind, readCache(path));
    if (rows) benchLive[kind] = rows;
  }
  benchApply = apply;
  for (const s of BENCH_SEED) {
    const c = readCache("/api/research-briefs/" + s.ticker);
    if (c?.data?.pillars) briefStore[s.ticker] = c.data;
    else if (SNAPSHOT.briefs[s.ticker]) briefStore[s.ticker] = SNAPSHOT.briefs[s.ticker];
    const ch = readCache("/api/chart/" + s.ticker + "?days=180");
    const v = lastCloseOf(ch?.data?.candles) || lastCloseOf(SNAPSHOT.charts[s.ticker]);
    if (v) chartLast[s.ticker] = v;
  }
  const cached = mergedBenchRows();
  if (cached) apply(cached, "cached");
  else { const seed = BENCH_SEED.map((s) => { const r = normalizeBenchRow(s, null, null); syncPillarStates(r); if (briefStore[s.ticker]) attachBrief(r, briefStore[s.ticker]); if (chartLast[s.ticker]) r.last = chartLast[s.ticker]; return r; }); apply(seed, "seed"); }
  let deferredStarted = false;
  const startDeferred = () => { if (deferredStarted) return; deferredStarted = true; loadBriefs(BENCH_SEED); fillPricesFromCharts(BENCH_SEED); };
  setTimeout(startDeferred, 20000);
  apiGet("/api/ready-bench", 240000).then((res) => {
    startDeferred();
    const rows = benchRowsFrom("ready", res);
    if (rows) { benchLive.ready = rows; const m = mergedBenchRows(); if (m) apply(m, "ready-bench"); }
  });
  apiGet("/api/bench-health", 240000).then((res) => {
    const rows = benchRowsFrom("health", res);
    if (rows) { benchLive.health = rows; const m = mergedBenchRows(); if (m) apply(m, "bench-health"); }
  });
}
function lastCloseOf(candles) {
  const arr = candles || [];
  const c = arr[arr.length - 1];
  const v = Number(c?.close);
  return Number.isFinite(v) && v > 0 ? v : null;
}


const st = {
  filter: "all",
  query: "",
  activeTicker: "ETON",
  chartDays: 180,
  rows: BENCH_SEED.map((s) => normalizeBenchRow(s, null, null)),
  iwm: null,
  catalysts: [],
  hubCache: {},
};
const $ = (id) => document.getElementById(id);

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

function renderRegime() {
  const g = st.iwm;
  if (!g) return;
  const open = Boolean(g.gate_open);
  $("regimeBar").classList.toggle("open", open);
  $("regimeLabel").textContent = `IWM ${g.state || (open ? "OPEN" : "CASH")}`;
  $("regimeNums").textContent = `${fmtPrice(g.close)} vs 200d ${fmtPrice(g.sma200)} (${fmtPct(g.gap_pct)})`;
  const vals = (g.history || []).map((h) => Number(h.close)).filter(Number.isFinite);
  $("regimeChart").innerHTML = renderSvgSparkline(vals, { width: 68, height: 22, color: open ? "#00D09C" : "#FFB020" });
}

function renderTimeline() {
  const sorted = [...st.rows].sort((a, b) => (a.calDays ?? 999) - (b.calDays ?? 999));
  $("timelineRail").innerHTML = sorted.map((r) => `
    <div class="tl-node ${r.tier === 1 ? "t1" : ""}" data-t="${esc(r.ticker)}">
      <div class="tl-top">
        <strong class="mono">${esc(r.ticker)}</strong>
        <span class="tl-days">${r.calDays !== null ? "T-" + r.calDays + "d" : "TBD"}</span>
      </div>
      <span class="tl-desc" title="${esc(r.actionLabel)}">${esc(r.actionLabel)}</span>
    </div>
  `).join("");
  $("timelineRail").querySelectorAll(".tl-node").forEach((n) => n.addEventListener("click", () => openDossier(n.dataset.t)));
}

function renderCards() {
  let list = [...st.rows];
  if (st.filter === "tier1") list = list.filter((r) => r.tier === 1);
  else if (st.filter === "in_buy_zone") list = list.filter((r) => r.zoneStatus === "in_buy_zone");
  else if (st.filter === "urgent") list = list.filter((r) => r.calDays !== null && r.calDays <= 45);
  if (st.query) {
    const q = st.query.toLowerCase();
    list = list.filter((r) => (r.ticker + " " + r.sector + " " + r.actionLabel).toLowerCase().includes(q));
  }
  $("cardGrid").innerHTML = list.map((r, idx) => {
    const zm = zoneMeta(r.zoneStatus);
    const pos = zonePositionPct(r);
    return `<article class="conv-card ${r.tier === 1 ? "t1-card" : ""}" style="animation-delay:${idx * 35}ms" data-t="${esc(r.ticker)}">
      <div class="cc-head">
        <div>
          <div style="display:flex;gap:6px;align-items:center;margin-bottom:4px">
            <span class="tier-pill ${r.tier === 1 ? "t1" : ""}">TIER ${r.tier}</span>
            <span class="zone-pill ${zm.cls}">${zm.label}</span>
          </div>
          <h2 class="cc-sym mono">${esc(r.ticker)}</h2>
          <span class="cc-sector">${esc(r.sector)}</span>
        </div>
        <div class="cc-price mono">
          ${fmtPrice(r.last)}
          <div style="font-size:11px;color:var(--muted);font-weight:400">${esc(buyDistance(r).text)}</div>
        </div>
      </div>

      <div class="cc-mid">
        <div class="radar-wrap">${pillarRadarSvg(r, 108)}</div>
        <div class="levels-stack mono">
          <div class="lvl-row"><span style="color:var(--crimson)">STOP</span><strong>${fmtPrice(r.stop)}</strong></div>
          <div class="lvl-row"><span style="color:var(--emerald)">BUY</span><strong>${fmtPrice(r.buyLow)}–${fmtPrice(r.buyHigh)}</strong></div>
          <div class="lvl-row"><span style="color:var(--amber)">TRIM</span><strong>${fmtPrice(r.trim)}</strong></div>
        </div>
      </div>

      <div class="spec-track">
        <div class="spec-buy" style="left:${pos.buyLowPct}%;width:${Math.max(5, pos.buyHighPct - pos.buyLowPct)}%"></div>
        <div class="spec-pin stop" style="left:${pos.stopPct}%"></div>
        <div class="spec-pin trim" style="left:${pos.trimPct}%"></div>
        ${pos.pricePct !== null ? `<div class="spec-dot" style="left:${pos.pricePct}%;border-color:${zm.color};box-shadow:0 0 10px ${zm.color}"></div>` : ""}
      </div>

      <div class="heat-strip">
        ${PILLAR_KEYS.map((k) => `<div class="heat-seg ${pillarInfo(r, k).state}" title="${esc(pillarTitle(r, k))}"></div>`).join("")}
      </div>

      <div class="cc-foot">
        <span class="cc-cat" title="${esc(r.actionLabel)}">${esc(r.actionLabel)}</span>
        <strong class="mono" style="color:var(--amber)">${r.calDays !== null ? r.calDays + "d" : "—"}</strong>
      </div>
    </article>`;
  }).join("");

  $("cardGrid").querySelectorAll(".conv-card").forEach((c) => c.addEventListener("click", () => openDossier(c.dataset.t)));
}

function animateView(el, dir) {
  if (REDUCED_MOTION || !el) return;
  el.classList.remove("gb-enter-right", "gb-enter-left");
  void el.offsetWidth;
  el.classList.add(dir === "back" ? "gb-enter-left" : "gb-enter-right");
}
let currentPage = "home";
function showPage(name) {
  if (currentPage !== name) animateView(name === "home" ? $("pageHome") : $("pageHub"), name === "home" ? "back" : "fwd");
  currentPage = name;
  $("pageHome").classList.toggle("active", name === "home");
  $("pageHub").classList.toggle("active", name === "hub");
  window.scrollTo({ top: 0, behavior: "smooth" });
}

async function openDossier(sym) {
  st.activeTicker = sym.toUpperCase();
  const idx = st.rows.findIndex((r) => r.ticker === st.activeTicker);
  const row = st.rows[idx >= 0 ? idx : 0] || normalizeBenchRow({ ticker: st.activeTicker }, null, null);
  const zm = zoneMeta(row.zoneStatus);
  showPage("hub");
  $("carouselPos").textContent = `${(idx >= 0 ? idx : 0) + 1} / ${st.rows.length}`;
  $("dhSym").textContent = row.ticker;
  $("dhTier").textContent = `TIER ${row.tier}`;
  $("dhTier").className = `tier-pill ${row.tier === 1 ? "t1" : ""}`;
  $("dhZone").textContent = zm.label;
  $("dhZone").className = `zone-pill ${zm.cls}`;
  $("dhSector").textContent = row.sector;
  $("dhStory").textContent = row.actionLabel;
  tickPrice($("dhPrice"), row.last);
  $("dhDeltas").textContent = `${buyDistance(row).text} • Stop ${fmtPrice(row.stop)} (${fmtPct(row.pctToStop)}) • Buy ${fmtPrice(row.buyLow)}–${fmtPrice(row.buyHigh)} • Trim ${fmtPrice(row.trim)}`;

  $("hubRadar").innerHTML = pillarRadarSvg(row, 168);
  renderHubPillars(row);

  $("hubStreams").innerHTML = '<div class="info-card"><div class="info-head"><strong>Hydrating Ticker Hub…</strong></div><p class="info-body">Pulling SEC filings, Form 4 insiders, institutions, short interest, and synapses.</p></div>';
  await loadChart(row);
  const hubRes = await apiGet(`/api/ticker-hub/${encodeURIComponent(row.ticker)}`, 120000);
  const sections = hubRes.data?.sections || [];
  if (sections.length) {
    $("hubStreams").innerHTML = sections.map((sec) => `<div class="info-card">
      <div class="info-head"><strong>${esc(sec.label || sec.id)}</strong><span class="mono" style="font-size:10px;color:var(--cyan)">${esc(sec.as_of || sec.status || "wired")}</span></div>
      <p class="info-body">${esc(sec.summary || sec.empty_reason || "Stream wired; awaiting nightly fill.")}</p>
    </div>`).join("");
  } else {
    $("hubStreams").innerHTML = '<div class="info-card"><div class="info-head"><strong>Streams Ready</strong><span class="mono" style="font-size:10px;color:var(--muted)">LIVE API</span></div><p class="info-body">Filings, insiders, short interest, and institutional data populate here as the nightly fill completes.</p></div>';
  }
}

async function loadChart(row) {
  const el = $("tvMount");
  const chartPath = `/api/chart/${encodeURIComponent(row.ticker)}?days=${st.chartDays}`;
  const snapC = snapshotChart(row.ticker, st.chartDays);
  const cachedChart = readCache(chartPath) || (st.chartDays !== 180 ? readCache(`/api/chart/${encodeURIComponent(row.ticker)}?days=180`) : null) || (snapC ? { data: { candles: snapC } } : null);
  if (cachedChart?.data?.candles?.length) mountLightweightChart(el, cachedChart.data.candles, row, { height: window.innerWidth < 820 ? 290 : 410 });
  else el.innerHTML = '<div class="chart-loading mono"><span class="load-ring"></span>Loading TradingView candles for ' + esc(row.ticker) + '…</div>';
  const res = await apiGet(chartPath, 120000);
  if (st.activeTicker !== row.ticker) return;
  const candles = res.data?.candles || res.data?.bars || [];
  if (candles.length) {
    if (!row.last && lastCloseOf(candles)) { row.last = lastCloseOf(candles); tickPrice($("dhPrice"), row.last); }
    mountLightweightChart(el, candles, row, { height: window.innerWidth < 820 ? 290 : 410 });
  } else if (cachedChart?.data?.candles?.length) {
    /* keep cached candles on screen */
  } else {
    el.innerHTML = `<div style="display:grid;place-items:center;height:100%;color:var(--muted);text-align:center;padding:20px" class="mono">${esc(row.ticker)} — Live candle cache warming (Stop ${fmtPrice(row.stop)} • Buy ${fmtPrice(row.buyLow)}–${fmtPrice(row.buyHigh)} • Trim ${fmtPrice(row.trim)})</div>`;
  }
}

async function boot() {
  if (!st.iwm && SNAPSHOT.iwm) { st.iwm = SNAPSHOT.iwm; renderRegime(); }
  renderTimeline();
  renderCards();
  const qs = new URLSearchParams(window.location.search);
  if (qs.get("ticker")) openDossier(qs.get("ticker"));

  const [iwmR, benchR, readyR] = await Promise.allSettled([
    fetchCached("/api/iwm-gate", 120000, (c) => { if (c.data?.close) { st.iwm = c.data; renderRegime(); } }),
  ]);
  if (iwmR.status === "fulfilled" && iwmR.value.ok) { st.iwm = iwmR.value.data; renderRegime(); }
}
startBenchHydration((rows) => {
  st.rows = rows;
  renderTimeline();
  renderCards();
  if (st.activeTicker && $("pageHub").classList.contains("active")) refreshDossier(st.activeTicker);
});

$("homeBtn").addEventListener("click", () => showPage("home"));
$("backCanvasBtn").addEventListener("click", () => showPage("home"));
$("prevBtn").addEventListener("click", () => {
  const i = st.rows.findIndex((r) => r.ticker === st.activeTicker);
  openDossier(st.rows[(i - 1 + st.rows.length) % st.rows.length].ticker);
});
$("nextBtn").addEventListener("click", () => {
  const i = st.rows.findIndex((r) => r.ticker === st.activeTicker);
  openDossier(st.rows[(i + 1) % st.rows.length].ticker);
});
$("searchBox").addEventListener("input", (e) => { st.query = e.target.value; renderCards(); });
$("filterPills").querySelectorAll(".pill").forEach((p) => p.addEventListener("click", () => {
  $("filterPills").querySelectorAll(".pill").forEach((x) => x.classList.remove("active"));
  p.classList.add("active");
  st.filter = p.dataset.f;
  renderCards();
}));
$("tfPills").querySelectorAll(".tf").forEach((b) => b.addEventListener("click", () => {
  $("tfPills").querySelectorAll(".tf").forEach((x) => x.classList.remove("active"));
  b.classList.add("active");
  st.chartDays = Number(b.dataset.d);
  const row = st.rows.find((r) => r.ticker === st.activeTicker);
  if (row) loadChart(row);
}));
boot();

// Update the open dossier in place when bench/brief data arrives, without re-fetching the chart.
function refreshDossier(sym) {
  const row = st.rows.find((r) => r.ticker === sym);
  if (!row) return;
  const zm = zoneMeta(row.zoneStatus);
  $("dhZone").textContent = zm.label;
  $("dhZone").className = `zone-pill ${zm.cls}`;
  if (row.last) tickPrice($("dhPrice"), row.last);
  $("dhDeltas").textContent = `${buyDistance(row).text} • Stop ${fmtPrice(row.stop)} (${fmtPct(row.pctToStop)}) • Buy ${fmtPrice(row.buyLow)}–${fmtPrice(row.buyHigh)} • Trim ${fmtPrice(row.trim)}`;
  $("hubRadar").innerHTML = pillarRadarSvg(row, 168);
  renderHubPillars(row);
}

function renderHubPillars(row) {
    $("hubPillarList").innerHTML = PILLAR_KEYS.map((k) => {
    const info = pillarInfo(row, k);
    const s = info.state || "unmeasured";
    const ev = (info.evidence || []).map((l) => `<li>${esc(l)}</li>`).join("");
    return `<div class="info-card pillar-card ${s}" title="${esc(pillarTitle(row, k))}">
      <div class="info-head"><strong>${PILLAR_META[k].short} • ${PILLAR_META[k].name}</strong><span class="zone-pill ${s === "pass" ? "zone-buy" : s === "fail" ? "zone-stop" : "zone-muted"}">${esc(pillarBadgeText(info))}</span></div>
      <p class="info-body">${PILLAR_META[k].desc}</p>
      ${ev ? `<ul class="evidence-list">${ev}</ul>` : ""}
    </div>`;
  }).join("");
}
