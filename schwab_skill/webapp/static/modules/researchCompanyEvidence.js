/**
 * Pure renderers for SEC company evidence: earnings calendar, financing,
 * profit bridge, and annual cash conversion. Strings in, HTML out.
 */

import { htmlText } from "./format.js";

export const COMPANY_VIEWS = [
  { id: "financing", label: "Financing", path: "/api/research-desk/company-financing" },
  { id: "bridge", label: "Profit bridge", path: "/api/research-desk/company-profit-bridge" },
  { id: "cash", label: "Annual cash", path: "/api/research-desk/annual-cash-conversion" },
];
export const CALENDAR_PATH = "/api/research-desk/earnings-calendar";
export const UNIVERSE_PATH = "/api/research-desk/company-evidence-universe";

const GROUP_LABELS = {
  candidate: "Candidates",
  reference: "Reference companies",
  semicap: "Chip equipment",
  filing_intel: "Filing Intelligence",
};

const SESSION_LABELS = {
  before_open: "before the open",
  during_session: "during market hours",
  after_close: "after the close",
};

const REASONS = {
  submissions_missing: "The SEC filing index is not on this machine.",
  submissions_pin_mismatch: "The SEC filing index does not match the reviewed copy.",
  submissions_ticker_mismatch: "The SEC filing index belongs to a different ticker.",
  companyfacts_missing: "The SEC companyfacts file is not on this machine.",
  companyfacts_pin_mismatch: "SEC companyfacts changed since it was reviewed.",
  companyfacts_member_missing: "SEC companyfacts has no entry for this company.",
  tenant_local_reads_forbidden: "Only available on the local operator dashboard.",
  ticker_not_covered: "This company is not covered yet.",
  as_of_after_source_cutoff: "The stored filings end before that date.",
  as_of_in_future: "The date is in the future.",
  invalid_as_of: "The date is not valid.",
  some_companies_unavailable: "Some companies could not be loaded.",
  some_sources_behind_as_of: "Some stored filing indexes end before this date.",
  source_behind_as_of: "The stored filings end before this date.",
  some_periods_unknown: "Some values are unknown. The reasons are in the table.",
  no_earnings_releases_found: "No earnings releases found in the filing index.",
  no_periodic_filings_found: "No quarterly or annual reports found by this date.",
  no_annual_reports_found: "No annual reports found by this date.",
  newer_release_awaiting_periodic_report: "Results are out, but the 10-Q or 10-K is not filed yet.",
  insufficient_release_history: "Not enough past releases to estimate a date.",
  release_history_incomplete: "A past earnings release is missing.",
  reporting_periods_not_consecutive: "The company changed its reporting calendar.",
  release_dates_too_irregular: "Past release dates vary too much.",
  source_too_old_for_window: "The stored filings are too old to say.",
  expected_window_passed_without_release: "The estimated window passed with no release on file.",
  not_reported_in_filing: "Not reported in the filing.",
  conflicting_facts_in_filing: "The filing reports more than one value.",
  related_tags_disagree: "The filing's related tags disagree.",
  debt_parts_do_not_add_up: "The reported debt parts do not add up.",
  debt_parts_may_overlap: "The reported debt parts may overlap.",
  debt_total_not_identifiable: "Total debt cannot be identified.",
  restated_in_later_filing: "A later filing reports a different value.",
  denominator_not_positive: "Not meaningful when the base is zero or negative.",
  prior_year_report_missing: "No matching report from a year earlier.",
  cash_flow_period_not_reported: "No cash flow for this period.",
  unexpected_negative_amount: "The filing reports a negative amount.",
  fiscal_year_start_mismatch: "The values cover different fiscal years.",
};

/** Plain sentence for a reason code. Unmapped codes stay readable and visible. */
export function reasonText(code) {
  if (!code) return "Unknown.";
  const key = String(code);
  if (REASONS[key]) return REASONS[key];
  for (const [prefix, label] of [
    ["revenue_", "Revenue"],
    ["operating_income_", "Operating income"],
  ]) {
    const rest = key.slice(prefix.length);
    if (key.startsWith(prefix) && REASONS[rest]) return `${label}: ${REASONS[rest]}`;
  }
  const words = key.replace(/_/g, " ");
  return `${words.charAt(0).toUpperCase()}${words.slice(1)}.`;
}

