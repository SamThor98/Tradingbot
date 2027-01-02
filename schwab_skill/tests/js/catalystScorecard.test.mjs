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
  assert.equal(html, "");
  assert.doesNotMatch(html, /No catalyst journal on file/);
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
  assert.equal(early.headline, "3 / 24");
  assert.equal(early.mean, null);
  const earlyHtml = scorecardHtml(early);
  assert.match(earlyHtml, /3 \/ 24/);
  assert.doesNotMatch(earlyHtml, /of 24 resolved calls/);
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
  assert.match(scorecardHtml(ready), /24 resolved/);
  assert.doesNotMatch(scorecardHtml(ready), /Mean excess return over SPY/);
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
  assert.match(html, /0\.25/);
  assert.match(html, /2 \/ 24/);
  assert.doesNotMatch(html, /coin flip/);
  assert.doesNotMatch(html, /first read at 24/);
  assert.match(html, /Theme watch/);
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
  assert.match(scorecardHtml(view), /Theme watch/);
});

test("pillar columns, Form 4 noise label, and all-four-high split render", () => {
  const view = scorecardView({
    ok: true,
    data: {
      call_count: 2,
      resolved_count: 2,
      first_read_at: 24,
      ready: false,
      mean_excess_return_20d: null,
      brier: 0.125,
      brier_count: 2,
      all_four_high_split: {
        all_four_high: {
          count: 1,
          resolved_count: 1,
          mean_excess_20d_vs_spy_pct: 4,
          brier: 0.09,
          brier_count: 1,
        },
        not_all_four_high: {
          count: 1,
          resolved_count: 1,
          mean_excess_20d_vs_spy_pct: -2,
          brier: 0.16,
          brier_count: 1,
        },
      },
      entries: [
        {
          ticker: "AAA",
          date_logged: "2026-01-06",
          catalyst_type: "earnings",
          catalyst_detail: "Synthetic beat",
          catalyst_tier: 2,
          catalyst_tier_label: "T2 Major",
          dip_buy_banned: false,
          odds_bullish_pct: 70,
          outcome: "up",
          excess_20d_vs_spy_pct: 4,
          resolved: true,
          pillar_capital_flows: 5,
          pillar_price_action: 4,
          pillar_catalyst_significance: 5,
          pillar_quality_growth: 4,
          sam_confidence: "high",
          all_four_high: true,
          p1_heavy_up_volume: 4,
          p1_key_levels_eaten: "yes",
          p1_insider_form4: 2,
          p1_stock_personality: 5,
        },
        {
          ticker: "BBB",
          date_logged: "2026-01-08",
          catalyst_type: "fda",
          catalyst_detail: "Synthetic approval",
          catalyst_tier: 1,
          catalyst_tier_label: "T1 Binary",
          dip_buy_banned: false,
          odds_bullish_pct: 40,
          outcome: "down",
          excess_20d_vs_spy_pct: -2,
          resolved: true,
          pillar_capital_flows: 3,
          pillar_price_action: 4,
          pillar_catalyst_significance: 4,
          pillar_quality_growth: 4,
          sam_confidence: "medium",
          all_four_high: false,
          p1_heavy_up_volume: 3,
          p1_key_levels_eaten: "no",
          p1_insider_form4: 1,
          p1_stock_personality: 3,
        },
      ],
    },
  });
  const html = scorecardHtml(view);
  assert.match(html, /All-Four-High vs Other/);
  assert.match(html, /data-all-four-high-split/);
  assert.match(html, /\+4\.00%/);
  assert.match(html, /-2\.00%/);
  assert.match(html, /P1 Flows/);
  assert.match(html, /P2 Price/);
  assert.match(html, /P3 Catalyst/);
  assert.match(html, /P4 Inflection/);
  assert.doesNotMatch(html, /P4 Quality/);
  assert.doesNotMatch(html, /Quality growth/i);
  assert.match(html, /Sam Confidence/);
  assert.match(html, /All-4-High/);
  assert.match(html, /\(a\) Up-Day Vol/);
  assert.match(html, /\(b\) Levels Eaten/);
  assert.match(html, /\(c\) Form 4/);
  assert.match(html, /usually noise/);
  assert.match(html, /\(d\) Personality/);
  assert.match(html, /catalyst-all-four-high-badge/);
  assert.match(html, /role="region"/);
  assert.match(html, /tabindex="0"/);
  assert.match(html, />5</);
  assert.match(html, />high</);
  assert.match(html, />yes</);
  assert.match(html, /scope="col"/);
  assert.match(html, /Catalyst Tier/);
  assert.match(html, /T2 Major/);
  assert.match(html, /T1 Binary/);
});

