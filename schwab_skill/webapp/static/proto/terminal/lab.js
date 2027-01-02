/* Lab -- Tab-Agent Lab Status & Results. Strictly read-only. No govern/approve/order calls. */
import { BENCH_SEED, esc as escapeHtml, renderSvgSparkline, REDUCED_MOTION } from "/static/terminal/data.js";
import { SNAPSHOT } from "/static/terminal/snapshot.js";

import { mountHeader as mountKitHeader } from "/static/proto/terminal/kit.js";
mountKitHeader({ activePage: "lab", bindPalette: false });

const CACHE_VER = "ol_lab_cache_v1:";
const FETCH_MS = 45000;
const TABS = [
  { id: "today", name: "Today", role: "Scan analysis prompts" },
  { id: "debate", name: "Debate", role: "Committee long / cash" },
  { id: "research", name: "Research", role: "Research desk analysis" },
  { id: "backtest", name: "Backtest", role: "Backtest review" },
  { id: "system", name: "System", role: "System scoring" },
];
const PAGES = [
  { href: "/", label: "Home", sub: "Ready Bench" },
  { href: "/ticker", label: "Ticker", sub: "Ticker" },
  { href: "/research", label: "Research", sub: "Research" },
  { href: "/ideas", label: "Ideas", sub: "Ideas" },
  { href: "/journal", label: "Journal", sub: "Journal" },
  { href: "/intel", label: "Intel", sub: "Intel" },
  { href: "/lab", label: "Lab", sub: "Lab" },
  { href: "/system", label: "System", sub: "System" },
  { href: "/classic", label: "Classic", sub: "Classic" },
];

const $ = (id) => (document.getElementById(id) || (id === "syncPill" ? document.getElementById("liveStatus") : null));

const state = {
  view: "agents",
  filter: "all",
  query: "",
  selectedIdx: 0,
  paletteOpen: false,
  paletteIdx: 0,
  drawerOpen: false,
  inspect: false,
  src: "seed",
  iwm: SNAPSHOT.iwm || null,
  board: seedBoard(),
  monitor: seedMonitor(),
  changes: [],
  digest: seedDigest(),
  detail: {},
  detailSrc: {},
  detailInflight: {},
};

function seedBoard() {
  return {
    orders_touched: false,
    digest: null,
    tabs: TABS.map((t) => ({
      tab_id: t.id,
      orders_touched: false,
      prompts: [],
      pending_reviews: [],
      objective: null,
    })),
  };
}

function seedMonitor() {
  return {
    orders_touched: false,
    as_of: null,
    summary: { agents: 0, on_task: 0, waiting_for_you: 0, drifted: 0, stale: 0, off: 0, attention: [] },
    lab: { id: "lab", status: "idle", running: false, enabled: false, flags: [], report: null, task: "Overnight lab" },
    grok: { id: "grok", status: "off", mode: "off", flags: ["mode_off"], task: "Advisory review" },
    workers: TABS.map((t) => ({
      id: t.id,
      kind: "tab",
      tab_id: t.id,
      task: t.role,
      enabled: false,
      status: "idle",
      flags: [],
      last_activity: null,
    })),
    recent_packets: [],
    notes: [],
  };
}

function seedDigest() {
  return { day: null, generated_at: null, tabs: [], errors: [], missing: true, note: "" };
}

function readStore(path) {
  try {
    const raw = window.localStorage?.getItem(CACHE_VER + path);
    if (raw) {
      const o = JSON.parse(raw);
      if (o && o.data !== undefined) return o;
    }
    const legacy = window.localStorage?.getItem("ol_proto_cache_v1:" + path);
    if (legacy) {
      const o = JSON.parse(legacy);
      if (o && o.data !== undefined) return o;
    }
  } catch (e) { /* ignore quota / parse */ }
  return null;
}

function writeStore(path, out) {
  try {
    window.localStorage?.setItem(CACHE_VER + path, JSON.stringify({
      ok: out.ok, status: out.status, data: out.data, saved_at: Date.now(),
    }));
  } catch (e) { /* ignore quota */ }
}

async function fetchJson(path) {
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), FETCH_MS);
  try {
    const headers = { Accept: "application/json" };
    const savedKey = window.localStorage?.getItem("tradingbot.api_key") || window.localStorage?.getItem("tb_operator_key");
    if (savedKey) headers["X-API-Key"] = savedKey;
    const res = await fetch(path, { credentials: "same-origin", headers, signal: ctrl.signal });
    if (res.status === 401) return { ok: false, status: 401, data: null, error: "unauthorized" };
    if (!res.ok) return { ok: false, status: res.status, data: null, error: "http" };
    const json = await res.json();
    const out = { ok: Boolean(json?.ok ?? true), status: res.status, data: json?.data ?? json };
    if (out.ok) writeStore(path, out);
    return out;
  } catch (err) {
    const aborted = String(err?.name || "") === "AbortError";
    return { ok: false, status: 0, data: null, error: aborted ? "timeout" : String(err?.name || err) };
  } finally {
    clearTimeout(timer);
  }
}

function hasVal(v) {
  return v !== null && v !== undefined && v !== "" && v !== "-" && v !== "--";
}

