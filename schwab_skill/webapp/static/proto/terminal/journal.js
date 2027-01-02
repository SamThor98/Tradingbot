import {
  PILLAR_IDS,
  apiFetch,
  daysUntil,
  escapeHtml,
  formatDate,
  formatMoney,
  formatPct,
  isPaletteOpen,
  mountHeader,
  readCache,
  renderPillarChips,
  renderPillarRadar,
  setStreamStatus,
  showToast,
} from "./kit.js";
import { humanizeCatalystType, mountCallForm, mountScorecard } from "./callForm.js";

const SEED_CALLS = [
  { id: "seed-ETON", ticker: "ETON", tier: 1, type: "PDUFA", catalyst: "Libervant PDUFA Mar 23 & Mar 29, 2027 - trim by Mar 19", date: "2027-03-23", entry: 62.43, current: 62.43, stop: 44.5, target: 75.37, resolved: false, ret: null, alpha: null, notes: "Tier 1 PDUFA. Watchlist while IWM < 200d.", pillars: [{ score: 4, passed: true }, { score: 3, passed: false }, { score: null, passed: false }, { score: null, passed: false }] },
  { id: "seed-KLIC", ticker: "KLIC", tier: 2, type: "Earnings", catalyst: "Earnings ~Feb 3 (est.)", date: "2027-02-03", entry: 54.6, current: 54.6, stop: 49.3, target: 66.19, resolved: false, ret: null, alpha: null, notes: "Cyclical exception.", pillars: [{ score: 2, passed: false }, { score: 1, passed: false }, { score: 3, passed: false }, { score: null, passed: false }] },
  { id: "seed-USLM", ticker: "USLM", tier: 2, type: "Earnings", catalyst: "Trim before ~Feb 3 (est.)", date: "2027-02-03", entry: 101.37, current: 101.37, stop: 90.5, target: 117.97, resolved: false, ret: null, alpha: null, notes: "", pillars: [{ score: 4, passed: true }, { score: 1, passed: false }, { score: 3, passed: false }, { score: null, passed: false }] },
  { id: "seed-NTCT", ticker: "NTCT", tier: 2, type: "Earnings", catalyst: "Earnings ~Feb 4 (est.)", date: "2027-02-04", entry: 41.56, current: 41.56, stop: 30.27, target: 40.88, resolved: false, ret: null, alpha: null, notes: "", pillars: [{ score: 5, passed: true }, { score: 4, passed: true }, { score: 3, passed: false }, { score: null, passed: false }] },
  { id: "seed-QNST", ticker: "QNST", tier: 2, type: "Earnings", catalyst: "Fiscal Q2 earnings ~early Feb (est.) - pre-earnings trim", date: "2027-02-05", entry: 20.27, current: 20.27, stop: 16.5, target: 22.64, resolved: false, ret: null, alpha: null, notes: "Watchlist (IWM < 200d)", pillars: [{ score: 4, passed: true }, { score: 5, passed: true }, { score: null, passed: false }, { score: null, passed: false }] },
  { id: "seed-PEGA", ticker: "PEGA", tier: 2, type: "Earnings", catalyst: "Trim before ~Feb 9 (est.)", date: "2027-02-09", entry: 28.39, current: 28.39, stop: 24.95, target: 31.17, resolved: false, ret: null, alpha: null, notes: "", pillars: [{ score: 2, passed: false }, { score: 1, passed: false }, { score: 3, passed: false }, { score: null, passed: false }] },
  { id: "seed-PLAB", ticker: "PLAB", tier: 2, type: "Earnings", catalyst: "Trim before ~Feb 24 (est.)", date: "2027-02-24", entry: 19.68, current: 19.68, stop: 16.26, target: 25.38, resolved: false, ret: null, alpha: null, notes: "", pillars: [{ score: 3, passed: false }, { score: 1, passed: false }, { score: 3, passed: false }, { score: null, passed: false }] },
  { id: "seed-DCTH", ticker: "DCTH", tier: 2, type: "Earnings", catalyst: "Q4 earnings ~late Feb (est.) - pre-earnings trim", date: "2027-02-25", entry: 18.97, current: 18.97, stop: 16.4, target: 22.51, resolved: false, ret: null, alpha: null, notes: "Watchlist (IWM < 200d)", pillars: [{ score: 4, passed: true }, { score: 3, passed: false }, { score: null, passed: false }, { score: null, passed: false }] },
  { id: "seed-VCEL", ticker: "VCEL", tier: 2, type: "Earnings", catalyst: "Q4 earnings ~late Feb (est.) - pre-earnings trim", date: "2027-02-25", entry: 62.51, current: 62.51, stop: 52, target: 64.5, resolved: false, ret: null, alpha: null, notes: "Extended vs 50d. Watchlist (IWM < 200d)", pillars: [{ score: 3, passed: false }, { score: 5, passed: true }, { score: null, passed: false }, { score: null, passed: false }] },
  { id: "seed-STAA", ticker: "STAA", tier: 2, type: "Earnings", catalyst: "Earnings ~Mar 2 (est.)", date: "2027-03-02", entry: 24.17, current: 24.17, stop: 22.1, target: 29.57, resolved: false, ret: null, alpha: null, notes: "", pillars: [{ score: 3, passed: false }, { score: 2, passed: false }, { score: 3, passed: false }, { score: null, passed: false }] },
];

