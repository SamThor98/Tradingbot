/* Ideas workstation: merged capital-flow + four-pillar + bench + cluster buys. Read-only. */

import {
  mountHeader, apiFetch, setStreamStatus, showToast, setPaletteTickers, setPaletteActions,
  isPaletteOpen, renderZoneBar, renderPillarChips, renderPillarRadar, formatMoney, formatPct,
  formatDate, escapeHtml, daysUntil, PILLAR_KEYS, PILLAR_META,
} from "./kit.js";

const ASOF = "2026-12-31";
const SORT_KEYS = ["composite", "flowScore", "passCount", "last", "calDays", "ticker"];

function p4FromInflection(inf) {
  if (!inf || inf.score === null || inf.score === undefined) return { state: "unmeasured", score: null };
  const max = Number(inf.max_score) || 4;
  const raw = Number(inf.score);
  const score = Math.max(1, Math.min(5, Math.round((raw / max) * 5)));
  return { state: raw >= 3 ? "pass" : "fail", score };
}

function seedRow(base) {
  const p4 = p4FromInflection(base.inflection);
  const p3State = base.tier === 1 ? "pass" : "fail";
  const p3Score = base.tier === 1 ? 5 : 3;
  const pillarStates = {
    p1_flow: base.p1pass ? "pass" : "fail",
    p2_price: base.p2pass ? "pass" : "fail",
    p3_catalyst: p3State,
    p4_inflect: p4.state,
  };
  const pillarScores = { p1_flow: base.p1, p2_price: base.p2, p3_catalyst: p3Score, p4_inflect: p4.score };
  const passCount = PILLAR_KEYS.filter((k) => pillarStates[k] === "pass").length;
  const nextDate = base.trimBefore || base.earnings || null;
  const last = base.last;
  const buyLow = base.buyLow;
  const buyHigh = base.buyHigh;
  const stop = base.stop;
  const trim = base.trim;
  let zoneStatus = "unmeasured";
  if (Number.isFinite(last) && Number.isFinite(stop) && Number.isFinite(buyLow) && Number.isFinite(buyHigh)) {
    if (last <= stop) zoneStatus = "below_stop";
    else if (last <= stop * 1.04) zoneStatus = "near_stop";
    else if (last >= buyLow && last <= buyHigh) zoneStatus = "in_buy_zone";
    else if (Number.isFinite(trim) && last >= trim * 0.98) zoneStatus = "at_trim_target";
    else if (last > buyHigh) zoneStatus = "above_buy_zone";
  }
  const flowScore = ({ 5: 82, 4: 64, 3: 46, 2: 28, 1: 14 })[base.p1] ?? null;
  return {
    ticker: base.ticker,
    sector: base.sector,
    last,
    chg1d: base.chg1d ?? null,
    tier: base.tier,
    benchMember: true,
    buyLow, buyHigh, stop, trim, zoneStatus,
    stage2: Boolean(base.stage2),
    rsRank: base.rs,
    ud20: base.ud20,
    ud50: base.ud50,
    absorbed: base.absorbed,
    lastLevel: base.lastLevel,
    flowScore,
    pillar1: base.p1,
    pillarStates,
    pillarScores,
    passCount,
    nextDate,
    calDays: daysUntil(nextDate, ASOF),
    actionLabel: cleanCopy(base.action),
    cluster: Boolean(base.cluster),
    clusterNote: base.clusterNote || "",
    sources: { flow: true, pillars: true, bench: true, cluster: Boolean(base.cluster) },
    composite: 0,
  };
}

