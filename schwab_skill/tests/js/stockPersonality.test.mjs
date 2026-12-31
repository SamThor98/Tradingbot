import test from "node:test";
import assert from "node:assert/strict";

import {
  BENCH_TICKERS,
  INTRADAY_TODO,
  benchButtonsHtml,
  stockPersonalityHtml,
  stockPersonalityView,
} from "../../webapp/static/modules/stockPersonality.js";

const sample = {
  ticker: "PLAB",
  status: "ok",
  display_only: true,
  personality_summary: "Tight pullbacks, strong upper-quartile closes, tends to hold breakouts.",
  intraday_source: "daily_fallback",
  intraday_todo: INTRADAY_TODO,
  level_behavior: {
    "20d": {
      breakout_follow_through_rate: 0.75,
      rejection_rate: 0.2,
      avg_post_touch_return_pct: 1.25,
      sma_20: 21.5,
      sma_50: 20.1,
    },
    "60d": { breakout_follow_through_rate: 0.6 },
  },
  pullback_depth: {
    "20d": {
      classification: "tight",
      typical_range_pct: 2.4,
      median_pullback_pct: 2.1,
      p75_pullback_pct: 2.8,
    },
    "60d": { median_pullback_pct: 2.4 },
  },
  gap_behavior: {
    "20d": {
      avg_abs_gap_pct: 0.8,
      gap_up_frequency: 0.45,
      gap_and_go_rate: 0.67,
      gap_fade_rate: 0.33,
    },
    "60d": { gap_and_go_rate: 0.5 },
  },
  close_location: {
    "20d": {
      mean_clv: 0.75,
      top_quartile_pct: 55,
      bottom_quartile_pct: 10,
      up_day_mean_clv: 0.8,
      down_day_mean_clv: 0.4,
    },
    "60d": { mean_clv: 0.7 },
  },
};

test("success cards show the four personality dimensions and the daily fallback TODO", () => {
  const view = stockPersonalityView({ ok: true, data: sample });
  assert.equal(view.state, "success");
  const html = stockPersonalityHtml(view);
  assert.match(html, /Level Behavior/);
  assert.match(html, /Pullback Depth/);
  assert.match(html, /Gap Behavior/);
  assert.match(html, /Close Location in Range/);
  assert.match(html, /Tight pullbacks/);
  assert.match(html, /TODO: wire read-only intraday\/minute bar history when available/);
  assert.match(html, /data-intraday-todo="true"/);
  assert.doesNotMatch(html, /Place order|Approve|Sell/i);
});

test("bench quick-picks stay read-only ticker buttons", () => {
  const html = benchButtonsHtml(BENCH_TICKERS);
  for (const ticker of ["NTCT", "KLIC", "PLAB", "STAA", "PEGA", "USLM"]) {
    assert.match(html, new RegExp(`data-stock-personality-bench="${ticker}"`));
  }
  assert.doesNotMatch(html, /Place order|Approve/i);
});

test("missing cache and a failed load stay honest", () => {
  const empty = stockPersonalityView({
    ok: true,
    data: { ticker: "USLM", status: "unavailable", personality_summary: "No local daily bars for USLM." },
  });
  assert.equal(empty.state, "empty");
  assert.match(stockPersonalityHtml(empty), /No local daily bars/);
  const failed = stockPersonalityView({ ok: false, error: "stock_personality failed." });
  assert.equal(failed.state, "error");
  assert.match(stockPersonalityHtml(failed), /data-stock-personality-retry/);
});
