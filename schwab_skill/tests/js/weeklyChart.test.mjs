import test from "node:test";
import assert from "node:assert/strict";

import { WEEKLY_SMA_WEEKS, chartRequestPath, smaLineData } from "../../webapp/static/modules/weeklyChart.js";

test("the weekly request is one chart URL and the line skips empty SMA values", () => {
  assert.equal(WEEKLY_SMA_WEEKS, 10);
  assert.equal(chartRequestPath("brk.b", "daily"), "/api/chart/brk.b");
  assert.equal(chartRequestPath("MSFT", "weekly"), "/api/chart/MSFT?interval=weekly");
  const candles = [];
  for (let i = 0; i < 12; i += 1) {
    candles.push({ time: 1_700_000_000 + i * 7 * 86400, close: 100 + i, sma_10w: i < 9 ? null : 100 + i });
  }
  const line = smaLineData(candles);
  assert.equal(line.length, 3);
  assert.equal(line[0].value, 109);
  assert.equal(line[0].time, candles[9].time);
});
