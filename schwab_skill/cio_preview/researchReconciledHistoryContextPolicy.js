/**
 * Isolated unified reconciled company-history context policy, review fix.
 * Pure client-side. No fetch, no watchlist mutation, no valuation
 * prefill/apply, no ticker substitution, no fallback to other names.
 *
 * One provider registry, not scattered tabs:
 *   CAT/AVGO -> consolidated net-income lane
 *   WMT      -> separate approved Total revenues lane
 *   other original/candidate names stay on their existing paths
 *
 * Genuine report127 and report116 validators are bound once.
 * Callers cannot override them.
 *
 * Documented payload shapes:
 *   1. Signed plain envelope with ticker/quarters (report124 / candidate / WMT)
 *   2. API wrapper { ok: true, data: <non-null object> }
 * Wrapper ok=false is rejected even when nested data is valid.
 */

import { escapeHtml } from "/static/modules/format.js";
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
  preservedResearchStateUnchanged,
} from "/static/modules/researchTickerContext.js";
import {
  CAT_AVGO_NI_SOURCE_PROFILE,
  classifyCatAvgoNetIncomeHistoryPayload,
} from "/static/modules/researchCatAvgoNetIncomeHistory.js";
import {
  WMT_RECONCILED_SOURCE_PROFILE,
  classifyWmtReconciledHistoryPayload,
} from "/static/modules/researchWmtReconciledHistory.js";

export const RECONCILED_HISTORY_CONTEXT_SCHEMA_ID = "cio_reconciled_history_context_policy_v2";
export const RECONCILED_HISTORY_CONTEXT_FIXED_AS_OF = RESEARCH_TICKER_CONTEXT_CANDIDATE_POLICY_FIXED_AS_OF;
export const RECONCILED_NET_INCOME_PATH = "/api/research-desk/reconciled-net-income-operating-history";
export const RECONCILED_WMT_PATH = "/api/research-desk/reconciled-wmt-operating-history";
export const RECONCILED_HISTORY_CANDIDATE_PATH = RESEARCH_TICKER_CONTEXT_CANDIDATE_HISTORY_PATH;
export const RECONCILED_NET_INCOME_TICKERS = Object.freeze(["CAT", "AVGO"]);
export const RECONCILED_HISTORY_UNCHANGED_TICKERS = Object.freeze([
  "AAPL",
  "NVDA",
  "CVX",
  "MSFT",
  "AMZN",
  "AMD",
  "META",
  "GOOGL",
]);

export const RECONCILED_HISTORY_PROVIDER_REGISTRY = Object.freeze({
  CAT: Object.freeze({
    ticker: "CAT",
    provider: "cat_avgo_net_income",
    lane: "reconciled-net-income",
    path: RECONCILED_NET_INCOME_PATH,
    metric: "consolidated_net_income",
    source_profile: CAT_AVGO_NI_SOURCE_PROFILE,
  }),
  AVGO: Object.freeze({
    ticker: "AVGO",
    provider: "cat_avgo_net_income",
    lane: "reconciled-net-income",
    path: RECONCILED_NET_INCOME_PATH,
    metric: "consolidated_net_income",
    source_profile: CAT_AVGO_NI_SOURCE_PROFILE,
  }),
  WMT: Object.freeze({
    ticker: "WMT",
    provider: "wmt_total_revenues",
    lane: "reconciled-wmt-total-revenues",
    path: RECONCILED_WMT_PATH,
    metric: "total_revenues",
    source_profile: WMT_RECONCILED_SOURCE_PROFILE,
  }),
});

export const RECONCILED_HISTORY_CONTEXT_INTEGRATION = Object.freeze({
  mounted: false,
  autoFetch: false,
  autoAdd: false,
  autoPrefill: false,
  autoApply: false,
  fallbackTicker: "",
  explicitLoadOnly: true,
  netIncomeAllowlist: RECONCILED_NET_INCOME_TICKERS,
  wmtProviderSeparate: true,
  otherEightUnchanged: true,
  candidatePathUnchanged: true,
  originalThreeNamePathUnchanged: true,
  genuineRendererBoundOnce: true,
  arbitraryOverride: false,
  report127Approved: true,
  strictWrapperUnwrap: true,
});

const BOUND_NET_INCOME_CLASSIFIER = classifyCatAvgoNetIncomeHistoryPayload;
const BOUND_WMT_CLASSIFIER = classifyWmtReconciledHistoryPayload;

