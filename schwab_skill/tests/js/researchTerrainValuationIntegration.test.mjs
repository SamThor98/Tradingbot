/**
 * Research Market Terrain and Valuation integration contract.
 * Offline HTML/JS only. No network, no dashboard reload.
 */

import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import { SECTION_ALIASES, RESEARCH_CANONICAL_SECTION_IDS, resolveSectionAlias } from "../../webapp/static/modules/router.js";
import {
  DEFAULT_RESEARCH_TAB,
  normalizeResearchTab,
  researchTabForSection,
} from "../../webapp/static/modules/researchTabs.js";
import {
  bindMarketTerrain,
  buildMarketTerrainExport,
  marketTerrainHtml,
} from "../../webapp/static/modules/marketTerrain.js";
import {
  bindValuationWorkbook,
  createBlankWorkbookSet,
  downloadWorkbookSet,
  reduceValuationWorkbook,
  valuationWorkbookHtml,
} from "../../webapp/static/modules/valuationWorkbook.js";
import {
  acceptValuationPrefillResponse,
  applyValuationPrefillIfCurrent,
  beginValuationPrefillRequest,
  canApplyValuationPrefill,
  createValuationPrefillHostState,
  invalidateValuationPrefillHost,
  safePrefillApplyFieldIds,
} from "../../webapp/static/panels/researchDesk.js";

const INDEX_SRC = readFileSync(new URL("../../webapp/static/index.html", import.meta.url), "utf8");
const TABS_SRC = readFileSync(new URL("../../webapp/static/modules/researchTabs.js", import.meta.url), "utf8");
const ROUTER_SRC = readFileSync(new URL("../../webapp/static/modules/router.js", import.meta.url), "utf8");
const PANEL_SRC = readFileSync(new URL("../../webapp/static/panels/researchDesk.js", import.meta.url), "utf8");
const OPERATOR_SRC = readFileSync(new URL("../../webapp/routes/research_desk.py", import.meta.url), "utf8");
const TENANT_SRC = readFileSync(new URL("../../webapp/routes/tenant_research_desk.py", import.meta.url), "utf8");
const APP_SRC = readFileSync(new URL("../../webapp/static/app.js", import.meta.url), "utf8");

const TERRAIN_ALIASES = Object.freeze({
  terrain: "researchMarketTerrainSection",
  "market-sandbox": "researchMarketTerrainSection",
  "research-terrain": "researchMarketTerrainSection",
});

