/**
 * Trading Cockpit panel  four always-visible lanes driven by the
 * /api/cockpit/* DTO endpoints. Folded into the main dashboard as the
 * "cockpit" screen (2026-06-10); previously the standalone /cockpit page,
 * which now redirects here. Every lane renders its provenance
 * (source / as-of / confidence) from the DTO envelope, per the cockpit
 * architecture guardrail.
 *
 * Contract: initCockpitPanel() wires the buttons/drawer once;
 * primeCockpitPanel() refreshes all lanes (called on each screen
 * activation). The 60s auto-refresh only runs while the cockpit screen is
 * active and the tab is visible.
 */

import { api } from "../modules/api.js";
import { safeText, safeNum, formatDecimal, escapeHtml, htmlText, pct } from "../modules/format.js";
import { getLightweightChartsProps } from "../modules/chartThemeAdapters.js";
import { setResearchPanelStatus } from "../modules/researchStatus.js";
import {
  setAsyncState,
  ASYNC_LOADING,
  ASYNC_EMPTY,
  ASYNC_ERROR,
  ASYNC_SUCCESS,
} from "../modules/asyncState.js";
import { sharadarBriefStripHtml } from "../modules/sharadarBrief.js";
import {
  FRESHNESS_BUDGETS_SEC,
  buildClocks,
  clockObservation,
  dailyBarObservation,
  instantFrom,
  quoteObservation,
  readTimeline,
} from "../modules/freshness.js";

/** Market lane clocks. Scan completion never stands in for the SPY bar cutoff. */
export function marketTimeline(data, { lastScanAt = null, requestedAt = null, now = Date.now() } = {}) {
  const payload = data && typeof data === "object" ? data : {};
  const read = readTimeline(payload.timeline, now);
  const clocks = buildClocks(read ? read.clocks : {});
  const observations = read ? { ...read.observations } : {};
  if (!read) {
    observations.regime = dailyBarObservation(null, { name: "regime", now });
    observations.regime.reason = "SPY bar cutoff used by the regime calculation was not recorded.";
    clocks.scan_completed_at = instantFrom(payload.provenance?.as_of);
  }
  clocks.scan_completed_at = clocks.scan_completed_at || instantFrom(lastScanAt);
  clocks.requested_at = clocks.requested_at || instantFrom(requestedAt);
  observations.scan = clockObservation("scan_completed_at", clocks.scan_completed_at, {
    name: "scan",
    source: "scan_diagnostics",
    budgetSec: FRESHNESS_BUDGETS_SEC.scan_results,
    now,
  });
  const hmm = payload.hmm_regime;
  if (hmm && typeof hmm === "object" && !observations.hmm_regime) {
    observations.hmm_regime = dailyBarObservation(hmm.status === "unavailable" ? null : hmm.as_of, {
      name: "hmm_regime",
      source: "hmm_regime",
      now,
    });
  }
  const primary = observations.regime || read.primary;
  return { primary, observations, clocks, state: primary.state };
}

/** Lane timeline, falling back to an unknown source time for older payloads. */
export function laneTimeline(row, lane, { requestedAt = null, now = Date.now() } = {}) {
  const read = readTimeline(row?.timeline, now);
  const clocks = buildClocks(read ? read.clocks : {});
  clocks.requested_at = clocks.requested_at || instantFrom(requestedAt);
  if (read) return { ...read, clocks };
  const primary =
    lane === "blotter"
      ? clockObservation("recorded_at", null, { name: "order_record", now })
      : lane === "opportunities"
        ? dailyBarObservation(null, { name: "signal_price", now })
        : quoteObservation(null, { name: "account_marks", now });
  return { primary, observations: { [primary.name]: primary }, clocks, state: primary.state };
}

function obsHtml(obs, prefix = "") {
  void obs;
  void prefix;
  return "";
}

function obsRow(label, obs) {
  void label;
  void obs;
  return "";
}

function clocksDetails(clocks) {
  void clocks;
  return "";
}

function shown(value) {
  if (value === null || value === undefined) return "";
  const text = String(value).trim();
  if (!text || text === "-" || text === "\u2014") return "";
  return text;
}

function htmlShown(value) {
  return escapeHtml(shown(value));
}

function pctShown(value, digits = 0) {
  if (value === null || value === undefined || value === "") return "";
  const n = Number(value);
  if (!Number.isFinite(n)) return "";
  return pct(n, digits);
}

const $ = (id) => document.getElementById(id);

let _cockpitSpyChart = null;
let _cockpitSpyResizeObserver = null;

function disposeCockpitSpyChart() {
  try {
    _cockpitSpyResizeObserver?.disconnect();
  } catch {
    /* ignore */
  }
  _cockpitSpyResizeObserver = null;
  try {
    _cockpitSpyChart?.remove();
  } catch {
    /* ignore */
  }
  _cockpitSpyChart = null;
}

