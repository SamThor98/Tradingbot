/**
 * Net income reconciled to the original filings. One view for every reviewed ticker.
 *
 * The panel calls mountReconciledNetIncome(body, ticker, api). Nothing is
 * requested until the operator clicks Load. A payload that fails any check
 * renders as unavailable with its reason, never as zeros.
 */

import { escapeHtml } from "./format.js";
import { state } from "./state.js";

export const RECONCILED_NET_INCOME_SCHEMA = "research_reconciled_net_income_v1";
export const RECONCILED_NET_INCOME_AS_OF = "2026-12-29";
export const RECONCILED_NET_INCOME_PATHS = Object.freeze({
  CAT: "/api/research-desk/reconciled-net-income-operating-history",
  AVGO: "/api/research-desk/reconciled-net-income-operating-history",
  WMT: "/api/research-desk/reconciled-wmt-operating-history",
  CVX: "/api/research-desk/reconciled-cvx-operating-history",
});

const CSS_HREF = "/static/researchReconciledNetIncome.css";
const HOST_SELECTOR = "[data-reconciled-net-income-host]";
const HEADING = "Does reported net income match the filings?";

const STATUS_LABELS = Object.freeze({
  reconciled: "Matches filing",
  xbrl_only: "XBRL only",
  mismatch: "Does not match",
  unavailable: "Unavailable",
});

const REASONS = Object.freeze({
  as_of_not_reviewed_cutoff: "Only the reviewed cutoff date is available.",
  comparison_line_differs: "A comparison line differs between the filing and SEC companyfacts.",
  companyfacts_value_missing: "SEC companyfacts has no value for this filing and period.",
  filing_and_companyfacts_differ: "The filing and SEC companyfacts show different amounts.",
  first_three_quarters_do_not_match_nine_month_total: "The first three quarters do not add up to the nine-month total.",
  line_not_printed_in_filing: "This line is not printed in the filing.",
  original_filing_not_fetched: "The original filing has not been fetched.",
  original_filing_text_not_available_locally: "The original filing text is not available locally.",
  pin_content_mismatch: "The stored evidence no longer matches the reviewed version.",
  pin_missing: "The stored evidence file is missing.",
  q4_component_filing_and_companyfacts_differ: "An amount needed for Q4 differs between the filing and companyfacts.",
  route_not_available: "This dashboard process does not serve the view yet. Restart it to load the route.",
  some_quarters_unavailable: "Some quarters are unavailable.",
  ticker_not_reviewed: "This ticker has not been reviewed.",
});

function reasonText(reason) {
  return REASONS[reason] || String(reason || "No reason was given.");
}

function symbolOf(ticker) {
  return String(ticker || "").trim().toUpperCase();
}

export function reconciledNetIncomePath(ticker) {
  const symbol = symbolOf(ticker);
  if (!Object.hasOwn(RECONCILED_NET_INCOME_PATHS, symbol)) return "";
  return `${RECONCILED_NET_INCOME_PATHS[symbol]}?ticker=${symbol}&as_of=${RECONCILED_NET_INCOME_AS_OF}`;
}

function amountOk(value) {
  return value === null || Number.isSafeInteger(value);
}

/** Recheck a point instead of trusting its status. */
function pointOk(point) {
  if (!point || !Object.hasOwn(STATUS_LABELS, point.status) || !amountOk(point.value)) return false;
  if (!amountOk(point.statement_value) || !amountOk(point.companyfacts_value)) return false;
  const served = point.status === "reconciled" || point.status === "xbrl_only";
  if (served !== (point.value !== null)) return false;
  if (!/^\d{10}-\d{2}-\d{6}$/.test(point.citation?.accession || "")) return false;
  if (point.derived) return derivationOk(point);
  if (point.status === "reconciled") {
    return point.statement_value === point.value && point.companyfacts_value === point.value;
  }
  if (point.status === "xbrl_only") return point.statement_value === null && point.companyfacts_value === point.value;
  return true;
}

function derivationOk(point) {
  const work = point.derivation;
  if (!work || !Array.isArray(work.quarters) || work.quarters.length !== 3) return false;
  const parts = [work.annual, ...work.quarters, work.nine_month];
  if (!parts.every(pointOk)) return false;
  if (point.value === null) return true;
  if (parts.some((part) => part.value === null)) return false;
  if (point.status === "reconciled" && parts.some((part) => part.status !== "reconciled")) return false;
  const sum = work.quarters.reduce((total, part) => total + part.value, 0);
  return sum === work.nine_month.value && work.annual.value - sum === point.value;
}

