/**
 * Research Desk + Signal Lab -- read-only Terminal Pro surface.
 * GET-only hydration; cached-first paint via localStorage.
 */
import {
  BENCH_SEED,
  esc,
  fmtPct,
  fmtPrice,
  fetchCached,
  readCache,
  renderSvgSparkline,
  REDUCED_MOTION,
} from "/static/terminal/data.js";
import { SNAPSHOT } from "/static/terminal/snapshot.js";

import { mountHeader as mountKitHeader } from "/static/proto/terminal/kit.js";
mountKitHeader({ activePage: "research", bindPalette: false });

const CACHE_PREFIX = "ol_research_desk_v1:";
const FETCH_MS = 120000;
const DEV_START = "2012-01-01";
const DEV_END = "2019-12-31";
const VIEW_ALIASES = {
  queue: "queue",
  studies: "studies",
  hypotheses: "hypotheses",
  signals: "signals",
  research: "queue",
  "research-queue": "queue",
  "study-results": "studies",
  "signal-lab": "signals",
};

function labelOf(v) {
  if (v == null) return "";
  if (typeof v === "object") return String(v.label || v.name || v.id || v.note || "");
  return String(v);
}

function escapeHtml(s) {
  return esc(s);
}

function $(id) {
  return (document.getElementById(id) || (id === "syncPill" ? document.getElementById("liveStatus") : null));
}

function isBlank(v) {
  if (v == null) return true;
  const s = String(v).trim();
  if (!s) return true;
  const low = s.toLowerCase();
  return low === "-" || low === "--" || low === "unknown" || low === "missing" || low === "n/a" || low === "null" || low === "undefined" || low === "none";
}

const KNOB_LABELS = {
  quality_gates_mode: "Quality gates",
  quality_min_signal_score: "Min signal score",
  quality_require_breakout_volume: "Require breakout volume",
  quality_breakout_volume_min_ratio: "Breakout volume vs 50-day avg",
  breakout_confirm_enabled: "Breakout confirm",
  pead_enabled: "PEAD",
  signal_universe_mode: "Signal universe",
  signal_universe_target_size: "Universe size",
  quality_watchlist_prefilter_enabled: "Watchlist prefilter",
  quality_watchlist_prefilter_max: "Watchlist prefilter max",
  backtest_portfolio_starting_equity: "Starting equity",
  backtest_portfolio_max_positions: "Max positions",
  backtest_position_size_pct: "Position size",
  backtest_risk_per_trade_pct: "Risk per trade",
  adaptive_stop_enabled: "Adaptive stop",
  adaptive_stop_base_pct: "Adaptive stop",
  backtest_adaptive_guardrails_enabled: "Adaptive guardrails",
  meta_policy_mode: "Meta policy",
  event_risk_mode: "Event risk",
  exit_manager_mode: "Exit manager",
  exec_quality_mode: "Exec quality",
  stage2_52w_pct: "Near 52-week high",
  stage2_sma_upward_days: "200 SMA rising days",
  vcp_days: "VCP quiet days",
  scan_vcp_gate_mode: "VCP gate",
  backtest_hold_days: "Hold days",
  backtest_min_hold_days_before_trail: "Min hold before trail",
  rank_filter_shadow_min_percentile_rank_v2: "Rank filter percentile",
  sma_days: "SMA days",
};

const HIDDEN_KNOBS = new Set(["skip_mirofish", "forensic_enabled", "forensic_filter_mode"]);

const KNOB_LABEL_SET = new Set(
  [
    ...Object.values(KNOB_LABELS),
    "Breakout Confirm Enabled",
    "PEAD Enabled",
    "Signal Universe Mode",
    "Signal Universe Target Size",
    "Quality Watchlist Prefilter Enabled",
    "Quality Watchlist Prefilter Max",
    "Backtest Portfolio Starting Equity",
    "Backtest Portfolio Max Positions",
    "Backtest Position Size Pct",
    "Backtest Risk Per Trade Pct",
    "Adaptive Stop Enabled",
    "Adaptive Stop Base Pct",
    "Backtest Adaptive Guardrails Enabled",
    "Meta Policy Mode",
    "Event Risk Mode",
    "Exit Manager Mode",
    "Exec Quality Mode",
    "VCP gate",
    "Backtest Hold Days",
    "Backtest Min Hold Days Before Trail",
    "Rank Filter Shadow Min Percentile Rank V2",
  ].map((s) => s.toLowerCase()),
);

function knobLabel(key) {
  const raw = String(key || "");
  if (KNOB_LABELS[raw]) return KNOB_LABELS[raw];
  return humanizeKey(raw).replace(/\b\w/g, (c) => c.toUpperCase());
}

function formatKnobValue(value) {
  if (value === true) return "On";
  if (value === false) return "Off";
  if (typeof value === "number" && Number.isFinite(value)) {
    return String(value);
  }
  const text = String(value).trim();
  const low = text.toLowerCase();
  if (low === "true" || low === "on") return "On";
  if (low === "false" || low === "off") return "Off";
  return text;
}

function isParamBit(bit) {
  const text = String(bit || "").trim();
  if (!text) return false;
  if (/\s(none|null|unknown|n\/a)$/i.test(text)) return true;
  const low = text.toLowerCase();
  for (const label of KNOB_LABEL_SET) {
    if (low === label || low.startsWith(label + " ")) return true;
  }
  return false;
}

function splitSubtitle(sub) {
  return String(sub || "")
    .split(/\s·\s/)
    .map((s) => s.trim())
    .filter(Boolean);
}

function noteFromSubtitle(sub) {
  return splitSubtitle(sub)
    .filter((bit) => !isParamBit(bit))
    .join(" · ");
}

function paramsFromOverrides(overrides) {
  if (!overrides || typeof overrides !== "object") return [];
  const out = [];
  for (const [key, value] of Object.entries(overrides)) {
    if (HIDDEN_KNOBS.has(key) || isBlank(value)) continue;
    const label = knobLabel(key);
    const rendered = formatKnobValue(value);
    if (isBlank(rendered)) continue;
    out.push(rendered === "On" && (value === true || String(value).toLowerCase() === "true") ? `${label} On` : `${label} ${rendered}`.trim());
  }
  return out;
}

