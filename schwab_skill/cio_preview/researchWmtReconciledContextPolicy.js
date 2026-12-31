/**
 * Isolated WMT-only reconciled history lane policy.
 * Pure client-side. No fetch, no watchlist mutation, no valuation
 * prefill/apply, no ticker substitution, no fallback to other names.
 *
 * Original candidate policy and renderer stay unchanged. This module adds
 * one explicit reconciled WMT action after a verified Screener or Watchlist
 * WMT start at cutoff 2026-12-29. The old WMT candidate path stays intact.
 *
 * The genuine report116 classifier is bound once. Callers cannot override it.
 */

import {
  RESEARCH_TICKER_CONTEXT_CANDIDATE_HISTORY_PATH,
  RESEARCH_TICKER_CONTEXT_CANDIDATE_POLICY_FIXED_AS_OF,
  createResearchTickerContextCandidatePolicySession,
  researchTickerContextCandidatePolicyCompanyHistoryPath,
} from "/static/modules/researchTickerContextCandidatePolicy.js";
import { classifyCandidateCompanyHistoryPayload } from "/static/modules/researchCandidateCompanyHistory.js";
import {
  exactResearchCutoff,
  navigationSideEffects,
  normalizeResearchTicker,
} from "/static/modules/researchTickerContext.js";
import {
  WMT_RECONCILED_MAPPING_CAPTION,
  WMT_RECONCILED_SOURCE_PROFILE,
  classifyWmtReconciledHistoryPayload,
} from "/static/modules/researchWmtReconciledHistory.js";

export const WMT_RECONCILED_CONTEXT_SCHEMA_ID = "cio_wmt_reconciled_context_policy_v1";
export const WMT_RECONCILED_CONTEXT_FIXED_AS_OF = RESEARCH_TICKER_CONTEXT_CANDIDATE_POLICY_FIXED_AS_OF;
export const WMT_RECONCILED_CONTEXT_TICKER = "WMT";
export const WMT_RECONCILED_CONTEXT_ACTION = "reconciled-wmt-history";
export const WMT_RECONCILED_CONTEXT_PATH = "/api/research-desk/reconciled-wmt-operating-history";
export const WMT_RECONCILED_CONTEXT_CANDIDATE_PATH = RESEARCH_TICKER_CONTEXT_CANDIDATE_HISTORY_PATH;
export const WMT_RECONCILED_CONTEXT_INTEGRATION = Object.freeze({
  mounted: false,
  autoFetch: false,
  autoAdd: false,
  autoPrefill: false,
  autoApply: false,
  fallbackTicker: "",
  explicitLoadOnly: true,
  allowlist: Object.freeze(["WMT"]),
  candidatePathUnchanged: true,
  originalThreeNamePathUnchanged: true,
  otherSevenCandidatesUnchanged: true,
  genuineRendererBoundOnce: true,
  arbitraryOverride: false,
});

const BOUND_RECONCILED_CLASSIFIER = classifyWmtReconciledHistoryPayload;

function clone(value) {
  return JSON.parse(JSON.stringify(value));
}

function unwrapPayload(payload) {
  if (
    payload &&
    typeof payload === "object" &&
    payload.data &&
    (payload.ok === true || payload.ok === false || payload.error === null)
  ) {
    return payload.data;
  }
  return payload;
}

export function genuineWmtReconciledClassifier() {
  return BOUND_RECONCILED_CLASSIFIER;
}

export function wmtReconciledContextPath(ticker, asOf) {
  const symbol = normalizeResearchTicker(ticker);
  if (symbol !== WMT_RECONCILED_CONTEXT_TICKER) return "";
  if (exactResearchCutoff(asOf) !== WMT_RECONCILED_CONTEXT_FIXED_AS_OF) return "";
  return `${WMT_RECONCILED_CONTEXT_PATH}?ticker=WMT&as_of=${WMT_RECONCILED_CONTEXT_FIXED_AS_OF}`;
}

export function wmtCandidateHistoryPathUnchanged(ticker, asOf) {
  return researchTickerContextCandidatePolicyCompanyHistoryPath(ticker, asOf);
}

export function isWmtReconciledContextTicker(ticker) {
  return normalizeResearchTicker(ticker) === WMT_RECONCILED_CONTEXT_TICKER;
}

