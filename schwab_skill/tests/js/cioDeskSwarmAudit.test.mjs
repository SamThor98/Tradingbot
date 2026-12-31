/**
 * Isolated CIO Brain / Research Desk renderer audit.
 * Synthetic payloads only. No network, no dashboard reload, no DOM fetch.
 * Open defects stay in docs/apex/omega2/29_cio_ux_swarm.md; this file locks
 * verified behavior only.
 */

import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import { buildCioBriefing, cioBriefingHtml, quoteClockVerdict } from "../../webapp/static/modules/cioBriefing.js";
import {
  briefHtml,
  cacheStatusHtml,
  companyHtml,
  deskLoadingHtml,
  earningsHtml,
  edgeDeskResult,
  edgeHtml,
  financingHtml,
  fmtMaybeCount,
  fmtMaybePct,
  followingHtml,
  mapHtml,
  prospectiveHtml,
  screenerHtml,
} from "../../webapp/static/modules/researchDesk.js";
import { SECTION_ALIASES } from "../../webapp/static/modules/router.js";

const INDEX_SRC = readFileSync(new URL("../../webapp/static/index.html", import.meta.url), "utf8");
const CSS_SRC = readFileSync(new URL("../../webapp/static/readability.css", import.meta.url), "utf8");
const DESK_PANEL_SRC = readFileSync(new URL("../../webapp/static/panels/researchDesk.js", import.meta.url), "utf8");
const CIO_PANEL_SRC = readFileSync(new URL("../../webapp/static/panels/cioBriefing.js", import.meta.url), "utf8");
const ROUTER_SRC = readFileSync(new URL("../../webapp/static/modules/router.js", import.meta.url), "utf8");

const XSS = "<img src=x onerror=alert(1)>";

test("CIO briefing answers the seven Today questions and keeps missing clocks Unknown", () => {
  const brief = buildCioBriefing({});
  const html = cioBriefingHtml(brief);
  const ids = brief.items.map((item) => item.id);
  assert.deepEqual(ids, ["changed", "portfolio", "hurt", "opportunity", "pending", "trust", "system"]);
  assert.match(html, /What changed since the last review/);
  assert.match(html, /What matters to the portfolio today/);
  assert.match(html, /What could hurt the book/);
  assert.match(html, /Which opportunity deserves investigation/);
  assert.match(html, /What decisions are pending/);
  assert.match(html, /What is stale, missing, or unverified/);
  assert.match(html, /What changed in the system, and what remains blocked/);
  assert.match(html, /Last scan time is Unknown/);
  assert.match(html, /Portfolio coverage is Unknown/);
  assert.match(html, /Quote clock Unknown/);
  assert.match(html, /Plugin LIVE stays regime_v2_only/);
  assert.match(html, /Decision support only/);
  assert.match(html, /Nothing here places or prepares an order/);
  assert.equal(brief.lead, "");
});

test("CIO briefing treats a stored zero qualified-name count as zero", () => {
  const brief = buildCioBriefing({
    scan: { last_scan: { at: "2026-12-29T14:47:00Z", signals_found: 0, signals: [] } },
  });
  assert.match(brief.items.find((item) => item.id === "changed").answer, /Qualified names: 0/);
});

test("CIO briefing escapes untrusted scan names and does not invent a lead from markup", () => {
  const brief = buildCioBriefing({
    scan: { last_scan: { at: "2026-12-29T14:47:00Z", signals_found: 1, signals: [{ ticker: XSS }] } },
  });
  const html = cioBriefingHtml(brief);
  assert.equal(html.includes("<img"), false);
  assert.match(html, /&lt;IMG SRC=X ONERROR=ALERT\(1\)&gt;|&lt;img src=x onerror=alert\(1\)&gt;/i);
});

