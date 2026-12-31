/**
 * Research Foundations and Data Sources integration contract.
 * Offline HTML/JS only. No network, no dashboard reload.
 */

import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import { SECTION_ALIASES, resolveSectionAlias } from "../../webapp/static/modules/router.js";
import {
  DEFAULT_RESEARCH_TAB,
  normalizeResearchTab,
  researchTabForSection,
} from "../../webapp/static/modules/researchTabs.js";
import {
  bindResearchFoundations,
  researchFoundationsHtml,
} from "../../webapp/static/modules/researchFoundations.js";
import {
  bindResearchSourceCoverage,
  researchSourceCoverageHtml,
} from "../../webapp/static/modules/researchSourceCoverage.js";

const INDEX_SRC = readFileSync(new URL("../../webapp/static/index.html", import.meta.url), "utf8");
const TABS_SRC = readFileSync(new URL("../../webapp/static/modules/researchTabs.js", import.meta.url), "utf8");
const ROUTER_SRC = readFileSync(new URL("../../webapp/static/modules/router.js", import.meta.url), "utf8");
const PANEL_SRC = readFileSync(new URL("../../webapp/static/panels/researchDesk.js", import.meta.url), "utf8");
const OPERATOR_SRC = readFileSync(new URL("../../webapp/routes/research_desk.py", import.meta.url), "utf8");
const TENANT_SRC = readFileSync(new URL("../../webapp/routes/tenant_research_desk.py", import.meta.url), "utf8");

const FOUNDATIONS_ALIASES = Object.freeze({
  foundations: "researchFoundationsSection",
  "research-foundations": "researchFoundationsSection",
});

const SOURCE_ALIASES = Object.freeze({
  sources: "researchSourceCoverageSection",
  "source-coverage": "researchSourceCoverageSection",
  "data-sources": "researchSourceCoverageSection",
});

function navSlice() {
  const start = INDEX_SRC.indexOf('id="researchTabNav"');
  assert.notEqual(start, -1, "researchTabNav missing");
  const end = INDEX_SRC.indexOf("</nav>", start);
  assert.notEqual(end, -1, "researchTabNav close missing");
  return INDEX_SRC.slice(start, end);
}

function tabKeys(nav) {
  return [...nav.matchAll(/data-research-tab-btn="([^"]+)"/g)].map((match) => match[1]);
}

function sectionSlice(sectionId) {
  const start = INDEX_SRC.indexOf(`id="${sectionId}"`);
  assert.notEqual(start, -1, `${sectionId} missing`);
  const next = INDEX_SRC.indexOf("<section ", start + 1);
  const details = INDEX_SRC.indexOf("<details ", start + 1);
  const ends = [next, details].filter((n) => n !== -1);
  const end = ends.length ? Math.min(...ends) : INDEX_SRC.length;
  return INDEX_SRC.slice(start, end);
}

test("foundations and data-source aliases resolve to the new hosts", () => {
  for (const [alias, target] of Object.entries({ ...FOUNDATIONS_ALIASES, ...SOURCE_ALIASES })) {
    assert.equal(SECTION_ALIASES[alias], target, alias);
    assert.equal(resolveSectionAlias(alias), target, alias);
    assert.equal(resolveSectionAlias(alias.toUpperCase()), target, alias);
  }
  assert.equal(SECTION_ALIASES.drivers, "researchDriverStudiesSection");
  assert.equal(SECTION_ALIASES["research-guide"], "researchGuideSection");
  assert.equal(DEFAULT_RESEARCH_TAB, "portfolio");
});

test("Foundations and Data Sources sit near Guide with tab semantics", () => {
  const nav = navSlice();
  const keys = tabKeys(nav);
  assert.equal(keys.indexOf("drivers") + 1, keys.indexOf("foundations"));
  assert.equal(keys.indexOf("foundations") + 1, keys.indexOf("sources"));
  assert.equal(keys.indexOf("sources") + 1, keys.indexOf("guide"));
  assert.match(nav, /data-research-tab-btn="foundations"[^>]*role="tab"|role="tab"[^>]*data-research-tab-btn="foundations"/);
  assert.match(nav, /data-research-tab-btn="sources"[^>]*role="tab"|role="tab"[^>]*data-research-tab-btn="sources"/);
  assert.match(nav, /data-research-tab-btn="foundations"[^>]*aria-selected="false"/);
  assert.match(nav, /data-research-tab-btn="sources"[^>]*tabindex="-1"/);
  assert.match(nav, /<span class="research-tab-label">Foundations<\/span>/);
  assert.match(nav, /<span class="research-tab-label">Data Sources<\/span>/);
  assert.match(TABS_SRC, /ArrowLeft/);
  assert.match(TABS_SRC, /ArrowRight/);
  assert.match(TABS_SRC, /btn\.tabIndex = active \? 0 : -1/);
});