function candidateUnknownRevenue(candidatePayload) {
  const data = unwrapPayload(candidatePayload);
  const latest = Array.isArray(data?.quarters) ? data.quarters[0] : null;
  const revenue = latest?.revenue;
  if (!revenue || typeof revenue !== "object") {
    return { unknown: true, status: "unavailable", raw: null, reason: "candidate_revenue_unavailable" };
  }
  const unknown = revenue.status !== "measured" || revenue.raw == null;
  return {
    unknown,
    status: revenue.status || "unavailable",
    raw: unknown ? null : revenue.raw,
    reason: revenue.reason || (unknown ? "candidate_revenue_unknown" : ""),
    end: latest.end || "",
  };
}

export function compareWmtCandidateUnknownVsReconciled(candidatePayload, reconciledPayload) {
  const candidate = unwrapPayload(candidatePayload);
  const reconciled = unwrapPayload(reconciledPayload);
  const candidateGate = classifyCandidateCompanyHistoryPayload(candidate, { expectedTicker: "WMT" });
  const reconciledGate = BOUND_RECONCILED_CLASSIFIER(reconciled, { expectedTicker: "WMT" });
  if (!candidateGate.ok) {
    return { ok: false, reason: candidateGate.reason || "candidate_wmt_unverified" };
  }
  if (!reconciledGate.ok) {
    return { ok: false, reason: reconciledGate.reason || "reconciled_wmt_unverified" };
  }
  const unknown = candidateUnknownRevenue(candidate);
  if (!unknown.unknown) {
    return { ok: false, reason: "candidate_wmt_revenue_not_unknown" };
  }
  const latest = reconciled.quarters[0];
  if (latest?.revenue?.raw !== 188835000000) {
    return { ok: false, reason: "reconciled_total_revenues_mismatch" };
  }
  if (reconciled.mapping_caption !== WMT_RECONCILED_MAPPING_CAPTION || reconciled.net_sales_equivalent !== false) {
    return { ok: false, reason: "total_revenues_mapping_required" };
  }
  return {
    ok: true,
    reason: "",
    ticker: "WMT",
    as_of: WMT_RECONCILED_CONTEXT_FIXED_AS_OF,
    candidate: {
      source_profile: candidate.source_profile,
      revenue_status: unknown.status,
      revenue_raw: null,
      revenue_reason: unknown.reason,
      display: "Unknown",
    },
    reconciled: {
      source_profile: reconciled.source_profile,
      mapping_caption: reconciled.mapping_caption,
      mapping_tag: reconciled.mapping_tag,
      net_sales_equivalent: false,
      revenue_raw: 188835000000,
      revenue_display: "188,835m",
    },
  };
}

export function classifyWmtReconciledContextPayload(payload, expected = {}) {
  const data = unwrapPayload(payload);
  const ticker = normalizeResearchTicker(expected.ticker);
  if (ticker !== WMT_RECONCILED_CONTEXT_TICKER) {
    return { ok: false, reason: "wmt_only" };
  }
  if (exactResearchCutoff(expected.asOf) !== WMT_RECONCILED_CONTEXT_FIXED_AS_OF) {
    return { ok: false, reason: "fixed_cutoff_required" };
  }
  const classified = BOUND_RECONCILED_CLASSIFIER(data, { expectedTicker: "WMT" });
  if (!classified.ok) return { ok: false, reason: classified.reason || "reconciled_wmt_unverified" };
  if (data.source_profile !== WMT_RECONCILED_SOURCE_PROFILE) {
    return { ok: false, reason: "wmt_reconciled_source_profile_required" };
  }
  if (normalizeResearchTicker(data.ticker) !== "WMT") return { ok: false, reason: "wmt_only" };
  return { ok: true, reason: "", data };
}

function emptyReconciledLane() {
  return {
    schema_id: WMT_RECONCILED_CONTEXT_SCHEMA_ID,
    lane: "",
    status: "",
    reason: "",
    accepted: false,
    explicitLoadRequired: false,
    path: "",
    generation: 0,
  };
}

