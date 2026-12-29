/**
 * Scan diagnostics rendering — the headline meta line, blocker list, and
 * pipeline funnel shown under the scan results table.
 *
 * Extracted from app.js per the module decomposition policy in
 * docs/FRONTEND_DESIGN_SYSTEM.md ("Next Planned Splits"). DOM ids consumed:
 * #scanDiagnostics, #scanBlockers, #scanFunnel, #scanFunnelMark, #scanBlockersChip,
 * #scanBlockersChipCount, #scanDiagnosticsPanel.
 */

import { state } from "../modules/state.js";
import { safeText, safeNum, escapeHtml } from "../modules/format.js";
import { DIAG_LABELS } from "../modules/logger.js";
import { formatGateModeLabel, formatDataQualityReason } from "../modules/filterReasons.js";
import { setOperationsStatusStrip } from "../modules/operationsStatus.js";
import { syncScanSectionState } from "../modules/operationsPanelState.js";
import {
  averageSignalMetric,
  renderOperationsPanelSnapshot,
} from "../modules/operationsPanelSnapshot.js";
import { getExecutionScore, getReliabilityScore } from "../modules/signalScores.js";
import { applyFreshness, applyProvenance } from "../modules/freshness.js";
import { flattenDiagnosticValue } from "../modules/typedView.js";
import { renderPeadCanarySleeve } from "./peadCanary.js";
import { renderCanActStrips } from "../modules/canActStrip.js";
import { humanizeKey } from "../modules/humanize.js";
import { stageAFunnelCounts } from "../modules/stageAFunnel.js";

export function buildScanMeta(signals = [], count = null) {
  const total = count ?? signals.length;
  const high = signals.filter((s) => (s?.advisory?.confidence_bucket || "").toLowerCase() === "high").length;
  if (high > 0) return `Found ${total} signal(s). High-confidence: ${high}.`;
  return `Found ${total} signal(s).`;
}

/**
 * One-line scan integrity summary for the Operations banner.
 * @param {object} diag
 * @param {object[]} signals Kept signals (state.latestSignals)
 * @param {object[]} shortlist Full shortlist when available
 */
export function buildScanIntegrityLine(diag = {}, signals = [], shortlist = []) {
  const kept = Array.isArray(signals) ? signals.length : 0;
  const screened =
    safeNum(diag.watchlist_size, 0) ||
    (Array.isArray(shortlist) && shortlist.length ? shortlist.length : kept);
  const dq = safeText(diag.data_quality || "ok").toLowerCase();
  const regimeBlocked = safeNum(diag.scan_blocked, 0) > 0;
  const quality = formatGateModeLabel(diag.quality_gates_mode);
  const count = screened > 0 ? `${kept} kept of ${screened}` : `${kept} kept`;
  const regime = regimeBlocked ? "Regime is blocked." : "Regime is open.";
  const qualityPart = regimeBlocked
    ? " Quality gates were not evaluated."
    : quality
      ? ` Quality gates are ${quality}.`
      : "";
  const fallback = safeNum(diag.provider_fallback_count, 0) + safeNum(diag.used_fallback_data_count, 0);
  const fallbackPart = fallback > 0 ? ` ${fallback} names used a fallback quote.` : "";
  return `${count}. Data is ${dq}. ${regime}${qualityPart}${fallbackPart}`;
}

export function renderScanIntegrityBanner(diag = {}, signals = [], shortlist = []) {
  const el = document.getElementById("scanIntegrityBanner");
  if (!el) return;
  const line = buildScanIntegrityLine(diag, signals, shortlist);
  el.textContent = line;
  el.classList.remove("hidden");
  const dq = safeText(diag.data_quality || "").toLowerCase();
  el.dataset.integrity = dq === "ok" && !safeNum(diag.scan_blocked, 0) ? "good" : "warn";
}

/** Warn when the persisted last scan is older than 24 hours. */
export function renderStaleScanBanner(lastScanAt) {
  const el = document.getElementById("scanIntegrityBanner");
  if (!el) return;
  const iso = safeText(lastScanAt || "").trim();
  if (!iso) return;
  const ts = Date.parse(iso);
  if (!Number.isFinite(ts)) return;
  const ageHours = (Date.now() - ts) / (1000 * 60 * 60);
  if (ageHours < 24) return;
  const rounded = Math.round(ageHours);
  const label = rounded >= 48 ? `${Math.round(rounded / 24)}d` : `${rounded}h`;
  el.textContent = `Last scan was ${label} ago — run a fresh scan before staging or approving trades.`;
  el.classList.remove("hidden");
  el.dataset.integrity = "stale";
}

export function renderScanGateModesToolbar(diag = {}) {
  const el = document.getElementById("scanGateModesChip");
  if (!el) return;
  if (safeNum(diag.scan_blocked, 0) > 0) {
    el.textContent = "Active gates: scan blocked before quality/VCP evaluation";
    el.classList.remove("hidden");
    return;
  }
  const quality = formatGateModeLabel(diag.quality_gates_mode);
  const vcp = formatGateModeLabel(diag.scan_vcp_gate_mode);
  el.textContent = `Active gates: quality ${quality}, VCP ${vcp}`;
  el.classList.remove("hidden");
}

/**
 * Render scan delta strip from `/api/cockpit/deltas` payload.
 * @param {object|null} delta
 */
