/**
 * Quarterly company operating-history renderer.
 * Pure HTML. No fetch, no fabricated filings, no orders.
 *
 * Root integration (do not edit consumers in this file):
 *   import { researchCompanyOperatingHistoryHtml } from "./modules/researchCompanyOperatingHistory.js";
 *   host.innerHTML = researchCompanyOperatingHistoryHtml(payload);
 *
 * Expected payload schema_id: research_company_operating_history_v1.
 * Missing numbers stay Unknown. A stored zero stays zero.
 * Derived quarters stay labeled. Receipts stay visible.
 */

import { escapeHtml } from "./format.js";

export const RESEARCH_COMPANY_OPERATING_HISTORY_HEADING =
  "What did this company actually report, quarter by quarter?";
export const RESEARCH_COMPANY_OPERATING_HISTORY_SCHEMA_ID = "research_company_operating_history_v1";
export const COMPANY_OPERATING_HISTORY_FIXED_AS_OF = "2026-12-29";
export const COMPANY_OPERATING_HISTORY_PATH = "/api/research-desk/company-operating-history";
export const COMPANY_OPERATING_HISTORY_TICKERS = Object.freeze(["AAPL", "NVDA", "CVX"]);
export const COMPANY_OPERATING_HISTORY_CIKS = Object.freeze({
  AAPL: "0000320193",
  NVDA: "0001045810",
  CVX: "0000093410",
});
export const RESEARCH_COMPANY_OPERATING_HISTORY_CSS_HREF = "/static/researchCompanyOperatingHistory.css";
export const UNKNOWN = "Unknown";
export const USD_MILLIONS_TOLERANCE = 1e-6;
export const DRIVER_COLUMNS = Object.freeze([
  ["revenue", "Revenue"],
  ["operating_income", "Operating income"],
  ["operating_margin", "Operating margin"],
  ["net_income", "Net income"],
  ["operating_cash_flow", "Operating cash flow"],
  ["capex", "Capex"],
]);

const DATE_RE = /^(\d{4})-(\d{2})-(\d{2})$/;
const ACCEPTANCE_RE = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})(?:\.\d{1,9})?Z$/;
const ACCN_RE = /^\d{10}-\d{2}-\d{6}$/;

const STANDING_LIMITS = Object.freeze([
  "Latest-vintage SEC companyfacts archive is not a certified point-in-time dataset.",
  "Cutoff is the original filed date. Later restatements do not leak backward.",
  "Filing availability is shown as date-only filingDate and, when present, intraday acceptanceDateTime. Neither is PIT or backtest eligible.",
  "YTD flows are not quarters unless derived from the same fiscal year.",
  "Q4 is annual minus the first three quarters only when fiscal year, units, and source dates cohere.",
  "A comparable nine-month residual is labeled and does not change the derived Q4 value.",
  "Missing values and conflicts stay unknown. Missing is not zero.",
  "No vendor consensus, price recommendation, or alpha claim.",
]);

function isPlainObject(value) {
  return Boolean(value) && typeof value === "object" && !Array.isArray(value);
}

function displayText(value, fallback = UNKNOWN) {
  if (value === null || value === undefined) return fallback;
  if (typeof value === "number" && Number.isFinite(value)) return String(value);
  if (typeof value === "boolean") return value ? "yes" : "no";
  if (typeof value !== "string") return fallback;
  const raw = value.trim();
  return raw ? raw : fallback;
}

function html(value, fallback = UNKNOWN) {
  return escapeHtml(displayText(value, fallback));
}

export function measuredNumber(value) {
  if (typeof value === "number") return Number.isFinite(value) ? value : null;
  if (typeof value !== "string") return null;
  const raw = value.trim();
  if (!raw || !/^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:e[+-]?\d+)?$/i.test(raw)) return null;
  const number = Number(raw);
  return Number.isFinite(number) ? number : null;
}

export function formatMeasured(value, digits = 4) {
  const number = measuredNumber(value);
  if (number == null) return UNKNOWN;
  if (Number.isInteger(number)) return String(number);
  return String(Number(number.toFixed(digits)));
}

function realCalendarDate(year, month, day) {
  const stamp = new Date(Date.UTC(year, month - 1, day));
  return stamp.getUTCFullYear() === year && stamp.getUTCMonth() === month - 1 && stamp.getUTCDate() === day;
}

export function measuredDate(value) {
  if (typeof value !== "string") return "";
  const raw = value.trim();
  const match = DATE_RE.exec(raw);
  if (!match) return "";
  const year = Number(match[1]);
  const month = Number(match[2]);
  const day = Number(match[3]);
  return realCalendarDate(year, month, day) ? raw : "";
}

export function measuredAcceptance(value) {
  if (typeof value !== "string") return "";
  const raw = value.trim();
  const match = ACCEPTANCE_RE.exec(raw);
  if (!match) return "";
  const year = Number(match[1]);
  const month = Number(match[2]);
  const day = Number(match[3]);
  const hour = Number(match[4]);
  const minute = Number(match[5]);
  const second = Number(match[6]);
  if (!realCalendarDate(year, month, day)) return "";
  if (hour > 23 || minute > 59 || second > 59) return "";
  return raw;
}

