/**
 * Labor-macro renderer contract. Canonical equality, not self-reported digest.
 */

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import {
  LABOR_MACRO_DIGEST,
  researchLaborMacroCardsHtml,
  researchLaborMacroPanelHtml,
  validateLaborMacroPayload,
} from "./researchLaborMacro.js";
import { LABOR_MACRO_CANONICAL } from "./laborMacroCanonical.js";

const ROOT = fileURLToPath(new URL(".", import.meta.url));
const payload = JSON.parse(JSON.stringify(LABOR_MACRO_CANONICAL));

assert.equal(validateLaborMacroPayload(payload).ok, true);
assert.equal(payload.payload_digest, LABOR_MACRO_DIGEST);

const cards = researchLaborMacroCardsHtml(payload);
assert.match(cards, /4\.0%/);
assert.match(cards, /61\.8%/);
assert.match(cards, /-0\.1 pp/);
assert.match(cards, /-0\.5 pp/);
assert.match(cards, /-0\.7 pp/);
assert.match(cards, /publication unknown/);

const panel = researchLaborMacroPanelHtml(payload);
assert.match(panel, /Oct 2025 Missing/);
assert.match(panel, /Oct 2025 missing/);
assert.match(panel, /data-labor-chart="LNS14000000"/);
assert.match(panel, /data-labor-chart="LNS11300000"/);
assert.match(panel, /Unemployment rate · LNS14000000 · percent · range 4\.0% to 4\.5%/);
assert.match(panel, /Labor force participation rate · LNS11300000 · percent · range 61\.4% to 62\.6%/);
assert.match(panel, /https:\/\/www\.bls\.gov\/cps\//);
assert.match(panel, /https:\/\/data\.bls\.gov\/timeseries\/LNS14000000/);
assert.match(panel, /https:\/\/data\.bls\.gov\/timeseries\/LNS11300000/);
assert.equal((panel.match(/<svg class="rlm-chart"/g) || []).length, 2);
const unemploymentSvg = panel.split('data-labor-chart="LNS14000000"')[1].split("</svg>")[0];
const participationSvg = panel.split('data-labor-chart="LNS11300000"')[1].split("</svg>")[0];
assert.match(unemploymentSvg, /class="rlm-unemp"/);
assert.doesNotMatch(unemploymentSvg, /class="rlm-part"/);
assert.match(participationSvg, /class="rlm-part"/);
assert.doesNotMatch(participationSvg, /class="rlm-unemp"/);
assert.match(panel, /data-labor-period="2025-10"/);
assert.match(panel, /Missing/);
assert.match(panel, /2026-12-30T18:52:36.396Z/);
assert.match(panel, /seasonally adjusted/);
assert.doesNotMatch(panel, /data-labor-period="2026-12"/);
assert.match(panel, /<data class="rlm-signed mono-nums" value="-0.1">-0.1 pp<\/data>/);

const forged = JSON.parse(JSON.stringify(payload));
forged.signed_unemployment_mom_pp = "-9.9 pp";
forged.payload_digest = payload.payload_digest;
assert.equal(validateLaborMacroPayload(forged).ok, false);
assert.match(researchLaborMacroCardsHtml(forged), /Unknown/);

const filled = JSON.parse(JSON.stringify(payload));
filled.rows = filled.rows.map((row) =>
  row.period === "2025-10"
    ? { ...row, unemployment_missing: false, unemployment_pct: "4.4", unemployment_tenths: 44 }
    : row,
);
assert.equal(validateLaborMacroPayload(filled).ok, false);

const dated = JSON.parse(JSON.stringify(payload));
dated.publication_clock = "2026-12-05";
assert.equal(validateLaborMacroPayload(dated).ok, false);

const src = readFileSync(join(ROOT, "researchLaborMacro.js"), "utf8");
assert.match(src, /Self-reported digest is not trusted/);
console.log("PASS labor macro renderer");