function fmtAge(iso) {
  if (!iso) return "";
  const t = Date.parse(iso);
  if (!Number.isFinite(t)) return String(iso).slice(0, 19);
  const sec = Math.max(0, Math.round((Date.now() - t) / 1000));
  if (sec < 60) return `${sec}s ago`;
  if (sec < 3600) return `${Math.round(sec / 60)}m ago`;
  if (sec < 86400) return `${Math.round(sec / 3600)}h ago`;
  return `${Math.round(sec / 86400)}d ago`;
}

function fmtNum(v, digits = 3) {
  const n = Number(v);
  return Number.isFinite(n) ? n.toFixed(digits) : "";
}

function clip(text, n = 140) {
  const s = String(text || "").replace(/\s+/g, " ").trim();
  if (!s) return "";
  return s.length > n ? `${s.slice(0, n - 1)}...` : s;
}

const PLAIN_LABELS = {
  off: "Off",
  idle: "Idle",
  running: "Running",
  on_task: "Running",
  on: "On",
  active: "Active",
  pending: "Waiting",
  waiting_for_you: "Waiting",
  waiting: "Waiting",
  shadow: "Shadow",
  drifted: "Drifted",
  stale: "Stale",
  complete: "Done",
  promoted: "Promoted",
  approve: "Approved",
  approved: "Approved",
  reject: "Rejected",
  rejected: "Rejected",
  rollback: "Rolled back",
  mode_off: "Off",
  contract_broken: "Contract broken",
  meta_prefix: "Meta prefix",
  short_language: "Short language",
  reject_still_open: "Reject still open",
  max_positions: "Max positions",
  market_cap_penalty: "Market cap penalty",
  parse_failures: "Parse failures",
  api_error: "API error",
  no_report: "No report",
  queued: "Queued",
  success: "Done",
  failed: "Stopped",
  live: "Live",
};

function titleCaseWords(s) {
  return String(s || "")
    .replace(/[_-]+/g, " ")
    .replace(/\s+/g, " ")
    .trim()
    .replace(/\b\w/g, (c) => c.toUpperCase());
}

function humanize(s) {
  const raw = String(s || "").replace(/^\[?(?:SHADOW|DEBUG)[^\]]*\]?\s*-?\s*/i, "").replace(/^DEBUG:\s*/i, "").trim();
  if (!raw) return "";
  const key = raw.toLowerCase().replace(/\s+/g, "_");
  if (PLAIN_LABELS[key]) return PLAIN_LABELS[key];
  if (raw.includes("_") || /^[A-Z0-9]+(?:_[A-Z0-9]+)+$/.test(raw) || /^[A-Z]{2,}$/.test(raw)) {
    return titleCaseWords(raw.toLowerCase());
  }
  return raw;
}

function shortRole(text) {
  const s = String(text || "").replace(/\s+/g, " ").trim();
  if (!s) return "";
  if (/mutate rival prompts/i.test(s)) return "Overnight";
  return clip(s, 42);
}

function tabMeta(id) {
  return TABS.find((t) => t.id === id) || { id, name: titleCaseWords(id || ""), role: "Tab agent" };
}

function workerSub(row) {
  const named = tabMeta(row.tab_id).name;
  if (named && named !== row.title) return named;
  return "";
}

function workersFor(tabId) {
  return (state.monitor.workers || []).filter((w) => String(w.tab_id || "") === tabId);
}

function lastActivityOf(tabId) {
  const rows = workersFor(tabId).map((w) => w.last_activity).filter(Boolean);
  if (!rows.length) return null;
  return rows.slice().sort((a, b) => String(b.created_at || b.day || "").localeCompare(String(a.created_at || a.day || "")))[0];
}

function liveScoreOf(tab) {
  for (const group of tab.prompts || []) {
    const live = group?.live;
    if (live && live.primary_score != null) {
      return { metric: live.primary_metric || "score", score: live.primary_score, n: live.n, sample: live.sample_status };
    }
  }
  return null;
}

function agentStatus(tab) {
  const pending = (tab.pending_reviews || []).length;
  const workers = workersFor(tab.tab_id);
  const flags = workers.flatMap((w) => w.flags || []);
  const statuses = workers.map((w) => String(w.status || ""));
  if (pending || flags.includes("waiting_for_you") || statuses.includes("waiting_for_you")) return "pending";
  if (statuses.includes("drifted") || statuses.includes("stale")) return statuses.includes("drifted") ? "drifted" : "stale";
  if (statuses.includes("on_task") || workers.some((w) => w.enabled)) return "on_task";
  if (statuses.includes("off") || workers.every((w) => w.enabled === false)) return "off";
  return "idle";
}

function bucketOf(status) {
  const s = String(status || "").toLowerCase();
  if (["on_task", "running", "on", "active"].includes(s)) return "active";
  if (["pending", "waiting_for_you", "shadow"].includes(s)) return "pending";
  return "idle";
}

function changeStatus(row) {
  const action = String(row.action || "").toLowerCase();
  if (action.includes("pending") || action.includes("shadow") || action.includes("propos")) return "pending";
  if (action.includes("promot") || action.includes("approv") || action.includes("install")) return "active";
  return "idle";
}

function matchesQuery(text) {
  const q = state.query.trim().toLowerCase();
  if (!q) return true;
  return String(text || "").toLowerCase().includes(q);
}