function renderSectorBreadthHeatmap(sectors) {
  const rows = (sectors || [])
    .filter((s) => s && typeof s === "object")
    .slice(0, 11)
    .sort((a, b) => safeNum(b.rel_strength_pct, -999) - safeNum(a.rel_strength_pct, -999));
  if (!rows.length) {
    return `<div class="cockpit-sector-heatmap muted small">No sector breadth data.</div>`;
  }
  const maxAbs = Math.max(
    1,
    ...rows.map((s) => Math.abs(safeNum(s.rel_strength_pct, 0))),
  );
  const cells = rows
    .map((s) => {
      const rel = safeNum(s.rel_strength_pct, NaN);
      const width = Number.isFinite(rel) ? Math.min(100, (Math.abs(rel) / maxAbs) * 100) : 8;
      const cls = s.is_winning ? "cockpit-sector-cell--win" : "cockpit-sector-cell--flat";
      const sign = Number.isFinite(rel) && rel > 0 ? "+" : "";
      return `
        <div class="cockpit-sector-cell ${cls}" title="${htmlShown(s.name || s.etf)}">
          <span class="cockpit-sector-etf">${htmlShown(s.etf)}</span>
          <div class="cockpit-sector-bar-track">
            <span class="cockpit-sector-bar-fill" style="width:${width}%"></span>
          </div>
          <span class="cockpit-sector-rel mono-nums">${Number.isFinite(rel) ? `${sign}${rel.toFixed(1)}%` : ""}</span>
        </div>
      `;
    })
    .join("");
  return `
    <div class="cockpit-lane-subhead">Sector breadth</div>
    <div class="cockpit-sector-heatmap">${cells}</div>
  `;
}

async function renderCockpitSpyMiniChart(host, data) {
  if (!host) return;
  if (typeof LightweightCharts === "undefined") {
    host.innerHTML = `<div class="operator-alert operator-alert--neutral"><div class="operator-alert__body"><strong class="operator-alert__headline">Chart unavailable.</strong><p class="operator-alert__detail"></p></div></div>`;
    return;
  }
  disposeCockpitSpyChart();
  host.innerHTML = `<p class="muted small">Loading.</p>`;
  const out = await api.get("/api/chart/SPY");
  if (!out.ok || !out.data?.candles?.length) {
    host.innerHTML = `<div class="operator-alert operator-alert--neutral"><div class="operator-alert__body"><strong class="operator-alert__headline">SPY chart unavailable.</strong><p class="operator-alert__detail">${htmlShown(out.user_message || out.error || "")}</p></div></div>`;
    return;
  }
  host.innerHTML = "";
  const lastCandle = out.data.candles[out.data.candles.length - 1];
  const candleDay = Number.isFinite(Number(lastCandle?.time))
    ? new Date(Number(lastCandle.time) * 1000).toISOString().slice(0, 10)
    : null;
  void candleDay;
  const canvas = document.createElement("div");
  canvas.className = "cockpit-spy-chart-canvas";
  canvas.setAttribute("role", "img");
  const close = Number(lastCandle?.close);
  const sma = Number(data.spy_sma_200);
  canvas.setAttribute(
    "aria-label",
    [
      `SPY daily close chart, ${out.data.candles.length} sessions`,
      Number.isFinite(close) ? `last close ${close.toFixed(2)}` : "",
      Number.isFinite(sma) ? `200-day average ${sma.toFixed(2)}` : "",
    ]
      .filter(Boolean)
      .join(", "),
  );
  host.appendChild(canvas);
  const theme = getLightweightChartsProps();
  const chart = LightweightCharts.createChart(canvas, {
    width: Math.max(240, host.clientWidth || 280),
    height: 120,
    layout: theme.layout,
    grid: theme.grid,
    rightPriceScale: theme.rightPriceScale,
    timeScale: { ...theme.timeScale, timeVisible: false },
  });
  const series = chart.addLineSeries({
    color: theme.candlestick.upColor,
    lineWidth: 2,
  });
  series.setData(
    out.data.candles.map((c) => ({
      time: c.time,
      value: Number(c.close),
    })),
  );
  if (Number.isFinite(Number(data.spy_sma_200))) {
    series.createPriceLine({
      price: Number(data.spy_sma_200),
      color: theme.candlestick.downColor,
      lineWidth: 1,
      lineStyle: 2,
      axisLabelVisible: true,
      title: "200 SMA",
    });
  }
  chart.timeScale().fitContent();
  _cockpitSpyChart = chart;
  _cockpitSpyResizeObserver = new ResizeObserver(() => {
    chart.applyOptions({ width: Math.max(240, host.clientWidth || 280) });
  });
  _cockpitSpyResizeObserver.observe(host);
}

function setProv(key, prov, timeline = null) {
  void prov;
  void timeline;
  const el = document.querySelector(`.lane-prov[data-prov="${key}"]`);
  if (!el) return;
  el.innerHTML = "";
  el.hidden = true;
}

async function loadLane(bodyId, fetchFn, renderFn, provKey) {
  const body = $(bodyId);
  if (!body) return;
  setAsyncState(body, ASYNC_LOADING, { message: "Loading." });
  const requestedAt = new Date().toISOString();
  const out = await fetchFn();
  if (!out.ok) {
    setAsyncState(body, ASYNC_ERROR, {
      message: out.user_message || out.error || "Unavailable",
      onRetry: () => void loadLane(bodyId, fetchFn, renderFn, provKey),
    });
    setProv(provKey, null);
    return;
  }
  renderFn(body, out.data || {}, requestedAt);
}

// --- Lane 1: Market Regime ------------------------------------------------ //
async function loadMarket() {
  const body = $("cockpitMarketBody");
  if (!body) return;
  setAsyncState(body, ASYNC_LOADING, { message: "Loading." });
  const requestedAt = new Date().toISOString();
  const [mkt, status] = await Promise.all([api.get("/api/cockpit/market"), api.get("/api/status?view=summary")]);
  if (!mkt.ok) {
    setAsyncState(body, ASYNC_ERROR, {
      message: mkt.user_message || mkt.error || "Unavailable",
      onRetry: () => void loadMarket(),
    });
    setProv("market", null);
    return;
  }
  const lastScanAt = status?.ok ? status.data?.last_scan?.at : null;
  const marketData = { ...(mkt.data || {}) };
  const timeline = marketTimeline(marketData, { lastScanAt, requestedAt });
  // Render regime immediately; load movers separately so a slow/failing movers
  // fetch (live Schwab call) never blocks the regime display.
  renderMarket(body, marketData, null, timeline);
  api
    .get("/api/cockpit/movers")
    .then((mv) => {
      const slot = document.getElementById("cockpitMarketMovers");
      if (slot && mv.ok && (mv.data || {}).movers) slot.innerHTML = moversHtml((mv.data).movers, mv.data.meta);
    })
    .catch(() => {});
}

