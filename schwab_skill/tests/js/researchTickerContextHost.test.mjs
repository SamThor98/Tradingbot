/**
 * Production Research desk ticker-context host integration.
 * Actual report105 guarded envelopes only. No 8182/8183, no dashboard reload.
 */

import test from "node:test";
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";

import {
  researchTickerContextCompanyHistoryPath,
  researchTickerContextHtml,
} from "../../webapp/static/modules/researchTickerContext.js";
import {
  applyWatchlistEvent,
  createEmptyWatchlistCollection,
} from "../../webapp/static/modules/researchWatchlists.js";
import { createBlankWorkbookSet } from "../../webapp/static/modules/valuationWorkbook.js";
import {
  beginTickerContextFromScreener,
  beginTickerContextFromWatchlist,
  currentTickerContextDestination,
  invalidateTickerContextForDirectCompany,
  loadTickerContextCompanyHistory,
  navigateTickerContextDestination,
  refreshCompanyDesk,
  refreshResearchDeskTab,
  refreshValuationWorkbookDesk,
  returnTickerContextOrigin,
  tickerContextCarryHtml,
  tickerContextDestinationBannerHtml,
} from "../../webapp/static/panels/researchDesk.js";

const PANEL_SRC = readFileSync(new URL("../../webapp/static/panels/researchDesk.js", import.meta.url), "utf8");
const MODULE_SRC = readFileSync(new URL("../../webapp/static/modules/researchTickerContext.js", import.meta.url), "utf8");
const HOST_CSS = readFileSync(new URL("../../webapp/static/researchTickerContextHost.css", import.meta.url), "utf8");
const TAIL_SRC = readFileSync(new URL("../../webapp/static/modules/researchTailRiskEvidence.js", import.meta.url), "utf8");
const BENCH_SRC = readFileSync(
  new URL("../../webapp/static/modules/researchBenchmarkQualificationEvidence.js", import.meta.url),
  "utf8",
);
const APP_SRC = readFileSync(new URL("../../webapp/static/app.js", import.meta.url), "utf8");
const INDEX_SRC = readFileSync(new URL("../../webapp/static/index.html", import.meta.url), "utf8");

function load(name) {
  return JSON.parse(
    readFileSync(new URL(`../fixtures/js_envelopes/report107_ticker_context_host/${name}`, import.meta.url), "utf8"),
  );
}

// The reviewed hashes were taken from CRLF checkouts. Hash that form so Linux agrees.
function sha256(text) {
  return createHash("sha256").update(text.replace(/\r?\n/g, "\r\n")).digest("hex");
}

const SCREENER = load("cached_screener_actual.json").data;
const SCREENER_WRONG = load("cached_screener_wrong_cutoff.json").data;
const AAPL_HISTORY = load("company_history_aapl.json").data;
const NVDA_HISTORY = load("company_history_nvda.json").data;
const CVX_HISTORY = load("company_history_cvx.json").data;
const MSFT_HISTORY = load("company_history_msft_rejected.json").data;
const WATCH_AAPL_NVDA = load("watchlist_market_aapl_nvda.json").data;
const WATCH_MSFT = load("watchlist_market_msft.json").data;
const WATCH_WRONG = load("watchlist_market_wrong_cutoff.json").data;
const PREFILL_AAPL = load("valuation_prefill_aapl.json").data;

function seededWatchlist(tickers = ["NVDA"]) {
  let watchlist = createEmptyWatchlistCollection();
  watchlist = applyWatchlistEvent(watchlist, { type: "addGroup", name: "Core" }).state;
  for (const ticker of tickers) {
    watchlist = applyWatchlistEvent(watchlist, {
      type: "addMember",
      groupId: watchlist.selectedGroupId,
      ticker,
    }).state;
  }
  const last = tickers[tickers.length - 1];
  watchlist = applyWatchlistEvent(watchlist, {
    type: "selectMember",
    groupId: watchlist.selectedGroupId,
    ticker: last,
  }).state;
  return watchlist;
}