const $ = (id) => document.getElementById(id);

const state = {
  filter: "all",
  query: "",
  sortKey: "catalystDate",
  sortAsc: true,
  selectedId: SEED_CALLS[0].id,
  expandedId: null,
  calls: SEED_CALLS.map(normalizeCall),
  calendar: [],
  scorecard: null,
  stream: "cached",
  form: {
    tier: 2,
    confidence: "medium",
    pillars: [false, false, false, false],
    scores: [null, null, null, null],
    evidence: ["", "", "", ""],
  },
};

function n(value) {
  if (value === null || value === undefined || value === "") return null;
  const num = Number(value);
  return Number.isFinite(num) ? num : null;
}

function shown(txt) {
  const s = String(txt ?? "");
  return !s || s === "-" || s === "\u2014" ? "" : s;
}
function moneyText(v) {
  return shown(formatMoney(v));
}
function pctText(v, digits) {
  return shown(formatPct(v, digits));
}
function dateText(v) {
  return shown(formatDate(v));
}
function cleanCopy(s) {
  return String(s ?? "")
    .replace(/_/g, " ")
    .replace(/\s*\((?:aggregator only|unverified)\)/gi, "")
    .replace(/\baggregator only\b/gi, "")
    .replace(/\b(?:display only|paper only)\b/gi, "")
    .replace(/\bunclassified(?: catalyst)?\b/gi, "")
    .replace(/\s+/g, " ")
    .trim();
}
function shortLine(s, max = 48) {
  const text = String(s ?? "").trim();
  if (text.length <= max) return text;
  return text.slice(0, Math.max(1, max - 1)).trimEnd() + "…";
}
function typeLabel(call) {
  return humanizeCatalystType(call?.type || "");
}

function pillarsFromAny(row) {
  if (Array.isArray(row?.pillars) && row.pillars.length) {
    return PILLAR_IDS.map((id, i) => {
      const found = row.pillars.find((p) => p && (p.id === id || p.key === id)) || row.pillars[i] || {};
      const score = n(found.score);
      const passed = found.passed === true || found.pass === true || (score !== null && score >= 4);
      return { id, score, passed, evidence: found.evidence || "" };
    });
  }
  const scores = [
    n(row?.pillar_capital_flows ?? row?.pillar1_score),
    n(row?.pillar_price_action ?? row?.pillar2_score),
    n(row?.pillar_catalyst_significance ?? row?.pillar3_score),
    n(row?.pillar_business_inflection ?? row?.pillar_quality_growth ?? row?.pillar4_score),
  ];
  return PILLAR_IDS.map((id, i) => ({
    id,
    score: scores[i],
    passed: scores[i] !== null && scores[i] >= 4,
    evidence: "",
  }));
}

function statusOf(call) {
  if (!call.resolved) return "OPEN";
  if (call.alpha !== null) return call.alpha > 0 ? "WIN" : "LOSS";
  if (call.ret !== null) return call.ret > 0 ? "WIN" : "LOSS";
  const outcome = String(call.outcomeBullish || call.outcome || "").toLowerCase();
  if (["true", "1", "yes", "win", "up"].includes(outcome)) return "WIN";
  if (["false", "0", "no", "loss", "down"].includes(outcome)) return "LOSS";
  return "OPEN";
}

function normalizeCall(raw) {
  const ticker = String(raw.ticker || "").toUpperCase();
  const date = String(raw.catalystDate || raw.date || raw.expected_date_or_window || raw.trim_date || raw.date_logged || raw.logged_at || "").slice(0, 10);
  const entry = n(raw.entry ?? raw.entry_price);
  const current = n(raw.current ?? raw.last ?? raw.exit_price) ?? entry;
  const ret = n(raw.ret ?? raw.ret_20d_pct ?? raw.ret_exit_pct);
  const computedRet = ret !== null
    ? ret
    : (Boolean(raw.resolved) && entry && current && current !== entry ? ((current - entry) / entry) * 100 : null);
  const alpha = n(raw.alpha ?? raw.excess_20d_vs_spy_pct);
  const resolved = Boolean(raw.resolved) || alpha !== null;
  const call = {
    id: String(raw.id || raw.entry_id || `${ticker}-${date || "na"}`),
    ticker,
    tier: Number(raw.tier ?? raw.catalyst_tier ?? 2) || 2,
    type: humanizeCatalystType(raw.type || raw.catalyst_type || raw.entry_type || ""),
    catalyst: cleanCopy(raw.catalyst || raw.catalyst_detail || raw.event || ""),
    date,
    entry,
    current,
    stop: n(raw.stop ?? raw.stop_price),
    target: n(raw.target ?? raw.target_price),
    resolved,
    ret: computedRet,
    alpha,
    notes: raw.notes || "",
    outcome: raw.outcome || "",
    outcomeBullish: raw.outcome_bullish || raw.outcomeBullish || "",
    themeWatch: Boolean(raw.theme_watch) || String(raw.entry_type || raw.row_type || "").toLowerCase() === "theme_watch",
    pillars: pillarsFromAny(raw),
    seed: Boolean(raw.seed) || String(raw.id || "").startsWith("seed-"),
  };
  call.status = statusOf(call);
  call.days = daysUntil(call.date);
  return call;
}

