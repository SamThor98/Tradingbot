import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import {
  RESEARCH_TAIL_RISK_EVIDENCE_SCHEMA_ID,
  researchTailRiskEvidenceHtml,
  validateTailRiskEvidencePayload,
} from "../../webapp/static/modules/researchTailRiskEvidence.js";

const actual = JSON.parse(readFileSync(new URL("./fixtures/five_name_payload.json", import.meta.url), "utf8"));
const css = readFileSync(new URL("../../webapp/static/researchTailRiskEvidence.css", import.meta.url), "utf8");

function clone(value) {
  return JSON.parse(JSON.stringify(value));
}

test("actual five-name payload renders counts, coverage, downside, shocks, segment, and provenance", () => {
  const gate = validateTailRiskEvidencePayload(actual);
  assert.equal(gate.ok, true, gate.reason);
  assert.equal(actual.schema_id, RESEARCH_TAIL_RISK_EVIDENCE_SCHEMA_ID);
  const html = researchTailRiskEvidenceHtml(actual, { theme: "light" });
  assert.match(html, /data-rtr-theme="light"/);
  assert.match(html, /AAPL/);
  assert.match(html, /NVDA/);
  assert.match(html, /CVX/);
  assert.match(html, /CAT/);
  assert.match(html, /WMT/);
  assert.match(html, /SPY/);
  assert.match(html, /worst 2 of 59/);
  assert.match(html, /worst 12 of 251/);
  assert.match(html, /60 closes \/ 59 adjacent returns/);
  assert.match(html, /252 closes \/ 251 adjacent returns/);
  assert.match(html, /2011-08-02/);
  assert.match(html, /2012-02-08/);
  assert.match(html, /Downside worst low \/ tail mean/);
  assert.match(html, /worst low -4\.1730/);
  assert.match(html, /tail mean worst 2 of 59 · -4\.0063/);
  assert.match(html, /-2\.4907/);
  assert.equal(actual.rows[0].windows.sessions_60.close_to_close.worst, -3.0771851136911943);
  assert.match(html, /-44\.3769/);
  assert.match(html, /-50\.1848/);
  assert.match(html, /Relative n/);
  assert.match(html, /Relative tail/);
  assert.match(html, /Days &lt; -5%/);
  assert.match(html, /Days vs SPY &lt; -5 pp/);
  assert.match(html, /Sample floor/);
  assert.match(html, /Overnight n \/ coverage/);
  assert.match(html, /Low n \/ coverage/);
  assert.match(html, /Longest continuous matched segment/);
  assert.match(html, /longest_contiguous_segment/);
  assert.match(html, /2012-02-09/);
  assert.match(html, /eod\/AAPL\.parquet/);
  assert.match(html, /314922553aa73c3bc084f4342b89ba8724b08ff634d6d092586c791b1c527f93/);
  assert.match(html, /eod_extra\/SPY\.parquet/);
  assert.match(html, /Historic close-price tails are not VaR/);
  assert.match(html, /not VaR, a forecast/);
  assert.match(html, /tabindex="0"/);
  assert.match(html, /class="rtr-scroll"/);
  assert.match(html, /<table class="rtr-table" tabindex="0">/);
  assert.doesNotMatch(html, /exact 5%/);
  assert.doesNotMatch(html, /Largest continuous segment/);
  assert.doesNotMatch(html, /[A-Za-z]:[\\/]/);
  assert.doesNotMatch(html, /D:\/TradingBot/);
});