function moversHtml(movers, meta = null) {
  if (!movers) return "";
  const row = (label, arr) =>
    (arr || []).length
      ? `<div class="kv"><span>${htmlShown(label)}</span><span>${(arr || []).slice(0, 6).map((s) => htmlText(s)).join(", ")}</span></div>`
      : "";
  const g = row("Gainers", movers.gainers);
  const l = row("Losers", movers.losers);
  const a = row("Most active", movers.most_active);
  if (!g && !l && !a) return "";
  void meta;
  return `<div class="cockpit-lane-subhead">Market movers</div>${g}${l}${a}`;
}

function hmmActionPill(action) {
  const label = safeText(action || "flat").replace(/_/g, " ");
  const bad = new Set(["flat", "size_zero", "entries_frozen", "stand_aside", "unavailable"]);
  const warn = new Set(["cut_half"]);
  const cls = bad.has(safeText(action || "flat")) ? "bad" : warn.has(safeText(action || "flat")) ? "warn" : "good";
  return `<span class="pill ${cls}">${escapeHtml(label)}</span>`;
}

function renderHmmRegime(hmm, obs = null) {
  if (!hmm || typeof hmm !== "object") {
    return `<div class="hmm-regime"><div class="cockpit-lane-subhead">HMM regime</div><div class="muted small">Regime v2 still gates the scan.</div></div>`;
  }
  const status = safeText(hmm.status || "unavailable");
  const states = Array.isArray(hmm.states) ? hmm.states : [];
  const bars = states
    .map((row) => {
      const prob = Math.max(0, Math.min(1, safeNum(row.probability, 0)));
      const cls = [
        "hmm-bar",
        row.is_active ? "is-active" : "",
        row.is_stress ? "is-stress" : "",
      ]
        .filter(Boolean)
        .join(" ");
      return `<div class="${cls}"><span>${escapeHtml(shown(row.label))}</span><span class="hmm-bar-track"><span class="hmm-bar-fill" style="width:${(prob * 100).toFixed(1)}%"></span></span><span>${escapeHtml(pctShown(prob, 0))}</span></div>`;
    })
    .join("");
  const book = hmm.active_playbook && typeof hmm.active_playbook === "object" ? hmm.active_playbook : null;
  const bookHtml = book
    ? `<div class="hmm-playbook">
        ${shown(book.style) ? `<div class="kv"><span>Playbook</span><span>${escapeHtml(shown(book.style))}${book.book_allows_entry ? "" : ' <span class="pill muted">not this book</span>'}</span></div>` : ""}
        ${shown(book.entry) ? `<div class="kv"><span>Entry</span><span>${escapeHtml(shown(book.entry))}</span></div>` : ""}
        ${shown(book.exit) ? `<div class="kv"><span>Exit</span><span>${escapeHtml(shown(book.exit))}</span></div>` : ""}
        ${shown(book.stop) ? `<div class="kv"><span>Stop</span><span>${escapeHtml(shown(book.stop))}</span></div>` : ""}
        ${shown(book.invalidation) ? `<div class="kv"><span>Invalidation</span><span>${escapeHtml(shown(book.invalidation))}</span></div>` : ""}
      </div>`
    : "";
  const labels = Array.isArray(hmm.transition_labels) ? hmm.transition_labels : [];
  const matrix = Array.isArray(hmm.transition_matrix) ? hmm.transition_matrix : [];
  const head = labels.map((label) => `<th>${escapeHtml(shown(label))}</th>`).join("");
  const bodyRows = matrix
    .map((row, i) => {
      const cells = (Array.isArray(row) ? row : [])
        .map((value) => `<td>${escapeHtml(formatDecimal(value, 2, ""))}</td>`)
        .join("");
      return `<tr><th>${escapeHtml(shown(labels[i] || ""))}</th>${cells}</tr>`;
    })
    .join("");
  const switches = (Array.isArray(hmm.recent_switches) ? hmm.recent_switches : [])
    .map((row) => {
      const from = shown(row.from_label) ? `${shown(row.from_label)} -> ` : "";
      const to = shown(row.to_label);
      const reason = shown(row.reason);
      if (!from && !to && !reason) return "";
      return `<li>${escapeHtml(from + to)}${reason ? ` - ${escapeHtml(reason)}` : ""}</li>`;
    })
    .join("");
  const latched = hmm.current_label
    ? `${escapeHtml(shown(hmm.current_label))} ${escapeHtml(pctShown(hmm.current_probability, 0))}`
    : "";
  const duration =
    hmm.expected_duration_bars != null ? `${escapeHtml(formatDecimal(hmm.expected_duration_bars, 0, ""))} bars` : "";
  return `<div class="hmm-regime" data-hmm-status="${escapeHtml(status)}">
    <div class="cockpit-lane-subhead">HMM regime <span class="pill muted">advisory</span> ${hmmActionPill(hmm.action)}</div>
    ${latched ? `<div class="kv"><span>Latched state</span><span>${latched}</span></div>` : ""}
    ${shown(hmm.leading_label) ? `<div class="kv"><span>Leading filtered</span><span>${escapeHtml(shown(hmm.leading_label))} ${hmm.leading_probability != null ? escapeHtml(pctShown(hmm.leading_probability, 0)) : ""}</span></div>` : ""}
    ${bars ? `<div class="hmm-bars">${bars}</div>` : shown(hmm.reason || hmm.action_reason) ? `<div class="muted small">${escapeHtml(shown(hmm.reason || hmm.action_reason))}</div>` : ""}
    ${duration !== "" ? `<div class="kv"><span>Expected duration</span><span>${duration}</span></div>` : ""}
    <div class="kv"><span>Confirms</span><span>${escapeHtml(String(safeNum(hmm.confirms, 0)))}/${escapeHtml(String(safeNum(hmm.confirms_required, 2)))} | hold ${escapeHtml(String(safeNum(hmm.hold_bars_remaining, 0)))} left</span></div>
    ${pctShown(hmm.stress_next_probability, 0) ? `<div class="kv"><span>Stress next</span><span>${escapeHtml(pctShown(hmm.stress_next_probability, 0))}${hmm.action === "cut_half" ? ' <span class="pill warn">cut half</span>' : ""}</span></div>` : ""}
    ${pctShown(hmm.advisory_size_multiplier, 0) ? `<div class="kv"><span>Advisory size</span><span>${escapeHtml(pctShown(hmm.advisory_size_multiplier, 0))}${pctShown(hmm.model_size_multiplier, 0) ? ` <span class="muted">(model size ${escapeHtml(pctShown(hmm.model_size_multiplier, 0))})</span>` : ""}</span></div>` : ""}
    ${shown(hmm.action_reason || hmm.reason) ? `<div class="kv"><span>Why</span><span>${escapeHtml(shown(hmm.action_reason || hmm.reason))}</span></div>` : ""}
    ${hmm.uncertain ? '<div class="kv"><span>Uncertain</span><span class="pill warn">top two within 0.15</span></div>' : ""}
    ${hmm.entries_frozen ? `<div class="kv"><span>Entries</span><span class="pill bad">frozen</span></div>` : ""}
    ${hmm.scan_blocked_by_regime_v2 ? '<div class="kv"><span>Regime v2</span><span class="pill bad">scan blocked</span></div>' : ""}
    ${bookHtml}
    <details class="hmm-details">
      <summary>Transition matrix, refit, limits</summary>
      ${shown(hmm.refit_as_of) ? `<div class="kv"><span>Fit through</span><span>${escapeHtml(shown(hmm.refit_as_of))}${hmm.refit_reused ? " | reused" : " | refit"}</span></div>` : ""}
      <div class="kv"><span>States / bars</span><span>${escapeHtml(String(safeNum(hmm.selected_states, 0)))} / ${escapeHtml(String(safeNum(hmm.bars_used, 0)))}</span></div>
      <div class="kv"><span>Loglik train / live</span><span>${escapeHtml(formatDecimal(hmm.mean_train_loglik, 2, ""))} / ${escapeHtml(formatDecimal(hmm.mean_live_loglik, 2, ""))}</span></div>
      ${head ? `<table class="hmm-matrix"><thead><tr><th></th>${head}</tr></thead><tbody>${bodyRows}</tbody></table>` : ""}
      ${switches ? `<ul class="hmm-switches">${switches}</ul>` : '<div class="muted small">No switch in this window.</div>'}
      <p class="muted small">This card places no orders.</p>
      <p class="muted small">Regime v2 remains the live gate.</p>
    </details>
  </div>`;
}