export function isReviewedOperatingHistoryTicker(ticker) {
  return COMPANY_OPERATING_HISTORY_TICKERS.includes(String(ticker || "").trim().toUpperCase());
}

export function companyOperatingHistoryPath(ticker, asOf) {
  const symbol = String(ticker || "").trim().toUpperCase();
  if (!isReviewedOperatingHistoryTicker(symbol) || asOf !== COMPANY_OPERATING_HISTORY_FIXED_AS_OF) return "";
  return `${COMPANY_OPERATING_HISTORY_PATH}?ticker=${symbol}&as_of=${COMPANY_OPERATING_HISTORY_FIXED_AS_OF}`;
}

export function createCompanyDeskLoadGate() {
  let symbol = "";
  let historyGen = 0;
  let chartGen = 0;
  return {
    begin(nextSymbol) {
      symbol = String(nextSymbol || "")
        .trim()
        .toUpperCase();
      historyGen += 1;
      chartGen += 1;
      return { symbol, historyGen, chartGen };
    },
    invalidate() {
      symbol = "";
      historyGen += 1;
      chartGen += 1;
      return { symbol, historyGen, chartGen };
    },
    current() {
      return { symbol, historyGen, chartGen };
    },
    isCurrent(token) {
      return Boolean(
        token &&
          token.symbol === symbol &&
          token.historyGen === historyGen &&
          token.chartGen === chartGen,
      );
    },
  };
}

function fiscalPeriodOk(value) {
  return value === "Q1" || value === "Q2" || value === "Q3" || value === "Q4";
}

function accessionOk(value) {
  return typeof value === "string" && ACCN_RE.test(value);
}

function aliasesMatch(row) {
  if (row.availability_date_only != null && row.availability_date_only !== "") {
    if (row.availability_date_only !== row.filed) return false;
  }
  if (row.availability_intraday != null && row.availability_intraday !== "") {
    if (!row.accepted_at || row.availability_intraday !== row.accepted_at) return false;
  }
  return true;
}

function inspectOperatingHistoryDates(payload) {
  if (!Array.isArray(payload.quarters) || !Array.isArray(payload.receipts)) {
    return "malformed_quarters";
  }
  const seenPeriod = new Set();
  const seenEnd = new Set();
  for (const row of payload.quarters) {
    if (!isPlainObject(row)) return "malformed_quarters";
    if (!measuredDate(row.start) || !measuredDate(row.end) || row.start > row.end) return "invalid_fiscal_dates";
    if (row.end > payload.as_of) return "fiscal_date_after_cutoff";
    if (!fiscalPeriodOk(row.fiscal_period) || !Number.isInteger(row.fiscal_year)) return "invalid_fiscal_labels";
    const periodKey = `${row.fiscal_year}|${row.fiscal_period}`;
    if (seenPeriod.has(periodKey) || seenEnd.has(row.end)) return "duplicate_quarters";
    seenPeriod.add(periodKey);
    seenEnd.add(row.end);
  }
  for (const row of payload.receipts) {
    if (!isPlainObject(row)) return "malformed_receipts";
    if (!measuredDate(row.filed) || row.filed > payload.as_of) return "invalid_receipt_dates";
    if (row.accepted_at != null && row.accepted_at !== "") {
      const accepted = measuredAcceptance(row.accepted_at);
      if (!accepted) return "invalid_receipt_dates";
      if (accepted.slice(0, 10) > payload.as_of) return "invalid_receipt_dates";
    }
    if (!aliasesMatch(row)) return "availability_alias_mismatch";
    const periodEnd = row.period_end || row.end;
    if (periodEnd && (!measuredDate(periodEnd) || periodEnd > payload.as_of)) return "invalid_receipt_dates";
  }
  return "";
}

