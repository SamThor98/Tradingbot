/**
 * Company operating-history panel integration.
 * Actual stored route payloads only. No network, no dashboard reload, no data mutation.
 */

import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import {
  COMPANY_OPERATING_HISTORY_FIXED_AS_OF,
  COMPANY_OPERATING_HISTORY_PATH,
  RESEARCH_COMPANY_OPERATING_HISTORY_CSS_HREF,
  classifyCompanyOperatingHistoryPayload,
  companyOperatingHistoryPath,
  companyOperatingHistoryUnsupportedHtml,
  companyOperatingHistoryUpgradeHtml,
  researchCompanyOperatingHistoryHtml,
} from "../../webapp/static/modules/researchCompanyOperatingHistory.js";

const PANEL_SRC = readFileSync(new URL("../../webapp/static/panels/researchDesk.js", import.meta.url), "utf8");
const MODULE_SRC = readFileSync(new URL("../../webapp/static/modules/researchCompanyOperatingHistory.js", import.meta.url), "utf8");
const CSS_SRC = readFileSync(new URL("../../webapp/static/researchCompanyOperatingHistory.css", import.meta.url), "utf8");
const APP_SRC = readFileSync(new URL("../../webapp/static/app.js", import.meta.url), "utf8");

function load(name) {
  return JSON.parse(
    readFileSync(new URL(`../fixtures/js_envelopes/report98_company_operating_history/${name}`, import.meta.url), "utf8"),
  );
}

const AAPL = load("aapl_operating_history.json");
const NVDA = load("nvda_operating_history.json");
const CVX = load("cvx_operating_history.json");
const UNSUPPORTED = load("unsupported_operating_history.json");
const TENANT = load("tenant_closed_operating_history.json");
const INVALID = load("invalid_asof_operating_history.json");

test("actual route envelopes keep reviewed pins, 12 quarters, and accepted receipts", () => {
  for (const payload of [AAPL, NVDA, CVX]) {
    const classified = classifyCompanyOperatingHistoryPayload(payload, {
      ticker: payload.ticker,
      asOf: COMPANY_OPERATING_HISTORY_FIXED_AS_OF,
    });
    assert.equal(classified.ok, true, classified.reason);
    assert.equal(payload.authorization, "operator");
    assert.equal(payload.source_profile, "reviewed_live");
    assert.equal(payload.as_of, "2026-12-29");
    assert.equal(payload.promotion, false);
    assert.equal(payload.pit_certified, false);
    assert.equal(payload.pit_eligible, false);
    assert.equal(payload.backtest_eligible, false);
    assert.equal(payload.quarters.length, 12);
    assert.equal(payload.receipts.every((row) => Boolean(row.accepted_at)), true);
  }
  assert.equal(AAPL.quarters.length + NVDA.quarters.length + CVX.quarters.length, 36);
  assert.equal(AAPL.receipts.length + NVDA.receipts.length + CVX.receipts.length, 176);
  assert.equal(AAPL.status, "ok");
  assert.equal(NVDA.status, "ok");
  assert.equal(CVX.status, "partial");
  assert.equal(AAPL.quarters[0].end, "2026-09-26");
  assert.equal(AAPL.quarters[0].revenue.raw, 114477000000);
  assert.equal(AAPL.quarters[0].derived, true);
  assert.equal(NVDA.quarters[0].end, "2026-10-25");
  assert.equal(NVDA.quarters[0].revenue.raw, 115844000000);
});