const DUMP_LABEL_SHORT = [
  ["quality watchlist prefilter enabled", "Watchlist prefilter"],
  ["quality watchlist prefilter max", "Watchlist prefilter max"],
  ["backtest portfolio starting equity", "Starting equity"],
  ["backtest portfolio max positions", "Max positions"],
  ["backtest position size pct", "Position size"],
  ["backtest risk per trade pct", "Risk per trade"],
  ["backtest adaptive guardrails enabled", "Adaptive guardrails"],
  ["backtest min hold days before trail", "Min hold before trail"],
  ["rank filter shadow min percentile rank v2", "Rank filter percentile"],
  ["quality require breakout volume", "Require breakout volume"],
  ["quality breakout volume vs 50-day avg", "Breakout volume vs 50-day avg"],
  ["breakout volume vs 50-day avg", "Breakout volume vs 50-day avg"],
  ["breakout confirm enabled", "Breakout confirm"],
  ["adaptive stop enabled", "Adaptive stop"],
  ["adaptive stop base pct", "Adaptive stop"],
  ["signal universe target size", "Universe size"],
  ["signal universe mode", "Signal universe"],
  ["quality min signal score", "Min signal score"],
  ["quality gates", "Quality gates"],
  ["pead enabled", "PEAD"],
  ["meta policy mode", "Meta policy"],
  ["event risk mode", "Event risk"],
  ["exit manager mode", "Exit manager"],
  ["exec quality mode", "Exec quality"],
  ["near 52-week high", "Near 52-week high"],
  ["200 sma rising days", "200 SMA rising days"],
  ["vcp quiet days", "VCP quiet days"],
  ["vcp gate", "VCP gate"],
  ["backtest hold days", "Hold days"],
];

function shortenParamBit(bit) {
  const text = String(bit || "").trim();
  const low = text.toLowerCase();
  for (const [long, short] of DUMP_LABEL_SHORT) {
    if (low === long) return short;
    if (low.startsWith(long + " ")) return `${short} ${text.slice(long.length).trim()}`.trim();
  }
  return text;
}

function paramsFromSubtitle(sub) {
  return splitSubtitle(sub)
    .filter((bit) => isParamBit(bit) && !/\s(none|null|unknown|n\/a)$/i.test(bit))
    .map(shortenParamBit);
}

function configuredParams(row) {
  const raw = row?.raw || {};
  const spec = raw.spec || raw._spec || {};
  const fromSpec = paramsFromOverrides(spec.overrides);
  if (fromSpec.length) return fromSpec;
  return paramsFromSubtitle(raw.display_subtitle || row?.subtitle || "");
}

function fmtWindowRange(start, end) {
  const s = String(start || "").slice(0, 10);
  const e = String(end || "").slice(0, 10);
  if (!s || !e) return "";
  return `${s} to ${e}`;
}

function hideSyncChrome() {
  const pill = document.getElementById("liveStatus") || document.getElementById("syncPill");
  if (pill) {
    pill.hidden = true;
    pill.setAttribute("aria-hidden", "true");
    pill.textContent = "";
  }
  const badge = document.getElementById("pageSyncBadge");
  if (badge) {
    badge.hidden = true;
    badge.textContent = "";
  }
}

function shown(v) {
  return isBlank(v) ? "" : String(v);
}

function displayName(raw) {
  const h = humanizeKey(raw);
  if (!h) return "";
  if (/^[a-z]/.test(h)) return h.replace(/\b\w/g, (c) => c.toUpperCase());
  return h;
}

function humanizeKey(key) {
  const raw = String(key || "");
  const map = {
    diagnostic_not_actionable: "Review",
    future_unmeasured: "Pending",
    data_blocked: "Blocked",
    clears_floors: "Clears floors",
    floors_missed: "Floors missed",
    not_scored: "Not scored",
    locked: "Locked",
    price_volume: "Price / volume",
    iwm_regime: "IWM regime",
    volume_breakout: "Volume breakout",
    success: "Done",
    done: "Done",
    pass: "Pass",
    running: "Running",
    queued: "Queued",
    testing: "Testing",
    failed: "Stopped",
    killed: "Killed",
    rejected: "Rejected",
    cancelled: "Cancelled",
    review: "Review",
    idle: "Idle",
  };
  if (map[raw]) return map[raw];
  if (map[raw.toLowerCase()]) return map[raw.toLowerCase()];
  if (raw.includes("_")) {
    return raw.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
  }
  return raw;
}

function shortWindow(dev, fallback) {
  return dev ? "2012–2019 dev" : (fallback || "");
}

function tableNote(text) {
  const s = String(text || "").replace(/\s+/g, " ").trim();
  if (!s) return "";
  if (/anchor replay|later tests change one factor|dev sample only|holdout locked/i.test(s)) return "";
  if (s.length > 42) return "";
  return s;
}

function readResearchCache(path) {
  try {
    const raw = window.localStorage?.getItem(CACHE_PREFIX + path);
    if (!raw) return readCache(path);
    const o = JSON.parse(raw);
    return o && o.data !== undefined ? o : null;
  } catch (e) {
    return readCache(path);
  }
}

function writeResearchCache(path, out) {
  try {
    window.localStorage?.setItem(
      CACHE_PREFIX + path,
      JSON.stringify({ ok: out.ok, status: out.status, data: out.data, saved_at: Date.now() }),
    );
  } catch (e) {}
  if (out.ok) {
    try {
      const alt = readCache(path);
      if (!alt) {
        window.localStorage?.setItem(
          "ol_proto_cache_v1:" + path,
          JSON.stringify({ ok: out.ok, status: out.status, data: out.data, saved_at: Date.now() }),
        );
      }
    } catch (e2) {}
  }
}