function agentRows() {
  return (state.board.tabs || []).map((tab) => {
    const meta = tabMeta(tab.tab_id);
    const status = agentStatus(tab);
    const activity = lastActivityOf(tab.tab_id);
    const score = liveScoreOf(tab);
    const pending = (tab.pending_reviews || []).length;
    const changes = (state.changes || []).filter((c) => c.tab_id === tab.tab_id).length;
    return {
      kind: "agent",
      id: tab.tab_id,
      tab_id: tab.tab_id,
      title: meta.name,
      role: meta.role,
      status,
      bucket: bucketOf(status === "pending" ? "pending" : status),
      last: activity ? `${activity.day || ""} ${activity.ticker || ""}`.trim() || fmtAge(activity.created_at) : "",
      lastAge: activity ? fmtAge(activity.created_at || activity.day) : "",
      pending,
      changes,
      score,
      raw: tab,
      hay: `${tab.tab_id} ${meta.name} ${meta.role} ${status}`,
    };
  }).filter((r) => (state.filter === "all" || r.bucket === state.filter) && matchesQuery(r.hay));
}

function changeRows() {
  return (state.changes || []).slice().reverse().map((row, i) => {
    const status = changeStatus(row);
    return {
      kind: "change",
      id: `${row.ts || ""}:${row.tab_id || ""}:${row.version_id || i}`,
      tab_id: row.tab_id,
      title: humanize(row.action) || "Change",
      status,
      bucket: bucketOf(status),
      ts: row.ts,
      summary: row.why || row.what_changed || row.summary || "",
      raw: row,
      hay: `${row.ts} ${row.tab_id} ${row.action} ${row.prompt_key} ${row.why} ${row.what_changed}`,
    };
  }).filter((r) => (state.filter === "all" || r.bucket === state.filter) && matchesQuery(r.hay));
}

function digestRows() {
  const tabs = state.digest?.tabs || [];
  if (!tabs.length) {
    return TABS.map((t) => ({
      kind: "digest",
      id: t.id,
      tab_id: t.id,
      title: t.name,
      status: "idle",
      bucket: "idle",
      raw: { tab_id: t.id, live: [], events: [], missing: true },
      hay: `${t.id} ${t.name} digest`,
    })).filter((r) => (state.filter === "all" || r.bucket === state.filter) && matchesQuery(r.hay));
  }
  return tabs.map((tab) => {
    const live = (tab.live || [])[0] || {};
    const pendingish = (tab.events || []).some((e) => String(e.action || "").includes("pending"));
    const status = tab.error ? "stale" : pendingish ? "pending" : (tab.live || []).length ? "on_task" : "idle";
    return {
      kind: "digest",
      id: tab.tab_id,
      tab_id: tab.tab_id,
      title: tabMeta(tab.tab_id).name,
      status,
      bucket: bucketOf(status),
      live,
      raw: tab,
      hay: `${tab.tab_id} ${JSON.stringify(tab.live || [])} ${(tab.events || []).map((e) => e.action).join(" ")}`,
    };
  }).filter((r) => (state.filter === "all" || r.bucket === state.filter) && matchesQuery(r.hay));
}

function monitorRows() {
  const lab = state.monitor.lab || {};
  const grok = state.monitor.grok || {};
  const extras = [
    {
      kind: "monitor",
      id: "lab",
      tab_id: "lab",
      title: "Overnight lab",
      role: shortRole(lab.task) || "Overnight",
      status: lab.running ? "running" : (lab.status || "idle"),
      bucket: lab.running ? "active" : bucketOf(lab.status),
      last: lab.report?.night_id || "",
      raw: lab,
      hay: `lab ${lab.status} ${lab.task}`,
    },
    {
      kind: "monitor",
      id: "grok",
      tab_id: "grok",
      title: "Grok specialist",
      role: shortRole(grok.task) || "Advisory",
      status: grok.status || "off",
      bucket: grok.status === "on_task" ? "active" : "idle",
      last: grok.mode || "",
      raw: grok,
      hay: `grok ${grok.status} ${grok.mode}`,
    },
  ];
  const workers = (state.monitor.workers || []).map((w) => ({
    kind: "monitor",
    id: w.id,
    tab_id: w.tab_id,
    title: tabMeta(w.tab_id).name || humanize(w.id),
    role: shortRole(w.task) || "",
    status: w.status || "idle",
    bucket: bucketOf(w.status),
    last: w.last_activity ? `${w.last_activity.day || ""} ${w.last_activity.ticker || ""}`.trim() : "",
    raw: w,
    hay: `${w.id} ${w.tab_id} ${w.status} ${w.task} ${(w.flags || []).join(" ")}`,
  }));
  return [...extras, ...workers].filter((r) => (state.filter === "all" || r.bucket === state.filter) && matchesQuery(r.hay));
}

function currentRows() {
  if (state.view === "changes") return changeRows();
  if (state.view === "digest") return digestRows();
  if (state.view === "monitor") return monitorRows();
  return agentRows();
}

function selectedRow() {
  const rows = currentRows();
  if (!rows.length) return null;
  if (state.selectedIdx >= rows.length) state.selectedIdx = rows.length - 1;
  if (state.selectedIdx < 0) state.selectedIdx = 0;
  return rows[state.selectedIdx];
}

function flashEl(el, next) {
  if (!el) return;
  const prev = el.textContent;
  el.textContent = next;
  if (prev && prev !== next && prev !== "-" && next !== "-" && !REDUCED_MOTION) {
    el.classList.remove("flash");
    void el.offsetWidth;
    el.classList.add("flash");
  }
}

