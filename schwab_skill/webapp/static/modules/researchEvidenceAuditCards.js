/**
 * Locked research-evidence audit cards.
 * Pure HTML plus a retry binder. No fetch, no fabricated metrics, no orders.
 *
 * Host integration (do not edit consumers in this file):
 *   import {
 *     RESEARCH_EVIDENCE_AUDIT_CSS_HREF,
 *     industryLockedComparisonHtml,
 *     dataRepairReadinessHtml,
 *     prospectiveReadinessAuditHtml,
 *     unwrapResearchDeskEvidence,
 *     bindResearchEvidenceAuditCards,
 *   } from "./modules/researchEvidenceAuditCards.js";
 *
 * Expected ApiResponse.data schemas:
 *   industry_total_return_evidence_v1
 *   research_data_repair_readiness_v1
 *   edge_prospective_readiness_audit_v1
 *
 * These cards are diagnostics. They are not qualification, not promotion,
 * and not alpha. Missing counts stay Unknown. A stored zero stays zero.
 */

import { escapeHtml } from "./format.js";
import {
  classifyIndustryTotalReturnStatus,
  industryTotalReturnEvidenceHtml,
} from "./industryTotalReturnEvidence.js";

export const RESEARCH_EVIDENCE_AUDIT_CSS_HREF = "/static/researchEvidenceAuditCards.css";
export const INDUSTRY_EVIDENCE_SCHEMA_ID = "industry_total_return_evidence_v1";
export const DATA_REPAIR_SCHEMA_ID = "research_data_repair_readiness_v1";
export const PROSPECTIVE_AUDIT_SCHEMA_ID = "edge_prospective_readiness_audit_v1";
export const EVIDENCE_GET_PATHS = Object.freeze({
  industry: "/api/research-desk/industry-total-return-evidence",
  dataRepair: "/api/research-desk/data-repair-readiness",
  prospective: "/api/research-desk/prospective-readiness-audit",
});
export const MAX_EVIDENCE_RETRIES = 2;

const UNKNOWN = "Unknown";
const ABS_PATH_RE = /(?:[A-Za-z]:[\\/]|\\\\|\/(?:Users|home|tmp|var|opt)\/)[^\s"'<>]*/g;
const FORBIDDEN_KEYS = Object.freeze([
  "estimate_eps",
  "estimate_revenue",
  "actual_eps",
  "consensus_eps",
  "updated_estimate_eps",
  "calendar_row",
  "epsEstimate",
  "epsActual",
  "revenueEstimate",
  "revenueActual",
  "api_key",
  "token",
  "password",
  "secret",
  "authorization",
]);
const AUTHORIZATION_OPERATOR = "operator";
const AUTHORIZATION_NOT_AUTHORIZED = "not_authorized";
const DATA_REPAIR_DIMENSIONS = Object.freeze([
  "identity",
  "pit_membership",
  "delistings_terminal",
  "corporate_actions",
  "benchmark",
  "independent_price_sources",
]);

function isPlainObject(value) {
  return Boolean(value) && typeof value === "object" && !Array.isArray(value);
}

export function measuredNumber(value) {
  if (typeof value === "number") return Number.isFinite(value) ? value : null;
  if (typeof value !== "string") return null;
  const raw = value.trim();
  if (!raw || !/^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:e[+-]?\d+)?$/i.test(raw)) return null;
  const number = Number(raw);
  return Number.isFinite(number) ? number : null;
}

export function measuredInteger(value) {
  if (typeof value === "boolean" || (value && typeof value === "object")) return null;
  if (typeof value === "string" && !/^-?\d+$/.test(value.trim())) return null;
  const number = measuredNumber(value);
  if (number == null || !Number.isSafeInteger(number)) return null;
  return number;
}

export function formatCount(value) {
  const number = measuredInteger(value);
  return number == null ? UNKNOWN : String(number);
}

export function formatNonNegCount(value) {
  if (typeof value === "boolean") return UNKNOWN;
  const number = measuredInteger(value);
  if (number == null || number < 0) return UNKNOWN;
  return String(number);
}

export function redactUnsafeText(value) {
  const text = String(value ?? "");
  return text.replace(ABS_PATH_RE, "[redacted-path]");
}

