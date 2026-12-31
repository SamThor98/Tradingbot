/**
 * Read-only view of the catalyst-call scorecard.
 * The main number is mean excess return over SPY for the 20 sessions
 * after each event, and it appears only once 24 calls have resolved.
 * Brier score is secondary. Theme-watch rows stay off the score.
 */

import { escapeHtml, safeText } from "./format.js";

export const FIRST_READ_RESOLVED = 24;
export const BRIER_COIN_FLIP = 0.25;

function formatExcess(value) {
  const number = Number(value);
  if (!Number.isFinite(number)) return "—";
  const pct = number * 100;
  const sign = pct > 0 ? "+" : "";
  return `${sign}${pct.toFixed(2)}%`;
}

function formatPctPoints(value) {
  const number = Number(value);
  if (!Number.isFinite(number)) return "—";
  const sign = number > 0 ? "+" : "";
  return `${sign}${number.toFixed(2)}%`;
}

function formatBrier(value) {
  const number = Number(value);
  if (!Number.isFinite(number)) return "—";
  return number.toFixed(3);
}

function themeWatchEntries(data) {
  const block = data?.theme_watches;
  if (Array.isArray(block)) return block;
  if (block && Array.isArray(block.entries)) return block.entries;
  return [];
}

function progressCopy(resolved, firstReadAt) {
  return `${resolved} / ${firstReadAt} resolved — first read at ${firstReadAt}`;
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
      entries: [],
      themeWatches: [],
      brier: null,
      brierCount: 0,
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
      entries: [],
      themeWatches: [],
      brier: null,
      brierCount: 0,
    };
  }
  const calls = Array.isArray(data.calls) ? data.calls : [];
  const entries = Array.isArray(data.entries) ? data.entries : [];
  const themeWatches = themeWatchEntries(data);
  const firstReadAt = Number(data.first_read_threshold || data.first_read_at) || FIRST_READ_RESOLVED;
  const resolved = Number(data.resolved_count) || 0;
  const brier = data.brier == null ? null : Number(data.brier);
  const brierCount = Number(data.brier_count) || 0;
  const remaining = Number.isFinite(Number(data.remaining_for_first_read))
    ? Number(data.remaining_for_first_read)
    : Math.max(0, firstReadAt - resolved);
  if (!data.call_count && !themeWatches.length) {
    return {
      state: "empty",
      headline: "No catalyst journal on file.",
      detail:
        "This panel stays empty until a scorecard or journal file is available. It is read only and does not place trades.",
      retry: false,
      mean: null,
      calls: [],
      entries: [],
      themeWatches: [],
      resolved: 0,
      firstReadAt,
      remaining,
      brier: null,
      brierCount: 0,
      progress: progressCopy(0, firstReadAt),
    };
  }
  const shared = {
    retry: false,
    calls,
    entries,
    themeWatches,
    resolved,
    firstReadAt,
    remaining,
    brier: Number.isFinite(brier) ? brier : null,
    brierCount,
    progress: progressCopy(resolved, firstReadAt),
    preFirstRead: !data.ready,
  };
  if (!data.ready) {
    return {
      ...shared,
      state: "partial",
      headline: `${resolved} of ${firstReadAt} resolved calls.`,
      detail:
        "The first read of excess return over SPY waits for 24 resolved calls. A call resolves after the 20 sessions that follow the event. Sample is pre-first-read.",
      mean: null,
    };
  }
  return {
    ...shared,
    state: "success",
    headline: formatExcess(data.mean_excess_return_20d),
    detail: `Mean excess return over SPY across the 20 sessions after each event. ${resolved} resolved calls.`,
    mean: Number(data.mean_excess_return_20d),
  };
}