function renderLabNote() {
  const note = document.getElementById("labOfflineNote");
  if (note) {
    note.hidden = true;
    note.textContent = "";
  }
}

function setSrcBadge(kind) {
  state.src = kind;
  const badge = $("srcBadge");
  const sync = $("syncPill");
  if (badge) {
    badge.hidden = true;
    badge.textContent = "";
  }
  if (sync) {
    sync.hidden = true;
    sync.textContent = "";
  }
}

function renderRegime() {
  const g = state.iwm;
  const pill = $("regimePill");
  if (!g) {
    if ($("regimeMeta")) $("regimeMeta").textContent = "";
    return;
  }
  const isOpen = Boolean(g.gate_open);
  if (pill) pill.classList.toggle("open", isOpen);
  if ($("regimeState")) $("regimeState").textContent = `IWM ${humanize(g.state) || (isOpen ? "Open" : g.status === "unavailable" ? "" : "Cash")}`.trim();
  const close = g.close ?? g.last_close;
  const sma = g.sma200;
  const gap = g.gap_pct ?? g.pct_gap;
  if ($("regimeMeta")) {
    $("regimeMeta").textContent = close != null
      ? `${Number(close).toFixed(2)} vs ${sma != null ? Number(sma).toFixed(2) : ""} (${gap != null ? `${Number(gap).toFixed(1)}%` : ""})`.replace(" vs  ()", "").replace(" ()", "")
      : "";
  }
  const closes = (g.history || []).map((h) => Number(h.close)).filter(Number.isFinite);
  if ($("regimeSpark")) $("regimeSpark").innerHTML = renderSvgSparkline(closes, { width: 64, height: 20, color: isOpen ? "#00D09C" : "#FFB020", fill: false });
}

function renderKpis() {
  const tabs = state.board.tabs || [];
  const active = tabs.filter((t) => bucketOf(agentStatus(t)) === "active").length;
  flashEl($("kpiAgents"), `${active} / ${tabs.length || TABS.length}`);
  if ($("kpiAgentsSub")) $("kpiAgentsSub").textContent = "";

  const lab = state.monitor.lab || {};
  const labStatus = humanize(lab.running ? "running" : (lab.status || "idle"));
  flashEl($("kpiLab"), labStatus);
  if ($("kpiLabSub")) $("kpiLabSub").textContent = state.monitor.as_of ? fmtAge(state.monitor.as_of) : "";

  const pending = tabs.reduce((n, t) => n + (t.pending_reviews || []).length, 0);
  flashEl($("kpiChanges"), String((state.changes || []).length));
  if ($("kpiChangesSub")) $("kpiChangesSub").textContent = pending ? `${pending} pending` : "";

  const day = state.digest?.day || state.board.digest?.day;
  const gen = state.digest?.generated_at || state.board.digest?.generated_at;
  flashEl($("kpiDigest"), day || "");
  if ($("kpiDigestSub")) $("kpiDigestSub").textContent = gen ? fmtAge(gen) : "";

  if ($("kpiGov")) $("kpiGov").textContent = "";
}

function statusPill(status) {
  const s = String(status || "idle");
  const cls = s.toLowerCase().replace(/\s+/g, "_");
  return `<span class="st-pill ${escapeHtml(cls)}">${escapeHtml(humanize(s) || "Idle")}</span>`;
}

function theadHtml() {
  if (state.view === "changes") {
    return `<tr><th>TIME</th><th>TAB</th><th>CHANGE</th><th>STATUS</th><th>SUMMARY</th></tr>`;
  }
  if (state.view === "monitor") {
    return `<tr><th>WORKER</th><th>ROLE</th><th>STATUS</th><th>LAST</th><th>FLAGS</th></tr>`;
  }
  return `<tr><th>TAB</th><th>ROLE</th><th>STATUS</th><th>LAST</th><th class="num">CHANGES</th><th>RESULT</th></tr>`;
}

function scoreText(score) {
  if (!score) return "";
  const bits = [];
  if (score.metric) bits.push(humanize(score.metric));
  const n = fmtNum(score.score);
  if (n) bits.push(n);
  if (score.n != null) bits.push("n=" + score.n);
  return bits.join(" ");
}

function cell(v) {
  return hasVal(v) ? escapeHtml(v) : "";
}

