/**
 * Wave-5 offline synthetic viewport QA.
 * Uses current pure renderer output and scoped project CSS.
 * No live dashboard, no 8182 reload, no separate server, no external fonts/images.
 * Screenshots, when taken, are labeled SYNTHETIC / NOT DEPLOYED.
 */

import test from "node:test";
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { createServer } from "node:net";
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { pathToFileURL } from "node:url";

import {
  buildCioBriefing,
  cioBriefingHtml,
  summarizeCioProspectiveReadiness,
} from "../../webapp/static/modules/cioBriefing.js";
import { decisionInboxHtml } from "../../webapp/static/modules/decisionInbox.js";
import { briefHtml, companyHtml, edgeDeskResult, earningsHtml, financingHtml, guideHtml, mapHtml, screenerHtml, sectorsHtml } from "../../webapp/static/modules/researchDesk.js";

const STATIC_DIR = new URL("../../webapp/static/", import.meta.url);
const CSS_FILES = [
  "styles.css",
  "overhaul.css",
  "readability.css",
  "government-news.css",
  "job-heartbeat.css",
  "os.css",
];
const INDEX_SRC = readFileSync(new URL("index.html", STATIC_DIR), "utf8");
const BANNER = "SYNTHETIC FIXTURE — NOT DEPLOYED — offline visual QA only. No live account, no 8182 process, no broker data.";
const THEMES = ["dark", "light"];
const VIEWPORTS = [
  { name: "390", width: 390, height: 844, mobile: true },
  { name: "768", width: 768, height: 900, mobile: false }, { name: "1024", width: 1024, height: 900, mobile: false }, { name: "1440", width: 1440, height: 900, mobile: false }, { name: "1910", width: 1910, height: 850, mobile: false },
];
const BROWSER_CANDIDATES = [
  process.env.CIO_WAVE5_BROWSER,
  "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe",
  "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe",
  join(process.env.LOCALAPPDATA || "", "ms-playwright", "chromium_headless_shell-1260", "chrome-headless-shell-win64", "chrome-headless-shell.exe"),
].filter(Boolean);

