import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import {
  bindResearchBenchmarkQualificationEvidence,
  classifyBenchmarkQualificationStatus,
  formatCount,
  formatPctPoints,
  measuredNumber,
  officialHref,
  researchBenchmarkQualificationEvidenceHtml,
} from "../../webapp/static/modules/researchBenchmarkQualificationEvidence.js";

const SRC = readFileSync(
  new URL("../../webapp/static/modules/researchBenchmarkQualificationEvidence.js", import.meta.url),
  "utf8",
);
const CSS = readFileSync(
  new URL("../../webapp/static/researchBenchmarkQualificationEvidence.css", import.meta.url),
  "utf8",
);
const ACTUAL = JSON.parse(
  readFileSync(new URL("../fixtures/research_benchmark_qualification_evidence.json", import.meta.url), "utf8"),
);

test("actual blocked evidence renders NAV corroboration separately from market qualification", () => {
  assert.equal(classifyBenchmarkQualificationStatus(ACTUAL), "blocked");
  const html = researchBenchmarkQualificationEvidenceHtml(ACTUAL);
  assert.match(html, /data-rbqe-status="blocked"/);
  assert.match(html, /1442\/1443/);
  assert.match(html, /1440/);
  assert.match(html, /12 \/ 25/);
  assert.match(html, /338\.10%/);
  assert.match(html, /338\.12%/);
  assert.match(html, /Growth base close 2015-01-02 through 2026-12-28/);
  assert.match(html, /First return date 2015-01-05/);
  assert.match(html, /Issuer NAV economic corroboration/);
  assert.match(html, /Daily market qualification/);
  assert.match(html, /pinned_market_flags/);
  assert.match(html, /reviewed manifest/);
  assert.match(html, /FAILED_NO_BYTES/);
  assert.match(html, /Attempted 2026-12-30T04:13:08.130466\+00:00/);
  assert.match(html, /price-only/);
  assert.match(html, /18 of 18/);
  assert.match(html, /2026-07-01/);
  assert.match(html, /745\.76/);
  assert.match(html, /738\.58/);
  assert.match(html, /https:\/\/www\.ssga\.com\/library-content\/products\/fund-data\/etfs\/us\/navhist-us-en-spy\.xlsx/);
  assert.match(html, /data-rbqe-promotion="false"/);
  assert.doesNotMatch(html, /Retrieved UTC/);
  assert.doesNotMatch(html, /D:\\\\/);
  assert.doesNotMatch(html, /TradingBot_alpha/);
  assert.doesNotMatch(html, /Standing caveats/);
});

test("tenant rejection html does not leak measured returns or coverage", () => {
  const html = researchBenchmarkQualificationEvidenceHtml({
    schema_id: "research_benchmark_qualification_evidence_v1",
    ok: false,
    status: "FAIL_CLOSED",
    reason: "tenant_fail_closed",
    authorized: false,
    audience: "tenant",
    research_only: true,
    promotion: false,
    alpha_claim: false,
    qualification: false,
    certification: false,
    tolerance_waived: false,
    same_window_returns: { nav_cash_reinvested_growth_pct: 338.0967122654897 },
    nav_economic_corroboration: { coverage_label: "1442/1443" },
  });
  assert.match(html, /data-rbqe-status="rejected"/);
  assert.match(html, /tenant_access_denied/);
  assert.doesNotMatch(html, /1442/);
  assert.doesNotMatch(html, /338\.10/);
  assert.doesNotMatch(html, /745\.76/);
});

