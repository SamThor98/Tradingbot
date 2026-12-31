/**
 * Pure CIO tail-risk evidence renderer.
 * No fetch, no ranking, no VaR, no forecast, no trade recommendation.
 *
 * Root integration later, after independent review:
 *   import { researchTailRiskEvidenceHtml } from "./modules/researchTailRiskEvidence.js";
 *
 * Expected payload schema_id: research_tail_risk_evidence_v1.
 * Historic close-price tails are not VaR. Floor order-statistic labels stay
 * "worst k of n" and are never rewritten as exact 5%.
 * Window floors, denominators, and calendar bounds are fixed here and are
 * never taken from attacker-supplied min_pairs / min_coverage.
 */

import { escapeHtml } from "./format.js";

export const RESEARCH_TAIL_RISK_EVIDENCE_SCHEMA_ID = "research_tail_risk_evidence_v1";
export const RESEARCH_TAIL_RISK_EVIDENCE_CSS_HREF = "/static/researchTailRiskEvidence.css";
export const RESEARCH_TAIL_RISK_FIXED_AS_OF = "2026-12-29";
export const RESEARCH_TAIL_RISK_TICKERS = Object.freeze(["AAPL", "NVDA", "CVX", "CAT", "WMT"]);
export const RESEARCH_TAIL_RISK_ALLOWED_STATUSES = Object.freeze([
  "ok",
  "partial",
  "unavailable",
  "invalid",
  "rejected",
]);
export const RESEARCH_TAIL_RISK_MEASURED_STATUSES = Object.freeze(["ok", "partial"]);

const REVIEWED_SOURCES = Object.freeze({
  AAPL: Object.freeze({
    relpath: "eod/AAPL.parquet",
    sha256: "314922553aa73c3bc084f4342b89ba8724b08ff634d6d092586c791b1c527f93",
    bytes: 248554,
    cik: "0000320193",
  }),
  NVDA: Object.freeze({
    relpath: "eod/NVDA.parquet",
    sha256: "8b2f2c10db9651d4e7f20621cb6bd7ed7f2bf825d9e472180572d2cd2291d4d7",
    bytes: 231807,
    cik: "0001045810",
  }),
  CVX: Object.freeze({
    relpath: "eod/CVX.parquet",
    sha256: "e1a734e06668c323ec7d6ad64752633d630a955d846b8966743df37e77c40cb7",
    bytes: 174602,
    cik: "0000093410",
  }),
  CAT: Object.freeze({
    relpath: "eod/CAT.parquet",
    sha256: "c9ccbb878df2b90307e639df36fff903357505de39c18540d0e07c5a346ceaa8",
    bytes: 188439,
    cik: "0000018230",
  }),
  WMT: Object.freeze({
    relpath: "eod/WMT.parquet",
    sha256: "c853356e138cb868644aa8ec2a33c897f314da5ee0ce1a56506afa3e3159c01f",
    bytes: 231606,
    cik: "0000104169",
  }),
  SPY: Object.freeze({
    relpath: "eod_extra/SPY.parquet",
    sha256: "f3cdcf26655d606bbe4dd1c5e1c9834e861f95d4cd2de9227e16e429d02efd94",
    bytes: 184996,
    cik: null,
  }),
});
const REVIEWED_README_SHA256 = "0d572187ccce545c74ce456843af5f261403c48e27a4f1e52c4dc06b45a8be4a";
const REVIEWED_BUILD_SUMMARY_SHA256 = "7c0b40a3f63b1b5c0907a4d99690af0bbe2d3885ad5c6946583b0232baef0c7d";
const REVIEWED_CIK_SHA256 = "737c2f45912dade2bb043ba3315c320736f70e18575383c0f8f81393f339d953";
const REVIEWED_FLAGGED_SHA256 = "f743bdee9a8f4ac13b4775e98e2ca621779a9f9ebfc43e47776337655eb200b9";
const REVIEWED_FLAGGED_BYTES = 277;
const REVIEWED_README_BYTES = 1438;
const REVIEWED_BUILD_SUMMARY_BYTES = 7293;
const REVIEWED_CIK_BYTES = 246697;
const FIXED_CALENDAR_HOLES = Object.freeze(["2011-08-02", "2012-02-08"]);
const FIXED_WINDOWS = Object.freeze({
  full_matched: Object.freeze({
    label: "all matched SPY closes / adjacent returns",
    n_closes: 4020,
    n_adjacent: 4019,
    min_pairs: 252,
    min_coverage: 0.98,
    declared_start: "2010-12-31",
    declared_end: "2026-12-29",
    hole_span_pairs: 2,
  }),
  sessions_252: Object.freeze({
    label: "252 closes / 251 adjacent returns",
    n_closes: 252,
    n_adjacent: 251,
    min_pairs: 200,
    min_coverage: 0.98,
    declared_start: "2025-12-29",
    declared_end: "2026-12-29",
    hole_span_pairs: 0,
  }),
  sessions_60: Object.freeze({
    label: "60 closes / 59 adjacent returns",
    n_closes: 60,
    n_adjacent: 59,
    min_pairs: 50,
    min_coverage: 0.98,
    declared_start: "2026-10-05",
    declared_end: "2026-12-29",
    hole_span_pairs: 0,
  }),
});
const DATE_RE = /^(\d{4})-(\d{2})-(\d{2})$/;
const TICKER_RE = /^[A-Z][A-Z0-9.-]{0,9}$/;
const SHA_RE = /^[0-9a-f]{64}$/;
const ABS_PATH_RE = /(?:[A-Za-z]:[\\/]|\\\\|\/(?:Users|home|tmp|var|opt|TradingBot)\/)/i;
const UNKNOWN = "unknown";
const WINDOWS = Object.freeze(["full_matched", "sessions_252", "sessions_60"]);
const FALSE_FLAGS = Object.freeze([
  "promotion",
  "forward_var",
  "places_order",
  "risk_capacity",
  "order_size",
  "alpha",
  "correlations",
]);
const CLOSED_METRIC_STATUSES = Object.freeze(["unavailable", "invalid", "rejected"]);

