/**
 * Pure client-side research ticker context and navigation.
 * Explicit user intent only. No fetch, no watchlist mutation, no valuation
 * prefill/apply, no holdings, no ticker substitution, no query injection.
 *
 * Host integration (do not edit consumers in this file):
 *   import {
 *     createResearchTickerContextSession,
 *     researchTickerContextHtml,
 *     bindResearchTickerContext,
 *     classifyResearchTickerContext,
 *     classifyDestinationPayload,
 *   } from "./modules/researchTickerContext.js";
 *
 * Screener and watchlist starts require the rendered authorized envelope.
 * Destination payloads are classified by destination. expectedTicker/asOf
 * never override the session identity. Destination changes and return bump
 * generation. Company History outside AAPL/NVDA/CVX stays unavailable.
 */

import { escapeHtml } from "./format.js";
import { classifyCachedScreenerPayload } from "./researchCachedScreener.js";
import { classifyCompanyOperatingHistoryPayload } from "./researchCompanyOperatingHistory.js";
import { verifyWatchlistMarketPayload } from "./researchWatchlists.js";

export const RESEARCH_TICKER_CONTEXT_SCHEMA_ID = "cio_research_ticker_context_v1";
export const RESEARCH_TICKER_CONTEXT_FIXED_AS_OF = "2026-12-29";
export const RESEARCH_TICKER_CONTEXT_HEADING = "Carry this exact ticker into the next research view.";
export const RESEARCH_TICKER_CONTEXT_COMPANY_HISTORY_TICKERS = Object.freeze(["AAPL", "NVDA", "CVX"]);
export const RESEARCH_TICKER_CONTEXT_ORIGINS = Object.freeze(["screener", "watchlists"]);
export const RESEARCH_TICKER_CONTEXT_SOURCES = RESEARCH_TICKER_CONTEXT_ORIGINS;
export const RESEARCH_TICKER_CONTEXT_DESTINATIONS = Object.freeze(["company-history", "watchlists", "valuation"]);
export const RESEARCH_TICKER_CONTEXT_COMPANY_HISTORY_PATH = "/api/research-desk/company-operating-history";
export const VALUATION_PREFILL_SCHEMA_ID = "valuation_workbook_sources_v1";
export const WATCHLIST_MARKET_SCHEMA_ID = "research_watchlist_market_data_v1";
export const UNKNOWN = "Unknown";