function callRows(calls) {
  if (!calls.length) return "";
  const rows = calls
    .map((row) => {
      const excess = row?.resolved ? formatExcess(row.excess_return_20d) : "Not resolved";
      return `<tr>
        <td>${escapeHtml(safeText(row?.ticker || "—"))}</td>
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

function entryRows(entries) {
  if (!entries.length) return "";
  const rows = entries
    .map((row) => {
      const excess = row?.resolved ? formatPctPoints(row.excess_20d_vs_spy_pct) : "Pending";
      const odds = row?.odds_bullish_pct == null || row?.odds_bullish_pct === ""
        ? "—"
        : `${escapeHtml(safeText(row.odds_bullish_pct))}%`;
      return `<tr>
        <td>${escapeHtml(safeText(row?.ticker || "—"))}</td>
        <td>${escapeHtml(safeText(row?.date_logged || "—"))}</td>
        <td>${escapeHtml(safeText(row?.catalyst_type || row?.entry_type || "—"))}</td>
        <td>${escapeHtml(safeText(row?.catalyst_detail || "—"))}</td>
        <td class="mono-nums">${odds}</td>
        <td>${escapeHtml(safeText(row?.outcome || (row?.resolved ? "Resolved" : "Pending")))}</td>
        <td class="mono-nums">${escapeHtml(excess)}</td>
      </tr>`;
    })
    .join("");
  return `<table class="catalyst-scorecard-table catalyst-journal-table">
    <caption class="visually-hidden">Scored and pending catalyst calls, read only</caption>
    <thead><tr><th>Ticker</th><th>Logged</th><th>Type</th><th>Detail</th><th>Odds</th><th>Outcome</th><th>Excess vs SPY, 20 sessions</th></tr></thead>
    <tbody>${rows}</tbody>
  </table>`;
}

function themeWatchBlock(themeWatches) {
  if (!themeWatches.length) return "";
  const rows = themeWatches
    .map((row) => {
      return `<tr>
        <td>${escapeHtml(safeText(row?.ticker || "—"))}</td>
        <td>${escapeHtml(safeText(row?.date_logged || "—"))}</td>
        <td>${escapeHtml(safeText(row?.catalyst_type || "theme_watch"))}</td>
        <td>${escapeHtml(safeText(row?.catalyst_detail || "—"))}</td>
        <td>${escapeHtml(safeText(row?.expected_date_or_window || "—"))}</td>
      </tr>`;
    })
    .join("");
  return `<details class="catalyst-theme-watch">
    <summary>Theme Watch (excluded from scoring) · ${themeWatches.length}</summary>
    <p class="muted">These rows are tracked separately and do not enter excess return, hit rate, resolved count, or Brier score.</p>
    <table class="catalyst-scorecard-table">
      <caption class="visually-hidden">Theme watch rows excluded from scoring</caption>
      <thead><tr><th>Ticker</th><th>Logged</th><th>Type</th><th>Detail</th><th>Window</th></tr></thead>
      <tbody>${rows}</tbody>
    </table>
  </details>`;
}

function kpiStrip(view) {
  if (view.state === "error" || view.state === "empty") return "";
  const excessLabel = view.mean == null ? "—" : formatExcess(view.mean);
  const brierLabel = view.brier == null ? "—" : formatBrier(view.brier);
  const firstReadNote = view.preFirstRead ? "Pre-first-read sample" : "First read ready";
  return `<div class="catalyst-scorecard-kpis">
    <div class="kpi-tile catalyst-scorecard-kpi">
      <div class="health-label">20-session excess vs SPY</div>
      <div class="health-value mono-nums">${escapeHtml(excessLabel)}</div>
      <div class="muted">${escapeHtml(firstReadNote)}</div>
    </div>
    <div class="kpi-tile catalyst-scorecard-kpi">
      <div class="health-label">Brier score</div>
      <div class="health-value mono-nums">${escapeHtml(brierLabel)}</div>
      <div class="muted">${escapeHtml(String(view.brierCount || 0))} resolved · ${BRIER_COIN_FLIP} = coin flip · lower is better</div>
    </div>
  </div>
  <p class="catalyst-scorecard-progress" data-first-read-progress>${escapeHtml(view.progress || "")}</p>`;
}

export function scorecardHtml(view) {
  const tone = view.state === "error" ? "bad" : "neutral";
  const retry = view.retry
    ? `<button type="button" class="btn small secondary" data-scorecard-retry>Retry</button>`
    : "";
  const table = (view.entries && view.entries.length)
    ? entryRows(view.entries)
    : callRows(view.calls || []);
  return `<div class="operator-alert operator-alert--${tone}" data-state="${escapeHtml(view.state)}" role="status">
    <div class="operator-alert__body">
      <strong class="operator-alert__headline">${escapeHtml(view.headline)}</strong>
      <p class="operator-alert__detail">${escapeHtml(view.detail)}</p>
    </div>
    ${retry}
  </div>${kpiStrip(view)}${table}${themeWatchBlock(view.themeWatches || [])}`;
}