function installHostDom() {
  const nodes = new Map();
  function el(id) {
    if (!nodes.has(id)) {
      nodes.set(id, {
        id,
        value: "",
        innerHTML: "",
        dataset: {},
        classList: { toggle() {}, contains() { return false; }, add() {}, remove() {} },
        children: [],
        querySelector(sel) {
          const key = String(sel || "");
          if (key.includes("researchCompanyOperatingHistoryHost")) {
            if (!this.innerHTML.includes("researchCompanyOperatingHistoryHost")) return null;
            if (!this._historyHost) {
              const body = this;
              this._historyHost = {
                innerHTML: "",
                querySelector(inner) {
                  if (String(inner).includes("data-rtc-load-history") && this.innerHTML.includes("data-rtc-load-history")) {
                    return { addEventListener() {} };
                  }
                  return null;
                },
                querySelectorAll() { return []; },
              };
              Object.defineProperty(this._historyHost, "innerHTML", {
                get() { return body._historyHtml || ""; },
                set(html) {
                  body._historyHtml = html;
                  body.innerHTML = `${body.innerHTML.replace(/<div id="researchCompanyOperatingHistoryHost"[\s\S]*$/, "")}<div id="researchCompanyOperatingHistoryHost" data-research-company-operating-history-host="1">${html}</div>`;
                },
              });
            }
            return this._historyHost;
          }
          return null;
        },
        querySelectorAll() { return []; },
        insertAdjacentHTML(_pos, html) { this.innerHTML += html; },
        addEventListener() {},
        removeEventListener() {},
        setAttribute() {},
        getAttribute() { return null; },
        focus() { this.focused = true; },
        contains() { return false; },
      });
    }
    return nodes.get(id);
  }
  globalThis.localStorage = { getItem: () => null, setItem() {}, removeItem() {} };
  globalThis.window = {
    location: { href: "https://127.0.0.1:8767/" },
    history: { state: null, replaceState() {} },
    dispatchEvent() { return true; },
    setInterval,
    clearInterval,
  };
  globalThis.document = {
    documentElement: { dataset: { colorTheme: "light" } },
    body: { dataset: {}, classList: { contains() { return false; } } },
    head: { appendChild() {} },
    activeElement: null,
    getElementById: (id) => el(id),
    querySelector: () => null,
    querySelectorAll: () => [],
    createElement: () => ({ rel: "", href: "", setAttribute() {}, dataset: {} }),
    addEventListener() {},
  };
  return { el };
}

test("frozen ticker-context module and risk/benchmark modules stay unchanged", () => {
  assert.equal(sha256(MODULE_SRC), "b0bcfa63739fc1ae8a28c716dc685949658fdd0b499e71e589fcccc67296a19e");
  assert.equal(sha256(TAIL_SRC), "ba4dcf6c524d2ff52870a23dab90e45a1c8b7b87aa517c58801beb65cdfbef1c");
  assert.equal(sha256(BENCH_SRC), "de2fbb3dd472179dfe043863094bd065db1e4ce1f6fa4705f72568caabedfa07");
  assert.doesNotMatch(APP_SRC, /researchTickerContext|ticker-context/);
  assert.doesNotMatch(INDEX_SRC, /researchTickerContext|ticker-context/);
});

test("host begins only from exact screener selection and the actual authorized envelope", () => {
  installHostDom();
  const missing = beginTickerContextFromScreener({ selectedTicker: "AAPL" });
  assert.equal(missing.ok, false);
  assert.equal(missing.reason, "authorized_envelope_required");
  assert.equal(missing.context.originAuthorized, false);
  const empty = beginTickerContextFromScreener({ selectedTicker: "", envelope: SCREENER });
  assert.equal(empty.ok, false);
  assert.equal(empty.context.originAuthorized, false);
  const forged = beginTickerContextFromScreener({
    selectedTicker: "AAPL",
    envelope: { ...SCREENER, authorized: false, authorization: "none" },
  });
  assert.equal(forged.ok, false);
  assert.equal(forged.context.originAuthorized, false);
  const started = beginTickerContextFromScreener({ selectedTicker: "NVDA", envelope: SCREENER });
  assert.equal(started.ok, true, started.reason);
  assert.equal(started.context.ticker, "NVDA");
  assert.equal(started.context.as_of, "2026-12-29");
  assert.equal(started.context.source, "screener");
  assert.equal(started.context.originAuthorized, true);
  const html = researchTickerContextHtml(started.context);
  assert.match(html, /NVDA/);
  assert.match(html, /2026-12-29/);
  assert.doesNotMatch(html, /data-rtc-origin-authorized="false"/);
});

