/**
 * Pure earnings calendar contract checks. Synthetic fixtures only.
 */

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import {
  classifyEarningsCalendarPayload,
  createEarningsCalendarSession,
  defaultEarningsCalendarUiState,
  earningsCalendarHtml,
  filterEarningsCalendarRows,
  groupEarningsCalendarRows,
} from "./researchEarningsCalendar.js";

const ROOT = dirname(fileURLToPath(import.meta.url));
const NOW = "2026-12-30T14:30:00Z";
const fixture = (name) => JSON.parse(readFileSync(join(ROOT, "fixtures", "earnings_calendar", `${name}.json`), "utf8"));
const classify = (payload) => classifyEarningsCalendarPayload(payload, { now: NOW });

const representative = classify(fixture("representative"));
assert.equal(representative.ok, true);
assert.equal(representative.rows.length, 3);
assert.equal(representative.counts.receipt_verified, 4);
assert.equal(representative.counts.upcoming_unique, 3);
assert.equal(representative.counts.total_snapshots, 6);
assert.equal(representative.counts.provisional, 2);
assert.equal(representative.counts.events, 0);
assert.notEqual(representative.counts.receipt_verified, representative.rows.length);

const html = earningsCalendarHtml(representative, defaultEarningsCalendarUiState(representative));
assert.match(html, /Earnings calendar/);
assert.match(html, /not a verified issuer clock/);
assert.match(html, /SYNA/);
assert.match(html, /SYNB/);
assert.match(html, /SYND/);
assert.match(html, /negative/);
assert.match(html, /zero/);
assert.match(html, /Unknown/);
assert.match(html, /USD\/share/);
assert.match(html, /Provisional snapshots/);
assert.match(html, /Aggregate only; not shown as rows/);
assert.match(html, /Historical stored snapshot total/);
assert.match(html, /vendor basis, not issuer reconciliation/);
assert.match(html, /Return to previous section/);
assert.equal(/promotion:\s*true|alpha claim|role="alert"/i.test(html), false);

const filtered = filterEarningsCalendarRows(representative.rows, { ticker: "SYNB", showAllDates: true });
assert.equal(filtered.length, 1);
assert.equal(filtered[0].estimate_eps, -0.4);
assert.equal(groupEarningsCalendarRows(representative.rows).length, 2);

assert.equal(classify(fixture("empty")).ok, true);
assert.equal(classify(fixture("empty")).rows.length, 0);
assert.equal(classify(fixture("unavailable")).ok, false);
assert.equal(classify(fixture("malformed")).reason, "row_not_receipt_verified");
assert.equal(classify(fixture("future_receipt")).reason, "future_receipt");
assert.equal(classify(null).status, "unavailable");
assert.equal(classify({ ...fixture("representative"), promotion: true }).ok, false);
assert.equal(classify({ ...fixture("representative"), counts: { ...fixture("representative").counts, receipt_verified: false } }).ok, false);
assert.equal(classify({ ...fixture("representative"), ledger_sha256: "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA" }).ok, true);

const impossible = fixture("representative");
impossible.rows[0].earnings_date = "2027-02-30";
assert.equal(classify(impossible).reason, "row_identity_invalid");

const badAsOf = fixture("representative");
badAsOf.as_of = "2027-02-30";
assert.equal(classify(badAsOf).reason, "as_of_invalid");

const noncanonical = fixture("representative");
noncanonical.capture_at = "2026-12-30T13:16:50.530583+00:00";
assert.equal(classify(noncanonical).reason, "capture_at_invalid");

const verifiedOverTotal = fixture("representative");
verifiedOverTotal.counts.total_snapshots = 0;
verifiedOverTotal.counts.receipt_verified = 1;
verifiedOverTotal.counts.provisional = 0;
verifiedOverTotal.counts.malformed = 0;
assert.equal(classify(verifiedOverTotal).ok, false);

const partition = fixture("representative");
partition.counts.malformed = 1;
assert.equal(classify(partition).reason, "count_partition_mismatch");

const uniqueMismatch = fixture("representative");
uniqueMismatch.counts.upcoming_unique = 2;
assert.equal(classify(uniqueMismatch).reason, "upcoming_unique_mismatch");

const duplicate = fixture("representative");
duplicate.rows.push({ ...duplicate.rows[0] });
duplicate.counts.upcoming_unique = 4;
assert.equal(classify(duplicate).reason, "duplicate_ticker_period");

const nullClocks = fixture("representative");
nullClocks.as_of = null;
nullClocks.capture_at = null;
nullClocks.ledger_sha256 = null;
nullClocks.rows[0].receipt_at = "2099-01-01T00:00:00Z";
assert.equal(classify(nullClocks).ok, false);

const afterCapture = fixture("representative");
afterCapture.rows[0].receipt_at = "2026-12-30T13:16:51Z";
assert.equal(classify(afterCapture).reason, "receipt_after_capture");

const failHtml = earningsCalendarHtml(fixture("unavailable"));
assert.match(failHtml, /failed closed/);
assert.match(failHtml, /Unknown/);
assert.equal(failHtml.includes("SYNA"), false);

let calls = 0;
const session = createEarningsCalendarSession({
  fetchJson: async () => {
    calls += 1;
    if (calls === 1) {
      await new Promise((resolve) => setTimeout(resolve, 40));
      return fixture("representative");
    }
    return fixture("unavailable");
  },
});
const first = session.load();
const second = session.load();
const [slow, fast] = await Promise.all([first, second]);
assert.equal(slow.stale, true);
assert.equal(fast.stale, false);
assert.equal(session.getClassified().status, "unavailable");

const index = readFileSync(join(ROOT, "index.html"), "utf8");
const brief = readFileSync(join(ROOT, "operatorBrief.js"), "utf8");
const nav = readFileSync(join(ROOT, "researchOperatorNavigation.js"), "utf8");
const preview = readFileSync(join(ROOT, "preview.js"), "utf8");
assert.equal((index.match(/role="tab"/g) || []).length, 11);
assert.match(index, /researchEarningsCalendarSection/);
assert.match(brief, /data-ob-earnings-calendar/);
assert.match(nav, /Open Earnings Calendar/);
assert.match(preview, /closeEarningsCalendar/);
assert.match(preview, /btn.tabIndex = active \? 0 : -1/);
assert.equal(preview.includes("btn.tabIndex = -1"), false);
assert.equal(/OPERATOR_NAV_TABS = Object\.freeze\(\[[^\]]*earnings-calendar/.test(nav), false);

console.log("PASS earnings calendar contract");