const TICKER_RE = /^[A-Z][A-Z0-9.-]{0,9}$/;
const QUERY_INJECTION_RE = /[&=?#/%\\\s<>'"`]|%3d|%26/i;
const HOLDINGS_KEYS = Object.freeze([
  "holdings",
  "portfolio",
  "positions",
  "private_holdings",
  "account",
  "accounts",
  "buying_power",
  "orders",
]);
const DESTINATION_LABELS = Object.freeze({
  "company-history": "Company History",
  watchlists: "Watchlists",
  valuation: "Valuation",
});
const SOURCE_LABELS = Object.freeze({
  screener: "Screener",
  watchlists: "Watchlists",
  "company-history": "Company History",
  valuation: "Valuation",
});
const FALSE_QUALIFICATION_FLAGS = Object.freeze([
  "qualification",
  "historical_qualification",
  "promotion",
  "alpha_claim",
  "pit_certified",
  "pit_eligible",
  "backtest_eligible",
  "places_order",
]);

function isPlainObject(value) {
  return Boolean(value) && typeof value === "object" && !Array.isArray(value);
}

function clone(value) {
  return JSON.parse(JSON.stringify(value));
}

function unwrapPayload(payload) {
  if (isPlainObject(payload?.data) && (payload.ok === true || payload.ok === false || payload.error === null)) {
    return payload.data;
  }
  return payload;
}

export function normalizeResearchTicker(value) {
  if (typeof value !== "string" && typeof value !== "number") return "";
  const raw = String(value).trim();
  if (!raw || QUERY_INJECTION_RE.test(raw)) return "";
  const symbol = raw.toUpperCase();
  return TICKER_RE.test(symbol) ? symbol : "";
}

export function isReviewedCompanyHistoryTicker(ticker) {
  return RESEARCH_TICKER_CONTEXT_COMPANY_HISTORY_TICKERS.includes(normalizeResearchTicker(ticker));
}

export function exactResearchCutoff(value) {
  return typeof value === "string" && value.trim() === RESEARCH_TICKER_CONTEXT_FIXED_AS_OF
    ? RESEARCH_TICKER_CONTEXT_FIXED_AS_OF
    : "";
}

export function researchTickerContextCompanyHistoryPath(ticker, asOf) {
  const symbol = normalizeResearchTicker(ticker);
  if (!isReviewedCompanyHistoryTicker(symbol) || exactResearchCutoff(asOf) !== RESEARCH_TICKER_CONTEXT_FIXED_AS_OF) {
    return "";
  }
  return `${RESEARCH_TICKER_CONTEXT_COMPANY_HISTORY_PATH}?ticker=${symbol}&as_of=${RESEARCH_TICKER_CONTEXT_FIXED_AS_OF}`;
}

export function payloadContainsHoldings(payload) {
  if (!isPlainObject(payload) && !Array.isArray(payload)) return false;
  const stack = [payload];
  while (stack.length) {
    const current = stack.pop();
    if (!isPlainObject(current) && !Array.isArray(current)) continue;
    if (Array.isArray(current)) {
      current.forEach((item) => stack.push(item));
      continue;
    }
    for (const [key, item] of Object.entries(current)) {
      if (HOLDINGS_KEYS.includes(String(key).toLowerCase())) return true;
      if (item && typeof item === "object") stack.push(item);
    }
  }
  return false;
}

function falseQualification(payload) {
  if (!isPlainObject(payload)) return "";
  for (const flag of FALSE_QUALIFICATION_FLAGS) {
    if (payload[flag] === true) return `${flag}_forbidden`;
  }
  return "";
}

export function extractScreenerSelectedTicker(ui) {
  return normalizeResearchTicker(ui?.selectedTicker);
}

export function extractWatchlistSelectedTicker(state) {
  const key = typeof state?.selectedMemberKey === "string" ? state.selectedMemberKey : "";
  const split = key.split("::");
  if (split.length !== 2) return "";
  return normalizeResearchTicker(split[1]);
}

export function screenerEnvelopeContainsTicker(payload, ticker) {
  const data = unwrapPayload(payload);
  const symbol = normalizeResearchTicker(ticker);
  if (!symbol || !isPlainObject(data)) return false;
  const rows = Array.isArray(data.rows) ? data.rows : [];
  const rejected = Array.isArray(data.rejected) ? data.rejected : [];
  return [...rows, ...rejected].some((row) => normalizeResearchTicker(row?.ticker) === symbol);
}

export function watchlistContainsMember(state, ticker) {
  const symbol = normalizeResearchTicker(ticker);
  if (!symbol || !isPlainObject(state) || !Array.isArray(state.groups)) return false;
  return state.groups.some((group) =>
    Array.isArray(group?.members) && group.members.some((member) => normalizeResearchTicker(member?.ticker) === symbol),
  );
}

export function snapshotPreservedResearchState({ watchlist = null, workbook = null } = {}) {
  return {
    watchlist: JSON.stringify(watchlist ?? null),
    workbook: JSON.stringify(workbook ?? null),
  };
}

export function preservedResearchStateUnchanged(before, { watchlist = null, workbook = null } = {}) {
  if (!before || typeof before !== "object") return false;
  return before.watchlist === JSON.stringify(watchlist ?? null) && before.workbook === JSON.stringify(workbook ?? null);
}

export function navigationSideEffects() {
  return Object.freeze({
    fetch: false,
    addToWatchlist: false,
    prefillValuation: false,
    applyValuation: false,
    substituteTicker: false,
    exposeHoldings: false,
  });
}

function availabilityFor(ticker, asOf) {
  const symbol = normalizeResearchTicker(ticker);
  const cutoff = exactResearchCutoff(asOf);
  if (!symbol) {
    return {
      companyHistory: "unavailable",
      companyHistoryReason: "exact_ticker_required",
      watchlists: "unavailable",
      watchlistsReason: "exact_ticker_required",
      valuation: "unavailable",
      valuationReason: "exact_ticker_required",
    };
  }
  if (!cutoff) {
    return {
      companyHistory: "unavailable",
      companyHistoryReason: "fixed_cutoff_required",
      watchlists: "unavailable",
      watchlistsReason: "fixed_cutoff_required",
      valuation: "unavailable",
      valuationReason: "fixed_cutoff_required",
    };
  }
  const reviewed = isReviewedCompanyHistoryTicker(symbol);
  return {
    companyHistory: reviewed ? "available" : "unavailable",
    companyHistoryReason: reviewed ? "reviewed_operating_history" : "ticker_not_reviewed",
    watchlists: "available",
    watchlistsReason: "open_without_adding",
    valuation: "available",
    valuationReason: "open_without_prefill",
  };
}

export function classifyAuthorizedScreenerEnvelope(payload) {
  if (payloadContainsHoldings(payload)) return { ok: false, reason: "holdings_forbidden" };
  const data = unwrapPayload(payload);
  const classified = classifyCachedScreenerPayload(data);
  if (!classified.ok) return { ok: false, reason: classified.reason || "screener_envelope_unavailable" };
  if (data.qualification !== false) return { ok: false, reason: "qualification_forbidden" };
  const banned = falseQualification(data);
  if (banned) return { ok: false, reason: banned };
  if (exactResearchCutoff(data.as_of) !== RESEARCH_TICKER_CONTEXT_FIXED_AS_OF) {
    return { ok: false, reason: "fixed_cutoff_required" };
  }
  return { ok: true, reason: "", data };
}

export function classifyAuthorizedWatchlistEnvelope(payload, ticker) {
  if (payloadContainsHoldings(payload)) return { ok: false, reason: "holdings_forbidden" };
  const data = unwrapPayload(payload);
  if (!isPlainObject(data)) return { ok: false, reason: "payload_unavailable" };
  if (data.schema_id !== WATCHLIST_MARKET_SCHEMA_ID) return { ok: false, reason: "invalid_schema" };
  if (data.audience !== "operator" || data.authorized !== true || data.authorization !== "operator") {
    return { ok: false, reason: "unauthorized" };
  }
  if (data.status !== "ok" && data.status !== "partial") {
    return { ok: false, reason: data.reason || "ok_or_partial_required" };
  }
  if (data.qualification !== false) return { ok: false, reason: "qualification_forbidden" };
  if (exactResearchCutoff(data.as_of) !== RESEARCH_TICKER_CONTEXT_FIXED_AS_OF) {
    return { ok: false, reason: "fixed_cutoff_required" };
  }
  const banned = falseQualification(data);
  if (banned) return { ok: false, reason: banned };
  const tickers = Array.isArray(data.tickers)
    ? data.tickers.map((item) => normalizeResearchTicker(item)).filter(Boolean)
    : (Array.isArray(data.rows) ? data.rows.map((row) => normalizeResearchTicker(row?.ticker)).filter(Boolean) : []);
  const verified = verifyWatchlistMarketPayload(data, { tickers, asOf: RESEARCH_TICKER_CONTEXT_FIXED_AS_OF });
  if (!verified.ok) return { ok: false, reason: verified.error || "watchlist_envelope_unavailable" };
  const symbol = normalizeResearchTicker(ticker);
  if (symbol && !tickers.includes(symbol)) return { ok: false, reason: "selected_ticker_absent_from_envelope" };
  return { ok: true, reason: "", data };
}

export function classifyAuthorizedValuationEnvelope(payload, expected = {}) {
  if (payloadContainsHoldings(payload)) return { ok: false, reason: "holdings_forbidden" };
  const data = unwrapPayload(payload);
  if (!isPlainObject(data)) return { ok: false, reason: "payload_unavailable" };
  if (data.schema_id !== VALUATION_PREFILL_SCHEMA_ID) return { ok: false, reason: "invalid_schema" };
  if (data.audience !== "operator" || data.authorized !== true || data.authorization !== "injected_scope") {
    return { ok: false, reason: "unauthorized" };
  }
  if (data.ok !== true || (data.status !== "ok" && data.status !== "partial")) {
    return { ok: false, reason: data.reason || "ok_or_partial_required" };
  }
  if (exactResearchCutoff(data.as_of) !== RESEARCH_TICKER_CONTEXT_FIXED_AS_OF) {
    return { ok: false, reason: "fixed_cutoff_required" };
  }
  const ticker = normalizeResearchTicker(data.ticker);
  if (!ticker) return { ok: false, reason: "exact_ticker_required" };
  if (expected.ticker && ticker !== normalizeResearchTicker(expected.ticker)) {
    return { ok: false, reason: "response_identity_mismatch" };
  }
  if (expected.asOf && data.as_of !== expected.asOf) {
    return { ok: false, reason: "response_identity_mismatch" };
  }
  const banned = falseQualification(data);
  if (banned) return { ok: false, reason: banned };
  if (!isPlainObject(data.host_apply) || data.host_apply.automatic_workbook_write !== false) {
    return { ok: false, reason: "automatic_workbook_write_forbidden" };
  }
  if (!isPlainObject(data.candidates)) return { ok: false, reason: "candidates_unavailable" };
  return { ok: true, reason: "", data };
}

export function classifyDestinationPayload(destination, payload, expected = {}) {
  if (!RESEARCH_TICKER_CONTEXT_DESTINATIONS.includes(destination)) {
    return { ok: false, reason: "no_active_destination" };
  }
  if (payloadContainsHoldings(payload)) return { ok: false, reason: "holdings_forbidden" };
  const data = unwrapPayload(payload);
  if (!isPlainObject(data)) return { ok: false, reason: "payload_unavailable" };
  if (destination === "company-history") {
    const classified = classifyCompanyOperatingHistoryPayload(data, {
      ticker: expected.ticker,
      asOf: expected.asOf,
    });
    if (!classified.ok) return { ok: false, reason: classified.reason || "payload_unavailable" };
    const banned = falseQualification(data);
    if (banned) return { ok: false, reason: banned };
    if (data.status !== "ok" && data.status !== "partial") {
      return { ok: false, reason: "ok_or_partial_required" };
    }
    if (data.qualification !== false) return { ok: false, reason: "qualification_forbidden" };
    return { ok: true, reason: "", data };
  }
  if (destination === "watchlists") {
    return classifyAuthorizedWatchlistEnvelope(data, expected.ticker);
  }
  return classifyAuthorizedValuationEnvelope(data, expected);
}

export function classifyResearchTickerIdentity(raw = {}) {
  if (payloadContainsHoldings(raw)) {
    return { ok: false, reason: "holdings_forbidden", context: emptyResearchTickerContext() };
  }
  const ticker = normalizeResearchTicker(raw.ticker);
  const asOf = exactResearchCutoff(raw.asOf || raw.as_of);
  const requestedSource = typeof raw.source === "string" ? raw.source : "";
  const source = RESEARCH_TICKER_CONTEXT_ORIGINS.includes(requestedSource) ? requestedSource : "";
  const destination = RESEARCH_TICKER_CONTEXT_DESTINATIONS.includes(raw.destination) ? raw.destination : "";
  if (raw.ticker && !ticker) {
    return { ok: false, reason: "invalid_or_injected_ticker", context: emptyResearchTickerContext() };
  }
  if (!(raw.asOf || raw.as_of) || !asOf) {
    const context = emptyResearchTickerContext();
    context.ticker = ticker;
    context.source = source;
    return { ok: false, reason: "fixed_cutoff_required", context };
  }
  const availability = availabilityFor(ticker, asOf);
  const context = {
    schema_id: RESEARCH_TICKER_CONTEXT_SCHEMA_ID,
    ticker,
    as_of: asOf,
    source,
    destination,
    generation: Number.isInteger(raw.generation) ? raw.generation : 0,
    intent: raw.intent === "explicit_user" ? "explicit_user" : "",
    originFocus: typeof raw.originFocus === "string" ? raw.originFocus : "",
    originAuthorized: false,
    availability,
    sideEffects: navigationSideEffects(),
    destinationStatus: typeof raw.destinationStatus === "string" ? raw.destinationStatus : "",
    destinationReason: typeof raw.destinationReason === "string" ? raw.destinationReason : "",
    acceptedPayloadTicker: normalizeResearchTicker(raw.acceptedPayloadTicker),
  };
  if (!ticker) return { ok: false, reason: "exact_ticker_required", context };
  if (!requestedSource) return { ok: false, reason: "explicit_source_required", context };
  if (!source) return { ok: false, reason: "unsupported_origin", context };
  return { ok: true, reason: "", context };
}

export function classifyResearchTickerContext(raw = {}) {
  const identity = classifyResearchTickerIdentity(raw);
  const context = {
    ...identity.context,
    originAuthorized: raw.originAuthorized === true && identity.ok,
  };
  if (!identity.ok) return { ok: false, reason: identity.reason, context };
  if (raw.originAuthorized !== true) {
    return { ok: false, reason: "origin_unauthorized", context: { ...context, originAuthorized: false } };
  }
  return { ok: true, reason: "", context: { ...context, originAuthorized: true } };
}

export function emptyResearchTickerContext() {
  return {
    schema_id: RESEARCH_TICKER_CONTEXT_SCHEMA_ID,
    ticker: "",
    as_of: "",
    source: "",
    destination: "",
    generation: 0,
    intent: "",
    originFocus: "",
    originAuthorized: false,
    availability: availabilityFor("", ""),
    sideEffects: navigationSideEffects(),
    destinationStatus: "",
    destinationReason: "",
    acceptedPayloadTicker: "",
  };
}

function destinationCopy(context) {
  const ticker = context.ticker || UNKNOWN;
  const availability = context.availability || availabilityFor(context.ticker, context.as_of);
  const history =
    availability.companyHistory === "available"
      ? `${ticker} Company History is available at cutoff ${RESEARCH_TICKER_CONTEXT_FIXED_AS_OF}. Latest-vintage filings are not PIT.`
      : `${ticker} Company History is unavailable. Reviewed coverage is AAPL, NVDA, and CVX. AAPL is not substituted.`;
  return {
    history,
    watchlists: `${ticker} can open Watchlists. This action does not add ${ticker} to a watchlist.`,
    valuation: `${ticker} can open Valuation. This action does not prefill or apply workbook fields.`,
  };
}

export function researchTickerContextHtml(rawState = {}) {
  const classified = classifyResearchTickerContext({
    ...rawState,
    asOf: rawState.as_of || rawState.asOf,
    intent: rawState.intent || "",
    source: rawState.source || "",
    originAuthorized: rawState.originAuthorized === true,
  });
  const context = classified.ok ? classified.context : { ...emptyResearchTickerContext(), ...classified.context };
  const ticker = context.ticker;
  const copy = destinationCopy(context);
  const disabled = !classified.ok || context.originAuthorized !== true;
  const destButtons = RESEARCH_TICKER_CONTEXT_DESTINATIONS.map((destination) => {
    const label = DESTINATION_LABELS[destination];
    const unavailable = destination === "company-history" && context.availability.companyHistory !== "available";
    const pressed = context.destination === destination ? "true" : "false";
    return `<button type="button" id="rtcDest-${destination}" data-rtc-dest="${destination}" aria-pressed="${pressed}" ${
      disabled ? "disabled" : ""
    }>${escapeHtml(`Open ${label} for ${ticker || "no ticker"}`)}${
      unavailable ? ` <span class="rtc-unavailable">unavailable</span>` : ""
    }</button>`;
  }).join("");
  const status = context.destination
    ? `<p class="rtc-status" role="status" data-rtc-destination-status="${escapeHtml(context.destinationStatus || "ready")}">${escapeHtml(
        context.destinationReason || `${DESTINATION_LABELS[context.destination]} is ready for ${ticker} at ${context.as_of}.`,
      )}</p>`
    : `<p class="rtc-status" role="status">Select an exact ticker, then choose a destination. Nothing loads until you click.</p>`;
  return `<section class="research-ticker-context" data-rtc-schema="${RESEARCH_TICKER_CONTEXT_SCHEMA_ID}" data-rtc-ticker="${escapeHtml(
    ticker,
  )}" data-rtc-as-of="${escapeHtml(context.as_of)}" data-rtc-source="${escapeHtml(context.source)}" data-rtc-generation="${escapeHtml(
    String(context.generation || 0),
  )}" data-rtc-destination="${escapeHtml(context.destination)}" data-rtc-origin-authorized="${
    classified.ok && context.originAuthorized === true ? "true" : "false"
  }" tabindex="0" aria-labelledby="rtcHeading">
    <p class="rtc-kicker">Research ticker context</p>
    <h2 id="rtcHeading">${escapeHtml(RESEARCH_TICKER_CONTEXT_HEADING)}</h2>
    <p>Exact ticker <strong data-rtc-exact-ticker>${escapeHtml(ticker || UNKNOWN)}</strong>. Cutoff <strong data-rtc-exact-cutoff>${escapeHtml(
      context.as_of || UNKNOWN,
    )}</strong>. Source <strong>${escapeHtml(SOURCE_LABELS[context.source] || UNKNOWN)}</strong>.</p>
    <ul class="rtc-availability">
      <li data-rtc-availability="company-history" data-rtc-available="${escapeHtml(context.availability.companyHistory)}">${escapeHtml(
        copy.history,
      )}</li>
      <li data-rtc-availability="watchlists" data-rtc-available="${escapeHtml(context.availability.watchlists)}">${escapeHtml(
        copy.watchlists,
      )}</li>
      <li data-rtc-availability="valuation" data-rtc-available="${escapeHtml(context.availability.valuation)}">${escapeHtml(
        copy.valuation,
      )}</li>
    </ul>
    <div class="rtc-actions" role="group" aria-label="Explicit research destinations">${destButtons}</div>
    <p><button type="button" id="rtcReturnOrigin" data-rtc-return ${disabled ? "disabled" : ""}>Return to ${escapeHtml(
      SOURCE_LABELS[context.source] || "origin",
    )}</button></p>
    ${status}
    <p class="rtc-limits">No network request, watchlist add, valuation prefill, or holdings read happens from this control.</p>
  </section>`;
}

function closestAttr(node, attr) {
  let current = node;
  while (current) {
    if (typeof current.getAttribute === "function" && current.getAttribute(attr) != null) return current;
    current = current.parentElement || current.parentNode;
  }
  return null;
}

export function captureResearchTickerContextFocus(root) {
  if (!root || typeof document === "undefined") return null;
  const active = document.activeElement;
  if (!active || (typeof root.contains === "function" && !root.contains(active))) return null;
  return {
    id: active.id || "",
    dest: typeof active.getAttribute === "function" ? active.getAttribute("data-rtc-dest") || "" : "",
    returnOrigin: typeof active.getAttribute === "function" && active.getAttribute("data-rtc-return") != null,
  };
}

export function restoreResearchTickerContextFocus(root, snapshot) {
  if (!root || !snapshot) return false;
  let target = null;
  if (snapshot.id && typeof root.querySelector === "function") target = root.querySelector(`#${snapshot.id}`);
  if (!target && snapshot.dest && typeof root.querySelector === "function") {
    target = root.querySelector(`[data-rtc-dest="${snapshot.dest}"]`);
  }
  if (!target && snapshot.returnOrigin && typeof root.querySelector === "function") {
    target = root.querySelector("[data-rtc-return]");
  }
  if (target && typeof target.focus === "function") {
    target.focus();
    return true;
  }
  return false;
}

function originAuthorizedBinding(root) {
  const section =
    typeof root.querySelector === "function" ? root.querySelector(".research-ticker-context") || root : root;
  if (!section || typeof section.getAttribute !== "function") return false;
  return section.getAttribute("data-rtc-origin-authorized") === "true";
}

export function bindResearchTickerContext(root, handlers = {}) {
  if (!root || typeof root.addEventListener !== "function") return () => {};
  if (typeof root._researchTickerContextUnbind === "function") root._researchTickerContextUnbind();

  const onClick = (event) => {
    if (!originAuthorizedBinding(root)) return;
    const dest = closestAttr(event.target, "data-rtc-dest");
    if (dest && !dest.disabled) {
      handlers.onNavigate?.({
        destination: dest.getAttribute("data-rtc-dest"),
        intent: "explicit_user",
      });
      return;
    }
    const back = closestAttr(event.target, "data-rtc-return");
    if (back && !back.disabled) handlers.onReturn?.({ intent: "explicit_user" });
  };

  const onKeydown = (event) => {
    if (event.key === "Escape") {
      event.preventDefault?.();
      if (!originAuthorizedBinding(root)) return;
      handlers.onReturn?.({ intent: "explicit_user", via: "escape" });
    }
  };

  root.addEventListener("click", onClick);
  root.addEventListener("keydown", onKeydown);
  const unbind = () => {
    root.removeEventListener?.("click", onClick);
    root.removeEventListener?.("keydown", onKeydown);
    if (root._researchTickerContextUnbind === unbind) root._researchTickerContextUnbind = null;
  };
  root._researchTickerContextUnbind = unbind;
  return unbind;
}

function makeToken(state) {
  return {
    generation: state.generation,
    ticker: state.ticker,
    asOf: state.as_of,
    source: state.source,
    destination: state.destination || "",
  };
}

export function createResearchTickerContextSession(options = {}) {
  let state = emptyResearchTickerContext();
  let preserved = snapshotPreservedResearchState(options.preserved || {});
  const readPreserved = typeof options.readPreserved === "function" ? options.readPreserved : () => options.preserved || {};

  const classifyCurrent = () =>
    classifyResearchTickerContext({
      ticker: state.ticker,
      asOf: state.as_of,
      source: state.source,
      destination: state.destination,
      generation: state.generation,
      intent: state.intent,
      originFocus: state.originFocus,
      originAuthorized: state.originAuthorized === true,
      destinationStatus: state.destinationStatus,
      destinationReason: state.destinationReason,
      acceptedPayloadTicker: state.acceptedPayloadTicker,
    });

  const rejectBegin = (nextGen, reason, context = emptyResearchTickerContext()) => {
    state = {
      ...emptyResearchTickerContext(),
      ...context,
      generation: nextGen,
      originAuthorized: false,
      destination: "",
      destinationStatus: "unavailable",
      destinationReason: reason,
      acceptedPayloadTicker: "",
    };
    return { ok: false, reason, token: makeToken(state), context: clone(state) };
  };

  const bump = () => {
    state = { ...state, generation: (state.generation || 0) + 1, acceptedPayloadTicker: "" };
  };

  return {
    getState: () => clone(state),
    getPreserved: () => clone(preserved),
    beginFromScreener(ui, { originFocus = "", envelope = null } = {}) {
      const ticker = extractScreenerSelectedTicker(ui);
      return this.beginIntent({
        ticker,
        asOf: unwrapPayload(envelope)?.as_of,
        source: "screener",
        originFocus,
        envelope,
      });
    },
    beginFromWatchlist(watchlistState, { originFocus = "", envelope = null } = {}) {
      const ticker = extractWatchlistSelectedTicker(watchlistState);
      if (!watchlistContainsMember(watchlistState, ticker)) {
        return this.beginIntent({
          ticker: "",
          asOf: unwrapPayload(envelope)?.as_of,
          source: "watchlists",
          originFocus,
          envelope,
          watchlistState,
        });
      }
      return this.beginIntent({
        ticker,
        asOf: unwrapPayload(envelope)?.as_of,
        source: "watchlists",
        originFocus,
        envelope,
        watchlistState,
      });
    },
    beginIntent({ ticker, asOf, source, destination = "", originFocus = "", envelope = null, watchlistState = null } = {}) {
      const nextGen = (state.generation || 0) + 1;
      if (!envelope) {
        return rejectBegin(nextGen, "authorized_envelope_required");
      }
      if (payloadContainsHoldings(envelope) || payloadContainsHoldings(watchlistState)) {
        return rejectBegin(nextGen, "holdings_forbidden");
      }
      const classified = classifyResearchTickerIdentity({
        ticker,
        asOf,
        source,
        destination,
        generation: nextGen,
        intent: "explicit_user",
        originFocus,
      });
      if (!classified.ok) {
        preserved = snapshotPreservedResearchState(readPreserved());
        return rejectBegin(nextGen, classified.reason, classified.context);
      }
      if (source === "screener") {
        const gate = classifyAuthorizedScreenerEnvelope(envelope);
        if (!gate.ok) {
          return rejectBegin(nextGen, gate.reason, classified.context);
        }
        if (!screenerEnvelopeContainsTicker(gate.data, classified.context.ticker)) {
          return rejectBegin(nextGen, "selected_ticker_absent_from_envelope", classified.context);
        }
      } else if (source === "watchlists") {
        if (!watchlistContainsMember(watchlistState, classified.context.ticker)) {
          return rejectBegin(nextGen, "selected_member_absent", classified.context);
        }
        const gate = classifyAuthorizedWatchlistEnvelope(envelope, classified.context.ticker);
        if (!gate.ok) {
          return rejectBegin(nextGen, gate.reason, classified.context);
        }
      } else {
        return rejectBegin(nextGen, "unsupported_origin", classified.context);
      }
      state = {
        ...classified.context,
        generation: nextGen,
        originAuthorized: true,
        destination: "",
        destinationStatus: "",
        destinationReason: "",
        acceptedPayloadTicker: "",
      };
      preserved = snapshotPreservedResearchState(readPreserved());
      return {
        ok: true,
        reason: "",
        token: makeToken(state),
        context: clone(state),
      };
    },
    isCurrent(token) {
      return Boolean(
        token &&
          token.generation === state.generation &&
          token.ticker === state.ticker &&
          token.asOf === state.as_of &&
          token.source === state.source &&
          String(token.destination || "") === String(state.destination || ""),
      );
    },
    navigate(destination, token) {
      if (token && !this.isCurrent(token)) {
        return { ok: false, reason: "stale_generation", context: clone(state), sideEffects: navigationSideEffects() };
      }
      if (!RESEARCH_TICKER_CONTEXT_DESTINATIONS.includes(destination)) {
        return { ok: false, reason: "unknown_destination", context: clone(state), sideEffects: navigationSideEffects() };
      }
      const classified = classifyCurrent();
      if (state.originAuthorized !== true || !classified.ok) {
        return {
          ok: false,
          reason: classified.reason || "origin_unauthorized",
          token: makeToken(state),
          context: clone(state),
          sideEffects: navigationSideEffects(),
        };
      }
      const currentPreserved = readPreserved();
      if (!preservedResearchStateUnchanged(preserved, currentPreserved)) {
        bump();
        state = {
          ...state,
          destination,
          destinationStatus: "unavailable",
          destinationReason: "preserved_state_changed",
        };
        return {
          ok: false,
          reason: "preserved_state_changed",
          token: makeToken(state),
          context: clone(state),
          sideEffects: navigationSideEffects(),
        };
      }
      bump();
      let destinationStatus = "ready";
      let destinationReason = `${DESTINATION_LABELS[destination]} carries exact ticker ${state.ticker} and cutoff ${state.as_of}.`;
      if (destination === "company-history" && state.availability.companyHistory !== "available") {
        destinationStatus = "unavailable";
        destinationReason = `${state.ticker} Company History is unavailable. Reviewed coverage is AAPL, NVDA, and CVX. AAPL is not substituted.`;
      } else if (destination === "watchlists") {
        destinationReason = `Watchlists opened for ${state.ticker} at ${state.as_of}. ${state.ticker} was not added.`;
      } else if (destination === "valuation") {
        destinationReason = `Valuation opened for ${state.ticker} at ${state.as_of}. Workbook fields were not prefilled or applied.`;
      }
      state = {
        ...state,
        destination,
        intent: "explicit_user",
        destinationStatus,
        destinationReason,
        acceptedPayloadTicker: "",
      };
      return {
        ok: destinationStatus === "ready",
        reason: destinationStatus === "ready" ? "" : "ticker_not_reviewed",
        token: makeToken(state),
        context: clone(state),
        sideEffects: navigationSideEffects(),
        companyHistoryPath:
          destination === "company-history" ? researchTickerContextCompanyHistoryPath(state.ticker, state.as_of) : "",
      };
    },
    acceptDestinationPayload(token, payload, options = {}) {
      if (!this.isCurrent(token)) {
        return { ok: false, reason: "stale_generation", context: clone(state) };
      }
      if (state.originAuthorized !== true) {
        return { ok: false, reason: "origin_unauthorized", context: clone(state) };
      }
      if (!state.destination) {
        return { ok: false, reason: "no_active_destination", context: clone(state) };
      }
      if (options.expectedTicker != null && normalizeResearchTicker(options.expectedTicker) !== state.ticker) {
        state = {
          ...state,
          destinationStatus: "unavailable",
          destinationReason: "expected_identity_override",
          acceptedPayloadTicker: "",
        };
        return { ok: false, reason: "expected_identity_override", context: clone(state) };
      }
      if (options.expectedAsOf != null && exactResearchCutoff(options.expectedAsOf) !== state.as_of) {
        state = {
          ...state,
          destinationStatus: "unavailable",
          destinationReason: "expected_identity_override",
          acceptedPayloadTicker: "",
        };
        return { ok: false, reason: "expected_identity_override", context: clone(state) };
      }
      if (state.destination === "company-history" && state.availability.companyHistory !== "available") {
        state = {
          ...state,
          destinationStatus: "unavailable",
          destinationReason: "ticker_not_reviewed",
          acceptedPayloadTicker: "",
        };
        return { ok: false, reason: "ticker_not_reviewed", context: clone(state) };
      }
      const classified = classifyDestinationPayload(state.destination, payload, {
        ticker: state.ticker,
        asOf: state.as_of,
      });
      if (!classified.ok) {
        state = {
          ...state,
          destinationStatus: "unavailable",
          destinationReason: classified.reason,
          acceptedPayloadTicker: "",
        };
        return { ok: false, reason: classified.reason, context: clone(state) };
      }
      const acceptedTicker =
        state.destination === "watchlists" ? state.ticker : normalizeResearchTicker(classified.data.ticker) || state.ticker;
      state = { ...state, destinationStatus: "ready", destinationReason: "", acceptedPayloadTicker: acceptedTicker };
      return { ok: true, reason: "", context: clone(state) };
    },
    returnToOrigin() {
      const originFocus = state.originFocus;
      const source = state.source;
      const ticker = state.ticker;
      bump();
      state = {
        ...state,
        originAuthorized: state.originAuthorized === true,
        destination: "",
        destinationStatus: "",
        destinationReason: "",
        acceptedPayloadTicker: "",
      };
      return { source, ticker, originFocus, token: makeToken(state), context: clone(state) };
    },
    handlers() {
      return {
        onNavigate: ({ destination }) => this.navigate(destination, makeToken(state)),
        onReturn: () => this.returnToOrigin(),
      };
    },
  };
}