export function createWmtReconciledContextSession(options = {}) {
  if (
    options.validateReconciledRenderer != null ||
    options.classifyReconciled != null ||
    options.reconciledClassifier != null
  ) {
    throw new Error("arbitrary_reconciled_classifier_override_forbidden");
  }
  const inner = createResearchTickerContextCandidatePolicySession({
    preserved: options.preserved,
    readPreserved: options.readPreserved,
    validateCandidateRenderer:
      typeof options.validateCandidateRenderer === "function"
        ? options.validateCandidateRenderer
        : (payload, expected) => classifyCandidateCompanyHistoryPayload(payload, { expectedTicker: expected.ticker }),
  });
  let lane = emptyReconciledLane();

  const snapshot = () => ({
    ...inner.getState(),
    reconciled: clone(lane),
  });

  const currentToken = () => {
    const state = inner.getState();
    return {
      generation: state.generation,
      ticker: state.ticker,
      asOf: state.as_of,
      source: state.source,
      destination: state.destination || "",
      lane: lane.lane || "",
      laneGeneration: lane.generation || 0,
    };
  };

  const innerToken = (token) => ({
    generation: token?.generation,
    ticker: token?.ticker,
    asOf: token?.asOf,
    source: token?.source,
    destination: token?.destination || "",
  });

  const isCurrent = (token) => {
    const state = inner.getState();
    return Boolean(
      token &&
        inner.isCurrent(innerToken(token)) &&
        String(token.lane || "") === String(lane.lane || "") &&
        Number(token.laneGeneration || 0) === Number(lane.generation || 0) &&
        token.ticker === state.ticker,
    );
  };

  const clearLane = () => {
    lane = { ...emptyReconciledLane(), generation: (lane.generation || 0) + 1 };
  };

  const rejectLane = (reason) => {
    lane = {
      ...emptyReconciledLane(),
      generation: (lane.generation || 0) + 1,
      status: "unavailable",
      reason,
    };
    return { ok: false, reason, token: currentToken(), context: snapshot(), sideEffects: navigationSideEffects() };
  };

  return {
    getState: snapshot,
    getPreserved: () => inner.getPreserved(),
    beginFromScreener(ui, beginOptions = {}) {
      clearLane();
      const started = inner.beginFromScreener(ui, beginOptions);
      return { ...started, token: currentToken(), context: snapshot() };
    },
    beginFromWatchlist(watchlistState, beginOptions = {}) {
      clearLane();
      const started = inner.beginFromWatchlist(watchlistState, beginOptions);
      return { ...started, token: currentToken(), context: snapshot() };
    },
    beginIntent(intent = {}) {
      clearLane();
      const started = inner.beginIntent(intent);
      return { ...started, token: currentToken(), context: snapshot() };
    },
    isCurrent,
    navigate(destination, token) {
      clearLane();
      const moved = inner.navigate(destination, innerToken(token || currentToken()));
      return { ...moved, token: currentToken(), context: snapshot() };
    },
    acceptDestinationPayload(token, payload, acceptOptions = {}) {
      const accepted = inner.acceptDestinationPayload(innerToken(token), payload, acceptOptions);
      return { ...accepted, context: snapshot() };
    },
    openReconciledWmt(token) {
      const active = token || currentToken();
      if (!isCurrent(active)) {
        return { ok: false, reason: "stale_generation", context: snapshot(), sideEffects: navigationSideEffects() };
      }
      const state = inner.getState();
      if (state.originAuthorized !== true) {
        return rejectLane("origin_unauthorized");
      }
      if (normalizeResearchTicker(state.ticker) !== "WMT") {
        return rejectLane("wmt_only");
      }
      if (exactResearchCutoff(state.as_of) !== WMT_RECONCILED_CONTEXT_FIXED_AS_OF) {
        return rejectLane("fixed_cutoff_required");
      }
      lane = {
        schema_id: WMT_RECONCILED_CONTEXT_SCHEMA_ID,
        lane: WMT_RECONCILED_CONTEXT_ACTION,
        status: "ready",
        reason:
          "Reconciled WMT Total revenues carry exact ticker WMT and cutoff 2026-12-29. History loads only after explicit Load.",
        accepted: false,
        explicitLoadRequired: true,
        path: wmtReconciledContextPath("WMT", state.as_of),
        generation: (lane.generation || 0) + 1,
      };
      return {
        ok: true,
        reason: "",
        token: currentToken(),
        context: snapshot(),
        sideEffects: navigationSideEffects(),
        reconciledPath: lane.path,
        candidatePath: wmtCandidateHistoryPathUnchanged("WMT", WMT_RECONCILED_CONTEXT_FIXED_AS_OF),
        explicitLoadRequired: true,
        companyHistoryLane: "reconciled-wmt",
      };
    },
    acceptReconciledPayload(token, payload, acceptOptions = {}) {
      if (!isCurrent(token)) {
        return { ok: false, reason: "stale_generation", context: snapshot() };
      }
      const state = inner.getState();
      if (state.originAuthorized !== true) {
        return { ok: false, reason: "origin_unauthorized", context: snapshot() };
      }
      if (lane.lane !== WMT_RECONCILED_CONTEXT_ACTION) {
        return { ok: false, reason: "no_active_reconciled_lane", context: snapshot() };
      }
      if (normalizeResearchTicker(state.ticker) !== "WMT") {
        lane = { ...lane, status: "unavailable", reason: "wmt_only", accepted: false };
        return { ok: false, reason: "wmt_only", context: snapshot() };
      }
      if (
        acceptOptions.expectedTicker != null ||
        acceptOptions.expectedAsOf != null ||
        acceptOptions.classifyReconciled != null ||
        acceptOptions.validateReconciledRenderer != null
      ) {
        lane = { ...lane, status: "unavailable", reason: "expected_identity_override", accepted: false };
        return { ok: false, reason: "expected_identity_override", context: snapshot() };
      }
      const classified = classifyWmtReconciledContextPayload(payload, {
        ticker: state.ticker,
        asOf: state.as_of,
      });
      if (!classified.ok) {
        lane = { ...lane, status: "unavailable", reason: classified.reason, accepted: false };
        return { ok: false, reason: classified.reason, context: snapshot() };
      }
      lane = {
        ...lane,
        status: "ready",
        reason: "Reconciled WMT Total revenues accepted after explicit Load. Candidate WMT revenue stays Unknown.",
        accepted: true,
      };
      return { ok: true, reason: "", context: snapshot() };
    },
    cancelStaleLoad(token) {
      if (isCurrent(token)) return { ok: true, cancelled: false, context: snapshot() };
      return { ok: false, cancelled: true, reason: "stale_generation", context: snapshot() };
    },
    returnToOrigin() {
      clearLane();
      const returned = inner.returnToOrigin();
      return { ...returned, token: currentToken(), context: snapshot() };
    },
    handlers() {
      return {
        onNavigate: ({ destination }) => this.navigate(destination, currentToken()),
        onOpenReconciled: () => this.openReconciledWmt(currentToken()),
        onReturn: () => this.returnToOrigin(),
      };
    },
  };
}