async function fetchJson(path) {
  const cached = readResearchCache(path);
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), FETCH_MS);
  try {
    const headers = { Accept: "application/json" };
    const savedKey =
      window.localStorage?.getItem("tradingbot.api_key") || window.localStorage?.getItem("tb_operator_key");
    if (savedKey) headers["X-API-Key"] = savedKey;
    const res = await fetch(path, { credentials: "same-origin", headers, signal: ctrl.signal });
    if (!res.ok) {
      return {
        ok: false,
        status: res.status,
        httpOk: false,
        data: cached?.data ?? null,
        fromCache: Boolean(cached?.data),
      };
    }
    const json = await res.json();
    const out = { ok: Boolean(json?.ok ?? true), status: res.status, httpOk: true, data: json?.data ?? json };
    writeResearchCache(path, out);
    return { ...out, fromCache: false };
  } catch (err) {
    return { ok: false, status: 0, httpOk: false, data: cached?.data ?? null, fromCache: Boolean(cached?.data) };
  } finally {
    clearTimeout(timer);
  }
}

const SEED = {
  hub: {
    queue: { queued: 1, running: 0, failed: 0, total: 2 },
    runs: [
      {
        id: "Study 1",
        status: "queued",
        display_label: "Stage2 + VCP / SP1500",
        display_subtitle: "Dev sample 2012-2019",
        spec: { start_date: DEV_START, end_date: DEV_END, theory_name: "baseline_dev" },
        created_at: "2026-12-28T12:00:00Z",
        result_summary: null,
      },
      {
        id: "Study 2",
        status: "success",
        display_label: "Momentum sleeve / NASDAQ100",
        display_subtitle: "Completed dev replay",
        spec: { start_date: DEV_START, end_date: DEV_END },
        created_at: "2026-12-27T18:00:00Z",
        result_summary: {
          total_return_net_pct: 18.4,
          profit_factor_net: 1.31,
          win_rate_net: 41.2,
          max_drawdown_net_pct: -14.8,
          cagr_net_pct: 12.1,
        },
        has_result: true,
      },
    ],
    leaderboard: {
      qualified: [
        {
          id: "Study 2",
          display_label: "Momentum sleeve / NASDAQ100",
          window_label: "2012-2019 dev",
          profit_factor_net: 1.31,
          total_return_net_pct: 18.4,
          win_rate_net: 41.2,
          max_drawdown_net_pct: -14.8,
          cagr_net_pct: 12.1,
          trust_label: "Qualified",
        },
      ],
    },
  },
  signals: {
    signals: [
      { id: "volume_breakout", label: "Breakout on 1.5x volume", category: "price_volume", available: true },
      { id: "iwm_regime", label: "IWM regime open", category: "regime", available: true },
    ],
    default_window: { label: "dev", start: DEV_START, end: DEV_END },
    provenance: { as_of: "2026-12-30" },
  },
  disposition: {
    ok: true,
    status: "ok",
    as_of: "2026-12-29",
    counts: { rejected: 2, future_unmeasured: 3 },
    items: [
      {
        id: "example:cleared",
        disposition: "diagnostic_not_actionable",
        source_result: "clears_floors",
        why: "Cleared dev floors on 2012-2019 sample.",
        scope: { benchmark: "SPY" },
        measured: { clears_floors: true, mean_excess: 0.024 },
        holdout_status: "locked",
      },
      {
        id: "example:killed",
        disposition: "rejected",
        source_result: "floors_missed",
        why: "Profit factor below gate on dev window.",
        scope: { benchmark: "IWM" },
        measured: { clears_floors: false, mean_excess: -0.011 },
        holdout_status: "not_scored",
      },
    ],
  },
  digest: { as_of: "2026-12-29", status: "ok", headline: "Alpha digest" },
  study: { active: false, status: "idle", hypothesis: "Anchor replay" },
};

const state = {
  view: "queue",
  statusFilter: "all",
  search: "",
  selectedIdx: 0,
  detailOpen: false,
  paletteOpen: false,
  paletteIdx: 0,
  iwm: null,
  syncMode: "live",
  userPickedView: false,
  store: {
    hub: null,
    runs: null,
    study: null,
    signals: null,
    disposition: null,
    digest: null,
    drivers: null,
    ablation: null,
  },
};

function isDevWindow(spec) {
  const s = spec?.start_date || spec?.start || "";
  const e = spec?.end_date || spec?.end || "";
  if (!s || !e) return false;
  return String(s) >= DEV_START && String(e) <= DEV_END;
}

function fmtNum(v, digits = 2) {
  if (v === null || v === undefined || !Number.isFinite(Number(v))) return "";
  return Number(v).toFixed(digits);
}

function fmtPctNum(v) {
  if (v === null || v === undefined || !Number.isFinite(Number(v))) return "";
  const n = Number(v);
  return (n > 0 ? "+" : "") + n.toFixed(1) + "%";
}

function statusPill(status) {
  const s = String(status || "").toLowerCase();
  let cls = "muted";
  let label = shown(status);
  if (s === "success" || s === "done" || s === "pass") {
    cls = "ok";
    label = s === "pass" ? "Pass" : "Done";
  } else if (s === "running") {
    cls = "run";
    label = "Running";
  } else if (s === "queued" || s === "testing") {
    cls = "queue";
    label = s === "testing" ? "Testing" : "Queued";
  } else if (s === "failed" || s === "killed" || s === "rejected" || s === "cancelled") {
    cls = "fail";
    label = humanizeKey(s);
  } else {
    label = humanizeKey(label);
  }
  if (!label) return "";
  return `<span class="status-pill ${cls}">${escapeHtml(label)}</span>`;
}

function hypothesisUi(item) {
  if (item?.source_result === "clears_floors" || item?.measured?.clears_floors) {
    return { status: "Pass", kind: "passing" };
  }
  const d = String(item?.disposition || "");
  if (d === "rejected" || d === "data_blocked") return { status: "Killed", kind: "killed" };
  if (d === "future_unmeasured" || d === "diagnostic_not_actionable" || d === "unknown") {
    return { status: "Testing", kind: "active" };
  }
  return { status: "Testing", kind: "active" };
}

