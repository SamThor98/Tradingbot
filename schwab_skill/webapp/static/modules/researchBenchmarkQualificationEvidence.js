/**
 * Independent SPY benchmark qualification evidence card.
 * Pure HTML. No fetch, no fabricated metrics, no orders, no retune.
 *
 * Host integration (do not edit consumers in this file):
 *   import {
 *     researchBenchmarkQualificationEvidenceHtml,
 *     bindResearchBenchmarkQualificationEvidence,
 *   } from "./modules/researchBenchmarkQualificationEvidence.js";
 *   host.innerHTML = researchBenchmarkQualificationEvidenceHtml(payload);
 *   bindResearchBenchmarkQualificationEvidence(host, handlers);
 * Load `/static/researchBenchmarkQualificationEvidence.css` after readability.css.
 *
 * Expected payload schema_id: research_benchmark_qualification_evidence_v1.
 * Issuer NAV corroboration is not daily market qualification.
 * Promotion, alpha, and certification stay false. Missing values stay blank.
 */

import { escapeHtml } from "./format.js";
import { displayReason } from "./humanize.js";

export const RESEARCH_BENCHMARK_QUALIFICATION_EVIDENCE_SCHEMA_ID =
  "research_benchmark_qualification_evidence_v1";
export const RESEARCH_BENCHMARK_QUALIFICATION_EVIDENCE_CSS_HREF =
  "/static/researchBenchmarkQualificationEvidence.css";
export const RESEARCH_BENCHMARK_QUALIFICATION_EVIDENCE_HEADING =
  "Is the independent SPY daily market benchmark qualified?";

const UNKNOWN = "—";
const PINNED_AS_OF = "2026-12-29";
const PINNED_HASH_COUNT = 18;
const GROWTH_BASE_CLOSE = "2015-01-02";
const FIRST_RETURN_DATE = "2015-01-05";
const GROWTH_END = "2026-12-28";

export const OFFICIAL_EVIDENCE_URLS = Object.freeze([
  "https://www.ssga.com/library-content/products/fund-data/etfs/us/navhist-us-en-spy.xlsx",
  "https://www.ssga.com/library-content/products/fund-data/etfs/us/spdr-etf-historical-distributions.xlsx",
  "https://www.ssga.com/library-content/products/fund-data/etfs/us/spdr-product-data-us-en.xlsx",
  "https://www.ssga.com/library-content/products/fund-data/etfs/us/pdhist-us-en-spy.xlsx",
  "https://www.ssga.com/library-content/products/fund-data/etfs/us/spdr-performance-us-en.xlsx",
  "https://www.ssga.com/library-content/products/factsheets/etfs/us/factsheet-us-en-spy.pdf",
  "https://ftp.nyse.com/Historical%20Data%20Samples/TAQ%20CLOSING%20PRICES/",
  "https://ftp.nyse.com/Historical%20Data%20Samples/TAQ%20CLOSING%20PRICES/EQY_US_ARCA_SUM_CLOSE_20260701.txt",
  "https://ftp.nyse.com/Historical%20Data%20Samples/TAQ%20CLOSING%20PRICES/EQY_US_ARCA_SUM_CLOSE_20260702.txt",
  "https://raw.githubusercontent.com/QuantConnect/Lean/master/Data/equity/usa/factor_files/spy.csv",
  "https://raw.githubusercontent.com/QuantConnect/Lean/master/Data/equity/usa/daily/spy.zip",
  "https://fred.stlouisfed.org/series/SP500",
  "https://fred.stlouisfed.org/graph/fredgraph.csv?id=SP500",
]);

const OFFICIAL_URL_SET = new Set(OFFICIAL_EVIDENCE_URLS);

function isPlainObject(value) {
  return Boolean(value) && typeof value === "object" && !Array.isArray(value);
}

function stringList(value) {
  if (!Array.isArray(value)) return [];
  return value
    .map((item) => (typeof item === "string" || typeof item === "number" ? String(item).trim() : ""))
    .filter(Boolean);
}

function claimFlagsAreFalse(payload) {
  return (
    payload.promotion === false &&
    payload.alpha_claim === false &&
    payload.qualification === false &&
    payload.certification === false &&
    payload.tolerance_waived === false &&
    payload.research_only === true
  );
}