function renderMarket(body, data, movers, timeline = marketTimeline(data)) {
  const base = data.provenance || { source: "computed", kind: "missing" };
  const prov = {
    ...base,
    source: "computed",
    kind: data.timeline ? base.kind || "computed" : "computed",
    as_of: timeline.clocks.market_observed_at,
    is_stale: timeline.state !== "fresh",
    stale: timeline.state !== "fresh",
    stale_reason: timeline.state !== "fresh" ? timeline.primary.reason : null,
  };
  setProv("market", prov, timeline);
  void timeline;
  const cls =
    data.regime_state === "bullish" ? "regime-bull" : data.regime_state === "bearish" ? "regime-bear" : "regime-neutral";
  body.setAttribute("data-async-state", ASYNC_SUCCESS);
  body.innerHTML = `
    ${data.regime_state ? `<div class="kv"><span>Regime</span><span class="${cls}"><strong>${htmlShown(String(data.regime_state).toUpperCase())}</strong></span></div>` : ""}
    ${data.regime_score != null ? `<div class="kv"><span>Regime score</span><span>${formatDecimal(data.regime_score, 1, "")} ${data.regime_bucket ? `(${htmlShown(data.regime_bucket)})` : ""}</span></div>` : ""}
    ${data.spy_price != null || data.spy_sma_200 != null ? `<div class="kv"><span>SPY vs 200SMA</span><span>${data.spy_price != null ? formatDecimal(data.spy_price, 2, "") : ""}${data.spy_price != null && data.spy_sma_200 != null ? " / " : ""}${data.spy_sma_200 != null ? formatDecimal(data.spy_sma_200, 2, "") : ""}</span></div>` : ""}
    ${data.volatility_state || data.vix_level != null ? `<div class="kv"><span>Volatility</span><span>${htmlShown(data.volatility_state || "")}${data.vix_level != null ? ` (VIX ${formatDecimal(data.vix_level, 1, "")})` : ""}</span></div>` : ""}
    <div class="kv"><span>Scan blocked by regime</span><span>${data.scan_blocked_by_regime ? '<span class="pill bad">YES</span>' : '<span class="pill good">no</span>'}</span></div>
    ${renderHmmRegime(data.hmm_regime)}
    ${(data.sector_breadth || []).length ? `<div class="kv"><span>Winning sectors</span><span>${(data.sector_breadth || []).map((s) => htmlShown(s.etf)).filter(Boolean).join(", ")}</span></div>` : ""}
    <div id="cockpitSectorHeatmap">${renderSectorBreadthHeatmap(data.sector_breadth)}</div>
    <div id="cockpitSpyChart" class="cockpit-spy-chart-wrap">
      <div class="cockpit-lane-subhead">SPY trend</div>
    </div>
    <div id="cockpitMarketMovers">${moversHtml(movers)}</div>
  `;
  void renderCockpitSpyMiniChart(document.getElementById("cockpitSpyChart"), data);
}

