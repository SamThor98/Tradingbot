/**
 * Read-only view of the catalyst-call scorecard.
 * The main number is mean excess return over SPY for the 20 sessions
 * after each event, and it appears only once 24 calls have resolved.
 */

import { escapeHtml, safeText } from "./format.js";
import { tickerHubAnchor } from "./tickerHub.js";

export const FIRST_READ_RESOLVED = 24;

function formatExcess(value) {
  const number = Number(value);
  if (!Number.isFinite(number)) return "—";
  const pct = number * 100;
  const sign = pct > 0 ? "+" : "";
  return `${sign}${pct.toFixed(2)}%`;
}

export function scorecardView(envelope) {
  if (!envelope || envelope.ok === false) {
    return {
      state: "error",
      headline: "Scorecard unavailable.",
      detail: safeText(envelope?.error || envelope?.user_message || "Could not read the catalyst journal."),
      retry: true,
      mean: null,
      calls: [],
    };
  }
  const data = envelope.data && typeof envelope.data === "object" ? envelope.data : {};
  if (data.error) {
    return {
      state: "error",
      headline: "Scorecard file could not be read.",
      detail: safeText(data.error),
      retry: true,
      mean: null,
      calls: [],
    };
  }
  const calls = Array.isArray(data.calls) ? data.calls : [];
  if (!data.call_count) {
    return {
      state: "empty",
      headline: "No catalyst journal on file.",
      detail:
        "This panel stays empty until a scorecard or journal file is available. It is read only and does not place trades.",
      retry: false,
      mean: null,
      calls: [],
      resolved: 0,
      firstReadAt: Number(data.first_read_at) || FIRST_READ_RESOLVED,
    };
  }
  const resolved = Number(data.resolved_count) || 0;
  const firstReadAt = Number(data.first_read_at) || FIRST_READ_RESOLVED;
  if (!data.ready) {
    return {
      state: "partial",
      headline: `${resolved} of ${firstReadAt} resolved calls.`,
      detail:
        "The first read of excess return over SPY waits for 24 resolved calls. A call resolves after the 20 sessions that follow the event.",
      retry: false,
      mean: null,
      calls,
      resolved,
      firstReadAt,
    };
  }
  return {
    state: "success",
    headline: formatExcess(data.mean_excess_return_20d),
    detail: `Mean excess return over SPY across the 20 sessions after each event. ${resolved} resolved calls.`,
    retry: false,
    mean: Number(data.mean_excess_return_20d),
    calls,
    resolved,
    firstReadAt,
  };
}

function callRows(calls) {
  if (!calls.length) return "";
  const rows = calls
    .map((row) => {
      const excess = row?.resolved ? formatExcess(row.excess_return_20d) : "Not resolved";
      return `<tr>
        <td>${tickerHubAnchor(row?.ticker, safeText(row?.ticker || "—"))}</td>
        <td>${escapeHtml(safeText(row?.event_date || "—"))}</td>
        <td>${escapeHtml(safeText(row?.event || "—"))}</td>
        <td class="mono-nums">${escapeHtml(excess)}</td>
      </tr>`;
    })
    .join("");
  return `<table class="catalyst-scorecard-table">
    <caption class="visually-hidden">Catalyst calls, read only</caption>
    <thead><tr><th>Ticker</th><th>Event</th><th>What</th><th>Excess vs SPY, 20 sessions</th></tr></thead>
    <tbody>${rows}</tbody>
  </table>`;
}

export function scorecardHtml(view) {
  const tone = view.state === "error" ? "bad" : "neutral";
  const retry = view.retry
    ? `<button type="button" class="btn small secondary" data-scorecard-retry>Retry</button>`
    : "";
  return `<div class="operator-alert operator-alert--${tone}" data-state="${escapeHtml(view.state)}" role="status">
    <div class="operator-alert__body">
      <strong class="operator-alert__headline">${escapeHtml(view.headline)}</strong>
      <p class="operator-alert__detail">${escapeHtml(view.detail)}</p>
    </div>
    ${retry}
  </div>${callRows(view.calls || [])}`;
}
