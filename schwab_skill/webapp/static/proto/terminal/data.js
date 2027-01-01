/* Data Streams Health & Filing Intel -- seed-first, live hydrate. Read-only. */

import {
  apiFetch,
  escapeHtml,
  formatAge,
  formatDate,
  formatInt,
  formatMoney,
  mountHeader,
  peekCache,
  registerPaletteTickers,
  setSyncState,
} from "./kit.js";

const CORE = [
  { id: "price_cache", name: "Price Bars / OHLCV", source: "Local daily + compact cache", healthIds: [], maxAgeH: 36 },
  { id: "form4_insiders", name: "SEC Form 4 Insiders", source: "SEC EDGAR Form 4", healthIds: ["form4"], maxAgeH: 168 },
  { id: "xbrl_fundamentals", name: "SEC Fundamentals / XBRL", source: "SEC companyfacts / XBRL", healthIds: ["xbrl", "companyfacts"], maxAgeH: 192 },
  { id: "form13f_holdings", name: "SEC 13F Institutions", source: "SEC 13F data sets", healthIds: ["form13f"], maxAgeH: 2400 },
  { id: "sic_directory", name: "Company Profiles", source: "EDGAR SIC + submissions", healthIds: [], maxAgeH: 720 },
  { id: "filing_intel", name: "Filing Intel / EDGAR 8-K", source: "Filing Intel store", healthIds: ["filing_intel"], maxAgeH: 72 },
  { id: "ready_bench_catalyst", name: "Ready Bench & Briefs", source: "Watchlist + catalyst journal", healthIds: [], maxAgeH: 720 },
  { id: "macro_canonical", name: "Macro / IWM Regime", source: "Macro canonical + IWM gate", healthIds: ["macro_canonical", "fred"], maxAgeH: 1080 },
];

const SEED_STREAMS = [
  { id: "price_cache", status: "healthy", rows: 1842, as_of: "2026-12-31", feeds: ["Ticker Hub", "Scanner"], next_action: "", pit_safe: true },
  { id: "form4_insiders", status: "healthy", rows: 416, as_of: "2026-12-30", feeds: ["Ticker Hub", "Synapses"], next_action: "", pit_safe: true },
  { id: "xbrl_fundamentals", status: "healthy", rows: 508, as_of: "2026-12-28", feeds: ["Ticker Hub", "Research Desk"], next_action: "", pit_safe: true },
  { id: "form13f_holdings", status: "stale", rows: 92, as_of: "2026-11-14", feeds: ["Ticker Hub"], next_action: "Quarterly lag", pit_safe: true },
  { id: "sic_directory", status: "healthy", rows: 612, as_of: "2026-12-20", feeds: ["Ticker Hub", "Signal Lab"], next_action: "", pit_safe: false },
  { id: "filing_intel", status: "healthy", rows: 1284, as_of: "2026-12-31", feeds: ["Filing Intel", "Ticker Hub"], next_action: "", pit_safe: true },
  { id: "ready_bench_catalyst", status: "healthy", rows: 24, as_of: "2026-12-30", feeds: ["Catalyst Journal"], next_action: "", pit_safe: true },
  { id: "macro_canonical", status: "healthy", rows: 5, as_of: "2026-12-19", feeds: ["Research Desk"], next_action: "", pit_safe: false },
];

const SEED_EVENTS = [
  { ticker: "ETON", form: "8-K", event_date: "2026-12-30", source: "8k", change_type: "catalyst", direction: "positive", severity: 4, summary: "Libervant PDUFA calendar update -- material catalyst window.", counts_as_catalyst: true, catalyst_tier: 1 },
  { ticker: "KLIC", form: "8-K", event_date: "2026-12-29", source: "8k", change_type: "earnings", direction: "neutral", severity: 3, summary: "Item 2.02 results filed; next print estimated early Feb.", counts_as_catalyst: true, catalyst_tier: 2 },
  { ticker: "VCEL", form: "4", event_date: "2026-12-29", source: "form4", change_type: "insider", direction: "positive", severity: 2, summary: "Open-market insider buy cluster on Form 4.", counts_as_catalyst: false },
  { ticker: "PEGA", form: "10-Q", event_date: "2026-12-22", source: "10q", change_type: "periodic", direction: "neutral", severity: 2, summary: "Quarterly XBRL: revenue mix shift, margins stable.", counts_as_catalyst: false },
  { ticker: "QNST", form: "8-K", event_date: "2026-12-18", source: "8k", change_type: "financing", direction: "negative", severity: 4, summary: "ATM / financing disclosure -- dilution risk flag.", counts_as_catalyst: false, tags_json: ["dilution"] },
  { ticker: "USLM", form: "10-K", event_date: "2026-12-12", source: "10k", change_type: "periodic", direction: "positive", severity: 3, summary: "Annual filing: FCF positive, floor-screen ready.", counts_as_catalyst: true },
  { ticker: "NTCT", form: "8-K", event_date: "2026-12-11", source: "8k", change_type: "guidance", direction: "positive", severity: 3, summary: "Guidance raise on networking demand.", counts_as_catalyst: true },
  { ticker: "DCTH", form: "4", event_date: "2026-12-09", source: "form4", change_type: "insider", direction: "neutral", severity: 1, summary: "Tax-withholding Form 4; low signal.", counts_as_catalyst: false },
];

