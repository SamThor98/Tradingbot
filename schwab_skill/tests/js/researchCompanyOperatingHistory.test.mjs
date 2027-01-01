import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import {
  RESEARCH_COMPANY_OPERATING_HISTORY_HEADING,
  UNKNOWN,
  createCompanyDeskLoadGate,
  formatMeasured,
  measuredAcceptance,
  measuredNumber,
  researchCompanyOperatingHistoryHtml,
} from "../../webapp/static/modules/researchCompanyOperatingHistory.js";

const SRC = readFileSync(
  new URL("../../webapp/static/modules/researchCompanyOperatingHistory.js", import.meta.url),
  "utf8",
);

const MEASURED = {
  schema_id: "research_company_operating_history_v1",
  ok: true,
  status: "ok",
  authorized: true,
  audience: "operator",
  authorization: "operator",
  source_profile: "reviewed_live",
  promotion: false,
  as_of: "2026-12-29",
  ticker: "AAPL",
  vintage: "latest_vintage_non_pit",
  pit_certified: false,
  pit_eligible: false,
  backtest_eligible: false,
  identity: {
    cik: "0000320193",
    entity_name: "Apple Inc.",
    identity_basis: "latest_known_cik_map",
    historical_pit: false,
  },
  caveats: ["Latest-vintage SEC companyfacts archive is not a certified point-in-time dataset."],
  receipts: [
    {
      accn: "0000320193-26-000020",
      filed: "2026-07-31",
      accepted_at: "2026-07-31T10:01:02.000Z",
      availability_date_only: "2026-07-31",
      availability_intraday: "2026-07-31T10:01:02.000Z",
      availability_basis: "intraday_acceptance",
      form: "10-Q",
      tag: "RevenueFromContractWithCustomerExcludingAssessedTax",
      fiscal_period: "Q3",
      period_end: "2026-06-27",
    },
  ],
  quarters: [
    {
      fiscal_year: 2026,
      fiscal_period: "Q3",
      start: "2026-03-29",
      end: "2026-06-27",
      derived: false,
      revenue: {
        status: "measured",
        raw: 109417000000,
        raw_unit: "USD",
        usd_millions: "109417",
        derived: false,
        provenance: {
          tag: "RevenueFromContractWithCustomerExcludingAssessedTax",
          form: "10-Q",
          accn: "0000320193-26-000020",
          filed: "2026-07-31",
          start: "2026-03-29",
          end: "2026-06-27",
        },
      },
      operating_margin: {
        status: "measured",
        raw: 0.3262,
        raw_unit: "decimal",
        derived: false,
        provenance: {
          tag: "OperatingIncomeLoss",
          form: "10-Q",
          accn: "0000320193-26-000020",
          filed: "2026-07-31",
          start: "2026-03-29",
          end: "2026-06-27",
          numerator_accn: "0000320193-26-000020",
          denominator_accn: "0000320193-26-000020",
          component_tags: ["OperatingIncomeLoss", "RevenueFromContractWithCustomerExcludingAssessedTax"],
        },
      },
      net_income: {
        status: "measured",
        raw: 0,
        raw_unit: "USD",
        usd_millions: "0",
        derived: false,
        provenance: {
          tag: "NetIncomeLoss",
          accn: "0000320193-26-000020",
          filed: "2026-07-31",
          start: "2026-03-29",
          end: "2026-06-27",
        },
      },
      operating_cash_flow: {
        status: "measured",
        raw: 34369000000,
        raw_unit: "USD",
        usd_millions: "34369",
        derived: true,
        derivation: "derived_ytd_minus_prior_same_fiscal_year",
        provenance: {
          tag: "NetCashProvidedByUsedInOperatingActivities",
          accn: "0000320193-26-000020",
          filed: "2026-07-31",
          start: "2026-03-29",
          end: "2026-06-27",
          fy: 2026,
          derivation_basis: "derived_ytd_minus_prior_same_fiscal_year",
          component_accessions: ["0000320193-26-000020", "0000320193-26-000013"],
        },
      },
      capex: { status: "unmeasured", raw: null, reason: "original_quarterly_fact_unavailable" },
      operating_income: {
        status: "measured",
        raw: 35631000000,
        raw_unit: "USD",
        usd_millions: "35631",
        derived: false,
        provenance: {
          tag: "OperatingIncomeLoss",
          form: "10-Q",
          accn: "0000320193-26-000020",
          filed: "2026-07-31",
          start: "2026-03-29",
          end: "2026-06-27",
        },
      },
    },
  ],
};
MEASURED.quarters = Array.from({ length: 12 }, (_, index) => {
  const row = structuredClone(MEASURED.quarters[0]);
  const month = String(index + 1).padStart(2, "0");
  row.fiscal_period = ["Q1", "Q2", "Q3", "Q4"][index % 4];
  row.fiscal_year = 2024 + Math.floor(index / 4);
  row.start = `2024-${month}-01`;
  row.end = `2024-${month}-28`;
  for (const key of ["revenue", "operating_income", "operating_margin", "net_income", "operating_cash_flow"]) {
    if (row[key]?.provenance) {
      row[key].provenance.start = row.start;
      row[key].provenance.end = row.end;
      row[key].provenance.fy = row.fiscal_year;
      row[key].provenance.fp = row.fiscal_period;
    }
  }
  return row;
});