test("promotion, wrong as_of, hash count, or nested counters fail closed", () => {
  const promoted = { ...ACTUAL, promotion: true };
  assert.equal(classifyBenchmarkQualificationStatus(promoted), "invalid");
  assert.doesNotMatch(researchBenchmarkQualificationEvidenceHtml(promoted), /338\.10%/);

  const wrongAsOf = structuredClone(ACTUAL);
  wrongAsOf.as_of = "2026-12-28";
  assert.equal(classifyBenchmarkQualificationStatus(wrongAsOf), "invalid");

  const hashes = structuredClone(ACTUAL);
  hashes.hash_checks.verified = 16;
  assert.equal(classifyBenchmarkQualificationStatus(hashes), "invalid");
  assert.doesNotMatch(researchBenchmarkQualificationEvidenceHtml(hashes), /1442\/1443/);

  const nested = structuredClone(ACTUAL);
  nested.nav_economic_corroboration = "1442/1443";
  assert.equal(classifyBenchmarkQualificationStatus(nested), "invalid");

  const fred = structuredClone(ACTUAL);
  fred.source_clocks.fred_sp500_price.retrieved_at_utc = "2026-12-30T04:13:08.130466+00:00";
  fred.source_clocks.fred_sp500_price.status = "PINNED_VERIFIED";
  assert.equal(classifyBenchmarkQualificationStatus(fred), "invalid");
});

test("missing formatter inputs stay Unknown and zero stays zero", () => {
  assert.equal(formatPctPoints(null), "Unknown");
  assert.equal(formatCount(0), "0");
  assert.equal(measuredNumber(""), null);
});

test("officialHref requires exact pinned HTTPS URLs", () => {
  assert.equal(
    officialHref("https://www.ssga.com/library-content/products/fund-data/etfs/us/navhist-us-en-spy.xlsx"),
    "https://www.ssga.com/library-content/products/fund-data/etfs/us/navhist-us-en-spy.xlsx",
  );
  assert.equal(officialHref("https://raw.githubusercontent.com/evil/repo/master/spy.csv"), "");
  assert.equal(officialHref("https://raw.githubusercontent.com/QuantConnect/Lean/master/Data/equity/usa/daily/spy.zip"), "https://raw.githubusercontent.com/QuantConnect/Lean/master/Data/equity/usa/daily/spy.zip");
  assert.equal(officialHref("https://user:pass@www.ssga.com/library-content/products/fund-data/etfs/us/navhist-us-en-spy.xlsx"), "");
  assert.equal(officialHref("https://www.ssga.com:443/library-content/products/fund-data/etfs/us/navhist-us-en-spy.xlsx"), "");
  assert.equal(officialHref("http://www.ssga.com/library-content/products/fund-data/etfs/us/navhist-us-en-spy.xlsx"), "");
  assert.equal(officialHref("https://www.ssga.com/library-content/products/fund-data/etfs/us/other.xlsx"), "");
});

test("untrusted limitation text is escaped and unofficial links are dropped", () => {
  const payload = structuredClone(ACTUAL);
  payload.limitations = ["<img src=x onerror=alert(1)>"];
  payload.official_market_closes[0].url = "javascript:alert(1)";
  payload.source_clocks.ssga_navhist_spy.url = "https://evil.example/nav.xlsx";
  const html = researchBenchmarkQualificationEvidenceHtml(payload);
  assert.match(html, /&lt;img src=x onerror=alert\(1\)&gt;/);
  assert.doesNotMatch(html, /<img src=x/);
  assert.doesNotMatch(html, /javascript:alert/);
  assert.doesNotMatch(html, /evil\.example/);
});

test("renderer source has no fetch or live trading calls", () => {
  assert.equal(SRC.includes("fetch("), false);
  assert.equal(SRC.includes("XMLHttpRequest"), false);
  assert.equal(/schwab/i.test(SRC), false);
  const host = {
    addEventListener() {},
    removeEventListener() {},
  };
  const unbind = bindResearchBenchmarkQualificationEvidence(host, {});
  assert.equal(typeof unbind, "function");
  unbind();
});

test("scoped css covers mobile layout and dark theme tokens", () => {
  assert.match(CSS, /@media \(max-width: 719px\)/);
  assert.match(CSS, /@media \(min-width: 720px\)/);
  assert.match(CSS, /data-color-theme="dark"/);
  assert.match(CSS, /--ol-text/);
  assert.match(CSS, /overflow-x: auto/);
});