export function classifyCompanyOperatingHistoryPayload(payload, expected = {}) {
  if (!isPlainObject(payload)) {
    return { ok: false, reason: "Company operating history is unavailable.", status: "unavailable" };
  }
  if (payload.schema_id !== RESEARCH_COMPANY_OPERATING_HISTORY_SCHEMA_ID) {
    return { ok: false, reason: "invalid_schema", status: "invalid" };
  }
  if (payload.promotion !== false) {
    return { ok: false, reason: "promotion_forbidden", status: "rejected" };
  }
  if (payload.status === "unavailable" || payload.status === "invalid" || payload.status === "rejected") {
    return { ok: false, reason: payload.reason || String(payload.status), status: String(payload.status) };
  }
  if (payload.pit_certified !== false || payload.pit_eligible !== false || payload.backtest_eligible !== false) {
    return { ok: false, reason: "pit_or_backtest_eligibility_forbidden", status: "rejected" };
  }
  if (payload.vintage !== "latest_vintage_non_pit") {
    return { ok: false, reason: "non_pit_vintage_required", status: "rejected" };
  }
  if (payload.audience !== "operator" || payload.authorized !== true || payload.authorization !== "operator") {
    return {
      ok: false,
      reason: payload.reason || "unauthorized",
      status: payload.status === "invalid" ? "invalid" : "unavailable",
    };
  }
  if (payload.source_profile !== "reviewed_live") {
    return { ok: false, reason: "reviewed_live_required", status: "unavailable" };
  }
  if (payload.ok !== true || (payload.status !== "ok" && payload.status !== "partial")) {
    return { ok: false, reason: payload.reason || "ok_or_partial_required", status: "unavailable" };
  }
  if (payload.as_of !== COMPANY_OPERATING_HISTORY_FIXED_AS_OF) {
    return { ok: false, reason: "invalid_as_of", status: "invalid" };
  }
  const ticker = String(payload.ticker || "").trim().toUpperCase();
  if (!isReviewedOperatingHistoryTicker(ticker)) {
    return { ok: false, reason: "ticker_not_reviewed", status: "rejected" };
  }
  if (expected.ticker && ticker !== String(expected.ticker).trim().toUpperCase()) {
    return { ok: false, reason: "response_identity_mismatch", status: "unavailable" };
  }
  if (expected.asOf && payload.as_of !== expected.asOf) {
    return { ok: false, reason: "response_identity_mismatch", status: "unavailable" };
  }
  if (!Array.isArray(payload.quarters) || payload.quarters.length !== 12) {
    return { ok: false, reason: "twelve_quarters_required", status: "unavailable" };
  }
  const identity = isPlainObject(payload.identity) ? payload.identity : null;
  if (!identity || identity.historical_pit !== false || identity.identity_basis !== "latest_known_cik_map") {
    return { ok: false, reason: "latest_known_identity_required", status: "unavailable" };
  }
  if (String(identity.cik || "") !== COMPANY_OPERATING_HISTORY_CIKS[ticker]) {
    return { ok: false, reason: "cik_pin_mismatch", status: "unavailable" };
  }
  const dates = inspectOperatingHistoryDates(payload);
  if (dates) return { ok: false, reason: dates, status: "invalid" };
  return { ok: true, reason: "", status: displayText(payload.status, "unknown").toLowerCase() };
}

function payloadGate(payload) {
  return classifyCompanyOperatingHistoryPayload(payload);
}

function onOrBefore(value, asOf) {
  const clock = measuredDate(value);
  return Boolean(clock) && clock <= asOf;
}

function displayableQuarter(row, asOf) {
  if (!isPlainObject(row)) return false;
  if (!measuredDate(row.start) || !measuredDate(row.end)) return false;
  if (row.end > asOf) return false;
  return true;
}

function jsUsdRaw(field) {
  if (!isPlainObject(field) || field.status !== "measured") return null;
  if (field.raw_unit !== "USD") return null;
  if (typeof field.raw !== "number" || !Number.isFinite(field.raw)) return null;
  return field.raw;
}

function usdMillionsMatch(field, raw) {
  const millions = measuredNumber(field.usd_millions);
  if (millions == null) return false;
  return Math.abs(millions - raw / 1e6) <= USD_MILLIONS_TOLERANCE;
}

function receiptIndex(receipts) {
  const byAccn = new Map();
  if (!Array.isArray(receipts)) return byAccn;
  for (const row of receipts) {
    if (!isPlainObject(row) || !accessionOk(row.accn)) continue;
    if (!byAccn.has(row.accn)) byAccn.set(row.accn, []);
    byAccn.get(row.accn).push(row);
  }
  return byAccn;
}

function provenanceEligible(provenance) {
  if (provenance.pit_eligible === true || provenance.backtest_eligible === true) return false;
  if (provenance.pit_certified === true) return false;
  return true;
}

function provenancePeriodOk(provenance, quarter) {
  if (provenance.start && (!measuredDate(provenance.start) || provenance.start !== quarter.start)) return false;
  if (provenance.end && (!measuredDate(provenance.end) || provenance.end !== quarter.end)) return false;
  if (provenance.fy != null && provenance.fy !== quarter.fiscal_year) return false;
  if (provenance.fp != null && provenance.fp !== quarter.fiscal_period) return false;
  return true;
}

