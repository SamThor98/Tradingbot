/**
 * Locked sector total-return diagnostic renderer.
 * Pure HTML. No fetch, no fabricated metrics, no orders, no retune.
 *
 * Host integration (do not edit consumers in this file):
 *   import {
 *     industryTotalReturnEvidenceHtml,
 *     bindIndustryTotalReturnEvidence,
 *   } from "./modules/industryTotalReturnEvidence.js";
 *   host.innerHTML = industryTotalReturnEvidenceHtml(payload);
 *   bindIndustryTotalReturnEvidence(host, handlers);
 *
 * Expected payload schema_id: industry_total_return_evidence_v1.
 * Success requires exact schema, authorized operator audience, and
 * explicit false promotion / profitability / qualification / alpha flags.
 * This view is a failed matched diagnostic. It is not qualification,
 * not promotion, and not alpha. The earlier 178-month price-only
 * Industry baseline is a separate period and was not remeasured here.
 */

import { escapeHtml } from "./format.js";

export const INDUSTRY_TOTAL_RETURN_EVIDENCE_SCHEMA_ID = "industry_total_return_evidence_v1";
export const INDUSTRY_TOTAL_RETURN_EVIDENCE_HEADING =
  "Did issuer cash distributions change the locked 88-month sector momentum diagnostic?";

const UNKNOWN = "Unknown";
const STANDING_LIMITS = Object.freeze([
  "This is a locked matched diagnostic. It is not qualification, not promotion, and not alpha.",
  "Ordered ranked-book list changes are not the same as target-weight or membership changes.",
  "The earlier 178-month price-only Industry baseline is a separate period and was not remeasured here.",
  "Locked spec is 12-month momentum, one skip, 10 bp trading cost, 50 bp annual borrow. No retune.",
  "Missing values stay Unknown. A stored zero stays zero.",
]);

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
    payload.profitability_claim === false &&
    payload.qualification === false &&
    payload.alpha_claim === false &&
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

export function formatSignedPctFromFraction(value, digits = 4) {
  const number = measuredNumber(value);
  if (number == null) return UNKNOWN;
  const pct = number * 100;
  const sign = pct > 0 ? "+" : "";
  return `${sign}${pct.toFixed(digits)}%`;
}

export function formatDrawdownPctFromFraction(value, digits = 4) {
  const number = measuredNumber(value);
  if (number == null) return UNKNOWN;
  return `${(number * 100).toFixed(digits)}%`;
}

export function formatEquity(value, digits = 10) {
  const number = measuredNumber(value);
  if (number == null) return UNKNOWN;
  return number.toFixed(digits);
}

export function classifyIndustryTotalReturnStatus(payload) {
  if (payload == null) return "unknown";
  if (!isPlainObject(payload)) return "invalid";
  if (payload.schema_id !== INDUSTRY_TOTAL_RETURN_EVIDENCE_SCHEMA_ID) return "invalid";
  if (payload.status === "unavailable") return "unavailable";
  if (payload.status === "rejected") return "rejected";
  if (payload.ok === false || payload.status === "invalid") return "error";
  if (payload.authorized !== true || payload.audience !== "operator") return "invalid";
  if (!claimFlagsAreFalse(payload)) return "invalid";
  if (payload.ok === true && payload.status === "diagnostic_not_qualified_no_promotion") return "ok";
  return "unknown";
}

function failClosedBanner(payload, status) {
  const rejected = status === "rejected";
  const reason = rejected
    ? "tenant_access_denied"
    : (isPlainObject(payload) && (payload.reason || payload.detail || payload.error || payload.message)) ||
      (status === "unknown" ? "No locked total-return diagnostic is stored." : "Locked diagnostic failed closed.");
  const safeReason = rejected && isPlainObject(payload) && payload.reason === "invalid_audience"
    ? "invalid_audience"
    : reason;
  return `<section class="itre" data-itre-status="${escapeHtml(status)}" data-itre-schema="${escapeHtml(
    INDUSTRY_TOTAL_RETURN_EVIDENCE_SCHEMA_ID,
  )}">
    <h3>${escapeHtml(INDUSTRY_TOTAL_RETURN_EVIDENCE_HEADING)}</h3>
    <p class="itre-banner" role="alert">${escapeHtml(String(safeReason))}</p>
    <p class="itre-limits">Not qualification. Not promotion. Not alpha. Missing metrics stay Unknown.</p>
  </section>`;
}

function metricCell(label, value) {
  return `<article class="itre-kpi"><span>${escapeHtml(label)}</span><strong class="mono-nums">${escapeHtml(
    value,
  )}</strong></article>`;
}

