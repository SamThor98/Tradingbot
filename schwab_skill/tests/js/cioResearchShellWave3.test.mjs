/**
 * Research / Today read-only shell wave 3.
 * Offline HTML/CSS contract only. No network, no dashboard reload, no DOM fetch.
 * Locks report 29 UX-16, UX-17, and UX-18 after the chrome/CSS patch.
 */

import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import { SECTION_ALIASES } from "../../webapp/static/modules/router.js";

const INDEX_SRC = readFileSync(new URL("../../webapp/static/index.html", import.meta.url), "utf8");
const CSS_SRC = readFileSync(new URL("../../webapp/static/readability.css", import.meta.url), "utf8");
const ROUTER_SRC = readFileSync(new URL("../../webapp/static/modules/router.js", import.meta.url), "utf8");

const READ_ONLY_BODIES = [
  "researchBriefBody",
  "researchMapBody",
  "researchSectorsBody",
  "researchEarningsBody",
  "researchFinancingBody",
  "researchCompanyBody",
  "researchScreenerBody",
  "researchFollowingBody",
  "researchEdgeBody",
  "researchGuideBody",
  "researchNotesBody",
  "researchLibraryBody",
];

const RESEARCH_HEADINGS = [
  ["researchBriefSection", "Daily brief"],
  ["researchMapSection", "Measured market map"],
  ["researchSectorsSection", "Sector board"],
  ["researchEarningsSection", "Earnings desk"],
  ["researchFinancingSection", "Financing desk"],
  ["researchCompanySection", "Company file"],
  ["researchScreenerSection", "Screener"],
  ["researchFollowingSection", "Following"],
  ["researchEdgeSection", "Historical discovery dossier and prospective evidence"],
  ["researchGuideSection", "See what changed, open a sector, screen names, then record a view."],
  ["researchNotesSection", "Published view, filing observation, and inside view."],
  ["researchLibrarySection", "A local vault for the files you actually have."],
];

function sectionSlice(sectionId) {
  const start = INDEX_SRC.indexOf(`id="${sectionId}"`);
  assert.notEqual(start, -1, `${sectionId} missing`);
  const next = INDEX_SRC.indexOf("<section ", start + 1);
  const details = INDEX_SRC.indexOf("<details ", start + 1);
  const ends = [next, details].filter((n) => n !== -1);
  const end = ends.length ? Math.min(...ends) : INDEX_SRC.length;
  return INDEX_SRC.slice(start, end);
}

function media860Block() {
  const start = CSS_SRC.indexOf("@media (max-width: 860px)");
  assert.notEqual(start, -1, "860px media query missing");
  return CSS_SRC.slice(start);
}

test("UX-16 Edge rail hint, idle copy, heading, and label name historical and prospective evidence", () => {
  assert.match(INDEX_SRC, /data-research-tab-btn="edge"[\s\S]*?Historical dossier and prospective evidence/);
  assert.match(
    INDEX_SRC,
    /id="researchEdgeSection"[^>]*aria-label="Historical discovery dossier and prospective evidence"/,
  );
  assert.match(INDEX_SRC, /<h2 class="visually-hidden">Historical discovery dossier and prospective evidence<\/h2>/);
  assert.match(
    INDEX_SRC,
    /Open Edge to read the historical discovery dossier and prospective evidence\. Missing files stay missing\./,
  );
  assert.doesNotMatch(INDEX_SRC, /Stored discovery dossier/);
  assert.doesNotMatch(INDEX_SRC, /aria-label="Edge discovery dossier"/);
  assert.doesNotMatch(INDEX_SRC, /Open Edge to read the stored discovery dossier/);
});

test("UX-16 keeps frozen Edge aliases and the Edge tab wiring", () => {
  assert.equal(SECTION_ALIASES.edge, "researchEdgeSection");
  assert.equal(SECTION_ALIASES["research-edge"], "researchEdgeSection");
  assert.equal(SECTION_ALIASES.brief, "researchBriefSection");
  assert.equal(SECTION_ALIASES["research-brief"], "researchBriefSection");
  assert.equal(SECTION_ALIASES.map, "researchMapSection");
  assert.equal(SECTION_ALIASES["research-map"], "researchMapSection");
  assert.equal(SECTION_ALIASES.company, "researchCompanySection");
  assert.match(ROUTER_SRC, /edge: "researchEdgeSection"/);
  assert.match(ROUTER_SRC, /"research-edge": "researchEdgeSection"/);
  assert.match(INDEX_SRC, /data-research-tab-btn="edge"/);
  assert.match(INDEX_SRC, /id="researchEdgeSection"/);
  assert.match(INDEX_SRC, /id="researchDeskSearch"[^>]*role="search"/);
  assert.match(INDEX_SRC, /for="researchDeskSearchInput"/);
});

