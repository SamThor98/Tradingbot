import { fileURLToPath } from "node:url";
/**
 * Candidate-aware ticker-context policy. Actual report105/108/111 envelopes.
 * No network, no dashboard reload, no frozen-module edit.
 */

import test from "node:test";
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";

import {
  RESEARCH_TICKER_CONTEXT_CANDIDATE_HISTORY_PATH,
  RESEARCH_TICKER_CONTEXT_CANDIDATE_HISTORY_TICKERS,
  RESEARCH_TICKER_CONTEXT_CANDIDATE_POLICY_INTEGRATION,
  RESEARCH_TICKER_CONTEXT_CANDIDATE_POLICY_SCHEMA_ID,
  RESEARCH_TICKER_CONTEXT_ELEVEN_HISTORY_TICKERS,
  RESEARCH_TICKER_CONTEXT_ORIGINAL_HISTORY_TICKERS,
  bindResearchTickerContextCandidatePolicy,
  candidatePolicyCompanyHistoryLane,
  classifyCandidatePolicyDestinationPayload,
  classifyCandidatePolicyHistoryPayload,
  classifyOriginalCompanyHistoryPayload,
  classifyResearchTickerCandidatePolicyContext,
  createResearchTickerContextCandidatePolicySession,
  isAliasForbiddenTicker,
  researchTickerContextCandidatePolicyCompanyHistoryPath,
  researchTickerContextCandidatePolicyHtml,
} from "../../webapp/static/modules/researchTickerContextCandidatePolicy.js";
import { classifyCandidateCompanyHistoryPayload } from "../../webapp/static/modules/researchCandidateCompanyHistory.js";
import { classifyCompanyOperatingHistoryPayload } from "../../webapp/static/modules/researchCompanyOperatingHistory.js";
import {
  createResearchTickerContextSession,
  researchTickerContextCompanyHistoryPath,
} from "../../webapp/static/modules/researchTickerContext.js";
import { createBlankWorkbookSet } from "../../webapp/static/modules/valuationWorkbook.js";
import {
  applyWatchlistEvent,
  createEmptyWatchlistCollection,
} from "../../webapp/static/modules/researchWatchlists.js";

const MODULE_SRC = readFileSync(
  new URL("../../webapp/static/modules/researchTickerContextCandidatePolicy.js", import.meta.url),
  "utf8",
);
const FROZEN_SRC = readFileSync(
  new URL("../../webapp/static/modules/researchTickerContext.js", import.meta.url),
);
const FROZEN_TEST_SRC = readFileSync(
  new URL("./researchTickerContext.test.mjs", import.meta.url),
);
const CONTEXT_ROOT = fileURLToPath(new URL("../fixtures/js_envelopes/report107_ticker_context_host", import.meta.url));
const CANDIDATE_ROOT = fileURLToPath(new URL("../fixtures/js_envelopes/report110_candidate_history_renderer", import.meta.url));

// The reviewed hashes were taken from CRLF checkouts. Hash that form so Linux agrees.
function sha256(buf) {
  return createHash("sha256").update(buf.toString("utf8").replace(/\r?\n/g, "\r\n")).digest("hex");
}

function loadJson(path) {
  return JSON.parse(readFileSync(path, "utf8"));
}

function clone(value) {
  return JSON.parse(JSON.stringify(value));
}