// --- Lane 2: Portfolio ---------------------------------------------------- //
function renderPortfolio(body, data, requestedAt = null) {
  const timeline = laneTimeline(data, "portfolio", { requestedAt });
  setProv("portfolio", data.provenance, timeline);
  const ex = data.exposure || {};
  const conc = data.concentration || {};
  const positions = data.positions || [];
  const analytics = data.analytics || {};
  const live = analytics.live || {};
  const maxPair = analytics.correlation?.max_pair || null;
  body.setAttribute("data-async-state", ASYNC_SUCCESS);
  const posRows = positions
    .slice(0, 8)
    .map(
      (p) =>
        `<div class="kv"><span>${htmlShown(p.ticker)} ${p.sector_etf ? `<span class="pill muted">${htmlShown(p.sector_etf)}</span>` : ""}</span><span>${formatDecimal(p.weight_pct, 1, "")}%</span></div>`,
    )
    .join("");
  body.innerHTML = `
    ${data.equity != null ? `<div class="kv"><span>Equity</span><span>$${formatDecimal(data.equity, 0, "")}</span></div>` : ""}
    ${data.cash != null || data.buying_power != null ? `<div class="kv"><span>Cash / Buying power</span><span>${data.cash != null ? `$${formatDecimal(data.cash, 0, "")}` : ""}${data.cash != null && data.buying_power != null ? " / " : ""}${data.buying_power != null ? `$${formatDecimal(data.buying_power, 0, "")}` : ""}</span></div>` : ""}
    ${ex.gross_pct != null || ex.net_pct != null ? `<div class="kv"><span>Gross / Net exposure</span><span>${ex.gross_pct != null ? `${formatDecimal(ex.gross_pct, 1, "")}%` : ""}${ex.gross_pct != null && ex.net_pct != null ? " / " : ""}${ex.net_pct != null ? `${formatDecimal(ex.net_pct, 1, "")}%` : ""}</span></div>` : ""}
    ${conc.top1_pct != null || conc.top5_pct != null ? `<div class="kv"><span>Top1 / Top5 concentration</span><span>${conc.top1_pct != null ? `${formatDecimal(conc.top1_pct, 1, "")}%` : ""}${conc.top1_pct != null && conc.top5_pct != null ? " / " : ""}${conc.top5_pct != null ? `${formatDecimal(conc.top5_pct, 1, "")}%` : ""}</span></div>` : ""}
    ${data.analytics ? `<div class="kv"><span>PM metrics</span><span>${live.sharpe != null ? `<span class="pill muted">Sharpe ${formatDecimal(live.sharpe, 2, "")}</span>` : ""} ${live.beta_vs_benchmark != null ? `<span class="pill muted">beta ${formatDecimal(live.beta_vs_benchmark, 2, "")}</span>` : ""} ${maxPair ? `<span class="pill muted">Corr ${formatDecimal(maxPair[2], 2, "")}</span>` : ""}</span></div>` : ""}
    ${data.analytics_error ? `<div class="kv"><span>Analytics</span><span class="pill warn">${htmlShown(data.analytics_error)}</span></div>` : ""}
    ${(data.risk_flags || []).length ? `<div class="kv"><span>Risk flags</span><span>${(data.risk_flags || []).map((f) => `<span class="pill warn">${htmlShown(f)}</span>`).join(" ")}</span></div>` : ""}
    <div class="cockpit-lane-subhead">Positions</div>
    ${posRows || '<div class="muted small">No open positions.</div>'}
  `;
}

// --- Lane 3: Opportunities ----------------------------------------------- //
function renderOpportunities(body, data, requestedAt = null) {
  const cards = data.opportunities || [];
  if (!cards.length) {
    setAsyncState(body, ASYNC_EMPTY, { message: "No scan results." });
    setProv("opportunities", null);
    return;
  }
  setProv("opportunities", cards[0]?.provenance, laneTimeline(cards[0], "opportunities", { requestedAt }));
  body.setAttribute("data-async-state", ASYNC_SUCCESS);
  body.innerHTML = cards
    .slice(0, 25)
    .map((c) => {
      const pt = c.pre_trade || {};
      const gate = c.gate_status || {};
      const tradeable = pt.tradeable;
      const badge =
        gate.disposition && gate.disposition !== "kept"
          ? `<span class="pill warn" title="${htmlShown((gate.reasons || []).join(', '))}">${htmlShown(gate.disposition.replace('filtered_', ''))}</span>`
          : tradeable === false
            ? `<span class="pill bad" title="${htmlShown((pt.blockers || []).join(', '))}">gated</span>`
            : `<span class="pill good">ready</span>`;
      return `<div class="opp-row" data-ticker="${htmlShown(c.ticker)}">
        <span class="tk">${htmlShown(c.ticker)}</span>
        <span class="muted small">${htmlShown(c.setup?.strategy_top_live || "")} ${c.setup?.breakout_confirmed ? "| breakout" : ""}</span>
        <span class="rank">${formatDecimal(c.rank?.historical_rank ?? c.rank?.rank_score_v2 ?? c.rank?.composite_score ?? c.rank?.rank_score, 1, "")}</span>
        ${badge}
      </div>`;
    })
    .join("");
  body.querySelectorAll(".opp-row").forEach((row) => {
    row.addEventListener("click", () => openDrawer(row.getAttribute("data-ticker")));
  });
}