/** Compact dollars: $1.23B, -$45.6M, $0. */
export function usdCompact(value) {
  if (typeof value !== "number" || !Number.isFinite(value)) return "—";
  const size = Math.abs(value);
  const sign = value < 0 ? "-" : "";
  const [scale, suffix] = size >= 1e9 ? [1e9, "B"] : size >= 1e6 ? [1e6, "M"] : size >= 1e3 ? [1e3, "K"] : [1, ""];
  const scaled = size / scale;
  const digits = suffix === "" ? 0 : scaled >= 100 ? 1 : 2;
  return `${sign}$${scaled.toFixed(digits)}${suffix}`;
}

function signedUsd(value) {
  return typeof value === "number" && value > 0 ? `+${usdCompact(value)}` : usdCompact(value);
}

function unknownCell(reason) {
  const text = htmlText(reasonText(reason));
  return `<td class="rce-num rce-unknown"><span title="${text}">Unknown</span><span class="visually-hidden">. ${text}</span></td>`;
}

function factCell(fact, format = usdCompact) {
  if (!fact || fact.status !== "measured") return unknownCell(fact?.reason);
  const title = fact.concept ? ` title="${htmlText(fact.concept)}"` : "";
  return `<td class="rce-num"${title}>${htmlText(format(fact.value))}</td>`;
}

function numberCell(value, format) {
  return typeof value === "number" ? `<td class="rce-num">${htmlText(format(value))}</td>` : unknownCell(null);
}

function table(caption, headers, rows) {
  const head = headers
    .map((label, index) => `<th scope="col"${index ? ' class="rce-num"' : ""}>${htmlText(label)}</th>`)
    .join("");
  return `<div class="rce-table-wrap" tabindex="0" role="region" aria-label="${htmlText(caption)}">
    <table class="rce-table"><caption class="visually-hidden">${htmlText(caption)}</caption>
    <thead><tr>${head}</tr></thead><tbody>${rows.join("")}</tbody></table></div>`;
}

function notes(payload) {
  const items = (Array.isArray(payload?.caveats) ? payload.caveats : []).map((item) => `<li>${htmlText(item)}</li>`);
  return items.length ? `<details class="rce-notes"><summary>How to read this</summary><ul>${items.join("")}</ul></details>` : "";
}

function sourceLine(payload) {
  const through = payload?.source?.through;
  const kind = payload?.source?.submissions?.kind === "filing_intel_cache" ? "Filing Intelligence cache" : "reviewed SEC files";
  const tail = through ? `, from ${kind} through ${through}` : "";
  // The company picker can move on without a reload, so the figures name their own company.
  const company = [payload?.ticker, payload?.name].filter(Boolean).join(" · ");
  const head = company ? `<strong>${htmlText(company)}</strong>. ` : "";
  return payload?.as_of ? `<p class="rce-meta">${head}As of ${htmlText(payload.as_of)}${htmlText(tail)}.</p>` : "";
}

export function noticeHtml(message, tone = "unavailable") {
  return `<p class="rce-notice" data-tone="${htmlText(tone)}" role="status">${htmlText(message)}</p>`;
}

function closedHtml(payload) {
  return noticeHtml(`${payload?.ticker ? `${payload.ticker}: unavailable` : "Unavailable"}. ${reasonText(payload?.reason)}`);
}

function isClosed(payload) {
  return !payload || !["ok", "partial"].includes(payload.status);
}

function edgarUrl(cik, accession) {
  if (!/^\d{10}$/.test(String(cik)) || !/^\d{10}-\d{2}-\d{6}$/.test(String(accession))) return "";
  return `https://www.sec.gov/Archives/edgar/data/${Number(cik)}/${accession.replaceAll("-", "")}/${accession}-index.htm`;
}

function filingLink(cik, receipt) {
  const url = edgarUrl(cik, receipt?.accession);
  const label = `${receipt?.form || "Filing"} ${receipt?.filed || ""}`.trim();
  return url ? `<a href="${url}" target="_blank" rel="noopener noreferrer">${htmlText(label)}</a>` : htmlText(label);
}