const BENCH_SEED = [
  seedRow({ ticker: "ETON", last: 62.43, tier: 1, sector: "Biotech / Pharma", buyLow: 59.30, buyHigh: 62.50, stop: 44.50, trim: 75.37, p1: 4, p1pass: true, p2: 3, p2pass: false, stage2: false, rs: -2.647, ud20: 1.3649, ud50: 1.191, absorbed: 7, lastLevel: { level: 53.98, date: "2026-11-06", ease: "held" }, trimBefore: "2027-03-19", action: "Libervant PDUFA Mar 23 & Mar 29, 2027 - trim by Mar 19", inflection: { score: 4, max_score: 4 } }),
  seedRow({ ticker: "KLIC", last: 54.6, tier: 2, sector: "Semiconductors", buyLow: 52.99, buyHigh: 55.15, stop: 49.30, trim: 66.19, p1: 2, p1pass: false, p2: 1, p2pass: false, stage2: false, rs: -13.8082, ud20: 0.6847, ud50: 0.9667, absorbed: 2, lastLevel: { level: 86.54, date: "2026-09-22", ease: "held" }, earnings: "2027-02-03", action: "Earnings ~Feb 3 (est.)", inflection: { score: 3, max_score: 4 } }),
  seedRow({ ticker: "USLM", last: 101.37, tier: 2, sector: "Materials", buyLow: 96.27, buyHigh: 100.34, stop: 90.50, trim: 117.97, p1: 4, p1pass: true, p2: 1, p2pass: false, stage2: false, rs: -5.842, ud20: 1.712, ud50: 1.3538, absorbed: 4, lastLevel: { level: 114.49, date: "2026-11-02", ease: "held" }, trimBefore: "2027-02-03", action: "Trim before ~Feb 3 (est.)", inflection: { score: 3, max_score: 4 } }),
  seedRow({ ticker: "NTCT", last: 41.56, tier: 2, sector: "Tech / Networking", buyLow: 34.40, buyHigh: 35.90, stop: 30.27, trim: 40.88, p1: 5, p1pass: true, p2: 4, p2pass: true, stage2: false, rs: 24.2359, ud20: 4.349, ud50: 1.7204, absorbed: 4, lastLevel: { level: 38.98, date: "2026-12-18", ease: "eaten with ease" }, earnings: "2027-02-04", action: "Earnings ~Feb 4 (est.)", inflection: { score: 3, max_score: 4 } }),
  seedRow({ ticker: "QNST", last: 20.27, tier: 2, sector: "Digital Media", buyLow: 18.70, buyHigh: 19.70, stop: 16.50, trim: 22.64, p1: 4, p1pass: true, p2: 5, p2pass: true, stage2: true, rs: 7.7094, ud20: 2.0066, ud50: 1.7589, absorbed: 5, lastLevel: { level: 19.44, date: "2026-12-08", ease: "held" }, earnings: "2027-02-05", action: "Fiscal Q2 earnings ~early Feb (est.) - pre-earnings trim", inflection: { score: 2, max_score: 4 } }),
  seedRow({ ticker: "PEGA", last: 28.39, tier: 2, sector: "Enterprise AI / SaaS", buyLow: 26.55, buyHigh: 27.28, stop: 24.95, trim: 31.17, p1: 2, p1pass: false, p2: 1, p2pass: false, stage2: false, rs: -4.0894, ud20: 0.7464, ud50: 0.8582, absorbed: 1, lastLevel: { level: 33.2, date: "2026-09-01", ease: "held" }, trimBefore: "2027-02-09", action: "Trim before ~Feb 9 (est.)", inflection: { score: 2, max_score: 4 } }),
  seedRow({ ticker: "PLAB", last: 19.68, tier: 2, sector: "Semiconductors", buyLow: 18.48, buyHigh: 19.60, stop: 16.26, trim: 25.38, p1: 3, p1pass: false, p2: 1, p2pass: false, stage2: false, rs: -28.4621, ud20: 1.1439, ud50: 1.1686, absorbed: 1, lastLevel: { level: 43.63, date: "2026-04-09", ease: "eaten with ease" }, trimBefore: "2027-02-24", action: "Trim before ~Feb 24 (est.)", inflection: { score: 1, max_score: 4 } }),
  seedRow({ ticker: "DCTH", last: 18.97, tier: 2, sector: "MedTech / Oncology", buyLow: 18.60, buyHigh: 19.20, stop: 16.40, trim: 22.51, p1: 4, p1pass: true, p2: 3, p2pass: false, stage2: false, rs: -4.2035, ud20: 1.3531, ud50: 1.251, absorbed: 6, lastLevel: { level: 16.51, date: "2026-11-09", ease: "held" }, earnings: "2027-02-25", action: "Q4 earnings ~late Feb (est.) - pre-earnings trim", cluster: true, clusterNote: "Cluster buy | 2 insiders | 2026-03-02 to 2026-04-01", inflection: { score: 3, max_score: 4 } }),
  seedRow({ ticker: "VCEL", last: 62.51, tier: 2, sector: "Biotech / RegenMed", buyLow: 59.10, buyHigh: 61.00, stop: 52.00, trim: 64.50, p1: 3, p1pass: false, p2: 5, p2pass: true, stage2: true, rs: 4.5826, ud20: 1.1561, ud50: 2.111, absorbed: 8, lastLevel: { level: 59.75, date: "2026-11-24", ease: "held" }, earnings: "2027-02-25", action: "Q4 earnings ~late Feb (est.) - pre-earnings trim", inflection: { score: 4, max_score: 4 } }),
  seedRow({ ticker: "STAA", last: 24.17, tier: 2, sector: "MedTech", buyLow: 23.26, buyHigh: 23.93, stop: 22.10, trim: 29.57, p1: 3, p1pass: false, p2: 2, p2pass: false, stage2: false, rs: 2.7467, ud20: 1.068, ud50: 0.8776, absorbed: 2, lastLevel: { level: 22.97, date: "2026-11-04", ease: "held" }, earnings: "2027-03-02", action: "Earnings ~Mar 2 (est.)", inflection: { score: 1, max_score: 4 } }),
];

const CLUSTER_SEED = [
  { ticker: "CRTO", insider_count: 2, window_start: "2025-11-03", window_end: "2025-12-03", value_usd: 259572.52, as_of: "2026-12-30" },
  { ticker: "USAR", insider_count: 2, window_start: "2026-12-16", window_end: "2027-01-15", value_usd: 2818000.0, as_of: "2026-12-17" },
  { ticker: "LFTO", insider_count: 2, window_start: "2026-06-05", window_end: "2026-07-05", value_usd: 59999962.0, as_of: "2026-12-29" },
  { ticker: "DCTH", insider_count: 2, window_start: "2026-03-02", window_end: "2026-04-01", value_usd: 150327.76, as_of: "2026-11-13" },
];

function n(v) {
  if (v === null || v === undefined || v === "") return null;
  const x = Number(v);
  return Number.isFinite(x) ? x : null;
}

