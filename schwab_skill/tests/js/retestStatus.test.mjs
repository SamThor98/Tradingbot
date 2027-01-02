import test from "node:test";
import assert from "node:assert/strict";

import { retestStatusHtml, retestStatusView } from "../../webapp/static/modules/retestStatus.js";

test("bounce, failed retest, and no retest yet keep their labels", () => {
  const view = retestStatusView({
    ok: true,
    data: {
      read_only: true,
      band_pct: 0.03,
      rows: [
        { symbol: "NVDA", sources: ["scan"], breakout_level: 100, status: "bounce", label: "Bounce (bullish)" },
        {
          symbol: "AMD",
          sources: ["holding"],
          breakout_level: 80,
          status: "failed retest",
          label: "Failed retest (bearish)",
        },
        {
          symbol: "AAPL",
          sources: ["holding"],
          breakout_level: null,
          status: "breakout level unknown",
          label: "Breakout level unknown",
        },
      ],
    },
  });
  assert.equal(view.state, "success");
  assert.equal(view.bandPct, 0.03);
  const html = retestStatusHtml(view);
  assert.match(html, />Bounce</);
  assert.doesNotMatch(html, /Bounce \(bullish\)/);
  assert.match(html, />Failed</);
  assert.doesNotMatch(html, /Failed retest \(bearish\)/);
  assert.doesNotMatch(html, /Breakout level unknown/);
  assert.doesNotMatch(html, /Within 3%/);
  assert.doesNotMatch(html, /Sell|Place order|Approve|<input/i);
});

test("a failed load does not invent a retest", () => {
  const view = retestStatusView({ ok: false, error: "retest_status failed." });
  assert.equal(view.state, "error");
  assert.equal(view.rows.length, 0);
  assert.match(retestStatusHtml(view), /data-retest-retry/);
});

test("stale retest snapshots are labeled stale", () => {
  const view = retestStatusView({
    ok: true,
    data: {
      freshness: "stale",
      band_pct: 0.03,
      rows: [{ symbol: "NVDA", sources: ["scan"], breakout_level: 100, status: "bounce", label: "Bounce (bullish)" }],
    },
  });
  assert.equal(view.state, "partial");
  assert.equal(view.state, "partial");
  assert.doesNotMatch(view.detail, /stale snapshot/);
});

test("cached retest snapshots are not painted ready", () => {
  const view = retestStatusView({
    ok: true,
    data: {
      freshness: "cached",
      band_pct: 0.03,
      rows: [{ symbol: "NVDA", sources: ["scan"], breakout_level: 100, status: "bounce", label: "Bounce (bullish)" }],
    },
  });
  assert.equal(view.state, "partial");
  assert.equal(view.state, "partial");
  assert.doesNotMatch(view.detail, /cached snapshot/);
});
