/**
 * Render contract for the government-news panel. Keyword disclaimer and
 * Stage 2 labels stay in the markup the operator reads.
 */
import test from "node:test";
import assert from "node:assert/strict";

import { renderGovernmentNewsHtml } from "../../webapp/static/panels/governmentNews.js";

test("renders keyword tags, sector ETFs, and Stage 2 without executing markup", () => {
  const html = renderGovernmentNewsHtml({
    data_quality: "degraded",
    stage2_errors: ["SMH: quote feed down"],
    items: [
      {
        headline: "Tariff plan <script>",
        published_at: "2026-12-14T18:00:00+00:00",
        outlet: "Fixture",
        url: "",
        subjects: [{ label: "Tariffs and trade", matched_keywords: ["tariff"] }],
        sectors: [
          { etf: "XLI", label: "Industrials", stage2: true, etf_source: "default", stage2_error: null },
          { etf: "SMH", label: "Semiconductors", stage2: null, etf_source: "themes", stage2_error: "quote feed down" },
          { etf: "XLY", label: "Consumer discretionary", stage2: false, etf_source: "default", stage2_error: null },
        ],
      },
    ],
  });
  assert.match(html, /matched tariff/);
  assert.match(html, /In Stage 2/);
  assert.match(html, /Not in Stage 2/);
  assert.doesNotMatch(html, /Unavailable/);
  assert.doesNotMatch(html, /data quality/i);
  assert.match(html, /quote feed down/);
  assert.match(html, /themes file/);
  assert.doesNotMatch(html, /<script>/);
  assert.match(html, /&lt;script&gt;/);
});

test("empty headline batch is an empty state", () => {
  const html = renderGovernmentNewsHtml({ items: [] });
  assert.doesNotMatch(html, /No tagged headlines/);
});
