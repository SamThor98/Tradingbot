/* System status grid — read-only. Cached-first paint, progressive live hydration, no orders. */
import { BENCH_SEED, renderSvgSparkline, fmtPrice, fmtPct } from "/static/terminal/data.js";
import { SNAPSHOT } from "/static/terminal/snapshot.js";

import { mountHeader as mountKitHeader } from "/static/proto/terminal/kit.js";
// Shared Terminal Pro kit header + palette shell; this page keeps its own palette items.
mountKitHeader({ activePage: "system", bindPalette: false });

const CACHE_PREFIX = "ol_system_cache_v1:";
const TIMEOUT_MS = 45000;
const REDUCED_MOTION = typeof window !== "undefined" && window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

const ENDPOINTS = [
  "/api/health",
  "/api/health/deep",
  "/api/status",
  "/api/job-heartbeat",
  "/api/platform/data-health",
  "/api/platform/refresh/status",
  "/api/data/health",
  "/api/data-provider/status",
  "/api/bench-health",
  "/api/operator-desk/status",
  "/api/iwm-gate",
];

const CORE_LIVE_PATHS = [
  "/api/health",
  "/api/job-heartbeat",
  "/api/platform/data-health",
];

const STREAM_SOURCE_PATHS = [
  "/api/data/health",
  "/api/platform/data-health",
  "/api/platform/refresh/status",
];

const SEED_JOBS = [
  { id: "morning_scan", label: "Morning scan", expected: "Weekdays 09:30 America/New_York", status: "waiting", last_success: null, source: null, window_start: null, detail: "Awaiting heartbeat snapshot." },
  { id: "afternoon_scan", label: "3:25 PM CT scan", expected: "Weekdays 16:25 America/New_York (15:25 America/Chicago)", status: "waiting", last_success: null, source: null, window_start: null, detail: "Awaiting heartbeat snapshot." },
  { id: "schwab_export", label: "Schwab book export", expected: "Weekdays book-export window America/New_York", status: "waiting", last_success: null, source: null, window_start: null, detail: "Awaiting heartbeat snapshot." },
  { id: "weekly_digest", label: "Weekly digest", expected: "Sundays 18:00 America/New_York", status: "waiting", last_success: null, source: null, window_start: null, detail: "Awaiting heartbeat snapshot." },
  { id: "tab_agent_digest", label: "Tab-agent digest", expected: "Weekdays 16:00 America/New_York", status: "waiting", last_success: null, source: null, window_start: null, detail: "Awaiting heartbeat snapshot." },
  { id: "forward_tracker", label: "Forward tracker", expected: "Weekdays 18:15 America/Chicago", status: "not_visible", last_success: null, source: null, window_start: null, detail: "Forward ledger visibility is reported by /api/job-heartbeat." },
];

const SEED_STREAMS = [
  { id: "form4", label: "SEC Form 4", freshness: "no_data", row_count: null, as_of: null, source: "dataops", provider: "SEC" },
  { id: "form13f", label: "SEC 13F", freshness: "no_data", row_count: null, as_of: null, source: "dataops", provider: "SEC" },
  { id: "xbrl", label: "XBRL fundamentals", freshness: "no_data", row_count: null, as_of: null, source: "dataops", provider: "SEC" },
  { id: "finra_si", label: "FINRA short interest", freshness: "no_data", row_count: null, as_of: null, source: "dataops", provider: "FINRA" },
  { id: "earnings", label: "Earnings dates", freshness: "no_data", row_count: null, as_of: null, source: "dataops", provider: "cache" },
  { id: "fred", label: "FRED macro", freshness: "no_data", row_count: null, as_of: null, source: "dataops", provider: "FRED" },
  { id: "sector_strength", label: "Sector strength", freshness: "no_data", row_count: null, as_of: null, source: "dataops", provider: "cache" },
  { id: "precompute", label: "Universe feature precompute", freshness: "no_data", row_count: null, as_of: null, source: "dataops", provider: "cache" },
  { id: "filing_intel", label: "Filing Intelligence", freshness: "no_data", row_count: null, as_of: null, source: "filing_intel", provider: "SEC" },
  { id: "companyfacts", label: "SEC companyfacts", freshness: "no_data", row_count: null, as_of: null, source: "companyfacts", provider: "SEC" },
  { id: "macro_canonical", label: "Macro canonical", freshness: "no_data", row_count: null, as_of: null, source: "macro", provider: "public" },
  { id: "price_cache", label: "Price cache", freshness: "uncached", row_count: null, as_of: null, source: "platform", provider: "local cache" },
];

const PAGES = [
  { label: "Home", href: "/", sub: "Ready Bench" },
  { label: "Ticker", href: "/ticker", sub: "Classic ticker screen" },
  { label: "Research Desk", href: "/research", sub: "Research" },
  { label: "Ideas", href: "/ideas", sub: "Ideas" },
  { label: "Journal", href: "/journal", sub: "Journal" },
  { label: "Data", href: "/data", sub: "Data" },
  { label: "Intel", href: "/intel", sub: "Intel" },
  { label: "Lab", href: "/lab", sub: "Lab" },
  { label: "System", href: "/system", sub: "This status grid" },
  { label: "Classic Home", href: "/classic", sub: "Previous dashboard" },
];

const state = {
  view: "overview",
  filter: "all",
  query: "",
  selectedId: "job:morning_scan",
  inspectOpen: false,
  paletteOpen: false,
  paletteIdx: 0,
  drawerOpen: false,
  payloads: {},
  endpointState: {},
  latencyMs: null,
  iwm: SNAPSHOT.iwm || null,
  lastKpi: {},
  refreshGen: 0,
};

