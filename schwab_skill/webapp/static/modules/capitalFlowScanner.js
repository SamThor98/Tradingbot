/**
 * Ranked Pillar 1 capital-flow table. Read-only local bars.
 * Click-through links feed Ready Bench (Filings) and Research Briefs.
 */

import { escapeHtml, safeText } from "./format.js";
import { tickerHubAnchor } from "./tickerHub.js";

function fmtNum(value, digits = 2) {
  const number = Number(value);
  if (!Number.isFinite(number)) return "";
  return number.toFixed(digits);
}

function tickerLinks(ticker) {
  const symbol = escapeHtml(safeText(ticker || ""));
  const raw = encodeURIComponent(String(ticker || "").trim().toUpperCase());
  if (!raw) return symbol;
  return `${tickerHubAnchor(ticker, safeText(ticker || ""))}
    <span class="capital-flow-links">
      <a href="?screen=research&amp;section=filings&amp;ticker=${raw}" data-research-ticker="${symbol}" data-capital-flow-bench="${symbol}">Ready Bench</a>
      <a href="?screen=research&amp;section=brief&amp;ticker=${raw}" data-research-tab-link="brief">Research Brief</a>
    </span>`;
}

export function capitalFlowScannerView(envelope) {
  if (!envelope || envelope.ok === false) {
    return {
      state: "error",
      headline: "Capital-flow scan failed.",
      detail: safeText(envelope?.error || envelope?.user_message || ""),
      retry: true,
      rows: [],
      asOf: null,
    };
  }
  const data = envelope.data && typeof envelope.data === "object" ? envelope.data : {};
  const rows = Array.isArray(data.rows) ? data.rows : [];
  if (data.status === "unrun" || (!rows.length && data.status !== "ok" && data.status !== "empty" && data.status !== "running")) {
    return {
      state: "empty",
      headline: "",
      detail: "",
      retry: false,
      rows: [],
      asOf: data.as_of || null,
      nextNightly: data.next_nightly_ct || null,
    };
  }
  if (!rows.length) {
    return {
      state: "empty",
      headline: data.status === "running" ? "Scan already running." : "",
      detail: "",
      retry: false,
      rows: [],
      asOf: data.as_of || null,
      nextNightly: data.next_nightly_ct || null,
    };
  }
  return {
    state: "success",
    headline: `${rows.length} ranked names`,
    detail: "",
    retry: false,
    rows,
    asOf: data.as_of || null,
    nextNightly: data.next_nightly_ct || null,
    scoredCount: Number(data.scored_count) || rows.length,
  };
}

export function renderCapitalFlowTable(rows) {
  const list = Array.isArray(rows) ? rows : [];
  if (!list.length) return "";
  const body = list
    .map((row) => {
      return `<tr>
        <td>${tickerLinks(row?.ticker)}</td>
        <td class="mono-nums">${escapeHtml(safeText(row?.pillar1_score ?? ""))}</td>
        <td class="mono-nums">${escapeHtml(fmtNum(row?.flow_score, 1))}</td>
        <td class="mono-nums">${escapeHtml(fmtNum(row?.up_down_vol_ratio_20d))}</td>
        <td class="mono-nums">${escapeHtml(fmtNum(row?.up_down_vol_ratio_50d))}</td>
        <td class="mono-nums">${escapeHtml(fmtNum(row?.up_vol_vs_50d_avg))}</td>
        <td class="mono-nums">${escapeHtml(safeText(row?.accum_days_20d ?? ""))}${row?.accum_days_50d != null ? ` / ${escapeHtml(safeText(row.accum_days_50d))}` : ""}</td>
        <td class="mono-nums">${escapeHtml(safeText(row?.absorbed_levels_count ?? ""))}</td>
        <td class="mono-nums">${escapeHtml(safeText(row?.as_of ?? ""))}</td>
      </tr>`;
    })
    .join("");
  return `<table class="capital-flow-table">
    <caption class="visually-hidden">Ranked capital-flow universe, read only</caption>
    <thead>
      <tr>
        <th>Ticker</th>
        <th>Pillar 1 Score 1-5</th>
        <th>Flow Score</th>
        <th>Up/Down Vol 20d</th>
        <th>Up/Down Vol 50d</th>
        <th>Up Vol vs 50d Avg</th>
        <th>Accum Days</th>
        <th>Levels Eaten</th>
        <th>As-Of</th>
      </tr>
    </thead>
    <tbody>${body}</tbody>
  </table>`;
}

export function capitalFlowScannerHtml(view) {
  const tone = view.state === "error" ? "bad" : "neutral";
  const retry = view.retry
    ? `<button type="button" class="btn small secondary" data-capital-flow-retry>Retry</button>`
    : "";
  const nightly = view.nextNightly
    ? `<p class="muted">Next nightly after 6:00 PM CT: ${escapeHtml(safeText(view.nextNightly))}</p>`
    : "";
  return `<div class="operator-alert operator-alert--${tone}" data-state="${escapeHtml(view.state)}" role="status">
    <div class="operator-alert__body">
      <strong class="operator-alert__headline">${escapeHtml(view.headline)}</strong>
      <p class="operator-alert__detail">${escapeHtml(view.detail)}</p>
    </div>
    ${retry}
  </div>${nightly}${renderCapitalFlowTable(view.rows || [])}`;
}