export function safeDisplay(value, fallback = UNKNOWN) {
  if (value === null || value === undefined || value === "") return fallback;
  if (typeof value === "boolean") return value ? "true" : "false";
  if (typeof value === "number") return Number.isFinite(value) ? String(value) : fallback;
  return redactUnsafeText(value);
}

export function operatorAuthSuccess(payload) {
  return (
    isPlainObject(payload) &&
    payload.audience === "operator" &&
    payload.authorized === true &&
    payload.authorization === AUTHORIZATION_OPERATOR
  );
}

function rootAuthorizationAllowed(root, value) {
  if (value !== AUTHORIZATION_OPERATOR && value !== AUTHORIZATION_NOT_AUTHORIZED) return false;
  const audience = typeof root?.audience === "string" ? root.audience.trim().toLowerCase() : "";
  if (value === AUTHORIZATION_OPERATOR) {
    return audience === "operator" && root.authorized === true;
  }
  return root.authorized === false && (audience === "tenant" || audience === "operator");
}

function containsForbidden(value, depth = 0, root = value) {
  if (depth > 8 || value == null) return false;
  if (Array.isArray(value)) return value.some((item) => containsForbidden(item, depth + 1, root));
  if (!isPlainObject(value)) return false;
  for (const [key, item] of Object.entries(value)) {
    if (key === "authorization") {
      if (depth !== 0 || value !== root || !rootAuthorizationAllowed(root, item)) return true;
      continue;
    }
    if (FORBIDDEN_KEYS.includes(key)) return true;
    if (containsForbidden(item, depth + 1, root)) return true;
  }
  return false;
}

function tenantReason(payload) {
  const reason = String(payload?.reason || payload?.error || payload?.detail || "").trim();
  const audience = String(payload?.audience || "").trim().toLowerCase();
  if (payload?.authorized === false && audience === "tenant") return reason || "tenant_access_denied";
  if (reason === "tenant_access_denied" || reason === "tenant_fail_closed" || reason === "invalid_audience") {
    return reason;
  }
  if (audience === "tenant" && (payload?.status === "rejected" || payload?.status === "FAIL_CLOSED")) {
    return reason || "tenant_fail_closed";
  }
  return "";
}

/** Unwrap ApiResponse `{ ok, data }` or a bare payload. Fail closed on missing data. */
export function unwrapResearchDeskEvidence(out) {
  if (out == null) {
    return { ok: false, payload: null, reason: "missing_response", status: "unknown" };
  }
  if (!isPlainObject(out)) {
    return { ok: false, payload: null, reason: "invalid_response", status: "invalid" };
  }
  if (out.ok === false) {
    const nested = isPlainObject(out.data) ? out.data : null;
    return {
      ok: false,
      payload: nested,
      reason: redactUnsafeText(out.user_message || out.error || nested?.reason || "Request failed."),
      status: Number(out.status) === 403 || Number(out.status) === 401 ? "rejected" : "unavailable",
      httpStatus: measuredInteger(out.status),
    };
  }
  let payload = out;
  if (out.ok === true || Object.prototype.hasOwnProperty.call(out, "data")) {
    payload = out.data;
  }
  if (isPlainObject(payload) && isPlainObject(payload.data) && payload.schema_id == null && payload.data.schema_id) {
    payload = payload.data;
  }
  if (!isPlainObject(payload)) {
    return { ok: false, payload: null, reason: "missing_api_response_data", status: "unknown" };
  }
  if (containsForbidden(payload)) {
    return { ok: false, payload: null, reason: "forbidden_raw_estimate_or_secret_field", status: "invalid" };
  }
  return { ok: true, payload, reason: null, status: "ok" };
}

export function shouldApplyEvidenceLoad(requestGen, currentGen) {
  return measuredInteger(requestGen) != null && requestGen === currentGen;
}

export function evidenceRetryAllowed(httpStatus, attempt, maxRetries = MAX_EVIDENCE_RETRIES) {
  const tries = measuredInteger(attempt);
  const cap = measuredInteger(maxRetries);
  if (tries == null || cap == null || tries > cap) return false;
  const status = measuredInteger(httpStatus);
  if (status === 401 || status === 403 || status === 404) return false;
  return true;
}

