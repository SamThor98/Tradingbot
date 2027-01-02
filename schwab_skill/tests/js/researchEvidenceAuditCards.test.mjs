/**
 * Locked research-evidence audit cards.
 * Actual stored payloads only. No network, no dashboard reload, no data mutation.
 */

import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import {
  DATA_REPAIR_SCHEMA_ID,
  EVIDENCE_GET_PATHS,
  INDUSTRY_EVIDENCE_SCHEMA_ID,
  MAX_EVIDENCE_RETRIES,
  PROSPECTIVE_AUDIT_SCHEMA_ID,
  bindResearchEvidenceAuditCards,
  classifyDataRepairStatus,
  classifyProspectiveAuditStatus,
  dataRepairReadinessHtml,
  evidenceRetryAllowed,
  formatCount,
  industryLockedComparisonHtml,
  operatorAuthSuccess,
  prospectiveReadinessAuditHtml,
  redactUnsafeText,
  shouldApplyEvidenceLoad,
  unwrapResearchDeskEvidence,
} from "../../webapp/static/modules/researchEvidenceAuditCards.js";

const MODULE_SRC = readFileSync(
  new URL("../../webapp/static/modules/researchEvidenceAuditCards.js", import.meta.url),
  "utf8",
);
const PANEL_SRC = readFileSync(new URL("../../webapp/static/panels/researchDesk.js", import.meta.url), "utf8");
const CSS_SRC = readFileSync(new URL("../../webapp/static/researchEvidenceAuditCards.css", import.meta.url), "utf8");
const FIXTURE_SRC = readFileSync(
  new URL("./fixtures/researchEvidenceAuditCards.fixture.html", import.meta.url),
  "utf8",
);
const ENVELOPES = JSON.parse(
  readFileSync(
    new URL(
      "../fixtures/js_envelopes/report89_research_evidence_audit/report88_complete_api_envelopes.json",
      import.meta.url,
    ),
    "utf8",
  ),
);
const ITRE = ENVELOPES.operator_industry.data;
const REPAIR = ENVELOPES.operator_repair.data;
const AUDIT = ENVELOPES.operator_prospective.data;
const TENANT_ITRE = ENVELOPES.tenant_industry.data;
const TENANT_REPAIR = ENVELOPES.tenant_repair.data;
const TENANT_AUDIT = ENVELOPES.tenant_prospective.data;

test("unwrap reads complete ApiResponse.data envelopes that include the authorization enum", () => {
  for (const envelope of [ENVELOPES.operator_industry, ENVELOPES.operator_repair, ENVELOPES.operator_prospective]) {
    assert.equal(envelope.ok, true);
    assert.equal(envelope.data.authorization, "operator");
    assert.equal(envelope.data.audience, "operator");
    assert.equal(envelope.data.authorized, true);
    const wrapped = unwrapResearchDeskEvidence(envelope);
    assert.equal(wrapped.ok, true, wrapped.reason);
    assert.equal(wrapped.payload.authorization, "operator");
    assert.equal(operatorAuthSuccess(wrapped.payload), true);
  }
  assert.equal(unwrapResearchDeskEvidence(ENVELOPES.operator_industry).payload.schema_id, INDUSTRY_EVIDENCE_SCHEMA_ID);
  assert.equal(unwrapResearchDeskEvidence(ENVELOPES.operator_repair).payload.schema_id, DATA_REPAIR_SCHEMA_ID);
  assert.equal(unwrapResearchDeskEvidence(ENVELOPES.operator_prospective).payload.schema_id, PROSPECTIVE_AUDIT_SCHEMA_ID);

  const missing = unwrapResearchDeskEvidence({ ok: true, data: null });
  assert.equal(missing.ok, false);
  assert.equal(missing.reason, "missing_api_response_data");

  const failed = unwrapResearchDeskEvidence({ ok: false, error: "HTTP 404", status: 404 });
  assert.equal(failed.ok, false);
  assert.equal(failed.status, "unavailable");

  const forbidden = unwrapResearchDeskEvidence({
    ok: true,
    data: { schema_id: PROSPECTIVE_AUDIT_SCHEMA_ID, estimate_eps: 1.23, promotion: false, status: "UNMEASURED" },
  });
  assert.equal(forbidden.ok, false);
  assert.equal(forbidden.reason, "forbidden_raw_estimate_or_secret_field");
});

