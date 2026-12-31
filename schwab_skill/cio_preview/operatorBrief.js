/**
 * Unmounted read-only operator Brief.
 * Summarizes existing report152 evidence envelopes only.
 * Does not invent trades, positions, orders, NAV, performance, or alpha.
 */

import {
  ALPHA_COUNT_CATEGORIES,
  COMPANY_TICKER,
  DRIVER_FREQUENCY,
  FIXED_AS_OF,
  LOAD_CONCURRENCY,
  OPERATOR_BRIEF_DEEP_LINKS,
  OPERATOR_BRIEF_GETS,
  REQUEST_TIMEOUT_MS,
  SLOW_MS,
} from "./operatorBriefContract.js";

const UNKNOWN = "Unknown";

const SOURCE_CONTRACTS = Object.freeze({
  alpha: {
    schema_id: "alpha_disposition_v1",
    engine_id: "alpha_disposition_v1",
    exact: {
      ok: true,
      status: "ok",
      promotion: false,
      read_only: true,
      research_only: true,
      alpha_claim: false,
      profitability_claim: false,
    },
  },
  prospective: {
    schema_id: "edge_prospective_readiness_audit_v1",
    exact: {
      audience: "operator",
      authorized: true,
      authorization: "operator",
      promotion: false,
      read_only: true,
      research_only: true,
      alpha_claim: false,
      profitability_claim: false,
      qualification: false,
    },
  },
  dataRepair: {
    schema_id: "research_data_repair_readiness_v1",
    exact: {
      audience: "operator",
      authorized: true,
      authorization: "operator",
      promotion: false,
      read_only: true,
      research_only: true,
      alpha_claim: false,
      profitability_claim: false,
      can_promote: false,
    },
  },
  sources: {
    schema_id: "research_source_coverage_v1",
    exact: {
      audience: "operator",
      authorized: true,
      authorization: "injected_scope",
      promotion: false,
      network: false,
      live_api: false,
      live_check: false,
      portfolio_read: false,
      predictive_validity: false,
    },
  },
  benchmark: {
    schema_id: "research_benchmark_qualification_evidence_v1",
    exact: {
      audience: "operator",
      authorized: true,
      authorization: "operator",
      ok: true,
      promotion: false,
      read_only: true,
      research_only: true,
      alpha_claim: false,
      profitability_claim: false,
      qualification: false,
    },
  },
  screener: {
    schema_id: "research_cached_screener_v1",
    exact: {
      audience: "operator",
      authorized: true,
      authorization: "operator",
      promotion: false,
      read_only: true,
      research_only: true,
      places_order: false,
      alpha_claim: false,
      profitability_claim: false,
      qualification: false,
    },
  },
  company: {
    schema_id: "research_company_operating_history_v1",
    exact: {
      audience: "operator",
      authorized: true,
      authorization: "operator",
      ok: true,
      promotion: false,
      read_only: true,
      research_only: true,
      alpha_claim: false,
      profitability_claim: false,
      qualification: false,
    },
  },
  drivers: {
    exact: {
      ok: true,
      status: "ok",
      promotion: false,
      read_only: true,
      research_only: true,
      network: false,
      live_api: false,
      portfolio_read: false,
    },
  },
});