function clone(value) {
  return JSON.parse(JSON.stringify(value));
}

function isPlainObject(value) {
  return Boolean(value) && typeof value === "object" && !Array.isArray(value);
}

export function unwrapReconciledHistoryPayload(payload) {
  if (!isPlainObject(payload)) {
    return { ok: false, reason: "payload_unavailable", data: null, wrapped: false };
  }
  const hasData = Object.prototype.hasOwnProperty.call(payload, "data");
  const hasOk = Object.prototype.hasOwnProperty.call(payload, "ok");
  const hasError = Object.prototype.hasOwnProperty.call(payload, "error");
  const looksLikeWrapper = hasData && (hasOk || hasError);
  if (looksLikeWrapper) {
    if (payload.ok !== true) {
      return { ok: false, reason: "wrapper_not_ok", data: null, wrapped: true };
    }
    if (!isPlainObject(payload.data)) {
      return { ok: false, reason: "wrapper_data_required", data: null, wrapped: true };
    }
    return { ok: true, reason: "", data: payload.data, wrapped: true };
  }
  return { ok: true, reason: "", data: payload, wrapped: false };
}

export function genuineNetIncomeClassifier() {
  return BOUND_NET_INCOME_CLASSIFIER;
}

export function genuineWmtReconciledClassifier() {
  return BOUND_WMT_CLASSIFIER;
}

export function lookupReconciledHistoryProvider(ticker) {
  const symbol = normalizeResearchTicker(ticker);
  return RECONCILED_HISTORY_PROVIDER_REGISTRY[symbol] || null;
}

export function reconciledHistoryPath(ticker, asOf) {
  const provider = lookupReconciledHistoryProvider(ticker);
  if (!provider) return "";
  if (exactResearchCutoff(asOf) !== RECONCILED_HISTORY_CONTEXT_FIXED_AS_OF) return "";
  return `${provider.path}?ticker=${provider.ticker}&as_of=${RECONCILED_HISTORY_CONTEXT_FIXED_AS_OF}`;
}

export function candidateHistoryPathUnchanged(ticker, asOf) {
  return researchTickerContextCandidatePolicyCompanyHistoryPath(ticker, asOf);
}

export function isReconciledNetIncomeTicker(ticker) {
  return RECONCILED_NET_INCOME_TICKERS.includes(normalizeResearchTicker(ticker));
}

function candidateUnknownNetIncome(candidatePayload) {
  const unwrapped = unwrapReconciledHistoryPayload(candidatePayload);
  const data = unwrapped.ok ? unwrapped.data : null;
  const latest = Array.isArray(data?.quarters) ? data.quarters[0] : null;
  const field = latest?.net_income;
  if (!field || typeof field !== "object") {
    return { unknown: true, status: "unavailable", raw: null, reason: "candidate_net_income_unavailable" };
  }
  const unknown = field.status !== "measured" || field.raw == null;
  return {
    unknown,
    status: field.status || "unavailable",
    raw: unknown ? null : field.raw,
    reason: field.reason || (unknown ? "candidate_net_income_unknown" : ""),
    end: latest.end || "",
  };
}

function millionsDisplay(raw) {
  if (typeof raw !== "number" || !Number.isFinite(raw)) return "Unknown";
  const millions = raw / 1e6;
  const sign = millions < 0 ? "-" : "";
  return `${sign}${Math.abs(millions).toLocaleString("en-US")}m`;
}

