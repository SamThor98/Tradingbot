import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import {
  briefHtml,
  cacheStatusHtml,
  companyHtml,
  earningsHtml,
  edgeHtml,
  edgeDeskResult,
  prospectiveHtml,
  financingHtml,
  followingHtml,
  fmtMaybeCount,
  fmtMaybeMultiple,
  fmtMaybePct,
  fmtMaybePp,
  fmtMaybeRatio,
  fmtMaybeUsd,
  kpiStripHtml,
  mapHtml,
  mapBarGeometry,
  matchesDeskRow,
  sectorsHtml,
  provenanceHtml,
  screenerHtml,
  sectorsDeskEtf,
  shouldApplyDeskLoad,
  shouldMountCompanyChart,
} from "../../webapp/static/modules/researchDesk.js";

const PANEL_SRC = readFileSync(new URL("../../webapp/static/panels/researchDesk.js", import.meta.url), "utf8");
const SCREEN_SRC = readFileSync(new URL("../../webapp/static/screens/research.js", import.meta.url), "utf8");

test("missing percents stay blank", () => {
  assert.equal(fmtMaybePct(null), "—");
  assert.equal(fmtMaybePct(""), "—");
  assert.equal(fmtMaybePct(1.5), "+1.50%");
});

test("desk figures use readable money, multiples, and ratios", () => {
  assert.equal(fmtMaybeUsd(13366500000), "$13.37B");
  assert.equal(fmtMaybeUsd(null), "—");
  assert.equal(fmtMaybeMultiple(23.5), "23.5x");
  assert.equal(fmtMaybeRatio(0.217), "21.7%");
  assert.equal(fmtMaybeRatio(null), "—");
});

test("stale heatmap cache shows age, refresh, failure, and last success", () => {
  const html = cacheStatusHtml({
    stale: true,
    cache: {
      stale: true,
      age_sec: 120.4,
      last_success_at: "2026-12-29T18:00:00Z",
      refresh_in_progress: true,
      last_error: "heatmap refresh returned no rows",
    },
  });
  assert.match(html, /cache age 120.4s/);
  assert.match(html, /stale cache/);
  assert.match(html, /refresh in progress/);
  assert.match(html, /refresh failed/);
  assert.match(html, /Last successful data 2026-12-29T18:00:00Z/);
});

test("brief html keeps source gaps visible", () => {
  const html = briefHtml({
    headline: "No measured sector or scan facts are loaded yet.",
    kpis: [{ label: "SPY 21-session", value: null, unit: "pct", hint: "missing" }],
    standouts: [],
    for_you: [],
    source_gaps: [{ id: "consensus", label: "Paid consensus", reason: "No feed." }],
  });
  assert.match(html, /No measured sector/);
  assert.match(html, /Paid consensus/);
  assert.match(html, /—/);
});

test("screener html does not invent counts for unavailable screens", () => {
  const html = screenerHtml({
    screens: [{ title: "Stage 2", sentence: "Scan", available: false, count: null, reason: "No last scan is stored.", tickers: [] }],
    source_gaps: [],
  });
  assert.match(html, /No last scan is stored/);
  assert.match(html, /—/);
});

test("company html asks for a ticker when empty", () => {
  assert.match(companyHtml({}), /Open a company file/);
});

test("company html shows Sharadar identity and keeps missing median blank", () => {
  const html = companyHtml({
    ticker: "DRI",
    found: true,
    identity: { name: "Darden", sector: "Consumer Cyclical", industry: "Restaurants" },
    last_close: 180.5,
    returns: { ret_1s: 1.2, ret_5s: null, ret_20s: null },
    scan: { present: false },
    filing: { events: [] },
    valuation: { pe: 23.5, ps: 2.1, evebitda: 16.1 },
    sector_comparison: { available: false, reason: "Sector median needs at least 3 cached Sharadar peer snapshots." },
    financials: { fields: [{ id: "revenue", label: "Revenue" }], rows: [{ period: "2026-09-30", revenue: 10 }] },
    related: ["JAKK"],
    pricing: { intrinsic_value: null, note: "Separate from Sharadar multiples." },
    source_gaps: [{ id: "sector_median", label: "Sector median", reason: "Need 3 peers." }],
  });
  assert.match(html, /Darden/);
  assert.match(html, /23\.5x/);
  assert.match(html, /Sector median needs at least 3/);
  assert.match(html, /researchCompanyChart/);
  assert.match(html, /Source gaps/);
});

test("stale company chart generations do not mount", () => {
  assert.equal(shouldMountCompanyChart(2, 2), true);
  assert.equal(shouldMountCompanyChart(1, 2), false);
});