test("dark theme option and malformed authorization, hashes, tails, and drawdown stay closed", () => {
  const dark = researchTailRiskEvidenceHtml(actual, { theme: "dark" });
  assert.match(dark, /data-rtr-theme="dark"/);

  const tenant = clone(actual);
  tenant.audience = "tenant";
  assert.equal(validateTailRiskEvidencePayload(tenant).reason, "operator_audience_required");
  assert.match(researchTailRiskEvidenceHtml(tenant), /operator_audience_required/);

  const unauthorized = clone(actual);
  unauthorized.authorized = false;
  assert.equal(validateTailRiskEvidencePayload(unauthorized).reason, "authorized_required");

  const promotion = clone(actual);
  promotion.promotion = true;
  assert.equal(validateTailRiskEvidencePayload(promotion).reason, "dishonest_or_missing_claim_flags");

  const unpinned = clone(actual);
  unpinned.price_basis.hashes_pinned = false;
  unpinned.price_basis.verified_from = "price_basis.json";
  assert.equal(validateTailRiskEvidencePayload(unpinned).reason, "pinned_price_basis_required");

  const hash = clone(actual);
  hash.rows[0].provenance.sha256 = "0".repeat(64);
  assert.equal(validateTailRiskEvidencePayload(hash).reason, "reviewed_hash_mismatch");

  const dup = clone(actual);
  dup.rows[1].ticker = "AAPL";
  assert.equal(validateTailRiskEvidencePayload(dup).ok, false);

  const forged = clone(actual);
  forged.as_of = "2026-12-28";
  assert.equal(validateTailRiskEvidencePayload(forged).reason, "forged_or_unsupported_as_of");

  const coerced = clone(actual);
  coerced.rows[0].windows.sessions_60.close_to_close.n = "59";
  assert.equal(validateTailRiskEvidencePayload(coerced).ok, false);

  const badK = clone(actual);
  badK.rows[0].windows.sessions_60.close_to_close.worst_tail_n = 3;
  badK.rows[0].windows.sessions_60.close_to_close.tail_label = "worst 3 of 59";
  assert.match(validateTailRiskEvidencePayload(badK).reason, /floor_k_mismatch/);

  const exact = clone(actual);
  exact.rows[0].windows.sessions_60.close_to_close.exact_five_percent = true;
  assert.match(validateTailRiskEvidencePayload(exact).reason, /exact_five_percent_forbidden/);

  const unavailableZero = clone(actual);
  unavailableZero.rows[0].windows.sessions_60.overnight_gap.status = "unavailable";
  unavailableZero.rows[0].windows.sessions_60.overnight_gap.worst_tail_mean = 0;
  unavailableZero.rows[0].windows.sessions_60.overnight_gap.reason = "insufficient_coverage";
  assert.match(validateTailRiskEvidencePayload(unavailableZero).reason, /unavailable_tail_must_be_null/);

  const ddScope = clone(actual);
  ddScope.rows[0].windows.sessions_60.max_drawdown.scope = "whole_window";
  assert.match(validateTailRiskEvidencePayload(ddScope).reason, /drawdown_scope_required/);

  const ddPositive = clone(actual);
  ddPositive.rows[0].windows.sessions_60.max_drawdown.max_drawdown_pct = 1.25;
  assert.match(validateTailRiskEvidencePayload(ddPositive).reason, /drawdown_percent_invalid/);

  const varClaim = clone(actual);
  varClaim.forward_var = true;
  assert.equal(validateTailRiskEvidencePayload(varClaim).reason, "dishonest_or_missing_claim_flags");
});

