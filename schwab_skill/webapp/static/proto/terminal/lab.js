/* Lab — Tab-Agent Lab Status & Results. Strictly read-only. No govern/approve/order calls. */
import { BENCH_SEED, esc as escapeHtml, renderSvgSparkline, REDUCED_MOTION } from "/static/terminal/data.js";
import { SNAPSHOT } from "/static/terminal/snapshot.js";

import { mountHeader as mountKitHeader } from "/static/proto/terminal/kit.js";
// Shared Terminal Pro kit header + palette shell; this page keeps its own palette items.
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
  { href: "/ticker", label: "Ticker", sub: "Classic ticker screen" },
  { href: "/research", label: "Research Desk", sub: "Research" },
  { href: "/ideas", label: "Ideas", sub: "Classic ideas" },
  { href: "/journal", label: "Journal", sub: "Classic journal" },
  { href: "/data", label: "Data", sub: "Classic data" },
  { href: "/intel", label: "Intel", sub: "Intel desk" },
  { href: "/lab", label: "Lab", sub: "Tab-agent lab monitor" },
  { href: "/system", label: "System", sub: "System desk" },
  { href: "/classic", label: "Classic Home", sub: "Previous dashboard" },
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
    lab: { id: "lab", status: "idle", running: false, enabled: false, flags: [], report: null, task: "Overnight lab telemetry" },
    grok: { id: "grok", status: "off", mode: "off", flags: ["mode_off"], task: "Advisory specialist review" },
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
    notes: ["Read-only monitor. Approve, reject, and rollback stay off this page."],
  };
}

