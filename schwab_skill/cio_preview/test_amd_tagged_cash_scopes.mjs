import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { AMD_CASH_CANONICAL, AMD_CASH_DIGEST } from "./amdTaggedCashScopesCanonical.js";
import {
  chartBarGeometry,
  classifyAmdTaggedCashScopes,
  researchAmdTaggedCashScopesHtml,
  scopeCell,
} from "./researchAmdTaggedCashScopes.js";

const disk = JSON.parse(readFileSync(new URL("./out/amd_tagged_cash_scopes.json", import.meta.url), "utf8"));
const renderer = readFileSync(new URL("./researchAmdTaggedCashScopes.js", import.meta.url), "utf8");
assert.equal(disk.payload_digest, AMD_CASH_DIGEST);
assert.equal(Object.isFrozen(AMD_CASH_CANONICAL), true);
assert.equal(Object.isFrozen(AMD_CASH_CANONICAL.periods[0].scopes.total), true);
assert.equal(classifyAmdTaggedCashScopes(disk).ok, true);
assert.equal(classifyAmdTaggedCashScopes(AMD_CASH_CANONICAL).ok, true);
assert.equal(classifyAmdTaggedCashScopes(disk, AMD_CASH_CANONICAL).ok, false);
assert.equal(classifyAmdTaggedCashScopes(disk, AMD_CASH_CANONICAL).reason, "caller_canonical_rejected");
assert.doesNotMatch(renderer, /Math\.abs/);
assert.match(renderer, /from "\.\/amdTaggedCashScopesCanonical\.js"/);

const html = researchAmdTaggedCashScopesHtml(disk);
assert.match(html, /\+939m/);
assert.match(html, /\+2950m/);
assert.match(html, /\+2401m/);
assert.match(html, /\+549m/);
assert.match(html, /\+5109m/);
assert.match(html, /\+7709m/);
assert.match(html, /Unknown/);
assert.match(html, /H1 YTD cumulative/);
assert.match(html, /FY annual cumulative/);
assert.match(html, /atc-card/);
assert.match(html, /Continuing Unknown/);
assert.match(html, /Discontinued Unknown/);
assert.match(html, /0000002488-26-000018/);
assert.match(html, /2026-02-03T23:14:52.000Z/);
assert.match(html, /Official candidate operating cash flow remains Unknown/);
assert.match(html, /Start 2024-12-29 – end 2025-03-29/);
assert.match(html, /90 elapsed days \(end − start\)/);
assert.match(html, /181 elapsed days \(end − start\)/);
assert.match(html, /272 elapsed days \(end − start\)/);
assert.match(html, /363 elapsed days \(end − start\)/);
assert.match(html, /Q1 YTD equals the first-quarter interval/);
assert.match(html, /not a derived standalone quarter series/);
assert.doesNotMatch(html, /atc-chart/);
assert.doesNotMatch(html, /free cash flow/i);
assert.doesNotMatch(html, /TTM cash/);
assert.match(researchAmdTaggedCashScopesHtml(disk, disk), /caller_canonical_rejected/);

const forged = structuredClone(disk);
forged.official_candidate_ocf = 7709000000;
forged.promotion = true;
forged.periods[3].scopes.total.raw = 1;
forged.periods[3].scopes.total.signed_raw = "+1";
forged.periods[3].scopes.total.signed_millions = "+0.000001";
assert.equal(classifyAmdTaggedCashScopes(forged).ok, false);
assert.equal(classifyAmdTaggedCashScopes(forged, forged).ok, false);
assert.match(researchAmdTaggedCashScopesHtml(forged, forged), /Unknown/);

const inferredContinuing = structuredClone(disk);
inferredContinuing.periods[0].scopes.continuing.raw = 939000000;
inferredContinuing.periods[0].scopes.continuing.status = "measured";
assert.equal(classifyAmdTaggedCashScopes(inferredContinuing).ok, false);

const inferredDiscontinued = structuredClone(disk);
inferredDiscontinued.periods[0].scopes.discontinued.raw = 0;
inferredDiscontinued.periods[0].scopes.discontinued.status = "measured";
assert.equal(classifyAmdTaggedCashScopes(inferredDiscontinued).ok, false);

const negative = structuredClone(disk);
negative.periods[3].scopes.total.raw = -7709000000;
negative.periods[3].scopes.total.signed_raw = "-7709000000";
negative.periods[3].scopes.total.signed_millions = "-7709";
assert.equal(classifyAmdTaggedCashScopes(negative).ok, false);

const signedTamper = structuredClone(disk);
signedTamper.periods[1].scopes.continuing.signed_raw = "-2401000000";
assert.equal(classifyAmdTaggedCashScopes(signedTamper).ok, false);

const missing = structuredClone(disk);
missing.periods = missing.periods.slice(0, 3);
assert.equal(classifyAmdTaggedCashScopes(missing).ok, false);

const duplicate = structuredClone(disk);
duplicate.periods[3] = structuredClone(duplicate.periods[2]);
assert.equal(classifyAmdTaggedCashScopes(duplicate).ok, false);

const stale = structuredClone(disk);
stale.as_of = "2026-12-28";
assert.equal(classifyAmdTaggedCashScopes(stale).ok, false);

assert.equal(scopeCell({ status: "measured", raw: 0, signed_millions: "0" }), "0m");
assert.equal(scopeCell({ status: "measured", raw: 0 }), "0m");
assert.equal(scopeCell({ status: "unknown", raw: null }), "Unknown");
assert.equal(scopeCell({ status: "measured", raw: null }), "Unknown");
assert.equal(
  scopeCell({ status: "measured", raw: -1000000, signed_millions: "-1" }),
  "-1m",
);
const zeroGeom = chartBarGeometry(0, 8000, 120, 80);
assert.equal(zeroGeom.kind, "zero");
assert.equal(zeroGeom.signedMillions, 0);
assert.equal(zeroGeom.height, 0);
const posGeom = chartBarGeometry(100, 8000, 120, 80);
assert.equal(posGeom.kind, "positive");
assert.equal(posGeom.signedMillions, 100);
assert.ok(posGeom.y < 120);
const negGeom = chartBarGeometry(-100, 8000, 120, 80);
assert.equal(negGeom.kind, "negative");
assert.equal(negGeom.signedMillions, -100);
assert.equal(negGeom.y, 120);
assert.ok(negGeom.height > 0);
assert.equal(disk.periods.some((period) =>
  ["total", "continuing", "discontinued"].some((scope) => period.scopes[scope].raw === 0),
), false);
console.log("PASS amd tagged cash scopes renderer");
