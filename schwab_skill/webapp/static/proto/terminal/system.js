/* System status grid -- read-only. Cached-first paint, progressive live hydration, no orders. */
import { BENCH_SEED, renderSvgSparkline, fmtPrice, fmtPct } from "/static/terminal/data.js";
import { SNAPSHOT } from "/static/terminal/snapshot.js";

import { mountHeader as mountKitHeader } from "/static/proto/terminal/kit.js";
mountKitHeader({ activePage: "system", bindPalette: false });

const CACHE_PREFIX = "ol_system_cache_v1:";
const TIMEOUT_MS = 45000;
const REDUCED_MOTION = typeof window !== "undefined" && window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

const ENDPOINTS = [
  "/api/health",
  "/api/status",
  "/api/job-heartbeat",
  "/api/platform/data-health",
  "/api/platform/refresh/status",
  "/api/data/health",
  "/api/data-provider/status",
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
  { id: "morning_scan", label: "Morning scan", expected: "Weekdays 9:30 AM ET", status: "waiting", last_success: null, source: null, window_start: null, detail: "" },
  { id: "afternoon_scan", label: "3:25 PM CT scan", expected: "Weekdays 4:25 PM ET", status: "waiting", last_success: null, source: null, window_start: null, detail: "" },
  { id: "schwab_export", label: "Schwab book export", expected: "Weekdays export window", status: "waiting", last_success: null, source: null, window_start: null, detail: "" },
  { id: "weekly_digest", label: "Weekly digest", expected: "Sundays 6:00 PM ET", status: "waiting", last_success: null, source: null, window_start: null, detail: "" },
  { id: "tab_agent_digest", label: "Tab-agent digest", expected: "Weekdays 4:00 PM ET", status: "waiting", last_success: null, source: null, window_start: null, detail: "" },
  { id: "forward_tracker", label: "Forward tracker", expected: "Weekdays 6:15 PM CT", status: "not_visible", last_success: null, source: null, window_start: null, detail: "" },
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
  { label: "Ticker", href: "/ticker", sub: "Ticker" },
  { label: "Research", href: "/research", sub: "Research" },
  { label: "Ideas", href: "/ideas", sub: "Ideas" },
  { label: "Journal", href: "/journal", sub: "Journal" },
  { label: "Intel", href: "/intel", sub: "Intel" },
  { label: "Lab", href: "/lab", sub: "Lab" },
  { label: "System", href: "/system", sub: "System" },
  { label: "Classic", href: "/classic", sub: "Classic" },
];

const HIDDEN_CHECKS = new Set(["proc:provider", "proc:refresh"]);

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

function hasVal(v) {
  return v !== null && v !== undefined && v !== "" && v !== "-" && v !== "--";
}

const PLAIN_LABELS = {
  ok: "Ok",
  waiting: "Waiting",
  missed: "Missed",
  disabled: "Off",
  not_visible: "Not here",
  healthy: "Healthy",
  degraded: "Degraded",
  warn: "Warn",
  bad: "Fail",
  fail: "Fail",
  connected: "Connected",
  idle: "Idle",
  running: "Running",
  completed: "Done",
  fresh: "Fresh",
  live: "Live",
  stale: "Stale",
  error: "Error",
  failed: "Failed",
  open: "Open",
  closed: "Closed",
  cash: "Cash",
};

function titleCaseWords(s) {
  return String(s || "")
    .replace(/[_-]+/g, " ")
    .replace(/\s+/g, " ")
    .trim()
    .replace(/\b\w/g, (c) => c.toUpperCase());
}

function humanize(s) {
  const raw = String(s || "").trim();
  if (!raw) return "";
  const key = raw.toLowerCase().replace(/\s+/g, "_");
  if (["unknown", "missing", "no_data", "uncached", "muted", "n/a", "null", "undefined"].includes(key)) return "";
  if (PLAIN_LABELS[key]) return PLAIN_LABELS[key];
  if (raw.includes("_") || /^[A-Z0-9]+(?:_[A-Z0-9]+)+$/.test(raw)) return titleCaseWords(raw.toLowerCase());
  return raw;
}

function humanizeCadence(s) {
  let t = String(s || "");
  t = t.replace(/America\/New_York/g, "ET").replace(/America\/Chicago/g, "CT");
  t = t.replace(/\b([01]?\d|2[0-3]):([0-5]\d)\b/g, (_, h, m) => {
    let hr = Number(h);
    const ampm = hr >= 12 ? "PM" : "AM";
    hr = hr % 12 || 12;
    return `${hr}:${m} ${ampm}`;
  });
  t = t.replace(/, when the forward ledger is on this machine/i, "");
  t = t.replace(/, conviction paper/i, "");
  return t.replace(/_/g, " ").replace(/\s+/g, " ").trim();
}