function unwrapDigest(data) {
  if (!data) return null;
  if (data.payload && typeof data.payload === "object") return data.payload;
  if (data.data && typeof data.data === "object") return data.data;
  return data;
}

function unwrapDisposition(data) {
  if (!data) return null;
  if (data.items) return data;
  if (data.payload?.items) return data.payload;
  return data;
}

function normalizeQueueRows(hub, runsList) {
  const runs = Array.isArray(runsList) && runsList.length ? runsList : hub?.runs || [];
  return runs.map((r) => {
    const spec = r.spec || {};
    const sum = r.result_summary || {};
    const dev = isDevWindow(spec);
    const st = String(r.status || "").toLowerCase();
    let kind = "other";
    if (st === "success") kind = "passing";
    else if (st === "queued" || st === "running") kind = "active";
    else if (st === "failed" || st === "cancelled") kind = "killed";
    const note = noteFromSubtitle(r.display_subtitle || "");
    return {
      key: String(r.id || r.celery_task_id || Math.random()),
      view: "queue",
      kind,
      title: r.display_label || spec.theory_name || String(r.id || "Run"),
      subtitle: note,
      params: configuredParams({ raw: r, subtitle: r.display_subtitle || "" }),
      window: shortWindow(dev, fmtWindowRange(spec.start_date, spec.end_date)),
      windowDev: dev,
      status: r.status,
      sharpe: sum.sharpe_ratio ?? sum.sharpe ?? null,
      ret: sum.total_return_net_pct,
      spy: sum.alpha_vs_spy_pct ?? sum.excess_return_pct,
      updated: r.created_at,
      raw: r,
    };
  });
}

function normalizeStudyRows(hub, drivers, study) {
  const lb = hub?.leaderboard || {};
  const rows = [...(lb.qualified || []), ...(lb.thin || []), ...(lb.legacy || [])];
  const fromLb = rows.map((r) => {
    const spec = r._spec || r.spec || {};
    const dev = isDevWindow(spec) || /2012/.test(String(r.window_label || ""));
    const clears = Number(r.profit_factor_net) >= 1.2;
    const studyNote = noteFromSubtitle(r.display_subtitle || "") || shown(r.trust_label);
    return {
      key: "lb:" + String(r.id),
      view: "studies",
      kind: clears ? "passing" : "other",
      title: r.display_label || r.cluster_label || "Study",
      subtitle: studyNote,
      params: configuredParams({ raw: r, subtitle: r.display_subtitle || "" }),
      window: shortWindow(dev, r.window_label || fmtWindowRange(spec.start_date, spec.end_date)),
      windowDev: dev,
      status: clears ? "pass" : r.status || "review",
      cagr: r.cagr_net_pct ?? r.total_return_net_pct,
      alpha: r.alpha_vs_spy_pct,
      pf: r.profit_factor_net,
      win: r.win_rate_net,
      dd: r.max_drawdown_net_pct,
      disposition: clears ? "pass" : "review",
      updated: r.created_at,
      raw: r,
    };
  });
  const driverRow = drivers?.finding
    ? [
        {
          key: "driver:" + (labelOf(drivers.driver) || "driver"),
          view: "studies",
          kind: "other",
          title: `Driver ${labelOf(drivers.driver) || ""}`.trim(),
          subtitle: labelOf(drivers.cohort) || labelOf(drivers.period) || "",
          window: drivers.sample_start && drivers.sample_end ? fmtWindowRange(drivers.sample_start, drivers.sample_end) : "2012–2019 dev",
          windowDev: true,
          status: drivers.status || "ok",
          cagr: null,
          alpha: drivers.finding?.mean_excess,
          pf: null,
          win: null,
          dd: null,
          disposition: drivers.ok ? "pass" : "review",
          updated: drivers.as_of,
          raw: drivers,
        },
      ]
    : [];
  const trialRows = [];
  if (study?.hypothesis && study.status === "idle" && !fromLb.length) {
    trialRows.push({
      key: "study:idle",
      view: "studies",
      kind: "active",
      title: "Adaptive study",
      subtitle: study.hypothesis,
      window: "2012–2019 dev",
      windowDev: true,
      status: "testing",
      cagr: null,
      alpha: null,
      pf: null,
      win: null,
      dd: null,
      disposition: "review",
      updated: null,
      raw: study,
    });
  }
  return [...fromLb, ...driverRow, ...trialRows];
}

function normalizeHypothesisRows(disposition) {
  const body = unwrapDisposition(disposition);
  const items = body?.items || [];
  return items.map((it) => {
    const ui = hypothesisUi(it);
    return {
      key: String(it.id),
      view: "hypotheses",
      kind: ui.kind,
      title: displayName(String(it.id).split(":").pop() || it.id),
      subtitle: it.why || "",
      params: [],
      pillar: it.scope?.benchmark || it.scope?.factor || "",
      evidence: it.measured?.mean_excess ?? it.measured?.clears_floors,
      status: ui.status,
      kill: ui.status === "Killed" ? it.why : null,
      next: ui.status === "Testing" ? it.actionable_when || it.holdout_status : null,
      windowDev: true,
      raw: it,
    };
  });
}

function normalizeSignalRows(signalsPayload) {
  const sigs = signalsPayload?.signals || [];
  const asOf = signalsPayload?.provenance?.as_of || signalsPayload?.default_window?.end || "";
  return sigs.map((s) => {
    const ready = s.available !== false;
    return {
      key: String(s.id),
      view: "signals",
      kind: ready ? "passing" : "other",
      title: s.label || humanizeKey(s.id),
      subtitle: s.description || s.reason || "",
      params: [],
      ticker: "",
      signalType: humanizeKey(s.id),
      regime: humanizeKey(s.category || "signal"),
      score: s.reason || (ready ? "ready" : ""),
      tag: s.feature_flag ? humanizeKey(s.feature_flag) : "",
      asOf,
      status: ready ? "pass" : "review",
      raw: s,
    };
  });
}

