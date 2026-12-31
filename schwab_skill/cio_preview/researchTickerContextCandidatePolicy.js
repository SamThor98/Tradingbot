/**
 * Candidate-aware research ticker context policy.
 * Pure client-side. No fetch, no watchlist mutation, no valuation
 * prefill/apply, no holdings, no ticker substitution, no query injection.
 *
 * Frozen production module remains researchTickerContext.js (3-name).
 * This uniquely named policy is unmounted. Later host work may import it
 * only after a signed integration. Candidate company history is descriptive
 * historical quarantine. It is not PIT, not a backtest, and not alpha.
 *
 * Host integration (do not edit consumers in this file):
 *   import {
 *     createResearchTickerContextCandidatePolicySession,
 *     researchTickerContextCandidatePolicyHtml,
 *     bindResearchTickerContextCandidatePolicy,
 *     classifyCandidatePolicyDestinationPayload,
 *   } from "./modules/researchTickerContextCandidatePolicy.js";
 *
 * Original AAPL/NVDA/CVX use the original company-operating-history path.
 * Eight reviewed candidates use the planned candidate-company-operating-history
 * path. Candidate acceptance requires a validated renderer callback.
 */

import { escapeHtml } from "./format.js";
import { isSemicapHistoryTicker, semicapHistoryPath, classifySemicapHistoryPayload } from "./researchSemicapHistory.js";
import { classifyCompanyOperatingHistoryPayload } from "./researchCompanyOperatingHistory.js";
import {
  RESEARCH_TICKER_CONTEXT_COMPANY_HISTORY_PATH,
  RESEARCH_TICKER_CONTEXT_DESTINATIONS,
  RESEARCH_TICKER_CONTEXT_FIXED_AS_OF,
  RESEARCH_TICKER_CONTEXT_ORIGINS,
  bindResearchTickerContext,
  classifyAuthorizedScreenerEnvelope,
  classifyAuthorizedValuationEnvelope,
  classifyAuthorizedWatchlistEnvelope,
  exactResearchCutoff,
  extractScreenerSelectedTicker,
  extractWatchlistSelectedTicker,
  navigationSideEffects,
  normalizeResearchTicker,
  payloadContainsHoldings,
  preservedResearchStateUnchanged,
  screenerEnvelopeContainsTicker,
  snapshotPreservedResearchState,
  watchlistContainsMember,
} from "./researchTickerContext.js";

export const RESEARCH_TICKER_CONTEXT_CANDIDATE_POLICY_SCHEMA_ID =
  "cio_research_ticker_context_candidate_policy_v1";
export const RESEARCH_TICKER_CONTEXT_CANDIDATE_POLICY_FIXED_AS_OF = RESEARCH_TICKER_CONTEXT_FIXED_AS_OF;
export const RESEARCH_TICKER_CONTEXT_CANDIDATE_POLICY_HEADING =
  "Carry this exact ticker into the next research view.";
export const RESEARCH_TICKER_CONTEXT_ORIGINAL_HISTORY_TICKERS = Object.freeze(["AAPL", "NVDA", "CVX"]);
export const RESEARCH_TICKER_CONTEXT_CANDIDATE_FIRST_FIVE_TICKERS = Object.freeze([
  "MSFT",
  "CAT",
  "AMZN",
  "AVGO",
  "AMD",
]);
export const RESEARCH_TICKER_CONTEXT_CANDIDATE_SHARD_TICKERS = Object.freeze(["META", "GOOGL", "WMT"]);
export const RESEARCH_TICKER_CONTEXT_CANDIDATE_HISTORY_TICKERS = Object.freeze([
  ...RESEARCH_TICKER_CONTEXT_CANDIDATE_FIRST_FIVE_TICKERS,
  ...RESEARCH_TICKER_CONTEXT_CANDIDATE_SHARD_TICKERS,
]);
export const RESEARCH_TICKER_CONTEXT_ELEVEN_HISTORY_TICKERS = Object.freeze([
  ...RESEARCH_TICKER_CONTEXT_ORIGINAL_HISTORY_TICKERS,
  ...RESEARCH_TICKER_CONTEXT_CANDIDATE_HISTORY_TICKERS,
]);
export const RESEARCH_TICKER_CONTEXT_ALIAS_FORBIDDEN = Object.freeze(["GOOG", "ASML"]);
export const RESEARCH_TICKER_CONTEXT_CANDIDATE_HISTORY_PATH =
  "/api/research-desk/candidate-company-operating-history";
export const RESEARCH_TICKER_CONTEXT_CANDIDATE_POLICY_INTEGRATION = Object.freeze({
  mounted: false,
  autoFetch: false,
  autoAdd: false,
  autoPrefill: false,
  autoApply: false,
  fallbackTicker: "",
  explicitLoadOnly: true,
  frozenThreeNameModuleUnchanged: true,
  originalPath: RESEARCH_TICKER_CONTEXT_COMPANY_HISTORY_PATH,
  candidatePath: RESEARCH_TICKER_CONTEXT_CANDIDATE_HISTORY_PATH,
  originalTickers: RESEARCH_TICKER_CONTEXT_ORIGINAL_HISTORY_TICKERS,
  candidateTickers: RESEARCH_TICKER_CONTEXT_CANDIDATE_HISTORY_TICKERS,
  elevenTickers: RESEARCH_TICKER_CONTEXT_ELEVEN_HISTORY_TICKERS,
  aliasForbidden: RESEARCH_TICKER_CONTEXT_ALIAS_FORBIDDEN,
});