function toneForStatus(status) {
  const key = String(status || "").trim();
  if (!key || key === "unknown" || key === "unavailable" || key === "loading") return "unknown";
  if (
    key === "ok" ||
    key === "MET" ||
    key === "diagnostic_not_qualified_no_promotion"
  ) {
    return key === "diagnostic_not_qualified_no_promotion" ? "bad" : "ok";
  }
  if (
    key === "UNMEASURED" ||
    key === "PARTIAL" ||
    key === "CANDIDATE_ONLY" ||
    key === "NOT_QUALIFIED" ||
    key === "NOT_CERTIFIED"
  ) {
    return key === "NOT_QUALIFIED" || key === "NOT_CERTIFIED" ? "bad" : "warn";
  }
  if (
    key === "MISSING" ||
    key === "FAIL_CLOSED" ||
    key === "BLOCKED_NOT_QUALIFIED" ||
    key === "rejected" ||
    key === "invalid" ||
    key === "error"
  ) {
    return "bad";
  }
  return "unknown";
}

function banner(text, tone) {
  return `<p class="reac-banner reac-tone-${escapeHtml(tone)}" role="${tone === "bad" ? "alert" : "status"}">${escapeHtml(
    redactUnsafeText(text),
  )}</p>`;
}

function kpi(label, value, tone = "unknown") {
  return `<article class="reac-kpi reac-tone-${escapeHtml(tone)}"><span>${escapeHtml(label)}</span><strong class="mono-nums">${escapeHtml(
    safeDisplay(value),
  )}</strong></article>`;
}

function provenanceHtml(lines) {
  const rows = (Array.isArray(lines) ? lines : [])
    .map((line) => `<li>${escapeHtml(redactUnsafeText(line))}</li>`)
    .join("");
  return `<section class="reac-provenance">
    <h4>Provenance</h4>
    <ul>${rows || `<li>${UNKNOWN}</li>`}</ul>
  </section>`;
}

function failClosedCard({ kind, schema, status, reason, heading, retryKey }) {
  const tone = toneForStatus(status);
  return `<section class="reac" data-reac-kind="${escapeHtml(kind)}" data-reac-status="${escapeHtml(
    status,
  )}" data-reac-schema="${escapeHtml(schema)}" data-reac-tone="${escapeHtml(tone)}" data-reac-promotion="false">
    <p class="reac-kicker">Locked research diagnostic</p>
    <h3>${escapeHtml(heading)}</h3>
    ${banner(reason || "Evidence failed closed. Missing metrics stay Unknown.", tone)}
    <p class="reac-limits">Not qualification. Not promotion. Not alpha. Tenant and missing payloads stay closed.</p>
    ${
      retryKey
        ? `<button type="button" class="btn small secondary" data-reac-retry="${escapeHtml(retryKey)}">Retry diagnostic</button>`
        : ""
    }
  </section>`;
}

export function evidenceLoadingHtml(kind, heading) {
  return `<section class="reac" data-reac-kind="${escapeHtml(kind)}" data-reac-status="loading" data-reac-tone="unknown" data-reac-promotion="false">
    <p class="reac-kicker">Locked research diagnostic</p>
    <h3>${escapeHtml(heading)}</h3>
    <p class="reac-banner reac-tone-unknown" role="status">Loading stored diagnostic. Missing values stay Unknown.</p>
  </section>`;
}

export function classifyDataRepairStatus(payload) {
  if (payload == null) return "unknown";
  if (!isPlainObject(payload)) return "invalid";
  if (containsForbidden(payload)) return "invalid";
  if (payload.schema_id !== DATA_REPAIR_SCHEMA_ID) return "invalid";
  if (tenantReason(payload)) return "rejected";
  if (payload.can_promote === true) return "invalid";
  if (payload.qualification && payload.qualification !== "NOT_CERTIFIED") return "invalid";
  if (payload.status === "FAIL_CLOSED") return "unavailable";
  if (payload.status === "BLOCKED_NOT_QUALIFIED") return "error";
  if (!operatorAuthSuccess(payload)) return "invalid";
  if (payload.status === "NOT_QUALIFIED" && payload.can_promote === false) return "ok";
  if (payload.status === "CANDIDATE_ONLY") return "ok";
  return "unknown";
}