function rowsForView() {
  const h = state.store.hub || SEED.hub;
  const disp = state.store.disposition || SEED.disposition;
  const sig = state.store.signals || SEED.signals;
  const study = state.store.study || SEED.study;
  const drivers = state.store.drivers;
  let rows = [];
  if (state.view === "queue") rows = normalizeQueueRows(h, state.store.runs);
  else if (state.view === "studies") rows = normalizeStudyRows(h, drivers, study);
  else if (state.view === "hypotheses") rows = normalizeHypothesisRows(disp);
  else if (state.view === "signals") rows = normalizeSignalRows(sig);
  const q = state.search.trim().toLowerCase();
  if (q) {
    rows = rows.filter((r) => {
      const blob = [r.title, r.subtitle, r.window, r.pillar, r.signalType, r.status, ...(r.params || [])]
        .filter(Boolean)
        .join(" ")
        .toLowerCase();
      return blob.includes(q);
    });
  }
  const f = state.statusFilter;
  if (f !== "all") {
    rows = rows.filter((r) => {
      if (f === "passing") return r.kind === "passing" || String(r.status).toLowerCase() === "pass";
      if (f === "active") return r.kind === "active" || ["queued", "running", "testing"].includes(String(r.status).toLowerCase());
      if (f === "killed") return r.kind === "killed" || ["failed", "killed", "rejected", "cancelled"].includes(String(r.status).toLowerCase());
      return true;
    });
  }
  return rows;
}

const THEAD = {
  queue: ["JOB", "STRATEGY", "WINDOW", "STATUS", "SHARPE / RET", "VS SPY", "UPDATED"],
  studies: ["STUDY", "WINDOW", "CAGR / RET", "ALPHA", "WIN / PF", "MAX DD", "RESULT"],
  hypotheses: ["HYPOTHESIS", "PILLAR", "EVIDENCE", "STATUS", "NEXT"],
  signals: ["SIGNAL", "REGIME", "SCORE", "TAG", "AS OF"],
};

function renderHead() {
  const cols = THEAD[state.view] || THEAD.queue;
  $("researchThead").innerHTML = `<tr>${cols.map((c) => `<th>${escapeHtml(c)}</th>`).join("")}</tr>`;
}

function pair(a, b) {
  if (a && b) return `${a} / ${b}`;
  return a || b || "";
}

function rowCells(r) {
  if (state.view === "queue") {
    const winCls = r.windowDev ? "window-dev" : "window-warn";
    return `
      <td class="mono">${escapeHtml(String(r.raw?.id || "").slice(0, 10))}</td>
      <td><strong>${escapeHtml(r.title)}</strong></td>
      <td class="mono ${winCls}">${escapeHtml(r.window)}</td>
      <td>${statusPill(r.status)}</td>
      <td class="num mono">${escapeHtml(pair(fmtNum(r.sharpe, 2), fmtPctNum(r.ret)))}</td>
      <td class="num mono">${escapeHtml(fmtPctNum(r.spy))}</td>
      <td class="mono" style="white-space:nowrap">${escapeHtml((r.updated || "").slice(0, 10))}</td>`;
  }
  if (state.view === "studies") {
    const winCls = r.windowDev ? "window-dev" : "window-warn";
    const winPf = pair(r.win != null && Number.isFinite(Number(r.win)) ? fmtNum(r.win, 1) + "%" : "", fmtNum(r.pf, 2));
    return `
      <td><strong>${escapeHtml(r.title)}</strong></td>
      <td class="mono ${winCls}">${escapeHtml(r.window)}</td>
      <td class="num mono">${escapeHtml(fmtPctNum(r.cagr))}</td>
      <td class="num mono">${escapeHtml(fmtPctNum(r.alpha))}</td>
      <td class="num mono">${escapeHtml(winPf)}</td>
      <td class="num mono">${escapeHtml(fmtPctNum(r.dd))}</td>
      <td>${statusPill(r.disposition === "pass" ? "pass" : r.status)}</td>`;
  }
  if (state.view === "hypotheses") {
    const ev = r.evidence === true || r.evidence === false ? (r.evidence ? "clears" : "miss") : fmtNum(r.evidence, 3);
    const next = r.kill ? "" : tableNote(humanizeKey(shown(r.next || "")));
    return `
      <td><strong>${escapeHtml(r.title)}</strong></td>
      <td>${escapeHtml(shown(r.pillar))}</td>
      <td class="num mono">${escapeHtml(ev)}</td>
      <td>${statusPill(r.status)}</td>
      <td class="mono">${escapeHtml(next)}</td>`;
  }
  return `
    <td><strong>${escapeHtml(r.title)}</strong></td>
    <td>${escapeHtml(r.regime)}</td>
    <td class="mono">${escapeHtml(shown(r.score))}</td>
    <td>${escapeHtml(shown(r.tag))}</td>
    <td class="mono">${escapeHtml(shown(r.asOf))}</td>`;
}

function bindRowEvents(container, rows, selector) {
  container.querySelectorAll(selector).forEach((el) => {
    const idx = Number(el.dataset.idx);
    el.addEventListener("mouseenter", () => selectRow(idx, false));
    el.addEventListener("click", () => {
      selectRow(idx, true);
      if (window.matchMedia("(max-width: 768px)").matches) openMobilePreview();
    });
  });
}

function renderTable() {
  const rows = rowsForView();
  if (state.selectedIdx >= rows.length) state.selectedIdx = Math.max(0, rows.length - 1);
  renderHead();
  const tbody = $("researchTbody");
  $("researchEmpty").hidden = rows.length > 0;
  tbody.innerHTML = rows
    .map(
      (r, i) =>
        `<tr class="${i === state.selectedIdx ? "selected" : ""}" data-idx="${i}">${rowCells(r)}</tr>`,
    )
    .join("");
  bindRowEvents(tbody, rows, "tr");

  const cards = $("researchCards");
  cards.innerHTML = rows
    .map(
      (r, i) => `<article class="research-card ${i === state.selectedIdx ? "selected" : ""}" data-idx="${i}">
      <div class="rc-top"><span class="rc-title mono">${escapeHtml(r.title)}</span>${statusPill(r.status)}</div>
      <div class="rc-meta">${escapeHtml(r.view === "hypotheses" ? (shown(r.pillar) || r.window || "") : (tableNote(r.subtitle) || r.window || ""))}</div>
    </article>`,
    )
    .join("");
  bindRowEvents(cards, rows, ".research-card");

  renderPreview(rows[state.selectedIdx]);
}