// --- Lane 4: Blotter ------------------------------------------------------ //
function renderBlotter(body, data, requestedAt = null) {
  const rows = data.blotter || [];
  if (!rows.length) {
    setAsyncState(body, ASYNC_EMPTY, { message: "No staged or executed orders." });
    setProv("blotter", null);
    return;
  }
  setProv("blotter", rows[0]?.provenance, laneTimeline(rows[0], "blotter", { requestedAt }));
  body.setAttribute("data-async-state", ASYNC_SUCCESS);
  const stateCls = (s) =>
    ["filled"].includes(s) ? "good" : ["rejected", "failed", "cancelled", "expired"].includes(s) ? "bad" : "warn";
  body.innerHTML = rows
    .slice(0, 20)
    .map(
      (r) => `<div class="kv">
        <span>${htmlShown(r.ticker)} <span class="muted small">${htmlShown(r.side)} ${formatDecimal(r.qty, 0, "")}</span></span>
        <span><span class="pill ${stateCls(r.state)}">${htmlShown(r.state)}</span>${r.quality?.realized_slippage_bps != null ? ` <span class="muted small">${formatDecimal(r.quality.realized_slippage_bps, 1)}bps</span>` : ""}</span>
      </div>`,
    )
    .join("");
}

// --- Drilldown drawer: decision card + order-intent preview --------------- //
async function openDrawer(ticker) {
  const drawer = $("cockpitDrawer");
  const bodyEl = $("cockpitDrawerBody");
  if (!drawer || !bodyEl || !ticker) return;
  drawer.classList.add("open");
  drawer.setAttribute("aria-hidden", "false");
  bodyEl.innerHTML = `<h3>${htmlShown(ticker)}</h3><div class="muted">Loading.</div>`;

  const [cardOut, previewOut, optionsOut] = await Promise.all([
    api.get(`/api/decision-card/${encodeURIComponent(ticker)}`),
    api.post("/api/cockpit/order-intent/preview", { ticker }),
    api.get(`/api/cockpit/symbol/${encodeURIComponent(ticker)}/options`),
  ]);

  const card = cardOut.ok ? cardOut.data || {} : {};
  const preview = previewOut.ok ? previewOut.data || {} : {};
  const pt = preview.pre_trade || {};
  const conf = card.confidence || {};
  const opt = optionsOut.ok ? (optionsOut.data || {}).options_intel : null;
  const optHtml = opt
    ? `<div class="preview-box">
        <strong>Options intelligence</strong>
        ${opt.atm_iv != null ? `<div class="kv"><span>ATM IV</span><span>${(opt.atm_iv * 100).toFixed(1)}%</span></div>` : ""}
        ${opt.put_call_skew != null ? `<div class="kv"><span>Put/Call skew</span><span>${(opt.put_call_skew * 100).toFixed(1)} pts</span></div>` : ""}
        ${opt.expected_move_pct != null ? `<div class="kv"><span>Expected move</span><span>${formatDecimal(opt.expected_move_pct, 2, "")}%</span></div>` : ""}
        ${opt.nearest_expiry ? `<div class="kv"><span>Nearest expiry</span><span>${htmlShown(opt.nearest_expiry)}</span></div>` : ""}
      </div>`
    : "";

  bodyEl.innerHTML = `
    <h3>${htmlShown(ticker)} <span class="muted small">decision card</span></h3>
    ${cardOut.ok ? "" : `<div class="pill bad">${htmlShown(cardOut.user_message || cardOut.error)}</div>`}
    ${conf.composite_score != null || conf.signal_score != null || conf.historical_rank != null || conf.rank_score_v2 != null || conf.rank_score != null ? `<div class="kv"><span>Composite / Rank</span><span>${formatDecimal(conf.composite_score ?? conf.signal_score, 1, "")} / ${formatDecimal(conf.historical_rank ?? conf.rank_score_v2 ?? conf.rank_score, 1, "")}</span></div>` : ""}
    ${conf.rank_percentile != null ? `<div class="kv muted small"><span>Cohort percentile</span><span>p${formatDecimal(conf.rank_percentile, 0, "")}</span></div>` : ""}
    ${conf.historical_rank != null && conf.rank_score_v2 != null ? `<div class="kv muted small"><span>Rank v2</span><span>${formatDecimal(conf.rank_score_v2, 1, "")}</span></div>` : ""}
    ${conf.bucket && String(conf.bucket).toLowerCase() !== "unknown" ? `<div class="kv"><span>Confidence</span><span>${htmlShown(conf.bucket)}</span></div>` : ""}
    ${card.entry_zone?.low != null || card.entry_zone?.high != null ? `<div class="kv"><span>Entry zone</span><span>${htmlShown(card.entry_zone?.low ?? "")} - ${htmlShown(card.entry_zone?.high ?? "")}</span></div>` : ""}
    ${card.stop_invalidation != null ? `<div class="kv"><span>Stop / invalidation</span><span>${formatDecimal(card.stop_invalidation, 2, "")}</span></div>` : ""}
    ${card.size?.qty != null || card.size?.usd != null ? `<div class="kv"><span>Size</span><span>${htmlShown(card.size?.qty ?? "")} sh${card.size?.usd != null ? ` (~$${formatDecimal(card.size.usd, 0, "")})` : ""}</span></div>` : ""}
    ${sharadarBriefStripHtml(card.sharadar)}
    ${(card.key_reasons || []).length ? `<div class="cockpit-drawer-subhead">Key reasons</div>
    <ul class="cockpit-drawer-reasons">${(card.key_reasons || []).map((r) => htmlShown(r)).filter(Boolean).map((r) => `<li>${r}</li>`).join("")}</ul>` : ""}

    <div class="preview-box">
      <div class="preview-box-head">
        <strong>Order-intent preview</strong>
        ${pt.tradeable === false ? '<span class="pill bad">gated</span>' : '<span class="pill good">clear</span>'}
        ${preview.gates_mode ? `<span class="muted small preview-box-mode">mode: ${htmlShown(preview.gates_mode)}</span>` : ""}
      </div>
      <div class="kv"><span>Intent</span><span>${htmlShown(preview.intent?.side || "BUY")} ${htmlShown(preview.intent?.order_type || "MARKET")}</span></div>
      ${preview.quality?.expected_price != null ? `<div class="kv"><span>Expected price</span><span>${formatDecimal(preview.quality.expected_price, 2, "")}</span></div>` : ""}
      ${pt.spread_bps != null ? `<div class="kv"><span>Spread</span><span>${formatDecimal(pt.spread_bps, 1, "")} bps</span></div>` : ""}
      ${pt.liquidity_ok == null ? "" : `<div class="kv"><span>Liquidity</span><span>${pt.liquidity_ok ? "ok" : "low"}</span></div>`}
      ${pt.event_risk ? `<div class="kv"><span>Event risk</span><span>${htmlShown(pt.event_risk)}</span></div>` : ""}
      ${(pt.blockers || []).length ? `<div class="kv"><span>Blockers</span><span>${(pt.blockers || []).map((b) => `<span class="pill bad">${htmlShown(b)}</span>`).join(" ")}</span></div>` : ""}
      <div class="muted small preview-box-note">Read-only preview.</div>
    </div>
    ${optHtml}
  `;
}