function rowHtml(row, idx) {
  const sel = idx === state.selectedIdx ? "selected" : "";
  if (row.kind === "change") {
    return `<tr class="${sel}" data-idx="${idx}">
      <td class="mono">${cell(row.ts)}</td>
      <td>${cell(tabMeta(row.tab_id).name || humanize(row.tab_id))}</td>
      <td><strong>${escapeHtml(row.title)}</strong></td>
      <td>${statusPill(row.status)}</td>
      <td><span class="lab-clip">${cell(clip(row.summary, 90))}</span></td>
    </tr>`;
  }
  if (row.kind === "monitor") {
    const flags = (row.raw.flags || []).slice(0, 3).map(humanize).filter(Boolean).join(", ");
    const last = row.id === "grok" ? humanize(row.last) : row.last;
    return `<tr class="${sel}" data-idx="${idx}">
      <td><div class="lab-id"><strong>${escapeHtml(row.title)}</strong>${workerSub(row) ? `<span>${escapeHtml(workerSub(row))}</span>` : ""}</div></td>
      <td><span class="lab-clip">${cell(clip(row.role, 80))}</span></td>
      <td>${statusPill(row.status)}</td>
      <td class="mono">${cell(last)}</td>
      <td><span class="lab-clip">${cell(flags)}</span></td>
    </tr>`;
  }
  return `<tr class="${sel}" data-idx="${idx}">
    <td><div class="lab-id"><strong>${escapeHtml(row.title || tabMeta(row.tab_id).name)}</strong></div></td>
    <td>${escapeHtml(row.role || tabMeta(row.tab_id).role)}</td>
    <td>${statusPill(row.status)}</td>
    <td><span class="lab-muted">${cell(row.lastAge)}</span><span class="lab-clip">${cell(row.last)}</span></td>
    <td class="num mono">${escapeHtml(String(row.changes ?? 0))} / ${escapeHtml(String(row.pending ?? 0))}p</td>
    <td><span class="lab-clip">${cell(scoreText(row.score))}</span></td>
  </tr>`;
}

function cardHtml(row, idx) {
  const sel = idx === state.selectedIdx ? "selected" : "";
  const title = row.kind === "change" ? `${tabMeta(row.tab_id).name || humanize(row.tab_id)} ${row.title}`.trim() : (row.title || humanize(row.id));
  const meta = row.kind === "change"
    ? [row.ts, clip(row.summary, 70)].filter(hasVal).join(" | ")
    : [row.role, row.lastAge || row.last].filter(hasVal).join(" | ");
  return `<article class="lab-card ${sel}" data-idx="${idx}">
    <div class="lab-card-top"><strong class="mono">${escapeHtml(title)}</strong>${statusPill(row.status)}</div>
    <div class="lab-card-meta">${escapeHtml(meta)}</div>
  </article>`;
}

function digestCardHtml(row, idx) {
  const live = row.live || (row.raw.live || [])[0] || {};
  const events = (row.raw.events || []).map((e) => humanize(e.action)).filter(Boolean).join(", ");
  const sel = idx === state.selectedIdx ? "selected" : "";
  const metric = live.primary_metric ? humanize(live.primary_metric) : "Score";
  return `<article class="digest-card ${sel}" data-idx="${idx}">
    <div class="digest-head"><strong>${escapeHtml(row.title || tabMeta(row.tab_id).name)}</strong>${statusPill(row.status)}</div>
    <div class="digest-metrics">
      ${hasVal(live.version_id) ? `<div><span>Version</span><strong class="mono">${escapeHtml(live.version_id)}</strong></div>` : ""}
      ${fmtNum(live.primary_score) ? `<div><span>${escapeHtml(metric)}</span><strong class="mono">${escapeHtml(fmtNum(live.primary_score))}</strong></div>` : ""}
      ${live.n != null ? `<div><span>N</span><strong class="mono">${escapeHtml(live.n)}</strong></div>` : ""}
    </div>
    ${events || row.raw.error ? `<p class="digest-events">${escapeHtml([events, row.raw.error].filter(Boolean).join(" | "))}</p>` : ""}
  </article>`;
}

function emptyHtml() {
  return `<tr><td colspan="6"></td></tr>`;
}

function renderTable() {
  const rows = currentRows();
  if (state.selectedIdx >= rows.length) state.selectedIdx = Math.max(0, rows.length - 1);
  const digestMode = state.view === "digest";
  $("labTableWrap").hidden = digestMode;
  $("digestStack").hidden = !digestMode;
  $("labCards").hidden = digestMode;
  if (digestMode) {
    $("digestStack").innerHTML = rows.length ? rows.map((r, i) => digestCardHtml(r, i)).join("") : "";
    $("labCards").innerHTML = "";
  } else {
    $("labThead").innerHTML = theadHtml();
    $("labTbody").innerHTML = rows.length ? rows.map((r, i) => rowHtml(r, i)).join("") : emptyHtml();
    $("labCards").innerHTML = rows.length ? rows.map((r, i) => cardHtml(r, i)).join("") : "";
  }
  bindRowClicks();
  renderPreview();
}

function bindRowClicks() {
  const pick = (idx, expand) => {
    state.selectedIdx = idx;
    renderTable();
    if (expand || window.matchMedia("(max-width: 768px)").matches) openDrawer();
  };
  $("labTbody").querySelectorAll("tr[data-idx]").forEach((el) => {
    el.addEventListener("click", () => pick(Number(el.dataset.idx), false));
  });
  $("labCards").querySelectorAll("[data-idx]").forEach((el) => {
    el.addEventListener("click", () => pick(Number(el.dataset.idx), true));
  });
  $("digestStack").querySelectorAll("[data-idx]").forEach((el) => {
    el.addEventListener("click", () => pick(Number(el.dataset.idx), window.matchMedia("(max-width: 768px)").matches));
  });
}

function stat(label, value) {
  if (!hasVal(value) && value !== 0 && value !== false) return "";
  return `<div class="prev-stat"><span>${escapeHtml(label)}</span><strong class="mono">${escapeHtml(value)}</strong></div>`;
}

function opsLogsLink() {
  return `<p class="prev-note"><a class="lab-ops-link" href="/data">Ops logs</a></p>`;
}