function selectRow(idx, scroll) {
  state.selectedIdx = idx;
  renderTable();
  if (scroll) $("previewRail")?.scrollIntoView({ behavior: REDUCED_MOTION ? "auto" : "smooth", block: "nearest" });
}

function metricCell(label, value, elId) {
  if (isBlank(value)) return "";
  return `<div class="pm-cell"><span class="pm-lbl">${escapeHtml(label)}</span><strong class="pm-val mono" ${elId ? `id="${elId}"` : ""}>${escapeHtml(value)}</strong></div>`;
}

function renderPreview(row) {
  const title = $("prevTitle");
  const sub = $("prevSubtitle");
  const body = $("previewBody");
  if (!row) {
    title.textContent = "-";
    sub.textContent = "";
    body.innerHTML = "";
    return;
  }
  title.textContent = row.title || "-";
  sub.textContent = row.subtitle || row.window || "";
  const devBanner = row.windowDev
    ? '<div class="dev-banner">2012–2019 dev</div>'
    : '<div class="dev-banner warn">Outside 2012–2019</div>';

  let metrics = "";
  let bullets = [];
  const params = Array.isArray(row.params) ? row.params : configuredParams(row);
  if (state.view === "queue") {
    const r = row.raw || {};
    metrics =
      metricCell("Status", humanizeKey(row.status)) +
      metricCell("Return", fmtPctNum(row.ret)) +
      metricCell("Profit factor", fmtNum(r.result_summary?.profit_factor_net, 2)) +
      metricCell("Trades", fmtNum(r.result_summary?.total_trades, 0));
    if (row.subtitle) bullets.push(row.subtitle);
    if (r.briefing?.summary) bullets.push(r.briefing.summary);
    if (r.error_message) bullets.push(r.error_message);
    if (r.outcome?.headline) bullets.push(r.outcome.headline);
  } else if (state.view === "studies") {
    metrics =
      metricCell("CAGR / return", fmtPctNum(row.cagr)) +
      metricCell("Profit factor", fmtNum(row.pf, 2)) +
      metricCell("Win rate", row.win != null && Number.isFinite(Number(row.win)) ? fmtNum(row.win, 1) + "%" : "") +
      metricCell("Max DD", fmtPctNum(row.dd));
    if (row.raw?.finding?.summary) bullets.push(row.raw.finding.summary);
    if (row.subtitle) bullets.push(row.subtitle);
  } else if (state.view === "hypotheses") {
    const it = row.raw || {};
    metrics =
      metricCell("Disposition", humanizeKey(it.disposition || "")) +
      metricCell("Holdout", humanizeKey(it.holdout_status || "")) +
      metricCell("Evidence", row.evidence === true || row.evidence === false ? String(row.evidence) : fmtNum(row.evidence, 4)) +
      (it.promotion === false ? metricCell("Promotion", "Blocked") : "");
    if (it.why) bullets.push(it.why);
    if (it.actionable_when) bullets.push(it.actionable_when);
  } else {
    const s = row.raw || {};
    metrics =
      metricCell("Signal", humanizeKey(s.id || row.signalType)) +
      metricCell("Category", shown(row.regime)) +
      metricCell("Status", shown(row.score)) +
      metricCell("Dev window", "2012–2019");
    if (s.description) bullets.push(s.description);
    if (s.reason && s.reason !== s.description) bullets.push(s.reason);
  }

  const hubLink =
    row.ticker && row.ticker !== "-"
      ? `<p><a class="btn-ghost" href="/ticker/${encodeURIComponent(row.ticker)}">Ticker Hub</a></p>`
      : "";

  const paramLine = params.length
    ? '<ul class="preview-params">' + params.map((p) => '<li>' + escapeHtml(p) + '</li>').join('') + '</ul>'
    : "";

  body.innerHTML =
    devBanner +
    `<div class="preview-metrics">${metrics}</div>` +
    paramLine +
    (bullets.length ? `<ul class="preview-evidence">${bullets.map((b) => `<li>${escapeHtml(b)}</li>`).join("")}</ul>` : "") +
    hubLink;

  const mobile = $("mobilePreviewBody");
  if (mobile) mobile.innerHTML = body.innerHTML;
}

function openMobilePreview() {
  const sheet = $("mobilePreview");
  sheet.classList.add("open");
  sheet.setAttribute("aria-hidden", "false");
}

function closeMobilePreview() {
  const sheet = $("mobilePreview");
  sheet.classList.remove("open");
  sheet.setAttribute("aria-hidden", "true");
}

function setSyncMode(mode) {
  state.syncMode = mode;
  hideSyncChrome();
}

function flashKpi(id, text) {
  const el = $(id);
  if (!el) return;
  const prev = el.textContent;
  if (prev === text) return;
  el.textContent = text;
  if (!REDUCED_MOTION) {
    el.classList.remove("num-flash");
    void el.offsetWidth;
    el.classList.add("num-flash");
  }
}

function renderKpis() {
  const hub = state.store.hub || SEED.hub;
  const q = hub.queue || {};
  const done = (hub.runs || []).filter((r) => r.status === "success").length;
  flashKpi("kpiQueue", `${q.queued ?? 0} / ${q.running ?? 0} / ${done}`);
  $("kpiQueueSub").textContent = "queued / running / done";

  const sig = state.store.signals || SEED.signals;
  const active = (sig.signals || []).filter((s) => s.available !== false).length;
  flashKpi("kpiSignals", String(active));

  const disp = unwrapDisposition(state.store.disposition) || SEED.disposition;
  const items = disp.items || [];
  const passed = items.filter((it) => hypothesisUi(it).status === "Pass").length;
  const killed = items.filter((it) => hypothesisUi(it).status === "Killed").length;
  flashKpi("kpiHyp", `${passed} / ${items.length} / ${killed}`);
  $("kpiHypSub").textContent = "pass / total / killed";

  const dig = unwrapDigest(state.store.digest) || SEED.digest;
  flashKpi("kpiDigest", dig.as_of || dig.headline || "");
  $("kpiDigestSub").textContent = "";
}