function prefer(a, b) {
  return a !== null && a !== undefined && a !== "" ? a : b;
}

function mergeCalls(primary, secondary) {
  const map = new Map();
  const ingest = (row) => {
    const call = normalizeCall(row);
    if (!call.ticker || call.themeWatch) return;
    const key = call.id && !String(call.id).startsWith("seed-") && !String(call.id).startsWith("local-")
      ? call.id
      : `${call.ticker}|${call.date}|${call.catalyst}`;
    const prev = map.get(key);
    if (!prev) {
      map.set(key, call);
      return;
    }
    map.set(key, normalizeCall({
      ...prev,
      ...call,
      id: prefer(call.id, prev.id),
      entry: prefer(call.entry, prev.entry),
      current: prefer(call.current, prev.current),
      stop: prefer(call.stop, prev.stop),
      target: prefer(call.target, prev.target),
      ret: prefer(call.ret, prev.ret),
      alpha: prefer(call.alpha, prev.alpha),
      notes: prefer(call.notes, prev.notes),
      date: prefer(call.date, prev.date),
      catalyst: prefer(call.catalyst, prev.catalyst),
      resolved: Boolean(call.resolved || prev.resolved),
      pillars: call.pillars?.some((p) => p.score !== null) ? call.pillars : prev.pillars,
      seed: Boolean(call.seed && prev.seed),
    }));
  };
  for (const row of secondary || []) ingest(row);
  for (const row of primary || []) ingest(row);
  return [...map.values()];
}

function filteredCalls() {
  let list = state.calls.filter((c) => !c.themeWatch);
  if (state.filter === "open") list = list.filter((c) => c.status === "OPEN");
  else if (state.filter === "resolved") list = list.filter((c) => c.status !== "OPEN");
  else if (state.filter === "t1") list = list.filter((c) => c.tier === 1);
  else if (state.filter === "t2") list = list.filter((c) => c.tier === 2);
  else if (state.filter === "beat") list = list.filter((c) => c.alpha !== null && c.alpha > 0);
  else if (state.filter === "miss") list = list.filter((c) => c.alpha !== null && c.alpha <= 0);
  const q = state.query.trim().toLowerCase();
  if (q) list = list.filter((c) => `${c.ticker} ${c.catalyst} ${c.type} ${c.notes}`.toLowerCase().includes(q));
  list.sort((a, b) => {
    const av = a[state.sortKey];
    const bv = b[state.sortKey];
    if (av === null || av === undefined) return 1;
    if (bv === null || bv === undefined) return -1;
    const cmp = typeof av === "string" ? av.localeCompare(bv) : av - bv;
    return state.sortAsc ? cmp : -cmp;
  });
  return list;
}

function hitRateOf(rows) {
  const resolved = rows.filter((c) => c.status !== "OPEN");
  if (!resolved.length) return { rate: null, n: 0 };
  const hits = resolved.filter((c) => c.status === "WIN").length;
  return { rate: hits / resolved.length, n: resolved.length };
}

function meanAlpha(rows) {
  const vals = rows.filter((c) => c.resolved && c.alpha !== null).map((c) => c.alpha);
  if (!vals.length) return null;
  return vals.reduce((a, b) => a + b, 0) / vals.length;
}