function isPlainObject(value) {
  return Boolean(value) && typeof value === "object" && !Array.isArray(value);
}

function realDate(value) {
  if (typeof value !== "string") return "";
  const raw = value.trim();
  const match = DATE_RE.exec(raw);
  if (!match) return "";
  const year = Number(match[1]);
  const month = Number(match[2]);
  const day = Number(match[3]);
  const stamp = new Date(Date.UTC(year, month - 1, day));
  if (stamp.getUTCFullYear() !== year || stamp.getUTCMonth() !== month - 1 || stamp.getUTCDate() !== day) return "";
  return raw;
}

function finiteNumber(value) {
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}

function finiteInt(value) {
  return typeof value === "number" && Number.isInteger(value) ? value : null;
}

function boundedInt(value, min, max) {
  const number = finiteInt(value);
  if (number == null || number < min || number > max) return null;
  return number;
}

function unitCoverage(value) {
  const number = finiteNumber(value);
  if (number == null || number < 0 || number > 1) return null;
  return number;
}

function ticker(value) {
  return typeof value === "string" && TICKER_RE.test(value) ? value : "";
}

function safeText(value, fallback = UNKNOWN) {
  if (value === null || value === undefined) return fallback;
  const text = String(value);
  if (!text.trim() || ABS_PATH_RE.test(text)) return fallback;
  return text;
}

function html(value, fallback = UNKNOWN) {
  return escapeHtml(safeText(value, fallback));
}

function pct(value) {
  const number = finiteNumber(value);
  if (number == null) return UNKNOWN;
  return number.toFixed(4);
}

function themeName(options) {
  const theme = options && typeof options === "object" ? options.theme : "";
  return theme === "dark" ? "dark" : "light";
}

function measuredStatus(status) {
  return RESEARCH_TAIL_RISK_MEASURED_STATUSES.includes(status);
}

function closedHtml(reason, status, theme) {
  const safeStatus = safeText(status, "unavailable").toLowerCase();
  return `<section class="research-tail-risk-evidence" data-rtr-status="${escapeHtml(safeStatus)}" data-rtr-theme="${escapeHtml(theme)}" aria-labelledby="rtr-heading">
    <header class="rtr-hero">
      <p class="rtr-kicker">CIO Tail Risk</p>
      <h2 id="rtr-heading">Historic close-price tails</h2>
      <p class="rtr-banner" role="status">${html(reason, "Tail-risk evidence is unavailable.")}</p>
    </header>
  </section>`;
}