test("health-deep cache stale stays distinct from the quote clock", () => {
  const recent = new Date(Date.now() - 30_000).toISOString();
  const verdict = quoteClockVerdict({
    quote_ok: true,
    freshness: "stale",
    quote_health: { as_of: recent },
    provenance: { as_of: recent, stale: true, stale_after_sec: 600, fallback: "health_deep_stale" },
  });
  assert.equal(verdict.stale, false);
  const html = cioBriefingHtml(
    buildCioBriefing({
      health: {
        quote_ok: true,
        connection_state: "connected",
        freshness: "stale",
        quote_health: { as_of: recent },
        provenance: { as_of: recent, stale: true, stale_after_sec: 600, fallback: "health_deep_stale" },
      },
    }),
  );
  assert.match(html, /Health-deep cache freshness stale/);
  assert.match(html, /That cache clock is not the quote clock/);
});

test("Today CIO shell exposes an accessible name, live region, and loading copy", () => {
  assert.match(INDEX_SRC, /id="cioBriefingSection"[^>]*aria-label="CIO briefing"/);
  assert.match(INDEX_SRC, /id="cioBriefingBody"[^>]*aria-live="polite"/);
  assert.match(INDEX_SRC, /Loading scan, portfolio, pending decisions, and health clocks/);
  assert.match(CIO_PANEL_SRC, /\/api\/scan\/status\?view=summary/);
  assert.match(CIO_PANEL_SRC, /\/api\/portfolio/);
  assert.match(CIO_PANEL_SRC, /\/api\/pending-trades/);
  assert.match(CIO_PANEL_SRC, /\/api\/health\/deep/);
  assert.match(CIO_PANEL_SRC, /\/api\/validation\/status/);
  assert.match(CIO_PANEL_SRC, /Which briefing feeds failed/);
  assert.match(CIO_PANEL_SRC, /dataset\.state/);
  assert.match(CIO_PANEL_SRC, /partial/);
});

test("desk formatters keep missing percents and counts blank, and keep stored zero", () => {
  assert.equal(fmtMaybePct(null), "—");
  assert.equal(fmtMaybePct(""), "—");
  assert.equal(fmtMaybePct(0), "0.00%");
  assert.equal(fmtMaybeCount(null), "—");
  assert.equal(fmtMaybeCount(""), "—");
  assert.equal(fmtMaybeCount(0), "0");
});

test("loading skeleton announces busy polite status and escapes the label", () => {
  const html = deskLoadingHtml(XSS);
  assert.match(html, /aria-busy="true"/);
  assert.match(html, /aria-live="polite"/);
  assert.match(html, /data-research-desk-loading/);
  assert.equal(html.includes("<img"), false);
  assert.match(html, /&lt;img/);
});

test("cache status reports last success, age, stale, refresh, and escaped failure", () => {
  const missing = cacheStatusHtml({});
  assert.match(missing, /Last successful data Unknown/);
  assert.match(missing, /cache age Unknown/);
  const stale = cacheStatusHtml({
    stale: true,
    cache: {
      stale: true,
      age_sec: 90,
      last_success_at: "2026-12-29T18:00:00Z",
      refresh_in_progress: true,
      last_error: XSS,
    },
  });
  assert.match(stale, /Last successful data 2026-12-29T18:00:00Z/);
  assert.match(stale, /cache age 90s/);
  assert.match(stale, /stale cache/);
  assert.match(stale, /refresh in progress/);
  assert.match(stale, /refresh failed/);
  assert.equal(stale.includes("<img"), false);
  assert.match(stale, /data-cache-stale="true"/);
});