function derivedFieldOk(field, provenance, quarter, kind) {
  if (field.derived !== true) return true;
  if (kind === "operating_margin") {
    return field.derivation === "operating_income/revenue" || Boolean(provenance.numerator_accn && provenance.denominator_accn);
  }
  if (provenance.fy != null && provenance.fy !== quarter.fiscal_year) return false;
  const basis = provenance.derivation_basis || field.derivation_basis || field.derivation;
  if (quarter.fiscal_period === "Q4" && (field.derivation === "derived_q4_annual_minus_first_three" || basis === "annual_minus_first_three")) {
    if (basis !== "annual_minus_first_three" && field.derivation !== "derived_q4_annual_minus_first_three") return false;
    if (provenance.method_switched === true) return false;
    const comps = Array.isArray(provenance.component_accessions) ? provenance.component_accessions : [];
    if (comps.length < 4 || comps.some((accn) => !accessionOk(accn))) return false;
    if (Array.isArray(provenance.component_filed) && provenance.component_filed.some((filed) => !measuredDate(filed))) {
      return false;
    }
    return true;
  }
  if (field.derivation === "derived_ytd_minus_prior_same_fiscal_year" || basis === "derived_ytd_minus_prior_same_fiscal_year") {
    const comps = Array.isArray(provenance.component_accessions) ? provenance.component_accessions : [];
    return comps.length >= 2 && comps.every((accn) => accessionOk(accn));
  }
  return Boolean(field.derivation || basis);
}

function fieldDisplayable(field, asOf, kind, quarter, receiptsByAccn) {
  if (!isPlainObject(field) || field.status !== "measured") return false;
  if (field.pit_eligible === true || field.backtest_eligible === true) return false;
  if (kind === "operating_margin") {
    if (field.raw_unit != null && field.raw_unit !== "decimal") return false;
    if (measuredNumber(field.raw ?? field.value) == null) return false;
  } else {
    const raw = jsUsdRaw(field);
    if (raw == null || !usdMillionsMatch(field, raw)) return false;
  }
  const provenance = isPlainObject(field.provenance) ? field.provenance : null;
  if (!provenance) return false;
  if (!provenanceEligible(provenance)) return false;
  if (!onOrBefore(provenance.filed, asOf)) return false;
  if (provenance.accepted_at != null && provenance.accepted_at !== "" && !measuredAcceptance(provenance.accepted_at)) {
    return false;
  }
  if (!aliasesMatch({ ...provenance, filed: provenance.filed, accepted_at: provenance.accepted_at })) return false;
  const accn = provenance.accn || provenance.numerator_accn;
  if (!accessionOk(accn)) return false;
  if (kind === "operating_margin") {
    if (!accessionOk(provenance.numerator_accn) || !accessionOk(provenance.denominator_accn)) return false;
    const tags = Array.isArray(provenance.component_tags) ? provenance.component_tags : [];
    if (tags.length < 2 || tags.some((tag) => typeof tag !== "string" || !tag)) return false;
  } else if (!provenance.tag || typeof provenance.tag !== "string") {
    return false;
  }
  if (quarter && !provenancePeriodOk(provenance, quarter)) return false;
  if (receiptsByAccn && receiptsByAccn.size) {
    const needed = kind === "operating_margin" ? [provenance.numerator_accn, provenance.denominator_accn] : [accn];
    if (needed.some((item) => !receiptsByAccn.has(item))) return false;
  }
  if (quarter && !derivedFieldOk(field, provenance, quarter, kind)) return false;
  return true;
}

function receiptDisplayable(row, asOf) {
  if (!isPlainObject(row)) return false;
  if (!onOrBefore(row.filed, asOf)) return false;
  if (row.accepted_at != null && row.accepted_at !== "" && !measuredAcceptance(row.accepted_at)) return false;
  if (!aliasesMatch(row)) return false;
  if (row.period_end && !measuredDate(row.period_end) && !measuredDate(row.end)) return false;
  if (row.end && !measuredDate(row.end)) return false;
  if ((row.period_end && row.period_end > asOf) || (row.end && row.end > asOf)) return false;
  if (row.pit_eligible === true || row.backtest_eligible === true) return false;
  return true;
}

function clockHtml(value) {
  const clock = measuredDate(value);
  if (!clock) return `<span class="rcoh-unknown">${UNKNOWN}</span>`;
  return `<time datetime="${escapeHtml(clock)}" title="${escapeHtml(clock)}">${escapeHtml(clock)}</time>`;
}

function availabilityHtml(row) {
  const filed = measuredDate(row.filed);
  const accepted = measuredAcceptance(row.accepted_at);
  const dateOnly =
    row.availability_date_only == null || row.availability_date_only === ""
      ? filed
      : row.availability_date_only === filed
        ? filed
        : "";
  const intra =
    row.availability_intraday == null || row.availability_intraday === ""
      ? accepted
      : row.availability_intraday === accepted
        ? accepted
        : "";
  const basis = displayText(row.availability_basis, intra ? "intraday_acceptance" : "date_only_filing");
  if (!dateOnly && !intra) return `<span class="rcoh-unknown">${UNKNOWN}</span>`;
  const dateBit = dateOnly ? `date-only ${clockHtml(dateOnly)}` : `date-only ${UNKNOWN}`;
  const intraBit = intra
    ? `intraday <time datetime="${escapeHtml(intra)}" title="${escapeHtml(intra)}">${escapeHtml(intra)}</time>`
    : "intraday Unknown";
  return `${dateBit} · ${intraBit} · ${html(basis)} · not PIT/backtest eligible`;
}

