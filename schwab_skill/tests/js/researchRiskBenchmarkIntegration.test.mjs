/**
 * Tail-risk and benchmark-qualification Research panel integration.
 * Actual report102/report103 route envelopes only. No network, no dashboard reload.
 */

import test from "node:test";
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";

import {
  RESEARCH_TAIL_RISK_EVIDENCE_CSS_HREF,
  RESEARCH_TAIL_RISK_FIXED_AS_OF,
  researchTailRiskEvidenceHtml,
  validateTailRiskEvidencePayload,
} from "../../webapp/static/modules/researchTailRiskEvidence.js";
import {
  RESEARCH_BENCHMARK_QUALIFICATION_EVIDENCE_CSS_HREF,
  classifyBenchmarkQualificationStatus,
  researchBenchmarkQualificationEvidenceHtml,
} from "../../webapp/static/modules/researchBenchmarkQualificationEvidence.js";
import {
  BENCHMARK_QUALIFICATION_PATH,
  RESEARCH_PREVIEW_HREF,
  TAIL_RISK_EVIDENCE_PATH,
  benchmarkQualificationPath,
  benchmarkQualificationUnavailableHtml,
  benchmarkQualificationUpgradeHtml,
  classifyBenchmarkQualificationPayload,
  classifyTailRiskEvidencePayload,
  createEvidenceLoadGate,
  loadTailRiskEvidence,
  researchBackendUpgradeHtml,
  tailRiskEvidencePath,
  tailRiskRequestedTickers,
  tailRiskScopeHtml,
  tailRiskUnavailableHtml,
  tailRiskUpgradeHtml,
} from "../../webapp/static/panels/researchDesk.js";

const PANEL_SRC = readFileSync(new URL("../../webapp/static/panels/researchDesk.js", import.meta.url), "utf8");
const TAIL_SRC = readFileSync(new URL("../../webapp/static/modules/researchTailRiskEvidence.js", import.meta.url), "utf8");
const TAIL_CSS = readFileSync(new URL("../../webapp/static/researchTailRiskEvidence.css", import.meta.url), "utf8");
const BENCH_SRC = readFileSync(
  new URL("../../webapp/static/modules/researchBenchmarkQualificationEvidence.js", import.meta.url),
  "utf8",
);
const BENCH_CSS = readFileSync(
  new URL("../../webapp/static/researchBenchmarkQualificationEvidence.css", import.meta.url),
  "utf8",
);
const PANEL_CSS = readFileSync(new URL("../../webapp/static/researchRiskBenchmarkPanel.css", import.meta.url), "utf8");
const APP_SRC = readFileSync(new URL("../../webapp/static/app.js", import.meta.url), "utf8");
const INDEX_SRC = readFileSync(new URL("../../webapp/static/index.html", import.meta.url), "utf8");
const REL_SRC = readFileSync(new URL("../../webapp/static/modules/researchRelationshipStudy.js", import.meta.url), "utf8");
const COMPANY_SRC = readFileSync(
  new URL("../../webapp/static/modules/researchCompanyOperatingHistory.js", import.meta.url),
  "utf8",
);

function load(name) {
  return JSON.parse(
    readFileSync(new URL(`../fixtures/js_envelopes/report104_risk_benchmark_ui/${name}`, import.meta.url), "utf8"),
  );
}

// The reviewed hashes were taken from CRLF checkouts. Hash that form so Linux agrees.
function sha256(text) {
  return createHash("sha256").update(text.replace(/\r?\n/g, "\r\n")).digest("hex");
}

const FIVE = load("five_name_tail_risk.json");
const SUBSET = load("subset_tail_risk.json");
const SPY = load("spy_rejected_tail_risk.json");
const WRONG_TICKER = load("wrong_ticker_tail_risk.json");
const WRONG_DATE = load("wrong_date_tail_risk.json");
const TENANT = load("tenant_closed_tail_risk.json");
const BENCH = load("benchmark_qualification.json");
const BENCH_WRONG = load("wrong_date_benchmark.json");
const BENCH_EXTRA = load("extra_query_benchmark.json");
const BENCH_TENANT = load("tenant_closed_benchmark.json");

test("frozen reviewed risk and benchmark modules stay unchanged", () => {
  assert.equal(sha256(TAIL_SRC), "31cb28287497dd45da6f3d293b5621469f6e825a74beb869d79f11aa2048aa4e");
  assert.equal(sha256(TAIL_CSS), "b1aa673d34db90ceac253159a023ca6bf321c4aa342cc2b79c3cdaa18044d81d");
  assert.equal(sha256(REL_SRC), "fed635737848514a3987b5854f5ff0a20b0aa54f61605864691eb1ee70cb4636");
  assert.equal(sha256(COMPANY_SRC), "57e87c0aac44e27ea2633f608a7f9870a321e0d3fea946c82b730d0f38f2ccbd");
});