const VALUATION_ALIASES = Object.freeze({
  valuation: "researchValuationWorkbookSection",
  "valuation-workbooks": "researchValuationWorkbookSection",
  "research-valuation": "researchValuationWorkbookSection",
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

test("terrain and valuation aliases resolve to the new hosts", () => {
  for (const [alias, target] of Object.entries({ ...TERRAIN_ALIASES, ...VALUATION_ALIASES })) {
    assert.equal(SECTION_ALIASES[alias], target, alias);
    assert.equal(resolveSectionAlias(alias), target, alias);
    assert.equal(resolveSectionAlias(alias.toUpperCase()), target, alias);
  }
  assert.equal(SECTION_ALIASES.sources, "researchSourceCoverageSection");
  assert.equal(SECTION_ALIASES["research-guide"], "researchGuideSection");
  assert.equal(SECTION_ALIASES.pricing, "pricingModelSection");
  assert.equal(DEFAULT_RESEARCH_TAB, "portfolio");
  assert.equal(RESEARCH_CANONICAL_SECTION_IDS.includes("researchMarketTerrainSection"), true);
  assert.equal(RESEARCH_CANONICAL_SECTION_IDS.includes("researchValuationWorkbookSection"), true);
});

test("Market Terrain and Valuation sit after Guide with tab semantics", () => {
  const nav = navSlice();
  const keys = tabKeys(nav);
  assert.equal(keys.indexOf("sources") + 1, keys.indexOf("guide"));
  assert.equal(keys.indexOf("guide") + 1, keys.indexOf("terrain"));
  assert.equal(keys.indexOf("terrain") + 1, keys.indexOf("valuation"));
  assert.match(nav, /data-research-tab-btn="terrain"[^>]*role="tab"|role="tab"[^>]*data-research-tab-btn="terrain"/);
  assert.match(nav, /data-research-tab-btn="valuation"[^>]*role="tab"|role="tab"[^>]*data-research-tab-btn="valuation"/);
  assert.match(nav, /data-research-tab-btn="terrain"[^>]*aria-selected="false"/);
  assert.match(nav, /data-research-tab-btn="valuation"[^>]*tabindex="-1"/);
  assert.match(nav, /<span class="research-tab-label">Market Terrain<\/span>/);
  assert.match(nav, /<span class="research-tab-label">Valuation<\/span>/);
  assert.match(TABS_SRC, /ArrowLeft/);
  assert.match(TABS_SRC, /ArrowRight/);
  assert.match(TABS_SRC, /btn\.tabIndex = active \? 0 : -1/);
});

test("hosts, idle copy, CSS links, and Quick Check pricing stay present", () => {
  const terrain = sectionSlice("researchMarketTerrainSection");
  const valuation = sectionSlice("researchValuationWorkbookSection");
  assert.match(
    INDEX_SRC,
    /id="researchMarketTerrainSection"[^>]*class="[^"]*research-tab-hidden[^"]*"[^>]*data-async-state="idle"/,
  );
  assert.match(
    INDEX_SRC,
    /id="researchValuationWorkbookSection"[^>]*class="[^"]*research-tab-hidden[^"]*"[^>]*data-async-state="idle"/,
  );
  assert.match(terrain, /id="researchMarketTerrainBody"[^>]*aria-live="polite"/);
  assert.match(valuation, /id="researchValuationWorkbookBody"[^>]*aria-live="polite"/);
  assert.match(terrain, /Open Market Terrain to load cached sector ETF moves versus SPY/);
  assert.match(valuation, /Demo figures load only after an explicit click/);
  assert.doesNotMatch(terrain, /data-trade|Approve|Place order/i);
  assert.doesNotMatch(valuation, /data-trade|Approve|Place order/i);
  const readability = INDEX_SRC.indexOf('href="/static/readability.css?v=__APP_VERSION__"');
  const sourcesCss = INDEX_SRC.indexOf('href="/static/researchSourceCoverage.css?v=__APP_VERSION__"');
  const terrainCss = INDEX_SRC.indexOf('href="/static/marketTerrain.css?v=__APP_VERSION__"');
  const valuationCss = INDEX_SRC.indexOf('href="/static/valuationWorkbook.css?v=__APP_VERSION__"');
  assert.equal(readability < sourcesCss, true);
  assert.equal(sourcesCss < terrainCss, true);
  assert.equal(terrainCss < valuationCss, true);
  assert.equal(researchTabForSection("researchMarketTerrainSection"), "terrain");
  assert.equal(researchTabForSection("researchValuationWorkbookSection"), "valuation");
  assert.equal(normalizeResearchTab("market-sandbox"), "terrain");
  assert.equal(normalizeResearchTab("research-terrain"), "terrain");
  assert.equal(normalizeResearchTab("valuation-workbooks"), "valuation");
  assert.equal(normalizeResearchTab("research-valuation"), "valuation");
  assert.match(TABS_SRC, /terrain: \["researchMarketTerrainSection"\]/);
  assert.match(TABS_SRC, /valuation: \["researchValuationWorkbookSection"\]/);
  assert.match(ROUTER_SRC, /"market-sandbox": "researchMarketTerrainSection"/);
  assert.match(ROUTER_SRC, /"valuation-workbooks": "researchValuationWorkbookSection"/);
  assert.match(INDEX_SRC, /id="pricingModelSection"/);
  assert.doesNotMatch(APP_SRC, /researchMarketTerrainSection/);
  assert.doesNotMatch(APP_SRC, /researchValuationWorkbookSection/);
});

test("panel loads the new tabs only when active and keeps local scenario/export/prefill review", async () => {
  assert.match(PANEL_SRC, /marketTerrainHtml/);
  assert.match(PANEL_SRC, /bindMarketTerrain/);
  assert.match(PANEL_SRC, /buildMarketTerrainExport/);
  assert.match(PANEL_SRC, /valuationWorkbookHtml/);
  assert.match(PANEL_SRC, /bindValuationWorkbook/);
  assert.match(PANEL_SRC, /createBlankWorkbookSet/);
  assert.match(PANEL_SRC, /reduceValuationWorkbook/);
  assert.match(PANEL_SRC, /downloadWorkbookSet/);
  assert.match(PANEL_SRC, /if \(key === MARKET_TERRAIN_TAB\) return refreshMarketTerrainDesk\(\)/);
  assert.match(PANEL_SRC, /if \(key === VALUATION_TAB\) return refreshValuationWorkbookDesk\(\)/);
  const bound = await requestsDuringBindResearchDesk();
  assert.ok(bound.includes("/api/research-desk/brief"), "bindResearchDesk should load the brief");
  assert.ok(!bound.some((url) => url.includes("/api/research-desk/market-terrain")), bound.join(","));
  assert.ok(!bound.some((url) => url.includes("/api/research-desk/valuation-prefill")), bound.join(","));
  const streams = PANEL_SRC.split("export async function refreshResearchDeskStreams")[1].split("export function bindResearchDesk")[0];
  assert.doesNotMatch(streams, /terrain/);
  assert.doesNotMatch(streams, /valuation/);
  const terrain = PANEL_SRC.split("export async function refreshMarketTerrainDesk")[1].split("function ensureValuationState")[0];
  assert.match(terrain, /_terrainGen/);
  assert.match(terrain, /if \(gen !== _terrainGen\) return null/);
  assert.match(PANEL_SRC, /\/api\/research-desk\/market-terrain/);
  assert.match(PANEL_SRC, /function terrainPath\(/);
  assert.match(terrain, /retryNoticeHtml/);
  assert.match(PANEL_SRC, /onSandboxApply/);
  assert.match(PANEL_SRC, /buildMarketTerrainExport/);
  assert.match(PANEL_SRC, /new Blob/);
  const valuation = PANEL_SRC.split("export async function refreshValuationWorkbookDesk")[1].split("export async function refreshResearchDeskStreams")[0];
  assert.match(PANEL_SRC, /createBlankWorkbookSet/);
  assert.match(PANEL_SRC, /function ensureValuationState/);
  assert.doesNotMatch(valuation, /createDemoWorkbookSet/);
  assert.doesNotMatch(valuation, /localStorage/);
  assert.match(PANEL_SRC, /onLoadDemo/);
  assert.match(PANEL_SRC, /onImportConfirm/);
  assert.match(PANEL_SRC, /onPrefillRequest/);
  assert.match(PANEL_SRC, /onPrefillApply/);
  assert.match(PANEL_SRC, /prefillSelected:/);
  assert.match(PANEL_SRC, /selected: \{\}/);
  assert.match(PANEL_SRC, /\/api\/research-desk\/valuation-prefill/);
  assert.match(PANEL_SRC, /type: "prefillApply"/);
  const request = PANEL_SRC.split("export async function requestValuationPrefillCandidates")[1].split("export async function refreshValuationWorkbookDesk")[0];
  assert.doesNotMatch(request, /prefillApply/);
  assert.doesNotMatch(request, /reduceValuationWorkbook/);
  assert.match(request, /beginValuationPrefillRequest/);
  assert.match(request, /acceptValuationPrefillResponse/);
  assert.match(request, /selectedId: _valuationState.selectedId/);
  assert.match(PANEL_SRC, /invalidateValuationPrefillPreview/);
  assert.match(PANEL_SRC, /onSelectCompany\(id\) \{\s*_valuationState = reduceValuationWorkbook\(_valuationState, \{ type: "select", id \}\);\s*invalidateValuationPrefillPreview\(\);/);
  assert.match(PANEL_SRC, /onAddCompany\(\) \{\s*_valuationState = reduceValuationWorkbook\(_valuationState, \{ type: "add" \}\);\s*invalidateValuationPrefillPreview\(\);/);
  assert.match(PANEL_SRC, /onRemoveCompany\(\) \{\s*_valuationState = reduceValuationWorkbook\(_valuationState, \{ type: "remove", id: _valuationState.selectedId \}\);\s*invalidateValuationPrefillPreview\(\);/);
  assert.match(PANEL_SRC, /onLoadDemo\(\) \{\s*_valuationState = reduceValuationWorkbook\(_valuationState, \{ type: "loadDemo" \}\);\s*invalidateValuationPrefillPreview\(\);/);
  assert.match(PANEL_SRC, /onLoadBlank\(\) \{[\s\S]*invalidateValuationPrefillPreview\(\{ keepInputs: false \}\);/);
  assert.match(PANEL_SRC, /onImportConfirm\(\) \{[\s\S]*invalidateValuationPrefillPreview\(\);/);
  assert.match(PANEL_SRC, /onPrefillCancel\(\) \{\s*invalidateValuationPrefillPreview\(\);/);
  assert.match(PANEL_SRC, /companyId: event\?\.companyId/);
  assert.match(PANEL_SRC, /data-vw-selected/);
});

function measuredPrefillPayload({ ticker = "NVDA", asOf = "2026-12-29", revenue = 12 } = {}) {
  return {
    schema_id: "valuation_workbook_sources_v1",
    ticker,
    as_of: asOf,
    status: "ok",
    share_price_basis: { mismatch: true, reason: "cover_page_shares_and_split_adjusted_close_are_not_certified_equivalent" },
    host_apply: {
      automatic_workbook_write: false,
      share_auto_apply: false,
      other_claims_auto_apply: false,
      blocked_fields: ["coverShares", "dilutedSharesWeightedAverage", "otherClaims"],
    },
    candidates: {
      baseRevenue: {
        status: "measured",
        value: revenue,
        auto_apply: true,
        applicable: true,
        provenance: { tag: "Revenues", end: "2026-01-25", filed: "2026-02-25", accn: "0001045810-26-000021" },
      },
      coverShares: {
        status: "measured",
        value: 24.3,
        auto_apply: false,
        applicable: true,
        apply_block_reason: "share_price_basis_mismatch",
      },
      dilutedSharesWeightedAverage: {
        status: "measured",
        value: 24.514,
        auto_apply: false,
        applicable: true,
      },
      otherClaims: { status: "unmeasured", auto_apply: false, applicable: false },
    },
  };
}

test("prefill request records target and delayed responses cannot land on another company", () => {
  let host = createValuationPrefillHostState("co1");
  host = beginValuationPrefillRequest(host, { ticker: "nvda", asOf: "2026-12-29", selectedId: "co1" });
  assert.equal(host.loading, true);
  assert.equal(host.payload, null);
  assert.deepEqual(host.target, { selectedId: "co1", ticker: "NVDA", asOf: "2026-12-29", gen: 1 });
  const delayedGen = host.gen;
  const delayedPayload = measuredPrefillPayload();
  host = { ...host, selectedId: "co2" };
  host = invalidateValuationPrefillHost(host);
  assert.equal(host.payload, null);
  assert.equal(host.target, null);
  host = acceptValuationPrefillResponse(host, {
    gen: delayedGen,
    payload: delayedPayload,
    selectedId: "co2",
    ok: true,
  });
  assert.equal(host.payload, null);
  assert.equal(host.target, null);
  assert.equal(host.loading, false);
});

test("prefill response requires matching ticker, as-of date, and current selected company", () => {
  let host = createValuationPrefillHostState("co1");
  host = beginValuationPrefillRequest(host, { ticker: "NVDA", asOf: "2026-12-29", selectedId: "co1" });
  const staleTicker = acceptValuationPrefillResponse(host, {
    gen: host.gen,
    payload: measuredPrefillPayload({ ticker: "AAPL" }),
    selectedId: "co1",
    ok: true,
  });
  assert.equal(staleTicker.payload, null);
  assert.match(staleTicker.error, /did not match the requested ticker and as-of date/);
  const staleDate = acceptValuationPrefillResponse(host, {
    gen: host.gen,
    payload: measuredPrefillPayload({ asOf: "2026-12-28" }),
    selectedId: "co1",
    ok: true,
  });
  assert.equal(staleDate.payload, null);
  const wrongCompany = acceptValuationPrefillResponse(host, {
    gen: host.gen,
    payload: measuredPrefillPayload(),
    selectedId: "co2",
    ok: true,
  });
  assert.equal(wrongCompany.payload, null);
  assert.equal(wrongCompany.target, null);
  const accepted = acceptValuationPrefillResponse(host, {
    gen: host.gen,
    payload: measuredPrefillPayload(),
    selectedId: "co1",
    ok: true,
  });
  assert.equal(accepted.payload.ticker, "NVDA");
  assert.equal(accepted.payload.as_of, "2026-12-29");
  assert.equal(accepted.payload.candidates.baseRevenue.provenance.tag, "Revenues");
  assert.equal(accepted.payload.candidates.baseRevenue.provenance.end, "2026-01-25");
  assert.equal(accepted.loading, false);
});

test("invalid prefill request and cancel invalidate the prior generation", () => {
  let host = createValuationPrefillHostState("co1");
  host = beginValuationPrefillRequest(host, { ticker: "NVDA", asOf: "2026-12-29", selectedId: "co1" });
  const priorGen = host.gen;
  host = beginValuationPrefillRequest(host, { ticker: "", asOf: "2026-12-29", selectedId: "co1" });
  assert.equal(host.gen, priorGen + 1);
  assert.equal(host.payload, null);
  assert.equal(host.target, null);
  assert.equal(host.loading, false);
  assert.match(host.error, /allowlisted ticker/);
  host = acceptValuationPrefillResponse(host, {
    gen: priorGen,
    payload: measuredPrefillPayload(),
    selectedId: "co1",
    ok: true,
  });
  assert.equal(host.payload, null);
  host = beginValuationPrefillRequest(host, { ticker: "NVDA", asOf: "2026-12-29", selectedId: "co1" });
  host = acceptValuationPrefillResponse(host, {
    gen: host.gen,
    payload: measuredPrefillPayload(),
    selectedId: "co1",
    ok: true,
  });
  const previewGen = host.gen;
  host = invalidateValuationPrefillHost(host);
  assert.equal(host.gen, previewGen + 1);
  assert.equal(host.payload, null);
  assert.equal(host.target, null);
  host = acceptValuationPrefillResponse(host, {
    gen: previewGen,
    payload: measuredPrefillPayload(),
    selectedId: "co1",
    ok: true,
  });
  assert.equal(host.payload, null);
});

test("explicit apply matches company, ticker, and as-of and keeps actuals and shares", () => {
  let host = createValuationPrefillHostState("co1");
  host = beginValuationPrefillRequest(host, { ticker: "NVDA", asOf: "2026-12-29", selectedId: "co1" });
  host = acceptValuationPrefillResponse(host, {
    gen: host.gen,
    payload: measuredPrefillPayload({ revenue: 18 }),
    selectedId: "co1",
    ok: true,
  });
  assert.equal(
    canApplyValuationPrefill(host, { companyId: "co1", selectedId: "co1", payload: host.payload }),
    true,
  );
  assert.equal(
    canApplyValuationPrefill(host, { companyId: "co2", selectedId: "co1", payload: host.payload }),
    false,
  );
  assert.equal(
    canApplyValuationPrefill(host, { companyId: "co1", selectedId: "co2", payload: host.payload }),
    false,
  );
  assert.deepEqual(
    safePrefillApplyFieldIds(host.payload, ["baseRevenue", "coverShares", "dilutedSharesWeightedAverage", "otherClaims"]),
    ["baseRevenue"],
  );

  let blank = createBlankWorkbookSet();
  const applied = applyValuationPrefillIfCurrent({
    host,
    state: blank,
    companyId: "co1",
    fieldIds: ["baseRevenue", "coverShares", "dilutedSharesWeightedAverage"],
  });
  assert.equal(applied.applied, true);
  const company = applied.state.companies.find((row) => row.id === "co1");
  assert.equal(company.draft.actuals.baseRevenue, 18);
  assert.equal(company.draft.actuals.dilutedShares, null);
  assert.equal(company.fieldMeta["actuals.baseRevenue"], "local_measured");

  const staleApply = applyValuationPrefillIfCurrent({
    host,
    state: applied.state,
    companyId: "co2",
    fieldIds: ["baseRevenue"],
  });
  assert.equal(staleApply.applied, false);
  assert.equal(staleApply.reason, "stale_prefill_target");

  blank = reduceValuationWorkbook(createBlankWorkbookSet(), {
    type: "field",
    companyId: "co1",
    path: "actuals.baseRevenue",
    raw: "9",
  });
  const kept = applyValuationPrefillIfCurrent({
    host,
    state: blank,
    companyId: "co1",
    fieldIds: ["baseRevenue"],
  });
  assert.equal(kept.applied, true);
  assert.equal(kept.state.companies.find((row) => row.id === "co1").draft.actuals.baseRevenue, 9);
});

test("exported renderers keep blank workbook default and local terrain export", () => {
  const blank = createBlankWorkbookSet();
  const html = valuationWorkbookHtml(blank, {});
  assert.match(html, /Start blank workbook/);
  assert.match(html, /Untitled company|Unknown/);
  assert.doesNotMatch(html, /Northline Kilnworks/);
  const demo = reduceValuationWorkbook(blank, { type: "loadDemo" });
  assert.match(valuationWorkbookHtml(demo, {}), /Northline Kilnworks|ILLUSTRATIVE/);
  assert.equal(typeof bindValuationWorkbook, "function");
  assert.equal(typeof downloadWorkbookSet, "function");

  const terrainHtml = marketTerrainHtml({ status: "unavailable", reason: "tenant_scope_required", authorized: false }, { horizon: 1 });
  assert.match(terrainHtml, /Unknown|unavailable|Unavailable/i);
  const exported = buildMarketTerrainExport(
    { schema_id: "market_terrain_v1", status: "ok", horizon_sessions: 1, sectors: [], themes: [] },
    { exportKind: "measured", horizon: 1 },
  );
  assert.equal(exported.kind, "measured");
  assert.equal(typeof bindMarketTerrain, "function");
});

test("operator and tenant route contracts stay isolated", () => {
  assert.match(OPERATOR_SRC, /\/api\/research-desk\/market-terrain/);
  assert.match(OPERATOR_SRC, /\/api\/research-desk\/valuation-prefill/);
  assert.match(OPERATOR_SRC, /operator_market_terrain_scope/);
  assert.match(OPERATOR_SRC, /include_themes=True/);
  assert.match(TENANT_SRC, /build_market_terrain_payload\(cutoff, audience="tenant"/);
  assert.match(TENANT_SRC, /assemble_valuation_prefill\(symbol, cutoff, None, audience="tenant"\)/);
  assert.doesNotMatch(TENANT_SRC, /operator_market_terrain_scope/);
  assert.doesNotMatch(TENANT_SRC, /operator_valuation_prefill_scope/);
  assert.doesNotMatch(TENANT_SRC, /operator_research_source_scope/);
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