test("brief, screener, map, following, and company renderers escape untrusted text", () => {
  const brief = briefHtml({
    headline: XSS,
    kpis: [{ label: XSS, value: null, unit: "pct", hint: XSS }],
    standouts: [{ etf: "XLK", name: XSS, return_pct: null, vs_spy: null }],
    for_you: [{ ticker: "AAA", headline: XSS, flags: [XSS] }],
    source_gaps: [{ id: "gap", label: XSS, reason: XSS }],
  });
  assert.equal(brief.includes("<img"), false);
  assert.match(brief, /&lt;img/);
  assert.match(brief, /—/);

  const screener = screenerHtml({
    screens: [{ title: XSS, sentence: XSS, available: false, count: 4, reason: XSS, tickers: [] }],
  });
  assert.equal(screener.includes("<img"), false);
  assert.match(screener, /—/);
  assert.doesNotMatch(screener, />4</);

  const map = mapHtml({
    headline: XSS,
    rows: [{ etf: "XLK", name: XSS, vs_spy: 1.25, stage2_names: ["AAPL"] }],
    themes: [{ name: XSS, stage2: null, status: XSS, leaders: [] }],
  });
  assert.equal(map.includes("<img"), false);
  assert.match(map, /\+1\.25 pp/);

  const following = followingHtml({
    rows: [{ ticker: "JAKK", last_close: null, ret_1s: null, roles: [XSS] }],
  });
  assert.equal(following.includes("<img"), false);
  assert.match(following, /—/);

  const company = companyHtml({
    ticker: "AAA",
    found: true,
    identity: { name: XSS, sector: XSS },
    last_close: null,
    returns: {},
    scan: {},
    filing: { events: [{ event_date: null, source: XSS, summary: XSS, excerpt: XSS }] },
    source_gaps: [{ id: "x", label: XSS, reason: XSS }],
  });
  assert.equal(company.includes("<img"), false);
  assert.match(company, /Unknown date/);
  assert.match(company, /Stored excerpt/);
});

test("earnings html keeps a missing estimate/actual pair Unavailable", () => {
  const html = earningsHtml({
    rows: [{ ticker: "PLAB", earnings_date: "2026-12-09", reported: true, reaction_1s: null, estimate: null, actual: 1.2 }],
  });
  assert.match(html, /Unavailable/);
  assert.match(html, /—/);
});

test("financing html omits raw filing dumps and keeps missing amounts blank", () => {
  const html = financingHtml({
    rows: [
      {
        ticker: "AAPL",
        event_date: "2026-01-02",
        summary: "dilution or offering",
        evidence: "UNITED STATES SECURITIES AND EXCHANGE COMMISSION FORM 8-K",
        amount_usd: null,
        reaction_5s: null,
      },
    ],
  });
  assert.doesNotMatch(html, /SECURITIES AND EXCHANGE COMMISSION/);
  assert.match(html, /—/);
  assert.match(html, /Unavailable/);
});

test("edge html keeps a missing dossier unlabeled and does not invent a winner", () => {
  const html = edgeHtml({
    status: "missing",
    verdict: null,
    strongest_candidate: null,
    promotion: false,
    coverage: null,
    blockers: [],
    invalidation: [],
  });
  assert.match(html, /dossier is not stored yet/);
  assert.match(html, /Strongest candidate: <strong>none<\/strong>/);
  assert.match(html, /Coverage: tickers requested —, loaded —, panel rows —, weeks —/);
  assert.match(html, /Promotion<\/span><strong>—<\/strong>|Promotion<\/span><strong>false<\/strong>/);
});