function shown(txt) {
  const s = String(txt ?? "");
  return !s || s === "-" || s === "\u2014" ? "" : s;
}
function moneyText(v) {
  return shown(formatMoney(v));
}
function pctText(v) {
  return shown(formatPct(v));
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
    .replace(/\b(?:display only|paper only)\b/gi, "")
    .replace(/\s+/g, " ")
    .trim();
}
function compactCatalyst(s) {
  let text = cleanCopy(s).replace(/\bunclassified(?: catalyst)?\b/gi, "").replace(/\s*;\s*;/g, ";").replace(/^[;\s·]+|[;\s·]+$/g, "");
  if (!text) return { text: "", tags: [] };
  const screener = /\d\s*\/\s*4 pillars/i.test(text) || /instant[- ]pass/i.test(text) || /^T[1-4]\b/.test(text);
  if (screener) {
    const tags = [];
    const tier = text.match(/\bT[1-4](?:\s+[A-Za-z][A-Za-z0-9/-]*){0,2}/);
    if (tier && !/unclassified/i.test(tier[0])) tags.push(tier[0].replace(/\s+/g, " ").trim());
    if (/instant[- ]pass/i.test(text)) tags.push("Instant pass");
    return { text: tags.join(" · "), tags };
  }
  return { text: text.replace(/instant-pass/gi, "Instant pass"), tags: [] };
}
function catalystHtml(row) {
  const packed = compactCatalyst(row.actionLabel || "");
  if (packed.tags.length) {
    return packed.tags.map((tag) => `<span class="idea-tag">${escapeHtml(tag)}</span>`).join("");
  }
  if (!packed.text) return "";
  return `<span class="cat-txt" title="${escapeHtml(packed.text)}">${escapeHtml(packed.text)}</span>`;
}
function zoneBarSafe(row) {
  if (!row) return "";
  if (row.stop && row.buyLow && row.zoneStatus && row.zoneStatus !== "unmeasured") {
    return String(renderZoneBar(row) || "")
      .replace(/ZONE PENDING/g, "")
      .replace(/STAGE\s*[-\u2014]/g, "")
      .replace(/IN BUY ZONE/g, "Buy zone")
      .replace(/ABOVE BUY/g, "Above buy")
      .replace(/NEAR STOP/g, "Near stop")
      .replace(/BELOW STOP/g, "Below stop")
      .replace(/AT TRIM/g, "At trim")
      .replace(/STAGE 2/g, "Stage 2")
      .replace(/<span>S [^<]*<\/span>/g, row.stop ? `<span>S ${moneyText(row.stop)}</span>` : "")
      .replace(/<span>B [^<]*<\/span>/g, (row.buyLow || row.buyHigh) ? `<span>B ${moneyText(row.buyLow)}${row.buyLow && row.buyHigh ? "-" : ""}${moneyText(row.buyHigh)}</span>` : "")
      .replace(/<span>T [^<]*<\/span>/g, row.trim ? `<span>T ${moneyText(row.trim)}</span>` : "")
      .replace(/RS\s*[-\u2014]/g, "");
  }
  const bits = [];
  if (row.stage2) bits.push('<span class="zone-pill zone-buy">Stage 2</span>');
  if (n(row.rsRank) !== null) bits.push("<span>RS " + pctText(row.rsRank) + "</span>");
  return bits.length ? `<div class="zone-cell"><div class="zone-meta-row mono">${bits.join("")}</div></div>` : "";
}
function modeFromQuery() {
  const qs = new URLSearchParams(window.location.search);
  const raw = String(qs.get("mode") || qs.get("tab") || qs.get("view") || "").trim().toLowerCase().replace(/[_+\s]+/g, "-");
  const alias = {
    all: "all", merged: "all", "all-ideas": "all", "all-ideas-merged": "all",
    flow: "flow", "capital-flow": "flow", "capital-flow-scanner": "flow", scanner: "flow",
    pillars: "pillars", "four-pillar": "pillars", "four-pillar-screener": "pillars", screener: "pillars",
    clusters: "clusters", cluster: "clusters",
  };
  return alias[raw] || "all";
}
function clusterNoteOf(c) {
  const bits = ["Cluster buy"];
  if (c.insider_count != null && c.insider_count !== "") bits.push(c.insider_count + " insiders");
  return bits.join(" · ");
}

function compositeOf(row) {
  const flow = n(row.flowScore);
  const pass = n(row.passCount) ?? 0;
  if (flow !== null) return Math.round(0.55 * flow + 0.45 * (pass / 4) * 100);
  const scores = PILLAR_KEYS.map((k) => n(row.pillarScores?.[k])).filter((v) => v !== null);
  if (scores.length) return Math.round((scores.reduce((a, b) => a + b, 0) / scores.length / 5) * 100);
  return Math.round((pass / 4) * 100);
}

function zoneRank(row) {
  const order = { in_buy_zone: 0, near_stop: 1, above_buy_zone: 2, at_trim_target: 3, below_stop: 4, unmeasured: 5 };
  return order[row.zoneStatus] ?? 5;
}

function p1Pass(row) {
  if (row.pillarStates?.p1_flow === "pass") return true;
  if (n(row.pillar1) !== null && row.pillar1 >= 4) return true;
  return false;
}

function normalizeStates(raw) {
  const out = { p1_flow: "unmeasured", p2_price: "unmeasured", p3_catalyst: "unmeasured", p4_inflect: "unmeasured" };
  if (!raw || typeof raw !== "object") return out;
  const map = { p4_quality: "p4_inflect", p4_inflect: "p4_inflect", p1_flow: "p1_flow", p2_price: "p2_price", p3_catalyst: "p3_catalyst" };
  for (const [k, v] of Object.entries(raw)) {
    const key = map[k];
    if (!key) continue;
    out[key] = typeof v === "object" && v ? String(v.state || "unmeasured") : String(v || "unmeasured");
  }
  return out;
}

function overlayNum(current, incoming) {
  const v = n(incoming);
  return v !== null ? v : current;
}

function overlayStates(current, incoming) {
  const next = { ...(current || {}) };
  const live = normalizeStates(incoming);
  for (const k of PILLAR_KEYS) {
    if (live[k] && live[k] !== "unmeasured") next[k] = live[k];
    else if (!next[k]) next[k] = "unmeasured";
  }
  return next;
}

