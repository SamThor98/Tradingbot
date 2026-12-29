/**
 * Position Intel panel — four quant tables for current open positions:
 *   1. Conviction Scorecard (six indicator votes → composite in [−2, +2])
 *   2. Volatility Signals (HV20 vs GARCH(1,1) forecast, expansion %)
 *   3. Options Setup (long call nearest 0.40Δ in a ~2-week window)
 *   4. Covered Calls (income: OTM call 0.15–0.40Δ, max annualized yield)
 *
 * Driven by `GET /api/position-intel?hydrate=1` (server-side ~5 min scoped
 * cache; `refresh=1` forces recompute). Research runs in the background and
 * sections fill as each poll returns. Manual ticker lookup uses
 * `GET /api/position-intel/lookup?ticker=` and opens a modal with the
 * same four tables for one symbol. Missing values render as "—" — never
 * fabricated. `data_quality` notes are surfaced verbatim.
 */

import { api } from "../modules/api.js";
import { getApiAccessToken } from "../modules/auth.js";
import { htmlText, safeText } from "../modules/format.js";
import { logEvent } from "../modules/logger.js";
import { state } from "../modules/state.js";
import { applyFreshness, applyProvenance, clockLines, intelProvenance, observationLabel } from "../modules/freshness.js";
import { syncResearchTickerRail } from "../modules/researchTickerFlow.js";
import {
  setAsyncState,
  ASYNC_LOADING,
  ASYNC_EMPTY,
  ASYNC_ERROR,
  ASYNC_SUCCESS,
  ASYNC_SIGNED_OUT,
  ASYNC_STALE,
  sleep,
} from "../modules/asyncState.js";

/**
 * @typedef {Object} ConvictionRow
 * @property {string} ticker
 * @property {number|null} rsi
 * @property {{rsi:number|null,macd:number|null,trend:number|null,bb:number|null,vol:number|null,range:number|null}} votes
 * @property {number|null} composite
 * @property {"BUY"|"NEUTRAL"|"LEAN BEAR"|"SELL"|null} signal
 *
 * @typedef {Object} VolatilityRow
 * @property {string} ticker
 * @property {number|null} hv20 annualized fraction (0.42 = 42%)
 * @property {number|null} garch annualized fraction
 * @property {number|null} expansion_pct
 * @property {"LOW"|"NORMAL"|"HIGH"|"EXTREME"|null} regime
 * @property {"SIGNAL"|"BASE"|"WEAK"|null} signal
 *
 * @typedef {Object} OptionRow
 * @property {string} ticker
 * @property {string} expiry
 * @property {number} strike
 * @property {number} mid
 * @property {number} dte
 * @property {number} delta
 * @property {number|null} breakeven_pct
 * @property {number|null} p_win
 * @property {number|null} edge_pct
 * @property {string} liq
 *
 * @typedef {Object} CoveredRow
 * @property {string} ticker
 * @property {string} expiry
 * @property {number} strike
 * @property {number} mid
 * @property {number} dte
 * @property {number} delta
 * @property {number|null} yield_pct
 * @property {number|null} p_keep
 * @property {number|null} annualized_pct
 * @property {string} liq
 */

const _portfolioLane = { name: "p", seq: 0, active: null, last: null };
const _lookupLane = { name: "l", seq: 0, active: null, last: null };
const _subscriber = `intel-${Date.now().toString(36)}-${Math.random().toString(16).slice(2, 10)}`;
const POLL_START_MS = 350;
const POLL_MAX_MS = 1500;
const RESEARCH_DEADLINE_MS = 180000;
const SECTION_LABELS = {
  overview: "Holdings",
  conviction: "Conviction",
  volatility: "Volatility",
  options_setup: "Options",
  covered_calls: "Covered calls",
};

const DASH = "—";

function dteLabel(value) {
  if (value === null || value === undefined || value === "") return DASH;
  const n = Number(value);
  return Number.isFinite(n) ? `${n}d` : DASH;
}
const TICKER_RE = /^[A-Za-z][A-Za-z0-9.\-]{0,9}$/;

function fmtPctFrac(v, digits = 0) {
  // ratio 0–1 from position_intel hv_annualized / garch / p_win / p_keep
  if (v === null || v === undefined) return DASH;
  const n = Number(v);
  if (!Number.isFinite(n)) return DASH;
  return `${(n * 100).toFixed(digits)}%`;
}

function fmtSigned(v, digits = 1, suffix = "%") {
  if (v === null || v === undefined) return DASH;
  const n = Number(v);
  return `${n > 0 ? "+" : ""}${n.toFixed(digits)}${suffix}`;
}

function fmtMoney(v) {
  return v === null || v === undefined ? DASH : `$${Number(v).toFixed(2)}`;
}

function toneClass(value, { goodAbove = 0, badBelow = 0 } = {}) {
  if (value === null || value === undefined) return "muted";
  if (Number(value) > goodAbove) return "intel-good";
  if (Number(value) < badBelow) return "intel-bad";
  return "muted";
}

function pill(label, cls) {
  return `<span class="pill ${cls}">${htmlText(label)}</span>`;
}