test("wrong cutoff, absent row, and default AAPL stay unauthorized", () => {
  installHostDom();
  const wrong = beginTickerContextFromScreener({ selectedTicker: "AAPL", envelope: SCREENER_WRONG });
  assert.equal(wrong.ok, false);
  const absent = beginTickerContextFromScreener({ selectedTicker: "ZZZZ", envelope: SCREENER });
  assert.equal(absent.reason, "selected_ticker_absent_from_envelope");
  const html = tickerContextCarryHtml("screener");
  assert.match(html, /Carry selected screener ticker/);
  assert.doesNotMatch(PANEL_SRC, /originAuthorized:\s*true/);
  assert.doesNotMatch(PANEL_SRC, /selectedTicker:\s*"AAPL"/);
});

test("watchlist begin requires the selected member and a real loaded envelope", () => {
  installHostDom();
  const watchlist = seededWatchlist(["NVDA"]);
  const missing = beginTickerContextFromWatchlist({ watchlistState: watchlist });
  assert.equal(missing.ok, false);
  assert.equal(missing.context.originAuthorized, false);
  const wrong = beginTickerContextFromWatchlist({ watchlistState: watchlist, envelope: WATCH_WRONG });
  assert.equal(wrong.ok, false);
  const started = beginTickerContextFromWatchlist({ watchlistState: watchlist, envelope: WATCH_AAPL_NVDA });
  assert.equal(started.ok, true, started.reason);
  assert.equal(started.context.ticker, "NVDA");
  assert.equal(started.context.source, "watchlists");
  const msftWatch = seededWatchlist(["MSFT"]);
  const msft = beginTickerContextFromWatchlist({ watchlistState: msftWatch, envelope: WATCH_MSFT });
  assert.equal(msft.ok, true, msft.reason);
  assert.equal(msft.context.ticker, "MSFT");
});

test("destination navigation carries exact ticker and does not add, prefill, or substitute", async () => {
  installHostDom();
  const started = beginTickerContextFromScreener({ selectedTicker: "MSFT", envelope: SCREENER });
  assert.equal(started.ok, true, started.reason);
  const history = await navigateTickerContextDestination("company-history");
  assert.equal(history.context.ticker, "MSFT");
  // MSFT is one of the eight reviewed candidate companies, so Company History is now available
  // on the candidate lane and still waits for explicit Load.
  assert.equal(history.ok, true, history.reason);
  assert.equal(history.reason, "");
  assert.equal(history.companyHistoryLane, "candidate");
  assert.equal(
    history.companyHistoryPath,
    "/api/research-desk/candidate-company-operating-history?ticker=MSFT&as_of=2026-12-29",
  );
  // The frozen 3-name path builder still refuses MSFT; there is no fallback to it.
  assert.equal(researchTickerContextCompanyHistoryPath("MSFT", "2026-12-29"), "");
  const banner = tickerContextDestinationBannerHtml("company-history");
  assert.match(banner, /MSFT/);
  assert.match(banner, /AAPL is not substituted/);
  const watch = await navigateTickerContextDestination("watchlists");
  assert.equal(watch.ok, true, watch.reason);
  assert.match(watch.context.destinationReason, /was not added/);
  assert.match(tickerContextDestinationBannerHtml("watchlists"), /Membership was not changed/);
  const valuation = await navigateTickerContextDestination("valuation");
  assert.equal(valuation.ok, true, valuation.reason);
  assert.match(valuation.context.destinationReason, /were not prefilled or applied/);
  assert.equal(PREFILL_AAPL.host_apply.automatic_workbook_write, false);
  const workbook = createBlankWorkbookSet();
  assert.equal(JSON.stringify(workbook).includes("\"prefillTicker\":\"MSFT\""), false);
});