function renderKpis() {
  const calls = state.calls.filter((c) => !c.themeWatch);
  const open = calls.filter((c) => c.status === "OPEN").length;
  const resolved = calls.filter((c) => c.status !== "OPEN").length;
  const sc = state.scorecard;
  const ready = Boolean(sc && (sc.first_read_ready || sc.ready));
  const hit = ready && sc.hit_rate !== null && sc.hit_rate !== undefined ? Number(sc.hit_rate) : null;
  const hitN = ready ? (sc?.resolved_count ?? 0) : 0;
  const alpha = ready && sc.mean_excess_20d_vs_spy_pct !== null && sc.mean_excess_20d_vs_spy_pct !== undefined
    ? Number(sc.mean_excess_20d_vs_spy_pct)
    : null;
  const t1 = hitRateOf(calls.filter((c) => c.tier === 1));
  const upcoming = [...calls, ...state.calendar.map((e) => ({ ticker: e.ticker, date: e.event_date || e.date, days: daysUntil(e.event_date || e.date), status: "OPEN" }))]
    .filter((c) => c.status === "OPEN" && c.days !== null && c.days >= 0)
    .sort((a, b) => a.days - b.days)[0];

  $("kpiTotal").textContent = String(sc?.call_count ?? calls.length);
  $("kpiTotalSub").textContent = `${open} open | ${resolved} resolved`;
  $("kpiHit").textContent = hit === null ? "" : `${(hit * 100).toFixed(0)}%`;
  $("kpiHitSub").textContent = hitN ? `${hitN} resolved` : "";
  $("kpiHitCard").classList.toggle("kpi-emerald", hit !== null && hit >= 0.55);
  $("kpiHitCard").classList.toggle("glow", hit !== null && hit >= 0.55);
  $("kpiHitCard").classList.toggle("kpi-crimson", hit !== null && hit < 0.55);
  $("kpiAlpha").textContent = alpha === null ? "" : pctText(alpha, 2);
  $("kpiAlpha").className = `kpi-val mono ${alpha === null ? "" : alpha >= 0 ? "pos" : "neg"}`;
  $("kpiAlphaCard").classList.toggle("kpi-emerald", alpha !== null && alpha >= 0);
  $("kpiAlphaCard").classList.toggle("kpi-crimson", alpha !== null && alpha < 0);
  $("kpiAlphaSub").textContent = "";
  $("kpiT1").textContent = t1.rate === null ? "" : `${(t1.rate * 100).toFixed(0)}%`;
  $("kpiT1Sub").textContent = t1.n ? `${t1.n} resolved` : "";
  if (upcoming) {
    $("kpiNext").textContent = `${upcoming.ticker} T-${upcoming.days}d`;
    $("kpiNextSub").textContent = dateText(upcoming.date);
  } else {
    $("kpiNext").textContent = "";
    $("kpiNextSub").textContent = "";
  }
}

function timelineItems() {
  const fromCalls = state.calls.map((c) => ({
    id: c.id,
    ticker: c.ticker,
    date: c.date,
    days: c.days,
    tier: c.tier,
    title: c.catalyst,
    resolved: c.status !== "OPEN",
    alpha: c.alpha,
  }));
  const seen = new Set(fromCalls.map((c) => `${c.ticker}|${c.date}`));
  for (const ev of state.calendar) {
    const key = `${String(ev.ticker || "").toUpperCase()}|${String(ev.event_date || "").slice(0, 10)}`;
    if (seen.has(key)) continue;
    fromCalls.push({
      id: `cal-${key}`,
      ticker: String(ev.ticker || "").toUpperCase(),
      date: ev.event_date,
      days: ev.days_until ?? daysUntil(ev.event_date),
      tier: ev.tier ?? ev.catalyst_tier,
      title: cleanCopy(ev.title || ev.short_label || "") || humanizeCatalystType(ev.event_type || ev.type || ""),
      resolved: false,
      alpha: null,
    });
  }
  return fromCalls
    .filter((x) => x.ticker)
    .sort((a, b) => String(a.date || "9999").localeCompare(String(b.date || "9999")));
}

function renderRail() {
  $("timelineMeta").textContent = "";
  const rail = $("timelineRail");
  const rows = timelineItems();
  rail.innerHTML = rows.map((item) => {
    const days = item.days;
    const resolved = Boolean(item.resolved);
    const dayLabel = resolved ? "Done" : days === null || days === undefined ? "" : days < 0 ? `T+${Math.abs(days)}d` : `T-${days}d`;
    const alpha = item.alpha;
    const alphaPill = alpha === null || alpha === undefined || !Number.isFinite(Number(alpha))
      ? ""
      : `<span class="status-pill ${Number(alpha) >= 0 ? "status-win" : "status-loss"}">${pctText(alpha, 1)}</span>`;
    const desc = cleanCopy(item.title || "");
    return `<div class="tl-node ${Number(item.tier) === 1 ? "t1" : ""} ${item.id === state.selectedId ? "current" : ""}" data-id="${escapeHtml(item.id || item.ticker)}" data-ticker="${escapeHtml(item.ticker || "")}" title="${escapeHtml(desc)}">
      <div class="tl-top"><strong class="mono">${escapeHtml(item.ticker || "")}</strong><span class="tl-days ${resolved ? "resolved" : ""}">${dayLabel}</span></div>
      <span class="tl-desc">${escapeHtml(desc)}</span>
      <span class="tl-date mono">${escapeHtml(dateText(item.date))}${item.tier ? " T" + escapeHtml(item.tier) : ""} ${alphaPill}</span>
    </div>`;
  }).join("");
  rail.querySelectorAll(".tl-node").forEach((node) => {
    node.addEventListener("click", () => {
      const id = node.dataset.id;
      const ticker = node.dataset.ticker;
      const match = state.calls.find((c) => c.id === id) || state.calls.find((c) => c.ticker === ticker);
      if (match) {
        state.selectedId = match.id;
        state.expandedId = match.id;
        renderLedger();
        renderRail();
      } else if (ticker) {
        const input = document.querySelector("#discretionaryCallHost input[name=ticker]");
        if (input) {
          input.value = ticker;
          input.focus();
        }
      }
    });
  });
}

