import test from "node:test";
import assert from "node:assert/strict";

import {
  UNKNOWN,
  measuredAwareClock,
  measuredDate,
  researchMacroSourcesHtml,
} from "../../webapp/static/modules/researchMacroSources.js";

const VALID = {
  schema_id: "research_macro_sources_v1",
  audience: "operator",
  authorized: true,
  promotion: false,
  status: "ok",
  as_of: "2026-12-29",
  retrieved_at: "2026-12-30T03:36:56.907914Z",
  vintage: "latest_vintage_non_pit",
  measured_count: 4,
  series: [
    {
      id: "DGS10",
      label: "10-year Treasury constant-maturity yield",
      kind: "treasury_yield",
      unit: "percent",
      change_basis: "basis_points",
      status: "ok",
      level: 5.04,
      observation_date: "2026-12-28",
      retrieval_date: "2026-12-30",
      retrieved_at: "2026-12-30T03:36:54.940318Z",
      n_observed: 80,
      n_missing: 5,
      missing_dates: ["2026-12-25"],
      stale: true,
      source_url: "https://fred.stlouisfed.org/series/DGS10",
      citation: "DGS10 FRED",
      license_tag: "public domain: citation requested",
      not_equivalent_to: ["TLT"],
      horizons: { 1: { status: "ok", change_bp: 0, change_pct: null } },
    },
    {
      id: "DGS2",
      label: "2-year Treasury constant-maturity yield",
      kind: "treasury_yield",
      unit: "percent",
      change_basis: "basis_points",
      status: "ok",
      level: 4.85,
      observation_date: "2026-12-28",
      retrieval_date: "2026-12-30",
      retrieved_at: "2026-12-30T03:36:55.587210Z",
      n_observed: 80,
      n_missing: 5,
      missing_dates: ["2026-12-25"],
      stale: true,
      source_url: "https://fred.stlouisfed.org/series/DGS2",
      citation: "DGS2 FRED",
      license_tag: "public domain: citation requested",
      not_equivalent_to: ["TLT"],
      horizons: { 1: { status: "ok", change_bp: 0, change_pct: null } },
    },
    {
      id: "DCOILWTICO",
      label: "WTI crude oil spot, Cushing Oklahoma",
      kind: "wti_cushing_spot",
      unit: "usd_per_barrel",
      change_basis: "percent",
      status: "ok",
      level: 86.64,
      observation_date: "2026-12-22",
      retrieval_date: "2026-12-30",
      retrieved_at: "2026-12-30T03:36:56.178991Z",
      n_observed: 70,
      n_missing: 2,
      missing_dates: ["2026-09-07"],
      stale: true,
      source_url: "https://fred.stlouisfed.org/series/DCOILWTICO",
      citation: "WTI FRED",
      license_tag: "public domain: citation requested",
      not_equivalent_to: ["USO", "XLE"],
      horizons: { 1: { status: "ok", change_bp: null, change_pct: 2.56895939 } },
    },
    {
      id: "DTWEXBGS",
      label: "Nominal broad U.S. dollar index",
      kind: "broad_dollar_index",
      unit: "index_jan_2006_100",
      change_basis: "percent",
      status: "ok",
      level: 125.3748,
      observation_date: "2026-12-24",
      retrieval_date: "2026-12-30",
      retrieved_at: "2026-12-30T03:36:56.621166Z",
      n_observed: 76,
      n_missing: 4,
      missing_dates: [],
      stale: true,
      source_url: "https://fred.stlouisfed.org/series/DTWEXBGS",
      citation: "Dollar FRED",
      license_tag: "public domain: citation requested",
      not_equivalent_to: ["UUP"],
      horizons: { 1: { status: "ok", change_bp: null, change_pct: -0.26521738 } },
    },
  ],
};

function closedHasNoPrints(html) {
  assert.doesNotMatch(html, /5\.04/);
  assert.doesNotMatch(html, /4\.85/);
  assert.doesNotMatch(html, /86\.64/);
  assert.doesNotMatch(html, /125\.3748/);
}

