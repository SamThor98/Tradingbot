/**
 * Pure ticker-context navigation. Actual guarded envelopes only.
 * No network, no dashboard reload, no watchlist/workbook mutation.
 */

import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

import {
  RESEARCH_TICKER_CONTEXT_FIXED_AS_OF,
  RESEARCH_TICKER_CONTEXT_SCHEMA_ID,
  bindResearchTickerContext,
  classifyAuthorizedValuationEnvelope,
  classifyAuthorizedWatchlistEnvelope,
  classifyDestinationPayload,
  classifyResearchTickerContext,
  createResearchTickerContextSession,
  extractScreenerSelectedTicker,
  extractWatchlistSelectedTicker,
  navigationSideEffects,
  normalizeResearchTicker,
  payloadContainsHoldings,
  preservedResearchStateUnchanged,
  researchTickerContextCompanyHistoryPath,
  researchTickerContextHtml,
  snapshotPreservedResearchState,
} from "../../webapp/static/modules/researchTickerContext.js";
import { classifyCompanyOperatingHistoryPayload } from "../../webapp/static/modules/researchCompanyOperatingHistory.js";
import { classifyCachedScreenerPayload } from "../../webapp/static/modules/researchCachedScreener.js";
import { createBlankWorkbookSet } from "../../webapp/static/modules/valuationWorkbook.js";
import {
  applyWatchlistEvent,
  createEmptyWatchlistCollection,
} from "../../webapp/static/modules/researchWatchlists.js";

const MODULE_SRC = readFileSync(
  new URL("../../webapp/static/modules/researchTickerContext.js", import.meta.url),
  "utf8",
);
const ENVELOPE_ROOT = fileURLToPath(
  new URL("../fixtures/js_envelopes/report107_ticker_context_host", import.meta.url),
);

function load(name) {
  return JSON.parse(readFileSync(`${ENVELOPE_ROOT}/${name}`, "utf8"));
}

const SCREENER_WRAP = load("cached_screener_actual.json");
const SCREENER = SCREENER_WRAP.data;
const AAPL_HISTORY = load("company_history_aapl.json").data;
const NVDA_HISTORY = load("company_history_nvda.json").data;
const CVX_HISTORY = load("company_history_cvx.json").data;
const MSFT_HISTORY = load("company_history_msft_rejected.json").data;
const CAT_HISTORY = load("company_history_cat_rejected.json").data;
const WRONG_HISTORY = load("company_history_wrong_cutoff.json").data;
const EXTRA_HISTORY = load("company_history_extra_query.json").data;
const PREFILL_AAPL = load("valuation_prefill_aapl.json").data;
const PREFILL_MSFT = load("valuation_prefill_msft.json").data;
const WATCH_AAPL_NVDA = load("watchlist_market_aapl_nvda.json").data;
const WATCH_MSFT = load("watchlist_market_msft.json").data;
const WATCH_WRONG = load("watchlist_market_wrong_cutoff.json").data;
const PREFILL_WRONG = load("valuation_prefill_wrong_cutoff.json").data;
const SCREENER_WRONG = load("cached_screener_wrong_cutoff.json").data;

function screenerRow(ticker) {
  return SCREENER.rows.find((row) => row.ticker === ticker);
}

function startScreener(ticker) {
  const session = createResearchTickerContextSession();
  const started = session.beginFromScreener({ selectedTicker: ticker }, { envelope: SCREENER });
  return { session, started };
}

function seededWatchlist(ticker = "NVDA") {
  let watchlist = createEmptyWatchlistCollection();
  watchlist = applyWatchlistEvent(watchlist, { type: "addGroup", name: "Core" }).state;
  watchlist = applyWatchlistEvent(watchlist, {
    type: "addMember",
    groupId: watchlist.selectedGroupId,
    ticker,
  }).state;
  return watchlist;
}

