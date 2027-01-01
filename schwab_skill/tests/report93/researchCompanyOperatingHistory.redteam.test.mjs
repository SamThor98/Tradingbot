import test from "node:test";
import assert from "node:assert/strict";

import { researchCompanyOperatingHistoryHtml } from "../../webapp/static/modules/researchCompanyOperatingHistory.js";

test("wrong schema and promotion flag stay unavailable", () => {
  const wrong = researchCompanyOperatingHistoryHtml({
    schema_id: "valuation_workbook_sources_v1",
    status: "ok",
    authorized: true,
    audience: "operator",
    promotion: false,
    as_of: "2026-12-29",
    quarters: [{ revenue: { status: "measured", usd_millions: "1" } }],
  });
  assert.match(wrong, /Invalid Schema/);
  assert.doesNotMatch(wrong, /invalid_schema/);
  assert.doesNotMatch(wrong, />1m</);

  const promoted = researchCompanyOperatingHistoryHtml({
    schema_id: "research_company_operating_history_v1",
    status: "ok",
    authorized: true,
    audience: "operator",
    promotion: true,
    as_of: "2026-12-29",
    quarters: [],
  });
  assert.match(promoted, /Promotion Forbidden/);
  assert.doesNotMatch(promoted, /promotion_forbidden/);
});

test("conflict and missing drivers stay blank", () => {
  const payload = {
    schema_id: "research_company_operating_history_v1",
    ok: true,
    status: "partial",
    authorized: true,
    audience: "operator",
    authorization: "operator",
    source_profile: "reviewed_live",
    promotion: false,
    as_of: "2026-12-29",
    ticker: "CVX",
    vintage: "latest_vintage_non_pit",
    pit_certified: false,
    pit_eligible: false,
    backtest_eligible: false,
    identity: {
      cik: "0000093410",
      entity_name: "Chevron Corp",
      identity_basis: "latest_known_cik_map",
      historical_pit: false,
    },
    receipts: [],
    quarters: [
      {
        fiscal_year: 2026,
        fiscal_period: "Q3",
        start: "2026-07-01",
        end: "2026-09-30",
        derived: false,
        revenue: { status: "conflict", raw: null, reason: "alias_same_period_conflict" },
        operating_margin: { status: "unmeasured", raw: null, reason: "operating_margin_unavailable" },
        net_income: {
          status: "measured",
          raw: 9924000000,
          raw_unit: "USD",
          usd_millions: "9924",
          derived: false,
          provenance: {
            tag: "NetIncomeLoss",
            filed: "2026-11-01",
            start: "2026-07-01",
            end: "2026-09-30",
            accn: "0000093410-26-000080",
          },
        },
        operating_cash_flow: { status: "unmeasured", raw: null },
        capex: { status: "unmeasured", raw: null },
        operating_income: { status: "unmeasured", raw: null, reason: "operating_margin_unavailable" },
      },
    ],
  };
  payload.quarters = Array.from({ length: 12 }, (_, index) => {
    const row = structuredClone(payload.quarters[0]);
    row.fiscal_period = ["Q1", "Q2", "Q3", "Q4"][index % 4];
    row.fiscal_year = 2024 + Math.floor(index / 4);
    const month = String(index + 1).padStart(2, "0");
    row.start = `2024-${month}-01`;
    row.end = `2024-${month}-28`;
    if (row.net_income?.provenance) {
      row.net_income.provenance.start = row.start;
      row.net_income.provenance.end = row.end;
    }
    return row;
  });
  const html = researchCompanyOperatingHistoryHtml(payload);
  assert.match(html, /—/);
  assert.match(html, /Alias Same Period Conflict/);
  assert.match(html, /9924m/);
  assert.doesNotMatch(html, /65237/);
});