export function renderScanDeltaStrip(delta) {
  const el = document.getElementById("scanDeltaStrip");
  if (!el) return;
  if (!delta || typeof delta !== "object") {
    el.innerHTML = "";
    el.classList.add("hidden");
    return;
  }
  const newTickers = Array.isArray(delta.new_tickers) ? delta.new_tickers : [];
  const dropped = Array.isArray(delta.dropped_tickers) ? delta.dropped_tickers : [];
  const moves = Array.isArray(delta.rank_moves) ? delta.rank_moves : [];
  const bigMoves = moves.filter((m) => Math.abs(safeNum(m?.delta, 0)) >= 10).slice(0, 5);
  if (!newTickers.length && !dropped.length && !bigMoves.length) {
    el.innerHTML = `<div class="scan-delta-strip-inner"><span class="scan-delta-label">vs prev scan</span><span class="muted">No material changes.</span></div>`;
    el.classList.remove("hidden");
    return;
  }
  const chips = [];
  if (newTickers.length) {
    chips.push(`<span class="delta-chip delta-new">+${newTickers.length} new (${escapeHtml(newTickers.slice(0, 4).join(", "))})</span>`);
  }
  if (dropped.length) {
    chips.push(`<span class="delta-chip delta-dropped">−${dropped.length} dropped (${escapeHtml(dropped.slice(0, 4).join(", "))})</span>`);
  }
  bigMoves.forEach((m) => {
    const t = escapeHtml(safeText(m.ticker || "?"));
    const d = safeNum(m.delta, 0);
    const sign = d >= 0 ? "+" : "";
    chips.push(`<span class="delta-chip delta-move">${t} rank ${sign}${d.toFixed(1)}</span>`);
  });
  el.innerHTML = `<div class="scan-delta-strip-inner"><span class="scan-delta-label">vs prev scan</span>${chips.join("")}</div>`;
  el.classList.remove("hidden");
}

export function diagnosticsHeadline(diagOrSummary = null) {
  if (!diagOrSummary || typeof diagOrSummary !== "object") return "";
  const headline = safeText(diagOrSummary.headline || "").trim();
  if (headline && headline !== "—") return headline;
  const coverage = safeText(diagOrSummary.coverage_note || "").trim();
  if (coverage) return coverage;
  const dq = safeText(diagOrSummary.data_quality || "").trim().toLowerCase();
  if (dq && dq !== "ok") {
    const rs = Array.isArray(diagOrSummary.data_quality_reasons)
      ? diagOrSummary.data_quality_reasons
      : [];
    const rtxt = rs.slice(0, 2).map((x) => formatDataQualityReason(x)).filter(Boolean).join("; ");
    return rtxt ? `Data quality: ${dq} — ${rtxt}.` : `Data quality: ${dq}.`;
  }
  if (safeNum(diagOrSummary.scan_blocked, 0) > 0) {
    const reason = safeText(diagOrSummary.scan_blocked_reason || "").trim();
    if (reason === "bear_regime_spy_below_200sma") {
      const spyPx = diagOrSummary.spy_price;
      const spySma = diagOrSummary.spy_sma_200;
      if (spyPx != null && spySma != null) {
        return `Scan blocked by regime gate: SPY $${spyPx} below 200 SMA $${spySma}.`;
      }
      return "Scan blocked by regime gate: SPY is below 200 SMA.";
    }
    if (reason === "regime_check_failed_data_unavailable") {
      return "Scan blocked: SPY regime data unavailable (not a confirmed bear market). Check market data auth.";
    }
    return "Scan blocked by active risk gates.";
  }
  return "";
}

const SIGNAL_EDGE_SHADOW_BLOCKER_KEYS = new Set([
  "rank_filter_would_drop_composite",
  "rank_filter_would_drop_rank_v2",
  "rank_filter_would_drop_signal",
  "rank_filter_would_drop_any",
  "stage2_shadow_would_filter",
  "entry_shadow_would_filter_sma50_low",
  "entry_shadow_would_filter_sma50_high",
  "entry_shadow_would_filter_breakout_buffer",
  "entry_shadow_would_filter_any",
]);

const DIAGNOSTIC_FLAG_KEYS = new Set([
  "regime_fail_closed_mode",
  "scan_allow_bear_regime",
  "regime_bullish",
  "regime_data_unavailable",
]);

/** Keys that represent real filter drop-offs (not timing, prices, or provider counts). */
const DROP_OFF_KEY_RE =
  /(^stage2_fail$|^vcp_fail$|not_confirmed|not_winning|no_sector|too_few|df_empty|exceptions|timeouts|_filtered$|_pruned$|insufficient|no_price|stale)/i;
const DROP_OFF_EXCLUDE_RE =
  /(_ms$|^spy_|provider_|advisory_|watchlist|shadow|mode$|would_|headline|scan_id|scan_blocked)/i;

function isDropOffDiagnosticKey(key) {
  const k = safeText(key || "");
  if (!k || SIGNAL_EDGE_SHADOW_BLOCKER_KEYS.has(k) || DIAGNOSTIC_FLAG_KEYS.has(k)) return false;
  if (DROP_OFF_EXCLUDE_RE.test(k)) return false;
  if (DIAG_LABELS[k] && DROP_OFF_KEY_RE.test(k)) return true;
  return DROP_OFF_KEY_RE.test(k);
}

export function buildDiagnosticsSummary(diag = {}) {
  const blockers = Object.entries(diag)
    .filter(([k, v]) => safeNum(v, 0) > 0 && isDropOffDiagnosticKey(k))
    .map(([k, v]) => ({
      key: k,
      label: DIAG_LABELS[k] || k.replaceAll("_", " "),
      value: safeNum(v, 0),
      severity: ["exceptions", "df_empty", "stage_b_exceptions", "stage_a_timeouts"].includes(k)
        ? "error"
        : "warn",
    }))
    .sort((a, b) => b.value - a.value)
    .slice(0, 5);

  // Watchlist size comes only from diagnostics. A missing or zero size is
  // unreported — do not substitute 1500.
  const watchRaw = safeNum(diag.watchlist_size, 0);
  const watchReported = watchRaw > 0;
  const watch = watchReported ? watchRaw : 0;
  const finalSignals = state.latestSignals.length;
  const funnel = buildFunnelStages(diag, watch, finalSignals);
  funnel.watchlistReported = watchReported;
  if (!watchReported && Array.isArray(funnel.stages) && funnel.stages[0]) {
    funnel.stages[0].unreported = true;
    funnel.stages[0].tooltip = safeNum(diag.scan_blocked, 0) > 0
      ? "Scan blocked before the universe was screened."
      : "Universe size was not reported.";
  }

  return { blockers, funnel };
}