const SIGNAL_PILL = { BUY: "good", NEUTRAL: "neutral", "LEAN BEAR": "warn", SELL: "bad" };
const VOL_SIGNAL_PILL = { SIGNAL: "good", BASE: "neutral", WEAK: "neutral" };
const REGIME_PILL = { LOW: "info", NORMAL: "neutral", HIGH: "warn", EXTREME: "bad" };
const LIQ_PILL = { TIGHT: "good", OK: "neutral", WIDE: "warn", "LOW OI": "warn", ILLIQUID: "bad" };

function signalPill(signal) {
  if (!signal) return DASH;
  return `<span class="pill pill--nowrap ${SIGNAL_PILL[signal] || "neutral"}">${htmlText(signal)}</span>`;
}

/** Vote dot: +1 → filled good, −1 → filled bad, 0 → hollow, null → dash. */
function voteDot(vote) {
  if (vote === null || vote === undefined) return `<span class="muted">${DASH}</span>`;
  const cls = vote > 0 ? "intel-dot--good" : vote < 0 ? "intel-dot--bad" : "intel-dot--flat";
  const label = vote > 0 ? "bullish" : vote < 0 ? "bearish" : "neutral";
  return `<span class="intel-dot ${cls}" role="img" aria-label="${label}"></span>`;
}

/** Centered-origin signed bar; `scale` is the |value| that fills half the track. */
function signedBar(value, scale, text) {
  if (value === null || value === undefined) {
    return `<span class="muted mono-nums">${DASH}</span>`;
  }
  const v = Number(value);
  const half = Math.min(50, (Math.abs(v) / scale) * 50);
  const dir = v >= 0 ? "intel-bar-fill--good" : "intel-bar-fill--bad";
  const side = v >= 0 ? `left:50%;width:${half.toFixed(1)}%` : `left:${(50 - half).toFixed(1)}%;width:${half.toFixed(1)}%`;
  const toneCls = v > 0 ? "intel-good" : v < 0 ? "intel-bad" : "muted";
  return `<span class="intel-bar-cell">
    <span class="intel-bar-track" aria-hidden="true"><span class="intel-bar-fill ${dir}" style="${side}"></span></span>
    <span class="mono-nums ${toneCls}">${htmlText(text)}</span>
  </span>`;
}

function tableShell(title, hint, headHtml, bodyHtml, emptyMsg, section = null) {
  const pending = section && section.status !== "ready";
  const progress = pending ? sectionProgress(section) : "";
  const empty = pending ? `Research in progress · ${progress}` : emptyMsg || "No rows.";
  const body = bodyHtml || `<tr><td colspan="20" class="muted">${htmlText(empty)}</td></tr>`;
  const stateAttr = section ? ` data-intel-section-state="${htmlText(section.status)}"` : "";
  return `<div class="intel-table-card"${stateAttr}>
    <div class="intel-table-head">
      <h3>${htmlText(title)}</h3>
      <small class="muted">${htmlText(pending ? `${hint} · ${progress}` : hint)}</small>
    </div>
    <div class="table-wrap intel-table-wrap">
      <table>
        <caption class="visually-hidden">${htmlText(title)}</caption>
        <thead><tr>${headHtml}</tr></thead>
        <tbody>${body}</tbody>
      </table>
    </div>
  </div>`;
}

function tickerCell(ticker) {
  const t = String(ticker || "").toUpperCase();
  return `<td class="mono-nums intel-ticker">
    <button type="button" class="intel-ticker-btn" data-intel-ticker="${htmlText(t)}" title="Open intel for ${htmlText(t)}">${htmlText(t)}</button>
  </td>`;
}

/** @param {ConvictionRow[]} rows */
function sectionProgress(section) {
  const total = section?.total;
  if (total === null || total === undefined) return "waiting";
  return `${Number(section.done) || 0}/${Number(total)}`;
}

function convictionTable(rows, section = null) {
  const head =
    "<th>Ticker</th><th>Signal</th><th>Composite</th><th class=\"num\">RSI</th>" +
    "<th class=\"ctr\">MACD</th><th class=\"ctr\">Trend</th><th class=\"ctr\">BB</th><th class=\"ctr\">Vol</th><th class=\"ctr\">Range</th>";
  const body = (rows || [])
    .map((r) => {
      const v = r.votes || {};
      const rsiTone = r.rsi === null || r.rsi === undefined ? "muted" : r.rsi > 55 ? "intel-good" : r.rsi < 45 ? "intel-bad" : "muted";
      return `<tr>
        ${tickerCell(r.ticker)}
        <td>${signalPill(r.signal)}</td>
        <td class="intel-bar-td">${signedBar(r.composite, 2, fmtSigned(r.composite, 2, ""))}</td>
        <td class="num mono-nums ${rsiTone}">${r.rsi === null || r.rsi === undefined ? DASH : r.rsi.toFixed(1)}</td>
        <td class="ctr">${voteDot(v.macd)}</td>
        <td class="ctr">${voteDot(v.trend)}</td>
        <td class="ctr">${voteDot(v.bb)}</td>
        <td class="ctr">${voteDot(v.vol)}</td>
        <td class="ctr">${voteDot(v.range)}</td>
      </tr>`;
    })
    .join("");
  return tableShell(
    "Conviction Scorecard",
    "six indicators · composite in [−2, +2] · BUY ≥ +1.0, SELL ≤ −1.0",
    head,
    body,
    "No open equity positions to score.",
    section,
  );
}