const UNKNOWN = "Unknown";
const DATE_RE = /^\d{4}-\d{2}-\d{2}$/;
const SHA256_RE = /^[0-9a-f]{64}$/;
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
const AMD_OCF_CONFLICT_ENDS = Object.freeze(["2025-12-27", "2025-09-27", "2025-06-28"]);
const WMT_QUARTER_ENDS = Object.freeze([
  "2026-10-31",
  "2026-07-31",
  "2026-04-30",
  "2026-01-31",
  "2025-10-31",
  "2025-07-31",
  "2025-04-30",
  "2025-01-31",
  "2024-10-31",
  "2024-07-31",
  "2024-04-30",
  "2024-01-31",
]);
const CANDIDATE_PINS = Object.freeze({
  MSFT: Object.freeze({
    family: "first_five",
    source_profile: "candidate_reviewed_quarantine",
    source_id: "candidate_quarantine_reviewed_artifacts",
    review_key: "report106_review",
    cik: "0000789019",
    sec_name: "MICROSOFT CORP",
    how: "symbol+name",
    status: "ok",
    reason: null,
    receipt_count: 65,
    history_sha256: "af2ec700950d67dd7c4c7a18d8b5abaeb0fdf188254f58b6b6f6b5a6f9cbb9a2",
    history_bytes: 151346,
    history_relpath: "out/msft_validated_history.json",
    submissions_sha256: "79ffac766dceefdf0106ec4152e1b7d401cb804c791cf99c05abe3f59dbf1ff4",
    submissions_bytes: 186996,
    member_sha256: "8c1903c041f5c27e86ed15f37debb1f41882b7904bba129ef9edc76478b1e8ea",
    member_bytes: 4938072,
  }),
  CAT: Object.freeze({
    family: "first_five",
    source_profile: "candidate_reviewed_quarantine",
    source_id: "candidate_quarantine_reviewed_artifacts",
    review_key: "report106_review",
    cik: "0000018230",
    sec_name: "CATERPILLAR INC",
    how: "symbol+name",
    status: "partial",
    reason: "partial_measured_coverage",
    receipt_count: 60,
    history_sha256: "3877f82dcf444333e9007630f5622b2dc9680d1384054721dd1c9a4de5af1158",
    history_bytes: 145913,
    history_relpath: "out/cat_validated_history.json",
    submissions_sha256: "5f259c8148a54fdefeda3847a5c59f5c28c73a201180127d0579cc70e1ea6822",
    submissions_bytes: 167163,
    member_sha256: "0fe50d57bf90ee91f2997ca309353b4b86c2adc192ba9c469623ea7c2f52cfb7",
    member_bytes: 5937122,
    required_unknown: Object.freeze({ net_income: 12 }),
  }),
  AMZN: Object.freeze({
    family: "first_five",
    source_profile: "candidate_reviewed_quarantine",
    source_id: "candidate_quarantine_reviewed_artifacts",
    review_key: "report106_review",
    cik: "0001018724",
    sec_name: "AMAZON.COM, INC.",
    how: "symbol+name",
    status: "ok",
    reason: null,
    receipt_count: 75,
    history_sha256: "32e19880be28bf67a7ec89ef362690fd67eefafdb77207cdb112ecf35f382c26",
    history_bytes: 157602,
    history_relpath: "out/amzn_validated_history.json",
    submissions_sha256: "718793cf61a484505c028d5d5fa3e0ae623a76f8e30f3b1a095fe36d00119d7b",
    submissions_bytes: 159820,
    member_sha256: "acddb7c0a6973a1fd08372de3b292298a34eae7f42a7eedc4bdebd3ac659c8fd",
    member_bytes: 4554378,
  }),
  AVGO: Object.freeze({
    family: "first_five",
    source_profile: "candidate_reviewed_quarantine",
    source_id: "candidate_quarantine_reviewed_artifacts",
    review_key: "report106_review",
    cik: "0001730168",
    sec_name: "Broadcom Inc.",
    how: "symbol+name",
    status: "partial",
    reason: "partial_measured_coverage",
    receipt_count: 48,
    history_sha256: "ea246c066d7e9f7efe709d891190e0d34ab4829e68c62af337f19b3d163157b8",
    history_bytes: 141575,
    history_relpath: "out/avgo_validated_history.json",
    submissions_sha256: "1543a9f1133cfb0586a20a44a8e08c51d3bff860c37188c86b4b9bb94ff753d7",
    submissions_bytes: 161304,
    member_sha256: "41cb318ed73daae2eff67e236942c4eaeb39eb8971baa6a3416e8da627967011",
    member_bytes: 2436735,
    required_unknown: Object.freeze({ net_income: 12 }),
  }),
  AMD: Object.freeze({
    family: "first_five",
    source_profile: "candidate_reviewed_quarantine",
    source_id: "candidate_quarantine_reviewed_artifacts",
    review_key: "report106_review",
    cik: "0000002488",
    sec_name: "ADVANCED MICRO DEVICES INC",
    how: "symbol+name",
    status: "partial",
    reason: "partial_measured_coverage",
    receipt_count: 72,
    history_sha256: "f4bc53878699bb27732f31d4486cbf01ff4e257227503382374b7e4f79ec4881",
    history_bytes: 162226,
    history_relpath: "out/amd_validated_history.json",
    submissions_sha256: "52cdbe2a661456d66d72c69bee5104e7ca19bf1317044cf8924f715686827874",
    submissions_bytes: 162078,
    member_sha256: "dcde3491321ccee802ee64ede0c7253ea4f7e4708709122b685ba2a1d7488be8",
    member_bytes: 3733700,
    required_conflict: Object.freeze({ operating_cash_flow: AMD_OCF_CONFLICT_ENDS }),
  }),
  META: Object.freeze({
    family: "shard",
    source_profile: "shard_reviewed_quarantine",
    source_id: "shard_quarantine_reviewed_artifacts",
    review_key: "report109_review",
    cik: "0001326801",
    sec_name: "Meta Platforms, Inc.",
    how: "symbol+name",
    status: "ok",
    reason: null,
    receipt_count: 75,
    history_sha256: "113ebc016d2ec11dee2253f71e9b689a2872fee8ea776120ee5103b0f60f3688",
    history_bytes: 169552,
    history_relpath: "out/meta_validated_history.json",
    submissions_sha256: "7f68af56c34b2643fc905cfce4e61518d4a083c9c883237cc8ef1b8497f73131",
    submissions_bytes: 596078,
    member_sha256: "f8e539cea9d363752df2f9bb33078c19ae897ff7f34d49fe4d9a732d032b94f7",
    member_bytes: 2810958,
  }),
  GOOGL: Object.freeze({
    family: "shard",
    source_profile: "shard_reviewed_quarantine",
    source_id: "shard_quarantine_reviewed_artifacts",
    review_key: "report109_review",
    cik: "0001652044",
    sec_name: "Alphabet Inc.",
    how: "symbol+name",
    status: "partial",
    reason: "partial_measured_coverage",
    receipt_count: 74,
    history_sha256: "93c535ff16e23682983c9f2a2448dc928db42b1e3eb20994bf99a8ce119d8970",
    history_bytes: 164653,
    history_relpath: "out/googl_validated_history.json",
    submissions_sha256: "12ceceabada5b9f4c0776ddedc9bacbc8d773f7711f7f7e1d8630877cd0f295e",
    submissions_bytes: 390494,
    member_sha256: "e4b7685f57b8d6fc9be74c23dc891dfd81de5716d0551338914385fa11bf43a6",
    member_bytes: 3251685,
    required_unknown_ends: Object.freeze({
      revenue: Object.freeze(["2025-12-31"]),
      operating_margin: Object.freeze(["2025-12-31"]),
    }),
    required_unknown_reasons: Object.freeze({
      revenue: "q4_derivation_unavailable",
      operating_margin: "operating_margin_unavailable",
    }),
  }),
  WMT: Object.freeze({
    family: "shard",
    source_profile: "shard_reviewed_quarantine",
    source_id: "shard_quarantine_reviewed_artifacts",
    review_key: "report109_review",
    cik: "0000104169",
    sec_name: "Walmart Inc.",
    how: "symbol+name",
    status: "partial",
    reason: "partial_measured_coverage",
    receipt_count: 60,
    history_sha256: "0233ebd1a634b3bd2f986d358bd90b3076ecddb5368eec6d96dd2490d4191e83",
    history_bytes: 128490,
    history_relpath: "out/wmt_validated_history.json",
    submissions_sha256: "bd26f0f2663da0582ab51ff084d80862b5328add2e1b9dd3bf9f770f65c42809",
    submissions_bytes: 625791,
    member_sha256: "05aff527f9a1343daa31292b3747885b9dc4dade59223c65e2e142698f9fe93b",
    member_bytes: 3818425,
    required_unknown: Object.freeze({ revenue: 12, operating_margin: 12 }),
    required_conflict: Object.freeze({ revenue: WMT_QUARTER_ENDS }),
  }),
});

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

