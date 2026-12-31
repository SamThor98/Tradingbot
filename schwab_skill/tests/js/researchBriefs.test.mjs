import test from "node:test";
import assert from "node:assert/strict";

import {
  BENCH_TICKERS,
  CRITERIA_ORDER,
  instantPassBannerHtml,
  normalizeBriefTicker,
  researchBriefHtml,
  researchBriefMarkdown,
  researchBriefsShellHtml,
} from "../../webapp/static/modules/researchBriefs.js";

function sampleBrief(overrides = {}) {
  return {
    ticker: "NTCT",
    verdict: "REVIEW",
    as_of: "2026-12-30",
    llm_spend_usd: 0,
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
    ...overrides,
  };
}

test("shell includes bench chips and generate controls", () => {
  const html = researchBriefsShellHtml();
  assert.match(html, /Generate 1-Page Brief/);
  assert.match(html, /Print \/ Copy Markdown/);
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
  assert.match(html, /0 instant-pass flags/);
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
  assert.match(html, /extended_above_50d/);
  assert.match(html, /rb-banner--pass/);
});

test("markdown export keeps numbered criteria and unmeasured honesty", () => {
  const md = researchBriefMarkdown(
    sampleBrief({
      criteria: [{ id: "sector_tailwind", status: "unmeasured", reason: "sector_etf_unresolved" }],
    }),
  );
  assert.match(md, /## 1\. Sector Tailwind/);
  assert.match(md, /## 5\. Price Action/);
  assert.match(md, /Unmeasured|unmeasured|sector_etf_unresolved/);
  assert.equal(normalizeBriefTicker("ntct"), "NTCT");
  assert.equal(normalizeBriefTicker("bad ticker"), "");
});