function overlayZone(current, incoming) {
  const zid = incoming && typeof incoming === "object" ? (incoming.id || incoming.label) : incoming;
  if (!zid || zid === "unmeasured") return current || "unmeasured";
  return String(zid);
}

function emptyIdea(ticker) {
  return {
    ticker,
    sector: "",
    last: null,
    chg1d: null,
    tier: null,
    benchMember: false,
    buyLow: null, buyHigh: null, stop: null, trim: null,
    zoneStatus: "unmeasured",
    stage2: false,
    rsRank: null,
    ud20: null, ud50: null, absorbed: null, lastLevel: null,
    flowScore: null, pillar1: null,
    pillarStates: { p1_flow: "unmeasured", p2_price: "unmeasured", p3_catalyst: "unmeasured", p4_inflect: "unmeasured" },
    pillarScores: {},
    passCount: 0,
    nextDate: null, calDays: null, actionLabel: "",
    cluster: false, clusterNote: "",
    sources: { flow: false, pillars: false, bench: false, cluster: false },
    composite: 0,
  };
}

function applyComposite(row) {
  row.passCount = PILLAR_KEYS.filter((k) => row.pillarStates?.[k] === "pass").length;
  row.composite = compositeOf(row);
  row.zoneRank = zoneRank(row);
  return row;
}

function mergeMaps(seedRows, live) {
  const map = new Map();
  for (const r of seedRows) map.set(r.ticker, applyComposite({ ...r, sources: { ...r.sources } }));

  const flowRows = live.flow?.rows || [];
  for (const fr of flowRows) {
    const t = String(fr.ticker || "").toUpperCase();
    if (!t) continue;
    const row = map.get(t) || emptyIdea(t);
    row.last = overlayNum(row.last, fr.last_close);
    row.chg1d = n(fr.change_pct) ?? row.chg1d;
    if (!row.sector && fr.sector) row.sector = String(fr.sector);
    if (fr.stage2 === true) row.stage2 = true;
    row.rsRank = n(fr.rs_rank) ?? n(fr.vs_spy_20) ?? row.rsRank;
    row.lastLevel = n(fr.top_absorbed_level) ?? row.lastLevel;
    row.ud20 = n(fr.up_down_vol_ratio_20d) ?? row.ud20;
    row.ud50 = n(fr.up_down_vol_ratio_50d) ?? row.ud50;
    row.absorbed = n(fr.absorbed_levels_count) ?? row.absorbed;
    row.flowScore = n(fr.flow_score) ?? row.flowScore;
    row.pillar1 = n(fr.pillar1_score) ?? row.pillar1;
    if (row.pillar1 !== null) row.pillarStates.p1_flow = row.pillar1 >= 4 ? "pass" : "fail";
    if (row.pillar1 !== null) row.pillarScores.p1_flow = row.pillar1;
    row.sources.flow = true;
    map.set(t, applyComposite(row));
  }

  const pRows = live.pillars?.rows || live.pillars?.candidates || [];
  for (const pr of pRows) {
    const t = String(pr.ticker || "").toUpperCase();
    if (!t) continue;
    const row = map.get(t) || emptyIdea(t);
    row.pillarStates = overlayStates(row.pillarStates, pr.pillar_states);
    row.passCount = n(pr.pillars_passed) ?? row.passCount;
    row.tier = pr.catalyst_tier ?? row.tier;
    row.benchMember = Boolean(pr.bench_member) || row.benchMember;
    row.flowScore = n(pr.flow_score) ?? n(pr.flow_composite_score) ?? row.flowScore;
    row.ud20 = n(pr.up_down_volume_ratio) ?? row.ud20;
    if (pr.summary) row.actionLabel = row.actionLabel || cleanCopy(pr.summary);
    row.sources.pillars = true;
    map.set(t, applyComposite(row));
  }

  const health = live.bench?.items || live.bench?.rows || [];
  for (const hr of health) {
    const t = String(hr.ticker || "").toUpperCase();
    if (!t) continue;
    const row = map.get(t) || emptyIdea(t);
    row.last = overlayNum(row.last, hr.last_close);
    row.stop = overlayNum(row.stop, hr.stop_price);
    row.buyLow = overlayNum(row.buyLow, hr.entry_zone_low ?? hr.entry_zone?.low);
    row.buyHigh = overlayNum(row.buyHigh, hr.entry_zone_high ?? hr.entry_zone?.high);
    row.trim = overlayNum(row.trim, hr.trim_target ?? hr.target_price);
    row.zoneStatus = overlayZone(row.zoneStatus, hr.zone_status);
    if ((!row.zoneStatus || row.zoneStatus === "unmeasured") && n(row.last) !== null && n(row.stop) !== null && n(row.buyLow) !== null && n(row.buyHigh) !== null) {
      if (row.last <= row.stop) row.zoneStatus = "below_stop";
      else if (row.last <= row.stop * 1.04) row.zoneStatus = "near_stop";
      else if (row.last >= row.buyLow && row.last <= row.buyHigh) row.zoneStatus = "in_buy_zone";
      else if (n(row.trim) !== null && row.last >= row.trim * 0.98) row.zoneStatus = "at_trim_target";
      else if (row.last > row.buyHigh) row.zoneStatus = "above_buy_zone";
    }
    if (hr.pillar_states) row.pillarStates = overlayStates(row.pillarStates, hr.pillar_states);
    row.calDays = hr.calendar_days_to_trim ?? row.calDays;
    row.nextDate = hr.countdown_date || hr.trim_date || hr.earnings_date || row.nextDate;
    row.benchMember = true;
    row.sources.bench = true;
    map.set(t, applyComposite(row));
  }

  const clusters = live.clusters?.items || [];
  for (const c of clusters) {
    const t = String(c.symbol || c.ticker || "").toUpperCase();
    if (!t) continue;
    const row = map.get(t) || emptyIdea(t);
    row.cluster = true;
    row.clusterNote = clusterNoteOf(c);
    row.sources.cluster = true;
    if (!row.actionLabel) row.actionLabel = row.clusterNote;
    map.set(t, applyComposite(row));
  }

  const scr = live.screener?.rows || [];
  for (const sr of scr) {
    const t = String(sr.ticker || "").toUpperCase();
    if (!t || !map.has(t)) continue;
    const row = map.get(t);
    if (row.last === null && n(sr.close) !== null) row.last = n(sr.close);
    if (row.rsRank === null && n(sr.vs_spy_20) !== null) row.rsRank = n(sr.vs_spy_20);
    if (sr.stage2 === true || sr.stage_2 === true) row.stage2 = true;
    map.set(t, applyComposite(row));
  }

  return [...map.values()];
}