test("authorization enum is allowed only at root with matching audience and authorized flags", () => {
  const nested = unwrapResearchDeskEvidence({
    ok: true,
    data: { ...AUDIT, receipts: { authorization: "operator" } },
  });
  assert.equal(nested.ok, false);
  assert.equal(nested.reason, "forbidden_raw_estimate_or_secret_field");

  const token = unwrapResearchDeskEvidence({
    ok: true,
    data: { ...ITRE, authorization: "Bearer secret-token" },
  });
  assert.equal(token.ok, false);

  const mismatched = unwrapResearchDeskEvidence({
    ok: true,
    data: { ...REPAIR, authorization: "operator", authorized: false },
  });
  assert.equal(mismatched.ok, false);

  const tenantOk = unwrapResearchDeskEvidence(ENVELOPES.tenant_industry);
  assert.equal(tenantOk.ok, true);
  assert.equal(tenantOk.payload.authorization, "not_authorized");
  assert.equal(operatorAuthSuccess(tenantOk.payload), false);

  const stripped = unwrapResearchDeskEvidence({
    ok: true,
    data: { schema_id: INDUSTRY_EVIDENCE_SCHEMA_ID, audience: "operator", authorized: true, status: "diagnostic_not_qualified_no_promotion" },
  });
  assert.equal(stripped.ok, true);
  assert.equal(operatorAuthSuccess(stripped.payload), false);
});

test("identity guards drop stale generations and bound retries", () => {
  assert.equal(shouldApplyEvidenceLoad(2, 2), true);
  assert.equal(shouldApplyEvidenceLoad(1, 2), false);
  assert.equal(MAX_EVIDENCE_RETRIES, 2);
  assert.equal(evidenceRetryAllowed(500, 1), true);
  assert.equal(evidenceRetryAllowed(500, 2), true);
  assert.equal(evidenceRetryAllowed(500, 3), false);
  assert.equal(evidenceRetryAllowed(401, 1), false);
  assert.equal(evidenceRetryAllowed(403, 1), false);
  assert.equal(evidenceRetryAllowed(404, 1), false);
  assert.equal(evidenceRetryAllowed(undefined, 1), true);
});

test("actual locked industry payload renders 34/29/5 and never labels promotion", () => {
  assert.equal(ITRE.authorization, "operator");
  assert.equal(ITRE.matched.ordered_book_list_changes, 34);
  assert.equal(ITRE.matched.membership_or_weight_changes, 29);
  assert.equal(ITRE.matched.order_only_holding_dates.length, 5);
  const html = industryLockedComparisonHtml(unwrapResearchDeskEvidence(ENVELOPES.operator_industry).payload);
  assert.match(html, /data-reac-kind="industry"/);
  assert.match(html, /data-reac-independent-query="true"/);
  assert.match(html, /data-reac-promotion="false"/);
  assert.match(html, /data-itre-status="ok"/);
  assert.match(html, /34 ordered ranked-book list changes/);
  assert.match(html, /29 of those months changed target weights or membership/);
  assert.match(html, /5 months changed rank order only/);
  assert.match(html, /34 ranked-book list changes are not 29 membership changes/);
  assert.match(html, /Not promotion/);
  assert.doesNotMatch(html, /promotion candidate/i);
  assert.doesNotMatch(html, /qualified for promotion/i);
  assert.match(html, /\+0\.6481%/);
  assert.match(html, /-1\.2345%/);
});

test("industry tenant and missing payloads fail closed without metrics", () => {
  const tenant = industryLockedComparisonHtml(TENANT_ITRE);
  assert.match(tenant, /data-itre-status="rejected"/);
  assert.match(tenant, /Tenant Access Denied/);
  assert.doesNotMatch(tenant, /\+0\.6481%/);
  assert.doesNotMatch(tenant, /34 ordered ranked-book list changes/);
  assert.equal(TENANT_ITRE.authorization, "not_authorized");

  const missing = industryLockedComparisonHtml(null);
  assert.match(missing, /data-reac-status="unknown"/);
  assert.doesNotMatch(missing, /\+0\.6481%/);
});

