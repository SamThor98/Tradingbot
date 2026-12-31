import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { researchRateDriverHtml, validateRateDriverPayload } from "./researchRateDriver.js";
import { researchSpread2s10sHtml, validateSpread2s10sPayload } from "./researchSpread2s10s.js";

const good = JSON.parse(readFileSync(new URL("./out/consolidated/rate-driver.json", import.meta.url), "utf8")).data;
const spread = JSON.parse(readFileSync(new URL("./out/consolidated/spread-2s10s.json", import.meta.url), "utf8")).data;

assert.equal(validateRateDriverPayload(good).ok, true);
const html = researchRateDriverHtml(good);
assert.match(html, /Treasury yield-change driver/);
assert.match(html, /Ordinary 95% t interval/);
assert.match(html, /Not HAC/);
assert.match(html, /Not multiple-test adjusted/);
assert.match(html, /Not causal, predictive, or alpha/);
assert.match(html, /tabindex="0"/);
assert.match(html, /22\/28/);
assert.doesNotMatch(html, /data-rate-driver-status="unknown"/);

function unknown(mutator) {
  const payload = structuredClone(good);
  mutator(payload);
  assert.equal(validateRateDriverPayload(payload).ok, false);
  const closed = researchRateDriverHtml(payload);
  assert.match(closed, /Unknown/);
  assert.match(closed, /data-rate-driver-status="unknown"/);
  assert.doesNotMatch(closed, /data-rate-driver-status="ok"/);
}

unknown((payload) => {
  payload.authorized = false;
});
unknown((payload) => {
  delete payload.sources;
});
unknown((payload) => {
  payload.sources.fred_csv.sha256 = "0".repeat(64);
});
unknown((payload) => {
  payload.names[0].beta_per_bp = 999;
  payload.names[0].beta_per_10bp = 9990;
});
unknown((payload) => {
  payload.names[0].ci95_low_per_bp = 200;
  payload.names[0].ci95_high_per_bp = -200;
  payload.names[0].ci95_low_per_10bp = 2000;
  payload.names[0].ci95_high_per_10bp = -2000;
});
unknown((payload) => {
  payload.names[0].cik = "0000000000";
});
unknown((payload) => {
  payload.source_clock_kind = "point_in_time";
});
unknown((payload) => {
  payload.etf_coverage_unchanged = { allowlist_present: 28, allowlist_requested: 28 };
});

assert.equal(validateSpread2s10sPayload(spread).ok, true);
assert.match(researchSpread2s10sHtml(spread), /\+19 bp/);
assert.match(researchSpread2s10sHtml({ status: "unavailable" }), /Unknown/);

console.log("PASS rate driver renderer");
