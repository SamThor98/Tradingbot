/**
 * Cached descriptive screener host integration.
 * Actual stored route payload only. No network, no dashboard reload, no data mutation.
 */

import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import {
  CACHED_SCREENER_FIXED_AS_OF,
  CACHED_SCREENER_PATH,
  CACHED_SCREENER_SCHEMA,
  RESEARCH_CACHED_SCREENER_CSS_HREF,
  bindCachedScreener,
  cachedScreenerPath,
  cachedScreenerRows,
  cachedScreenerUpgradeHtml,
  classifyCachedScreenerPayload,
  csvCell,
  defaultCachedScreenerUi,
  evaluateCachedScreener,
  exportCachedScreener,
  paginateCachedMatches,
  reduceCachedScreenerUi,
  renderCachedScreener,
} from "../../webapp/static/modules/researchCachedScreener.js";

const PANEL_SRC = readFileSync(new URL("../../webapp/static/panels/researchDesk.js", import.meta.url), "utf8");
const MODULE_SRC = readFileSync(new URL("../../webapp/static/modules/researchCachedScreener.js", import.meta.url), "utf8");
const CSS_SRC = readFileSync(new URL("../../webapp/static/researchCachedScreener.css", import.meta.url), "utf8");
const APP_SRC = readFileSync(new URL("../../webapp/static/app.js", import.meta.url), "utf8");
const INDEX_SRC = readFileSync(new URL("../../webapp/static/index.html", import.meta.url), "utf8");
const ACTUAL = JSON.parse(
  readFileSync(
    new URL("../fixtures/js_envelopes/report97_cached_screener_redteam/cached_screener_actual.json", import.meta.url),
    "utf8",
  ),
);
const TENANT = JSON.parse(
  readFileSync(
    new URL("../fixtures/js_envelopes/report97_cached_screener_redteam/cached_screener_tenant_closed.json", import.meta.url),
    "utf8",
  ),
);
const INVALID = JSON.parse(
  readFileSync(
    new URL("../fixtures/js_envelopes/report97_cached_screener_redteam/cached_screener_invalid_asof.json", import.meta.url),
    "utf8",
  ),
);

function fakeNode(attrs = {}, parent = null) {
  return {
    parentNode: parent,
    parentElement: parent,
    disabled: Boolean(attrs.disabled),
    value: attrs.value ?? "",
    getAttribute(name) {
      return Object.prototype.hasOwnProperty.call(attrs, name) ? String(attrs[name]) : null;
    },
    closest() {
      return null;
    },
    querySelector() {
      return null;
    },
  };
}

function fakeHost() {
  const listeners = {};
  return {
    listeners,
    addEventListener(type, fn) {
      (listeners[type] ||= []).push(fn);
    },
    removeEventListener(type, fn) {
      listeners[type] = (listeners[type] || []).filter((item) => item !== fn);
    },
    querySelector() {
      return null;
    },
    dispatch(type, event) {
      for (const fn of listeners[type] || []) fn(event);
    },
  };
}