function flagsHtml(flags) {
  const rows = Array.isArray(flags) ? flags.map(humanize).filter(Boolean) : [];
  if (!rows.length) return "";
  return `<div class="flag-row">${rows.map((f) => `<span class="st-pill">${escapeHtml(f)}</span>`).join("")}</div>`;
}

function previewHtml(row) {
  if (!row) return "";
  if (row.kind === "change") {
    const c = row.raw || {};
    const before = c.before || {};
    const after = c.after || {};
    const beforeLine = [before.n != null ? "n=" + before.n : "", fmtNum(before.primary_score) ? (humanize(before.primary_metric || "") + " " + fmtNum(before.primary_score)) : "", fmtNum(before.max_drawdown) ? "DD " + fmtNum(before.max_drawdown) : ""].filter(Boolean).join(" ");
    const afterLine = [after.n != null ? "n=" + after.n : "", fmtNum(after.primary_score) ? (humanize(after.primary_metric || "") + " " + fmtNum(after.primary_score)) : "", fmtNum(after.max_drawdown) ? "DD " + fmtNum(after.max_drawdown) : ""].filter(Boolean).join(" ");
    return `
      <div class="prev-grid">
        ${stat("Tab", tabMeta(c.tab_id).name || humanize(c.tab_id))}
        ${stat("Action", humanize(c.action))}
        ${stat("Version", c.version_id)}
        ${stat("Sample", c.sample_size)}
      </div>
      ${c.why ? `<div class="prev-block"><h4>Why</h4><p class="prev-note">${escapeHtml(clip(c.why, 180))}</p></div>` : ""}
      ${c.what_changed ? `<div class="prev-block"><h4>Changed</h4><p class="prev-note">${escapeHtml(clip(c.what_changed, 180))}</p></div>` : ""}
      ${beforeLine || afterLine ? `<div class="prev-block"><h4>Before / after</h4>
        ${beforeLine ? `<p class="prev-note">Before ${escapeHtml(beforeLine)}</p>` : ""}
        ${afterLine ? `<p class="prev-note">After ${escapeHtml(afterLine)}</p>` : ""}
      </div>` : ""}
      ${opsLogsLink()}`;
  }
  if (row.kind === "digest") {
    const tab = row.raw || {};
    const lives = (tab.live || []).map((live) => `<div class="prompt-line">
      <strong>${escapeHtml(humanize(live.prompt_key || "Live"))}</strong>
      <p class="excerpt">${escapeHtml([live.n != null ? "n=" + live.n : "", fmtNum(live.primary_score) ? (humanize(live.primary_metric || "score") + " " + fmtNum(live.primary_score)) : ""].filter(Boolean).join(" · "))}</p>
    </div>`).join("");
    const events = (tab.events || []).map((e) => `<p class="excerpt">${escapeHtml([humanize(e.action), humanize(e.prompt_key || ""), clip(e.why || "", 80)].filter(Boolean).join(" · "))}</p>`).join("");
    return `
      <div class="prev-grid">
        ${stat("Day", state.digest?.day)}
        ${stat("Tab", tabMeta(tab.tab_id).name || humanize(tab.tab_id))}
      </div>
      ${lives ? `<div class="prev-block"><h4>Live scores</h4>${lives}</div>` : ""}
      ${events ? `<div class="prev-block"><h4>Events</h4>${events}</div>` : ""}
      ${opsLogsLink()}`;
  }
  if (row.kind === "monitor") {
    const w = row.raw || {};
    const decisions = (w.last_decisions || []).slice(0, 6).map((d) =>
      `<div class="prev-pillar-row"><span>${escapeHtml([d.ticker, d.as_of].filter(Boolean).join(" "))}</span><strong class="mono">${escapeHtml([humanize(d.decision), d.realized_return_pct].filter((x) => x != null && x !== "").join(" "))}</strong></div>`
    ).join("");
    return `
      <div class="prev-grid">
        ${stat("Status", humanize(w.status || row.status))}
        ${stat("Enabled", w.enabled ? "Yes" : "No")}
      </div>
      ${row.role ? `<div class="prev-block"><h4>Role</h4><p class="prev-note">${escapeHtml(row.role)}</p></div>` : ""}
      ${flagsHtml(w.flags)}
      ${decisions ? `<div class="prev-block"><h4>Last decisions</h4>${decisions}</div>` : ""}
      ${opsLogsLink()}`;
  }

  const tabId = row.tab_id;
  const detail = state.detail[tabId];
  const boardTab = row.raw || {};
  const workers = workersFor(tabId);
  const score = detail?.score || {};
  const versions = (score.versions || []).filter((v) => v.status === "live").slice(0, 4);
  const pendingCount = (boardTab.pending_reviews || []).length;
  const objective = clip(detail?.objective?.statement || boardTab.objective?.statement || "", 120);
  return `
    <div class="prev-grid">
      ${stat("Status", humanize(row.status))}
      ${detail ? stat("Enabled", detail.enabled ? "Yes" : "No") : ""}
      ${detail ? stat("Shadow", detail.shadow_enabled ? "On" : "Off") : ""}
      ${pendingCount ? stat("Waiting", pendingCount) : ""}
    </div>
    ${objective ? `<div class="prev-block"><h4>Objective</h4><p class="prev-note">${escapeHtml(objective)}</p></div>` : ""}
    ${versions.length ? `<div class="prev-block"><h4>Live score</h4>${versions.map((v) => `<p class="excerpt">${escapeHtml([humanize(v.prompt_key || ""), fmtNum(v.primary_score) ? (humanize(v.primary_metric || "") + " " + fmtNum(v.primary_score)) : "", v.n != null ? "n=" + v.n : ""].filter(Boolean).join(" · "))}</p>`).join("")}</div>` : ""}
    ${workers.length ? `<div class="prev-block"><h4>Monitor</h4>${workers.slice(0, 4).map((w) => `<p class="excerpt">${escapeHtml([tabMeta(w.tab_id).name || humanize(w.id), humanize(w.status)].filter(Boolean).join(" · "))}</p>`).join("")}</div>` : ""}
    ${opsLogsLink()}`;
}

