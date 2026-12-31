import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { INFLATION_CPI_CANONICAL } from "./inflationCpiCanonical.js";
import { researchInflationCpiHtml, validateInflationCpiPayload } from "./researchInflationCpi.js";

const dump = JSON.parse(readFileSync(new URL("./out/inflation_cpi/inflation-cpi.json", import.meta.url), "utf8"));
const payload = dump.data;

assert.equal(validateInflationCpiPayload(payload).ok, true);
assert.equal(validateInflationCpiPayload(dump).ok, true);
assert.equal(validateInflationCpiPayload(INFLATION_CPI_CANONICAL).ok, true);

const html = researchInflationCpiHtml(payload);
assert.match(html, /BLS CPI-U seasonally adjusted/);
assert.match(html, /337\.196 index/);
assert.match(html, /340\.732 index/);
assert.match(html, /337\.476/);
assert.match(html, /339\.900/);
assert.match(html, /325\.063/);
assert.match(html, /331\.043/);
assert.match(html, /-0\.08296886297%/);
assert.match(html, /\+0\.24477787585%/);
assert.match(html, /\+3\.73250723706%/);
assert.match(html, /\+2\.92681011228%/);
assert.match(html, /Units: index/);
assert.match(html, /Base period: unknown/);
assert.match(html, /2026-12-30T19:05:29.185434Z/);
assert.match(html, /Observation period latest 2026-11/);
assert.match(html, /Publication and revision clocks unverified/);
assert.match(html, /not PIT/);
assert.match(html, /https:\/\/www\.bls\.gov\/cpi\//);
assert.match(html, /y 309\.698 to 337\.476 index/);
assert.match(html, /y 314\.319 to 340\.732 index/);
assert.match(html, /2025-10 missing/);
assert.match(html, /Oct 2026 YoY Unknown/);
assert.match(html, /Nov 2025 MoM Unknown/);
assert.match(html, /Not promotion, causal, predictive, or alpha/);
assert.equal((html.match(/data-inflation-chart=/g) || []).length, 2);

function unknown(mutator) {
  const forged = structuredClone(payload);
  mutator(forged);
  assert.equal(validateInflationCpiPayload(forged).ok, false);
  const closed = researchInflationCpiHtml(forged);
  assert.match(closed, /Unknown/);
  assert.match(closed, /data-inflation-cpi-status="unknown"/);
  assert.doesNotMatch(closed, /337\.196 index/);
}

unknown((row) => {
  row.latest.all_items_index = "337.200";
});
unknown((row) => {
  row.latest.all_items_index = "337.200";
  row.latest.all_items_mom_pct = "-0.08178400000";
  row.latest.all_items_yoy_pct = "+3.73373700000";
  row.months[row.months.length - 1].all_items_index = "337.200";
  row.payload_digest = "0".repeat(64);
});
unknown((row) => {
  row.retrieval_utc = "2026-12-29T00:00:00.000000Z";
});
unknown((row) => {
  row.pit_certified = true;
});
unknown((row) => {
  row.promotion = true;
});
unknown((row) => {
  row.base_period = "1982-84=100";
});
unknown((row) => {
  row.months.find((item) => item.period === "2025-10").all_items_index = "324.800";
  row.months.find((item) => item.period === "2025-10").missing = false;
});
unknown((row) => {
  row.unit = "percent";
});
unknown((row) => {
  row.official_links = ["https://example.invalid/cpi"];
});
unknown((row) => {
  row.source_pins.recovered_raw.sha256 = "0".repeat(64);
});
unknown((row) => {
  row.extra = true;
});

console.log("PASS inflation cpi renderer");