/** @param {VolatilityRow[]} rows */
function volatilityTable(rows, section = null) {
  const head =
    "<th>Ticker</th><th class=\"num\">HV 20D</th><th class=\"num\">GARCH</th><th>Expansion</th><th class=\"ctr\">Regime</th><th class=\"ctr\">Signal</th>";
  const body = (rows || [])
    .map(
      (r) => `<tr>
        ${tickerCell(r.ticker)}
        <td class="num mono-nums">${fmtPctFrac(r.hv20)}</td>
        <td class="num mono-nums">${fmtPctFrac(r.garch)}${r.garch_method === "ewma" ? '<sup class="muted" title="EWMA fallback — GARCH fit unavailable">*</sup>' : ""}</td>
        <td class="intel-bar-td">${signedBar(r.expansion_pct, 50, fmtSigned(r.expansion_pct))}</td>
        <td class="ctr">${r.regime ? pill(r.regime, REGIME_PILL[r.regime] || "neutral") : DASH}</td>
        <td class="ctr">${r.signal ? pill(r.signal, VOL_SIGNAL_PILL[r.signal] || "neutral") : DASH}</td>
      </tr>`,
    )
    .join("");
  return tableShell(
    "Volatility Signals",
    "GARCH(1,1) next-day forecast vs 20-day realized · SIGNAL ≥ +25% expansion",
    head,
    body,
    "No volatility rows — price history unavailable.",
    section,
  );
}

/** @param {OptionRow[]} rows */
function optionsTable(rows, section = null) {
  const head =
    "<th>Ticker</th><th class=\"ctr\">Expiry</th><th class=\"num\">Strike</th><th class=\"num\">Mid</th><th class=\"ctr\">DTE</th>" +
    "<th class=\"num\">Delta</th><th class=\"num\">B/E</th><th class=\"num\">P(win)</th><th class=\"num\">Edge</th><th class=\"ctr\">Liq</th>";
  const body = (rows || [])
    .map(
      (r) => `<tr>
        ${tickerCell(r.ticker)}
        <td class="ctr mono-nums">${htmlText(r.expiry || DASH)}</td>
        <td class="num mono-nums">$${Number(r.strike).toFixed(r.strike % 1 ? 2 : 0)}C</td>
        <td class="num mono-nums">${fmtMoney(r.mid)}</td>
        <td class="ctr mono-nums">${htmlText(dteLabel(r.dte))}</td>
        <td class="num mono-nums">${r.delta === null || r.delta === undefined ? DASH : Number(r.delta).toFixed(2)}</td>
        <td class="num mono-nums">${fmtSigned(r.breakeven_pct)}</td>
        <td class="num mono-nums">${fmtPctFrac(r.p_win)}</td>
        <td class="num mono-nums ${toneClass(r.edge_pct)}">${fmtSigned(r.edge_pct, 0)}</td>
        <td class="ctr">${pill(r.liq || DASH, LIQ_PILL[r.liq] || "neutral")}</td>
      </tr>`,
    )
    .join("");
  return tableShell(
    "Options Setup — long call",
    "strike nearest 0.40Δ, ~7–21 DTE · EDGE = (GARCH vol − market IV) / IV",
    head,
    body,
    "No tradeable near-0.40Δ calls found for current positions.",
    section,
  );
}

/** @param {CoveredRow[]} rows */
function coveredTable(rows, section = null) {
  const head =
    "<th>Ticker</th><th class=\"ctr\">Expiry</th><th class=\"num\">Strike</th><th class=\"num\">Mid</th><th class=\"ctr\">DTE</th>" +
    "<th class=\"num\">Delta</th><th class=\"num\">Yield %</th><th class=\"num\">P(keep)</th><th class=\"num\">Ann %</th><th class=\"ctr\">Liq</th>";
  const body = (rows || [])
    .map(
      (r) => `<tr>
        ${tickerCell(r.ticker)}
        <td class="ctr mono-nums">${htmlText(r.expiry || DASH)}</td>
        <td class="num mono-nums">$${Number(r.strike).toFixed(r.strike % 1 ? 2 : 0)}C</td>
        <td class="num mono-nums">${fmtMoney(r.mid)}</td>
        <td class="ctr mono-nums">${htmlText(dteLabel(r.dte))}</td>
        <td class="num mono-nums">${r.delta === null || r.delta === undefined ? DASH : Number(r.delta).toFixed(2)}</td>
        <td class="num mono-nums">${r.yield_pct === null || r.yield_pct === undefined ? DASH : `${Number(r.yield_pct).toFixed(2)}%`}</td>
        <td class="num mono-nums"><strong>${fmtPctFrac(r.p_keep)}</strong></td>
        <td class="num mono-nums intel-good" title="Annualized from this expiry, not a one-year forecast">${r.annualized_pct === null || r.annualized_pct === undefined ? DASH : `${Number(r.annualized_pct).toFixed(1)}%`}</td>
        <td class="ctr">${pill(r.liq || DASH, LIQ_PILL[r.liq] || "neutral")}</td>
      </tr>`,
    )
    .join("");
  return tableShell(
    "Covered Calls — income",
    "OTM call 0.15–0.40Δ, 7–30 DTE, max annualized yield against shares",
    head,
    body,
    "No qualifying covered-call contracts found.",
    section,
  );
}