function detailHtml(call) {
  const type = typeLabel(call);
  const thesis = cleanCopy(call.catalyst);
  const notes = cleanCopy(call.notes);
  return `<div class="detail-pane journal-expand">
    <div>${renderPillarRadar(call.pillars, 128)}</div>
    <div>
      <p><strong class="mono">${escapeHtml(call.ticker)}</strong>${type ? " · " + escapeHtml(type) : ""}</p>
      ${thesis ? `<p class="journal-thesis">${escapeHtml(thesis)}</p>` : ""}
      ${notes && notes !== thesis ? `<p class="journal-notes">${escapeHtml(notes)}</p>` : ""}
      <div class="detail-levels mono">
        ${call.stop != null ? `<div><span>STOP</span><strong>${moneyText(call.stop)}</strong></div>` : ""}
        ${call.entry != null ? `<div><span>ENTRY</span><strong>${moneyText(call.entry)}</strong></div>` : ""}
        ${call.current != null ? `<div><span>LAST</span><strong>${moneyText(call.current)}</strong></div>` : ""}
        ${call.target != null ? `<div><span>TARGET</span><strong>${moneyText(call.target)}</strong></div>` : ""}
      </div>
      <p class="mono">${[pctText(call.ret, 2) ? "Return " + pctText(call.ret, 2) : "", pctText(call.alpha, 2) ? "vs SPY " + pctText(call.alpha, 2) : "", call.status === "OPEN" ? "Open" : call.status === "WIN" ? "Win" : call.status === "LOSS" ? "Loss" : ""].filter(Boolean).join(" | ")}</p>
    </div>
  </div>`;
}

function renderLedger() {
  const rows = filteredCalls();
  if (!rows.length) {
    $("ledgerBody").innerHTML = "";
    $("ledgerCards").innerHTML = "";
    renderTiers();
    return;
  }
  $("ledgerBody").innerHTML = rows.map((c) => {
    const selected = c.id === state.selectedId ? "selected" : "";
    const expanded = state.expandedId === c.id;
    const retCls = c.ret === null ? "" : c.ret >= 0 ? "pos" : "neg";
    const alphaCls = c.alpha === null ? "" : c.alpha >= 0 ? "pos" : "neg";
    const statusCls = c.status === "WIN" ? "status-win" : c.status === "LOSS" ? "status-loss" : "status-open";
    const type = typeLabel(c);
    const fullCat = cleanCopy(c.catalyst || c.notes || "");
    const main = `<tr class="${selected}${expanded ? " expanded" : ""}" data-id="${escapeHtml(c.id)}">
      <td>
        <div class="sym-cell">
          <a class="sym-name mono" href="/ticker/${encodeURIComponent(c.ticker)}">${escapeHtml(c.ticker)}</a>
        </div>
        ${type ? `<span class="sector-sub">${escapeHtml(type)}</span>` : ""}
      </td>
      <td><span class="tier-badge ${c.tier === 1 ? "t1" : ""}">T${c.tier}</span></td>
      <td class="cat-cell">
        <div class="cat-line">
          <span class="cat-days ${c.days !== null && c.days <= 10 && c.status === "OPEN" ? "soon" : ""}">${c.status === "OPEN" ? (c.days !== null ? (c.days < 0 ? `T+${-c.days}d` : `T-${c.days}d`) : "") : "Done"}</span>
          <span class="cat-txt" title="${escapeHtml(fullCat)}">${escapeHtml(shortLine(fullCat))}</span>
          <button type="button" class="journal-expand-btn" data-expand="${escapeHtml(c.id)}" aria-expanded="${expanded ? "true" : "false"}" aria-label="Details">${expanded ? "▾" : "▸"}</button>
        </div>
        <span class="sector-sub mono">${escapeHtml(dateText(c.date))}</span>
      </td>
      <td><span class="status-pill ${statusCls}">${c.status === "OPEN" ? "Open" : c.status === "WIN" ? "Win" : "Loss"}</span></td>
      <td class="num mono">${moneyText(c.entry)}${c.current != null && c.current !== c.entry ? `<span class="sector-sub">${moneyText(c.current)}</span>` : ""}</td>
      <td class="num mono ${retCls}">${pctText(c.ret, 2)}</td>
      <td class="num mono alpha-strong ${alphaCls}">${pctText(c.alpha, 2)}</td>
      <td>${renderPillarChips(c.pillars)}</td>
    </tr>`;
    const detail = expanded ? `<tr class="journal-expand-row"><td colspan="8">${detailHtml(c)}</td></tr>` : "";
    return main + detail;
  }).join("");

  $("ledgerBody").querySelectorAll("tr[data-id]").forEach((tr) => {
    tr.addEventListener("click", (e) => {
      if (e.target.closest("a")) return;
      const id = tr.dataset.id;
      state.selectedId = id;
      state.expandedId = state.expandedId === id ? null : id;
      renderLedger();
      renderRail();
    });
  });

  $("ledgerCards").innerHTML = rows.map((c) => {
    const expanded = state.expandedId === c.id;
    const fullCat = cleanCopy(c.catalyst || c.notes || "");
    return `
    <article class="bench-card ${c.id === state.selectedId ? "selected" : ""}${expanded ? " expanded" : ""}" data-id="${escapeHtml(c.id)}">
      <div class="bc-top">
        <div class="sym-cell">
          <a class="sym-name mono" href="/ticker/${encodeURIComponent(c.ticker)}">${escapeHtml(c.ticker)}</a>
          <span class="tier-badge ${c.tier === 1 ? "t1" : ""}">T${c.tier}</span>
          <span class="status-pill ${c.status === "WIN" ? "status-win" : c.status === "LOSS" ? "status-loss" : "status-open"}">${c.status === "OPEN" ? "Open" : c.status === "WIN" ? "Win" : "Loss"}</span>
        </div>
        <strong class="mono ${c.alpha !== null && c.alpha < 0 ? "neg" : "pos"}">${pctText(c.alpha, 2)}</strong>
      </div>
      <div class="cat-line">
        <span class="cat-txt" title="${escapeHtml(fullCat)}">${escapeHtml(shortLine(fullCat, 56))}</span>
        <button type="button" class="journal-expand-btn" data-expand="${escapeHtml(c.id)}" aria-expanded="${expanded ? "true" : "false"}" aria-label="Details">${expanded ? "▾" : "▸"}</button>
      </div>
      ${c.date ? `<span class="sector-sub mono">${escapeHtml(dateText(c.date))}</span>` : ""}
      <div class="mono">${[moneyText(c.entry), moneyText(c.current), pctText(c.ret, 2)].filter(Boolean).join(" | ")}</div>
      ${renderPillarChips(c.pillars)}
      ${expanded ? detailHtml(c) : ""}
    </article>`;
  }).join("");
  $("ledgerCards").querySelectorAll(".bench-card").forEach((card) => {
    card.addEventListener("click", (e) => {
      if (e.target.closest("a")) return;
      const id = card.dataset.id;
      state.selectedId = id;
      state.expandedId = state.expandedId === id ? null : id;
      renderLedger();
    });
  });
  renderTiers();
}