function clockFromText(text) {
  const src = String(text || "");
  const m = src.match(/\b(\d{1,2}):(\d{2})\b/);
  if (!m) return "";
  let hr = Number(m[1]);
  const ampm = hr >= 12 ? "PM" : "AM";
  const shown = `${hr % 12 || 12}:${m[2]} ${ampm}`;
  const zone = /Chicago|\bCT\b/.test(src) && !/New_York|\bET\b|\bEST\b|\bEDT\b/.test(src) ? "CT" : "ET";
  return `${shown} ${zone}`;
}

function shortJobNote(job) {
  const status = String(job.status || "");
  const detail = String(job.detail || "");
  if (status === "missed" || /No success since/i.test(detail)) {
    const clock = clockFromText(detail) || clockFromText(job.expected) || "";
    return clock ? `Missed ${clock} window` : "Missed window";
  }
  if (status === "waiting" || /window is still open/i.test(detail)) return "Window open";
  if (status === "disabled") return "Off";
  if (status === "ok" || status === "not_visible") return "";
  if (/computer may have been off|scheduler was not running/i.test(detail)) return "";
  if (/[A-Z]{3,}_[A-Z0-9_]+/.test(detail)) return "";
  if (detail.length > 42) return "";
  return detail;
}

function plainValue(v) {
  if (v === 0 || v === false) return String(v);
  if (!hasVal(v)) return "";
  const s = String(v);
  if (/^\d/.test(s) || /ms$|req$|names$|%/.test(s)) return s;
  return humanize(s) || s;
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

function fmtCt(iso) {
  if (!iso) return "";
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
  if (ms === null) return "";
  const m = Math.round(ms / 60000);
  if (m < 90) return m + "m";
  const h = Math.round(m / 60);
  if (h < 48) return h + "h";
  return Math.round(h / 24) + "d";
}

function fmtUptime(sec) {
  const s = Number(sec);
  if (!Number.isFinite(s) || s < 0) return "";
  const d = Math.floor(s / 86400);
  const h = Math.floor((s % 86400) / 3600);
  const m = Math.floor((s % 3600) / 60);
  if (d) return d + "d " + h + "h";
  if (h) return h + "h " + m + "m";
  return m + "m";
}

function shortSha(v) {
  const s = String(v || "").trim();
  if (!s) return "";
  return s.length > 14 ? s.slice(0, 12) : s;
}

function pill(status) {
  const raw = String(status || "").toLowerCase().replace(/\s+/g, "_");
  if (!raw || raw === "muted" || raw === "no_data" || raw === "uncached" || raw === "unknown") return "";
  const label = humanize(status);
  if (!label) return "";
  return `<span class="sys-pill ${escapeHtml(raw)}">${escapeHtml(label)}</span>`;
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
    expected: humanizeCadence(j.expected || ""),
    last: j.last_success || null,
    source: j.source || "",
    window_start: j.window_start || null,
    detail: shortJobNote(j),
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
    expected: humanizeCadence(row.expected || (row.cadence_hours != null ? row.cadence_hours + "h cadence" : "")),
    detail: "",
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
        detail: r.reason || "",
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
    { id: "proc:revision", title: "Deploy revision", value: shortSha(health.revision || ident.revision || window.appVersion), status: health.revision || ident.revision ? "ok" : "muted", as_of: health.time || health.started_at, source: "health", detail: "" },
    { id: "proc:appver", title: "Asset version", value: ident.deploy_revision ? String(ident.deploy_revision).slice(0, 8) : "", status: window.appVersion && window.appVersion !== "__APP_VERSION__" ? "ok" : "muted", as_of: health.time, source: "build", detail: ident.build ? "Build " + String(ident.build) : "" },
    { id: "proc:uptime", title: "Uptime", value: fmtUptime(health.uptime_seconds), status: health.status === "ok" ? "ok" : (health.status || "muted"), as_of: health.started_at, source: "health", detail: health.started_at ? fmtCt(health.started_at) : "" },
    { id: "proc:tree", title: "Runtime tree", value: shortSha(health.tree || ident.backend_tree), status: health.uncommitted ? "warn" : "ok", as_of: health.time, source: "health", detail: health.uncommitted ? "Uncommitted changes" : "" },
    { id: "proc:db", title: "Database", value: deep.db_ok === true ? "ok" : deep.db_ok === false ? "fail" : "", status: deep.db_ok === true ? "ok" : deep.db_ok === false ? "bad" : "waiting", as_of: deep.checked_at, source: "health", detail: "" },
    { id: "proc:market", title: "Market token", value: humanize(status.market_state) || (deep.market_token_ok ? "Connected" : ""), status: deep.market_token_ok || status.market_token_ok ? "ok" : "warn", as_of: status.checked_at || deep.checked_at, source: "status", detail: humanize((token.market || {}).status) },
    { id: "proc:account", title: "Account token", value: humanize(status.account_state) || (deep.account_token_ok ? "Connected" : ""), status: deep.account_token_ok || status.account_token_ok ? "ok" : "warn", as_of: status.checked_at || deep.checked_at, source: "status", detail: humanize((token.account || {}).status) },
    { id: "proc:quote", title: "Quote probe", value: qh.ok ? (humanize(qh.price_basis) || "Ok") : humanize(qh.reason), status: qh.ok ? "ok" : (deep.freshness === "pending" ? "waiting" : "warn"), as_of: qh.as_of || deep.checked_at, source: "health", detail: "" },
    { id: "proc:conn", title: "Connection", value: humanize(deep.connection_state), status: deep.connection_state === "connected" ? "ok" : "warn", as_of: deep.checked_at, source: "health", detail: "" },
    { id: "proc:provider", title: "Data provider", value: provider.active_provider || (provider.tripped ? "yahoo" : "schwab"), status: provider.tripped ? "warn" : (provider.active_provider ? "ok" : "muted"), as_of: null, source: "provider", detail: "" },
    { id: "proc:latency", title: "API latency", value: state.latencyMs != null ? state.latencyMs + " ms" : "", status: state.latencyMs != null && state.latencyMs < 1500 ? "ok" : (state.latencyMs != null ? "warn" : "muted"), as_of: health.time, source: "client", detail: "" },
    { id: "proc:metrics", title: "Requests", value: metrics.requests_total != null ? String(metrics.requests_total) + " req" : "", status: Number(metrics.errors_total || 0) > 0 ? "warn" : "ok", as_of: deep.checked_at, source: "health", detail: metrics.errors_total != null ? "errors " + String(metrics.errors_total) : "" },
    { id: "proc:bench", title: "Ready Bench", value: (summary.total ?? (bench.items || []).length) != null && (summary.total ?? (bench.items || []).length) !== 0 ? String(summary.total ?? (bench.items || []).length) + " names" : "", status: summary.flipped_count ? "warn" : (summary.total ? "ok" : "muted"), as_of: bench.as_of || bench.generated_at, source: "bench", detail: [summary.flipped_count != null ? "flipped " + summary.flipped_count : "", summary.near_stop_count != null ? "near stop " + summary.near_stop_count : "", summary.urgent_trim_count != null ? "urgent trim " + summary.urgent_trim_count : ""].filter(Boolean).join(" | ") },
    { id: "proc:desk", title: "Operator desk", value: humanize(desk.status), status: desk.status === "failed" ? "bad" : (desk.status === "running" ? "waiting" : "ok"), as_of: desk.finished_at || desk.started_at, source: "desk", detail: "" },
    { id: "proc:refresh", title: "Refresh pipeline", value: refresh.available ? "Available" : "", status: refresh.available ? "ok" : "warn", as_of: refresh.generated_at, source: "refresh", detail: "" },
  ];
  return rows.filter((r) => !HIDDEN_CHECKS.has(r.id)).map((r) => ({ kind: "check", ...r, raw: r }));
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
    ...applyFilter(processList(), "check"),
  ];
}