function seedUniverse() {
  const rows = mergeMaps(BENCH_SEED, { clusters: { items: CLUSTER_SEED } });
  return rows;
}

const state = {
  mode: modeFromQuery(),
  filter: "all",
  query: "",
  sortKey: "composite",
  sortAsc: false,
  selectedIdx: 0,
  rows: seedUniverse(),
  live: { flow: null, pillars: null, bench: null, clusters: { items: CLUSTER_SEED }, screener: null },
  universe: 1469,
  universeAsOf: "2026-12-29",
  clusterCount: CLUSTER_SEED.length,
};

const $ = (id) => document.getElementById(id);

function visibleRows() {
  let list = [...state.rows];
  if (state.mode === "flow") list = list.filter((r) => r.sources.flow);
  else if (state.mode === "pillars") list = list.filter((r) => r.sources.pillars);
  else if (state.mode === "clusters") list = list.filter((r) => r.cluster);
  if (state.filter === "pass34") list = list.filter((r) => r.passCount >= 3);
  else if (state.filter === "highflow") list = list.filter((r) => n(r.ud20) !== null && r.ud20 >= 1.3);
  else if (state.filter === "stage2") list = list.filter((r) => r.stage2);
  else if (state.filter === "bench") list = list.filter((r) => r.benchMember);
  else if (state.filter === "tier1") list = list.filter((r) => Number(r.tier) === 1);
  const q = state.query.trim().toLowerCase();
  if (q) list = list.filter((r) => (r.ticker + " " + (r.sector || "")).toLowerCase().includes(q));
  const key = state.sortKey;
  list.sort((a, b) => {
    const av = a[key] ?? (typeof a[key] === "string" ? "" : -9999);
    const bv = b[key] ?? (typeof b[key] === "string" ? "" : -9999);
    const cmp = typeof av === "string" ? String(av).localeCompare(String(bv)) : av - bv;
    return state.sortAsc ? cmp : -cmp;
  });
  return list;
}

function renderKpis() {
  $("kpiUniv").textContent = String(state.universe);
  $("kpiUnivSub").textContent = "";
  $("kpiFlow").textContent = String(state.rows.filter(p1Pass).length);
  $("kpiPillar").textContent = String(state.rows.filter((r) => r.passCount >= 3).length);
  const buy = state.rows.filter((r) => r.zoneStatus === "in_buy_zone" || r.zoneStatus === "in_starter_zone").length;
  const bench = state.rows.filter((r) => r.benchMember).length;
  $("kpiBench").textContent = String(buy || bench);
  $("kpiBenchSub").textContent = buy ? (buy + " buy | " + bench + " bench") : (bench ? bench + " bench" : "");
  $("kpiCluster").textContent = String(state.clusterCount);
}

function flowCell(r) {
  const score = n(r.flowScore);
  const ud20 = n(r.ud20);
  const width = score !== null ? Math.max(4, Math.min(100, score)) : (ud20 !== null ? Math.max(4, Math.min(100, ud20 * 40)) : 8);
  const ud = ud20 !== null ? ud20.toFixed(2) + "x" : "";
  const badge = r.absorbed ? `<span class="lvl-badge">${r.absorbed}</span>` : "";
  return `<div class="flow-cell">
    <div class="flow-bar"><span style="width:${width}%"></span></div>
    <div class="flow-meta mono"><span class="flow-score">${score !== null ? score.toFixed(0) : ""}</span><span>${ud}</span>${badge}</div>
  </div>`;
}

function scoreClass(v) {
  if (v >= 70) return "";
  if (v >= 45) return "mid";
  return "low";
}

function sortMark(key) {
  if (state.sortKey !== key) return "";
  return `<span class="sort-ind">${state.sortAsc ? "^" : "v"}</span>`;
}

