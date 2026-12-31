import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import vm from "node:vm";

const ROOT = dirname(fileURLToPath(import.meta.url));
const disk = readFileSync(join(ROOT, "out", "annual_cash_conversion.json"));
assert.equal(createHash("sha256").update(disk).digest("hex"), "716fb63dec57495dbc1dd7118c408d5425ba2a6202c043c777fcb119e365674c");
assert.equal(disk.length, 15550);
const payload = JSON.parse(disk.toString("utf8"));

const context = { window: {}, console };
context.window = context;
vm.createContext(context);

const canonicalSrc = readFileSync(join(ROOT, "annualCashConversionCanonical.js"), "utf8").replaceAll(
  "export const ",
  "var ",
);
vm.runInContext(canonicalSrc, context);

let renderer = readFileSync(join(ROOT, "researchAnnualCashConversion.js"), "utf8");
renderer = renderer.replace(/import \{[\s\S]*?\} from "\/annualCashConversionCanonical.js";\r?\n/, "");
vm.runInContext(renderer, context);

const api = context.ResearchAnnualCashConversion;
assert.equal(Object.isFrozen(context.ANNUAL_CASH_CANONICAL), true);
assert.equal(Object.isFrozen(context.ANNUAL_CASH_CANONICAL.issuers[0].current.capex), true);
assert.equal(api.classifyAnnualCashConversion(payload, { forged: true }).ok, true);

const forged = JSON.parse(JSON.stringify(payload));
forged.issuers[0].current.free_cash_flow.raw = 1;
assert.equal(api.classifyAnnualCashConversion(forged, payload).ok, false);

const host = { innerHTML: "" };
api.renderAnnualCashConversion(host, payload, { caller: "trusted" });
assert.match(host.innerHTML, /elapsed start-to-end days \(exclusive\)/);
assert.match(host.innerHTML, /145.097 USD bn/);
assert.match(host.innerHTML, /raw 145097000000 USD/);
assert.match(host.innerHTML, /Payments(?:<wbr>)?To(?:<wbr>)?Acquire(?:<wbr>)?Productive(?:<wbr>)?Assets/);
assert.match(host.innerHTML, /productive assets, distinct from PP&amp;E/);
assert.match(host.innerHTML, /fy_duration_mismatch/);
assert.match(host.innerHTML, /revenue_taxonomy_mismatch/);
assert.match(host.innerHTML, /Not TTM/);
assert.doesNotMatch(host.innerHTML, /363 days/);
console.log("PASS annual cash mount renderer");
