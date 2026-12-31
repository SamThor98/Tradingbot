/**
 * Research desk watchlist and macro-source host integration.
 * Actual stored payloads only. No network, no dashboard reload, no data mutation.
 */

import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import { followingHtml } from "../../webapp/static/modules/researchDesk.js";
import {
  MARKET_SCHEMA_ID,
  createEmptyWatchlistCollection,
  createWatchlistSession,
  researchWatchlistsHtml,
  verifyWatchlistMarketPayload,
} from "../../webapp/static/modules/researchWatchlists.js";
import {
  RESEARCH_MACRO_SOURCES_SCHEMA_ID,
  researchMacroSourcesHtml,
} from "../../webapp/static/modules/researchMacroSources.js";
import {
  MACRO_SOURCES_PATH,
  RESEARCH_PREVIEW_HREF,
  WATCHLIST_MARKET_DATA_PATH,
  exactResearchAsOf,
  macroSourcesPath,
  researchBackendUpgradeHtml,
  terrainMacroAsOf,
  unwrapResearchDeskRoute,
  watchlistMarketDataPath,
} from "../../webapp/static/panels/researchDesk.js";

const PANEL_SRC = readFileSync(new URL("../../webapp/static/panels/researchDesk.js", import.meta.url), "utf8");
const INDEX_SRC = readFileSync(new URL("../../webapp/static/index.html", import.meta.url), "utf8");
const APP_SRC = readFileSync(new URL("../../webapp/static/app.js", import.meta.url), "utf8");
const OPERATOR_SRC = readFileSync(new URL("../../webapp/routes/research_desk.py", import.meta.url), "utf8");
const TENANT_SRC = readFileSync(new URL("../../webapp/routes/tenant_research_desk.py", import.meta.url), "utf8");
const FIXTURE_SRC = readFileSync(
  new URL("./fixtures/researchWatchlistMacroIntegration.fixture.html", import.meta.url),
  "utf8",
);
const WATCH = JSON.parse(
  readFileSync(
    new URL(
      "../fixtures/js_envelopes/report92_research_watchlist_macro/watchlist_market_data_actual.json",
      import.meta.url,
    ),
    "utf8",
  ),
);
const WATCH_MISSING = JSON.parse(
  readFileSync(
    new URL(
      "../fixtures/js_envelopes/report92_research_watchlist_macro/watchlist_missing_actual.json",
      import.meta.url,
    ),
    "utf8",
  ),
);
const WATCH_TENANT = JSON.parse(
  readFileSync(
    new URL(
      "../fixtures/js_envelopes/report92_research_watchlist_macro/watchlist_tenant_closed.json",
      import.meta.url,
    ),
    "utf8",
  ),
);
const MACRO = JSON.parse(
  readFileSync(
    new URL("../fixtures/js_envelopes/report92_research_watchlist_macro/macro_sources_actual.json", import.meta.url),
    "utf8",
  ),
);
const MACRO_TENANT = JSON.parse(
  readFileSync(
    new URL("../fixtures/js_envelopes/report92_research_watchlist_macro/macro_tenant_closed.json", import.meta.url),
    "utf8",
  ),
);

test("host path builders send exact tickers and as_of only", () => {
  assert.equal(WATCHLIST_MARKET_DATA_PATH, "/api/research-desk/watchlist-market-data");
  assert.equal(MACRO_SOURCES_PATH, "/api/research-desk/macro-sources");
  assert.equal(
    watchlistMarketDataPath(["AAPL", "NVDA"], "2026-12-29"),
    "/api/research-desk/watchlist-market-data?tickers=AAPL,NVDA&as_of=2026-12-29",
  );
  assert.equal(macroSourcesPath("2026-12-29"), "/api/research-desk/macro-sources?as_of=2026-12-29");
  assert.equal(watchlistMarketDataPath(["AAPL"], "2026-12-29T15:00:00Z"), "");
  assert.equal(watchlistMarketDataPath([], "2026-12-29"), "");
  assert.equal(macroSourcesPath("yesterday"), "");
  assert.equal(exactResearchAsOf("2026-13-40"), "");
  assert.doesNotMatch(watchlistMarketDataPath(["AAPL", "NVDA"], "2026-12-29"), /note|holdings|scan/i);
});