const $ = (id) => (document.getElementById(id) || (id === "syncPill" ? document.getElementById("liveStatus") : null));

function escapeHtml(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

function readCache(path) {
  try {
    const raw = window.localStorage?.getItem(CACHE_PREFIX + path);
    if (!raw) return null;
    const o = JSON.parse(raw);
    return o && o.data !== undefined ? o : null;
  } catch (e) {
    return null;
  }
}

function writeCache(path, out) {
  try {
    window.localStorage?.setItem(CACHE_PREFIX + path, JSON.stringify({
      ok: out.ok, status: out.status, data: out.data, saved_at: Date.now(),
    }));
  } catch (e) { /* quota / private mode */ }
}

async function fetchJson(path) {
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), TIMEOUT_MS);
  const t0 = performance.now();
  try {
    const headers = { Accept: "application/json" };
    const savedKey = window.localStorage?.getItem("tradingbot.api_key") || window.localStorage?.getItem("tb_operator_key");
    if (savedKey) headers["X-API-Key"] = savedKey;
    const res = await fetch(path, { credentials: "same-origin", headers, signal: ctrl.signal });
    const latency = Math.round(performance.now() - t0);
    if (res.status === 401) return { ok: false, status: 401, data: null, latency, error: "unauthorized" };
    let json = null;
    try { json = await res.json(); } catch (e) { json = null; }
    if (!res.ok) return { ok: false, status: res.status, data: json?.data ?? null, latency, error: "http_" + res.status };
    const data = json && Object.prototype.hasOwnProperty.call(json, "data") ? json.data : json;
    const ok = json && Object.prototype.hasOwnProperty.call(json, "ok") ? Boolean(json.ok) : true;
    return { ok, status: res.status, data, latency, error: ok ? null : String(json?.error || "api") };
  } catch (err) {
    const aborted = String(err?.name || "") === "AbortError";
    return { ok: false, status: 0, data: null, latency: Math.round(performance.now() - t0), error: aborted ? "timeout" : String(err?.name || err) };
  } finally {
    clearTimeout(timer);
  }
}

function payloadOf(path) {
  return state.payloads[path] || null;
}

function badgeFor(path) {
  const st = state.endpointState[path];
  if (st === "live") return { cls: "live", text: "LIVE" };
  if (st === "cached") return { cls: "cached", text: "CACHED" };
  if (st === "offline") return { cls: "offline", text: "OFFLINE" };
  return { cls: "", text: "SEED" };
}

function fmtCt(iso) {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return String(iso).replace("T", " ").slice(0, 16);
  return d.toLocaleString("en-US", {
    timeZone: "America/Chicago", month: "short", day: "2-digit",
    hour: "2-digit", minute: "2-digit", hour12: false,
  }) + " CT";
}

function ageMs(iso) {
  if (!iso) return null;
  const t = new Date(iso).getTime();
  if (!Number.isFinite(t)) return null;
  return Math.max(0, Date.now() - t);
}

function fmtAge(iso) {
  const ms = ageMs(iso);
  if (ms === null) return "—";
  const m = Math.round(ms / 60000);
  if (m < 90) return m + "m";
  const h = Math.round(m / 60);
  if (h < 48) return h + "h";
  return Math.round(h / 24) + "d";
}

function fmtUptime(sec) {
  const s = Number(sec);
  if (!Number.isFinite(s) || s < 0) return "—";
  const d = Math.floor(s / 86400);
  const h = Math.floor((s % 86400) / 3600);
  const m = Math.floor((s % 3600) / 60);
  if (d) return d + "d " + h + "h";
  if (h) return h + "h " + m + "m";
  return m + "m";
}

function shortSha(v) {
  const s = String(v || "").trim();
  if (!s) return "—";
  return s.length > 14 ? s.slice(0, 12) : s;
}

function pill(status) {
  const raw = String(status || "muted").toLowerCase().replace(/\s+/g, "_");
  return `<span class="sys-pill ${escapeHtml(raw)}">${escapeHtml(String(status || "—").toUpperCase())}</span>`;
}

function jobHealthy(job) {
  return ["ok", "waiting", "disabled", "not_visible"].includes(String(job.status || ""));
}
function jobIssue(job) {
  return String(job.status || "") === "missed";
}
function streamFreshness(row) {
  return String(row.freshness || row.status || "no_data").toLowerCase();
}
function streamHealthy(row) {
  return ["fresh", "live", "ok"].includes(streamFreshness(row));
}
function streamIssue(row) {
  return !streamHealthy(row);
}
function streamErroredOrNoData(row) {
  const f = streamFreshness(row);
  return f === "no_data" || f === "error" || f === "errored" || f === "fail_closed" || f === "fail" || f.includes("error");
}
function checkHealthy(row) {
  const s = String(row.status || "").toLowerCase();
  return ["ok", "healthy", "true", "connected", "live", "idle", "completed", "fresh"].includes(s) || row.ok === true;
}
function checkIssue(row) {
  return !checkHealthy(row);
}

function jobsList() {
  const hb = payloadOf("/api/job-heartbeat");
  const jobs = Array.isArray(hb?.jobs) && hb.jobs.length ? hb.jobs : SEED_JOBS;
  return jobs.map((j) => ({
    kind: "job",
    id: "job:" + (j.id || j.label),
    title: j.label || j.id,
    status: j.status || "waiting",
    expected: j.expected || "—",
    last: j.last_success || null,
    source: j.source || "—",
    window_start: j.window_start || null,
    detail: j.detail || "",
    duration: j.duration_ms ?? j.duration ?? null,
    raw: j,
  }));
}