test("hosts, idle copy, and CSS links are present and read-only", () => {
  const foundations = sectionSlice("researchFoundationsSection");
  const sources = sectionSlice("researchSourceCoverageSection");
  assert.match(
    INDEX_SRC,
    /id="researchFoundationsSection"[^>]*class="[^"]*research-tab-hidden[^"]*"[^>]*data-async-state="idle"/,
  );
  assert.match(
    INDEX_SRC,
    /id="researchSourceCoverageSection"[^>]*class="[^"]*research-tab-hidden[^"]*"[^>]*data-async-state="idle"/,
  );
  assert.match(foundations, /id="researchFoundationsBody"[^>]*aria-live="polite"/);
  assert.match(sources, /id="researchSourceCoverageBody"[^>]*aria-live="polite"/);
  assert.match(foundations, /Open Foundations to load annotated study cards/);
  assert.match(sources, /Source health is not proof of alpha/);
  assert.doesNotMatch(foundations, /<button|<form|data-trade|Approve|Place order/i);
  assert.doesNotMatch(sources, /<button|<form|data-trade|Approve|Place order/i);
  const readability = INDEX_SRC.indexOf('href="/static/readability.css?v=__APP_VERSION__"');
  const drivers = INDEX_SRC.indexOf('href="/static/driverStudies.css?v=__APP_VERSION__"');
  const foundationsCss = INDEX_SRC.indexOf('href="/static/researchFoundations.css?v=__APP_VERSION__"');
  const sourcesCss = INDEX_SRC.indexOf('href="/static/researchSourceCoverage.css?v=__APP_VERSION__"');
  assert.equal(readability < drivers, true);
  assert.equal(drivers < foundationsCss, true);
  assert.equal(foundationsCss < sourcesCss, true);
  assert.equal(researchTabForSection("researchFoundationsSection"), "foundations");
  assert.equal(researchTabForSection("researchSourceCoverageSection"), "sources");
  assert.equal(normalizeResearchTab("research-foundations"), "foundations");
  assert.equal(normalizeResearchTab("source-coverage"), "sources");
  assert.equal(normalizeResearchTab("data-sources"), "sources");
  assert.match(TABS_SRC, /foundations: \["researchFoundationsSection"\]/);
  assert.match(TABS_SRC, /sources: \["researchSourceCoverageSection"\]/);
  assert.match(ROUTER_SRC, /"research-foundations": "researchFoundationsSection"/);
  assert.match(ROUTER_SRC, /"data-sources": "researchSourceCoverageSection"/);
});