function bookHtml(title, book) {
  const row = isPlainObject(book) ? book : {};
  return `<section class="itre-book" data-itre-basis="${escapeHtml(row.return_basis || title)}">
    <h4>${escapeHtml(title)}</h4>
    <div class="itre-kpis">
      ${metricCell("Holding months", formatCount(row.n_months))}
      ${metricCell("Net CAGR", formatSignedPctFromFraction(row.cagr_net))}
      ${metricCell("Max drawdown", formatDrawdownPctFromFraction(row.max_drawdown_net))}
      ${metricCell("Ending net equity", formatEquity(row.ending_equity_net))}
    </div>
    <p>Return basis: ${escapeHtml(row.return_basis || UNKNOWN)}. Price basis: ${escapeHtml(
      row.price_basis || UNKNOWN,
    )}.</p>
  </section>`;
}

function priorBaselineHtml(prior) {
  const row = isPlainObject(prior) ? prior : {};
  return `<aside class="itre-prior" data-itre-prior="178">
    <h4>Earlier 178-month price-only Industry baseline</h4>
    <p>${escapeHtml(
      row.note ||
        "Separate earlier period. This loader did not remeasure that baseline. Do not compare windows without matching dates.",
    )}</p>
    <div class="itre-kpis">
      ${metricCell("Holding months", formatCount(row.n_months))}
      ${metricCell("Window start", row.first_holding_date ? String(row.first_holding_date) : UNKNOWN)}
      ${metricCell("Window end", row.last_holding_date ? String(row.last_holding_date) : UNKNOWN)}
    </div>
    <p data-itre-comparable="false" data-itre-remeasured="false">Separate period. Not remeasured by this diagnostic. Not comparable to the locked 88-month matched books.</p>
  </aside>`;
}

function coverageHtml(coverage, receipts) {
  const notes = isPlainObject(coverage) ? coverage : {};
  const rec = isPlainObject(receipts) ? receipts : {};
  const issuerHash = notes.issuer_workbook_sha256 || rec.issuer_workbook_sha256 || UNKNOWN;
  const extractHash = notes.extract_sha256 || rec.extract_sha256 || UNKNOWN;
  const xlyPass = notes.xly_strict_0_006_amount_pass;
  const xlyLabel = xlyPass === false ? "failed" : xlyPass === true ? "passed" : UNKNOWN;
  return `<section class="itre-coverage">
    <h4>Issuer source receipts</h4>
    <p>Issuer workbook SHA-256 <code>${escapeHtml(String(issuerHash))}</code></p>
    <p>Extract SHA-256 <code>${escapeHtml(String(extractHash))}</code></p>
    <p>Issuer rows ${escapeHtml(formatCount(notes.issuer_total_rows))}; retained ${escapeHtml(
      formatCount(notes.candidate_rows),
    )}; quarantined ${escapeHtml(formatCount(notes.excluded_candidate_rows))}; common-panel distributions ${escapeHtml(
      formatCount(notes.common_panel_distribution_rows),
    )}.</p>
    <p>XLY FY25 strict 0.006 USD check: ${escapeHtml(xlyLabel)}. Absolute error ${escapeHtml(
      notes.xly_annual_amount_abs_error_usd == null ? UNKNOWN : String(notes.xly_annual_amount_abs_error_usd),
    )} USD. One-cent sanity is not a waiver.</p>
  </section>`;
}

function listHtml(items, emptyLabel) {
  const rows = stringList(items);
  if (!rows.length) return `<p>${escapeHtml(emptyLabel)}</p>`;
  return `<ul>${rows.map((item) => `<li>${escapeHtml(item)}</li>`).join("")}</ul>`;
}

function receiptsHtml(receipts) {
  if (!isPlainObject(receipts)) {
    return `<p>SHA-256 receipts: ${UNKNOWN}</p>`;
  }
  const artifacts = isPlainObject(receipts.artifact_sha256) ? receipts.artifact_sha256 : {};
  const names = Object.keys(artifacts).sort();
  const rows = names
    .map(
      (name) =>
        `<li><span>${escapeHtml(name)}</span> <code>${escapeHtml(String(artifacts[name] || UNKNOWN))}</code></li>`,
    )
    .join("");
  return `<section class="itre-receipts">
    <h4>Locked SHA-256 receipts</h4>
    <p>Manifest <code>${escapeHtml(String(receipts.manifest_sha256 || UNKNOWN))}</code></p>
    <p>Engine <code>${escapeHtml(String(receipts.engine_sha256 || UNKNOWN))}</code></p>
    <ul>${rows || `<li>${UNKNOWN}</li>`}</ul>
  </section>`;
}

