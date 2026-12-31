/**
 * Pure company financing contract checks. Synthetic fixtures plus adversarial probes.
 */

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import {
  classifyCompanyFinancingPayload,
  companyFinancingHtml,
  createCompanyFinancingSession,
  signedNetPosition,
} from "./researchCompanyFinancing.js";

const ROOT = dirname(fileURLToPath(import.meta.url));
const fixture = (name) => JSON.parse(readFileSync(join(ROOT, "fixtures", "company_financing", `${name}.json`), "utf8"));
const classify = (payload, expectedTicker = "AAPL") => classifyCompanyFinancingPayload(payload, { expectedTicker });
const clone = (value) => JSON.parse(JSON.stringify(value));

const representative = classify(fixture("representative"));
assert.equal(representative.ok, true);
assert.equal(representative.rows.length, 6);
assert.equal(representative.ticker, "AAPL");
assert.equal(representative.as_of, "2026-12-29");
assert.equal(representative.rows[0].period_end < representative.rows.at(-1).period_end, true);

const html = companyFinancingHtml(representative);
assert.match(html, /Company financing/);
assert.match(html, /Net debt/);
assert.match(html, /Net cash/);
assert.match(html, /USD bn/);
assert.match(html, /raw /);
assert.match(html, /Unknown/);
assert.match(html, /as stored; sign not reversed/);
assert.match(html, /Accepted /);
assert.match(html, /Filed /);
assert.equal(html.includes("SYNTHETIC FIXTURE"), false);
assert.match(html, /Return to previous section/);
assert.match(html, /interest-bearing debt/);
assert.match(html, /cash and cash equivalents/);
assert.match(html, /prior reporting instant/);
assert.equal(/<canvas|<svg|chart\.js/i.test(html), false);
assert.match(html, /No chart is drawn/);
assert.equal(/promotion:\s*true|alpha claim|role="alert"/i.test(html), false);
assert.equal(html.includes(">0.00 USD bn<") || html.includes("0.00 USD bn"), true);

assert.equal(signedNetPosition(70_000_000_000).label, "Net debt");
assert.equal(signedNetPosition(-22_000_000_000).label, "Net cash");
assert.equal(signedNetPosition(0).label, "Net cash/debt zero");
assert.equal(signedNetPosition(null).label, "Unknown");

assert.equal(classify(fixture("partial")).ok, true);
assert.equal(classify(fixture("partial")).status, "partial");
assert.equal(classify(fixture("unavailable")).ok, false);
assert.equal(classify(fixture("malformed")).reason, "period_end_invalid");
assert.equal(classify(null).status, "unavailable");
assert.equal(classify({ ...fixture("representative"), promotion: true }).ok, false);
assert.equal(classify(fixture("nvda"), "AAPL").reason, "ticker_mismatch");
assert.equal(classify(fixture("nvda"), "NVDA").ok, true);

const unknownZero = fixture("representative");
unknownZero.rows[2].capex_usd = null;
unknownZero.rows[2].free_cash_flow_usd = null;
unknownZero.rows[2].receipts.capex_usd = [];
assert.equal(classify(unknownZero).ok, true);
assert.match(companyFinancingHtml(classify(unknownZero)), /Unknown/);
assert.equal(companyFinancingHtml(classify(unknownZero)).includes("Capex</dt><dd><span data-rcf-kind=\"unknown\">Unknown"), true);

const badAsOf = fixture("representative");
badAsOf.as_of = "2027-02-30";
assert.equal(classify(badAsOf).reason, "as_of_invalid");

const futurePeriod = fixture("representative");
futurePeriod.rows[5].period_end = "2027-01-01";
assert.equal(classify(futurePeriod).reason, "row_after_as_of");

const badReceipt = fixture("representative");
badReceipt.rows[0].receipts.cash_usd[0].accepted_at = "2025-07-15T21:00:00+00:00";
assert.equal(classify(badReceipt).reason, "receipt_invalid");

const tooFew = fixture("representative");
tooFew.rows = tooFew.rows.slice(0, 3);
assert.equal(classify(tooFew).reason, "quarter_count_invalid");

const eur = clone(fixture("representative"));
eur.rows[0].receipts.cash_usd[0].unit = "EUR";
assert.equal(classify(eur).reason, "receipt_invalid");

const futureAccept = clone(fixture("representative"));
futureAccept.rows[0].accepted_at = "2099-01-01T00:00:00Z";
futureAccept.rows[0].receipts.cash_usd[0].accepted_at = "2099-01-01T00:00:00Z";
assert.equal(classify(futureAccept).ok, false);