test("authorized operator payload renders dated stale FRED prints and series basis", () => {
  const html = researchMacroSourcesHtml(VALID);
  assert.match(html, /5\.04/);
  assert.match(html, /4\.85/);
  assert.match(html, /86\.64/);
  assert.match(html, /125\.3748/);
  assert.match(html, /0 bp/);
  assert.match(html, /2\.569%/);
  assert.match(html, /datetime="2026-12-28"/);
  assert.match(html, /datetime="2026-12-28"/);
  assert.doesNotMatch(html, /Latest observation is before the cutoff/);
});

test("dates and retrieval clocks must be real and timezone-aware", () => {
  assert.equal(measuredDate("2026-12-29"), "2026-12-29");
  assert.equal(measuredDate("2026-02-30"), "");
  assert.equal(measuredDate("2026-12-30junk"), "");
  assert.equal(measuredAwareClock("2026-12-30T03:36:56.907914Z"), "2026-12-30T03:36:56.907914Z");
  assert.equal(measuredAwareClock("2026-12-30junk"), "");
  assert.equal(measuredAwareClock("2026-12-30T03:36:56"), "");
  const html = researchMacroSourcesHtml({ ...VALID, retrieved_at: "2026-12-30junk" });
  assert.match(html, /Invalid Retrieval Clock/);
  closedHasNoPrints(html);
});

test("unauthorized, wrong schema, and promotion stay unavailable without prints", () => {
  const unauthorized = researchMacroSourcesHtml({
    ...VALID,
    audience: "tenant",
    authorized: false,
    reason: "tenant_local_reads_forbidden",
    series: [],
    status: "unavailable",
  });
  assert.match(unauthorized, /Tenant Local Reads Forbidden/);
  assert.doesNotMatch(unauthorized, /tenant_local_reads_forbidden/);
  closedHasNoPrints(unauthorized);

  const schema = researchMacroSourcesHtml({ ...VALID, schema_id: "other_schema" });
  assert.match(schema, /Invalid Schema/);
  assert.doesNotMatch(schema, /invalid_schema/);
  closedHasNoPrints(schema);

  const promoted = researchMacroSourcesHtml({ ...VALID, promotion: true });
  assert.match(promoted, /Promotion Forbidden/);
  assert.doesNotMatch(promoted, /promotion_forbidden/);
  closedHasNoPrints(promoted);
});

test("wrong series or basis and mixed malformed rows stay unavailable", () => {
  const wrongSeries = researchMacroSourcesHtml({
    ...VALID,
    series: [...VALID.series, { id: "USO", change_basis: "percent", level: 70, status: "ok" }],
  });
  assert.match(wrongSeries, /Malformed Macro Series/);
  assert.doesNotMatch(wrongSeries, /malformed_macro_series/);
  closedHasNoPrints(wrongSeries);

  const wrongBasis = researchMacroSourcesHtml({
    ...VALID,
    series: VALID.series.map((row) => (row.id === "DGS10" ? { ...row, change_basis: "percent" } : row)),
  });
  assert.match(wrongBasis, /Malformed Macro Series/);
  closedHasNoPrints(wrongBasis);
  assert.doesNotMatch(wrongBasis, /0%/);

  const unknownBasis = researchMacroSourcesHtml({
    ...VALID,
    series: VALID.series.map((row) =>
      row.id === "DCOILWTICO" ? { ...row, change_basis: "native", horizons: { 1: { status: "ok", change_pct: 2.57 } } } : row,
    ),
  });
  assert.match(unknownBasis, /Malformed Macro Series/);
  closedHasNoPrints(unknownBasis);
  assert.doesNotMatch(unknownBasis, /2\.57%/);
});

test("missing payload stays blank and does not invent prints", () => {
  const html = researchMacroSourcesHtml(null);
  assert.match(html, new RegExp(UNKNOWN));
  closedHasNoPrints(html);
});