function normalizeStream(row, origin) {
  const id = String(row.id || row.stream || row.name || "stream");
  const freshness = String(row.freshness || row.status || "no_data");
  return {
    kind: "stream",
    id: "stream:" + origin + ":" + id,
    streamId: id,
    title: row.label || row.name || id,
    freshness,
    status: freshness,
    coverage: row.row_count ?? row.coverage_count ?? row.rows ?? null,
    as_of: row.as_of || row.last_refresh || row.refreshed_at || null,
    last: row.last_refresh || row.as_of || row.refreshed_at || null,
    provider: row.source || row.provider || origin,
    expected: row.expected || (row.cadence_hours != null ? row.cadence_hours + "h cadence" : "—"),
    detail: row.detail || row.why_it_matters || row.reason || "",
    last_error: row.last_error || (["error", "fail_closed", "stale"].includes(freshness) ? (row.detail || row.reason || "") : ""),
    next_run: row.next_run || null,
    origin,
    raw: row,
  };
}

function streamsList() {
  const out = [];
  const seen = new Set();
  const dataHealth = payloadOf("/api/data/health");
  const plat = payloadOf("/api/platform/data-health");
  const refresh = payloadOf("/api/platform/refresh/status");
  const push = (row, origin) => {
    const n = normalizeStream(row, origin);
    const key = n.streamId + ":" + origin;
    if (seen.has(key)) return;
    seen.add(key);
    out.push(n);
  };
  if (Array.isArray(dataHealth?.streams) && dataHealth.streams.length) {
    dataHealth.streams.forEach((r) => push(r, "data-health"));
  }
  if (Array.isArray(plat?.streams) && plat.streams.length) {
    plat.streams.forEach((r) => push(r, "platform"));
  }
  if (refresh && refresh.streams && typeof refresh.streams === "object") {
    Object.entries(refresh.streams).forEach(([name, row]) => {
      const r = row && typeof row === "object" ? { id: name, ...row } : { id: name, status: "unavailable" };
      const stale = r.stale === true;
      push({
        ...r,
        id: name,
        label: name,
        freshness: r.status === "ok" || r.status === "live" ? (stale ? "stale" : "fresh") : (r.status || (stale ? "stale" : "no_data")),
        as_of: r.as_of || r.refreshed_at || null,
        source: "platform-refresh",
        detail: r.reason || (stale ? "Stale versus refresh cadence" : ""),
      }, "refresh");
    });
  }
  if (!out.length) SEED_STREAMS.forEach((r) => push(r, "seed"));
  return out;
}