function driverValue(field, kind, asOf, quarter, receiptsByAccn) {
  if (!fieldDisplayable(field, asOf, kind, quarter, receiptsByAccn)) return UNKNOWN;
  if (kind === "operating_margin") {
    const ratio = measuredNumber(field.raw ?? field.value);
    return ratio == null ? UNKNOWN : `${formatMeasured(ratio * 100, 2)}%`;
  }
  const raw = jsUsdRaw(field);
  if (raw == null) return UNKNOWN;
  return `${formatMeasured(raw / 1e6)}m`;
}

function driverCell(field, kind, asOf, quarter, receiptsByAccn) {
  const value = driverValue(field, kind, asOf, quarter, receiptsByAccn);
  const displayable = fieldDisplayable(field, asOf, kind, quarter, receiptsByAccn);
  const derived = displayable && field.derived === true;
  const reason = isPlainObject(field) && field.status !== "measured" ? field.reason : "";
  const label = derived ? ` <small class="rcoh-derived">${html(field.derivation, "derived")}</small>` : "";
  const provenance = isPlainObject(field) && isPlainObject(field.provenance) ? field.provenance : null;
  const residual =
    displayable && provenance && provenance.rounding_residual_raw != null && provenance.rounding_residual_raw !== 0
      ? ` <small class="rcoh-residual">basis ${html(provenance.derivation_basis, "annual_minus_first_three")}; nine-month residual ${html(
          provenance.rounding_residual_raw,
        )}; method not switched</small>`
      : "";
  const note = reason ? ` <small class="rcoh-reason">${html(reason)}</small>` : "";
  return `<td class="mono-nums">${html(value)}${label}${residual}${note}</td>`;
}

function receiptLine(field, asOf, kind, quarter, receiptsByAccn) {
  if (!fieldDisplayable(field, asOf, kind, quarter, receiptsByAccn)) {
    return UNKNOWN;
  }
  const p = field.provenance;
  const accnBits = [p.numerator_accn, p.denominator_accn, p.accn].filter(Boolean);
  const bits = [
    p.tag,
    p.form,
    ...accnBits,
    p.filed,
    p.accepted_at,
    p.availability_basis,
    p.derivation_basis,
    p.rounding_residual_raw != null && p.rounding_residual_raw !== 0 ? `residual ${p.rounding_residual_raw}` : "",
    p.start && p.end ? `${p.start}→${p.end}` : p.end,
  ]
    .filter(Boolean)
    .map((item) => displayText(item, ""));
  return bits.length ? bits.join(" · ") : UNKNOWN;
}

function tableHtml(quarters, asOf, receiptsByAccn) {
  const body = quarters
    .map((row) => {
      const period = `${displayText(row.fiscal_period, "")} ${displayText(row.fiscal_year, "")}`.trim();
      return `<tr data-period-end="${html(row.end, "")}" data-fiscal-period="${html(row.fiscal_period, "")}">
        <th scope="row">${html(period || UNKNOWN)}</th>
        <td>${clockHtml(row.start)}</td>
        <td>${clockHtml(row.end)}</td>
        ${DRIVER_COLUMNS.map(([key]) => driverCell(row[key], key, asOf, row, receiptsByAccn)).join("")}
        <td>${html(row.derived === true ? "derived" : "reported")}</td>
      </tr>`;
    })
    .join("");
  return `<p class="rcoh-scroll-hint">Scroll sideways to see all columns.</p>
  <div class="rcoh-table-wrap" tabindex="0" role="region" aria-label="Quarterly operating drivers">
    <table class="rcoh-table">
      <caption>Original 10-Q/10-K prints cut off by filed date. Derived quarters stay labeled. Missing stays Unknown.</caption>
      <thead>
        <tr>
          <th scope="col">Fiscal period</th>
          <th scope="col">Start</th>
          <th scope="col">End</th>
          ${DRIVER_COLUMNS.map(([, label]) => `<th scope="col" class="rcoh-num">${html(label)}</th>`).join("")}
          <th scope="col">Print</th>
        </tr>
      </thead>
      <tbody>${body || `<tr><td colspan="10">No quarterly rows in this payload.</td></tr>`}</tbody>
    </table>
  </div>`;
}

function latestQuarter(quarters) {
  return [...quarters].sort((left, right) => String(right.end || "").localeCompare(String(left.end || "")))[0] || null;
}