test("actual data-repair compact diagnostic renders the acceptance matrix", () => {
  assert.equal(REPAIR.schema_id, DATA_REPAIR_SCHEMA_ID);
  assert.equal(REPAIR.authorization, "operator");
  assert.equal(REPAIR.status, "NOT_QUALIFIED");
  assert.equal(REPAIR.can_promote, false);
  assert.equal(REPAIR.measured.frozen_blank_start, 1087);
  assert.equal(REPAIR.measured.candidate_v2_blank_start, 1086);
  assert.equal(REPAIR.measured.candidate_v2_rows, 3705);
  assert.equal(classifyDataRepairStatus(REPAIR), "ok");
  const html = dataRepairReadinessHtml(unwrapResearchDeskEvidence(ENVELOPES.operator_repair).payload);
  assert.match(html, /data-reac-kind="repair"/);
  assert.match(html, /NOT_QUALIFIED/);
  assert.match(html, /NOT_CERTIFIED/);
  assert.match(html, /1087/);
  assert.match(html, /1086/);
  assert.match(html, /3705/);
  assert.match(html, /identity/);
  assert.match(html, /Independent Price Sources/);
  assert.doesNotMatch(html, /Candidate repairs are not certified data/);
  assert.doesNotMatch(html, /D:\/TradingBot/);
  assert.doesNotMatch(html, /D:\\TradingBot/);
});

test("data-repair tenant, promotion, and missing counts fail closed", () => {
  const tenant = TENANT_REPAIR;
  assert.equal(tenant.authorization, "not_authorized");
  assert.equal(classifyDataRepairStatus(tenant), "rejected");
  const html = dataRepairReadinessHtml(tenant);
  assert.match(html, /Tenant Fail Closed/);
  assert.doesNotMatch(html, /1087/);
  assert.doesNotMatch(html, /data-reac-dimension="identity"/);

  const promoted = { ...REPAIR, can_promote: true };
  assert.equal(classifyDataRepairStatus(promoted), "invalid");
  assert.doesNotMatch(dataRepairReadinessHtml(promoted), /3705/);

  const missingCount = {
    ...REPAIR,
    measured: { ...REPAIR.measured, frozen_blank_start: null },
  };
  const missingHtml = dataRepairReadinessHtml(missingCount);
  assert.match(missingHtml, /—/);
  assert.equal(formatCount(null), "—");
  assert.equal(formatCount(0), "0");
});

test("actual prospective audit renders 56/0/0, earliest Jan 5, unknown maturity", () => {
  assert.equal(AUDIT.schema_id, PROSPECTIVE_AUDIT_SCHEMA_ID);
  assert.equal(AUDIT.authorization, "operator");
  assert.equal(AUDIT.n_consensus_snapshots, 56);
  assert.equal(AUDIT.n_receipt_verified_snapshots, 0);
  assert.equal(AUDIT.n_events, 0);
  assert.equal(AUDIT.n_event_observations, null);
  assert.equal(AUDIT.n_completed_horizons, null);
  assert.equal(AUDIT.earliest_stored_earnings_date, "2027-01-05");
  assert.equal(AUDIT.promotion, false);
  assert.equal(classifyProspectiveAuditStatus(AUDIT), "ok");
  const html = prospectiveReadinessAuditHtml(unwrapResearchDeskEvidence(ENVELOPES.operator_prospective).payload);
  assert.match(html, /data-reac-kind="prospective"/);
  assert.match(html, /56 total \/ 0 receipt-verified/);
  assert.match(html, /2027-01-05/);
  assert.match(html, /maturity —/);
  assert.match(html, /Event observations<\/span><strong class="mono-nums">—<\/strong>/);
  assert.match(html, /Completed horizons<\/span><strong class="mono-nums">—<\/strong>/);
  assert.doesNotMatch(html, /UNMEASURED is not a pass/);
  assert.doesNotMatch(html, /estimate_eps/);
  assert.doesNotMatch(html, /promotion candidate/i);
});