function summaryStrip(summary) {
  const s = summary || {};
  const avg = s.avg_composite === null || s.avg_composite === undefined ? DASH : fmtSigned(s.avg_composite, 2, "");
  const items = [
    ["Positions", s.positions ?? DASH],
    ["Bullish", s.bullish ?? DASH],
    ["Neutral", s.neutral ?? DASH],
    ["Bearish", s.bearish ?? DASH],
    ["Avg composite", avg],
    ["Vol signals", s.vol_signals ?? DASH],
  ];
  return `<div class="intel-summary-strip">${items
    .map(
      ([label, value]) =>
        `<span class="intel-summary-kpi"><span class="intel-summary-label">${htmlText(label)}</span><strong class="mono-nums">${htmlText(String(value))}</strong></span>`,
    )
    .join("")}</div>`;
}

function footnote(payload) {
  const g = payload?.garch_params || {};
  const params =
    g.alpha !== null && g.alpha !== undefined && g.beta !== null && g.beta !== undefined
      ? `GARCH(1,1) α=${g.alpha} β=${g.beta}`
      : "GARCH(1,1) (EWMA fallback where fit unavailable)";
  return `<p class="muted small intel-footnote mono-nums">${htmlText(
    `${params} · BS lognormal, zero drift · ~0.40Δ target · EDGE = (GARCH vol − market IV) / IV · cache 5 min · Refresh forces recompute`,
  )}</p>`;
}

function stampIntelState(payload, { error = null } = {}) {
  if (error && !payload?.meta && !payload?.summary) {
    state.lastIntelError = error;
    if (typeof window !== "undefined") {
      window.dispatchEvent(new CustomEvent("intel_summary_refresh"));
    }
    return;
  }
  const meta = payload?.meta || {};
  const summary = payload?.summary || {};
  const notes = Array.isArray(payload?.data_quality) ? payload.data_quality.filter(Boolean) : [];
  state.lastIntelAt = meta.computed_at || null;
  state.lastIntelNotes = notes;
  state.lastIntelSummary = {
    positions: summary.positions ?? meta.positions_total ?? null,
    bullish: summary.bullish ?? null,
    bearish: summary.bearish ?? null,
    avg_composite: summary.avg_composite ?? null,
  };
  state.lastIntelError = error;
  state.lastIntelCacheHit = Boolean(meta.cache_hit);
  state.lastIntelCacheAgeSec = Number.isFinite(meta.cache_age_sec) ? meta.cache_age_sec : null;
  if (typeof window !== "undefined") {
    window.dispatchEvent(new CustomEvent("intel_summary_refresh"));
  }
}

function ageLabel(sec) {
  const mins = Math.floor(Number(sec) / 60);
  return mins > 0 ? `${mins}m` : "<1m";
}

function cacheLabel(meta) {
  const m = meta || {};
  const status = m.cache?.status;
  if (m.freshness === "pending") return "research in progress";
  if (m.freshness === "stale" || status === "stale") {
    return Number.isFinite(m.cache_age_sec) ? `stale cache ${ageLabel(m.cache_age_sec)}` : "stale cache";
  }
  if (m.cache_hit) {
    return Number.isFinite(m.cache_age_sec) ? `cache ${ageLabel(m.cache_age_sec)}` : "cached";
  }
  if (m.cache_hit === false || m.freshness === "fresh") {
    return m.sources?.reused_inputs ? "computed this request · reused recent inputs" : "computed this request";
  }
  return "freshness unknown";
}

function sourceLabel(meta) {
  if (!meta?.sources && !meta?.computed_at) return "";
  const s = meta?.sources || {};
  const view = intelProvenance(meta);
  const bits = [`daily bars: ${observationLabel(view.bars)}`, `chain: ${observationLabel(view.chain)}`];
  if (!s.chain_as_of && s.chain_fetched_at) bits.push(`chain fetched ${s.chain_fetched_at}`);
  if (s.history_fetched_at) bits.push(`bars fetched ${s.history_fetched_at}`);
  if (s.account_fetched_at) bits.push(`holdings fetched ${s.account_fetched_at}`);
  return bits.join(" · ");
}

function renderMeta(meta, provenance, { refreshing = false } = {}) {
  const el = document.getElementById("intelMeta");
  const freshEl = document.getElementById("intelFresh");
  const m = meta || {};
  if (el) {
    const parts = [];
    if (m.positions_total !== null && m.positions_total !== undefined) {
      parts.push(`${m.positions_total} position${Number(m.positions_total) === 1 ? "" : "s"}`);
    }
    if (m.mode === "lookup" && m.ticker) parts.push(safeText(m.ticker));
    el.textContent = parts.join(" · ");
  }
  if (freshEl) {
    applyFreshness(freshEl, {
      asOf: m.computed_at || null,
      source: "/api/position-intel",
      surface: "intel",
      unavailable: m.freshness === "pending" ? "research in progress" : "no intel yet",
      refreshing,
    });
    if (m.freshness === "stale" || (m.cache_hit && m.freshness !== "fresh")) {
      freshEl.setAttribute("data-freshness", m.freshness === "stale" ? "stale" : "unknown");
    }
    let provenanceHost = document.getElementById("intelProvenance");
    if (!provenanceHost && freshEl.parentElement) {
      provenanceHost = document.createElement("div");
      provenanceHost.id = "intelProvenance";
      provenanceHost.className = "provenance-host";
      freshEl.insertAdjacentElement("afterend", provenanceHost);
    }
    applyProvenance(provenanceHost, provenance || null);
    if (m.cache_hit) {
      freshEl.textContent = `${freshEl.textContent} · ${cacheLabel(m)}`;
    }
    if (m.computed_at) {
      const view = intelProvenance(m);
      freshEl.textContent = `${freshEl.textContent} · ${observationLabel(view.bars)}`;
      if (view.bars.state === "stale") freshEl.setAttribute("data-freshness", "stale");
      else if (view.bars.state !== "fresh" && freshEl.getAttribute("data-freshness") === "fresh") {
        freshEl.setAttribute("data-freshness", "unknown");
      }
      freshEl.title = `${freshEl.title}\n${clockLines(view.clocks).join("\n")}`;
    }
    const sources = sourceLabel(m);
    if (sources) freshEl.title = `${freshEl.title}\n${sources}`;
  }
}