export function wmtReconciledContextHtml(rawState = {}) {
  const ticker = normalizeResearchTicker(rawState.ticker);
  const authorized = rawState.originAuthorized === true;
  const cutoff = exactResearchCutoff(rawState.as_of || rawState.asOf);
  const wmtReady = authorized && ticker === "WMT" && cutoff === WMT_RECONCILED_CONTEXT_FIXED_AS_OF;
  const lane = rawState.reconciled || emptyReconciledLane();
  return `<section class="wmt-reconciled-context" data-rwmt-schema="${WMT_RECONCILED_CONTEXT_SCHEMA_ID}" data-rwmt-ticker="${ticker}" data-rwmt-origin-authorized="${
    authorized ? "true" : "false"
  }" data-rwmt-lane="${lane.lane || ""}" data-rwmt-explicit-load="${lane.explicitLoadRequired === true ? "true" : "false"}">
    <p class="rwmt-kicker">Reconciled WMT lane</p>
    <h2>WMT Total revenues stay a separate verified history.</h2>
    <p>Historical candidate WMT revenue stays Unknown. Issuer Total revenues load only after an explicit reconciled Load. Other tickers are not shown here.</p>
    <p><button type="button" id="rwmtOpenReconciled" data-rwmt-open ${wmtReady ? "" : "disabled"}>Open reconciled WMT history for ${
      ticker === "WMT" ? "WMT" : "no WMT ticker"
    }</button></p>
    <p><button type="button" id="rwmtLoadReconciled" data-rwmt-load ${
      lane.lane === WMT_RECONCILED_CONTEXT_ACTION && lane.explicitLoadRequired === true ? "" : "disabled"
    }>Load reconciled WMT Total revenues</button></p>
    <p><button type="button" id="rwmtReturnOrigin" data-rwmt-return ${authorized ? "" : "disabled"}>Return to origin</button></p>
    <p class="rwmt-status" role="status">${
      lane.reason || "Reconciled WMT history is idle. Navigation does not request it."
    }</p>
  </section>`;
}
