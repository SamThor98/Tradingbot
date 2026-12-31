/**
 * Fail-closed valuation controller. Caller trusted and window globals ignored.
 */
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import {
  classifyValuationScope,
  researchValuationScopeHtml,
  canonical,
} from "./researchValuationScope.js";
import {
  VALUATION_SCOPE_CANONICAL,
  VALUATION_SCOPE_DIGEST,
  VALUATION_SCOPE_SHA256,
} from "./valuationScopeCanonical.js";

const ROOT = dirname(fileURLToPath(import.meta.url));
const disk = readFileSync(join(ROOT, "out", "valuation_scope.json"));
const payload = JSON.parse(disk.toString("utf8"));

assert.equal(createHash("sha256").update(disk).digest("hex"), VALUATION_SCOPE_SHA256);
assert.equal(disk.length, 13405);
assert.equal(payload.payload_digest, VALUATION_SCOPE_DIGEST);
assert.equal(canonical(payload), canonical(VALUATION_SCOPE_CANONICAL));
assert.equal(classifyValuationScope(payload, payload).ok, true);
assert.equal(classifyValuationScope(payload, { forged: true }).ok, true);

const html = researchValuationScopeHtml(payload, payload);
assert.match(html, /4\.990T/);
assert.match(html, /37\.756x/);
assert.match(html, /3\.36264T/);
assert.match(html, /14\.862x/);
assert.match(html, /illustrative/);
assert.match(html, /ex-post/);
assert.match(html, /not PIT/);
assert.match(html, /cash_debt_clock_mismatch_vs_shares_date/);
assert.match(html, /no splits detected; not proof of equivalent corporate-action basis/);
assert.match(html, /Unknown/);

function forgedPair(mutator) {
  const incoming = JSON.parse(JSON.stringify(payload));
  const trusted = JSON.parse(JSON.stringify(payload));
  mutator(incoming);
  mutator(trusted);
  return classifyValuationScope(incoming, trusted);
}

assert.equal(forgedPair((row) => { row.cards[0].illustrative_equity_value.exact = "1"; }).ok, false);
assert.equal(forgedPair((row) => { row.cards[0].cover_shares.end = "2099-12-31"; }).ok, false);
assert.equal(forgedPair((row) => { row.cards[0].latest_close.close = "1"; }).ok, false);
assert.equal(forgedPair((row) => { row.cards[0].cover_shares.tag = "WeightedAverageNumberOfDilutedSharesOutstanding"; }).ok, false);
assert.equal(forgedPair((row) => { row.source_pins.ttm_payload = "0".repeat(64); }).ok, false);
assert.equal(forgedPair((row) => { row.cards.push(row.cards[0]); }).ok, false);
assert.equal(forgedPair((row) => { row.cards[0].enterprise_value_estimate.status = "measured"; }).ok, false);
assert.equal(forgedPair((row) => { row.promotion = true; }).ok, false);

const forgedTrusted = JSON.parse(JSON.stringify(payload));
forgedTrusted.cards[0].illustrative_equity_value.exact = "1";
assert.equal(classifyValuationScope(payload, forgedTrusted).ok, true);
assert.equal(classifyValuationScope(forgedTrusted, payload).ok, false);
assert.equal(classifyValuationScope(forgedTrusted, forgedTrusted).ok, false);

assert.equal(Object.isFrozen(VALUATION_SCOPE_CANONICAL), true);
assert.equal(Object.isFrozen(VALUATION_SCOPE_CANONICAL.cards), true);
assert.equal(Object.isFrozen(VALUATION_SCOPE_CANONICAL.cards[0]), true);
assert.equal(Object.isFrozen(VALUATION_SCOPE_CANONICAL.cards[0].cover_shares), true);
assert.equal(Object.isFrozen(VALUATION_SCOPE_CANONICAL.receipts), true);
assert.equal(Object.isFrozen(VALUATION_SCOPE_CANONICAL.receipts[0]), true);
assert.throws(() => {
  VALUATION_SCOPE_CANONICAL.cards[0].ticker = "FORGED";
});
assert.throws(() => {
  VALUATION_SCOPE_CANONICAL.receipts[0].accn = "2099";
});
assert.equal(VALUATION_SCOPE_CANONICAL.cards[0].ticker, "AAPL");
assert.equal(VALUATION_SCOPE_CANONICAL.receipts[0].accn, payload.receipts[0].accn);
assert.equal(createHash("sha256").update(disk).digest("hex"), VALUATION_SCOPE_SHA256);

const src = readFileSync(join(ROOT, "researchValuationScope.js"), "utf8");
assert.match(src, /Caller trusted, response/);
assert.doesNotMatch(src, /window\.VALUATION_SCOPE_TRUSTED/);
assert.match(src, /for \(const item of Object\.values\(value\)\) deepFreeze\(item\);/);
assert.doesNotMatch(src, /Object\.isFrozen\(value\)\) return value/);
console.log("PASS valuation scope controller");