function fail(reason, status = "invalid") {
  return { ok: false, status, reason };
}

function pairCoverage(observed, eligible) {
  return eligible > 0 ? observed / eligible : 0;
}

function validateFlags(payload) {
  for (const flag of FALSE_FLAGS) {
    if (payload[flag] !== false) return fail("dishonest_or_missing_claim_flags", "rejected");
  }
  if (payload.historic_close_price_tails !== true) return fail("historic_close_price_tails_required", "rejected");
  if (payload.forward_fill !== false) return fail("forward_fill_forbidden", "rejected");
  return null;
}

function validatePinnedFile(prov, { relpath, sha256, bytes }) {
  if (!isPlainObject(prov)) return "pinned_file_required";
  if (prov.relpath !== relpath) return "reviewed_relpath_mismatch";
  if (typeof prov.sha256 !== "string" || !SHA_RE.test(prov.sha256) || prov.sha256 !== sha256) {
    return "reviewed_hash_mismatch";
  }
  if (prov.bytes !== bytes) return "reviewed_bytes_mismatch";
  if (prov.abspath_omitted !== true) return "abspath_not_omitted";
  return "";
}

function validateProvenance(prov, expected) {
  return validatePinnedFile(prov, expected);
}

function validateWindowSpecs(specs) {
  if (!isPlainObject(specs)) return "window_specs_required";
  for (const name of WINDOWS) {
    const spec = FIXED_WINDOWS[name];
    const got = specs[name];
    if (!isPlainObject(got)) return "window_specs_required";
    if (got.label !== spec.label) return "fixed_window_label_mismatch";
    if (got.min_pairs !== spec.min_pairs || got.min_coverage !== spec.min_coverage) return "fixed_window_floor_mismatch";
    if (name === "full_matched") {
      if (got.n_closes != null || got.n_adjacent_returns != null) return "fixed_full_window_counts_mismatch";
    } else if (got.n_closes !== spec.n_closes || got.n_adjacent_returns !== spec.n_adjacent) {
      return "fixed_window_counts_mismatch";
    }
  }
  return "";
}

function validateTailMetric(block, spec, { expectedN, expectedCoverage, declaredAdjacent }) {
  if (!isPlainObject(block)) return "tail_metric_required";
  if (block.exact_five_percent !== false) return "exact_five_percent_forbidden";
  if (block.forward_var !== false) return "tail_forward_var_forbidden";
  if (block.historic_close_price_tail !== true) return "historic_close_price_tail_required";
  const status = block.status;
  if (status !== "ok" && status !== "unavailable") return "tail_status_invalid";
  const observed = boundedInt(block.observed_n, 0, declaredAdjacent);
  const n = boundedInt(block.n, 0, declaredAdjacent);
  const minN = finiteInt(block.min_n);
  const coverage = unitCoverage(block.coverage);
  const minCoverage = finiteNumber(block.min_coverage);
  if (observed == null || n == null || minN == null || coverage == null || minCoverage == null) {
    return "tail_count_or_coverage_invalid";
  }
  if (observed !== n) return "observed_n_mismatch";
  if (n !== expectedN) return "metric_n_mismatch";
  if (coverage !== expectedCoverage) return "metric_coverage_mismatch";
  if (minN !== spec.min_pairs || minCoverage !== spec.min_coverage) return "tail_floor_mismatch";
  if (status === "unavailable") {
    if (block.worst_tail_mean !== null || block.worst !== null || block.best !== null || block.mean !== null) {
      return "unavailable_tail_must_be_null";
    }
    if (typeof block.reason !== "string" || !block.reason) return "unavailable_reason_required";
    return "";
  }
  if (n < spec.min_pairs || coverage < spec.min_coverage) return "ok_tail_below_floor";
  const expectedK = Math.floor(n * 0.05);
  if (finiteInt(block.worst_tail_n) !== expectedK || expectedK < 1) return "floor_k_mismatch";
  if (block.tail_label !== `worst ${expectedK} of ${n}`) return "tail_label_mismatch";
  if (
    finiteNumber(block.worst_tail_mean) == null ||
    finiteNumber(block.worst) == null ||
    finiteNumber(block.best) == null ||
    finiteNumber(block.mean) == null
  ) {
    return "tail_numeric_invalid";
  }
  return "";
}