const wrongRaw = clone(fixture("representative"));
wrongRaw.rows[0].receipts.cash_usd[0].value = 1;
assert.equal(classify(wrongRaw).reason, "receipt_parity_invalid");

const absentCash = clone(fixture("representative"));
absentCash.rows[0].receipts.cash_usd = [];
assert.equal(classify(absentCash).reason, "receipt_parity_invalid");

const forgedNet = clone(fixture("representative"));
forgedNet.rows[0].net_debt_usd = 1;
assert.equal(classify(forgedNet).reason, "derived_mismatch");

const forgedFcf = clone(fixture("representative"));
forgedFcf.rows[0].free_cash_flow_usd = 1;
assert.equal(classify(forgedFcf).reason, "derived_mismatch");

const absentSchema = clone(fixture("representative"));
delete absentSchema.schema_id;
assert.equal(classify(absentSchema).reason, "schema_invalid");

const pitTrue = clone(fixture("representative"));
pitTrue.pit_eligible = true;
assert.equal(classify(pitTrue).reason, "pit_eligible");

const syntheticReason = clone(fixture("representative"));
syntheticReason.reason = "synthetic";
assert.equal(classify(syntheticReason).reason, "source_pins_invalid");

const syntheticMember = clone(fixture("representative"));
syntheticMember.source_pins.companyfacts_member = "SYNTHETIC_FAKE";
assert.equal(classify(syntheticMember).reason, "source_pins_invalid");

const syntheticCik = clone(fixture("representative"));
syntheticCik.source_pins.cik = "0000000000";
assert.equal(classify(syntheticCik).reason, "source_pins_invalid");

const inventedCash = clone(fixture("representative"));
inventedCash.rows[0].receipts.cash_usd[0].concept = "InventedCashConcept";
assert.equal(classify(inventedCash).reason, "receipt_invalid");

const staleClocks = clone(fixture("representative"));
staleClocks.rows[5].period_end = "2026-06-27";
staleClocks.rows[5].filed = "2020-01-15";
staleClocks.rows[5].accepted_at = "2020-01-15T21:00:00Z";
for (const list of Object.values(staleClocks.rows[5].receipts)) {
  if (!Array.isArray(list)) continue;
  for (const item of list) {
    item.filed = "2020-01-15";
    item.accepted_at = "2020-01-15T21:00:00Z";
  }
}
assert.equal(classify(staleClocks).reason, "period_clock_invalid");

const derivedReceipt = clone(fixture("representative"));
derivedReceipt.rows[0].receipts.net_debt_usd = [clone(derivedReceipt.rows[0].receipts.cash_usd[0])];
assert.equal(classify(derivedReceipt).reason, "derived_receipt_fabricated");

const failHtml = companyFinancingHtml(fixture("unavailable"));
assert.match(failHtml, /failed closed/);
assert.match(failHtml, /Unknown/);
assert.equal(failHtml.includes("28.00 USD bn"), false);

let calls = 0;
const session = createCompanyFinancingSession({
  expectedTicker: "AAPL",
  fetchJson: async (path) => {
    calls += 1;
    if (path.includes("ticker=AAPL") && calls === 1) {
      await new Promise((resolve) => setTimeout(resolve, 40));
      return fixture("representative");
    }
    return fixture("nvda");
  },
});
const first = session.load("AAPL");
const second = session.load("NVDA");
const [slow, fast] = await Promise.all([first, second]);
assert.equal(slow.stale, true);
assert.equal(fast.stale, false);
assert.equal(session.getTicker(), "NVDA");
assert.equal(session.getClassified().ticker, "NVDA");

const index = readFileSync(join(ROOT, "index.html"), "utf8");
const brief = readFileSync(join(ROOT, "operatorBrief.js"), "utf8");
const nav = readFileSync(join(ROOT, "researchOperatorNavigation.js"), "utf8");
const preview = readFileSync(join(ROOT, "preview.js"), "utf8");
assert.equal((index.match(/role="tab"/g) || []).length, 11);
assert.match(index, /researchCompanyFinancingSection/);
assert.match(brief, /data-ob-company-financing/);
assert.match(nav, /Open Company Financing/);
assert.match(preview, /closeCompanyFinancing/);
assert.match(preview, /\/api\/research-desk\/company-financing/);
assert.match(preview, /btn.tabIndex = active \? 0 : -1/);
assert.equal(preview.includes("btn.tabIndex = -1"), false);
assert.equal(/OPERATOR_NAV_TABS = Object\.freeze\(\[[^\]]*company-financing/.test(nav), false);

console.log("PASS company financing contract");
