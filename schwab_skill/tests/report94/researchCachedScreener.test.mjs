import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import {
  evaluateCachedScreener,
  exportCachedScreener,
  normalizeCachedCondition,
  renderCachedScreener,
  paginateCachedMatches,
  sortCachedRows,
} from "../../webapp/static/modules/researchCachedScreener.js";

const data = {
  as_of: "2026-12-29",
  counts: { rejected_rows: 1, unknown_start_tickers: 1 },
  rejected: [{ ticker: "ZZZ", reason: "flagged_price_jump" }],
  rows: [
    { ticker: "AAA", close_date: "2026-12-29", ret_5: 1.5, ret_20: 10, vs_spy_20: 2, unknown_start: false, close: 10 },
    { ticker: "BBB", close_date: "2026-12-29", ret_5: -2, ret_20: null, vs_spy_20: 1, unknown_start: true, close: 20 },
    { ticker: "CCC", close_date: "2026-12-29", ret_5: 0, ret_20: 4, vs_spy_20: -1, unknown_start: false, close: 30 },
    { ticker: "DDD", close_date: "2026-12-29", ret_5: 3, ret_20: 12, vs_spy_20: null, unknown_start: false, close: 40 },
  ],
};
const c = (field, op, value = null) => ({ field, op, value });
const names = (result) => result.matches.map((row) => row.ticker);

test("AND excludes unknown and keeps measured zeros", () => {
  const result = evaluateCachedScreener(data, { combinator: "and", conditions: [c("ret_20", "gte", 10)] });
  assert.deepEqual(names(result), ["AAA", "DDD"]);
  assert.deepEqual([result.observed, result.eligible, result.unknown, result.matchCount, result.notMatching], [4, 3, 1, 2, 1]);
  assert.deepEqual(names(evaluateCachedScreener(data, { conditions: [c("ret_5", "eq", 0)] })), ["CCC"]);
});

test("OR matches any measured true and keeps unknown only when nothing matched", () => {
  const result = evaluateCachedScreener(data, {
    combinator: "or",
    conditions: [c("ret_20", "gte", 10), c("unknown_start", "yes")],
  });
  assert.deepEqual(names(result), ["AAA", "BBB", "DDD"]);
  assert.equal(result.unknown, 0);
  const unknown = evaluateCachedScreener(data, {
    combinator: "or",
    conditions: [c("ret_20", "gte", 50), c("vs_spy_20", "gt", 9)],
  });
  assert.equal(unknown.matchCount, 0);
  assert.equal(unknown.unknown, 2);
});

test("missing selected fields stay unknown rather than false", () => {
  const result = evaluateCachedScreener(data, { conditions: [c("ret_20", "lt", 0)] });
  assert.equal(result.matchCount, 0);
  assert.equal(result.unknown, 1);
  assert.equal(evaluateCachedScreener(data, { conditions: [c("realized_vol_20_pct", "gte", 0)] }).matchCount, null);
});

test("deterministic sort puts missing last and ticker ties break stably", () => {
  const rows = evaluateCachedScreener(data, {}).rows;
  assert.deepEqual(
    sortCachedRows(rows, "ret_20", "desc").map((row) => row.ticker),
    ["DDD", "AAA", "CCC", "BBB"],
  );
  const exported = exportCachedScreener(data, { sortField: "ret_20", sortDir: "desc" });
  assert.equal(exported.csv.split("\n")[1].startsWith("DDD,"), true);
  assert.deepEqual(exported.tickers, ["DDD", "AAA", "CCC", "BBB"]);
});

test("invalid conditions are dropped and renderer stays free of live quotes", () => {
  assert.equal(normalizeCachedCondition(c("ret_5", "gt", Infinity)), null);
  assert.equal(normalizeCachedCondition(c("stage2", "yes")), null);
  const html = renderCachedScreener(data, { conditions: [c("ret_5", "gt", 0)], combinator: "and" });
  assert.match(html, /Cached S&amp;P 1500 screener/);
  assert.match(html, /ZZZ/);
  assert.match(html, /Flagged Price Jump/);
  assert.match(html, /data-cached-screener-combinator/);
  assert.match(html, /data-cached-screener-field/);
  assert.match(html, /Last completed-week close vs 30-week SMA/);
  assert.doesNotMatch(html, /Stage 2/);
  assert.doesNotMatch(html, /live quote from broker/i);
  assert.doesNotMatch(html, /<script>/);
  const unknownRejected = renderCachedScreener({ rows: data.rows, as_of: "2026-12-29" }, {});
  assert.doesNotMatch(unknownRejected, /Rejected current-member list is unavailable/);
  assert.doesNotMatch(unknownRejected, /Rejected count is measured at zero/);
  const source = readFileSync(new URL("../../webapp/static/modules/researchCachedScreener.js", import.meta.url), "utf8");
  assert.doesNotMatch(source, /\bfetch\s*\(/);
  assert.doesNotMatch(source, /researchScreener\.js/);
});

test("pagination keeps full export and csv injection is neutralized", () => {
  const page = paginateCachedMatches(evaluateCachedScreener(data, {}).matches, 2, 2);
  assert.deepEqual(page.rows.map((row) => row.ticker), ["CCC", "DDD"]);
  const exported = exportCachedScreener(
    { rows: [{ ticker: "AAA", close_date: "=1+1", ret_5: 1, unknown_start: false }] },
    {},
  );
  assert.equal(exported.exported, 1);
  assert.match(exported.csv, /'=1\+1/);
});