function renderPreview() {
  const row = selectedRow();
  const title = row ? (row.title || tabMeta(row.tab_id).name || humanize(row.id) || "Lab") : "Lab";
  $("prevTitle").textContent = title;
  $("drawerTitle").textContent = title;
  const html = previewHtml(row);
  const body = $("previewBody");
  if (!REDUCED_MOTION) {
    body.classList.add("swap");
    setTimeout(() => body.classList.remove("swap"), 120);
  }
  body.innerHTML = html;
  $("drawerBody").innerHTML = html;
  if ($("prevBadge")) {
    $("prevBadge").hidden = true;
    $("prevBadge").textContent = "";
  }
  if (row && row.kind === "agent" && row.tab_id) loadDetail(row.tab_id);
}

async function loadDetail(tabId) {
  if (!tabId || ["lab", "grok", "digest", "changes"].includes(tabId)) return;
  if (state.detailInflight[tabId]) return;
  const path = `/api/tab-agent/${encodeURIComponent(tabId)}`;
  const cached = readStore(path);
  if (cached?.data && !state.detail[tabId]) {
    state.detail[tabId] = cached.data;
    state.detailSrc[tabId] = "cached";
    if (selectedRow()?.tab_id === tabId) {
      $("previewBody").innerHTML = previewHtml(selectedRow());
      $("drawerBody").innerHTML = $("previewBody").innerHTML;
    }
  }
  if (state.detailSrc[tabId] === "live") return;
  state.detailInflight[tabId] = true;
  const res = await fetchJson(path);
  state.detailInflight[tabId] = false;
  if (res.ok && res.data) {
    state.detail[tabId] = res.data;
    state.detailSrc[tabId] = "live";
  } else if (state.detail[tabId]) {
    state.detailSrc[tabId] = "cached";
  } else {
    state.detailSrc[tabId] = "offline";
  }
  if (selectedRow()?.tab_id === tabId && selectedRow()?.kind === "agent") {
    $("previewBody").innerHTML = previewHtml(selectedRow());
    $("drawerBody").innerHTML = $("previewBody").innerHTML;
  }
}

function applyCached() {
  const board = readStore("/api/tab-agents");
  const monitor = readStore("/api/tab-agents/monitor");
  const changes = readStore("/api/tab-agent/changes?limit=40") || readStore("/api/tab-agent/changes");
  const digest = readStore("/api/tab-agent/digest");
  const iwm = readStore("/api/iwm-gate");
  let hit = false;
  if (board?.data?.tabs) { state.board = board.data; hit = true; }
  if (monitor?.data) { state.monitor = monitor.data; hit = true; }
  if (changes?.data) {
    state.changes = Array.isArray(changes.data) ? changes.data : (changes.data.changes || []);
    hit = true;
  }
  if (digest?.data) { state.digest = digest.data; hit = true; }
  if (iwm?.data) { state.iwm = iwm.data; hit = true; }
  else if (!state.iwm && SNAPSHOT.iwm) state.iwm = SNAPSHOT.iwm;
  if (hit) setSrcBadge("cached");
  else setSrcBadge("seed");
}

function renderAll() {
  renderRegime();
  renderKpis();
  renderTable();
}

async function refreshAll({ silent } = {}) {
  if (!silent) setSrcBadge(state.src === "seed" ? "seed" : "cached");
  const paths = {
    board: "/api/tab-agents",
    monitor: "/api/tab-agents/monitor",
    changes: "/api/tab-agent/changes?limit=40",
    digest: "/api/tab-agent/digest",
    iwm: "/api/iwm-gate",
  };
  const results = await Promise.all(Object.values(paths).map((p) => fetchJson(p)));
  const [boardR, monR, chR, digR, iwmR] = results;
  const boardLive = Boolean(boardR.ok && boardR.data);
  const monLive = Boolean(monR.ok && monR.data);
  if (boardLive) state.board = boardR.data;
  if (monLive) state.monitor = monR.data;
  if (chR.ok && chR.data) {
    state.changes = Array.isArray(chR.data) ? chR.data : (chR.data.changes || []);
  }
  if (digR.ok && digR.data) state.digest = digR.data;
  if (iwmR.ok && iwmR.data) state.iwm = iwmR.data;

  if (boardLive || monLive) setSrcBadge("live");
  else if (state.src === "cached" || readStore("/api/tab-agents") || readStore("/api/tab-agents/monitor")) setSrcBadge("cached");
  else setSrcBadge("offline");
  renderLabNote();
  for (const tabId of Object.keys(state.detailSrc)) {
    if (state.detailSrc[tabId] === "live") state.detailSrc[tabId] = "cached";
  }
  renderAll();
}