test("prospective html keeps missing ledger counts Unknown and stored zeros as zero", () => {
  const missing = prospectiveHtml({
    status: "missing",
    ledger_available: false,
    enrollment: { eligible_events: 0, consensus_snapshots: 0 },
    plugin_live: "regime_v2_only",
  });
  assert.match(missing, /Verified eligible events<\/span><strong>Unknown/);
  assert.match(missing, /Consensus snapshots<\/span><strong>Unknown/);
  assert.match(missing, /Evidence ledger unavailable/);
  assert.match(missing, /Plugin LIVE<\/span><strong>regime_v2_only/);
  assert.match(missing, /Research only\. Promotion blocked\./);
  assert.match(missing, /Primary endpoint is not shown/);
  assert.match(missing, /Confidence is not scored/);

  const zeros = prospectiveHtml({
    status: "loaded",
    ledger_available: true,
    capture_authorized: true,
    capture_status: "capturing",
    plugin_live: "regime_v2_only",
    genuine_surprise_status: "UNMEASURED",
    enrollment: {
      consensus_snapshots: 56,
      receipt_verified_snapshots: 0,
      provisional_snapshots: 56,
      event_observations: 0,
      candidate_events: 0,
      eligible_events: 0,
      eligibility_unverified_events: 0,
      unmeasured_events: 0,
      pending_outcomes: 0,
      completed_evidence: 0,
    },
    provenance: {
      source: "research/out/prospective",
      last_capture_at: "2026-12-29T21:10:26Z",
      ledger_updated_at: "2026-12-29T21:10:27Z",
    },
  });
  assert.match(zeros, /Verified receipts<\/span><strong>0<\/strong>/);
  assert.match(zeros, /Provisional snapshots<\/span><strong>56<\/strong>/);
  assert.match(zeros, /Unique event candidates<\/span><strong>0<\/strong>/);
  assert.match(zeros, /No real event candidates recorded/);
  assert.match(zeros, /not proof a collector is running/);
  assert.match(zeros, /Last capture 2026-12-29T21:10:26Z/);
  assert.match(zeros, /Ledger updated 2026-12-29T21:10:27Z/);
  assert.match(zeros, /Readiness audit Unknown/);
  assert.match(zeros, /UNMEASURED/);
});

test("prospective html treats malformed counts as Unknown and escapes field reasons", () => {
  const html = prospectiveHtml({
    enrollment: {
      consensus_snapshots: true,
      receipt_verified_snapshots: -1,
      candidate_events: 1.5,
      eligible_events: "0",
    },
    required_fields: { clock: { status: XSS, reason: XSS } },
    missing_fields: { release_clock: true },
    provenance: { last_capture_at: XSS },
  });
  assert.match(html, /Consensus snapshots<\/span><strong>Unknown/);
  assert.match(html, /Verified receipts<\/span><strong>Unknown/);
  assert.match(html, /Unique event candidates<\/span><strong>Unknown/);
  assert.match(html, /Verified eligible events<\/span><strong>Unknown/);
  assert.match(html, /release_clock<\/strong> <span class="muted">Unknown/);
  assert.equal(html.includes("<img"), false);
  assert.match(html, /&lt;img/);
});

test("independent evidence sources survive a partial failure and escape retry errors", () => {
  const failed = { ok: false, user_message: XSS };
  const prospective = { ok: true, data: { headline: "Stored prospective evidence loaded.", enrollment: {} } };
  const edge = { ok: true, data: { status: "missing", verdict: null, promotion: false } };
  const first = edgeDeskResult(failed, prospective);
  assert.equal(first.state, "success");
  assert.match(first.html, /Stored prospective evidence loaded/);
  assert.match(first.html, /Historical edge dossier unavailable/);
  assert.match(first.html, /Retry evidence sources/);
  assert.equal(first.html.includes("<img"), false);

  const second = edgeDeskResult(edge, failed);
  assert.equal(second.state, "success");
  assert.match(second.html, /Prospective evidence unavailable/);
  assert.match(second.html, /dossier is not stored yet/);

  const bothFailed = edgeDeskResult(failed, failed);
  assert.equal(bothFailed.state, "error");
  assert.match(bothFailed.html, /Retry evidence sources/);
  assert.equal(bothFailed.html.includes("<img"), false);

  const bothOk = edgeDeskResult(edge, prospective);
  assert.equal(bothOk.state, "success");
  assert.doesNotMatch(bothOk.html, /Retry evidence sources/);
});

