/**
 * Read-only 10-week holdings table. A flag is not an order.
 */

import { escapeHtml, formatDecimal, safeText } from "./format.js";

function yesNo(value) {
  if (value === true) return "Yes";
  if (value === false) return "No";
  return "—";
}

function price(value) {
  const number = Number(value);
  if (!Number.isFinite(number)) return "—";
  return formatDecimal(number, 2);
}

export function weeklyHoldingsView(envelope) {
  if (!envelope || envelope.ok === false) {
    return {
      state: "error",
      headline: "10-week monitor unavailable.",
      detail: safeText(envelope?.error || "Could not read holdings."),
      retry: true,
      holdings: [],
    };
  }
  const data = envelope.data && typeof envelope.data === "object" ? envelope.data : {};
  const holdings = Array.isArray(data.holdings) ? data.holdings : [];
  if (!holdings.length) {
    return {
      state: "empty",
      headline: "No equity holdings to monitor.",
      detail: "Open positions from Schwab, or the manual book, and this table stays read only.",
      retry: false,
      holdings: [],
    };
  }
  return {
    state: "success",
    headline: "10-week SMA, read only.",
    detail: "A weekly close under the 10-week SMA is flagged. Next to it: break-week volume versus its 10-week average, and whether weekly volume slopes down from the swing high. Nothing is sold.",
    retry: false,
    holdings,
  };
}

function rows(holdings) {
  return holdings
    .map((row) => {
      const flag = row?.below_sma ? safeText(row.flag || "Weekly close below the 10-week SMA") : "Above the 10-week SMA";
      const tone = row?.status === "insufficient" ? "neutral" : row?.below_sma ? "bad" : "good";
      const label = row?.status === "insufficient" ? "Not enough weekly bars" : flag;
      return `<tr>
        <td>${escapeHtml(safeText(row?.symbol || "—"))}</td>
        <td class="mono-nums">${escapeHtml(price(row?.weekly_close))}</td>
        <td class="mono-nums">${escapeHtml(price(row?.sma_10w))}</td>
        <td><span class="pill ${tone}">${escapeHtml(label)}</span></td>
        <td>${escapeHtml(yesNo(row?.break_week_volume_below_average))}</td>
        <td>${escapeHtml(yesNo(row?.volume_slope_negative))}</td>
      </tr>`;
    })
    .join("");
}

export function weeklyHoldingsHtml(view) {
  const alertTone = view.state === "error" ? "bad" : "neutral";
  const retry = view.retry
    ? `<button type="button" class="btn small secondary" data-weekly-holdings-retry>Retry</button>`
    : "";
  const table = view.holdings?.length
    ? `<table class="weekly-holdings-table">
        <caption class="visually-hidden">10-week holdings monitor, read only</caption>
        <thead><tr>
          <th>Symbol</th>
          <th>Weekly close</th>
          <th>10-week SMA</th>
          <th>Flag</th>
          <th>Break-week volume below 10-week average</th>
          <th>Volume slope from swing high is negative</th>
        </tr></thead>
        <tbody>${rows(view.holdings)}</tbody>
      </table>`
    : "";
  return `<div class="operator-alert operator-alert--${alertTone}" data-state="${escapeHtml(view.state)}" role="status">
    <div class="operator-alert__body">
      <strong class="operator-alert__headline">${escapeHtml(view.headline)}</strong>
      <p class="operator-alert__detail">${escapeHtml(view.detail)}</p>
    </div>
    ${retry}
  </div>${table}`;
}
