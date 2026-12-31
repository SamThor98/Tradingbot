/**
 * Actual backend financing JSON contract. Direct dumps from ASGI, not fixtures.
 */

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { classifyCompanyFinancingPayload, companyFinancingHtml } from "./researchCompanyFinancing.js";

const ROOT = dirname(fileURLToPath(import.meta.url));
const TICKERS = ["AAPL", "NVDA", "CVX", "AMAT", "LRCX", "KLAC", "ACMR", "AEHR"];
const load = (ticker) => JSON.parse(readFileSync(join(ROOT, "out", `company-financing-${ticker}.json`), "utf8"));
const classify = (payload, expectedTicker) => classifyCompanyFinancingPayload(payload, { expectedTicker });
const clone = (value) => JSON.parse(JSON.stringify(value));

const expected = {
  AAPL: {
    period_end: "2026-09-26",
    fiscal_period: "2026FY",
    cash_usd: 36305000000,
    debt_usd: 80111000000,
    net_debt_usd: 43806000000,
    equity_usd: 112093000000,
    debt_equity: 0.7146833432952995,
    html: [/36\.305 USD bn/, /80\.111 USD bn/, /43\.806 USD bn/, /112\.093 USD bn/, /0\.714683/, /2026FY annual closing instant/],
  },
  NVDA: {
    period_end: "2026-10-25",
    fiscal_period: "2027Q3",
    cash_usd: 29089000000,
    debt_usd: 32371000000,
    net_debt_usd: 3282000000,
    equity_usd: 266666000000,
    debt_equity: 0.1213915534788837,
    html: [/29\.089 USD bn/, /32\.371 USD bn/, /3\.282 USD bn/, /266\.666 USD bn/, /0\.121392/],
  },
  CVX: {
    period_end: "2026-09-30",
    fiscal_period: "2026Q3",
    cash_usd: null,
    debt_usd: null,
    net_debt_usd: null,
    equity_usd: 194327000000,
    debt_equity: null,
    html: [/194\.327 USD bn/, /Unknown/, /2025FY annual closing instant|2024FY annual closing instant/],
  },
  AMAT: {
    period_end: "2026-10-25",
    fiscal_period: "2026FY",
    cash_usd: 7239000000,
    debt_usd: 7732000000,
    net_debt_usd: 493000000,
    equity_usd: 26106000000,
    debt_equity: 0.2961771240327894,
    html: [/7\.239 USD bn/, /7\.732 USD bn/, /26\.106 USD bn/, /2026FY annual closing instant/],
  },
  LRCX: {
    period_end: "2026-09-27",
    fiscal_period: "2027Q1",
    cash_usd: 7437384000,
    debt_usd: null,
    net_debt_usd: null,
    equity_usd: 13908474000,
    debt_equity: null,
    html: [/7\.437 USD bn/, /13\.908 USD bn/, /Unknown/],
  },
  KLAC: {
    period_end: "2026-09-30",
    fiscal_period: "2027Q1",
    cash_usd: 1531950000,
    debt_usd: 5723289000,
    net_debt_usd: 4191339000,
    equity_usd: 6523407000,
    debt_equity: 0.877346607378629,
    html: [/1\.532 USD bn/, /5\.723 USD bn/, /6\.523 USD bn/],
  },
  ACMR: {
    period_end: "2026-09-30",
    fiscal_period: "2026Q3",
    cash_usd: 884934000,
    debt_usd: 343143000,
    net_debt_usd: -541791000,
    equity_usd: 1895927000,
    debt_equity: 0.18098956341673492,
    html: [/884\.934 USD m/, /343\.143 USD m/, /541\.791 USD m/, /1\.896 USD bn/, /Net cash/],
  },
  AEHR: {
    period_end: "2026-09-25",
    fiscal_period: "2027Q1",
    cash_usd: 104902000,
    debt_usd: null,
    net_debt_usd: null,
    equity_usd: 222112000,
    debt_equity: null,
    html: [/104\.902 USD m/, /222\.112 USD m/, /Unknown/],
  },
};