function renderDataQuality(notes, elId = "intelDataQuality") {
  const el = document.getElementById(elId);
  if (!el) return;
  const list = Array.isArray(notes) ? notes.filter(Boolean) : [];
  if (!list.length) {
    el.classList.add("hidden");
    el.innerHTML = "";
    return;
  }
  // Surface degraded-data notes verbatim — never soften or omit.
  el.classList.remove("hidden");
  el.innerHTML = `<div class="operator-alert operator-alert--neutral intel-dq-alert" role="status">
    <div class="operator-alert__body">
      <strong class="operator-alert__headline">Partial data (${list.length})</strong>
      <ul class="intel-dq-list">${list.map((n) => `<li>${htmlText(n)}</li>`).join("")}</ul>
    </div>
  </div>`;
}

function isRunning(payload) {
  const status = payload?.research?.status;
  return status === "queued" || status === "running";
}

function renderTablesHtml(payload, { includeSummary = true } = {}) {
  const parts = [];
  const live = isRunning(payload) && !payload.research.showing_previous ? payload.research.sections || {} : {};
  if (includeSummary) parts.push(summaryStrip(payload?.summary));
  parts.push(
    convictionTable(payload?.conviction, live.conviction),
    volatilityTable(payload?.volatility, live.volatility),
    optionsTable(payload?.options_setup, live.options_setup),
    coveredTable(payload?.covered_calls, live.covered_calls),
    footnote(payload),
  );
  const sources = sourceLabel(payload?.meta);
  if (sources) parts.push(`<p class="muted small intel-footnote mono-nums">${htmlText(`Sources: ${sources}`)}</p>`);
  return parts.join("");
}

function progressHtml(payload, laneName, { cancellable = true } = {}) {
  const research = payload?.research || {};
  const sections = research.sections || {};
  const cards = Object.entries(SECTION_LABELS)
    .map(([key, label]) => {
      const s = sections[key] || { status: "pending" };
      const text = s.status === "ready" ? "ready" : sectionProgress(s);
      return `<article class="intel-progress-card" data-intel-section="${key}" data-intel-section-state="${htmlText(s.status)}">
        <h3>${htmlText(label)}</h3><p class="muted mono-nums">${htmlText(text)}</p></article>`;
    })
    .join("");
  const overview = Array.isArray(payload?.overview) ? payload.overview.map((r) => r.ticker).filter(Boolean) : [];
  const elapsed = Number.isFinite(research.elapsed_ms) ? ` · ${Math.round(research.elapsed_ms / 1000)}s` : "";
  let headline = `Research in progress${elapsed}. Sections fill as results arrive.`;
  if (research.showing_previous) {
    headline = `Refreshing${elapsed}. Showing previous research (${cacheLabel(payload?.meta)}) until it finishes.`;
  } else if (research.status === "queued") {
    headline = `Research queued${elapsed}.`;
  }
  const cancel = cancellable
    ? ` <button type="button" class="btn small secondary" data-intel-cancel="${laneName}">Cancel</button>`
    : "";
  return `<div class="intel-workspace-shell" data-intel-progress="${laneName}">
    <p class="muted" role="status" aria-live="polite">${htmlText(headline)}${cancel}</p>
    ${overview.length && !research.showing_previous ? `<p class="muted small mono-nums">${htmlText(overview.join(" · "))}</p>` : ""}
    <div class="intel-progress-grid">${cards}</div>
  </div>`;
}

function shellHtml(message) {
  return `<div class="intel-workspace-shell">
    <p class="muted" role="status" aria-live="polite">${htmlText(message)}</p>
    <div class="intel-progress-grid">
      ${Object.entries(SECTION_LABELS)
        .map(([key, label]) => `<article class="intel-progress-card" data-intel-section="${key}"><h3>${htmlText(label)}</h3><p class="muted">waiting</p></article>`)
        .join("")}
    </div>
  </div>`;
}

function paint(body, html) {
  const started = performance.now();
  body.innerHTML = html;
  body.dataset.intelRenderMs = (performance.now() - started).toFixed(2);
}