test("sectors desk etf prefers the explicit selection over pending", () => {
  assert.equal(sectorsDeskEtf("XLK", "XLF"), "XLK");
  assert.equal(sectorsDeskEtf("", "XLF"), "XLF");
  assert.equal(sectorsDeskEtf("  XLK  ", "XLF"), "XLK");
  assert.equal(sectorsDeskEtf("", ""), "");
});

test("research tab change refreshes the desk from one owner", () => {
  assert.match(SCREEN_SRC, /void refreshResearchDeskTab\(key\)/);
  assert.match(SCREEN_SRC, /research_tab_change/);
  assert.doesNotMatch(PANEL_SRC, /addEventListener\("research_tab_change"/);
});

test("company search and ticker open rely on the tab-change refresh", () => {
  const search = PANEL_SRC.split('getElementById("researchDeskSearch")')[1].split("researchCompanyForm")[0];
  assert.match(search, /researchCompanyTicker/);
  assert.match(search, /applyResearchTab\("company"\)/);
  assert.doesNotMatch(search, /refreshCompanyDesk/);
  const tickerClick = PANEL_SRC.split("[data-research-ticker]")[1].split("[data-research-sector]")[0];
  assert.match(tickerClick, /researchCompanyTicker/);
  assert.match(tickerClick, /applyResearchTab\("company"\)/);
  assert.doesNotMatch(tickerClick, /refreshCompanyDesk/);
});

test("sector drill stores pending etf and relies on the tab-change refresh", () => {
  const sectorClick = PANEL_SRC.split("[data-research-sector]")[1].split("async function renderCompanyChart")[0];
  assert.match(sectorClick, /_pendingSectorsEtf/);
  assert.match(sectorClick, /applyResearchTab\("sectors"\)/);
  assert.doesNotMatch(sectorClick, /refreshSectorsDesk/);
  const refresh = PANEL_SRC.split("export async function refreshSectorsDesk")[1].split("export async function refreshMapDesk")[0];
  assert.match(refresh, /sectorsDeskEtf\(etf, _pendingSectorsEtf\)/);
  assert.match(refresh, /_pendingSectorsEtf = ""/);
  assert.match(refresh, /\/api\/research-desk\/sectors\?etf=/);
});

test("company chart remounts only for the current generation", () => {
  const render = PANEL_SRC.split("async function renderCompanyChart")[1].split("export async function refreshBriefDesk")[0];
  assert.match(render, /\+\+_companyChartGen/);
  assert.match(render, /isCurrentCompanyChartGen\(gen\)/);
  assert.match(render, /getElementById\("researchCompanyChart"\)/);
  assert.match(render, /dropCompanyChart\(\)/);
  assert.match(render, /createChart\(container/);
});

test("map html stays empty without heatmap rows", () => {
  const html = mapHtml({
    headline: "No measured sector heatmap is loaded. The map stays empty.",
    rows: [],
    themes: [],
    source_gaps: [{ id: "synthetic_map", label: "Illustrative market sandbox", reason: "Synthetic scores are not used." }],
  });
  assert.match(html, /map stays empty/);
  assert.match(html, /Illustrative market sandbox/);
  assert.doesNotMatch(html, /importance 83/);
});

test("map html ranks measured vs-spy without synthetic importance", () => {
  const html = mapHtml({
    headline: "Technology leads the measured map versus SPY.",
    rows: [{ etf: "XLK", name: "Technology", vs_spy: 1.5, stage2_names: ["AAPL"], importance: 83 }],
    themes: [],
    source_gaps: [],
  });
  assert.match(html, /Technology/);
  assert.match(html, /\+1\.50 pp/);
  assert.match(html, /AAPL/);
  assert.doesNotMatch(html, /importance/);
  assert.doesNotMatch(html, /\b83\b/);
});

test("screener html shows Sharadar quality names when available", () => {
  const html = screenerHtml({
    screens: [
      {
        title: "Sharadar quality",
        sentence: "Cached Sharadar snapshots with positive ROE.",
        available: true,
        count: 1,
        source: "sharadar",
        tickers: ["AAA"],
      },
    ],
    source_gaps: [],
  });
  assert.match(html, /Sharadar quality/);
  assert.match(html, /AAA/);
  assert.match(html, />1</);
  assert.match(html, /data-available="true"/);
});

test("earnings html prefers reported date over later estimate", () => {
  const html = earningsHtml({
    headline: "Reported earnings dates are listed when PEAD cache has an actual.",
    kpis: [],
    rows: [
      {
        ticker: "PLAB",
        earnings_date: "2026-12-09",
        reported: true,
        reaction_1s: null,
        estimate: 1.1,
        actual: 1.2,
      },
    ],
    upcoming: [{ ticker: "PLAB", earnings_date: "2027-02-24" }],
    source_gaps: [],
  });
  assert.match(html, /2026-12-09/);
  assert.match(html, /2027-02-24/);
  assert.match(html, />yes</);
  assert.match(html, /1\.1 \/ 1\.2/);
});

test("financing html omits raw filing evidence text", () => {
  const raw = "UNITED STATES SECURITIES AND EXCHANGE COMMISSION FORM 8-K " + "x".repeat(80);
  const html = financingHtml({
    headline: "1 offering, ATM, or dilution events are stored in filing intel.",
    rows: [
      {
        ticker: "AAPL",
        event_date: "2026-01-02",
        change_type: "dilution_or_offering",
        summary: "dilution or offering · 0001-26-000001",
        accession: "0001-26-000001",
        evidence: raw,
        offer_price: null,
        discount: null,
        reaction_5s: null,
      },
    ],
    source_gaps: [],
  });
  assert.match(html, /dilution or offering/);
  assert.match(html, /0001-26-000001/);
  assert.doesNotMatch(html, /SECURITIES AND EXCHANGE COMMISSION/);
  assert.doesNotMatch(html, /FORM 8-K/);
});

test("following html shows last close when bars exist", () => {
  const html = followingHtml({
    rows: [{ ticker: "JAKK", last_close: 11, ret_1s: 10, roles: ["bench"] }],
  });
  assert.match(html, /JAKK/);
  assert.match(html, /11\.00/);
  assert.match(html, /\+10\.00%/);
});

test("following html keeps last close blank without bars", () => {
  const html = followingHtml({
    rows: [{ ticker: "JAKK", last_close: null, ret_1s: null, roles: ["bench"] }],
  });
  assert.match(html, /JAKK/);
  assert.match(html, /—/);
});

test("edge html says the dossier is missing without inventing a winner", () => {
  const html = edgeHtml({
    status: "missing",
    verdict: null,
    strongest_candidate: null,
    promotion: false,
    holdout_note: "2020-2026 is examined evidence. It is not a holdout.",
    blockers: [],
    invalidation: [],
    book_diagnosis: null,
    floors: null,
    source_gaps: [{ id: "edge_dossier", label: "Edge discovery dossier", reason: "not stored" }],
  });
  assert.match(html, /dossier is not stored yet/);
  assert.match(html, /Strongest candidate: <strong>none<\/strong>/);
  assert.match(html, /Verdict: <strong>—<\/strong>/);
  assert.match(html, /not a holdout/);
  assert.match(html, /Book-diagnosis highlights are not stored/);
  assert.doesNotMatch(html, /1\.20/);
  assert.doesNotMatch(html, /candidate_unconfirmed/);
});

test("edge html reports no_survivor and keeps missing pf blank", () => {
  const html = edgeHtml({
    status: "loaded",
    verdict: "no_survivor",
    strongest_candidate: null,
    promotion: false,
    holdout_note: "2020-2026 is examined evidence. It is not a holdout.",
    blockers: [{ id: "B4_consensus_revisions", reason: "no historical consensus vintages" }],
    invalidation: ["Sign flip under the preregistered sensitivity change"],
    book_diagnosis: { n_trades: 12, pf: null, expectancy: null, win_rate: null, note: "Chunk trades are not one portfolio." },
    floors: { pf_mean: 1.2, worst_era_pf: 1.0 },
    source_gaps: [],
  });
  assert.match(html, /no_survivor/);
  assert.match(html, /Strongest candidate: <strong>none<\/strong>/);
  assert.match(html, /B4_consensus_revisions/);
  assert.match(html, /Sign flip under the preregistered sensitivity change/);
  assert.match(html, /not a holdout/);
  assert.match(html, /—/);
  assert.doesNotMatch(html, /Strongest candidate: <strong>A1_/);
});

test("edge html surfaces partial-sample coverage", () => {
  const html = edgeHtml({
    status: "loaded",
    verdict: "no_survivor",
    strongest_candidate: null,
    promotion: false,
    headline:
      "No surviving candidate is stored in the dossier. The stored dossier is a partial sample, not the full S&P 1500 measurement.",
    holdout_note: "2020-2026 is examined evidence. It is not a holdout.",
    coverage: { tickers_requested: 50, tickers_loaded: 50, panel_rows: 14326, weeks: 612 },
    limitations: ["The stored dossier is a partial sample, not the full S&P 1500 measurement."],
    blockers: [],
    invalidation: [],
    book_diagnosis: null,
    floors: null,
    source_gaps: [],
  });
  assert.match(html, /The stored dossier is a partial sample, not the full S&amp;P 1500 measurement\./);
  assert.match(html, /tickers requested 50/);
  assert.match(html, /scope smoke/);
  assert.match(html, /loaded 50/);
  assert.match(html, /panel rows 14326/);
  assert.match(html, /weeks 612/);
  assert.match(html, /no_survivor/);
  assert.match(html, /Strongest candidate: <strong>none<\/strong>/);
  assert.doesNotMatch(html, /Strongest candidate: <strong>A1_/);
});

test("edge html keeps missing coverage blank", () => {
  const html = edgeHtml({
    status: "loaded",
    verdict: "no_survivor",
    strongest_candidate: null,
    promotion: false,
    headline: "No surviving candidate is stored in the dossier.",
    holdout_note: "2020-2026 is examined evidence. It is not a holdout.",
    coverage: null,
    limitations: [],
    blockers: [],
    invalidation: [],
    book_diagnosis: null,
    floors: null,
    source_gaps: [],
  });
  assert.match(html, /Coverage: tickers requested —, loaded —, panel rows —, weeks —/);
  assert.doesNotMatch(html, /partial sample/);
  assert.doesNotMatch(html, /tickers requested 50/);
  assert.match(html, /Strongest candidate: <strong>none<\/strong>/);
});

test("edge html shows stored hypothesis scores without ranking", () => {
  const html = edgeHtml({
    status: "loaded",
    verdict: "no_survivor",
    strongest_candidate: null,
    promotion: false,
    study_id: "edge_discovery_v1",
    cycle: 2,
    generated_at: "2026-12-29T19:02:02Z",
    sample_scope: "full_universe",
    preregistration_sha256: "5430e9b5e09877586eefb37ea09d82ba9edd6312dba64658f311e0b0cb3e6575",
    amendment_id: "edge_discovery_v1_amend_cycle2",
    headline: "No surviving candidate is stored in the dossier.",
    holdout_note: "2020-2026 is examined evidence. It is not a holdout.",
    coverage: { tickers_requested: 2744, tickers_loaded: 2727, panel_rows: 666930, weeks: 612 },
    hypothesis_rows: [
      {
        id: "C_dur_8_12",
        family: "original",
        development_n: 2117,
        development_mean_excess_spy: 0.01,
        development_ci95_lo: 0.0012,
        examined_n: 2841,
        examined_mean_excess_spy: -0.0301,
      },
    ],
    blockers: [],
    invalidation: [],
    book_diagnosis: null,
    floors: null,
    source_gaps: [],
  });
  assert.match(html, /scope full_universe/);
  assert.match(html, /C_dur_8_12/);
  assert.match(html, /tickers requested 2744/);
  assert.match(html, /They are not a ranking/);
  assert.doesNotMatch(html, /50-ticker smoke/);
  assert.doesNotMatch(html, /partial sample/);
  assert.match(html, /Strongest candidate: <strong>none<\/strong>/);
});

test("edge desk refresh reads the stored dossier route", () => {
  assert.match(PANEL_SRC, /export async function refreshEdgeDesk/);
  assert.match(PANEL_SRC, /\/api\/research-desk\/edge/);
  assert.match(PANEL_SRC, /\/api\/research-desk\/prospective-evidence/);
  assert.match(PANEL_SRC, /if \(key === "edge"\) return refreshEdgeDesk\(\)/);
});

test("prospective html keeps incomplete observations unlabeled", () => {
  const html = prospectiveHtml({
    headline: "Prospective E1/M1 capture is waiting for operator data authorization. Incomplete observations are not a verdict.",
    capture_status: "awaiting_operator_data_authorization",
    genuine_surprise_status: "UNMEASURED",
    promotion: false,
    promotion_verdict: null,
    confidence_score: null,
    parent_locked_at: "2026-12-29T19:12:00Z",
    cycle2_dossier_preserved: true,
    cycle4_diagnostic: { verdict: "no_credible_alpha", note: "Cycle 4 is diagnostic. It does not replace the frozen cycle-2 dossier." },
    enrollment: { consensus_snapshots: 0, eligible_events: 0, unmeasured_events: 0, pending_outcomes: 0, completed_evidence: 0 },
    required_fields: {
      pre_announcement_consensus_eps_vintage: { status: "CANNOT_CAPTURE", reason: "No stored vintage." },
    },
    missing_fields: {},
    fixture_protocol: { n_measured: 5, note: "Fixture scores are not prospective evidence." },
    holdout_note: "UNMEASURED is not a pass.",
  });
  assert.match(html, /UNMEASURED/);
  assert.match(html, /awaiting_operator_data_authorization/);
  assert.match(html, /no_credible_alpha/);
  assert.match(html, /Confidence is not scored/);
  assert.doesNotMatch(html, /promotion verdict: true/i);
  assert.doesNotMatch(html, /confidence score: [0-9]/i);
});

test("prospective pipeline distinguishes provisional receipts, candidates and eligible events", () => {
  const html = prospectiveHtml({
    status: "loaded", ledger_available: true, capture_authorized: true,
    capture_status: "capturing", plugin_live: "regime_v2_only",
    enrollment: { consensus_snapshots: 56, receipt_verified_snapshots: 0, provisional_snapshots: 56,
      event_observations: 4, candidate_events: 3, eligible_events: 1, eligibility_unverified_events: 2,
      unmeasured_events: 2, pending_outcomes: 3, completed_evidence: 0 },
    provenance: { source: "research/out/prospective", last_capture_at: "2026-12-29T21:10:26Z" },
    required_fields: { clock: { status: "CANNOT_CAPTURE", reason: "<img src=x onerror=alert(1)>" } },
    missing_fields: { release_clock: 2 },
  });
  assert.match(html, /Verified receipts<\/span><strong>0<\/strong>/);
  assert.match(html, /Provisional snapshots<\/span><strong>56<\/strong>/);
  assert.match(html, /Unique event candidates<\/span><strong>3<\/strong>/);
  assert.match(html, /Verified eligible events<\/span><strong>1<\/strong>/);
  assert.match(html, /Eligibility unverified<\/span><strong>2<\/strong>/);
  assert.match(html, /not proof a collector is running/);
  assert.match(html, /2026-12-29T21:10:26Z/);
  assert.match(html, /&lt;img/);
  assert.doesNotMatch(html, /<img/);
});

test("absent ledger or malformed counts are unknown, not zero", () => {
  const missing = prospectiveHtml({ status: "loaded", ledger_available: false, enrollment: { eligible_events: 0 } });
  assert.match(missing, /Verified eligible events<\/span><strong>Unknown/);
  assert.match(missing, /Evidence ledger unavailable/);
  const bad = prospectiveHtml({ enrollment: { consensus_snapshots: true, receipt_verified_snapshots: -1, candidate_events: 0 } });
  assert.match(bad, /Consensus snapshots<\/span><strong>Unknown/);
  assert.match(bad, /Verified receipts<\/span><strong>Unknown/);
  assert.match(bad, /No real event candidates recorded/);
});

test("edge rendering preserves independently available source and escapes errors", () => {
  const failed = { ok: false, user_message: "<img src=x>" };
  const available = { ok: true, data: { headline: "Stored evidence loaded." } };
  const first = edgeDeskResult(failed, available);
  assert.equal(first.state, "success");
  assert.match(first.html, /Stored evidence loaded/);
  assert.match(first.html, /Historical edge dossier unavailable/);
  assert.match(first.html, /Retry evidence sources/);
  assert.doesNotMatch(first.html, /<img/);
  const second = edgeDeskResult(available, failed);
  assert.equal(second.state, "success");
  assert.match(second.html, /Prospective evidence unavailable/);
  assert.equal(edgeDeskResult(failed, failed).state, "error");
  assert.doesNotMatch(edgeDeskResult(available, available).html, /Retry evidence sources/);
});

test("desk formatters reject boolean and non-numeric inputs", () => {
  assert.equal(fmtMaybeCount(true), "—");
  assert.equal(fmtMaybeCount(false), "—");
  assert.equal(fmtMaybeCount(1.5), "—");
  assert.equal(fmtMaybeCount("abc"), "—");
  assert.equal(fmtMaybeCount(0), "0");
  assert.equal(fmtMaybePct(true), "—");
  assert.equal(fmtMaybeUsd("abc"), "—");
  assert.equal(fmtMaybeUsd(true), "—");
});

test("price KPIs reject invalid numbers instead of printing NaN", () => {
  const html = kpiStripHtml([{ label: "Last close", value: "abc", unit: "price" }]);
  assert.match(html, /—/);
  assert.doesNotMatch(html, /\$NaN/);
  const zero = kpiStripHtml([{ label: "Last close", value: 0, unit: "price" }]);
  assert.match(zero, /\$0\.00/);
});

test("earnings reported null stays unknown and stored false stays no", () => {
  const unknown = earningsHtml({
    rows: [{ ticker: "AAA", earnings_date: "2026-01-01", reported: null, estimate: null, actual: null }],
  });
  assert.match(unknown, /<td>—<\/td>/);
  assert.doesNotMatch(unknown, />no</);
  const storedFalse = earningsHtml({
    rows: [{ ticker: "AAA", earnings_date: "2026-01-01", reported: false, estimate: null, actual: null }],
  });
  assert.match(storedFalse, />no</);
});

test("map bars stay empty when vs-spy is missing or invalid", () => {
  const missing = mapHtml({ rows: [{ etf: "XLK", name: "Tech", vs_spy: null }] });
  assert.match(missing, /data-map-bar="unknown"/);
  assert.doesNotMatch(missing, /width:50%/);
  const invalid = mapHtml({ rows: [{ etf: "XLK", name: "Tech", vs_spy: "abc" }] });
  assert.match(invalid, /data-map-bar="unknown"/);
  assert.doesNotMatch(invalid, /width:50%/);
  const measured = mapHtml({ rows: [{ etf: "XLK", name: "Tech", vs_spy: 0 }] });
  assert.match(measured, /data-map-bar="measured"/);
  assert.match(measured, /data-sign="zero"/);
  assert.match(measured, /left:50\.0000%;width:0\.0000%/);
});

test("filing links allow only http(s) schemes", () => {
  const unsafe = companyHtml({
    ticker: "AAA",
    found: true,
    filing: { events: [{ sec_url: "javascript:alert(1)", summary: "s" }] },
  });
  assert.doesNotMatch(unsafe, /href="javascript:/);
  assert.match(unsafe, /Full document unavailable/);
  const safe = companyHtml({
    ticker: "AAA",
    found: true,
    filing: { events: [{ sec_url: "https://www.sec.gov/Archives/example.htm", summary: "s" }] },
  });
  assert.match(safe, /href="https:\/\/www.sec.gov\/Archives\/example.htm"/);
  const financing = financingHtml({
    rows: [{ ticker: "AAA", event_date: "2026-01-02", summary: "offering", sec_url: "javascript:alert(1)" }],
  });
  assert.doesNotMatch(financing, /href="javascript:/);
});

test("brief provenance is shown and escaped when cache metadata is absent", () => {
  const html = briefHtml({
    headline: "Measured brief.",
    provenance: {
      source: "<img src=x onerror=alert(1)>",
      as_of: "2026-12-29T18:00:00Z",
      stale: false,
      kind: "derived",
    },
  });
  assert.match(html, /Provenance source/);
  assert.match(html, /as-of 2026-12-29T18:00:00Z/);
  assert.match(html, /Last successful data Unknown/);
  assert.match(html, /source as-of 2026-12-29T18:00:00Z/);
  assert.match(html, /cache age Unknown/);
  assert.equal(html.includes("<img"), false);
  assert.match(html, /&lt;img/);
  assert.match(provenanceHtml({}), /Provenance Unknown/);
});

test("cache age stays unknown for invalid age and unmeasured timestamps", () => {
  const invalid = cacheStatusHtml({ cache: { age_sec: true, last_success_at: "not-a-clock" } });
  assert.match(invalid, /cache age Unknown/);
  const measured = cacheStatusHtml({
    provenance: { as_of: "2026-12-29T18:00:00Z" },
  });
  assert.match(measured, /Last successful data Unknown/);
  assert.match(measured, /cache age Unknown/);
  assert.match(measured, /source as-of 2026-12-29T18:00:00Z/);
  assert.match(measured, /source age \d+s/);
});

test("prospective clocks show age only from measured timestamps", () => {
  const html = prospectiveHtml({
    capture_report_available: true,
    provenance: {
      source: "research/out/prospective",
      last_capture_at: "2026-12-29T21:10:26Z",
      ledger_updated_at: "not-a-clock",
    },
  });
  assert.match(html, /Capture report stored/);
  assert.match(html, /Last capture 2026-12-29T21:10:26Z/);
  assert.match(html, /Age \d+s/);
  assert.match(html, /Ledger updated not-a-clock\. Age Unknown/);
  assert.match(html, /Readiness audit Unknown\. Age Unknown/);
  const naive = prospectiveHtml({
    provenance: { last_capture_at: "2026-12-29T21:10:26", ledger_updated_at: "2026-12-29" },
  });
  assert.match(naive, /Last capture 2026-12-29T21:10:26\. Age Unknown/);
  assert.match(naive, /Ledger updated 2026-12-29\. Age Unknown/);
  assert.match(html, /not proof a collector is running/);
  const missing = prospectiveHtml({});
  assert.match(missing, /Capture report Unknown/);
});

test("following last close rejects invalid numeric input", () => {
  const html = followingHtml({
    rows: [{ ticker: "JAKK", last_close: "abc", ret_1s: true, roles: ["bench"] }],
  });
  assert.match(html, /—/);
  assert.doesNotMatch(html, /\$NaN/);
});

test("desk load generations are keyed and stale loads are dropped", () => {
  assert.equal(shouldApplyDeskLoad(2, 2), true);
  assert.equal(shouldApplyDeskLoad(1, 2), false);
  assert.match(PANEL_SRC, /const _deskLoadGen = Object\.create\(null\)/);
  assert.match(PANEL_SRC, /function nextDeskLoadGen\(sectionId\)/);
  assert.match(PANEL_SRC, /if \(!isCurrentDeskLoadGen\(sectionId, gen\)\) return null/);
  assert.match(PANEL_SRC, /htmlText\(out\.user_message \|\| out\.error \|\| "Request failed\."\)/);
  assert.match(PANEL_SRC, /No chart data available for \$\{htmlText\(requested\)\}/);
});

test("edge refresh keeps prior evidence visible while sources reload", () => {
  const refresh = PANEL_SRC.split("export async function refreshEdgeDesk")[1].split("export async function refreshResearchDeskTab")[0];
  assert.match(refresh, /hadContent/);
  assert.match(refresh, /Refreshing historical and prospective evidence/);
  assert.match(refresh, /research-desk-refresh/);
  assert.match(refresh, /if \(gen !== _edgeDeskGen\) return null/);
  assert.match(refresh, /Evidence request \$\{elapsedSec\}s/);
});

test("signed map uses a common scale with a real zero midpoint", () => {
  assert.equal(fmtMaybePp(null), "-");
  assert.equal(fmtMaybePp("   "), "-");
  assert.equal(fmtMaybePp(0), "0.00 pp");
  assert.equal(fmtMaybePp(-2), "-2.00 pp");
  assert.deepEqual(mapBarGeometry(-2, 4), { left: 25, width: 25, sign: "negative" });
  assert.deepEqual(mapBarGeometry(2, 4), { left: 50, width: 25, sign: "positive" });
  assert.deepEqual(mapBarGeometry(0, 4), { left: 50, width: 0, sign: "zero" });
  assert.equal(mapBarGeometry(null, 4), null);
  assert.equal(mapBarGeometry(false, 4), null);
  const html = mapHtml({ rows: [
    { etf: "XLF", name: "Lagging", vs_spy: -4 },
    { etf: "XLK", name: "Leading", vs_spy: 2 },
    { etf: "XLV", name: "In line", vs_spy: 0 },
    { etf: "XLI", name: "Missing", vs_spy: null },
  ] });
  assert.match(html, /3 of 4 sector comparisons measured/);
  assert.match(html, /data-sign="negative" style="left:0\.0000%;width:50\.0000%"/);
  assert.match(html, /data-sign="positive" style="left:50\.0000%;width:25\.0000%"/);
  assert.match(html, /data-sign="zero" style="left:50\.0000%;width:0\.0000%"/);
  assert.match(html, /data-map-bar="unknown"/);
  assert.match(html, /highest measured relative return: \+2\.00 pp/);
});

test("brief ranks measured zero correctly and keeps clock provenance distinct", () => {
  const html = briefHtml({
    cache: { last_success_at: "2026-12-29T18:00:00Z" },
    standouts: [
      { etf: "XLK", name: "Tech", vs_spy: -1 },
      { etf: "XLF", name: "Financials", vs_spy: 0 },
      { etf: "XLE", name: "Energy", vs_spy: null },
    ],
    for_you: [{ ticker: "AAA", source: "filing_intel", as_of: "2026-12-28", headline: "Stored observation" }],
    kpis: [{ label: "Holdings", value: 0 }],
    source_gaps: [{ label: "Subsector spread", reason: "Not measured" }],
  });
  assert.match(html, /Financials has the highest relative return among shown sector ETFs at 0\.00 pp/);
  assert.match(html, /Source as of: Unknown/);
  assert.match(html, /Cache receipt: 2026-12-29 18:00 UTC/);
  assert.match(html, /1 disclosed source gap/);
  assert.match(html, /filing_intel &middot; Date 2026-12-28/);
  assert.match(html, /not a forecast/);
  assert.match(html, /data-research-tab-link="map"/);
  assert.match(html, /data-research-tab-link="sectors"/);
});

test("sector drill filters distinguish ahead, behind, equality and missing data", () => {
  const html = sectorsHtml({ rows: [
    { etf: "XLK", name: "Tech", vs_spy: 0, return_pct: 0, name_count: 0 },
    { etf: "XLF", name: "Financials", vs_spy: -1, leaders: ["ABC"], laggards: ["DEF"] },
    { etf: "XLE", name: "Energy", vs_spy: null },
  ] });
  assert.match(html, /data-desk-filter="sectors"/);
  assert.match(html, /data-move="zero"/);
  assert.match(html, /data-move="negative"/);
  assert.match(html, /data-move="unknown"/);
  assert.match(html, /In line with SPY over the stored lookback/);
  assert.match(html, /name.*count|Tagged names/);
  assert.equal(matchesDeskRow("sectors", "unknown", { move: "unknown" }), true);
  assert.equal(matchesDeskRow("sectors", "positive", { move: "zero" }), false);
  assert.equal(matchesDeskRow("sectors", "zero", { move: "zero" }), true);
  assert.equal(matchesDeskRow("sectors", "all", {}), true);
  assert.match(PANEL_SRC, /matchesDeskRow\(kind, filter, row\.dataset\)/);
  assert.match(PANEL_SRC, /bindDeskFilters\(body\)/);
  assert.match(PANEL_SRC, /rows shown/);
});

test("company file leads with stored finding, not an invented AI or economic conclusion", () => {
  const html = companyHtml({
    ticker: "DRI", identity: { name: "Darden" }, found: true,
    last_close: 0, returns: { ret_1s: 0 },
    related: ["ABC"],
    filing: { next_earnings_date: "2027-01-02", next_earnings_estimated: null, events: [
      { event_date: "2026-01-02", summary: "Old evidence", sec_url: "https://www.sec.gov/Archives/old.htm" },
      { event_date: "2026-12-20", summary: "New evidence", sec_url: "https://www.sec.gov/Archives/new.htm", excerpt: "Stored source excerpt" },
    ] },
  });
  assert.match(html, /Last daily close &middot; close date not supplied/);
  assert.match(html, /\$0\.00/);
  assert.match(html, /data-sign="zero">0\.00%/);
  assert.ok(html.indexOf("New evidence") < html.indexOf("Old evidence"));
  assert.ok(html.indexOf("Stored filing finding") < html.indexOf("Daily price history"));
  assert.match(html, /not attest to an AI-reviewed finding/);
  assert.match(html, /mechanism and next-event hypothesis have not been measured/);
  assert.match(html, /verification status unknown/);
  assert.match(html, /not measured raw, residual, or down-market correlations/);
  assert.match(html, /href="https:\/\/www\.sec\.gov\/Archives\/new\.htm"/);
  assert.match(html, /data-research-check-mode="deep"/);
  assert.match(PANEL_SRC, /bindDynamicDeskLinks\(body\)/);
});

test("earnings filtering cannot call a reaction measured without a reported print", () => {
  const html = earningsHtml({ rows: [
    { ticker: "ABC", reported: true, reaction_1s: 0, estimate: 0, actual: 0 },
    { ticker: "DEF", reported: false, reaction_1s: 9.9, estimate: " ", actual: 1 },
    { ticker: "GHI", reported: null, reaction_1s: null },
  ] });
  assert.match(html, /data-report="reported" data-reaction="measured"/);
  assert.match(html, /data-report="unconfirmed" data-reaction="unknown"/);
  assert.match(html, /data-report="unknown" data-reaction="unknown"/);
  assert.match(html, /0 \/ 0/);
  assert.doesNotMatch(html, /\+9\.90%/);
  assert.match(html, /not a verified pre-release vintage/);
  assert.match(html, /No matched SPY\/sector reaction supplied/);
  assert.equal(matchesDeskRow("earnings","measured",{ report:"reported", reaction:"measured" }), true);
  assert.equal(matchesDeskRow("earnings","measured",{ report:"unconfirmed", reaction:"measured" }), false);
  assert.equal(matchesDeskRow("earnings","unconfirmed",{ report:"unknown" }), true);
});

test("financing amount is not represented as completed cash receipt and non-SEC URLs fail closed", () => {
  const html = financingHtml({ rows: [
    { ticker: "ABC", event_date: "2026-01-02", summary: "Shelf", amount_usd: 0, sec_url: "https://example.com/Archives/evil.htm", reaction_5s: 0 },
  ] });
  assert.match(html, /Disclosed amount/);
  assert.match(html, /Cash received/);
  assert.match(html, /proposal is not a completed sale/);
  assert.match(html, /\$0\.00/);
  assert.match(html, /Full document unavailable/);
  assert.doesNotMatch(html, /href="https:\/\/example/);
});

test("unavailable screen does not expose returned names or pretend to cover the market", () => {
  const html = screenerHtml({ screens: [
    { title: "Unavailable", available: false, count: 2, tickers: ["AAA", "BBB"] },
    { title: "Measured zero", available: true, count: 0, tickers: [] },
  ], conditions: [{label: "Cached bars", available: false}] });
  assert.doesNotMatch(html, /data-research-ticker="AAA"/);
  assert.match(html, /data-available="true"/);
  assert.match(html, />0<\/strong>/);
  assert.match(html, /observed coverage, not the full market/);
  assert.match(html, /not an implemented arbitrary condition builder/);
});

test("same-resource stale retention cannot leak another company and rejected GET clears loading interval", () => {
  assert.match(PANEL_SRC, /body\.dataset\.loadedPath === path/);
  assert.match(PANEL_SRC, /delete body\.dataset\.loadedPath/);
  assert.match(PANEL_SRC, /Retaining the previous successful rows for this same resource/);
  assert.match(PANEL_SRC, /finally \{\s*window\.clearInterval\(tick\)/);
  assert.match(PANEL_SRC, /const requestedChartGen = _companyChartGen/);
  assert.match(PANEL_SRC, /data\?\.ticker === symbol && isCurrentCompanyChartGen\(requestedChartGen\)/);
});