function selectedItem() {
  const all = [...jobsList(), ...processList()];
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
  if (!coreEndpointLive() && !payloadOf("/api/health") && !payloadOf("/api/job-heartbeat")) return "";
  const missed = jobsForHealth().filter(jobIssue).length;
  return missed > 0 ? "Degraded" : "Healthy";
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
    if ($("regimeMeta")) $("regimeMeta").textContent = "";
    return;
  }
  const isOpen = Boolean(g.gate_open);
  if (pillEl) pillEl.classList.toggle("open", isOpen);
  if ($("regimeState")) $("regimeState").textContent = "IWM " + (humanize(g.state) || (isOpen ? "Open" : "Cash"));
  if ($("regimeMeta")) $("regimeMeta").textContent = [fmtPrice(g.close), fmtPrice(g.sma200) ? "vs " + fmtPrice(g.sma200) : "", fmtPct(g.gap_pct) ? "(" + fmtPct(g.gap_pct) + ")" : ""].filter(Boolean).join(" ");
  const closes = (g.history || []).map((h) => Number(h.close)).filter(Number.isFinite);
  if ($("regimeSpark")) $("regimeSpark").innerHTML = renderSvgSparkline(closes, { width: 64, height: 20, color: isOpen ? "#00D09C" : "#FFB020", fill: false });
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
  const label = systemHealthLabel();
  flashIfChanged("kpiHealth", label);
  $("kpiHealthCard").classList.toggle("kpi-emerald", label === "Healthy");
  $("kpiHealthCard").classList.toggle("kpi-amber", !label);
  $("kpiHealthCard").classList.toggle("kpi-crimson", label === "Degraded");
  if ($("kpiHealthSub")) $("kpiHealthSub").textContent = "";
  flashIfChanged("kpiRev", shortSha(health.revision || window.appVersion));
  if ($("kpiRevSub")) $("kpiRevSub").textContent = fmtUptime(health.uptime_seconds);
  flashIfChanged("kpiJobs", healthyJobs + " / " + jobs.length + " / " + missed);
  if ($("kpiJobsSub")) $("kpiJobsSub").textContent = "ok / total / missed";
  flashIfChanged("kpiStreams", fresh + " / " + streams.length);
  if ($("kpiStreamsSub")) $("kpiStreamsSub").textContent = "";
  const auth = humanize(status.market_state) || humanize(provider.active_provider) || "";
  flashIfChanged("kpiProc", (state.latencyMs != null ? state.latencyMs + " ms" : ""));
  if ($("kpiProcSub")) $("kpiProcSub").textContent = auth;
  const pillEl = $("syncPill");
  if (pillEl) {
    pillEl.hidden = true;
    pillEl.textContent = "";
  }
}