function renderTiers() {
  $("tierStrip").innerHTML = [1, 2, 3, 4].map((tier) => {
    const rows = state.calls.filter((c) => c.tier === tier && !c.themeWatch);
    const hit = hitRateOf(rows);
    const alpha = meanAlpha(rows);
    const width = hit.rate === null ? 0 : Math.round(hit.rate * 100);
    return `<div class="tier-cell">
      <div class="k">T${tier}</div>
      <div class="v mono">${rows.length}${hit.rate === null ? "" : " | " + width + "%"}</div>
      <div class="kpi-sub mono">${alpha === null ? "" : pctText(alpha, 1)}</div>
      <div class="hit-bar"><span style="width:${width}%"></span></div>
    </div>`;
  }).join("");
}

function paintAll() {
  renderKpis();
  renderRail();
  renderLedger();
}

function stopMult(tier) {
  return Number(tier) === 1 ? 0.75 : 0.88;
}

function applyStopFromEntry() {
  const entry = n($("fEntry").value);
  if (entry === null) return;
  $("fStop").value = (Math.round(entry * stopMult(state.form.tier) * 100) / 100).toFixed(2);
}

function setTier(tier) {
  state.form.tier = Number(tier);
  $("tierPills").querySelectorAll(".chip").forEach((el) => el.classList.toggle("active", Number(el.dataset.tier) === state.form.tier));
  applyStopFromEntry();
}

function setConfidence(value) {
  state.form.confidence = value;
  $("confPills").querySelectorAll(".chip").forEach((el) => el.classList.toggle("active", el.dataset.conf === value));
}

function syncPillPills() {
  $("pillarPills").querySelectorAll(".chip").forEach((el) => {
    el.classList.toggle("active", Boolean(state.form.pillars[Number(el.dataset.pillar)]));
  });
}

function setFormMsg(text, kind = "") {
  const el = $("formMsg");
  el.textContent = text || "";
  el.className = `form-msg ${kind}`;
}