test("actual route payload keeps reviewer counts, as-of, basis, and full snapshot rows", () => {
  assert.equal(ACTUAL.schema_id, CACHED_SCREENER_SCHEMA);
  assert.equal(ACTUAL.as_of, "2026-12-29");
  assert.equal(ACTUAL.price_basis, "split_adjusted_close");
  assert.equal(ACTUAL.audience, "operator");
  assert.equal(ACTUAL.authorized, true);
  assert.equal(ACTUAL.authorization, "operator");
  assert.equal(ACTUAL.status, "partial");
  assert.equal(ACTUAL.counts.current_unique_tickers, 1497);
  assert.equal(ACTUAL.counts.accepted_rows, 1469);
  assert.equal(ACTUAL.counts.rejected_rows, 28);
  assert.equal(ACTUAL.counts.partial_metric_rows, 8);
  assert.equal(ACTUAL.rows.length, 1469);
  assert.equal(ACTUAL.rejected.length, 28);
  assert.equal(ACTUAL.present_certified_membership, false);
  assert.equal(ACTUAL.historical_qualification, false);
  assert.equal(ACTUAL.promotion, false);
  const classified = classifyCachedScreenerPayload(ACTUAL);
  assert.equal(classified.ok, true, classified.reason);
  const preserved = cachedScreenerRows(ACTUAL);
  assert.equal(preserved.rows.length, 1469);
  const aapl = preserved.rows.find((row) => row.ticker === "AAPL");
  assert.equal(aapl.close, 343.4);
  assert.equal(aapl.close_date, "2026-12-29");
  assert.equal(aapl.ret_20, ACTUAL.rows.find((row) => row.ticker === "AAPL").ret_20);
  assert.equal(aapl.price_basis, "split_adjusted_close");
  assert.equal(aapl.provenance.relpath, "eod/AAPL.parquet");
  assert.equal(aapl.provenance.abspath_omitted, true);
  assert.equal(aapl.status, "ok");
  const nvda = ACTUAL.rows.find((row) => row.ticker === "NVDA");
  const cvx = ACTUAL.rows.find((row) => row.ticker === "CVX");
  assert.equal(nvda.close, 140.11);
  assert.equal(cvx.close, 215.13);
  const reasons = Object.fromEntries(ACTUAL.rejected.map((row) => [row.ticker, row.reason]));
  assert.equal(reasons.VRRM, "flagged_price_jump");
  assert.equal(reasons.JPM, "identity_ambiguous");
  assert.equal(reasons.IRDM, "stale_versus_cached_spy");
});

