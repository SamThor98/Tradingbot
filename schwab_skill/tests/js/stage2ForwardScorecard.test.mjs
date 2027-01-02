import test from "node:test";
import assert from "node:assert/strict";

import {
  PAPER_BADGE,
  scorecardHtml,
  scorecardView,
} from "../../webapp/static/modules/stage2ForwardScorecard.js";

function payload(overrides = {}) {
  return {
    status: "ok",
    paper_only: true,
    live_approval_switch: false,
    closed_trades_count: 0,
    target_closed_trades: 10,
    progress_pct: 0,
    reached_target: false,
    cumulative_r: null,
    break_even_status: "no_closed_trades",
    win_rate: null,
    drawdown_from_peak_r: 0,
    current_drawdown_from_peak_r: 0,
    drawdown_kill_threshold_r: 18.8,
    drawdown_killed: false,
    max_consecutive_losses: 0,
    current_consecutive_losses: 0,
    loss_streak_kill_threshold: 11,
    loss_streak_killed: false,
    overall_kill_triggered: false,
    open_positions_count: 0,
    pending_entries_count: 0,
    total_signals_count: 0,
    last_run_date: null,
    warnings_count: 0,
    recent_closed_trades: [],
    open_positions: [],
    ...overrides,
  };
}

test("missing ledger is an honest empty state without a paper badge", () => {
  const view = scorecardView({
    ok: true,
    data: { status: "unavailable", reason: "Forward paper ledger is not on this machine yet." },
  });
  assert.equal(view.state, "empty");
  const html = scorecardHtml(view);
  assert.equal(PAPER_BADGE, "");
  assert.doesNotMatch(html, /Paper &amp; display only/);
  assert.doesNotMatch(html, /live-approval switch/);
  assert.doesNotMatch(html, /stage2-forward-badge/);
  assert.equal(html, "");
  assert.doesNotMatch(html, /Forward paper ledger is not on this machine yet/);
  assert.doesNotMatch(html, /<input|<textarea|Approve|Place order/i);
});

test("zero closed trades still shows progress and OK kill gauges", () => {
  const view = scorecardView({ ok: true, data: payload() });
  assert.equal(view.state, "empty");
  const html = scorecardHtml(view);
  assert.match(html, /0 \/ 10 closed/);
  assert.match(html, /Peak drawdown/);
  assert.match(html, /Loss streak/);
  assert.match(html, />OK</);
  assert.doesNotMatch(html, /No closed paper trades yet/);
  assert.match(html, /Kill 18\.8R/);
  assert.doesNotMatch(html, /KILLED/);
});

test("kill checks render KILLED and recent closed trades stay escaped", () => {
  const view = scorecardView({
    ok: true,
    data: payload({
      closed_trades_count: 12,
      progress_pct: 100,
      reached_target: true,
      cumulative_r: -19.2,
      break_even_status: "below_breakeven",
      win_rate: 0,
      drawdown_from_peak_r: 18.8,
      current_drawdown_from_peak_r: 18.8,
      drawdown_killed: true,
      max_consecutive_losses: 12,
      current_consecutive_losses: 12,
      loss_streak_killed: true,
      overall_kill_triggered: true,
      recent_closed_trades: [{ symbol: "<XYZ>", event_date: "2026-12-30", kind: "stop", r: -1.1, hold_days: 3 }],
    }),
  });
  assert.equal(view.state, "killed");
  const html = scorecardHtml(view);
  assert.match(html, /KILLED/);
  assert.match(html, /12 \/ 10 closed/);
  assert.match(html, /Below breakeven/);
  assert.match(html, /&lt;XYZ&gt;/);
  assert.doesNotMatch(html, /<XYZ>/);
});

test("a failed load is an error with retry and does not invent R", () => {
  const view = scorecardView({ ok: false, error: "stage2_forward_scorecard failed." });
  assert.equal(view.state, "error");
  assert.equal(view.retry, true);
  const html = scorecardHtml(view);
  assert.match(html, /data-stage2-forward-retry/);
  assert.match(html, /stage2_forward_scorecard failed/);
  assert.doesNotMatch(html, /Cumulative R/);
});

test("progressbar stays within aria bounds after the 10-trade first read", () => {
  const view = scorecardView({
    ok: true,
    data: payload({
      closed_trades_count: 12,
      progress_pct: 100,
      reached_target: true,
      cumulative_r: 1.2,
      break_even_status: "above_breakeven",
      win_rate: 1,
    }),
  });
  const html = scorecardHtml(view);
  assert.match(html, /aria-valuemax="12"/);
  assert.match(html, /aria-valuenow="12"/);
  assert.match(html, /aria-valuetext="12 \/ 10 closed"/);
  assert.match(html, /12 \/ 10 closed/);
});

test("unavailable reasons and last-run labels stay escaped", () => {
  const missing = scorecardView({
    ok: true,
    data: { status: "unavailable", reason: "<img src=x onerror=alert(1)>" },
  });
  const missingHtml = scorecardHtml(missing);
  assert.match(missingHtml, /&lt;img src=x onerror=alert\(1\)&gt;/);
  assert.doesNotMatch(missingHtml, /<img src=x/);

  const view = scorecardView({
    ok: true,
    data: payload({
      closed_trades_count: 1,
      progress_pct: 10,
      cumulative_r: 0.4,
      break_even_status: "above_breakeven",
      win_rate: 1,
      last_run_date: "<svg/onload=alert(1)>",
      open_positions: [{ symbol: "<b>AAA</b>", status: "open", entry_date: "2026-12-12", mark_r: 0.2 }],
    }),
  });
  const html = scorecardHtml(view);
  assert.match(html, /&lt;svg\/onload=alert\(1\)&gt;/);
  assert.match(html, /&lt;b&gt;AAA&lt;\/b&gt;/);
  assert.doesNotMatch(html, /<svg\/onload/);
  assert.doesNotMatch(html, /<b>AAA<\/b>/);
});