test("renderer requires ok/partial, explicit non-PIT, and hides postcutoff or malformed values", () => {
  const quarter = {
    fiscal_year: 2023,
    fiscal_period: "Q1",
    start: "2022-10-01",
    end: "2022-12-31",
    derived: false,
    revenue: {
      status: "measured",
      raw: 100,
      raw_unit: "USD",
      usd_millions: "0.0001",
      provenance: {
        tag: "RevenueFromContractWithCustomerExcludingAssessedTax",
        filed: "2023-02-03",
        start: "2022-10-01",
        end: "2022-12-31",
        accn: "0000320193-23-000006",
      },
    },
    operating_margin: { status: "unmeasured", raw: null },
    operating_income: { status: "unmeasured", raw: null },
    net_income: {
      status: "measured",
      raw: "not-a-number",
      raw_unit: "USD",
      usd_millions: "9",
      provenance: { filed: "2023-02-03", start: "2022-10-01", end: "2022-12-31" },
    },
    operating_cash_flow: { status: "unmeasured", raw: null },
    capex: { status: "unmeasured", raw: null },
  };
  const base = {
    schema_id: "research_company_operating_history_v1",
    ok: true,
    status: "ok",
    authorized: true,
    audience: "operator",
    authorization: "operator",
    source_profile: "reviewed_live",
    promotion: false,
    pit_certified: false,
    pit_eligible: false,
    backtest_eligible: false,
    vintage: "latest_vintage_non_pit",
    as_of: "2026-12-29",
    ticker: "AAPL",
    identity: {
      cik: "0000320193",
      entity_name: "Apple Inc.",
      identity_basis: "latest_known_cik_map",
      historical_pit: false,
    },
    receipts: [{ accn: "0000320193-23-000006", filed: "2023-02-03", form: "10-Q", tag: "Revenues", period_end: "2022-12-31" }],
    quarters: Array.from({ length: 12 }, (_, index) => {
      const row = structuredClone(quarter);
      const month = String(index + 1).padStart(2, "0");
      row.fiscal_period = ["Q1", "Q2", "Q3", "Q4"][index % 4];
      row.fiscal_year = 2024 + Math.floor(index / 4);
      row.start = `2024-${month}-01`;
      row.end = `2024-${month}-28`;
      if (row.revenue?.provenance) {
        row.revenue.provenance.start = row.start;
        row.revenue.provenance.end = row.end;
      }
      if (row.net_income?.provenance) {
        row.net_income.provenance.start = row.start;
        row.net_income.provenance.end = row.end;
        row.net_income.provenance.tag = "NetIncomeLoss";
        row.net_income.provenance.accn = "0000320193-23-000006";
      }
      return row;
    }),
  };
  const html = researchCompanyOperatingHistoryHtml(base);
  assert.match(html, /0000320193-23-000006/);
  assert.doesNotMatch(html, />9m</);
  assert.match(html, /—/);

  const postcutoff = structuredClone(base);
  postcutoff.quarters[0].end = "2027-03-31";
  postcutoff.quarters[0].start = "2027-01-01";
  const blocked = researchCompanyOperatingHistoryHtml(postcutoff);
  assert.match(blocked, /Fiscal Date After Cutoff/);
  assert.doesNotMatch(blocked, /0000320193-23-000006/);

  const missingOk = researchCompanyOperatingHistoryHtml({ ...base, ok: false });
  assert.match(missingOk, /Ok Or Partial Required/);
  assert.doesNotMatch(missingOk, /0000320193-23-000006/);

  const pit = researchCompanyOperatingHistoryHtml({ ...base, pit_certified: true });
  assert.match(pit, /Pit Or Backtest Eligibility Forbidden|Pit Certification Forbidden/);

  const eligible = researchCompanyOperatingHistoryHtml({ ...base, pit_eligible: true });
  assert.match(eligible, /Pit Or Backtest Eligibility Forbidden/);
});

