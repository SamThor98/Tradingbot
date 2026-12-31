/**
 * Isolated practical alpha disposition card.
 * Pure HTML. No fetch, no ranking, no promotion, no orders.
 *
 * Later host integration (do not call from this file):
 *   import { researchAlphaDispositionHtml } from "./researchAlphaDisposition.js";
 *   host.innerHTML = researchAlphaDispositionHtml(payload);
 *
 * Expected payload: report123 out/alpha_disposition.json
 * schema_id alpha_disposition_v1
 *
 * This card is a CIO decision summary. It is not alpha and not a mount.
 * Studies stay grouped by disposition. They are not ranked.
 */

export const ALPHA_DISPOSITION_SCHEMA_ID = "alpha_disposition_v1";
export const ALPHA_DISPOSITION_ENGINE_ID = "alpha_disposition_v1";
export const ALPHA_DISPOSITION_HEADING = "Practical alpha disposition";
export const REPORT123_JSON_SHA256 = "d98cafb9a9334585509e9af5d090fc5362aaa1dc90efbccb98fad05041cfb733";
export const REPORT123_ADAPTER_SHA256 = "c6a8129b3774a6e49abbd773c5d0f13644dc25d8a51d37e99fb33199d7db933b";
export const ALPHA_DISPOSITION_INTEGRATION = Object.freeze({
  mounted: false,
  autoFetch: false,
  fallback: false,
  pendingBackendReview: false,
  report123Approved: true,
  report126RouteApproved: true,
});
export const FIP20_PREREG_SHA256 = "4f0ae0f114b991a87a90da9fa256d01ee6e3c6f9660b6510e249de23f1331f8e";
export const FIP20_RESULTS_SHA256 = "d0fc34c1248a758ed85407991c73b9d2ac8f71f555fed656fcdeaae412e53237";
export const ACCRUAL_PREREG_SHA256 = "3b7818f7b59a0789a6f95ec49e2a171696238c61bd8f906490dc88ccfcf9e5a1";
export const ACCRUAL_RESULT_SHA256 = "a94b1ba8f6784ef2e981880deb680b7d818546ac1aa8e65d1e7b6b7b36e4f992";
export const ACCRUAL_AUDIT_SHA256 = "5df786bf5f208c24098dc2b44384a495698dabd48d777e61e5835efa8be3088b";
export const FIP20_PREREG_ERAS_QUOTE = "eras by entry date 2015-2019 / 2020-2022 / 2023-2026";
export const ACCRUAL_PREREG_DECISION_QUOTE =
  "Development support only if >=200 trades, pooled arithmetic net excess vs SPY and equal-weight same-sector both >0, lower 95% bootstrap percentile annual cohort mean of sector excess >0, 30 bps and terminal-loss stress both positive vs same-sector, pooled trade PF>=1.2 and worst era PF>=1.0 (eras calendar 2015-19, 2020-25 signal year). 11 annual cohorts few independent observations, no promotion even if pass. Report yearly tables, compounded annual returns, PF gross/net, annual-end drawdown, gross/net/excess and excluded counts. All results exploratory; no holdout claim; no production changes.";

const UNKNOWN = "Unknown";
const SHA256_RE = /^[0-9a-f]{64}$/;
const DISPOSITIONS = Object.freeze([
  "rejected",
  "data_blocked",
  "future_unmeasured",
  "diagnostic_not_actionable",
  "unknown",
]);
const DISPOSITION_LABELS = Object.freeze({
  rejected: "Rejected",
  data_blocked: "Data-blocked",
  future_unmeasured: "Future unmeasured",
  diagnostic_not_actionable: "Diagnostic, not actionable",
  unknown: "Unknown",
});
const ITEM_IDS = Object.freeze([
  "omega2_2x2",
  "cycle2:A1_rs_market",
  "cycle2:A2_rs_industry",
  "cycle2:A3_rs_accel",
  "cycle2:A4_mom_medium",
  "cycle2:A5_near_high",
  "cycle2:B1_eps_accel",
  "cycle2:B2_rev_accel",
  "cycle2:B3_margin",
  "cycle2:C_base",
  "cycle2:C_dur_8_12",
  "cycle2:C_dur_13p",
  "cycle2:C_breakout",
  "cycle2:C_pullback",
  "cycle2:D1_B_and_A",
  "cycle2:D2_plus_C",
  "cycle2:B1_ttm_proxy",
  "cycle2:B1_q_growth",
  "cycle2:B1_q_accel",
  "cycle2:B4_consensus_revisions",
  "cycle2:B5_post_report_surprise",
  "cycle2:D_regime",
  "cycle4_diagnostic",
  "fip20",
  "cash_accrual_quality",
  "lazy_prices",
  "prospective:E1_eps_consensus_surprise",
  "prospective:M1_surprise_plus_confirmation",
  "cycle4:E2_guidance_surprise",
  "cycle4:R1_revision_persistence",
  "cycle4:O1_margin_inflection",
  "cycle4:O2_cashflow_inflection",
  "cycle4:O3_backlog_demand_inflection",
  "cycle4:M2_reaction_persistence",
]);
const TOP_LEVEL_KEYS = Object.freeze([
  "alpha_claim",
  "counts",
  "cross_strategy_ranking",
  "distinct_from_existing_cards",
  "engine_id",
  "gate",
  "items",
  "ledger_quote",
  "mounted_route",
  "no_cross_strategy_ranking",
  "no_new_performance_computation",
  "ok",
  "plugin_live",
  "profitability_claim",
  "promotion",
  "read_only",
  "research_only",
  "schema_id",
  "sources",
  "status",
  "user_facing",
]);
const SOURCE_IDS = Object.freeze([
  "analysis_2x2",
  "edge_preregistration",
  "cycle2_ledger",
  "cycle2_cio_verdict",
  "cycle4_preregistration",
  "cycle4_ledger",
  "cycle4_cio_verdict",
  "e1_m1_amendment",
  "evidence_ledger",
  "signal_edge_ledger",
  "phase1_gate",
  "fip20_prereg",
  "fip20_results",
  "fip20_report",
  "fip20_review",
  "accrual_prereg",
  "accrual_result",
  "accrual_report",
  "accrual_audit",
  "lazy_prices_feasibility",
]);
const REVIEWED_PINS = Object.freeze({
  items_sha256: "24536a86a5f22d64b67de4973c95f780a606784649a92dc2678a6de1bbe17676",
  user_facing_sha256: "d8b76dee2b006d740d9bf81e59e8058e6b631aef06cca51bc9fa044bc844151d",
  sources_sha256: "07a2e3391a2455acbee2319368fe7c535bca37d39ee6e7085c4000b8f7ad8c9c",
  counts: Object.freeze({
    rejected: 18,
    data_blocked: 3,
    future_unmeasured: 8,
    diagnostic_not_actionable: 4,
    unknown: 1,
  }),
});

