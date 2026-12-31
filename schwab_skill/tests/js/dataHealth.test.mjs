/**
 * Render contract for the data health panel.
 */
import test from "node:test";
import assert from "node:assert/strict";

import { renderDataHealthHtml } from "../../webapp/static/panels/dataHealth.js";

test("renders cadence colors, no-data, and escaped errors", () => {
  const html = renderDataHealthHtml({
    streams: [
      {
        id: "form4",
        label: "SEC Form 4",
        expected: "Weekdays 18:20 America/Chicago",
        last_refresh: "2026-12-31T18:20:00-06:00",
        row_count: 12,
        freshness: "fresh",
        tone: "ok",
        last_error: null,
        next_run: "2027-01-01T18:20:00-06:00",
        enabled: false,
      },
      {
        id: "fred",
        label: "FRED macro",
        expected: "Daily 18:05 America/Chicago",
        last_refresh: null,
        row_count: null,
        freshness: "no_data",
        tone: "bad",
        last_error: "no data yet <script>",
        next_run: "2026-12-31T18:05:00-06:00",
        enabled: false,
      },
    ],
  });
  assert.match(html, /SEC Form 4/);
  assert.match(html, /Current/);
  assert.match(html, /No data yet/);
  assert.match(html, /data-tone="ok"/);
  assert.match(html, /data-tone="bad"/);
  assert.doesNotMatch(html, /<script>/);
  assert.match(html, /no data yet &lt;script&gt;/);
});

test("empty payload shows the empty alert", () => {
  const html = renderDataHealthHtml({ streams: [] });
  assert.match(html, /No data streams to show/);
});