export function classifyReconciledNetIncome(payload, ticker) {
  const fail = (reason) => ({ ok: false, reason });
  if (!payload || typeof payload !== "object") return fail("response_missing");
  if (payload.schema_id !== RECONCILED_NET_INCOME_SCHEMA) return fail("response_schema_mismatch");
  if (payload.ok !== true) return fail(payload.reason || "unavailable");
  if (
    payload.read_only !== true ||
    payload.research_only !== true ||
    payload.promotion !== false ||
    payload.pit_certified !== false ||
    payload.backtest_eligible !== false
  ) {
    return fail("research_only_flags_missing");
  }
  if (payload.ticker !== symbolOf(ticker) || payload.as_of !== RECONCILED_NET_INCOME_AS_OF) {
    return fail("response_identity_mismatch");
  }
  if (!Array.isArray(payload.quarters) || payload.quarters.length === 0) return fail("quarters_missing");
  if (!Array.isArray(payload.comparison_lines)) return fail("comparison_lines_missing");
  const lines = payload.comparison_lines;
  for (const quarter of payload.quarters) {
    const points = [quarter.net_income, ...lines.map((line) => quarter.comparisons?.[line.line_id])];
    if (!points.every(pointOk)) return fail("quarter_check_failed");
  }
  return { ok: true, reason: "" };
}

/** USD millions. Every reviewed filing reports in whole millions. */
export function formatUsdMillions(value) {
  if (value === null || value === undefined) return "—";
  return (value / 1e6).toLocaleString("en-US", { maximumFractionDigits: 3 });
}

function amountCell(value) {
  return `<td class="rni-num">${escapeHtml(formatUsdMillions(value))}</td>`;
}

/** A blank comparison amount has to say why, or a mismatch looks like a line that was never printed. */
function comparisonCell(point) {
  if (point.value !== null) return amountCell(point.value);
  return `<td class="rni-num">${escapeHtml(formatUsdMillions(null))}<br>${statusHtml(point)}</td>`;
}

function statusHtml(point) {
  const why = point.reason ? ` <small>${escapeHtml(reasonText(point.reason))}</small>` : "";
  return `<span class="rni-status" data-rni-status="${escapeHtml(point.status)}">${escapeHtml(STATUS_LABELS[point.status])}</span>${why}`;
}

function filingLinkHtml(citation) {
  const text = escapeHtml(`${citation.form} ${citation.accession}`);
  if (!String(citation.url || "").startsWith("https://www.sec.gov/Archives/")) return text;
  return `<a href="${escapeHtml(citation.url)}" target="_blank" rel="noopener noreferrer">${text}</a>`;
}

function citationRowHtml(label, part) {
  const cite = part.citation;
  const place = cite.section
    ? `${escapeHtml(cite.section)}<br><small>“${escapeHtml(cite.caption)}”</small>`
    : `Not verified<br><small>XBRL tag ${escapeHtml(cite.tag)}</small>`;
  return `<tr>
    <th scope="row">${escapeHtml(label)}</th>
    <td>${escapeHtml(cite.period.start)} to ${escapeHtml(cite.period.end)}</td>
    ${amountCell(part.statement_value)}
    ${amountCell(part.companyfacts_value)}
    <td>${place}</td>
    <td>${filingLinkHtml(cite)}<br><small>Filed ${escapeHtml(cite.filed)}</small></td>
  </tr>`;
}

function citationRows(quarter) {
  const name = `${quarter.fiscal_period} FY${quarter.fiscal_year}`;
  const point = quarter.net_income;
  if (!point.derived) return citationRowHtml(name, point);
  const work = point.derivation;
  return [
    citationRowHtml(`${name}: full year`, work.annual),
    ...work.quarters.map((part, index) => citationRowHtml(`${name}: less Q${index + 1}`, part)),
    citationRowHtml(`${name}: nine-month check`, work.nine_month),
  ].join("");
}

function tableHtml(label, head, body) {
  return `<div class="rni-scroll" tabindex="0" role="region" aria-label="${escapeHtml(label)}">
    <table class="rni-table"><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table>
  </div>`;
}

function columnHead(labels) {
  return labels.map(([label, numeric]) => `<th scope="col"${numeric ? ' class="rni-num"' : ""}>${escapeHtml(label)}</th>`).join("");
}

function shellHtml(status, body, buttonLabel) {
  const button = buttonLabel
    ? `<p><button type="button" class="btn small secondary" data-rni-load="1">${escapeHtml(buttonLabel)}</button></p>`
    : "";
  return `<section class="rni-root" data-rni-state="${escapeHtml(status)}" aria-labelledby="rniHeading">
    <h3 id="rniHeading">${HEADING}</h3>
    ${body}
    ${button}
  </section>`;
}

export function reconciledNetIncomePendingHtml(ticker) {
  return shellHtml(
    "pending",
    `<p>Compare ${escapeHtml(symbolOf(ticker))} net income with its original 10-Q and 10-K filings, as of ${RECONCILED_NET_INCOME_AS_OF}.</p>`,
    "Load reconciliation",
  );
}

export function reconciledNetIncomeUnavailableHtml(reason) {
  return shellHtml(
    "unavailable",
    `<p role="status"><strong>Unavailable.</strong> ${escapeHtml(reasonText(reason))}</p>`,
    "Try again",
  );
}