test("panel loads the new tabs only when active and keeps local filter/sort/retry", async () => {
  assert.match(PANEL_SRC, /researchFoundationsHtml/);
  assert.match(PANEL_SRC, /bindResearchFoundations/);
  assert.match(PANEL_SRC, /researchSourceCoverageHtml/);
  assert.match(PANEL_SRC, /bindResearchSourceCoverage/);
  assert.match(PANEL_SRC, /if \(key === FOUNDATIONS_TAB\) return refreshFoundationsDesk\(\)/);
  assert.match(PANEL_SRC, /if \(key === SOURCE_COVERAGE_TAB\) return refreshSourceCoverageDesk\(\)/);
  const bound = await requestsDuringBindResearchDesk();
  assert.ok(bound.includes("/api/research-desk/brief"), "bindResearchDesk should load the brief");
  assert.ok(!bound.some((url) => url.includes("/api/research-desk/foundations")), bound.join(","));
  assert.ok(!bound.some((url) => url.includes("/api/research-desk/source-coverage")), bound.join(","));
  const streams = PANEL_SRC.split("export async function refreshResearchDeskStreams")[1].split("export function bindResearchDesk")[0];
  assert.doesNotMatch(streams, /foundations/);
  assert.doesNotMatch(streams, /sources/);
  const foundations = PANEL_SRC.split("export async function refreshFoundationsDesk")[1].split("function renderSourceCoverageHost")[0];
  assert.match(foundations, /_foundationsGen/);
  assert.match(foundations, /if \(gen !== _foundationsGen\) return null/);
  assert.match(foundations, /\/api\/research-desk\/foundations/);
  assert.match(foundations, /retryNoticeHtml/);
  assert.match(foundations, /bindRetry/);
  assert.match(PANEL_SRC, /data-research-desk-retry/);
  const coverage = PANEL_SRC.split("export async function refreshSourceCoverageDesk")[1].split("export async function refreshResearchDeskStreams")[0];
  assert.match(coverage, /_sourceCoverageGen/);
  assert.match(coverage, /if \(gen !== _sourceCoverageGen\) return null/);
  assert.match(coverage, /\/api\/research-desk\/source-coverage/);
  assert.match(PANEL_SRC, /onFilterChange/);
  assert.match(PANEL_SRC, /onSortChange/);
  assert.match(PANEL_SRC, /function bindScreenerBuilder\(/);
  assert.match(PANEL_SRC, /refreshDriverStudiesDesk/);
});

test("exported renderers still filter locally from host uiState", () => {
  const foundationsHtml = researchFoundationsHtml(
    {
      status: "ok",
      plugin_live: "regime_v2_only",
      promotion: false,
      counts: { annotated_sources: 2, planned_experiments: 1, baseline_runs: 1, baseline_failures: 0, falsification_conditions: 1, evidence_snapshots: 0, evidence_events: 0 },
      categories: ["short_term_reversal"],
      sources: [
        { id: "jegadeesh_1990", category: "short_term_reversal", title: "Predictable Behavior", authors: ["Jegadeesh"], published: "1990-07", read_depth: "abstract", primary_url: "https://doi.org/10.1111/j.1540-6261.1990.tb05110.x" },
        { id: "oneil_canslim", category: "stage_breakout", title: "CAN SLIM", authors: ["ONeil"], published: "1988", read_depth: "citation_only" },
      ],
      hypotheses: [],
      planned_experiments: [],
      baseline_runs: [],
      failed_tests: [],
      data_blockers: [],
      falsification: [],
      unmeasured: [],
    },
    { query: "jegadeesh", category: "all", readDepth: "all" },
  );
  assert.match(foundationsHtml, /jegadeesh_1990|Predictable Behavior/);
  assert.doesNotMatch(foundationsHtml, /CAN SLIM/);
  assert.equal(typeof bindResearchFoundations, "function");

  const coverageHtml = researchSourceCoverageHtml(
    {
      status: "partial",
      as_of: "2026-12-29",
      counts: { sources: 2, checked: 2, unchecked: 0, stale: 1, missing: 0 },
      sources: [
        { id: "eodhd_compact", section: "price_cache", label: "EODHD compact daily bars", status: "partial", checked: true, coverage: { present: 3 } },
        { id: "eodhd_us_all", section: "price_cache", label: "EODHD us_all daily bars", status: "stale", checked: true, coverage: { present: 9 } },
      ],
      uncovered: [],
    },
    { section: "all", statusFilter: "stale", query: "", sortKey: "label", sortDir: "asc" },
  );
  assert.match(coverageHtml, /EODHD us_all daily bars/);
  assert.doesNotMatch(coverageHtml, /EODHD compact daily bars/);
  assert.equal(typeof bindResearchSourceCoverage, "function");
});

test("operator and tenant route contracts stay isolated", () => {
  assert.match(OPERATOR_SRC, /\/api\/research-desk\/foundations/);
  assert.match(OPERATOR_SRC, /\/api\/research-desk\/source-coverage/);
  assert.match(OPERATOR_SRC, /assemble_research_foundations\(skill_dir=SKILL_DIR, audience="operator"\)/);
  assert.match(OPERATOR_SRC, /operator_research_source_scope/);
  assert.match(TENANT_SRC, /assemble_research_foundations\(audience="tenant"\)/);
  assert.match(TENANT_SRC, /build_research_source_coverage\(audience="tenant"\)/);
  assert.doesNotMatch(TENANT_SRC, /operator_research_source_scope/);
  assert.doesNotMatch(TENANT_SRC, /skill_dir=SKILL_DIR, audience="operator"/);
});

async function requestsDuringBindResearchDesk() {
  // Behavior check: bind the desk against a stub DOM and record every request.
  // Source-text scans of everything after bindResearchDesk broke once later
  // ticker-context functions were appended to the panel.
  const calls = [];
  const saved = {
    fetch: globalThis.fetch,
    document: globalThis.document,
    window: globalThis.window,
    localStorage: globalThis.localStorage,
  };
  const mk = (id) => ({
    id,
    dataset: {},
    innerHTML: "",
    value: "",
    style: {},
    classList: { contains() { return false; }, add() {}, remove() {}, toggle() {} },
    addEventListener() {},
    removeEventListener() {},
    setAttribute() {},
    getAttribute() { return null; },
    querySelector() { return null; },
    querySelectorAll() { return []; },
    appendChild() {},
    focus() {},
    closest() { return null; },
  });
  const nodes = new Map();
  globalThis.localStorage = { getItem: () => null, setItem() {}, removeItem() {} };
  globalThis.window = {
    location: { href: "https://127.0.0.1:1/", search: "" },
    history: { state: null, replaceState() {} },
    dispatchEvent() { return true; },
    setInterval,
    clearInterval,
    addEventListener() {},
  };
  globalThis.document = {
    documentElement: { dataset: {} },
    body: { dataset: {}, classList: { contains() { return false; }, add() {}, remove() {} } },
    head: { appendChild() {} },
    activeElement: null,
    getElementById: (id) => {
      if (!nodes.has(id)) nodes.set(id, mk(id));
      return nodes.get(id);
    },
    querySelector: () => null,
    querySelectorAll: () => [],
    createElement: () => mk("x"),
    addEventListener() {},
    removeEventListener() {},
  };
  globalThis.fetch = async (url) => {
    calls.push(String(url));
    return {
      ok: true,
      status: 200,
      headers: { get: () => "application/json" },
      json: async () => ({ ok: true, data: {} }),
      text: async () => "{}",
    };
  };
  try {
    const panel = await import("../../webapp/static/panels/researchDesk.js");
    panel.bindResearchDesk();
    await new Promise((resolve) => setTimeout(resolve, 300));
  } finally {
    for (const [key, value] of Object.entries(saved)) {
      if (value === undefined) delete globalThis[key];
      else globalThis[key] = value;
    }
  }
  return calls;
}