export function classifyProspectiveAuditStatus(payload) {
  if (payload == null) return "unknown";
  if (!isPlainObject(payload)) return "invalid";
  if (containsForbidden(payload)) return "invalid";
  if (payload.schema_id !== PROSPECTIVE_AUDIT_SCHEMA_ID) return "invalid";
  if (tenantReason(payload)) return "rejected";
  if (payload.promotion === true || payload.returns_scored === true) return "invalid";
  if (payload.status === "unavailable" || payload.status === "missing") return "unavailable";
  if (!operatorAuthSuccess(payload)) return "invalid";
  if (payload.status === "invalid") return "invalid";
  const total = measuredInteger(payload.n_consensus_snapshots);
  const verified = measuredInteger(payload.n_receipt_verified_snapshots);
  if (typeof payload.n_consensus_snapshots === "boolean" || typeof payload.n_receipt_verified_snapshots === "boolean") {
    return "invalid";
  }
  if (total != null && total < 0) return "invalid";
  if (verified != null && verified < 0) return "invalid";
  if (total != null && verified != null && verified > total) return "invalid";
  if (payload.status === "UNMEASURED" && payload.promotion === false) return "ok";
  return "unknown";
}

function matrixRows(payload) {
  const rows = Array.isArray(payload?.acceptance_matrix) ? payload.acceptance_matrix : [];
  return rows.filter((row) => isPlainObject(row));
}

function countTone(value) {
  return measuredInteger(value) == null ? "unknown" : "warn";
}

function countToneNonNeg(value) {
  return formatNonNegCount(value) === UNKNOWN ? "unknown" : "warn";
}

export function industryLockedComparisonHtml(payload, { retryKey = "industry" } = {}) {
  const heading = "Locked 88-month cash-versus-price comparison";
  if (payload == null) {
    return failClosedCard({
      kind: "industry",
      schema: INDUSTRY_EVIDENCE_SCHEMA_ID,
      status: "unknown",
      reason: "No locked total-return diagnostic is stored.",
      heading,
      retryKey,
    });
  }
  if (containsForbidden(payload)) {
    return failClosedCard({
      kind: "industry",
      schema: INDUSTRY_EVIDENCE_SCHEMA_ID,
      status: "invalid",
      reason: "forbidden_raw_estimate_or_secret_field",
      heading,
      retryKey,
    });
  }
  const classified = classifyIndustryTotalReturnStatus(payload);
  const status = classified === "ok" && !operatorAuthSuccess(payload) ? "invalid" : classified;
  const inner = industryTotalReturnEvidenceHtml(
    status === "ok"
      ? payload
      : {
          schema_id: INDUSTRY_EVIDENCE_SCHEMA_ID,
          ok: false,
          status: status === "rejected" ? "rejected" : status === "unavailable" ? "unavailable" : "invalid",
          reason: payload.reason || (status === "rejected" ? "tenant_access_denied" : "operator_authorization_required"),
          authorized: false,
          audience: payload.audience,
          promotion: false,
          profitability_claim: false,
          qualification: false,
          alpha_claim: false,
          research_only: true,
        },
  );
  const tone = status === "ok" ? "bad" : toneForStatus(status);
  const matched = isPlainObject(payload?.matched) ? payload.matched : {};
  const ordered = formatCount(matched.ordered_book_list_changes ?? matched.changed_books);
  const membership = formatCount(matched.membership_or_weight_changes);
  const orderOnly = Array.isArray(matched.order_only_holding_dates) ? matched.order_only_holding_dates.length : null;
  return `<section class="reac reac-industry" data-reac-kind="industry" data-reac-status="${escapeHtml(
    status,
  )}" data-reac-schema="${escapeHtml(INDUSTRY_EVIDENCE_SCHEMA_ID)}" data-reac-tone="${escapeHtml(
    tone,
  )}" data-reac-promotion="false" data-reac-independent-query="true">
    <p class="reac-kicker">Separate locked comparison</p>
    <h3>${escapeHtml(heading)}</h3>
    <p class="reac-lead">This card stays visible on the Industry panel even when no industry query has been run. It does not follow the current form.</p>
    ${
      status === "ok"
        ? `<div class="reac-kpis">
            ${kpi("Ordered ranked-book list changes", ordered, "bad")}
            ${kpi("Target-weight or membership changes", membership, "bad")}
            ${kpi("Order-only months", orderOnly, "warn")}
          </div>
          <p>${escapeHtml(ordered)} ranked-book list changes are not ${escapeHtml(
            membership,
          )} membership changes. Order-only months: ${escapeHtml(
            orderOnly == null ? UNKNOWN : String(orderOnly),
          )}. This is a failed matched diagnostic.</p>`
        : ""
    }
    ${inner}
    ${provenanceHtml([
      "Source: GET /api/research-desk/industry-total-return-evidence",
      `Schema: ${INDUSTRY_EVIDENCE_SCHEMA_ID}`,
      "Locked artifact label: locked_sector_total_return_20261229",
      "The earlier 178-month price-only Industry baseline is a separate period.",
    ])}
    <p class="reac-limits">Not qualification. Not promotion. Not alpha.</p>
    ${
      status !== "ok"
        ? `<button type="button" class="btn small secondary" data-reac-retry="${escapeHtml(retryKey)}">Retry diagnostic</button>`
        : ""
    }
  </section>`;
}