/** Finite measured numbers only. Missing stays unmeasured. Zero stays zero. */
export function measuredNumber(value) {
  if (typeof value === "number") return Number.isFinite(value) ? value : null;
  if (typeof value !== "string") return null;
  const raw = value.trim();
  if (!raw || !/^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:e[+-]?\d+)?$/i.test(raw)) return null;
  const number = Number(raw);
  return Number.isFinite(number) ? number : null;
}

export function measuredInteger(value) {
  if (typeof value === "boolean" || (value && typeof value === "object")) return null;
  if (typeof value === "string" && !/^-?\d+$/.test(value.trim())) return null;
  const number = measuredNumber(value);
  if (number == null || !Number.isSafeInteger(number)) return null;
  return number;
}

export function formatCount(value) {
  const number = measuredInteger(value);
  return number == null ? UNKNOWN : String(number);
}

export function formatPctPoints(value, digits = 2) {
  const number = measuredNumber(value);
  if (number == null) return UNKNOWN;
  return `${number.toFixed(digits)}%`;
}

export function formatClose(value, digits = 2) {
  const number = measuredNumber(value);
  if (number == null) return UNKNOWN;
  return number.toFixed(digits);
}

export function formatUsd(value, digits = 6) {
  const number = measuredNumber(value);
  if (number == null) return UNKNOWN;
  return number.toFixed(digits);
}

/** Exact pinned HTTPS URL only. Host-only, userinfo, and ports are rejected. */
export function officialHref(value) {
  if (typeof value !== "string") return "";
  const raw = value.trim();
  if (!raw || raw !== value) return "";
  try {
    const parsed = new URL(raw);
    if (parsed.protocol !== "https:") return "";
    if (parsed.username || parsed.password || parsed.port) return "";
  } catch {
    return "";
  }
  return OFFICIAL_URL_SET.has(raw) ? raw : "";
}

function linkHtml(url, label) {
  const href = officialHref(url);
  if (!href) return escapeHtml(UNKNOWN);
  return `<a href="${escapeHtml(href)}" rel="noopener noreferrer">${escapeHtml(label || href)}</a>`;
}

function nestedEvidenceIsSound(payload) {
  const nav = payload.nav_economic_corroboration;
  const market = payload.daily_market_qualification;
  const returns = payload.same_window_returns;
  const lean = payload.lean_strict;
  const window = payload.window;
  const hashes = payload.hash_checks;
  const clocks = payload.source_clocks;
  const closes = payload.official_market_closes;
  if (![nav, market, returns, lean, window, hashes, clocks].every(isPlainObject)) return false;
  if (!Array.isArray(closes) || closes.length !== 3 || !closes.every(isPlainObject)) return false;
  if (!Array.isArray(lean.failures) || lean.failures.length !== 12 || !lean.failures.every(isPlainObject)) {
    return false;
  }
  if (!Array.isArray(hashes.files) || hashes.files.length !== PINNED_HASH_COUNT) return false;
  if (payload.as_of !== PINNED_AS_OF) return false;
  if (measuredInteger(hashes.verified) !== PINNED_HASH_COUNT) return false;
  if (measuredInteger(hashes.expected) !== PINNED_HASH_COUNT) return false;
  if (nav.status !== "measured" || nav.measured !== true) return false;
  if (nav.basis !== "issuer_nav_per_share" || nav.qualifies_daily_market !== false) return false;
  if (measuredInteger(nav.post_2021_nav_sessions) !== 1442) return false;
  if (measuredInteger(nav.post_2021_local_sessions) !== 1443) return false;
  if (market.status !== "blocked" || market.qualified !== false) return false;
  if (market.basis !== "secondary_market_close") return false;
  if (measuredInteger(market.confirmed_closes) !== 3) return false;
  if (measuredInteger(market.missing_sessions) !== 1440) return false;
  if (returns.base_close_date !== GROWTH_BASE_CLOSE) return false;
  if (returns.first_return_date !== FIRST_RETURN_DATE || returns.start !== FIRST_RETURN_DATE) return false;
  if (returns.end !== GROWTH_END) return false;
  if (returns.nav_basis !== "issuer_nav") return false;
  if (returns.price_vs_cash_separated !== true) return false;
  if (measuredInteger(lean.matched_distribution_events) !== 25) return false;
  if (measuredInteger(lean.strict_failures) !== 12) return false;
  if (lean.waived !== false || lean.failures_source !== "reviewed_manifest") return false;
  if (lean.freshly_recomputed_from_raw !== false) return false;
  if (closes[2].close_loaded_from !== "pinned_market_flags") return false;
  if (closes[2].freshly_recomputed_from_raw_product_data !== false) return false;
  const fred = clocks.fred_sp500_price;
  if (!isPlainObject(fred)) return false;
  if (fred.status !== "FAILED_NO_BYTES" || fred.successful_receipt !== false) return false;
  if (fred.retrieved_at_utc != null || fred.sha256 != null) return false;
  if (fred.price_only !== true) return false;
  if (!fred.attempted_at_utc) return false;
  for (const name of ["ssga_performance", "ssga_factsheet_spy"]) {
    const row = clocks[name];
    if (!isPlainObject(row) || row.status !== "PINNED_VERIFIED" || row.hash_verified !== true) return false;
  }
  return true;
}