function validateDrawdown(drawdown, spec) {
  if (!isPlainObject(drawdown)) return "drawdown_required";
  if (drawdown.scope !== "longest_contiguous_segment") return "drawdown_scope_required";
  if (drawdown.whole_window !== false) return "drawdown_whole_window_forbidden";
  const sessions = boundedInt(drawdown.segment_sessions, 0, spec.n_closes);
  const pairs = boundedInt(drawdown.segment_pairs, 0, spec.n_adjacent);
  const minPairs = finiteInt(drawdown.min_pairs);
  if (sessions == null || pairs == null || minPairs == null) return "drawdown_segment_size_invalid";
  if (minPairs !== spec.min_pairs) return "drawdown_min_pairs_mismatch";
  if (pairs !== Math.max(sessions - 1, 0)) return "drawdown_segment_pairs_mismatch";
  const start = realDate(drawdown.segment_start);
  const end = realDate(drawdown.segment_end);
  if (drawdown.status === "ok") {
    if (!start || !end || start > end) return "drawdown_segment_dates_invalid";
    if (start < spec.declared_start || end > spec.declared_end) return "drawdown_segment_outside_window";
    if (sessions < 2 || pairs < spec.min_pairs) return "drawdown_segment_below_minimum";
    const dd = finiteNumber(drawdown.max_drawdown_pct);
    if (dd == null || dd > 0 || dd < -100) return "drawdown_percent_invalid";
    const peak = realDate(drawdown.peak_date);
    const trough = realDate(drawdown.trough_date);
    if (!peak || !trough || peak < start || trough > end || peak > trough) return "drawdown_peak_trough_invalid";
    if (peak < spec.declared_start || trough > spec.declared_end) return "drawdown_peak_trough_outside_window";
    return "";
  }
  if (drawdown.status !== "unavailable") return "drawdown_status_invalid";
  if (drawdown.max_drawdown_pct !== null) return "unavailable_drawdown_must_be_null";
  if (start && (start < spec.declared_start || start > spec.declared_end)) return "drawdown_segment_outside_window";
  if (end && (end < spec.declared_start || end > spec.declared_end)) return "drawdown_segment_outside_window";
  return "";
}