test("edge panel drops late refreshes and loads both stored evidence routes", () => {
  assert.match(DESK_PANEL_SRC, /let _edgeDeskGen = 0/);
  assert.match(DESK_PANEL_SRC, /const gen = \+\+_edgeDeskGen/);
  assert.match(DESK_PANEL_SRC, /if \(gen !== _edgeDeskGen\) return null/);
  assert.match(DESK_PANEL_SRC, /\/api\/research-desk\/edge/);
  assert.match(DESK_PANEL_SRC, /\/api\/research-desk\/prospective-evidence/);
  assert.match(DESK_PANEL_SRC, /Promise\.allSettled/);
  assert.match(DESK_PANEL_SRC, /timeoutMs: 60000/);
  assert.match(DESK_PANEL_SRC, /data-research-desk-retry/);
  assert.match(DESK_PANEL_SRC, /Refreshing historical and prospective evidence/);
});

test("company chart remounts only for the current generation", () => {
  assert.match(DESK_PANEL_SRC, /\+\+_companyChartGen/);
  assert.match(DESK_PANEL_SRC, /isCurrentCompanyChartGen\(gen\)/);
});

test("research desk loading path shows elapsed wait copy after eight seconds", () => {
  assert.match(DESK_PANEL_SRC, /Still loading measured rows \(\$\{elapsed\}s\)/);
  assert.match(DESK_PANEL_SRC, /timeoutMs: 60000/);
  assert.match(DESK_PANEL_SRC, /data-research-desk-retry/);
});

test("Edge aliases, tab, and idle copy stay wired to historical and prospective evidence", () => {
  assert.equal(SECTION_ALIASES.edge, "researchEdgeSection");
  assert.equal(SECTION_ALIASES["research-edge"], "researchEdgeSection");
  assert.match(ROUTER_SRC, /edge: "researchEdgeSection"/);
  assert.match(INDEX_SRC, /data-research-tab-btn="edge"/);
  assert.match(INDEX_SRC, /id="researchEdgeSection"[^>]*aria-label="Historical discovery dossier and prospective evidence"/);
  assert.match(INDEX_SRC, /id="researchEdgeBody"/);
  assert.match(INDEX_SRC, /Open Edge to read the historical discovery dossier and prospective evidence/);
  assert.match(INDEX_SRC, /for="researchDeskSearchInput"/);
  assert.match(INDEX_SRC, /id="researchDeskSearch"[^>]*role="search"/);
  assert.match(INDEX_SRC, /id="researchBriefSection"[^>]*aria-label="Daily brief"/);
  assert.match(INDEX_SRC, /id="researchMapSection"[^>]*aria-label="Measured market map"/);
});

test("editorial CSS keeps desk KPI, CIO grid, table wrap, focus, and 860px rail rules", () => {
  assert.match(CSS_SRC, /html body\[data-theme="editorial"\] \.research-desk-kpis \{[\s\S]*?grid-template-columns: repeat\(4, minmax\(0, 1fr\)\)/);
  assert.match(CSS_SRC, /@media \(max-width: 860px\) \{[\s\S]*?\.research-desk-kpis \{[\s\S]*?grid-template-columns: repeat\(2, minmax\(0, 1fr\)\)/);
  assert.match(CSS_SRC, /html body\[data-theme="editorial"\] \.cio-briefing-list \{[\s\S]*?grid-template-columns: repeat\(auto-fit, minmax\(16rem, 1fr\)\)/);
  assert.match(CSS_SRC, /html body\[data-theme="editorial"\] \.research-desk-table-wrap \{[\s\S]*?overflow-x: auto/);
  assert.match(CSS_SRC, /body\[data-theme="editorial"\] :focus-visible \{[\s\S]*?outline: 2px solid/);
  assert.match(CSS_SRC, /@media \(max-width: 860px\) \{[\s\S]*?\.research-desk-rail \{[\s\S]*?flex-wrap: wrap/);
  assert.match(CSS_SRC, /html body\[data-theme="editorial"\] \.research-desk-map-row \{[\s\S]*?grid-template-columns: minmax\(8rem, 1.2fr\) minmax\(6rem, 2fr\) 5rem minmax\(8rem, 1.4fr\)/);
});