function summaryText(payload) {
  // Counted from the rows on screen, so the headline cannot disagree with the table.
  const count = (status) => payload.quarters.filter((quarter) => quarter.net_income.status === status).length;
  const [xbrlOnly, mismatch, unavailable] = ["xbrl_only", "mismatch", "unavailable"].map(count);
  const comparisonMismatch = payload.quarters
    .flatMap((quarter) => payload.comparison_lines.map((line) => quarter.comparisons[line.line_id]))
    .filter((point) => point.status === "mismatch").length;
  const parts = [`${count("reconciled")} of ${payload.quarters.length} quarters match the original filing.`];
  if (xbrlOnly) parts.push(`${xbrlOnly} come from XBRL data only and were not checked against the filing text.`);
  if (mismatch) parts.push(`${mismatch} do not match.`);
  if (unavailable) parts.push(`${unavailable} unavailable.`);
  if (comparisonMismatch) parts.push(`Comparison amounts that do not match: ${comparisonMismatch}.`);
  return parts.join(" ");
}

export function reconciledNetIncomeHtml(payload, ticker) {
  const checked = classifyReconciledNetIncome(payload, ticker);
  if (!checked.ok) return reconciledNetIncomeUnavailableHtml(checked.reason);
  const lines = payload.comparison_lines;
  const mainRows = payload.quarters
    .map((quarter) => {
      const point = quarter.net_income;
      return `<tr>
        <th scope="row">${escapeHtml(`${quarter.fiscal_period} FY${quarter.fiscal_year}`)}<br><small>Ended ${escapeHtml(quarter.end)}</small></th>
        ${amountCell(point.value)}
        <td>${statusHtml(point)}${point.derived && point.value !== null ? " <small>Calculated: full year less Q1 to Q3.</small>" : ""}</td>
        ${lines.map((line) => comparisonCell(quarter.comparisons[line.line_id])).join("")}
      </tr>`;
    })
    .join("");
  const mainHead = columnHead([
    ["Quarter", false],
    [payload.primary_line.label, true],
    ["Check", false],
    ...lines.map((line) => [line.label, true]),
  ]);
  const sourceHead = columnHead([
    ["Quarter", false],
    ["Period", false],
    ["Filing", true],
    ["Companyfacts", true],
    ["Section and line", false],
    ["Source", false],
  ]);
  const definitions = [payload.primary_line, ...lines]
    .map((line) => `<li><strong>${escapeHtml(line.label)}:</strong> ${escapeHtml(line.basis)}.</li>`)
    .join("");
  return shellHtml(
    payload.status,
    `<p>${escapeHtml(payload.identity?.entity_name)} (${escapeHtml(payload.ticker)}), as of ${escapeHtml(payload.as_of)}. USD millions.</p>
    <p role="status"><strong>${escapeHtml(summaryText(payload))}</strong></p>
    ${tableHtml("Net income by quarter", mainHead, mainRows)}
    <details><summary>Net income sources by quarter</summary>
      ${tableHtml("Net income sources by quarter", sourceHead, payload.quarters.map(citationRows).join(""))}
    </details>
    <details><summary>Definitions and limits</summary>
      <ul>${definitions}</ul>
      <ul>${payload.caveats.map((item) => `<li>${escapeHtml(item)}</li>`).join("")}</ul>
    </details>
    <p class="muted">Research only. Not point-in-time data and not eligible for backtests.</p>`,
    "",
  );
}

function ensureCss() {
  if (document.querySelector("link[data-reconciled-net-income-css]")) return;
  const link = document.createElement("link");
  link.rel = "stylesheet";
  link.href = CSS_HREF;
  link.setAttribute("data-reconciled-net-income-css", "1");
  document.head?.appendChild(link);
}

function paint(hostEl, html, load) {
  hostEl.innerHTML = html;
  hostEl.querySelector("[data-rni-load]")?.addEventListener("click", load);
}

/** Add the card for a reviewed ticker. Other tickers, and SaaS tenants, get no card and no request. */
export function mountReconciledNetIncome(body, ticker, api) {
  body?.querySelector(HOST_SELECTOR)?.remove();
  if (state.publicConfig?.saas_mode) return null;
  const path = reconciledNetIncomePath(ticker);
  if (!body || !path) return null;
  ensureCss();
  body.insertAdjacentHTML("beforeend", `<div data-reconciled-net-income-host="1"></div>`);
  const hostEl = body.querySelector(HOST_SELECTOR);
  if (!hostEl) return null;

  async function load() {
    hostEl.innerHTML = shellHtml("loading", `<p role="status">Loading reconciliation…</p>`, "");
    let out;
    try {
      out = await api.get(path, { timeoutMs: 60000 });
    } catch {
      out = null;
    }
    // The panel replaces the host on every ticker change, so a late reply has nowhere to go.
    if (!hostEl.isConnected) return;
    if (out?.ok === true) paint(hostEl, reconciledNetIncomeHtml(out.data, ticker), load);
    else {
      const reason = out?.status === 404 ? "route_not_available" : out?.user_message || out?.error || "Request failed.";
      paint(hostEl, reconciledNetIncomeUnavailableHtml(reason), load);
    }
  }

  paint(hostEl, reconciledNetIncomePendingHtml(ticker), load);
  return hostEl;
}