function readCssBundle() {
  return CSS_FILES.map((name) => {
    const css = readFileSync(new URL(name, STATIC_DIR), "utf8");
    assert.doesNotMatch(css, /@import\s+url\(["']?https?:/i, `${name} must not import remote CSS`);
    assert.doesNotMatch(css, /url\(["']?https?:/i, `${name} must not request remote assets`);
    return `/* ${name} */\n${css}`;
  }).join("\n");
}

function evidencedProspective() {
  return {
    status: "loaded",
    ledger_available: true,
    capture_authorized: true,
    capture_status: "capturing",
    capture_report_available: true,
    genuine_surprise_status: "UNMEASURED",
    plugin_live: "regime_v2_only",
    parent_locked_at: "2026-12-29T19:12:00Z",
    headline: "SYNTHETIC stored enrollment counts. Not a live ledger read.",
    holdout_note: "UNMEASURED is not a pass.",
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
      audit_at: "2026-12-29T19:34:06Z",
    },
    readiness: {
      status: "UNMEASURED",
      ledger_state: "provisional",
      as_of: "2026-12-29T21:10:27Z",
      parent_locked_at: "2026-12-29T19:12:00Z",
      maturity_deferred: true,
      maturity_deferred_reasons: ["complete_observed_session_peer_inputs_missing"],
      missing: ["identity", "eps_basis"],
      counts: {
        consensus_snapshots: 56,
        real_events: 0,
        fixture_events: 0,
        issuer_receipts_fixture_verified: null,
        issuer_receipts_genuine_verified: null,
        measurable_events: null,
        matured_events: null,
      },
      events: [],
      receipts: [],
      locks: { ok: true },
      promotion: false,
    },
    promotion: false,
    primary_endpoint: null,
    confidence_score: null,
  };
}

function unknownProspective() {
  return {
    status: "loaded",
    ledger_available: true,
    capture_authorized: null,
    capture_status: null,
    genuine_surprise_status: "UNMEASURED",
    plugin_live: "regime_v2_only",
    headline: "SYNTHETIC missing and malformed counts stay Unknown.",
    enrollment: {
      consensus_snapshots: true,
      receipt_verified_snapshots: "0",
      provisional_snapshots: null,
      candidate_events: -1,
      eligible_events: 1.5,
    },
    provenance: {
      source: "research/out/prospective",
      last_capture_at: null,
      ledger_updated_at: "not-a-clock",
      audit_at: "",
    },
    readiness: {
      status: "UNMEASURED",
      ledger_state: "provisional",
      as_of: "2026-12-29",
      counts: {
        real_events: true,
        issuer_receipts_genuine_verified: "0",
        measurable_events: "",
        matured_events: null,
      },
    },
    promotion: false,
  };
}

function historicalDossier() {
  return {
    status: "loaded",
    verdict: "no_survivor",
    promotion: false,
    headline: "SYNTHETIC historical dossier. Examined evidence is not a holdout.",
    holdout_note: "2020-2026 is examined evidence. It is not a holdout.",
    universe_classification: "partial_pit_spell_filtered",
    study_id: "synthetic-wave5",
    cycle: 4,
    generated_at: "2026-12-29T19:34:06Z",
    sample_scope: "full_universe",
    coverage: { tickers_requested: 2744, tickers_loaded: 0, panel_rows: 0, weeks: 0 },
    hypothesis_rows: [
      {
        id: "E1_early_entry_synthetic_long_identifier",
        family: "event",
        development_n: 0,
        development_mean_excess_spy: null,
        development_ci95_lo: null,
        examined_n: 0,
        examined_mean_excess_spy: null,
      },
    ],
    limitations: ["SYNTHETIC fixture. Stored zeros are enrollment counts, not performance."],
  };
}

function cioKnownZero() {
  const brief = buildCioBriefing({
    scan: {
      last_scan: { at: "2026-12-29T14:47:00Z", signals_found: 0, ticker: "AAA" },
      provenance: { as_of: "2026-12-29T14:47:00Z", stale_after_sec: 3600 },
    },
    portfolio: {
      positions_count: 0,
      total_market_value: 0,
      provenance: { as_of: "2026-12-29T17:00:00Z", fetched_at: "2026-12-29T17:00:00Z" },
    },
    pending: [],
    health: { quote_ok: true, quote_health: { as_of: "2026-12-29T20:00:00Z" } },
  });
  const readiness = summarizeCioProspectiveReadiness(evidencedProspective(), { ok: true });
  return cioBriefingHtml(brief, { readiness });
}

function cioUnknownMissingClock() {
  const brief = buildCioBriefing({
    scan: { last_scan: { signals_found: null, signals_count: "" } },
    portfolio: { positions_count: 2, total_market_value: null },
    pending: { bad: true },
    health: { quote_ok: true, quote_health: {} },
  });
  const readiness = summarizeCioProspectiveReadiness(unknownProspective(), { ok: true });
  return cioBriefingHtml(brief, { readiness });
}

function cioPartial() {
  const brief = buildCioBriefing({
    feeds: { scan: { ok: false }, portfolio: { ok: true }, pending: { ok: false }, health: { ok: true } },
    scan: { last_scan: { at: "2026-12-29T14:47:00Z", signals_found: 3 } },
    portfolio: {
      positions_count: 2,
      total_market_value: 1250.5,
      provenance: { as_of: "2026-12-29T17:00:00Z" },
    },
    pending: [],
    health: { quote_ok: true, quote_health: { as_of: "2026-12-29T20:00:00Z" } },
  });
  return cioBriefingHtml(brief, { state: "partial", retry: true });
}

function inboxKnownZero() {
  return decisionInboxHtml({
    headline: "SYNTHETIC empty inbox. Stored zeros are counts, not a trade book.",
    scan_at: "2026-12-29T14:47:00Z",
    item_count: 0,
    items_shown: 0,
    items_capped: false,
    review_due_count: 0,
    review_due_count_shown: 0,
    items: [],
    evidence_assessment: { as_of: "2026-12-29T21:00:00Z", as_of_valid: true },
    provenance: { as_of: "2026-12-29T21:00:00Z" },
    limitations: ["Human records only. Nothing here places or prepares an order."],
  });
}

function inboxUnknownMissingClock() {
  return decisionInboxHtml({
    headline: "SYNTHETIC missing clocks and malformed counts stay Unknown.",
    scan_at: "2026-12-29",
    item_count: true,
    items_shown: "1",
    items_capped: null,
    review_due_count: -1,
    review_due_count_shown: 1.5,
    items: [
      {
        id: "candidate-ZZZZ",
        ticker: "ZZZZ",
        kind: "candidate",
        market_change: "Unknown",
        thesis: "Last-scan candidate. Rank is not a trade instruction.",
        evidence: "Filing availability is Unknown.",
        risk_challenge: "Health probe unknown.",
        company_href: "/?screen=research&section=company&ticker=ZZZZ",
        pending_href: "/?screen=operations&section=pending",
        scan_at: "2026-12-29",
        event_date: "2026-12-29",
        filing_available_at: "2026-12-29T21:00:00",
        review_due: null,
        last_decision: null,
      },
    ],
    evidence_assessment: { as_of: "2026-12-29", as_of_valid: false },
    provenance: { as_of: "naive" },
  });
}

function inboxEvidenced() {
  return decisionInboxHtml({
    headline: "SYNTHETIC evidenced inbox counts.",
    scan_at: "2026-12-29T14:47:00Z",
    item_count: 2,
    items_shown: 1,
    items_capped: true,
    review_due_count: 1,
    review_due_count_shown: 1,
    items: [
      {
        id: "candidate-UFPT",
        ticker: "UFPT",
        kind: "candidate",
        market_change: "Technology vs SPY 1.5",
        thesis: "Last-scan candidate. Rank is not a trade instruction.",
        evidence: "Stored signal score 81. Filing availability is Unknown.",
        risk_challenge: "Health probe connected.",
        company_href: "/?screen=research&section=company&ticker=UFPT",
        pending_href: "/?screen=operations&section=pending",
        scan_at: "2026-12-29T14:47:00Z",
        event_date: "2026-12-28",
        filing_available_at: "2026-12-28T21:05:00Z",
        review_due: true,
        last_decision: null,
        evidence_readiness: {
          status: "unknown",
          thesis_status: "unknown",
          missing_fields: ["source_identity", "falsifier"],
          catalyst: null,
          conviction: null,
          trade_instruction: null,
        },
      },
    ],
    evidence_assessment: { as_of: "2026-12-29T21:00:00Z", as_of_valid: true },
    limitations: ["Canned theses are not CIO-ready claims."],
  });
}

function guideFixture() {
  return guideHtml({
    steps: [
      { id: "brief", title: "Brief", body: "Read what changed on the desk." },
      { id: "map", title: "Map", body: "Open a sector versus SPY." },
      {
        id: "edge",
        title: "Edge",
        body: "Historical no_survivor is examined evidence. Prospective UNMEASURED is not a pass. Stored zeros print 0. Missing counts stay Unknown.",
        href: "/?screen=research&section=edge",
      },
      { id: "inbox", title: "Inbox", body: "Record a human view. Rank is not a trade instruction." },
    ],
  });
}

function chromeShell({ screenClass, selectedTab, bodyHtml, research, theme = "light" }) {
  const tabs = [
    ["operations", "Today"],
    ["research", "Research"],
    ["intel", "Intel"],
    ["diagnostics", "System"],
    ["backtest", "Backtest"],
  ]
    .map(
      ([mode, label]) =>
        `<button type="button" class="screen-switch-btn" data-screen-mode="${mode}" role="tab" aria-selected="${
          mode === selectedTab ? "true" : "false"
        }"><span class="tab-label">${label}</span></button>`,
    )
    .join("");
  const dock = ["operations", "research", "intel", "diagnostics", "backtest"]
    .map((mode, idx) => {
      const labels = ["Today", "Research", "Intel", "System", "Backtest"];
      const current = mode === selectedTab ? ' aria-current="page"' : "";
      return `<button type="button" class="mobile-dock-tab" data-mobile-screen="${mode}"${current}>${labels[idx]}</button>`;
    })
    .join("");
  // Reuse the actual normal-flow search form and the full Research navigation,
  // not a tiny mock rail that can miss desktop or narrow-screen overlaps.
  const searchMarkup = research ? INDEX_SRC.match(/<form id="researchDeskSearch"[\s\S]*?<\/form>/)?.[0] || "" : "";
  const researchChrome = research
    ? (INDEX_SRC.match(/<div class="research-chrome-row research-surface research-desk-shell">[\s\S]*?<\/nav>/)?.[0] || "") + "</div>"
    : "";
  return `<!doctype html>
<html lang="en" data-color-theme="${theme}">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>${BANNER}</title>
  <style>
    ${readCssBundle()}
    .wave5-banner { position: sticky; top: 0; z-index: 80; margin: 0; padding: 8px 12px; background: #14352c !important; color: #f4f6f5 !important; font: 600 13px/1.35 system-ui, sans-serif !important; }
    .wave5-card { margin: 0 0 1rem; }
  </style>
</head>
<body data-theme="editorial" data-density="comfortable" data-color-theme="${theme}" class="${screenClass}">
  <div class="wave5-banner" role="note">${BANNER}</div>
  <header class="app-topbar" role="banner">
    <a href="#mainContent" class="app-topbar-brand" aria-label="Old Logan Capital home">
      <span class="brand-mark" aria-hidden="true">O</span>
      <span class="brand-text">Old Logan Capital</span>
    </a>
    <button type="button" id="workspaceMenuBtn" class="workspace-menu-btn" aria-expanded="false" aria-controls="workspaceTabs">
      <span class="tab-label">${selectedTab === "research" ? "Research" : "Today"}</span>
    </button>
    <nav id="workspaceTabs" class="app-topbar-tabs" role="tablist" aria-label="Workspace areas">${tabs}</nav>
  </header>
  <main id="mainContent" class="container">
    ${searchMarkup}
    ${researchChrome}
    ${bodyHtml}
  </main>
  <nav class="mobile-primary-dock" aria-label="Workspace areas">${dock}</nav>
</body>
</html>`;
}

function todayFixtureHtml(theme = "light") {
  return chromeShell({
    screenClass: "ui-screen-operations",
    selectedTab: "operations", theme,
    research: false,
    bodyHtml: `
      <section id="cioBriefingSection" class="card cio-briefing operations-surface wave5-card" aria-label="CIO briefing known zero">${cioKnownZero()}</section>
      <section id="cioUnknown" class="card cio-briefing operations-surface wave5-card" aria-label="CIO briefing unknown and missing clock">${cioUnknownMissingClock()}</section>
      <section id="cioPartial" class="card cio-briefing operations-surface wave5-card" aria-label="CIO briefing partial" data-state="partial">${cioPartial()}</section>
      <section id="inboxEvidenced" class="card decision-inbox operations-surface wave5-card" aria-label="Decision inbox evidenced">${inboxEvidenced()}</section>
      <section id="inboxUnknown" class="card decision-inbox operations-surface wave5-card" aria-label="Decision inbox unknown and missing clock">${inboxUnknownMissingClock()}</section>
      <section id="inboxZero" class="card decision-inbox operations-surface wave5-card" aria-label="Decision inbox known zero">${inboxKnownZero()}</section>
    `,
  });
}

function visualResearchPanels() {
  // Deliberately artificial observations, not live prices/holdings or alpha evidence.
  const source_gaps = [{ id: "fixture", label: "SYNTHETIC source gap", reason: "Illustrative test data. No provider receipt." }];
  const rows = [
    { etf: "XLK", name: "Technology", return_pct: 2, vs_spy: 1.5, name_count: 2, leaders: ["AAA"], laggards: ["BBB"], stage2_names: ["AAA"] },
    { etf: "XLI", name: "Industrials and capital equipment", return_pct: -3, vs_spy: -3.5, name_count: 0, leaders: [], laggards: [], stage2_count: 0 },
    { etf: "XLF", name: "Financials", return_pct: 0.5, vs_spy: 0, stage2_count: null },
    { etf: "XLY", name: "Consumer cyclicals", return_pct: null, vs_spy: null },
  ];
  const kpis = [
    { label: "Illustrative return", value: 0, unit: "pct", hint: "Known zero" },
    { label: "Count measured", value: 2, unit: "count", hint: "Synthetic fixture" },
    { label: "Evidence pending", value: null, unit: "count", hint: "Missing stays missing" },
    { label: "Stored observations", value: 56, unit: "count", hint: "Not a live count" },
  ];
  const filing = {
    event_date: "2026-12-22", source: "SYNTHETIC filing observation", accession: "fixture-example",
    summary: "Illustrative: cash flow and capital spending changed during the reporting period. This is not an issuer filing or an AI finding.",
    excerpt: "Synthetic source excerpt. No claim about a real company."
  };
  const panelDefs = [
    ["Brief", briefHtml({ headline: "SYNTHETIC sector movement", standouts: rows, kpis, for_you: [{ticker:"AAA", flags:["holding"], headline:"SYNTHETIC stored observation; long headline designed to wrap at a natural word boundary.", source:"fixture", as_of:"2026-12-29", ret_1s:0, ret_5s:null}], source_gaps })],
    ["Company", companyHtml({ ticker: "AAA", found: true, identity: {name:"SYNTHETIC Example Industrial Company", sector:"Industrials", industry:"Capital goods", exchange:"Fixture"}, last_close: 123.45, returns: {ret_1s:0,ret_5s:-2,ret_20s:null}, valuation:{pe:23.5}, filing:{events:[filing],next_earnings_date:"2027-01-20",next_earnings_estimated:true}, scan:{present:false}, related:["BBB","CCC"], financials:{fields:[{id:"revenue",label:"Revenue"}],rows:[{period:"2026-09-30",revenue:10}]}, source_gaps })],
    ["Map", mapHtml({rows,themes:[{name:"SYNTHETIC theme",stage2:true,stage2_count:2,leaders:["AAA","BBB"]}],source_gaps})],
    ["Sectors", sectorsHtml({rows,spy_return:0.5,selected:{etf:"XLK",names:[{ticker:"AAA",ret_1s:0,ret_5s:null,ret_20s:2.1,above_50d:true}]},source_gaps})],
    ["Earnings", earningsHtml({kpis,rows:[{ticker:"AAA",earnings_date:"2026-12-22",reported:true,reaction_1s:0,estimate:1.1,actual:1.2},{ticker:"BBB",earnings_date:"2027-01-20",estimated:true,reported:false,reaction_1s:null}],upcoming:[{ticker:"BBB",earnings_date:"2027-01-20",estimated:true,source:"fixture"}],source_gaps})],
    ["Financing", financingHtml({rows:[{...filing,ticker:"AAA",amount_usd:1000000,offer_price:null,discount:null,reaction_5s:-2}],source_gaps})],
    ["Screener", screenerHtml({
      headline: "SYNTHETIC research screener fixture",
      as_of: "2026-12-29T21:00:00Z",
      universe_count: 3,
      source_counts: { last_scan: 3, daily_bars: 2, sharadar: 2, filing_intel: 1 },
      rows: [
        {ticker:"AAA", stage2:true, pead_shadow:false, filing_ready:null, ret_5:0, ret_20:10, roe:0.2, netmargin:0.1, currentratio:1.5},
        {ticker:"BBB", stage2:false, pead_shadow:true, filing_ready:true, ret_5:-3, ret_20:-1, roe:0.06, netmargin:0.01, currentratio:0.9},
        {ticker:"CCC", stage2:null, pead_shadow:null, filing_ready:null, ret_5:null, ret_20:null, roe:null, netmargin:null, currentratio:null},
      ],
      screens: Array.from({length:12}, (_, i) => ({
        id:"fixture-" + i, title: i===11 ? "SYNTHETIC unavailable evidence" : "SYNTHETIC preset " + (i+1),
        sentence: i===6 ? "A longer illustrative research rule about measured company quality and relative strength; words must wrap naturally." : "Illustrative stored observations, not a live signal.",
        available: i!==11, count: i===11 ? null : i===10 ? 0 : 2, source:"fixture",
        reason: i===11 ? "Missing source" : "", tickers: i>=10 ? [] : ["AAA","BBB"]
      })),
      source_gaps,
    }, {conditions:[{field:"ret_20",op:"gte",value:10},{field:"stage2",op:"yes",value:null}],activePreset:""})],
  ];
  const defaultScreener = screenerHtml({
    rows: [{ticker:"AAA",stage2:true,ret_20:0,roe:0.2},{ticker:"BBB",stage2:null,ret_20:null,roe:null}],
    universe_count:2, source_counts:{last_scan:1,daily_bars:1,sharadar:1},
    as_of:"2026-12-29T21:00:00Z", source_gaps,
  });
  return panelDefs.map(([name, html]) => '<section id="researchVisual' + name + '" class="card research-surface research-desk-panel wave5-card" aria-label="SYNTHETIC ' + name + '"><div id="researchVisual' + name + 'Body">' + html + '</div></section>').join("") +
    '<section id="screenerDefaultFixture" class="card research-surface research-desk-panel wave5-card" aria-label="SYNTHETIC default screener"><div id="screenerDefaultFixtureBody">' + defaultScreener + '</div></section>';
}

function researchFixtureHtml(theme = "light") {
  const evidenced = edgeDeskResult(
    { ok: true, data: historicalDossier() },
    { ok: true, data: evidencedProspective() },
  );
  const unknown = edgeDeskResult(
    { ok: true, data: { status: "missing" } },
    { ok: true, data: unknownProspective() },
  );
  const partial = edgeDeskResult(
    { ok: false, error: "SYNTHETIC historical dossier unavailable" },
    { ok: true, data: evidencedProspective() },
  );
  return chromeShell({
    screenClass: "ui-screen-research",
    selectedTab: "research", theme,
    research: true,
    bodyHtml: `
      <section id="researchEdgeKnown" class="card research-surface research-desk-panel wave5-card" aria-label="Historical discovery dossier and prospective evidence">
        <h2 class="visually-hidden">Historical discovery dossier and prospective evidence</h2>
        <div id="researchEdgeBody" aria-live="polite">${evidenced.html}</div>
      </section>
      <section id="researchEdgeUnknown" class="card research-surface research-desk-panel wave5-card" aria-label="Edge unknown and missing clock">
        <div id="researchEdgeUnknownBody" aria-live="polite">${unknown.html}</div>
      </section>
      <section id="researchEdgePartial" class="card research-surface research-desk-panel wave5-card" aria-label="Edge partial source failure">
        <div id="researchEdgePartialBody" aria-live="polite">${partial.html}</div>
      </section>
      <section id="researchGuideSection" class="card research-surface research-desk-panel wave5-card" aria-label="Research guide">
        <p class="research-desk-kicker">Guide</p>
        <h2 class="research-desk-headline">See what changed, open a sector, screen names, then record a view.</h2>
        <div id="researchGuideBody" aria-live="polite">${guideFixture()}</div>
      </section>
      ${visualResearchPanels()}
    `,
  });
}

function findBrowser() {
  // The DevTools client needs the global WebSocket, which Node 20 does not have.
  if (typeof WebSocket === "undefined") return null;
  return BROWSER_CANDIDATES.find((path) => path && existsSync(path)) || null;
}

function freePort() {
  return new Promise((resolve, reject) => {
    const server = createServer();
    server.listen(0, "127.0.0.1", () => {
      const address = server.address();
      const port = typeof address === "object" && address ? address.port : 0;
      server.close((err) => (err ? reject(err) : resolve(port)));
    });
    server.on("error", reject);
  });
}

async function waitForJson(url, timeoutMs = 15000) {
  const start = Date.now();
  let last = null;
  while (Date.now() - start < timeoutMs) {
    try {
      const res = await fetch(url);
      if (res.ok) return await res.json();
      last = new Error(`HTTP ${res.status}`);
    } catch (err) {
      last = err;
    }
    await new Promise((r) => setTimeout(r, 100));
  }
  throw last || new Error(`Timed out waiting for ${url}`);
}

function connectCdp(wsUrl) {
  return new Promise((resolve, reject) => {
    const ws = new WebSocket(wsUrl);
    const pending = new Map();
    const listeners = new Map();
    let nextId = 0;
    ws.addEventListener("open", () => {
      resolve({
        send(method, params = {}) {
          const id = ++nextId;
          return new Promise((res, rej) => {
            pending.set(id, { res, rej });
            ws.send(JSON.stringify({ id, method, params }));
          });
        },
        on(method, fn) {
          listeners.set(method, fn);
        },
        close() {
          ws.close();
        },
      });
    });
    ws.addEventListener("error", () => reject(new Error("CDP websocket failed")));
    ws.addEventListener("message", (event) => {
      const msg = JSON.parse(String(event.data));
      if (msg.id && pending.has(msg.id)) {
        const { res, rej } = pending.get(msg.id);
        pending.delete(msg.id);
        if (msg.error) rej(new Error(JSON.stringify(msg.error)));
        else res(msg.result);
        return;
      }
      if (msg.method && listeners.has(msg.method)) listeners.get(msg.method)(msg.params || {});
    });
  });
}

const MEASURE_FN = `(() => {
  const parseColor = (value) => {
    const m = String(value || "").match(/rgba?\\((\\d+),\\s*(\\d+),\\s*(\\d+)(?:,\\s*([0-9.]+))?\\)/);
    if (!m) return null;
    return { rgb: [Number(m[1]), Number(m[2]), Number(m[3])], a: m[4] == null ? 1 : Number(m[4]) };
  };
  const luminance = ([r, g, b]) => {
    const f = (c) => {
      const x = c / 255;
      return x <= 0.03928 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4;
    };
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b);
  };
  const contrast = (a, b) => {
    const L1 = luminance(a);
    const L2 = luminance(b);
    const hi = Math.max(L1, L2);
    const lo = Math.min(L1, L2);
    return (hi + 0.05) / (lo + 0.05);
  };
  const effectiveBg = (el) => {
    let node = el;
    while (node) {
      const parsed = parseColor(getComputedStyle(node).backgroundColor);
      if (parsed && parsed.a >= 0.9) return parsed.rgb;
      node = node.parentElement;
    }
    return [233, 235, 239];
  };
  const visible = (el) => {
    if (!el) return false;
    const style = getComputedStyle(el);
    const rect = el.getBoundingClientRect();
    return style.display !== "none" && style.visibility !== "hidden" && Number(style.opacity) !== 0 && rect.width > 1 && rect.height > 1;
  };
  const clipped = (el) => {
    let node = el.parentElement;
    while (node && node !== document.documentElement) {
      const ox = getComputedStyle(node).overflowX;
      if (ox === "auto" || ox === "scroll" || ox === "hidden" || ox === "clip") return true;
      node = node.parentElement;
    }
    return false;
  };
  const overflowing = [];
  for (const el of document.querySelectorAll("body *")) {
    if (!visible(el) || clipped(el)) continue;
    const rect = el.getBoundingClientRect();
    if (rect.right > window.innerWidth + 1 || rect.left < -1) {
      overflowing.push({
        tag: el.tagName.toLowerCase(),
        id: el.id || "",
        className: String(el.className || "").slice(0, 120),
        left: Math.round(rect.left),
        right: Math.round(rect.right),
        width: Math.round(rect.width),
        text: String(el.textContent || "").trim().slice(0, 80),
      });
    }
  }
  const samples = [
    ".wave5-banner",
    ".cio-briefing-eyebrow", ".cio-briefing-metric-label", ".cio-briefing-metric-value", ".cio-briefing-metric-context", ".research-desk-rail-label", ".research-desk-searchbar-label", ".cio-briefing-kicker",
    ".cio-briefing-headline",
    ".cio-briefing-item p",
    ".cio-briefing .muted",
    ".research-desk-kicker",
    ".research-desk-headline",
    ".research-desk-kpi strong",
    ".research-desk-kpi span", ".research-screener-header p", ".research-screener-current", ".research-screener-condition-pill", ".research-screener-preset > strong:first-child", ".research-screener-preset > span", ".research-screener-preset > strong.mono-nums",
    ".decision-inbox .muted",
    ".decision-inbox-detail p",
    ".research-tab-label",
    ".mobile-dock-tab",
    ".app-topbar-tabs .tab-label",
    ".research-desk-guide",
  ];
  const contrastRows = [];
  for (const sel of samples) {
    const el = document.querySelector(sel);
    if (!el || !visible(el)) continue;
    const fg = parseColor(getComputedStyle(el).color);
    if (!fg) continue;
    const bg = effectiveBg(el);
    const ratio = contrast(fg.rgb, bg);
    const fontSize = parseFloat(getComputedStyle(el).fontSize) || 16;
    const weight = Number(getComputedStyle(el).fontWeight) || 400;
    const large = fontSize >= 24 || (fontSize >= 18.66 && weight >= 700);
    contrastRows.push({
      selector: sel,
      ratio: Math.round(ratio * 100) / 100,
      required: large ? 3 : 4.5,
      pass: ratio + 0.01 >= (large ? 3 : 4.5),
      color: getComputedStyle(el).color,
      background: "rgb(" + bg.join(", ") + ")",
      fontSize,
    });
  }
  const nav = {
    topbarTabs: visible(document.querySelector("#workspaceTabs")),
    workspaceMenu: visible(document.querySelector("#workspaceMenuBtn")),
    mobileDock: visible(document.querySelector(".mobile-primary-dock")),
    researchEdgeTab: visible(document.querySelector('[data-research-tab-btn="edge"]')),
    researchGuideTab: visible(document.querySelector('[data-research-tab-btn="guide"]')),
    todayDock: visible(document.querySelector('[data-mobile-screen="operations"]')),
    researchDock: visible(document.querySelector('[data-mobile-screen="research"]')),
  };
  nav.anyWorkspaceNav = nav.topbarTabs || nav.workspaceMenu || nav.mobileDock;
  const rail = document.querySelector(".research-desk-rail");
  const edgeHeading = document.querySelector("#researchEdgeBody h3, #researchEdgeKnown h3, #researchEdgeKnown .research-desk-headline");
  let railOverlap = null;
  if (rail && edgeHeading && visible(rail) && visible(edgeHeading)) {
    const a = rail.getBoundingClientRect();
    const b = edgeHeading.getBoundingClientRect();
    const overlap = !(a.right <= b.left + 1 || a.left >= b.right - 1 || a.bottom <= b.top + 1 || a.top >= b.bottom - 1);
    railOverlap = {
      overlap,
      rail: { top: Math.round(a.top), bottom: Math.round(a.bottom), left: Math.round(a.left), right: Math.round(a.right), width: Math.round(a.width), height: Math.round(a.height) },
      heading: { top: Math.round(b.top), bottom: Math.round(b.bottom), left: Math.round(b.left), right: Math.round(b.right), width: Math.round(b.width), height: Math.round(b.height), text: String(edgeHeading.textContent || "").trim().slice(0, 80) },
    };
  }
  const machineStateWraps = [];
  for (const el of document.querySelectorAll(".research-desk-kpi strong, .cio-briefing-metric-value")) {
    const value = String(el.textContent || "").trim();
    if (!visible(el) || !/^(UNMEASURED|regime_v2_only)$/.test(value)) continue;
    const range = document.createRange();
    range.selectNodeContents(el);
    const lines = new Set(Array.from(range.getClientRects()).map((rect) => Math.round(rect.top)));
    machineStateWraps.push({ value, lines: lines.size, fontSize: getComputedStyle(el).fontSize });
  }
  const cardOverflow = Array.from(document.querySelectorAll(".cio-briefing-metric, .research-desk-kpi"))
    .filter((el) => visible(el) && el.scrollWidth > el.clientWidth + 1)
    .map((el) => ({ value: el.textContent.trim().slice(0, 80), scroll: el.scrollWidth, client: el.clientWidth }));
  const visualPanels = Array.from(document.querySelectorAll('[id^="researchVisual"][aria-label]'));
  const tableWraps = Array.from(document.querySelectorAll('.research-desk-table-wrap'));
  const panelIssues = visualPanels.flatMap((panel) => {
    const header = panel.querySelector(".research-desk-editorial, .research-screener-header");
    const bounds = panel.getBoundingClientRect();
    const h = header?.getBoundingClientRect();
    return h && h.left >= bounds.left - 1 && h.right <= bounds.right + 1 ? [] : [panel.id + ": editorial heading outside panel"];
  });
  const mapTracks = Array.from(document.querySelectorAll(".research-desk-map-track"));
  for (const track of mapTracks) {
    const bar = track.querySelector("[data-map-bar]");
    if (!bar) { panelIssues.push("map track missing bar"); continue; }
    const tr = track.getBoundingClientRect();
    const br = bar.getBoundingClientRect();
    const sign = bar.dataset.sign;
    const midpoint = tr.left + tr.width / 2;
    if (bar.dataset.mapBar === "unknown" && getComputedStyle(bar).display !== "none") panelIssues.push("unknown bar is painted");
    if (sign === "positive" && (Math.abs(br.left-midpoint) > 1 || br.right > tr.right+1)) panelIssues.push("positive bar geometry");
    if (sign === "negative" && (Math.abs(br.right-midpoint) > 1 || br.left < tr.left-1)) panelIssues.push("negative bar geometry");
    if (sign === "zero" && br.width > 1) panelIssues.push("zero bar nonzero width");
  }
  const screener = document.querySelector("#researchVisualScreener");
  const presetGrid = screener?.querySelector(".research-screener-grid, .research-desk-screens");
  const screenerMetrics = presetGrid ? (() => {
    const blocks = Array.from(presetGrid.children).filter(visible);
    const bounds = presetGrid.getBoundingClientRect();
    const presetIssues = blocks.flatMap((card, i) => {
      const cr = card.getBoundingClientRect();
      return card.scrollWidth <= card.clientWidth+1 && cr.left >= bounds.left-1 && cr.right <= bounds.right+1 ? [] : ["preset " + i + " exceeds grid"];
    });
    const builder = screener.querySelector(".research-screener-builder");
    const builderBounds = builder?.getBoundingClientRect();
    const controlIssues = builder ? Array.from(builder.querySelectorAll("button, input, select")).filter(visible).flatMap((control) => {
      const r = control.getBoundingClientRect();
      return r.left >= builderBounds.left-1 && r.right <= builderBounds.right+1 ? [] : ["builder control exceeds card: " + String(control.textContent || control.name).slice(0,60)];
    }) : [];
    return {
      columns: new Set(blocks.map((el)=>Math.round(el.getBoundingClientRect().left))).size,
      cards: blocks.length,
      gridWidth: Math.round(bounds.width),
      presetIssues,
      controlIssues,
      builderPresent: Boolean(builder),
      conditionPills: screener.querySelectorAll(".research-screener-condition-pill").length,
      controls: builder ? Array.from(builder.querySelectorAll("button, input, select")).filter(visible).length : 0,
    };
  })() : null;
  const defaultScreener = document.getElementById("screenerDefaultFixture");
  const defaultDisclosure = defaultScreener?.querySelector(".research-screener-add-menu");
  const defaultScreenerMetrics = defaultScreener ? {
    disclosure: Boolean(defaultDisclosure),
    open: defaultDisclosure?.open ?? null,
    summaryVisible: visible(defaultDisclosure?.querySelector("summary")),
    presets: defaultScreener.querySelectorAll(".research-screener-preset").length,
  } : null;
  return {
    defaultScreenerMetrics,
    screenerMetrics,
    visualPanels: visualPanels.map(x=>x.id),
    tableWraps: tableWraps.length,
    panelIssues,
    machineStateWraps,
    cardOverflow,
    innerWidth: window.innerWidth,
    innerHeight: window.innerHeight,
    scrollWidth: document.documentElement.scrollWidth,
    bodyScrollWidth: document.body.scrollWidth,
    pageOverflow: document.documentElement.scrollWidth > window.innerWidth + 1,
    overflowing: overflowing.slice(0, 25),
    nav,
    contrastRows,
    railOverlap,
    banner: (document.querySelector(".wave5-banner") || {}).textContent || "",
  };
})()`;

async function launchBrowser(browserPath, profileDir, port) {
  const args = [
    "--headless=new",
    "--disable-gpu",
    "--disable-extensions",
    "--disable-background-networking",
    "--disable-component-update",
    "--disable-sync",
    "--disable-default-apps",
    "--no-first-run",
    "--no-default-browser-check",
    "--metrics-recording-only",
    "--mute-audio",
    "--hide-scrollbars",
    "--offline",
    "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1",
    `--user-data-dir=${profileDir}`,
    `--remote-debugging-port=${port}`,
    "--remote-debugging-address=127.0.0.1",
    "about:blank",
  ];
  const child = spawn(browserPath, args, { stdio: ["ignore", "pipe", "pipe"], windowsHide: true });
  let stderr = "";
  child.stderr.on("data", (chunk) => {
    stderr += String(chunk);
  });
  const version = await waitForJson(`http://127.0.0.1:${port}/json/version`);
  return { child, version, stderr: () => stderr };
}

async function withPage(browserPath, workDir, fn) {
  const port = await freePort();
  const profileDir = join(workDir, `profile-${port}`);
  mkdirSync(profileDir, { recursive: true });
  const launched = await launchBrowser(browserPath, profileDir, port);
  try {
    const targets = await waitForJson(`http://127.0.0.1:${port}/json/list`);
    const pageTarget = targets.find((row) => row.type === "page" && row.webSocketDebuggerUrl) || targets[0];
    assert.ok(pageTarget?.webSocketDebuggerUrl, "headless page target missing");
    const cdp = await connectCdp(pageTarget.webSocketDebuggerUrl);
    try {
      await cdp.send("Network.enable");
      await cdp.send("Network.setBlockedURLs", { urls: ["http://*", "https://*", "ws://*", "wss://*"] });
      await cdp.send("Page.enable");
      return await fn(cdp);
    } finally {
      cdp.close();
    }
  } finally {
    launched.child.kill();
  }
}

async function measureFixture(cdp, fileUrl, viewport, screenshotPath) {
  await cdp.send("Emulation.setDeviceMetricsOverride", {
    width: viewport.width,
    height: viewport.height,
    deviceScaleFactor: 1,
    mobile: viewport.mobile,
  });
  const loaded = new Promise((resolve) => {
    const timer = setTimeout(resolve, 4000);
    cdp.on("Page.loadEventFired", () => {
      clearTimeout(timer);
      resolve();
    });
  });
  await cdp.send("Page.navigate", { url: fileUrl });
  await loaded;
  await new Promise((r) => setTimeout(r, 150));
  const evaluated = await cdp.send("Runtime.evaluate", {
    expression: MEASURE_FN,
    returnByValue: true,
  });
  const metrics = evaluated?.result?.value;
  assert.ok(metrics, "viewport measurement returned no value");
  const shot = await cdp.send("Page.captureScreenshot", {
    format: "png",
    captureBeyondViewport: false,
    fromSurface: true,
  });
  writeFileSync(screenshotPath, Buffer.from(shot.data, "base64"));
  if (metrics.nav.researchEdgeTab) {
    const anchor = await cdp.send("Runtime.evaluate", {
      expression: "(() => { const p = document.getElementById('researchEdgeKnown'), s = document.querySelector('#researchDeskSearch'); p.scrollIntoView({block:'start',behavior:'instant'}); return { searchPosition: getComputedStyle(s).position, panelTop: p.getBoundingClientRect().top, searchBottom: s.getBoundingClientRect().bottom, topbarBottom: document.querySelector('.app-topbar').getBoundingClientRect().bottom }; })()",
      returnByValue: true,
    });
    metrics.anchor = anchor?.result?.value;
    const anchorShot = await cdp.send("Page.captureScreenshot", { format: "png", captureBeyondViewport: false, fromSurface: true });
    writeFileSync(screenshotPath.replace(/\.png$/, "-anchor.png"), Buffer.from(anchorShot.data, "base64"));
    await cdp.send("Runtime.evaluate", { expression: "document.getElementById('researchVisualScreener').scrollIntoView({block:'start',behavior:'instant'})" });
    const screenShot = await cdp.send("Page.captureScreenshot", { format: "png", captureBeyondViewport: false, fromSurface: true });
    writeFileSync(screenshotPath.replace(/\.png$/, "-screener.png"), Buffer.from(screenShot.data,"base64"));
    await cdp.send("Runtime.evaluate", { expression: "document.getElementById('screenerDefaultFixture').scrollIntoView({block:'start',behavior:'instant'})" });
    const defaultShot = await cdp.send("Page.captureScreenshot", { format:"png", captureBeyondViewport:false, fromSurface:true });
    writeFileSync(screenshotPath.replace(/\.png$/, "-screener-default.png"),Buffer.from(defaultShot.data,"base64"));
    // The offline page has no dashboard scripts. Establish keyboard modality
    // with Tab, then focus a native builder button without clicking/committing.
    await cdp.send("Input.dispatchKeyEvent", { type: "keyDown", key: "Tab", code: "Tab", windowsVirtualKeyCode: 9 });
    await cdp.send("Input.dispatchKeyEvent", { type: "keyUp", key: "Tab", code: "Tab", windowsVirtualKeyCode: 9 });
    const focus = await cdp.send("Runtime.evaluate", {
      expression: "(() => { const e=document.querySelector('#researchVisualScreener .research-screener-builder button:not(:disabled)'); if(!e) return null; e.focus({preventScroll:true}); const s=getComputedStyle(e); return {active:document.activeElement===e, width:parseFloat(s.outlineWidth), style:s.outlineStyle, tabindex:e.tabIndex, height:Math.round(e.getBoundingClientRect().height)}; })()",
      returnByValue: true,
    });
    metrics.screenerFocus = focus?.result?.value;
  }
  return metrics;
}

test("synthetic renderer fixtures keep zero, Unknown, partial, missing clock, and evidenced counts", () => {
  const today = todayFixtureHtml();
  const research = researchFixtureHtml();
  for (const html of [today, research]) {
    const body = html.split("<body", 2)[1] || "";
    assert.match(html, /SYNTHETIC FIXTURE — NOT DEPLOYED/);
    assert.doesNotMatch(html, /fonts\.googleapis|unpkg\.com|https:\/\/127\.0\.0\.1:8182/);
    assert.doesNotMatch(body, /id="scanBtn"|Run Scan|Approve|Place order/);
  }
  assert.match(today, /Qualified names: 0/);
  assert.match(today, /Book value \$0/);
  assert.match(today, /Unknown/);
  assert.match(today, /Some briefing feeds failed/);
  assert.match(today, /Items: 0 total, 0 shown/);
  assert.match(today, /Items: Unknown total/);
  assert.match(today, /As-of Unknown/);
  assert.match(today, /Items: 2 total, 1 shown, capped yes/);
  assert.match(research, /Verified receipts<\/span><strong[^>]*>0</);
  assert.match(research, /Unknown/);
  assert.match(research, /Retry evidence sources/);
  assert.match(research, /Open Edge evidence/);
  assert.match(research, /UNMEASURED is not a pass/);
  assert.match(INDEX_SRC, /id="cioBriefingSection"/);
  assert.match(INDEX_SRC, /id="decisionInboxSection"/);
  assert.match(INDEX_SRC, /id="researchEdgeSection"/);
  assert.match(INDEX_SRC, /id="researchGuideSection"/);
  assert.match(INDEX_SRC, /class="mobile-primary-dock"/);
});

test("headless dark and light Today / Research fixtures at 390, 768, 1024, 1440 and 1910px", { timeout: 120000 }, async (t) => {
  const browserPath = findBrowser();
  if (!browserPath) {
    t.skip("No locally installed Chrome, Edge, or headless shell; pixel measurement not run");
    return;
  }
  const workDir = join(tmpdir(), `cio_wave5_visual_${Date.now()}_${Math.random().toString(16).slice(2)}`);
  mkdirSync(workDir, { recursive: true });
  const results = [];
  await withPage(browserPath, workDir, async (cdp) => {
    for (const theme of THEMES) {
      const todayPath = join(workDir, "today-" + theme + "-synthetic-NOT-deployed.html");
      const researchPath = join(workDir, "research-" + theme + "-synthetic-NOT-deployed.html");
      writeFileSync(todayPath, todayFixtureHtml(theme), "utf8");
      writeFileSync(researchPath, researchFixtureHtml(theme), "utf8");

      for (const viewport of VIEWPORTS) {
        for (const [surface, filePath] of [["today", todayPath], ["research", researchPath]]) {
          const shot = join(workDir, "wave5-synthetic-NOT-deployed-" + surface + "-" + theme + "-" + viewport.name + ".png");
          const metrics = await measureFixture(cdp, pathToFileURL(filePath).href, viewport, shot);
          results.push({ surface, theme, viewport: viewport.name, screenshot: shot, metrics });
        }
      }
    }
  });

  writeFileSync(join(workDir, "wave5-metrics.json"), JSON.stringify({ banner: BANNER, browserPath, results }, null, 2));
  writeFileSync(join(workDir, "WAVE5_WORKDIR.txt"), workDir);

  for (const row of results) {
    assert.equal(row.metrics.innerWidth, Number(row.viewport), `${row.surface} ${row.viewport} innerWidth`);
    assert.match(row.metrics.banner, /SYNTHETIC FIXTURE — NOT DEPLOYED/);
    assert.equal(row.metrics.nav.anyWorkspaceNav, true, `${row.surface} ${row.viewport} workspace navigation hidden`);
    if (row.viewport === "390") {
      assert.equal(row.metrics.nav.mobileDock, true, `${row.surface} 390px mobile dock hidden`);
    }
    if (row.viewport === "1440") {
      assert.equal(row.metrics.nav.topbarTabs, true, `${row.surface} 1440px topbar tabs hidden`);
    }
    if (row.surface === "research") {
      assert.equal(row.metrics.nav.researchEdgeTab, true, `research ${row.viewport} Edge tab hidden`);
      assert.equal(row.metrics.nav.researchGuideTab, true, `research ${row.viewport} Guide tab hidden`);
    }
    const contrastFails = row.metrics.contrastRows.filter((item) => !item.pass);
    row.contrastFails = contrastFails;
  }

  const summaryPath = join(workDir, "wave5-summary.json");
  writeFileSync(
    summaryPath,
    JSON.stringify(
      results.map((row) => ({
        surface: row.surface, theme: row.theme,
        viewport: row.viewport,
        innerWidth: row.metrics.innerWidth,
        scrollWidth: row.metrics.scrollWidth,
        pageOverflow: row.metrics.pageOverflow,
        overflowing: row.metrics.overflowing,
        nav: row.metrics.nav,
        railOverlap: row.metrics.railOverlap, anchor: row.metrics.anchor, machineStateWraps: row.metrics.machineStateWraps, cardOverflow: row.metrics.cardOverflow, visualPanels: row.metrics.visualPanels, panelIssues: row.metrics.panelIssues, tableWraps: row.metrics.tableWraps, screenerMetrics: row.metrics.screenerMetrics, screenerFocus: row.metrics.screenerFocus, defaultScreenerMetrics: row.metrics.defaultScreenerMetrics,
        contrastFails: row.metrics.contrastRows.filter((item) => !item.pass),
        contrastRows: row.metrics.contrastRows,
        screenshot: row.screenshot,
      })),
      null,
      2,
    ),
  );

  const defects = [];
  for (const row of results) {
    if (row.metrics.cardOverflow.length) {
      defects.push({ kind: "kpi-overflow", surface: row.surface, theme: row.theme, viewport: row.viewport, cards: row.metrics.cardOverflow });
    }
    const wrapped = row.metrics.machineStateWraps.filter((item) => item.lines > 1);
    if (wrapped.length && row.viewport === "390") {
      defects.push({ kind: "machine-state-wrap", surface: row.surface, theme: row.theme, viewport: row.viewport, wrapped });
    }
    if (row.metrics.pageOverflow || row.metrics.overflowing.length) {
      defects.push({
        kind: "overflow",
        surface: row.surface, theme: row.theme,
        viewport: row.viewport,
        scrollWidth: row.metrics.scrollWidth,
        innerWidth: row.metrics.innerWidth,
        overflowing: row.metrics.overflowing,
      });
    }
    const fails = row.metrics.contrastRows.filter((item) => !item.pass);
    if (fails.length) {
      defects.push({ kind: "contrast", surface: row.surface, theme: row.theme, viewport: row.viewport, fails });
    }
    if (row.surface === "research") {
      assert.equal(row.metrics.visualPanels.length, 7, "all seven actual Research renderers are required");
      assert.deepEqual(row.metrics.panelIssues, [], "research renderer geometry");
      assert.ok(row.metrics.tableWraps >= 5, "evidence tables have wrappers");
      const s = row.metrics.screenerMetrics;
      assert.ok(s, "screener grid required");
      assert.deepEqual(row.metrics.defaultScreenerMetrics,{disclosure:true,open:false,summaryVisible:true,presets:12},"default screen has compact closed native condition picker and all presets");
      assert.equal(s.builderPresent, true, "actual interactive sentence builder must render");
      assert.ok(s.controls >= 2, "builder retains keyboard-accessible native controls");
      assert.equal(s.conditionPills, 2, "two selected conditions remain visible");
      const f = row.metrics.screenerFocus;
      assert.ok(f?.active && f.tabindex >= 0 && f.width >= 2 && f.style !== "none" && f.height >= 32, "native keyboard control has visible focus and usable target");
      assert.equal(s.cards, 12, "all synthetic presets remain visible");
      assert.deepEqual(s.presetIssues, [], "screener card geometry");
      assert.deepEqual(s.controlIssues, [], "sentence-builder control geometry");
      const n = Number(row.viewport);
      if (n >= 1440) assert.equal(s.columns, 4, "desktop 4-column preset grid");
      if (n === 390) assert.equal(s.columns, 1, "phone 1-column preset grid");
      if (n === 768 || n === 1024) assert.ok(s.columns >= 2 && s.columns <= 3, "tablet 2–3-column preset grid");
      assert.ok(row.metrics.anchor, "anchor geometry is required");
      const a = row.metrics.anchor;
      if (a.searchPosition !== "static" || a.panelTop < a.topbarBottom - 1 || a.searchBottom > a.panelTop + 1) {
        defects.push({ kind: "search-anchor-overlap", surface: row.surface, theme: row.theme, viewport: row.viewport, anchor: a });
      }
    }
    if (row.metrics.railOverlap?.overlap) {
      defects.push({
        kind: "overlap",
        surface: row.surface, theme: row.theme,
        viewport: row.viewport,
        railOverlap: row.metrics.railOverlap, anchor: row.metrics.anchor, machineStateWraps: row.metrics.machineStateWraps, cardOverflow: row.metrics.cardOverflow, visualPanels: row.metrics.visualPanels, panelIssues: row.metrics.panelIssues, tableWraps: row.metrics.tableWraps, screenerMetrics: row.metrics.screenerMetrics, screenerFocus: row.metrics.screenerFocus, defaultScreenerMetrics: row.metrics.defaultScreenerMetrics,
      });
    }
  }
  writeFileSync(join(workDir, "wave5-defects.json"), JSON.stringify(defects, null, 2));
  t.diagnostic(`wave5 workdir ${workDir}`);
  t.diagnostic(`wave5 defects ${defects.length}`);
  if (defects.length) {
    t.diagnostic(JSON.stringify(defects, null, 2));
  }
  assert.equal(defects.length, 0, "No overflow, overlap or sampled contrast defect in synthetic viewports");
});


test("driver studies offline responsive chart and control QA", {timeout:120000}, async (t) => {
  const browserPath=findBrowser(); if(!browserPath){t.skip("No local browser");return;}
  const {driverStudiesHtml}=await import("../../webapp/static/modules/driverStudies.js");
  const css=readFileSync(new URL("driverStudies.css",STATIC_DIR),"utf8");
  assert.doesNotMatch(css,/url\(["']?https?:/i);
  const holdout={error_improvement:-3.09,rmse:2.11,baseline_rmse:2.08,n:361,start:"2025-04-04",end:"2026-10-08"};
  const row=(ticker,role,beta,r2)=>({ticker,name:ticker+" Synthetic Company",role,coefficient:beta,ci_low:beta-.12,ci_high:beta+.12,residual_variance_explained:r2,holdout,rolling:Array.from({length:6},(_,i)=>({start:"202"+i+"-01-02",end:"202"+i+"-12-27",coefficient:beta+(i%3-1)*.1,ci_low:beta-.2,ci_high:beta+.2}))});
  const rows=[row("AAA","Producer",.44,.361),row("BBB","Refiner",-.14,0),row("CCC","Market-neutral producer",0,.1),row("DDD","Consumer",.23,.28)];
  const payload={status:"ok",source:{name:"synthetic_stored_bars",as_of:"2026-12-29T21:00:00Z",scope:"Synthetic selected names"},frequency:"daily",driver:{id:"oil",label:"oil"},market_control:"SPY",period:{start:"2021-10-04",end:"2026-10-06",n:1194},finding:"Synthetic measured exposures. Not a prediction of profitable trades.",exposures:rows,frequencies:{weekly:{exposures:rows.map(r=>({...r,coefficient:r.coefficient*.75})),period:{start:"2021-10-04",end:"2026-10-06",n:260}}},caveats:["Synthetic demonstration only."],methods:["stock_return[t] = intercept + market_beta * market[t] + driver_beta * driver[t]"],industry:{status:"ok",datasets:[{id:"local_industry",label:"Stored industry panel"}],signals:[{id:"price_momentum",label:"Price momentum"}],form:{dataset:"local_industry",signal:"price_momentum",lookback:12,skip:1,trading_bps:10,borrow_bps:25,from:"2024-01",through:"2024-12"},result:{n:24,cumulative_return:0,cagr:.018,max_drawdown:-.12,series:Array.from({length:12},(_,i)=>({date:"2024-"+String(i+1).padStart(2,"0"),value:(i%4)*.5+i*.25}))}}};
  const cases=[["daily",payload,{tab:"sensitivity",frequency:"daily",selectedTicker:"AAA"}],["weekly",payload,{tab:"sensitivity",frequency:"weekly",selectedTicker:"BBB"}],["industry",payload,{tab:"industry"}],["unavailable",{status:"empty",exposures:[],industry:{status:"empty"}},{tab:"sensitivity"}]];
  const workDir=join(tmpdir(),"cio_driver_visual_"+Date.now()+"_"+Math.random().toString(16).slice(2));mkdirSync(workDir,{recursive:true});
  const results=[],defects=[];
  await withPage(browserPath,workDir,async(cdp)=>{
    for(const theme of THEMES)for(const [state,p,ui] of cases){
      const file=join(workDir,theme+"-"+state+".html");
      writeFileSync(file,chromeShell({screenClass:"ui-screen-research",selectedTab:"research",research:true,theme,bodyHtml:'<style>'+css+'</style><section id="driverVisualQA" class="card research-surface research-desk-panel wave5-card">'+driverStudiesHtml(p,ui)+'</section>'}),"utf8");
      for(const viewport of VIEWPORTS){
        await cdp.send("Emulation.setDeviceMetricsOverride",{width:viewport.width,height:viewport.height,deviceScaleFactor:1,mobile:viewport.mobile});
        const loaded=new Promise(resolve=>{const timer=setTimeout(resolve,3500);cdp.on("Page.loadEventFired",()=>{clearTimeout(timer);resolve();});});
        await cdp.send("Page.navigate",{url:pathToFileURL(file).href});await loaded;
        await cdp.send("Input.dispatchKeyEvent",{type:"keyDown",key:"Tab",code:"Tab",windowsVirtualKeyCode:9});
        await cdp.send("Input.dispatchKeyEvent",{type:"keyUp",key:"Tab",code:"Tab",windowsVirtualKeyCode:9});
        const expression="(() => {const a=document.querySelector('.driver-studies');const rect=e=>{const r=e.getBoundingClientRect();return {x:r.x,y:r.y,w:r.width,h:r.height,right:r.right}};const visible=e=>!!(e.offsetWidth||e.offsetHeight||e.getClientRects().length)&&getComputedStyle(e).visibility!=='hidden';const els=[...a.querySelectorAll('svg,button,input,select,.driver-studies-kpi,.driver-studies-detail,.driver-studies-panel')].filter(visible);const bad=els.filter(e=>{const r=rect(e),p=rect(a);return r.x<p.x-2||r.right>p.right+2||r.w<=0||r.h<=0}).map(e=>({tag:e.tagName,cls:e.getAttribute('class'),text:e.textContent?.slice(0,45),rect:rect(e)}));const charts=[...a.querySelectorAll('svg')].filter(visible).map(e=>({label:e.getAttribute('aria-label'),rect:rect(e),viewBox:e.getAttribute('viewBox')}));const focus=a.querySelector('[data-driver-tab][aria-selected=true]');focus.focus({preventScroll:true});const s=getComputedStyle(focus);const f={active:document.activeElement===focus,width:parseFloat(s.outlineWidth),style:s.outlineStyle,tabIndex:focus.tabIndex,height:rect(focus).h};return {viewport:innerWidth,docW:document.documentElement.scrollWidth,article:rect(a),bad,charts,focus:f,hiddenPanels:[...a.querySelectorAll('[role=tabpanel][hidden]')].every(e=>!visible(e)),rowCount:[...a.querySelectorAll('[data-driver-ticker]')].filter(visible).length,holdout:!!a.querySelector('[data-driver-holdout=measured]')&&visible(a.querySelector('[data-driver-holdout=measured]')),industryFields:[...a.querySelectorAll('.driver-studies-industry-form input,.driver-studies-industry-form select')].filter(visible).length,bodyText:a.innerText.slice(0,1800)}})()";
        const r=await cdp.send("Runtime.evaluate",{expression,returnByValue:true});const m=r.result.value;
        const label=theme+"-"+state+"-"+viewport.name;results.push({label,metrics:m});
        if(m.docW>viewport.width+2||m.bad.length||!m.hiddenPanels||!m.focus.active||m.focus.width<2||m.focus.style==="none")defects.push({label,metrics:m});
        if((state==="daily"||state==="weekly")&&(m.rowCount!==4||!m.holdout||m.charts.length<5))defects.push({label,reason:"study/chart/holdout missing",metrics:m});
        if(state==="industry"&&(m.industryFields!==8||m.charts.length<1))defects.push({label,reason:"industry form/chart missing",metrics:m});
        if(state==="unavailable"&&(m.rowCount!==0||m.charts.length!==0))defects.push({label,reason:"unavailable rendered measurements",metrics:m});
        for(const chart of m.charts)if(!chart.label||!chart.viewBox||chart.rect.w<40||chart.rect.h<20)defects.push({label,reason:"chart dimensions/accessibility",chart});
        if(["390","1910"].includes(viewport.name)){
          await cdp.send("Runtime.evaluate",{expression:"document.querySelector('.driver-studies').scrollIntoView({block:'start',behavior:'instant'})"});
          const shot=await cdp.send("Page.captureScreenshot",{format:"png",captureBeyondViewport:false,fromSurface:true});writeFileSync(join(workDir,"SYNTHETIC-NOT-deployed-"+label+".png"),Buffer.from(shot.data,"base64"));
        }
      }
    }
  });
  writeFileSync(join(workDir,"driver-visual-metrics.json"),JSON.stringify({results,defects},null,2));
  t.diagnostic("driver visual workdir "+workDir+"; "+results.length+" cases; "+defects.length+" defects");
  assert.equal(defects.length,0,JSON.stringify(defects.map(d=>({label:d.label,reason:d.reason,bad:d.metrics?.bad,chart:d.chart,focus:d.metrics?.focus,docW:d.metrics?.docW})).slice(0,12)));
});



test("driver studies actual saved artifacts offline QA", {timeout:120000}, async(t)=>{
  const artifactDir=process.env.CIO_DRIVER_ACTUAL_DIR; if(!artifactDir){t.skip("Set CIO_DRIVER_ACTUAL_DIR to independently authorized saved artifact directory");return;}
  const browserPath=findBrowser(); if(!browserPath){t.skip("No local browser");return;}
  const {driverStudiesHtml}=await import("../../webapp/static/modules/driverStudies.js");
  const css=readFileSync(new URL("driverStudies.css",STATIC_DIR),"utf8");
  assert.doesNotMatch(css,/url\(["']?https?:/i);
  const daily=JSON.parse(readFileSync(join(artifactDir,"daily.json"),"utf8").replace(/^\uFEFF/,""));
  const weekly=JSON.parse(readFileSync(join(artifactDir,"weekly.json"),"utf8").replace(/^\uFEFF/,""));
  const industry=JSON.parse(readFileSync(join(artifactDir,"industry.json"),"utf8").replace(/^\uFEFF/,""));
  // API returns full industry envelope; host passes it under the industry property.
  const industryPayload={...daily,industry:industry.industry||industry};
  const cases=[["daily",daily,{tab:"sensitivity",frequency:"daily",selectedTicker:"CVX"}],["weekly",weekly,{tab:"sensitivity",frequency:"weekly",selectedTicker:"XOM"}],["industry",industryPayload,{tab:"industry"}],["missing-weekly",daily,{tab:"sensitivity",frequency:"weekly"}]];
  const workDir=join(tmpdir(),"cio_driver_actual_"+Date.now()+"_"+Math.random().toString(16).slice(2));mkdirSync(workDir,{recursive:true});
  const results=[],defects=[];
  await withPage(browserPath,workDir,async(cdp)=>{
    for(const theme of THEMES)for(const [state,p,ui] of cases){
      const html=driverStudiesHtml(p,ui);
      const file=join(workDir,theme+"-"+state+".html");
      writeFileSync(file,chromeShell({screenClass:"ui-screen-research",selectedTab:"research",research:true,theme,bodyHtml:'<style>'+css+'</style><section class="card research-surface research-desk-panel wave5-card"><p role="note">Saved local service artifact — offline display QA, not deployed.</p>'+html+'</section>'}).replaceAll(BANNER,'SAVED ACTUAL LOCAL SERVICE ARTIFACT - NOT DEPLOYED - offline visual QA only. No live account, no 8182 process, no broker data.'),"utf8");
      for(const viewport of VIEWPORTS.filter(v=>["390","768","1440","1910"].includes(v.name))){
        await cdp.send("Emulation.setDeviceMetricsOverride",{width:viewport.width,height:viewport.height,deviceScaleFactor:1,mobile:viewport.mobile});
        const loaded=new Promise(resolve=>{const timer=setTimeout(resolve,3500);cdp.on("Page.loadEventFired",()=>{clearTimeout(timer);resolve();});});
        await cdp.send("Page.navigate",{url:pathToFileURL(file).href});await loaded;
        const r=await cdp.send("Runtime.evaluate",{expression:"(() => {const a=document.querySelector('.driver-studies');const r=a.getBoundingClientRect();const list=[...a.querySelectorAll('svg,button,input,select,.driver-studies-kpi,.driver-studies-detail')].filter(e=>e.getClientRects().length);const overflow=list.filter(e=>{const b=e.getBoundingClientRect();return b.left<r.left-2||b.right>r.right+2}).map(e=>e.getAttribute('class'));return {text:a.innerText,docW:document.documentElement.scrollWidth,overflow,charts:[...a.querySelectorAll('svg')].filter(e=>e.getClientRects().length).map(e=>({label:e.getAttribute('aria-label'),width:e.getBoundingClientRect().width,height:e.getBoundingClientRect().height})),rows:[...a.querySelectorAll('[data-driver-ticker]')].filter(e=>e.getClientRects().length).map(e=>e.textContent.trim())}})()",returnByValue:true});
        const m=r.result.value,label=theme+"-"+state+"-"+viewport.name;results.push({label,metrics:m});
        if(m.docW>viewport.width+2||m.overflow.length)defects.push({label,reason:"overflow",metrics:m});
        if(["daily","weekly"].includes(state)&&(!m.text.includes("not WTI spot")||m.rows.length!==p.exposures.length||!m.text.toLowerCase().includes("holdout")||m.charts.length<p.exposures.length+1))defects.push({label,reason:"measured/holdout provenance incomplete",metrics:m});
        if(["daily","weekly"].includes(state)){const selected=p.exposures.find(x=>x.ticker===ui.selectedTicker);if(!selected||!m.text.includes(String(selected.n))||p.exposures.some(x=>!m.rows.some(row=>row.includes(x.ticker)))||(selected.rolling_chart_label&&!m.text.includes(selected.rolling_chart_label)))defects.push({label,reason:"exact compact source metrics/disclosure missing",metrics:m});}
        if(state==="industry"&&(!m.text.includes("0.8834")||!m.text.match(/[-−]0\.83%/)||!m.text.includes("ETF proxy")||m.charts.length<1))defects.push({label,reason:"industry metrics/provenance missing",metrics:m});
        if(state==="missing-weekly"&&(m.rows.length!==0||m.charts.length!==0||!m.text.toLowerCase().includes("unavailable")))defects.push({label,reason:"missing weekly not explicit",metrics:m});
        if(viewport.name!=="768"){
          const selector=state==="industry"?".driver-studies-industry-result":state==="missing-weekly"?".driver-studies-panel:not([hidden])":".driver-studies-split";
          await cdp.send("Runtime.evaluate",{expression:"document.querySelector("+JSON.stringify(selector)+")?.scrollIntoView({block:'start',behavior:'instant'})"});
          const shot=await cdp.send("Page.captureScreenshot",{format:"png",captureBeyondViewport:false,fromSurface:true});writeFileSync(join(workDir,"ACTUAL-SAVED-NOT-deployed-"+label+".png"),Buffer.from(shot.data,"base64"));
          if(["daily","weekly"].includes(state)){
            await cdp.send("Runtime.evaluate",{expression:"document.querySelector('.driver-studies-holdout')?.scrollIntoView({block:'start',behavior:'instant'})"});
            const more=await cdp.send("Page.captureScreenshot",{format:"png",captureBeyondViewport:false,fromSurface:true});writeFileSync(join(workDir,"ACTUAL-SAVED-NOT-deployed-"+label+"-holdout.png"),Buffer.from(more.data,"base64"));
          }
        }
      }
    }
  });
  writeFileSync(join(workDir,"actual-visual-metrics.json"),JSON.stringify({results,defects},null,2));t.diagnostic("actual driver visual workdir "+workDir+"; "+results.length+" cases; "+defects.length+" defects");
  assert.equal(defects.length,0,JSON.stringify(defects.map(d=>({label:d.label,reason:d.reason,text:d.metrics.text.slice(0,2500)})).slice(0,4)));
});



test("foundations and coverage actual saved artifact offline QA", {timeout:120000}, async(t)=>{
  const dir=process.env.CIO_FOUNDATIONS_ACTUAL_DIR;if(!dir){t.skip("Set CIO_FOUNDATIONS_ACTUAL_DIR to authorized saved artifacts");return;}
  const browserPath=findBrowser();if(!browserPath){t.skip("No local browser");return;}
  const rf=await import("../../webapp/static/modules/researchFoundations.js");
  const rsc=await import("../../webapp/static/modules/researchSourceCoverage.js");
  const payloads={foundations:JSON.parse(readFileSync(join(dir,"foundations.json"),"utf8").replace(/^\uFEFF/,"")),sources:JSON.parse(readFileSync(join(dir,"sources_full_scope.json"),"utf8").replace(/^\uFEFF/,""))};
  const css={foundations:readFileSync(new URL("researchFoundations.css",STATIC_DIR),"utf8"),sources:readFileSync(new URL("researchSourceCoverage.css",STATIC_DIR),"utf8")};
  const render={foundations:rf.researchFoundationsHtml,sources:rsc.researchSourceCoverageHtml};
  for(const s of Object.values(css))assert.doesNotMatch(s,/url\(["']?https?:/i);
  // CDP uses pure modules converted to data: URLs to avoid file CORS or requests.
  const toData=s=>"data:text/javascript;base64,"+Buffer.from(s,"utf8").toString("base64");
  const fmt=toData(readFileSync(new URL("modules/format.js",STATIC_DIR),"utf8"));
  const modUrls={foundations:toData(readFileSync(new URL("modules/researchFoundations.js",STATIC_DIR),"utf8").replace("./format.js",fmt)),sources:toData(readFileSync(new URL("modules/researchSourceCoverage.js",STATIC_DIR),"utf8").replace("./format.js",fmt))};
  const workDir=join(tmpdir(),"cio_foundations_actual_"+Date.now()+"_"+Math.random().toString(16).slice(2));mkdirSync(workDir,{recursive:true});
  const results=[],defects=[];
  await withPage(browserPath,workDir,async(cdp)=>{
    for(const theme of THEMES) for(const kind of ["foundations","sources"]){
      const p=payloads[kind],rootClass=kind==="foundations"?".research-foundations":".research-source-coverage";
      const file=join(workDir,theme+"-"+kind+".html");
      const html=chromeShell({screenClass:"ui-screen-research",selectedTab:"research",research:true,theme,bodyHtml:'<style>'+css[kind]+'</style><section class="card research-surface research-desk-panel wave5-card"><div id="artifactRender">'+render[kind](p)+'</div></section>'}).replaceAll(BANNER,"SAVED ACTUAL LOCAL SERVICE ARTIFACT - NOT DEPLOYED - offline visual QA only.");
      writeFileSync(file,html,"utf8");
      for(const v of VIEWPORTS){
        await cdp.send("Emulation.setDeviceMetricsOverride",{width:v.width,height:v.height,deviceScaleFactor:1,mobile:v.mobile});
        const loaded=new Promise(resolve=>{const timer=setTimeout(resolve,3500);cdp.on("Page.loadEventFired",()=>{clearTimeout(timer);resolve();});});await cdp.send("Page.navigate",{url:pathToFileURL(file).href});await loaded;
        await cdp.send("Input.dispatchKeyEvent",{type:"keyDown",key:"Tab",code:"Tab",windowsVirtualKeyCode:9});await cdp.send("Input.dispatchKeyEvent",{type:"keyUp",key:"Tab",code:"Tab",windowsVirtualKeyCode:9});
        const measure="(() => {const a=document.querySelector("+JSON.stringify(rootClass)+");const r=a.getBoundingClientRect();const cards=[...a.querySelectorAll('.rf-card,.rsc-card')];const wraps=[...a.querySelectorAll('.rf-table-wrap,.rsc-table-wrap')].map(e=>({width:e.clientWidth,scroll:e.scrollWidth,overflow:getComputedStyle(e).overflowX,tabIndex:e.tabIndex}));const controls=[...a.querySelectorAll('input,select')];const bad=[...a.querySelectorAll('.rf-card,.rsc-card,.rf-kpi,.rsc-kpi,input,select,.rf-list,.rsc-meta')].filter(e=>{const q=e.getBoundingClientRect();return q.left<r.left-2||q.right>r.right+2||e.scrollWidth>e.clientWidth+4}).map(e=>({class:e.className,text:e.innerText?.slice(0,65),scroll:e.scrollWidth,client:e.clientWidth}));const f=controls[0];f?.focus({preventScroll:true});const s=f?getComputedStyle(f):null;return {docW:document.documentElement.scrollWidth,rootW:r.width,bad,wraps,cards:cards.length,rows:[...a.querySelectorAll('tbody')].map(e=>e.children.length),statuses:[...a.querySelectorAll('tr[data-source-status]')].map(e=>e.dataset.sourceStatus),kpis:[...a.querySelectorAll('.rf-kpi,.rsc-kpi')].map(e=>e.innerText),focus:s?{active:document.activeElement===f,width:parseFloat(s.outlineWidth),height:f.getBoundingClientRect().height}:null,heading:a.querySelector('h2')?.innerText,text:a.innerText.slice(0,1800)}})()";
        const m=(await cdp.send("Runtime.evaluate",{expression:measure,returnByValue:true})).result.value;
        const label=theme+"-"+kind+"-"+v.name;results.push({label,metrics:m});
        if(m.docW>v.width+2||m.bad.length||m.wraps.some(w=>w.scroll>w.width+3&&!["auto","scroll"].includes(w.overflow))||!m.focus?.active||m.focus.width<2||m.focus.height<32)defects.push({label,reason:"geometry/focus",metrics:m});
        if(kind==="foundations"&&(m.cards!==15||m.rows[0]!==32||m.rows[1]!==30||!m.kpis.some(k=>k.includes("Baseline failures")&&k.includes("30"))))defects.push({label,reason:"foundations evidence counts",metrics:m});
        if(kind==="sources"&&(m.cards!==16||m.statuses.length!==16||m.statuses.filter(s=>s==="stale").length!==4||m.statuses.filter(s=>s==="partial").length!==10||!m.kpis.some(k=>k.includes("Partial")&&k.includes("10"))))defects.push({label,reason:"source evidence counts",metrics:m});
        if(["390","1910"].includes(v.name)){
          await cdp.send("Runtime.evaluate",{expression:"document.querySelector("+JSON.stringify(rootClass)+").scrollIntoView({block:'start',behavior:'instant'})"});const shot=await cdp.send("Page.captureScreenshot",{format:"png",captureBeyondViewport:false,fromSurface:true});writeFileSync(join(workDir,"ACTUAL-NOT-deployed-"+label+".png"),Buffer.from(shot.data,"base64"));
          await cdp.send("Runtime.evaluate",{expression:"document.querySelector("+JSON.stringify(kind==="foundations"?".rf-cards":".rsc-table-wrap")+").scrollIntoView({block:'start',behavior:'instant'})"});const tableShot=await cdp.send("Page.captureScreenshot",{format:"png",captureBeyondViewport:false,fromSurface:true});writeFileSync(join(workDir,"ACTUAL-NOT-deployed-"+label+"-rows.png"),Buffer.from(tableShot.data,"base64"));
        }
        const setup="(async()=>{const mod=await import("+JSON.stringify(modUrls[kind])+");const p="+JSON.stringify(p)+";const kind="+JSON.stringify(kind)+";const root=document.getElementById('artifactRender');let ui={};let calls=0;const draw=()=>{root.innerHTML=kind==='foundations'?mod.researchFoundationsHtml(p,ui):mod.researchSourceCoverageHtml(p,ui);const handler={onFilterChange:(s)=>{calls++;ui={...ui,...s};draw()},onSortChange:(key)=>{calls++;ui={...ui,sortKey:key,sortDir:ui.sortKey===key&&ui.sortDir!=='desc'?'desc':'asc'};draw()}};if(kind==='foundations')mod.bindResearchFoundations(root,handler);else mod.bindResearchSourceCoverage(root,handler)};draw();const change=(sel,val,event)=>{const e=root.querySelector(sel);e.value=val;e.dispatchEvent(new Event(event,{bubbles:true}));};const count=()=>root.querySelectorAll(kind==='foundations'?'.rf-card':'tr[data-source-status]').length;const observations={};if(kind==='foundations'){change('#researchFoundationsQuery','Jegadeesh','input');observations.search=count();change('#researchFoundationsQuery','','input');change('#researchFoundationsCategory','short_term_reversal','change');observations.category=count();change('#researchFoundationsDepth','citation_only','change');observations.depth=count();change('#researchFoundationsQuery','no-such-source-xyz','input');observations.empty=count()===0&&root.innerText.includes('No study cards match');root.innerHTML=mod.researchFoundationsHtml(null);observations.unknown=root.innerText.includes('Unknown')&&!root.querySelector('.rf-card')}else{change('[data-rsc-filter=status]','stale','change');observations.stale=count();change('[data-rsc-filter=status]','partial','change');observations.partial=count();change('[data-rsc-filter=status]','all','change');change('[data-rsc-filter=query]','eodhd compact daily bars','input');observations.search=count();change('[data-rsc-filter=query]','','input');const order=()=>[...root.querySelectorAll('tbody tr[data-source-status] th')].map(e=>e.innerText);root.querySelector('[data-rsc-sort=label]').click();const asc=order();root.querySelector('[data-rsc-sort=label]').click();observations.sort=JSON.stringify(asc.slice().reverse())===JSON.stringify(order());change('[data-rsc-filter=query]','no-such-source-xyz','input');observations.empty=count()===0&&root.innerText.includes('No sources match');root.innerHTML=mod.researchSourceCoverageHtml(null);observations.unknown=root.innerText.includes('Unknown');observations.missingSourceKpi=root.querySelector('.rsc-kpi')?.innerText}return {calls,observations}})()";
        const interaction=await cdp.send("Runtime.evaluate",{expression:setup,awaitPromise:true,returnByValue:true});const i=interaction.result?.value;results[results.length-1].interaction=i;
        if(m.wraps.some(w=>w.scroll>w.width+3&&w.tabIndex!==0))defects.push({label,reason:"wide scrollable table not keyboard focusable",metrics:m});
        if(!i||!i.observations.empty||!i.observations.unknown||i.calls<4||(kind==="foundations"&&!(i.observations.search>0&&i.observations.category>0))||(kind==="sources"&&!(i.observations.stale===4&&i.observations.partial===10&&i.observations.search===1&&i.observations.sort&&i.observations.missingSourceKpi?.includes("Unknown"))))defects.push({label,reason:"actual filter/binder/empty interaction",interaction:i,exception:interaction.exceptionDetails});
      }
    }
  });
  writeFileSync(join(workDir,"foundations-coverage-visual-metrics.json"),JSON.stringify({results,defects},null,2));t.diagnostic("foundations and coverage workdir "+workDir+"; "+results.length+" cases; "+defects.length+" defects");
  assert.equal(defects.length,0,JSON.stringify(defects.map(d=>({label:d.label,reason:d.reason,bad:d.metrics?.bad,docW:d.metrics?.docW,interaction:d.interaction,exception:d.exception?.text})).slice(0,12)));
});



test("market terrain actual and valuation fictional workbook offline QA", {timeout:120000}, async(t)=>{
  const dir=process.env.CIO_TERRAIN_ACTUAL_DIR;if(!dir){t.skip("Set CIO_TERRAIN_ACTUAL_DIR to authorized saved terrain artifacts");return;}
  const browserPath=findBrowser();if(!browserPath){t.skip("No local browser");return;}
  const mt=await import("../../webapp/static/modules/marketTerrain.js");
  const vw=await import("../../webapp/static/modules/valuationWorkbook.js");
  const math=await import("../../webapp/static/modules/valuationWorkbookMath.js");
  const data=Object.fromEntries([1,5,20].map(n=>[n,JSON.parse(readFileSync(join(dir,"terrain_"+n+".json"),"utf8").replace(/^\uFEFF/,""))]));
  const css={terrain:readFileSync(new URL("marketTerrain.css",STATIC_DIR),"utf8"),workbook:readFileSync(new URL("valuationWorkbook.css",STATIC_DIR),"utf8")};
  for(const s of Object.values(css))assert.doesNotMatch(s,/url\(["']?https?:/i);
  const blank=vw.createBlankWorkbookSet(),demo=vw.createDemoWorkbookSet(),solved=math.solveImpliedRevenueGrowth(demo.companies[0].draft,{caseKey:"marketCase",growthMin:-.2,growthMax:.8});
  assert.ok(solved.solved);const implied=(solved.impliedRevenueCagr*100).toFixed(1)+"%";
  const parsed=vw.parseWorkbookSetText(vw.serializeWorkbookSet(demo));assert.ok(parsed.ok);
  const cases=[
    ["terrain1","terrain",data[1],{horizon:1,selectedTicker:"XLB",compareTickers:["XLB","XLK"]}],
    ["terrain5","terrain",data[5],{horizon:5,selectedTicker:"XLB",view:"bars"}],
    ["terrain20","terrain",data[20],{horizon:20,selectedTicker:"XLB"}],
    ["sandbox","terrain",data[5],{horizon:5,mode:"sandbox",selectedTicker:"XLB",sandboxTicker:"XLB",marketShock:"-2",sectorShock:"3"}],
    ["blank","workbook",blank,vw.defaultUiState()],
    ["demo","workbook",demo,vw.defaultUiState()],
    ["preview","workbook",blank,{...vw.defaultUiState(),importPreview:parsed.preview}],
  ];
  const workDir=join(tmpdir(),"cio_terrain_workbook_"+Date.now()+"_"+Math.random().toString(16).slice(2));mkdirSync(workDir,{recursive:true});
  const results=[],defects=[];
  await withPage(browserPath,workDir,async(cdp)=>{
    for(const theme of THEMES)for(const [name,kind,p,ui] of cases){
      const rootClass=kind==="terrain"?".market-terrain":".valuation-workbook";
      const render=kind==="terrain"?mt.marketTerrainHtml:vw.valuationWorkbookHtml;
      const file=join(workDir,theme+"-"+name+".html");
      const heading=kind==="terrain"?"SAVED ACTUAL LOCAL TERRAIN ARTIFACT - NOT DEPLOYED - offline visual QA only.":"FICTIONAL / BLANK MANUAL WORKBOOK - NOT DEPLOYED - offline visual QA only.";
      writeFileSync(file,chromeShell({screenClass:"ui-screen-research",selectedTab:"research",research:true,theme,bodyHtml:'<style>'+css[kind]+'</style><section class="card research-surface research-desk-panel wave5-card"><div id="artifactRender">'+render(p,ui)+'</div></section>'}).replaceAll(BANNER,heading),"utf8");
      for(const v of VIEWPORTS){
        await cdp.send("Emulation.setDeviceMetricsOverride",{width:v.width,height:v.height,deviceScaleFactor:1,mobile:v.mobile});
        const loaded=new Promise(resolve=>{const timer=setTimeout(resolve,3500);cdp.on("Page.loadEventFired",()=>{clearTimeout(timer);resolve();});});await cdp.send("Page.navigate",{url:pathToFileURL(file).href});await loaded;
        await cdp.send("Input.dispatchKeyEvent",{type:"keyDown",key:"Tab",code:"Tab",windowsVirtualKeyCode:9});await cdp.send("Input.dispatchKeyEvent",{type:"keyUp",key:"Tab",code:"Tab",windowsVirtualKeyCode:9});
        const expr="(() => {const a=document.querySelector("+JSON.stringify(rootClass)+"),r=a.getBoundingClientRect();const visible=e=>!!e.getClientRects().length;const wraps=[...a.querySelectorAll('.mt-table-wrap,.vw-table-wrap')].map(e=>({width:e.clientWidth,scroll:e.scrollWidth,overflow:getComputedStyle(e).overflowX,tabIndex:e.tabIndex}));const el=[...a.querySelectorAll('input,select,button,svg,.mt-kpi,.mt-detail,.mt-chart,.mt-sandbox,.vw-field,.vw-panel,.vw-kpi,.vw-preview,.vw-toolbar')].filter(e=>visible(e)&&!e.closest('.mt-table-wrap,.vw-table-wrap'));const bad=el.filter(e=>{const q=e.getBoundingClientRect();return q.left<r.left-2||q.right>r.right+2||((e.tagName!=='svg'&&e.tagName!=='INPUT'&&e.tagName!=='SELECT')&&e.scrollWidth>e.clientWidth+5)}).map(e=>({tag:e.tagName,cls:e.getAttribute('class'),text:e.innerText?.slice(0,65),width:e.clientWidth,scroll:e.scrollWidth,left:e.getBoundingClientRect().left,right:e.getBoundingClientRect().right}));const f=[...a.querySelectorAll('button:not(:disabled),input:not(:disabled),select:not(:disabled)')].find(e=>visible(e)&&e.type!=='radio'&&e.type!=='file');f?.focus({preventScroll:true});const s=f?getComputedStyle(f):null;const text=a.innerText;const sv=a.querySelector('.mt-terrain-svg');const clip=sv?[...sv.querySelectorAll('.mt-prism')].filter(e=>{const b=e.getBoundingClientRect(),v=sv.getBoundingClientRect();return b.left<v.left-2||b.right>v.right+2||b.top<v.top-2||b.bottom>v.bottom+2}).map(e=>e.getAttribute('data-mt-select')):[];const colors=[...a.querySelectorAll('svg circle[data-series],.vw-mark-dot')].map(e=>e.tagName===String.fromCharCode(99,105,114,99,108,101)?getComputedStyle(e).fill:getComputedStyle(e).backgroundColor);return {clip,colors,docW:document.documentElement.scrollWidth,rootW:r.width,bad,wraps,focus:s?{active:document.activeElement===f,width:parseFloat(s.outlineWidth),height:f.getBoundingClientRect().height}:null,tiles:a.querySelectorAll('.mt-prism,.mt-bar-tile').length,tableRows:[...a.querySelectorAll('tbody')].map(e=>e.children.length),fields:a.querySelectorAll('[data-vw-field]').length,charts:[...a.querySelectorAll('svg')].filter(visible).map(e=>({cls:e.getAttribute('class'),label:e.getAttribute('aria-label'),width:e.getBoundingClientRect().width,height:e.getBoundingClientRect().height})),kind:a.getAttribute('data-workbook-kind'),mode:a.getAttribute('data-mt-mode'),horizon:a.getAttribute('data-mt-horizon'),selected:a.querySelector('[data-mt-detail]')?.getAttribute('data-mt-detail'),text}})()";
        const m=(await cdp.send("Runtime.evaluate",{expression:expr,returnByValue:true})).result.value;
        const label=theme+"-"+name+"-"+v.name;results.push({label,metrics:m});
        if(m.docW>v.width+2||m.bad.length||m.wraps.some(w=>w.scroll>w.width+3&&(!["auto","scroll"].includes(w.overflow)||w.tabIndex!==0))||!m.focus?.active||m.focus.width<2)defects.push({label,reason:"geometry/keyboard",metrics:m});
        if(kind==="terrain"){
          if(m.clip?.length)defects.push({label,reason:"terrain SVG internally clipped: "+m.clip.join(","),metrics:m});
          if(m.horizon!==String(ui.horizon)||!m.text.includes(p.window.start)||!m.text.includes(p.window.end)||m.selected!=="XLB"||!m.text.includes("price-only")||m.tiles<11)defects.push({label,reason:"terrain counts/date/details",metrics:m});
          if(name==="sandbox"&&(m.mode!=="sandbox"||!m.text.includes("SANDBOX")||!m.text.includes("hypothetical")||!m.text.includes("not a forecast")))defects.push({label,reason:"sandbox separation",metrics:m});
          if(name!=="sandbox"&&m.mode!=="measured")defects.push({label,reason:"measured mode",metrics:m});
        }else{
          if(name==="blank"&&(!m.text.includes("Unknown")||m.kind!=="custom"||m.text.includes("Northline Kilnworks")))defects.push({label,reason:"blank state",metrics:m});
          if(name==="demo"&&new Set(m.colors).size<3)defects.push({label,reason:"workbook chart series colors indistinguishable",metrics:m});
          if(name==="demo"&&(!m.text.includes("ILLUSTRATIVE")||!m.text.includes("fictional")||!m.text.includes(implied)||m.fields<20||!m.text.includes("Growth required at other margins and discount rates")))defects.push({label,reason:"fictional math state",metrics:m});
          if(name==="preview"&&(!m.text.includes("Import preview")||!m.text.includes("Replace workbook")||!m.text.includes("Keep current workbook")||m.kind!=="custom"))defects.push({label,reason:"import preview state",metrics:m});
        }
        if(["390","1910"].includes(v.name)){
          await cdp.send("Runtime.evaluate",{expression:"document.querySelector("+JSON.stringify(rootClass)+").scrollIntoView({block:'start',behavior:'instant'})"});const shot=await cdp.send("Page.captureScreenshot",{format:"png",captureBeyondViewport:false,fromSurface:true});writeFileSync(join(workDir,"NOT-deployed-"+label+".png"),Buffer.from(shot.data,"base64"));
          const sel=kind==="terrain"?".mt-chart":name==="preview"?".vw-preview":".vw-assumptions";
          await cdp.send("Runtime.evaluate",{expression:"document.querySelector("+JSON.stringify(sel)+")?.scrollIntoView({block:'start',behavior:'instant'})"});const shot2=await cdp.send("Page.captureScreenshot",{format:"png",captureBeyondViewport:false,fromSurface:true});writeFileSync(join(workDir,"NOT-deployed-"+label+"-detail.png"),Buffer.from(shot2.data,"base64"));
        }
      }
    }
  });
  writeFileSync(join(workDir,"terrain-workbook-visual-metrics.json"),JSON.stringify({implied,results,defects},null,2));t.diagnostic("terrain/workbook workdir "+workDir+"; "+results.length+" cases; "+defects.length+" defects");
  assert.equal(defects.length,0,JSON.stringify(defects.map(d=>({label:d.label,reason:d.reason,bad:d.metrics?.bad,docW:d.metrics?.docW,focus:d.metrics?.focus,tiles:d.metrics?.tiles,fields:d.metrics?.fields})).slice(0,12)));
});



test("terrain and workbook native control callbacks offline", {timeout:60000}, async(t)=>{
  const dir=process.env.CIO_TERRAIN_ACTUAL_DIR;if(!dir){t.skip("Set CIO_TERRAIN_ACTUAL_DIR");return;}
  const browser=findBrowser();if(!browser){t.skip("No local browser");return;}
  const mt=await import("../../webapp/static/modules/marketTerrain.js"),vw=await import("../../webapp/static/modules/valuationWorkbook.js");
  const p=JSON.parse(readFileSync(join(dir,"terrain_1.json"),"utf8").replace(/^\uFEFF/,""));
  const toData=s=>"data:text/javascript;base64,"+Buffer.from(s,"utf8").toString("base64");
  const fmt=toData(readFileSync(new URL("modules/format.js",STATIC_DIR),"utf8")),math=toData(readFileSync(new URL("modules/valuationWorkbookMath.js",STATIC_DIR),"utf8"));
  const urls={mt:toData(readFileSync(new URL("modules/marketTerrain.js",STATIC_DIR),"utf8").replace("./format.js",fmt)),vw:toData(readFileSync(new URL("modules/valuationWorkbook.js",STATIC_DIR),"utf8").replace("./format.js",fmt).replace("./valuationWorkbookMath.js",math))};
  const work=join(tmpdir(),"cio_terrain_workbook_controls_"+Date.now());mkdirSync(work,{recursive:true});
  await withPage(browser,work,async(cdp)=>{
    const file=join(work,"controls.html");
    writeFileSync(file,'<!doctype html><html><body><div id="mount"></div></body></html>',"utf8");
    await cdp.send("Page.navigate",{url:pathToFileURL(file).href});await new Promise(r=>setTimeout(r,100));
    const expression="(async()=>{const mt=await import("+JSON.stringify(urls.mt)+"),vw=await import("+JSON.stringify(urls.vw)+");const p="+JSON.stringify(p)+",root=document.getElementById('mount'),out={};let record=[];root.innerHTML=mt.marketTerrainHtml(p,{horizon:1,selectedTicker:'XLB'});mt.bindMarketTerrain(root,{onSelectTicker:t=>record.push(['select',t]),onHorizonChange:n=>record.push(['horizon',n]),onModeChange:s=>record.push(['mode',s]),onCompareToggle:t=>record.push(['compare',t]),onExport:k=>record.push(['export',k]),onFilterChange:s=>record.push(['filter',s])});root.querySelector('[data-mt-select=XLB]').dispatchEvent(new KeyboardEvent('keydown',{key:'ArrowRight',bubbles:true}));root.querySelectorAll('input[data-mt-horizon]')[1].checked=true;root.querySelectorAll('input[data-mt-horizon]')[1].dispatchEvent(new Event('change',{bubbles:true}));root.querySelector('[data-mt-compare]').click();root.querySelector('[data-mt-export=measured]').click();out.terrain=record;record=[];const demo=vw.createDemoWorkbookSet();root.innerHTML=vw.valuationWorkbookHtml(demo);vw.bindValuationWorkbook(root,{onSelectCompany:id=>record.push(['select',id]),onFieldChange:e=>record.push(['field',e.path,e.raw,e.status]),onProjectionCase:key=>record.push(['projection',key]),onImportConfirm:()=>record.push(['confirm']),onImportCancel:()=>record.push(['cancel']),onImportText:text=>record.push(['import',vw.parseWorkbookSetText(text).ok])});root.querySelector('[data-vw-select]').dispatchEvent(new KeyboardEvent('keydown',{key:'ArrowRight',bubbles:true}));const field=root.querySelector('[data-vw-field=\"actuals.cash\"]');field.value='0';field.dispatchEvent(new Event('input',{bubbles:true}));root.querySelector('[data-vw-projection=marketCase]').click();const text=vw.serializeWorkbookSet(demo),files=new DataTransfer();files.items.add(new File([text],'fictional-demo.json',{type:'application/json'}));const input=root.querySelector('[data-vw-import]');input.files=files.files;input.dispatchEvent(new Event('change',{bubbles:true}));await new Promise(r=>setTimeout(r,100));const parsed=vw.parseWorkbookSetText(text);root.innerHTML=vw.valuationWorkbookHtml(vw.createBlankWorkbookSet(),{importPreview:parsed.preview});root.querySelector('[data-vw-import-confirm]').click();root.querySelector('[data-vw-import-cancel]').click();out.workbook=record;return out})()";
    const response=await cdp.send("Runtime.evaluate",{expression,awaitPromise:true,returnByValue:true});const out=response.result.value; if(response.exceptionDetails)t.diagnostic(JSON.stringify(response.exceptionDetails).slice(0,2500));
    t.diagnostic(JSON.stringify(out));assert.ok(out,"native callback results missing");
    assert.ok(out.terrain.some(x=>x[0]==="select"&&x[1]&&x[1]!=="XLB"));assert.ok(out.terrain.some(x=>x[0]==="horizon"&&x[1]===5));assert.ok(out.terrain.some(x=>x[0]==="compare"));assert.ok(out.terrain.some(x=>x[0]==="export"&&x[1]==="measured"));
    assert.ok(out.workbook.some(x=>x[0]==="select"));assert.ok(out.workbook.some(x=>x[0]==="field"&&x[2]==="0"&&x[3]!=="invalid"));assert.ok(out.workbook.some(x=>x[0]==="projection"));assert.ok(out.workbook.some(x=>x[0]==="import"&&x[1]===true));assert.ok(out.workbook.some(x=>x[0]==="confirm")&&out.workbook.some(x=>x[0]==="cancel"));
  });
});



test("valuation measured prefill actual saved preview offline QA", {timeout:60000}, async(t)=>{
  const dir=process.env.CIO_PREFILL_ACTUAL_DIR;if(!dir){t.skip("Set CIO_PREFILL_ACTUAL_DIR to authorized artifacts");return;}
  const browser=findBrowser();if(!browser){t.skip("No local browser");return;}
  const vw=await import("../../webapp/static/modules/valuationWorkbook.js");
  const css=readFileSync(new URL("valuationWorkbook.css",STATIC_DIR),"utf8");assert.doesNotMatch(css,/url\(["']?https?:/i);
  const work=join(tmpdir(),"cio_prefill_actual_"+Date.now()+"_"+Math.random().toString(16).slice(2));mkdirSync(work,{recursive:true});
  const results=[],defects=[];
  await withPage(browser,work,async(cdp)=>{
    for(const ticker of ["NVDA","AAPL"]){
      const p=JSON.parse(readFileSync(join(dir,ticker+".json"),"utf8").replace(/^\uFEFF/,""));
      const blank=vw.createBlankWorkbookSet(),normalized=vw.normalizePrefillPayload(p);assert.ok(normalized.ok);
      const unsafe=["coverShares","dilutedSharesWeightedAverage","otherClaims"];
      const attempted=vw.applyPrefillSelection(blank,p,unsafe);
      assert.deepEqual(attempted.companies[0].draft.actuals,blank.companies[0].draft.actuals);
      const selected={baseRevenue:true,...Object.fromEntries(unsafe.map(k=>[k,true]))};
      const applied=vw.applyPrefillSelection(blank,p,["baseRevenue",...unsafe]);
      assert.equal(applied.companies[0].draft.actuals.baseRevenue,Number(p.candidates.baseRevenue.value));
      const review=vw.valuationWorkbookHtml(blank,{...vw.defaultUiState(),prefillTicker:ticker,prefillAsOf:p.as_of,prefillPayload:p,prefillSelected:selected});
      for(const theme of THEMES){
        const file=join(work,ticker+"-"+theme+".html");
        writeFileSync(file,chromeShell({screenClass:"ui-screen-research",selectedTab:"research",research:true,theme,bodyHtml:'<style>'+css+'</style><section class="card research-surface research-desk-panel wave5-card">'+review+'</section>'}).replaceAll(BANNER,"SAVED LOCAL SEC/PRICE CANDIDATES - REVIEW ONLY - NOT DEPLOYED - offline visual QA."),"utf8");
        for(const v of VIEWPORTS.filter(v=>["390","1440","1910"].includes(v.name))){
          await cdp.send("Emulation.setDeviceMetricsOverride",{width:v.width,height:v.height,deviceScaleFactor:1,mobile:v.mobile});
          const load=new Promise(resolve=>{const timer=setTimeout(resolve,3500);cdp.on("Page.loadEventFired",()=>{clearTimeout(timer);resolve();});});await cdp.send("Page.navigate",{url:pathToFileURL(file).href});await load;
          const expr="(()=>{const a=document.querySelector('.vw-prefill'),r=a.getBoundingClientRect();const fields=[...a.querySelectorAll('[data-vw-prefill-field]')].map(e=>({id:e.getAttribute('data-vw-prefill-field'),disabled:e.disabled,checked:e.checked,text:e.closest('tr').innerText}));const wrap=a.querySelector('.vw-table-wrap');return {text:a.innerText,fields,docW:document.documentElement.scrollWidth,wrap:{width:wrap.clientWidth,scroll:wrap.scrollWidth,tabIndex:wrap.tabIndex,role:wrap.getAttribute('role')},overflow:[...a.querySelectorAll('input,button,select')].filter(e=>!e.closest('.vw-table-wrap')&&(e.getBoundingClientRect().left<r.left-2||e.getBoundingClientRect().right>r.right+2)).map(e=>e.id||e.textContent),baseValue:document.querySelector('[data-vw-field=\"actuals.baseRevenue\"]')?.value}})()";
          const m=(await cdp.send("Runtime.evaluate",{expression:expr,returnByValue:true})).result.value;
          const label=ticker+"-"+theme+"-"+v.name;results.push({label,metrics:m});
          const rev=m.fields.find(x=>x.id==="baseRevenue"),other=m.fields.find(x=>x.id==="otherClaims"),debt=m.fields.find(x=>x.id==="debt");
          if(m.docW>v.width+2||m.overflow.length||m.wrap.tabIndex!==0||m.wrap.role!=="region")defects.push({label,reason:"geometry/scroll focus",metrics:m});
          if(!rev?.checked||rev.disabled||!rev.text.includes(p.candidates.baseRevenue.value)||!rev.text.includes(p.candidates.baseRevenue.provenance.filed)||!rev.text.includes(p.candidates.baseRevenue.provenance.end)||rev.text.includes("2022")||!m.text.includes(p.as_of)||!m.text.includes("not certified equivalent")||!m.text.includes("Apply selected reviewed fields")||!m.text.includes("Cancel prefill preview")||m.baseValue!=="")defects.push({label,reason:"review provenance or pre-application state",metrics:m});
          if(!unsafe.every(id=>m.fields.some(x=>x.id===id&&x.disabled&&!x.checked))||!other?.text.includes("Unknown")||(ticker==="AAPL"&&(!debt?.disabled||!debt?.text.includes("Unknown"))))defects.push({label,reason:"unsafe field or missing value",metrics:m});
          if(v.name!=="1440"){await cdp.send("Runtime.evaluate",{expression:"document.querySelector('.vw-prefill').scrollIntoView({block:'start',behavior:'instant'})"});const shot=await cdp.send("Page.captureScreenshot",{format:"png",captureBeyondViewport:false,fromSurface:true});writeFileSync(join(work,"ACTUAL-NOT-deployed-"+label+".png"),Buffer.from(shot.data,"base64"));}
        }
      }
    }
  });
  writeFileSync(join(work,"valuation-prefill-visual-metrics.json"),JSON.stringify({results,defects},null,2));t.diagnostic("prefill actual workdir "+work+"; "+results.length+" cases; "+defects.length+" defects");assert.equal(defects.length,0,JSON.stringify(defects.map(d=>({label:d.label,reason:d.reason,fields:d.metrics.fields,baseValue:d.metrics.baseValue,overflow:d.metrics.overflow,docW:d.metrics.docW})).slice(0,4)));
});