test("malicious unit, millions, duplicate, clock, and alias mismatches fail closed", () => {
  const quarter = {
    fiscal_year: 2024,
    fiscal_period: "Q1",
    start: "2024-01-01",
    end: "2024-01-28",
    derived: false,
    revenue: {
      status: "measured",
      raw: 1000000,
      raw_unit: "USD",
      usd_millions: "1",
      provenance: {
        tag: "Revenues",
        filed: "2024-02-02",
        start: "2024-01-01",
        end: "2024-01-28",
        accn: "0000320193-24-000006",
      },
    },
    operating_margin: { status: "unmeasured", raw: null },
    operating_income: { status: "unmeasured", raw: null },
    net_income: {
      status: "measured",
      raw: -2500000,
      raw_unit: "USD",
      usd_millions: "-2.5",
      provenance: {
        tag: "NetIncomeLoss",
        filed: "2024-02-02",
        start: "2024-01-01",
        end: "2024-01-28",
        accn: "0000320193-24-000006",
      },
    },
    operating_cash_flow: { status: "unmeasured", raw: null },
    capex: { status: "unmeasured", raw: null },
  };
  const base = {
    schema_id: "research_company_operating_history_v1",
    ok: true,
    status: "ok",
    authorized: true,
    audience: "operator",
    authorization: "operator",
    source_profile: "reviewed_live",
    promotion: false,
    pit_certified: false,
    pit_eligible: false,
    backtest_eligible: false,
    vintage: "latest_vintage_non_pit",
    as_of: "2026-12-29",
    ticker: "AAPL",
    identity: {
      cik: "0000320193",
      entity_name: "Apple Inc.",
      identity_basis: "latest_known_cik_map",
      historical_pit: false,
    },
    receipts: [
      {
        accn: "0000320193-24-000006",
        filed: "2024-02-02",
        accepted_at: "2024-02-01T23:03:38.000Z",
        availability_date_only: "2024-02-02",
        availability_intraday: "2024-02-01T23:03:38.000Z",
        form: "10-Q",
        tag: "Revenues",
        period_end: "2024-01-28",
      },
    ],
    quarters: Array.from({ length: 12 }, (_, index) => {
      const row = structuredClone(quarter);
      const month = String(index + 1).padStart(2, "0");
      row.fiscal_period = ["Q1", "Q2", "Q3", "Q4"][index % 4];
      row.fiscal_year = 2024 + Math.floor(index / 4);
      row.start = `2024-${month}-01`;
      row.end = `2024-${month}-28`;
      row.revenue.provenance.start = row.start;
      row.revenue.provenance.end = row.end;
      row.net_income.provenance.start = row.start;
      row.net_income.provenance.end = row.end;
      return row;
    }),
  };
  const html = researchCompanyOperatingHistoryHtml(base);
  assert.match(html, /1m/);
  assert.match(html, /-2.5m/);
  assert.match(html, /data-rcoh-sign="negative"/);
  assert.match(html, /2024-02-01T23:03:38.000Z/);
  assert.match(html, /filed /);
  assert.match(html, /2024-02-02/);

  const badUnit = structuredClone(base);
  badUnit.quarters[0].revenue.raw_unit = "EUR";
  assert.match(researchCompanyOperatingHistoryHtml(badUnit), /—/);
  assert.doesNotMatch(researchCompanyOperatingHistoryHtml(badUnit).split("Latest quarter")[0], /1m/);

  const badMillions = structuredClone(base);
  badMillions.quarters[0].revenue.usd_millions = "9";
  const millionsHtml = researchCompanyOperatingHistoryHtml(badMillions);
  assert.match(millionsHtml, /—/);

  const stringRaw = structuredClone(base);
  stringRaw.quarters[0].revenue.raw = "1000000";
  assert.match(researchCompanyOperatingHistoryHtml(stringRaw), /—/);

  const duplicate = structuredClone(base);
  duplicate.quarters[1].fiscal_period = duplicate.quarters[0].fiscal_period;
  duplicate.quarters[1].fiscal_year = duplicate.quarters[0].fiscal_year;
  duplicate.quarters[1].end = duplicate.quarters[0].end;
  duplicate.quarters[1].start = duplicate.quarters[0].start;
  assert.match(researchCompanyOperatingHistoryHtml(duplicate), /Duplicate Quarters/);

  const badClock = structuredClone(base);
  badClock.receipts[0].accepted_at = "2024-02-01T25:03:38.000Z";
  badClock.receipts[0].availability_intraday = "2024-02-01T25:03:38.000Z";
  assert.match(researchCompanyOperatingHistoryHtml(badClock), /Invalid Receipt Dates/);

  const alias = structuredClone(base);
  alias.receipts[0].availability_date_only = "2024-02-01";
  assert.match(researchCompanyOperatingHistoryHtml(alias), /Availability Alias Mismatch/);
});