export function compareCatAvgoCandidateUnknownVsConsolidated(candidatePayload, reconciledPayload, ticker) {
  const symbol = normalizeResearchTicker(ticker);
  if (!isReconciledNetIncomeTicker(symbol)) {
    return { ok: false, reason: "net_income_lane_only" };
  }
  const candidateUnwrapped = unwrapReconciledHistoryPayload(candidatePayload);
  const reconciledUnwrapped = unwrapReconciledHistoryPayload(reconciledPayload);
  if (!candidateUnwrapped.ok) {
    return { ok: false, reason: candidateUnwrapped.reason || "candidate_unverified" };
  }
  if (!reconciledUnwrapped.ok) {
    return { ok: false, reason: reconciledUnwrapped.reason || "reconciled_net_income_unverified" };
  }
  const candidate = candidateUnwrapped.data;
  const reconciled = reconciledUnwrapped.data;
  const candidateGate = classifyCandidateCompanyHistoryPayload(candidate, { expectedTicker: symbol });
  const reconciledGate = BOUND_NET_INCOME_CLASSIFIER(reconciled, { expectedTicker: symbol });
  if (!candidateGate.ok) {
    return { ok: false, reason: candidateGate.reason || "candidate_unverified" };
  }
  if (!reconciledGate.ok) {
    return { ok: false, reason: reconciledGate.reason || "reconciled_net_income_unverified" };
  }
  if (normalizeResearchTicker(candidate.ticker) !== symbol || normalizeResearchTicker(reconciled.ticker) !== symbol) {
    return { ok: false, reason: "response_identity_mismatch" };
  }
  const unknown = candidateUnknownNetIncome(candidate);
  if (!unknown.unknown) {
    return { ok: false, reason: "candidate_net_income_not_unknown" };
  }
  const latest = reconciled.quarters[0];
  const expectedLatest = symbol === "CAT" ? 3286000000 : 15719000000;
  if (latest?.net_income?.raw !== expectedLatest) {
    return { ok: false, reason: "reconciled_consolidated_net_income_mismatch" };
  }
  if (symbol === "CAT") {
    const q4_2023 = reconciled.quarters.find((row) => row.end === "2023-12-31");
    if (!q4_2023 || q4_2023.net_income?.raw != null || q4_2023.net_income?.status === "measured") {
      return { ok: false, reason: "cat_2023_q4_must_remain_unknown" };
    }
  }
  if (symbol === "AVGO") {
    const loss = reconciled.quarters.find((row) => row.end === "2024-08-04");
    if (!loss || loss.net_income?.raw !== -1875000000) {
      return { ok: false, reason: "avgo_signed_consolidated_loss_required" };
    }
  }
  return {
    ok: true,
    reason: "",
    ticker: symbol,
    as_of: RECONCILED_HISTORY_CONTEXT_FIXED_AS_OF,
    candidate: {
      source_profile: candidate.source_profile,
      net_income_status: unknown.status,
      net_income_raw: null,
      net_income_reason: unknown.reason,
      display: "Unknown",
    },
    reconciled: {
      source_profile: reconciled.source_profile,
      mapping_caption: reconciled.mapping_caption,
      net_income_raw: expectedLatest,
      net_income_display: millionsDisplay(expectedLatest),
      cat_2023_q4: symbol === "CAT" ? "Unknown" : "",
      avgo_signed_loss_display: symbol === "AVGO" ? "-1,875m" : "",
    },
  };
}

export function classifyReconciledHistoryContextPayload(payload, expected = {}) {
  const unwrapped = unwrapReconciledHistoryPayload(payload);
  if (!unwrapped.ok) return { ok: false, reason: unwrapped.reason || "payload_unavailable" };
  const data = unwrapped.data;
  const ticker = normalizeResearchTicker(expected.ticker);
  const provider = lookupReconciledHistoryProvider(ticker);
  if (!provider) return { ok: false, reason: "no_reconciled_provider" };
  if (exactResearchCutoff(expected.asOf) !== RECONCILED_HISTORY_CONTEXT_FIXED_AS_OF) {
    return { ok: false, reason: "fixed_cutoff_required" };
  }
  if (provider.provider === "cat_avgo_net_income") {
    const classified = BOUND_NET_INCOME_CLASSIFIER(data, { expectedTicker: ticker });
    if (!classified.ok) return { ok: false, reason: classified.reason || "reconciled_net_income_unverified" };
    if (data.source_profile !== CAT_AVGO_NI_SOURCE_PROFILE) {
      return { ok: false, reason: "net_income_source_profile_required" };
    }
  } else if (provider.provider === "wmt_total_revenues") {
    const classified = BOUND_WMT_CLASSIFIER(data, { expectedTicker: "WMT" });
    if (!classified.ok) return { ok: false, reason: classified.reason || "reconciled_wmt_unverified" };
    if (data.source_profile !== WMT_RECONCILED_SOURCE_PROFILE) {
      return { ok: false, reason: "wmt_reconciled_source_profile_required" };
    }
  } else {
    return { ok: false, reason: "no_reconciled_provider" };
  }
  if (normalizeResearchTicker(data.ticker) !== ticker) return { ok: false, reason: "response_identity_mismatch" };
  return { ok: true, reason: "", data, provider };
}