function measuredDate(value) {
  if (typeof value !== "string" || !DATE_RE.test(value)) return "";
  const parsed = Date.parse(`${value}T00:00:00Z`);
  if (!Number.isFinite(parsed)) return "";
  return new Date(parsed).toISOString().slice(0, 10) === value ? value : "";
}

function falseQualification(payload) {
  if (!isPlainObject(payload)) return "";
  for (const flag of FALSE_QUALIFICATION_FLAGS) {
    if (payload[flag] === true) return `${flag}_forbidden`;
  }
  if (payload.alpha != null) return "alpha_forbidden";
  if (payload.places_order === true) return "places_order_forbidden";
  return "";
}

export function isOriginalCompanyHistoryTicker(ticker) {
  return RESEARCH_TICKER_CONTEXT_ORIGINAL_HISTORY_TICKERS.includes(normalizeResearchTicker(ticker));
}

export function isCandidateCompanyHistoryPolicyTicker(ticker) {
  return RESEARCH_TICKER_CONTEXT_CANDIDATE_HISTORY_TICKERS.includes(normalizeResearchTicker(ticker));
}

export function isElevenNameHistoryTicker(ticker) {
  return RESEARCH_TICKER_CONTEXT_ELEVEN_HISTORY_TICKERS.includes(normalizeResearchTicker(ticker));
}