function validateWindow(window, name, { benchmark = false } = {}) {
  const spec = FIXED_WINDOWS[name];
  if (!spec) return "window_name_invalid";
  if (!isPlainObject(window)) return "window_required";
  if (window.window !== name) return "window_name_mismatch";
  if (window.window_label !== spec.label) return "fixed_window_label_mismatch";
  if (!RESEARCH_TAIL_RISK_ALLOWED_STATUSES.includes(window.status)) return "window_status_invalid";
  if (window.forward_var !== false || window.historic_close_price_tails !== true || window.forward_fill !== false) {
    return "window_claim_flags_invalid";
  }
  if (window.declared_n_closes !== spec.n_closes || window.declared_n_adjacent_returns !== spec.n_adjacent) {
    return "fixed_window_counts_mismatch";
  }
  if (realDate(window.declared_start) !== spec.declared_start || realDate(window.declared_end) !== spec.declared_end) {
    return "fixed_window_dates_mismatch";
  }
  if (window.spy_sessions !== spec.n_closes) return "fixed_calendar_session_mismatch";
  if (window.hole_span_pairs !== spec.hole_span_pairs) return "fixed_calendar_hole_span_mismatch";
  if (window.min_pairs !== spec.min_pairs || window.min_coverage !== spec.min_coverage) {
    return "fixed_window_floor_mismatch";
  }
  const matched = boundedInt(window.matched_close_sessions, 0, spec.n_closes);
  const coverage = unitCoverage(window.coverage);
  const overnightCoverage = unitCoverage(window.overnight_coverage);
  const lowCoverage = unitCoverage(window.low_coverage);
  if (matched == null || coverage == null || overnightCoverage == null || lowCoverage == null) {
    return "window_coverage_invalid";
  }
  if (coverage !== matched / spec.n_closes) return "window_coverage_math_mismatch";
  const eligible = spec.n_adjacent - spec.hole_span_pairs;
  const nClose = boundedInt(window.n_close_to_close, 0, spec.n_adjacent);
  const nOvernight = boundedInt(window.n_overnight, 0, spec.n_adjacent);
  const nLow = boundedInt(window.n_low, 0, spec.n_adjacent);
  const nRelative = boundedInt(window.n_relative, 0, spec.n_adjacent);
  if (nClose == null || nOvernight == null || nLow == null || nRelative == null) return "window_count_invalid";
  if (nClose > eligible || nOvernight > eligible || nLow > eligible || nRelative > eligible) {
    return "window_count_exceeds_eligible_pairs";
  }
  if (overnightCoverage !== pairCoverage(nOvernight, eligible)) return "overnight_coverage_math_mismatch";
  if (lowCoverage !== pairCoverage(nLow, eligible)) return "low_coverage_math_mismatch";
  const closeErr = validateTailMetric(window.close_to_close, spec, {
    expectedN: nClose,
    expectedCoverage: coverage,
    declaredAdjacent: spec.n_adjacent,
  });
  if (closeErr) return closeErr;
  const overnightErr = validateTailMetric(window.overnight_gap, spec, {
    expectedN: nOvernight,
    expectedCoverage: overnightCoverage,
    declaredAdjacent: spec.n_adjacent,
  });
  if (overnightErr) return overnightErr;
  const lowErr = validateTailMetric(window.downside_excursion, spec, {
    expectedN: nLow,
    expectedCoverage: lowCoverage,
    declaredAdjacent: spec.n_adjacent,
  });
  if (lowErr) return lowErr;
  if (window.downside_excursion.status === "ok") {
    if (finiteNumber(window.downside_excursion.worst_excursion_pct) == null) return "downside_low_required";
  } else if (window.downside_excursion.worst_excursion_pct !== null) {
    return "unavailable_downside_must_be_null";
  }
  if (!benchmark) {
    const relErr = validateTailMetric(window.relative_to_spy, spec, {
      expectedN: nRelative,
      expectedCoverage: pairCoverage(nRelative, eligible),
      declaredAdjacent: spec.n_adjacent,
    });
    if (relErr) return relErr;
    if (window.relative_to_spy.coverage !== pairCoverage(nRelative, eligible)) return "relative_coverage_math_mismatch";
  } else if (window.relative_to_spy !== null) {
    return "benchmark_relative_tail_must_be_null";
  }
  if (measuredStatus(window.status)) {
    const shocks = boundedInt(window.days_below_minus_5pct, 0, nClose);
    if (shocks == null) return "shock_count_required";
    if (!benchmark) {
      const relShocks = boundedInt(window.days_relative_to_spy_below_minus_5pp, 0, nRelative);
      if (relShocks == null) return "relative_shock_count_required";
    } else if (window.days_relative_to_spy_below_minus_5pp !== null) {
      return "benchmark_relative_shock_must_be_null";
    }
  } else if (CLOSED_METRIC_STATUSES.includes(window.status)) {
    if (window.close_to_close.status !== "unavailable") return "closed_window_must_not_measure";
    if (window.days_below_minus_5pct !== null) return "closed_window_shock_must_be_null";
    if (!benchmark && window.days_relative_to_spy_below_minus_5pp !== null) {
      return "closed_window_shock_must_be_null";
    }
  }
  return validateDrawdown(window.max_drawdown, spec);
}