const SEED_STATUS = {
  enabled: true,
  counts: { companies: 612, universe: 180, filings: 1284, events: 946, fallback_events: 38, ai_summary_events: 210 },
  llm_budget: { calls: 42, usd: 0.18, max_usd: 1, max_calls: 400 },
  last_run_times: { nightly: { finished_at: "2026-12-31T04:12:00", status: "ok" } },
  last_runs: [{ job: "nightly", status: "ok", finished_at: "2026-12-31T04:12:00", filings_new: 17 }],
};

const SEED_FLOOR = {
  screen_date: "2026-12-31",
  rows: [
    { ticker: "ETON", tier: "ready", score: 82, pct_above_floor: 14.2, role: "bench", action: "starter" },
    { ticker: "USLM", tier: "ready", score: 76, pct_above_floor: 9.1, role: "bench", action: "hold" },
    { ticker: "KLIC", tier: "base_watch", score: 61, pct_above_floor: 4.4, role: "watch", action: "watch" },
    { ticker: "PEGA", tier: "ready", score: 74, pct_above_floor: 11.0, role: "bench", action: "starter" },
    { ticker: "QNST", tier: "base_watch", score: 58, pct_above_floor: 3.2, role: "watch", action: "watch" },
  ],
};

const SEED_WATCH = {
  bench: [
    { ticker: "ETON", role: "bench" }, { ticker: "KLIC", role: "bench" }, { ticker: "USLM", role: "bench" },
    { ticker: "NTCT", role: "bench" }, { ticker: "PEGA", role: "bench" }, { ticker: "PLAB", role: "bench" },
  ],
  watch: [{ ticker: "QNST", role: "watch" }, { ticker: "VCEL", role: "watch" }, { ticker: "DCTH", role: "watch" }],
};

const SEED_HB = {
  missed_count: 0,
  jobs: [
    { id: "morning_scan", label: "Morning scan", status: "ok", last_success: "2026-12-31T14:32:00" },
    { id: "afternoon_scan", label: "3:25 PM CT scan", status: "ok", last_success: "2026-12-31T21:26:00" },
    { id: "tab_agent_digest", label: "Tab-agent digest", status: "waiting", last_success: "2026-12-30T22:04:00" },
  ],
};

const SEED_OS = {
  level: "green",
  auth: { status: "ok", usable: true, hours_until_expiry: 86 },
  bars: { last_bar_date: "2026-12-31", label: "Bars current", level: "green", stale_trading_days: 0 },
};

const SEED_PROVIDER = { active_provider: "schwab", tripped: false, schwab_error_rate_pct: 0.4 };

const COL_LABELS = {
  ticker: "Ticker",
  verdict: "Verdict",
  reason_line: "Reason",
  q1_capital_flow: "Flow",
  q2_price_action: "Price",
  q3_catalyst: "Catalyst",
  q4_business_inflect: "Business",
  is_bench: "Bench",
  as_of: "As of",
  source_available_at: "Available",
  time_right: "As of",
  missing_or_stale_streams: "Stream issues",
  row_count: "Rows",
  last_check: "Checked",
  date_range: "Range",
};

const state = {
  streams: SEED_STREAMS.map(normalizeSeedStream),
  selected: "price_cache",
  events: SEED_EVENTS.map(normalizeEvent),
  filter: "all",
  search: "",
  sortKey: "event_date",
  sortAsc: false,
  fiStatus: SEED_STATUS,
  floor: SEED_FLOOR,
  watch: SEED_WATCH,
  heartbeat: SEED_HB,
  osHealth: SEED_OS,
  provider: SEED_PROVIDER,
  dataHealth: null,
  liveHits: 0,
  liveTried: 0,
};

function $(safe) { return document.getElementById(safe); }

function isBlank(v) {
  if (v == null) return true;
  const s = String(v).trim();
  if (!s) return true;
  const low = s.toLowerCase();
  return low === "-" || low === "--" || low === "unknown" || low === "missing" || low === "n/a" || low === "null" || low === "undefined" || low === "none";
}

function shown(v) {
  return isBlank(v) ? "" : String(v);
}

