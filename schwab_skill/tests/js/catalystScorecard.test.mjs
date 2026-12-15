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