function processList() {
  const health = payloadOf("/api/health") || {};
  const deep = payloadOf("/api/health/deep") || {};
  const status = payloadOf("/api/status") || {};
  const provider = payloadOf("/api/data-provider/status") || {};
  const bench = payloadOf("/api/bench-health") || {};
  const desk = payloadOf("/api/operator-desk/status") || {};
  const refresh = payloadOf("/api/platform/refresh/status") || {};
  const ident = health.identity || {};
  const metrics = deep.metrics || {};
  const qh = deep.quote_health || {};
  const summary = bench.summary || {};
  const token = status.schwab_token_health || {};
  const rows = [
    { id: "proc:revision", title: "Deploy revision", value: shortSha(health.revision || ident.revision || window.appVersion), status: health.revision || ident.revision ? "ok" : "muted", as_of: health.time || health.started_at, source: "/api/health", detail: "Git SHA / runtime revision from /api/health. window.appVersion is " + String(window.appVersion || "unset") + "." },
    { id: "proc:appver", title: "Asset version", value: String(window.appVersion || ident.asset_version || "—"), status: window.appVersion && window.appVersion !== "__APP_VERSION__" ? "ok" : "muted", as_of: health.time, source: "window.appVersion", detail: "Injected by render_versioned_html. Build " + String(ident.build || "—") + "." },
    { id: "proc:uptime", title: "Process uptime", value: fmtUptime(health.uptime_seconds), status: health.status === "ok" ? "ok" : (health.status || "muted"), as_of: health.started_at, source: "/api/health", detail: "Uptime seconds: " + String(health.uptime_seconds ?? "—") + ". Started " + String(health.started_at || "—") + "." },
    { id: "proc:tree", title: "Runtime tree", value: shortSha(health.tree || ident.backend_tree), status: health.uncommitted ? "warn" : "ok", as_of: health.time, source: "/api/health", detail: "Uncommitted: " + String(Boolean(health.uncommitted)) + ". Source state: " + String(ident.source_state || "—") + "." },
    { id: "proc:db", title: "Database", value: deep.db_ok === true ? "ok" : deep.db_ok === false ? "fail" : "pending", status: deep.db_ok === true ? "ok" : deep.db_ok === false ? "bad" : "waiting", as_of: deep.checked_at, source: "/api/health/deep", detail: "db_ok from the deep probe. freshness=" + String(deep.freshness || "—") },
    { id: "proc:market", title: "Market token", value: status.market_state || (deep.market_token_ok ? "connected" : "unverified"), status: deep.market_token_ok || status.market_token_ok ? "ok" : "warn", as_of: status.checked_at || deep.checked_at, source: "/api/status", detail: "market_token_ok=" + String(status.market_token_ok ?? deep.market_token_ok) + ". Token health " + String((token.market || {}).status || "—") + "." },
    { id: "proc:account", title: "Account token", value: status.account_state || (deep.account_token_ok ? "connected" : "unverified"), status: deep.account_token_ok || status.account_token_ok ? "ok" : "warn", as_of: status.checked_at || deep.checked_at, source: "/api/status", detail: "account_token_ok=" + String(status.account_token_ok ?? deep.account_token_ok) + ". Token health " + String((token.account || {}).status || "—") + "." },
    { id: "proc:quote", title: "AAPL quote probe", value: qh.ok ? (qh.price_basis || "ok") : (qh.reason || "pending"), status: qh.ok ? "ok" : (deep.freshness === "pending" ? "waiting" : "warn"), as_of: qh.as_of || deep.checked_at, source: "/api/health/deep", detail: String(qh.operator_hint || deep.connection_state || "Quote probe pending.") },
    { id: "proc:conn", title: "Connection rollup", value: deep.connection_state || "unverified", status: deep.connection_state === "connected" ? "ok" : "warn", as_of: deep.checked_at, source: "/api/health/deep", detail: "Rollup is connected only when the live quote probe succeeded." },
    { id: "proc:provider", title: "Data provider", value: provider.active_provider || (provider.tripped ? "yahoo" : "schwab"), status: provider.tripped ? "warn" : (provider.active_provider ? "ok" : "muted"), as_of: null, source: "/api/data-provider/status", detail: "Schwab error rate " + String(provider.schwab_error_rate_pct ?? "—") + "% · requests Schwab " + String(provider.schwab_requests ?? "—") + " / Yahoo " + String(provider.yahoo_requests ?? "—") + "." },
    { id: "proc:latency", title: "API latency", value: state.latencyMs != null ? state.latencyMs + " ms" : "—", status: state.latencyMs != null && state.latencyMs < 1500 ? "ok" : (state.latencyMs != null ? "warn" : "muted"), as_of: health.time, source: "client fetch /api/health", detail: "Round-trip of the latest /api/health fetch. Process memory and handle counts are not reported by these endpoints." },
    { id: "proc:metrics", title: "Request metrics", value: String(metrics.requests_total ?? "—") + " req", status: Number(metrics.errors_total || 0) > 0 ? "warn" : "ok", as_of: deep.checked_at, source: "/api/health/deep", detail: "errors_total=" + String(metrics.errors_total ?? "—") + " · client_errors_total=" + String(metrics.client_errors_total ?? "—") },
    { id: "proc:bench", title: "Ready Bench health", value: String(summary.total ?? (bench.items || []).length ?? "—") + " names", status: summary.flipped_count ? "warn" : (summary.total ? "ok" : "muted"), as_of: bench.as_of || bench.generated_at, source: "/api/bench-health", detail: "flipped " + String(summary.flipped_count ?? "—") + " · near/below stop " + String(summary.near_stop_count ?? "—") + " · urgent trim " + String(summary.urgent_trim_count ?? "—") },
    { id: "proc:desk", title: "Operator desk", value: desk.status || "idle", status: desk.status === "failed" ? "bad" : (desk.status === "running" ? "waiting" : "ok"), as_of: desk.finished_at || desk.started_at, source: "/api/operator-desk/status", detail: desk.error ? String(desk.error) : "Read-only desk status. job_id=" + String(desk.job_id || "—") },
    { id: "proc:refresh", title: "Refresh pipeline", value: refresh.available === false ? (refresh.reason || "no_data_yet") : (refresh.available ? "available" : "unknown"), status: refresh.available ? "ok" : "warn", as_of: refresh.generated_at, source: "/api/platform/refresh/status", detail: "Next window " + String(refresh.next_scheduled_window || "—") + ". Market window " + String((refresh.market_window && (refresh.market_window.label || refresh.market_window.state)) || "—") },
  ];
  return rows.map((r) => ({ kind: "check", ...r, raw: r }));
}

function matchesQuery(item) {
  const q = state.query.trim().toLowerCase();
  if (!q) return true;
  const blob = [item.title, item.status, item.expected, item.detail, item.provider, item.source, item.streamId, item.value].join(" ").toLowerCase();
  return blob.includes(q);
}

function applyFilter(items, kind) {
  return items.filter((item) => {
    if (!matchesQuery(item)) return false;
    if (state.filter === "all") return true;
    if (kind === "job") return state.filter === "healthy" ? jobHealthy(item) : jobIssue(item);
    if (kind === "stream") return state.filter === "healthy" ? streamHealthy(item) : streamIssue(item);
    return state.filter === "healthy" ? checkHealthy(item) : checkIssue(item);
  });
}

function visibleItems() {
  if (state.view === "jobs") return applyFilter(jobsList(), "job");
  if (state.view === "streams") return applyFilter(streamsList(), "stream");
  if (state.view === "process") return applyFilter(processList(), "check");
  return [
    ...applyFilter(jobsList(), "job"),
    ...applyFilter(streamsList(), "stream"),
    ...applyFilter(processList(), "check"),
  ];
}

function selectedItem() {
  const all = [...jobsList(), ...streamsList(), ...processList()];
  return all.find((x) => x.id === state.selectedId) || visibleItems()[0] || all[0] || null;
}

function flashIfChanged(id, next) {
  const el = $(id);
  if (!el) return;
  const prev = state.lastKpi[id];
  el.textContent = next;
  if (prev !== undefined && prev !== next && !REDUCED_MOTION) {
    el.classList.remove("sys-flash");
    void el.offsetWidth;
    el.classList.add("sys-flash");
  }
  state.lastKpi[id] = next;
}

function coreEndpointLive() {
  return CORE_LIVE_PATHS.some((p) => state.endpointState[p] === "live");
}

function overallSyncState() {
  if (coreEndpointLive()) return "live";
  const states = ENDPOINTS.map((p) => state.endpointState[p] || "seed");
  if (states.some((s) => s === "live" || s === "cached")) return "cached";
  if (states.some((s) => s === "offline")) return "offline";
  return "cached";
}

function jobsForHealth() {
  const hb = payloadOf("/api/job-heartbeat");
  return hb && Array.isArray(hb.jobs) ? jobsList() : [];
}