test("heading, receipts, derived labels, and unknown render from measured payload", () => {
  const html = researchCompanyOperatingHistoryHtml(MEASURED);
  assert.match(html, new RegExp(RESEARCH_COMPANY_OPERATING_HISTORY_HEADING.replace(/[?]/g, "\\?")));
  assert.match(html, /APEX Company Operating History/);
  assert.match(html, /0000320193/);
  assert.match(html, /109417m/);
  assert.match(html, /35631m/);
  assert.match(html, /32.62%/);
  assert.match(html, /Latest quarter and filing proof/);
  assert.match(html, /Twelve-quarter revenue and net income/);
  assert.match(html, /Derived Ytd Minus Prior Same Fiscal Year/);
  assert.match(html, /0000320193-26-000020/);
  assert.match(html, /datetime="2026-07-31"/);
  assert.match(html, /2026-07-31T10:01:02.000Z/);
  assert.match(html, /Intraday Acceptance/);
  assert.match(html, /not PIT\/backtest eligible/);
  assert.match(html, /—/);
  assert.match(html, /tabindex="0"/);
  assert.doesNotMatch(html, /PIT certified/);
});

test("unknown stays blank and stored zero stays zero", () => {
  assert.equal(measuredNumber(null), null);
  assert.equal(measuredNumber(0), 0);
  assert.equal(formatMeasured(null), UNKNOWN);
  assert.equal(formatMeasured(0), "0");
  const html = researchCompanyOperatingHistoryHtml(MEASURED);
  assert.match(html, /0m/);
  const missing = researchCompanyOperatingHistoryHtml(null);
  assert.match(missing, /Company operating history is unavailable/);
  assert.doesNotMatch(missing, /109417m/);
});

test("unavailable payload stays blocked and does not invent filings", () => {
  const html = researchCompanyOperatingHistoryHtml({
    schema_id: "research_company_operating_history_v1",
    status: "unavailable",
    authorized: false,
    audience: "tenant",
    promotion: false,
    reason: "tenant_local_reads_forbidden",
    quarters: [],
  });
  assert.match(html, /Tenant Local Reads Forbidden/);
  assert.doesNotMatch(html, /tenant_local_reads_forbidden/);
  assert.match(html, /data-rcoh-status="unavailable"/);
  assert.doesNotMatch(html, /109417/);
});

test("malicious labels are escaped", () => {
  const html = researchCompanyOperatingHistoryHtml({
    ...MEASURED,
    ticker: "AAPL",
    identity: {
      cik: "0000320193",
      entity_name: "<img src=x onerror=alert(1)><script>alert(1)</script>",
      identity_basis: "latest_known_cik_map",
      historical_pit: false,
    },
  });
  assert.doesNotMatch(html, /<script>alert\(1\)<\/script>/);
  assert.match(html, /&lt;script&gt;alert\(1\)&lt;\/script&gt;/);
  assert.doesNotMatch(html, /<img src=x/);
  assert.match(html, /&lt;img src=x onerror=alert\(1\)&gt;/);
});

test("renderer source does not fetch or claim consensus", () => {
  assert.doesNotMatch(SRC, /\bfetch\s*\(/);
  assert.doesNotMatch(SRC, /XMLHttpRequest/);
  assert.match(SRC, /not a certified point-in-time/);
  assert.match(SRC, /No vendor consensus/);
});

test("clock parser accepts real UTC times and rejects impossible clocks", () => {
  assert.equal(measuredAcceptance("2023-08-25T23:36:34.000Z"), "2023-08-25T23:36:34.000Z");
  assert.equal(measuredAcceptance("2026-11-03T13:05:15Z"), "2026-11-03T13:05:15Z");
  assert.equal(measuredAcceptance("2026-11-03T25:05:15.000Z"), "");
  assert.equal(measuredAcceptance("2026-11-03T13:60:15.000Z"), "");
  assert.equal(measuredAcceptance("2026-11-03T13:05:60.000Z"), "");
  assert.equal(measuredAcceptance("2026-11-03 13:05:15Z"), "");
});

test("delayed AAPL to NVDA to unsupported selection drops stale generations", async () => {
  const gate = createCompanyDeskLoadGate();
  const mounts = [];
  const select = async (symbol, delayMs) => {
    const token = gate.begin(symbol);
    await new Promise((resolve) => setTimeout(resolve, delayMs));
    if (!gate.isCurrent(token) || token.symbol !== symbol) return;
    mounts.push(symbol);
  };
  const first = select("AAPL", 40);
  await new Promise((resolve) => setTimeout(resolve, 5));
  const second = select("NVDA", 25);
  await new Promise((resolve) => setTimeout(resolve, 5));
  const third = select("MSFT", 5);
  await Promise.all([first, second, third]);
  assert.deepEqual(mounts, ["MSFT"]);
  assert.equal(gate.current().symbol, "MSFT");
});