function renderPayload(payload) {
  const body = document.getElementById("intelBody");
  if (!body) return;
  if (isRunning(payload)) {
    const previous = Boolean(payload.research.showing_previous);
    body.setAttribute("data-async-state", previous ? ASYNC_STALE : ASYNC_LOADING);
    const hasRows = previous || (payload.overview || []).length > 0;
    paint(body, progressHtml(payload, "portfolio") + (hasRows ? renderTablesHtml(payload, { includeSummary: true }) : ""));
    renderMeta(payload?.meta, payload?.provenance, { refreshing: previous });
    renderDataQuality(payload?.data_quality);
    if (previous) stampIntelState(payload);
    return;
  }
  const conviction = payload?.conviction || [];
  const volatility = payload?.volatility || [];
  if (!conviction.length && !volatility.length) {
    setAsyncState(body, ASYNC_EMPTY, {
      headline: "No open positions",
      message: "Link Schwab and hold at least one equity position to see Intel tables — or look up any ticker above.",
    });
    renderMeta(payload?.meta, payload?.provenance);
    renderDataQuality(payload?.data_quality);
    stampIntelState(payload);
    return;
  }
  body.setAttribute("data-async-state", ASYNC_SUCCESS);
  paint(body, renderTablesHtml(payload, { includeSummary: true }));
  renderMeta(payload?.meta, payload?.provenance);
  renderDataQuality(payload?.data_quality);
  stampIntelState(payload);
}

function normalizeLookupTicker(raw) {
  const t = String(raw || "").trim().toUpperCase();
  return TICKER_RE.test(t) ? t : null;
}

function openLookupDialog() {
  const dlg = document.getElementById("intelLookupDialog");
  if (!dlg) return;
  if (typeof dlg.showModal === "function" && !dlg.open) dlg.showModal();
}

function closeLookupDialog() {
  const dlg = document.getElementById("intelLookupDialog");
  if (dlg?.open) dlg.close();
}

function renderLookupPayload(payload) {
  const body = document.getElementById("intelLookupBody");
  const title = document.getElementById("intelLookupTitle");
  const sub = document.getElementById("intelLookupSub");
  if (!body) return;
  const meta = payload?.meta || {};
  const ticker = meta.ticker || payload?.conviction?.[0]?.ticker || "Ticker";
  if (title) title.textContent = `${ticker} intel`;
  if (isRunning(payload)) {
    const previous = Boolean(payload.research.showing_previous);
    if (sub) sub.textContent = previous ? `refreshing · ${cacheLabel(meta)}` : "research in progress";
    body.setAttribute("data-async-state", previous ? ASYNC_STALE : ASYNC_LOADING);
    const hasRows = previous || (payload.overview || []).length > 0;
    paint(body, progressHtml(payload, "lookup") + (hasRows ? renderTablesHtml(payload, { includeSummary: false }) : ""));
    renderDataQuality(payload?.data_quality, "intelLookupQuality");
    return;
  }
  const conviction = payload?.conviction || [];
  const volatility = payload?.volatility || [];
  const options = payload?.options_setup || [];
  const covered = payload?.covered_calls || [];
  if (!conviction.length && !volatility.length && !options.length && !covered.length) {
    if (sub) sub.textContent = `${ticker} · no rows returned`;
    setAsyncState(body, ASYNC_EMPTY, {
      headline: `No intel for ${ticker}`,
      message: "This lookup returned no conviction, volatility, or options rows.",
    });
    renderDataQuality(payload?.data_quality, "intelLookupQuality");
    return;
  }
  if (sub) {
    const bits = [];
    if (meta.held) bits.push(meta.shares ? `held · ${meta.shares} shares` : "held");
    else bits.push("not held · research lookup");
    bits.push(cacheLabel(meta));
    sub.textContent = bits.join(" · ");
  }
  body.setAttribute("data-async-state", ASYNC_SUCCESS);
  paint(body, renderTablesHtml(payload, { includeSummary: false }));
  renderDataQuality(payload?.data_quality, "intelLookupQuality");
}

/** Credential fingerprint for the in-memory workspace cache; never stored. */
async function clientIdentity() {
  let token = "";
  try {
    token = (await getApiAccessToken()) || "";
  } catch {
    token = "";
  }
  let key = "";
  try {
    key = (localStorage.getItem("tradingbot.api_key") || "").trim();
  } catch {
    key = "";
  }
  return token || key ? `${token}|${key}` : "";
}

function intelUrl(path, params) {
  const qs = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v !== null && v !== undefined && v !== "") qs.set(k, String(v));
  }
  return `${path}?${qs.toString()}`;
}

function releaseJob(run) {
  if (!run?.jobId || !run.requestId || run.released) return;
  run.released = true;
  void api.post(
    intelUrl("/api/position-intel/cancel", { request_id: run.requestId, job_id: run.jobId, subscriber: run.subscriber }),
    {},
  );
}

function cancelLane(lane) {
  const run = lane.active;
  if (!run) return null;
  lane.seq += 1;
  lane.active = null;
  releaseJob(run);
  return run;
}

function asPrevious(payload) {
  const meta = payload?.meta || {};
  const computed = Date.parse(meta.computed_at || "");
  const age = Number.isFinite(computed) ? Math.max(0, Math.floor((Date.now() - computed) / 1000)) : meta.cache_age_sec;
  const ttl = Number(meta.cache_ttl_sec) || 300;
  const stale = Number.isFinite(age) && age >= ttl;
  return {
    ...payload,
    meta: {
      ...meta,
      cache_hit: true,
      cache_age_sec: age,
      freshness: stale ? "stale" : "cached",
      cache: { ...(meta.cache || {}), status: stale ? "stale" : "hit", hit: true, age_sec: age },
    },
    provenance: payload?.provenance ? { ...payload.provenance, kind: "cached", stale: stale || payload.provenance.stale } : payload?.provenance,
    research: { status: "running", showing_previous: true, sections: {} },
  };
}

