import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import {
  RESEARCH_MACRO_SOURCES_HEADING,
  UNKNOWN,
  bindResearchMacroSources,
  formatMeasured,
  measuredNumber,
  researchMacroSourcesHtml,
} from "../../webapp/static/modules/researchMacroSources.js";

const SRC = readFileSync(new URL("../../webapp/static/modules/researchMacroSources.js", import.meta.url), "utf8");

const AUTHORIZED = {
  schema_id: "research_macro_sources_v1",
  audience: "operator",
  authorized: true,
  promotion: false,
  status: "ok",
  as_of: "2026-12-29",
  retrieved_at: "2026-12-30T03:36:56Z",
  vintage: "latest_vintage_non_pit",
  measured_count: 4,
  observation_vs_retrieval:
    "Latest FRED vintage as of retrieval. Observation dates are the dated prints, not the download clock.",
  license_tag: "public domain: citation requested",
  caveats: [
    "WTI Cushing spot is not USO. DGS10 is not TLT. The broad dollar index is not UUP.",
    "Blank or missing dates are counted and not imputed, forward-filled, or interpolated.",
  ],
};

const MEASURED = {
  ...AUTHORIZED,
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
      retrieved_at: "2026-12-30T03:36:54Z",
      n_observed: 80,
      n_missing: 5,
      missing_dates: ["2026-12-25"],
      stale: true,
      source_url: "https://fred.stlouisfed.org/series/DGS10",
      citation:
        "Board of Governors of the Federal Reserve System (US), Market Yield on U.S. Treasury Securities at 10-Year Constant Maturity, Quoted on an Investment Basis [DGS10], retrieved from FRED, Federal Reserve Bank of St. Louis; https://fred.stlouisfed.org/series/DGS10",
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
      retrieved_at: "2026-12-30T03:36:55Z",
      n_observed: 80,
      n_missing: 5,
      missing_dates: ["2026-12-25"],
      stale: true,
      source_url: "https://fred.stlouisfed.org/series/DGS2",
      citation:
        "Board of Governors of the Federal Reserve System (US), Market Yield on U.S. Treasury Securities at 2-Year Constant Maturity, Quoted on an Investment Basis [DGS2], retrieved from FRED, Federal Reserve Bank of St. Louis; https://fred.stlouisfed.org/series/DGS2",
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
      retrieved_at: "2026-12-30T03:36:56Z",
      n_observed: 70,
      n_missing: 2,
      missing_dates: ["2026-09-07"],
      stale: true,
      source_url: "https://fred.stlouisfed.org/series/DCOILWTICO",
      citation: "U.S. Energy Information Administration, Crude Oil Prices: West Texas Intermediate (WTI)",
      license_tag: "public domain: citation requested",
      not_equivalent_to: ["USO", "XLE"],
      horizons: { 1: { status: "ok", change_bp: null, change_pct: 2.569 } },
    },
    {
      id: "DTWEXBGS",
      label: "Nominal broad U.S. dollar index",
      kind: "broad_dollar_index",
      unit: "index_jan_2006_100",
      change_basis: "percent",
      status: "ok",
      level: 0,
      observation_date: "2026-12-24",
      retrieval_date: "2026-12-30",
      retrieved_at: "2026-12-30T03:36:56Z",
      n_observed: 0,
      n_missing: 0,
      missing_dates: [],
      source_url: "https://fred.stlouisfed.org/series/DTWEXBGS",
      citation: "Board of Governors of the Federal Reserve System (US), Nominal Broad U.S. Dollar Index [DTWEXBGS]",
      not_equivalent_to: ["UUP"],
      horizons: { 1: { status: "ok", change_pct: 0 } },
    },
  ],
};

function fakeRoot() {
  const listeners = { change: [] };
  return {
    addEventListener(type, fn) {
      listeners[type].push(fn);
    },
    removeEventListener(type, fn) {
      listeners[type] = (listeners[type] || []).filter((item) => item !== fn);
    },
    dispatch(type, event) {
      for (const fn of listeners[type] || []) fn(event);
    },
  };
}

test("heading, citations, clocks, and non-equivalence render from measured payload", () => {
  const html = researchMacroSourcesHtml(MEASURED);
  assert.match(html, new RegExp(RESEARCH_MACRO_SOURCES_HEADING.replace(/[?]/g, "\\?")));
  assert.match(html, /APEX Macro Sources/);
  assert.match(html, /DGS10/);
  assert.match(html, /5.04/);
  assert.match(html, /datetime="2026-12-28"/);
  assert.match(html, /datetime="2026-12-30T03:36:56Z"/);
  assert.match(html, /latest_vintage_non_pit/);
  assert.match(html, /0 bp/);
  assert.match(html, /Not equivalent to TLT/);
  assert.match(html, /Not equivalent to USO, XLE/);
  assert.match(html, /Not equivalent to UUP/);
  assert.match(html, /public domain: citation requested/);
  assert.match(html, /https:\/\/fred.stlouisfed.org\/series\/DGS10/);
  assert.match(html, /Missing dates not imputed: 2026-12-25/);
  assert.match(html, /tabindex="0"/);
  assert.match(html, /role="region"/);
});

