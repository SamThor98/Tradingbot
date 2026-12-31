import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import {
  researchProfitBridgeHtml,
  validateCompanyProfitBridgePayload,
  validateProfitBridgePayload,
} from "./researchProfitBridge.js";

const googDump = JSON.parse(readFileSync(new URL("./out/profit_bridge/alphabet-profit-bridge-GOOG.json", import.meta.url), "utf8"));
const googlDump = JSON.parse(readFileSync(new URL("./out/profit_bridge/alphabet-profit-bridge-GOOGL.json", import.meta.url), "utf8"));
const goog = googDump.data;
const googl = googlDump.data;

assert.equal(validateProfitBridgePayload(goog, { expectedTicker: "GOOG" }).ok, true);
assert.equal(validateProfitBridgePayload(googl, { expectedTicker: "GOOGL" }).ok, true);
assert.equal(validateProfitBridgePayload(googDump, { expectedTicker: "GOOG" }).ok, true);
assert.equal(validateProfitBridgePayload(goog, { expectedTicker: "GOOGL" }).ok, false);
assert.equal(goog.pairs.length, 8);
assert.equal(googl.pairs.length, 8);
for (const row of goog.pairs) {
  assert.equal(typeof row.display.delta_operating_income_usd_bn, "string");
}

const html = researchProfitBridgeHtml(goog, { expectedTicker: "GOOG" });
assert.match(html, /Alphabet operating-income bridge/);
assert.match(html, /\+9\.348/);
assert.match(html, /\+7\.69853/);
assert.match(html, /\+1\.64947/);
assert.match(html, /\+24\.653/);
assert.match(html, /\+29\.935/);
assert.match(html, /\+129\.29/);
assert.match(html, /\+9\.499/);
assert.match(html, /\+9\.090/);
assert.match(html, /\+4\.962/);
assert.match(html, /unaudited 8-K/i);
assert.match(html, /Not causal, predictive, valuation, or alpha/);
assert.match(html, /tabindex="0"/);
assert.match(html, /Source receipts for 2026Q3/);
assert.match(html, /Source receipts for 2025Q4/);
assert.match(html, /Source receipts for 2024Q4/);
assert.match(html, /<button type="button" data-profit-bridge-ticker="GOOGL"/);
assert.doesNotMatch(html, /contribution/i);
assert.doesNotMatch(html, /\+999\.000/);

const googlHtml = researchProfitBridgeHtml(googl, { expectedTicker: "GOOGL" });
assert.match(googlHtml, /Alphabet Class A/);
assert.match(googlHtml, /\+9\.348/);

function unknown(mutator, ticker = "GOOG") {
  const payload = structuredClone(ticker === "GOOG" ? goog : googl);
  mutator(payload);
  assert.equal(validateProfitBridgePayload(payload, { expectedTicker: ticker }).ok, false);
  const closed = researchProfitBridgeHtml(payload, { expectedTicker: ticker });
  assert.match(closed, /Unknown/);
  assert.match(closed, /data-profit-bridge-status="unknown"/);
  assert.doesNotMatch(closed, /\+999\.000/);
}

unknown((payload) => {
  payload.pairs[0].display.delta_operating_income_usd_bn = "+999.000";
});
unknown((payload) => {
  payload.pairs[0].current_period_end = "2099-12-31";
});
unknown((payload) => {
  payload.pairs[0].receipts.current_revenue[0].accession = "2099";
  payload.pairs[0].receipts.current_revenue[0].concept = "2099";
  payload.pairs[0].receipts.current_revenue[0].filed = "2099";
  payload.pairs[0].receipts.current_revenue[0].accepted_at = "2099";
});
unknown((payload) => {
  payload.pit_certified = true;
});
unknown((payload) => {
  payload.pairs[3].receipts.current_operating_income[0].value = 999;
});
unknown((payload) => {
  payload.identity.class_label = "Alphabet Class Z";
});
unknown((payload) => {
  payload.payload_digest = "0".repeat(64);
});
unknown((payload) => {
  payload.authorized = false;
});
unknown((payload) => {
  payload.ticker = "GOOGL";
});
unknown((payload) => {
  payload.as_of = "2026-12-28";
});
unknown((payload) => {
  payload.pairs.push(payload.pairs[0]);
});
unknown((payload) => {
  payload.pairs.pop();
});
unknown((payload) => {
  payload.pairs[0].receipts.current_revenue = [];
});
unknown((payload) => {
  payload.pairs[0].receipts.current_revenue[0].value = 1;
});
unknown((payload) => {
  payload.pairs[0].revenue_effect_usd.numerator += 1;
});
unknown((payload) => {
  payload.pairs[0].revenue_prior_usd = -1;
});
unknown((payload) => {
  payload.pairs[0].revenue_current_usd = 0;
});
unknown((payload) => {
  payload.identity.share_class = "Class A";
});
unknown((payload) => {
  payload.source_pins.issuer.sha256 = "0".repeat(64);
});
unknown((payload) => {
  payload.pairs[0].revenue_current_usd = null;
});
unknown((payload) => {
  payload.pairs[0].revenue_current_usd = "127577000000";
});
unknown((payload) => {
  payload.extra_field = true;
});
unknown((payload) => {
  payload.pairs[0].display.extra = "+1";
});
unknown((payload) => {
  payload.pairs[0].current_start = "2099-01-01";
});
unknown((payload) => {
  payload.pairs[1].prior_period_end = "2099-12-31";
});
unknown((payload) => {
  payload.label = "forged";
});

