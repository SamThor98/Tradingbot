import test from "node:test";
import assert from "node:assert/strict";

import {
  BENCH_TICKERS,
  CRITERIA_ORDER,
  PILLAR_ORDER,
  catalystTierBadgeHtml,
  fourPillarScorecardHtml,
  instantPassBannerHtml,
  normalizeBriefTicker,
  previewVerdict,
  researchBriefHtml,
  researchBriefListHtml,
  researchBriefMarkdown,
  researchBriefsShellHtml,
  stopAndSizingPlanHtml,
  verdictBannerHtml,
} from "../../webapp/static/modules/researchBriefs.js";

function samplePillars(scores = [4, 4, 4, 4]) {
  return PILLAR_ORDER.map((id, index) => ({
    id,
    label: id,
    score: scores[index],
    passed: scores[index] >= 4,
    evidence: { sample: scores[index] },
    sub_items:
      id === "capital_flows"
        ? {
            heavy_up_volume: {
              id: "heavy_up_volume",
              score: 5,
              evidence: { up_down_vol_ratio_20d: 1.8, up_down_vol_ratio_50d: 1.4, up_vol_vs_50d_avg: 1.2 },
            },
            key_levels_eaten: {
              id: "key_levels_eaten",
              score: 4,
              evidence: {
                absorbed_levels: [
                  {
                    level: 78.4,
                    breakout_date: "2026-12-10",
                    breakout_volume_ratio: 1.6,
                    pullback_depth_pct: 1.2,
                    held_sessions: 5,
                    ease_label: "eaten with ease",
                  },
                ],
              },
            },
            insider_form4: {
              id: "insider_form4",
              score: 3,
              weight: "low",
              caveat: "usually noise",
              evidence: { buy_count: 1, caveat: "usually noise" },
            },
            stock_personality: {
              id: "stock_personality",
              score: 4,
              intraday_source: "daily_fallback",
              intraday_todo: "TODO: wire read-only intraday/minute bar history when available",
              evidence: {
                clv_mean_20d: 0.71,
                clv_mean_50d: 0.66,
                pct_closes_top_quartile_20d: 55,
                pullback_20d: { avg_range_pct: 1.8, avg_pullback_from_swing_high_pct: 2.1, pullback_class: "tight" },
                gap_behavior_20d: { avg_abs_gap_pct: 0.4, max_abs_gap_pct: 1.2, gap_and_go_rate: 0.6, gap_fade_rate: 0.4 },
              },
            },
          }
        : undefined,
  }));
}

function sampleBrief(overrides = {}) {
  return {
    ticker: "NTCT",
    verdict: "NOT_ALL_FOUR_HIGH",
    as_of: "2026-12-30",
    llm_spend_usd: 0,
    sam_confidence: null,
    instant_pass_reasons: [],
    instant_pass_rules: [
      { id: "shrinking_revenue", status: "pass", triggered: false, detail: "YoY revenue growth 8%" },
    ],
    criteria: CRITERIA_ORDER.map((id, index) => ({
      id,
      order: index + 1,
      title: id,
      status: "measured",
      close: 40 + index,
    })),
    pillars: samplePillars(),
    ...overrides,
  };
}

test("shell includes bench chips, generate controls, and Sam confidence selector", () => {
  const html = researchBriefsShellHtml();
  assert.match(html, /Generate 1-Page Brief/);
  assert.match(html, /Print \/ Copy Markdown/);
  assert.match(html, /researchBriefsConfidence/);
  assert.match(html, /Sam confidence/);
  for (const ticker of BENCH_TICKERS) {
    assert.match(html, new RegExp(`data-brief-ticker="${ticker}"`));
  }
});

test("renderer keeps Sam's five criteria in order", () => {
  const html = researchBriefHtml(sampleBrief());
  const positions = CRITERIA_ORDER.map((id) => html.indexOf(`data-criterion="${id}"`));
  assert.ok(positions.every((pos) => pos >= 0));
  assert.deepEqual(positions, [...positions].sort((a, b) => a - b));
  assert.match(html, /1\. Sector Tailwind/);
  assert.match(html, /5\. Price Action/);
  assert.doesNotMatch(html, /instant-pass flags/);
});

test("instant-pass banner lists triggered rules in red styling hook", () => {
  const html = instantPassBannerHtml(
    sampleBrief({
      verdict: "INSTANT_PASS",
      instant_pass_reasons: ["extended_above_50d"],
      instant_pass_rules: [
        {
          id: "extended_above_50d",
          status: "instant_pass",
          triggered: true,
          detail: "Last close is 15.1000% vs 50-day SMA.",
        },
      ],
    }),
  );
  assert.match(html, /INSTANT PASS/);
  assert.match(html, /Extended Above 50d/);
  assert.match(html, /rb-banner--pass/);
});