function setBadge(id) {
  const el = $(id);
  if (!el) return;
  el.hidden = true;
  el.textContent = "";
}

function cell(v) {
  return hasVal(v) ? escapeHtml(v) : "";
}

function renderOverview() {
  const jobs = applyFilter(jobsList(), "job");
  const streams = applyFilter(streamsList(), "stream");
  const checks = applyFilter(processList(), "check").filter((c) => hasVal(plainValue(c.value))).slice(0, 8);
  setBadge("jobsBadge");
  setBadge("streamsBadge");
  setBadge("procBadge");
  $("jobPulse").innerHTML = jobs.length ? jobs.map((j) => `
    <div class="sys-tile ${j.id === state.selectedId ? "selected" : ""}" data-id="${escapeHtml(j.id)}" tabindex="0">
      <div class="sys-tile-top"><strong>${escapeHtml(j.title)}</strong>${pill(j.status)}</div>
      <div class="sys-meta mono">${escapeHtml([fmtCt(j.last), fmtAge(j.last)].filter(Boolean).join(" | "))}</div>
    </div>`).join("") : "";
  if ($("streamRows")) {
    $("streamRows").innerHTML = streams.length ? streams.map((s) => {
      const tone = streamFreshness(s);
      const ageH = ageMs(s.last);
      const pct = ageH == null ? 100 : Math.max(8, Math.min(100, (ageH / 36e5 / 36) * 100));
      return `<div class="sys-stream-row ${s.id === state.selectedId ? "selected" : ""}" data-id="${escapeHtml(s.id)}">
        <span class="sys-stream-name">${escapeHtml(s.title)}</span>
        ${pill(tone)}
        <div class="sys-age-track"><div class="sys-age-fill ${escapeHtml(tone)}" style="width:${pct}%"></div></div>
        <span class="mono sys-prov">${escapeHtml(fmtAge(s.last))}</span>
      </div>`;
    }).join("") : "";
  }
  $("procStrip").innerHTML = checks.map((c) => `
    <div class="sys-telem-card ${c.id === state.selectedId ? "selected" : ""}" data-id="${escapeHtml(c.id)}">
      <span>${escapeHtml(c.title)}</span>
      <strong class="mono">${cell(plainValue(c.value))}</strong>
    </div>`).join("");
}

function emptyRow(cols) {
  return `<tr><td colspan="${cols}" class="sys-empty"></td></tr>`;
}