/**
 * Drive one research request: hydrate immediately, then poll the same job
 * until it settles. Responses from superseded runs are dropped.
 */
async function runResearch(lane, { path, params = {}, key, refresh, render }) {
  cancelLane(lane);
  const seq = ++lane.seq;
  const run = {
    seq,
    key,
    subscriber: `${_subscriber}-${lane.name}${seq}`,
    jobId: null,
    requestId: null,
    released: false,
    startedAt: performance.now(),
  };
  lane.active = run;
  const current = () => lane.seq === seq;

  const identity = await clientIdentity();
  if (!current()) return null;
  if (lane.last && (!identity || lane.last.identity !== identity)) lane.last = null;
  if (lane.last && lane.last.key === key) render(asPrevious(lane.last.payload), { preview: true });

  let out = await api.get(intelUrl(path, { ...params, hydrate: 1, refresh: refresh ? 1 : null, subscriber: run.subscriber }));
  run.initialMs = performance.now() - run.startedAt;
  let delay = POLL_START_MS;
  let lastRevision = null;
  while (true) {
    const data = out?.data || {};
    const research = data.research || {};
    if (!current()) {
      if (out?.ok && isRunning(data) && !run.released) {
        run.jobId = research.job_id;
        run.requestId = research.request_id;
        releaseJob(run);
      }
      return null;
    }
    if (!out?.ok) break;
    if (run.jobId && (research.job_id !== run.jobId || research.request_id !== run.requestId)) {
      out = { ok: false, error: "Intel response did not match the active research request." };
      break;
    }
    if (lane.last && data.meta?.scope_id && lane.last.payload?.meta?.scope_id !== data.meta.scope_id) lane.last = null;
    if (!isRunning(data)) break;
    run.jobId = research.job_id;
    run.requestId = research.request_id;
    if (research.revision !== lastRevision) {
      lastRevision = research.revision;
      render(data, { preview: false });
    }
    if (performance.now() - run.startedAt > RESEARCH_DEADLINE_MS) {
      releaseJob(run);
      out = { ok: false, error: "Intel research took too long. Retry to start again." };
      break;
    }
    await sleep(delay);
    delay = Math.min(POLL_MAX_MS, Math.round(delay * 1.4));
    if (!current()) return null;
    out = await api.get(intelUrl(path, { ...params, hydrate: 1, job_id: run.jobId, subscriber: run.subscriber }));
  }
  lane.active = null;
  if (out?.ok) {
    const data = out.data || {};
    if (data.research?.status === "cancelled") {
      out = { ok: false, error: "Intel research was cancelled.", cancelled: true, data };
    } else if (identity && data.meta?.scope_id) {
      lane.last = { identity, key, payload: data };
    }
  }
  return { out, initialMs: run.initialMs, totalMs: performance.now() - run.startedAt };
}

function recordLatency(body, result) {
  if (!body || !result) return;
  body.dataset.intelInitialMs = result.initialMs.toFixed(1);
  body.dataset.intelCompleteMs = result.totalMs.toFixed(1);
}

function showCancelled(lane, body, render, retry) {
  if (lane.last) {
    const prev = asPrevious(lane.last.payload);
    render({ ...prev, research: { status: "complete" } });
    body.insertAdjacentHTML(
      "afterbegin",
      `<p class="muted" role="status">Research cancelled. Showing previous research (${htmlText(cacheLabel(prev.meta))}).</p>`,
    );
    return;
  }
  setAsyncState(body, ASYNC_ERROR, { headline: "Research cancelled", message: "No results were kept.", onRetry: retry });
}

export async function lookupTickerIntel(rawTicker, { refresh = false } = {}) {
  const ticker = normalizeLookupTicker(rawTicker);
  const body = document.getElementById("intelLookupBody");
  const input = document.getElementById("intelTickerInput");
  if (!ticker) {
    logEvent({ kind: "system", severity: "warn", message: "Intel lookup: invalid ticker" });
    if (input) {
      input.focus();
      input.select?.();
    }
    openLookupDialog();
    cancelLane(_lookupLane);
    if (body) {
      setAsyncState(body, ASYNC_ERROR, {
        headline: "Invalid ticker",
        message: "Use 1–10 letters/digits (e.g. AAPL, BRK.B).",
      });
    }
    return;
  }
  if (_lookupLane.active?.key === ticker && !refresh) {
    openLookupDialog();
    return;
  }
  if (input) input.value = ticker;
  openLookupDialog();
  if (body) {
    body.innerHTML = shellHtml(`Opening ${ticker} research workspace.`);
    body.setAttribute("data-async-state", ASYNC_LOADING);
  }
  const title = document.getElementById("intelLookupTitle");
  const sub = document.getElementById("intelLookupSub");
  if (title) title.textContent = `${ticker} intel`;
  if (sub) sub.textContent = "loading…";
  renderDataQuality([], "intelLookupQuality");
  const result = await runResearch(_lookupLane, {
    path: "/api/position-intel/lookup",
    params: { ticker },
    key: ticker,
    refresh,
    render: renderLookupPayload,
  });
  if (!result) return;
  const { out } = result;
  if (!out.ok) {
    const msg = out.user_message || out.error || "Request failed.";
    logEvent({ kind: "system", severity: "warn", message: `Intel lookup failed (${ticker}): ${msg}` });
    if (out.status === 401) {
      _lookupLane.last = null;
      setAsyncState(body, ASYNC_SIGNED_OUT, { message: "Sign in to look up ticker intel." });
      return;
    }
    if (sub) sub.textContent = "";
    setAsyncState(body, ASYNC_ERROR, {
      headline: `${ticker} unavailable`,
      message: msg,
      onRetry: () => void lookupTickerIntel(ticker, { refresh: true }),
    });
    return;
  }
  renderLookupPayload(out.data || {});
  recordLatency(body, result);
  syncResearchTickerRail(ticker, { sourceId: "intelTickerInput" });
}