export function isAliasForbiddenTicker(ticker) {
  return RESEARCH_TICKER_CONTEXT_ALIAS_FORBIDDEN.includes(normalizeResearchTicker(ticker));
}

export function candidatePolicyCompanyHistoryLane(ticker) {
  const symbol = normalizeResearchTicker(ticker);
  if (isOriginalCompanyHistoryTicker(symbol)) return "original";
  if (isCandidateCompanyHistoryPolicyTicker(symbol)) return "candidate";
  if (isSemicapHistoryTicker(symbol)) return "semicap";
  return "unavailable";
}

export function researchTickerContextCandidatePolicyCompanyHistoryPath(ticker, asOf) {
  const symbol = normalizeResearchTicker(ticker);
  if (exactResearchCutoff(asOf) !== RESEARCH_TICKER_CONTEXT_CANDIDATE_POLICY_FIXED_AS_OF) return "";
  const lane = candidatePolicyCompanyHistoryLane(symbol);
  if (lane === "original") {
    return `${RESEARCH_TICKER_CONTEXT_COMPANY_HISTORY_PATH}?ticker=${symbol}&as_of=${RESEARCH_TICKER_CONTEXT_CANDIDATE_POLICY_FIXED_AS_OF}`;
  }
  if (lane === "candidate") {
    return `${RESEARCH_TICKER_CONTEXT_CANDIDATE_HISTORY_PATH}?ticker=${symbol}&as_of=${RESEARCH_TICKER_CONTEXT_CANDIDATE_POLICY_FIXED_AS_OF}`;
  }
  if (lane === "semicap") return semicapHistoryPath(symbol, asOf);
  return "";
}

function availabilityFor(ticker, asOf) {
  const symbol = normalizeResearchTicker(ticker);
  const cutoff = exactResearchCutoff(asOf);
  if (!symbol) {
    return {
      companyHistory: "unavailable",
      companyHistoryReason: "exact_ticker_required",
      companyHistoryLane: "unavailable",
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
      companyHistoryLane: "unavailable",
      watchlists: "unavailable",
      watchlistsReason: "fixed_cutoff_required",
      valuation: "unavailable",
      valuationReason: "fixed_cutoff_required",
    };
  }
  const lane = candidatePolicyCompanyHistoryLane(symbol);
  if (lane === "original") {
    return {
      companyHistory: "available",
      companyHistoryReason: "reviewed_operating_history",
      companyHistoryLane: "original",
      watchlists: "available",
      watchlistsReason: "open_without_adding",
      valuation: "available",
      valuationReason: "open_without_prefill",
    };
  }
  if (lane === "semicap") {
    return {
      companyHistory: "available", companyHistoryReason: "semicap_fixed_candidate_snapshot", companyHistoryLane: "semicap",
      watchlists: "available", watchlistsReason: "open_without_adding",
      valuation: "available", valuationReason: "open_without_prefill",
    };
  }
  if (lane === "candidate") {
    return {
      companyHistory: "available",
      companyHistoryReason: "candidate_historical_quarantine",
      companyHistoryLane: "candidate",
      watchlists: "available",
      watchlistsReason: "open_without_adding",
      valuation: "available",
      valuationReason: "open_without_prefill",
    };
  }
  return {
    companyHistory: "unavailable",
    companyHistoryReason: isAliasForbiddenTicker(symbol) ? "alias_substitution_forbidden" : "ticker_not_reviewed",
    companyHistoryLane: "unavailable",
    watchlists: "available",
    watchlistsReason: "open_without_adding",
    valuation: "available",
    valuationReason: "open_without_prefill",
  };
}

function identityOk(ticker, identity, pin) {
  if (!isPlainObject(identity)) return false;
  if (identity.ticker !== ticker) return false;
  if (identity.cik !== pin.cik) return false;
  if (identity.sec_name !== pin.sec_name) return false;
  if (identity.entity_name !== pin.sec_name) return false;
  if (identity.how !== pin.how) return false;
  if (identity.historical_pit !== false) return false;
  if (identity.identity_basis !== "latest_known_cik_map") return false;
  if (identity.status !== "measured") return false;
  return true;
}

function signedProvenanceOk(ticker, provenance, pin) {
  if (!isPlainObject(provenance)) return false;
  if (provenance.abspath_omitted !== true) return false;
  if (provenance.source_id !== pin.source_id) return false;
  if (provenance.filed_cutoff !== RESEARCH_TICKER_CONTEXT_CANDIDATE_POLICY_FIXED_AS_OF) return false;
  if (provenance.pit_eligible !== false || provenance.backtest_eligible !== false) return false;
  if (provenance.later_restatement_leakage !== false) return false;
  if (provenance[pin.review_key] !== "independent_raw_reviewer_approved") return false;
  if (provenance.ticker !== ticker) return false;
  const history = provenance.reviewed_history;
  if (!isPlainObject(history)) return false;
  if (history.sha256 !== pin.history_sha256 || history.bytes !== pin.history_bytes) return false;
  if (history.relpath !== pin.history_relpath || history.abspath_omitted !== true) return false;
  if (!SHA256_RE.test(String(history.sha256 || ""))) return false;
  const submissions = provenance.submissions;
  const facts = provenance.companyfacts;
  if (!isPlainObject(submissions) || !isPlainObject(facts)) return false;
  if (submissions.sha256 !== pin.submissions_sha256 || submissions.bytes !== pin.submissions_bytes) return false;
  if (facts.sha256 !== pin.member_sha256 || facts.bytes !== pin.member_bytes) return false;
  if (submissions.abspath_omitted !== true || facts.abspath_omitted !== true) return false;
  return true;
}

