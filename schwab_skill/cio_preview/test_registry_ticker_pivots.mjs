/**
 * Fail-closed source-registry controller. Caller trusted is ignored.
 */

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import {
  classifySourceRegistry,
  researchSourceRegistryHtml,
  sourceRegistryNav,
  bindResearchSourceRegistry,
} from "./researchSourceRegistry.js";
import { SOURCE_REGISTRY_CANONICAL } from "./sourceRegistryCanonical.js";

const live = JSON.parse(readFileSync(new URL("./out/source_registry.json", import.meta.url), "utf8"));
const src = readFileSync(new URL("./researchSourceRegistry.js", import.meta.url), "utf8");

assert.match(src, /Caller trusted, response/);
assert.equal(Object.isFrozen(SOURCE_REGISTRY_CANONICAL), true);
assert.equal(Object.isFrozen(SOURCE_REGISTRY_CANONICAL.sources), true);
assert.equal(Object.isFrozen(SOURCE_REGISTRY_CANONICAL.sources[0]), true);
assert.equal(Object.isFrozen(SOURCE_REGISTRY_CANONICAL.sources[13]), true);
assert.equal(classifySourceRegistry(live).ok, true);
assert.equal(classifySourceRegistry(live, { payload_digest: "0".repeat(64) }).ok, true);

const html = researchSourceRegistryHtml(live, { forged: true });
assert.match(html, /1469 accepted \/ 28 rejected/);
assert.match(html, /60 input receipts · 8 measured pairs/);
assert.match(html, /71 input receipts · 8 measured pairs/);
assert.match(html, /45 input receipts · 0 measured pairs/);
assert.match(html, /78 input receipts · 12 measured quarters · 8 pairs/);
assert.match(html, /135 unique receipt records/);
assert.match(html, /22 \/ 23 paired months/);
assert.match(html, /34 \/ 35 valid paired months/);
assert.match(html, /35 \/ 35 matched months/);
assert.match(html, /2 illustrative cards/);
assert.match(html, /12 quarters · 2 concepts · 75 receipts/);
assert.match(html, /operating income Unknown/);
assert.match(html, /35 \/ 35 matched months · both series/);
assert.match(html, /3 issuers · 6 full FY rows · 24 original receipts/);
assert.match(html, /Catalog checked-at/);
assert.match(html, /2026-12-30T18:52:58Z/);
assert.match(html, /partial historical membership, not PIT certified/);
assert.match(html, /partial_membership_not_pit_certified/);
assert.match(html, /Sealed research source coverage and clocks/);
assert.match(html, /Open Market Terrain/);
assert.match(html, /Open Company History/);
assert.match(html, /Open Screener/);
assert.match(html, /Return to Data Sources/);
assert.doesNotMatch(html, /data-rsr-open=/);
assert.doesNotMatch(html, /not on this candidate/);
assert.doesNotMatch(html, /Not presently deployed until root activates/);
assert.equal((html.match(/class="rsr-card"/g) || []).length, 14);

function closed(mutator) {
  const incoming = structuredClone(live);
  const trusted = structuredClone(live);
  mutator(incoming);
  mutator(trusted);
  const classified = classifySourceRegistry(incoming, trusted);
  assert.equal(classified.ok, false);
  const closedHtml = researchSourceRegistryHtml(incoming, trusted);
  assert.match(closedHtml, /Unknown/);
  assert.doesNotMatch(closedHtml, /1469 accepted/);
  assert.doesNotMatch(closedHtml, /22 \/ 23/);
}

closed((payload) => {
  payload.sources[1].coverage_label = "9999 accepted / 0 rejected";
});
closed((payload) => {
  payload.sources[4].coverage_present = 12;
  payload.sources[4].status = "ok";
});
closed((payload) => {
  payload.catalog_checked_at = "2099-01-01T00:00:00Z";
});
closed((payload) => {
  payload.sources[0].retrieval_date = "2026-12-30T18:52:58Z";
});
closed((payload) => {
  payload.audience = "tenant";
});
closed((payload) => {
  payload.sources[1].id = "javascript:alert(1)";
});
closed((payload) => {
  payload.sources[12].coverage_label = "99 / 99 matched months · both series";
});
closed((payload) => {
  payload.sources[13].coverage_present = 99;
});
assert.equal(classifySourceRegistry(null).ok, false);
assert.equal(classifySourceRegistry({ status: "unavailable" }).ok, false);
assert.equal(sourceRegistryNav("cached_screener_leadership").tab, "screener");
assert.equal(sourceRegistryNav("not_a_source").label, "Open related desk");
assert.equal(sourceRegistryNav("labor_macro").tab, "terrain");
assert.equal(sourceRegistryNav("ppi_macro").tab, "terrain");
assert.equal(sourceRegistryNav("ppi_macro").anchor, "researchPpiMacroHost");
assert.equal(sourceRegistryNav("annual_cash_conversion").tab, "company-history");
assert.equal(sourceRegistryNav("annual_cash_conversion").anchor, "researchAnnualCashConversionHost");

try {
  SOURCE_REGISTRY_CANONICAL.sources[1].coverage_label = "forged";
  assert.equal(SOURCE_REGISTRY_CANONICAL.sources[1].coverage_label, "1469 accepted / 28 rejected");
} catch {
  assert.equal(SOURCE_REGISTRY_CANONICAL.sources[1].coverage_label, "1469 accepted / 28 rejected");
}

const expectedPivots = { company_profit_bridge_AAPL: "AAPL", company_profit_bridge_NVDA: "NVDA", company_profit_bridge_CVX: "CVX", alphabet_profit_bridge: "GOOGL", cvx_reconciled_history: "CVX" };
for (const [id, symbol] of Object.entries(expectedPivots)) {
  const nav = sourceRegistryNav(id);
  assert.equal(nav.ticker, symbol);
  assert.equal(nav.tab, "company-history");
  assert.equal(nav.anchor, id === "cvx_reconciled_history" ? "researchCvxReconciledHost" : "researchProfitBridgeHost");
  assert.equal(Object.isFrozen(nav), true);
}
let listener; let calls = [];
const host = { addEventListener(name, fn) { listener = fn; }, removeEventListener() {} };
const unbind = bindResearchSourceRegistry(host, { onOpen(...args) { calls.push(args); } });
for (const [id, symbol] of Object.entries(expectedPivots)) {
  // A forged ticker attribute cannot override the exact ID-to-ticker mapping.
  listener({ target: { closest(sel) { return sel === "[data-rsr-nav]" ? { getAttribute(key) { return key === "data-rsr-nav" ? id : "MALICIOUS"; } } : null; } } });
  assert.equal(calls.at(-1)[2], symbol);
}
listener({ target: { closest(sel) { return sel === "[data-rsr-nav]" ? { getAttribute() { return "forged-source"; } } : null; } } });
assert.deepEqual(calls.at(-1), ["sources", "", ""]);
unbind();
assert.doesNotMatch(html, /root activates/);
console.log(JSON.stringify({ ok: true, rows: 14, pivots: 5, forgedTickerIgnored: true }));