const SCREENER = loadJson(`${CONTEXT_ROOT}/cached_screener_actual.json`).data;
const AAPL_HISTORY = loadJson(`${CONTEXT_ROOT}/company_history_aapl.json`).data;
const NVDA_HISTORY = loadJson(`${CONTEXT_ROOT}/company_history_nvda.json`).data;
const CVX_HISTORY = loadJson(`${CONTEXT_ROOT}/company_history_cvx.json`).data;
const MSFT_REJECTED_ORIGINAL = loadJson(`${CONTEXT_ROOT}/company_history_msft_rejected.json`).data;
const WRONG_HISTORY = loadJson(`${CONTEXT_ROOT}/company_history_wrong_cutoff.json`).data;
const PREFILL_MSFT = loadJson(`${CONTEXT_ROOT}/valuation_prefill_msft.json`).data;
const WATCH_AAPL_NVDA = loadJson(`${CONTEXT_ROOT}/watchlist_market_aapl_nvda.json`).data;
const WATCH_MSFT = loadJson(`${CONTEXT_ROOT}/watchlist_market_msft.json`).data;
const WATCH_WRONG = loadJson(`${CONTEXT_ROOT}/watchlist_market_wrong_cutoff.json`).data;
const PREFILL_WRONG = loadJson(`${CONTEXT_ROOT}/valuation_prefill_wrong_cutoff.json`).data;
const SCREENER_WRONG = loadJson(`${CONTEXT_ROOT}/cached_screener_wrong_cutoff.json`).data;

const CANDIDATE_PAYLOADS = Object.freeze({
  MSFT: loadJson(`${CANDIDATE_ROOT}/msft_operator.json`),
  CAT: loadJson(`${CANDIDATE_ROOT}/cat_operator.json`),
  AMZN: loadJson(`${CANDIDATE_ROOT}/amzn_operator.json`),
  AVGO: loadJson(`${CANDIDATE_ROOT}/avgo_operator.json`),
  AMD: loadJson(`${CANDIDATE_ROOT}/amd_operator.json`),
  META: loadJson(`${CANDIDATE_ROOT}/meta_operator.json`),
  GOOGL: loadJson(`${CANDIDATE_ROOT}/googl_operator.json`),
  WMT: loadJson(`${CANDIDATE_ROOT}/wmt_operator.json`),
});
const TENANT_MSFT = loadJson(`${CANDIDATE_ROOT}/tenant_msft.json`);
const TENANT_META = loadJson(`${CANDIDATE_ROOT}/tenant_meta.json`);
const WRONG_CUTOFF_MSFT = loadJson(`${CANDIDATE_ROOT}/wrong_cutoff_msft.json`);
const WRONG_CUTOFF_META = loadJson(`${CANDIDATE_ROOT}/wrong_cutoff_meta.json`);
const GOOG_REJECTED = loadJson(`${CANDIDATE_ROOT}/goog_rejected_shard.json`);
const META_REJECTED_FIRST5 = loadJson(`${CANDIDATE_ROOT}/meta_rejected_first5.json`);
const WMT_REJECTED_FIRST5 = loadJson(`${CANDIDATE_ROOT}/wmt_rejected.json`);
const AAPL_REJECTED_CANDIDATE = loadJson(`${CANDIDATE_ROOT}/aapl_rejected.json`);