test("supported Company History path is exact and Load stays explicit", async () => {
  installHostDom();
  const started = beginTickerContextFromScreener({ selectedTicker: "AAPL", envelope: SCREENER });
  assert.equal(started.ok, true, started.reason);
  const moved = await navigateTickerContextDestination("company-history");
  assert.equal(moved.ok, true, moved.reason);
  assert.equal(moved.companyHistoryPath, "/api/research-desk/company-operating-history?ticker=AAPL&as_of=2026-12-29");
  assert.match(PANEL_SRC, /data-rtc-load-history/);
  assert.match(PANEL_SRC, /_tickerContextHoldHistory/);
  const refresh = PANEL_SRC.split("export async function refreshCompanyDesk")[1].split("function companyOperatingHistoryHostHtml")[0];
  assert.match(refresh, /_tickerContextHoldHistory/);
  assert.match(refresh, /loadCompanyOperatingHistory/);
});

test("explicit Load accepts actual AAPL history and fail-closes 404 without fallback", async () => {
  installHostDom();
  beginTickerContextFromScreener({ selectedTicker: "AAPL", envelope: SCREENER });
  await navigateTickerContextDestination("company-history");
  const priorFetch = globalThis.fetch;
  globalThis.fetch = async (path) => {
    assert.equal(String(path), "/api/research-desk/company-operating-history?ticker=AAPL&as_of=2026-12-29");
    return { ok: true, status: 200, text: async () => JSON.stringify({ ok: true, data: AAPL_HISTORY }) };
  };
  try {
    const loaded = await loadTickerContextCompanyHistory();
    assert.equal(loaded.ticker, "AAPL");
    assert.equal(loaded.quarters[0].revenue.raw, 114477000000);
  } finally {
    globalThis.fetch = priorFetch;
  }
  beginTickerContextFromScreener({ selectedTicker: "NVDA", envelope: SCREENER });
  await navigateTickerContextDestination("company-history");
  globalThis.fetch = async () => ({ ok: false, status: 404, text: async () => JSON.stringify({ ok: false, error: "missing" }) });
  try {
    const missing = await loadTickerContextCompanyHistory();
    assert.equal(missing, null);
  } finally {
    globalThis.fetch = priorFetch;
  }
  assert.equal(NVDA_HISTORY.ticker, "NVDA");
  assert.equal(CVX_HISTORY.ticker, "CVX");
  assert.equal(MSFT_HISTORY.reason, "ticker_not_reviewed");
});

test("rapid selection and return invalidate stale destination tokens", async () => {
  installHostDom();
  const first = beginTickerContextFromScreener({ selectedTicker: "AAPL", envelope: SCREENER });
  await navigateTickerContextDestination("company-history");
  const staleToken = {
    generation: first.context.generation,
    ticker: "AAPL",
    asOf: "2026-12-29",
    source: "screener",
    destination: "company-history",
  };
  let release;
  const delayed = new Promise((resolve) => {
    release = resolve;
  });
  const priorFetch = globalThis.fetch;
  globalThis.fetch = async () => {
    await delayed;
    return { ok: true, status: 200, text: async () => JSON.stringify({ ok: true, data: AAPL_HISTORY }) };
  };
  try {
    const pending = loadTickerContextCompanyHistory();
    const second = beginTickerContextFromScreener({ selectedTicker: "NVDA", envelope: SCREENER });
    assert.equal(second.ok, true, second.reason);
    assert.equal(second.context.ticker, "NVDA");
    assert.notEqual(second.context.generation, staleToken.generation);
    release();
    const stale = await pending;
    assert.equal(stale, null);
    assert.equal(currentTickerContextDestination(), null);
  } finally {
    globalThis.fetch = priorFetch;
  }
  const returned = returnTickerContextOrigin();
  assert.equal(returned.ticker, "NVDA");
  assert.equal(returned.source, "screener");
  assert.equal(currentTickerContextDestination(), null);
});