test("fixed windows reject fake floors, unbounded counts, and out-of-window segments", () => {
  const fakeFloor = clone(actual);
  fakeFloor.rows[0].windows.sessions_60.min_pairs = 1;
  fakeFloor.rows[0].windows.sessions_60.min_coverage = 0;
  fakeFloor.rows[0].windows.sessions_60.close_to_close.min_n = 1;
  fakeFloor.rows[0].windows.sessions_60.close_to_close.min_coverage = 0;
  fakeFloor.rows[0].windows.sessions_60.close_to_close.n = 1;
  fakeFloor.rows[0].windows.sessions_60.close_to_close.observed_n = 1;
  fakeFloor.rows[0].windows.sessions_60.n_close_to_close = 1;
  assert.match(validateTailRiskEvidencePayload(fakeFloor).reason, /fixed_window_floor_mismatch|tail_floor_mismatch/);

  const fakeSpec = clone(actual);
  fakeSpec.window_specs.sessions_60.min_pairs = 1;
  fakeSpec.window_specs.sessions_60.n_adjacent_returns = 1;
  assert.match(validateTailRiskEvidencePayload(fakeSpec).reason, /fixed_window_floor_mismatch|fixed_window_counts_mismatch/);

  const declared = clone(actual);
  declared.rows[0].windows.sessions_252.declared_n_closes = 60;
  declared.rows[0].windows.sessions_252.declared_n_adjacent_returns = 59;
  assert.match(validateTailRiskEvidencePayload(declared).reason, /fixed_window_counts_mismatch/);

  const overN = clone(actual);
  overN.rows[0].windows.sessions_60.close_to_close.n = 60;
  overN.rows[0].windows.sessions_60.close_to_close.observed_n = 60;
  overN.rows[0].windows.sessions_60.n_close_to_close = 60;
  assert.match(validateTailRiskEvidencePayload(overN).reason, /window_count_invalid|tail_count_or_coverage_invalid/);

  const coverageHigh = clone(actual);
  coverageHigh.rows[0].windows.sessions_60.coverage = 1.2;
  assert.match(validateTailRiskEvidencePayload(coverageHigh).reason, /window_coverage_invalid/);

  const coverageMath = clone(actual);
  coverageMath.rows[0].windows.full_matched.coverage = 1.0;
  coverageMath.rows[0].windows.full_matched.close_to_close.coverage = 1.0;
  assert.match(validateTailRiskEvidencePayload(coverageMath).reason, /window_coverage_math_mismatch|metric_coverage_mismatch/);

  const shock = clone(actual);
  shock.rows[0].windows.sessions_60.days_below_minus_5pct = 60;
  assert.match(validateTailRiskEvidencePayload(shock).reason, /shock_count_required/);

  const segment = clone(actual);
  segment.rows[0].windows.sessions_60.max_drawdown.segment_start = "2026-09-01";
  assert.match(validateTailRiskEvidencePayload(segment).reason, /drawdown_segment_outside_window|drawdown_peak_trough_invalid/);

  const hugeDd = clone(actual);
  hugeDd.rows[0].windows.sessions_60.max_drawdown.max_drawdown_pct = -100.01;
  assert.match(validateTailRiskEvidencePayload(hugeDd).reason, /drawdown_percent_invalid/);

  const oversized = clone(actual);
  oversized.rows[0].windows.sessions_60.max_drawdown.segment_sessions = 61;
  oversized.rows[0].windows.sessions_60.max_drawdown.segment_pairs = 60;
  assert.match(validateTailRiskEvidencePayload(oversized).reason, /drawdown_segment_size_invalid/);

  const priceOnly = clone(actual);
  priceOnly.price_only = false;
  assert.equal(validateTailRiskEvidencePayload(priceOnly).reason, "price_only_required");

  const abspath = clone(actual);
  abspath.abspath_omitted = false;
  assert.equal(validateTailRiskEvidencePayload(abspath).reason, "abspath_not_omitted");

  const flagged = clone(actual);
  flagged.flagged.sha256 = "0".repeat(64);
  assert.equal(validateTailRiskEvidencePayload(flagged).reason, "reviewed_flagged_hash_mismatch");

  const closed = clone(actual);
  closed.status = "unavailable";
  closed.reason = "insufficient_coverage";
  const closedGate = validateTailRiskEvidencePayload(closed);
  assert.equal(closedGate.ok, false);
  assert.equal(closedGate.reason, "closed_status_must_not_measure");
  const closedHtml = researchTailRiskEvidenceHtml(closed);
  assert.match(closedHtml, /closed_status_must_not_measure/);
  assert.doesNotMatch(closedHtml, /rtr-table/);
  assert.doesNotMatch(closedHtml, /-44\.3769/);
  assert.doesNotMatch(closedHtml, /worst 2 of 59/);
});

test("scoped CSS keeps inner table scroll, clip on the section, theme tokens, and visible focus", () => {
  assert.match(css, /\.research-tail-risk-evidence \{[^}]*overflow-x:\s*clip/s);
  assert.match(css, /\.research-tail-risk-evidence \.rtr-scroll \{[^}]*overflow-x:\s*auto/s);
  assert.match(css, /min-width:\s*118rem/);
  assert.match(css, /data-rtr-theme="dark"/);
  assert.match(css, /--rtr-text:\s*#111418/);
  assert.match(css, /--rtr-text:\s*#f3f5f8/);
  assert.match(css, /focus-visible/);
  assert.match(css, /\.rtr-scroll:focus/);
  assert.match(css, /focus-within/);
  assert.doesNotMatch(css, /\.research-tail-risk-evidence \{[^}]*overflow-x:\s*auto/s);
});
