/**
 * Read-only retest table. Status text comes from the server.
 */

import { escapeHtml, formatDecimal, safeText } from "./format.js";

function level(value) {
  const number = Number(value);
  if (!Number.isFinite(number) || number <= 0) return "—";
  return formatDecimal(number, 2);
}

function tone(status) {
  if (status === "bounce") return "good";
  if (status === "failed retest") return "bad";
  return "neutral";
}

export function retestStatusView(envelope) {
  if (!envelope || envelope.ok === false) {
    return {
      state: "error",
      headline: "Retest status unavailable.",
      detail: safeText(envelope?.error || "Could not read retest status."),
      retry: true,
      rows: [],
      bandPct: null,
    };
  }
  const data = envelope.data && typeof envelope.data === "object" ? envelope.data : {};
  const rows = Array.isArray(data.rows) ? data.rows : [];
  const bandPct = Number(data.band_pct);
  if (data.freshness === "pending") {
    return {
      state: "loading",
      headline: "Retest compute is running.",
      detail: "The last snapshot will appear here when the background check finishes. This panel does not trade.",
      retry: false,
      rows: [],
      bandPct: Number.isFinite(bandPct) ? bandPct : 0.03,
    };
  }
  if (data.freshness === "error" || data.source === "error") {
    return {
      state: "error",
      headline: "Retest refresh failed.",
      detail: safeText(data.error || "The background retest compute did not finish."),
      retry: true,
      rows: [],
      bandPct: Number.isFinite(bandPct) ? bandPct : 0.03,
    };
  }
  if (!rows.length) {
    return {
      state: "empty",
      headline: "No holdings or scan candidates to check.",
      detail: "This panel stays empty until the account, the manual book, or a scan has a name. It does not trade.",
      retry: false,
      rows: [],
      bandPct: Number.isFinite(bandPct) ? bandPct : null,
    };
  }
  const freshnessDetail =
    data.freshness === "stale"
      ? " Showing a stale snapshot while a refresh runs."
      : data.freshness === "cached"
        ? " Showing a cached snapshot."
        : "";
  return {
    state: data.freshness === "stale" || data.freshness === "cached" ? "partial" : "success",
    headline: "Retest status, read only.",
    detail: `A pullback within 3% of the breakout level that closes back above it is a bounce. A close below the level is a failed retest. Otherwise there is no retest yet.${freshnessDetail}`,
    retry: false,
    rows,
    bandPct: Number.isFinite(bandPct) ? bandPct : 0.03,
  };
}

export function retestStatusHtml(view) {
  const alertTone = view.state === "error" ? "bad" : "neutral";
  const retry = view.retry
    ? `<button type="button" class="btn small secondary" data-retest-retry>Retry</button>`
    : "";
  const table = view.rows?.length
    ? `<table class="retest-status-table">
        <caption class="visually-hidden">Retest status, read only</caption>
        <thead><tr><th>Symbol</th><th>Source</th><th>Breakout level</th><th>Status</th></tr></thead>
        <tbody>${view.rows
          .map((row) => {
            const sources = Array.isArray(row?.sources) ? row.sources.join(", ") : "—";
            return `<tr>
              <td>${escapeHtml(safeText(row?.symbol || "—"))}</td>
              <td>${escapeHtml(safeText(sources))}</td>
              <td class="mono-nums">${escapeHtml(level(row?.breakout_level))}</td>
              <td><span class="pill ${tone(row?.status)}">${escapeHtml(safeText(row?.label || "—"))}</span></td>
            </tr>`;
          })
          .join("")}</tbody>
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
