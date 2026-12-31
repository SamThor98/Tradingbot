/**
 * Driver studies Research navigation contract.
 * Offline HTML/JS only. No network, no dashboard reload, no panel wiring.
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

const INDEX_SRC = readFileSync(new URL("../../webapp/static/index.html", import.meta.url), "utf8");
const TABS_SRC = readFileSync(new URL("../../webapp/static/modules/researchTabs.js", import.meta.url), "utf8");
const ROUTER_SRC = readFileSync(new URL("../../webapp/static/modules/router.js", import.meta.url), "utf8");

const EXISTING_RESEARCH_TABS = [
  "brief",
  "company",
  "map",
  "sectors",
  "portfolio",
  "following",
  "flow",
  "pillars",
  "bench",
  "screener",
  "earnings",
  "catalysts",
  "impact",
  "financing",
  "check",
  "notes",
  "library",
  "edge",
  "drivers",
  "foundations",
  "sources",
  "guide",
  "terrain",
  "valuation",
];

const EXISTING_RESEARCH_SECTIONS = [
  "researchBriefSection",
  "researchMapSection",
  "researchSectorsSection",
  "researchEarningsSection",
  "researchFinancingSection",
  "researchCompanySection",
  "researchScreenerSection",
  "researchNotesSection",
  "researchLibrarySection",
  "researchFollowingSection",
  "researchEdgeSection",
  "researchDriverStudiesSection",
  "researchFoundationsSection",
  "researchSourceCoverageSection",
  "researchGuideSection",
  "researchMarketTerrainSection",
  "researchValuationWorkbookSection",
  "catalystCalendarSection",
  "catalystImpactSection",
  "fourPillarScreenerSection",
];

const LEGACY_ALIASES = Object.freeze({
  brief: "researchBriefSection",
  "research-brief": "researchBriefSection",
  map: "researchMapSection",
  "research-map": "researchMapSection",
  "research-sectors": "researchSectorsSection",
  earnings: "researchEarningsSection",
  financing: "researchFinancingSection",
  company: "researchCompanySection",
  screener: "researchScreenerSection",
  "research-notes": "researchNotesSection",
  "research-library": "researchLibrarySection",
  following: "researchFollowingSection",
  "research-guide": "researchGuideSection",
  edge: "researchEdgeSection",
  "research-edge": "researchEdgeSection",
  research: "researchWorkspaceIntro",
  portfolio: "portfolioSection",
  sectors: "researchSectorsSection",
  movers: "researchScreenerSection",
});

const DRIVER_ALIASES = Object.freeze({
  drivers: "researchDriverStudiesSection",
  "driver-studies": "researchDriverStudiesSection",
  "research-drivers": "researchDriverStudiesSection",
  "research-driver-studies": "researchDriverStudiesSection",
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

test("driver-studies aliases resolve to researchDriverStudiesSection", () => {
  for (const [alias, target] of Object.entries(DRIVER_ALIASES)) {
    assert.equal(SECTION_ALIASES[alias], target, alias);
    assert.equal(resolveSectionAlias(alias), target, alias);
    assert.equal(resolveSectionAlias(alias.toUpperCase()), target, alias);
  }
  assert.match(ROUTER_SRC, /"driver-studies": "researchDriverStudiesSection"/);
  assert.match(ROUTER_SRC, /"research-drivers": "researchDriverStudiesSection"/);
  assert.match(ROUTER_SRC, /"research-driver-studies": "researchDriverStudiesSection"/);
});

test("legacy research deep links stay frozen", () => {
  for (const [alias, target] of Object.entries(LEGACY_ALIASES)) {
    assert.equal(SECTION_ALIASES[alias], target, alias);
    assert.equal(resolveSectionAlias(alias), target, alias);
  }
});

test("Drivers tab sits after Edge and before Guide with tab semantics", () => {
  const nav = navSlice();
  const keys = tabKeys(nav);
  assert.deepEqual(keys, EXISTING_RESEARCH_TABS);
  assert.equal(keys.indexOf("screener") < keys.indexOf("edge"), true);
  assert.equal(keys.indexOf("following") + 1, keys.indexOf("flow"));
  assert.equal(keys.indexOf("flow") + 1, keys.indexOf("pillars"));
  assert.equal(keys.indexOf("pillars") + 1, keys.indexOf("bench"));
  assert.equal(keys.indexOf("bench") + 1, keys.indexOf("screener"));
  assert.equal(keys.indexOf("earnings") + 1, keys.indexOf("catalysts"));
  assert.equal(keys.indexOf("catalysts") + 1, keys.indexOf("impact"));
  assert.equal(keys.indexOf("impact") + 1, keys.indexOf("financing"));
  assert.equal(keys.indexOf("edge") + 1, keys.indexOf("drivers"));
  assert.equal(keys.indexOf("drivers") + 1, keys.indexOf("foundations"));
  assert.equal(keys.indexOf("foundations") + 1, keys.indexOf("sources"));
  assert.equal(keys.indexOf("sources") + 1, keys.indexOf("guide"));
  assert.equal(keys.indexOf("guide") + 1, keys.indexOf("terrain"));
  assert.equal(keys.indexOf("terrain") + 1, keys.indexOf("valuation"));
  assert.match(nav, /role="tablist"/);
  assert.match(
    nav,
    /data-research-tab-btn="drivers"[^>]*role="tab"|role="tab"[^>]*data-research-tab-btn="drivers"/,
  );
  assert.match(nav, /data-research-tab-btn="drivers"[^>]*aria-selected="false"/);
  assert.match(nav, /data-research-tab-btn="drivers"[^>]*tabindex="-1"/);
  assert.match(nav, /<span class="research-tab-label">Drivers<\/span>/);
  assert.match(TABS_SRC, /btn\.setAttribute\("aria-selected"/);
  assert.match(TABS_SRC, /btn\.tabIndex = active \? 0 : -1/);
  assert.match(TABS_SRC, /ArrowLeft/);
  assert.match(TABS_SRC, /ArrowRight/);
});

test("existing research tabs and desk sections stay present", () => {
  const nav = navSlice();
  for (const key of EXISTING_RESEARCH_TABS) {
    assert.match(nav, new RegExp(`data-research-tab-btn="${key}"`), key);
  }
  for (const id of EXISTING_RESEARCH_SECTIONS) {
    assert.match(INDEX_SRC, new RegExp(`id="${id}"`), id);
  }
  assert.equal(DEFAULT_RESEARCH_TAB, "portfolio");
  assert.equal(normalizeResearchTab("screener"), "screener");
  assert.equal(normalizeResearchTab("edge"), "edge");
  assert.equal(researchTabForSection("researchScreenerSection"), "screener");
  assert.equal(researchTabForSection("researchEdgeSection"), "edge");
});

test("driver studies section is a hidden idle desk panel with accessible heading", () => {
  const slice = sectionSlice("researchDriverStudiesSection");
  assert.match(
    INDEX_SRC,
    /id="researchDriverStudiesSection"[^>]*class="[^"]*research-tab-hidden[^"]*"[^>]*data-async-state="idle"/,
  );
  assert.match(INDEX_SRC, /id="researchDriverStudiesSection"[^>]*aria-label="Driver studies"/);
  assert.match(slice, /<h2 class="visually-hidden">Driver studies<\/h2>/);
  assert.match(slice, /id="researchDriverStudiesBody"[^>]*aria-live="polite"/);
  assert.match(slice, /Open Drivers to load stored driver studies\. Missing files stay missing\./);
  assert.equal(researchTabForSection("researchDriverStudiesSection"), "drivers");
  assert.equal(normalizeResearchTab("drivers"), "drivers");
  assert.equal(normalizeResearchTab("driver-studies"), "drivers");
  assert.equal(normalizeResearchTab("research-drivers"), "drivers");
  assert.equal(normalizeResearchTab("research-driver-studies"), "drivers");
  assert.match(TABS_SRC, /drivers: \["researchDriverStudiesSection"\]/);
});

test("driver studies CSS loads immediately after readability.css", () => {
  const readability = INDEX_SRC.indexOf('href="/static/readability.css?v=__APP_VERSION__"');
  const drivers = INDEX_SRC.indexOf('href="/static/driverStudies.css?v=__APP_VERSION__"');
  const government = INDEX_SRC.indexOf('href="/static/government-news.css?v=__APP_VERSION__"');
  assert.notEqual(readability, -1);
  assert.notEqual(drivers, -1);
  assert.equal(readability < drivers, true);
  assert.equal(drivers < government, true);
});

test("driver studies shell stays read-only and does not add trade controls", () => {
  const slice = sectionSlice("researchDriverStudiesSection");
  assert.doesNotMatch(slice, /<button|<form|data-trade|Approve|Place order/i);
  assert.match(INDEX_SRC, /id="researchNoteForm"/);
  assert.match(INDEX_SRC, /id="researchLibraryForm"/);
});