function latestProofHtml(row, asOf, receiptsByAccn) {
  if (!row) return "";
  const revenue = row.revenue;
  const proofField = fieldDisplayable(revenue, asOf, "revenue", row, receiptsByAccn) ? revenue : row.net_income;
  const provenance = isPlainObject(proofField) && isPlainObject(proofField.provenance) ? proofField.provenance : {};
  const filed = provenance.filed || "";
  const accepted = provenance.accepted_at || "";
  return `<section class="rcoh-latest" aria-labelledby="rcoh-latest-heading">
    <h3 id="rcoh-latest-heading">Latest quarter and filing proof</h3>
    <p class="rcoh-latest-period">${html(row.fiscal_period)} ${html(row.fiscal_year, "")} ending ${clockHtml(row.end)} · ${html(
      row.derived === true ? "derived" : "reported",
    )}</p>
    <div class="rcoh-kpis">
      <article class="rcoh-kpi"><span>Revenue</span><strong class="mono-nums">${html(
        driverValue(row.revenue, "revenue", asOf, row, receiptsByAccn),
      )}</strong></article>
      <article class="rcoh-kpi"><span>Operating income</span><strong class="mono-nums">${html(
        driverValue(row.operating_income, "operating_income", asOf, row, receiptsByAccn),
      )}</strong></article>
      <article class="rcoh-kpi"><span>Net income</span><strong class="mono-nums">${html(
        driverValue(row.net_income, "net_income", asOf, row, receiptsByAccn),
      )}</strong></article>
      <article class="rcoh-kpi"><span>Operating cash flow</span><strong class="mono-nums">${html(
        driverValue(row.operating_cash_flow, "operating_cash_flow", asOf, row, receiptsByAccn),
      )}</strong></article>
    </div>
    <p class="rcoh-proof">Accession ${html(provenance.accn)} · filed ${clockHtml(filed)} · accepted ${
      measuredAcceptance(accepted)
        ? `<time datetime="${escapeHtml(accepted)}">${escapeHtml(accepted)}</time>`
        : UNKNOWN
    } · date-only filing and intraday acceptance stay distinct · not PIT/backtest eligible</p>
  </section>`;
}

function compactQuarterLabel(row) {
  const period = displayText(row.fiscal_period, "");
  const year = Number.isInteger(row.fiscal_year) ? String(row.fiscal_year).slice(-2) : "";
  return `${period}'${year}`.replace(/^'|'$/g, "") || UNKNOWN;
}

function axisLabel(value) {
  if (value == null) return "";
  return `${formatMeasured(value / 1e6, 0)}m`;
}

function chartHtml(quarters, asOf, receiptsByAccn) {
  const ordered = [...quarters].sort((left, right) => String(left.end || "").localeCompare(String(right.end || "")));
  const series = ordered.map((row) => ({
    label: compactQuarterLabel(row),
    fullLabel: `${displayText(row.fiscal_period, "")} ${displayText(row.fiscal_year, "")}`.trim(),
    revenue: fieldDisplayable(row.revenue, asOf, "revenue", row, receiptsByAccn) ? jsUsdRaw(row.revenue) : null,
    netIncome: fieldDisplayable(row.net_income, asOf, "net_income", row, receiptsByAccn) ? jsUsdRaw(row.net_income) : null,
  }));
  const measured = series.flatMap((item) => [item.revenue, item.netIncome]).filter((value) => value != null);
  const minV = measured.length ? Math.min(0, ...measured) : 0;
  const maxV = measured.length ? Math.max(0, ...measured) : 0;
  const span = maxV - minV || 1;
  const width = 640;
  const height = 220;
  const padL = 58;
  const padR = 10;
  const padT = 14;
  const padB = 34;
  const plotH = height - padT - padB;
  const group = series.length ? (width - padL - padR) / series.length : 0;
  const yFor = (value) => padT + ((maxV - value) / span) * plotH;
  const zeroY = yFor(0);
  const bars = series
    .map((item, index) => {
      const x = padL + index * group;
      const barW = Math.max(group / 2 - 6, 4);
      const revBar =
        item.revenue == null
          ? `<rect class="rcoh-bar-unknown" x="${x + 4}" y="${zeroY - 8}" width="${barW}" height="8"><title>${escapeHtml(
              item.fullLabel,
            )} revenue Unknown</title></rect>`
          : (() => {
              const y = item.revenue >= 0 ? yFor(item.revenue) : zeroY;
              const h = Math.max(Math.abs(yFor(item.revenue) - zeroY), item.revenue === 0 ? 0 : 1);
              return `<rect class="rcoh-bar-revenue" data-rcoh-sign="${item.revenue < 0 ? "negative" : "nonnegative"}" x="${x + 4}" y="${y}" width="${barW}" height="${h}"><title>${escapeHtml(
                item.fullLabel,
              )} revenue ${escapeHtml(formatMeasured(item.revenue, 0))}</title></rect>`;
            })();
      const niBar =
        item.netIncome == null
          ? `<rect class="rcoh-bar-unknown" x="${x + group / 2}" y="${zeroY - 8}" width="${barW}" height="8"><title>${escapeHtml(
              item.fullLabel,
            )} net income Unknown</title></rect>`
          : (() => {
              const y = item.netIncome >= 0 ? yFor(item.netIncome) : zeroY;
              const h = Math.max(Math.abs(yFor(item.netIncome) - zeroY), item.netIncome === 0 ? 0 : 1);
              return `<rect class="rcoh-bar-income" data-rcoh-sign="${item.netIncome < 0 ? "negative" : "nonnegative"}" x="${x + group / 2}" y="${y}" width="${barW}" height="${h}"><title>${escapeHtml(
                item.fullLabel,
              )} net income ${escapeHtml(formatMeasured(item.netIncome, 0))}</title></rect>`;
            })();
      const labelX = x + group / 2;
      return `${revBar}${niBar}<text class="rcoh-axis-label" x="${labelX}" y="${height - 12}" text-anchor="middle">${escapeHtml(
        item.label,
      )}</text>`;
    })
    .join("");
  const axis = `<line class="rcoh-baseline" x1="${padL}" y1="${zeroY}" x2="${width - padR}" y2="${zeroY}"></line>
    <text class="rcoh-axis-label" x="${padL - 6}" y="${yFor(maxV) + 4}" text-anchor="end">${escapeHtml(axisLabel(maxV))}</text>
    <text class="rcoh-axis-label" x="${padL - 6}" y="${zeroY + 4}" text-anchor="end">0</text>
    ${
      minV < 0
        ? `<text class="rcoh-axis-label" x="${padL - 6}" y="${yFor(minV) + 4}" text-anchor="end">${escapeHtml(axisLabel(minV))}</text>`
        : ""
    }`;
  return `<section class="rcoh-chart-section" aria-labelledby="rcoh-chart-heading">
    <h3 id="rcoh-chart-heading">Twelve-quarter revenue and net income</h3>
    <p class="rcoh-chart-legend"><span class="rcoh-swatch rcoh-bar-revenue"></span> Revenue <span class="rcoh-swatch rcoh-bar-income"></span> Net income <span class="rcoh-swatch rcoh-bar-unknown"></span> Unknown</p>
    <div class="rcoh-chart-wrap" tabindex="0" role="region" aria-label="Twelve-quarter operating chart">
      <svg class="rcoh-chart" viewBox="0 0 ${width} ${height}" role="img" aria-label="Signed revenue and net income by quarter. Negative net income plots below the zero baseline. Unknown values stay blank in the table.">${axis}${bars}</svg>
    </div>
  </section>`;
}