export function dataRepairReadinessHtml(payload, { retryKey = "repair" } = {}) {
  const heading = "Dataset repair acceptance matrix";
  const status = classifyDataRepairStatus(payload);
  if (status !== "ok") {
    const reason =
      status === "rejected"
        ? tenantReason(payload) || "tenant_fail_closed"
        : (isPlainObject(payload) && (payload.reason || payload.status)) ||
          (status === "unknown" ? "No dataset-repair diagnostic is stored." : "Dataset-repair diagnostic failed closed.");
    return failClosedCard({
      kind: "repair",
      schema: DATA_REPAIR_SCHEMA_ID,
      status,
      reason,
      heading,
      retryKey,
    });
  }
  const measured = isPlainObject(payload.measured) ? payload.measured : {};
  const hashes = isPlainObject(payload.hash_checks) ? payload.hash_checks : {};
  const rows = matrixRows(payload);
  const body = DATA_REPAIR_DIMENSIONS.map((dimension) => {
    const row = rows.find((item) => item.dimension === dimension) || {};
    const rowStatus = safeDisplay(row.status, UNKNOWN);
    const tone = toneForStatus(row.status);
    return `<tr data-reac-dimension="${escapeHtml(dimension)}" data-reac-tone="${escapeHtml(tone)}">
      <th scope="row">${escapeHtml(dimension)}</th>
      <td>${escapeHtml(rowStatus)}</td>
      <td class="mono-nums">${escapeHtml(formatCount(row.frozen_count))}</td>
      <td class="mono-nums">${escapeHtml(formatCount(row.candidate_count))}</td>
      <td>${escapeHtml(row.certified === true ? "true" : "false")}</td>
      <td>${escapeHtml(safeDisplay(row.blocker))}</td>
    </tr>`;
  }).join("");
  const blockers = Array.isArray(payload.blockers) ? payload.blockers : [];
  return `<section class="reac reac-repair" data-reac-kind="repair" data-reac-status="${escapeHtml(
    status,
  )}" data-reac-schema="${escapeHtml(DATA_REPAIR_SCHEMA_ID)}" data-reac-tone="bad" data-reac-promotion="false">
    <p class="reac-kicker">Data Sources diagnostic</p>
    <h3>${escapeHtml(heading)}</h3>
    ${banner("Candidate repairs are not certified data. Qualification stays NOT_CERTIFIED. Promotion stays false.", "bad")}
    <div class="reac-kpis">
      ${kpi("Status", payload.status, "bad")}
      ${kpi("Qualification", payload.qualification || "NOT_CERTIFIED", "bad")}
      ${kpi("Frozen membership rows", formatCount(measured.frozen_membership_rows), countTone(measured.frozen_membership_rows))}
      ${kpi("Candidate V2 rows", formatCount(measured.candidate_v2_rows), countTone(measured.candidate_v2_rows))}
      ${kpi("Frozen blank starts", formatCount(measured.frozen_blank_start), countTone(measured.frozen_blank_start))}
      ${kpi("Candidate V2 blank starts", formatCount(measured.candidate_v2_blank_start), countTone(measured.candidate_v2_blank_start))}
      ${kpi("Unresolved CIK", formatCount(measured.unresolved_cik), countTone(measured.unresolved_cik))}
      ${kpi("Members without compact bars", formatCount(measured.missing_bars), countTone(measured.missing_bars))}
      ${kpi("Hash checks passed", formatCount(hashes.passed), measuredInteger(hashes.passed) == null ? "unknown" : "ok")}
    </div>
    <div class="reac-table-wrap" tabindex="0" role="region" aria-label="Frozen versus candidate counts">
      <table class="reac-table">
        <caption>Frozen versus candidate counts. Missing stays Unknown, not zero.</caption>
        <thead>
          <tr><th scope="col">Dimension</th><th scope="col">Status</th><th scope="col">Frozen</th><th scope="col">Candidate</th><th scope="col">Certified</th><th scope="col">Blocker</th></tr>
        </thead>
        <tbody>${body}</tbody>
      </table>
    </div>
    <section class="reac-blockers">
      <h4>Blockers</h4>
      ${
        blockers.length
          ? `<ul>${blockers.map((item) => `<li>${escapeHtml(safeDisplay(item))}</li>`).join("")}</ul>`
          : `<p>${UNKNOWN}</p>`
      }
    </section>
    ${provenanceHtml([
      "Source: GET /api/research-desk/data-repair-readiness",
      `Schema: ${DATA_REPAIR_SCHEMA_ID}`,
      `As of: ${safeDisplay(payload.as_of)}`,
      "Absolute receipt paths are omitted. Candidate V2 / price / SPY repairs stay quarantined.",
    ])}
    <p class="reac-limits">Not qualification. Not promotion. Not certified production data.</p>
  </section>`;
}

