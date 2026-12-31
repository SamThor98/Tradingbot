/**
 * Read-only Stage 2 v4 forward paper scorecard.
 * Paper and display only. Not a live-approval switch.
 */

import { escapeHtml, safeText } from "./format.js";

export const TARGET_CLOSED_TRADES = 10;
export const DRAWDOWN_KILL_R = 18.8;
export const LOSS_STREAK_KILL = 11;
export const PAPER_BADGE = "Paper & display only — not a live-approval switch";

function formatR(value) {
  const number = Number(value);
  if (!Number.isFinite(number)) return "—";
  const sign = number > 0 ? "+" : "";
  return `${sign}${number.toFixed(2)}R`;
}

function formatPct(value) {
  const number = Number(value);
  if (!Number.isFinite(number)) return "—";
  return `${(number * 100).toFixed(1)}%`;
}

function formatNumber(value, digits = 2) {
  const number = Number(value);
  if (!Number.isFinite(number)) return "—";
  return number.toFixed(digits);
}

function killTone(killed) {
  return killed ? "killed" : "ok";
}

function killLabel(killed) {
  return killed ? "KILLED" : "OK";
}

export function scorecardView(envelope) {
  if (!envelope || envelope.ok === false) {
    return {
      state: "error",
      headline: "Forward paper scorecard unavailable.",
      detail: safeText(envelope?.error || envelope?.user_message || "Could not read the Stage 2 v4 paper ledger."),
      retry: true,
      data: null,
    };
  }
  const data = envelope.data && typeof envelope.data === "object" ? envelope.data : {};
  if (data.status === "unavailable") {
    return {
      state: "empty",
      headline: "Forward paper ledger is not on this machine yet.",
      detail: safeText(
        data.reason ||
          "This panel stays empty until the Stage 2 v4 paper ledger is mirrored here. It is paper and display only.",
      ),
      retry: false,
      data,
    };
  }
  const closed = Number(data.closed_trades_count) || 0;
  const killed = Boolean(data.overall_kill_triggered);
  if (closed <= 0) {
    return {
      state: killed ? "killed" : "empty",
      headline: "0 / 10 closed trades.",
      detail: "No closed paper trades yet. Kill checks stay OK until a closed-trade R curve exists.",
      retry: false,
      data,
    };
  }
  return {
    state: killed ? "killed" : data.reached_target ? "success" : "partial",
    headline: `${closed} / ${Number(data.target_closed_trades) || TARGET_CLOSED_TRADES} closed trades.`,
    detail: killed
      ? "A locked paper kill check has fired. This display does not approve or place live trades."
      : "Forward paper record only. Progress toward 10 closed trades is not a live-approval switch.",
    retry: false,
    data,
  };
}

function progressHtml(data) {
  const closed = Number(data?.closed_trades_count) || 0;
  const target = Number(data?.target_closed_trades) || TARGET_CLOSED_TRADES;
  const pct = Math.max(0, Math.min(100, Number(data?.progress_pct) || 0));
  const valuemax = Math.max(target, closed);
  const valuenow = Math.max(0, closed);
  return `<div class="stage2-forward-progress" role="progressbar" aria-valuemin="0" aria-valuemax="${escapeHtml(
    String(valuemax),
  )}" aria-valuenow="${escapeHtml(String(valuenow))}" aria-valuetext="${escapeHtml(
    `${closed} / ${target} closed trades`,
  )}" aria-label="Closed paper trades">
    <div class="stage2-forward-progress__meta">
      <strong>${escapeHtml(String(closed))} / ${escapeHtml(String(target))} closed trades</strong>
      <span>${escapeHtml(String(pct))}%</span>
    </div>
    <div class="stage2-forward-progress__track" aria-hidden="true"><span class="stage2-forward-progress__fill" style="width:${escapeHtml(
      String(pct),
    )}%"></span></div>
  </div>`;
}

function kpiHtml(label, value, hint) {
  return `<div class="stage2-forward-kpi">
    <span class="stage2-forward-kpi__label">${escapeHtml(label)}</span>
    <strong class="stage2-forward-kpi__value mono-nums">${escapeHtml(value)}</strong>
    <small class="muted">${escapeHtml(hint)}</small>
  </div>`;
}

function gaugeHtml(title, valueText, thresholdText, fillPct, killed) {
  const width = Math.max(0, Math.min(100, fillPct));
  return `<div class="stage2-forward-gauge" data-kill="${escapeHtml(killTone(killed))}">
    <div class="stage2-forward-gauge__head">
      <strong>${escapeHtml(title)}</strong>
      <span class="stage2-forward-gauge__state">${escapeHtml(killLabel(killed))}</span>
    </div>
    <p class="stage2-forward-gauge__value mono-nums">${escapeHtml(valueText)}</p>
    <div class="stage2-forward-gauge__track" aria-hidden="true"><span class="stage2-forward-gauge__fill" style="width:${escapeHtml(
      String(width),
    )}%"></span></div>
    <small class="muted">${escapeHtml(thresholdText)}</small>
  </div>`;
}