export function classifyBenchmarkQualificationStatus(payload) {
  if (payload == null) return "unknown";
  if (!isPlainObject(payload)) return "invalid";
  if (payload.schema_id !== RESEARCH_BENCHMARK_QUALIFICATION_EVIDENCE_SCHEMA_ID) return "invalid";
  if (payload.status === "unavailable") return "unavailable";
  if (payload.audience === "tenant" || payload.reason === "tenant_fail_closed") return "rejected";
  if (payload.status === "FAIL_CLOSED" || payload.ok === false) return "error";
  if (payload.authorized !== true || payload.audience !== "operator") return "invalid";
  if (!claimFlagsAreFalse(payload)) return "invalid";
  if (payload.as_of !== PINNED_AS_OF) return "invalid";
  if (payload.ok === true && payload.status === "BLOCKED_NOT_QUALIFIED") {
    return nestedEvidenceIsSound(payload) ? "blocked" : "invalid";
  }
  return "unknown";
}

function failClosedBanner(payload, status) {
  const rejected = status === "rejected";
  const reason = rejected
    ? "tenant_access_denied"
    : (isPlainObject(payload) && (payload.reason || payload.detail || payload.error || payload.message)) ||
      (status === "unknown" ? "No independent benchmark evidence is stored." : "Benchmark evidence failed closed.");
  return `<section class="rbqe" data-rbqe-status="${escapeHtml(status)}" data-rbqe-schema="${escapeHtml(
    RESEARCH_BENCHMARK_QUALIFICATION_EVIDENCE_SCHEMA_ID,
  )}" data-rbqe-qualification="false" data-rbqe-promotion="false" data-rbqe-alpha="false">
    <p class="rbqe-kicker">Independent benchmark source evidence</p>
    <h3>${escapeHtml(RESEARCH_BENCHMARK_QUALIFICATION_EVIDENCE_HEADING)}</h3>
    <p class="rbqe-banner" role="alert">${escapeHtml(displayReason(reason) || "Benchmark evidence is unavailable.")}</p>
    <p class="rbqe-limits">NAV corroboration is not market qualification. Not promotion. Not alpha.</p>
  </section>`;
}

function metricCell(label, value) {
  return `<article class="rbqe-kpi"><span>${escapeHtml(label)}</span><strong class="mono-nums">${escapeHtml(
    value,
  )}</strong></article>`;
}

function listHtml(items, emptyLabel) {
  const rows = stringList(items);
  if (!rows.length) return `<p>${escapeHtml(emptyLabel)}</p>`;
  return `<ul>${rows.map((item) => `<li>${escapeHtml(item)}</li>`).join("")}</ul>`;
}

function closesHtml(rows) {
  const body = rows
    .map((row) => {
      return `<tr>
        <td>${escapeHtml(row.date || UNKNOWN)}</td>
        <td class="mono-nums">${escapeHtml(formatClose(row.close))}</td>
        <td>${escapeHtml(row.source || UNKNOWN)}</td>
        <td>${escapeHtml(displayReason(row.close_loaded_from) || row.close_loaded_from || UNKNOWN)}</td>
        <td>${linkHtml(row.url, "Official source")}</td>
      </tr>`;
    })
    .join("");
  return `<div class="rbqe-table-wrap" tabindex="0">
    <table class="rbqe-table">
      <caption>Three official closes. The 2026-12-28 SSGA snapshot close is loaded from pinned market_flags, not freshly recomputed from the product-data workbook.</caption>
      <thead><tr><th scope="col">Date</th><th scope="col">Close</th><th scope="col">Source</th><th scope="col">Loaded from</th><th scope="col">Link</th></tr></thead>
      <tbody>${body}</tbody>
    </table>
  </div>`;
}