const PAGE_SIZE = 25;
function renderTable() {
  const rows = visibleRows();
  if (state.selectedIdx >= rows.length) state.selectedIdx = Math.max(0, rows.length - 1);
  document.querySelectorAll("#ideasTable th[data-sort]").forEach((th) => {
    const key = th.dataset.sort;
    const labels = { ticker: "TICKER", last: "LAST", flowScore: "FLOW", zoneRank: "ZONE", passCount: "PILLARS", composite: "SCORE", calDays: "CATALYST" };
    th.innerHTML = (labels[key] || key) + sortMark(key);
  });
  const tbody = $("ideasTbody");
  if (!rows.length) {
    tbody.innerHTML = "";
  } else {
    const pageRows = rows.slice(0, PAGE_SIZE);
  tbody.innerHTML = pageRows.map((r, i) => {
      const chg = n(r.chg1d);
      const chgHtml = chg === null ? "" : `<span class="sector-sub ${chg >= 0 ? "chg-up" : "chg-dn"}">${formatPct(chg)}</span>`;
      const daysTxt = r.calDays !== null && r.calDays !== undefined ? `${r.calDays}d` : "";
      return `<tr class="${i === state.selectedIdx ? "selected" : ""}" data-idx="${i}" data-ticker="${escapeHtml(r.ticker)}">
        <td>
          <div class="sym-cell">
            <span class="sym-name mono">${escapeHtml(r.ticker)}</span>
            ${r.tier ? `<span class="tier-badge ${r.tier === 1 ? "t1" : ""}">T${r.tier}</span>` : ""}
            ${r.benchMember ? `<span class="bench-badge">Bench</span>` : ""}
          </div>
          <span class="sector-sub">${escapeHtml(r.sector || "")}</span>
        </td>
        <td class="num mono"><strong>${moneyText(r.last)}</strong>${chgHtml}</td>
        <td>${flowCell(r)}</td>
        <td>${zoneBarSafe(r)}</td>
        <td>${renderPillarChips(r)}</td>
        <td class="num"><span class="score-pill ${scoreClass(r.composite)}">${r.composite}</span></td>
        <td class="cat-cell">
          <span class="cat-days ${r.calDays !== null && r.calDays <= 35 ? "soon" : ""}">${daysTxt}</span>
          <div class="cat-tags">${catalystHtml(r)}</div>
        </td>
        <td class="num"><a class="btn-ghost" href="/ticker/${encodeURIComponent(r.ticker)}">Open</a></td>
      </tr>`;
    }).join("");
  }

  tbody.querySelectorAll("tr[data-idx]").forEach((tr) => {
    tr.addEventListener("click", (e) => {
      if (e.target.closest("a")) return;
      state.selectedIdx = Number(tr.dataset.idx);
      renderTable();
    });
  });

  renderCards(rows);
  renderPreview(rows[state.selectedIdx] || rows[0] || null);
  setPaletteTickers(state.rows);
}

function renderCards(rows) {
  const host = $("ideaCards");
  host.innerHTML = rows.slice(0, PAGE_SIZE).map((r, i) => `
    <article class="idea-card ${i === state.selectedIdx ? "selected" : ""}" data-idx="${i}" data-ticker="${escapeHtml(r.ticker)}">
      <div class="bc-top">
        <div class="bc-sym"><span class="sym-name mono">${escapeHtml(r.ticker)}</span>${r.tier ? `<span class="tier-badge ${r.tier === 1 ? "t1" : ""}">T${r.tier}</span>` : ""}${r.benchMember ? `<span class="bench-badge">Bench</span>` : ""}</div>
        <div class="bc-px mono"><strong>${moneyText(r.last)}</strong><span class="score-pill ${scoreClass(r.composite)}">${r.composite}</span></div>
      </div>
      ${flowCell(r)}
      ${zoneBarSafe(r)}
      <div class="bc-bottom">
        ${renderPillarChips(r)}
        <div class="cat-tags">${r.calDays !== null ? `<span class="cat-days">${r.calDays}d</span>` : ""}${catalystHtml(r)}</div>
        <a class="btn-ghost" href="/ticker/${encodeURIComponent(r.ticker)}">Open</a>
      </div>
    </article>`).join("");
  host.querySelectorAll(".idea-card").forEach((el) => {
    el.addEventListener("click", (e) => {
      if (e.target.closest("a")) return;
      state.selectedIdx = Number(el.dataset.idx);
      renderTable();
    });
  });
}