function escapeHtml(value) {
  return String(value)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function isPlainObject(value) {
  return Boolean(value) && typeof value === "object" && !Array.isArray(value);
}

function html(value, fallback = UNKNOWN) {
  if (value == null || value === "") return escapeHtml(fallback);
  return escapeHtml(String(value));
}

function closed(reason, status = "unavailable") {
  return { ok: false, status, reason };
}

const PYTHON_FLOAT_PATHS = new Set([
  "items.0.measured.cells.0.avg_cost_pct",
  "items.0.measured.cells.0.pf_mean",
  "items.0.measured.cells.0.trades",
  "items.0.measured.cells.0.worst_era_pf",
  "items.0.measured.cells.1.avg_cost_pct",
  "items.0.measured.cells.1.pf_mean",
  "items.0.measured.cells.1.trades",
  "items.0.measured.cells.1.worst_era_pf",
  "items.0.measured.cells.2.avg_cost_pct",
  "items.0.measured.cells.2.pf_mean",
  "items.0.measured.cells.2.trades",
  "items.0.measured.cells.2.worst_era_pf",
  "items.0.measured.cells.3.avg_cost_pct",
  "items.0.measured.cells.3.pf_mean",
  "items.0.measured.cells.3.trades",
  "items.0.measured.cells.3.worst_era_pf",
  "items.1.measured.development_mean_excess_spy",
  "items.1.measured.development_n",
  "items.1.measured.examined_mean_excess_spy",
  "items.1.measured.examined_n",
  "items.1.scope.cost_bps_per_side",
  "items.2.measured.development_mean_excess_spy",
  "items.2.measured.development_n",
  "items.2.measured.examined_mean_excess_spy",
  "items.2.measured.examined_n",
  "items.2.scope.cost_bps_per_side",
  "items.3.measured.development_mean_excess_spy",
  "items.3.measured.development_n",
  "items.3.measured.examined_mean_excess_spy",
  "items.3.measured.examined_n",
  "items.3.scope.cost_bps_per_side",
  "items.4.measured.development_mean_excess_spy",
  "items.4.measured.development_n",
  "items.4.measured.examined_mean_excess_spy",
  "items.4.measured.examined_n",
  "items.4.scope.cost_bps_per_side",
  "items.5.measured.development_mean_excess_spy",
  "items.5.measured.development_n",
  "items.5.measured.examined_mean_excess_spy",
  "items.5.measured.examined_n",
  "items.5.scope.cost_bps_per_side",
  "items.6.measured.development_mean_excess_spy",
  "items.6.measured.development_n",
  "items.6.measured.examined_mean_excess_spy",
  "items.6.measured.examined_n",
  "items.6.scope.cost_bps_per_side",
  "items.7.measured.development_mean_excess_spy",
  "items.7.measured.development_n",
  "items.7.measured.examined_mean_excess_spy",
  "items.7.measured.examined_n",
  "items.7.scope.cost_bps_per_side",
  "items.8.measured.development_mean_excess_spy",
  "items.8.measured.development_n",
  "items.8.measured.examined_mean_excess_spy",
  "items.8.measured.examined_n",
  "items.8.scope.cost_bps_per_side",
  "items.9.measured.development_mean_excess_spy",
  "items.9.measured.development_n",
  "items.9.measured.examined_mean_excess_spy",
  "items.9.measured.examined_n",
  "items.9.scope.cost_bps_per_side",
  "items.10.measured.development_mean_excess_spy",
  "items.10.measured.development_n",
  "items.10.measured.examined_mean_excess_spy",
  "items.10.measured.examined_n",
  "items.10.scope.cost_bps_per_side",
  "items.11.measured.development_mean_excess_spy",
  "items.11.measured.development_n",
  "items.11.measured.examined_mean_excess_spy",
  "items.11.measured.examined_n",
  "items.11.scope.cost_bps_per_side",
  "items.12.measured.development_mean_excess_spy",
  "items.12.measured.development_n",
  "items.12.measured.examined_mean_excess_spy",
  "items.12.measured.examined_n",
  "items.12.scope.cost_bps_per_side",
  "items.13.measured.development_mean_excess_spy",
  "items.13.measured.development_n",
  "items.13.measured.examined_mean_excess_spy",
  "items.13.measured.examined_n",
  "items.13.scope.cost_bps_per_side",
  "items.14.measured.development_mean_excess_spy",
  "items.14.measured.development_n",
  "items.14.measured.examined_mean_excess_spy",
  "items.14.measured.examined_n",
  "items.14.scope.cost_bps_per_side",
  "items.15.measured.development_mean_excess_spy",
  "items.15.measured.development_n",
  "items.15.measured.examined_mean_excess_spy",
  "items.15.measured.examined_n",
  "items.15.scope.cost_bps_per_side",
  "items.16.measured.development_mean_excess_spy",
  "items.16.measured.development_n",
  "items.16.scope.cost_bps_per_side",
  "items.17.measured.development_mean_excess_spy",
  "items.17.measured.development_n",
  "items.17.scope.cost_bps_per_side",
  "items.18.measured.development_mean_excess_spy",
  "items.18.measured.development_n",
  "items.18.scope.cost_bps_per_side",
  "items.22.measured.development_selection_ci_includes_zero",
  "items.22.measured.development_universe_vs_spy",
  "items.22.measured.examined_universe_vs_spy",
  "items.23.measured.low_id_cagr_15bps",
  "items.23.measured.low_id_cagr_30bps",
  "items.23.measured.low_id_cagr_gross",
  "items.23.measured.low_id_fills_15bps",
  "items.23.measured.low_id_marked_daily_drawdown_15bps",
  "items.23.measured.low_id_monthly_pf_15bps",
  "items.23.measured.low_id_unresolved_terminals",
  "items.23.measured.low_minus_high_block95_ci.0",
  "items.23.measured.low_minus_high_block95_ci.1",
  "items.23.measured.low_minus_spy_monthly_excess_15bps",
  "items.23.measured.mom_all_cagr_15bps",
  "items.23.measured.signal_months",
  "items.23.measured.spy_cagr_price",
  "items.24.measured.annual_end_max_drawdown_strategy",
  "items.24.measured.annual_mean_excess_vs_sector",
  "items.24.measured.cagr_equal",
  "items.24.measured.cagr_sector",
  "items.24.measured.cagr_spy",
  "items.24.measured.cagr_strategy",
  "items.24.measured.cohort_2025_sector_net",
  "items.24.measured.cohort_2025_strategy_net",
  "items.24.measured.cohort_count",
  "items.24.measured.coverage_2015_measured",
  "items.24.measured.coverage_2025_measured",
  "items.24.measured.era_pf_2015_2019",
  "items.24.measured.era_pf_2020_2025",
  "items.24.measured.ex_2025_mean_sector_excess_pp",
  "items.24.measured.ex_2025_mean_spy_excess_pp",
  "items.24.measured.gross_pf",
  "items.24.measured.net_pf_15bps",
  "items.24.measured.sector_excess_ci95_annual_bootstrap.0",
  "items.24.measured.sector_excess_ci95_annual_bootstrap.1",
  "items.24.measured.selected_n",
  "items.24.measured.support_rows",
  "items.24.measured.top5_2025_gross_contribution_pp",
  "items.24.measured.unique_selected_tickers",
  "items.25.measured.min_eligible_pair_coverage",
  "items.26.measured.catalyst_journal_rows",
  "items.26.measured.real_events_stored",
  "items.26.scope.cost_bps_per_side",
  "items.27.measured.catalyst_journal_rows",
  "items.27.measured.real_events_stored",
  "items.27.scope.cost_bps_per_side",
]);

function pythonNumber(value, path) {
  if (typeof value !== "number" || !Number.isFinite(value)) return JSON.stringify(value);
  if (PYTHON_FLOAT_PATHS.has(path) && Number.isInteger(value)) return `${value}.0`;
  return JSON.stringify(value);
}

function canonicalJson(value, path = "") {
  if (value === null || typeof value !== "object") {
    return typeof value === "number" ? pythonNumber(value, path) : JSON.stringify(value);
  }
  if (Array.isArray(value)) {
    return `[${value.map((item, index) => canonicalJson(item, path ? `${path}.${index}` : String(index))).join(",")}]`;
  }
  const keys = Object.keys(value).sort();
  return `{${keys
    .map((key) => `${JSON.stringify(key)}:${canonicalJson(value[key], path ? `${path}.${key}` : key)}`)
    .join(",")}}`;
}

function rotr(value, bits) {
  return (value >>> bits) | (value << (32 - bits));
}

function sha256Hex(text) {
  const bytes = new TextEncoder().encode(text);
  const bitLen = bytes.length * 8;
  const withPad = new Uint8Array(((bytes.length + 9 + 63) >> 6) << 6);
  withPad.set(bytes);
  withPad[bytes.length] = 0x80;
  const view = new DataView(withPad.buffer);
  view.setUint32(withPad.length - 4, bitLen >>> 0);
  view.setUint32(withPad.length - 8, Math.floor(bitLen / 0x100000000));
  const k = [
    0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5, 0xd807aa98,
    0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174, 0xe49b69c1, 0xefbe4786,
    0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da, 0x983e5152, 0xa831c66d, 0xb00327c8,
    0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967, 0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13,
    0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85, 0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819,
    0xd6990624, 0xf40e3585, 0x106aa070, 0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a,
    0x5b9cca4f, 0x682e6ff3, 0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7,
    0xc67178f2,
  ];
  let h0 = 0x6a09e667;
  let h1 = 0xbb67ae85;
  let h2 = 0x3c6ef372;
  let h3 = 0xa54ff53a;
  let h4 = 0x510e527f;
  let h5 = 0x9b05688c;
  let h6 = 0x1f83d9ab;
  let h7 = 0x5be0cd19;
  const w = new Uint32Array(64);
  for (let offset = 0; offset < withPad.length; offset += 64) {
    for (let i = 0; i < 16; i += 1) w[i] = view.getUint32(offset + i * 4);
    for (let i = 16; i < 64; i += 1) {
      const s0 = rotr(w[i - 15], 7) ^ rotr(w[i - 15], 18) ^ (w[i - 15] >>> 3);
      const s1 = rotr(w[i - 2], 17) ^ rotr(w[i - 2], 19) ^ (w[i - 2] >>> 10);
      w[i] = (w[i - 16] + s0 + w[i - 7] + s1) >>> 0;
    }
    let a = h0;
    let b = h1;
    let c = h2;
    let d = h3;
    let e = h4;
    let f = h5;
    let g = h6;
    let h = h7;
    for (let i = 0; i < 64; i += 1) {
      const S1 = rotr(e, 6) ^ rotr(e, 11) ^ rotr(e, 25);
      const ch = (e & f) ^ (~e & g);
      const temp1 = (h + S1 + ch + k[i] + w[i]) >>> 0;
      const S0 = rotr(a, 2) ^ rotr(a, 13) ^ rotr(a, 22);
      const maj = (a & b) ^ (a & c) ^ (b & c);
      const temp2 = (S0 + maj) >>> 0;
      h = g;
      g = f;
      f = e;
      e = (d + temp1) >>> 0;
      d = c;
      c = b;
      b = a;
      a = (temp1 + temp2) >>> 0;
    }
    h0 = (h0 + a) >>> 0;
    h1 = (h1 + b) >>> 0;
    h2 = (h2 + c) >>> 0;
    h3 = (h3 + d) >>> 0;
    h4 = (h4 + e) >>> 0;
    h5 = (h5 + f) >>> 0;
    h6 = (h6 + g) >>> 0;
    h7 = (h7 + h) >>> 0;
  }
  return [h0, h1, h2, h3, h4, h5, h6, h7].map((item) => item.toString(16).padStart(8, "0")).join("");
}

export function canonicalAlphaDispositionDigest(value, rootPath = "") {
  return sha256Hex(canonicalJson(value, rootPath));
}

function formatStored(value) {
  if (typeof value !== "number" || !Number.isFinite(value)) return UNKNOWN;
  return String(value);
}

function formatCagr(value) {
  if (typeof value !== "number" || !Number.isFinite(value)) return UNKNOWN;
  return `${value * 100}% (fraction ${value})`;
}

function measuredLine(label, value) {
  return `<li><span>${html(label)}</span> <strong>${html(value)}</strong></li>`;
}

function measuredHtml(item) {
  const measured = item.measured;
  if (measured == null) {
    if (item.disposition === "data_blocked" || item.disposition === "future_unmeasured" || item.disposition === "unknown") {
      return `<p class="rad-unknown">No measured return is stored. Missing is not a zero profit factor.</p>`;
    }
    return `<p class="rad-unknown">${UNKNOWN}</p>`;
  }
  if (!isPlainObject(measured)) return `<p class="rad-unknown">${UNKNOWN}</p>`;
  const lines = [];
  if (item.id === "omega2_2x2" && Array.isArray(measured.cells)) {
    for (const cell of measured.cells) {
      lines.push(
        measuredLine(
          `${cell.cell_id} · ${cell.methodology} · ${cell.clock}`,
          `PF mean ${formatStored(cell.pf_mean)} · worst-era PF ${formatStored(cell.worst_era_pf)} · trades ${formatStored(cell.trades)} · avg cost ${formatStored(cell.avg_cost_pct)}%`,
        ),
      );
    }
    lines.push(measuredLine("Any cell clears both floors", measured.any_cell_clears_floors === true ? "yes" : "no"));
  } else if (item.family === "cycle2" && measured.development_mean_excess_spy != null) {
    lines.push(measuredLine("Development mean excess vs SPY", formatStored(measured.development_mean_excess_spy)));
    lines.push(measuredLine("Development n", formatStored(measured.development_n)));
    lines.push(
      measuredLine(
        "Examined mean excess vs SPY",
        measured.examined_mean_excess_spy == null ? UNKNOWN : formatStored(measured.examined_mean_excess_spy),
      ),
    );
    lines.push(measuredLine("Examined n", measured.examined_n == null ? UNKNOWN : formatStored(measured.examined_n)));
    lines.push(measuredLine("Holdout", "2020–26 is examined only, not a holdout"));
  } else if (item.id === "fip20") {
    const gates = isPlainObject(measured.gates) ? measured.gates : {};
    lines.push(measuredLine("Prereg eras", "2015–19 / 2020–22 / 2023–26"));
    lines.push(measuredLine("Era months from fip20_results", "60 / 36 / 47"));
    lines.push(measuredLine("Prereg quote fip20_prereg", FIP20_PREREG_ERAS_QUOTE));
    lines.push(measuredLine("fip20_prereg SHA-256", FIP20_PREREG_SHA256));
    lines.push(measuredLine("fip20_results SHA-256", FIP20_RESULTS_SHA256));
    lines.push(measuredLine("Gate positive_all_eras_vs_matched_and_spy", gates.positive_all_eras_vs_matched_and_spy === false ? "FAIL" : UNKNOWN));
    lines.push(measuredLine("Gate zero_unknown_terminal", gates.zero_unknown_terminal === false ? "FAIL" : UNKNOWN));
    lines.push(measuredLine("Unknown terminals", formatStored(measured.low_id_unresolved_terminals)));
    lines.push(measuredLine("Monthly PF floor / worst-era PF floor", `${gates.portfolio_pf_mean_floor === true ? "passed" : UNKNOWN} / ${gates.worst_era_pf_floor === true ? "passed" : UNKNOWN}; PF alone is not qualification`));
    lines.push(measuredLine("Low-ID 15 bps CAGR", formatCagr(measured.low_id_cagr_15bps)));
    lines.push(measuredLine("Low-ID 30 bps CAGR", formatCagr(measured.low_id_cagr_30bps)));
    lines.push(measuredLine("Plain momentum 15 bps CAGR", formatCagr(measured.mom_all_cagr_15bps)));
    lines.push(measuredLine("SPY price CAGR, no fee, price-return basis", formatCagr(measured.spy_cagr_price)));
    lines.push(measuredLine("Low-ID monthly PF 15 bps", formatStored(measured.low_id_monthly_pf_15bps)));
    lines.push(measuredLine("Fills / months / unknown terminals", `${formatStored(measured.low_id_fills_15bps)} / ${formatStored(measured.signal_months)} / ${formatStored(measured.low_id_unresolved_terminals)}`));
    lines.push(measuredLine("Matched high-ID block 95% CI", Array.isArray(measured.low_minus_high_block95_ci) ? `[${formatStored(measured.low_minus_high_block95_ci[0])}, ${formatStored(measured.low_minus_high_block95_ci[1])}]` : UNKNOWN));
    lines.push(measuredLine("SPY fee / price basis", "SPY price return stored with no fee; split-adjusted, not dividend-adjusted"));
    lines.push(measuredLine("Price basis", "split-adjusted, not dividend-adjusted; not a total-return series"));
    lines.push(measuredLine("Comparability", "FIP20 price-return CAGR is not comparable to cash-accrual total-return CAGR"));
  } else if (item.id === "cash_accrual_quality") {
    lines.push(measuredLine("Study prereg source", "accrual_prereg"));
    lines.push(measuredLine("accrual_prereg SHA-256", ACCRUAL_PREREG_SHA256));
    lines.push(measuredLine("Study prereg decision quote", ACCRUAL_PREREG_DECISION_QUOTE));
    lines.push(measuredLine("Net PF 15 bps", formatStored(measured.net_pf_15bps)));
    lines.push(measuredLine("Era PF 2015-2019 / 2020-2025", `${formatStored(measured.era_pf_2015_2019)} / ${formatStored(measured.era_pf_2020_2025)}`));
    lines.push(measuredLine("Era PF rounded display", "1.71009 / 3.14016; numeric era PF is not qualification"));
    lines.push(measuredLine("Strategy CAGR, total-return approximation", formatCagr(measured.cagr_strategy)));
    lines.push(measuredLine("SPY CAGR, same-study total-return approximation and fees", formatCagr(measured.cagr_spy)));
    lines.push(measuredLine("Equal-weight CAGR, same study fees", formatCagr(measured.cagr_equal)));
    lines.push(measuredLine("Sector-matched CAGR, static SIC", formatCagr(measured.cagr_sector)));
    const ci = Array.isArray(measured.sector_excess_ci95_annual_bootstrap) ? measured.sector_excess_ci95_annual_bootstrap : [];
    lines.push(measuredLine("Sector-excess bootstrap 95% CI", ci.length === 2 ? `[${formatStored(ci[0])}, ${formatStored(ci[1])}]` : UNKNOWN));
    lines.push(measuredLine("development_pass", measured.development_pass === false ? "false" : UNKNOWN));
    lines.push(measuredLine("Qualification", "no qualification; development_pass false"));
    lines.push(measuredLine("Ex-2025 mean sector excess", `${formatStored(measured.ex_2025_mean_sector_excess_pp)} pp`));
    lines.push(measuredLine("Ex-2025 provenance", `accrual_audit ${ACCRUAL_AUDIT_SHA256}; signed envelope field ex_2025_mean_sector_excess_pp`));
    lines.push(measuredLine("Numeric PF floors cleared", measured.numeric_pf_floors_cleared === true ? "yes, not qualification" : "no"));
    lines.push(measuredLine("Daily drawdown", "not measured"));
    lines.push(measuredLine("Comparability", "cash-accrual total-return CAGR is not comparable to FIP20 price-return SPY CAGR"));
  } else if (item.id === "lazy_prices") {
    lines.push(measuredLine("Raw txt / CIK folders", `${formatStored(measured.raw_txt_files)} / ${formatStored(measured.cik_folders)}`));
    lines.push(measuredLine("Comparable original forms / year-ago pairs", `${formatStored(measured.comparable_original_form_records)} / ${formatStored(measured.year_ago_pairs)}`));
    lines.push(measuredLine("Complete risk-section pairs", formatStored(measured.complete_risk_section_pairs)));
    lines.push(measuredLine("Stored floors", `${formatStored(measured.min_issuers)} issuers, ${formatStored(measured.min_risk_section_pairs)} pairs, ${formatStored(measured.min_quarterly_cohorts)} cohorts, ${formatStored(measured.min_eligible_pair_coverage)} coverage`));
    lines.push(measuredLine("Returns read", "false; this is not a loss and not a win"));
  } else if (item.id === "cycle4_diagnostic") {
    lines.push(measuredLine("Development universe vs SPY", formatStored(measured.development_universe_vs_spy)));
    lines.push(measuredLine("Examined universe vs SPY", formatStored(measured.examined_universe_vs_spy)));
    lines.push(measuredLine("Label", measured.label));
  } else if (item.family === "cycle4_prospective") {
    lines.push(measuredLine("Snapshots", formatStored(measured.snapshot_count)));
    lines.push(measuredLine("Events", formatStored(measured.event_count)));
    lines.push(measuredLine("Receipt-verified snapshots", measured.receipt_verified_snapshots == null ? UNKNOWN : formatStored(measured.receipt_verified_snapshots)));
    lines.push(measuredLine("Receipt-verified unknown reason", measured.receipt_verified_unknown_reason));
    lines.push(measuredLine("Earnings dates stored", `${measured.earliest_earnings_date || UNKNOWN} through ${measured.latest_earnings_date || UNKNOWN}`));
    lines.push(measuredLine("Capture", measured.prospective_capture));
    lines.push(measuredLine("Performance", "56 snapshots / 0 events is not performance and not an empty zero PF"));
    lines.push(measuredLine("Frozen source", "signed report123 envelope; current prospective-readiness audit is a separate surface and is not substituted"));
  } else {
    for (const [key, value] of Object.entries(measured)) {
      lines.push(measuredLine(key, typeof value === "object" ? JSON.stringify(value) : value));
    }
  }
  return `<ul class="rad-measured">${lines.join("")}</ul>`;
}

function scopeHtml(item) {
  const scope = item.scope;
  if (!isPlainObject(scope)) return `<p class="rad-unknown">No study-local cost, period, or basis is stored.</p>`;
  const rows = Object.entries(scope)
    .map(([key, value]) => `<li><span>${html(key)}</span> ${html(Array.isArray(value) ? value.join(", ") : value)}</li>`)
    .join("");
  return `<ul class="rad-scope">${rows}</ul>`;
}

function itemHtml(item) {
  return `<article class="rad-item" data-rad-id="${html(item.id, "")}" data-rad-disposition="${html(item.disposition, "")}">
    <h4>${html(item.id)}</h4>
    <p class="rad-why">${html(item.why)}</p>
    <p class="rad-action"><strong>Evidence gate:</strong> ${html(item.actionable_when, item.id === "cycle2:D_regime" ? "None stored" : UNKNOWN)}</p>
    <p class="rad-holdout">Holdout status: ${html(item.holdout_status)} · promotion ${item.promotion === false ? "false" : UNKNOWN}</p>
    ${item.id === "fip20" ? `<p class="rad-fail">FIP20 FAIL: all-era matched/SPY gate false; zero unknown-terminal gate false; unknown terminals ${html(formatStored(item.measured?.low_id_unresolved_terminals))}. Monthly PF floor passing is not qualification. Eras 2015–19 / 2020–22 / 2023–26 with 60 / 36 / 47 months from fip20_results.</p>` : ""}
    ${item.id === "cash_accrual_quality" ? `<p class="rad-fail">Cash-accrual: development_pass false; era PF ${html(formatStored(item.measured?.era_pf_2015_2019))} / ${html(formatStored(item.measured?.era_pf_2020_2025))} is not qualification. Study thresholds are the signed accrual_prereg decision quote, not the generic promotion gate.</p>` : ""}
    <details class="rad-disclosure">
      <summary tabindex="0">Study-local measured figures, cost, period, basis, and sources</summary>
      ${measuredHtml(item)}
      ${scopeHtml(item)}
      <p>Sources: ${html((item.source_ids || []).join(", "))}</p>
      <p>Stored result: ${html(item.source_result)}</p>
      ${item.unknown_reason ? `<p>Unknown reason: ${html(item.unknown_reason)}</p>` : ""}
    </details>
  </article>`;
}

function sourcesHtml(sources) {
  const rows = sources
    .map(
      (row) => `<li>
        <strong>${html(row.id)}</strong>
        · ${html(row.relpath)}
        · sha256 ${html(row.sha256)}
        · ${html(row.bytes)} bytes
        · ${html(row.source_clock_kind)} ${html(row.source_clock)}
      </li>`,
    )
    .join("");
  return `<details class="rad-disclosure">
    <summary tabindex="0">Pinned source provenance</summary>
    <ul class="rad-sources">${rows}</ul>
  </details>`;
}

function flagsOk(payload) {
  const keys = Object.keys(payload).sort();
  if (keys.length !== TOP_LEVEL_KEYS.length || keys.some((key, index) => key !== TOP_LEVEL_KEYS[index])) return false;
  if (payload.ok !== true || payload.status !== "ok") return false;
  if (payload.schema_id !== ALPHA_DISPOSITION_SCHEMA_ID || payload.engine_id !== ALPHA_DISPOSITION_ENGINE_ID) return false;
  if (payload.promotion !== false || payload.alpha_claim !== false || payload.profitability_claim !== false) return false;
  if (payload.research_only !== true || payload.read_only !== true) return false;
  if (payload.mounted_route !== false) return false;
  if (payload.cross_strategy_ranking != null || payload.no_cross_strategy_ranking !== true) return false;
  if (payload.no_new_performance_computation !== true) return false;
  if (payload.plugin_live !== "regime_v2_only") return false;
  return true;
}

function countsOk(payload) {
  if (!isPlainObject(payload.counts)) return false;
  for (const key of DISPOSITIONS) {
    if (payload.counts[key] !== REVIEWED_PINS.counts[key]) return false;
  }
  return true;
}

function itemsOk(payload) {
  if (!Array.isArray(payload.items) || payload.items.length !== ITEM_IDS.length) return false;
  if (!Array.isArray(payload.user_facing) || payload.user_facing.length !== ITEM_IDS.length) return false;
  const seen = new Set();
  for (let index = 0; index < ITEM_IDS.length; index += 1) {
    const item = payload.items[index];
    const facing = payload.user_facing[index];
    if (!isPlainObject(item) || !isPlainObject(facing)) return false;
    if (item.id !== ITEM_IDS[index] || facing.id !== ITEM_IDS[index]) return false;
    if (seen.has(item.id)) return false;
    seen.add(item.id);
    if (!DISPOSITIONS.includes(item.disposition) || facing.disposition !== item.disposition) return false;
    if (item.promotion !== false || facing.promotion !== false) return false;
    if (typeof item.why !== "string" || !item.why || facing.why !== item.why) return false;
    if (item.id === "cycle2:D_regime") {
      if (item.actionable_when != null || facing.actionable_when != null) return false;
    } else if (typeof item.actionable_when !== "string" || facing.actionable_when !== item.actionable_when) {
      return false;
    }
    if (facing.holdout_status !== item.holdout_status) return false;
    if (!Array.isArray(item.source_ids) || item.source_ids.some((id) => !SOURCE_IDS.includes(id))) return false;
  }
  return true;
}

function sourcesOk(payload) {
  if (!Array.isArray(payload.sources) || payload.sources.length !== SOURCE_IDS.length) return false;
  const expected = {
    fip20_prereg: FIP20_PREREG_SHA256,
    fip20_results: FIP20_RESULTS_SHA256,
    accrual_prereg: ACCRUAL_PREREG_SHA256,
    accrual_result: ACCRUAL_RESULT_SHA256,
    accrual_audit: ACCRUAL_AUDIT_SHA256,
  };
  for (let index = 0; index < SOURCE_IDS.length; index += 1) {
    const row = payload.sources[index];
    if (!isPlainObject(row) || row.id !== SOURCE_IDS[index]) return false;
    if (!SHA256_RE.test(String(row.sha256 || ""))) return false;
    if (typeof row.relpath !== "string" || !row.relpath || row.relpath.includes("..")) return false;
    if (typeof row.bytes !== "number" || row.bytes <= 0) return false;
    if (expected[row.id] && row.sha256 !== expected[row.id]) return false;
  }
  return true;
}

function ledgerOk(payload) {
  const quote = payload.ledger_quote;
  const gate = payload.gate;
  if (!isPlainObject(quote) || !isPlainObject(gate)) return false;
  if (gate.pf_mean !== 1.2 || gate.worst_era_pf !== 1) return false;
  if (quote.plugin_live !== "regime_v2_only" || quote.plugin_live_blocked_for_new_books !== true) return false;
  if (!isPlainObject(quote.promotion_floors) || quote.promotion_floors.pf_mean !== 1.2 || quote.promotion_floors.worst_era_pf !== 1) {
    return false;
  }
  const control = quote.phase1_control_legacy;
  if (!isPlainObject(control) || control.pf_mean !== 1.089 || control.worst_era_pf !== 0.903 || control.sample_status !== "measured") {
    return false;
  }
  return true;
}

function prospectivePinsOk(payload) {
  const e1 = payload.items.find((item) => item.id === "prospective:E1_eps_consensus_surprise");
  const m1 = payload.items.find((item) => item.id === "prospective:M1_surprise_plus_confirmation");
  for (const item of [e1, m1]) {
    if (!item || !isPlainObject(item.measured)) return false;
    if (item.measured.snapshot_count !== 56 || item.measured.event_count !== 0) return false;
    if (item.measured.receipt_verified_snapshots != null) return false;
    if (typeof item.measured.receipt_verified_unknown_reason !== "string" || !item.measured.receipt_verified_unknown_reason) {
      return false;
    }
  }
  return true;
}

function measuredPinsOk(payload) {
  const byId = Object.fromEntries(payload.items.map((item) => [item.id, item]));
  const two = byId.omega2_2x2;
  const primary = two?.measured?.cells?.find((cell) => cell.cell_id === "op_pit_next_open");
  if (!primary || primary.pf_mean !== 0.9551 || primary.worst_era_pf !== 0.7838 || primary.trades !== 5643) return false;
  if (two.measured.any_cell_clears_floors !== false) return false;
  const dur = byId["cycle2:C_dur_8_12"];
  if (!dur || dur.holdout_status !== "examined_not_holdout") return false;
  if (dur.measured.development_mean_excess_spy !== 0.010016210217002238) return false;
  if (dur.measured.examined_mean_excess_spy !== -0.030123007246822906) return false;
  const fip = byId.fip20;
  if (!fip || fip.measured.low_id_cagr_15bps !== 0.04296597691241866) return false;
  if (fip.measured.spy_cagr_price !== 0.11253976375651376) return false;
  if (fip.measured.mom_all_cagr_15bps !== 0.049731675779911555) return false;
  if (fip.measured.low_id_monthly_pf_15bps !== 1.2823600731549676) return false;
  if (fip.measured.low_id_unresolved_terminals !== 4) return false;
  if (fip.scope.price_basis !== "split-adjusted, not dividend-adjusted") return false;
  if (fip.scope.spy_fee !== "SPY price return stored with no fee") return false;
  if (!isPlainObject(fip.measured.gates) || fip.measured.gates.positive_all_eras_vs_matched_and_spy !== false) return false;
  if (fip.measured.gates.zero_unknown_terminal !== false) return false;
  if (fip.measured.gates.portfolio_pf_mean_floor !== true || fip.measured.gates.worst_era_pf_floor !== true) return false;
  const accrual = byId.cash_accrual_quality;
  if (!accrual || accrual.measured.net_pf_15bps !== 2.758275821174648) return false;
  if (accrual.measured.development_pass !== false || accrual.measured.numeric_pf_floors_cleared !== true) return false;
  if (accrual.measured.cagr_strategy !== 0.14222926182970186) return false;
  if (accrual.measured.cagr_spy !== 0.11864897218124315) return false;
  if (accrual.measured.cagr_equal !== 0.12341607818862) return false;
  if (accrual.measured.cagr_sector !== 0.13602743377611382) return false;
  if (accrual.scope.returns !== "vendor total-return adjustment factor approximation") return false;
  if (accrual.scope.drawdown !== "annual-end only; daily portfolio drawdown not measured") return false;
  if (accrual.measured.era_pf_2015_2019 !== 1.7100885411031745) return false;
  if (accrual.measured.era_pf_2020_2025 !== 3.1401623708428104) return false;
  if (accrual.measured.ex_2025_mean_sector_excess_pp !== -0.23116908430532782) return false;
  const lazy = byId.lazy_prices;
  if (!lazy || lazy.measured.raw_txt_files !== 978 || lazy.measured.cik_folders !== 12) return false;
  if (lazy.measured.comparable_original_form_records !== 49 || lazy.measured.year_ago_pairs !== 1) return false;
  if (lazy.measured.complete_risk_section_pairs !== 0) return false;
  if (lazy.scope.returns_read !== false) return false;
  const cycle2 = byId["cycle2:A1_rs_market"];
  if (!cycle2 || cycle2.scope.cost_bps_per_side !== 15 || cycle2.scope.fill !== "next_session_open") return false;
  if (cycle2.scope.primary_horizon_sessions !== 65 || cycle2.scope.universe !== "partial_pit_spell_filtered") return false;
  if (cycle2.scope.benchmark !== "SPY open-to-close excess after costs") return false;
  return true;
}

export function alphaDispositionPath() {
  return "";
}

export function classifyAlphaDispositionPayload(payload) {
  if (!isPlainObject(payload)) return closed("Alpha disposition payload is missing.", "unverified");
  if (payload.schema_id !== ALPHA_DISPOSITION_SCHEMA_ID) {
    return closed("Alpha disposition schema is not reviewed.", "unverified");
  }
  if (payload.ok !== true) {
    return closed(payload.reason || "Alpha disposition is unavailable.", payload.status || "unavailable");
  }
  if (!flagsOk(payload)) {
    return closed("Alpha disposition flags are not the reviewed no-promotion contract.", "unverified");
  }
  if (
    !countsOk(payload) ||
    !itemsOk(payload) ||
    !sourcesOk(payload) ||
    !ledgerOk(payload) ||
    !prospectivePinsOk(payload) ||
    !measuredPinsOk(payload)
  ) {
    return closed("Alpha disposition rows, counts, sources, or prospective pins do not match the reviewed envelope.", "unverified");
  }
  if (canonicalAlphaDispositionDigest(payload.items, "items") !== REVIEWED_PINS.items_sha256) {
    return closed("Alpha disposition item digest does not match the reviewed adapter output.", "unverified");
  }
  if (canonicalAlphaDispositionDigest(payload.user_facing, "user_facing") !== REVIEWED_PINS.user_facing_sha256) {
    return closed("Alpha disposition user-facing digest does not match the reviewed adapter output.", "unverified");
  }
  if (canonicalAlphaDispositionDigest(payload.sources, "sources") !== REVIEWED_PINS.sources_sha256) {
    return closed("Alpha disposition source digest does not match the reviewed adapter output.", "unverified");
  }
  return { ok: true, status: payload.status, reason: null };
}

function closedHtml(reason, status) {
  return `<section class="research-alpha-disposition" data-rad-status="${html(status, "unavailable")}" data-rad-promotion="false">
    <p class="rad-kicker">CIO Brain decision card</p>
    <h3>${html(ALPHA_DISPOSITION_HEADING)}</h3>
    <p class="rad-banner">${html(reason || "Alpha disposition is unavailable.")}</p>
    <p>No qualified alpha. No promotion. No fallback ranking is shown.</p>
  </section>`;
}

export function researchAlphaDispositionHtml(payload) {
  const gate = classifyAlphaDispositionPayload(payload);
  if (!gate.ok) return closedHtml(gate.reason, gate.status);
  const groups = DISPOSITIONS.map((disposition) => {
    const rows = payload.items.filter((item) => item.disposition === disposition);
    return `<section class="rad-group" data-rad-group="${html(disposition, "")}" aria-labelledby="rad-${html(disposition, "")}">
      <h4 id="rad-${html(disposition, "")}">${html(DISPOSITION_LABELS[disposition])} · ${html(String(rows.length))}</h4>
      ${rows.map((item) => itemHtml(item)).join("")}
    </section>`;
  }).join("");
  return `<section class="research-alpha-disposition" data-rad-status="ok" data-rad-promotion="false" data-rad-schema="${html(ALPHA_DISPOSITION_SCHEMA_ID, "")}">
    <p class="rad-kicker">CIO Brain decision card</p>
    <h3>${html(ALPHA_DISPOSITION_HEADING)}</h3>
    <p class="rad-lead">Grouped by disposition, not ranked. Each measured study keeps its own cost, period, and basis. Sector-matched, price SPY, total-return, development, examined, and holdout figures are not interchangeable.</p>
    <p class="rad-banner">No qualified alpha. No promotion. Plugin LIVE stays regime_v2_only. New books stay blocked.</p>
    <div class="rad-kpis">
      <article class="rad-kpi"><span>Qualified alpha</span><strong>none</strong></article>
      <article class="rad-kpi"><span>Promotion</span><strong>false</strong></article>
      <article class="rad-kpi"><span>Rejected</span><strong>${html(String(payload.counts.rejected))}</strong></article>
      <article class="rad-kpi"><span>Data-blocked</span><strong>${html(String(payload.counts.data_blocked))}</strong></article>
      <article class="rad-kpi"><span>Future unmeasured</span><strong>${html(String(payload.counts.future_unmeasured))}</strong></article>
      <article class="rad-kpi"><span>Diagnostic</span><strong>${html(String(payload.counts.diagnostic_not_actionable))}</strong></article>
      <article class="rad-kpi"><span>Unknown</span><strong>${html(String(payload.counts.unknown))}</strong></article>
      <article class="rad-kpi"><span>control_legacy PF mean / worst era</span><strong>1.089 / 0.903</strong></article>
    </div>
    <p>Promotion floors PF mean 1.20 and worst-era PF 1.00 are necessary and not a promotion signature. Empty books are not a profit factor. 2020–26 is examined only. Prospect receipt-verified count is Unknown on the pinned ledger. 56 snapshots / 0 events is not performance and not an empty zero PF.</p>
    <p>Next verification is an evidence gate, not automatic trading. Do not retune rejected thresholds on examined samples.</p>
    ${groups}
    ${sourcesHtml(payload.sources)}
    <p class="rad-signed">Reviewed item digest ${html(REVIEWED_PINS.items_sha256)} · source digest ${html(REVIEWED_PINS.sources_sha256)}</p>
  </section>`;
}