function validateSeries(row, expectedTicker, { benchmark = false, pinSources = null } = {}) {
  if (!isPlainObject(row)) return "row_required";
  if (row.ticker !== expectedTicker) return "ticker_mismatch";
  if (!RESEARCH_TAIL_RISK_ALLOWED_STATUSES.includes(row.status)) return "row_status_invalid";
  if (!measuredStatus(row.status)) return "closed_row_must_not_measure";
  if (row.cutoff !== RESEARCH_TAIL_RISK_FIXED_AS_OF) return "cutoff_mismatch";
  if (row.forward_var !== false) return "row_forward_var_forbidden";
  if (realDate(row.close_date) !== RESEARCH_TAIL_RISK_FIXED_AS_OF) return "close_date_mismatch";
  const expected = REVIEWED_SOURCES[expectedTicker];
  const active = isPlainObject(pinSources) && isPlainObject(pinSources[expectedTicker]) ? pinSources[expectedTicker] : null;
  const pinExpected = active && typeof active.sha256 === "string" && SHA_RE.test(active.sha256)
    ? {
        relpath: typeof active.relpath === "string" ? active.relpath : expected.relpath,
        sha256: active.sha256,
        bytes: Number.isInteger(active.bytes) ? active.bytes : expected.bytes,
      }
    : expected;
  const provErr = validateProvenance(row.provenance, pinExpected);
  if (provErr) return provErr;
  if (!benchmark) {
    if (!isPlainObject(row.identity) || row.identity.status !== "ok" || row.identity.cik !== expected.cik) {
      return "identity_gate_failed";
    }
  } else if (!isPlainObject(row.identity) || row.identity.basis !== "benchmark_session_calendar") {
    return "benchmark_identity_basis_required";
  }
  if (!isPlainObject(row.windows)) return "windows_required";
  for (const name of WINDOWS) {
    const err = validateWindow(row.windows[name], name, { benchmark });
    if (err) return `${expectedTicker}_${name}_${err}`;
  }
  return "";
}

export function validateTailRiskEvidencePayload(payload) {
  if (!isPlainObject(payload)) return fail("payload_required", "unavailable");
  if (payload.schema_id !== RESEARCH_TAIL_RISK_EVIDENCE_SCHEMA_ID) return fail("invalid_schema");
  if (payload.audience !== "operator") return fail("operator_audience_required", "rejected");
  if (payload.authorized !== true) return fail("authorized_required", "rejected");
  const flagErr = validateFlags(payload);
  if (flagErr) return flagErr;
  if (!RESEARCH_TAIL_RISK_ALLOWED_STATUSES.includes(payload.status)) return fail("payload_status_invalid");
  if (payload.price_only !== true) return fail("price_only_required", "rejected");
  if (payload.abspath_omitted !== true) return fail("abspath_not_omitted", "rejected");
  const asOf = realDate(payload.as_of);
  if (asOf !== RESEARCH_TAIL_RISK_FIXED_AS_OF || payload.fixed_as_of !== RESEARCH_TAIL_RISK_FIXED_AS_OF) {
    return fail("forged_or_unsupported_as_of");
  }
  if (!measuredStatus(payload.status)) {
    if (payload.pin_state === "data_refreshed_reverify_required") {
      return fail(
        payload.pin_notice || "Data refreshed — re-verify the price-pin manifest before trusting this study.",
        "data_refreshed_reverify_required",
      );
    }
    return fail("closed_status_must_not_measure", payload.status);
  }
  if (!isPlainObject(payload.price_basis)) return fail("price_basis_required");
  if (payload.price_basis.hashes_pinned !== true) return fail("pinned_price_basis_required", "rejected");
  if (payload.price_basis.verified_from !== "pinned_readme_and_build_summary") {
    return fail("pinned_price_basis_required", "rejected");
  }
  if (payload.price_basis.overnight_usable !== true || payload.price_basis.downside_low_usable !== true) {
    return fail("verified_split_basis_required", "rejected");
  }
  const sources = Array.isArray(payload.price_basis.sources) ? payload.price_basis.sources : [];
  const readme = sources.find((item) => isPlainObject(item) && item.relpath === "README.md");
  const summary = sources.find((item) => isPlainObject(item) && item.relpath === "build_summary.json");
  if (!readme || readme.sha256 !== REVIEWED_README_SHA256 || readme.bytes !== REVIEWED_README_BYTES) {
    return fail("reviewed_readme_hash_mismatch", "rejected");
  }
  if (readme.abspath_omitted !== true) return fail("abspath_not_omitted", "rejected");
  if (!summary || summary.sha256 !== REVIEWED_BUILD_SUMMARY_SHA256 || summary.bytes !== REVIEWED_BUILD_SUMMARY_BYTES) {
    return fail("reviewed_build_summary_hash_mismatch", "rejected");
  }
  if (summary.abspath_omitted !== true) return fail("abspath_not_omitted", "rejected");
  const cikErr = validatePinnedFile(payload.cik_map, {
    relpath: "cik_map.csv",
    sha256: REVIEWED_CIK_SHA256,
    bytes: REVIEWED_CIK_BYTES,
  });
  if (cikErr) return fail(cikErr === "reviewed_hash_mismatch" ? "reviewed_cik_map_mismatch" : cikErr, "rejected");
  const flaggedErr = validatePinnedFile(payload.flagged, {
    relpath: "price_jump_flagged.txt",
    sha256: REVIEWED_FLAGGED_SHA256,
    bytes: REVIEWED_FLAGGED_BYTES,
  });
  if (flaggedErr) {
    return fail(flaggedErr === "reviewed_hash_mismatch" ? "reviewed_flagged_hash_mismatch" : flaggedErr, "rejected");
  }
  if (!Array.isArray(payload.calendar_holes) || payload.calendar_holes.length !== FIXED_CALENDAR_HOLES.length) {
    return fail("fixed_calendar_holes_required");
  }
  for (let idx = 0; idx < FIXED_CALENDAR_HOLES.length; idx += 1) {
    if (payload.calendar_holes[idx] !== FIXED_CALENDAR_HOLES[idx]) return fail("fixed_calendar_holes_required");
  }
  const specErr = validateWindowSpecs(payload.window_specs);
  if (specErr) return fail(specErr);
  if (!Array.isArray(payload.rows) || payload.rows.length !== RESEARCH_TAIL_RISK_TICKERS.length) {
    return fail("five_unique_rows_required");
  }
  const seen = new Set();
  for (let idx = 0; idx < RESEARCH_TAIL_RISK_TICKERS.length; idx += 1) {
    const expected = RESEARCH_TAIL_RISK_TICKERS[idx];
    const row = payload.rows[idx];
    const symbol = ticker(row && row.ticker);
    if (!symbol || seen.has(symbol)) return fail("duplicate_or_invalid_tickers");
    seen.add(symbol);
    const err = validateSeries(row, expected, { benchmark: false, pinSources: payload.pin_manifest_sources });
    if (err) return fail(err);
  }
  const spyErr = validateSeries(payload.benchmark, "SPY", { benchmark: true, pinSources: payload.pin_manifest_sources });
  if (spyErr) return fail(spyErr);
  return {
    ok: true,
    status: payload.status,
    reason: payload.reason || "",
    asOf,
    names: [...RESEARCH_TAIL_RISK_TICKERS],
  };
}