for (const ticker of TICKERS) {
  const payload = load(ticker);
  const data = payload.data;
  assert.equal(data.schema_id, "research_company_financing_v1");
  assert.equal(data.pit_eligible, false);
  assert.equal(data.read_only, true);
  assert.equal(data.research_only, true);
  assert.equal(data.promotion, false);
  assert.equal(data.qualification, false);
  assert.equal(data.as_of, "2026-12-29");
  assert.equal(Array.isArray(data.rows), true);
  assert.equal(data.rows.length, 8);
  assert.equal(data.rows[0].period_end > data.rows[1].period_end, true);
  const classified = classify(payload, ticker);
  assert.equal(classified.ok, true, `${ticker} ${classified.reason}`);
  assert.equal(classified.rows.length, 8);
  assert.equal(classified.rows[0].period_end < classified.rows.at(-1).period_end, true);
  const latest = classified.rows.at(-1);
  const want = expected[ticker];
  assert.equal(latest.period_end, want.period_end);
  assert.equal(latest.fiscal_period, want.fiscal_period);
  assert.equal(latest.cash_usd, want.cash_usd);
  assert.equal(latest.debt_usd, want.debt_usd);
  assert.equal(latest.net_debt_usd, want.net_debt_usd);
  assert.equal(latest.equity_usd, want.equity_usd);
  assert.equal(latest.debt_equity, want.debt_equity);
  const fy = classified.rows.filter((row) => row.fiscal_period.endsWith("FY"));
  assert.equal(fy.length > 0, true);
  for (const row of fy) {
    assert.equal(row.operating_cash_flow_usd, null);
    assert.equal(row.capex_usd, null);
    assert.equal(row.free_cash_flow_usd, null);
  }
  const html = companyFinancingHtml(classified);
  assert.match(html, /interest-bearing debt/);
  assert.match(html, /cash and cash equivalents/);
  assert.equal(html.includes("prior quarter"), false);
  assert.equal(/Q4/.test(html), false);
  assert.equal(html.includes("SYNTHETIC FIXTURE"), false);
  for (const pattern of want.html) assert.match(html, pattern);
  if (ticker === "AAPL") {
    assert.equal(latest.operating_cash_flow_usd, null);
    assert.match(html, /Unknown/);
  }
  if (ticker === "CVX") {
    assert.match(html, /Latest cash &amp; equivalents<\/dt><dd><span data-rcf-kind="unknown">Unknown/);
  }
  if (ticker === "LRCX" || ticker === "AEHR") {
    assert.equal(latest.debt_usd, null);
    assert.match(html, /Latest interest-bearing debt<\/dt><dd><span data-rcf-kind="unknown">Unknown/);
  }

  const syntheticReason = clone(payload);
  syntheticReason.data.reason = "synthetic";
  assert.equal(classify(syntheticReason, ticker).reason, "source_pins_invalid", `${ticker} synthetic reason`);

  const syntheticMember = clone(payload);
  syntheticMember.data.source_pins.companyfacts_member = "SYNTHETIC_FAKE";
  assert.equal(classify(syntheticMember, ticker).reason, "source_pins_invalid", `${ticker} synthetic member`);

  const syntheticCik = clone(payload);
  syntheticCik.data.source_pins.cik = "0000000000";
  assert.equal(classify(syntheticCik, ticker).reason, "source_pins_invalid", `${ticker} synthetic cik`);

  const inventedCash = clone(payload);
  const cashRow = inventedCash.data.rows.find((row) => Array.isArray(row.receipts?.cash_usd) && row.receipts.cash_usd.length) || inventedCash.data.rows[0];
  if (!cashRow.receipts.cash_usd.length) {
    cashRow.receipts.cash_usd = [
      {
        accession: cashRow.accession,
        accepted_at: cashRow.accepted_at,
        filed: cashRow.filed,
        concept: "InventedCashConcept",
        unit: "USD",
        value: 1,
        source_sha256: inventedCash.data.source_pins.companyfacts_sha256,
      },
    ];
    cashRow.cash_usd = 1;
  } else {
    cashRow.receipts.cash_usd[0].concept = "InventedCashConcept";
  }
  assert.equal(classify(inventedCash, ticker).reason, "receipt_invalid", `${ticker} invented cash`);

  const staleClocks = clone(payload);
  const latestRaw = staleClocks.data.rows[0];
  assert.equal(latestRaw.period_end.startsWith("2026-"), true);
  latestRaw.filed = "2020-01-15";
  latestRaw.accepted_at = "2020-01-15T21:00:00.000Z";
  for (const list of Object.values(latestRaw.receipts)) {
    if (!Array.isArray(list)) continue;
    for (const item of list) {
      item.filed = "2020-01-15";
      item.accepted_at = "2020-01-15T21:00:00.000Z";
    }
  }
  assert.equal(classify(staleClocks, ticker).reason, "period_clock_invalid", `${ticker} 2020 clocks`);
}

const aapl = load("AAPL");
const eur = clone(aapl);
eur.data.rows[0].receipts.cash_usd[0].unit = "EUR";
assert.equal(classify(eur, "AAPL").reason, "receipt_invalid");

const future = clone(aapl);
future.data.rows[0].accepted_at = "2099-01-01T00:00:00.000Z";
future.data.rows[0].receipts.cash_usd[0].accepted_at = "2099-01-01T00:00:00.000Z";
assert.equal(classify(future, "AAPL").ok, false);

const wrong = clone(aapl);
wrong.data.rows[0].receipts.cash_usd[0].value = 1;
assert.equal(classify(wrong, "AAPL").reason, "receipt_parity_invalid");

const absentCash = clone(aapl);
absentCash.data.rows[0].receipts.cash_usd = [];
assert.equal(classify(absentCash, "AAPL").reason, "receipt_parity_invalid");

const forgedNet = clone(aapl);
forgedNet.data.rows[0].net_debt_usd = 1;
assert.equal(classify(forgedNet, "AAPL").reason, "derived_mismatch");

const forgedFcf = clone(aapl);
const q1 = forgedFcf.data.rows.find((row) => row.fiscal_period === "2026Q1");
q1.free_cash_flow_usd = 1;
assert.equal(classify(forgedFcf, "AAPL").reason, "derived_mismatch");

const absentSchema = clone(aapl);
delete absentSchema.data.schema_id;
assert.equal(classify(absentSchema, "AAPL").reason, "schema_invalid");

const pitTrue = clone(aapl);
pitTrue.data.pit_eligible = true;
assert.equal(classify(pitTrue, "AAPL").reason, "pit_eligible");

const newestFirstLatest = classify(aapl, "AAPL");
assert.equal(newestFirstLatest.rows.at(-1).fiscal_period, "2026FY");
assert.equal(companyFinancingHtml(newestFirstLatest).includes("36.305 USD bn"), true);

console.log("PASS company financing actual");