test("actual renderer shows latest proof, derived Q4 residual, and CVX unknowns", () => {
  const aapl = researchCompanyOperatingHistoryHtml(AAPL);
  assert.match(aapl, /Latest quarter and filing proof/);
  assert.match(aapl, /Q4 2026/);
  assert.match(aapl, /114477m/);
  assert.match(aapl, /0000320193-26-000026/);
  assert.match(aapl, /filed /);
  assert.match(aapl, /2026-11-03T13:05:15.000Z/);
  assert.match(aapl, /derived/);
  assert.match(aapl, /tabindex="0"/);
  assert.match(aapl, /Twelve-quarter revenue and net income/);
  assert.doesNotMatch(aapl, /D:\\\\|C:\\\\|\/Users\//);

  const nvda = researchCompanyOperatingHistoryHtml(NVDA);
  assert.match(nvda, /12286m/);
  assert.match(nvda, /nine-month residual 1000000/);
  assert.match(nvda, /nine-month residual -1000000/);
  assert.match(nvda, /method not switched/);
  assert.match(nvda, /2023-08-25T23:36:34.000Z/);
  assert.match(nvda, /2023-08-28/);
  assert.match(nvda, /Friday UTC acceptance and Monday filing stay distinct/);

  const cvx = researchCompanyOperatingHistoryHtml(CVX);
  assert.match(cvx, /Alias Same Period Conflict/);
  assert.match(cvx, /—/);
  assert.match(cvx, /9924m/);
  assert.doesNotMatch(cvx, /Reviewed coverage/);
});

test("unsupported, tenant, and invalid envelopes fail closed without measured zeros", () => {
  assert.equal(classifyCompanyOperatingHistoryPayload(UNSUPPORTED).ok, false);
  assert.equal(UNSUPPORTED.reason, "ticker_not_reviewed");
  assert.deepEqual(UNSUPPORTED.quarters, []);
  assert.equal(classifyCompanyOperatingHistoryPayload(TENANT).ok, false);
  assert.equal(TENANT.reason, "tenant_local_reads_forbidden");
  assert.equal(classifyCompanyOperatingHistoryPayload(INVALID).ok, false);
  const unsupported = companyOperatingHistoryUnsupportedHtml("MSFT");
  assert.match(unsupported, /MSFT/);
  assert.doesNotMatch(unsupported, /not yet verified/);
  assert.doesNotMatch(unsupported, /Quarters<\/span><strong[^>]*>0/);
});

test("adversarial identity, cutoff, and eligibility fail closed", () => {
  const missingAuth = structuredClone(AAPL);
  delete missingAuth.authorization;
  assert.equal(classifyCompanyOperatingHistoryPayload(missingAuth).ok, false);
  const wrongTicker = classifyCompanyOperatingHistoryPayload(AAPL, { ticker: "NVDA", asOf: "2026-12-29" });
  assert.equal(wrongTicker.ok, false);
  const wrongCutoff = structuredClone(AAPL);
  wrongCutoff.as_of = "2026-12-28";
  assert.equal(classifyCompanyOperatingHistoryPayload(wrongCutoff).ok, false);
  const promoted = structuredClone(AAPL);
  promoted.promotion = true;
  assert.equal(classifyCompanyOperatingHistoryPayload(promoted).ok, false);
  const wrongCik = structuredClone(AAPL);
  wrongCik.identity.cik = "0001045810";
  assert.equal(classifyCompanyOperatingHistoryPayload(wrongCik).reason, "cik_pin_mismatch");
  assert.equal(companyOperatingHistoryPath("AAPL", "2026-12-29"), "/api/research-desk/company-operating-history?ticker=AAPL&as_of=2026-12-29");
  assert.equal(companyOperatingHistoryPath("MSFT", "2026-12-29"), "");
  assert.equal(companyOperatingHistoryPath("AAPL", "2026-12-28"), "");
  assert.equal(COMPANY_OPERATING_HISTORY_PATH, "/api/research-desk/company-operating-history");
});

test("panel lazily loads only the reviewed company-operating-history path", () => {
  const refresh = PANEL_SRC.split("export async function refreshCompanyDesk")[1].split("function companyOperatingHistoryHostHtml")[0];
  assert.match(refresh, /loadCompanyOperatingHistory/);
  assert.match(refresh, /_companyDeskGate\.begin/);
  assert.match(refresh, /_companyDeskGate\.invalidate/);
  assert.match(refresh, /_companyDeskGate\.isCurrent\(token\)/);
  assert.match(refresh, /nextDeskLoadGen\("researchCompanySection"\)/);
  const afterLoad = refresh.split("await loadInto")[1];
  assert.match(afterLoad, /_companyDeskGate\.isCurrent\(token\)/);
  const loader = PANEL_SRC.split("async function loadCompanyOperatingHistory")[1].split("export async function refreshEarningsDesk")[0];
  assert.match(loader, /companyOperatingHistoryPath/);
  assert.match(loader, /api\.get\(path/);
  assert.match(loader, /out\?\.status === 404/);
  assert.match(loader, /_companyDeskGate\.isCurrent\(token\)/);
  assert.doesNotMatch(loader, /\+\+_operatingHistoryGen/);
  assert.match(loader, /isReviewedOperatingHistoryTicker/);
  assert.doesNotMatch(loader, /yfinance|polygon|schwab|sec\.gov/i);
  assert.match(companyOperatingHistoryUpgradeHtml(), /data-rcoh-status="upgrade"/);
  assert.doesNotMatch(companyOperatingHistoryUpgradeHtml(), /Not served by this backend/i);
  assert.match(PANEL_SRC, /researchCompanyOperatingHistoryHost/);
  assert.doesNotMatch(MODULE_SRC, /\bfetch\s*\(/);
  assert.doesNotMatch(APP_SRC, /company-operating-history/);
  assert.equal(RESEARCH_COMPANY_OPERATING_HISTORY_CSS_HREF, "/static/researchCompanyOperatingHistory.css");
  assert.match(CSS_SRC, /@media \(max-width: 720px\)/);
  assert.match(CSS_SRC, /data-color-theme="dark"/);
  assert.match(CSS_SRC, /overflow-x: clip/);
  assert.match(CSS_SRC, /focus-visible/);
  assert.match(CSS_SRC, /rcoh-docs summary:focus-visible/);
  assert.match(CSS_SRC, /rcoh-table-wrap:focus,/);
  assert.match(CSS_SRC, /text-align: right/);
  assert.match(CSS_SRC, /rcoh-baseline/);
  assert.match(MODULE_SRC, /data-rcoh-sign/);
  assert.match(MODULE_SRC, /duplicate_quarters/);
});