export function htmlText(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

export function finiteNonNegInt(value) {
  return typeof value === "number" && Number.isSafeInteger(value) && value >= 0;
}

const SOURCE_ROW_STATUSES = Object.freeze(["ok", "stale", "partial", "missing", "unavailable"]);
const FORGED_TRUE_FLAGS = Object.freeze([
  "pit_certified",
  "pit_eligible",
  "backtest_eligible",
  "qualification",
]);

function claimedMeasured(value) {
  const text = String(value || "").trim().toUpperCase();
  return text === "MEASURED" || text === "VERIFIED";
}

function rejectTrueEligibilityFlags(data) {
  for (const key of FORGED_TRUE_FLAGS) {
    if (data[key] === true) return key;
  }
  return null;
}

export function measuredCount(value) {
  if (finiteNonNegInt(value)) return String(value);
  return UNKNOWN;
}

export function measuredStamp(value) {
  if (typeof value === "string" && value.trim()) return value.trim();
  return UNKNOWN;
}

export function measuredBool(value) {
  if (value === true) return "true";
  if (value === false) return "false";
  return UNKNOWN;
}

function envelopeData(envelope) {
  if (!envelope || envelope.ok !== true || !envelope.data || typeof envelope.data !== "object") {
    return null;
  }
  if (Array.isArray(envelope.data)) return null;
  return envelope.data;
}

function closedStatus(value) {
  return typeof value === "string" && value.trim().toLowerCase() === "unavailable";
}

function requireExact(data, exact) {
  for (const [key, expected] of Object.entries(exact)) {
    if (!(key in data) || data[key] !== expected) {
      return key;
    }
  }
  return null;
}

function alphaCountsValid(data) {
  const counts = data.counts;
  if (!counts || typeof counts !== "object" || Array.isArray(counts)) return "counts_malformed";
  const keys = Object.keys(counts);
  if (keys.length === 0) return "counts_empty";
  if (keys.some((key) => !ALPHA_COUNT_CATEGORIES.includes(key))) return "counts_unknown_category";
  for (const key of ALPHA_COUNT_CATEGORIES) {
    if (!finiteNonNegInt(counts[key])) return "counts_not_nonnegative_integer";
  }
  const sum = ALPHA_COUNT_CATEGORIES.reduce((total, key) => total + counts[key], 0);
  if (!Array.isArray(data.items) || data.items.length !== sum) return "counts_inconsistent";
  const derived = Object.fromEntries(ALPHA_COUNT_CATEGORIES.map((key) => [key, 0]));
  const ids = new Set();
  for (const item of data.items) {
    if (!item || typeof item !== "object" || Array.isArray(item)) return "alpha_item_malformed";
    if (typeof item.id !== "string" || !item.id.trim()) return "alpha_item_id_missing";
    if (ids.has(item.id)) return "alpha_item_id_duplicate";
    ids.add(item.id);
    if (!ALPHA_COUNT_CATEGORIES.includes(item.disposition)) return "alpha_disposition_unknown";
    if (item.promotion !== false) return "alpha_item_promotion";
    derived[item.disposition] += 1;
  }
  for (const key of ALPHA_COUNT_CATEGORIES) {
    if (derived[key] !== counts[key]) return "counts_inconsistent";
  }
  return null;
}

function sourceCountsValid(data) {
  const counts = data.counts;
  if (!counts || typeof counts !== "object") return "counts_malformed";
  const keys = ["sources", "checked", "unchecked", "stale", "missing", "unavailable", "partial", "ok"];
  for (const key of keys) {
    if (!finiteNonNegInt(counts[key])) return "counts_not_nonnegative_integer";
  }
  if (counts.checked + counts.unchecked !== counts.sources) return "counts_inconsistent";
  if (counts.ok + counts.stale + counts.partial + counts.missing + counts.unavailable !== counts.sources) {
    return "counts_inconsistent";
  }
  if (!Array.isArray(data.sources)) return "sources_not_array";
  if (data.sources.length !== counts.sources) return "counts_inconsistent";
  const derived = { ok: 0, stale: 0, partial: 0, missing: 0, unavailable: 0 };
  const ids = new Set();
  for (const row of data.sources) {
    if (!row || typeof row !== "object" || Array.isArray(row)) return "source_row_malformed";
    if (typeof row.id !== "string" || !row.id.trim()) return "source_row_id_missing";
    if (ids.has(row.id)) return "source_row_id_duplicate";
    ids.add(row.id);
    if (!SOURCE_ROW_STATUSES.includes(row.status)) return "source_row_status_invalid";
    derived[row.status] += 1;
  }
  for (const key of SOURCE_ROW_STATUSES) {
    if (derived[key] !== counts[key]) return "counts_inconsistent";
  }
  return null;
}

function screenerCountsValid(data) {
  const counts = data.counts;
  if (!counts || typeof counts !== "object") return "counts_malformed";
  if (!finiteNonNegInt(counts.accepted_rows) || !finiteNonNegInt(counts.current_unique_tickers)) {
    return "counts_not_nonnegative_integer";
  }
  if (!finiteNonNegInt(counts.rejected_rows)) return "counts_not_nonnegative_integer";
  if (counts.accepted_rows + counts.rejected_rows !== counts.current_unique_tickers) {
    return "counts_inconsistent";
  }
  if (!Array.isArray(data.rows) || data.rows.length !== counts.accepted_rows) return "counts_inconsistent";
  if (Array.isArray(data.rejected) && data.rejected.length !== counts.rejected_rows) {
    return "counts_inconsistent";
  }
  return null;
}

function companyCountsValid(data) {
  if (!finiteNonNegInt(data.quarter_count) || !finiteNonNegInt(data.max_quarters)) {
    return "counts_not_nonnegative_integer";
  }
  if (data.quarter_count > data.max_quarters) return "counts_inconsistent";
  if (!Array.isArray(data.quarters) || data.quarters.length !== data.quarter_count) {
    return "counts_inconsistent";
  }
  return null;
}

function prospectiveCountsValid(data) {
  const keys = [
    "n_consensus_snapshots",
    "n_malformed_snapshots",
    "n_receipt_verified_snapshots",
    "n_events",
    "real_events_stored",
    "days_until_earliest_stored_earnings_date",
    "stored_earnings_on_next_calendar_weekday",
  ];
  for (const key of keys) {
    if (!finiteNonNegInt(data[key])) return "counts_not_nonnegative_integer";
  }
  if (data.n_receipt_verified_snapshots > data.n_consensus_snapshots) return "counts_inconsistent";
  if ("n_provisional_snapshots" in data && data.n_provisional_snapshots != null && !finiteNonNegInt(data.n_provisional_snapshots)) {
    return "counts_not_nonnegative_integer";
  }
  if ("n_legacy_snapshots" in data && data.n_legacy_snapshots != null && !finiteNonNegInt(data.n_legacy_snapshots)) {
    return "counts_not_nonnegative_integer";
  }
  if (
    finiteNonNegInt(data.n_legacy_snapshots) &&
    data.n_legacy_snapshots === data.n_consensus_snapshots &&
    finiteNonNegInt(data.n_receipt_verified_snapshots) &&
    data.n_receipt_verified_snapshots > 0
  ) {
    return "legacy_aliased_to_total";
  }
  if (typeof data.e1_status !== "string" || !data.e1_status.trim()) return "hypothesis_status_missing";
  if (typeof data.m1_status !== "string" || !data.m1_status.trim()) return "hypothesis_status_missing";
  const claimsMeasured =
    claimedMeasured(data.status) || claimedMeasured(data.e1_status) || claimedMeasured(data.m1_status);
  if (claimsMeasured && (data.n_receipt_verified_snapshots === 0 || data.n_events === 0)) {
    return "prospective_measured_inconsistent";
  }
  return null;
}

function repairCountsValid(data) {
  const measured = data.measured;
  if (!measured || typeof measured !== "object") return "counts_malformed";
  if (!finiteNonNegInt(measured.unresolved_cik) || !finiteNonNegInt(measured.missing_bars)) {
    return "counts_not_nonnegative_integer";
  }
  return null;
}

export function classifyOperatorBriefPayload(spec, envelope) {
  if (!spec) return { ok: false, state: "mismatch", reason: "unknown_contract" };
  if (envelope == null) return { ok: false, state: "unavailable", reason: "missing_envelope" };
  if (envelope.ok !== true) {
    return {
      ok: false,
      state: "unavailable",
      reason: String(envelope.error || "unavailable"),
    };
  }
  const data = envelopeData(envelope);
  if (!data) return { ok: false, state: "unavailable", reason: "missing_data" };
  const contract = SOURCE_CONTRACTS[spec.id];
  if (!contract) return { ok: false, state: "mismatch", reason: "unknown_source_contract" };
  if (closedStatus(data.status) || data.ok === false) {
    return { ok: false, state: "unavailable", reason: "closed_or_unavailable_payload" };
  }
  if (typeof data.status !== "string" || !data.status.trim()) {
    return { ok: false, state: "mismatch", reason: "status_missing" };
  }
  if (contract.schema_id && data.schema_id !== contract.schema_id) {
    return { ok: false, state: "mismatch", reason: "schema_mismatch" };
  }
  if (contract.engine_id && data.engine_id !== contract.engine_id) {
    return { ok: false, state: "mismatch", reason: "engine_mismatch" };
  }
  const missing = requireExact(data, contract.exact);
  if (missing) {
    const denied = data[missing] === false || data[missing] === "tenant";
    return {
      ok: false,
      state: denied ? "unavailable" : "mismatch",
      reason: denied ? `denied_${missing}` : `safeguard_${missing}`,
    };
  }
  const forged = rejectTrueEligibilityFlags(data);
  if (forged) {
    return { ok: false, state: "mismatch", reason: `forged_${forged}` };
  }
  if (spec.id === "screener" && data.as_of !== FIXED_AS_OF) {
    return { ok: false, state: "mismatch", reason: "as_of_mismatch" };
  }
  if (spec.id === "company") {
    if (data.as_of !== FIXED_AS_OF || data.ticker !== COMPANY_TICKER) {
      return { ok: false, state: "mismatch", reason: "company_identity_mismatch" };
    }
  }
  if (spec.id === "drivers") {
    if (data.frequency !== DRIVER_FREQUENCY) {
      return { ok: false, state: "mismatch", reason: "driver_frequency_mismatch" };
    }
    if (!data.delivery || data.delivery.view !== "summary") {
      return { ok: false, state: "mismatch", reason: "driver_view_mismatch" };
    }
  }
  if (spec.id === "benchmark" && data.as_of !== FIXED_AS_OF) {
    return { ok: false, state: "mismatch", reason: "as_of_mismatch" };
  }
  const countError =
    spec.id === "alpha"
      ? alphaCountsValid(data)
      : spec.id === "sources"
        ? sourceCountsValid(data)
        : spec.id === "screener"
          ? screenerCountsValid(data)
          : spec.id === "company"
            ? companyCountsValid(data)
            : spec.id === "prospective"
              ? prospectiveCountsValid(data)
              : spec.id === "dataRepair"
                ? repairCountsValid(data)
                : null;
  if (countError) return { ok: false, state: "mismatch", reason: countError };
  return { ok: true, state: "verified", data };
}

function statusKind(raw) {
  const text = String(raw || "").toUpperCase();
  if (!text) return "unknown";
  if (
    text.includes("BLOCK") ||
    text.includes("NOT_QUALIFIED") ||
    text.includes("MISSING") ||
    text === "REJECTED" ||
    text === "DATA_BLOCKED"
  ) {
    return "blocked";
  }
  if (
    text.includes("UNMEASURED") ||
    text.includes("UNKNOWN") ||
    text.includes("PARTIAL") ||
    text.includes("STALE") ||
    text.includes("UNAVAILABLE")
  ) {
    return "unknown";
  }
  if (text === "OK" || text === "VERIFIED" || text === "MEASURED") return "verified";
  return "unknown";
}

function chip(kind, label) {
  return `<span class="ob-chip ob-chip-${htmlText(kind)}">${htmlText(label)}</span>`;
}

function row(label, value, stamp) {
  const stampHtml = stamp
    ? `<time class="ob-stamp" datetime="${htmlText(stamp)}">${htmlText(stamp)}</time>`
    : "";
  return `<div class="ob-row"><dt>${htmlText(label)}</dt><dd>${value}${stampHtml}</dd></div>`;
}

function sourceState(load) {
  if (!load) return { kind: "unknown", label: "Unknown" };
  if (load.state === "loading") return { kind: "unknown", label: "Loading" };
  if (load.state === "slow") return { kind: "unknown", label: "Slow" };
  if (load.state === "mismatch") return { kind: "blocked", label: "Mismatch" };
  if (load.state === "unavailable") return { kind: "blocked", label: "Unavailable" };
  return { kind: "verified", label: "Loaded" };
}

function deepLinkList() {
  return Object.values(OPERATOR_BRIEF_DEEP_LINKS)
    .map(
      (link) =>
        `<button type="button" class="ob-link" data-ob-deeplink="${htmlText(link.section_id)}" data-ob-tab="${htmlText(link.tab)}">${htmlText(link.label)}</button>`,
    )
    .join("");
}

export function resolveOperatorBriefDeepLink(sectionId) {
  const link = Object.values(OPERATOR_BRIEF_DEEP_LINKS).find((row) => row.section_id === sectionId);
  if (!link) return { ok: false, reason: "unsupported_id" };
  return { ok: true, tab: link.tab, section_id: link.section_id, tab_id: link.tab_id };
}

export function focusOperatorBriefSection(doc, sectionId) {
  const node = doc?.getElementById?.(sectionId);
  if (!node) return false;
  if (!node.hasAttribute("tabindex")) node.setAttribute("tabindex", "-1");
  node.focus?.({ preventScroll: false });
  node.scrollIntoView?.({ block: "start" });
  return doc.activeElement === node || node.contains?.(doc.activeElement);
}

export function dispatchOperatorBriefDeepLink(
  sectionId,
  { selectPreviewTab, document: doc, afterRender } = {},
) {
  const resolved = resolveOperatorBriefDeepLink(sectionId);
  if (!resolved.ok) return resolved;
  if (typeof selectPreviewTab !== "function") {
    return { ok: false, reason: "missing_host_callback" };
  }
  selectPreviewTab(resolved.tab, { focus: false, scroll: true });
  const focus = () => focusOperatorBriefSection(doc, resolved.section_id);
  if (typeof afterRender === "function") afterRender(focus);
  else if (typeof doc?.defaultView?.requestAnimationFrame === "function") {
    doc.defaultView.requestAnimationFrame(() => doc.defaultView.requestAnimationFrame(focus));
  } else {
    setTimeout(focus, 0);
  }
  return { ok: true, tab: resolved.tab, section_id: resolved.section_id };
}

function blockerItems(summary) {
  return summary.blockers
    .map(
      (item) =>
        `<li class="ob-blocker" data-ob-kind="${htmlText(item.kind)}">${chip(item.kind, item.kind)} <strong>${htmlText(item.title)}</strong> <span>${htmlText(item.detail)}</span></li>`,
    )
    .join("");
}

function alphaCountDetail(counts) {
  const denom = ALPHA_COUNT_CATEGORIES.reduce((total, key) => total + counts[key], 0);
  return `Rejected ${measuredCount(counts.rejected)} / ${measuredCount(denom)}; data-blocked ${measuredCount(counts.data_blocked)}; future unmeasured ${measuredCount(counts.future_unmeasured)}; diagnostic_not_actionable ${measuredCount(counts.diagnostic_not_actionable)}; unknown ${measuredCount(counts.unknown)}.`;
}

export function summarizeOperatorBrief(loads) {
  const byId = loads || {};
  const alpha = byId.alpha?.classified?.ok ? byId.alpha.classified.data : null;
  const prospective = byId.prospective?.classified?.ok ? byId.prospective.classified.data : null;
  const repair = byId.dataRepair?.classified?.ok ? byId.dataRepair.classified.data : null;
  const sources = byId.sources?.classified?.ok ? byId.sources.classified.data : null;
  const benchmark = byId.benchmark?.classified?.ok ? byId.benchmark.classified.data : null;
  const screener = byId.screener?.classified?.ok ? byId.screener.classified.data : null;
  const company = byId.company?.classified?.ok ? byId.company.classified.data : null;
  const drivers = byId.drivers?.classified?.ok ? byId.drivers.classified.data : null;

  const blockers = [];
  if (prospective) {
    const e1 = measuredStamp(prospective.e1_status);
    const m1 = measuredStamp(prospective.m1_status);
    blockers.push({
      kind: statusKind(prospective.status),
      title: `Prospective E1 ${e1} / M1 ${m1}`,
      detail: `Receipt-verified snapshots ${measuredCount(prospective.n_receipt_verified_snapshots)} / ${measuredCount(prospective.n_consensus_snapshots)} total; provisional unverified ${measuredCount(prospective.n_provisional_snapshots)}; events ${measuredCount(prospective.n_events)}. Status ${measuredStamp(prospective.status)}. UNMEASURED is not a pass.`,
    });
  } else if (byId.prospective && byId.prospective.state !== "loading") {
    blockers.push({
      kind: "blocked",
      title: "Prospective readiness unavailable",
      detail: byId.prospective.reason || "No prospective envelope.",
    });
  }
  if (alpha?.counts) {
    blockers.push({
      kind: "blocked",
      title: "Alpha disposition remains non-actionable",
      detail: alphaCountDetail(alpha.counts),
    });
  }
  if (benchmark) {
    blockers.push({
      kind: statusKind(benchmark.status),
      title: "SPY daily market qualification",
      detail: `${measuredStamp(benchmark.status)}; ${measuredStamp(benchmark.reason)}.`,
    });
  }
  if (repair) {
    blockers.push({
      kind: statusKind(repair.status),
      title: "Data repair readiness",
      detail: `${measuredStamp(repair.status)}; unresolved CIK ${measuredCount(repair.measured?.unresolved_cik)}; missing bars ${measuredCount(repair.measured?.missing_bars)}.`,
    });
  }
  if (sources?.counts) {
    blockers.push({
      kind: statusKind(sources.status),
      title: "Cached source coverage",
      detail: `Stale ${measuredCount(sources.counts.stale)} / ${measuredCount(sources.counts.sources)}; partial ${measuredCount(sources.counts.partial)}; ok ${measuredCount(sources.counts.ok)}. Expected completed session ${measuredStamp(sources.expected_latest_completed_session)}. ${sources.calendar_verified === true ? "Daily-bar freshness is coverage only." : "Older than calendar as-of; calendar unverified."}`,
    });
  }

  const coverage = [];
  if (screener?.counts) {
    coverage.push({
      label: "Screener accepted rows",
      value: `${measuredCount(screener.counts.accepted_rows)} / ${measuredCount(screener.counts.current_unique_tickers)} current unique tickers`,
      stamp: screener.as_of,
      kind: statusKind(screener.status),
      note: `Rejected ${measuredCount(screener.counts.rejected_rows)}; PIT ${measuredStamp(screener.pit_status)}. Not a trade list.`,
    });
  }
  if (company) {
    coverage.push({
      label: "Company history",
      value: `${measuredStamp(company.ticker)} quarters ${measuredCount(company.quarter_count)} / ${measuredCount(company.max_quarters)}`,
      stamp: company.as_of,
      kind: company.pit_certified === true ? "verified" : "unknown",
      note: `Identity ${measuredStamp(company.identity?.status)}; PIT certified ${measuredBool(company.pit_certified)}.`,
    });
  }
  if (drivers) {
    coverage.push({
      label: "Driver study",
      value: `${measuredStamp(drivers.frequency)} ${measuredStamp(drivers.status)}`,
      stamp: drivers.as_of,
      kind: statusKind(drivers.status),
      note: measuredStamp(drivers.finding),
    });
  }
  if (sources?.counts) {
    coverage.push({
      label: "Data sources checked",
      value: `${measuredCount(sources.counts.checked)} / ${measuredCount(sources.counts.sources)}`,
      stamp: sources.checked_at,
      kind: statusKind(sources.status),
      note: `Ok ${measuredCount(sources.counts.ok)}; stale ${measuredCount(sources.counts.stale)}; partial ${measuredCount(sources.counts.partial)}. Expected session ${measuredStamp(sources.expected_latest_completed_session)}. Session freshness is not full data or promotion proof.`,
    });
  }

  const prospectiveRows = [];
  if (prospective) {
    prospectiveRows.push({
      label: "E1 / M1 status",
      value: `${measuredStamp(prospective.e1_status)} / ${measuredStamp(prospective.m1_status)}`,
      stamp: prospective.audited_at,
      kind: statusKind(prospective.e1_status) === "verified" && statusKind(prospective.m1_status) === "verified"
        ? "verified"
        : "unknown",
    });
    prospectiveRows.push({
      label: "Earliest stored earnings date",
      value: measuredStamp(prospective.earliest_stored_earnings_date),
      stamp: prospective.asof_america_new_york,
      kind: "unknown",
    });
    prospectiveRows.push({
      label: "Days until earliest stored earnings date",
      value: measuredCount(prospective.days_until_earliest_stored_earnings_date),
      stamp: prospective.audited_at,
      kind: "unknown",
    });
    prospectiveRows.push({
      label: "Stored earnings on next calendar weekday",
      value: `${measuredCount(prospective.stored_earnings_on_next_calendar_weekday)} on ${measuredStamp(prospective.next_calendar_weekday)}`,
      stamp: prospective.audited_at,
      kind: "unknown",
    });
    prospectiveRows.push({
      label: "Next calendar weekday verified exchange session",
      value: measuredBool(prospective.next_calendar_weekday_is_verified_exchange_session),
      stamp: prospective.audited_at,
      kind:
        prospective.next_calendar_weekday_is_verified_exchange_session === true ? "verified" : "unknown",
    });
  }

  const cutoffs = [];
  if (screener) {
    cutoffs.push({
      label: "Screener as-of",
      value: measuredStamp(screener.as_of),
      stamp: screener.benchmark_close_date,
    });
  }
  if (company) {
    cutoffs.push({
      label: "Company history as-of",
      value: measuredStamp(company.as_of),
      stamp: company.as_of,
    });
  }
  if (benchmark) {
    cutoffs.push({
      label: "Benchmark as-of",
      value: measuredStamp(benchmark.as_of),
      stamp: benchmark.as_of,
    });
  }
  if (drivers) {
    cutoffs.push({
      label: "Driver study as-of",
      value: measuredStamp(drivers.as_of),
      stamp: drivers.as_of,
    });
  }
  if (sources) {
    cutoffs.push({
      label: "Source coverage as-of",
      value: measuredStamp(sources.as_of),
      stamp: sources.checked_at,
    });
    cutoffs.push({
      label: "Expected completed session",
      value: sources.calendar_verified === true
        ? measuredStamp(sources.expected_latest_completed_session)
        : "Older than calendar as-of",
      stamp: sources.calendar_version,
    });
  }
  if (Array.isArray(sources?.sources)) {
    const wanted = ["eodhd_compact", "price_cache_spy", "sec_xbrl_facts", "earnings_cache"];
    for (const id of wanted) {
      const src = sources.sources.find((item) => item && item.id === id);
      if (!src) {
        cutoffs.push({ label: id, value: UNKNOWN, stamp: UNKNOWN });
        continue;
      }
      cutoffs.push({
        label: src.label || id,
        value: `last bar ${measuredStamp(src.last_bar)}; ${measuredStamp(src.status)}; coverage ${measuredStamp(src.coverage_reason || src.reason)}; qualification ${measuredStamp(src.qualification_reason)}`,
        stamp: src.last_check,
      });
    }
  }
  if (prospective) {
    cutoffs.push({
      label: "Prospective ledger updated",
      value: measuredStamp(prospective.ledger_updated_at),
      stamp: prospective.last_capture_at,
    });
    cutoffs.push({
      label: "Prospective audited at",
      value: measuredStamp(prospective.audited_at),
      stamp: prospective.audited_at,
    });
  }
  if (repair) {
    cutoffs.push({
      label: "Data repair as-of",
      value: measuredStamp(repair.as_of),
      stamp: repair.as_of,
    });
  }

  return {
    blockers,
    coverage,
    prospective: prospectiveRows,
    cutoffs,
    loads: byId,
  };
}

export function operatorBriefHtml(state) {
  const status = state?.status || "idle";
  const summary = state?.summary || summarizeOperatorBrief(state?.loads || {});
  const loadRows = OPERATOR_BRIEF_GETS.map((spec) => {
    const load = state?.loads?.[spec.id];
    const chipState = sourceState(load);
    return `<li>${chip(chipState.kind, chipState.label)} ${htmlText(spec.id)}</li>`;
  }).join("");

  const coverageHtml = summary.coverage.length
    ? summary.coverage
        .map(
          (item) =>
            `<article class="ob-card">${chip(item.kind, item.kind)}<h3>${htmlText(item.label)}</h3><p class="ob-measure">${htmlText(item.value)}</p><p class="ob-note">${htmlText(item.note)}</p>${item.stamp ? `<time datetime="${htmlText(item.stamp)}">${htmlText(item.stamp)}</time>` : ""}</article>`,
        )
        .join("")
    : `<p class="ob-empty">Coverage stays ${UNKNOWN} until the matching envelopes load.</p>`;

  const prospectiveHtml = summary.prospective.length
    ? `<dl class="ob-dl">${summary.prospective.map((item) => row(item.label, htmlText(item.value), item.stamp)).join("")}</dl>`
    : `<p class="ob-empty">Upcoming prospective evidence stays ${UNKNOWN} until the readiness envelope loads.</p>`;

  const cutoffHtml = summary.cutoffs.length
    ? `<dl class="ob-dl">${summary.cutoffs.map((item) => row(item.label, htmlText(item.value), item.stamp)).join("")}</dl>`
    : `<p class="ob-empty">Verified cutoffs stay ${UNKNOWN} until source envelopes load.</p>`;

  const blockerHtml = summary.blockers.length
    ? `<ol class="ob-blockers">${blockerItems(summary)}</ol>`
    : `<p class="ob-empty">Research blockers stay ${UNKNOWN} until priority envelopes load.</p>`;

  return `
    <section id="operatorBriefSection" class="ob-root" data-ob-status="${htmlText(status)}" aria-labelledby="operatorBriefHeading">
      <header class="ob-header">
        <p class="ob-kicker">Operator Brief · read-only research preview</p>
        <h2 id="operatorBriefHeading" tabindex="-1">Decision context from stored evidence</h2>
        <p class="ob-lead">Prioritized blockers, measured coverage, upcoming prospective evidence, and verified cutoffs. Research context only. No trade ideas, positions, orders, portfolio marks, performance, or alpha.</p>
        <div class="ob-actions">
          <button type="button" id="operatorBriefRefresh" data-ob-focus="refresh">Refresh stored evidence</button>
          <p id="operatorBriefLive" class="ob-live" role="status" aria-live="polite">${htmlText(state?.live || "Idle")}</p>
        </div>
      </header>
      <nav class="ob-deeplinks" aria-label="Existing research destinations">${deepLinkList()}<button type="button" class="ob-link" data-ob-earnings-calendar="true" data-ob-focus="earnings-calendar">Earnings Calendar</button><button type="button" class="ob-link" data-ob-company-financing="true" data-ob-focus="company-financing">Financing</button></nav>
      ${
        status === "degraded" || status === "slow"
          ? `<p class="ob-banner" role="status">${htmlText(state?.live || status)}</p>`
          : ""
      }
      <section class="ob-block" aria-labelledby="obBlockersHeading">
        <h3 id="obBlockersHeading">Prioritized research blockers</h3>
        ${blockerHtml}
      </section>
      <section class="ob-block" aria-labelledby="obCoverageHeading">
        <h3 id="obCoverageHeading">Genuinely measured coverage</h3>
        <div class="ob-grid">${coverageHtml}</div>
      </section>
      <section class="ob-block" aria-labelledby="obProspectiveHeading">
        <h3 id="obProspectiveHeading">Upcoming prospective evidence</h3>
        ${prospectiveHtml}
      </section>
      <section class="ob-block" aria-labelledby="obCutoffHeading">
        <h3 id="obCutoffHeading">Verified recent data cutoffs</h3>
        ${cutoffHtml}
      </section>
      <details class="ob-loads">
        <summary>Envelope load state</summary>
        <ul>${loadRows}</ul>
      </details>
    </section>
  `;
}

export function captureOperatorBriefFocus(root) {
  const active = root?.ownerDocument?.activeElement;
  if (!active || !root.contains(active)) return null;
  if (active.id) return { id: active.id };
  const focusKey = active.getAttribute("data-ob-focus");
  if (focusKey) return { focusKey };
  const deeplink = active.getAttribute("data-ob-deeplink");
  if (deeplink) return { deeplink };
  return { heading: true };
}

export function restoreOperatorBriefFocus(root, snapshot) {
  if (!root || !snapshot) return;
  let node = null;
  if (snapshot.id) node = root.querySelector(`#${CSS.escape(snapshot.id)}`);
  else if (snapshot.focusKey) node = root.querySelector(`[data-ob-focus="${snapshot.focusKey}"]`);
  else if (snapshot.deeplink) node = root.querySelector(`[data-ob-deeplink="${snapshot.deeplink}"]`);
  if (!node) node = root.querySelector("#operatorBriefHeading");
  node?.focus?.({ preventScroll: true });
}

export function combineAbortSignals(sessionSignal, timeoutMs) {
  const combined = new AbortController();
  const onSessionAbort = () => combined.abort();
  if (!sessionSignal || sessionSignal.aborted) {
    combined.abort();
  } else {
    sessionSignal.addEventListener("abort", onSessionAbort, { once: true });
  }
  const timer = setTimeout(() => combined.abort(), timeoutMs);
  return {
    signal: combined.signal,
    cancel() {
      clearTimeout(timer);
      sessionSignal?.removeEventListener?.("abort", onSessionAbort);
    },
  };
}

function raceTimeout(promise, timeoutMs, signal) {
  return new Promise((resolve, reject) => {
    let settled = false;
    const finish = (fn, value) => {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      signal?.removeEventListener?.("abort", onAbort);
      fn(value);
    };
    const onAbort = () => {
      const err = new Error("timeout_or_aborted");
      err.name = signal?.aborted && timeoutMs >= 0 ? "AbortError" : "AbortError";
      finish(reject, err);
    };
    const timer = setTimeout(() => {
      const err = new Error("timeout");
      err.name = "TimeoutError";
      finish(reject, err);
    }, timeoutMs);
    if (!signal || signal.aborted) {
      onAbort();
      return;
    }
    signal.addEventListener("abort", onAbort, { once: true });
    promise.then(
      (value) => finish(resolve, value),
      (error) => finish(reject, error),
    );
  });
}

async function fetchEnvelope(fetchImpl, spec, signal, timeoutMs) {
  const started = Date.now();
  let parsed;
  try {
    parsed = await raceTimeout(
      (async () => {
        const response = await fetchImpl(spec.path, {
          method: "GET",
          headers: { Accept: "application/json" },
          signal,
          cache: "no-store",
        });
        if (!response || response.ok !== true) {
          return { httpFail: true, status: response?.status || "missing" };
        }
        try {
          return { envelope: await response.json() };
        } catch {
          return { invalidJson: true };
        }
      })(),
      timeoutMs,
      signal,
    );
  } catch (error) {
    throw error;
  }
  const elapsed = Date.now() - started;
  if (parsed?.httpFail) {
    return {
      state: "unavailable",
      reason: `http_${parsed.status}`,
      elapsed,
    };
  }
  if (parsed?.invalidJson) {
    return { state: "mismatch", reason: "invalid_json", elapsed };
  }
  const envelope = parsed?.envelope;
  const classified = classifyOperatorBriefPayload(spec, envelope);
  return {
    state: classified.ok ? (elapsed >= SLOW_MS ? "slow" : "verified") : classified.state,
    reason: classified.reason || null,
    classified,
    elapsed,
  };
}

async function mapPool(items, limit, worker) {
  const out = new Array(items.length);
  let next = 0;
  async function run() {
    while (next < items.length) {
      const index = next;
      next += 1;
      out[index] = await worker(items[index], index);
    }
  }
  const runners = Array.from({ length: Math.min(limit, items.length) }, () => run());
  await Promise.all(runners);
  return out;
}

export function createOperatorBriefSession() {
  let generation = 0;
  let controller = null;
  return {
    begin() {
      generation += 1;
      if (controller) controller.abort();
      controller = new AbortController();
      return { generation, signal: controller.signal };
    },
    isCurrent(token) {
      return token === generation;
    },
    get generation() {
      return generation;
    },
  };
}

export async function loadOperatorBrief({
  fetchImpl,
  session,
  onUpdate,
  slowMs = SLOW_MS,
  timeoutMs = REQUEST_TIMEOUT_MS,
} = {}) {
  if (typeof fetchImpl !== "function") {
    throw new Error("fetchImpl required");
  }
  const active = session || createOperatorBriefSession();
  const { generation, signal } = active.begin();
  const loads = {};
  for (const spec of OPERATOR_BRIEF_GETS) {
    loads[spec.id] = { state: "loading" };
  }
  const emit = (status, live) => {
    if (!active.isCurrent(generation)) return;
    onUpdate?.({
      status,
      live,
      loads: { ...loads },
      summary: summarizeOperatorBrief(loads),
      generation,
    });
  };
  emit("loading", "Loading priority evidence");

  const waves = [1, 2, 3];
  for (const wave of waves) {
    const specs = OPERATOR_BRIEF_GETS.filter((spec) => spec.wave === wave);
    await mapPool(specs, LOAD_CONCURRENCY, async (spec) => {
      if (!active.isCurrent(generation) || signal.aborted) return;
      const slowTimer = setTimeout(() => {
        if (!active.isCurrent(generation)) return;
        if (loads[spec.id]?.state === "loading") {
          loads[spec.id] = { state: "slow", reason: "slow" };
          emit("partial", `${spec.id} is slow`);
        }
      }, slowMs);
      const timeout = combineAbortSignals(signal, timeoutMs);
      try {
        const result = await fetchEnvelope(fetchImpl, spec, timeout.signal, timeoutMs);
        if (!active.isCurrent(generation)) return;
        loads[spec.id] = result;
      } catch (error) {
        if (!active.isCurrent(generation) || signal.aborted) return;
        const aborted = error?.name === "AbortError" || error?.name === "TimeoutError";
        loads[spec.id] = {
          state: "unavailable",
          reason: aborted ? "timeout_or_aborted" : String(error?.message || error),
        };
      } finally {
        timeout.cancel();
        clearTimeout(slowTimer);
      }
      emit("partial", `Loaded ${spec.id}`);
    });
  }

  if (!active.isCurrent(generation)) {
    return { stale: true, generation };
  }
  const failed = Object.values(loads).some((load) =>
    ["unavailable", "mismatch"].includes(load.state),
  );
  const slow = Object.values(loads).some((load) => load.state === "slow");
  const status = failed ? "degraded" : slow ? "slow" : "ready";
  emit(status, failed ? "Some envelopes unavailable or mismatched" : "Stored evidence loaded");
  return { stale: false, generation, loads, status };
}

export function mountOperatorBrief(root, { fetchImpl, selectPreviewTab, afterRender } = {}) {
  if (!root) throw new Error("root required");
  const session = createOperatorBriefSession();
  let state = { status: "idle", live: "Idle", loads: {}, summary: summarizeOperatorBrief({}) };
  const dispatches = [];

  const bindDeepLinks = () => {
    root.querySelectorAll("[data-ob-deeplink]").forEach((node) => {
      node.addEventListener("click", () => {
        const result = dispatchOperatorBriefDeepLink(node.getAttribute("data-ob-deeplink"), {
          selectPreviewTab,
          document: root.ownerDocument,
          afterRender,
        });
        dispatches.push(result);
        const live = root.querySelector("#operatorBriefLive");
        if (!result.ok && live) live.textContent = result.reason;
      });
    });
  };

  const render = (next, { preserveFocus = true } = {}) => {
    const snapshot = preserveFocus ? captureOperatorBriefFocus(root) : null;
    state = next;
    root.innerHTML = operatorBriefHtml(state);
    restoreOperatorBriefFocus(root, snapshot);
    root.querySelector("#operatorBriefRefresh")?.addEventListener("click", () => {
      void refresh();
    });
    root.querySelector("[data-ob-earnings-calendar]")?.addEventListener("click", () => {
      document.dispatchEvent(new CustomEvent("cio_earnings_calendar_open"));
    });
    root.querySelector("[data-ob-company-financing]")?.addEventListener("click", () => {
      document.dispatchEvent(new CustomEvent("cio_company_financing_open"));
    });
    bindDeepLinks();
  };

  const refresh = async () => {
    await loadOperatorBrief({
      fetchImpl: fetchImpl || ((path, init) => fetch(path, init)),
      session,
      onUpdate: (next) => render(next),
    });
  };

  render(state, { preserveFocus: false });
  return {
    refresh,
    getState: () => state,
    session,
    dispatches,
    dispatchDeepLink: (sectionId) =>
      dispatchOperatorBriefDeepLink(sectionId, {
        selectPreviewTab,
        document: root.ownerDocument,
        afterRender,
      }),
  };
}
