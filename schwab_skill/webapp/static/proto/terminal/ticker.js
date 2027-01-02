import { SNAPSHOT } from "/static/terminal/snapshot.js";
import {
  BENCH_TICKERS, PILLAR_KEYS, PILLAR_META, apiFetch, applyBriefAndSec, barDay,
  classifyZone, daysUntil, escapeHtml, formatDate, formatMoney, formatPct, formatPrice,
  mountHeader, pillarInfo, readApiCache, renderCandleChart, renderPillarRadar,
  renderZoneBar, setSyncState, tickPrice, zoneMeta,
} from "./kit.js";
import { humanizeCatalystType, mountCallForm, mountScorecard } from "./callForm.js";

const BENCH_SEED = [
  { ticker: "ETON", last_close: 62.43, last_date: "2026-12-30", catalyst_tier: 1, starter_low: 59.30, starter_high: 62.50, stop: 44.50, adds: [67.50, 75.37], trim_before: "2027-03-19", action_label: "Libervant PDUFA Mar 23 & Mar 29, 2027 - trim by Mar 19", tags: ["Tier 1 PDUFA"], sector: "Biotech / Pharma", name: "Eton Pharmaceuticals, Inc." },
  { ticker: "KLIC", last_close: 54.6, last_date: "2026-12-30", catalyst_tier: 2, starter_low: 52.99, starter_high: 55.15, stop: 49.30, adds: [62.79, 66.19], earnings_approx: "2027-02-03", action_label: "Earnings ~Feb 3 (est.)", tags: ["Cyclical exception"], sector: "Semiconductors", name: "KLIC" },
  { ticker: "USLM", last_close: 101.37, last_date: "2026-12-30", catalyst_tier: 2, starter_low: 96.27, starter_high: 100.34, stop: 90.50, adds: [113.50, 117.97], trim_before: "2027-02-03", action_label: "Trim before ~Feb 3 (est.)", tags: [], sector: "Materials", name: "USLM" },
  { ticker: "NTCT", last_close: 41.56, last_date: "2026-12-30", catalyst_tier: 2, starter_low: 34.40, starter_high: 35.90, stop: 30.27, adds: [40.88], earnings_approx: "2027-02-04", action_label: "Earnings ~Feb 4 (est.)", tags: [], sector: "Tech / Networking", name: "NTCT" },
  { ticker: "QNST", last_close: 20.27, last_date: "2026-12-30", catalyst_tier: 2, starter_low: 18.70, starter_high: 19.70, stop: 16.50, adds: [22.64], earnings_approx: "2027-02-05", action_label: "Fiscal Q2 earnings ~early Feb (est.) - pre-earnings trim", tags: [], sector: "Digital Media", name: "QNST" },
  { ticker: "PEGA", last_close: 28.39, last_date: "2026-12-30", catalyst_tier: 2, starter_low: 26.55, starter_high: 27.28, stop: 24.95, adds: [31.17], trim_before: "2027-02-09", action_label: "Trim before ~Feb 9 (est.)", tags: [], sector: "Enterprise AI / SaaS", name: "PEGA" },
  { ticker: "PLAB", last_close: 19.68, last_date: "2026-12-30", catalyst_tier: 2, starter_low: 18.48, starter_high: 19.60, stop: 16.26, adds: [20.06, 25.38], trim_before: "2027-02-24", action_label: "Trim before ~Feb 24 (est.)", tags: [], sector: "Semiconductors", name: "PLAB" },
  { ticker: "DCTH", last_close: 18.97, last_date: "2026-12-30", catalyst_tier: 2, starter_low: 18.60, starter_high: 19.20, stop: 16.40, adds: [21.44, 22.51], earnings_approx: "2027-02-25", action_label: "Q4 earnings ~late Feb (est.) - pre-earnings trim", tags: [], sector: "MedTech / Oncology", name: "DCTH" },
  { ticker: "VCEL", last_close: 62.51, last_date: "2026-12-30", catalyst_tier: 2, starter_low: 59.10, starter_high: 61.00, stop: 52.00, adds: [64.50], earnings_approx: "2027-02-25", action_label: "Q4 earnings ~late Feb (est.) - pre-earnings trim", tags: [], sector: "Biotech / RegenMed", name: "VCEL" },
  { ticker: "STAA", last_close: 24.17, last_date: "2026-12-30", catalyst_tier: 2, starter_low: 23.26, starter_high: 23.93, stop: 22.10, adds: [26.48, 29.57], earnings_approx: "2027-03-02", action_label: "Earnings ~Mar 2 (est.)", tags: [], sector: "MedTech", name: "STAA" },
];

const TF = {
  "1M": { days: 30, interval: "daily", slice: 22 },
  "3M": { days: 90, interval: "daily", slice: 66 },
  "6M": { days: 180, interval: "daily", slice: 126 },
  "1Y": { days: 365, interval: "daily", slice: 260 },
  "2Y": { days: 730, interval: "weekly", slice: 104 },
};

const $ = (id) => document.getElementById(id);
const state = {
  ticker: "ETON",
  tf: "6M",
  row: null,
  candles: [],
  chart: null,
  hub: null,
  brief: null,
  sec: { fundamentals: null, insiders: null, institutions: null, profile: null, earnings: null },
  fi: null,
  journal: [],
  filings: [],
  liveHits: 0,
  liveNeed: 0,
  hydrateAbort: null,
};

function seedOf(sym) {
  return BENCH_SEED.find((s) => s.ticker === sym) || { ticker: sym, last_close: null, catalyst_tier: 2, sector: "", action_label: "", name: sym, adds: [] };
}

function px(v) {
  if (v === null || v === undefined || v === "") return null;
  const n = Number(v);
  return Number.isFinite(n) && n > 0 ? n : null;
}