// --- earnings calendar ------------------------------------------------------

function windowText(row) {
  const next = row.next_window;
  if (row.status !== "ok" && row.status !== "partial") return reasonText(row.reason);
  if (next?.status !== "estimated") return `Unknown. ${reasonText(next?.reason)}`;
  return `${next.start} to ${next.end}`;
}

/** Says when a row's stored filings stop more than a day before the as-of date. */
function staleText(row, asOf) {
  const through = row.source?.through;
  const days = (Date.parse(asOf) - Date.parse(through)) / 86_400_000;
  return days > 1 ? ` (stored filings end ${through})` : "";
}

export function calendarHtml(payload) {
  const rows = Array.isArray(payload?.rows) ? payload.rows : [];
  if (isClosed(payload)) return closedHtml(payload);
  const body = rows.map((row) => {
    // A pending release is newer than every release already matched to a 10-Q or 10-K.
    const last = row.pending_release || (row.releases || []).find((item) => item.released_on);
    const session = SESSION_LABELS[last?.released_session];
    const estimated = row.next_window?.status === "estimated";
    return `<tr><th scope="row"><strong>${htmlText(row.ticker)}</strong> <span class="rce-soft">${htmlText(row.name)}</span></th>
      <td class="${estimated ? "" : "rce-unknown"}">${htmlText(windowText(row))}</td>
      <td>${last ? htmlText(`${last.released_on}${session ? `, ${session}` : ""}${staleText(row, payload.as_of)}`) : "—"}</td></tr>`;
  });
  const partial = payload.status === "partial" ? noticeHtml(reasonText(payload.reason), "partial") : "";
  return `<p class="rce-meta">As of ${htmlText(payload.as_of)}. Windows are estimates, not dates confirmed by the company.</p>
    ${partial}
    <div class="rce-table-wrap" tabindex="0" role="region" aria-label="Earnings calendar">
      <table class="rce-table"><caption class="visually-hidden">Earnings calendar</caption>
      <thead><tr><th scope="col">Company</th><th scope="col">Next release (estimated)</th><th scope="col">Last release</th></tr></thead>
      <tbody>${body.join("")}</tbody></table>
    </div>${notes(payload)}`;
}

// --- company views ----------------------------------------------------------

const OFFERING_LABELS = {
  shelf_registration: "Shelf registration",
  prospectus: "Prospectus (debt or stock)",
  debt_obligation: "New debt obligation",
  unregistered_equity: "Unregistered stock sale",
};

function offeringsHtml(payload) {
  const offerings = payload.offerings;
  if (!offerings) return "";
  const rows = (offerings.rows || []).map(
    (row) => `<li>${filingLink(payload.cik, row)} <span class="rce-soft">${htmlText(
      (row.kinds || []).map((kind) => OFFERING_LABELS[kind] || kind).join(", "),
    )}</span></li>`,
  );
  const partial = offerings.history_complete ? "" : " The stored filing index does not reach back three years.";
  const list = rows.length
    ? `<details class="rce-notes"><summary>Show ${rows.length} filings</summary><ul>${rows.join("")}</ul></details>`
    : "";
  return `<h4>Offering and debt filings</h4>
    <p class="rce-meta">${htmlText(`${offerings.count} since ${offerings.since}.${partial}`)}</p>${list}`;
}