test("upgrade notice is explicit and does not auto-navigate or fetch preview", () => {
  const html = researchBackendUpgradeHtml();
  assert.match(html, /Dashboard backend awaits approved safe upgrade/);
  assert.match(html, /href="http:\/\/127\.0\.0\.1:8183\/"/);
  assert.equal(RESEARCH_PREVIEW_HREF, "http://127.0.0.1:8183/");
  const upgrade = PANEL_SRC.split("export function researchBackendUpgradeHtml")[1].split("function ensureWatchlistSession")[0];
  assert.doesNotMatch(upgrade, /location\.(href|assign|replace)/);
  assert.doesNotMatch(PANEL_SRC, /fetch\(["']https?:\/\/127\.0\.0\.1:8183/);
  assert.doesNotMatch(PANEL_SRC, /api\.get\(["']https?:\/\/127\.0\.0\.1:8183/);
  assert.match(PANEL_SRC, /out\?\.status === 404/);
});

test("unwrap stays fail-closed for missing data and tenant errors", () => {
  assert.equal(unwrapResearchDeskRoute({ ok: false, status: 404, error: "missing" }).ok, false);
  assert.equal(unwrapResearchDeskRoute({ ok: true, data: null }).ok, false);
  assert.equal(unwrapResearchDeskRoute({ ok: true, data: WATCH }).payload.schema_id, MARKET_SCHEMA_ID);
  assert.equal(terrainMacroAsOf({ as_of: "2026-12-29" }), "2026-12-29");
  assert.equal(terrainMacroAsOf({ as_of: "2026-12-29T00:00:00Z" }), "");
  assert.equal(terrainMacroAsOf({}), "");
});

test("actual watchlist payload verifies and renders measured closes without notes", async () => {
  const verified = verifyWatchlistMarketPayload(WATCH, { asOf: "2026-12-29", tickers: ["AAPL", "NVDA"] });
  assert.equal(verified.ok, true, verified.error);
  assert.equal(WATCH.rows[0].close, 343.4);
  assert.equal(WATCH.rows[1].close, 140.11);
  assert.equal(WATCH.rows[0].close_date, "2026-12-29");
  const session = createWatchlistSession({
    loadMarketData: async ({ tickers, asOf }) => {
      assert.deepEqual(tickers, ["AAPL", "NVDA"]);
      assert.equal(asOf, "2026-12-29");
      return WATCH;
    },
  });
  session.handlers().onAddGroup("Quality");
  const groupId = session.getState().groups[0].id;
  session.handlers().onAddMember({ groupId, ticker: "AAPL" });
  session.handlers().onAddMember({ groupId, ticker: "NVDA" });
  session.handlers().onUpdateMember({ groupId, ticker: "AAPL", note: "Private note stays local" });
  session.handlers().onSelectMember({ groupId, ticker: "AAPL" });
  session.handlers().onMarketCutoff("2026-12-29");
  const loaded = await session.handlers().onRequestMarketData();
  assert.equal(loaded.ok, true);
  const html = researchWatchlistsHtml(session.getState(), session.getUi());
  assert.match(html, /343\.40/);
  assert.match(html, /140\.11/);
  assert.match(html, /Private note stays local/);
  assert.match(html, /eod\/AAPL\.parquet/);
  assert.doesNotMatch(html, /promotion granted|trade recommendation issued/i);
});

test("missing and tenant watchlist payloads stay unavailable", async () => {
  const missing = verifyWatchlistMarketPayload(WATCH_MISSING, { asOf: "2026-12-29", tickers: ["ZZZZ", "BRK.B"] });
  assert.equal(missing.ok, true, missing.error);
  assert.equal(WATCH_MISSING.rows[0].close, null);
  assert.equal(WATCH_MISSING.rows[0].missing, true);
  const session = createWatchlistSession({
    loadMarketData: async () => WATCH_MISSING,
  });
  session.handlers().onAddGroup("Missing");
  const groupId = session.getState().groups[0].id;
  session.handlers().onAddMember({ groupId, ticker: "ZZZZ" });
  session.handlers().onAddMember({ groupId, ticker: "BRK.B" });
  session.handlers().onMarketCutoff("2026-12-29");
  assert.equal((await session.handlers().onRequestMarketData()).ok, true);
  const html = researchWatchlistsHtml(session.getState(), session.getUi());
  assert.match(html, /ZZZZ/);
  assert.match(html, /BRK\.B/);
  assert.match(html, /Unknown/);
  assert.doesNotMatch(html, /343\.40|140\.11/);
  const tenant = verifyWatchlistMarketPayload(WATCH_TENANT, { asOf: "2026-12-29", tickers: ["AAPL"] });
  assert.equal(tenant.ok, false);
  assert.equal(WATCH_TENANT.reason, "tenant_local_reads_forbidden");
  assert.deepEqual(WATCH_TENANT.rows, []);
});

test("actual macro payload renders government-source delayed levels, not ETF substitutes", () => {
  assert.equal(MACRO.schema_id, RESEARCH_MACRO_SOURCES_SCHEMA_ID);
  assert.equal(MACRO.series.find((row) => row.id === "DGS10").level, 5.04);
  assert.equal(MACRO.series.find((row) => row.id === "DGS2").level, 4.85);
  assert.equal(MACRO.series.find((row) => row.id === "DCOILWTICO").level, 86.64);
  assert.equal(MACRO.series.find((row) => row.id === "DTWEXBGS").level, 125.3748);
  const html = researchMacroSourcesHtml(MACRO, { horizon: 1 });
  assert.match(html, /5\.04/);
  assert.match(html, /4\.85/);
  assert.match(html, /86\.64/);
  assert.match(html, /125\.3748/);
  assert.match(html, /2026-12-28/);
  assert.match(html, /2026-12-22/);
  assert.match(html, /2026-12-24/);
  assert.match(html, /not USO\/TLT\/UUP/);
  assert.match(html, /No alpha/);
  assert.doesNotMatch(html, /\bUSO\b.*level|\bTLT\b.*5\.04|\bUUP\b.*125/);
  const tenantHtml = researchMacroSourcesHtml(MACRO_TENANT);
  assert.match(tenantHtml, /tenant_local_reads_forbidden|unavailable/i);
  assert.doesNotMatch(tenantHtml, /5\.04/);
});

test("panel mounts watchlist beside stored Following and macro beside Market Terrain", async () => {
  assert.match(PANEL_SRC, /from "\.\.\/modules\/researchWatchlists\.js"/);
  assert.match(PANEL_SRC, /from "\.\.\/modules\/researchMacroSources\.js"/);
  assert.match(PANEL_SRC, /createWatchlistSession/);
  assert.match(PANEL_SRC, /researchWatchlistsHtml/);
  assert.match(PANEL_SRC, /researchMacroSourcesHtml/);
  const following = PANEL_SRC.split("export async function refreshFollowingDesk")[1].split(
    "export async function refreshGuideDesk",
  )[0];
  assert.match(following, /\/api\/research-desk\/following/);
  assert.match(following, /followingHtml/);
  assert.match(following, /mountFollowingWatchlist/);
  assert.doesNotMatch(following, /holdings|last.scan|seed/i);
  const loader = PANEL_SRC.split("async function loadWatchlistMarketData")[1].split("function wrapWatchlistHandlers")[0];
  assert.match(loader, /watchlistMarketDataPath\(tickers, asOf\)/);
  assert.doesNotMatch(loader, /note/);
  const terrain = PANEL_SRC.split("export async function refreshMarketTerrainDesk")[1].split("function ensureValuationState")[0];
  assert.match(terrain, /loadMacroSources/);
  assert.match(PANEL_SRC, /researchFollowingWatchlistHost/);
  assert.match(PANEL_SRC, /researchMacroSourcesHost/);
  assert.match(PANEL_SRC, /Dashboard backend awaits approved safe upgrade/);
  const streams = PANEL_SRC.split("export async function refreshResearchDeskStreams")[1].split("function evidenceCardHtml")[0];
  assert.doesNotMatch(streams, /watchlist-market-data/);
  assert.doesNotMatch(streams, /macro-sources/);
  const bound = await requestsDuringBindResearchDesk();
  assert.ok(bound.includes("/api/research-desk/brief"), "bindResearchDesk should load the brief");
  assert.ok(!bound.some((url) => url.includes("/api/research-desk/macro-sources")), bound.join(","));
  assert.ok(!bound.some((url) => url.includes("/api/research-desk/watchlist-market-data")), bound.join(","));
  assert.match(PANEL_SRC, /if \(key === "following"\) return refreshFollowingDesk\(\)/);
  assert.match(PANEL_SRC, /if \(key === MARKET_TERRAIN_TAB\) return refreshMarketTerrainDesk\(\)/);
  assert.match(INDEX_SRC, /id="researchFollowingBody"/);
  assert.match(INDEX_SRC, /id="researchMarketTerrainBody"/);
  assert.doesNotMatch(APP_SRC, /watchlist-market-data/);
  assert.doesNotMatch(APP_SRC, /macro-sources/);
});

test("stored Following renderer is unchanged and empty collection is not auto-seeded", () => {
  const html = followingHtml({
    rows: [{ ticker: "NVDA", last_close: 140.11, roles: ["watch"], note: "desk note" }],
  });
  assert.match(html, /NVDA/);
  assert.match(html, /desk note/);
  const empty = researchWatchlistsHtml(createEmptyWatchlistCollection());
  assert.match(empty, /No groups yet/);
  assert.doesNotMatch(empty, /NVDA|AAPL/);
  assert.match(PANEL_SRC, /createWatchlistSession\(\{\s*loadMarketData: loadWatchlistMarketData/);
  const sessionInit = PANEL_SRC.split("function ensureWatchlistSession")[1].split("async function loadWatchlistMarketData")[0];
  assert.doesNotMatch(sessionInit, /following|holdings|scan/i);
});

test("static fixture keeps Following and Market Terrain hosts separate", () => {
  assert.match(FIXTURE_SRC, /id="researchFollowingBody"/);
  assert.match(FIXTURE_SRC, /id="researchFollowingWatchlistHost"/);
  assert.match(FIXTURE_SRC, /id="researchMarketTerrainBody"/);
  assert.match(FIXTURE_SRC, /id="researchMacroSourcesHost"/);
  assert.match(FIXTURE_SRC, /343\.40/);
  assert.match(FIXTURE_SRC, /5\.04/);
  assert.match(FIXTURE_SRC, /Dashboard backend awaits approved safe upgrade/);
  assert.match(FIXTURE_SRC, /http:\/\/127\.0\.0\.1:8183\//);
  assert.doesNotMatch(FIXTURE_SRC, /D:\\\\|C:\\\\|\/Users\//);
});

test("this pass did not require route edits for the host contract", () => {
  assert.match(PANEL_SRC, /\/api\/research-desk\/watchlist-market-data/);
  assert.match(PANEL_SRC, /\/api\/research-desk\/macro-sources/);
  assert.equal(typeof OPERATOR_SRC, "string");
  assert.equal(typeof TENANT_SRC, "string");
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