function streamsForHealth() {
  const hasLiveOrCached = STREAM_SOURCE_PATHS.some((p) => payloadOf(p));
  if (!hasLiveOrCached) return [];
  return streamsList().filter((s) => s.origin !== "seed");
}

function systemHealthLabel() {
  if (!coreEndpointLive()) return "CACHED";
  const missed = jobsForHealth().filter(jobIssue).length;
  const errored = streamsForHealth().filter(streamErroredOrNoData).length;
  return missed > 0 || errored > 0 ? "DEGRADED" : "HEALTHY";
}

function streamSourcePath() {
  for (const path of STREAM_SOURCE_PATHS) {
    if (state.endpointState[path] === "live") return path;
  }
  for (const path of STREAM_SOURCE_PATHS) {
    if (state.endpointState[path] === "cached") return path;
  }
  return "/api/data/health";
}

function renderRegime() {
  const g = state.iwm;
  const pillEl = $("regimePill");
  if (!g) {
    $("regimeMeta").textContent = "Gate snapshot pending";
    return;
  }
  const isOpen = Boolean(g.gate_open);
  pillEl.classList.toggle("open", isOpen);
  $("regimeState").textContent = "IWM " + (g.state || (isOpen ? "OPEN" : "CASH"));
  $("regimeMeta").textContent = fmtPrice(g.close) + " vs " + fmtPrice(g.sma200) + " (" + fmtPct(g.gap_pct) + ")";
  const closes = (g.history || []).map((h) => Number(h.close)).filter(Number.isFinite);
  $("regimeSpark").innerHTML = renderSvgSparkline(closes, { width: 64, height: 20, color: isOpen ? "#00D09C" : "#FFB020", fill: false });
}

function renderKpis() {
  const health = payloadOf("/api/health") || {};
  const jobs = jobsList();
  const streams = streamsList();
  const status = payloadOf("/api/status") || {};
  const provider = payloadOf("/api/data-provider/status") || {};
  const healthyJobs = jobs.filter((j) => j.status === "ok").length;
  const missed = jobs.filter(jobIssue).length;
  const fresh = streams.filter(streamHealthy).length;
  const pct = streams.length ? Math.round((fresh / streams.length) * 100) : 0;
  const label = systemHealthLabel();
  flashIfChanged("kpiHealth", label);
  $("kpiHealthCard").classList.toggle("kpi-emerald", label === "HEALTHY");
  $("kpiHealthCard").classList.toggle("kpi-amber", label === "CACHED");
  $("kpiHealthCard").classList.toggle("kpi-crimson", label === "DEGRADED");
  $("kpiHealthSub").textContent = overallSyncState() === "live" ? "Live health rollup" : "Cached or seeded paint";
  flashIfChanged("kpiRev", shortSha(health.revision || window.appVersion));
  $("kpiRevSub").textContent = "uptime " + fmtUptime(health.uptime_seconds) + " · " + String(window.appVersion || "appVersion");
  flashIfChanged("kpiJobs", healthyJobs + " / " + jobs.length + " / " + missed);
  $("kpiJobsSub").textContent = "healthy / total / missed";
  flashIfChanged("kpiStreams", fresh + " / " + streams.length);
  $("kpiStreamsSub").textContent = pct + "% fresh · aging/stale counted separately";
  const auth = status.market_state || (provider.active_provider ? provider.active_provider : "auth pending");
  flashIfChanged("kpiProc", (state.latencyMs != null ? state.latencyMs + " ms" : "—"));
  $("kpiProcSub").textContent = auth + " · mem/handles not reported";
  const sync = overallSyncState();
  const pillEl = $("syncPill");
  pillEl.textContent = sync === "live" ? "LIVE" : sync === "offline" ? "OFFLINE" : "CACHED";
  pillEl.classList.toggle("cached", sync === "cached");
  pillEl.classList.toggle("offline", sync === "offline");
}

function setBadge(id, path) {
  const b = badgeFor(path);
  const el = $(id);
  if (!el) return;
  el.className = "sys-badge mono " + b.cls;
  el.textContent = b.text;
}

function renderOverview() {
  const jobs = applyFilter(jobsList(), "job");
  const streams = applyFilter(streamsList(), "stream");
  const checks = applyFilter(processList(), "check").slice(0, 8);
  setBadge("jobsBadge", "/api/job-heartbeat");
  setBadge("streamsBadge", streamSourcePath());
  setBadge("procBadge", "/api/health");
  $("jobPulse").innerHTML = jobs.length ? jobs.map((j) => `
    <div class="sys-tile ${j.id === state.selectedId ? "selected" : ""}" data-id="${escapeHtml(j.id)}" tabindex="0">
      <div class="sys-tile-top"><strong>${escapeHtml(j.title)}</strong>${pill(j.status)}</div>
      <div class="sys-meta mono">${escapeHtml(fmtCt(j.last))} · ${escapeHtml(fmtAge(j.last))}</div>
    </div>`).join("") : `<div class="sys-empty">No scheduler jobs match this filter.</div>`;
  $("streamRows").innerHTML = streams.length ? streams.map((s) => {
    const tone = streamFreshness(s);
    const ageH = ageMs(s.last);
    const pct = ageH == null ? 100 : Math.max(8, Math.min(100, (ageH / 36e5 / 36) * 100));
    return `<div class="sys-stream-row ${s.id === state.selectedId ? "selected" : ""}" data-id="${escapeHtml(s.id)}">
      <span class="sys-stream-name">${escapeHtml(s.title)}</span>
      ${pill(tone)}
      <div class="sys-age-track" title="${escapeHtml(fmtAge(s.last))}"><div class="sys-age-fill ${escapeHtml(tone)}" style="width:${pct}%"></div></div>
      <span class="mono sys-prov">${escapeHtml(fmtAge(s.last))}</span>
    </div>`;
  }).join("") : `<div class="sys-empty">No data streams match this filter.</div>`;
  $("procStrip").innerHTML = checks.map((c) => `
    <div class="sys-telem-card ${c.id === state.selectedId ? "selected" : ""}" data-id="${escapeHtml(c.id)}">
      <span>${escapeHtml(c.title)}</span>
      <strong class="mono">${escapeHtml(c.value)}</strong>
    </div>`).join("");
}