test("four-pillar scorecard shows Pillar 1 sub-items, noise badge, and intraday TODO", () => {
  const html = fourPillarScorecardHtml(sampleBrief());
  assert.match(html, /Four-pillar edge scorecard/);
  assert.match(html, /data-pillar="capital_flows"/);
  assert.match(html, /data-pillar1="heavy_up_volume"/);
  assert.match(html, /data-pillar1="key_levels_eaten"/);
  assert.match(html, /eaten with ease/);
  assert.match(html, /usually noise/);
  assert.match(html, /low weight/);
  assert.doesNotMatch(html, /daily_fallback/);
  assert.doesNotMatch(html, /TODO: wire read-only intraday\/minute bar history when available/);
  assert.match(html, /Business about to inflect/);
  assert.match(html, /data-pillar="business_about_to_inflect"/);
  assert.doesNotMatch(html, /Quality growth/i);
  assert.match(html, /Range 20d 1.80%/);
  assert.match(html, /gap-and-go 0.60/);
  assert.match(html, /tight/);
  const briefHtml = researchBriefHtml(sampleBrief(), 5);
  assert.match(briefHtml, /All four pass with high confidence/);
});

test("confidence selector preview flips the verdict in real time", () => {
  const brief = sampleBrief({ verdict: "NOT_ALL_FOUR_HIGH", sam_confidence: null });
  const unset = previewVerdict(brief, null);
  assert.equal(unset.verdict, "NOT_ALL_FOUR_HIGH");
  const high = previewVerdict(brief, 5);
  assert.equal(high.verdict, "ALL_FOUR_PASS_HIGH_CONFIDENCE");
  assert.match(verdictBannerHtml(brief, 5), /All four pass with high confidence/);
  assert.match(verdictBannerHtml(brief, 2), /Not all four pass with high confidence/);
  const failed = previewVerdict(sampleBrief({ pillars: samplePillars([4, 3, 4, 4]) }), 5);
  assert.equal(failed.verdict, "NOT_ALL_FOUR_HIGH");
});