function setView(view) {
  state.view = view;
  state.selectedIdx = 0;
  $("viewTabs").querySelectorAll(".chip").forEach((c) => {
    const on = c.dataset.view === view;
    c.classList.toggle("active", on);
    c.setAttribute("aria-selected", on ? "true" : "false");
  });
  renderTable();
}

function setFilter(filter) {
  state.filter = filter;
  state.selectedIdx = 0;
  $("statusFilters").querySelectorAll(".chip").forEach((c) => c.classList.toggle("active", c.dataset.filter === filter));
  renderTable();
}

function openDrawer() {
  state.drawerOpen = true;
  const d = $("labDrawer");
  d.hidden = false;
  d.classList.add("open");
}
function closeDrawer() {
  state.drawerOpen = false;
  const d = $("labDrawer");
  d.classList.remove("open");
  d.hidden = true;
}

function paletteItems(q) {
  const s = q.trim().toLowerCase();
  const items = [
    ...PAGES.map((p) => ({ label: p.label, sub: p.sub, run: () => { window.location.href = p.href; } })),
    ...BENCH_SEED.map((r) => ({ label: `${r.ticker} Bench`, sub: r.action_label || r.sector || "", run: () => { window.location.href = `/?ticker=${encodeURIComponent(r.ticker)}`; } })),
    { label: "View: Agents", sub: "1", run: () => setView("agents") },
    { label: "View: Changes", sub: "2", run: () => setView("changes") },
    { label: "View: Digest", sub: "3", run: () => setView("digest") },
    { label: "View: Monitor", sub: "4", run: () => setView("monitor") },
    { label: "Filter: All", sub: "", run: () => setFilter("all") },
    { label: "Filter: Active", sub: "", run: () => setFilter("active") },
    { label: "Filter: Pending", sub: "", run: () => setFilter("pending") },
    { label: "Filter: Idle", sub: "", run: () => setFilter("idle") },
    { label: "Refresh", sub: "", run: () => { void refreshAll(); } },
  ];
  return s ? items.filter((x) => `${x.label} ${x.sub}`.toLowerCase().includes(s)) : items;
}

function renderPalette(q) {
  const items = paletteItems(q);
  if (state.paletteIdx >= items.length) state.paletteIdx = 0;
  $("paletteList").innerHTML = items.map((it, i) =>
    `<div class="pal-item ${i === state.paletteIdx ? "active" : ""}" data-i="${i}"><strong>${escapeHtml(it.label)}</strong><span class="pal-sub">${escapeHtml(it.sub)}</span></div>`
  ).join("") || `<div class="pal-item"><strong>No matches</strong></div>`;
  $("paletteList").querySelectorAll(".pal-item[data-i]").forEach((el) => {
    el.addEventListener("click", () => { items[Number(el.dataset.i)].run(); closePalette(); });
  });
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

function typingTarget(el) {
  if (!el) return false;
  const tag = String(el.tagName || "").toLowerCase();
  return tag === "input" || tag === "textarea" || el.isContentEditable;
}

$("brandHome").addEventListener("click", () => { window.location.href = "/"; });
$("paletteTrigger").addEventListener("click", openPalette);
$("paletteModal").addEventListener("click", (e) => { if (e.target === $("paletteModal")) closePalette(); });
$("paletteInput").addEventListener("input", (e) => { state.paletteIdx = 0; renderPalette(e.target.value); });
$("drawerClose").addEventListener("click", closeDrawer);
$("labDrawer").addEventListener("click", (e) => { if (e.target === $("labDrawer")) closeDrawer(); });
$("viewTabs").querySelectorAll(".chip").forEach((c) => c.addEventListener("click", () => setView(c.dataset.view)));
$("statusFilters").querySelectorAll(".chip").forEach((c) => c.addEventListener("click", () => setFilter(c.dataset.filter)));
$("labSearch").addEventListener("input", (e) => { state.query = e.target.value; state.selectedIdx = 0; renderTable(); });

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
  if (typingTarget(e.target)) return;
  if (e.key === "/") { e.preventDefault(); openPalette(); return; }
  if (e.key === "r" || e.key === "R") { e.preventDefault(); void refreshAll(); return; }
  if (e.key === "1") { setView("agents"); return; }
  if (e.key === "2") { setView("changes"); return; }
  if (e.key === "3") { setView("digest"); return; }
  if (e.key === "4") { setView("monitor"); return; }
  const rows = currentRows();
  if (e.key === "j" || e.key === "ArrowDown") {
    e.preventDefault();
    state.selectedIdx = Math.min(Math.max(0, rows.length - 1), state.selectedIdx + 1);
    renderTable();
  } else if (e.key === "k" || e.key === "ArrowUp") {
    e.preventDefault();
    state.selectedIdx = Math.max(0, state.selectedIdx - 1);
    renderTable();
  } else if (e.key === "Enter" && rows[state.selectedIdx]) {
    e.preventDefault();
    state.inspect = true;
    renderPreview();
    if (window.matchMedia("(max-width: 768px)").matches) openDrawer();
    else $("previewRail").scrollIntoView({ block: "nearest" });
  }
});

applyCached();
renderAll();
void refreshAll({ silent: true });