function renderJobs() {
  const rows = applyFilter(jobsList(), "job");
  $("jobsTbody").innerHTML = rows.length ? rows.map((j) => `
    <tr class="${j.id === state.selectedId ? "selected" : ""}" data-id="${escapeHtml(j.id)}">
      <td><strong>${escapeHtml(j.title)}</strong></td>
      <td class="mono">${cell(j.expected)}</td>
      <td class="mono">${cell(fmtCt(j.last))}</td>
      <td class="mono">${cell(fmtAge(j.last))}</td>
      <td class="mono">${j.duration != null ? escapeHtml(String(j.duration) + (String(j.duration).includes("ms") ? "" : " ms")) : ""}</td>
      <td>${pill(j.status)}</td>
      <td><span class="sys-err">${escapeHtml(j.status === "missed" ? (j.detail || "Missed window") : "")}</span></td>
    </tr>`).join("") : emptyRow(7);
  $("jobsCards").innerHTML = rows.map((j) => `
    <article class="sys-card ${j.id === state.selectedId ? "selected" : ""}" data-id="${escapeHtml(j.id)}">
      <div class="sys-card-top"><strong>${escapeHtml(j.title)}</strong>${pill(j.status)}</div>
      <div class="sys-card-meta mono">${[j.expected, fmtCt(j.last), fmtAge(j.last)].filter(hasVal).map((x) => `<span>${escapeHtml(x)}</span>`).join("")}</div>
    </article>`).join("");
}

function renderStreams() {
  const rows = applyFilter(streamsList(), "stream");
  if ($("streamsTbody")) {
    $("streamsTbody").innerHTML = rows.length ? rows.map((s) => `
      <tr class="${s.id === state.selectedId ? "selected" : ""}" data-id="${escapeHtml(s.id)}">
        <td><strong>${escapeHtml(s.title)}</strong></td>
        <td class="mono">${s.coverage != null ? escapeHtml(String(s.coverage)) : ""}</td>
        <td class="mono">${escapeHtml(s.as_of ? String(s.as_of).slice(0, 19) : "")}</td>
        <td class="mono">${cell(fmtAge(s.last))}</td>
        <td>${cell(s.provider)}</td>
        <td>${pill(streamFreshness(s))}</td>
      </tr>`).join("") : emptyRow(6);
  }
  if ($("streamsCards")) {
    $("streamsCards").innerHTML = rows.map((s) => `
      <article class="sys-card ${s.id === state.selectedId ? "selected" : ""}" data-id="${escapeHtml(s.id)}">
        <div class="sys-card-top"><strong>${escapeHtml(s.title)}</strong>${pill(streamFreshness(s))}</div>
        <div class="sys-card-meta mono">${[s.coverage != null ? "rows " + s.coverage : "", fmtAge(s.last), s.provider].filter(hasVal).map((x) => `<span>${escapeHtml(x)}</span>`).join("")}</div>
      </article>`).join("");
  }
}

function renderProcess() {
  const rows = applyFilter(processList(), "check").filter((c) => hasVal(plainValue(c.value)));
  $("processTbody").innerHTML = rows.length ? rows.map((c) => `
    <tr class="${c.id === state.selectedId ? "selected" : ""}" data-id="${escapeHtml(c.id)}">
      <td><strong>${escapeHtml(c.title)}</strong></td>
      <td class="mono">${cell(plainValue(c.value))}</td>
      <td class="mono">${escapeHtml(c.as_of ? String(c.as_of).slice(0, 19) : "")}</td>
      <td>${pill(c.status)}</td>
    </tr>`).join("") : emptyRow(4);
  $("processCards").innerHTML = rows.map((c) => `
    <article class="sys-card ${c.id === state.selectedId ? "selected" : ""}" data-id="${escapeHtml(c.id)}">
      <div class="sys-card-top"><strong>${escapeHtml(c.title)}</strong>${pill(c.status)}</div>
      <div class="sys-card-meta mono">${hasVal(plainValue(c.value)) ? `<span>${escapeHtml(plainValue(c.value))}</span>` : ""}</div>
    </article>`).join("");
}