function closedTable(rows) {
  if (!rows.length) {
    return `<p class="muted">No closed paper trades yet.</p>`;
  }
  const body = rows
    .map((row) => {
      return `<tr>
        <td>${escapeHtml(safeText(row?.symbol || "—"))}</td>
        <td>${escapeHtml(safeText(row?.event_date || "—"))}</td>
        <td>${escapeHtml(safeText(row?.kind || "—"))}</td>
        <td class="mono-nums">${escapeHtml(formatR(row?.r))}</td>
        <td class="mono-nums">${escapeHtml(formatNumber(row?.hold_days, 0))}</td>
      </tr>`;
    })
    .join("");
  return `<table class="stage2-forward-table">
    <caption class="visually-hidden">Recent closed Stage 2 v4 paper trades</caption>
    <thead><tr><th>Ticker</th><th>Exit</th><th>Kind</th><th>R</th><th>Hold days</th></tr></thead>
    <tbody>${body}</tbody>
  </table>`;
}

function openTable(rows) {
  if (!rows.length) {
    return `<p class="muted">No open paper positions.</p>`;
  }
  const body = rows
    .map((row) => {
      return `<tr>
        <td>${escapeHtml(safeText(row?.symbol || "—"))}</td>
        <td>${escapeHtml(safeText(row?.status || "—"))}</td>
        <td>${escapeHtml(safeText(row?.entry_date || "—"))}</td>
        <td class="mono-nums">${escapeHtml(formatR(row?.mark_r))}</td>
      </tr>`;
    })
    .join("");
  return `<table class="stage2-forward-table">
    <caption class="visually-hidden">Open Stage 2 v4 paper positions</caption>
    <thead><tr><th>Ticker</th><th>Status</th><th>Entry</th><th>Mark R</th></tr></thead>
    <tbody>${body}</tbody>
  </table>`;
}

export function scorecardHtml(view) {
  const data = view.data && typeof view.data === "object" ? view.data : {};
  const tone = view.state === "error" || view.state === "killed" ? "bad" : "neutral";
  const retry = view.retry
    ? `<button type="button" class="btn small secondary" data-stage2-forward-retry>Retry</button>`
    : "";
  const badge = `<p class="stage2-forward-badge">${escapeHtml(PAPER_BADGE)}</p>`;
  if (!view.data || data.status === "unavailable" || view.state === "error") {
    return `${badge}<div class="operator-alert operator-alert--${tone}" data-state="${escapeHtml(view.state)}" role="status">
      <div class="operator-alert__body">
        <strong class="operator-alert__headline">${escapeHtml(view.headline)}</strong>
        <p class="operator-alert__detail">${escapeHtml(view.detail)}</p>
      </div>
      ${retry}
    </div>`;
  }
  const closed = Number(data.closed_trades_count) || 0;
  const dd = Number(data.drawdown_from_peak_r) || 0;
  const ddKill = Number(data.drawdown_kill_threshold_r) || DRAWDOWN_KILL_R;
  const streak = Number(data.max_consecutive_losses) || 0;
  const streakKill = Number(data.loss_streak_kill_threshold) || LOSS_STREAK_KILL;
  const be = safeText(data.break_even_status || "no_closed_trades").replaceAll("_", " ");
  return `${badge}
  <div class="operator-alert operator-alert--${tone}" data-state="${escapeHtml(view.state)}" role="status">
    <div class="operator-alert__body">
      <strong class="operator-alert__headline">${escapeHtml(view.headline)}</strong>
      <p class="operator-alert__detail">${escapeHtml(view.detail)}</p>
    </div>
  </div>
  ${progressHtml(data)}
  <div class="stage2-forward-kpis">
    ${kpiHtml("Break-even", be, closed ? `Cumulative ${formatR(data.cumulative_r)}` : "No closed trades")}
    ${kpiHtml("Cumulative R", closed ? formatR(data.cumulative_r) : "—", closed ? `Win rate ${formatPct(data.win_rate)}` : "Waiting for the first exit")}
    ${kpiHtml("Open / pending", `${Number(data.open_positions_count) || 0} / ${Number(data.pending_entries_count) || 0}`, `Last run ${safeText(data.last_run_date || "—")}`)}
    ${kpiHtml("Signals / warnings", `${Number(data.total_signals_count) || 0} / ${Number(data.warnings_count) || 0}`, data.reached_target ? "10-trade first read reached" : "First read waits for 10 closed trades")}
  </div>
  <div class="stage2-forward-gauges">
    ${gaugeHtml(
      "Peak drawdown",
      `${formatNumber(dd, 1)}R from peak`,
      `Kill line ${formatNumber(ddKill, 1)}R. Current ${formatNumber(data.current_drawdown_from_peak_r, 1)}R.`,
      ddKill > 0 ? (dd / ddKill) * 100 : 0,
      Boolean(data.drawdown_killed),
    )}
    ${gaugeHtml(
      "Loss streak",
      `${streak} consecutive losses`,
      `Kill line more than ${streakKill} in a row. Current streak ${Number(data.current_consecutive_losses) || 0}.`,
      ((streakKill + 1) > 0 ? (streak / (streakKill + 1)) * 100 : 0),
      Boolean(data.loss_streak_killed),
    )}
  </div>
  <h3 class="stage2-forward-subhead">Open positions</h3>
  ${openTable(Array.isArray(data.open_positions) ? data.open_positions : [])}
  <h3 class="stage2-forward-subhead">Recent closed trades</h3>
  ${closedTable(Array.isArray(data.recent_closed_trades) ? data.recent_closed_trades : [])}`;
}