test("watchlist membership and valuation workbook stay unchanged after destination carry", async () => {
  installHostDom();
  const watchlist = seededWatchlist(["AAPL", "NVDA"]);
  const beforeMembers = JSON.stringify(watchlist.groups);
  const started = beginTickerContextFromWatchlist({ watchlistState: watchlist, envelope: WATCH_AAPL_NVDA });
  assert.equal(started.ok, true, started.reason);
  const moved = await navigateTickerContextDestination("valuation");
  assert.equal(moved.ok, true, moved.reason);
  assert.equal(moved.context.ticker, "NVDA");
  assert.equal(JSON.stringify(watchlist.groups), beforeMembers);
  assert.match(PANEL_SRC, /Workbook fields were not prefilled or applied/);
  const navigate = PANEL_SRC.split("export async function navigateTickerContextDestination")[1].split(
    "export function returnTickerContextOrigin",
  )[0];
  assert.doesNotMatch(navigate, /addMember|prefill|applyValuation|commitValuationPrefillHost/);
});

test("host preserves existing tabs, direct company controls, and fail-closed copy", () => {
  assert.match(PANEL_SRC, /beginFromScreener/);
  assert.match(PANEL_SRC, /beginFromWatchlist/);
  assert.match(PANEL_SRC, /applyResearchTab\("company"\)/);
  assert.match(PANEL_SRC, /applyResearchTab\("following"\)/);
  assert.match(PANEL_SRC, /applyResearchTab\("valuation"\)/);
  assert.match(PANEL_SRC, /researchDeskSearch/);
  assert.match(PANEL_SRC, /data-research-ticker/);
  assert.match(PANEL_SRC, /researchTickerContextCandidatePolicyCompanyHistoryPath/);
  assert.match(PANEL_SRC, /out\?\.status === 404/);
  assert.match(PANEL_SRC, /companyOperatingHistoryUpgradeHtml/);
  assert.match(PANEL_SRC, /destination !== "company-history" \|\| _tickerContextHoldHistory/);
  assert.match(PANEL_SRC, /_tickerContextUnbindByBody/);
  assert.match(PANEL_SRC, /_tickerContextReturnFocus/);
  assert.match(PANEL_SRC, /_cachedScreenerFocusIntent = \{ type: "ticker", ticker: returned.ticker \}/);
  assert.match(PANEL_SRC, /invalidateTickerContextForDirectCompany/);
  assert.match(PANEL_SRC, /carriedCompanyContextReady/);
  assert.match(PANEL_SRC, /moved\.reason === "ticker_not_reviewed"/);
  assert.doesNotMatch(PANEL_SRC, /if \(typeof _tickerContextUnbind === "function"\) _tickerContextUnbind\(\);/);
  assert.match(HOST_CSS, /min-height: 44px/);
  assert.match(HOST_CSS, /\.research-ticker-context-host button/);
  assert.match(HOST_CSS, /@media \(max-width: 720px\)/);
  assert.match(HOST_CSS, /data-color-theme="dark"/);
  assert.match(HOST_CSS, /#1b212b/);
  assert.match(HOST_CSS, /#ece7dc/);
  assert.doesNotMatch(MODULE_SRC, /\bfetch\s*\(/);
});

test("carried Company History does not GET the generic company file before Load", async () => {
  const { el } = installHostDom();
  const calls = [];
  const priorFetch = globalThis.fetch;
  globalThis.fetch = async (path) => {
    calls.push(String(path));
    return { ok: true, status: 200, text: async () => JSON.stringify({ ok: true, data: { ticker: "AAPL", found: true } }) };
  };
  try {
    beginTickerContextFromScreener({ selectedTicker: "AAPL", envelope: SCREENER });
    await navigateTickerContextDestination("company-history");
    await refreshResearchDeskTab("company");
    assert.equal(calls.some((path) => path.startsWith("/api/research-desk/company/")), false);
    assert.equal(calls.some((path) => path.includes("company-operating-history")), false);
    assert.match(el("researchCompanyBody").innerHTML, /History loads only after Load/);
    assert.match(el("researchCompanyBody").innerHTML, /data-rtc-load-history="AAPL"/);
  } finally {
    globalThis.fetch = priorFetch;
  }
});

test("direct NVDA search invalidates a delayed carried AAPL history response", async () => {
  const { el } = installHostDom();
  beginTickerContextFromScreener({ selectedTicker: "AAPL", envelope: SCREENER });
  await navigateTickerContextDestination("company-history");
  let release;
  const delayed = new Promise((resolve) => {
    release = resolve;
  });
  const calls = [];
  const priorFetch = globalThis.fetch;
  globalThis.fetch = async (path) => {
    const url = String(path);
    calls.push(url);
    if (url.includes("company-operating-history") && url.includes("ticker=AAPL")) {
      await delayed;
      return { ok: true, status: 200, text: async () => JSON.stringify({ ok: true, data: AAPL_HISTORY }) };
    }
    if (url.startsWith("/api/research-desk/company/NVDA")) {
      return {
        ok: true,
        status: 200,
        text: async () => JSON.stringify({ ok: true, data: { ticker: "NVDA", found: true, identity: { name: "NVIDIA" } } }),
      };
    }
    if (url.includes("company-operating-history") && url.includes("ticker=NVDA")) {
      return { ok: true, status: 200, text: async () => JSON.stringify({ ok: true, data: NVDA_HISTORY }) };
    }
    return { ok: false, status: 404, text: async () => JSON.stringify({ ok: false, error: "missing" }) };
  };
  try {
    const pending = loadTickerContextCompanyHistory();
    el("researchCompanyTicker").value = "NVDA";
    el("researchDeskSearchInput").value = "NVDA";
    invalidateTickerContextForDirectCompany();
    await refreshCompanyDesk("NVDA");
    release();
    const stale = await pending;
    assert.equal(stale, null);
    assert.equal(currentTickerContextDestination(), null);
    assert.match(el("researchCompanyBody").innerHTML, /NVDA|NVIDIA/);
    assert.doesNotMatch(el("researchCompanyBody").innerHTML, /114477/);
    assert.equal(calls.some((path) => path.startsWith("/api/research-desk/company/NVDA")), true);
  } finally {
    globalThis.fetch = priorFetch;
  }
});

test("rejected navigation does not fetch or change destination carry", async () => {
  installHostDom();
  const calls = [];
  const priorFetch = globalThis.fetch;
  globalThis.fetch = async (path) => {
    calls.push(String(path));
    return { ok: false, status: 404, text: async () => JSON.stringify({ ok: false, error: "missing" }) };
  };
  try {
    const failed = beginTickerContextFromScreener({
      selectedTicker: "AAPL",
      envelope: { ...SCREENER, authorized: false, authorization: "none" },
    });
    assert.equal(failed.context.originAuthorized, false);
    const moved = await navigateTickerContextDestination("company-history");
    assert.equal(moved.ok, false);
    assert.equal(moved.reason, "origin_unauthorized");
    assert.equal(currentTickerContextDestination(), null);
    await refreshResearchDeskTab("company");
    assert.deepEqual(calls, []);
    const navigate = PANEL_SRC.split("export async function navigateTickerContextDestination")[1].split(
      "export function returnTickerContextOrigin",
    )[0];
    assert.match(navigate, /!moved\.ok && !allowedUnavailable/);
    assert.match(navigate, /preserved_state_changed|origin_unauthorized|allowedUnavailable/);
    assert.doesNotMatch(navigate, /if \(!moved\.context\?\.originAuthorized\)/);
  } finally {
    globalThis.fetch = priorFetch;
  }
});

test("preserved_state_changed navigation does not fetch or change destination carry", async () => {
  const { el } = installHostDom();
  beginTickerContextFromScreener({ selectedTicker: "AAPL", envelope: SCREENER });
  await refreshValuationWorkbookDesk();
  const calls = [];
  const priorFetch = globalThis.fetch;
  globalThis.fetch = async (path) => {
    calls.push(String(path));
    return { ok: false, status: 404, text: async () => JSON.stringify({ ok: false, error: "missing" }) };
  };
  try {
    const moved = await navigateTickerContextDestination("company-history");
    assert.equal(moved.ok, false);
    assert.equal(moved.reason, "preserved_state_changed");
    assert.equal(moved.context.originAuthorized, true);
    assert.equal(currentTickerContextDestination(), null);
    assert.equal(el("researchCompanyTicker").value, "");
    await refreshResearchDeskTab("company");
    assert.equal(calls.some((path) => path.startsWith("/api/research-desk/company/")), false);
    assert.equal(calls.some((path) => path.includes("company-operating-history")), false);
  } finally {
    globalThis.fetch = priorFetch;
  }
});