assert.equal(validateProfitBridgePayload(null, { expectedTicker: "GOOG" }).ok, false);
assert.equal(validateProfitBridgePayload({ status: "ok" }, { expectedTicker: "GOOG" }).ok, false);

const aaplDump = JSON.parse(readFileSync(new URL("./out/company_profit_bridge/company-profit-bridge-AAPL.json", import.meta.url), "utf8"));
const nvdaDump = JSON.parse(readFileSync(new URL("./out/company_profit_bridge/company-profit-bridge-NVDA.json", import.meta.url), "utf8"));
const cvxDump = JSON.parse(readFileSync(new URL("./out/company_profit_bridge/company-profit-bridge-CVX.json", import.meta.url), "utf8"));
const aapl = aaplDump.data;
const nvda = nvdaDump.data;
const cvx = cvxDump.data;

assert.equal(validateCompanyProfitBridgePayload(aapl, { expectedTicker: "AAPL" }).ok, true);
assert.equal(validateCompanyProfitBridgePayload(nvda, { expectedTicker: "NVDA" }).ok, true);
assert.equal(validateCompanyProfitBridgePayload(cvx, { expectedTicker: "CVX" }).ok, true);
assert.equal(validateCompanyProfitBridgePayload(aapl, { expectedTicker: "NVDA" }).ok, false);
assert.equal(aapl.pairs.length, 8);
assert.equal(nvda.pairs.length, 8);
assert.equal(cvx.pair_count, 0);
assert.equal(cvx.net_income_substituted, false);

const aaplHtml = researchProfitBridgeHtml(aapl, { expectedTicker: "AAPL" });
assert.match(aaplHtml, /Company operating-income bridge/);
assert.match(aaplHtml, /\+3\.204/);
assert.match(aaplHtml, /\+3\.80107/);
assert.match(aaplHtml, /-0\.59707/);
assert.match(aaplHtml, /\+7\.493/);
assert.match(aaplHtml, /\+4\.61286/);
assert.match(aaplHtml, /\+2\.88014/);
assert.match(aaplHtml, /Source receipts for FY2026Q4/);
assert.match(aaplHtml, /Source receipts for FY2025Q1/);
assert.match(aaplHtml, /data-profit-bridge-ticker="NVDA"/);
assert.match(aaplHtml, /data-profit-bridge-ticker="CVX"/);
assert.doesNotMatch(aaplHtml, /NetIncomeLoss/);

const nvdaHtml = researchProfitBridgeHtml(nvda, { expectedTicker: "NVDA" });
assert.match(nvdaHtml, /\+41\.510/);
assert.match(nvdaHtml, /\+37\.16725/);
assert.match(nvdaHtml, /\+4\.34275/);
assert.match(nvdaHtml, /\+31\.898/);
assert.match(nvdaHtml, /\+18\.44156/);
assert.match(nvdaHtml, /\+13\.45644/);
assert.match(nvdaHtml, /\+4\.729/);
assert.match(nvdaHtml, /\+11\.69814/);
assert.match(nvdaHtml, /-6\.96914/);

const cvxHtml = researchProfitBridgeHtml(cvx, { expectedTicker: "CVX" });
assert.match(cvxHtml, /Unknown/);
assert.match(cvxHtml, /alias_same_period_conflict/);
assert.match(cvxHtml, /original_quarterly_fact_unavailable/);
assert.match(cvxHtml, /q4_derivation_unavailable/);
assert.match(cvxHtml, /Net income is not substituted/);
assert.doesNotMatch(cvxHtml, /9924/);
assert.doesNotMatch(cvxHtml, /\+3\.204/);

function companyUnknown(mutator, ticker = "AAPL") {
  const source = ticker === "NVDA" ? nvda : ticker === "CVX" ? cvx : aapl;
  const payload = structuredClone(source);
  mutator(payload);
  assert.equal(validateCompanyProfitBridgePayload(payload, { expectedTicker: ticker }).ok, false);
  const closed = researchProfitBridgeHtml(payload, { expectedTicker: ticker });
  assert.match(closed, /Unknown/);
  assert.doesNotMatch(closed, /\+999\.000/);
}

companyUnknown((payload) => {
  payload.pairs[0].display.delta_operating_income_usd_bn = "+999.000";
});
companyUnknown((payload) => {
  payload.pairs[0].current_period_end = "2099-12-31";
});
companyUnknown((payload) => {
  payload.pairs[0].receipts.current_revenue[0].accession = "2099";
  payload.pairs[0].receipts.current_revenue[0].accepted_at = "2099";
});
companyUnknown((payload) => {
  payload.pit_certified = true;
});
companyUnknown((payload) => {
  payload.identity.cik = "0000000000";
  payload.cik = "0000000000";
});
companyUnknown((payload) => {
  payload.pairs[0].fiscal_period = "FY2099Q4";
});
companyUnknown((payload) => {
  payload.source_pins.asgi.sha256 = "0".repeat(64);
});
companyUnknown((payload) => {
  payload.extra_field = true;
});
companyUnknown((payload) => {
  payload.pairs[0].receipts.current_revenue[0].value = 1;
});
companyUnknown((payload) => {
  payload.net_income_substituted = true;
}, "CVX");
companyUnknown((payload) => {
  payload.unknown_quarters[0].revenue_reason = "measured";
}, "CVX");

assert.equal(Object.isFrozen(aapl), false);
assert.equal(validateCompanyProfitBridgePayload(aaplDump, { expectedTicker: "AAPL" }).ok, true);

console.log("PASS profit bridge renderer");