// Tier stop rule is measured from the planned entry (buy-zone low): Tier 1 -25% at 0.48x, Tiers 2-4 -12%.
// pctToStop stays the distance from the latest close.
function stopVsEntry(row) {
  const stop = Number(row?.stop), basis = Number(row?.buyLow);
  if (!Number.isFinite(stop) || !Number.isFinite(basis) || basis <= 0 || stop <= 0) return null;
  return ((stop - basis) / basis) * 100;
}
function shown(txt) {
  const s = String(txt ?? "");
  return !s || s === "-" || s === "\u2014" ? "" : s;
}
function pxText(v) {
  return shown(formatPrice(v));
}
function moneyText(v, digits) {
  return shown(formatMoney(v, digits));
}
function pctText(v, digits) {
  return shown(formatPct(v, digits));
}
function dateText(v) {
  return shown(formatDate(v));
}
function humanize(s) {
  return String(s ?? "").replace(/_/g, " ").replace(/\s+/g, " ").trim();
}
function cleanCopy(s) {
  return humanize(s)
    .replace(/\s*\((?:aggregator only|unverified)\)/gi, "")
    .replace(/\baggregator only\b/gi, "")
    .replace(/\bresearch brief\b(?:\s*[.|·]\s*\d{4}-\d{2}-\d{2})?/gi, "")
    .replace(/\s*[|·]\s*$/g, "")
    .replace(/\s+/g, " ")
    .trim();
}
function isChromeLine(s) {
  const t = String(s || "").toLowerCase();
  if (!t) return true;
  if (/point-in-time inflection/.test(t)) return true;
  if (/filing intel/.test(t) && /cached fundamentals/.test(t)) return true;
  if (/^research brief/.test(t)) return true;
  if (/derived from sec/.test(t)) return true;
  if (/^unmeasured:/.test(t)) return true;
  if (/evidence readiness|thesis unknown|missing inputs|source identity/.test(t)) return true;
  if (/source available at|time right/.test(t)) return true;
  if (/\b(completeness|freshness|provenance|unknown|unclassified|unmeasured|missing)\b/.test(t)) return true;
  if (/\b(display only|paper only)\b/.test(t)) return true;
  return false;
}
function shortCatalystLabel(text) {
  let s = cleanCopy(text);
  if (!s) return "";
  if (/\beligibility\b/i.test(s)) {
    const name = (s.match(/^([A-Za-z0-9][A-Za-z0-9.-]*)/) || [])[1];
    return name ? name + " eligibility" : "Eligibility";
  }
  const pdufa = s.match(/^(.+?)\s+PDUFA\b/i);
  if (pdufa) return pdufa[1].replace(/,+$/, "").trim() + " PDUFA";
  s = s.split(/\s*[;,(]/)[0].trim();
  const words = s.split(/\s+/).filter(Boolean);
  return words.length > 5 ? words.slice(0, 5).join(" ") : s;
}
function compactEvidence(line) {
  let s = cleanCopy(line)
    .replace(/^Stage 2 structure:/i, "Stage 2:")
    .replace(/^(Passing|Not yet|Pass|Fail):\s*/i, "")
    .replace(/(\d+) filing events\s*[.|·]\s*(\d+) direct hits on revenue\/earnings/i, "$1 filings, $2 hits")
    .replace(/(\d+) quarters of history\s*[.|·]\s*(\d+) revenue quarters/i, "$1 quarters")
    .replace(/^Bench catalyst \(Tier (\d+)\):\s*/i, "Tier $1: ");
  s = s.replace(
    /^Last:\s*\$?([\d.]+)\s+broken\s+(\d{4}-\d{2}-\d{2})\s+on\s+([\d.]+)x\s+volume(?:,\s*[\w ]+)?$/i,
    "Last break $$$1 · $2 · $3x",
  );
  s = s.replace(
    /^(\d+)\s+prior key levels broken(?:\s*\((\d+)\s+eaten with ease\))?$/i,
    (_, n, eaten) => n + " levels" + (eaten ? " · " + eaten + " eaten" : ""),
  );
  s = s.replace(
    /^Up\/down volume 20d\s+([\d.]+)x(?:\s+50d\s+([\d.]+)x)?$/i,
    (_, a, b) => "Vol 20d " + a + "x" + (b ? " · 50d " + b + "x" : ""),
  );
  if (/\b\d\/5\b/.test(s) && /heavy up volume|key levels eaten|stock personality|insider form4/i.test(s)) {
    s = s
      .replace(/\bheavy up volume\b/gi, "Up vol")
      .replace(/\bkey levels eaten\b/gi, "Levels")
      .replace(/\bstock personality\b/gi, "Personality")
      .replace(/\binsider form4\b/gi, "Insider")
      .replace(/\s*,\s*/g, " · ");
  }
  const sched = s.match(/^Scheduled\s+[^:]+:\s*(.+?)\s+on\s+(\d{4}-\d{2}-\d{2})(?:\s*\([^)]*\))?$/i);
  if (sched) s = shortCatalystLabel(sched[1]) + " · " + sched[2];
  const tierSum = s.match(/^Tier\s+(\d+):\s*(.+)$/i);
  if (tierSum) {
    const iso = (tierSum[2].match(/\d{4}-\d{2}-\d{2}/) || [])[0];
    const named = (tierSum[2].match(/\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+\d{1,2}(?:,\s*\d{4})?/i) || [])[0];
    const date = iso || named || "";
    s = shortCatalystLabel(tierSum[2]) + (date ? " · " + date : "");
  }
  s = s.replace(/^(Catalyst|Filing) tier:\s*/i, "");
  return s;
}
function evidenceItems(row, k) {
  const out = [];
  const info = pillarInfo(row, k);
  const raws = info.evidence || [];
  const hasScheduled = raws.some((l) => /^Scheduled\b/i.test(String(l || "")));
  for (const raw of raws) {
    const rawText = String(raw || "").trim();
    if (k === "p3_catalyst" && hasScheduled && /^(Tier\s+\d+:|Catalyst tier:|Filing tier:|Bench catalyst)/i.test(rawText)) continue;
    const line = compactEvidence(raw);
    if (!line || isChromeLine(line) || isChromeLine(raw)) continue;
    const parts = /^(Passing|Not yet|Pass|Fail):/i.test(String(raw || ""))
      ? line.split(/\s*,\s*/)
      : (line.length > 72 && line.includes(" | ") ? line.split(/\s*\|\s*/) : [line]);
    for (const part of parts) {
      const item = String(part || "").trim();
      if (item && !out.includes(item)) out.push(item);
    }
  }
  return k === "p3_catalyst" ? out.slice(0, 6) : out.slice(0, 4);
}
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
function shortVerdict(raw) {
  const text = String(raw || "").trim();
  if (!text) return "";
  const key = text.toUpperCase().replace(/[\s_]+/g, "-");
  if (key === "BUY-ELIGIBLE") return "Buy eligible";
  if (key === "NO-TRADE" || key === "AVOID/NO-TRADE" || key === "AVOID") return "Avoid";
  if (key === "WATCH") return "Watch";
  if (/unknown|unmeasured|unclassified/i.test(text)) return "";
  return humanize(text).replace(/\b\w/g, (ch) => ch.toUpperCase());
}
function zoneBarSafe(row) {
  if (!row || !row.stop || !row.buyLow) return "";
  return String(renderZoneBar(row) || "")
    .replace(/ZONE PENDING/g, "")
    .replace(/IN BUY ZONE/g, "Buy zone")
    .replace(/ABOVE BUY/g, "Above buy")
    .replace(/NEAR STOP/g, "Near stop")
    .replace(/BELOW STOP/g, "Below stop")
    .replace(/AT TRIM/g, "At trim")
    .replace(/title="Stop [^"]*"/g, row.stop ? `title="Stop ${pxText(row.stop)}"` : 'title=""')
    .replace(/title="Trim [^"]*"/g, row.trim ? `title="Trim ${pxText(row.trim)}"` : 'title=""')
    .replace(/<span>S [^<]*<\/span>/g, row.stop ? `<span>S ${pxText(row.stop)}</span>` : "")
    .replace(/<span>B [^<]*<\/span>/g, (row.buyLow || row.buyHigh) ? `<span>B ${pxText(row.buyLow)}${row.buyLow && row.buyHigh ? "-" : ""}${pxText(row.buyHigh)}</span>` : "")
    .replace(/<span>T [^<]*<\/span>/g, row.trim ? `<span>T ${pxText(row.trim)}</span>` : "");
}
function stopEntryText(row) {
  const v = stopVsEntry(row);
  if (v === null) return pctText(row?.pctToStop);
  return pctText(v) + " vs entry";
}
function stopTitle(row) {
  const v = stopVsEntry(row);
  if (v === null) return pctText(row?.pctToStop) ? "From last " + pctText(row.pctToStop) : "";
  return "Stop " + pxText(row.stop) + " " + pctText(v) + " vs entry " + pxText(row.buyLow);
}

function applyCandleLast(row, candles) {
  if (!row || !candles || !candles.length) return row;
  const last = px(candles[candles.length - 1].close);
  if (last) {
    row.last = last;
    row.lastDate = barDay(candles[candles.length - 1].time) || row.lastDate;
    row.zoneStatus = classifyZone(row);
    const pctTo = (target) => (row.last && Number.isFinite(target) ? ((target - row.last) / row.last) * 100 : null);
    row.pctToStop = pctTo(row.stop);
    row.pctToBuy = pctTo(row.buyLow);
    row.pctToTrim = pctTo(row.trim);
  }
  return row;
}