test("markdown export keeps numbered criteria and unmeasured honesty", () => {
  const md = researchBriefMarkdown(
    sampleBrief({
      criteria: [{ id: "sector_tailwind", status: "unmeasured", reason: "sector_etf_unresolved" }],
    }),
  );
  assert.match(md, /## 1\. Sector Tailwind/);
  assert.match(md, /## 5\. Price Action/);
  assert.match(md, /Four-pillar edge scorecard/);
  assert.match(md, /usually noise/);
  assert.match(md, /Unmeasured|unmeasured|sector_etf_unresolved/);
  assert.equal(normalizeBriefTicker("ntct"), "NTCT");
  assert.equal(normalizeBriefTicker("bad ticker"), "");
});

test("Pillar 3 card shows the catalyst tier badge and rule note", () => {
  const html = fourPillarScorecardHtml(
    sampleBrief({
      pillars: samplePillars().map((row) =>
        row.id === "catalyst_significance"
          ? {
              ...row,
              catalyst_tier: 4,
              catalyst_tier_label: "T4 Noise — dip buy banned",
              pillar3_eligible: false,
              counts_as_catalyst: false,
              dip_buy_banned: true,
              rule_note: "Tier 4 Noise. Never counts as a catalyst; dip buy stays banned.",
              passed: false,
              score: 0,
            }
          : row,
      ),
    }),
  );
  assert.match(html, /data-pillar="catalyst_significance"/);
  assert.match(html, /T4 Noise/);
  assert.match(html, /dip buy banned/);
  assert.match(html, /Never counts as a catalyst/);
  assert.match(html, /data-catalyst-tier="4"/);
  assert.match(catalystTierBadgeHtml({ catalyst_tier: 2, catalyst_tier_label: "T2 Major" }), /T2 Major/);
});

test("stop and sizing plan is labeled display and planning only", () => {
  const html = stopAndSizingPlanHtml({
    hard_stop_pct: -25,
    size_scale_vs_normal: 0.48,
    starter_fraction_adjusted: 0.24,
    risk_rule_pct: 2,
    label: "Display & planning only — no order execution",
    explanation: "Tier 1 uses a -25% hard stop and 0.48x size.",
  });
  assert.match(html, /Stop and sizing plan/);
  assert.match(html, /-25%/);
  assert.match(html, /0.48x/);
  assert.match(html, /Display &amp; planning only/);
  const briefHtml = researchBriefHtml(
    sampleBrief({
      stop_and_sizing_plan: {
        hard_stop_pct: -12,
        size_scale_vs_normal: 1,
        starter_fraction_adjusted: 0.5,
        risk_rule_pct: 2,
        label: "Display & planning only — no order execution",
      },
    }),
  );
  assert.match(briefHtml, /Stop and sizing plan/);
  const md = researchBriefMarkdown(sampleBrief({ stop_and_sizing_plan: { hard_stop_pct: -25, size_scale_vs_normal: 0.48 } }));
  assert.doesNotMatch(md, /Display & planning only/);
  assert.match(md, /Business about to inflect/);
  assert.doesNotMatch(md, /Quality growth/i);
});

test("Pillar 4 title follows the brief config label", () => {
  const html = fourPillarScorecardHtml(
    sampleBrief({
      pillar_4_label: "Edited inflection label",
      pillar_labels: { pillar_4: "Edited inflection label", business_about_to_inflect: "Edited inflection label" },
    }),
  );
  assert.match(html, /Edited inflection label/);
  assert.doesNotMatch(html, /Quality growth/i);
  const md = researchBriefMarkdown(
    sampleBrief({
      pillar_4_label: "Edited inflection label",
      pillar_labels: { pillar_4: "Edited inflection label" },
    }),
  );
  assert.match(md, /Edited inflection label/);
});

test("scorecard uses the API Pillar 4 label from canonical config", () => {
  const html = fourPillarScorecardHtml(
    sampleBrief({
      pillar_4_label: "Inflection watch",
      pillar_labels: { pillar_4: "Inflection watch" },
    }),
  );
  assert.match(html, /Inflection watch/);
  assert.doesNotMatch(html, /Business about to inflect/);
  assert.doesNotMatch(html, /Quality growth/i);
});

test("legacy quality_growth_business pillar still renders as inflection", () => {
  const brief = sampleBrief({
    pillars: samplePillars().map((row) =>
      row.id === "business_about_to_inflect" ? { ...row, id: "quality_growth_business" } : row,
    ),
  });
  const html = fourPillarScorecardHtml(brief);
  assert.match(html, /Business about to inflect/);
  assert.match(html, /data-pillar="business_about_to_inflect"/);
  assert.doesNotMatch(html, /Quality growth/i);
  const md = researchBriefMarkdown(brief);
  assert.match(md, /Business about to inflect/);
  assert.match(md, /Score: 4/);
});

test("instant-pass banner shows the Tier 1 shrinking-revenue exemption", () => {
  const html = instantPassBannerHtml(
    sampleBrief({
      instant_pass_rules: [
        {
          id: "shrinking_revenue",
          triggered: false,
          exempted: true,
          detail: "Exempted: Tier 1 catalyst pending",
        },
      ],
    }),
  );
  assert.doesNotMatch(html, /instant-pass flags/);
  assert.match(html, /Exempted: Tier 1 catalyst pending/);
});

test("renderer escapes hostile filing and ticker text", () => {
  const html = researchBriefHtml(
    sampleBrief({
      ticker: "<img src=x onerror=alert(1)>",
      as_of: "<script>alert(1)</script>",
      criteria: [
        {
          id: "tech_level_and_moat",
          status: "measured",
          highlights: [{ date: "2026-01-01", change_type: "x", summary: "<script>alert(1)</script>" }],
        },
      ],
    }),
  );
  assert.equal(html.includes("<script>"), false);
  assert.equal(html.includes("<img"), false);
  assert.match(html, /&lt;script&gt;/);
  assert.match(html, /&lt;img/);
});

test("list badges instant-pass flags instead of an unset-confidence verdict", () => {
  const html = researchBriefListHtml({
    rows: [
      { ticker: "NTCT", verdict: "INSTANT_PASS", instant_pass_reasons: ["extended_above_50d"] },
      { ticker: "KLIC", verdict: "NOT_ALL_FOUR_HIGH", instant_pass_reasons: [] },
      { ticker: "<b>X</b>", verdict: "NOT_ALL_FOUR_HIGH", instant_pass_reasons: [] },
    ],
  });
  assert.match(html, /INSTANT PASS: Extended Above 50d/);
  assert.doesNotMatch(html, /instant-pass flags/);
  assert.equal(html.includes("<b>X</b>"), false);
  assert.match(html, /&lt;b&gt;X&lt;\/b&gt;/);
});
