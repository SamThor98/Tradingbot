/* Data Streams Health & Filing Intel — seed-first, live hydrate. Read-only. */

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
  { id: "price_cache", status: "healthy", rows: 1842, as_of: "2026-12-31", feeds: ["Ticker Hub", "Scanner"], next_action: "Daily bars cover the last completed session.", pit_safe: true },
  { id: "form4_insiders", status: "healthy", rows: 416, as_of: "2026-12-30", feeds: ["Ticker Hub", "Synapses"], next_action: "Form 4 coverage is cached.", pit_safe: true },
  { id: "xbrl_fundamentals", status: "healthy", rows: 508, as_of: "2026-12-28", feeds: ["Ticker Hub", "Research Desk"], next_action: "XBRL coverage is cached.", pit_safe: true },
  { id: "form13f_holdings", status: "stale", rows: 92, as_of: "2026-11-14", feeds: ["Ticker Hub"], next_action: "13F cache is inside quarterly lag.", pit_safe: true },
  { id: "sic_directory", status: "healthy", rows: 612, as_of: "2026-12-20", feeds: ["Ticker Hub", "Signal Lab"], next_action: "SIC coverage is cached.", pit_safe: false },
  { id: "filing_intel", status: "healthy", rows: 1284, as_of: "2026-12-31", feeds: ["Filing Intel", "Ticker Hub"], next_action: "Filing Intel is current enough to read events.", pit_safe: true },
  { id: "ready_bench_catalyst", status: "healthy", rows: 24, as_of: "2026-12-30", feeds: ["Catalyst Journal"], next_action: "Bench and journal rows are on file.", pit_safe: true },
  { id: "macro_canonical", status: "healthy", rows: 5, as_of: "2026-12-19", feeds: ["Research Desk"], next_action: "All five canonical macro releases are cached.", pit_safe: false },
];

