/**
 * Fail-closed comparison controller. Caller trusted is ignored.
 */
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import vm from "node:vm";

const ROOT = dirname(fileURLToPath(import.meta.url));
const payload = JSON.parse(readFileSync(join(ROOT, "out", "fundamentals_comparison.json"), "utf8"));
const context = { window: {}, console };
context.window = context;
vm.createContext(context);
vm.runInContext(readFileSync(join(ROOT, "researchFundamentalsComparison.js"), "utf8"), context);
const api = context.ResearchFundamentalsComparison;

const ok = api.classifyFundamentalsComparison(payload, payload);
assert.equal(ok.ok, true);
assert.equal(ok.data.rows.length, 3);
assert.equal(ok.data.receipt_count, 135);
assert.equal(api.lookupTicker("CVX", payload).label, "Unknown");
assert.equal(api.lookupTicker("GOOG", payload).row.issuer_id, "ALPHABET");
assert.equal(api.lookupTicker("GOOGL", payload).row.issuer_id, "ALPHABET");
assert.equal(payload.rows[0].current_ttm.revenue.display, "+478.834");
assert.equal(payload.rows[1].current_ttm.operating_margin.display, "+66.082%");
assert.equal(payload.rows[2].yoy_ttm_revenue.status, "unknown");

function forgedPair(mutator) {
  const incoming = JSON.parse(JSON.stringify(payload));
  const trusted = JSON.parse(JSON.stringify(payload));
  mutator(incoming);
  mutator(trusted);
  return api.classifyFundamentalsComparison(incoming, trusted);
}

assert.equal(forgedPair((row) => { row.rows[0].current_ttm.revenue.raw = 999000000000; row.rows[0].current_ttm.revenue.display = "+999.000"; }).ok, false);
assert.equal(forgedPair((row) => { row.source_pins.aapl_history = "0".repeat(64); }).ok, false);
assert.equal(forgedPair((row) => { row.rows[0].current_ttm.quarters[0].end = "2099-12-31"; }).ok, false);
assert.equal(forgedPair((row) => { row.rows[2].share_classes[0].share_class = "Class Z"; }).ok, false);
assert.equal(forgedPair((row) => { row.rows[0].current_ttm.operating_margin.display = "+999.000%"; }).ok, false);
assert.equal(api.classifyFundamentalsComparison(payload, forgedPair).ok, true);

const forgedTrusted = JSON.parse(JSON.stringify(payload));
forgedTrusted.rows[0].current_ttm.revenue.raw = 999000000000;
assert.equal(api.classifyFundamentalsComparison(payload, forgedTrusted).ok, true);
assert.equal(api.classifyFundamentalsComparison(forgedTrusted, payload).ok, false);
assert.equal(api.classifyFundamentalsComparison(forgedTrusted, forgedTrusted).ok, false);

function fakeNode() {
  return {
    value: "revenue",
    addEventListener() {},
    focus() {
      this.focused = true;
    },
    getAttribute() {
      return null;
    },
  };
}
const host = {
  innerHTML: "",
  querySelectorAll() {
    return [];
  },
  querySelector(sel) {
    if (sel === "select[data-rfc-sort-field]") return fakeNode();
    return null;
  },
};
const rendered = api.renderFundamentalsComparison(host, payload, payload, { sortKey: "revenue", sortDir: "desc" });
assert.equal(rendered.ok, true);
assert.match(host.innerHTML, /\+478\.834 USD bn/);
assert.match(host.innerHTML, /\+158\.063 USD bn/);
assert.match(host.innerHTML, /\+361\.807 USD bn/);
assert.match(host.innerHTML, /\+471\.097 USD bn/);
assert.match(host.innerHTML, /Table monetary figures are USD billions/);
assert.match(host.innerHTML, /Quarter trace amounts are raw USD/);
assert.match(host.innerHTML, /revenue 114477000000 USD/);
assert.match(host.innerHTML, /matched calendar-quarter cadence/);
assert.match(host.innerHTML, /matched 52-week fiscal cadence/);
assert.equal(host.innerHTML.includes("calendar_year_vs_calendar_year_matched"), false);
assert.match(host.innerHTML, /data-rfc-sort-field/);
assert.match(host.innerHTML, /data-rfc-dir="asc"/);
assert.match(host.innerHTML, /data-rfc-dir="desc"/);
assert.match(host.innerHTML, /365-day trailing four calendar quarters/);

console.log("PASS fundamentals comparison controller");