test("prospective tenant, raw estimates, and XSS fail closed or escape", () => {
  const tenant = prospectiveReadinessAuditHtml(TENANT_AUDIT);
  assert.match(tenant, /Tenant Access Denied/);
  assert.doesNotMatch(tenant, /56 snapshots/);
  assert.equal(TENANT_AUDIT.authorization, "not_authorized");

  const leaked = {
    ...AUDIT,
    estimate_eps: 1.11,
  };
  assert.equal(classifyProspectiveAuditStatus(leaked), "invalid");
  assert.doesNotMatch(prospectiveReadinessAuditHtml(leaked), /56 snapshots/);

  const xss = prospectiveReadinessAuditHtml({
    ...AUDIT,
    note: "<img src=x onerror=alert(1)>",
    earliest_stored_earnings_date: "<script>alert(1)</script>",
  });
  assert.equal(xss.includes("<img"), false);
  assert.equal(xss.includes("<script>"), false);
  assert.match(xss, /&lt;script&gt;alert\(1\)&lt;\/script&gt;/);
});

test("absolute paths are redacted and renderer stays fetch-free", () => {
  assert.equal(redactUnsafeText("D:\\TradingBot\\secret.json"), "[redacted-path]");
  assert.equal(MODULE_SRC.includes("fetch("), false);
  assert.equal(MODULE_SRC.includes("XMLHttpRequest"), false);
  assert.match(CSS_SRC, /--ol-bad/);
  assert.match(CSS_SRC, /--ol-warn/);
  assert.match(FIXTURE_SRC, /id="driverStudiesPanelIndustry"/);
  assert.match(FIXTURE_SRC, /id="researchSourceCoverageBody"/);
  assert.match(FIXTURE_SRC, /id="researchEdgeBody"/);
  const host = {
    listeners: [],
    addEventListener(_type, fn) {
      this.listeners.push(fn);
    },
    removeEventListener() {},
  };
  const unbind = bindResearchEvidenceAuditCards(host, {});
  assert.equal(typeof unbind, "function");
  unbind();
});

test("panel lazy-loads evidence only on the relevant tabs and keeps export contracts", async () => {
  assert.equal(EVIDENCE_GET_PATHS.industry, "/api/research-desk/industry-total-return-evidence");
  assert.equal(EVIDENCE_GET_PATHS.dataRepair, "/api/research-desk/data-repair-readiness");
  assert.equal(EVIDENCE_GET_PATHS.prospective, "/api/research-desk/prospective-readiness-audit");
  assert.match(PANEL_SRC, /industryLockedComparisonHtml/);
  assert.match(PANEL_SRC, /dataRepairReadinessHtml/);
  assert.match(PANEL_SRC, /prospectiveReadinessAuditHtml/);
  assert.match(PANEL_SRC, /unwrapResearchDeskEvidence/);
  assert.match(PANEL_SRC, /shouldApplyEvidenceLoad/);
  assert.match(PANEL_SRC, /\/api\/research-desk\/industry-total-return-evidence|EVIDENCE_GET_PATHS\.industry/);
  assert.match(PANEL_SRC, /void loadIndustryTotalReturnEvidence\(\)/);
  assert.match(PANEL_SRC, /void loadDataRepairReadiness\(\)/);
  assert.match(PANEL_SRC, /void loadProspectiveReadinessAudit\(\)/);
  const streams = PANEL_SRC.split("export async function refreshResearchDeskStreams")[1].split("function evidenceCardHtml")[0];
  assert.doesNotMatch(streams, /industry-total-return-evidence/);
  assert.doesNotMatch(streams, /data-repair-readiness/);
  assert.doesNotMatch(streams, /prospective-readiness-audit/);
  const bound = await requestsDuringBindResearchDesk();
  assert.ok(bound.includes("/api/research-desk/brief"), "bindResearchDesk should load the brief");
  for (const path of ["industry-total-return-evidence", "data-repair-readiness", "prospective-readiness-audit"]) {
    assert.ok(!bound.some((url) => url.includes(path)), path + ": " + bound.join(","));
  }
  const exportFn = PANEL_SRC.split("async function exportDriverStudyJson")[1].split("export async function refreshDriverStudiesDesk")[0];
  assert.match(exportFn, /view=full/);
  assert.doesNotMatch(exportFn, /industry-total-return-evidence/);
  assert.match(PANEL_SRC, /if \(key === "edge"\) return refreshEdgeDesk\(\)/);
  assert.match(PANEL_SRC, /if \(key === DRIVER_STUDIES_TAB\) return refreshDriverStudiesDesk\(\)/);
  assert.match(PANEL_SRC, /if \(key === SOURCE_COVERAGE_TAB\) return refreshSourceCoverageDesk\(\)/);
  assert.match(PANEL_SRC, /researchWatchlists/);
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