/**
 * Dev-mode integrity check for the scan funnel. The hero "Open signals" KPI
 * and the candidate table both render off `state.latestSignals`; the funnel
 * counts are computed from `diagnostics`. They must reconcile at the bottom.
 *
 * If they don't, surface a single grouped console.warn instead of failing
 * silently — this is exactly the kind of contradiction the cleanup pass is
 * trying to eliminate.
 */
export function assertScanDeltasReconcile(diag, funnel, signals) {
  if (!funnel || !Array.isArray(funnel.stages)) return;
  const last = funnel.stages[funnel.stages.length - 1];
  if (!last) return;
  const rendered = Array.isArray(signals) ? signals.length : 0;
  // Only assert the *final* stage matches the rendered candidate count;
  // intermediate stages can legitimately drift due to multi-source counting.
  if (Number.isFinite(last.value) && last.value !== rendered) {
    if (typeof console !== "undefined" && console.groupCollapsed) {
      console.groupCollapsed(
        "[scan reconcile] funnel terminal stage does not match rendered signals",
      );
      console.warn(
        `funnel "${last.key || last.label}" reports ${last.value} but ${rendered} rows were rendered.`,
      );
      console.warn("diagnostics:", diag);
      console.warn("funnel:", funnel);
      console.groupEnd();
    }
  }
}

const DIAGNOSTIC_DETAIL_SKIP_KEYS = new Set([
  "data_quality",
  "data_quality_reasons",
  "rank_filter_shadow",
  "signal_edge_shadow_mode",
  "entry_timing_shadow_mode",
  "prob_rank_mode",
  "prob_rank_scored",
  "prob_rank_unscored",
  "prob_rank_would_keep",
  "prob_rank_would_drop",
  "prob_rank_top_n",
  "prob_rank_skipped",
  "prob_rank_dropped",
  "prob_rank_shadow_evidence",
  ...SIGNAL_EDGE_SHADOW_BLOCKER_KEYS,
]);

function dataQualityChipClass(value) {
  const dq = safeText(value || "").trim().toLowerCase();
  if (["ok", "fresh", "healthy", "good"].includes(dq)) return "good";
  if (["stale", "conflict", "blocked", "failed", "fail"].includes(dq)) return "bad";
  if (["degraded", "partial", "unknown", "warning", "warn"].includes(dq)) return "warn";
  return "neutral";
}

function setScanStatusStrip(stateName, title, detail) {
  setOperationsStatusStrip("scanStatusStrip", stateName, title, detail);
  syncScanSectionState(stateName);
}

function formatDiagnosticValue(value) {
  return flattenDiagnosticValue(value);
}

function diagnosticChipClass(key, value) {
  const normalizedKey = safeText(key || "").toLowerCase();
  const normalizedValue = safeText(value || "").toLowerCase();
  const count = safeNum(value, 0);
  if (normalizedKey === "data_quality") return dataQualityChipClass(value);
  if (normalizedKey === "scan_blocked" && count > 0) return "bad";
  if (["exceptions", "df_empty", "stage_b_exceptions"].includes(normalizedKey) && count > 0) {
    return "bad";
  }
  if (
    count > 0 &&
    (normalizedKey.includes("stale") ||
      normalizedKey.includes("no_price") ||
      normalizedKey.includes("insufficient") ||
      normalizedKey.includes("timeout") ||
      normalizedKey.includes("fallback") ||
      normalizedKey.includes("filtered"))
  ) {
    return normalizedKey.includes("stale") ? "bad" : "warn";
  }
  if (["stale", "conflict", "blocked", "fail", "failed"].some((token) => normalizedValue.includes(token))) {
    return "bad";
  }
  if (["degraded", "warning", "warn", "partial"].some((token) => normalizedValue.includes(token))) {
    return "warn";
  }
  return count > 0 ? "neutral" : "neutral";
}

function appendDiagnosticChip(chipWrap, label, value, className) {
  const chip = document.createElement("span");
  chip.className = `calibration-ledger-pill scan-health-pill chip ${className || "neutral"}`;
  chip.textContent = `${label}: ${formatDiagnosticValue(value)}`;
  chipWrap.appendChild(chip);
}

function renderScanFunnelSummaryStrip(diag = {}, summary = {}) {
  const el = document.getElementById("scanFunnelSummaryStrip");
  if (!el) return;
  const watch = safeNum(summary?.funnel?.watchlist, 0);
  const finalCount = Array.isArray(state.latestSignals) ? state.latestSignals.length : 0;
  const dq = safeText(diag.data_quality || "ok").trim() || "ok";
  const top = Array.isArray(summary.blockers) && summary.blockers.length ? summary.blockers[0] : null;
  const parts = [];
  if (watch > 0) parts.push(`${watch} → ${finalCount} kept`);
  else if (finalCount > 0 || safeNum(diag.scan_blocked, 0) > 0) parts.push(`${finalCount} kept`);
  else {
    el.textContent = "Run a scan to see the funnel";
    return;
  }
  parts.push(`Data ${dq}`);
  if (top) parts.push(`Top drop: ${top.label} (${top.value})`);
  else parts.push("No major drop-offs");
  el.textContent = parts.join(" · ");
}