export function financingHtml(payload) {
  if (isClosed(payload)) return closedHtml(payload);
  const balance = payload.rows.map(
    (row) => `<tr><th scope="row" class="rce-period">${htmlText(row.period_end)}</th>${factCell(row.cash)}${factCell(row.debt)}${factCell(
      row.net_debt,
    )}${factCell(row.equity)}<td class="rce-num">${filingLink(payload.cik, row.receipt)}</td></tr>`,
  );
  const flows = payload.rows.map((row) => {
    const flow = row.cash_flow_year_to_date || {};
    const span = flow.start ? `${flow.start} to ${flow.end}` : row.period_end;
    return `<tr><th scope="row" class="rce-period">${htmlText(span)}</th>${factCell(flow.operating_cash_flow)}${factCell(flow.capex)}${factCell(
      flow.debt_raised,
    )}${factCell(flow.debt_repaid)}${factCell(flow.stock_issued)}${factCell(flow.stock_repurchased)}</tr>`;
  });
  return `${sourceLine(payload)}<h4>Balance sheet</h4>
    ${table("Cash, debt, and equity", ["Period end", "Cash", "Debt", "Net debt", "Equity", "Filing"], balance)}
    <h4>Raised and returned, fiscal year to date</h4>
    ${table(
      "Fiscal year-to-date cash flows",
      ["Period", "Operating cash", "Capex", "Debt raised", "Debt repaid", "Stock issued", "Stock bought back"],
      flows,
    )}
    ${offeringsHtml(payload)}${notes(payload)}`;
}

export function bridgeHtml(payload) {
  if (isClosed(payload)) return closedHtml(payload);
  const rows = payload.rows.map((row) => {
    const label = `${row.period_end}${row.fourth_quarter_derived ? " (Q4, derived)" : ""}`;
    if (row.status !== "measured") {
      return `<tr><th scope="row" class="rce-period">${htmlText(label)}</th><td colspan="6" class="rce-unknown">Unknown. ${htmlText(
        reasonText(row.reason),
      )}</td></tr>`;
    }
    const points = (value) => `${value > 0 ? "+" : ""}${(value / 100).toFixed(1)} pts`;
    return `<tr><th scope="row" class="rce-period">${htmlText(label)}</th>${factCell(row.prior_operating_income)}${numberCell(
      row.revenue_effect,
      signedUsd,
    )}${numberCell(row.margin_effect, signedUsd)}${factCell(row.operating_income)}${numberCell(
      row.margin_change_bp,
      points,
    )}<td class="rce-num">${filingLink(payload.cik, row.receipt)}</td></tr>`;
  });
  return `${sourceLine(payload)}
    ${table(
      "Operating income bridge from the same quarter a year earlier",
      ["Quarter end", "Year earlier", "From revenue", "From margin", "Operating income", "Margin change", "Filing"],
      rows,
    )}${notes(payload)}`;
}

export function annualCashHtml(payload) {
  if (isClosed(payload)) return closedHtml(payload);
  const percent = (value) => `${(value * 100).toFixed(1)}%`;
  const rows = payload.rows.map(
    (row) => `<tr><th scope="row" class="rce-period">${htmlText(row.period_end)}</th>${factCell(row.operating_cash_flow)}${factCell(
      row.capex,
    )}${factCell(row.free_cash_flow)}${factCell(row.free_cash_flow_to_revenue, percent)}${factCell(
      row.net_income,
    )}${factCell(row.operating_cash_flow_to_net_income, (value) => `${value.toFixed(2)}x`)}<td class="rce-num">${filingLink(
      payload.cik,
      row.receipt,
    )}</td></tr>`,
  );
  return `${sourceLine(payload)}
    ${table(
      "Annual cash conversion",
      [
        "Fiscal year end",
        "Operating cash",
        "Capex",
        "Free cash flow",
        "Free cash / revenue",
        "Net income",
        "Operating cash / net income",
        "Filing",
      ],
      rows,
    )}${notes(payload)}`;
}

const RENDERERS = { financing: financingHtml, bridge: bridgeHtml, cash: annualCashHtml };

export function companyViewHtml(viewId, payload) {
  const render = RENDERERS[viewId];
  return render ? render(payload) : noticeHtml("Unavailable. Unknown view.");
}

export function companyOptionsHtml(companies) {
  const groups = new Map();
  for (const company of Array.isArray(companies) ? companies : []) {
    const key = String(company.group || "other");
    groups.set(key, [...(groups.get(key) || []), company]);
  }
  return [...groups]
    .map(
      ([group, items]) => `<optgroup label="${htmlText(GROUP_LABELS[group] || group)}">${items
        .map((item) => `<option value="${htmlText(item.ticker)}">${htmlText(`${item.ticker} · ${item.name}`)}</option>`)
        .join("")}</optgroup>`,
    )
    .join("");
}