const SEED_EVENTS = [
  { ticker: "ETON", form: "8-K", event_date: "2026-12-30", source: "8k", change_type: "catalyst", direction: "positive", severity: 4, summary: "Libervant PDUFA calendar update — material catalyst window.", counts_as_catalyst: true, catalyst_tier: 1 },
  { ticker: "KLIC", form: "8-K", event_date: "2026-12-29", source: "8k", change_type: "earnings", direction: "neutral", severity: 3, summary: "Item 2.02 results filed; next print estimated early Feb.", counts_as_catalyst: true, catalyst_tier: 2 },
  { ticker: "VCEL", form: "4", event_date: "2026-12-29", source: "form4", change_type: "insider", direction: "positive", severity: 2, summary: "Open-market insider buy cluster on Form 4.", counts_as_catalyst: false },
  { ticker: "PEGA", form: "10-Q", event_date: "2026-12-22", source: "10q", change_type: "periodic", direction: "neutral", severity: 2, summary: "Quarterly XBRL: revenue mix shift, margins stable.", counts_as_catalyst: false },
  { ticker: "QNST", form: "8-K", event_date: "2026-12-18", source: "8k", change_type: "financing", direction: "negative", severity: 4, summary: "ATM / financing disclosure — dilution risk flag.", counts_as_catalyst: false, tags_json: ["dilution"] },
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
  return raw || "—";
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

function freshnessPct(stream) {
  if (!stream.as_of) return 8;
  const d = new Date(String(stream.as_of).length <= 10 ? stream.as_of + "T00:00:00" : stream.as_of);
  if (Number.isNaN(d.getTime())) return 12;
  const ageH = Math.max(0, (Date.now() - d.getTime()) / 3600000);
  const pct = Math.max(6, Math.min(100, 100 - (ageH / (stream.maxAgeH || 72)) * 100));
  return Math.round(pct);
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
  $("kpiHealthySub").textContent = healthy === total ? "All core streams current" : `${total - healthy} need attention`;
  const card = $("kpiHealthy").closest(".kpi-card");
  card.classList.remove("kpi-emerald", "kpi-amber", "kpi-crimson");
  card.classList.add(healthy === total ? "kpi-emerald" : healthy >= total - 1 ? "kpi-amber" : "kpi-crimson");

  const rows = state.streams.reduce((n, s) => n + (Number(s.rows) || 0), 0);
  $("kpiRows").textContent = formatInt(rows);

  const dated = state.streams.filter((s) => s.as_of).map((s) => ({ id: s.id, t: new Date(String(s.as_of).slice(0, 10) + "T00:00:00").getTime(), as_of: s.as_of }));
  dated.sort((a, b) => b.t - a.t);
  if (dated.length) {
    $("kpiAge").textContent = `${formatAge(dated[0].as_of)} / ${formatAge(dated[dated.length - 1].as_of)}`;
    $("kpiAgeSub").textContent = `${formatDate(dated[0].as_of)} → ${formatDate(dated[dated.length - 1].as_of)}`;
  }

  const c = state.fiStatus?.counts || {};
  $("kpiFi").textContent = `${formatInt(c.universe ?? c.companies ?? 0)} / ${formatInt(c.filings ?? 0)}`;
  $("kpiFiSub").textContent = `${formatInt(c.events ?? state.events.length)} events · ${formatInt(c.companies ?? 0)} companies`;

  const missed = Number(state.heartbeat?.missed_count || 0);
  const alive = missed === 0;
  $("kpiHb").textContent = alive ? "ALIVE" : "STALE";
  $("kpiHbSub").textContent = alive ? "No missed job windows" : `${missed} missed · ${(state.heartbeat?.missed_labels || []).join(", ")}`;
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
      <div class="sc-count-lbl">ROWS / SYMBOLS</div>
      <div class="fresh-bar ${s.status}"><span style="width:${freshnessPct(s)}%"></span></div>
      <div class="sc-foot">
        <span class="mono">${escapeHtml(formatDate(s.as_of))}</span>
        <span class="age-pill">${escapeHtml(formatAge(s.as_of))}</span>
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
  bar.innerHTML = `
    <div>
      <h3>${escapeHtml(s.name)}</h3>
      <div class="detail-meta mono">
        <span>STATUS <strong class="status-pill ${s.status}">${escapeHtml(s.status.toUpperCase())}</strong></span>
        <span>ROWS <strong>${formatInt(s.rows)}</strong></span>
        <span>AS OF <strong>${escapeHtml(formatDate(s.as_of))}</strong></span>
        <span>AGE <strong>${escapeHtml(formatAge(s.as_of))}</strong></span>
        <span>PIT <strong>${s.pit_safe ? "safe" : "latest vintage"}</strong></span>
      </div>
    </div>
    <div class="detail-feeds">${(s.feeds || []).map((f) => `<span class="chip">${escapeHtml(f)}</span>`).join("")}</div>
    <div class="detail-meta">${escapeHtml(s.next_action || s.detail || "")}</div>`;
}

function renderEvents() {
  const rows = filteredEvents();
  const body = $("eventsBody");
  if (!rows.length) {
    body.innerHTML = `<tr><td colspan="5"><span class="empty-badge">NO EVENTS IN FILTER</span></td></tr>`;
    $("eventCards").innerHTML = `<div class="empty-badge">NO EVENTS IN FILTER</div>`;
    return;
  }
  body.innerHTML = rows.map((e) => `
    <tr data-ticker="${escapeHtml(e.ticker)}">
      <td><a class="ticker-link mono" href="/ticker/${encodeURIComponent(e.ticker)}">${escapeHtml(e.ticker)}</a></td>
      <td><span class="form-pill">${escapeHtml(e.form)}</span></td>
      <td class="mono">${escapeHtml(formatDate(e.event_date))}</td>
      <td class="${e.signalCls} mono">${escapeHtml(e.signal)}</td>
      <td class="summary" title="${escapeHtml(e.summary)}">${escapeHtml(e.summary)}</td>
    </tr>`).join("");
  $("eventCards").innerHTML = rows.map((e) => `
    <article class="event-card">
      <div class="ec-top">
        <a class="ticker-link mono" href="/ticker/${encodeURIComponent(e.ticker)}">${escapeHtml(e.ticker)}</a>
        <span class="form-pill">${escapeHtml(e.form)}</span>
        <span class="mono">${escapeHtml(formatDate(e.event_date))}</span>
      </div>
      <div class="${e.signalCls} mono" style="margin-top:4px;font-size:11px">${escapeHtml(e.signal)}</div>
      <p class="ec-sum">${escapeHtml(e.summary)}</p>
    </article>`).join("");
}

function renderSide() {
  const st = state.fiStatus || {};
  const c = st.counts || {};
  const budget = st.llm_budget || {};
  const last = (st.last_runs && st.last_runs[0]) || {};
  const nightly = st.last_run_times?.nightly || last;
  $("fiEnabled").textContent = st.enabled === false ? "DISABLED" : "ENABLED";
  $("fiStats").innerHTML = `
    <div class="stat-cell"><span>ANALYZED EVENTS</span><strong class="mono">${formatInt(c.events)}</strong></div>
    <div class="stat-cell"><span>AI SUMMARIES</span><strong class="mono">${formatInt(c.ai_summary_events)}</strong></div>
    <div class="stat-cell"><span>FALLBACK / CAP</span><strong class="mono">${formatInt(c.fallback_events)} / ${formatInt(budget.max_calls)}</strong></div>
    <div class="stat-cell"><span>LLM BUDGET</span><strong class="mono">${formatMoney(budget.usd)} / ${formatMoney(budget.max_usd)}</strong></div>
    <div class="stat-cell"><span>LAST RUN</span><strong class="mono">${escapeHtml(formatDate(nightly.finished_at || last.finished_at))}</strong></div>
    <div class="stat-cell"><span>FILINGS NEW</span><strong class="mono">${formatInt(last.filings_new)}</strong></div>`;

  const floorRows = (state.floor?.rows || []).slice(0, 8);
  if (!floorRows.length) {
    $("floorList").innerHTML = '<span class="empty-badge">NO FLOOR SCREEN ROWS</span>';
  } else {
    $("floorList").innerHTML = floorRows.map((r) => {
      const tier = String(r.tier || "");
      const cls = tier === "ready" ? "tier-ready" : tier === "fail" ? "tier-fail" : "tier-watch";
      return `<div class="floor-row">
        <a class="ticker-link mono" href="/ticker/${encodeURIComponent(r.ticker)}">${escapeHtml(r.ticker)}</a>
        <span class="${cls} mono">${escapeHtml(tier.replace("_", " ").toUpperCase())}</span>
        <span class="mono">${r.score != null ? Number(r.score).toFixed(0) : "—"}</span>
      </div>`;
    }).join("");
  }

  const pills = [
    ...(state.watch?.bench || []).map((r) => ({ ...r, role: "bench" })),
    ...(state.watch?.watch || []).map((r) => ({ ...r, role: "watch" })),
  ];
  $("watchPills").innerHTML = pills.length
    ? pills.map((r) => `<a class="watch-pill ${r.role}" href="/ticker/${encodeURIComponent(r.ticker)}">${escapeHtml(r.ticker)}</a>`).join("")
    : '<span class="empty-badge">WATCHLIST EMPTY</span>';

  const auth = state.osHealth?.auth || {};
  const bars = state.osHealth?.bars || {};
  const fiStream = state.streams.find((s) => s.id === "filing_intel");
  const jobs = (state.heartbeat?.jobs || []).slice(0, 4);
  const prov = state.provider || {};
  const rows = [
    { k: "Schwab market auth", v: auth.usable ? "USABLE" : String(auth.status || "unknown").toUpperCase(), cls: auth.usable ? "hb-ok" : "hb-miss" },
    { k: "Price bars", v: bars.label || bars.last_bar_date || "—", cls: bars.level === "green" ? "hb-ok" : bars.level === "amber" ? "hb-wait" : "hb-miss" },
    { k: "SEC EDGAR store", v: (fiStream?.status || "—").toUpperCase(), cls: fiStream?.status === "healthy" ? "hb-ok" : fiStream?.status === "stale" ? "hb-wait" : "hb-miss" },
    { k: "Data provider", v: `${String(prov.active_provider || "—").toUpperCase()}${prov.tripped ? " · TRIPPED" : ""}`, cls: prov.tripped ? "hb-miss" : "hb-ok" },
    ...jobs.map((j) => ({
      k: j.label,
      v: `${String(j.status || "").toUpperCase()} · ${formatAge(j.last_success)}`,
      cls: j.status === "ok" ? "hb-ok" : j.status === "missed" ? "hb-miss" : "hb-wait",
    })),
  ];
  $("providerRows").innerHTML = rows.map((r) =>
    `<div class="hb-row"><span>${escapeHtml(r.k)}</span><span class="mono ${r.cls}">${escapeHtml(r.v)}</span></div>`,
  ).join("");
}

function renderAll() {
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
  const wantSecondary = Boolean(detailsEl && detailsEl.open);
  const primaryUrls = [
    "/api/data/health",
    "/api/job-heartbeat",
    "/api/iwm-gate",
  ];
  const secondaryUrls = [
    "/api/platform/data-health",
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
  const results = await Promise.all(urls.map((u) => apiFetch(u, { timeoutMs: 6000 })));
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


/* ================= UNIFIED PIT DATA LAYER (HEALTH, VERDICTS, SQL) ================= */
const DL_PRESETS = {
  bench_pit: `SELECT v.ticker, v.verdict, v.pass_count || '/4' AS pillars,
       ROUND(td.flow_score, 1) AS flow_score, ROUND(td.sue_eps, 2) AS sue_eps,
       td.next_catalyst_date, LEFT(td.next_catalyst, 52) AS next_catalyst
FROM v_verdicts v
JOIN v_ticker_day td USING (ticker, session_date)
WHERE v.is_bench
ORDER BY v.pass_count DESC, td.flow_score DESC NULLS LAST`,
  top_flow: `SELECT v.ticker, v.verdict, ROUND(td.flow_score, 1) AS flow_score,
       ROUND(td.up_down_vol_ratio_20d, 2) AS up_dn_vol,
       ROUND(td.sue_eps, 2) AS sue_eps, v.q1_capital_flow, v.q4_business_inflect
FROM v_verdicts v
JOIN v_ticker_day td USING (ticker, session_date)
WHERE td.flow_score >= 70 AND td.sue_eps > 1.0
ORDER BY td.flow_score DESC
LIMIT 20`,
  experiments: `SELECT family_id, COUNT(*) AS trials,
       ROUND(MAX(pf), 3) AS best_pf,
       SUM(CASE WHEN decision LIKE 'PASS%' THEN 1 ELSE 0 END) AS passed
FROM v_experiments
GROUP BY 1 ORDER BY trials DESC LIMIT 20`,
  ledger: `SELECT source, COUNT(*) AS rows, COUNT(DISTINCT ticker) AS tickers,
       MIN(session_date) AS first_session, MAX(session_date) AS last_session
FROM v_forward_ledger
GROUP BY 1 ORDER BY rows DESC`,
};

function dlPill(val) {
  const v = String(val || "MISSING").toUpperCase();
  let cls = "dl-pill-miss";
  if (v === "PASS" || v === "BUY-ELIGIBLE") cls = "dl-pill-buy";
  else if (v === "WARN" || v === "WATCH") cls = "dl-pill-watch";
  else if (v === "FAIL" || v.startsWith("AVOID")) cls = "dl-pill-avoid";
  return `<span class="dl-pill mono ${cls}">${escapeHtml(v)}</span>`;
}

async function hydrateDataLayerHealth() {
  const body = $("dlHealthBody");
  const badges = $("dlHealthBadges");
  const meta = $("dlHealthMeta");
  if (!body) return;
  const res = await apiFetch("/api/datalayer/health", { timeoutMs: 8000 });
  if (!res?.ok || !res.data?.available) {
    body.innerHTML = `<tr><td colspan="6" class="mono muted">${escapeHtml(res?.error || res?.data?.error || "Data layer health unavailable")}</td></tr>`;
    return;
  }
  const d = res.data;
  const t = d.totals || {};
  if (meta) meta.textContent = `${d.duckdb_path || "tb.duckdb"} · checked ${d.checked_at || "—"} CT`;
  if (badges) {
    badges.innerHTML = [
      `<span class="dl-pill dl-pill-pass">${t.pass ?? 0} PASS</span>`,
      `<span class="dl-pill dl-pill-warn">${t.warn ?? 0} WARN</span>`,
      `<span class="dl-pill dl-pill-fail">${t.fail ?? 0} FAIL</span>`,
      `<span class="dl-pill ${(t.pit_leaks ?? 1) === 0 ? "dl-pill-pass" : "dl-pill-fail"}">PIT LEAKS: ${t.pit_leaks ?? "?"}</span>`,
      `<span class="dl-pill ${t.ledger_chain_ok ? "dl-pill-pass" : "dl-pill-fail"}">LEDGER: ${t.ledger_chain_ok ? "CHAIN OK" : "ERR"}</span>`,
    ].join("");
  }
  const rows = Array.isArray(d.streams) ? d.streams : [];
  body.innerHTML = rows.map((s) => {
    const dr = Array.isArray(s.date_range) ? `${s.date_range[0] || "—"} → ${s.date_range[1] || "—"}` : "—";
    const age = s.age_hours != null ? `${s.age_hours}h / ${s.freshness_sla_hours}h SLA` : "—";
    const cov = `${formatInt(s.row_count || 0)} rows${s.ticker_count != null ? ` · ${formatInt(s.ticker_count)} tkrs` : ""}`;
    const iss = (s.issues || []).length ? s.issues.map((x) => `<div>• ${escapeHtml(x)}</div>`).join("") : '<span class="muted">All contracts passing</span>';
    return `<tr>
      <td><strong>${escapeHtml(s.name)}</strong><div class="mono muted" style="font-size:10px">${escapeHtml(s.id)}</div></td>
      <td class="mono">${escapeHtml(dr)}<div class="muted" style="font-size:10px">${escapeHtml(age)}</div></td>
      <td class="mono">${escapeHtml(cov)}</td>
      <td class="mono">${escapeHtml(String(s.last_check || "").replace("T", " ").slice(0, 16))}</td>
      <td>${dlPill(s.status)}</td>
      <td class="dl-issues">${iss}</td>
    </tr>`;
  }).join("");
}

let dlVerdictScope = "bench";
async function hydrateDataLayerVerdicts(scope = dlVerdictScope) {
  dlVerdictScope = scope;
  const body = $("verdictsBody");
  if (!body) return;
  const res = await apiFetch(`/api/datalayer/verdicts?scope=${encodeURIComponent(scope)}&limit=50`, { timeoutMs: 10000 });
  if (!res?.ok || !res.data) {
    body.innerHTML = `<tr><td colspan="7" class="mono muted">${escapeHtml(res?.error || "Verdicts unavailable")}</td></tr>`;
    return;
  }
  const items = Array.isArray(res.data.items) ? res.data.items : [];
  if (!items.length) {
    body.innerHTML = '<tr><td colspan="7" class="mono muted">No verdict rows found.</td></tr>';
    return;
  }
  body.innerHTML = items.map((v) => `<tr>
    <td class="mono"><a href="/ticker/${encodeURIComponent(v.ticker)}" style="color:inherit;text-decoration:underline;font-weight:700">${escapeHtml(v.ticker)}</a>${v.is_bench ? ' <span class="muted" style="font-size:10px">BENCH</span>' : ""}</td>
    <td>${dlPill(v.verdict)}</td>
    <td>${dlPill(v.q1_capital_flow)}</td>
    <td>${dlPill(v.q2_price_action)}</td>
    <td>${dlPill(v.q3_catalyst)}</td>
    <td>${dlPill(v.q4_business_inflect)}</td>
    <td class="dl-issues">${escapeHtml(v.reason_line || "")}</td>
  </tr>`).join("");
}

async function runDataLayerQuery() {
  const input = $("dlSqlInput");
  const status = $("dlQueryStatus");
  const wrap = $("dlResultsWrap");
  const thead = $("dlResultsHead");
  const tbody = $("dlResultsBody");
  if (!input || !status) return;
  const sql = input.value.trim();
  if (!sql) return;
  status.textContent = "Running read-only query…";
  const res = await apiFetch("/api/datalayer/query", {
    method: "POST",
    body: { sql, limit: 200 },
    timeoutMs: 15000,
  });
  if (!res?.ok || !res.data) {
    status.textContent = `Error: ${res?.error || "Query failed"}`;
    if (wrap) wrap.style.display = "none";
    return;
  }
  const d = res.data;
  status.textContent = `${d.row_count} rows${d.truncated ? " (truncated at " + d.limit + ")" : ""} · ${d.elapsed_ms ?? 0} ms · read-only`;
  if (thead && tbody && wrap) {
    thead.innerHTML = `<tr>${(d.columns || []).map((c) => `<th class="mono">${escapeHtml(c)}</th>`).join("")}</tr>`;
    tbody.innerHTML = (d.rows || []).map((r) => `<tr>${r.map((cell) => `<td class="mono">${escapeHtml(cell === null || cell === undefined ? "—" : String(cell))}</td>`).join("")}</tr>`).join("");
    wrap.style.display = "block";
  }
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
  const presetsEl = $("dlPresets");
  const sqlInput = $("dlSqlInput");
  if (presetsEl && sqlInput) {
    sqlInput.value = DL_PRESETS.bench_pit;
    presetsEl.querySelectorAll(".chip").forEach((btn) => {
      btn.addEventListener("click", () => {
        const key = btn.dataset.preset;
        if (DL_PRESETS[key]) {
          sqlInput.value = DL_PRESETS[key];
          runDataLayerQuery();
        }
      });
    });
    sqlInput.addEventListener("keydown", (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
        e.preventDefault();
        runDataLayerQuery();
      }
    });
  }
  const runBtn = $("dlRunBtn");
  if (runBtn) runBtn.addEventListener("click", runDataLayerQuery);
}

bindDataLayerUi();
const dlDetails = document.getElementById("dataDetailsWrap");
function loadDataLayerPanels() {
  if (dlDetails && dlDetails._dlLoaded) return;
  if (dlDetails) dlDetails._dlLoaded = true;
  hydrateDataLayerHealth();
  hydrateDataLayerVerdicts("bench");
}
if (dlDetails && !dlDetails.open) {
  dlDetails.addEventListener("toggle", () => { if (dlDetails.open) loadDataLayerPanels(); });
} else {
  loadDataLayerPanels();
}