test("unknown stays Unknown and stored zero stays zero", () => {
  assert.equal(measuredNumber(null), null);
  assert.equal(measuredNumber(0), 0);
  assert.equal(formatMeasured(null), UNKNOWN);
  assert.equal(formatMeasured(0), "0");
  const html = researchMacroSourcesHtml({
    ...AUTHORIZED,
    measured_count: 1,
    series: [
      {
        id: "DTWEXBGS",
        label: "Nominal broad U.S. dollar index",
        change_basis: "percent",
        status: "ok",
        level: 0,
        observation_date: "2026-12-24",
        retrieval_date: "2026-12-30",
        retrieved_at: "2026-12-30T03:36:56Z",
        n_observed: 0,
        n_missing: null,
        horizons: { 1: { status: "ok", change_pct: 0 } },
      },
    ],
  });
  assert.match(html, /<td class="mono-nums">0<\/td>/);
  assert.match(html, /<dd class="mono-nums">0 <\/dd>/);
  assert.match(html, /0%/);
  assert.match(html, /Observed \/ missing<\/dt><dd class="mono-nums">0 \/ Unknown<\/dd>/);
  const missing = researchMacroSourcesHtml(null);
  assert.match(missing, /Measured series<\/span><strong class="mono-nums">Unknown<\/strong>/);
  assert.doesNotMatch(missing, /Measured series<\/span><strong class="mono-nums">0<\/strong>/);
});

test("unavailable payload stays blocked and does not invent prints", () => {
  const html = researchMacroSourcesHtml({
    schema_id: "research_macro_sources_v1",
    audience: "tenant",
    status: "unavailable",
    authorized: false,
    promotion: false,
    reason: "tenant_local_reads_forbidden",
    series: [],
  });
  assert.match(html, /tenant_local_reads_forbidden/);
  assert.match(html, /data-rms-status="unavailable"/);
  assert.doesNotMatch(html, /5.04/);
  assert.doesNotMatch(html, /86.64/);
});

test("malicious labels and urls fail closed and do not render prints", () => {
  const html = researchMacroSourcesHtml({
    ...MEASURED,
    series: MEASURED.series.map((row) =>
      row.id === "DCOILWTICO"
        ? { ...row, label: "<script>alert(1)</script>", source_url: "javascript:alert(1)" }
        : row,
    ),
  });
  assert.match(html, /malformed_macro_series/);
  assert.match(html, /data-rms-status="unavailable"/);
  assert.doesNotMatch(html, /<script>alert\(1\)<\/script>/);
  assert.doesNotMatch(html, /javascript:alert/);
  assert.doesNotMatch(html, /5.04/);
  assert.doesNotMatch(html, /86.64/);
});

test("renderer source does not fetch or mention substitute tickers as equivalents", () => {
  assert.doesNotMatch(SRC, /\bfetch\s*\(/);
  assert.doesNotMatch(SRC, /XMLHttpRequest/);
  assert.match(SRC, /not USO/);
  assert.match(SRC, /not TLT/);
  assert.match(SRC, /not UUP/);
});

test("supplemental FRED rows render beside the pinned series", () => {
  const html = researchMacroSourcesHtml({
    ...MEASURED,
    supplemental: {
      status: "ok",
      as_of: "2026-12-29",
      series: [
        { id: "T10Y2Y", label: "10-year minus 2-year Treasury yield curve", level: 0.22, observation_date: "2026-12-29", status: "ok" },
        { id: "ICSA", label: "Initial unemployment claims", level: null, observation_date: null, status: "no_data_yet" },
      ],
    },
  });
  assert.match(html, /Yield curve, credit, activity, claims, and the dollar/);
  assert.match(html, /T10Y2Y/);
  assert.match(html, /0.22/);
  assert.match(html, /Unknown/);
  assert.match(html, /DGS10/);
});

test("binder emits horizon without fetching", () => {
  const root = fakeRoot();
  const seen = [];
  bindResearchMacroSources(root, { onHorizonChange: (horizon) => seen.push(horizon) });
  root.dispatch("change", {
    target: {
      closest(selector) {
        if (selector === "[data-rms-horizon]") {
          return { getAttribute: () => "5" };
        }
        return null;
      },
    },
  });
  assert.deepEqual(seen, [5]);
});