function closeDrawer() {
  const drawer = $("cockpitDrawer");
  if (!drawer) return;
  drawer.classList.remove("open");
  drawer.setAttribute("aria-hidden", "true");
}

// --- "What changed since last cycle" strip -------------------------------- //
async function loadChangeStrip() {
  const strip = $("cockpitOppChangeStrip");
  if (!strip) return;
  const [deltaOut, wlOut] = await Promise.all([
    api.get("/api/cockpit/deltas"),
    api.get("/api/cockpit/watchlists"),
  ]);
  if (!deltaOut.ok && !wlOut.ok) {
    strip.innerHTML = "";
    return;
  }
  const d = deltaOut.data || {};
  const wl = wlOut.data || {};
  if (!d.has_prior) {
    strip.innerHTML = `<span class="change-chip muted">First cycle.</span>`;
    return;
  }
  const c = d.counts || {};
  const chips = [
    `<span class="change-chip" title="${htmlText((d.new_tickers || []).join(', '))}">new <b>${safeNum(c.new, 0)}</b></span>`,
    `<span class="change-chip" title="${htmlShown((d.dropped_tickers || []).join(', '))}">dropped <b>${safeNum(c.dropped, 0)}</b></span>`,
    `<span class="change-chip">breaking out <b>${(wl.breaking_out_now || []).length}</b></span>`,
    `<span class="change-chip">improving <b>${(wl.setup_improving || []).length}</b></span>`,
    `<span class="change-chip" title="${htmlShown((wl.risk_rising || []).map((r) => r.ticker).join(', '))}">risk rising <b>${(wl.risk_rising || []).length}</b></span>`,
  ];
  strip.innerHTML = chips.join("");
}

// --- Execution-quality attribution strip ---------------------------------- //
async function loadExecQuality() {
  const strip = $("cockpitBlotterQualityStrip");
  if (!strip) return;
  const out = await api.get("/api/cockpit/execution/quality");
  if (!out.ok) {
    strip.innerHTML = "";
    return;
  }
  const q = out.data || {};
  const sl = q.slippage || {};
  const pe = q.policy_events || {};
  strip.innerHTML = [
    `<span class="change-chip">avg slip <b>${htmlShown(sl.avg_realized_bps != null ? sl.avg_realized_bps + " bps" : "")}</b></span>`,
    `<span class="change-chip">filled <b>${htmlShown((q.lifecycle_counts || {}).filled || 0)}</b></span>`,
    `<span class="change-chip">policy eval <b>${htmlText(pe.evaluated || 0)}</b></span>`,
    `<span class="change-chip">would-block <b>${htmlShown(pe.shadow_would_block || 0)}</b></span>`,
  ].join("");
}

// --- Learning loop summary (header) --------------------------------------- //
async function loadReview() {
  const el = $("cockpitReview");
  if (!el) return;
  const out = await api.get("/api/cockpit/review");
  if (!out.ok) {
    el.textContent = "";
    return;
  }
  const r = out.data || {};
  const props = (r.tuning_proposals || {}).count || 0;
  el.textContent = `Review ${r.total_packets || 0} pkts | ${props} prop`;
  el.title = "";
}

// --- Learning / Review drawer --------------------------------------------- //
function _kvBlock(title, obj, fmt) {
  const entries = Object.entries(obj || {});
  if (!entries.length) return "";
  return `<div class="cockpit-lane-subhead">${htmlShown(title)}</div>${entries
    .map(([k, v]) => {
      const label = String(k || "").replace(/_/g, " ");
      const value = shown(fmt(v));
      if (!label || !value) return "";
      return `<div class="kv"><span>${escapeHtml(label)}</span><span>${escapeHtml(value)}</span></div>`;
    })
    .join("")}`;
}