test("actual renderer shows badges, clickable detail, paging, and no trade rank", () => {
  const html = renderCachedScreener(ACTUAL, { selectedTicker: "AAPL", page: 1 });
  assert.match(html, /data-cached-screener-asof>As of 2026-12-29/);
  assert.match(html, /data-cached-screener-basis>Basis split_adjusted_close/);
  assert.match(html, /Partial PIT · not certified/);
  assert.match(html, /data-cached-screener-detail="AAPL"/);
  assert.match(html, /AAPL research detail/);
  assert.match(html, /eod\/AAPL.parquet/);
  assert.match(html, /data-research-ticker="AAPL"/);
  assert.match(html, /Showing 1–50 of 1469/);
  assert.match(html, /data-cached-screener-sort-dir/);
  assert.match(html, /Export filtered CSV/);
  assert.match(html, /VRRM/);
  assert.match(html, /flagged_price_jump/);
  assert.match(html, /not a trade rank/);
  assert.doesNotMatch(html, /certified PIT/);
  assert.doesNotMatch(html, /Stage 2/);
  assert.doesNotMatch(html, /D:\\\\|C:\\\\|\/Users\//);
  const page2 = renderCachedScreener(ACTUAL, { page: 2, sortField: "ret_20", sortDir: "desc" });
  assert.match(page2, /Showing 51–100 of 1469/);
  assert.match(page2, /Descending/);
});

test("AND/OR missing semantics stay explicit on the actual snapshot", () => {
  const missing = evaluateCachedScreener(ACTUAL, {
    combinator: "and",
    conditions: [{ field: "ret_252", op: "gte", value: -1000 }],
  });
  assert.equal(missing.unknown, 8);
  assert.equal(missing.eligible, 1461);
  const orUnknown = evaluateCachedScreener(ACTUAL, {
    combinator: "or",
    conditions: [
      { field: "ret_252", op: "gte", value: 1000 },
      { field: "ret_5", op: "gte", value: 1000 },
    ],
  });
  assert.equal(orUnknown.matchCount, 0);
  assert.ok(orUnknown.unknown >= 8);
  const zero = evaluateCachedScreener(ACTUAL, {
    combinator: "and",
    conditions: [{ field: "close", op: "lt", value: 0 }],
  });
  assert.equal(zero.matchCount, 0);
  const zeroHtml = renderCachedScreener(ACTUAL, {
    conditions: [{ field: "close", op: "lt", value: 0 }],
  });
  assert.match(zeroHtml, /Measured matches: 0/);
  assert.doesNotMatch(zeroHtml, /Cached screener is unavailable/);
});

test("CSV keeps true negative numbers and guards only untrusted strings", () => {
  const aapl = ACTUAL.rows.find((row) => row.ticker === "AAPL");
  assert.ok(aapl.ret_20 < 0);
  const exported = exportCachedScreener(ACTUAL, { sortField: "ticker", sortDir: "asc" });
  const line = exported.csv.split("\n").find((row) => row.startsWith("AAPL,"));
  assert.ok(line);
  assert.match(line, new RegExp(String(aapl.ret_20).replace(".", "\\.")));
  assert.doesNotMatch(line, /'-2\.994/);
  assert.equal(csvCell(-2.9943502824858803), "-2.9943502824858803");
  assert.equal(csvCell("=1+1"), `"'=1+1"`);
  assert.equal(csvCell("+cmd"), `"'+cmd"`);
  assert.equal(csvCell("@SUM(A1)"), `"'@SUM(A1)"`);
  assert.equal(csvCell("-2.99"), `"'-2.99"`);
  assert.equal(csvCell("line\rbreak"), `"line\rbreak"`);
  const malicious = exportCachedScreener(
    { rows: [{ ticker: "AAA", close_date: "=1+1", ret_5: -1.25, unknown_start: false, close: 10 }] },
    {},
  );
  assert.match(malicious.csv, /"'=1\+1"/);
  assert.match(malicious.csv, /,-1\.25,/);
  assert.doesNotMatch(malicious.csv, /'-1\.25/);
});

test("tenant, invalid as-of, and unavailable stay fail-closed without fake rows", () => {
  assert.equal(classifyCachedScreenerPayload(TENANT).ok, false);
  assert.equal(TENANT.reason, "tenant_local_reads_forbidden");
  assert.deepEqual(TENANT.rows, []);
  assert.equal(classifyCachedScreenerPayload(INVALID).ok, false);
  assert.equal(INVALID.reason, "as_of_must_be_fixed_cutoff");
  const unavailable = renderCachedScreener({ rows: [], rejected: [], counts: {}, as_of: "2026-12-29" }, {});
  assert.match(unavailable, /Measured accepted names: 0|No accepted cached names/);
  const missingRejected = renderCachedScreener({ rows: ACTUAL.rows.slice(0, 1), as_of: "2026-12-29" }, {});
  assert.match(missingRejected, /Rejected current-member list is unavailable/);
  assert.doesNotMatch(missingRejected, /Rejected count is measured at zero/);
});

test("interaction reducer and binder cover filters, sort, page, detail, and keyboard hooks", () => {
  let state = defaultCachedScreenerUi();
  state = reduceCachedScreenerUi(state, { type: "combinator", value: "or" });
  state = reduceCachedScreenerUi(state, { type: "add", field: "ret_20", op: "lt", value: "0" });
  state = reduceCachedScreenerUi(state, { type: "sort", field: "ret_20" });
  state = reduceCachedScreenerUi(state, { type: "sortDir", dir: "desc" });
  state = reduceCachedScreenerUi(state, { type: "page", page: 2 });
  state = reduceCachedScreenerUi(state, { type: "select", ticker: "NVDA" });
  assert.equal(state.combinator, "or");
  assert.equal(state.conditions.length, 1);
  assert.equal(state.sortField, "ret_20");
  assert.equal(state.sortDir, "desc");
  assert.equal(state.page, 2);
  assert.equal(state.selectedTicker, "NVDA");
  const html = renderCachedScreener(ACTUAL, state);
  assert.match(html, /NVDA research detail/);
  assert.match(html, />OR</);
  const host = fakeHost();
  const actions = [];
  const pages = [];
  let exported = 0;
  bindCachedScreener(host, {
    onAction(action) {
      actions.push(action);
    },
    onPage(dir) {
      pages.push(dir);
    },
    onExport() {
      exported += 1;
    },
  });
  host.dispatch("click", { target: fakeNode({ "data-cached-screener-detail": "AAPL" }) });
  host.dispatch("click", { target: fakeNode({ "data-cached-screener-sort": "close" }) });
  host.dispatch("click", { target: fakeNode({ "data-cached-screener-sort-dir": "desc" }) });
  host.dispatch("click", { target: fakeNode({ "data-cached-screener-page": "next" }) });
  host.dispatch("click", { target: fakeNode({ "data-cached-screener-export": "" }) });
  host.dispatch("keydown", { key: "Escape" });
  host.dispatch("keydown", { key: "ArrowRight", altKey: true });
  assert.deepEqual(actions[0], { type: "select", ticker: "AAPL" });
  assert.equal(actions[1].type, "sort");
  assert.equal(actions[2].dir, "desc");
  assert.equal(exported, 1);
  assert.equal(actions.at(-1).type, "clearSelect");
  assert.deepEqual(pages, ["next"]);
  const page = paginateCachedMatches(evaluateCachedScreener(ACTUAL, {}).matches, 2, 50);
  assert.equal(page.visibleStart, 51);
  assert.equal(page.visibleEnd, 100);
});

test("keyboard and mobile contracts are present in markup and scoped CSS", () => {
  const html = renderCachedScreener(ACTUAL, {});
  assert.match(html, /<button type="submit">Add condition<\/button>/);
  assert.match(html, /data-cached-screener-page="prev"/);
  assert.match(html, /data-cached-screener-sort="ticker"/);
  assert.match(html, /research-cached-screener-scroll" tabindex="0" role="region" aria-label="Cached screener results table"/);
  assert.match(CSS_SRC, /@media \(max-width: 720px\)/);
  assert.match(CSS_SRC, /overflow-x: clip/);
  assert.match(CSS_SRC, /overflow: auto/);
  assert.match(CSS_SRC, /focus-visible/);
  assert.match(CSS_SRC, /clamp\(/);
  assert.match(CSS_SRC, /min-width: 0/);
  assert.equal(RESEARCH_CACHED_SCREENER_CSS_HREF, "/static/researchCachedScreener.css");
});

test("panel lazily loads the exact local cached-screener path and keeps last_scan screener", async () => {
  assert.equal(cachedScreenerPath("2026-12-29"), "/api/research-desk/cached-screener?as_of=2026-12-29");
  assert.equal(cachedScreenerPath("2026-12-28"), "");
  assert.equal(cachedScreenerPath("2026-12-29T00:00:00Z"), "");
  assert.equal(CACHED_SCREENER_PATH, "/api/research-desk/cached-screener");
  assert.equal(CACHED_SCREENER_FIXED_AS_OF, "2026-12-29");
  const refresh = PANEL_SRC.split("export async function refreshScreenerDesk")[1].split("function urlTicker")[0];
  assert.match(refresh, /\/api\/research-desk\/screener/);
  assert.match(refresh, /screenerHtml/);
  assert.match(refresh, /loadCachedScreener/);
  const loader = PANEL_SRC.split("async function loadCachedScreener")[1].split("export function bindResearchDesk")[0];
  assert.match(loader, /cachedScreenerPath\(CACHED_SCREENER_FIXED_AS_OF\)/);
  assert.match(loader, /api\.get\(path/);
  assert.match(loader, /out\?\.status === 404/);
  assert.doesNotMatch(loader, /yfinance|polygon|schwab|last_scan/i);
  assert.match(PANEL_SRC, /older deployment and does not expose GET \/api\/research-desk\/cached-screener/);
  assert.match(cachedScreenerUpgradeHtml(), /older deployment/);
  assert.match(PANEL_SRC, /researchCachedScreenerHost/);
  assert.match(PANEL_SRC, /mountCachedScreenerHost/);
  assert.doesNotMatch(MODULE_SRC, /\bfetch\s*\(/);
  assert.doesNotMatch(APP_SRC, /cached-screener/);
  assert.match(INDEX_SRC, /id="researchScreenerBody"/);
  const bound = await requestsDuringBindResearchDesk();
  assert.ok(bound.includes("/api/research-desk/brief"), "bindResearchDesk should load the brief");
  assert.ok(!bound.some((url) => url.includes("/api/research-desk/cached-screener")), bound.join(","));
  const fixture = readFileSync(new URL("./fixtures/researchCachedScreenerIntegration.fixture.html", import.meta.url), "utf8");
  assert.match(fixture, /Showing 1–50 of 1469/);
  assert.match(fixture, /AAPL research detail/);
  assert.match(fixture, /343.4/);
  assert.match(fixture, /flagged_price_jump/);
  assert.doesNotMatch(fixture, /D:\\\\|C:\\\\|\/Users\//);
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