function emptyReconciledLane() {
  return {
    schema_id: RECONCILED_HISTORY_CONTEXT_SCHEMA_ID,
    lane: "",
    provider: "",
    status: "",
    reason: "",
    accepted: false,
    explicitLoadRequired: false,
    path: "",
    generation: 0,
    payloadTicker: "",
  };
}

export function createReconciledHistoryContextSession(options = {}) {
  if (
    options.validateReconciledRenderer != null ||
    options.classifyReconciled != null ||
    options.reconciledClassifier != null ||
    options.classifyNetIncome != null ||
    options.classifyWmt != null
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
  const readPreserved = typeof options.readPreserved === "function" ? options.readPreserved : () => options.preserved || {};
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

  const preservedOk = () => preservedResearchStateUnchanged(inner.getPreserved(), readPreserved());

  const clearLane = () => {
    lane = { ...emptyReconciledLane(), generation: (lane.generation || 0) + 1 };
  };

  const markUnavailable = (reason) => {
    lane = {
      ...lane,
      status: "unavailable",
      reason: reason || "unavailable",
      accepted: false,
      payloadTicker: "",
    };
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

  const preflightReconciledLoad = (token) => {
    if (!isCurrent(token)) {
      return { ok: false, reason: "stale_generation", context: snapshot() };
    }
    if (!preservedOk()) {
      markUnavailable("preserved_state_changed");
      return { ok: false, reason: "preserved_state_changed", context: snapshot() };
    }
    const state = inner.getState();
    if (state.originAuthorized !== true) {
      markUnavailable("origin_unauthorized");
      return { ok: false, reason: "origin_unauthorized", context: snapshot() };
    }
    if (exactResearchCutoff(state.as_of) !== RECONCILED_HISTORY_CONTEXT_FIXED_AS_OF) {
      markUnavailable("fixed_cutoff_required");
      return { ok: false, reason: "fixed_cutoff_required", context: snapshot() };
    }
    const provider = lookupReconciledHistoryProvider(state.ticker);
    if (!provider || lane.lane !== provider.lane) {
      return { ok: false, reason: "durable_context_required", context: snapshot() };
    }
    return { ok: true, reason: "", provider, context: snapshot() };
  };

  return {
    getState: snapshot,
    getPreserved: () => inner.getPreserved(),
    preflightReconciledLoad,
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
      const active = token || currentToken();
      if (!isCurrent(active)) {
        return {
          ok: false,
          reason: "stale_generation",
          token: currentToken(),
          context: snapshot(),
          sideEffects: navigationSideEffects(),
        };
      }
      const moved = inner.navigate(destination, innerToken(active));
      if (moved.ok === true) {
        clearLane();
      }
      return { ...moved, token: currentToken(), context: snapshot() };
    },
    acceptDestinationPayload(token, payload, acceptOptions = {}) {
      const accepted = inner.acceptDestinationPayload(innerToken(token), payload, acceptOptions);
      return { ...accepted, context: snapshot() };
    },
    openReconciledHistory(token) {
      const active = token || currentToken();
      if (!isCurrent(active)) {
        return { ok: false, reason: "stale_generation", context: snapshot(), sideEffects: navigationSideEffects() };
      }
      if (!preservedOk()) {
        return rejectLane("preserved_state_changed");
      }
      const state = inner.getState();
      if (state.originAuthorized !== true) {
        return rejectLane("origin_unauthorized");
      }
      const provider = lookupReconciledHistoryProvider(state.ticker);
      if (!provider) {
        return rejectLane("no_reconciled_provider");
      }
      if (exactResearchCutoff(state.as_of) !== RECONCILED_HISTORY_CONTEXT_FIXED_AS_OF) {
        return rejectLane("fixed_cutoff_required");
      }
      lane = {
        schema_id: RECONCILED_HISTORY_CONTEXT_SCHEMA_ID,
        lane: provider.lane,
        provider: provider.provider,
        status: "ready",
        reason: `Reconciled ${provider.ticker} history carries exact ticker ${provider.ticker} and cutoff 2026-12-29. History loads only after explicit Load.`,
        accepted: false,
        explicitLoadRequired: true,
        path: reconciledHistoryPath(provider.ticker, state.as_of),
        generation: (lane.generation || 0) + 1,
        payloadTicker: "",
      };
      return {
        ok: true,
        reason: "",
        token: currentToken(),
        context: snapshot(),
        sideEffects: navigationSideEffects(),
        reconciledPath: lane.path,
        candidatePath: candidateHistoryPathUnchanged(provider.ticker, RECONCILED_HISTORY_CONTEXT_FIXED_AS_OF),
        explicitLoadRequired: true,
        provider: provider.provider,
        companyHistoryLane: provider.lane,
      };
    },
    acceptReconciledPayload(token, payload, acceptOptions = {}) {
      const preflight = preflightReconciledLoad(token);
      if (!preflight.ok) return preflight;
      if (
        acceptOptions.expectedTicker != null ||
        acceptOptions.expectedAsOf != null ||
        acceptOptions.classifyReconciled != null ||
        acceptOptions.validateReconciledRenderer != null
      ) {
        markUnavailable("expected_identity_override");
        return { ok: false, reason: "expected_identity_override", context: snapshot() };
      }
      const classified = classifyReconciledHistoryContextPayload(payload, {
        ticker: inner.getState().ticker,
        asOf: inner.getState().as_of,
      });
      if (!classified.ok) {
        markUnavailable(classified.reason || "unavailable");
        return { ok: false, reason: classified.reason || "unavailable", context: snapshot() };
      }
      lane = {
        ...lane,
        status: "ready",
        reason: "Reconciled history accepted after explicit Load. Candidate Unknown stays separate.",
        accepted: true,
        payloadTicker: classified.data.ticker,
      };
      return { ok: true, reason: "", context: snapshot(), data: classified.data };
    },
    markReconciledUnavailable(token, reason) {
      if (!isCurrent(token)) {
        return { ok: false, reason: "stale_generation", context: snapshot() };
      }
      markUnavailable(reason || "unavailable");
      return { ok: false, reason: reason || "unavailable", context: snapshot() };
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
        onOpenReconciled: () => this.openReconciledHistory(currentToken()),
        onReturn: () => this.returnToOrigin(),
      };
    },
  };
}