function metricText(block) {
  if (!isPlainObject(block) || block.status !== "ok") return html(block && block.reason ? block.reason : UNKNOWN);
  return `${html(block.tail_label)} · ${html(pct(block.worst_tail_mean))}`;
}

function downsideText(block) {
  if (!isPlainObject(block) || block.status !== "ok") return html(block && block.reason ? block.reason : UNKNOWN);
  return `worst low ${html(pct(block.worst_excursion_pct))}; tail mean ${html(block.tail_label)} · ${html(pct(block.worst_tail_mean))}`;
}

function closedWindowRow(row, name, window) {
  const spec = FIXED_WINDOWS[name];
  return `<tr>
        <td>${html(row.ticker)}</td>
        <td>${html(spec.label)}</td>
        <td>${html(window.status)}</td>
        <td colspan="16">${html(window.reason || "measured values withheld")}</td>
      </tr>`;
}

function windowRows(row) {
  const windows = isPlainObject(row.windows) ? row.windows : {};
  const prov = isPlainObject(row.provenance) ? row.provenance : {};
  return WINDOWS.filter((name) => isPlainObject(windows[name]))
    .map((name) => {
      const window = windows[name];
      if (!measuredStatus(window.status)) return closedWindowRow(row, name, window);
      const drawdown = isPlainObject(window.max_drawdown) ? window.max_drawdown : {};
      const low = isPlainObject(window.downside_excursion) ? window.downside_excursion : {};
      const relative = isPlainObject(window.relative_to_spy) ? window.relative_to_spy : null;
      const dd =
        drawdown.status === "ok" && finiteNumber(drawdown.max_drawdown_pct) != null
          ? pct(drawdown.max_drawdown_pct)
          : html(drawdown.reason || UNKNOWN);
      const relativeN = window.n_relative == null ? UNKNOWN : html(window.n_relative);
      const relativeTail = relative ? metricText(relative) : html("benchmark");
      return `<tr>
        <td>${html(row.ticker)}</td>
        <td>${html(window.window_label)}</td>
        <td>${html(window.status)}</td>
        <td>${html(window.n_close_to_close)}</td>
        <td>${html(pct(window.coverage))}</td>
        <td>${html(FIXED_WINDOWS[name].min_pairs)} / ${html(pct(FIXED_WINDOWS[name].min_coverage))}</td>
        <td>${metricText(window.close_to_close)}</td>
        <td>${html(window.n_overnight)} / ${html(pct(window.overnight_coverage))}</td>
        <td>${metricText(window.overnight_gap)}</td>
        <td>${html(window.n_low)} / ${html(pct(window.low_coverage))}</td>
        <td>${downsideText(low)}</td>
        <td>${relativeN}</td>
        <td>${relativeTail}</td>
        <td>${html(window.days_below_minus_5pct)}</td>
        <td>${html(window.days_relative_to_spy_below_minus_5pp)}</td>
        <td>${html(dd)}</td>
        <td>${html(drawdown.scope)}</td>
        <td>${html(drawdown.segment_start)} → ${html(drawdown.segment_end)} · ${html(drawdown.segment_sessions)} sessions</td>
        <td>${html(prov.relpath)} · ${html(prov.sha256)} · ${html(row.close_date)}</td>
      </tr>`;
    })
    .join("");
}