function renderPreview(r) {
  if (!r) {
    $("prevTicker").textContent = "";
    $("previewBody").innerHTML = "";
    return;
  }
  $("prevTicker").textContent = r.ticker;
  $("prevOpenBtn").href = "/ticker/" + encodeURIComponent(r.ticker);
  const bars = PILLAR_KEYS.map((k) => {
    const sc = n(r.pillarScores?.[k]);
    const st = r.pillarStates?.[k] || "unmeasured";
    if (sc === null && st !== "pass" && st !== "fail") return "";
    const w = sc !== null ? (sc / 5) * 100 : (st === "pass" ? 100 : 30);
    const badge = sc !== null ? sc + "/5" : (st === "pass" ? "Pass" : st === "fail" ? "Fail" : "");
    return `<div class="prev-pillar-row"><span>${PILLAR_META[k].short} ${PILLAR_META[k].name}</span><div class="pillar-bar"><span style="width:${w}%;background:${st === "fail" ? "var(--crimson)" : "var(--emerald)"}"></span></div>${badge ? `<span class="pled ${st}">${badge}</span>` : ""}</div>`;
  }).join("");
  const flowRows = [];
  if (n(r.ud20) !== null) flowRows.push(`<div class="preview-flow-row"><span>Up/Dn 20d</span><strong class="mono">${n(r.ud20).toFixed(2)}x</strong></div>`);
  if (n(r.ud50) !== null) flowRows.push(`<div class="preview-flow-row"><span>Up/Dn 50d</span><strong class="mono">${n(r.ud50).toFixed(2)}x</strong></div>`);
  if (r.absorbed != null) flowRows.push(`<div class="preview-flow-row"><span>Levels</span><strong class="mono">${r.absorbed}</strong></div>`);
  if (n(r.flowScore) !== null) flowRows.push(`<div class="preview-flow-row"><span>Flow</span><strong class="mono">${n(r.flowScore).toFixed(1)}</strong></div>`);
  const stats = [];
  if (r.last != null) stats.push(`<div class="prev-stat"><span>LAST</span><strong>${moneyText(r.last)}</strong></div>`);
  if (r.stop != null) stats.push(`<div class="prev-stat"><span>STOP</span><strong style="color:var(--crimson)">${moneyText(r.stop)}</strong></div>`);
  if (r.buyLow != null || r.buyHigh != null) stats.push(`<div class="prev-stat"><span>BUY</span><strong style="color:var(--emerald)">${moneyText(r.buyLow)}${r.buyLow != null && r.buyHigh != null ? "-" : ""}${moneyText(r.buyHigh)}</strong></div>`);
  if (r.trim != null) stats.push(`<div class="prev-stat"><span>TRIM</span><strong style="color:var(--amber)">${moneyText(r.trim)}</strong></div>`);
  const catBits = [compactCatalyst(r.actionLabel).text, r.nextDate ? dateText(r.nextDate) : ""].filter(Boolean).join(" | ");
  const clusterNote = cleanCopy(r.clusterNote || "");
  const showCluster = clusterNote && catBits.indexOf(clusterNote) === -1;
  $("previewBody").innerHTML = `
    <div style="display:flex;gap:8px;align-items:center;margin-bottom:10px;flex-wrap:wrap;">
      ${r.tier ? `<span class="tier-badge ${r.tier === 1 ? "t1" : ""}">T${r.tier}</span>` : ""}
      ${r.benchMember ? `<span class="bench-badge">Bench</span>` : ""}
      ${r.cluster ? `<span class="lvl-badge">Cluster</span>` : ""}
    </div>
    <div class="radar-hero">${renderPillarRadar(r, 150)}</div>
    ${bars ? `<div class="prev-block">${bars}</div>` : ""}
    ${flowRows.length || r.lastLevel || showCluster ? `<div class="prev-block">${flowRows.join("")}
      ${r.lastLevel && n(r.lastLevel.level) !== null ? `<p class="stream-txt">$${n(r.lastLevel.level).toFixed(2)}${r.lastLevel.date ? " | " + escapeHtml(r.lastLevel.date) : ""}${r.lastLevel.ease ? " | " + escapeHtml(r.lastLevel.ease) : ""}</p>` : ""}
      ${showCluster ? `<p class="stream-txt">${escapeHtml(clusterNote)}</p>` : ""}
    </div>` : ""}
    ${stats.length ? `<div class="prev-grid mono">${stats.join("")}</div>` : ""}
    ${!(r.stop && r.buyLow) ? (zoneBarSafe(r) || "") : ""}
    ${catBits ? `<div class="prev-block"><p class="stream-txt">${escapeHtml(catBits)}</p></div>` : ""}
  `;
}

function applyLive() {
  state.rows = mergeMaps(BENCH_SEED, state.live);
  if (state.live.flow?.universe_count) {
    state.universe = state.live.flow.universe_count;
    state.universeAsOf = state.live.flow.as_of || state.universeAsOf;
  } else if (state.live.screener?.counts?.accepted_rows) {
    state.universe = state.live.screener.counts.accepted_rows;
    state.universeAsOf = state.live.screener.as_of || state.universeAsOf;
  } else if (state.live.flow?.scored_count) {
    state.universe = state.live.flow.scored_count;
    state.universeAsOf = state.live.flow.as_of || state.universeAsOf;
  }
  const items = state.live.clusters?.items;
  if (Array.isArray(items) && items.length) state.clusterCount = items.length;
  renderKpis();
  renderTable();
}

async function hydrate() {
  setStreamStatus("syncing");
  const [flow, pillars, bench, clusters, screener] = await Promise.all([
    apiFetch("/api/capital-flow-scanner?limit=80", { timeoutMs: 6000 }),
    apiFetch("/api/four-pillar-screener", { timeoutMs: 6000 }),
    apiFetch("/api/bench-health", { timeoutMs: 90000 }),
    apiFetch("/api/data/insiders/cluster-buys", { timeoutMs: 6000 }),
    apiFetch("/api/research-desk/cached-screener?as_of=2026-12-29", { timeoutMs: 6000 }),
  ]);
  let anyLive = false;
  if (flow.ok && flow.data && Array.isArray(flow.data.rows) && flow.data.rows.length) {
    state.live.flow = flow.data;
    anyLive = true;
  }
  if (pillars.ok && pillars.data) {
    const rows = pillars.data.rows || pillars.data.candidates || [];
    if (rows.length) { state.live.pillars = pillars.data; anyLive = true; }
  }
  if (bench.ok && bench.data && ((bench.data.items || bench.data.rows || []).length)) {
    state.live.bench = bench.data;
    anyLive = true;
  }
  if (clusters.ok && clusters.data && Array.isArray(clusters.data.items) && clusters.data.items.length) {
    state.live.clusters = clusters.data;
    anyLive = true;
  }
  if (screener.ok && screener.data && Array.isArray(screener.data.rows) && screener.data.rows.length) {
    state.live.screener = screener.data;
    anyLive = true;
  }
  applyLive();
  setStreamStatus(anyLive ? "live" : "cached");
  fillMissingPrices();
}