export async function loadPositionIntel({ refresh = false } = {}) {
  const body = document.getElementById("intelBody");
  if (!body) return;
  if (_portfolioLane.active && !refresh) return;
  const btn = document.getElementById("intelRefreshBtn");
  if (btn) btn.disabled = true;
  body.innerHTML = shellHtml(
    refresh ? "Starting a fresh Intel compute." : "Research workspace is ready. Sections fill as verified results arrive.",
  );
  body.dataset.intelShell = "1";
  body.setAttribute("data-async-state", ASYNC_LOADING);
  const started = Date.now();
  const tick = window.setInterval(() => {
    const elapsed = Math.round((Date.now() - started) / 1000);
    const status = body.querySelector("[role='status']");
    if (!status) return;
    status.textContent =
      elapsed >= 8
        ? `Intel is still computing (${elapsed}s). The first payload can take tens of seconds.`
        : `Loading Intel (${elapsed}s)…`;
  }, 1000);
  const result = await runResearch(_portfolioLane, {
    path: "/api/position-intel",
    key: "portfolio",
    refresh,
    render: renderPayload,
  });
  window.clearInterval(tick);
  if (!result) return;
  if (btn) btn.disabled = false;
  const { out } = result;
  if (!out.ok) {
    const msg = out.user_message || out.error || "Request failed.";
    logEvent({ kind: "system", severity: "warn", message: `Position intel load failed: ${msg}` });
    if (out.status === 401) {
      _portfolioLane.last = null;
      setAsyncState(body, ASYNC_SIGNED_OUT, { message: "Sign in to load position intel." });
      stampIntelState({}, { error: "signed out" });
      return;
    }
    setAsyncState(body, ASYNC_ERROR, {
      headline: "Position intel unavailable",
      message: msg,
      onRetry: () => void loadPositionIntel({ refresh }),
    });
    stampIntelState({}, { error: msg });
    return;
  }
  renderPayload(out.data || {});
  recordLatency(body, result);
}

function handleCancel(laneName) {
  if (laneName === "lookup") {
    const run = cancelLane(_lookupLane);
    const body = document.getElementById("intelLookupBody");
    if (!run || !body) return;
    const lane = _lookupLane.last?.key === run.key ? _lookupLane : { last: null };
    showCancelled(lane, body, renderLookupPayload, () => void lookupTickerIntel(run.key, { refresh: true }));
    return;
  }
  const run = cancelLane(_portfolioLane);
  const body = document.getElementById("intelBody");
  if (!run || !body) return;
  const btn = document.getElementById("intelRefreshBtn");
  if (btn) btn.disabled = false;
  showCancelled(_portfolioLane, body, renderPayload, () => void loadPositionIntel({ refresh: true }));
}

function wireLookupControls() {
  const input = document.getElementById("intelTickerInput");
  const btn = document.getElementById("intelLookupBtn");
  const closeBtn = document.getElementById("intelLookupCloseBtn");
  const dlg = document.getElementById("intelLookupDialog");

  btn?.addEventListener("click", () => {
    void lookupTickerIntel(input?.value || "");
  });
  input?.addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      void lookupTickerIntel(input.value || "");
    }
  });
  closeBtn?.addEventListener("click", () => closeLookupDialog());
  dlg?.addEventListener("close", () => {
    cancelLane(_lookupLane);
  });
  dlg?.addEventListener("click", (e) => {
    // Click on the backdrop (dialog itself) closes — content sits in .modal-stack.
    if (e.target === dlg) closeLookupDialog();
  });

  // Delegate ticker clicks from both the main tables and the lookup modal.
  document.addEventListener("click", (e) => {
    const target = e.target;
    if (!(target instanceof Element)) return;
    const cancel = target.closest("[data-intel-cancel]");
    if (cancel) {
      e.preventDefault();
      handleCancel(cancel.getAttribute("data-intel-cancel"));
      return;
    }
    const hit = target.closest("[data-intel-ticker]");
    if (!hit) return;
    const ticker = hit.getAttribute("data-intel-ticker");
    if (!ticker) return;
    e.preventDefault();
    void lookupTickerIntel(ticker);
  });
}

export function initPositionIntelPanel() {
  document.getElementById("intelRefreshBtn")?.addEventListener("click", () => {
    void loadPositionIntel({ refresh: true });
  });
  wireLookupControls();
}

export async function primePositionIntelPanel() {
  // Server holds the 5-min cache; re-priming after first load is a cheap
  // cache hit, so always refetch on screen entry to keep the meta line honest.
  if (_portfolioLane.active) return;
  await loadPositionIntel({ refresh: false });
}