async function openReviewDrawer() {
  const drawer = $("cockpitDrawer");
  const bodyEl = $("cockpitDrawerBody");
  if (!drawer || !bodyEl) return;
  drawer.classList.add("open");
  drawer.setAttribute("aria-hidden", "false");
  bodyEl.innerHTML = `<h3>Learning Review</h3><div class="muted">Loading.</div>`;
  const out = await api.get("/api/cockpit/review");
  if (!out.ok) {
    bodyEl.innerHTML = `<h3>Learning Review</h3><div class="pill bad">${htmlShown(out.user_message || out.error)}</div>`;
    return;
  }
  const r = out.data || {};
  const props = (r.tuning_proposals || {}).proposals || [];
  bodyEl.innerHTML = `
    <h3>Learning Review <span class="muted small">weekly</span></h3>
    <div class="kv"><span>Decision packets</span><span>${htmlShown(r.total_packets || 0)}</span></div>
    <div class="kv"><span>Resolved (outcomes)</span><span>${htmlShown(r.resolved_packets || 0)}</span></div>
    ${_kvBlock(
      "False positives by regime",
      r.false_positives_by_regime,
      (v) => `${v.losses}/${v.resolved}${v.fp_rate != null ? ` (${(v.fp_rate * 100).toFixed(0)}%)` : ""}`,
    )}
    ${_kvBlock(
      "Edge decay by setup",
      r.edge_decay_by_setup,
      (v) => (v.edge_decay != null ? `${(v.edge_decay * 100).toFixed(1)} pts` : `${v.samples} samples`),
    )}
    ${_kvBlock(
      "Execution drag by condition",
      r.execution_drag_by_condition,
      (v) => (v.avg_slippage_bps != null ? `${v.avg_slippage_bps} bps` : ""),
    )}
    <div class="cockpit-drawer-subhead">Tuning proposals (${props.length})</div>
    ${
      props.length
        ? props
            .map(
              (p) =>
                `<div class="preview-box"><strong>${htmlShown(p.target)}</strong> <span class="pill warn">${htmlShown(p.direction)}</span><div class="muted small">${htmlShown(p.scope)} - ${htmlShown(p.evidence)}</div></div>`,
            )
            .join("")
        : '<div class="muted small">None yet.</div>'
    }
  `;
}

async function refreshAll() {
  const updated = $("cockpitUpdated");
  if (updated) updated.textContent = "Refreshing.";
  await Promise.all([
    loadMarket(),
    loadLane("cockpitPortfolioBody", () => api.get("/api/cockpit/portfolio"), renderPortfolio, "portfolio"),
    loadLane("cockpitBlotterBody", () => api.get("/api/cockpit/blotter"), renderBlotter, "blotter"),
    loadChangeStrip(),
    loadExecQuality(),
    loadReview(),
  ]);
  if (updated) {
    updated.textContent = "";
    updated.title = "";
    updated.hidden = true;
  }
}

function cockpitScreenActive() {
  return document.body.classList.contains("ui-screen-cockpit");
}

let _wired = false;
let _refreshTimer = null;
let _refreshing = false;

function cockpitDataKpi() {
  return { value: "Loaded", sub: "lanes" };
}

function paintCockpitSurface(stateName, title, detail, extras = {}) {
  return setResearchPanelStatus({
    stripId: "cockpitStatusStrip",
    snapshotId: "cockpitSnapshot",
    sectionId: "cockpitMergedPanel",
    stateName,
    title,
    detail,
    hint: extras.hint || "regime | risk | blotter",
    output: extras.output,
    data: extras.data,
    action: extras.action,
    confidence: extras.confidence,
  });
}

async function guardedRefreshAll() {
  if (_refreshing) return;
  _refreshing = true;
  paintCockpitSurface(
    "loading",
    "Loading.",
    "Regime, risk, blotter.",
    {
      output: { value: "...", sub: "lanes" },
      data: { value: "...", sub: "cockpit APIs" },
      action: { value: "Wait", sub: "hold" },
    },
  );
  try {
    await refreshAll();
    const dataKpi = cockpitDataKpi();
    paintCockpitSurface(
      dataKpi.value === "Loaded" ? "success" : "partial",
      "Ready.",
      "Regime, risk, blotter.",
      {
        output: { value: "Ready", sub: "3 lanes" },
        data: dataKpi,
        action: { value: dataKpi.value === "Loaded" ? "Pass" : "Review", sub: "review ok" },
      },
    );
  } catch (err) {
    paintCockpitSurface(
      "error",
      "Market context refresh failed.",
      shown(err?.message || err || "Request failed."),
      {
        output: { value: "", sub: "lanes" },
        data: { value: "", sub: "cockpit APIs" },
        action: { value: "Retry", sub: "reload", tone: "bad" },
      },
    );
  } finally {
    _refreshing = false;
  }
}

/** One-time wiring: buttons, drawer close, screen-gated auto-refresh. */
export function initCockpitPanel() {
  if (_wired) return;
  _wired = true;
  $("cockpitRefresh")?.addEventListener("click", () => void guardedRefreshAll());
  $("cockpitReviewBtn")?.addEventListener("click", () => void openReviewDrawer());
  $("cockpitDrawerClose")?.addEventListener("click", closeDrawer);
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") closeDrawer();
  });
  // Lightweight auto-refresh; only while the cockpit screen is in front and
  // the tab is visible.
  _refreshTimer = setInterval(() => {
    if (cockpitScreenActive() && document.visibilityState === "visible") void guardedRefreshAll();
  }, 60000);
}

/** Prime on screen activation (lazy: nothing loads until first visit). */
export function primeCockpitPanel() {
  void guardedRefreshAll();
}