function startScreener(ticker, sessionOptions = {}) {
  const session = createResearchTickerContextCandidatePolicySession(sessionOptions);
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

function validateCandidateRenderer(payload, expected = {}) {
  const ticker = expected.ticker || expected.expectedTicker;
  if (RESEARCH_TICKER_CONTEXT_ORIGINAL_HISTORY_TICKERS.includes(ticker)) {
    return { ok: false, reason: "original_ticker_not_candidate" };
  }
  return classifyCandidateCompanyHistoryPayload(payload, { expectedTicker: ticker });
}

test("frozen module and legacy 17-test file stay unchanged", () => {
  assert.equal(sha256(FROZEN_SRC), "77785ae3faaf86e358e479f90db6fd25585778b12b78a0d3992c19be60522a5e");
  assert.equal(sha256(FROZEN_TEST_SRC), "df22414e7f7184b620ba0f040d983ee885581b745ac92a73d7fab0e3782895b8");
  assert.equal(researchTickerContextCompanyHistoryPath("MSFT", "2026-12-29"), "");
  assert.equal(
    researchTickerContextCompanyHistoryPath("AAPL", "2026-12-29"),
    "/api/research-desk/company-operating-history?ticker=AAPL&as_of=2026-12-29",
  );
  const frozen = createResearchTickerContextSession();
  const started = frozen.beginFromScreener({ selectedTicker: "MSFT" }, { envelope: SCREENER });
  const moved = frozen.navigate("company-history", started.token);
  assert.equal(moved.reason, "ticker_not_reviewed");
});

test("policy module stays fetch-free and uses a fixed 11-name scope", () => {
  assert.doesNotMatch(MODULE_SRC, /\bfetch\s*\(/);
  assert.doesNotMatch(MODULE_SRC, /XMLHttpRequest|localStorage|sessionStorage/);
  assert.doesNotMatch(MODULE_SRC, /\|\|\s*[\"']AAPL[\"']/);
  assert.doesNotMatch(MODULE_SRC, /schwab|yfinance|polygon|sec\.gov/i);
  assert.equal(MODULE_SRC.includes("8182"), false);
  assert.equal(MODULE_SRC.includes("8183"), false);
  assert.deepEqual([...RESEARCH_TICKER_CONTEXT_ORIGINAL_HISTORY_TICKERS], ["AAPL", "NVDA", "CVX"]);
  assert.deepEqual(
    [...RESEARCH_TICKER_CONTEXT_CANDIDATE_HISTORY_TICKERS],
    ["MSFT", "CAT", "AMZN", "AVGO", "AMD", "META", "GOOGL", "WMT"],
  );
  assert.deepEqual(
    [...RESEARCH_TICKER_CONTEXT_ELEVEN_HISTORY_TICKERS],
    ["AAPL", "NVDA", "CVX", "MSFT", "CAT", "AMZN", "AVGO", "AMD", "META", "GOOGL", "WMT"],
  );
  assert.equal(RESEARCH_TICKER_CONTEXT_CANDIDATE_POLICY_INTEGRATION.mounted, false);
  assert.equal(RESEARCH_TICKER_CONTEXT_CANDIDATE_POLICY_INTEGRATION.autoFetch, false);
  assert.equal(RESEARCH_TICKER_CONTEXT_CANDIDATE_POLICY_INTEGRATION.explicitLoadOnly, true);
  assert.equal(RESEARCH_TICKER_CONTEXT_CANDIDATE_POLICY_INTEGRATION.fallbackTicker, "");
  assert.equal(candidatePolicyCompanyHistoryLane("AAPL"), "original");
  assert.equal(candidatePolicyCompanyHistoryLane("META"), "candidate");
  assert.equal(candidatePolicyCompanyHistoryLane("GOOG"), "unavailable");
  assert.equal(isAliasForbiddenTicker("ASML"), true);
});

test("path builder keeps original and candidate endpoints distinct", () => {
  assert.equal(
    researchTickerContextCandidatePolicyCompanyHistoryPath("AAPL", "2026-12-29"),
    "/api/research-desk/company-operating-history?ticker=AAPL&as_of=2026-12-29",
  );
  assert.equal(
    researchTickerContextCandidatePolicyCompanyHistoryPath("MSFT", "2026-12-29"),
    `${RESEARCH_TICKER_CONTEXT_CANDIDATE_HISTORY_PATH}?ticker=MSFT&as_of=2026-12-29`,
  );
  assert.equal(
    researchTickerContextCandidatePolicyCompanyHistoryPath("WMT", "2026-12-29"),
    "/api/research-desk/candidate-company-operating-history?ticker=WMT&as_of=2026-12-29",
  );
  assert.equal(researchTickerContextCandidatePolicyCompanyHistoryPath("GOOG", "2026-12-29"), "");
  assert.equal(researchTickerContextCandidatePolicyCompanyHistoryPath("ASML", "2026-12-29"), "");
  assert.equal(researchTickerContextCandidatePolicyCompanyHistoryPath("AAPL", "2026-12-28"), "");
  assert.equal(researchTickerContextCandidatePolicyCompanyHistoryPath("MSFT&as_of=2026-12-28", "2026-12-29"), "");
});

test("actual original and candidate envelopes keep signed identities", () => {
  assert.equal(SCREENER.as_of, "2026-12-29");
  assert.equal(SCREENER.rows.find((row) => row.ticker === "MSFT").close, 461.84);
  assert.equal(SCREENER.rows.find((row) => row.ticker === "META").close, 722.07);
  assert.equal(SCREENER.rows.find((row) => row.ticker === "GOOGL").close, 285.55);
  assert.equal(SCREENER.rows.find((row) => row.ticker === "WMT").close, 124.61);
  assert.equal(classifyOriginalCompanyHistoryPayload(AAPL_HISTORY, { ticker: "AAPL", asOf: "2026-12-29" }).ok, true);
  assert.equal(AAPL_HISTORY.quarters[0].revenue.raw, 114477000000);
  assert.equal(NVDA_HISTORY.receipts.length, 71);
  assert.equal(CVX_HISTORY.status, "partial");
  for (const ticker of RESEARCH_TICKER_CONTEXT_CANDIDATE_HISTORY_TICKERS) {
    const payload = CANDIDATE_PAYLOADS[ticker];
    const gate = classifyCandidatePolicyHistoryPayload(payload, { ticker, asOf: "2026-12-29" });
    assert.equal(gate.ok, true, `${ticker}:${gate.reason}`);
    assert.equal(payload.authorization, "canonical_quarantine");
    assert.equal(payload.quarters.length, 12);
    assert.equal(payload.pit_eligible, false);
    assert.equal(payload.alpha, null);
  }
  assert.equal(CANDIDATE_PAYLOADS.MSFT.source_profile, "candidate_reviewed_quarantine");
  assert.equal(CANDIDATE_PAYLOADS.MSFT.receipts.length, 65);
  assert.equal(CANDIDATE_PAYLOADS.MSFT.quarters[0].revenue.raw, 92279000000);
  assert.equal(CANDIDATE_PAYLOADS.META.source_profile, "shard_reviewed_quarantine");
  assert.equal(CANDIDATE_PAYLOADS.META.receipts.length, 75);
  assert.equal(CANDIDATE_PAYLOADS.META.quarters[0].revenue.raw, 64601000000);
  assert.equal(CANDIDATE_PAYLOADS.GOOGL.receipts.length, 74);
  assert.equal(CANDIDATE_PAYLOADS.WMT.receipts.length, 60);
  assert.equal(CANDIDATE_PAYLOADS.WMT.quarters[0].revenue.raw, null);
});

test("original three names accept actual envelopes on the original path", () => {
  for (const [ticker, payload] of [
    ["AAPL", AAPL_HISTORY],
    ["NVDA", NVDA_HISTORY],
    ["CVX", CVX_HISTORY],
  ]) {
    const { session, started } = startScreener(ticker);
    assert.equal(started.ok, true, ticker);
    assert.equal(started.context.originAuthorized, true);
    const moved = session.navigate("company-history", started.token);
    assert.equal(moved.ok, true, ticker);
    assert.equal(moved.companyHistoryLane, "original");
    assert.equal(moved.explicitLoadRequired, true);
    assert.equal(moved.sideEffects.fetch, false);
    assert.equal(
      moved.companyHistoryPath,
      `/api/research-desk/company-operating-history?ticker=${ticker}&as_of=2026-12-29`,
    );
    const accepted = session.acceptDestinationPayload(moved.token, payload);
    assert.equal(accepted.ok, true, accepted.reason);
    assert.equal(accepted.context.acceptedPayloadTicker, ticker);
  }
});

test("eight candidates require explicit Load and a validated renderer callback", () => {
  for (const ticker of RESEARCH_TICKER_CONTEXT_CANDIDATE_HISTORY_TICKERS) {
    const { session, started } = startScreener(ticker, { validateCandidateRenderer });
    assert.equal(started.ok, true, ticker);
    const moved = session.navigate("company-history", started.token);
    assert.equal(moved.ok, true, ticker);
    assert.equal(moved.companyHistoryLane, "candidate");
    assert.equal(moved.explicitLoadRequired, true);
    assert.equal(moved.sideEffects.fetch, false);
    assert.equal(moved.sideEffects.addToWatchlist, false);
    assert.equal(moved.sideEffects.prefillValuation, false);
    assert.equal(
      moved.companyHistoryPath,
      `/api/research-desk/candidate-company-operating-history?ticker=${ticker}&as_of=2026-12-29`,
    );
    assert.match(moved.context.destinationReason, /Company History/);
    assert.doesNotMatch(moved.context.destinationReason, /explicit Load/);
    const html = researchTickerContextCandidatePolicyHtml(moved.context);
    assert.match(html, new RegExp(`data-rtc-ticker="${ticker}"`));
    assert.match(html, /data-rtc-history-lane="candidate"/);
    assert.match(html, /data-rtc-explicit-load="true"/);
    assert.doesNotMatch(html, /not PIT, not a backtest, and not alpha/);
    const accepted = session.acceptDestinationPayload(moved.token, CANDIDATE_PAYLOADS[ticker]);
    assert.equal(accepted.ok, true, `${ticker}:${accepted.reason}`);
    assert.equal(accepted.context.acceptedPayloadTicker, ticker);
  }
});

test("candidate payloads are not accepted without a validated renderer callback", () => {
  const { session, started } = startScreener("MSFT");
  const moved = session.navigate("company-history", started.token);
  assert.equal(moved.ok, true);
  const missing = session.acceptDestinationPayload(moved.token, CANDIDATE_PAYLOADS.MSFT);
  assert.equal(missing.ok, false);
  assert.equal(missing.reason, "validated_renderer_required");
  const rejected = session.acceptDestinationPayload(moved.token, CANDIDATE_PAYLOADS.MSFT, {
    validateCandidateRenderer: () => ({ ok: false, reason: "renderer_failed" }),
  });
  assert.equal(rejected.reason, "validated_renderer_rejected");
  const accepted = session.acceptDestinationPayload(moved.token, CANDIDATE_PAYLOADS.MSFT, {
    validateCandidateRenderer,
  });
  assert.equal(accepted.ok, true, accepted.reason);
});

test("classifiers keep original and candidate source profiles separate", () => {
  assert.equal(classifyCompanyOperatingHistoryPayload(CANDIDATE_PAYLOADS.MSFT).ok, false);
  assert.equal(classifyOriginalCompanyHistoryPayload(CANDIDATE_PAYLOADS.MSFT, { ticker: "MSFT" }).ok, false);
  assert.equal(classifyCandidatePolicyHistoryPayload(AAPL_HISTORY, { ticker: "AAPL" }).ok, false);
  assert.equal(classifyCandidateCompanyHistoryPayload(CANDIDATE_PAYLOADS.META, { expectedTicker: "META" }).ok, true);
  assert.equal(classifyCompanyOperatingHistoryPayload(CANDIDATE_PAYLOADS.META).ok, false);
  assert.equal(classifyCandidatePolicyHistoryPayload(CANDIDATE_PAYLOADS.META, { ticker: "MSFT" }).reason, "response_identity_mismatch");
  const mixedProfile = clone(CANDIDATE_PAYLOADS.MSFT);
  mixedProfile.source_profile = "shard_reviewed_quarantine";
  assert.equal(classifyCandidatePolicyHistoryPayload(mixedProfile, { ticker: "MSFT" }).reason, "candidate_source_profile_required");
  const mixedAuth = clone(CANDIDATE_PAYLOADS.META);
  mixedAuth.authorization = "operator";
  assert.equal(classifyCandidatePolicyHistoryPayload(mixedAuth, { ticker: "META" }).reason, "unauthorized");
  const mixedOriginal = clone(AAPL_HISTORY);
  mixedOriginal.source_profile = "candidate_reviewed_quarantine";
  mixedOriginal.authorization = "canonical_quarantine";
  assert.equal(classifyOriginalCompanyHistoryPayload(mixedOriginal, { ticker: "AAPL" }).ok, false);
});

test("GOOG and ASML never substitute GOOGL or another reviewed name", () => {
  const goog = startScreener("GOOG");
  assert.equal(goog.started.ok, true, goog.started.reason);
  const moved = goog.session.navigate("company-history", goog.started.token);
  assert.equal(moved.ok, false);
  assert.equal(moved.reason, "alias_substitution_forbidden");
  assert.equal(moved.companyHistoryPath, "");
  assert.equal(moved.context.ticker, "GOOG");
  const html = researchTickerContextCandidatePolicyHtml(moved.context);
  assert.match(html, /GOOG Company History is unavailable/);
  assert.doesNotMatch(html, /GOOG is not replaced with GOOGL/);
  assert.doesNotMatch(html, /data-rtc-ticker="GOOGL"/);
  assert.equal(goog.session.acceptDestinationPayload(moved.token, CANDIDATE_PAYLOADS.GOOGL).ok, false);
  assert.equal(classifyCandidatePolicyHistoryPayload(GOOG_REJECTED, { ticker: "GOOG" }).ok, false);
  const asml = startScreener("ASML");
  assert.equal(asml.started.ok, false);
  assert.equal(asml.started.reason, "selected_ticker_absent_from_envelope");
  assert.equal(asml.started.context.originAuthorized, false);
  assert.equal(researchTickerContextCandidatePolicyCompanyHistoryPath("ASML", "2026-12-29"), "");
});

test("wrong ticker, invalid, tenant, and cutoff payloads fail closed", () => {
  const { session, started } = startScreener("MSFT", { validateCandidateRenderer });
  const moved = session.navigate("company-history", started.token);
  assert.equal(session.acceptDestinationPayload(moved.token, CANDIDATE_PAYLOADS.CAT).reason, "response_identity_mismatch");
  assert.equal(session.acceptDestinationPayload(moved.token, AAPL_HISTORY).ok, false);
  assert.equal(session.acceptDestinationPayload(moved.token, TENANT_MSFT).ok, false);
  assert.equal(session.acceptDestinationPayload(moved.token, WRONG_CUTOFF_MSFT).ok, false);
  assert.equal(session.acceptDestinationPayload(moved.token, MSFT_REJECTED_ORIGINAL).ok, false);
  assert.equal(session.acceptDestinationPayload(moved.token, WRONG_HISTORY).ok, false);
  assert.equal(session.acceptDestinationPayload(moved.token, META_REJECTED_FIRST5).ok, false);
  assert.equal(session.acceptDestinationPayload(moved.token, WMT_REJECTED_FIRST5).ok, false);
  assert.equal(session.acceptDestinationPayload(moved.token, AAPL_REJECTED_CANDIDATE).ok, false);
  const meta = startScreener("META", { validateCandidateRenderer });
  const metaMoved = meta.session.navigate("company-history", meta.started.token);
  assert.equal(meta.session.acceptDestinationPayload(metaMoved.token, TENANT_META).ok, false);
  assert.equal(meta.session.acceptDestinationPayload(metaMoved.token, WRONG_CUTOFF_META).ok, false);
  assert.equal(meta.session.acceptDestinationPayload(metaMoved.token, CANDIDATE_PAYLOADS.MSFT).reason, "response_identity_mismatch");
  assert.equal(classifyCandidatePolicyHistoryPayload(CANDIDATE_PAYLOADS.MSFT, { ticker: "CAT" }).ok, false);
  const tamperedCount = clone(CANDIDATE_PAYLOADS.MSFT);
  tamperedCount.receipts = tamperedCount.receipts.slice(0, 64);
  assert.equal(classifyCandidatePolicyHistoryPayload(tamperedCount, { ticker: "MSFT" }).reason, "receipt_count_mismatch");
  const tamperedId = clone(CANDIDATE_PAYLOADS.META);
  tamperedId.identity.cik = "0000000000";
  assert.equal(classifyCandidatePolicyHistoryPayload(tamperedId, { ticker: "META" }).reason, "identity_pin_mismatch");
  const filledWmt = clone(CANDIDATE_PAYLOADS.WMT);
  filledWmt.quarters[0].revenue.status = "measured";
  filledWmt.quarters[0].revenue.raw = 1;
  filledWmt.quarters[0].revenue.value = "0.000001";
  assert.equal(classifyCandidatePolicyHistoryPayload(filledWmt, { ticker: "WMT" }).ok, false);
  const filledGoogl = clone(CANDIDATE_PAYLOADS.GOOGL);
  const q4 = filledGoogl.quarters.find((row) => row.end === "2025-12-31");
  q4.revenue.status = "measured";
  q4.revenue.raw = 1;
  q4.revenue.value = "0.000001";
  assert.equal(classifyCandidatePolicyHistoryPayload(filledGoogl, { ticker: "GOOGL" }).ok, false);
  assert.equal(SCREENER_WRONG.reason, "as_of_must_be_fixed_cutoff");
  assert.equal(classifyResearchTickerCandidatePolicyContext({ ticker: "MSFT", asOf: "2026-12-28", source: "screener" }).ok, false);
});

test("stale generation and later direct ticker starts drop older candidate payloads", () => {
  const { session, started: first } = startScreener("MSFT", { validateCandidateRenderer });
  const firstNav = session.navigate("company-history", first.token);
  const second = session.beginFromScreener({ selectedTicker: "META" }, { envelope: SCREENER });
  assert.equal(session.navigate("company-history", first.token).reason, "stale_generation");
  assert.equal(session.acceptDestinationPayload(firstNav.token, CANDIDATE_PAYLOADS.MSFT).reason, "stale_generation");
  const secondNav = session.navigate("company-history", second.token);
  assert.equal(session.acceptDestinationPayload(secondNav.token, CANDIDATE_PAYLOADS.META).ok, true);
  const history = session.navigate("valuation", secondNav.token);
  assert.equal(session.acceptDestinationPayload(secondNav.token, CANDIDATE_PAYLOADS.META).reason, "stale_generation");
  const returned = session.returnToOrigin();
  assert.equal(returned.context.destination, "");
  assert.equal(session.acceptDestinationPayload(history.token, PREFILL_MSFT).reason, "stale_generation");
  assert.equal(session.acceptDestinationPayload(returned.token, CANDIDATE_PAYLOADS.META).reason, "no_active_destination");
});

test("preserved watchlist and workbook state stay unchanged and fail closed when mutated", () => {
  const watchlist = createEmptyWatchlistCollection();
  const workbook = createBlankWorkbookSet();
  let live = { watchlist, workbook };
  const session = createResearchTickerContextCandidatePolicySession({
    preserved: live,
    readPreserved: () => live,
    validateCandidateRenderer,
  });
  const started = session.beginFromScreener({ selectedTicker: "MSFT" }, { envelope: SCREENER });
  const watch = session.navigate("watchlists", started.token);
  assert.equal(watch.ok, true);
  assert.match(watch.context.destinationReason, /Watchlists/);
  assert.equal(watchlist.groups.length, 0);
  const acceptedWatch = session.acceptDestinationPayload(watch.token, WATCH_MSFT);
  assert.equal(acceptedWatch.ok, true, acceptedWatch.reason);
  const valuation = session.navigate("valuation", watch.token);
  assert.equal(valuation.ok, true);
  assert.equal(workbook.companies[0].draft.identity.ticker, "");
  const acceptedPrefill = session.acceptDestinationPayload(valuation.token, PREFILL_MSFT);
  assert.equal(acceptedPrefill.ok, true, acceptedPrefill.reason);
  live = {
    watchlist: applyWatchlistEvent(watchlist, { type: "addGroup", name: "Mutated" }).state,
    workbook,
  };
  const mutated = session.navigate("company-history", valuation.token);
  assert.equal(mutated.ok, false);
  assert.equal(mutated.reason, "preserved_state_changed");
  assert.equal(session.getState().destination, "company-history");
  const html = researchTickerContextCandidatePolicyHtml(session.getState());
  assert.match(html, /data-rtc-destination-status="unavailable"/);
});

test("origin authorization, exact membership, and rejected navigation stay fail-closed", () => {
  const unauthorized = { ...SCREENER, authorized: false, authorization: "tenant", audience: "tenant" };
  const session = createResearchTickerContextCandidatePolicySession({ validateCandidateRenderer });
  const failed = session.beginFromScreener({ selectedTicker: "MSFT" }, { envelope: unauthorized });
  assert.equal(failed.ok, false);
  assert.equal(failed.context.originAuthorized, false);
  const moved = session.navigate("company-history", failed.token);
  assert.equal(moved.ok, false);
  assert.equal(moved.reason, "origin_unauthorized");
  assert.equal(session.getState().destination, "");
  const html = researchTickerContextCandidatePolicyHtml(session.getState());
  assert.match(html, /data-rtc-origin-authorized="false"/);
  assert.match(html, /id="rtcDest-company-history"[^>]*disabled/);
  const missing = session.beginFromScreener({ selectedTicker: "ZZZZ" }, { envelope: SCREENER });
  assert.equal(missing.reason, "selected_ticker_absent_from_envelope");
  const watchlist = seededWatchlist("NVDA");
  assert.equal(session.beginFromWatchlist(watchlist, { envelope: WATCH_MSFT }).reason, "selected_ticker_absent_from_envelope");
  const recovered = session.beginFromScreener({ selectedTicker: "NVDA" }, { envelope: SCREENER });
  assert.equal(recovered.ok, true);
  const watchStarted = session.beginFromWatchlist(watchlist, { envelope: WATCH_AAPL_NVDA });
  assert.equal(watchStarted.ok, true, watchStarted.reason);
  assert.equal(
    session.beginIntent({
      ticker: "AAPL",
      asOf: "2026-12-29",
      source: "company-history",
      envelope: SCREENER,
    }).reason,
    "unsupported_origin",
  );
  const restarted = session.beginFromScreener({ selectedTicker: "AAPL" }, { envelope: SCREENER });
  const watchMoved = session.navigate("watchlists", restarted.token);
  assert.equal(session.acceptDestinationPayload(watchMoved.token, WATCH_WRONG).reason, "fixed_cutoff_required");
  const valuationMoved = session.navigate("valuation", watchMoved.token);
  assert.equal(session.acceptDestinationPayload(valuationMoved.token, PREFILL_WRONG).reason, "fixed_cutoff_required");
});

test("expected identity overrides and binder explicit intent stay intact", () => {
  const { session, started } = startScreener("CAT", { validateCandidateRenderer });
  const moved = session.navigate("company-history", started.token);
  const override = session.acceptDestinationPayload(moved.token, CANDIDATE_PAYLOADS.CAT, {
    expectedTicker: "MSFT",
    expectedAsOf: "2026-12-29",
    validateCandidateRenderer,
  });
  assert.equal(override.reason, "expected_identity_override");
  const matched = session.acceptDestinationPayload(moved.token, CANDIDATE_PAYLOADS.CAT, {
    expectedTicker: "CAT",
    expectedAsOf: "2026-12-29",
    validateCandidateRenderer,
  });
  assert.equal(matched.ok, true, matched.reason);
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
  const unbind = bindResearchTickerContextCandidatePolicy(root, {
    onNavigate: (event) => calls.push(["nav", event.destination, event.intent]),
    onReturn: (event) => calls.push(["return", event.intent, event.via || "click"]),
  });
  const dest = {
    disabled: false,
    getAttribute(name) {
      return name === "data-rtc-dest" ? "company-history" : null;
    },
  };
  listeners.click[0]({ target: dest });
  listeners.keydown[0]({ key: "Escape", preventDefault() {} });
  assert.deepEqual(calls, [
    ["nav", "company-history", "explicit_user"],
    ["return", "explicit_user", "escape"],
  ]);
  unbind();
  assert.equal(RESEARCH_TICKER_CONTEXT_CANDIDATE_POLICY_SCHEMA_ID, "cio_research_ticker_context_candidate_policy_v1");
  assert.equal(
    classifyCandidatePolicyDestinationPayload("company-history", CANDIDATE_PAYLOADS.AMD, {
      ticker: "AMD",
      asOf: "2026-12-29",
    }).ok,
    true,
  );
});