function prerequisiteRows(payload) {
  const rows = Array.isArray(payload?.prerequisites) ? payload.prerequisites : [];
  return rows.filter((row) => isPlainObject(row));
}

export function prospectiveReadinessAuditHtml(payload, { retryKey = "prospective" } = {}) {
  const heading = "Prospective snapshot and readiness audit";
  const status = classifyProspectiveAuditStatus(payload);
  if (status !== "ok") {
    const reason =
      status === "rejected"
        ? tenantReason(payload) || "tenant_access_denied"
        : (isPlainObject(payload) && (payload.reason || payload.note || payload.status)) ||
          (status === "unknown"
            ? "No prospective readiness audit is stored."
            : "Prospective readiness audit failed closed.");
    return failClosedCard({
      kind: "prospective",
      schema: PROSPECTIVE_AUDIT_SCHEMA_ID,
      status,
      reason,
      heading,
      retryKey,
    });
  }
  const observations = payload.n_event_observations;
  const horizons = payload.n_completed_horizons;
  const prereq = prerequisiteRows(payload)
    .map((row) => {
      const tone = toneForStatus(row.status);
      return `<tr data-reac-prereq="${escapeHtml(safeDisplay(row.id, ""))}" data-reac-tone="${escapeHtml(tone)}">
        <th scope="row">${escapeHtml(safeDisplay(row.id))}</th>
        <td>${escapeHtml(safeDisplay(row.status))}</td>
        <td>${escapeHtml(row.met === true ? "true" : row.met === false ? "false" : UNKNOWN)}</td>
      </tr>`;
    })
    .join("");
  const failures = Array.isArray(payload.actionable_failure_modes) ? payload.actionable_failure_modes : [];
  return `<section class="reac reac-prospective" data-reac-kind="prospective" data-reac-status="${escapeHtml(
    status,
  )}" data-reac-schema="${escapeHtml(PROSPECTIVE_AUDIT_SCHEMA_ID)}" data-reac-tone="warn" data-reac-promotion="false">
    <p class="reac-kicker">Edge diagnostic</p>
    <h3>${escapeHtml(heading)}</h3>
    ${banner("UNMEASURED is not a pass. Stored hashed snapshots are not measured E1/M1 evidence. Promotion stays false.", "warn")}
    <div class="reac-kpis">
      ${kpi("Total snapshots", formatNonNegCount(payload.n_consensus_snapshots), countToneNonNeg(payload.n_consensus_snapshots))}
      ${kpi("Receipt-verified snapshots", formatNonNegCount(payload.n_receipt_verified_snapshots), countToneNonNeg(payload.n_receipt_verified_snapshots))}
      ${kpi("Provisional unverified snapshots", formatNonNegCount(payload.n_provisional_snapshots), countToneNonNeg(payload.n_provisional_snapshots))}
      ${kpi("Malformed snapshots", formatNonNegCount(payload.n_malformed_snapshots), countToneNonNeg(payload.n_malformed_snapshots))}
      ${kpi("Announced events", formatNonNegCount(payload.n_events), countToneNonNeg(payload.n_events))}
      ${kpi("Event observations", observations == null ? UNKNOWN : formatCount(observations), observations == null ? "unknown" : countTone(observations))}
      ${kpi("Completed horizons", horizons == null ? UNKNOWN : formatCount(horizons), horizons == null ? "unknown" : countTone(horizons))}
      ${kpi("Earliest stored earnings date", payload.earliest_stored_earnings_date || UNKNOWN, payload.earliest_stored_earnings_date ? "warn" : "unknown")}
      ${kpi("E1", payload.e1_status || UNKNOWN, toneForStatus(payload.e1_status))}
      ${kpi("M1", payload.m1_status || UNKNOWN, toneForStatus(payload.m1_status))}
      ${kpi("Maturity", horizons == null ? UNKNOWN : formatCount(horizons), "unknown")}
    </div>
    <p>Actual stored recount from this audit: ${escapeHtml(formatNonNegCount(payload.n_consensus_snapshots))} total / ${escapeHtml(
      formatNonNegCount(payload.n_receipt_verified_snapshots),
    )} receipt-verified / ${escapeHtml(formatNonNegCount(payload.n_provisional_snapshots))} provisional unverified / ${escapeHtml(
      formatNonNegCount(payload.n_events),
    )} events. Malformed snapshots stay ${escapeHtml(formatNonNegCount(payload.n_malformed_snapshots))}. Earliest stored earnings date ${escapeHtml(
      safeDisplay(payload.earliest_stored_earnings_date),
    )}. Maturity stays ${escapeHtml(horizons == null ? UNKNOWN : formatCount(horizons))} until genuine post-lock events have observed bars.</p>
    <div class="reac-table-wrap" tabindex="0" role="region" aria-label="Prerequisite verdicts">
      <table class="reac-table">
        <caption>Prerequisite verdicts. Missing stays missing.</caption>
        <thead><tr><th scope="col">Prerequisite</th><th scope="col">Status</th><th scope="col">Met</th></tr></thead>
        <tbody>${prereq || `<tr><td colspan="3">${UNKNOWN}</td></tr>`}</tbody>
      </table>
    </div>
    <section class="reac-blockers">
      <h4>Actionable gaps</h4>
      ${
        failures.length
          ? `<ul>${failures
              .map((row) =>
                isPlainObject(row)
                  ? `<li>${escapeHtml(safeDisplay(row.prerequisite))}: ${escapeHtml(safeDisplay(row.gap))} (${escapeHtml(
                      safeDisplay(row.status),
                    )})</li>`
                  : `<li>${escapeHtml(safeDisplay(row))}</li>`,
              )
              .join("")}</ul>`
          : `<p>${UNKNOWN}</p>`
      }
    </section>
    ${provenanceHtml([
      "Source: GET /api/research-desk/prospective-readiness-audit",
      `Schema: ${PROSPECTIVE_AUDIT_SCHEMA_ID}`,
      `Parent lock: ${safeDisplay(payload.parent_locked_at)}`,
      `Evidence ledger SHA-256: ${safeDisplay(payload.evidence_ledger_sha256)}`,
      `Preregistration SHA-256: ${safeDisplay(payload.preregistration_sha256)}`,
      "Raw consensus estimates are omitted. Missing event_observations stay Unknown, not zero.",
    ])}
    <p class="reac-limits">${escapeHtml(safeDisplay(payload.note, "Read-only research diagnostic. No promotion."))}</p>
  </section>`;
}

export function bindResearchEvidenceAuditCards(host, handlers = {}) {
  if (!host || typeof host.addEventListener !== "function") return function unbind() {};
  const onClick = (event) => {
    const target = event?.target;
    if (!target || typeof target.closest !== "function") return;
    const retry = target.closest("[data-reac-retry]");
    if (retry && typeof handlers.onRetry === "function") {
      handlers.onRetry(retry.getAttribute("data-reac-retry") || "");
    }
  };
  host.addEventListener("click", onClick);
  return function unbind() {
    if (typeof host.removeEventListener === "function") host.removeEventListener("click", onClick);
  };
}
