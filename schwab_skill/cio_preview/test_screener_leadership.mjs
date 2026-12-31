/**
 * Leadership merge, preset, and unknown-not-zero checks. No live ports.
 */

import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import {
  CACHED_SCREENER_LEADERSHIP_ENVELOPE_SHA256,
  classifyCachedScreenerLeadershipPayload,
  defaultCachedScreenerUi,
  evaluateCachedScreener,
  exportCachedScreener,
  leadershipEnvelopeDigest,
  mergeCachedScreenerLeadership,
  reduceCachedScreenerUi,
} from "./researchCachedScreener.js";

function canonical(value) {
  if (value === null) return "null";
  if (typeof value === "boolean") return value ? "true" : "false";
  if (typeof value === "number") {
    if (!Number.isFinite(value)) throw new Error("nonfinite");
    return JSON.stringify(value);
  }
  if (typeof value === "string") return JSON.stringify(value);
  if (Array.isArray(value)) return `[${value.map((item) => canonical(item)).join(",")}]`;
  if (value && typeof value === "object") {
    const keys = Object.keys(value).sort();
    return `{${keys.map((key) => `${JSON.stringify(key)}:${canonical(value[key])}`).join(",")}}`;
  }
  throw new Error("unsupported");
}

const R = fileURLToPath(new URL(".", import.meta.url));
const screener = JSON.parse(readFileSync(join(R, "out", "screener_leadership", "cached-screener.json"), "utf8")).data;
const leadership = JSON.parse(
  readFileSync(join(R, "out", "screener_leadership", "cached-screener-leadership.json"), "utf8"),
).data;

assert.equal(classifyCachedScreenerLeadershipPayload(leadership).ok, true);
assert.equal(leadershipEnvelopeDigest(leadership), CACHED_SCREENER_LEADERSHIP_ENVELOPE_SHA256);
assert.equal(
  createHash("sha256").update(canonical(leadership)).digest("hex"),
  CACHED_SCREENER_LEADERSHIP_ENVELOPE_SHA256,
);

const mutatedRet = structuredClone(leadership);
mutatedRet.rows.find((row) => row.ticker === "AAL").ret_63 = 987654;
assert.equal(classifyCachedScreenerLeadershipPayload(mutatedRet).ok, false);

const mutatedDist = structuredClone(leadership);
mutatedDist.rows.find((row) => row.ticker === "AAL").dist_252_close_high_pct = 1000;
assert.equal(classifyCachedScreenerLeadershipPayload(mutatedDist).ok, false);

const mutatedCounts = structuredClone(leadership);
mutatedCounts.counts.metric_unknown.ret_63 = 9999;
assert.equal(classifyCachedScreenerLeadershipPayload(mutatedCounts).ok, false);

const mutatedRejected = structuredClone(leadership);
mutatedRejected.rejected[0].ticker = mutatedRejected.rows[0].ticker;
assert.equal(classifyCachedScreenerLeadershipPayload(mutatedRejected).ok, false);

const mutatedNonSample = structuredClone(leadership);
const nonSample = mutatedNonSample.rows.find((row) => !["A", "AA", "AAPL", "NVDA", "CVX"].includes(row.ticker));
nonSample.ret_126 = 12.345;
assert.equal(classifyCachedScreenerLeadershipPayload(mutatedNonSample).ok, false);
const merged = mergeCachedScreenerLeadership(screener, leadership);
assert.equal(merged.leadership_merged, true);
assert.equal(merged.rows.length, 1469);
assert.equal(typeof merged.rows.find((row) => row.ticker === "AAPL").ret_63, "number");
assert.equal(merged.rows.find((row) => row.ticker === "A").ret_5, screener.rows.find((row) => row.ticker === "A").ret_5);

const failed = mergeCachedScreenerLeadership(screener, { ...leadership, rows: leadership.rows.slice(1) });
assert.equal(failed.leadership_merged, false);
assert.equal(failed.rows.find((row) => row.ticker === "AAPL").ret_63, null);

const baseline = evaluateCachedScreener(merged, defaultCachedScreenerUi());
assert.equal(baseline.matches.length, 1469);
const preset = reduceCachedScreenerUi(defaultCachedScreenerUi(), { type: "preset", id: "leadership63" });
const filtered = evaluateCachedScreener(merged, preset);
assert.equal(filtered.matchCount, 756);
assert.ok(filtered.matches.every((row) => row.ret_63 > 0));
const high = reduceCachedScreenerUi(defaultCachedScreenerUi(), { type: "preset", id: "closeHigh252" });
const highResult = evaluateCachedScreener(merged, high);
assert.equal(highResult.matchCount, 200);

const quote = reduceCachedScreenerUi(defaultCachedScreenerUi(), {
  type: "add",
  field: "ret_5",
  op: "gt",
  value: "0",
});
const quoteResult = evaluateCachedScreener(merged, quote);
assert.equal(quoteResult.matchCount, 977);
assert.ok(quoteResult.matches.every((row) => row.ret_5 > 0));
assert.equal(exportCachedScreener(merged, defaultCachedScreenerUi()).exported, 1469);
assert.equal(exportCachedScreener(merged, preset).exported, 756);
assert.equal(exportCachedScreener(merged, high).exported, 200);
assert.equal(exportCachedScreener(merged, quote).exported, 977);

console.log(
  JSON.stringify({
    ok: true,
    leadership63: filtered.matchCount,
    closeHigh252: highResult.matchCount,
    ret5: quoteResult.matchCount,
  }),
);