function emptyRow(cols, msg) {
  return `<tr><td colspan="${cols}" class="sys-empty">${escapeHtml(msg)}</td></tr>`;
}

function renderJobs() {
  const rows = applyFilter(jobsList(), "job");
  $("jobsTbody").innerHTML = rows.length ? rows.map((j) => `
    <tr class="${j.id === state.selectedId ? "selected" : ""}" data-id="${escapeHtml(j.id)}">
      <td><strong>${escapeHtml(j.title)}</strong></td>
      <td class="mono">${escapeHtml(j.expected)}</td>
      <td class="mono">${escapeHtml(fmtCt(j.last))}</td>
      <td class="mono">${escapeHtml(fmtAge(j.last))}</td>
      <td class="mono">${j.duration != null ? escapeHtml(String(j.duration)) : "—"}</td>
      <td>${pill(j.status)}</td>
      <td><span class="sys-err" title="${escapeHtml(j.status === "missed" ? j.detail : "")}">${escapeHtml(j.status === "missed" ? (j.detail || "missed") : "—")}</span></td>
    </tr>`).join("") : emptyRow(7, "No scheduler jobs match this filter.");
  $("jobsCards").innerHTML = rows.map((j) => `
    <article class="sys-card ${j.id === state.selectedId ? "selected" : ""}" data-id="${escapeHtml(j.id)}">
      <div class="sys-card-top"><strong>${escapeHtml(j.title)}</strong>${pill(j.status)}</div>
      <div class="sys-card-meta mono"><span>${escapeHtml(j.expected)}</span><span>${escapeHtml(fmtCt(j.last))}</span><span>${escapeHtml(fmtAge(j.last))}</span></div>
    </article>`).join("") || `<div class="sys-empty">No scheduler jobs match this filter.</div>`;
}

function renderStreams() {
  const rows = applyFilter(streamsList(), "stream");
  $("streamsTbody").innerHTML = rows.length ? rows.map((s) => `
    <tr class="${s.id === state.selectedId ? "selected" : ""}" data-id="${escapeHtml(s.id)}">
      <td><strong>${escapeHtml(s.title)}</strong></td>
      <td class="mono">${s.coverage != null ? escapeHtml(String(s.coverage)) : "—"}</td>
      <td class="mono">${escapeHtml(s.as_of ? String(s.as_of).slice(0, 19) : "—")}</td>
      <td class="mono">${escapeHtml(fmtAge(s.last))}</td>
      <td>${escapeHtml(s.provider || "—")}</td>
      <td>${pill(streamFreshness(s))}</td>
    </tr>`).join("") : emptyRow(6, "No data streams match this filter.");
  $("streamsCards").innerHTML = rows.map((s) => `
    <article class="sys-card ${s.id === state.selectedId ? "selected" : ""}" data-id="${escapeHtml(s.id)}">
      <div class="sys-card-top"><strong>${escapeHtml(s.title)}</strong>${pill(streamFreshness(s))}</div>
      <div class="sys-card-meta mono"><span>rows ${escapeHtml(s.coverage != null ? String(s.coverage) : "—")}</span><span>${escapeHtml(fmtAge(s.last))}</span><span>${escapeHtml(s.provider || "—")}</span></div>
    </article>`).join("") || `<div class="sys-empty">No data streams match this filter.</div>`;
}

function renderProcess() {
  const rows = applyFilter(processList(), "check");
  $("processTbody").innerHTML = rows.length ? rows.map((c) => `
    <tr class="${c.id === state.selectedId ? "selected" : ""}" data-id="${escapeHtml(c.id)}">
      <td><strong>${escapeHtml(c.title)}</strong></td>
      <td class="mono">${escapeHtml(c.value)}</td>
      <td class="mono">${escapeHtml(c.as_of ? String(c.as_of).slice(0, 19) : "—")}</td>
      <td>${pill(c.status)}</td>
      <td>${escapeHtml(c.source)}</td>
    </tr>`).join("") : emptyRow(5, "No process checks match this filter.");
  $("processCards").innerHTML = rows.map((c) => `
    <article class="sys-card ${c.id === state.selectedId ? "selected" : ""}" data-id="${escapeHtml(c.id)}">
      <div class="sys-card-top"><strong>${escapeHtml(c.title)}</strong>${pill(c.status)}</div>
      <div class="sys-card-meta mono"><span>${escapeHtml(c.value)}</span><span>${escapeHtml(c.source)}</span></div>
    </article>`).join("") || `<div class="sys-empty">No process checks match this filter.</div>`;
}