export function buildFunnelStages(diag, watchlistOverride, finalCount) {
  const scanBlocked = safeNum(diag.scan_blocked, 0) > 0;
  const watchRaw = safeNum(diag.watchlist_size, 0);
  if (scanBlocked && watchRaw <= 0) {
    const reason = safeText(diag.scan_blocked_reason || "").trim();
    const spyPx = diag.spy_price;
    const spySma = diag.spy_sma_200;
    let tooltip = "Scan stopped before the watchlist was evaluated.";
    if (reason === "bear_regime_spy_below_200sma" && spyPx != null && spySma != null) {
      tooltip = `Regime gate: SPY $${spyPx} vs 200 SMA $${spySma}.`;
    } else if (reason === "regime_check_failed_data_unavailable") {
      tooltip =
        "SPY regime data was unavailable (insufficient history or auth failure). This is not a confirmed bear-market signal.";
    } else if (reason) {
      tooltip = `Scan blocked: ${reason.replaceAll("_", " ")}.`;
    }
    return {
      watchlist: 0,
      stage2_pass: 0,
      vcp_pass: 0,
      final: finalCount,
      stages: [
        {
          key: "regime_gate",
          label: "Regime gate",
          value: 0,
          filtered: 1,
          tooltip,
        },
        {
          key: "final",
          label: "Final signals",
          value: finalCount,
          filtered: 0,
          tooltip: "No tickers were screened because the regime gate blocked the scan.",
        },
      ],
    };
  }

  const stage2Fail = safeNum(diag.stage2_fail, 0);
  const vcpFail = safeNum(diag.vcp_fail, 0);
  const noSectorEtf = safeNum(diag.no_sector_etf, 0);
  const sectorNotWinning = safeNum(diag.sector_not_winning, 0);
  const breakoutNotConfirmed = safeNum(diag.breakout_not_confirmed, 0);

  const stageACandidatesRaw = safeNum(diag.stage_a_candidates, 0);
  const stageAShortlistedRaw = safeNum(diag.stage_a_shortlisted, 0);
  const stageAPruned = safeNum(diag.stage_a_pruned, 0);

  const primaryProviderFiltered = safeNum(diag.primary_provider_filtered, 0);
  const stageBExceptions = safeNum(diag.stage_b_exceptions, 0);
  const stageBTimeouts = safeNum(diag.stage_b_timeouts, 0);
  const selfStudyFiltered = safeNum(diag.self_study_filtered, 0);
  const selfStudyWouldFilter = safeNum(diag.self_study_would_filter, 0);
  const selfStudyWouldFilterCached = safeNum(diag.self_study_would_filter_cached, 0);
  const qualityGatesFiltered = safeNum(diag.quality_gates_filtered, 0);

  const vcpWouldFilter = safeNum(diag.stage_a_vcp_would_filter, 0);
  const sectorWouldFilter =
    safeNum(diag.stage_a_sector_would_filter, 0) +
    safeNum(diag.stage_a_no_sector_would_filter, 0);
  const signalEdgeShadowMode = safeText(diag.signal_edge_shadow_mode || "").toLowerCase() || null;
  const stage2ShadowWouldFilter = safeNum(diag.stage2_shadow_would_filter, 0);
  const rankFilterWouldDropAny = safeNum(diag.rank_filter_would_drop_any, 0);

  const vcpGateMode = safeText(diag.scan_vcp_gate_mode || "").toLowerCase() || null;
  const sectorGateMode = safeText(diag.scan_sector_gate_mode || "").toLowerCase() || null;
  const primaryProviderMode =
    safeText(diag.scan_primary_provider_mode || "").toLowerCase() || null;
  const qualityGatesMode = safeText(diag.quality_gates_mode || "").toLowerCase() || null;
  const selfStudyMode = safeText(diag.self_study_mode || "").toLowerCase() || null;

  const nWatchlist = watchlistOverride;
  const coverageCounts = stageAFunnelCounts({ ...diag, watchlist_size: nWatchlist });
  const nEvaluated = coverageCounts.evaluated;
  const nUnresolved = coverageCounts.unresolved;
  const nStage2 = coverageCounts.stage2Pass;
  const nVcp = Math.max(0, nStage2 - vcpFail);
  const sectorFiltered = noSectorEtf + sectorNotWinning;
  const nSector = Math.max(0, nVcp - sectorFiltered);
  const nBreakout = Math.max(
    0,
    nSector - breakoutNotConfirmed - safeNum(diag.stage_a_task_exceptions, 0),
  );
  // ``stage_a_candidates`` is the authoritative pass count when present.
  const nStageA = stageACandidatesRaw > 0 ? stageACandidatesRaw : nBreakout;
  const nAfterProvider = Math.max(0, nStageA - primaryProviderFiltered);
  const nShortlist =
    stageAShortlistedRaw > 0
      ? stageAShortlistedRaw
      : Math.max(0, nAfterProvider - stageAPruned);
  const qualityFilteredTotal =
    stageBExceptions + stageBTimeouts + selfStudyFiltered + qualityGatesFiltered;
  const nQuality = Math.max(0, nShortlist - qualityFilteredTotal);
  const topNTrimmed = Math.max(0, nQuality - finalCount);

  const watchlistSource = safeText(diag.watchlist_source || "").toLowerCase();
  const watchlistSourceLabel =
    watchlistSource === "explicit_tickers_override"
      ? "custom ticker override"
      : watchlistSource === "sp1500_focused"
        ? "SP1500 focused (smaller sample)"
        : watchlistSource === "sp1500_default"
          ? "S&P 1500 (full universe)"
          : watchlistSource === "universe_sp500"
            ? "S&P 500"
            : watchlistSource === "universe_nasdaq100"
              ? "Nasdaq-100"
              : watchlistSource === "universe_sector_etfs"
                ? "sector ETFs"
                : watchlistSource.startsWith("universe_")
                  ? watchlistSource.replace("universe_", "").replaceAll("_", " ")
                  : "default universe";
  const watchlistTooltip =
    `Total tickers scanned: ${nWatchlist}. Source: ${watchlistSourceLabel}. ` +
    "Choose a universe in Scan studio (S&P 1500, S&P 500, Nasdaq-100, sector ETFs, or custom tickers).";

  const stages = [
    {
      key: "watchlist",
      label: "Watchlist",
      value: nWatchlist,
      filtered: 0,
      tooltip: watchlistTooltip,
    },
    {
      key: "evaluated",
      label: "Evaluated",
      value: nEvaluated,
      filtered: nUnresolved,
      tooltip:
        "Names that received a Stage A decision. Timeouts are not counted as uptrend passes.",
    },
    {
      key: "stage2",
      label: "Uptrend check",
      value: nStage2,
      filtered: stage2Fail,
      shadow_filtered: signalEdgeShadowMode === "shadow" ? stage2ShadowWouldFilter : 0,
      mode: stage2ShadowWouldFilter > 0 ? signalEdgeShadowMode : null,
      tooltip:
        "Symbols in a confirmed uptrend (above the long-term average with healthy trend structure). Counted only among names Stage A actually finished. Shadow mode shows how many would fail tighter Stage 2 thresholds.",
    },
    {
      key: "vcp",
      label: "Volatility pattern",
      value: nVcp,
      filtered: vcpFail,
      shadow_filtered: vcpWouldFilter,
      mode: vcpGateMode,
      tooltip:
        "Symbols showing a volatility contraction pattern with supportive volume. In observe-only mode the filter watches but does not remove candidates; the “would filter” count shows how many it would have removed.",
    },
    {
      key: "sector",
      label: "Sector OK",
      value: nSector,
      filtered: sectorFiltered,
      shadow_filtered: sectorWouldFilter,
      mode: sectorGateMode,
      tooltip:
        "Symbols in a leading sector. Removed when sector data is missing or the sector is underperforming.",
    },
    {
      key: "stage_a",
      label: "Quick filter",
      value: nStageA,
      filtered: Math.max(0, nSector - nStageA),
      shadow_filtered: selfStudyMode === "shadow" ? selfStudyWouldFilterCached : 0,
      mode: selfStudyWouldFilterCached > 0 ? selfStudyMode : null,
      tooltip:
        "Final count after breakout confirmation and timing gates — candidates ready for deeper analysis.",
    },
    {
      key: "shortlist",
      label: "Shortlist",
      value: nShortlist,
      filtered: Math.max(0, nStageA - nShortlist),
      mode: primaryProviderMode,
      tooltip:
        "Highest-scoring candidates selected for deep analysis (financial checks, earnings drift, probability scores, sentiment). Lower-ranked picks are trimmed by the shortlist cap.",
    },
    {
      key: "quality",
      label: "Quality filters",
      value: nQuality,
      filtered: qualityFilteredTotal,
      mode: qualityGatesMode,
      shadow_filtered: selfStudyMode === "shadow" ? selfStudyWouldFilter : 0,
      tooltip:
        "Survivors after deep-analysis exceptions, timeouts, minimum conviction, and quality filters (financial red flags, weak breakout volume, etc.). Self-study shadow counts would-filter only.",
    },
    {
      key: "final",
      label: "Final signals",
      value: finalCount,
      filtered: topNTrimmed,
      tooltip:
        "Tradeable signals after the rank limit. If much smaller than after quality filters, the rank limit is trimming results.",
    },
  ];

  if (signalEdgeShadowMode === "shadow" && rankFilterWouldDropAny > 0) {
    stages.push({
      key: "rank_filter_shadow",
      label: "After rank-filter shadow",
      value: Math.max(0, finalCount - rankFilterWouldDropAny),
      filtered: rankFilterWouldDropAny,
      shadow_filtered: rankFilterWouldDropAny,
      mode: "shadow",
      tooltip:
        "Post-scan shadow rank filter (composite p50, rank v2 p70, signal p70). Would drop signals below batch quantile thresholds. Does not remove live signals.",
    });
  }

  return {
    watchlist: nWatchlist,
    stage2_pass: nStage2,
    vcp_pass: nVcp,
    final: finalCount,
    stages,
    vcp_gate_mode: vcpGateMode,
    sector_gate_mode: sectorGateMode,
    primary_provider_mode: primaryProviderMode,
    quality_gates_mode: qualityGatesMode,
  };
}