test("module stays pure and never defaults to AAPL", () => {
  assert.doesNotMatch(MODULE_SRC, /\bfetch\s*\(/);
  assert.doesNotMatch(MODULE_SRC, /XMLHttpRequest|localStorage|sessionStorage/);
  assert.doesNotMatch(MODULE_SRC, /\|\|\s*[\"']AAPL[\"']/);
  assert.doesNotMatch(MODULE_SRC, /schwab|yfinance|polygon|sec\.gov/i);
  assert.equal(normalizeResearchTicker(""), "");
  assert.equal(normalizeResearchTicker("aapl"), "AAPL");
  assert.equal(extractScreenerSelectedTicker({ selectedTicker: "" }), "");
  assert.equal(extractScreenerSelectedTicker({}), "");
});

test("query injection and holdings payloads fail closed", () => {
  assert.equal(normalizeResearchTicker("AAPL&as_of=2026-12-28"), "");
  assert.equal(normalizeResearchTicker("MSFT?ticker=AAPL"), "");
  assert.equal(normalizeResearchTicker("NVDA=1"), "");
  assert.equal(classifyResearchTickerContext({ ticker: "AAPL&foo=1", source: "screener", asOf: "2026-12-29" }).ok, false);
  assert.equal(payloadContainsHoldings({ holdings: [{ ticker: "AAPL" }] }), true);
  assert.equal(
    classifyResearchTickerContext({ ticker: "AAPL", source: "screener", asOf: "2026-12-29", holdings: [] }).reason,
    "holdings_forbidden",
  );
  assert.equal(researchTickerContextCompanyHistoryPath("MSFT", "2026-12-29"), "");
  assert.equal(researchTickerContextCompanyHistoryPath("AAPL", "2026-12-28"), "");
  assert.equal(
    researchTickerContextCompanyHistoryPath("AAPL", "2026-12-29"),
    "/api/research-desk/company-operating-history?ticker=AAPL&as_of=2026-12-29",
  );
});

test("actual screener envelope keeps exact AAPL and MSFT closes", () => {
  const gate = classifyCachedScreenerPayload(SCREENER);
  assert.equal(gate.ok, true, gate.reason);
  assert.equal(SCREENER.schema_id, "research_cached_screener_v1");
  assert.equal(SCREENER.as_of, "2026-12-29");
  assert.equal(SCREENER.rows.length, 1469);
  assert.equal(SCREENER.qualification, false);
  assert.equal(SCREENER.historical_qualification, false);
  assert.equal(screenerRow("AAPL").close, 343.4);
  assert.equal(screenerRow("MSFT").close, 461.84);
  assert.equal(screenerRow("NVDA").close, 140.11);
  assert.equal(screenerRow("CVX").close, 215.13);
  assert.equal(SCREENER_WRONG.reason, "as_of_must_be_fixed_cutoff");
  assert.deepEqual(SCREENER_WRONG.rows, []);
});

test("screener MSFT to company history stays unavailable and never shows AAPL", () => {
  const { session, started } = startScreener("MSFT");
  assert.equal(started.ok, true);
  assert.equal(started.context.ticker, "MSFT");
  assert.equal(started.context.as_of, RESEARCH_TICKER_CONTEXT_FIXED_AS_OF);
  const moved = session.navigate("company-history", started.token);
  assert.equal(moved.ok, false);
  assert.equal(moved.reason, "ticker_not_reviewed");
  assert.equal(moved.companyHistoryPath, "");
  assert.equal(moved.context.ticker, "MSFT");
  assert.match(moved.context.destinationReason, /unavailable/);
  assert.match(moved.context.destinationReason, /AAPL is not substituted/);
  const html = researchTickerContextHtml(moved.context);
  assert.match(html, /data-rtc-ticker="MSFT"/);
  assert.match(html, /MSFT Company History is unavailable/);
  assert.match(html, /data-rtc-destination-status="unavailable"/);
  assert.doesNotMatch(html, /Company History is ready for MSFT/);
  assert.doesNotMatch(html, /114477000000/);
  const accepted = session.acceptDestinationPayload(moved.token, MSFT_HISTORY);
  assert.equal(accepted.ok, false);
  assert.equal(MSFT_HISTORY.reason, "ticker_not_reviewed");
  const spoof = session.acceptDestinationPayload(moved.token, AAPL_HISTORY);
  assert.equal(spoof.ok, false);
});

test("screener AAPL NVDA CVX company history accepts actual envelopes", () => {
  for (const [ticker, payload] of [
    ["AAPL", AAPL_HISTORY],
    ["NVDA", NVDA_HISTORY],
    ["CVX", CVX_HISTORY],
  ]) {
    const { session, started } = startScreener(ticker);
    const moved = session.navigate("company-history", started.token);
    assert.equal(moved.ok, true, ticker);
    assert.equal(moved.companyHistoryPath, `/api/research-desk/company-operating-history?ticker=${ticker}&as_of=2026-12-29`);
    const classified = classifyCompanyOperatingHistoryPayload(payload, { ticker, asOf: "2026-12-29" });
    assert.equal(classified.ok, true, classified.reason);
    const accepted = session.acceptDestinationPayload(moved.token, payload);
    assert.equal(accepted.ok, true, accepted.reason);
    assert.equal(accepted.context.acceptedPayloadTicker, ticker);
    assert.equal(payload.qualification, false);
    assert.equal(payload.audience, "operator");
    assert.equal(payload.authorization, "operator");
  }
  assert.equal(AAPL_HISTORY.quarters[0].revenue.raw, 114477000000);
  assert.equal(NVDA_HISTORY.receipts.length, 71);
  assert.equal(CVX_HISTORY.status, "partial");
  assert.equal(CVX_HISTORY.quarters[0].revenue.raw, null);
  assert.equal(CAT_HISTORY.reason, "ticker_not_reviewed");
});

test("watchlist selection carries exact ticker without adding names", () => {
  const watchlist = seededWatchlist("NVDA");
  const workbook = createBlankWorkbookSet();
  const before = snapshotPreservedResearchState({ watchlist, workbook });
  const session = createResearchTickerContextSession({
    preserved: { watchlist, workbook },
    readPreserved: () => ({ watchlist, workbook }),
  });
  assert.equal(extractWatchlistSelectedTicker(watchlist), "NVDA");
  const started = session.beginFromWatchlist(watchlist, { envelope: WATCH_AAPL_NVDA });
  assert.equal(started.ok, true, started.reason);
  const history = session.navigate("company-history", started.token);
  assert.equal(history.ok, true);
  const valuation = session.navigate("valuation", history.token);
  assert.equal(valuation.ok, true);
  assert.match(valuation.context.destinationReason, /not prefilled or applied/);
  assert.equal(watchlist.groups[0].members.length, 1);
  assert.equal(
    preservedResearchStateUnchanged(before, { watchlist, workbook }),
    true,
  );
});

test("screener to watchlists and valuation does not mutate preserved state", () => {
  const watchlist = createEmptyWatchlistCollection();
  const workbook = createBlankWorkbookSet();
  const session = createResearchTickerContextSession({
    preserved: { watchlist, workbook },
    readPreserved: () => ({ watchlist, workbook }),
  });
  const started = session.beginFromScreener({ selectedTicker: "MSFT" }, { envelope: SCREENER });
  const watch = session.navigate("watchlists", started.token);
  assert.equal(watch.ok, true);
  assert.match(watch.context.destinationReason, /was not added/);
  assert.equal(watch.sideEffects.addToWatchlist, false);
  assert.equal(watchlist.groups.length, 0);
  const acceptedWatch = session.acceptDestinationPayload(watch.token, WATCH_MSFT);
  assert.equal(acceptedWatch.ok, true, acceptedWatch.reason);
  const valuation = session.navigate("valuation", watch.token);
  assert.equal(valuation.ok, true);
  assert.equal(valuation.sideEffects.prefillValuation, false);
  assert.equal(workbook.companies[0].draft.identity.ticker, "");
  const acceptedPrefill = session.acceptDestinationPayload(valuation.token, PREFILL_MSFT);
  assert.equal(acceptedPrefill.ok, true, acceptedPrefill.reason);
  assert.equal(workbook.companies[0].draft.identity.ticker, "");
  const html = researchTickerContextHtml(valuation.context);
  assert.match(html, /does not add MSFT to a watchlist/);
  assert.match(html, /does not prefill or apply/);
});

test("stale generation rejects an older ticker payload", () => {
  const { session, started: first } = startScreener("AAPL");
  const firstNav = session.navigate("company-history", first.token);
  const second = session.beginFromScreener({ selectedTicker: "NVDA" }, { envelope: SCREENER });
  const staleNav = session.navigate("company-history", first.token);
  assert.equal(staleNav.reason, "stale_generation");
  const stalePayload = session.acceptDestinationPayload(firstNav.token, AAPL_HISTORY);
  assert.equal(stalePayload.reason, "stale_generation");
  const secondNav = session.navigate("company-history", second.token);
  const accepted = session.acceptDestinationPayload(secondNav.token, NVDA_HISTORY);
  assert.equal(accepted.ok, true);
});

test("wrong cutoff, extra query, and actual price envelopes stay labeled", () => {
  const { session, started } = startScreener("AAPL");
  const moved = session.navigate("company-history", started.token);
  assert.equal(WRONG_HISTORY.reason, "as_of_must_be_fixed_cutoff");
  assert.equal(EXTRA_HISTORY.reason, "unexpected_query_parameter");
  assert.equal(session.acceptDestinationPayload(moved.token, WRONG_HISTORY).ok, false);
  assert.equal(session.acceptDestinationPayload(moved.token, EXTRA_HISTORY).ok, false);
  assert.equal(classifyResearchTickerContext({ ticker: "AAPL", asOf: "2026-12-28", source: "screener" }).ok, false);
  assert.equal(PREFILL_AAPL.schema_id, "valuation_workbook_sources_v1");
  assert.equal(PREFILL_AAPL.authorization, "injected_scope");
  assert.equal(PREFILL_AAPL.host_apply.automatic_workbook_write, false);
  assert.equal(WATCH_AAPL_NVDA.rows[0].close, 343.4);
  assert.equal(WATCH_MSFT.rows[0].close, 461.84);
  assert.equal(WATCH_WRONG.as_of, "2026-12-28");
  assert.equal(WATCH_WRONG.status, "ok");
  assert.equal(PREFILL_WRONG.as_of, "2026-12-28");
  assert.equal(PREFILL_WRONG.status, "partial");
  assert.equal(classifyAuthorizedWatchlistEnvelope(WATCH_WRONG, "AAPL").reason, "fixed_cutoff_required");
  assert.equal(classifyAuthorizedValuationEnvelope(PREFILL_WRONG, { ticker: "AAPL" }).reason, "fixed_cutoff_required");
  const watchMoved = session.navigate("watchlists", moved.token);
  assert.equal(session.acceptDestinationPayload(watchMoved.token, WATCH_WRONG).reason, "fixed_cutoff_required");
  const valuationMoved = session.navigate("valuation", watchMoved.token);
  assert.equal(session.acceptDestinationPayload(valuationMoved.token, PREFILL_WRONG).reason, "fixed_cutoff_required");
  const html = researchTickerContextHtml({
    ticker: "CAT",
    as_of: "2026-12-29",
    source: "screener",
    intent: "explicit_user",
  });
  assert.match(html, /CAT Company History is unavailable/);
  assert.equal(RESEARCH_TICKER_CONTEXT_SCHEMA_ID, "cio_research_ticker_context_v1");
});

test("binder requires explicit click or escape and does not fetch", () => {
  const listeners = {};
  const root = {
    addEventListener(type, fn) {
      (listeners[type] ||= []).push(fn);
    },
    removeEventListener(type, fn) {
      listeners[type] = (listeners[type] || []).filter((item) => item !== fn);
    },
    getAttribute(name) {
      return name === "data-rtc-origin-authorized" ? "true" : null;
    },
  };
  const calls = [];
  const unbind = bindResearchTickerContext(root, {
    onNavigate: (event) => calls.push(["nav", event.destination, event.intent]),
    onReturn: (event) => calls.push(["return", event.intent, event.via || "click"]),
  });
  const dest = {
    disabled: false,
    getAttribute(name) {
      return name === "data-rtc-dest" ? "valuation" : null;
    },
  };
  listeners.click[0]({ target: dest });
  listeners.keydown[0]({ key: "Escape", preventDefault() {} });
  assert.deepEqual(calls, [
    ["nav", "valuation", "explicit_user"],
    ["return", "explicit_user", "escape"],
  ]);
  unbind();
});

test("acceptDestinationPayload requires destination-specific classified envelopes", () => {
  const { session, started } = startScreener("AAPL");
  assert.equal(session.acceptDestinationPayload(started.token, AAPL_HISTORY).reason, "no_active_destination");
  const history = session.navigate("company-history", started.token);
  assert.equal(session.acceptDestinationPayload(history.token, { ticker: "AAPL", as_of: "2026-12-29", status: "unavailable" }).ok, false);
  assert.equal(session.acceptDestinationPayload(history.token, { ...AAPL_HISTORY, schema_id: "wrong" }).reason, "invalid_schema");
  assert.equal(
    session.acceptDestinationPayload(history.token, { ...AAPL_HISTORY, authorized: false, authorization: "tenant", audience: "tenant" }).ok,
    false,
  );
  assert.equal(session.acceptDestinationPayload(history.token, { ...AAPL_HISTORY, qualification: true }).ok, false);
  assert.equal(session.acceptDestinationPayload(history.token, { ...AAPL_HISTORY, status: "unavailable" }).ok, false);
  assert.equal(session.acceptDestinationPayload(history.token, AAPL_HISTORY).ok, true);
  const valuation = session.navigate("valuation", history.token);
  assert.equal(session.acceptDestinationPayload(history.token, AAPL_HISTORY).reason, "stale_generation");
  assert.equal(session.acceptDestinationPayload(valuation.token, AAPL_HISTORY).ok, false);
  assert.equal(classifyDestinationPayload("valuation", PREFILL_AAPL, { ticker: "AAPL", asOf: "2026-12-29" }).ok, true);
  assert.equal(session.acceptDestinationPayload(valuation.token, PREFILL_AAPL).ok, true);
  const watch = session.navigate("watchlists", valuation.token);
  assert.equal(session.acceptDestinationPayload(watch.token, WATCH_AAPL_NVDA).ok, true);
  assert.equal(session.acceptDestinationPayload(watch.token, { ...WATCH_MSFT, qualification: true }).ok, false);
});

test("expectedTicker and expectedAsOf cannot override context identity", () => {
  const { session, started } = startScreener("AAPL");
  const moved = session.navigate("company-history", started.token);
  const overrideTicker = session.acceptDestinationPayload(moved.token, NVDA_HISTORY, {
    expectedTicker: "NVDA",
    expectedAsOf: "2026-12-29",
  });
  assert.equal(overrideTicker.ok, false);
  assert.equal(overrideTicker.reason, "expected_identity_override");
  const overrideCutoff = session.acceptDestinationPayload(moved.token, AAPL_HISTORY, {
    expectedTicker: "AAPL",
    expectedAsOf: "2026-12-28",
  });
  assert.equal(overrideCutoff.reason, "expected_identity_override");
  const matched = session.acceptDestinationPayload(moved.token, AAPL_HISTORY, {
    expectedTicker: "AAPL",
    expectedAsOf: "2026-12-29",
  });
  assert.equal(matched.ok, true);
});

test("destination change and return bump generation and stale company acceptance", () => {
  const { session, started } = startScreener("AAPL");
  const history = session.navigate("company-history", started.token);
  assert.equal(history.token.generation > started.token.generation, true);
  assert.equal(history.token.destination, "company-history");
  const valuation = session.navigate("valuation", history.token);
  assert.equal(session.acceptDestinationPayload(history.token, AAPL_HISTORY).reason, "stale_generation");
  const returned = session.returnToOrigin();
  assert.equal(returned.context.destination, "");
  assert.equal(returned.token.generation > valuation.token.generation, true);
  assert.equal(session.acceptDestinationPayload(valuation.token, PREFILL_AAPL).reason, "stale_generation");
  assert.equal(session.acceptDestinationPayload(returned.token, AAPL_HISTORY).reason, "no_active_destination");
});

test("absent source cutoff envelope membership fail closed", () => {
  const session = createResearchTickerContextSession();
  assert.equal(session.beginFromScreener({ selectedTicker: "AAPL" }).reason, "authorized_envelope_required");
  assert.equal(
    session.beginIntent({ ticker: "AAPL", asOf: "2026-12-29", envelope: SCREENER }).reason,
    "explicit_source_required",
  );
  assert.equal(
    session.beginIntent({ ticker: "AAPL", source: "screener", envelope: SCREENER }).reason,
    "fixed_cutoff_required",
  );
  assert.equal(
    session.beginFromScreener({ selectedTicker: "ZZZZ" }, { envelope: SCREENER }).reason,
    "selected_ticker_absent_from_envelope",
  );
  const watchlist = seededWatchlist("NVDA");
  assert.equal(session.beginFromWatchlist(watchlist).reason, "authorized_envelope_required");
  assert.equal(
    session.beginFromWatchlist(watchlist, { envelope: WATCH_MSFT }).reason,
    "selected_ticker_absent_from_envelope",
  );
  assert.equal(classifyResearchTickerContext({ ticker: "AAPL", source: "screener" }).reason, "fixed_cutoff_required");
  assert.equal(classifyResearchTickerContext({ ticker: "AAPL", asOf: "2026-12-29" }).reason, "explicit_source_required");
  const html = researchTickerContextHtml({ ticker: "AAPL", as_of: "2026-12-29" });
  assert.match(html, /Source <strong>Unknown<\/strong>/);
  assert.doesNotMatch(html, /data-rtc-source="screener"/);
});

function screenerWithoutTicker(ticker) {
  const rows = SCREENER.rows.filter((row) => row.ticker !== ticker);
  const rejected = (SCREENER.rejected || []).filter((row) => row.ticker !== ticker);
  return {
    ...SCREENER,
    rows,
    rejected,
    counts: {
      ...SCREENER.counts,
      accepted_rows: rows.length,
      rejected_rows: rejected.length,
      current_unique_tickers: rows.length + rejected.length,
    },
  };
}

function assertOriginLocked(session, started) {
  assert.equal(started.ok, false);
  assert.equal(started.context.originAuthorized, false);
  const moved = session.navigate("valuation", started.token);
  assert.equal(moved.ok, false);
  assert.equal(session.getState().destination, "");
  const html = researchTickerContextHtml(session.getState());
  assert.match(html, /data-rtc-origin-authorized="false"/);
  assert.match(html, /id="rtcDest-valuation"[^>]*disabled/);
  assert.match(html, /id="rtcReturnOrigin"[^>]*disabled/);
  assert.equal(session.acceptDestinationPayload(started.token, PREFILL_AAPL).ok, false);
}

test("unauthorized or missing-row envelope cannot navigate or enable HTML", () => {
  const unauthorized = { ...SCREENER, authorized: false, authorization: "tenant", audience: "tenant" };
  const session = createResearchTickerContextSession();
  const failed = session.beginFromScreener({ selectedTicker: "AAPL" }, { envelope: unauthorized });
  assert.equal(failed.context.ticker, "AAPL");
  assert.equal(failed.context.as_of, "2026-12-29");
  assert.equal(failed.context.source, "screener");
  assertOriginLocked(session, failed);
  const missing = session.beginFromScreener({ selectedTicker: "AAPL" }, { envelope: screenerWithoutTicker("AAPL") });
  assert.equal(missing.reason, "selected_ticker_absent_from_envelope");
  assert.equal(missing.context.ticker, "AAPL");
  assertOriginLocked(session, missing);
});

test("company-history and valuation are destinations only", () => {
  const session = createResearchTickerContextSession();
  for (const source of ["company-history", "valuation"]) {
    const started = session.beginIntent({
      ticker: "AAPL",
      asOf: "2026-12-29",
      source,
      envelope: SCREENER,
    });
    assert.equal(started.ok, false);
    assert.equal(started.reason, "unsupported_origin");
    assert.equal(started.context.originAuthorized, false);
    assert.equal(session.navigate("watchlists", started.token).ok, false);
    const html = researchTickerContextHtml(session.getState());
    assert.match(html, /data-rtc-origin-authorized="false"/);
    assert.match(html, /disabled/);
  }
  assert.equal(
    classifyResearchTickerContext({
      ticker: "AAPL",
      asOf: "2026-12-29",
      source: "screener",
      originAuthorized: true,
    }).ok,
    true,
  );
});

test("rejected origin invalidates a prior success until a verified origin recovers", () => {
  const { session, started } = startScreener("AAPL");
  assert.equal(started.ok, true);
  assert.equal(started.context.originAuthorized, true);
  const opened = session.navigate("company-history", started.token);
  assert.equal(opened.ok, true);
  const rejected = session.beginFromScreener(
    { selectedTicker: "AAPL" },
    { envelope: { ...SCREENER, authorized: false, authorization: "tenant", audience: "tenant" } },
  );
  assert.equal(rejected.ok, false);
  assert.equal(rejected.context.originAuthorized, false);
  assert.equal(session.acceptDestinationPayload(opened.token, AAPL_HISTORY).reason, "stale_generation");
  assert.equal(session.navigate("valuation", rejected.token).ok, false);
  const lockedHtml = researchTickerContextHtml(session.getState());
  assert.match(lockedHtml, /data-rtc-origin-authorized="false"/);
  assert.match(lockedHtml, /id="rtcDest-company-history"[^>]*disabled/);
  const recovered = session.beginFromScreener({ selectedTicker: "AAPL" }, { envelope: SCREENER });
  assert.equal(recovered.ok, true);
  assert.equal(recovered.context.originAuthorized, true);
  const moved = session.navigate("company-history", recovered.token);
  assert.equal(moved.ok, true);
  assert.equal(session.acceptDestinationPayload(moved.token, AAPL_HISTORY).ok, true);
  const html = researchTickerContextHtml(session.getState());
  assert.match(html, /data-rtc-origin-authorized="true"/);
  assert.doesNotMatch(html, /id="rtcDest-valuation"[^>]*disabled/);
});
