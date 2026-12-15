import test from "node:test";
import assert from "node:assert/strict";

import { weeklyHoldingsHtml, weeklyHoldingsView } from "../../webapp/static/modules/weeklyHoldings.js";

test("the flag sits next to both low-volume parts and does not sell", () => {
  const view = weeklyHoldingsView({
    ok: true,
    data: {
      read_only: true,
      holdings: [
        {
          symbol: "NVDA",
          weekly_close: 98.2,
          sma_10w: 110.5,
          below_sma: true,
          flag: "Weekly close below the 10-week SMA",
          break_week_volume_below_average: true,
          volume_slope_negative: false,
          status: "below",
        },
      ],
    },
  });
  assert.equal(view.state, "success");
  const html = weeklyHoldingsHtml(view);
  assert.match(html, /NVDA/);
  assert.match(html, /Weekly close below the 10-week SMA/);
  assert.match(html, /Break-week volume below 10-week average/);
  assert.match(html, /Volume slope from swing high is negative/);
  assert.match(html, /Yes/);
  assert.match(html, /No/);
  assert.doesNotMatch(html, /<button(?![^>]*data-weekly-holdings-retry)|Sell|Place order|Approve/i);
});

test("an empty book and a failed load stay quiet", () => {
  const empty = weeklyHoldingsView({ ok: true, data: { holdings: [] } });
  assert.equal(empty.state, "empty");
  assert.doesNotMatch(weeklyHoldingsHtml(empty), /pill bad/);
  const failed = weeklyHoldingsView({ ok: false, error: "weekly_holdings failed." });
  assert.equal(failed.state, "error");
  assert.match(weeklyHoldingsHtml(failed), /data-weekly-holdings-retry/);
});