function renderRegime() {
  const g = state.iwm;
  if (!g) return;
  const pill = $("regimePill");
  const isOpen = Boolean(g.gate_open);
  pill.classList.toggle("open", isOpen);
  $("regimeState").textContent = `IWM ${humanizeKey(g.state) || (isOpen ? "Open" : "Cash")}`;
  $("regimeMeta").textContent = `${fmtPrice(g.close)} vs ${fmtPrice(g.sma200)} (${fmtPct(g.gap_pct)})`;
  const closes = (g.history || []).map((h) => Number(h.close)).filter(Number.isFinite);
  $("regimeSpark").innerHTML = renderSvgSparkline(closes, {
    width: 64,
    height: 20,
    color: isOpen ? "#00D09C" : "#FFB020",
    fill: false,
  });
}

function populatedRowCount(view) {
  if (view === "queue") {
    const hub = state.store.hub;
    const runs = state.store.runs;
    if (!hub && !(Array.isArray(runs) && runs.length)) return 0;
    return normalizeQueueRows(hub || { runs: [] }, runs).length;
  }
  if (view === "studies") {
    return normalizeStudyRows(state.store.hub, state.store.drivers, state.store.study).length;
  }
  if (view === "hypotheses") {
    return normalizeHypothesisRows(state.store.disposition).length;
  }
  if (view === "signals") {
    return normalizeSignalRows(state.store.signals).length;
  }
  return 0;
}

function maybeDefaultPopulatedView() {
  if (state.userPickedView) return;
  if (state.view !== "queue") return;
  if (populatedRowCount("queue") > 0) return;
  if (populatedRowCount("hypotheses") > 0) {
    setView("hypotheses", { fromUser: false });
    return;
  }
  if (populatedRowCount("studies") > 0) {
    setView("studies", { fromUser: false });
  }
}

function applyStore(partial, { cached } = {}) {
  Object.assign(state.store, partial);
  renderKpis();
  maybeDefaultPopulatedView();
  renderTable();
  if (cached) setSyncMode("cached");
}

async function refreshAll({ background = false } = {}) {
  if (!background) setSyncMode("live");
  const paths = [
    ["/api/backtest-hub?limit=25&view=summary", "hub"],
    ["/api/backtest-runs?limit=30", "runs"],
    ["/api/backtest-study", "study"],
    ["/api/signal-lab/signals", "signals"],
    ["/api/research-desk/driver-studies?view=summary", "drivers"],
    ["/api/research-desk/alpha-digest", "digest"],
    ["/api/research-desk/alpha-disposition-evidence", "disposition"],
    ["/api/ablation/status", "ablation"],
  ];
  let anyOk = false;
  let anyLive = false;
  let cachedOnly = false;
  await Promise.all(paths.map(async ([path, key]) => {
    const res = await fetchJson(path);
    const httpLive = res.status === 200;
    const patch = {};
    if (httpLive) anyLive = true;
    if ((res.ok || httpLive) && res.data) {
      anyOk = true;
      if (key === "runs") patch.runs = Array.isArray(res.data) ? res.data : res.data.runs;
      else patch[key] = res.data;
    } else if (res.fromCache && res.data) {
      cachedOnly = true;
      if (key === "runs") patch.runs = Array.isArray(res.data) ? res.data : res.data.runs;
      else patch[key] = res.data;
    }
    if (Object.keys(patch).length) applyStore(patch, { cached: false });
    if (httpLive) setSyncMode("live");
  }));
  if (anyLive) setSyncMode("live");
  else if (!anyOk && !cachedOnly) setSyncMode("offline");
  else setSyncMode("cached");
}

function paintFromCacheOrSeed() {
  const hubC = readResearchCache("/api/backtest-hub?limit=25&view=summary");
  const runsC = readResearchCache("/api/backtest-runs?limit=30");
  const sigC = readResearchCache("/api/signal-lab/signals");
  const dispC = readResearchCache("/api/research-desk/alpha-disposition-evidence");
  const digC = readResearchCache("/api/research-desk/alpha-digest");
  const hasAny = hubC || runsC || sigC || dispC || digC;
  applyStore(
    {
      hub: hubC?.data || SEED.hub,
      runs: runsC?.data || null,
      signals: sigC?.data || SEED.signals,
      disposition: dispC?.data || SEED.disposition,
      digest: digC?.data || SEED.digest,
      study: readResearchCache("/api/backtest-study")?.data || SEED.study,
    },
    { cached: Boolean(hasAny) },
  );
  if (!hasAny) setSyncMode("cached");
}