function receiptsHtml(payload, quarters, asOf, receiptsByAccn) {
  const receipts = Array.isArray(payload.receipts)
    ? payload.receipts.filter((row) => receiptDisplayable(row, asOf))
    : [];
  const receiptItems = receipts
    .map((row) => {
      return `<li>
        <strong>${html(row.accn)}</strong>
        · filed ${clockHtml(row.filed)}
        · ${availabilityHtml(row)}
        · ${html(row.form)}
        · ${html(row.tag)}
        · ${html(row.fiscal_period)} ending ${clockHtml(row.period_end || row.end)}
        ${row.derived_use === true ? "· used in derived quarter" : ""}
      </li>`;
    })
    .join("");
  const pointItems = quarters
    .map((row) => {
      const lines = DRIVER_COLUMNS.map(([key, label]) => {
        return `<li>${html(label)}: ${html(receiptLine(row[key], asOf, key, row, receiptsByAccn))}</li>`;
      }).join("");
      return `<article class="rcoh-receipt">
        <h4>${html(row.fiscal_period)} ${html(row.fiscal_year, "")} ending ${clockHtml(row.end)}</h4>
        <ul>${lines}</ul>
      </article>`;
    })
    .join("");
  return `<section class="rcoh-section" aria-labelledby="rcoh-receipts">
    <h3 id="rcoh-receipts">Filing receipts</h3>
    <p>Each measured point keeps accession, tag, period, original filed date, and date-only versus intraday availability. Availability is not PIT or backtest eligible. Friday UTC acceptance and Monday filing stay distinct.</p>
    <ul class="rcoh-receipt-list">${receiptItems || `<li>No filing receipts.</li>`}</ul>
    <div class="rcoh-receipts">${pointItems || `<p class="rcoh-unknown">No point receipts.</p>`}</div>
  </section>`;
}

function docsHtml(payload) {
  const caveats = Array.isArray(payload.caveats) && payload.caveats.length ? payload.caveats : STANDING_LIMITS;
  return `<details class="rcoh-docs">
    <summary>Sources, vintage, and limits</summary>
    <ul>${caveats.map((item) => `<li>${html(item)}</li>`).join("")}</ul>
    <p>Vintage: ${html(payload.vintage, "latest_vintage_non_pit")}. Point-in-time certified: ${html(
      payload.pit_certified === true ? "yes" : "no",
    )}. PIT eligible: no. Backtest eligible: no.</p>
  </details>`;
}