function leanHtml(lean) {
  const body = lean.failures
    .map(
      (item) => `<tr>
        <td>${escapeHtml(item.date || UNKNOWN)}</td>
        <td class="mono-nums">${escapeHtml(formatUsd(item.cash_distribution_usd))}</td>
        <td class="mono-nums">${escapeHtml(formatUsd(item.lean_implied_cash_from_factor_usd))}</td>
        <td class="mono-nums">${escapeHtml(formatUsd(item.abs_err))}</td>
      </tr>`,
    )
    .join("");
  return `<section class="rbqe-lean">
    <h4>Strict LEAN cash check</h4>
    <p>Tolerance ${escapeHtml(formatUsd(lean.tolerance_usd, 3))} USD. Matched events ${escapeHtml(
      formatCount(lean.matched_distribution_events),
    )}. Strict failures ${escapeHtml(formatCount(lean.strict_failures))}. Waived: no. Failure rows loaded from the reviewed manifest, not freshly recomputed from raw factor files.</p>
    <div class="rbqe-table-wrap" tabindex="0">
      <table class="rbqe-table">
        <caption>Twelve strict failures remain. One-cent rounding is not a waiver.</caption>
        <thead><tr><th scope="col">Ex-date</th><th scope="col">Issuer cash</th><th scope="col">LEAN implied cash</th><th scope="col">Abs error</th></tr></thead>
        <tbody>${body}</tbody>
      </table>
    </div>
  </section>`;
}

function clockTimeCell(row) {
  if (row.status === "FAILED_NO_BYTES" || row.status === "FAILED_HTTP") {
    return `Attempted ${escapeHtml(row.attempted_at_utc || UNKNOWN)}`;
  }
  return escapeHtml(row.retrieved_at_utc || UNKNOWN);
}

function clocksHtml(clocks) {
  const rows = Object.keys(clocks)
    .sort()
    .map((name) => {
      const row = isPlainObject(clocks[name]) ? clocks[name] : {};
      const hashLabel = row.status === "FAILED_NO_BYTES" ? "no bytes" : row.sha256 || UNKNOWN;
      return `<tr>
        <td>${escapeHtml(name)}</td>
        <td>${clockTimeCell(row)}</td>
        <td>${escapeHtml(row.status || UNKNOWN)}</td>
        <td>${linkHtml(row.url, row.url || UNKNOWN)}</td>
        <td><code>${escapeHtml(hashLabel)}</code></td>
      </tr>`;
    })
    .join("");
  return `<div class="rbqe-table-wrap" tabindex="0" hidden>
    <table class="rbqe-table">
      <caption>Pinned source clocks. FRED SP500 is price-only. The failed FRED attempt is labeled Attempted with status FAILED_NO_BYTES.</caption>
      <thead><tr><th scope="col">Receipt</th><th scope="col">Clock</th><th scope="col">Status</th><th scope="col">Official URL</th><th scope="col">SHA-256</th></tr></thead>
      <tbody>${rows}</tbody>
    </table>
  </div>`;
}

function hashesHtml(hashChecks) {
  const body = hashChecks.files
    .map(
      (item) => `<tr>
        <td>${escapeHtml(item.name || UNKNOWN)}</td>
        <td>${escapeHtml(item.status || UNKNOWN)}</td>
        <td><code>${escapeHtml(item.sha256 || UNKNOWN)}</code></td>
      </tr>`,
    )
    .join("");
  return `<section class="rbqe-hashes" hidden>
    <h4>Pinned SHA-256 receipts</h4>
    <p>Verified ${escapeHtml(formatCount(hashChecks.verified))} of ${escapeHtml(
      formatCount(hashChecks.expected),
    )}. Failed ${escapeHtml(formatCount(hashChecks.failed))}. Missing ${escapeHtml(
      formatCount(hashChecks.missing),
    )}.</p>
    <div class="rbqe-table-wrap" tabindex="0">
      <table class="rbqe-table">
        <caption>Hash mismatch fails closed. Local absolute paths are omitted.</caption>
        <thead><tr><th scope="col">Artifact</th><th scope="col">Status</th><th scope="col">SHA-256</th></tr></thead>
        <tbody>${body}</tbody>
      </table>
    </div>
  </section>`;
}