// Scanner, cluster and pillar rows carry no price. Use the same daily chart close Home uses.
const chartPriceTried = new Set();
function lastChartClose(data) {
  const arr = (data && (data.candles || data.bars)) || [];
  let best = null;
  for (const c of arr) {
    if (!c || c.close === null || c.close === undefined) continue;
    const v = Number(c.close);
    const day = String(c.time ?? c.date ?? "").slice(0, 10);
    if (!Number.isFinite(v) || v <= 0) continue;
    const key = typeof c.time === "number" ? c.time : day;
    if (!best || key >= best.key) best = { key, v, day };
  }
  return best;
}
async function fillMissingPrices() {
  const missing = state.rows.filter((r) => (r.last === null || r.last === undefined) && !chartPriceTried.has(r.ticker)).map((r) => r.ticker);
  if (!missing.length) return;
  missing.forEach((t) => chartPriceTried.add(t));
  const queue = [...missing];
  let changed = false;
  const worker = async () => {
    while (queue.length) {
      const sym = queue.shift();
      const res = await apiFetch("/api/chart/" + encodeURIComponent(sym) + "?days=180", { timeoutMs: 60000 });
      if (!res || !res.ok || !res.data) continue;
      const best = lastChartClose(res.data);
      if (!best) continue;
      const row = state.rows.find((r) => r.ticker === sym);
      if (row && (row.last === null || row.last === undefined)) {
        row.last = best.v;
        changed = true;
      }
    }
  };
  await Promise.all([worker(), worker(), worker()]);
  if (changed) {
    renderKpis();
    renderTable();
  }
}

async function runRefresh() {
  const btn = $("runRefreshBtn");
  btn.disabled = true;
  const isPillars = state.mode === "pillars";
  showToast("Refreshing", "ok");
  const res = isPillars
    ? await apiFetch("/api/four-pillar-screener/run", { method: "POST", body: {}, timeoutMs: 120000 })
    : await apiFetch("/api/capital-flow-scanner/run", { method: "POST", body: { workers: 1, limit: 80 }, timeoutMs: 120000 });
  btn.disabled = false;
  if (!res.ok) {
    showToast(res.error || "Failed", "bad");
    return;
  }
  if (res.data?.status === "running") {
    showToast(res.data.reason || "Running", "ok");
  } else {
    showToast("Done", "ok");
  }
  if (isPillars && res.data) state.live.pillars = res.data;
  if (!isPillars && res.data) state.live.flow = res.data;
  applyLive();
  setStreamStatus("live");
}

function cycleSort() {
  const i = SORT_KEYS.indexOf(state.sortKey);
  state.sortKey = SORT_KEYS[(i + 1) % SORT_KEYS.length];
  state.sortAsc = state.sortKey === "ticker" || state.sortKey === "calDays";
  renderTable();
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

function boot() {
  mountHeader({ activePage: "ideas" });
  watchRegimeChrome();
  setStreamStatus("cached");
  setPaletteActions([
    { label: "Refresh", sub: "", run: () => { runRefresh(); } },
    { label: "All", sub: "", run: () => { state.mode = "all"; syncMode(); writeMode(state.mode); renderTable(); } },
    { label: "Flow", sub: "", run: () => { state.mode = "flow"; syncMode(); writeMode(state.mode); renderTable(); } },
    { label: "Pillars", sub: "", run: () => { state.mode = "pillars"; syncMode(); writeMode(state.mode); renderTable(); } },
    { label: "Clusters", sub: "", run: () => { state.mode = "clusters"; syncMode(); writeMode(state.mode); renderTable(); } },
  ]);
  syncMode();
  writeMode(state.mode);
  applyLive();

  $("modeTabs").querySelectorAll(".mode-tab").forEach((b) => b.addEventListener("click", () => {
    state.mode = b.dataset.mode;
    syncMode();
    writeMode(state.mode);
    state.selectedIdx = 0;
    renderTable();
  }));
  $("ideaFilters").querySelectorAll(".chip").forEach((c) => c.addEventListener("click", () => {
    $("ideaFilters").querySelectorAll(".chip").forEach((x) => x.classList.remove("active"));
    c.classList.add("active");
    state.filter = c.dataset.filter;
    state.selectedIdx = 0;
    renderTable();
  }));
  $("ideaSearch").addEventListener("input", (e) => {
    state.query = e.target.value;
    state.selectedIdx = 0;
    renderTable();
  });
  $("runRefreshBtn").addEventListener("click", () => { runRefresh(); });
  $("ideasTable").querySelector("thead").addEventListener("click", (e) => {
    const th = e.target.closest("th[data-sort]");
    if (!th) return;
    const key = th.dataset.sort;
    if (state.sortKey === key) state.sortAsc = !state.sortAsc;
    else { state.sortKey = key; state.sortAsc = key === "ticker" || key === "calDays"; }
    renderTable();
  });

  window.addEventListener("keydown", (e) => {
    if (isPaletteOpen()) return;
    const tag = (e.target && e.target.tagName) || "";
    if (tag === "INPUT" || tag === "TEXTAREA") return;
    const rows = visibleRows();
    if (e.key === "j" || e.key === "ArrowDown") {
      e.preventDefault();
      state.selectedIdx = Math.min(rows.length - 1, state.selectedIdx + 1);
      renderTable();
    } else if (e.key === "k" || e.key === "ArrowUp") {
      e.preventDefault();
      state.selectedIdx = Math.max(0, state.selectedIdx - 1);
      renderTable();
    } else if (e.key === "Enter" && rows[state.selectedIdx]) {
      window.location.href = "/ticker/" + encodeURIComponent(rows[state.selectedIdx].ticker);
    } else if (e.key === "s") {
      cycleSort();
    }
  });

  hydrate();
}

function syncMode() {
  $("modeTabs").querySelectorAll(".mode-tab").forEach((b) => b.classList.toggle("active", b.dataset.mode === state.mode));
}

function writeMode(mode) {
  const url = new URL(window.location.href);
  if (mode && mode !== "all") url.searchParams.set("mode", mode);
  else url.searchParams.delete("mode");
  url.searchParams.delete("tab");
  url.searchParams.delete("view");
  history.replaceState({}, "", url.pathname + (url.searchParams.toString() ? "?" + url.searchParams.toString() : ""));
}

boot();