function previewHtml(item) {
  if (!item) return "";
  const fields = [];
  const add = (k, v) => { if (hasVal(v) || v === 0) fields.push([k, v]); };
  add("Status", humanize(item.status || item.freshness));
  add("Cadence", item.expected);
  add("Last", (item.last || item.as_of) ? fmtCt(item.last || item.as_of) : null);

  add("Age", fmtAge(item.last || item.as_of));
  add("Duration", item.duration != null ? String(item.duration) + (String(item.duration).includes("ms") ? "" : " ms") : null);
  add("Window start", item.window_start ? fmtCt(item.window_start) : null);
  add("Rows", item.coverage);
  add("Provider", item.provider);
  add("Value", plainValue(item.value));
  add("Next run", item.next_run);
  const err = item.status === "missed" || item.status === "failed" ? (item.detail || "") : "";
  const detail = item.detail && item.detail !== err ? item.detail : "";
  return `
    ${detail ? `<p class="sys-note">${escapeHtml(detail)}</p>` : ""}
    ${err ? `<div class="prev-block"><h4>Error</h4><p class="sys-note">${escapeHtml(err)}</p></div>` : ""}
    ${fields.length ? `<dl class="sys-kv">${fields.map(([k, v]) => `<dt>${escapeHtml(k)}</dt><dd class="mono">${escapeHtml(v)}</dd>`).join("")}</dl>` : ""}`;
}

function renderPreview() {
  const item = selectedItem();
  const title = item ? item.title : "SYSTEM";
  $("prevTitle").textContent = title;
  $("previewBody").innerHTML = previewHtml(item);
  $("drawerTitle").textContent = title;
  $("drawerBody").innerHTML = previewHtml(item);
  if ($("prevBadge")) {
    $("prevBadge").hidden = true;
    $("prevBadge").textContent = "";
  }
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

function redirectStreamsView() {
  const params = new URLSearchParams(window.location.search);
  const hash = String(window.location.hash || "").replace(/^#/, "");
  if (params.get("view") === "streams" || hash === "streams" || hash === "viewStreams") {
    window.location.replace("/data");
    return true;
  }
  return false;
}

function renderAll() {
  if (state.view === "streams") {
    window.location.replace("/data");
    return;
  }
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
    ...BENCH_SEED.map((r) => ({ label: r.ticker + " Bench", sub: r.action_label || r.sector || "", run: () => { window.location.href = "/?ticker=" + encodeURIComponent(r.ticker); } })),
    ...PAGES.map((p) => ({ label: "Go: " + p.label, sub: p.sub, run: () => { window.location.href = p.href; } })),
    { label: "View: Overview", sub: "1", run: () => { state.view = "overview"; renderAll(); } },
    { label: "View: Jobs", sub: "2", run: () => { state.view = "jobs"; renderAll(); } },
    { label: "View: Process", sub: "3", run: () => { state.view = "process"; renderAll(); } },
    { label: "Filter: Issues", sub: "", run: () => { state.filter = "issues"; renderAll(); } },
    { label: "Filter: Healthy", sub: "", run: () => { state.filter = "healthy"; renderAll(); } },
    { label: "Filter: All", sub: "", run: () => { state.filter = "all"; state.query = ""; $("sysSearch").value = ""; renderAll(); } },
    { label: "Refresh", sub: "", run: () => { void refreshAll(true); } },
  ];
  return s ? base.filter((x) => (x.label + " " + x.sub).toLowerCase().includes(s)) : base;
}
function renderPalette(q) {
  const items = paletteItems(q);
  if (state.paletteIdx >= items.length) state.paletteIdx = 0;
  $("paletteList").innerHTML = items.map((it, i) =>
    `<div class="pal-item ${i === state.paletteIdx ? "active" : ""}" data-i="${i}"><strong>${escapeHtml(it.label)}</strong><span class="pal-sub">${escapeHtml(it.sub)}</span></div>`
  ).join("") || `<div class="sys-empty">No matches</div>`;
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
  if (force && $("syncPill")) $("syncPill").textContent = "";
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
  $("viewTabs").querySelectorAll(".chip").forEach((c) => c.addEventListener("click", () => {
    if (c.dataset.view === "streams") { window.location.href = "/data"; return; }
    state.view = c.dataset.view;
    renderAll();
  }));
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
    else if (e.key === "3") { state.view = "process"; renderAll(); }
    else if (e.key === "4") { state.view = "process"; renderAll(); }
    else if (e.key === "j" || e.key === "ArrowDown") { e.preventDefault(); moveSel(1); }
    else if (e.key === "k" || e.key === "ArrowUp") { e.preventDefault(); moveSel(-1); }
    else if (e.key === "Enter") { e.preventDefault(); inspectSelected(); }
  });
}

if (!redirectStreamsView()) {
  hydrateFromCache();
  bindEvents();
  renderAll();
  void refreshAll(false);
}
