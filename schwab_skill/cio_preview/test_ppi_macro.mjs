import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { PPI_MACRO_CANONICAL } from "./ppiMacroCanonical.js";
import { researchPpiMacroHtml, validatePpiMacroPayload } from "./researchPpiMacro.js";

const dump = JSON.parse(readFileSync(new URL("./out/ppi_macro/ppi-macro.json", import.meta.url), "utf8"));
const payload = dump.data;

assert.equal(Object.isFrozen(PPI_MACRO_CANONICAL), true);
assert.equal(Object.isFrozen(PPI_MACRO_CANONICAL.latest), true);
assert.equal(Object.isFrozen(PPI_MACRO_CANONICAL.months), true);
assert.equal(Object.isFrozen(PPI_MACRO_CANONICAL.months[0]), true);
assert.equal(Object.isFrozen(PPI_MACRO_CANONICAL.chart), true);
assert.equal(Object.isFrozen(PPI_MACRO_CANONICAL.series[0]), true);
assert.equal(Object.isFrozen(PPI_MACRO_CANONICAL.source_pins.raw), true);

const alreadyFrozenRoot = Object.freeze({ nested: { value: 1 }, list: [{ n: 2 }] });
function deepFreeze(value) {
  if (value === null || typeof value !== "object") return value;
  for (const key of Object.keys(value)) deepFreeze(value[key]);
  return Object.freeze(value);
}
deepFreeze(alreadyFrozenRoot);
assert.equal(Object.isFrozen(alreadyFrozenRoot.nested), true);
assert.equal(Object.isFrozen(alreadyFrozenRoot.list[0]), true);

assert.equal(validatePpiMacroPayload(payload).ok, true);
assert.equal(validatePpiMacroPayload(dump).ok, true);
assert.equal(validatePpiMacroPayload(PPI_MACRO_CANONICAL).ok, true);

const html = researchPpiMacroHtml(payload);
assert.match(html, /BLS PPI final demand seasonally adjusted/);
assert.match(html, /159\.731 index/);
assert.match(html, /145\.355 index/);
assert.match(html, /159\.931/);
assert.match(html, /144\.839/);
assert.match(html, /151\.054/);
assert.match(html, /138\.574/);
assert.match(html, /-0\.12505393%/);
assert.match(html, /\+0\.35625764%/);
assert.match(html, /\+5\.74430336%/);
assert.match(html, /\+4\.89341435%/);
assert.match(html, /Units: index/);
assert.match(html, /base Nov 2009=100/);
assert.match(html, /base Aug 2013=100/);
assert.match(html, /level spread is not comparable/);
assert.match(html, /computed SA YoY, not published NSA YoY/);
assert.match(html, /2026-12-30T19:52:55.719Z/);
assert.match(html, /2026-12-15T13:30:00Z/);
assert.match(html, /Observation period latest 2026-11/);
assert.match(html, /Publication and revision of each historical point unknown/);
assert.match(html, /not PIT/);
assert.match(html, /preliminary/);
assert.match(html, /https:\/\/www\.bls\.gov\/ppi\//);
assert.match(html, /https:\/\/www\.bls\.gov\/web\/ppi\/ppi-fdidsf\.htm/);
assert.match(html, /y 142\.576 to 159\.931 index/);
assert.match(html, /y 130\.175 to 145\.355 index/);
assert.match(html, /35\/35 months/);
assert.match(html, /Not promotion, causal, predictive, or alpha/);
assert.match(html, /does not reconstruct original retries/);
assert.equal((html.match(/data-ppi-chart=/g) || []).length, 2);

function unknown(mutator) {
  const forged = structuredClone(payload);
  mutator(forged);
  assert.equal(validatePpiMacroPayload(forged).ok, false);
  const closed = researchPpiMacroHtml(forged);
  assert.match(closed, /Unknown/);
  assert.match(closed, /data-ppi-macro-status="unknown"/);
  assert.doesNotMatch(closed, /159\.731 index/);
}

unknown((row) => {
  row.latest.final_demand_index = "159.800";
});
unknown((row) => {
  row.latest.final_demand_index = "159.800";
  row.latest.final_demand_mom_pct = "-0.08190000";
  row.latest.final_demand_sa_yoy_pct = "+5.79000000";
  row.months[row.months.length - 1].final_demand_index = "159.800";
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
  row.level_spread_comparable = true;
});
unknown((row) => {
  row.computed_sa_yoy_not_published_nsa_yoy = false;
});
unknown((row) => {
  row.months[row.months.length - 1].final_demand_preliminary = false;
});
unknown((row) => {
  row.unit = "percent";
});
unknown((row) => {
  row.official_links = ["https://example.invalid/ppi"];
});
unknown((row) => {
  row.source_pins.raw.sha256 = "0".repeat(64);
});
unknown((row) => {
  row.extra = true;
});

console.log("PASS ppi macro renderer");