test("actual five-name tail-risk payload keeps observed n, floor labels, longest segment, and price basis", () => {
  const classified = classifyTailRiskEvidencePayload(FIVE, {
    tickers: ["AAPL", "NVDA", "CVX", "CAT", "WMT"],
    asOf: RESEARCH_TAIL_RISK_FIXED_AS_OF,
  });
  assert.equal(classified.ok, true, classified.reason);
  assert.equal(FIVE.status, "partial");
  assert.equal(FIVE.reason, "partial_coverage_or_stale");
  assert.equal(FIVE.audience, "operator");
  assert.equal(FIVE.authorized, true);
  assert.equal(FIVE.authorization, "operator");
  assert.equal(FIVE.count, 5);
  assert.equal(FIVE.measured_count, 5);
  assert.equal(FIVE.benchmark.ticker, "SPY");
  assert.equal(FIVE.price_basis.close_basis, "split_adjusted");
  assert.equal(FIVE.price_basis.verified_from, "pinned_readme_and_build_summary");
  assert.equal(FIVE.forward_var, false);
  assert.equal(FIVE.order_size, false);
  assert.equal(FIVE.risk_capacity, false);
  const aapl = FIVE.rows.find((row) => row.ticker === "AAPL");
  const nvda = FIVE.rows.find((row) => row.ticker === "NVDA");
  assert.equal(aapl.windows.sessions_60.n_close_to_close, 59);
  assert.equal(aapl.windows.sessions_60.coverage, 1);
  assert.equal(aapl.windows.sessions_60.close_to_close.tail_label, "worst 2 of 59");
  assert.equal(aapl.windows.sessions_60.close_to_close.worst, -3.0771851136911943);
  assert.equal(aapl.windows.sessions_252.close_to_close.tail_label, "worst 12 of 251");
  assert.equal(nvda.windows.sessions_60.max_drawdown.max_drawdown_pct, -50.18475171376024);
  assert.equal(nvda.windows.sessions_60.max_drawdown.scope, "longest_contiguous_segment");
  const html = researchTailRiskEvidenceHtml(FIVE, { theme: "light" });
  assert.match(html, /worst 2 of 59/);
  assert.match(html, /worst 12 of 251/);
  assert.match(html, /Longest Contiguous Segment/);
  assert.match(html, />59</);
  assert.match(html, /1\.0000/);
  assert.match(html, /-2\.4907/);
  assert.match(html, /-50\.1848/);
  assert.match(html, /Pinned Readme And Build Summary/);
  assert.match(html, /not VaR/);
  assert.match(html, /SPY/);
  assert.doesNotMatch(html, /forward VaR|order size recommendation|trade rank/i);
  assert.doesNotMatch(html, /[A-Za-z]:[\\/]/);
});

test("subset, SPY ticker, wrong date, wrong ticker, and tenant tail-risk stay unknown without fallback", () => {
  assert.equal(validateTailRiskEvidencePayload(SUBSET).reason, "five_unique_rows_required");
  assert.equal(classifyTailRiskEvidencePayload(SUBSET).ok, false);
  assert.equal(
    classifyTailRiskEvidencePayload(FIVE, { tickers: ["AAPL", "NVDA"], asOf: RESEARCH_TAIL_RISK_FIXED_AS_OF }).reason,
    "tickers_must_be_exact_five",
  );
  assert.equal(SPY.reason, "ticker_not_reviewed");
  assert.equal(WRONG_TICKER.reason, "ticker_not_reviewed");
  assert.equal(WRONG_TICKER.count, null);
  assert.equal(WRONG_DATE.reason, "as_of_must_be_fixed_cutoff");
  assert.equal(TENANT.reason, "tenant_local_reads_forbidden");
  assert.equal(TENANT.audience, "tenant");
  assert.equal(classifyTailRiskEvidencePayload(TENANT).ok, false);
  const html = researchTailRiskEvidenceHtml(TENANT, { theme: "dark" });
  assert.match(html, /Tenant Local Reads Forbidden|Operator Audience Required/);
  assert.doesNotMatch(html, /tenant_local_reads_forbidden/);
  assert.doesNotMatch(html, /worst 2 of 59/);
  const unavailable = tailRiskUnavailableHtml("tenant_local_reads_forbidden");
  assert.match(unavailable, /Tenant Local Reads Forbidden/);
  assert.doesNotMatch(unavailable, /tenant_local_reads_forbidden/);
  assert.doesNotMatch(unavailable, /No fallback table is shown/);
});

