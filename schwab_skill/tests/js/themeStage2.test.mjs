import test from "node:test";
import assert from "node:assert/strict";

import { themeStage2Html, themeStage2View } from "../../webapp/static/modules/themeStage2.js";

test("a reference ETF and an equal-weighted theme keep the server Stage 2 flag", () => {
  const view = themeStage2View({
    ok: true,
    data: {
      read_only: true,
      themes: [
        {
          id: "semicap_equipment",
          name: "Semicap equipment",
          basis: "reference_etf",
          symbols: ["SMH"],
          status: "stage_2",
          stage2: true,
          note: "Seeded with the reference ETF only.",
          unresolved: [],
        },
        {
          id: "government_news",
          name: "Government news",
          basis: "placeholder",
          symbols: [],
          status: "placeholder",
          stage2: null,
          note: "headline-to-sector tracker, not a ticker basket",
          unresolved: [],
        },
      ],
      sectors: [{ symbol: "XLK", status: "not_stage_2", stage2: false }],
    },
  });
  assert.equal(view.state, "success");
  const html = themeStage2Html(view);
  assert.match(html, /Semicap equipment/);
  assert.match(html, /Reference ETF SMH/);
  assert.match(html, /Stage 2/);
  assert.match(html, /Not a ticker basket/);
  assert.match(html, /headline-to-sector tracker/);
  assert.match(html, /XLK/);
  assert.match(html, /Not Stage 2/);
  assert.doesNotMatch(html, /<input|<textarea|Approve|Place order|Sell/i);
});

test("a failed load offers retry and does not invent Stage 2", () => {
  const view = themeStage2View({ ok: false, error: "theme_stage2 failed." });
  assert.equal(view.state, "error");
  assert.equal(view.themes.length, 0);
  const html = themeStage2Html(view);
  assert.match(html, /data-theme-stage2-retry/);
  assert.match(html, /theme_stage2 failed/);
  assert.doesNotMatch(html, /pill good/);
});
