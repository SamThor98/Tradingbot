import test from "node:test";
import assert from "node:assert/strict";

import { scorecardHtml, scorecardView } from "../../webapp/static/modules/catalystScorecard.js";

function call(i, excess = 0.01) {
  return {
    ticker: `N${i}`,
    event_date: "2026-01-06",
    event: "earnings",
    resolved: true,
    excess_return_20d: excess,
  };
}

test("no journal is an empty state with no mean", () => {
  const view = scorecardView({ ok: true, data: { empty: true, call_count: 0, calls: [] } });
  assert.equal(view.state, "empty");
  assert.equal(view.mean, null);
  assert.equal(view.retry, false);
  const html = scorecardHtml(view);
  assert.match(html, /No catalyst journal on file/);
  assert.doesNotMatch(html, /data-scorecard-retry/);
  assert.doesNotMatch(html, /<input|<textarea|Approve|Place order/i);
});

test("the mean waits for 24 resolved calls", () => {
  const early = scorecardView({
    ok: true,
    data: {
      call_count: 3,
      resolved_count: 3,
      first_read_at: 24,
      ready: false,
      mean_excess_return_20d: null,
      calls: [call(1), call(2), call(3)],
    },
  });
  assert.equal(early.state, "partial");
  assert.equal(early.headline, "3 of 24 resolved calls.");
  assert.equal(early.mean, null);
  const earlyHtml = scorecardHtml(early);
  assert.match(earlyHtml, /3 of 24 resolved calls/);
  assert.match(earlyHtml, /N1/);
  assert.doesNotMatch(earlyHtml, /Mean excess return over SPY/);

  const ready = scorecardView({
    ok: true,
    data: {
      call_count: 24,
      resolved_count: 24,
      first_read_at: 24,
      ready: true,
      mean_excess_return_20d: 0.042,
      calls: Array.from({ length: 24 }, (_, i) => call(i, 0.042)),
    },
  });
  assert.equal(ready.state, "success");
  assert.equal(ready.headline, "+4.20%");
  assert.equal(ready.mean, 0.042);
  assert.match(scorecardHtml(ready), /Mean excess return over SPY/);
});

test("a failed load is an error with retry and does not invent a return", () => {
  const view = scorecardView({ ok: false, error: "catalyst_scorecard failed." });
  assert.equal(view.state, "error");
  assert.equal(view.retry, true);
  assert.equal(view.mean, null);
  assert.match(scorecardHtml(view), /data-scorecard-retry/);
  assert.match(scorecardHtml(view), /catalyst_scorecard failed/);
});

test("journal KPIs, first-read progress, and theme watches stay separated", () => {
  const view = scorecardView({
    ok: true,
    data: {
      call_count: 2,
      resolved_count: 2,
      first_read_at: 24,
      first_read_threshold: 24,
      remaining_for_first_read: 22,
      ready: false,
      mean_excess_return_20d: null,
      brier: 0.125,
      brier_count: 2,
      calls: [call(1, 0.04), call(2, -0.02)],
      entries: [
        {
          ticker: "AAA",
          date_logged: "2026-01-06",
          catalyst_type: "earnings",
          catalyst_detail: "Synthetic beat",
          odds_bullish_pct: 70,
          outcome: "up",
          excess_20d_vs_spy_pct: 4,
          resolved: true,
        },
        {
          ticker: "BBB<script>",
          date_logged: "2026-01-08",
          catalyst_type: "fda",
          catalyst_detail: "Synthetic approval",
          odds_bullish_pct: 40,
          outcome: "down",
          excess_20d_vs_spy_pct: -2,
          resolved: true,
        },
      ],
      theme_watches: {
        count: 1,
        entries: [
          {
            ticker: "THM",
            date_logged: "2026-01-09",
            catalyst_type: "theme",
            catalyst_detail: "Watch only",
            expected_date_or_window: "2026-Q1",
          },
        ],
      },
    },
  });
  assert.equal(view.state, "partial");
  assert.equal(view.mean, null);
  assert.equal(view.brier, 0.125);
  assert.equal(view.themeWatches.length, 1);
  const html = scorecardHtml(view);
  assert.match(html, /20-session excess vs SPY/);
  assert.match(html, /Brier score/);
  assert.match(html, /0\.125/);
  assert.match(html, /0\.25 = coin flip/);
  assert.match(html, /2 \/ 24 resolved — first read at 24/);
  assert.match(html, /Theme Watch \(excluded from scoring\)/);
  assert.match(html, /THM/);
  assert.match(html, /AAA/);
  assert.match(html, /\+4\.00%/);
  assert.match(html, /BBB&lt;script&gt;/);
  assert.doesNotMatch(html, /BBB<script>/);
  assert.doesNotMatch(html, /Mean excess return over SPY/);
});

test("theme-watch-only journal is not treated as empty", () => {
  const view = scorecardView({
    ok: true,
    data: {
      call_count: 0,
      resolved_count: 0,
      ready: false,
      calls: [],
      entries: [],
      theme_watches: { count: 1, entries: [{ ticker: "THM", catalyst_detail: "Watch only" }] },
    },
  });
  assert.notEqual(view.state, "empty");
  assert.match(scorecardHtml(view), /Theme Watch \(excluded from scoring\)/);
});