export function industryTotalReturnEvidenceHtml(payload) {
  const status = classifyIndustryTotalReturnStatus(payload);
  if (status !== "ok") return failClosedBanner(payload, status);
  const matched = isPlainObject(payload.matched) ? payload.matched : {};
  const period = isPlainObject(payload.period) ? payload.period : {};
  const spec = isPlainObject(payload.spec) ? payload.spec : {};
  const headline = isPlainObject(matched.headline) ? matched.headline : {};
  const orderOnly = stringList(matched.order_only_holding_dates);
  return `<section class="itre" data-itre-status="ok" data-itre-schema="${escapeHtml(
    INDUSTRY_TOTAL_RETURN_EVIDENCE_SCHEMA_ID,
  )}" data-itre-qualification="false" data-itre-promotion="false" data-itre-alpha="false" data-itre-profit="false">
    <h3>${escapeHtml(INDUSTRY_TOTAL_RETURN_EVIDENCE_HEADING)}</h3>
    <p class="itre-banner" role="status">Failed matched diagnostic. Not qualification. Not promotion. Not alpha. Spec stays locked.</p>
    <p>Period ${escapeHtml(period.first_holding_date || UNKNOWN)} to ${escapeHtml(
      period.last_holding_date || UNKNOWN,
    )}. ${escapeHtml(formatCount(matched.n_months))} holding months.</p>
    <p>${escapeHtml(formatCount(matched.ordered_book_list_changes ?? matched.changed_books))} ordered ranked-book list changes after cash reinvestment. ${escapeHtml(
      formatCount(matched.membership_or_weight_changes),
    )} of those months changed target weights or membership. ${escapeHtml(
      formatCount(orderOnly.length),
    )} months changed rank order only${orderOnly.length ? `: ${escapeHtml(orderOnly.join(", "))}` : ""}.</p>
    <p>Price-only net CAGR ${escapeHtml(
      formatSignedPctFromFraction(headline.price_only_cagr_net ?? matched.price_only?.cagr_net),
    )} versus cash-reinvested ${escapeHtml(
      formatSignedPctFromFraction(headline.cash_reinvested_cagr_net ?? matched.cash_reinvested?.cagr_net),
    )}. Max drawdown ${escapeHtml(
      formatDrawdownPctFromFraction(headline.price_only_max_drawdown_net ?? matched.price_only?.max_drawdown_net),
    )} versus ${escapeHtml(
      formatDrawdownPctFromFraction(
        headline.cash_reinvested_max_drawdown_net ?? matched.cash_reinvested?.max_drawdown_net,
      ),
    )}.</p>
    <div class="itre-matched">
      ${bookHtml("Price-only matched book", matched.price_only)}
      ${bookHtml("Cash-reinvested matched book", matched.cash_reinvested)}
    </div>
    <p>Locked spec: ${escapeHtml(spec.signal || UNKNOWN)}, lookback ${escapeHtml(
      formatCount(spec.lookback),
    )}, skip ${escapeHtml(formatCount(spec.skip))}, trading cost ${escapeHtml(
      formatCount(spec.trading_cost_bps),
    )} bp, annual borrow ${escapeHtml(formatCount(spec.annual_borrow_bps))} bp, as of ${escapeHtml(
      spec.as_of || UNKNOWN,
    )}.</p>
    ${coverageHtml(payload.coverage_notes, payload.receipts)}
    ${priorBaselineHtml(payload.prior_price_only_178)}
    ${receiptsHtml(payload.receipts)}
    <section class="itre-limits">
      <h4>Limitations</h4>
      ${listHtml(payload.limitations, "No stored limitations.")}
      <h4>Standing caveats</h4>
      ${listHtml(payload.caveats && payload.caveats.length ? payload.caveats : STANDING_LIMITS, "No stored caveats.")}
    </section>
  </section>`;
}

export function bindIndustryTotalReturnEvidence(host, handlers = {}) {
  if (!host || typeof host.addEventListener !== "function") return function unbind() {};
  const onClick = (event) => {
    const target = event?.target;
    if (!target || typeof target.closest !== "function") return;
    const retry = target.closest("[data-itre-retry]");
    if (retry && typeof handlers.onRetry === "function") handlers.onRetry();
  };
  host.addEventListener("click", onClick);
  return function unbind() {
    if (typeof host.removeEventListener === "function") host.removeEventListener("click", onClick);
  };
}