test("Tier 4 journal rows show the noise badge and dip-buy ban", () => {
  const view = scorecardView({
    ok: true,
    data: {
      call_count: 1,
      resolved_count: 1,
      first_read_at: 24,
      ready: false,
      entries: [
        {
          ticker: "NOIZ",
          date_logged: "2026-01-20",
          catalyst_type: "upgrade",
          catalyst_detail: "Analyst upgrade",
          catalyst_tier: 4,
          catalyst_tier_label: "T4 Noise — dip buy banned",
          dip_buy_banned: true,
          odds_bullish_pct: 80,
          outcome: "up",
          excess_20d_vs_spy_pct: 1,
          resolved: true,
          pillar_capital_flows: 5,
          pillar_price_action: 5,
          pillar_catalyst_significance: 5,
          pillar_quality_growth: 5,
          sam_confidence: "high",
          all_four_high: false,
        },
      ],
    },
  });
  const html = scorecardHtml(view);
  assert.match(html, /Catalyst Tier/);
  assert.match(html, /T4 Noise/);
  assert.match(html, /noise \/ dip buy banned/);
  assert.match(html, /data-catalyst-tier="4"/);
  assert.doesNotMatch(html, /catalyst-all-four-high-badge/);
});

test("theme-watch fields are escaped and the list stays keyboard reachable", () => {
  const view = scorecardView({
    ok: true,
    data: {
      call_count: 0,
      resolved_count: 0,
      ready: false,
      calls: [],
      entries: [],
      theme_watches: {
        count: 1,
        entries: [
          {
            ticker: "THM<script>",
            date_logged: "2026-01-09",
            catalyst_type: "theme",
            catalyst_detail: "Watch <b>only</b>",
            expected_date_or_window: "2026-Q1",
          },
        ],
      },
    },
  });
  const html = scorecardHtml(view);
  assert.match(html, /THM&lt;script&gt;/);
  assert.match(html, /Watch &lt;b&gt;only&lt;\/b&gt;/);
  assert.doesNotMatch(html, /THM<script>/);
  assert.match(html, /aria-label="Theme watch rows excluded from scoring"/);
  assert.match(html, /tabindex="0"/);
});

test("catalyst types are humanized and long thesis text expands on click", () => {
  const longThesis =
    "Held into 2027. Thesis (letter): if widely used encryption is broken at scale the remaining cash runway still covers two years of operations.";
  const view = scorecardView({
    ok: true,
    data: {
      call_count: 1,
      resolved_count: 0,
      first_read_at: 24,
      ready: false,
      entries: [
        {
          ticker: "RSKD",
          date_logged: "2026-12-15",
          catalyst_type: "thesis_hold",
          catalyst_detail: longThesis,
          odds_bullish_pct: 55,
          resolved: false,
        },
      ],
    },
  });
  const html = scorecardHtml(view);
  assert.match(html, />Thesis</);
  assert.doesNotMatch(html, /thesis_hold/);
  assert.match(html, /catalyst-detail-details/);
  assert.match(html, /Held into 2027/);
  assert.match(html, /remaining cash runway still covers two years/);
});