export function researchTailRiskEvidenceHtml(payload, options = {}) {
  const theme = themeName(options);
  const gate = validateTailRiskEvidencePayload(payload);
  if (!gate.ok) return closedHtml(gate.reason, gate.status, theme);
  if (!measuredStatus(payload.status) || !measuredStatus(gate.status)) {
    return closedHtml(payload.reason || "closed_status_must_not_measure", payload.status, theme);
  }
  const holes = Array.isArray(payload.calendar_holes)
    ? payload.calendar_holes.map((item) => html(item)).join(", ")
    : UNKNOWN;
  const rows = payload.rows.map((row) => windowRows(row)).join("");
  return `<section class="research-tail-risk-evidence" data-rtr-status="${escapeHtml(gate.status)}" data-rtr-theme="${escapeHtml(theme)}" aria-labelledby="rtr-heading">
    <header class="rtr-hero">
      <p class="rtr-kicker">CIO Tail Risk</p>
      <h2 id="rtr-heading">Historic close-price tails</h2>
      <p class="rtr-lead">Descriptive overnight gaps, close-to-close tails, downside excursions, shock counts, and longest continuous matched-segment drawdowns. Historic close-price tails are not VaR, a forecast, capacity, order size, or a trading recommendation.</p>
      <p class="rtr-banner" role="status">Status ${html(gate.status)}. As-of ${html(gate.asOf)}. Audience ${html(payload.audience)}. Authorized ${html(payload.authorized)}. Basis ${html(payload.price_basis.verified_from)}.</p>
    </header>
    <p class="rtr-holes">Calendar holes disclosed from the fixed vetted universe: ${holes || "none"}.</p>
    <p class="rtr-note">Windows are labeled as closes and adjacent returns. Tail means use floor order statistics and are shown as worst k of n. Downside shows the worst observed low versus prior close, then the floor-order-statistic tail mean. Max drawdown is the longest continuous matched segment, not the whole window.</p>
    <div class="rtr-scroll" tabindex="0" role="region" aria-label="Historic close-price tail table">
      <table class="rtr-table" tabindex="0">
        <thead>
          <tr>
            <th>Ticker</th>
            <th>Window</th>
            <th>Status</th>
            <th>n</th>
            <th>Coverage</th>
            <th>Sample floor</th>
            <th>Close-to-close tail</th>
            <th>Overnight n / coverage</th>
            <th>Overnight tail</th>
            <th>Low n / coverage</th>
            <th>Downside worst low / tail mean</th>
            <th>Relative n</th>
            <th>Relative tail</th>
            <th>Days &lt; -5%</th>
            <th>Days vs SPY &lt; -5 pp</th>
            <th>Max DD %</th>
            <th>DD scope</th>
            <th>Longest continuous matched segment</th>
            <th>Source provenance</th>
          </tr>
        </thead>
        <tbody>
          ${rows}
          ${windowRows(payload.benchmark)}
        </tbody>
      </table>
    </div>
  </section>`;
}