function previewHtml(item) {
  if (!item) return `<p class="sys-note">Select a job, stream, or health check to inspect read-only diagnostics.</p>`;
  const fields = [];
  const add = (k, v) => { if (v !== undefined && v !== null && v !== "") fields.push([k, v]); };
  add("Kind", item.kind);
  add("Status", item.status || item.freshness);
  add("Cadence", item.expected);
  add("Last / as-of", item.last || item.as_of);
  add("Last CT", item.last ? fmtCt(item.last) : null);
  add("Age", fmtAge(item.last || item.as_of));
  add("Duration", item.duration != null ? item.duration : (item.kind === "job" ? "not reported by /api/job-heartbeat" : null));
  add("Window start", item.window_start);
  add("Coverage / rows", item.coverage);
  add("Provider", item.provider);
  add("Source", item.source);
  add("Value", item.value);
  add("Next run", item.next_run);
  add("Origin", item.origin);
  const err = item.last_error || (item.status === "missed" || item.status === "failed" ? item.detail : "");
  return `
    <p class="sys-note">${escapeHtml(item.detail || "Read-only status metadata. This page does not restart jobs or mutate process state.")}</p>
    ${err ? `<div class="prev-block"><h4>Error / miss detail</h4><p class="sys-note">${escapeHtml(err)}</p></div>` : ""}
    <dl class="sys-kv">${fields.map(([k, v]) => `<dt>${escapeHtml(k)}</dt><dd class="mono">${escapeHtml(v)}</dd>`).join("")}</dl>
    <div class="prev-block" style="margin-top:12px"><h4>Raw timestamp / age</h4>
      <p class="sys-note mono">raw ${escapeHtml(item.last || item.as_of || "—")} · age ${escapeHtml(fmtAge(item.last || item.as_of))} · CT ${escapeHtml(fmtCt(item.last || item.as_of))}</p>
    </div>`;
}

function renderPreview() {
  const item = selectedItem();
  const title = item ? item.title : "SYSTEM";
  $("prevTitle").textContent = title;
  $("previewBody").innerHTML = previewHtml(item);
  $("drawerTitle").textContent = title;
  $("drawerBody").innerHTML = previewHtml(item);
  $("prevBadge").textContent = item ? String(item.kind || "READ-ONLY").toUpperCase() : "READ-ONLY";
}

function bindSelectables(root) {
  root.querySelectorAll("[data-id]").forEach((el) => {
    el.addEventListener("click", () => {
      state.selectedId = el.getAttribute("data-id");
      renderAll();
      if (window.innerWidth <= 768) openDrawer();
    });
  });
}

function renderAll() {
  renderKpis();
  renderRegime();
  document.querySelectorAll(".sys-view").forEach((v) => v.classList.remove("active"));
  const map = { overview: "viewOverview", jobs: "viewJobs", streams: "viewStreams", process: "viewProcess" };
  $(map[state.view]).classList.add("active");
  $("viewTabs").querySelectorAll(".chip").forEach((c) => {
    const on = c.dataset.view === state.view;
    c.classList.toggle("active", on);
    c.setAttribute("aria-selected", on ? "true" : "false");
  });
  $("quickFilters").querySelectorAll(".chip").forEach((c) => c.classList.toggle("active", c.dataset.filter === state.filter));
  renderOverview();
  renderJobs();
  renderStreams();
  renderProcess();
  const vis = visibleItems();
  if (vis.length && !vis.some((x) => x.id === state.selectedId)) state.selectedId = vis[0].id;
  renderPreview();
  bindSelectables($("sysMain"));
}

function moveSel(delta) {
  const rows = visibleItems();
  if (!rows.length) return;
  let idx = rows.findIndex((r) => r.id === state.selectedId);
  if (idx < 0) idx = 0;
  idx = Math.max(0, Math.min(rows.length - 1, idx + delta));
  state.selectedId = rows[idx].id;
  renderAll();
  const el = document.querySelector(`[data-id="${CSS.escape(state.selectedId)}"]`);
  if (el && typeof el.scrollIntoView === "function") el.scrollIntoView({ block: "nearest" });
}

function inspectSelected() {
  state.inspectOpen = true;
  renderPreview();
  if (window.innerWidth <= 768) openDrawer();
  else $("previewRail").focus?.();
}

function openDrawer() {
  state.drawerOpen = true;
  $("detailDrawer").hidden = false;
  $("detailDrawer").classList.add("open");
}
function closeDrawer() {
  state.drawerOpen = false;
  $("detailDrawer").classList.remove("open");
  $("detailDrawer").hidden = true;
}

function openPalette() {
  state.paletteOpen = true;
  state.paletteIdx = 0;
  $("paletteModal").classList.add("open");
  $("paletteModal").setAttribute("aria-hidden", "false");
  $("paletteInput").value = "";
  renderPalette("");
  setTimeout(() => $("paletteInput").focus(), 20);
}
function closePalette() {
  state.paletteOpen = false;
  $("paletteModal").classList.remove("open");
  $("paletteModal").setAttribute("aria-hidden", "true");
}
function paletteItems(q) {
  const s = q.trim().toLowerCase();
  const base = [
    ...BENCH_SEED.map((r) => ({ label: r.ticker + " — Ready Bench", sub: r.action_label || r.sector || "Bench ticker", run: () => { window.location.href = "/?ticker=" + encodeURIComponent(r.ticker); } })),
    ...PAGES.map((p) => ({ label: "Go: " + p.label, sub: p.sub, run: () => { window.location.href = p.href; } })),
    { label: "View: Overview Grid", sub: "System pulse matrix", run: () => { state.view = "overview"; renderAll(); } },
    { label: "View: Scheduler Jobs", sub: "Heartbeat table", run: () => { state.view = "jobs"; renderAll(); } },
    { label: "View: Data Streams", sub: "Freshness table", run: () => { state.view = "streams"; renderAll(); } },
    { label: "View: Process & Deploy", sub: "Health checks", run: () => { state.view = "process"; renderAll(); } },
    { label: "Filter: Issues / Stale", sub: "Missed jobs and stale streams", run: () => { state.filter = "issues"; renderAll(); } },
    { label: "Filter: Healthy", sub: "OK jobs and fresh streams", run: () => { state.filter = "healthy"; renderAll(); } },
    { label: "Filter: All", sub: "Reset filters", run: () => { state.filter = "all"; state.query = ""; $("sysSearch").value = ""; renderAll(); } },
    { label: "Refresh system status", sub: "Background revalidation", run: () => { void refreshAll(true); } },
  ];
  return s ? base.filter((x) => (x.label + " " + x.sub).toLowerCase().includes(s)) : base;
}
function renderPalette(q) {
  const items = paletteItems(q);
  if (state.paletteIdx >= items.length) state.paletteIdx = 0;
  $("paletteList").innerHTML = items.map((it, i) =>
    `<div class="pal-item ${i === state.paletteIdx ? "active" : ""}" data-i="${i}"><strong>${escapeHtml(it.label)}</strong><span class="pal-sub">${escapeHtml(it.sub)}</span></div>`
  ).join("") || `<div class="sys-empty">No matching commands.</div>`;
  $("paletteList").querySelectorAll(".pal-item").forEach((el) => {
    el.addEventListener("click", () => { items[Number(el.dataset.i)].run(); closePalette(); });
  });
}