export function researchBenchmarkQualificationEvidenceHtml(payload) {
  const status = classifyBenchmarkQualificationStatus(payload);
  if (status !== "blocked") return failClosedBanner(payload, status);
  const nav = payload.nav_economic_corroboration;
  const market = payload.daily_market_qualification;
  const returns = payload.same_window_returns;
  return `<section class="rbqe" data-rbqe-status="blocked" data-rbqe-schema="${escapeHtml(
    RESEARCH_BENCHMARK_QUALIFICATION_EVIDENCE_SCHEMA_ID,
  )}" data-rbqe-qualification="false" data-rbqe-promotion="false" data-rbqe-alpha="false" data-rbqe-certification="false">
    <p class="rbqe-kicker">Independent benchmark source evidence</p>
    <h3>${escapeHtml(RESEARCH_BENCHMARK_QUALIFICATION_EVIDENCE_HEADING)}</h3>
    <p class="rbqe-banner" role="status">Daily market qualification is blocked. Issuer NAV corroboration is measured separately. Not promotion. Not alpha. Not certification.</p>
    <p>Target window ${escapeHtml(payload.window.start)} to ${escapeHtml(
      payload.window.end,
    )}. Growth base close ${escapeHtml(returns.base_close_date)} through ${escapeHtml(
      returns.end,
    )}. First return date ${escapeHtml(returns.first_return_date)}.</p>
    <div class="rbqe-kpis">
      ${metricCell("NAV post-2021 sessions", nav.coverage_label || UNKNOWN)}
      ${metricCell("Official market closes", formatCount(market.confirmed_closes))}
      ${metricCell("Session gaps", formatCount(market.missing_sessions))}
      ${metricCell("LEAN strict failures", `${formatCount(payload.lean_strict.strict_failures)} / ${formatCount(payload.lean_strict.matched_distribution_events)}`)}
    </div>
    <section class="rbqe-split">
      <article class="rbqe-card" data-rbqe-basis="issuer_nav">
        <h4>Issuer NAV economic corroboration</h4>
        <p>Basis: ${escapeHtml(nav.basis)}. Distinct from secondary market: yes. Measured ${escapeHtml(
          nav.coverage_label,
        )} post-2021 sessions. Last NAV date ${escapeHtml(nav.nav_last || UNKNOWN)}. Qualifies daily market: no.</p>
      </article>
      <article class="rbqe-card" data-rbqe-basis="secondary_market_close">
        <h4>Daily market qualification</h4>
        <p>Basis: ${escapeHtml(market.basis)}. Status: blocked. ${escapeHtml(
          formatCount(market.confirmed_closes),
        )} official closes. ${escapeHtml(formatCount(market.missing_sessions))} session gaps from ${escapeHtml(
          market.missing_first || UNKNOWN,
        )} to ${escapeHtml(market.missing_last || UNKNOWN)}.</p>
      </article>
    </section>
    <section class="rbqe-returns">
      <h4>Aligned reconstructed growth</h4>
      <p>Base close ${escapeHtml(returns.base_close_date)} through ${escapeHtml(
        returns.end,
      )}. First return ${escapeHtml(returns.first_return_date)}. Price and cash-reinvested stay separate. Market series is local secondary close and remains unqualified after 2021-03-31.</p>
      <div class="rbqe-kpis">
        ${metricCell("NAV price growth", formatPctPoints(returns.nav_price_growth_pct))}
        ${metricCell("NAV cash-reinvested growth", formatPctPoints(returns.nav_cash_reinvested_growth_pct))}
        ${metricCell("Market price growth", formatPctPoints(returns.market_price_growth_pct))}
        ${metricCell("Market cash-reinvested growth", formatPctPoints(returns.market_cash_reinvested_growth_pct))}
      </div>
    </section>
    ${closesHtml(payload.official_market_closes)}
    ${leanHtml(payload.lean_strict)}
    <section class="rbqe-clocks" hidden>
      <h4>Source clocks</h4>
      ${clocksHtml(payload.source_clocks)}
    </section>
    <div hidden>${hashesHtml(payload.hash_checks)}</div>
    <section class="rbqe-limits">
      <h4>Limitations</h4>
      ${listHtml(payload.limitations, "No stored limitations.")}
    </section>
  </section>`;
}

export function bindResearchBenchmarkQualificationEvidence(host, handlers = {}) {
  if (!host || typeof host.addEventListener !== "function") return function unbind() {};
  const onClick = (event) => {
    const target = event?.target;
    if (!target || typeof target.closest !== "function") return;
    const retry = target.closest("[data-rbqe-retry]");
    if (retry && typeof handlers.onRetry === "function") handlers.onRetry();
  };
  host.addEventListener("click", onClick);
  return function unbind() {
    if (typeof host.removeEventListener === "function") host.removeEventListener("click", onClick);
  };
}