function humanizeKey(key) {
  const raw = String(key || "");
  if (COL_LABELS[raw]) return COL_LABELS[raw];
  return raw.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

function platformStatus(raw) {
  const s = String(raw || "").toLowerCase();
  if (s === "live" || s === "fresh" || s === "ok" || s === "healthy") return "healthy";
  if (s === "stale" || s === "aging" || s === "warn") return "stale";
  if (s === "uncached" || s === "no_data" || s === "missing") return "missing";
  if (s === "fail_closed" || s === "error" || s === "bad" || s === "degraded") return "degraded";
  return "stale";
}

function healthTone(row) {
  if (!row) return null;
  if (row.tone === "ok" || row.freshness === "fresh") return "healthy";
  if (row.tone === "warn" || row.freshness === "aging") return "stale";
  if (row.freshness === "no_data") return "missing";
  return "degraded";
}

function worse(a, b) {
  const rank = { healthy: 0, stale: 1, missing: 2, degraded: 3 };
  if (!a) return b;
  if (!b) return a;
  return (rank[b] || 0) > (rank[a] || 0) ? b : a;
}

function normalizeSeedStream(s) {
  const meta = CORE.find((c) => c.id === s.id) || {};
  return {
    id: s.id,
    name: meta.name || s.id,
    source: meta.source || "",
    status: s.status,
    rows: s.rows,
    as_of: s.as_of,
    feeds: s.feeds || [],
    next_action: s.next_action || "",
    pit_safe: s.pit_safe,
    maxAgeH: meta.maxAgeH || 72,
    detail: s.next_action || "",
  };
}

function formOf(ev) {
  const raw = String(ev.form || ev.form_type || ev.source || "").toUpperCase();
  if (raw.includes("10-K") || raw === "10K") return "10-K";
  if (raw.includes("10-Q") || raw === "10Q") return "10-Q";
  if (raw.includes("8-K") || raw === "8K") return "8-K";
  if (raw === "4" || raw.includes("FORM 4") || raw.includes("FORM4")) return "4";
  return raw || "";
}

function signalOf(ev) {
  const dir = String(ev.direction || "").toLowerCase();
  const blob = `${ev.change_type || ""} ${ev.summary || ""} ${(ev.tags_json || []).join(" ")}`.toLowerCase();
  if (dir === "negative" || /dilut|financ|offering|atm|shelf/.test(blob)) {
    return { label: "DILUTION / RISK", cls: "sig-bear" };
  }
  if (dir === "positive" || ev.counts_as_catalyst) return { label: "BULLISH", cls: "sig-bull" };
  return { label: "NEUTRAL", cls: "sig-neut" };
}

function normalizeEvent(ev) {
  const form = formOf(ev);
  const sig = signalOf(ev);
  return {
    ticker: String(ev.ticker || "").toUpperCase(),
    form,
    event_date: ev.event_date || ev.filed || "",
    source: ev.source || "",
    change_type: ev.change_type || "",
    direction: ev.direction || "neutral",
    severity: Number(ev.severity || 1),
    summary: ev.summary || ev.headline || "",
    counts_as_catalyst: Boolean(ev.counts_as_catalyst),
    catalyst_tier: ev.catalyst_tier,
    tags_json: ev.tags_json || [],
    signal: sig.label,
    signalCls: sig.cls,
  };
}

function mergeStreams(platform, health, osHealth, iwm) {
  const pMap = Object.fromEntries((platform?.streams || []).map((r) => [r.id, r]));
  const hMap = Object.fromEntries((health?.streams || []).map((r) => [r.id, r]));
  return CORE.map((meta, i) => {
    const seed = SEED_STREAMS[i];
    const p = pMap[meta.id];
    const healthRows = meta.healthIds.map((id) => hMap[id]).filter(Boolean);
    let status = p ? platformStatus(p.status) : seed.status;
    for (const hr of healthRows) status = worse(status, healthTone(hr));
    if (meta.id === "price_cache" && osHealth?.bars) {
      const lvl = osHealth.bars.level;
      if (lvl === "red") status = worse(status, "degraded");
      else if (lvl === "amber") status = worse(status, "stale");
    }
    if (meta.id === "macro_canonical" && iwm && iwm.status && iwm.status !== "ok") {
      status = worse(status, "stale");
    }
    const rows = Number(
      p?.coverage_count ?? healthRows.find((h) => h.row_count != null)?.row_count ?? seed.rows,
    );
    const asOf = p?.as_of || healthRows.find((h) => h.as_of || h.last_refresh)?.as_of
      || healthRows.find((h) => h.last_refresh)?.last_refresh
      || (meta.id === "price_cache" ? osHealth?.bars?.last_bar_date : null)
      || (meta.id === "macro_canonical" ? iwm?.as_of : null)
      || seed.as_of;
    return {
      id: meta.id,
      name: meta.name,
      source: meta.source,
      status,
      rows: Number.isFinite(rows) ? rows : seed.rows,
      as_of: asOf,
      feeds: p?.feeds || seed.feeds,
      next_action: p?.next_action || healthRows[0]?.detail || seed.next_action,
      pit_safe: p?.pit_safe ?? seed.pit_safe,
      maxAgeH: meta.maxAgeH,
      detail: p?.why_it_matters || healthRows[0]?.detail || seed.next_action,
      category: p?.category || "",
    };
  });
}

function benchSet() {
  return new Set((state.watch?.bench || []).map((r) => String(r.ticker).toUpperCase()));
}

function filteredEvents() {
  const q = state.search.trim().toUpperCase();
  const bench = benchSet();
  let list = [...state.events];
  if (q) list = list.filter((e) => e.ticker.includes(q));
  if (state.filter === "material") list = list.filter((e) => e.severity >= 3 || e.counts_as_catalyst);
  else if (state.filter === "8k") list = list.filter((e) => e.form === "8-K");
  else if (state.filter === "periodic") list = list.filter((e) => e.form === "10-K" || e.form === "10-Q");
  else if (state.filter === "form4") list = list.filter((e) => e.form === "4");
  else if (state.filter === "dilution") {
    list = list.filter((e) => e.signalCls === "sig-bear" || /dilut|financ/.test(`${e.change_type} ${e.summary}`.toLowerCase()));
  } else if (state.filter === "bench") list = list.filter((e) => bench.has(e.ticker));
  list.sort((a, b) => {
    const av = a[state.sortKey] ?? "";
    const bv = b[state.sortKey] ?? "";
    const cmp = typeof av === "number" && typeof bv === "number" ? av - bv : String(av).localeCompare(String(bv));
    return state.sortAsc ? cmp : -cmp;
  });
  return list;
}

function renderKpis() {
  const healthy = state.streams.filter((s) => s.status === "healthy").length;
  const total = state.streams.length;
  $("kpiHealthy").textContent = `${healthy} / ${total}`;
  $("kpiHealthySub").textContent = healthy === total ? "" : `${total - healthy} need attention`;
  const card = $("kpiHealthy").closest(".kpi-card");
  card.classList.remove("kpi-emerald", "kpi-amber", "kpi-crimson");
  card.classList.add(healthy === total ? "kpi-emerald" : healthy >= total - 1 ? "kpi-amber" : "kpi-crimson");

  const rows = state.streams.reduce((n, s) => n + (Number(s.rows) || 0), 0);
  $("kpiRows").textContent = formatInt(rows);

  const dated = state.streams.filter((s) => s.as_of).map((s) => ({ id: s.id, t: new Date(String(s.as_of).slice(0, 10) + "T00:00:00").getTime(), as_of: s.as_of }));
  dated.sort((a, b) => b.t - a.t);
  if (dated.length) {
    $("kpiAge").textContent = `${formatAge(dated[0].as_of)} / ${formatAge(dated[dated.length - 1].as_of)}`;
    $("kpiAgeSub").textContent = `${formatDate(dated[0].as_of)} to ${formatDate(dated[dated.length - 1].as_of)}`;
  } else {
    $("kpiAge").textContent = "";
    $("kpiAgeSub").textContent = "";
  }

  const c = state.fiStatus?.counts || {};
  $("kpiFi").textContent = `${formatInt(c.universe ?? c.companies ?? 0)} / ${formatInt(c.filings ?? 0)}`;
  $("kpiFiSub").textContent = `${formatInt(c.events ?? state.events.length)} events`;

  const missed = Number(state.heartbeat?.missed_count || 0);
  const alive = missed === 0;
  $("kpiHb").textContent = alive ? "ALIVE" : "STALE";
  $("kpiHbSub").textContent = alive ? "" : `${missed} missed`;
  const hbCard = $("kpiHbCard");
  hbCard.classList.remove("kpi-emerald", "kpi-amber", "kpi-crimson");
  hbCard.classList.add(alive ? "kpi-emerald" : "kpi-amber");
}

function renderStreams() {
  $("streamsGrid").innerHTML = state.streams.map((s) => `
    <article class="stream-card ${s.status}${state.selected === s.id ? " selected" : ""}" data-id="${escapeHtml(s.id)}">
      <div class="sc-top">
        <div>
          <div class="sc-name">${escapeHtml(s.name)}</div>
          <span class="sc-src">${escapeHtml(s.source)}</span>
        </div>
        <span class="led ${s.status}" title="${escapeHtml(s.status)}"></span>
      </div>
      <div class="sc-count mono">${formatInt(s.rows)}</div>
      <div class="sc-count-lbl">ROWS</div>
      <div class="sc-foot">
        ${s.as_of ? `<span class="mono">${escapeHtml(formatDate(s.as_of))}</span>` : ""}
        ${s.as_of ? `<span class="age-pill">${escapeHtml(formatAge(s.as_of))}</span>` : ""}
        <span class="status-pill ${s.status}">${escapeHtml(s.status.toUpperCase())}</span>
      </div>
    </article>`).join("");
  $("streamsGrid").querySelectorAll(".stream-card").forEach((el) => {
    el.addEventListener("click", () => {
      state.selected = el.dataset.id;
      renderStreams();
      renderDetail();
    });
  });
}

function renderDetail() {
  const s = state.streams.find((x) => x.id === state.selected);
  const bar = $("detailBar");
  if (!s) {
    bar.classList.remove("open");
    return;
  }
  bar.classList.add("open");
  const note = shown(s.next_action || s.detail || "");
  bar.innerHTML = `
    <div>
      <h3>${escapeHtml(s.name)}</h3>
      <div class="detail-meta mono">
        <span>STATUS <strong class="status-pill ${s.status}">${escapeHtml(s.status.toUpperCase())}</strong></span>
        <span>ROWS <strong>${formatInt(s.rows)}</strong></span>
        ${s.as_of ? `<span>AS OF <strong>${escapeHtml(formatDate(s.as_of))}</strong></span>` : ""}
        ${s.as_of ? `<span>AGE <strong>${escapeHtml(formatAge(s.as_of))}</strong></span>` : ""}
      </div>
    </div>
    <div class="detail-feeds">${(s.feeds || []).map((f) => `<span class="chip">${escapeHtml(f)}</span>`).join("")}</div>
    ${note ? `<div class="detail-meta">${escapeHtml(note)}</div>` : ""}`;
}

function renderEvents() {
  const rows = filteredEvents();
  const body = $("eventsBody");
  if (!rows.length) {
    body.innerHTML = `<tr><td colspan="5"><span class="empty-badge">No events</span></td></tr>`;
    $("eventCards").innerHTML = `<div class="empty-badge">No events</div>`;
    return;
  }
  body.innerHTML = rows.map((e) => `
    <tr data-ticker="${escapeHtml(e.ticker)}">
      <td><a class="ticker-link mono" href="/ticker/${encodeURIComponent(e.ticker)}">${escapeHtml(e.ticker)}</a></td>
      <td>${e.form ? `<span class="form-pill">${escapeHtml(e.form)}</span>` : ""}</td>
      <td class="mono">${e.event_date ? escapeHtml(formatDate(e.event_date)) : ""}</td>
      <td class="${e.signalCls} mono">${escapeHtml(e.signal)}</td>
      <td class="summary"${e.summary ? ` title="${escapeHtml(e.summary)}"` : ""}>${escapeHtml(e.summary)}</td>
    </tr>`).join("");
  $("eventCards").innerHTML = rows.map((e) => `
    <article class="event-card">
      <div class="ec-top">
        <a class="ticker-link mono" href="/ticker/${encodeURIComponent(e.ticker)}">${escapeHtml(e.ticker)}</a>
        ${e.form ? `<span class="form-pill">${escapeHtml(e.form)}</span>` : ""}
        <span class="mono">${e.event_date ? escapeHtml(formatDate(e.event_date)) : ""}</span>
      </div>
      <div class="${e.signalCls} mono" style="margin-top:4px;font-size:11px">${escapeHtml(e.signal)}</div>
      ${e.summary ? `<p class="ec-sum">${escapeHtml(e.summary)}</p>` : ""}
    </article>`).join("");
}

function statCell(label, value) {
  if (isBlank(value) && value !== 0) return "";
  return `<div class="stat-cell"><span>${escapeHtml(label)}</span><strong class="mono">${escapeHtml(String(value))}</strong></div>`;
}

function renderSide() {
  const st = state.fiStatus || {};
  const c = st.counts || {};
  const budget = st.llm_budget || {};
  const last = (st.last_runs && st.last_runs[0]) || {};
  const nightly = st.last_run_times?.nightly || last;
  $("fiEnabled").textContent = st.enabled === false ? "OFF" : "ON";
  $("fiStats").innerHTML = [
    statCell("EVENTS", c.events != null ? formatInt(c.events) : ""),
    statCell("AI SUMMARIES", c.ai_summary_events != null ? formatInt(c.ai_summary_events) : ""),
    (c.fallback_events != null || budget.max_calls != null)
      ? statCell("FALLBACK", `${formatInt(c.fallback_events || 0)} / ${formatInt(budget.max_calls || 0)}`)
      : "",
    (budget.usd != null || budget.max_usd != null)
      ? statCell("LLM BUDGET", `${formatMoney(budget.usd)} / ${formatMoney(budget.max_usd)}`)
      : "",
    statCell("LAST RUN", nightly.finished_at || last.finished_at ? formatDate(nightly.finished_at || last.finished_at) : ""),
    statCell("NEW FILINGS", last.filings_new != null ? formatInt(last.filings_new) : ""),
  ].join("");

  const floorRows = (state.floor?.rows || []).slice(0, 8);
  if (!floorRows.length) {
    $("floorList").innerHTML = "";
  } else {
    $("floorList").innerHTML = floorRows.map((r) => {
      const tier = String(r.tier || "");
      const cls = tier === "ready" ? "tier-ready" : tier === "fail" ? "tier-fail" : "tier-watch";
      const score = r.score != null ? Number(r.score).toFixed(0) : "";
      return `<div class="floor-row">
        <a class="ticker-link mono" href="/ticker/${encodeURIComponent(r.ticker)}">${escapeHtml(r.ticker)}</a>
        ${tier ? `<span class="${cls} mono">${escapeHtml(tier.replace("_", " ").toUpperCase())}</span>` : ""}
        ${score ? `<span class="mono">${score}</span>` : ""}
      </div>`;
    }).join("");
  }

  const pills = [
    ...(state.watch?.bench || []).map((r) => ({ ...r, role: "bench" })),
    ...(state.watch?.watch || []).map((r) => ({ ...r, role: "watch" })),
  ];
  $("watchPills").innerHTML = pills.length
    ? pills.map((r) => `<a class="watch-pill ${r.role}" href="/ticker/${encodeURIComponent(r.ticker)}">${escapeHtml(r.ticker)}</a>`).join("")
    : "";

  const auth = state.osHealth?.auth || {};
  const bars = state.osHealth?.bars || {};
  const fiStream = state.streams.find((s) => s.id === "filing_intel");
  const jobs = (state.heartbeat?.jobs || []).slice(0, 4);
  const prov = state.provider || {};
  const rows = [];
  if (auth.usable === true || (auth.status && !isBlank(auth.status))) {
    rows.push({ k: "Schwab auth", v: auth.usable ? "USABLE" : String(auth.status).toUpperCase(), cls: auth.usable ? "hb-ok" : "hb-miss" });
  }
  const barVal = bars.label || bars.last_bar_date || "";
  if (barVal) {
    rows.push({ k: "Price bars", v: barVal, cls: bars.level === "green" ? "hb-ok" : bars.level === "amber" ? "hb-wait" : "hb-miss" });
  }
  if (fiStream?.status) {
    rows.push({ k: "SEC EDGAR", v: fiStream.status.toUpperCase(), cls: fiStream.status === "healthy" ? "hb-ok" : fiStream.status === "stale" ? "hb-wait" : "hb-miss" });
  }
  if (prov.active_provider) {
    rows.push({
      k: "Provider",
      v: `${String(prov.active_provider).toUpperCase()}${prov.tripped ? " TRIPPED" : ""}`,
      cls: prov.tripped ? "hb-miss" : "hb-ok",
    });
  }
  for (const j of jobs) {
    if (!j.label) continue;
    const age = j.last_success ? formatAge(j.last_success) : "";
    rows.push({
      k: j.label,
      v: `${String(j.status || "").toUpperCase()}${age ? " " + age : ""}`,
      cls: j.status === "ok" ? "hb-ok" : j.status === "missed" ? "hb-miss" : "hb-wait",
    });
  }
  $("providerRows").innerHTML = rows.map((r) =>
    `<div class="hb-row"><span>${escapeHtml(r.k)}</span><span class="mono ${r.cls}">${escapeHtml(r.v)}</span></div>`,
  ).join("");
}

function renderDataVerdict() {
  const pill = $("dataVerdictPill");
  const reason = $("dataVerdictReason");
  if (!pill || !reason) return;
  const total = state.streams.length;
  const healthy = state.streams.filter((s) => s.status === "healthy").length;
  const missed = Number(state.heartbeat?.missed_count || 0);
  if (!total) {
    pill.textContent = "CHECKING";
    pill.className = "ol-verdict-pill watch";
    reason.textContent = "";
    return;
  }
  const ok = healthy === total && missed === 0;
  pill.textContent = ok ? "HEALTHY" : "ATTENTION";
  pill.className = "ol-verdict-pill " + (ok ? "ok" : "watch");
  reason.textContent = ok
    ? ""
    : (total - healthy) + " of " + total + " streams" + (missed ? ", " + missed + " job" + (missed === 1 ? "" : "s") + " missed" : "");
}

function renderAll() {
  renderDataVerdict();
  renderKpis();
  renderStreams();
  renderDetail();
  renderEvents();
  renderSide();
}

function applyCached() {
  const plat = peekCache("/api/platform/data-health")?.data;
  const health = peekCache("/api/data/health")?.data;
  const osH = peekCache("/api/os/data-health")?.data;
  const iwm = peekCache("/api/iwm-gate")?.data;
  if (plat || health) state.streams = mergeStreams(plat, health, osH, iwm);
  const ev = peekCache("/api/filing-intel/events?limit=40")?.data;
  if (ev?.events?.length) state.events = ev.events.map(normalizeEvent);
  const st = peekCache("/api/filing-intel/status")?.data;
  if (st) state.fiStatus = st;
  const fl = peekCache("/api/filing-intel/floor-screen")?.data;
  if (fl) state.floor = fl;
  const wl = peekCache("/api/filing-intel/watchlist")?.data;
  if (wl) state.watch = wl;
  const hb = peekCache("/api/job-heartbeat")?.data;
  if (hb) state.heartbeat = hb;
  if (osH) state.osHealth = osH;
  const pr = peekCache("/api/data-provider/status")?.data;
  if (pr) state.provider = pr;
}

async function hydrate() {
  setSyncState("SYNCING");
  const detailsEl = document.getElementById("dataDetailsWrap");
  const wantSecondary = !detailsEl || detailsEl.open;
  const primaryUrls = [
    "/api/data/health",
    "/api/platform/data-health",
    "/api/job-heartbeat",
    "/api/iwm-gate",
  ];
  const secondaryUrls = [
    "/api/filing-intel/status",
    "/api/filing-intel/events?limit=40",
    "/api/filing-intel/floor-screen",
    "/api/filing-intel/watchlist",
    "/api/data-provider/status",
  ];
  const urls = wantSecondary ? [...primaryUrls, ...secondaryUrls] : primaryUrls;
  if (detailsEl && !detailsEl._lazyBound) {
    detailsEl._lazyBound = true;
    detailsEl.addEventListener("toggle", () => {
      if (detailsEl.open && !detailsEl._loaded) {
        detailsEl._loaded = true;
        hydrate();
      }
    });
  }
  state.liveTried = urls.length;
  const results = await Promise.all(urls.map((u) => apiFetch(u, { timeoutMs: 12000 })));
  const bag = Object.fromEntries(urls.map((u, i) => [u, results[i]]));
  state.liveHits = results.filter((r) => r && r.ok && r.data).length;

  const plat = bag["/api/platform/data-health"];
  const health = bag["/api/data/health"];
  const osH = bag["/api/os/data-health"];
  const iwm = bag["/api/iwm-gate"];
  if ((plat?.ok && plat.data) || (health?.ok && health.data) || (osH?.ok && osH.data)) {
    state.streams = mergeStreams(plat?.data, health?.data, osH?.data, iwm?.data);
  }
  if (health?.ok) state.dataHealth = health.data;
  if (osH?.ok && osH.data) state.osHealth = osH.data;

  const ev = bag["/api/filing-intel/events?limit=40"];
  if (ev?.ok && Array.isArray(ev.data?.events)) {
    state.events = ev.data.events.length ? ev.data.events.map(normalizeEvent) : [];
  }
  const st = bag["/api/filing-intel/status"];
  if (st?.ok && st.data) state.fiStatus = st.data;
  const fl = bag["/api/filing-intel/floor-screen"];
  if (fl?.ok && fl.data) state.floor = fl.data;
  const wl = bag["/api/filing-intel/watchlist"];
  if (wl?.ok && wl.data) state.watch = wl.data;
  const hb = bag["/api/job-heartbeat"];
  if (hb?.ok && hb.data) state.heartbeat = hb.data;
  const pr = bag["/api/data-provider/status"];
  if (pr?.ok && pr.data) state.provider = pr.data;

  registerPaletteTickers(state.events.map((e) => e.ticker));
  renderAll();
  setSyncState(state.liveHits ? "LIVE" : "CACHED");
}

function bindUi() {
  $("eventFilters").querySelectorAll(".chip").forEach((c) => {
    c.addEventListener("click", () => {
      $("eventFilters").querySelectorAll(".chip").forEach((x) => x.classList.remove("active"));
      c.classList.add("active");
      state.filter = c.dataset.filter;
      renderEvents();
    });
  });
  $("eventSearch").addEventListener("input", (e) => {
    state.search = e.target.value;
    renderEvents();
  });
  $("eventsTable").querySelectorAll("th[data-sort]").forEach((th) => {
    th.addEventListener("click", () => {
      const key = th.dataset.sort;
      if (state.sortKey === key) state.sortAsc = !state.sortAsc;
      else {
        state.sortKey = key;
        state.sortAsc = key === "ticker" || key === "form";
      }
      renderEvents();
    });
  });
  window.addEventListener("ol-refresh", () => { hydrate(); });
}

mountHeader({ activePage: "data" });
applyCached();
renderAll();
bindUi();
registerPaletteTickers(state.events.map((e) => e.ticker));
hydrate();


/* Data layer: stream health rows, verdicts, read-only query. */
function dlPill(val) {
  if (isBlank(val)) return "";
  const v = String(val).toUpperCase();
  let cls = "dl-pill-miss";
  if (v === "PASS" || v === "BUY-ELIGIBLE") cls = "dl-pill-buy";
  else if (v === "WARN" || v === "WATCH") cls = "dl-pill-watch";
  else if (v === "FAIL" || v.startsWith("AVOID")) cls = "dl-pill-avoid";
  return `<span class="dl-pill mono ${cls}">${escapeHtml(v)}</span>`;
}

async function hydrateDataLayerHealth() {
  const body = $("dlHealthBody");
  if (!body) return;
  const res = await apiFetch("/api/datalayer/health", { timeoutMs: 12000 });
  const rows = res?.ok && Array.isArray(res.data?.streams) ? res.data.streams : [];
  if (!rows.length) {
    body.innerHTML = `<tr><td colspan="6" class="mono muted"></td></tr>`;
    return;
  }
  body.innerHTML = rows.map((s) => {
    const dr = Array.isArray(s.date_range) ? shown(s.date_range[1]) : "";
    const rawIssues = (s.issues || []).map((x) => String(x));
    const shortIssue = rawIssues.length ? rawIssues[0].split(/[.;]/)[0].slice(0, 72) : "";
    const iss = escapeHtml(shortIssue);
    return `<tr>
      <td>${escapeHtml(humanizeKey(s.name || s.id || ""))}</td>
      <td class="mono">${escapeHtml(dr)}</td>
      <td class="mono">${s.row_count != null ? formatInt(s.row_count) : ""}</td>
      <td class="mono">${escapeHtml(String(s.last_check || "").replace("T", " ").slice(0, 16))}</td>
      <td>${dlPill(s.status)}</td>
      <td class="dl-issues">${iss}</td>
    </tr>`;
  }).join("");
}

async function hydrateDataLayerVerdicts(scope = "bench") {
  const body = $("verdictsBody");
  if (!body) return;
  const res = await apiFetch(`/api/datalayer/verdicts?scope=${encodeURIComponent(scope)}&limit=50`, { timeoutMs: 12000 });
  const items = res?.ok && Array.isArray(res.data?.items) ? res.data.items : [];
  if (!items.length) {
    body.innerHTML = `<tr><td colspan="7" class="mono muted"></td></tr>`;
    return;
  }
  body.innerHTML = items.map((v) => `<tr>
    <td class="mono"><a href="/ticker/${encodeURIComponent(v.ticker)}">${escapeHtml(v.ticker)}</a></td>
    <td>${dlPill(v.verdict)}</td>
    <td>${dlPill(v.q1_capital_flow)}</td>
    <td>${dlPill(v.q2_price_action)}</td>
    <td>${dlPill(v.q3_catalyst)}</td>
    <td>${dlPill(v.q4_business_inflect)}</td>
    <td class="dl-issues">${escapeHtml(shown(v.reason_line))}</td>
  </tr>`).join("");
}

async function runDataLayerQuery() {
  const input = $("dlSqlInput");
  const status = $("dlQueryStatus");
  const wrap = $("dlResultsWrap");
  if (!input || !input.value.trim()) return;
  const res = await apiFetch("/api/datalayer/query", { method: "POST", body: { sql: input.value.trim(), limit: 200 }, timeoutMs: 15000 });
  if (!res?.ok || !res.data) {
    if (status) status.textContent = res?.error || "Query failed";
    if (wrap) wrap.style.display = "none";
    return;
  }
  const d = res.data;
  if (status) status.textContent = `${d.row_count} rows`;
  $("dlResultsHead").innerHTML = `<tr>${(d.columns || []).map((c) => `<th>${escapeHtml(humanizeKey(c))}</th>`).join("")}</tr>`;
  $("dlResultsBody").innerHTML = (d.rows || []).map((r) => `<tr>${r.map((c) => `<td class="mono">${escapeHtml(c === null || c === undefined ? "" : String(c))}</td>`).join("")}</tr>`).join("");
  wrap.style.display = "block";
}

function bindDataLayerUi() {
  const scopeEl = $("verdictScope");
  if (scopeEl) {
    scopeEl.querySelectorAll(".chip").forEach((btn) => {
      btn.addEventListener("click", () => {
        scopeEl.querySelectorAll(".chip").forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        hydrateDataLayerVerdicts(btn.dataset.scope || "bench");
      });
    });
  }
  const sqlInput = $("dlSqlInput");
  if (sqlInput) {
    sqlInput.addEventListener("keydown", (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key === "Enter") { e.preventDefault(); runDataLayerQuery(); }
    });
  }
  const runBtn = $("dlRunBtn");
  if (runBtn) runBtn.addEventListener("click", runDataLayerQuery);
}

bindDataLayerUi();
hydrateDataLayerHealth();
hydrateDataLayerVerdicts("bench");