function seedDigest() {
  return { day: null, generated_at: null, tabs: [], errors: [], missing: true, note: "Digest file not cached yet." };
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

function fmtAge(iso) {
  if (!iso) return "—";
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
  return Number.isFinite(n) ? n.toFixed(digits) : "—";
}

function clip(text, n = 140) {
  const s = String(text || "").replace(/\s+/g, " ").trim();
  if (!s) return "—";
  return s.length > n ? `${s.slice(0, n - 1)}…` : s;
}

function tabMeta(id) {
  return TABS.find((t) => t.id === id) || { id, name: id || "—", role: "Tab agent" };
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
      last: activity ? `${activity.day || ""} ${activity.ticker || ""}`.trim() || fmtAge(activity.created_at) : "No attribution yet",
      lastAge: activity ? fmtAge(activity.created_at || activity.day) : "—",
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
      title: row.action || "change",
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
      role: lab.task || "Lab process",
      status: lab.running ? "running" : (lab.status || "idle"),
      bucket: lab.running ? "active" : bucketOf(lab.status),
      last: lab.report?.night_id || "—",
      raw: lab,
      hay: `lab ${lab.status} ${lab.task}`,
    },
    {
      kind: "monitor",
      id: "grok",
      tab_id: "grok",
      title: "Grok specialist",
      role: grok.task || "Advisory",
      status: grok.status || "off",
      bucket: grok.status === "on_task" ? "active" : "idle",
      last: grok.mode || "off",
      raw: grok,
      hay: `grok ${grok.status} ${grok.mode}`,
    },
  ];
  const workers = (state.monitor.workers || []).map((w) => ({
    kind: "monitor",
    id: w.id,
    tab_id: w.tab_id,
    title: w.id,
    role: w.task || "",
    status: w.status || "idle",
    bucket: bucketOf(w.status),
    last: w.last_activity ? `${w.last_activity.day || ""} ${w.last_activity.ticker || ""}`.trim() : "—",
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
  if (prev && prev !== next && prev !== "—" && next !== "—" && !REDUCED_MOTION) {
    el.classList.remove("flash");
    void el.offsetWidth;
    el.classList.add("flash");
  }
}

function renderLabNote(boardR, monR, boardLive, monLive) {
  let note = document.getElementById("labOfflineNote");
  if (!note) {
    const strip = document.getElementById("kpiStrip");
    if (!strip || !strip.parentNode) return;
    note = document.createElement("p");
    note.id = "labOfflineNote";
    note.className = "prev-note";
    note.setAttribute("role", "status");
    strip.parentNode.insertBefore(note, strip.nextSibling);
  }
  const why = (res) => {
    if (!res) return "no response";
    if (res.error === "timeout") return "timed out";
    if (res.status === 401) return "unauthorized";
    if (res.status) return "HTTP " + res.status;
    return res.error || "no response";
  };
  if (boardLive && monLive) {
    note.hidden = true;
    note.textContent = "";
    return;
  }
  note.hidden = false;
  const parts = [];
  if (!boardLive) parts.push("/api/tab-agents " + why(boardR));
  if (!monLive) parts.push("/api/tab-agents/monitor " + why(monR));
  const shown = boardLive || monLive ? "Showing the part that answered." : (state.src === "cached" ? "Showing the last saved lab snapshot." : "Showing the roster layout only; no lab results are loaded.");
  note.textContent = "Lab data incomplete: " + parts.join("; ") + ". " + shown +
    " The tab-agent lab runner (tab_agent_lab.py) is not started by this page, and nothing here approves or changes prompts.";
}

function setSrcBadge(kind) {
  state.src = kind;
  const label = kind === "live" ? "LIVE" : kind === "cached" ? "CACHED" : kind === "offline" ? "OFFLINE" : "SEED";
  const badge = $("srcBadge");
  const sync = $("syncPill");
  if (badge) {
    badge.textContent = label;
    badge.className = `src-badge mono ${kind === "live" ? "live" : kind === "cached" ? "cached" : kind === "offline" ? "offline" : ""}`;
  }
  if (sync) {
    sync.textContent = label;
    sync.className = `live-clock mono ${kind === "cached" ? "cached" : kind === "offline" ? "offline" : ""}`;
  }
}

function renderRegime() {
  const g = state.iwm;
  const pill = $("regimePill");
  if (!g) {
    $("regimeMeta").textContent = "No IWM cache";
    return;
  }
  const isOpen = Boolean(g.gate_open);
  pill.classList.toggle("open", isOpen);
  $("regimeState").textContent = `IWM ${g.state || (isOpen ? "OPEN" : g.status === "unavailable" ? "N/A" : "CASH")}`;
  const close = g.close ?? g.last_close;
  const sma = g.sma200;
  const gap = g.gap_pct ?? g.pct_gap;
  $("regimeMeta").textContent = close != null
    ? `${Number(close).toFixed(2)} vs ${sma != null ? Number(sma).toFixed(2) : "—"} (${gap != null ? `${Number(gap).toFixed(1)}%` : "—"})`
    : (g.reason || "Gate unavailable");
  const closes = (g.history || []).map((h) => Number(h.close)).filter(Number.isFinite);
  $("regimeSpark").innerHTML = renderSvgSparkline(closes, { width: 64, height: 20, color: isOpen ? "#00D09C" : "#FFB020", fill: false });
}

function renderKpis() {
  const tabs = state.board.tabs || [];
  const active = tabs.filter((t) => bucketOf(agentStatus(t)) === "active").length;
  flashEl($("kpiAgents"), `${active} / ${tabs.length || TABS.length}`);
  $("kpiAgentsSub").textContent = `${state.src.toUpperCase()} roster`;

  const lab = state.monitor.lab || {};
  const labStatus = lab.running ? "RUNNING" : String(lab.status || "idle").toUpperCase();
  flashEl($("kpiLab"), labStatus);
  $("kpiLabSub").textContent = state.monitor.as_of ? `Heartbeat ${fmtAge(state.monitor.as_of)}` : "Heartbeat age unknown";

  const pending = tabs.reduce((n, t) => n + (t.pending_reviews || []).length, 0);
  flashEl($("kpiChanges"), String((state.changes || []).length));
  $("kpiChangesSub").textContent = `${pending} pending review`;

  const day = state.digest?.day || state.board.digest?.day;
  const gen = state.digest?.generated_at || state.board.digest?.generated_at;
  flashEl($("kpiDigest"), day || "—");
  $("kpiDigestSub").textContent = gen ? `Generated ${fmtAge(gen)}` : (state.digest?.missing ? "No digest file yet" : "Digest timestamp unavailable");

  $("kpiGov").textContent = "READ-ONLY";
}

function statusPill(status) {
  const s = String(status || "idle");
  return `<span class="st-pill ${escapeHtml(s)}">${escapeHtml(s.replace(/_/g, " "))}</span>`;
}

function theadHtml() {
  if (state.view === "changes") {
    return `<tr><th>TIMESTAMP</th><th>TAB</th><th>CHANGE</th><th>STATUS</th><th>IMPACT / SUMMARY</th></tr>`;
  }
  if (state.view === "monitor") {
    return `<tr><th>WORKER</th><th>ROLE / SCOPE</th><th>STATUS</th><th>LAST ACTIVITY</th><th>FLAGS</th></tr>`;
  }
  return `<tr><th>TAB ID / NAME</th><th>ROLE / SCOPE</th><th>STATUS</th><th>LAST ACTIVITY</th><th class="num">CHANGES</th><th>QUALITY / RESULT</th></tr>`;
}

function scoreText(score) {
  if (!score) return "Unscored";
  return `${score.metric || "score"} ${fmtNum(score.score)} · n=${score.n ?? "—"}`;
}

function rowHtml(row, idx) {
  const sel = idx === state.selectedIdx ? "selected" : "";
  if (row.kind === "change") {
    return `<tr class="${sel}" data-idx="${idx}">
      <td class="mono">${escapeHtml(row.ts || "—")}</td>
      <td class="mono">${escapeHtml(row.tab_id || "—")}</td>
      <td><strong>${escapeHtml(row.title)}</strong><span class="lab-muted">${escapeHtml(row.raw.prompt_key || "")} ${escapeHtml(row.raw.version_id || "")}</span></td>
      <td>${statusPill(row.status)}</td>
      <td><span class="lab-clip">${escapeHtml(clip(row.summary, 90))}</span></td>
    </tr>`;
  }
  if (row.kind === "monitor") {
    const flags = (row.raw.flags || []).slice(0, 3).join(", ") || "—";
    return `<tr class="${sel}" data-idx="${idx}">
      <td><div class="lab-id"><strong class="mono">${escapeHtml(row.title)}</strong><span>${escapeHtml(row.tab_id || "")}</span></div></td>
      <td><span class="lab-clip">${escapeHtml(clip(row.role, 80))}</span></td>
      <td>${statusPill(row.status)}</td>
      <td class="mono">${escapeHtml(row.last || "—")}</td>
      <td><span class="lab-clip">${escapeHtml(flags)}</span></td>
    </tr>`;
  }
  return `<tr class="${sel}" data-idx="${idx}">
    <td><div class="lab-id"><strong class="mono">${escapeHtml(String(row.tab_id || row.id).toUpperCase())}</strong><span>${escapeHtml(row.title)}</span></div></td>
    <td>${escapeHtml(row.role || tabMeta(row.tab_id).role)}</td>
    <td>${statusPill(row.status)}</td>
    <td><span class="lab-muted">${escapeHtml(row.lastAge || "—")}</span><span class="lab-clip">${escapeHtml(row.last || "—")}</span></td>
    <td class="num mono">${escapeHtml(String(row.changes ?? 0))} / ${escapeHtml(String(row.pending ?? 0))}p</td>
    <td><span class="lab-clip">${escapeHtml(scoreText(row.score))}</span></td>
  </tr>`;
}

function cardHtml(row, idx) {
  const sel = idx === state.selectedIdx ? "selected" : "";
  const title = row.kind === "change" ? `${row.tab_id || "—"} · ${row.title}` : (row.title || row.id);
  const meta = row.kind === "change"
    ? `${row.ts || "—"} · ${clip(row.summary, 70)}`
    : `${row.role || ""} · ${row.lastAge || row.last || "—"}`;
  return `<article class="lab-card ${sel}" data-idx="${idx}">
    <div class="lab-card-top"><strong class="mono">${escapeHtml(title)}</strong>${statusPill(row.status)}</div>
    <div class="lab-card-meta">${escapeHtml(meta)}</div>
  </article>`;
}

function digestCardHtml(row, idx) {
  const live = row.live || (row.raw.live || [])[0] || {};
  const events = (row.raw.events || []).map((e) => e.action).filter(Boolean).join(", ") || "none";
  const sel = idx === state.selectedIdx ? "selected" : "";
  return `<article class="digest-card ${sel}" data-idx="${idx}">
    <div class="digest-head"><strong class="mono">${escapeHtml(String(row.tab_id || "").toUpperCase())}</strong>${statusPill(row.status)}</div>
    <div class="digest-metrics">
      <div><span>LIVE VERSION</span><strong class="mono">${escapeHtml(live.version_id || "—")}</strong></div>
      <div><span>${escapeHtml((live.primary_metric || "SCORE").toUpperCase())}</span><strong class="mono">${escapeHtml(fmtNum(live.primary_score))}</strong></div>
      <div><span>SAMPLE N</span><strong class="mono">${escapeHtml(live.n ?? "—")}</strong></div>
    </div>
    <p class="digest-events">Events: ${escapeHtml(events)}${row.raw.error ? ` · ${escapeHtml(row.raw.error)}` : ""}</p>
  </article>`;
}

function emptyHtml(msg) {
  return `<tr><td colspan="6"><span class="lab-muted">${escapeHtml(msg)}</span></td></tr>`;
}

function renderTable() {
  const rows = currentRows();
  if (state.selectedIdx >= rows.length) state.selectedIdx = Math.max(0, rows.length - 1);
  const digestMode = state.view === "digest";
  $("labTableWrap").hidden = digestMode;
  $("digestStack").hidden = !digestMode;
  $("labCards").hidden = digestMode;
  if (digestMode) {
    $("digestStack").innerHTML = rows.length
      ? rows.map((r, i) => digestCardHtml(r, i)).join("")
      : `<div class="digest-card"><p class="digest-events">No digest entries match this filter.</p></div>`;
    $("labCards").innerHTML = "";
  } else {
    $("labThead").innerHTML = theadHtml();
    $("labTbody").innerHTML = rows.length ? rows.map((r, i) => rowHtml(r, i)).join("") : emptyHtml("No rows match this filter.");
    $("labCards").innerHTML = rows.length ? rows.map((r, i) => cardHtml(r, i)).join("") : `<article class="lab-card"><div class="lab-card-meta">No rows match this filter.</div></article>`;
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

function excerptOf(row) {
  if (!row) return "";
  return clip(row.excerpt || row.text || row.rationale || "", 280);
}

function promptBlock(group) {
  if (!group) return "";
  const live = group.live;
  const shadow = group.shadow;
  const pending = group.pending || [];
  return `<div class="prompt-line">
    <strong>${escapeHtml(group.prompt_key || "prompt")}</strong>
    <p class="excerpt">Live ${escapeHtml(live?.id || "none")} · ${escapeHtml(live?.status || "—")} · n=${escapeHtml(live?.n ?? "—")} · ${escapeHtml(live?.primary_metric || "score")}=${escapeHtml(fmtNum(live?.primary_score))}</p>
    ${live ? `<p class="excerpt">${escapeHtml(excerptOf(live))}</p>` : ""}
    ${shadow ? `<p class="excerpt">Shadow ${escapeHtml(shadow.id || "")} · n=${escapeHtml(shadow.n ?? "—")} · review ${escapeHtml(shadow.review?.verdict || "none")}</p>` : ""}
    ${pending.map((p) => `<p class="excerpt">Pending ${escapeHtml(p.id || "")} · review ${escapeHtml(p.review?.verdict || "none")}</p>`).join("")}
  </div>`;
}

function flagsHtml(flags) {
  const rows = Array.isArray(flags) ? flags.filter(Boolean) : [];
  if (!rows.length) return "";
  return `<div class="flag-row">${rows.map((f) => `<span class="st-pill">${escapeHtml(f)}</span>`).join("")}</div>`;
}

function previewHtml(row) {
  if (!row) {
    return `<div class="prev-block"><p class="prev-note">Select a row to inspect read-only lab detail.</p></div>`;
  }
  if (row.kind === "change") {
    const c = row.raw || {};
    return `
      <div class="prev-grid">
        <div class="prev-stat"><span>TAB</span><strong class="mono">${escapeHtml(c.tab_id || "—")}</strong></div>
        <div class="prev-stat"><span>ACTION</span><strong>${escapeHtml(c.action || "—")}</strong></div>
        <div class="prev-stat"><span>VERSION</span><strong class="mono">${escapeHtml(c.version_id || "—")}</strong></div>
        <div class="prev-stat"><span>SAMPLE</span><strong class="mono">${escapeHtml(c.sample_size ?? "—")}</strong></div>
      </div>
      <div class="prev-block"><h4>WHY</h4><p class="prev-note">${escapeHtml(c.why || "No rationale recorded.")}</p></div>
      <div class="prev-block"><h4>WHAT CHANGED</h4><p class="prev-note">${escapeHtml(c.what_changed || "Analysis prompt report only.")}</p></div>
      <div class="prev-block"><h4>BEFORE / AFTER</h4>
        <p class="prev-note">Before n=${escapeHtml(c.before?.n ?? "—")} ${escapeHtml(c.before?.primary_metric || "")}=${escapeHtml(fmtNum(c.before?.primary_score))} maxDD=${escapeHtml(fmtNum(c.before?.max_drawdown))}</p>
        <p class="prev-note">After n=${escapeHtml(c.after?.n ?? "—")} ${escapeHtml(c.after?.primary_metric || "")}=${escapeHtml(fmtNum(c.after?.primary_score))} maxDD=${escapeHtml(fmtNum(c.after?.max_drawdown))}</p>
      </div>
      ${c.summary ? `<div class="prev-block"><h4>REPORT</h4><p class="prev-note">${escapeHtml(clip(c.summary, 420))}</p></div>` : ""}
      <p class="prev-note">Read-only. This page does not approve, reject, or roll back.</p>`;
  }
  if (row.kind === "digest") {
    const tab = row.raw || {};
    const lives = (tab.live || []).map((live) => `<div class="prompt-line">
      <strong>${escapeHtml(live.prompt_key || "live")}</strong>
      <p class="excerpt">${escapeHtml(live.version_id || "—")} · n=${escapeHtml(live.n ?? "—")} live ${escapeHtml(live.n_live ?? "—")} replay ${escapeHtml(live.n_replay ?? 0)} · ${escapeHtml(live.primary_metric || "score")}=${escapeHtml(fmtNum(live.primary_score))} · sample ${escapeHtml(live.sample_status || "—")}</p>
    </div>`).join("") || `<p class="prev-note">No live score on this digest tab.</p>`;
    const events = (tab.events || []).map((e) => `<p class="excerpt">${escapeHtml(e.action || "")} ${escapeHtml(e.prompt_key || "")} ${escapeHtml(e.version_id || "")} · ${escapeHtml(clip(e.why || "", 160))}</p>`).join("") || `<p class="prev-note">No events recorded for this digest day.</p>`;
    return `
      <div class="prev-grid">
        <div class="prev-stat"><span>DAY</span><strong class="mono">${escapeHtml(state.digest?.day || "—")}</strong></div>
        <div class="prev-stat"><span>TAB</span><strong class="mono">${escapeHtml(tab.tab_id || "—")}</strong></div>
      </div>
      <div class="prev-block"><h4>LIVE SCORES</h4>${lives}</div>
      <div class="prev-block"><h4>EVENTS</h4>${events}</div>
      <p class="prev-note">${escapeHtml(state.digest?.note || "Analysis prompts only. Digest does not place orders.")}</p>`;
  }
  if (row.kind === "monitor") {
    const w = row.raw || {};
    const live = w.live || {};
    const decisions = (w.last_decisions || []).slice(0, 6).map((d) =>
      `<div class="prev-pillar-row"><span>${escapeHtml(d.ticker || "")} ${escapeHtml(d.as_of || "")}</span><strong class="mono">${escapeHtml(d.decision || "")} ${escapeHtml(d.realized_return_pct ?? "—")}</strong></div>`
    ).join("") || `<p class="prev-note">No scored replay decisions stored.</p>`;
    return `
      <div class="prev-grid">
        <div class="prev-stat"><span>STATUS</span><strong>${escapeHtml(w.status || row.status)}</strong></div>
        <div class="prev-stat"><span>ENABLED</span><strong>${w.enabled ? "yes" : "no"}</strong></div>
      </div>
      <div class="prev-block"><h4>TASK</h4><p class="prev-note">${escapeHtml(w.task || row.role || "—")}</p></div>
      ${live.id ? `<div class="prev-block"><h4>LIVE PROMPT</h4><p class="prev-note mono">${escapeHtml(live.id)}</p><p class="excerpt">${escapeHtml(live.excerpt || "")}</p></div>` : ""}
      ${flagsHtml(w.flags)}
      <div class="prev-block"><h4>LAST DECISIONS</h4>${decisions}</div>
      <p class="prev-note">Monitor heartbeat ${escapeHtml(state.monitor.as_of || "—")} · orders_touched ${escapeHtml(String(state.monitor.orders_touched === true))}</p>`;
  }

  const tabId = row.tab_id;
  const detail = state.detail[tabId];
  const boardTab = row.raw || {};
  const workers = workersFor(tabId);
  const score = detail?.score || {};
  const versions = (score.versions || []).filter((v) => v.status === "live").slice(0, 4);
  const prompts = (detail?.prompts || boardTab.prompts || []).map(promptBlock).join("") || `<p class="prev-note">No prompt versions on this tab yet.</p>`;
  const pending = (boardTab.pending_reviews || []).map((p) => `<p class="excerpt">${escapeHtml(p.prompt_key || "")} ${escapeHtml(p.id || "")} · n=${escapeHtml(p.n ?? "—")}</p>`).join("") || `<p class="prev-note">No pending reviews.</p>`;
  return `
    <div class="prev-grid">
      <div class="prev-stat"><span>STATUS</span><strong>${escapeHtml(row.status)}</strong></div>
      <div class="prev-stat"><span>ENABLED</span><strong>${detail ? (detail.enabled ? "yes" : "no") : "—"}</strong></div>
      <div class="prev-stat"><span>SHADOW</span><strong>${detail ? (detail.shadow_enabled ? "on" : "off") : "—"}</strong></div>
      <div class="prev-stat"><span>AUTO PROMOTE</span><strong>${detail ? (detail.auto_promote ? "on" : "off") : "off"}</strong></div>
    </div>
    <div class="prev-block"><h4>OBJECTIVE</h4><p class="prev-note">${escapeHtml(clip(detail?.objective?.statement || boardTab.objective?.statement || "Shared risk-adjusted objective.", 220))}</p></div>
    <div class="prev-block"><h4>PROMPTS</h4>${prompts}</div>
    <div class="prev-block"><h4>PENDING REVIEW</h4>${pending}</div>
    ${versions.length ? `<div class="prev-block"><h4>LIVE SCORE</h4>${versions.map((v) => `<p class="excerpt">${escapeHtml(v.prompt_key || "")} ${escapeHtml(v.version_id || "")} · ${escapeHtml(v.primary_metric || "")}=${escapeHtml(fmtNum(v.primary_score))} · n=${escapeHtml(v.n ?? "—")}</p>`).join("")}</div>` : ""}
    ${workers.length ? `<div class="prev-block"><h4>MONITOR</h4>${workers.slice(0, 4).map((w) => `<p class="excerpt">${escapeHtml(w.id)} · ${escapeHtml(w.status)} · ${escapeHtml(clip(w.task || "", 90))}</p>`).join("")}</div>` : ""}
    <p class="prev-note">Detail ${escapeHtml(state.detailSrc[tabId] || "board")} · read-only · no govern / propose / approve.</p>`;
}

function renderPreview() {
  const row = selectedRow();
  const title = row ? String(row.tab_id || row.id || "LAB").toUpperCase() : "LAB";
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
  $("prevBadge").textContent = state.src === "live" ? "LIVE" : state.src.toUpperCase();
  $("prevBadge").className = `src-badge mono ${state.src === "live" ? "live" : state.src === "cached" ? "cached" : state.src === "offline" ? "offline" : ""}`;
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

  // Roster/monitor 200 is enough for LIVE. Digest 404 (no file yet) must not
  // keep the header pill, KPI subtitle, or filter/preview badges on CACHED/SEED.
  if (boardLive || monLive) setSrcBadge("live");
  else if (state.src === "cached" || readStore("/api/tab-agents") || readStore("/api/tab-agents/monitor")) setSrcBadge("cached");
  else setSrcBadge("offline");
  renderLabNote(boardR, monR, boardLive, monLive);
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
    ...BENCH_SEED.map((r) => ({ label: `${r.ticker} — Ready Bench`, sub: r.action_label || r.sector || "", run: () => { window.location.href = `/?ticker=${encodeURIComponent(r.ticker)}`; } })),
    { label: "View: Agents Roster", sub: "Lab view 1", run: () => setView("agents") },
    { label: "View: Recent Changes", sub: "Lab view 2", run: () => setView("changes") },
    { label: "View: Lab Digest", sub: "Lab view 3", run: () => setView("digest") },
    { label: "View: Monitor Telemetry", sub: "Lab view 4", run: () => setView("monitor") },
    { label: "Filter: All", sub: "Reset status filter", run: () => setFilter("all") },
    { label: "Filter: Active / Running", sub: "Show active rows", run: () => setFilter("active") },
    { label: "Filter: Pending Review", sub: "Show pending rows", run: () => setFilter("pending") },
    { label: "Filter: Idle / Complete", sub: "Show idle rows", run: () => setFilter("idle") },
    { label: "Refresh Lab", sub: "Background revalidate", run: () => { void refreshAll(); } },
  ];
  return s ? items.filter((x) => `${x.label} ${x.sub}`.toLowerCase().includes(s)) : items;
}

function renderPalette(q) {
  const items = paletteItems(q);
  if (state.paletteIdx >= items.length) state.paletteIdx = 0;
  $("paletteList").innerHTML = items.map((it, i) =>
    `<div class="pal-item ${i === state.paletteIdx ? "active" : ""}" data-i="${i}"><strong>${escapeHtml(it.label)}</strong><span class="pal-sub">${escapeHtml(it.sub)}</span></div>`
  ).join("") || `<div class="pal-item"><strong>No matches</strong><span class="pal-sub">Try a ticker or page name</span></div>`;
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