test("UX-17 read-only Research desk output bodies announce updates politely", () => {
  for (const id of READ_ONLY_BODIES) {
    const re = new RegExp(`id="${id}"[^>]*aria-live="polite"`);
    assert.match(INDEX_SRC, re, `${id} missing aria-live=polite`);
  }
  assert.match(INDEX_SRC, /id="cioBriefingBody"[^>]*aria-live="polite"/);
  assert.match(INDEX_SRC, /id="cioBriefingSection"[^>]*aria-label="CIO briefing"/);
});

test("Research desk sections keep accessible headings", () => {
  for (const [sectionId, heading] of RESEARCH_HEADINGS) {
    const slice = sectionSlice(sectionId);
    assert.match(slice, /<h2[\s>]/, `${sectionId} missing h2`);
    assert.equal(slice.includes(heading), true, `${sectionId} heading text drifted`);
  }
  assert.match(INDEX_SRC, /id="cioBriefingSection"[\s\S]*?<h2 class="cio-briefing-headline">/);
});

test("editorial CSS keeps scoped keyboard focus cues on the read-only Research and Today CIO shell", () => {
  assert.match(CSS_SRC, /body\[data-theme="editorial"\] :focus-visible \{[\s\S]*?outline: 2px solid/);
  assert.match(CSS_SRC, /\.research-desk-rail \.research-tab-btn:focus-visible/);
  assert.match(CSS_SRC, /\.research-desk-map-row:focus-visible/);
  assert.match(CSS_SRC, /\.research-desk-ticker:focus-visible/);
  assert.match(CSS_SRC, /\.research-desk-panel :focus-visible/);
  assert.match(CSS_SRC, /\.cio-briefing :focus-visible/);
  assert.match(
    CSS_SRC,
    /\.cio-briefing :focus-visible \{[\s\S]*?outline: 2px solid var\(--ol-accent\) !important/,
  );
});

test("UX-18 desktop map rows stay four columns; 860px and 390px-like widths collapse them", () => {
  assert.match(
    CSS_SRC,
    /html body\[data-theme="editorial"\] \.research-desk-map-row \{[\s\S]*?grid-template-columns: minmax\(8rem, 1\.2fr\) minmax\(6rem, 2fr\) 5rem minmax\(8rem, 1\.4fr\)/,
  );
  const desktopMinsRem = 8 + 6 + 5 + 8;
  const gapRem = 0.5 * 3;
  const desktopMinPx = (desktopMinsRem + gapRem) * 16;
  assert.equal(desktopMinPx > 390, true, "four-column map mins must overflow a 390px fixture");
  const narrow = media860Block();
  assert.match(narrow, /\.research-desk-map-row \{[\s\S]*?grid-template-columns: minmax\(0, 1fr\)/);
  assert.equal(390 <= 860, true);
});

test("UX-18 scoped table overflow keeps wide desk tables inside the panel", () => {
  assert.match(CSS_SRC, /html body\[data-theme="editorial"\] \.research-desk-panel \{[\s\S]*?overflow-x: auto/);
  assert.match(
    CSS_SRC,
    /html body\[data-theme="editorial"\] \.research-desk-panel > \[id\$="Body"\] \{[\s\S]*?overflow-x: auto/,
  );
  assert.match(CSS_SRC, /html body\[data-theme="editorial"\] \.research-desk-table-wrap \{[\s\S]*?overflow-x: auto/);
  assert.match(
    CSS_SRC,
    /html body\[data-theme="editorial"\] \.research-desk-panel \.research-desk-table \{[\s\S]*?width: max-content/,
  );
  const narrow = media860Block();
  assert.match(narrow, /\.research-desk-panel,[\s\S]*?overflow-x: auto/);
  assert.match(CSS_SRC, /html body\[data-theme="editorial"\] \.research-desk-kpis \{[\s\S]*?grid-template-columns: repeat\(4, minmax\(0, 1fr\)\)/);
  assert.match(narrow, /\.research-desk-kpis \{[\s\S]*?grid-template-columns: repeat\(2, minmax\(0, 1fr\)\)/);
  assert.match(narrow, /\.research-desk-rail \{[\s\S]*?flex-wrap: wrap/);
});

test("wave 3 shell stays read-only and does not add trade controls", () => {
  const edge = sectionSlice("researchEdgeSection");
  assert.doesNotMatch(edge, /<button|<form|data-trade|Approve|Place order/i);
  assert.match(INDEX_SRC, /id="researchNoteForm"/);
  assert.match(INDEX_SRC, /id="researchLibraryForm"/);
});