function hydrateFromCache() {
  for (const path of ENDPOINTS) {
    const cached = readCache(path);
    if (cached && cached.data) {
      state.payloads[path] = cached.data;
      state.endpointState[path] = "cached";
    } else {
      state.endpointState[path] = "seed";
    }
  }
  const iwmCached = readCache("/api/iwm-gate");
  if (iwmCached?.data?.close) state.iwm = iwmCached.data;
  else if (SNAPSHOT.iwm) state.iwm = SNAPSHOT.iwm;
}

function applyFetchResult(path, out) {
  if (path === "/api/health" && out && out.latency != null) state.latencyMs = out.latency;
  if (out && out.data && (out.ok || out.status === 200)) {
    state.payloads[path] = out.data;
    state.endpointState[path] = "live";
    writeCache(path, out);
    if (path === "/api/iwm-gate" && out.data.close) state.iwm = out.data;
    return;
  }
  state.endpointState[path] = state.payloads[path] ? "cached" : "offline";
}

async function refreshAll(force) {
  const gen = ++state.refreshGen;
  if (force) $("syncPill").textContent = "SYNC";
  await Promise.allSettled(ENDPOINTS.map(async (path) => {
    let out;
    try {
      out = await fetchJson(path);
    } catch (err) {
      out = { ok: false, status: 0, data: null, latency: null, error: String(err?.name || err) };
    }
    if (gen !== state.refreshGen) return;
    applyFetchResult(path, out);
    renderAll();
  }));
}

function typingTarget(e) {
  const t = e.target;
  if (!t) return false;
  const tag = String(t.tagName || "").toLowerCase();
  return tag === "input" || tag === "textarea" || t.isContentEditable;
}

function bindEvents() {
  $("brandHome").addEventListener("click", () => { window.location.href = "/"; });
  $("paletteTrigger").addEventListener("click", openPalette);
  $("paletteModal").addEventListener("click", (e) => { if (e.target === $("paletteModal")) closePalette(); });
  $("paletteInput").addEventListener("input", (e) => { state.paletteIdx = 0; renderPalette(e.target.value); });
  $("viewTabs").querySelectorAll(".chip").forEach((c) => c.addEventListener("click", () => { state.view = c.dataset.view; renderAll(); }));
  $("quickFilters").querySelectorAll(".chip").forEach((c) => c.addEventListener("click", () => { state.filter = c.dataset.filter; renderAll(); }));
  $("sysSearch").addEventListener("input", (e) => { state.query = e.target.value; renderAll(); });
  $("drawerClose").addEventListener("click", closeDrawer);
  $("detailDrawer").addEventListener("click", (e) => { if (e.target === $("detailDrawer")) closeDrawer(); });

  window.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
      e.preventDefault();
      state.paletteOpen ? closePalette() : openPalette();
      return;
    }
    if (state.paletteOpen) {
      const items = paletteItems($("paletteInput").value);
      if (e.key === "Escape") closePalette();
      else if (e.key === "ArrowDown") { e.preventDefault(); state.paletteIdx = (state.paletteIdx + 1) % Math.max(1, items.length); renderPalette($("paletteInput").value); }
      else if (e.key === "ArrowUp") { e.preventDefault(); state.paletteIdx = (state.paletteIdx - 1 + items.length) % Math.max(1, items.length); renderPalette($("paletteInput").value); }
      else if (e.key === "Enter" && items[state.paletteIdx]) { e.preventDefault(); items[state.paletteIdx].run(); closePalette(); }
      return;
    }
    if (e.key === "Escape") {
      if (state.drawerOpen) closeDrawer();
      return;
    }
    if (typingTarget(e)) return;
    if (e.key === "/") { e.preventDefault(); openPalette(); }
    else if (e.key === "r" || e.key === "R") { e.preventDefault(); void refreshAll(true); }
    else if (e.key === "1") { state.view = "overview"; renderAll(); }
    else if (e.key === "2") { state.view = "jobs"; renderAll(); }
    else if (e.key === "3") { state.view = "streams"; renderAll(); }
    else if (e.key === "4") { state.view = "process"; renderAll(); }
    else if (e.key === "j" || e.key === "ArrowDown") { e.preventDefault(); moveSel(1); }
    else if (e.key === "k" || e.key === "ArrowUp") { e.preventDefault(); moveSel(-1); }
    else if (e.key === "Enter") { e.preventDefault(); inspectSelected(); }
  });
}

hydrateFromCache();
bindEvents();
renderAll();
void refreshAll(false);