function quarterWindowOk(quarters) {
  if (!Array.isArray(quarters) || quarters.length !== 12) return false;
  const ends = [];
  for (const row of quarters) {
    if (!isPlainObject(row)) return false;
    if (!measuredDate(row.start) || !measuredDate(row.end)) return false;
    if (row.start >= row.end) return false;
    if (row.end > RESEARCH_TICKER_CONTEXT_CANDIDATE_POLICY_FIXED_AS_OF) return false;
    if (ends.length && row.end >= ends[ends.length - 1]) return false;
    ends.push(row.end);
  }
  return true;
}

function fieldUnknown(field) {
  return isPlainObject(field) && field.status !== "measured" && field.raw == null && field.value == null;
}

function requiredUnknownsOk(quarters, pin) {
  if (pin.required_unknown) {
    for (const [key, count] of Object.entries(pin.required_unknown)) {
      let unknown = 0;
      for (const row of quarters) {
        if (!fieldUnknown(row[key])) return false;
        unknown += 1;
      }
      if (unknown !== count) return false;
    }
  }
  if (pin.required_unknown_ends) {
    for (const [key, expectedEnds] of Object.entries(pin.required_unknown_ends)) {
      for (const end of expectedEnds) {
        const row = quarters.find((item) => item.end === end);
        if (!row || !fieldUnknown(row[key])) return false;
        const expectedReason = pin.required_unknown_reasons?.[key];
        if (expectedReason && row[key].reason !== expectedReason) return false;
      }
    }
  }
  if (pin.required_conflict) {
    for (const [key, expectedEnds] of Object.entries(pin.required_conflict)) {
      const conflictEnds = [];
      for (const row of quarters) {
        const field = row[key];
        if (!isPlainObject(field)) return false;
        if (field.status === "conflict") {
          if (field.raw != null || field.value != null) return false;
          conflictEnds.push(row.end);
        }
      }
      if (conflictEnds.length !== expectedEnds.length) return false;
      if (expectedEnds.some((end) => !conflictEnds.includes(end))) return false;
    }
  }
  return true;
}

function receiptsOk(payload, pin) {
  const receipts = payload.receipts;
  if (!Array.isArray(receipts) || receipts.length !== pin.receipt_count) return false;
  for (const row of receipts) {
    if (!isPlainObject(row)) return false;
    if (!measuredDate(row.filed) || row.filed > RESEARCH_TICKER_CONTEXT_CANDIDATE_POLICY_FIXED_AS_OF) return false;
    if (row.pit_eligible === true || row.backtest_eligible === true) return false;
  }
  return true;
}

export function classifyOriginalCompanyHistoryPayload(payload, expected = {}) {
  if (payloadContainsHoldings(payload)) return { ok: false, reason: "holdings_forbidden" };
  const data = unwrapPayload(payload);
  if (!isPlainObject(data)) return { ok: false, reason: "payload_unavailable" };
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
  if (data.authorization !== "operator" || data.source_profile !== "reviewed_live") {
    return { ok: false, reason: "original_source_profile_required" };
  }
  const ticker = normalizeResearchTicker(data.ticker);
  if (!isOriginalCompanyHistoryTicker(ticker)) return { ok: false, reason: "ticker_not_reviewed" };
  if (expected.ticker && ticker !== normalizeResearchTicker(expected.ticker)) {
    return { ok: false, reason: "response_identity_mismatch" };
  }
  return { ok: true, reason: "", data, lane: "original" };
}