function queryTicker() {
  const qs = new URLSearchParams(window.location.search);
  const m = window.location.pathname.match(/^\/ticker\/([^\/?#]+)/i);
  const fromPath = m ? decodeURIComponent(m[1]) : "";
  const raw = (fromPath || qs.get("ticker") || qs.get("symbol") || "ETON").toUpperCase().replace(/[^A-Z0-9.-]/g, "");
  return raw || "ETON";
}

function writeTickerUrl(sym) {
  const url = new URL(window.location.href);
  url.searchParams.delete("symbol");
  if (/^\/ticker(\/|$)/i.test(url.pathname)) {
    url.searchParams.delete("ticker");
    history.replaceState({}, "", "/ticker/" + encodeURIComponent(sym) + (url.searchParams.toString() ? "?" + url.searchParams.toString() : ""));
    return;
  }
  url.searchParams.set("ticker", sym);
  history.replaceState({}, "", url.pathname + "?" + url.searchParams.toString());
}

function normalizeRow(sym, health, ready) {
  const seed = seedOf(sym);
  const buyLow = px(health?.entry_zone_low ?? health?.entry_zone?.low ?? ready?.starter_low ?? seed.starter_low);
  const buyHigh = px(health?.entry_zone_high ?? health?.entry_zone?.high ?? ready?.starter_high ?? seed.starter_high);
  const stop = px(health?.stop_price ?? ready?.stop_used ?? ready?.stop ?? seed.stop) ?? (buyLow ? buyLow * 0.88 : null);
  const adds = ready?.adds || seed.adds || [];
  const trim = px(health?.trim_target ?? health?.target_price) ?? (adds.length ? px(adds[adds.length - 1]) : (buyHigh ? buyHigh * 1.18 : null));
  const last = px(health?.last_close) ?? px(ready?.last_close) ?? px(seed.last_close);
  const nextDate = ready?.trim_before || ready?.earnings_approx || seed.trim_before || seed.earnings_approx || null;
  const row = {
    ticker: sym,
    name: seed.name || sym,
    tier: Number(ready?.catalyst_tier ?? seed.catalyst_tier ?? 2),
    sector: ready?.sector || seed.sector || "",
    last,
    lastDate: health?.last_bar_date || ready?.last_date || seed.last_date || SNAPSHOT.as_of,
    stop,
    buyLow,
    buyHigh,
    trim,
    adds,
    nextDate,
    calDays: health?.calendar_days_to_trim ?? daysUntil(nextDate),
    actionLabel: cleanCopy(ready?.action_label || seed.action_label),
    tags: ready?.tags || seed.tags || [],
    zoneStatus: "unmeasured",
    pillars: {},
    pillarStates: {},
  };
  const rawZone = health?.zone_status || ready?.zone_status;
  const zid = rawZone && typeof rawZone === "object" ? (rawZone.id || rawZone.label || "") : rawZone;
  const alias = { in_starter_zone: "in_buy_zone", between_starter_and_add: "above_buy_zone", at_or_above_add: "at_trim_target", unavailable: "unmeasured" };
  row.zoneStatus = alias[zid] || zid || classifyZone(row);
  if (row.zoneStatus === "unmeasured" || row.zoneStatus === "unavailable") row.zoneStatus = classifyZone(row);
  const pctTo = (target) => (row.last && Number.isFinite(target) ? ((target - row.last) / row.last) * 100 : null);
  row.pctToStop = health?.pct_to_stop ?? pctTo(row.stop);
  row.pctToBuy = health?.pct_to_buy_low ?? pctTo(row.buyLow);
  row.pctToTrim = health?.pct_to_trim_target ?? pctTo(row.trim);
  const brief = SNAPSHOT.briefs?.[sym] || null;
  const sec = SNAPSHOT.sec?.[sym] || null;
  applyBriefAndSec(row, brief, sec);
  return row;
}

function snapshotCandles(sym, tf) {
  const c = SNAPSHOT.charts?.[sym];
  if (!c || !c.length) return [];
  const spec = TF[tf] || TF["6M"];
  if (spec.interval === "weekly") return c;
  return spec.slice && c.length > spec.slice ? c.slice(-spec.slice) : c;
}

function setFresh(id) {
  const el = $(id);
  if (!el) return;
  el.hidden = true;
  el.textContent = "";
}

function renderPills() {
  $("benchPills").innerHTML = BENCH_TICKERS.map((t) => `<button class="ts-btn${t === state.ticker ? " active" : ""}" data-t="${t}">${t}</button>`).join("");
  $("benchPills").querySelectorAll(".ts-btn").forEach((b) => b.addEventListener("click", () => switchTicker(b.dataset.t)));
}

function renderHero() {
  const row = state.row;
  if (!row) return;
  const zm = zoneMeta(row.zoneStatus);
  $("heroSym").textContent = row.ticker;
  $("heroName").textContent = row.name || row.ticker;
  const actionShort = shortCatalystLabel(row.actionLabel || "");
  $("heroAction").textContent = actionShort;
  $("heroAction").title = cleanCopy(row.actionLabel || "");
  $("heroAction").hidden = !actionShort;
  $("heroTier").textContent = "T" + row.tier;
  $("heroTier").className = "tier-pill" + (row.tier === 1 ? " t1" : "");
  const zoneUnknown = !row.zoneStatus || row.zoneStatus === "unmeasured" || row.zoneStatus === "unavailable";
  $("heroZone").hidden = zoneUnknown;
  if (!zoneUnknown) {
    $("heroZone").textContent = shortZoneLabel(zm.label);
    $("heroZone").className = "zone-pill " + zm.cls;
  } else {
    $("heroZone").textContent = "";
  }
  $("heroSector").hidden = !row.sector;
  $("heroSector").textContent = row.sector || "";
  if (row.last) tickPrice($("heroPrice"), row.last);
  else $("heroPrice").textContent = "";
  $("heroPrice").classList.toggle("down", row.zoneStatus === "below_stop" || row.zoneStatus === "near_stop");
  $("heroDeltas").textContent = row.lastDate ? dateText(row.lastDate) : "";
  const levels = [];
  if (row.stop) levels.push(`<div class="lv" title="${escapeHtml(stopTitle(row))}"><span>STOP</span><strong style="color:var(--crimson)">${pxText(row.stop)}</strong><em>${escapeHtml(stopEntryText(row))}</em></div>`);
  if (row.buyLow || row.buyHigh) levels.push(`<div class="lv"><span>BUY</span><strong style="color:var(--emerald)">${pxText(row.buyLow)}${row.buyLow && row.buyHigh ? " - " : ""}${pxText(row.buyHigh)}</strong><em>${pctText(row.pctToBuy) ? pctText(row.pctToBuy) + " to low" : ""}</em></div>`);
  if (row.trim) levels.push(`<div class="lv"><span>TRIM</span><strong style="color:var(--amber)">${pxText(row.trim)}</strong><em>${pctText(row.pctToTrim)}</em></div>`);
  $("heroLevels").innerHTML = levels.join("");
  $("heroLevels").hidden = !levels.length;
  $("heroZoneBar").innerHTML = "";
  $("heroZoneBar").hidden = true;
}

// "INSTANT PASS" is a veto rule (for example heavy dilution), not a pillar pass. Say so.
function verdictText(row) {
  const label = String(row.briefVerdict || "");
  const code = String(row.briefVerdictCode || "");
  if (/instant[_ ]pass/i.test(label) || /INSTANT_PASS/i.test(code)) {
    const reasons = (row.instantPassReasons || []).map((r) => humanize(r));
    return "veto" + (reasons.length ? " (" + reasons.join(", ") + ")" : "");
  }
  if (/not all four/i.test(label) || /NOT_ALL_FOUR/i.test(code)) return "";
  if (/unknown|unmeasured|unclassified/i.test(label)) return "";
  return humanize(label);
}

function renderPillars() {
  const row = state.row;
  $("hubRadar").innerHTML = renderPillarRadar(row, window.innerWidth < 768 ? 168 : 200);
  const passed = PILLAR_KEYS.filter((k) => pillarInfo(row, k).state === "pass").length;
  row.passCount = passed;
  const verdict = verdictText(row);
  $("pillarScore").textContent = `${passed}/4` + (verdict ? " | " + verdict : "");

  $("hubPillarList").innerHTML = PILLAR_KEYS.map((k) => {
    const info = pillarInfo(row, k);
    const st = info.state || "unmeasured";
    const scored = info.score !== null && info.score !== undefined;
    const known = st === "pass" || st === "fail" || scored;
    const badge = scored ? `${info.score}/5` + (st === "pass" || st === "fail" ? " " + (st === "pass" ? "Pass" : "Fail") : "") : (st === "pass" ? "Pass" : st === "fail" ? "Fail" : "");
    const ev = evidenceItems(row, k).map((l) => "<li title=\"" + escapeHtml(l) + "\">" + escapeHtml(l) + "</li>").join("");
    return `<div class="info-card ${known ? st : ""}">
      <div class="info-head"><strong>${PILLAR_META[k].short} ${PILLAR_META[k].name}</strong>
        ${badge ? `<span class="zone-pill ${st === "pass" ? "zone-buy" : st === "fail" ? "zone-stop" : "zone-muted"}">${escapeHtml(badge)}</span>` : ""}
      </div>
      ${ev ? `<ul class="evidence-list">${ev}</ul>` : ""}
    </div>`;
  }).join("");
  $("hubPillarList").querySelectorAll(".evidence-src").forEach((el) => el.remove());
}

function destroyChart() {
  if (state.chart?.ro) state.chart.ro.disconnect();
  if (state.chart?.chart) state.chart.chart.remove();
  state.chart = null;
}

function drawChart(candles) {
  destroyChart();
  const el = $("hubChart");
  const h = window.innerWidth < 768 ? 280 : window.innerWidth < 1100 ? 320 : 440;
  if (!candles || !candles.length) {
    const bits = [];
    if (state.row?.stop) bits.push("Stop " + pxText(state.row.stop));
    if (state.row?.buyLow || state.row?.buyHigh) bits.push("Buy " + pxText(state.row.buyLow) + (state.row.buyLow && state.row.buyHigh ? "-" : "") + pxText(state.row.buyHigh));
    if (state.row?.trim) bits.push("Trim " + pxText(state.row.trim));
    el.innerHTML = bits.length ? `<div class="chart-fallback">${escapeHtml(bits.join(" | "))}</div>` : "";
    return;
  }
  state.chart = renderCandleChart(el, candles, state.row, {
    height: h,
    onCrosshair: (param, dd, vol) => {
      if (!dd) return;
      const t = param.time && typeof param.time === "object" ? param.time.year + "-" + String(param.time.month).padStart(2, "0") + "-" + String(param.time.day).padStart(2, "0") : (param.time ?? "");
      const v = vol && (vol.value ?? vol) ? (vol.value ?? "") : "";
      $("ohlcBar").textContent = `${t}  O ${pxText(dd.open)}  H ${pxText(dd.high)}  L ${pxText(dd.low)}  C ${pxText(dd.close)}${v !== "" ? "  V " + v : ""}`;
    },
  });
}

function insiderRows(payload) {
  const tx = payload?.transactions || payload?.data?.transactions || [];
  return Array.isArray(tx) ? tx : [];
}

function renderInsiders(payload, mode) {
  const tx = insiderRows(payload);
  const buys = tx.filter((x) => x.code === "P");
  const sells = tx.filter((x) => x.code === "S");
  const buyVal = buys.reduce((a, x) => a + (Number(x.value_usd) || 0), 0);
  const sellVal = sells.reduce((a, x) => a + (Number(x.value_usd) || 0), 0);
  const cluster = payload?.cluster_buy?.detected ?? payload?.cluster_buy;
  const compact = SNAPSHOT.sec?.[state.ticker]?.insiders;
  const buyN = tx.length ? buys.length : (compact?.buys ?? 0);
  const sellN = tx.length ? sells.length : (compact?.sells ?? 0);
  $("insSummary").innerHTML = `<span>Buys <strong>${buyN}</strong> ${tx.length ? moneyText(buyVal, 0) : ""}</span>
    <span>Sells <strong>${sellN}</strong> ${tx.length ? moneyText(sellVal, 0) : ""}</span>
    ${cluster ? '<span class="delta-new">Cluster buy</span>' : ""}`;
  if (!tx.length) {
    $("insBody").innerHTML = "";
    setFresh("insFresh");
    return;
  }
  $("insBody").innerHTML = tx.slice(0, 18).map((x) => {
    const side = x.code === "P" ? "side-buy" : x.code === "S" ? "side-sell" : "side-other";
    const label = x.code === "P" ? "Buy" : x.code === "S" ? "Sell" : humanize(x.code || "");
    return `<tr>
      <td class="mono">${escapeHtml(dateText(x.transaction_date || x.filing_date))}</td>
      <td>${escapeHtml(x.owner_name || "")}<span class="hero-action"> ${escapeHtml(x.officer_title || x.role || "")}</span></td>
      <td><span class="${side}">${escapeHtml(label)}</span></td>
      <td class="num mono">${x.shares != null ? Number(x.shares).toLocaleString() : ""}</td>
      <td class="num mono">${pxText(x.price)}</td>
      <td class="num mono">${moneyText(x.value_usd, 0)}</td>
    </tr>`;
  }).join("");
  setFresh("insFresh");
}

function svgFundChart(quarters) {
  const qs = (quarters || []).filter((q) => q.revenue != null).slice(-6);
  if (qs.length < 2) return "";
  const w = 420, h = 72, pad = 8;
  const revs = qs.map((q) => Number(q.revenue));
  const max = Math.max(...revs);
  const min = Math.min(...revs);
  const span = Math.max(1, max - min);
  const bw = (w - pad * 2) / qs.length - 6;
  const bars = qs.map((q, i) => {
    const bh = 12 + ((Number(q.revenue) - min) / span) * (h - 28);
    const x = pad + i * ((w - pad * 2) / qs.length);
    const y = h - 14 - bh;
    return `<rect x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${bw.toFixed(1)}" height="${bh.toFixed(1)}" rx="2" fill="rgba(16,185,129,0.55)"/>`;
  }).join("");
  const gm = qs.map((q, i) => {
    const v = Number(q.gross_margin);
    if (!Number.isFinite(v)) return null;
    const x = pad + i * ((w - pad * 2) / qs.length) + bw / 2;
    const y = h - 14 - Math.max(0, Math.min(1, v)) * (h - 28);
    return `${x.toFixed(1)},${y.toFixed(1)}`;
  }).filter(Boolean).join(" ");
  return `<svg viewBox="0 0 ${w} ${h}" width="100%" height="72" preserveAspectRatio="none">${bars}${gm ? `<polyline points="${gm}" fill="none" stroke="#38bdf8" stroke-width="1.6"/>` : ""}</svg>`;
}

function renderFund(fund, fiFund, mode) {
  const qs = (fund?.quarters || []).slice(-6);
  $("fundChart").innerHTML = svgFundChart(fund?.quarters || []);
  const inf = fund?.inflection || {};
  const infBits = [];
  if (inf.score != null) infBits.push(`<span>Inflection <strong>${inf.score}/${inf.max_score || 4}</strong></span>`);
  if (inf.revenue_growth_accelerating != null) infBits.push(`<span>Rev accel <strong>${inf.revenue_growth_accelerating ? "Yes" : "No"}</strong></span>`);
  if (inf.margins_turning_up != null) infBits.push(`<span>Margins up <strong>${inf.margins_turning_up ? "Yes" : "No"}</strong></span>`);
  if (fiFund?.cash_sti != null) infBits.push(`<span>Cash <strong>${moneyText(fiFund.cash_sti, 0)}</strong></span>`);
  if (fiFund?.debt_total != null) infBits.push(`<span>Debt <strong>${moneyText(fiFund.debt_total, 0)}</strong></span>`);
  $("fundInflect").innerHTML = infBits.join("");
  if (!qs.length) {
    $("fundBody").innerHTML = "";
    setFresh("fundFresh");
    return;
  }
  const cashDebt = (fiFund && (fiFund.cash_sti != null || fiFund.debt_total != null))
    ? `${moneyText(fiFund.cash_sti, 0)}${fiFund.cash_sti != null && fiFund.debt_total != null ? " / " : ""}${moneyText(fiFund.debt_total, 0)}`
    : "";
  $("fundBody").innerHTML = qs.map((q, i) => {
    const yoy = q.revenue_yoy != null ? pctText(Number(q.revenue_yoy) * 100) : "";
    const gm = q.gross_margin != null ? (Number(q.gross_margin) * 100).toFixed(1) + "%" : "";
    const opInc = q.operating_income != null ? q.operating_income : (q.revenue != null && q.operating_margin != null ? Number(q.revenue) * Number(q.operating_margin) : null);
    const hot = i === qs.length - 1 && inf.revenue_growth_accelerating;
    return `<tr${hot ? ' style="background:rgba(16,185,129,0.08)"' : ""}>
      <td class="mono">${escapeHtml(q.period_end || "")}</td>
      <td class="num mono">${moneyText(q.revenue)}</td>
      <td class="num mono">${yoy}</td>
      <td class="num mono">${gm}</td>
      <td class="num mono">${moneyText(opInc)}</td>
      <td class="num mono">${i === qs.length - 1 ? cashDebt : ""}</td>
    </tr>`;
  }).join("");
  setFresh("fundFresh");
}

function holderDelta(holder, changes) {
  const cik = holder.manager_cik;
  const name = holder.manager;
  const match = (arr) => (arr || []).find((x) => (cik && x.manager_cik === cik) || x.manager === name);
  if (match(changes?.new_holders)) return { tag: "New", cls: "delta-new", pct: null };
  if (match(changes?.exited_holders)) return { tag: "Exit", cls: "delta-exit", pct: null };
  const up = match(changes?.increased);
  if (up) return { tag: "Add", cls: "delta-add", pct: up.shares_change };
  const dn = match(changes?.decreased);
  if (dn) return { tag: "Trim", cls: "delta-trim", pct: dn.shares_change };
  return { tag: "Hold", cls: "", pct: 0 };
}

function renderInstitutions(payload, mode) {
  const holders = payload?.holders || [];
  const changes = payload?.changes || {};
  $("instSummary").innerHTML = payload
    ? `<span>Holders <strong>${payload.holder_count ?? holders.length}</strong></span>
       ${payload.shares != null ? `<span>Shares <strong>${Number(payload.shares).toLocaleString()}</strong></span>` : ""}
       <span>New <strong>${changes.new_count ?? 0}</strong> Add <strong>${changes.increased_count ?? 0}</strong> Trim <strong>${changes.decreased_count ?? 0}</strong> Exit <strong>${changes.exited_count ?? 0}</strong></span>
       ${payload.period ? `<span>Period <strong>${escapeHtml(payload.period)}</strong></span>` : ""}`
    : "";
  if (!holders.length) {
    $("instBody").innerHTML = "";
    setFresh("instFresh");
    return;
  }
  $("instBody").innerHTML = holders.slice(0, 12).map((h) => {
    const d = holderDelta(h, changes);
    return `<tr>
      <td>${escapeHtml(h.manager || "")}</td>
      <td class="num mono">${h.shares != null ? Number(h.shares).toLocaleString() : ""}</td>
      <td class="num mono">${moneyText(h.value_usd, 0)}</td>
      <td><span class="${d.cls}">${d.tag}</span></td>
      <td class="mono">${escapeHtml(h.period || payload.period || "")}</td>
    </tr>`;
  }).join("");
  setFresh("instFresh");
}

function renderProfile(profile, fi, candles, mode) {
  const name = profile?.name || fi?.company?.name || state.row.name || state.ticker;
  state.row.name = name;
  $("heroName").textContent = name;
  const sic = profile?.sic_description || state.row.sector;
  const desc = [name, sic, profile?.sic ? "SIC " + profile.sic : "", (profile?.exchanges || []).join("/")].filter(Boolean).join(" | ");
  $("profDesc").textContent = desc;
  const last = state.row.last;
  const shares = fi?.fundamentals?.shares_diluted || fi?.fundamentals?.shares_basic || state.sec.fundamentals?.latest?.shares_outstanding || state.sec.fundamentals?.quarters?.slice(-1)[0]?.shares_outstanding;
  const mcap = fi?.fundamentals?.market_cap || (last && shares ? last * shares : null);
  $("profStats").innerHTML = [
    ["MARKET CAP", moneyText(mcap)],
    ["SECTOR", profile?.sic_division || state.row.sector || ""],
    ["INDUSTRY", profile?.sic_description || ""],
    ["CIK", profile?.cik || fi?.company?.cik || ""],
    ["EXCHANGE", (profile?.exchanges || []).join(", ") || ""],
    ["SHARES OUT", shares != null ? Number(shares).toLocaleString() : ""],
  ].filter(([, v]) => v).map(([k, v]) => `<div><span>${k}</span><strong>${escapeHtml(String(v))}</strong></div>`).join("");
  const lows = (candles || []).map((c) => Number(c.low)).filter(Number.isFinite);
  const highs = (candles || []).map((c) => Number(c.high)).filter(Number.isFinite);
  if (lows.length && highs.length && last) {
    const lo = Math.min(...lows), hi = Math.max(...highs);
    const pct = Math.max(0, Math.min(100, ((last - lo) / Math.max(0.01, hi - lo)) * 100));
    $("range52").innerHTML = `<div class="range-lbl mono"><span>${pxText(lo)}</span><span>${pxText(last)}</span><span>${pxText(hi)}</span></div>
      <div class="range-track"><div class="range-dot" style="left:${pct}%"></div></div>`;
  } else {
    $("range52").innerHTML = "";
  }
  setFresh("profFresh");
}

function catalystItems() {
  const items = [];
  const row = state.row;
  if (row?.nextDate) {
    items.push({ ticker: row.ticker, title: cleanCopy(row.actionLabel), date: row.nextDate, days: row.calDays, tier: row.tier, current: true });
  }
  const earn = state.sec.earnings;
  if (earn?.next_earnings_date) {
    items.push({ ticker: "EPS", title: "Earnings" + (earn.next_earnings_status ? " " + humanize(earn.next_earnings_status) : ""), date: earn.next_earnings_date, days: daysUntil(earn.next_earnings_date), tier: 2 });
  }
  const hubCat = state.hub?.sections?.catalysts?.data?.items || [];
  for (const c of hubCat.slice(0, 8)) {
    items.push({ ticker: c.source || "CAT", title: cleanCopy(c.title), date: c.date, days: daysUntil(c.date), tier: c.tier });
  }
  return items;
}

function renderFilings(mode) {
  const cats = catalystItems();
  $("catTimeline").innerHTML = cats.length
    ? `<div class="timeline-rail">${cats.map((it) => {
      const chip = it.days === null || it.days === undefined ? "" : (it.days >= 0 ? "T-" + it.days + "d" : "T+" + Math.abs(it.days) + "d");
      return `<div class="tl-node ${it.tier === 1 ? "t1" : ""} ${it.current ? "current" : ""}">
        <div class="tl-top"><strong class="mono">${escapeHtml(it.ticker || "")}</strong><span class="tl-days">${escapeHtml(chip)}</span></div>
        <span class="tl-desc" title="${escapeHtml(cleanCopy(it.title || ""))}">${escapeHtml(shortCatalystLabel(it.title || ""))}</span>
        <span class="tl-date mono">${escapeHtml(it.date || "")}${it.tier ? " T" + it.tier : ""}</span>
      </div>`;
    }).join("")}</div>`
    : "";
  const rows = [];
  const timeline = state.fi?.timeline || [];
  for (const f of timeline.slice(0, 12)) {
    const ev = (f.events && f.events[0] && (f.events[0].summary || humanize(f.events[0].change_type))) || (f.items ? "Items " + f.items : f.form);
    rows.push({ date: f.filing_date, form: f.form, event: ev });
  }
  const hubFil = state.hub?.sections?.filing_intel?.data?.filings || [];
  for (const f of hubFil) {
    if (!rows.some((r) => r.date === f.filing_date && r.form === f.form)) rows.push({ date: f.filing_date, form: f.form, event: f.form + " filing" });
  }
  const hist = state.sec.earnings?.history || [];
  for (const h of hist.slice(-6).reverse()) {
    if (!rows.some((r) => r.date === h.date && r.form === (h.form || "8-K"))) rows.push({ date: h.date, form: h.form || "8-K", event: "Earnings " + (h.items || "2.02") });
  }
  rows.sort((a, b) => String(b.date || "").localeCompare(String(a.date || "")));
  if (!rows.length) {
    $("filBody").innerHTML = "";
    setFresh("filFresh");
    return;
  }
  $("filBody").innerHTML = rows.slice(0, 14).map((r) => {
    const full = cleanCopy(String(r.event || ""));
    const words = full.split(/\s+/).filter(Boolean);
    const short = words.length > 8 ? words.slice(0, 8).join(" ") : full;
    return `<tr><td class="mono">${escapeHtml(dateText(r.date))}</td><td class="mono">${escapeHtml(r.form || "")}</td><td title="${escapeHtml(full)}">${escapeHtml(short)}</td></tr>`;
  }).join("");
  setFresh("filFresh");
}

function renderJournal() {
  $("journalLink").href = "#discretionaryCallDetails";
  const rows = state.journal.filter((e) => String(e.ticker || e.symbol || "").toUpperCase() === state.ticker);
  if (!rows.length) {
    $("jnlBody").innerHTML = "";
    return;
  }
  $("jnlBody").innerHTML = rows.slice(0, 12).map((e) => {
    const resolved = e.resolved === true || e.outcome;
    const vs = e.excess_20d_vs_spy_pct ?? e.excess_return_20d;
    const vsTxt = vs == null ? "" : (Math.abs(Number(vs)) <= 1 && e.excess_20d_vs_spy_pct == null ? pctText(Number(vs) * 100) : pctText(vs));
    return `<tr>
      <td class="mono">${escapeHtml(dateText(e.date_logged || e.logged_at || e.event_date || e.note_date))}</td>
      <td class="mono">${escapeHtml(humanizeCatalystType(e.catalyst_type || e.entry_type || "") || (e.catalyst_tier || e.tier ? "T" + (e.catalyst_tier || e.tier) : "") || (!/unclassified/i.test(String(e.tier_label || "")) ? humanize(e.tier_label || "") : ""))}</td>
      <td class="cat-clamp" title="${escapeHtml(cleanCopy(String(e.catalyst_detail || e.catalyst || e.event || e.body || e.call || "")))}">${escapeHtml(cleanCopy(String(e.catalyst_detail || e.catalyst || e.event || e.body || e.call || "")))}</td>
      <td>${resolved ? "Done" : "Open"}</td>
      <td class="num mono">${vsTxt}</td>
    </tr>`;
  }).join("");
}

function paintSeed() {
  state.row = normalizeRow(state.ticker, null, null);
  state.brief = SNAPSHOT.briefs?.[state.ticker] || null;
  state.sec = {
    fundamentals: SNAPSHOT.sec?.[state.ticker]?.fundamentals || null,
    earnings: SNAPSHOT.sec?.[state.ticker]?.earnings || null,
    insiders: SNAPSHOT.sec?.[state.ticker]?.insiders || null,
    institutions: null,
    profile: null,
  };
  state.candles = snapshotCandles(state.ticker, state.tf);
  applyCandleLast(state.row, state.candles);
  renderPills();
  renderHero();
  renderPillars();
  drawChart(state.candles);
  renderInsiders(state.sec.insiders, "cached");
  renderFund(state.sec.fundamentals, null, "cached");
  renderInstitutions(null, "empty");
  renderProfile({ name: state.row.name, sic_description: state.row.sector }, null, state.candles, "cached");
  renderFilings("cached");
  renderJournal();
  setFresh("heroFresh");
  setSyncState("cached");
}

function chartUrl(sym, tf) {
  const spec = TF[tf] || TF["6M"];
  if (spec.interval === "weekly") return "/api/chart/" + encodeURIComponent(sym) + "?days=365&interval=weekly";
  return "/api/chart/" + encodeURIComponent(sym) + "?days=" + spec.days;
}

function markLive() {
  state.liveHits += 1;
  if (state.liveHits >= Math.max(1, Math.min(3, state.liveNeed))) {
    setSyncState("live");
    setFresh("heroFresh");
  }
}

async function hydrate(sym) {
  hydrateVerdictBanner(sym);
  loadTickerTimeline(sym);
  if (state.hydrateAbort) state.hydrateAbort.abort();
  state.hydrateAbort = new AbortController();
  const signal = state.hydrateAbort.signal;
  setSyncState("syncing");
  state.liveHits = 0;
  const renderVerdict = (v) => {
    const pill = $("verdictPill");
    const reason = $("verdictReason");
    const src = $("verdictSource");
    if (!pill || !reason) return;
    const code = String(v?.verdict || "WATCH").toUpperCase();
    pill.textContent = shortVerdict(code);
    pill.className = "ol-verdict-pill " + (code === "BUY-ELIGIBLE" ? "buy" : code === "NO-TRADE" ? "notrade" : "watch");
    reason.textContent = v?.reason || "";
    if (src) src.textContent = "";
  };

  const primaryJobs = [
    ["verdict", "/api/verdict/" + encodeURIComponent(sym)],
    ["chart", chartUrl(sym, state.tf)],
    ["brief", "/api/research-briefs/" + encodeURIComponent(sym)],
    ["ready", "/api/ready-bench"],
  ];
  const secondaryJobs = [
    ["hub", "/api/ticker-hub/" + encodeURIComponent(sym)],
    ["ins", "/api/data/insiders/" + encodeURIComponent(sym)],
    ["fund", "/api/data/fundamentals/" + encodeURIComponent(sym)],
    ["inst", "/api/data/institutions/" + encodeURIComponent(sym)],
    ["prof", "/api/data/profile/" + encodeURIComponent(sym)],
    ["fi", "/api/filing-intel/ticker/" + encodeURIComponent(sym)],
    ["earn", "/api/data/earnings/" + encodeURIComponent(sym)],
    ["health", "/api/bench-health?ticker=" + encodeURIComponent(sym)],
    ["jnl", "/api/catalyst-journal/entries?limit=80"],
    ["score", "/api/catalyst-scorecard"],
    ["book", "/api/book/journal/" + encodeURIComponent(sym)],
  ];
  const detailsEl = $("tickerDetailsWrap");
  const jobs = detailsEl && detailsEl.open ? [...primaryJobs, ...secondaryJobs] : primaryJobs;
  state.secondaryLoaded = Boolean(detailsEl && detailsEl.open);
  if (detailsEl && !detailsEl._lazyBound) {
    detailsEl._lazyBound = true;
    detailsEl.addEventListener("toggle", () => {
      if (detailsEl.open && !state.secondaryLoaded) {
        state.secondaryLoaded = true;
        hydrate(state.ticker);
      }
    });
  }
  state.liveNeed = jobs.length;
  const cachedChart = readApiCache(chartUrl(sym, state.tf));
  if (cachedChart?.data?.candles?.length && state.ticker === sym) {
    state.candles = cachedChart.data.candles;
    drawChart(state.candles);
  }

  await Promise.all(jobs.map(async ([key, url]) => {
    const res = await apiFetch(url, { timeoutMs: 12000, signal });
    if (signal.aborted || state.ticker !== sym) return;
    if (!res.ok || res.data == null) return;
    markLive();
    if (key === "verdict") {
      renderVerdict(res.data);
    } else if (key === "hub") {
      state.hub = res.data;
      const hubPx = res.data?.sections?.price_action?.data;
      if (px(hubPx?.last_close)) {
        state.row.last = px(hubPx.last_close);
        state.row.lastDate = hubPx.last_date || state.row.lastDate;
        state.row.zoneStatus = classifyZone(state.row);
        renderHero();
      }
      const hubIns = res.data?.sections?.insiders?.data;
      if (hubIns?.transactions?.length && !insiderRows(state.sec.insiders).length) renderInsiders(hubIns, "live");
      const hubInst = res.data?.sections?.institutions?.data;
      if (hubInst?.holders?.length && !(state.sec.institutions?.holders || []).length) renderInstitutions(hubInst, "live");
      const hubProf = res.data?.sections?.sic_profile?.data;
      if (hubProf?.name && !state.sec.profile?.name) {
        state.sec.profile = { ...(state.sec.profile || {}), ...hubProf };
        renderProfile(state.sec.profile, state.fi, state.candles, "live");
      }
      const hubJ = res.data?.sections?.journal?.data?.entries || [];
      if (hubJ.length) {
        state.journal = [...state.journal, ...hubJ];
        renderJournal();
      }
      renderFilings("live");
    } else if (key === "chart") {
      const candles = res.data.candles || res.data.bars || [];
      if (candles.length) {
        state.candles = candles;
        applyCandleLast(state.row, candles);
        drawChart(candles);
        renderHero();
        renderProfile(state.sec.profile, state.fi, candles, "live");
      }
    } else if (key === "brief" && res.data?.pillars) {
      state.brief = res.data;
      applyBriefAndSec(state.row, state.brief, { fundamentals: state.sec.fundamentals, earnings: state.sec.earnings });
      renderPillars();
    } else if (key === "ins") {
      state.sec.insiders = res.data;
      renderInsiders(res.data, "live");
    } else if (key === "fund") {
      state.sec.fundamentals = res.data;
      applyBriefAndSec(state.row, state.brief, { fundamentals: state.sec.fundamentals, earnings: state.sec.earnings });
      renderFund(res.data, state.fi?.fundamentals, "live");
      renderPillars();
      renderProfile(state.sec.profile, state.fi, state.candles, "live");
    } else if (key === "inst") {
      state.sec.institutions = res.data;
      renderInstitutions(res.data, "live");
    } else if (key === "prof") {
      state.sec.profile = res.data;
      if (res.data?.sic_description) state.row.sector = res.data.sic_description;
      renderProfile(res.data, state.fi, state.candles, "live");
      renderHero();
    } else if (key === "fi") {
      state.fi = res.data;
      renderFund(state.sec.fundamentals, res.data?.fundamentals, "live");
      renderProfile(state.sec.profile, res.data, state.candles, "live");
      renderFilings("live");
    } else if (key === "earn") {
      state.sec.earnings = res.data;
      applyBriefAndSec(state.row, state.brief, { fundamentals: state.sec.fundamentals, earnings: state.sec.earnings });
      renderPillars();
      renderFilings("live");
    } else if (key === "health") {
      const items = res.data.items || res.data.rows || [];
      const h = items.find((x) => String(x.ticker).toUpperCase() === sym) || (String(res.data.ticker || "").toUpperCase() === sym ? res.data : null);
      if (h) {
        state.row = normalizeRow(sym, h, null);
        applyBriefAndSec(state.row, state.brief, { fundamentals: state.sec.fundamentals, earnings: state.sec.earnings });
        if (state.sec.profile?.name) state.row.name = state.sec.profile.name;
        applyCandleLast(state.row, state.candles);
        renderHero();
        renderPillars();
        drawChart(state.candles);
      }
    } else if (key === "ready") {
      const rows = res.data.rows || res.data.bench || [];
      const r = rows.find((x) => String(x.ticker).toUpperCase() === sym);
      if (r) {
        const keepName = state.row.name;
        state.row = normalizeRow(sym, null, r);
        applyBriefAndSec(state.row, state.brief, { fundamentals: state.sec.fundamentals, earnings: state.sec.earnings });
        state.row.name = state.sec.profile?.name || keepName;
        applyCandleLast(state.row, state.candles);
        renderHero();
        renderPillars();
      }
    } else if (key === "jnl") {
      state.journal = [...(res.data.entries || []), ...state.journal];
      renderJournal();
    } else if (key === "score") {
      const extra = [...(res.data.entries || []), ...(res.data.calls || [])];
      state.journal = [...state.journal, ...extra];
      renderJournal();
    } else if (key === "book") {
      const notes = (res.data.notes || []).map((n) => ({ ...n, ticker: sym, catalyst: n.body, date_logged: n.note_date, entry_type: n.note_type }));
      if (res.data.thesis) notes.unshift({ ticker: sym, catalyst: res.data.thesis, date_logged: "", entry_type: "thesis" });
      state.journal = [...state.journal, ...notes];
      renderJournal();
    }
  }));

  if (signal.aborted || state.ticker !== sym) return;
  if (state.liveHits === 0) setSyncState("cached");
  else setSyncState("live");
}

let callFormApi = null;

function switchTicker(sym) {
  const next = String(sym || "").toUpperCase().replace(/[^A-Z0-9.-]/g, "");
  if (!next) return;
  state.ticker = next;
  if (callFormApi) callFormApi.setTicker(next);
  state.hub = null;
  state.fi = null;
  state.journal = [];
  writeTickerUrl(next);
  paintSeed();
  hydrate(next);
}

function stepTicker(dir) {
  const i = BENCH_TICKERS.indexOf(state.ticker);
  const idx = i < 0 ? 0 : (i + dir + BENCH_TICKERS.length) % BENCH_TICKERS.length;
  switchTicker(BENCH_TICKERS[idx]);
}

function boot() {
  state.ticker = queryTicker();
  mountHeader({
    activePage: "ticker",
    onTicker: (t) => switchTicker(t),
    extraActions: [
      { label: "Prev ticker", sub: "", run: () => stepTicker(-1) },
      { label: "Next ticker", sub: "", run: () => stepTicker(1) },
    ],
  });
  fitTickerNav();
  watchRegimeChrome();
  paintSeed();
  writeTickerUrl(state.ticker);
  loadTickerTimeline(state.ticker);

  $("prevTickerBtn").addEventListener("click", () => stepTicker(-1));
  $("nextTickerBtn").addEventListener("click", () => stepTicker(1));
  $("journalLink")?.addEventListener("click", () => {
    const details = $("discretionaryCallDetails");
    if (details) details.open = true;
  });
  const go = () => {
    const v = $("tickerSearch").value.trim().toUpperCase();
    if (v) switchTicker(v);
    $("tickerSearch").value = "";
  };
  $("tickerGoBtn").addEventListener("click", go);
  $("tickerSearch").addEventListener("keydown", (e) => { if (e.key === "Enter") go(); });
  $("tfGroup").querySelectorAll(".tf").forEach((b) => b.addEventListener("click", () => {
    $("tfGroup").querySelectorAll(".tf").forEach((x) => x.classList.remove("active"));
    b.classList.add("active");
    state.tf = b.dataset.tf;
    const sliced = snapshotCandles(state.ticker, state.tf);
    if (sliced.length) {
      state.candles = sliced;
      drawChart(sliced);
    }
    apiFetch(chartUrl(state.ticker, state.tf), { timeoutMs: 12000, signal: state.hydrateAbort?.signal }).then((res) => {
      if (res.ok && (res.data?.candles || []).length) {
        state.candles = res.data.candles;
        applyCandleLast(state.row, state.candles);
        drawChart(state.candles);
        renderHero();
        renderProfile(state.sec.profile, state.fi, state.candles, "live");
      }
    });
  }));
  window.addEventListener("keydown", (e) => {
    const tag = (e.target && e.target.tagName) || "";
    if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;
    if (e.key === "[") stepTicker(-1);
    if (e.key === "]") stepTicker(1);
  });
  hydrate(state.ticker);
  callFormApi = mountCallForm("discretionaryCallHost", { ticker: state.ticker, formId: "tickerCallForm" });
  $("discretionaryCallDetails")?.addEventListener("toggle", () => {
    const details = $("discretionaryCallDetails");
    if (details?.open && callFormApi) callFormApi.syncIfUntouched(state.ticker);
  });
  void mountScorecard("discretionaryScoreHost");
}

boot();


async function hydrateVerdictBanner(sym) {
  const pill = document.getElementById("vbVerdict");
  const regime = document.getElementById("vbRegime");
  const qs = document.getElementById("vbQuestions");
  const reason = document.getElementById("vbReason");
  if (!pill || !reason) return;
  pill.textContent = "";
  const res = await apiFetch(`/api/datalayer/verdict/${encodeURIComponent(sym)}`, { timeoutMs: 8000 });
  if (!res?.ok || !res.data) {
    pill.textContent = "";
    pill.className = "vb-pill mono";
    reason.textContent = "";
    return;
  }
  const v = res.data;
  const verdict = String(v.verdict || "AVOID/NO-TRADE").toUpperCase();
  pill.textContent = shortVerdict(verdict);
  pill.className = "vb-pill mono " + (verdict === "BUY-ELIGIBLE" ? "vb-pill-buy" : verdict === "WATCH" ? "vb-pill-watch" : "vb-pill-avoid");
  if (regime) {
    regime.textContent = v.iwm_regime ? "Regime: " + v.iwm_regime : "";
  }
  if (qs) {
    const items = [
      ["Q1 Flow", v.q1_capital_flow],
      ["Q2 Price", v.q2_price_action],
      ["Q3 Catalyst", v.q3_catalyst],
      ["Q4 Inflect", v.q4_business_inflect],
    ];
    qs.innerHTML = items.map(([lbl, st]) => {
      const s = String(st || "").toUpperCase();
      if (!s || s === "MISSING" || s === "UNKNOWN" || s === "UNMEASURED") return "";
      const cls = s === "PASS" ? "vb-q-pass" : s === "FAIL" ? "vb-q-fail" : "vb-q-miss";
      const shownSt = s === "PASS" ? "Pass" : s === "FAIL" ? "Fail" : humanize(s);
      return `<span class="vb-q ${cls}">${escapeHtml(lbl)}: ${escapeHtml(shownSt)}</span>`;
    }).join("");
  }
  const reasonLine = cleanCopy(v.reason_line || "");
  reason.textContent = isChromeLine(reasonLine) ? "" : reasonLine;
  if (reason.textContent) pill.title = reason.textContent;
}


function escTl(v) {
  return String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

function timelineNode(ev, sym) {
  const days = ev.days_until;
  const dayLabel = days === null || days === undefined ? "" : days < 0 ? "T+" + Math.abs(days) + "d" : days === 0 ? "Today" : "T-" + days + "d";
  const current = String(ev.ticker || "").toUpperCase() === sym ? " current" : "";
  const evText = cleanCopy(ev.event || "");
  const evShort = shortCatalystLabel(ev.event || "");
  return '<div class="tl-node cd-node' + current + '" data-t="' + escTl(ev.ticker) + '" title="' + escTl(evText) + '">' +
    '<div class="tl-top"><strong class="mono">' + escTl(ev.ticker) + '</strong><span class="tl-days">' + escTl(dayLabel) + '</span></div>' +
    '<span class="tl-desc">' + escTl(evShort) + '</span>' +
    '<span class="tl-date mono">' + escTl(ev.date || "") + (ev.tier ? " T" + escTl(ev.tier) : "") + '</span></div>';
}

async function loadTickerTimeline(sym) {
  const rail = document.getElementById("tickerTimelineRail");
  const meta = document.getElementById("tickerTimelineMeta");
  if (!rail) return;
  const [cd, journal] = await Promise.all([
    apiFetch("/api/catalyst-countdown", { timeoutMs: 12000 }),
    apiFetch("/api/catalyst-journal/entries?limit=80", { timeoutMs: 12000 }),
  ]);
  const events = cd?.ok && Array.isArray(cd.data?.events) ? cd.data.events.slice() : [];
  const entries = journal?.ok && Array.isArray(journal.data?.entries) ? journal.data.entries : [];
  for (const entry of entries) {
    const ticker = String(entry.ticker || "").toUpperCase();
    const date = entry.event_date || entry.catalyst_date || entry.date;
    const label = cleanCopy(entry.event || entry.title || entry.catalyst || entry.thesis) || humanizeCatalystType(entry.catalyst_type || entry.type || "");
    if (!ticker || !date || !label) continue;
    if (events.some((ev) => String(ev.ticker || "").toUpperCase() === ticker && ev.date === date)) continue;
    events.push({ ticker, date, event: label, tier: entry.tier, days_until: null });
  }
  if (!events.length) {
    for (const seed of BENCH_SEED) {
      const date = seed.trim_before || seed.earnings_approx;
      if (!date) continue;
      events.push({ ticker: seed.ticker, date, event: cleanCopy(seed.action_label), tier: seed.catalyst_tier, days_until: daysUntil(date) });
    }
  }
  const ordered = events.slice().sort((a, b) => String(a.date || "").localeCompare(String(b.date || "")));
  const own = ordered.filter((ev) => String(ev.ticker || "").toUpperCase() === sym);
  rail.innerHTML = ordered.map((ev) => timelineNode(ev, sym)).join("");
  if (meta) meta.textContent = "";
  const current = rail.querySelector(".tl-node.current");
  if (current && current.scrollIntoView) current.scrollIntoView({ inline: "nearest", block: "nearest" });
  rail.querySelectorAll(".tl-node").forEach((n) => n.addEventListener("click", () => {
    if (n.dataset.t) switchTicker(n.dataset.t);
  }));
}

function humanizeRegimeChrome() {
  const el = document.getElementById("regimeState");
  if (!el) return;
  const next = String(el.textContent || "").replace(/\bCASH\b/g, "Cash").replace(/\bOPEN\b/g, "Open").replace(/\bGATE\b/g, "Gate");
  if (next !== el.textContent) el.textContent = next;
}
function watchRegimeChrome() {
  humanizeRegimeChrome();
  const el = document.getElementById("regimeState");
  if (!el || el.dataset.humanized === "1") return;
  el.dataset.humanized = "1";
  new MutationObserver(humanizeRegimeChrome).observe(el, { childList: true, characterData: true, subtree: true });
}

function fitTickerNav() {
  const nav = document.querySelector(".cmd-bar .mode-tabs");
  if (!nav) return;
  nav.innerHTML = '<a class="mode-tab" href="/">Ready Bench <kbd>1</kbd></a><a class="mode-tab active" href="/ticker">Conviction <kbd>2</kbd></a>';
  const brand = document.querySelector(".cmd-bar .brand-text");
  if (brand) brand.innerHTML = 'OLD LOGAN <span class="brand-sep">//</span> <strong>TERMINAL PRO</strong> <span class="brand-sep">+</span> CONVICTION';
}