test("actual benchmark payload keeps 18 pins, NAV versus 3 closes/1440 gaps, 12/25 LEAN, and failed FRED", () => {
  const classified = classifyBenchmarkQualificationPayload(BENCH, { asOf: "2026-12-29" });
  assert.equal(classified.ok, true, classified.reason);
  assert.equal(classifyBenchmarkQualificationStatus(BENCH), "blocked");
  assert.equal(BENCH.status, "BLOCKED_NOT_QUALIFIED");
  assert.equal(BENCH.hash_checks.verified, 18);
  assert.equal(BENCH.hash_checks.expected, 18);
  assert.equal(BENCH.nav_economic_corroboration.coverage_label, "1442/1443");
  assert.equal(BENCH.daily_market_qualification.confirmed_closes, 3);
  assert.equal(BENCH.daily_market_qualification.missing_sessions, 1440);
  assert.equal(BENCH.lean_strict.strict_failures, 12);
  assert.equal(BENCH.lean_strict.matched_distribution_events, 25);
  assert.equal(BENCH.source_clocks.fred_sp500_price.status, "FAILED_NO_BYTES");
  assert.equal(BENCH.source_clocks.fred_sp500_price.retrieved_at_utc, null);
  assert.equal(BENCH.source_clocks.fred_sp500_price.sha256, null);
  assert.equal(BENCH.source_clocks.fred_sp500_price.successful_receipt, false);
  assert.equal(BENCH.qualification, false);
  assert.equal(BENCH.certification, false);
  assert.equal(BENCH.alpha_claim, false);
  const html = researchBenchmarkQualificationEvidenceHtml(BENCH);
  assert.match(html, /1442\/1443/);
  assert.match(html, /1440/);
  assert.match(html, /12 \/ 25/);
  assert.match(html, /FAILED_NO_BYTES/);
  assert.match(html, /https:\/\/www\.ssga\.com\//);
  assert.match(html, /https:\/\/fred\.stlouisfed\.org\//);
  assert.match(html, /Not promotion. Not alpha. Not certification/);
  assert.doesNotMatch(html, /qualified daily market benchmark/i);
});

test("wrong date, extra query, and tenant benchmark envelopes stay unknown", () => {
  assert.equal(BENCH_WRONG.reason, "as_of_must_be_fixed_cutoff");
  assert.equal(classifyBenchmarkQualificationPayload(BENCH_WRONG).ok, false);
  assert.equal(BENCH_EXTRA.reason, "unexpected_query_parameter");
  assert.equal(BENCH_TENANT.reason, "tenant_local_reads_forbidden");
  assert.equal(classifyBenchmarkQualificationStatus(BENCH_TENANT), "unavailable");
  const html = researchBenchmarkQualificationEvidenceHtml(BENCH_TENANT);
  assert.match(html, /Tenant Access Denied|Tenant Local Reads Forbidden/);
  assert.doesNotMatch(html, /tenant_local_reads_forbidden/);
  assert.doesNotMatch(html, /1442\/1443/);
  const unavailable = benchmarkQualificationUnavailableHtml("tenant_local_reads_forbidden");
  assert.match(unavailable, /Tenant Local Reads Forbidden/);
  assert.doesNotMatch(unavailable, /tenant_local_reads_forbidden/);
  assert.doesNotMatch(unavailable, /1442\/1443/);
});

test("path builders accept only the exact ordered five and reject subsets, SPY, unknown, and reorder", () => {
  assert.deepEqual(tailRiskRequestedTickers(), ["AAPL", "NVDA", "CVX", "CAT", "WMT"]);
  assert.deepEqual(tailRiskRequestedTickers(["AAPL", "NVDA", "CVX", "CAT", "WMT"]), ["AAPL", "NVDA", "CVX", "CAT", "WMT"]);
  assert.deepEqual(tailRiskRequestedTickers(["WMT", "AAPL", "SPY", "MSFT"]), []);
  assert.deepEqual(tailRiskRequestedTickers(["AAPL", "NVDA"]), []);
  assert.deepEqual(tailRiskRequestedTickers(["WMT", "CAT", "CVX", "NVDA", "AAPL"]), []);
  assert.deepEqual(tailRiskRequestedTickers(["AAPL", "NVDA", "CVX", "CAT", "SPY"]), []);
  assert.equal(
    tailRiskEvidencePath(["AAPL", "NVDA", "CVX", "CAT", "WMT"], "2026-12-29"),
    "/api/research-desk/tail-risk-evidence?tickers=AAPL,NVDA,CVX,CAT,WMT&as_of=2026-12-29",
  );
  assert.equal(tailRiskEvidencePath(["AAPL", "NVDA"], "2026-12-29"), "");
  assert.equal(tailRiskEvidencePath([], "2026-12-29"), "");
  assert.equal(tailRiskEvidencePath(["AAPL", "NVDA", "CVX", "CAT", "WMT"], "2026-12-28"), "");
  assert.equal(benchmarkQualificationPath("2026-12-29"), "/api/research-desk/benchmark-qualification-evidence?as_of=2026-12-29");
  assert.equal(benchmarkQualificationPath("2026-12-28"), "");
  assert.equal(TAIL_RISK_EVIDENCE_PATH, "/api/research-desk/tail-risk-evidence");
  assert.equal(BENCHMARK_QUALIFICATION_PATH, "/api/research-desk/benchmark-qualification-evidence");
});

test("stale generation tokens drop older risk and benchmark responses", () => {
  const gate = createEvidenceLoadGate();
  const first = gate.begin(tailRiskEvidencePath(["AAPL", "NVDA", "CVX", "CAT", "WMT"]));
  const second = gate.begin("");
  assert.equal(gate.isCurrent(first), false);
  assert.equal(gate.isCurrent(second), true);
});

test("Risk scope is a fixed five-name pill row with a separate SPY benchmark", () => {
  const html = tailRiskScopeHtml();
  assert.match(html, /Reviewed names only/);
  assert.match(html, /data-tail-risk-scope="AAPL"/);
  assert.match(html, /data-tail-risk-scope="NVDA"/);
  assert.match(html, /data-tail-risk-scope="CVX"/);
  assert.match(html, /data-tail-risk-scope="CAT"/);
  assert.match(html, /data-tail-risk-scope="AAPL"/);
  assert.match(html, /data-tail-risk-scope="WMT"/);
  assert.match(html, /data-tail-risk-benchmark="SPY"/);
  assert.match(html, /SPY benchmark/);
  assert.doesNotMatch(html, /user-selectable/);
  assert.doesNotMatch(html, /type="checkbox"/);
  assert.doesNotMatch(html, /data-tail-risk-ticker/);
});

function installTailRiskDom() {
  const picker = { innerHTML: "", dataset: {} };
  const body = { innerHTML: "" };
  const host = {
    setAttribute() {},
    querySelector(sel) {
      return sel === "#researchTailRiskPicker" ? picker : null;
    },
  };
  const section = {
    querySelector(sel) {
      return sel === "#researchTailRiskHost" ? host : null;
    },
    insertAdjacentHTML() {},
  };
  globalThis.localStorage = {
    getItem: () => null,
    setItem() {},
    removeItem() {},
  };
  globalThis.document = {
    documentElement: { dataset: { colorTheme: "light" } },
    body: { dataset: {} },
    head: { appendChild() {} },
    getElementById(id) {
      if (id === "researchDriverStudiesSection") return section;
      if (id === "researchTailRiskBody") return body;
      return null;
    },
    querySelector() {
      return { rel: "", href: "", setAttribute() {} };
    },
    createElement() {
      return { rel: "", href: "", setAttribute() {} };
    },
  };
  return { body, picker };
}

test("invalid subset or empty selection closes loading and does not request a filtered path", async () => {
  const { body } = installTailRiskDom();
  const fetchCalls = [];
  const priorFetch = globalThis.fetch;
  globalThis.fetch = async (path) => {
    fetchCalls.push(String(path));
    return { ok: true, status: 200, text: async () => JSON.stringify({ ok: true, data: FIVE }) };
  };
  try {
    const subset = await loadTailRiskEvidence({ force: true, selected: ["AAPL", "NVDA"] });
    assert.equal(subset, null);
    assert.equal(fetchCalls.length, 0);
    assert.match(body.innerHTML, /Cutoff 2026-12-29/);
    assert.doesNotMatch(body.innerHTML, /worst 2 of 59/);
    const empty = await loadTailRiskEvidence({ force: true, selected: [] });
    assert.equal(empty, null);
    assert.equal(fetchCalls.length, 0);
    assert.match(body.innerHTML, /Cutoff 2026-12-29/);
    const unknown = await loadTailRiskEvidence({
      force: true,
      selected: ["AAPL", "NVDA", "CVX", "CAT", "MSFT"],
    });
    assert.equal(unknown, null);
    assert.equal(fetchCalls.length, 0);
  } finally {
    globalThis.fetch = priorFetch;
  }
});

test("stale delayed five-name GET cannot paint after an invalid empty selection", async () => {
  const { body } = installTailRiskDom();
  let release;
  const delayed = new Promise((resolve) => {
    release = resolve;
  });
  const fetchCalls = [];
  const priorFetch = globalThis.fetch;
  globalThis.fetch = async (path) => {
    fetchCalls.push(String(path));
    await delayed;
    return { ok: true, status: 200, text: async () => JSON.stringify({ ok: true, data: FIVE }) };
  };
  try {
    const pending = loadTailRiskEvidence({ force: true });
    await Promise.resolve();
    await Promise.resolve();
    assert.equal(fetchCalls.length, 1);
    assert.equal(
      fetchCalls[0],
      "/api/research-desk/tail-risk-evidence?tickers=AAPL,NVDA,CVX,CAT,WMT&as_of=2026-12-29",
    );
    assert.match(body.innerHTML, /Loading\.\.\./);
    const closed = await loadTailRiskEvidence({ force: true, selected: [] });
    assert.equal(closed, null);
    assert.match(body.innerHTML, /Cutoff 2026-12-29/);
    assert.doesNotMatch(body.innerHTML, /Loading\.\.\./);
    release();
    const stale = await pending;
    assert.equal(stale, null);
    assert.match(body.innerHTML, /Cutoff 2026-12-29/);
    assert.doesNotMatch(body.innerHTML, /worst 2 of 59/);
    assert.doesNotMatch(body.innerHTML, /Loading\.\.\./);
  } finally {
    globalThis.fetch = priorFetch;
  }
});

test("panel mounts Risk in Drivers and Benchmark Qualification in Data Sources", () => {
  assert.match(PANEL_SRC, /mountTailRiskHost/);
  assert.match(PANEL_SRC, /loadTailRiskEvidence/);
  assert.match(PANEL_SRC, /researchTailRiskHost/);
  assert.match(PANEL_SRC, /mountBenchmarkQualificationHost/);
  assert.match(PANEL_SRC, /loadBenchmarkQualification/);
  assert.match(PANEL_SRC, /researchBenchmarkQualificationHost/);
  assert.match(PANEL_SRC, /researchSourceCoverageSection/);
  assert.match(PANEL_SRC, /_tailRiskGen/);
  assert.match(PANEL_SRC, /_benchmarkQualGen/);
  assert.match(PANEL_SRC, /out\?\.status === 404/);
  assert.match(PANEL_SRC, /closeTailRiskLoad/);
  assert.match(PANEL_SRC, /Cutoff 2026-12-29/);
  assert.match(PANEL_SRC, /SPY benchmark/);
  assert.match(PANEL_SRC, /Reviewed names only/);
  assert.doesNotMatch(PANEL_SRC, /_tailRiskSelected/);
  assert.doesNotMatch(PANEL_SRC, /data-tail-risk-ticker/);
  assert.doesNotMatch(PANEL_SRC, /user-selectable/);
  assert.match(researchBackendUpgradeHtml(), /127\.0\.0\.1:8183/);
  assert.doesNotMatch(tailRiskUpgradeHtml(), /Not served by this backend/);
  assert.doesNotMatch(benchmarkQualificationUpgradeHtml(), /Not served by this backend/);
  assert.equal(RESEARCH_PREVIEW_HREF, "http://127.0.0.1:8183/");
  assert.equal(RESEARCH_TAIL_RISK_EVIDENCE_CSS_HREF, "/static/researchTailRiskEvidence.css");
  assert.equal(RESEARCH_BENCHMARK_QUALIFICATION_EVIDENCE_CSS_HREF, "/static/researchBenchmarkQualificationEvidence.css");
  assert.doesNotMatch(TAIL_SRC, /\bfetch\s*\(/);
  assert.doesNotMatch(BENCH_SRC, /\bfetch\s*\(/);
  assert.doesNotMatch(APP_SRC, /tail-risk-evidence|benchmark-qualification-evidence/);
  assert.doesNotMatch(INDEX_SRC, /tail-risk-evidence|benchmark-qualification-evidence/);
  assert.match(TAIL_CSS, /overflow-x: auto/);
  assert.match(TAIL_CSS, /data-rtr-theme="dark"/);
  assert.match(BENCH_CSS, /data-color-theme="dark"/);
  assert.match(BENCH_CSS, /focus-visible/);
  assert.match(PANEL_CSS, /@media \(max-width: 720px\)/);
  assert.match(PANEL_CSS, /rrb-panel-pill/);
});