function resolveView(raw) {
  const key = String(raw || "").replace(/^#/, "").toLowerCase();
  return VIEW_ALIASES[key] || "";
}

function setView(view, { fromUser = true } = {}) {
  const next = resolveView(view) || "queue";
  if (fromUser) state.userPickedView = true;
  state.view = next;
  state.selectedIdx = 0;
  $("viewTabs").querySelectorAll(".view-tab").forEach((b) => b.classList.toggle("active", b.dataset.view === next));
  renderTable();
}

function paletteItems(q) {
  const s = q.trim().toLowerCase();
  const base = [
  ...BENCH_SEED.map((r) => ({
      label: `${r.ticker} Ticker Hub`,
      sub: r.sector,
      run: () => {
        window.location.href = `/ticker/${encodeURIComponent(r.ticker)}`;
      },
    })),
    { label: "View: Queue", sub: "Backtest runs", run: () => setView("queue") },
    { label: "View: Studies", sub: "2012-2019", run: () => setView("studies") },
    { label: "View: Hypotheses", sub: "Alpha results", run: () => setView("hypotheses") },
    { label: "View: Signal Lab", sub: "Signals", run: () => setView("signals") },
    { label: "Home", sub: "/", run: () => { window.location.href = "/"; } },
    { label: "Research", sub: "/research", run: () => setView("queue") },
    { label: "Classic Lab", sub: "/classic?screen=backtest", run: () => { window.location.href = "/classic?screen=backtest"; } },
    { label: "Passing only", sub: "Filter", run: () => { state.statusFilter = "passing"; syncStatusChips(); renderTable(); } },
    { label: "Reset filter", sub: "All", run: () => { state.statusFilter = "all"; syncStatusChips(); renderTable(); } },
  ];
  return s ? base.filter((x) => (x.label + " " + x.sub).toLowerCase().includes(s)) : base;
}

function syncStatusChips() {
  $("statusFilters").querySelectorAll(".chip").forEach((c) => c.classList.toggle("active", c.dataset.status === state.statusFilter));
}

function openPalette() {
  state.paletteOpen = true;
  state.paletteIdx = 0;
  $("paletteModal").classList.add("open");
  $("paletteInput").value = "";
  renderPalette("");
  setTimeout(() => $("paletteInput").focus(), 20);
}

function closePalette() {
  state.paletteOpen = false;
  $("paletteModal").classList.remove("open");
}

function renderPalette(q) {
  const items = paletteItems(q);
  if (state.paletteIdx >= items.length) state.paletteIdx = 0;
  $("paletteList").innerHTML = items
    .map(
      (it, i) =>
        `<div class="pal-item ${i === state.paletteIdx ? "active" : ""}" data-i="${i}"><strong>${escapeHtml(it.label)}</strong><span class="pal-sub">${escapeHtml(it.sub)}</span></div>`,
    )
    .join("");
  $("paletteList").querySelectorAll(".pal-item").forEach((el) => {
    el.addEventListener("click", () => {
      items[Number(el.dataset.i)].run();
      closePalette();
    });
  });
}

function typingInField() {
  const a = document.activeElement;
  if (!a) return false;
  const tag = a.tagName;
  return tag === "INPUT" || tag === "TEXTAREA" || a.isContentEditable;
}

function boot() {
  hideSyncChrome();
  const params = new URLSearchParams(window.location.search);
  const fromUrl = resolveView(params.get("view") || params.get("tab") || window.location.hash);
  if (fromUrl) {
    state.userPickedView = true;
    state.view = fromUrl;
  }
  if (SNAPSHOT.iwm) {
    state.iwm = SNAPSHOT.iwm;
    renderRegime();
  }
  paintFromCacheOrSeed();
  fetchCached("/api/iwm-gate", 120000, (c) => {
    if (c.data?.close) {
      state.iwm = c.data;
      renderRegime();
    }
  }).then((res) => {
    if (res?.ok && res.data?.close) {
      state.iwm = res.data;
      renderRegime();
    }
  });
  refreshAll({ background: true });

  $("viewTabs").querySelectorAll(".view-tab").forEach((b) =>
    b.addEventListener("click", () => setView(b.dataset.view)),
  );
  $("statusFilters").querySelectorAll(".chip").forEach((c) =>
    c.addEventListener("click", () => {
      state.statusFilter = c.dataset.status;
      syncStatusChips();
      state.selectedIdx = 0;
      renderTable();
    }),
  );
  $("researchSearch").addEventListener("input", (e) => {
    state.search = e.target.value;
    state.selectedIdx = 0;
    renderTable();
  });
  $("paletteTrigger").addEventListener("click", openPalette);
  $("paletteModal").addEventListener("click", (e) => {
    if (e.target === $("paletteModal")) closePalette();
  });
  $("paletteInput").addEventListener("input", (e) => {
    state.paletteIdx = 0;
    renderPalette(e.target.value);
  });
  $("prevDetailBtn").addEventListener("click", () => {
    state.detailOpen = !state.detailOpen;
    if (window.matchMedia("(max-width: 768px)").matches) openMobilePreview();
    else $("previewBody").scrollIntoView({ behavior: REDUCED_MOTION ? "auto" : "smooth" });
  });
  $("mobilePreviewClose").addEventListener("click", closeMobilePreview);

  window.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
      e.preventDefault();
      state.paletteOpen ? closePalette() : openPalette();
      return;
    }
    if (state.paletteOpen) {
      const items = paletteItems($("paletteInput").value);
      if (e.key === "Escape") closePalette();
      else if (e.key === "ArrowDown") {
        e.preventDefault();
        state.paletteIdx = (state.paletteIdx + 1) % Math.max(1, items.length);
        renderPalette($("paletteInput").value);
      } else if (e.key === "ArrowUp") {
        e.preventDefault();
        state.paletteIdx = (state.paletteIdx - 1 + items.length) % Math.max(1, items.length);
        renderPalette($("paletteInput").value);
      } else if (e.key === "Enter" && items[state.paletteIdx]) {
        e.preventDefault();
        items[state.paletteIdx].run();
        closePalette();
      }
      return;
    }
    if (typingInField()) return;
    if (e.key === "/") {
      e.preventDefault();
      openPalette();
      return;
    }
    if (e.key === "Escape") {
      closeMobilePreview();
      closePalette();
      return;
    }
    if (e.key === "r") {
      e.preventDefault();
      refreshAll({ background: true });
      return;
    }
    if (e.key === "1") setView("queue");
    else if (e.key === "2") setView("studies");
    else if (e.key === "3") setView("hypotheses");
    else if (e.key === "4") setView("signals");
    const rows = rowsForView();
    if (e.key === "j" || e.key === "ArrowDown") {
      state.selectedIdx = Math.min(rows.length - 1, state.selectedIdx + 1);
      renderTable();
    } else if (e.key === "k" || e.key === "ArrowUp") {
      state.selectedIdx = Math.max(0, state.selectedIdx - 1);
      renderTable();
    } else if (e.key === "Enter" && rows[state.selectedIdx]) {
      if (window.matchMedia("(max-width: 768px)").matches) openMobilePreview();
      else state.detailOpen = true;
    }
  });
}

boot();