function closedHtml(reason, status) {
  const safeStatus = displayText(status, "unavailable").toLowerCase();
  return `<div class="research-company-operating-history" data-rcoh-status="${escapeHtml(safeStatus)}">
    <header class="rcoh-hero">
      <p class="rcoh-kicker">APEX Company Operating History</p>
      <h2>${html(RESEARCH_COMPANY_OPERATING_HISTORY_HEADING)}</h2>
      <p class="rcoh-lead">Historical quarterly revenue, operating margin, net income, operating cash flow, and capex from local SEC companyfacts.</p>
      <p class="rcoh-banner" data-rcoh-banner="${escapeHtml(safeStatus)}">${html(reason || "Company operating history is unavailable.")}</p>
    </header>
    ${docsHtml({})}
  </div>`;
}

export function companyOperatingHistoryLoadingHtml() {
  return `<div class="research-company-operating-history" data-rcoh-status="loading" aria-busy="true">
    <p class="rcoh-kicker">APEX Company Operating History</p>
    <h2>${html(RESEARCH_COMPANY_OPERATING_HISTORY_HEADING)}</h2>
    <p data-research-desk-loading>Loading reviewed quarterly operating history…</p>
  </div>`;
}

export function companyOperatingHistoryUnsupportedHtml(ticker) {
  return `<div class="research-company-operating-history" data-rcoh-status="unverified" role="status">
    <p class="rcoh-kicker">APEX Company Operating History</p>
    <h2>${html(RESEARCH_COMPANY_OPERATING_HISTORY_HEADING)}</h2>
    <p>${html(ticker || "This ticker")} is not yet verified for operating history. Reviewed coverage is AAPL, NVDA, and CVX as of ${html(
      COMPANY_OPERATING_HISTORY_FIXED_AS_OF,
    )}.</p>
    <p class="muted">Not yet verified is not a measured zero. No fallback quarters are shown.</p>
  </div>`;
}

export function companyOperatingHistoryUpgradeHtml() {
  return `<div class="research-company-operating-history" data-rcoh-status="upgrade" role="status">
    <p class="rcoh-kicker">APEX Company Operating History</p>
    <h2>${html(RESEARCH_COMPANY_OPERATING_HISTORY_HEADING)}</h2>
    <p>This dashboard backend is an older deployment and does not expose GET /api/research-desk/company-operating-history.</p>
    <p class="muted">No fallback filings are shown.</p>
  </div>`;
}

export function companyOperatingHistoryUnavailableHtml(reason) {
  return closedHtml(reason || "Company operating history is unavailable.", "unavailable");
}

export function researchCompanyOperatingHistoryHtml(payload) {
  const gate = payloadGate(payload);
  if (!gate.ok) return closedHtml(gate.reason, gate.status);
  const data = payload;
  const status = displayText(data.status, "unknown").toLowerCase();
  const asOf = measuredDate(data.as_of);
  const quarters = Array.isArray(data.quarters)
    ? data.quarters.filter((row) => displayableQuarter(row, asOf)).slice(0, 12)
    : [];
  const receiptsByAccn = receiptIndex(data.receipts);
  const identity = isPlainObject(data.identity) ? data.identity : {};
  const banner =
    "Latest-vintage companyfacts operating history. Identity is latest-known, not historical point-in-time. Original filed-date cutoff. Not consensus, not a recommendation, not alpha, and not a promotion.";
  return `<div class="research-company-operating-history" data-rcoh-status="${escapeHtml(status)}">
    <header class="rcoh-hero">
      <p class="rcoh-kicker">APEX Company Operating History</p>
      <h2>${html(RESEARCH_COMPANY_OPERATING_HISTORY_HEADING)}</h2>
      <p class="rcoh-lead">${html(identity.entity_name || data.ticker)} · CIK ${html(identity.cik)} · identity latest-known, not historical PIT</p>
      <p class="rcoh-banner" data-rcoh-banner="${escapeHtml(status)}">${banner}</p>
      <p class="rcoh-asof">As of ${clockHtml(data.as_of)} · ${html(String(quarters.length))} quarters · vintage ${html(
        data.vintage,
        "latest_vintage_non_pit",
      )}</p>
    </header>
    <div class="rcoh-kpis">
      <article class="rcoh-kpi"><span>Ticker</span><strong>${html(data.ticker)}</strong></article>
      <article class="rcoh-kpi"><span>Quarters</span><strong class="mono-nums">${html(formatMeasured(quarters.length, 0))}</strong></article>
      <article class="rcoh-kpi"><span>As-of cutoff</span><strong>${html(measuredDate(data.as_of) || UNKNOWN)}</strong></article>
      <article class="rcoh-kpi"><span>PIT certified</span><strong>no</strong></article>
      <article class="rcoh-kpi"><span>PIT / backtest eligible</span><strong>no</strong></article>
    </div>
    ${latestProofHtml(latestQuarter(quarters), asOf, receiptsByAccn)}
    ${chartHtml(quarters, asOf, receiptsByAccn)}
    ${tableHtml(quarters, asOf, receiptsByAccn)}
    ${receiptsHtml(data, quarters, asOf, receiptsByAccn)}
    ${docsHtml(data)}
  </div>`;
}