async function prefillTicker() {
  const ticker = String($("fTicker").value || "").trim().toUpperCase();
  if (!/^[A-Z][A-Z0-9.-]{0,9}$/.test(ticker)) {
    setFormMsg("Invalid ticker", "err");
    return;
  }
  setFormMsg("");
  const catalyst = $("fThesis").value.trim();
  const qs = catalyst ? `?catalyst=${encodeURIComponent(catalyst)}` : "";
  const res = await apiFetch(`/api/catalyst-journal/prefill/${encodeURIComponent(ticker)}${qs}`, { timeoutMs: 6000 });
  if (!res.ok || !res.data) {
    const seed = SEED_CALLS.find((c) => c.ticker === ticker);
    if (seed) {
      $("fEntry").value = seed.entry;
      $("fStop").value = seed.stop;
      $("fTarget").value = seed.target;
      $("fThesis").value = seed.catalyst;
      $("fDate").value = seed.date;
      $("fType").value = seed.type === "PDUFA" ? "PDUFA" : "Earnings";
      setTier(seed.tier);
      state.form.pillars = seed.pillars.map((p) => Boolean(p.passed));
      state.form.scores = seed.pillars.map((p) => p.score);
      syncPillPills();
      setFormMsg(ticker, "ok");
      return;
    }
    setFormMsg(res.error || "Prefill failed", "err");
    return;
  }
  const p = res.data;
  if (p.catalyst) $("fThesis").value = p.catalyst;
  if (p.catalyst_tier) setTier(p.catalyst_tier);
  const entry = p.suggested_entry ?? p.reference_close;
  if (entry !== null && entry !== undefined) $("fEntry").value = entry;
  if (p.suggested_stop !== null && p.suggested_stop !== undefined) $("fStop").value = p.suggested_stop;
  if (Number(state.form.tier) === 1) applyStopFromEntry();
  const pillars = Array.isArray(p.pillars) ? p.pillars : [];
  state.form.pillars = PILLAR_IDS.map((id, i) => {
    const row = pillars.find((x) => x && x.id === id) || pillars[i] || {};
    state.form.scores[i] = row.score ?? null;
    state.form.evidence[i] = row.evidence || "";
    return Boolean(row.passed);
  });
  syncPillPills();
  setFormMsg(ticker, "ok");
}

function payloadFromForm() {
  const ticker = String($("fTicker").value || "").trim().toUpperCase();
  const catalyst = String($("fThesis").value || "").trim();
  const date = String($("fDate").value || "").trim();
  return {
    ticker,
    catalyst,
    catalyst_detail: catalyst,
    catalyst_type: $("fType").value,
    catalyst_tier: state.form.tier,
    sam_confidence: state.form.confidence,
    entry_price: $("fEntry").value === "" ? null : $("fEntry").value,
    stop_price: $("fStop").value === "" ? null : $("fStop").value,
    target_price: $("fTarget").value === "" ? null : $("fTarget").value,
    trim_date: date || null,
    notes: date ? `Catalyst date ${date}` : "",
    row_type: "call",
    pillars: PILLAR_IDS.map((id, i) => ({
      id,
      score: state.form.scores[i],
      passed: Boolean(state.form.pillars[i]),
      evidence: state.form.evidence[i] || catalyst,
    })),
  };
}

async function submitCall(event) {
  event.preventDefault();
  const payload = payloadFromForm();
  if (!payload.ticker || !payload.catalyst) {
    setFormMsg("Ticker and thesis", "err");
    return;
  }
  $("submitBtn").disabled = true;
  setFormMsg("");
  const res = await apiFetch("/api/catalyst-journal/entries", { method: "POST", body: payload, timeoutMs: 6000 });
  $("submitBtn").disabled = false;
  if (!res.ok) {
    setFormMsg(res.error || "Log failed", "err");
    showToast(res.error || "Could not log call", "err");
    return;
  }
  const saved = res.data?.entry || res.data || {};
  const appended = normalizeCall({
    ...payload,
    ...saved,
    id: saved.entry_id || `local-${Date.now()}`,
    date: payload.trim_date,
    catalystDate: payload.trim_date,
    entry: saved.entry_price ?? payload.entry_price,
    current: saved.entry_price ?? payload.entry_price,
    stop: saved.stop_price ?? payload.stop_price,
    target: saved.target_price ?? payload.target_price,
    resolved: false,
    seed: false,
  });
  state.calls = [appended, ...state.calls.filter((c) => c.id !== appended.id)];
  state.selectedId = appended.id;
  state.scorecard = null;
  paintAll();
  setFormMsg(`Logged ${appended.ticker}`, "ok");
  showToast("Logged " + appended.ticker);
}

function applyScorecard(data) {
  if (!data || data.empty) return false;
  state.scorecard = data;
  const entries = Array.isArray(data.entries) ? data.entries : [];
  if (entries.length) {
    state.calls = mergeCalls(entries.map((e) => ({ ...e, seed: false })), state.calls.filter((c) => !c.seed));
  }
  return entries.length > 0 || Number(data.call_count) > 0;
}

function applyEntries(data) {
  const entries = data?.entries || (Array.isArray(data) ? data : []);
  if (!entries.length) return false;
  state.calls = mergeCalls(entries.map((e) => ({ ...e, seed: false })), state.calls.filter((c) => !c.seed));
  return true;
}

function applyCalendar(data) {
  const events = data?.events || [];
  state.calendar = events;
  return events.length > 0;
}