export function reconciledHistoryContextHtml(rawState = {}) {
  const ticker = normalizeResearchTicker(rawState.ticker);
  const authorized = rawState.originAuthorized === true;
  const cutoff = exactResearchCutoff(rawState.as_of || rawState.asOf);
  const provider = lookupReconciledHistoryProvider(ticker);
  const ready = authorized && Boolean(provider) && cutoff === RECONCILED_HISTORY_CONTEXT_FIXED_AS_OF;
  const lane = rawState.reconciled || emptyReconciledLane();
  const loadLabel =
    provider?.provider === "wmt_total_revenues"
      ? "Load reconciled WMT Total revenues"
      : provider?.provider === "cat_avgo_net_income"
        ? `Load reconciled ${ticker} consolidated net income`
        : "Load reconciled company history";
  const statusText = lane.reason || "Reconciled history is idle. Navigation does not request it.";
  return `<section class="reconciled-history-context" data-rhc-schema="${escapeHtml(RECONCILED_HISTORY_CONTEXT_SCHEMA_ID)}" data-rhc-ticker="${escapeHtml(
    ticker,
  )}" data-rhc-origin-authorized="${authorized ? "true" : "false"}" data-rhc-provider="${escapeHtml(
    provider?.provider || "",
  )}" data-rhc-lane="${escapeHtml(lane.lane || "")}" data-rhc-status="${escapeHtml(lane.status || "")}" data-rhc-accepted="${
    lane.accepted === true ? "true" : "false"
  }" data-rhc-explicit-load="${lane.explicitLoadRequired === true ? "true" : "false"}">
    <p class="rhc-kicker">Reconciled company history</p>
    <h2>One reconciled provider registry. Candidate Unknown stays separate.</h2>
    <p>CAT and AVGO use the consolidated net-income provider. WMT keeps the approved Total revenues provider. Other names stay on their original or candidate paths. Navigation does not request history.</p>
    <p><button type="button" id="rhcOpenReconciled" data-rhc-open ${ready ? "" : "disabled"}>Open reconciled history for ${
      provider ? escapeHtml(ticker) : "no reconciled ticker"
    }</button></p>
    <p><button type="button" id="rhcLoadReconciled" data-rhc-load ${
      lane.explicitLoadRequired === true && provider && lane.lane === provider.lane ? "" : "disabled"
    }>${escapeHtml(loadLabel)}</button></p>
    <p><button type="button" id="rhcReturnOrigin" data-rhc-return ${authorized ? "" : "disabled"}>Return to origin</button></p>
    <p class="rhc-status" role="status">${escapeHtml(statusText)}</p>
  </section>`;
}
