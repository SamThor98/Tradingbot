import test from "node:test";
import assert from "node:assert/strict";

import {
  NAV_GROUPS,
  PANEL_HELP,
  SECTION_REDIRECTS,
  inferGroupFromLocation,
  normalizeTicker,
  redirectSectionAlias,
} from "../../webapp/static/modules/platformNav.js";
import { SECTION_ALIASES } from "../../webapp/static/modules/router.js";

test("platform nav exposes the nine research-platform groups", () => {
  assert.deepEqual(
    NAV_GROUPS.map((group) => group.id),
    ["home", "ticker", "research", "ideas", "journal", "data", "intel", "lab", "system"],
  );
  for (const group of NAV_GROUPS) {
    assert.ok(group.landing, `${group.id} missing landing`);
    assert.ok(group.destinations.length >= 2, `${group.id} needs two-click destinations`);
  }
});

test("every destination is reachable from its group landing", () => {
  const ids = new Set(NAV_GROUPS.flatMap((group) => [group.landing, ...group.destinations.map((d) => d.id)]));
  for (const required of [
    "decisionInboxSection",
    "osHome",
    "researchCompanySection",
    "researchEdgeSection",
    "scanSection",
    "osJournal",
    "filingIntelSection",
    "backtestSection",
    "workflowPrimary",
    "themeStage2Section",
    "governmentNewsSection",
    "threeMindsPaperSection",
  ]) {
    assert.equal(ids.has(required), true, `missing destination ${required}`);
  }
});

test("ticker normalization fail-closes invalid symbols", () => {
  assert.equal(normalizeTicker(" aapl "), "AAPL");
  assert.equal(normalizeTicker("BRK.B"), "BRK.B");
  assert.equal(normalizeTicker(""), "");
  assert.equal(normalizeTicker("not a ticker"), "");
  assert.equal(normalizeTicker("<script>"), "");
});

test("redundant sector and mover aliases redirect to the kept panels", () => {
  assert.equal(SECTION_REDIRECTS.sectors, "researchSectorsSection");
  assert.equal(SECTION_REDIRECTS.movers, "researchScreenerSection");
  assert.equal(redirectSectionAlias("sectors"), "researchSectorsSection");
  assert.equal(SECTION_ALIASES.sectors, "researchSectorsSection");
  assert.equal(SECTION_ALIASES.movers, "researchScreenerSection");
});

test("group inference prefers hash destinations over the raw screen", () => {
  assert.equal(inferGroupFromLocation({ screen: "operations", hash: "#scanSection" }), "ideas");
  assert.equal(inferGroupFromLocation({ screen: "backtest", hash: "#osJournal" }), "journal");
  assert.equal(inferGroupFromLocation({ screen: "research", researchTab: "company" }), "ticker");
  assert.equal(inferGroupFromLocation({ screen: "research", researchTab: "sources" }), "data");
  assert.equal(inferGroupFromLocation({ screen: "diagnostics" }), "system");
  assert.equal(inferGroupFromLocation({ screen: "intel" }), "intel");
  assert.equal(inferGroupFromLocation({ screen: "research", screenParam: "ticker" }), "ticker");
  assert.equal(inferGroupFromLocation({ screen: "operations", screenParam: "ideas" }), "ideas");
  assert.equal(inferGroupFromLocation({ screen: "research", hash: "#researchFinancingSection" }), "data");
});

test("every major panel has a one-line thesis help string", () => {
  for (const id of [
    "decisionInboxSection",
    "researchCompanySection",
    "researchEdgeSection",
    "scanSection",
    "osJournal",
    "filingIntelSection",
    "healthRibbon",
  ]) {
    assert.equal(typeof PANEL_HELP[id], "string");
    assert.ok(PANEL_HELP[id].length > 20, `${id} help is too short`);
  }
});
