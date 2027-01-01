import test from "node:test";
import assert from "node:assert/strict";

import {
  capitalFlowScannerHtml,
  capitalFlowScannerView,
  renderCapitalFlowTable,
} from "../../webapp/static/modules/capitalFlowScanner.js";

const ROW = {
  ticker: "LEAD",
  pillar1_score: 4,
  flow_score: 72.5,
  up_down_vol_ratio_20d: 1.8,
  up_down_vol_ratio_50d: 1.4,
  up_vol_vs_50d_avg: 1.3,
  accum_days_20d: 9,
  accum_days_50d: 18,
  absorbed_levels_count: 2,
  as_of: "2026-12-30",
};

test("unrun snapshot is an empty ranked table", () => {
  const view = capitalFlowScannerView({ ok: true, data: { status: "unrun", rows: [] } });
  assert.equal(view.state, "empty");
  const html = capitalFlowScannerHtml(view);
  assert.equal(view.state, "empty");
  assert.doesNotMatch(html, /LEAD/);
  assert.doesNotMatch(html, /<table/);
  assert.doesNotMatch(html, /Place order|Approve/i);
});

test("ranked table renders required columns and research click-throughs", () => {
  const view = capitalFlowScannerView({
    ok: true,
    data: { status: "ok", as_of: "2026-12-30", scored_count: 1, rows: [ROW], next_nightly_ct: "2026-12-31T18:00-06:00" },
  });
  assert.equal(view.state, "success");
  const table = renderCapitalFlowTable(view.rows);
  assert.match(table, /Pillar 1 Score 1-5/);
  assert.match(table, /Flow Score/);
  assert.match(table, /Up\/Down Vol 20d/);
  assert.match(table, /Up\/Down Vol 50d/);
  assert.match(table, /Up Vol vs 50d Avg/);
  assert.match(table, /Accum Days/);
  assert.match(table, /Levels Eaten/);
  assert.match(table, /As-Of/);
  assert.match(table, /LEAD/);
  assert.match(table, /Ready Bench/);
  assert.match(table, /Research Brief/);
  assert.match(table, /section=filings/);
  assert.match(table, /section=brief/);
  const html = capitalFlowScannerHtml(view);
  assert.match(html, /72\.5/);
  assert.match(html, /6:00 PM CT/);
});

test("a failed load is an error with retry", () => {
  const view = capitalFlowScannerView({ ok: false, error: "capital_flow_scanner failed." });
  assert.equal(view.state, "error");
  assert.equal(view.retry, true);
  assert.match(capitalFlowScannerHtml(view), /data-capital-flow-retry/);
});

test("hostile ticker and error text are escaped", () => {
  const view = capitalFlowScannerView({
    ok: true,
    data: {
      status: "ok",
      as_of: "2026-12-30",
      rows: [{ ...ROW, ticker: `<img src=x onerror=alert(1)>` }],
    },
  });
  const html = capitalFlowScannerHtml(view);
  assert.doesNotMatch(html, /<img src=x/);
  assert.match(html, /&lt;img src=x onerror=alert\(1\)&gt;/);
  const failed = capitalFlowScannerView({ ok: false, error: `<script>alert(1)</script>` });
  const failedHtml = capitalFlowScannerHtml(failed);
  assert.doesNotMatch(failedHtml, /<script>alert/);
  assert.match(failedHtml, /&lt;script&gt;alert\(1\)&lt;\/script&gt;/);
});