export function classifyCandidatePolicyHistoryPayload(payload, expected = {}) {
  if (payloadContainsHoldings(payload)) return { ok: false, reason: "holdings_forbidden" };
  const data = unwrapPayload(payload);
  if (!isPlainObject(data)) return { ok: false, reason: "payload_unavailable" };
  if (data.schema_id !== "research_company_operating_history_v1") return { ok: false, reason: "invalid_schema" };
  if (data.ok !== true) return { ok: false, reason: data.reason || "ok_or_partial_required" };
  if (data.audience !== "operator" || data.authorized !== true || data.authorization !== "canonical_quarantine") {
    return { ok: false, reason: "unauthorized" };
  }
  if (exactResearchCutoff(data.as_of) !== RESEARCH_TICKER_CONTEXT_CANDIDATE_POLICY_FIXED_AS_OF) {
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
  if (isOriginalCompanyHistoryTicker(ticker) || isAliasForbiddenTicker(ticker) || !isCandidateCompanyHistoryPolicyTicker(ticker)) {
    return { ok: false, reason: isAliasForbiddenTicker(ticker) ? "alias_substitution_forbidden" : "ticker_not_reviewed" };
  }
  const pin = CANDIDATE_PINS[ticker];
  if (data.source_profile !== pin.source_profile) {
    return { ok: false, reason: "candidate_source_profile_required" };
  }
  if (data.status !== pin.status || (data.reason ?? null) !== pin.reason) {
    return { ok: false, reason: "reviewed_status_mismatch" };
  }
  if (data.vintage !== "latest_vintage_non_pit") return { ok: false, reason: "non_pit_vintage_required" };
  if (data.pit_certified !== false || data.pit_eligible !== false || data.backtest_eligible !== false) {
    return { ok: false, reason: "pit_or_backtest_eligibility_forbidden" };
  }
  if (data.promotion !== false || data.production_integration !== false) {
    return { ok: false, reason: "promotion_forbidden" };
  }
  const banned = falseQualification(data);
  if (banned) return { ok: false, reason: banned };
  if (!identityOk(ticker, data.identity, pin)) return { ok: false, reason: "identity_pin_mismatch" };
  if (!signedProvenanceOk(ticker, data.provenance, pin)) return { ok: false, reason: "signed_provenance_mismatch" };
  if (!quarterWindowOk(data.quarters) || data.quarter_count !== 12 || data.max_quarters !== 12) {
    return { ok: false, reason: "twelve_quarters_required" };
  }
  if (!requiredUnknownsOk(data.quarters, pin)) return { ok: false, reason: "reviewed_unknown_mismatch" };
  if (!receiptsOk(data, pin)) return { ok: false, reason: "receipt_count_mismatch" };
  return { ok: true, reason: "", data, lane: "candidate", family: pin.family };
}

export function classifyCandidatePolicyDestinationPayload(destination, payload, expected = {}) {
  if (!RESEARCH_TICKER_CONTEXT_DESTINATIONS.includes(destination)) {
    return { ok: false, reason: "no_active_destination" };
  }
  if (payloadContainsHoldings(payload)) return { ok: false, reason: "holdings_forbidden" };
  const data = unwrapPayload(payload);
  if (!isPlainObject(data)) return { ok: false, reason: "payload_unavailable" };
  if (destination === "company-history") {
    const ticker = normalizeResearchTicker(expected.ticker);
    const lane = candidatePolicyCompanyHistoryLane(ticker);
    if (lane === "original") return classifyOriginalCompanyHistoryPayload(data, expected);
    if (lane === "candidate") return classifyCandidatePolicyHistoryPayload(data, expected);
    if (lane === "semicap") return classifySemicapHistoryPayload(data, expected);
    return {
      ok: false,
      reason: isAliasForbiddenTicker(ticker) ? "alias_substitution_forbidden" : "ticker_not_reviewed",
    };
  }
  if (destination === "watchlists") {
    return classifyAuthorizedWatchlistEnvelope(data, expected.ticker);
  }
  return classifyAuthorizedValuationEnvelope(data, expected);
}

function rendererResultOk(result) {
  if (result === true) return true;
  return isPlainObject(result) && result.ok === true;
}

export function classifyResearchTickerCandidatePolicyIdentity(raw = {}) {
  if (payloadContainsHoldings(raw)) {
    return { ok: false, reason: "holdings_forbidden", context: emptyResearchTickerCandidatePolicyContext() };
  }
  const ticker = normalizeResearchTicker(raw.ticker);
  const asOf = exactResearchCutoff(raw.asOf || raw.as_of);
  const requestedSource = typeof raw.source === "string" ? raw.source : "";
  const source = RESEARCH_TICKER_CONTEXT_ORIGINS.includes(requestedSource) ? requestedSource : "";
  const destination = RESEARCH_TICKER_CONTEXT_DESTINATIONS.includes(raw.destination) ? raw.destination : "";
  if (raw.ticker && !ticker) {
    return { ok: false, reason: "invalid_or_injected_ticker", context: emptyResearchTickerCandidatePolicyContext() };
  }
  if (!(raw.asOf || raw.as_of) || !asOf) {
    const context = emptyResearchTickerCandidatePolicyContext();
    context.ticker = ticker;
    context.source = source;
    return { ok: false, reason: "fixed_cutoff_required", context };
  }
  const availability = availabilityFor(ticker, asOf);
  const context = {
    schema_id: RESEARCH_TICKER_CONTEXT_CANDIDATE_POLICY_SCHEMA_ID,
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
    explicitLoadRequired: destination === "company-history" && availability.companyHistory === "available",
  };
  if (!ticker) return { ok: false, reason: "exact_ticker_required", context };
  if (!requestedSource) return { ok: false, reason: "explicit_source_required", context };
  if (!source) return { ok: false, reason: "unsupported_origin", context };
  return { ok: true, reason: "", context };
}

export function classifyResearchTickerCandidatePolicyContext(raw = {}) {
  const identity = classifyResearchTickerCandidatePolicyIdentity(raw);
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

export function emptyResearchTickerCandidatePolicyContext() {
  return {
    schema_id: RESEARCH_TICKER_CONTEXT_CANDIDATE_POLICY_SCHEMA_ID,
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
    explicitLoadRequired: false,
  };
}

function destinationCopy(context) {
  const ticker = context.ticker || UNKNOWN;
  const availability = context.availability || availabilityFor(context.ticker, context.as_of);
  let history;
  if (availability.companyHistoryLane === "original") {
    history = `${ticker} Company History is available at cutoff ${RESEARCH_TICKER_CONTEXT_CANDIDATE_POLICY_FIXED_AS_OF}. Latest-vintage filings are not PIT. History loads only after explicit Load.`;
  } else if (availability.companyHistoryLane === "semicap") {
    history = `${ticker} semiconductor Company History is an isolated descriptive SEC snapshot at fixed cutoff 2026-12-29. Not PIT, backtest, or alpha. Load only after explicit click.`;
  } else if (availability.companyHistoryLane === "candidate") {
    history = `${ticker} Company History is available as descriptive historical quarantine at cutoff ${RESEARCH_TICKER_CONTEXT_CANDIDATE_POLICY_FIXED_AS_OF}. It is not PIT, not a backtest, and not alpha. History loads only after explicit Load.`;
  } else if (availability.companyHistoryReason === "alias_substitution_forbidden") {
    history = `${ticker} Company History is unavailable. GOOG is not replaced with GOOGL. ASML is not substituted. Reviewed coverage is AAPL, NVDA, CVX, MSFT, CAT, AMZN, AVGO, AMD, META, GOOGL, and WMT.`;
  } else {
    history = `${ticker} Company History is unavailable. Reviewed coverage is AAPL, NVDA, CVX, MSFT, CAT, AMZN, AVGO, AMD, META, GOOGL, and WMT. AAPL is not substituted.`;
  }
  return {
    history,
    watchlists: `${ticker} can open Watchlists. This action does not add ${ticker} to a watchlist.`,
    valuation: `${ticker} can open Valuation. This action does not prefill or apply workbook fields.`,
  };
}

export function researchTickerContextCandidatePolicyHtml(rawState = {}) {
  const classified = classifyResearchTickerCandidatePolicyContext({
    ...rawState,
    asOf: rawState.as_of || rawState.asOf,
    intent: rawState.intent || "",
    source: rawState.source || "",
    originAuthorized: rawState.originAuthorized === true,
  });
  const context = classified.ok
    ? classified.context
    : { ...emptyResearchTickerCandidatePolicyContext(), ...classified.context };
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
    : `<p class="rtc-status" role="status">Select an exact ticker, then choose a destination. Nothing loads until you click. Company History loads only after explicit Load.</p>`;
  return `<section class="research-ticker-context" data-rtc-schema="${RESEARCH_TICKER_CONTEXT_CANDIDATE_POLICY_SCHEMA_ID}" data-rtc-ticker="${escapeHtml(
    ticker,
  )}" data-rtc-as-of="${escapeHtml(context.as_of)}" data-rtc-source="${escapeHtml(context.source)}" data-rtc-generation="${escapeHtml(
    String(context.generation || 0),
  )}" data-rtc-destination="${escapeHtml(context.destination)}" data-rtc-origin-authorized="${
    classified.ok && context.originAuthorized === true ? "true" : "false"
  }" data-rtc-history-lane="${escapeHtml(context.availability.companyHistoryLane || "unavailable")}" data-rtc-explicit-load="${
    context.explicitLoadRequired === true ? "true" : "false"
  }" tabindex="0" aria-labelledby="rtcHeading">
    <p class="rtc-kicker">Research ticker context</p>
    <h2 id="rtcHeading">${escapeHtml(RESEARCH_TICKER_CONTEXT_CANDIDATE_POLICY_HEADING)}</h2>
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
    <p class="rtc-limits">No network request, watchlist add, valuation prefill, or holdings read happens from this control. Candidate history stays descriptive quarantine.</p>
  </section>`;
}

export function bindResearchTickerContextCandidatePolicy(root, handlers = {}) {
  return bindResearchTickerContext(root, handlers);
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

export function createResearchTickerContextCandidatePolicySession(options = {}) {
  let state = emptyResearchTickerCandidatePolicyContext();
  let preserved = snapshotPreservedResearchState(options.preserved || {});
  const readPreserved = typeof options.readPreserved === "function" ? options.readPreserved : () => options.preserved || {};
  const sessionRenderer =
    typeof options.validateCandidateRenderer === "function" ? options.validateCandidateRenderer : null;

  const classifyCurrent = () =>
    classifyResearchTickerCandidatePolicyContext({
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

  const rejectBegin = (nextGen, reason, context = emptyResearchTickerCandidatePolicyContext()) => {
    state = {
      ...emptyResearchTickerCandidatePolicyContext(),
      ...context,
      generation: nextGen,
      originAuthorized: false,
      destination: "",
      destinationStatus: "unavailable",
      destinationReason: reason,
      acceptedPayloadTicker: "",
      explicitLoadRequired: false,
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
      const classified = classifyResearchTickerCandidatePolicyIdentity({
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
        explicitLoadRequired: false,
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
          explicitLoadRequired: false,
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
      const lane = candidatePolicyCompanyHistoryLane(state.ticker);
      if (destination === "company-history" && state.availability.companyHistory !== "available") {
        destinationStatus = "unavailable";
        destinationReason =
          state.availability.companyHistoryReason === "alias_substitution_forbidden"
            ? `${state.ticker} Company History is unavailable. GOOG is not replaced with GOOGL. ASML is not substituted.`
            : `${state.ticker} Company History is unavailable. Reviewed coverage is AAPL, NVDA, CVX, MSFT, CAT, AMZN, AVGO, AMD, META, GOOGL, and WMT. AAPL is not substituted.`;
      } else if (destination === "company-history" && lane === "original") {
        destinationReason = `Company History carries exact ticker ${state.ticker} and cutoff ${state.as_of}. History loads only after explicit Load.`;
      } else if (destination === "company-history" && lane === "semicap") {
        destinationReason = `Semiconductor candidate snapshot carries exact ticker ${state.ticker} at cutoff ${state.as_of}. Load explicitly.`;
      } else if (destination === "company-history" && lane === "candidate") {
        destinationReason = `Candidate Company History carries exact ticker ${state.ticker} and cutoff ${state.as_of} as descriptive historical quarantine. History loads only after explicit Load.`;
      } else if (destination === "watchlists") {
        destinationReason = `Watchlists opened for ${state.ticker} at ${state.as_of}. ${state.ticker} was not added.`;
      } else if (destination === "valuation") {
        destinationReason = `Valuation opened for ${state.ticker} at ${state.as_of}. Workbook fields were not prefilled or applied.`;
      }
      const unavailableReason =
        state.availability.companyHistoryReason === "alias_substitution_forbidden"
          ? "alias_substitution_forbidden"
          : "ticker_not_reviewed";
      state = {
        ...state,
        destination,
        intent: "explicit_user",
        destinationStatus,
        destinationReason,
        acceptedPayloadTicker: "",
        explicitLoadRequired: destination === "company-history" && destinationStatus === "ready",
      };
      return {
        ok: destinationStatus === "ready",
        reason: destinationStatus === "ready" ? "" : unavailableReason,
        token: makeToken(state),
        context: clone(state),
        sideEffects: navigationSideEffects(),
        companyHistoryPath:
          destination === "company-history"
            ? researchTickerContextCandidatePolicyCompanyHistoryPath(state.ticker, state.as_of)
            : "",
        companyHistoryLane: destination === "company-history" ? lane : "",
        explicitLoadRequired: state.explicitLoadRequired === true,
      };
    },
    acceptDestinationPayload(token, payload, acceptOptions = {}) {
      if (!this.isCurrent(token)) {
        return { ok: false, reason: "stale_generation", context: clone(state) };
      }
      if (state.originAuthorized !== true) {
        return { ok: false, reason: "origin_unauthorized", context: clone(state) };
      }
      if (!state.destination) {
        return { ok: false, reason: "no_active_destination", context: clone(state) };
      }
      if (acceptOptions.expectedTicker != null && normalizeResearchTicker(acceptOptions.expectedTicker) !== state.ticker) {
        state = {
          ...state,
          destinationStatus: "unavailable",
          destinationReason: "expected_identity_override",
          acceptedPayloadTicker: "",
        };
        return { ok: false, reason: "expected_identity_override", context: clone(state) };
      }
      if (acceptOptions.expectedAsOf != null && exactResearchCutoff(acceptOptions.expectedAsOf) !== state.as_of) {
        state = {
          ...state,
          destinationStatus: "unavailable",
          destinationReason: "expected_identity_override",
          acceptedPayloadTicker: "",
        };
        return { ok: false, reason: "expected_identity_override", context: clone(state) };
      }
      if (state.destination === "company-history" && state.availability.companyHistory !== "available") {
        const reason =
          state.availability.companyHistoryReason === "alias_substitution_forbidden"
            ? "alias_substitution_forbidden"
            : "ticker_not_reviewed";
        state = {
          ...state,
          destinationStatus: "unavailable",
          destinationReason: reason,
          acceptedPayloadTicker: "",
        };
        return { ok: false, reason, context: clone(state) };
      }
      const classified = classifyCandidatePolicyDestinationPayload(state.destination, payload, {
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
      if (state.destination === "company-history" && classified.lane === "candidate") {
        const renderer =
          typeof acceptOptions.validateCandidateRenderer === "function"
            ? acceptOptions.validateCandidateRenderer
            : sessionRenderer;
        if (typeof renderer !== "function") {
          state = {
            ...state,
            destinationStatus: "unavailable",
            destinationReason: "validated_renderer_required",
            acceptedPayloadTicker: "",
          };
          return { ok: false, reason: "validated_renderer_required", context: clone(state) };
        }
        let rendered;
        try {
          rendered = renderer(classified.data, {
            ticker: state.ticker,
            asOf: state.as_of,
            expectedTicker: state.ticker,
            sourceProfile: classified.data.source_profile,
          });
        } catch {
          rendered = { ok: false, reason: "validated_renderer_rejected" };
        }
        if (!rendererResultOk(rendered)) {
          state = {
            ...state,
            destinationStatus: "unavailable",
            destinationReason: "validated_renderer_rejected",
            acceptedPayloadTicker: "",
          };
          return { ok: false, reason: "validated_renderer_rejected", context: clone(state) };
        }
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
        explicitLoadRequired: false,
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