/**
 * Render the diagnostics chips, blocker list, and funnel.
 * `deps`: { updateHeroInfographic, getDisplayMode } injected by app.js
 * (same DI pattern as the other panels/*.js modules).
 */
function formatDataQualityChipValue(dq, reasons) {
  const rs = Array.isArray(reasons) ? reasons : [];
  if (!rs.length) return dq;
  const hint = formatDataQualityReason(rs[0]);
  return hint && hint !== dq.toLowerCase() ? `${dq} · ${hint}` : dq;
}

function renderScanFunnelMark(summary) {
  const el = document.getElementById("scanFunnelMark");
  if (!el) return;
  const watch = safeNum(summary?.funnel?.watchlist, 0);
  const watchReported = summary?.funnel?.watchlistReported !== false && watch > 0;
  const finalCount = Array.isArray(state.latestSignals) ? state.latestSignals.length : 0;
  const top = Array.isArray(summary?.blockers) && summary.blockers.length ? summary.blockers[0] : null;
  if (!watchReported && finalCount <= 0) {
    const diag = state.lastScanDiagnostics || {};
    const blocked =
      safeNum(summary?.scan_blocked, 0) > 0 ||
      summary?.scan_outcome === "blocked" ||
      safeNum(diag.scan_blocked, 0) > 0;
    const caption = blocked
      ? "Scan blocked before the universe was screened."
      : "Universe size was not reported.";
    el.hidden = false;
    el.setAttribute("role", "img");
    el.setAttribute("aria-label", caption);
    el.innerHTML = `<p class="scan-funnel-mark-caption">— ${caption}</p>`;
    return;
  }
  const keptPct =
    watchReported && finalCount > 0
      ? Math.max(3, Math.min(100, Math.round((finalCount / watch) * 100)))
      : 0;
  const dropLabel = top
    ? `${humanizeKey(top.key)} (${top.value})`
    : "no major drop-off";
  const caption = watchReported
    ? `${finalCount} kept of ${watch} · ${dropLabel}`
    : `${finalCount} signals. Universe size was not reported.`;
  el.hidden = false;
  el.setAttribute("role", "img");
  el.setAttribute("aria-label", caption);
  const keyTitle = top?.key ? ` title="${escapeHtml(top.key)}"` : "";
  const track =
    keptPct > 0
      ? `<div class="scan-funnel-mark-track" aria-hidden="true"><span class="scan-funnel-mark-kept" style="width:${keptPct}%"></span></div>`
      : "";
  el.innerHTML = `${track}<p class="scan-funnel-mark-caption"${keyTitle}>${escapeHtml(caption)}</p>`;
}