async function hydrate() {
  setStreamStatus("syncing");
  state.stream = "syncing";
  $("timelineMeta").textContent = "";

  const cachedScore = readCache("/api/catalyst-scorecard");
  const cachedJournal = readCache("/api/catalyst-journal");
  const cachedEntries = readCache("/api/catalyst-journal/entries?limit=200");
  const cachedCal = readCache("/api/catalyst-calendar?days_ahead=120");
  if (cachedScore?.data) applyScorecard(cachedScore.data);
  if (cachedJournal?.data) applyScorecard(cachedJournal.data);
  if (cachedEntries?.data) applyEntries(cachedEntries.data);
  if (cachedCal?.data) applyCalendar(cachedCal.data);
  paintAll();

  const [scoreR, journalR, entriesR, callsR, calR, impactR, bookR] = await Promise.all([
    apiFetch("/api/catalyst-scorecard", { timeoutMs: 6000 }),
    apiFetch("/api/catalyst-journal", { timeoutMs: 6000 }),
    apiFetch("/api/catalyst-journal/entries?limit=200", { timeoutMs: 6000 }),
    apiFetch("/api/catalyst-journal/calls?limit=200", { timeoutMs: 6000 }),
    apiFetch("/api/catalyst-calendar?days_ahead=120", { timeoutMs: 6000 }),
    apiFetch("/api/catalyst-impact", { timeoutMs: 6000 }),
    apiFetch("/api/book/journal", { timeoutMs: 6000 }),
  ]);

  let live = false;
  if (scoreR.ok && scoreR.data) live = applyScorecard(scoreR.data) || live;
  else if (journalR.ok && journalR.data) live = applyScorecard(journalR.data) || live;
  if (entriesR.ok && entriesR.data) live = applyEntries(entriesR.data) || live;
  if (callsR.ok && callsR.data) live = applyEntries(callsR.data) || live;
  if (calR.ok && calR.data) live = applyCalendar(calR.data) || live;
  if (impactR.ok && Array.isArray(impactR.data?.items)) {
    for (const item of impactR.data.items) {
      const call = state.calls.find((c) => c.ticker === String(item.ticker || "").toUpperCase());
      if (call && item.title && !call.notes) call.notes = item.title;
    }
  }
  if (bookR.ok && Array.isArray(bookR.data?.tickers)) {
    for (const row of bookR.data.tickers) {
      const call = state.calls.find((c) => c.ticker === String(row.symbol || row.ticker || "").toUpperCase());
      if (call && row.thesis && !call.notes) call.notes = row.thesis;
    }
  }

  if (!live && !state.calls.length) {
    state.calls = [];
  }
  state.stream = live ? "live" : "cached";
  setStreamStatus(live ? "live" : "cached");
  paintAll();
}

function bindUi() {
  $("journalFilters").querySelectorAll(".chip").forEach((chip) => {
    chip.addEventListener("click", () => {
      $("journalFilters").querySelectorAll(".chip").forEach((c) => c.classList.remove("active"));
      chip.classList.add("active");
      state.filter = chip.dataset.filter;
      renderLedger();
    });
  });
  $("ledgerSearch").addEventListener("input", (e) => {
    state.query = e.target.value;
    renderLedger();
  });
  $("ledgerTable").querySelectorAll("th[data-sort]").forEach((th) => {
    th.addEventListener("click", () => {
      const key = th.dataset.sort;
      if (state.sortKey === key) state.sortAsc = !state.sortAsc;
      else {
        state.sortKey = key;
        state.sortAsc = true;
      }
      renderLedger();
    });
  });
  $("newCallBtn").addEventListener("click", () => {
    document.querySelector("#discretionaryCallHost input[name=ticker]")?.focus();
  });

  window.addEventListener("keydown", (e) => {
    if (isPaletteOpen()) return;
    const tag = (e.target && e.target.tagName) || "";
    const typing = tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT";
    if (typing) return;
    if (e.key === "n" || e.key === "N") {
      e.preventDefault();
      document.querySelector("#discretionaryCallHost input[name=ticker]")?.focus();
    } else if (e.key === "j" || e.key === "ArrowDown") {
      const rows = filteredCalls();
      const i = Math.max(0, rows.findIndex((c) => c.id === state.selectedId));
      state.selectedId = rows[Math.min(rows.length - 1, i + 1)]?.id || state.selectedId;
      renderLedger();
    } else if (e.key === "k" || e.key === "ArrowUp") {
      const rows = filteredCalls();
      const i = Math.max(0, rows.findIndex((c) => c.id === state.selectedId));
      state.selectedId = rows[Math.max(0, i - 1)]?.id || state.selectedId;
      renderLedger();
    } else if (e.key === "Enter") {
      state.expandedId = state.expandedId === state.selectedId ? null : state.selectedId;
      renderLedger();
    }
  });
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

mountHeader({
  activePage: "journal",
  getTickers: () => state.calls.map((c) => ({ ticker: c.ticker, sub: c.catalyst })),
  actions: [
    { label: "New call", sub: "", run: () => document.querySelector("#discretionaryCallHost input[name=ticker]")?.focus() },
    { label: "Open", sub: "", run: () => { state.filter = "open"; paintAll(); } },
    { label: "Resolved", sub: "", run: () => { state.filter = "resolved"; paintAll(); } },
  ],
});
watchRegimeChrome();

bindUi();
paintAll();
void hydrate();

const deepTicker = (new URLSearchParams(window.location.search).get("ticker") || "").toUpperCase().replace(/[^A-Z0-9.-]/g, "");
mountCallForm("discretionaryCallHost", { ticker: deepTicker, formId: "journalCallForm", onLogged: () => { void hydrate(); } });
void mountScorecard("discretionaryScoreHost");
