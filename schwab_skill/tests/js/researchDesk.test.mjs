import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import {
  briefHtml,
  cacheStatusHtml,
  companyHtml,
  earningsHtml,
  edgeHtml,
  financingHtml,
  followingHtml,
  fmtMaybeMultiple,
  fmtMaybePct,
  fmtMaybeRatio,
  fmtMaybeUsd,
  mapHtml,
  screenerHtml,
  sectorsDeskEtf,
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
  assert.match(html, /\+1\.50%/);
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

test("edge desk refresh reads the stored dossier route", () => {
  assert.match(PANEL_SRC, /export async function refreshEdgeDesk/);
  assert.match(PANEL_SRC, /\/api\/research-desk\/edge/);
  assert.match(PANEL_SRC, /if \(key === "edge"\) return refreshEdgeDesk\(\)/);
});