export function renderDiagnostics(diag = {}, deps = {}) {
  const { updateHeroInfographic, getDisplayMode, onFunnelStageClick, activeFunnelStage } = deps;
  state.lastScanDiagnostics = diag && typeof diag === "object" ? diag : null;
  const chipWrap = document.getElementById("scanDiagnostics");
  const blockersEl = document.getElementById("scanBlockers");
  const funnelEl = document.getElementById("scanFunnel");
  chipWrap.innerHTML = "";
  blockersEl.innerHTML = "";
  funnelEl.innerHTML = "";

  const dq = safeText(diag.data_quality || "").trim();
  if (dq) {
    const rs = Array.isArray(diag.data_quality_reasons) ? diag.data_quality_reasons : [];
    appendDiagnosticChip(
      chipWrap,
      "Data quality",
      formatDataQualityChipValue(dq, rs),
      dataQualityChipClass(dq),
    );
  }
  if (safeNum(diag.scan_partial, 0) > 0) {
    const unresolved = safeNum(diag.stage_a_timeouts, 0) + safeNum(diag.stage_a_task_exceptions, 0);
    appendDiagnosticChip(
      chipWrap,
      "Coverage",
      unresolved > 0 ? `partial (${unresolved} unfinished)` : "research partial",
      "warn",
    );
  }
  if (diag.spy_price != null && diag.spy_sma_200 != null) {
    appendDiagnosticChip(
      chipWrap,
      "SPY vs 200 SMA",
      `${formatDiagnosticValue(diag.spy_price)} / ${formatDiagnosticValue(diag.spy_sma_200)}`,
      safeNum(diag.regime_bullish, 0) > 0 || diag.regime_bullish === true ? "good" : "warn",
    );
  } else if (safeNum(diag.regime_data_unavailable, 0) > 0) {
    appendDiagnosticChip(chipWrap, "SPY regime data", "unavailable", "bad");
  }

  const shadowMode = safeText(diag.signal_edge_shadow_mode || "").toLowerCase();
  if (shadowMode === "shadow") {
    appendDiagnosticChip(
      chipWrap,
      "Rank-filter shadow",
      safeNum(diag.rank_filter_would_drop_any, 0),
      "warn",
    );
    appendDiagnosticChip(
      chipWrap,
      "Stage 2 shadow",
      safeNum(diag.stage2_shadow_would_filter, 0),
      "warn",
    );
  }
  const probRankMode = safeText(diag.prob_rank_mode || "").toLowerCase();
  if (probRankMode === "shadow" || probRankMode === "live") {
    const scored = safeNum(diag.prob_rank_scored, 0);
    const wouldDrop = safeNum(diag.prob_rank_would_drop, 0);
    const wouldKeep = safeNum(diag.prob_rank_would_keep, 0);
    const topN = safeNum(diag.prob_rank_top_n, 0);
    const ev = diag.prob_rank_shadow_evidence && typeof diag.prob_rank_shadow_evidence === "object"
      ? diag.prob_rank_shadow_evidence
      : null;
    const jaccard = ev && ev.jaccard != null && Number.isFinite(Number(ev.jaccard))
      ? Number(ev.jaccard)
      : null;
    const overlap = ev && ev.overlap_n != null ? safeNum(ev.overlap_n, 0) : null;
    const jPart = jaccard != null
      ? ` | vs rank-v2 J=${jaccard.toFixed(2)} overlap ${overlap ?? "—"}`
      : "";
    appendDiagnosticChip(
      chipWrap,
      "Prob-rank",
      `${probRankMode}: scored ${scored} | keep ${wouldKeep}/${Math.max(wouldKeep + wouldDrop, scored)} (top ${topN || "—"})${jPart}`,
      probRankMode === "live" ? "warn" : "info",
    );
    const ledgerN = ev ? safeNum(ev.ledger_n_scans, 0) : 0;
    const ledgerMean = ev && ev.ledger_mean_jaccard != null && Number.isFinite(Number(ev.ledger_mean_jaccard))
      ? Number(ev.ledger_mean_jaccard)
      : null;
    if (ledgerN > 0 && ledgerMean != null) {
      appendDiagnosticChip(
        chipWrap,
        "Shadow evidence",
        `${ledgerN} scan(s) · mean J=${ledgerMean.toFixed(2)} (log only)`,
        "info",
      );
    }
  }

  const entryShadowMode = safeText(diag.entry_timing_shadow_mode || "").toLowerCase();
  const preflight = state.entryTimingScanPreflight;
  if (preflight?.needs_dashboard_restart) {
    appendDiagnosticChip(
      chipWrap,
      "Entry experiment env",
      "restart dashboard to load .env",
      "error",
    );
  } else if (preflight?.stale_last_scan) {
    appendDiagnosticChip(
      chipWrap,
      "Entry experiment env",
      "loaded — Run Scan to refresh counters",
      "info",
    );
  } else if (preflight?.experiment_recommended && !preflight?.experiment_env_ready) {
    const missing = (preflight.missing_env || []).slice(0, 2).join("; ");
    appendDiagnosticChip(
      chipWrap,
      "Entry experiment env",
      missing || "not configured — restart server after .env update",
      "error",
    );
  } else if (entryShadowMode === "shadow") {
    const profile = safeText(diag.entry_timing_shadow_profile || "default");
    const stage2Eval = safeNum(diag.entry_shadow_stage2_evaluated, 0);
    const stage2Drop = safeNum(diag.entry_shadow_stage2_would_filter_any, 0);
    const stage2Part =
      stage2Eval > 0 ? ` | stage2 ${stage2Drop}/${stage2Eval}` : "";
    appendDiagnosticChip(
      chipWrap,
      "Entry-timing shadow",
      `${safeNum(diag.entry_shadow_would_filter_any, 0)} stageA (${profile})${stage2Part}`,
      "warn",
    );
  } else if (preflight?.experiment_recommended && preflight?.experiment_env_ready) {
    appendDiagnosticChip(
      chipWrap,
      "Entry-timing shadow",
      "env ready — run scan to populate counters",
      "info",
    );
  }

  const summary = buildDiagnosticsSummary(diag);
  const dqState = dataQualityChipClass(dq || "ok");
  const finalCount = Array.isArray(state.latestSignals) ? state.latestSignals.length : 0;
  const screened = safeNum(diag.watchlist_size, 0) || safeNum(summary.funnel.watchlist, 0);
  const blockerCount = summary.blockers.length;
  const scanBlocked = safeNum(diag.scan_blocked, 0) > 0;
  const stateName =
    dqState === "bad" || scanBlocked
      ? "error"
      : dqState === "warn" || blockerCount > 0
        ? "partial"
        : finalCount > 0
          ? "success"
          : "empty";
  const title =
    stateName === "error"
      ? "Scan blocked or data unavailable."
      : finalCount > 0
        ? `${finalCount} candidate${finalCount === 1 ? "" : "s"} ready.`
        : "No qualified candidates.";
  const detailParts = [
    `Data ${dq || "ok"}`,
    screened > 0 ? `${finalCount} kept / ${screened} screened` : `${finalCount} kept`,
    blockerCount > 0 ? `${blockerCount} drop-off group${blockerCount === 1 ? "" : "s"}` : "no major drop-offs",
  ];
  setScanStatusStrip(stateName, title, detailParts.join(" · "));
  const signals = Array.isArray(state.latestSignals) ? state.latestSignals : [];
  const avgReliability = averageSignalMetric(signals, (sig) => getReliabilityScore(sig));
  const avgExecution = averageSignalMetric(signals, (sig) => getExecutionScore(sig));
  const dqTone =
    dqState === "bad" || scanBlocked
      ? "bad"
      : dqState === "warn" || blockerCount > 0
        ? "warn"
        : finalCount > 0
          ? "success"
          : "neutral";
  renderOperationsPanelSnapshot("scanSnapshot", "scanSection", stateName, {
    hint: buildScanIntegrityLine(diag, signals, state.latestShortlistSignals || []),
    kpis: [
      {
        label: "CANDIDATES",
        sub: "kept signals",
        value: finalCount,
        tone: finalCount > 0 ? "success" : stateName === "empty" ? "neutral" : dqTone,
      },
      {
        label: "DROP-OFFS",
        sub: "filter groups",
        value: blockerCount,
        tone: blockerCount > 0 ? "warn" : "success",
      },
      {
        label: "DATA",
        sub: "pipeline quality",
        value: dq || "ok",
        tone: dqTone,
      },
    ],
    meters: {
      reliability: avgReliability,
      execution: avgExecution,
    },
    lines: [title, detailParts.join(" · ")],
  });
  const headerChip = document.getElementById("scanBlockersChip");
  const headerChipCount = document.getElementById("scanBlockersChipCount");
  if (headerChip && !headerChip.dataset.wired) {
    headerChip.dataset.wired = "1";
    headerChip.addEventListener("click", () => {
      const panel = document.getElementById("scanDiagnosticsPanel");
      if (!panel) return;
      panel.open = true;
      headerChip.setAttribute("aria-expanded", "true");
      panel.scrollIntoView({ behavior: "smooth", block: "nearest" });
    });
  }
  renderScanFunnelSummaryStrip(diag, summary);
  renderScanFunnelMark(summary);

  if (!summary.blockers.length) {
    const empty = document.createElement("li");
    empty.className = "empty";
    empty.textContent = "No major drop-offs detected.";
    blockersEl.appendChild(empty);
    if (headerChip) headerChip.classList.add("hidden");
    if (headerChipCount) headerChipCount.textContent = "0";
  } else {
    summary.blockers.forEach((b) => {
      const li = document.createElement("li");
      li.className = "scan-dropoff-pill";
      li.innerHTML = `<span class="scan-dropoff-label">${escapeHtml(b.label)}</span><strong class="mono-nums">${escapeHtml(b.value)}</strong>`;
      blockersEl.appendChild(li);
    });
    if (headerChip) headerChip.classList.remove("hidden");
    if (headerChipCount) headerChipCount.textContent = String(summary.blockers.length);
  }

  const stages = Array.isArray(summary.funnel.stages) ? summary.funnel.stages : [];
  const funnelVals = stages.map((s) => safeNum(s.value, 0));
  const funnelMax = Math.max(1, ...funnelVals);

  stages.forEach((stage, i) => {
    const unreported = stage.unreported === true;
    const n = safeNum(stage.value, 0);
    const pct = unreported ? 0 : Math.round((n / funnelMax) * 100);
    const filtered = safeNum(stage.filtered, 0);
    const shadowFiltered = safeNum(stage.shadow_filtered, 0);
    const mode = safeText(stage.mode || "").toLowerCase();
    const tooltip = safeText(stage.tooltip || "");
    const stageKey = safeText(stage.key || "");
    const showShadowBadge =
      shadowFiltered > 0 && (mode === "shadow" || mode === "soft" || mode === "off" || !mode);
    const node = document.createElement("button");
    node.type = "button";
    node.className = "scan-funnel-row funnel-node";
    node.setAttribute("role", "listitem");
    if (mode) node.dataset.gateMode = mode;
    if (stageKey) node.dataset.funnelStage = stageKey;
    if (activeFunnelStage && stageKey === activeFunnelStage) {
      node.classList.add("funnel-node--active", "scan-funnel-row--active");
    }
    if (tooltip) node.title = `${tooltip} Click to filter near-miss rows.`;
    else node.title = "Click to filter near-miss rows by this funnel stage.";
    const droppedLine =
      i === 0 || filtered <= 0
        ? ""
        : `<div class="scan-funnel-row-foot">Dropped ${filtered} at this step</div>`;
    const shadowCompare =
      showShadowBadge && shadowFiltered > 0
        ? `<div class="funnel-shadow-compare" aria-hidden="true">
            <span class="funnel-shadow-live">Live ${n}</span>
            <span class="funnel-shadow-would">Would &minus;${shadowFiltered}</span>
          </div>`
        : "";
    const shadowBadge = showShadowBadge
      ? `<span class="funnel-shadow-badge" title="${escapeHtml(
          `Gate is in ${mode || "shadow"} mode. Would have filtered ${shadowFiltered} more in hard mode.`,
        )}">${escapeHtml(mode || "shadow")} · would-filter ${shadowFiltered}</span>`
      : "";
    node.innerHTML = `
      <div class="scan-funnel-row-head">
        <span class="label">${escapeHtml(stage.label || stage.key || "")}</span>
        <span class="value mono-nums">${unreported ? "— · universe size was not reported" : `${n} pass · ${pct}%`}</span>
      </div>
      <div class="scan-funnel-bar-track funnel-bar-track" aria-hidden="true">
        <div class="scan-funnel-bar-fill funnel-bar-fill" style="width:${pct}%"></div>
      </div>
      ${droppedLine}
      ${shadowCompare}
      ${shadowBadge}
    `;
    if (typeof onFunnelStageClick === "function" && stageKey) {
      node.addEventListener("click", () => onFunnelStageClick(stageKey));
    }
    funnelEl.appendChild(node);
  });

  state.lastWatchlistSize = summary.funnel.watchlistReported === false ? null : summary.funnel.watchlist;
  // lastScanAt comes from the scan payload (finished_at / last_scan.at).
  // Do not stamp page-fetch time when that field is missing.
  applyFreshness(document.getElementById("scanFresh"), {
    asOf: state.lastScanAt || null,
    source: "/api/scan",
    surface: "scan_results",
    unavailable: "scan time missing",
  });
  paintScanProvenance(state.lastScanProvenance);
  renderScanIntegrityBanner(diag, state.latestSignals, state.latestShortlistSignals);
  renderCanActStrips();
  renderPeadCanarySleeve(diag);
  renderScanGateModesToolbar(diag);
  assertScanDeltasReconcile(diag, summary.funnel, state.latestSignals);
  if (typeof updateHeroInfographic === "function") updateHeroInfographic();
  if (typeof deps.updateKanbanLaneSummaries === "function") {
    deps.updateKanbanLaneSummaries();
  }
  const diagPanel = document.getElementById("scanDiagnosticsPanel");
  if (headerChip && diagPanel && !headerChip.dataset.boundExpand) {
    headerChip.addEventListener("click", () => {
      diagPanel.open = true;
      headerChip.setAttribute("aria-expanded", "true");
      const target = document.getElementById("scanBlockers");
      if (target && typeof target.scrollIntoView === "function") {
        target.scrollIntoView({ behavior: "smooth", block: "nearest" });
      }
    });
    headerChip.dataset.boundExpand = "1";
  }
}

/** Paint the last-scan provenance badge and stale warning on Today. */
export function paintScanProvenance(provenance) {
  const freshEl = document.getElementById("scanFresh");
  let host = document.getElementById("scanProvenance");
  if (!host && freshEl?.parentElement) {
    host = document.createElement("div");
    host.id = "scanProvenance";
    host.className = "provenance-host";
    freshEl.insertAdjacentElement("afterend", host);
  }
  applyProvenance(host, provenance);
  if (freshEl && provenance && (provenance.stale === true || provenance.is_stale === true)) {
    freshEl.setAttribute("data-freshness", "stale");
    if (!/\bstale\b/i.test(freshEl.textContent || "")) {
      freshEl.textContent = `${freshEl.textContent || "Scan"} · stale`.trim();
    }
  }
}
