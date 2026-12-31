import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { researchCvxReconciledHistoryHtml, validateCvxReconciledPayload } from "./researchCvxReconciledHistory.js";

const dump = JSON.parse(
  readFileSync(new URL("./out/cvx_mount/reconciled-cvx-operating-history.json", import.meta.url), "utf8"),
);
const canonical = JSON.parse(
  readFileSync(new URL("./out/cvx/cvx_reconciled_result.json", import.meta.url), "utf8"),
);
const live = dump.data;

assert.equal(validateCvxReconciledPayload(live, { expectedTicker: "CVX" }).ok, true);
assert.equal(validateCvxReconciledPayload(dump, { expectedTicker: "CVX" }).ok, true);
assert.equal(validateCvxReconciledPayload(canonical, { expectedTicker: "CVX" }).ok, true);

const html = researchCvxReconciledHistoryHtml(live, { expectedTicker: "CVX" });
assert.match(html, /CVX distinct tagged revenue measures/);
assert.match(html, /67\.798/);
assert.match(html, /49\.726/);
assert.match(html, /65\.237/);
assert.match(html, /48\.169/);
assert.match(html, /\+36\.343/);
assert.match(html, /\+35\.434/);
assert.match(html, /47\.180/);
assert.match(html, /48\.933/);
assert.match(html, /genuine arithmetic/);
assert.match(html, /us-gaap:Revenues/);
assert.match(html, /RevenueFromContractWithCustomerExcludingAssessedTax/);
assert.match(html, /cvx-legend-revenues/);
assert.match(html, /cvx-legend-contract/);
assert.match(html, /accent fill/);
assert.match(html, /contract fill/);
assert.doesNotMatch(html, /Dark bars/);
assert.doesNotMatch(html, /Light bars/);
assert.match(html, /Operating income Unknown/);
assert.match(html, /Original CVX company-operating-history route remains Unknown/);
assert.match(html, /75/);
assert.doesNotMatch(html, /\+999/);
assert.equal(live.receipts.length, 75);
assert.equal(live.quarters[11].revenue_lines.us_gaap_revenues.raw, 47180000000);
assert.equal(live.quarters[11].revenue_lines.us_gaap_contract_revenue_excluding_assessed_tax.raw, 48933000000);
assert.equal(live.quarters[0].operating_income.raw, null);

function unknown(mutator) {
  const payload = structuredClone(live);
  mutator(payload);
  assert.equal(validateCvxReconciledPayload(payload, { expectedTicker: "CVX" }).ok, false);
  const closed = researchCvxReconciledHistoryHtml(payload, { expectedTicker: "CVX" });
  assert.match(closed, /Unknown/);
  assert.match(closed, /data-cvx-reconciled-status="unknown"/);
  assert.doesNotMatch(closed, /\+999/);
  assert.doesNotMatch(closed, /67\.798/);
}

unknown((payload) => {
  payload.authorized = false;
});
unknown((payload) => {
  payload.audience = "tenant";
});
unknown((payload) => {
  payload.receipts[0].accn = "2099";
  payload.receipts[0].accepted_at = "2099";
  payload.receipts[0].filed = "2099";
});
unknown((payload) => {
  payload.provenance.companyfacts_sha256 = "0".repeat(64);
  payload.provenance.reviewed_cvx_sha256 = "0".repeat(64);
  payload.provenance.submissions_sha256 = "0".repeat(64);
});
unknown((payload) => {
  payload.latest_yoy.us_gaap_revenues.ratio = "9.99";
});
unknown((payload) => {
  payload.pit_eligible = true;
});
unknown((payload) => {
  payload.trace_12q[0].end = "2099-12-31";
});
unknown((payload) => {
  payload.extra_field = true;
});
unknown((payload) => {
  payload.identity.mapping_strength = "weak";
  payload.identity.entity_name = "Chevron Class Z";
});
unknown((payload) => {
  payload.latest_yoy.us_gaap_revenues.prior_raw = 0;
});

assert.equal(validateCvxReconciledPayload(null, { expectedTicker: "CVX" }).ok, false);
assert.equal(validateCvxReconciledPayload({ status: "ok" }, { expectedTicker: "CVX" }).ok, false);

console.log("PASS cvx guarded renderer");
