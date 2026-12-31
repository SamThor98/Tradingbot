import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { RETAIL_SALES_CANONICAL } from "./retailSalesCanonical.js";
import { researchRetailSalesHtml, validateRetailSalesPayload } from "./researchRetailSales.js";

const dump = JSON.parse(readFileSync(new URL("./out/retail_sales/retail-sales.json", import.meta.url), "utf8"));
const payload = dump.data;

assert.equal(validateRetailSalesPayload(payload).ok, true);
assert.equal(validateRetailSalesPayload(dump).ok, true);
assert.equal(validateRetailSalesPayload(RETAIL_SALES_CANONICAL).ok, true);

const html = researchRetailSalesHtml(payload);
assert.match(html, /Census retail and food services sales/);
assert.match(html, /\$748\.738 billion/);
assert.match(html, /\$748\.693 billion/);
assert.match(html, /\$704\.706 billion/);
assert.match(html, /\+0\.00601047%/);
assert.match(html, /\+6\.24827942%/);
assert.match(html, /USD billions/);
assert.match(html, /millions of dollars/);
assert.match(html, /Raw header does not state seasonal adjustment or units/);
assert.match(html, /seasonally adjusted, including holiday and trading-day adjustment/);
assert.match(html, /Nominal sales, not real/);
assert.match(html, /2026-12-30T19:27:18.433Z/);
assert.match(html, /Observation period latest 2026-11/);
assert.match(html, /Publication and revision clocks unknown/);
assert.match(html, /not PIT/);
assert.match(html, /https:\/\/www\.census\.gov\/retail\/marts\/www\/adv44X72\.txt/);
assert.match(html, /https:\/\/www\.census\.gov\/retail\/marts\/www\/timeseries\.html/);
assert.match(html, /y 660\.602 to 748\.738 USD billions/);
assert.match(html, /December 2026 absent/);
assert.match(html, /denominator 2026-10/);
assert.match(html, /denominator 2025-11/);
assert.match(html, /35\/35 months/);
assert.match(html, /Not promotion, causal, predictive, or alpha/);
assert.match(html, /full test-bundle verification not claimed/);

function unknown(mutator) {
  const forged = structuredClone(payload);
  mutator(forged);
  assert.equal(validateRetailSalesPayload(forged).ok, false);
  const closed = researchRetailSalesHtml(forged);
  assert.match(closed, /Unknown/);
  assert.match(closed, /data-retail-sales-status="unknown"/);
  assert.doesNotMatch(closed, /\$748\.738 billion/);
}

unknown((row) => {
  row.latest.sales_billions_usd = "748.800";
});
unknown((row) => {
  row.latest.sales_millions_usd = 748800;
  row.latest.sales_billions_usd = "748.800";
  row.latest.mom_pct = "+0.01429100";
  row.latest.yoy_pct = "+6.25707700";
  row.months[row.months.length - 1].sales_millions_usd = 748800;
  row.months[row.months.length - 1].sales_billions_usd = "748.800";
  row.payload_digest = "0".repeat(64);
});
unknown((row) => {
  row.retrieval_utc = "2026-12-29T00:00:00.000Z";
});
unknown((row) => {
  row.pit_certified = true;
});
unknown((row) => {
  row.promotion = true;
});
unknown((row) => {
  row.raw_header_states_sa_or_units = true;
});
unknown((row) => {
  row.nominal_not_real = false;
  row.real_inflation_adjusted = true;
});
unknown((row) => {
  row.december_2026_present = true;
});
unknown((row) => {
  row.source_url = "https://example.invalid/retail";
});
unknown((row) => {
  row.source_pins.raw.sha256 = "0".repeat(64);
});
unknown((row) => {
  row.full_transfer_test_bundle_verified = true;
});
unknown((row) => {
  row.extra = true;
});

console.log("PASS retail sales renderer");
