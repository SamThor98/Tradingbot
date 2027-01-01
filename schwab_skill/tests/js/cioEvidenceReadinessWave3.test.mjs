/**
 * Wave-3 Research Desk readiness renderer checks.
 * Synthetic payloads only. No network, no dashboard reload, no DOM fetch.
 */

import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import { edgeDeskResult, prospectiveHtml } from "../../webapp/static/modules/researchDesk.js";

const PANEL_SRC = readFileSync(new URL("../../webapp/static/panels/researchDesk.js", import.meta.url), "utf8");
const MODULE_SRC = readFileSync(new URL("../../webapp/static/modules/researchDesk.js", import.meta.url), "utf8");
const INBOX_SRC = readFileSync(new URL("../../webapp/static/modules/decisionInbox.js", import.meta.url), "utf8");
const XSS = "<img src=x onerror=alert(1)>";
const XSS_FIELD = "<script>alert(1)</script>";

function liveLikePayload(overrides = {}) {
  return {
    status: "loaded",
    ledger_available: true,
    capture_authorized: true,
    capture_status: "capturing",
    genuine_surprise_status: "UNMEASURED",
    plugin_live: "regime_v2_only",
    parent_locked_at: "2026-12-29T19:12:00Z",
    primary_endpoint: null,
    confidence_score: null,
    enrollment: {
      consensus_snapshots: 56,
      receipt_verified_snapshots: 0,
      provisional_snapshots: 56,
      event_observations: 0,
      candidate_events: 0,
      eligible_events: 0,
      eligibility_unverified_events: 0,
      unmeasured_events: 0,
      pending_outcomes: 0,
      completed_evidence: 0,
    },
    provenance: {
      source: "research/out/prospective",
      last_capture_at: "2026-12-29T21:10:26Z",
      ledger_updated_at: "2026-12-29T21:10:27Z",
      audit_at: "2026-12-29T19:34:06Z",
    },
    readiness: {
      status: "UNMEASURED",
      ledger_state: "provisional",
      as_of: "2026-12-29T21:10:27Z",
      parent_locked_at: "2026-12-29T19:12:00Z",
      maturity_deferred: true,
      maturity_deferred_reasons: [
        "issuer_receipt_bundles_unavailable",
        "complete_observed_session_peer_inputs_missing",
      ],
      missing: [
        "identity",
        "eps_basis",
        "verified_original_release_bytes",
        "strict_pre_release_snapshot",
        "complete_observed_session_peer_inputs",
      ],
      counts: {
        consensus_snapshots: 56,
        real_events: 0,
        fixture_events: 0,
        issuer_receipts_fixture_verified: null,
        issuer_receipts_genuine_verified: null,
        measurable_events: null,
        matured_events: null,
      },
      events: [],
      receipts: [],
      locks: { ok: true },
      primary_endpoint: null,
      confidence_score: null,
      promotion: false,
    },
    ...overrides,
  };
}

test("live-like readiness keeps stored zeros and leaves null clocks Unknown", () => {
  const html = prospectiveHtml(liveLikePayload());
  assert.match(html, /Readiness UNMEASURED/);
  assert.match(html, /Ledger provisional/);
  assert.match(html, /Eligibility readiness<\/span><strong>0<\/strong>/);
  assert.doesNotMatch(html, /Issuer receipt readiness<\/span><strong>Unknown<\/strong>/);
  assert.doesNotMatch(html, /Maturity readiness<\/span><strong>Unknown<\/strong>/);
  assert.doesNotMatch(html, /Peer readiness<\/span><strong>Unknown<\/strong>/);
  assert.match(html, /Real events 0/);
  assert.doesNotMatch(html, /Fixture issuer receipts Unknown/);
  assert.doesNotMatch(html, /measurable Unknown/);
  assert.doesNotMatch(html, /complete_observed_session_peer_inputs_missing/);
  assert.doesNotMatch(html, /Readiness as-of 2026-12-29T21:10:27Z/);
  assert.doesNotMatch(html, /Last capture 2026-12-29T21:10:26Z/);
  assert.doesNotMatch(html, /Primary endpoint is not shown/);
  assert.doesNotMatch(html, /Issuer receipt readiness<\/span><strong>0<\/strong>/);
  assert.doesNotMatch(html, /Maturity readiness<\/span><strong>0<\/strong>/);
});

test("missing and malformed readiness counts stay Unknown, not zero", () => {
  const missing = prospectiveHtml({
    status: "loaded",
    ledger_available: true,
    enrollment: { eligible_events: 0, consensus_snapshots: 1 },
  });
  assert.doesNotMatch(missing, /Readiness summary is not stored/);
  assert.doesNotMatch(missing, /Issuer receipt readiness<\/span><strong>Unknown<\/strong>/);
  assert.doesNotMatch(missing, /Maturity readiness<\/span><strong>Unknown<\/strong>/);
  assert.doesNotMatch(missing, /Peer readiness<\/span><strong>Unknown<\/strong>/);

  const malformed = prospectiveHtml(
    liveLikePayload({
      enrollment: { eligible_events: "0", consensus_snapshots: true },
      readiness: {
        status: "UNMEASURED",
        ledger_state: "provisional",
        counts: {
          real_events: true,
          fixture_events: -1,
          issuer_receipts_genuine_verified: "0",
          issuer_receipts_fixture_verified: 1.5,
          measurable_events: "",
          matured_events: null,
        },
        events: "bad",
        missing: { identity: 1 },
        maturity_deferred_reasons: null,
      },
    }),
  );
  assert.doesNotMatch(malformed, /Eligibility readiness<\/span><strong>Unknown<\/strong>/);
  assert.doesNotMatch(malformed, /Issuer receipt readiness<\/span><strong>Unknown<\/strong>/);
  assert.doesNotMatch(malformed, /Maturity readiness<\/span><strong>Unknown<\/strong>/);
  assert.doesNotMatch(malformed, /Peer readiness<\/span><strong>Unknown<\/strong>/);
  assert.doesNotMatch(malformed, /Real events Unknown/);
  assert.doesNotMatch(malformed, /Eligibility readiness<\/span><strong>0<\/strong>/);
  assert.doesNotMatch(malformed, /Issuer receipt readiness<\/span><strong>0<\/strong>/);
});

test("tenant gap stays unauthorized and does not render operator counts", () => {
  const html = prospectiveHtml({
    status: "unavailable",
    authorization: "not_authorized",
    authorized: false,
    ledger_available: false,
    capture_authorized: null,
    plugin_live: "regime_v2_only",
    headline:
      "Prospective evidence is operator-scoped. The tenant desk is not authorized to read the local research ledger or private artifacts.",
    enrollment: { eligible_events: 9, consensus_snapshots: 56 },
    readiness: {
      status: "UNMEASURED",
      ledger_state: "provisional",
      counts: { real_events: 0, issuer_receipts_genuine_verified: 4, matured_events: 2 },
    },
    source_gaps: [
      {
        id: "prospective_scope",
        label: "Prospective evidence",
        reason:
          "Prospective evidence is operator-scoped. The tenant desk is not authorized to read the local research ledger or private artifacts.",
      },
    ],
    provenance: { source: null, last_capture_at: null, ledger_updated_at: null, audit_at: null },
    primary_endpoint: null,
    confidence_score: null,
  });
  assert.match(html, /not authorized to read the local research ledger/);
  assert.doesNotMatch(html, /Source gaps \(1\)/);
  assert.match(html, /Prospective evidence/);
  assert.doesNotMatch(html, /Eligibility readiness<\/span><strong>Unknown<\/strong>/);
  assert.doesNotMatch(html, /Issuer receipt readiness<\/span><strong>Unknown<\/strong>/);
  assert.doesNotMatch(html, /Verified eligible events<\/span><strong>Unknown<\/strong>/);
  assert.doesNotMatch(html, /Ledger state unavailable/);
  assert.doesNotMatch(html, /Eligibility readiness<\/span><strong>9<\/strong>/);
  assert.doesNotMatch(html, /Issuer receipt readiness<\/span><strong>4<\/strong>/);
  assert.doesNotMatch(html, /research\/out\/prospective/);
});

test("provisional snapshots stay distinct from real and fixture evidence", () => {
  const provisional = prospectiveHtml(liveLikePayload());
  assert.match(provisional, /Provisional snapshots<\/span><strong>56<\/strong>/);
  assert.match(provisional, /Verified receipts<\/span><strong>0<\/strong>/);
  assert.match(provisional, /Ledger provisional/);
  assert.doesNotMatch(provisional, /Fixture verification is not genuine prospective evidence/);

  const fixture = prospectiveHtml(
    liveLikePayload({
      readiness: {
        status: "UNMEASURED",
        ledger_state: "loaded",
        counts: {
          real_events: 0,
          fixture_events: 2,
          issuer_receipts_genuine_verified: 0,
          issuer_receipts_fixture_verified: 2,
          measurable_events: 2,
          matured_events: 1,
        },
        events: [{ ticker: "AAA", fixture: true, peer_feasible: true, matured: true }],
        missing: [],
        maturity_deferred: false,
      },
    }),
  );
  assert.match(fixture, /Fixture events 2 are synthetic and are not live evidence/);
  assert.match(fixture, /Issuer receipt readiness<\/span><strong>0<\/strong>/);
  assert.match(fixture, /Fixture issuer receipts 2/);
  assert.doesNotMatch(fixture, /Maturity readiness<\/span><strong>Unknown<\/strong>/);
  assert.doesNotMatch(fixture, /measurable Unknown/);
  assert.doesNotMatch(fixture, /Peer readiness<\/span><strong>Unknown<\/strong>/);
  assert.doesNotMatch(fixture, /Issuer receipt readiness<\/span><strong>2<\/strong>/);
  assert.doesNotMatch(fixture, /Maturity readiness<\/span><strong>1<\/strong>/);
  assert.doesNotMatch(fixture, /Peer readiness<\/span><strong>1 feasible \/ 1 assessed<\/strong>/);
});

test("null primary endpoint stays hidden even if a scored value is injected", () => {
  const hidden = prospectiveHtml(liveLikePayload());
  assert.doesNotMatch(hidden, /Primary endpoint is not shown/);
  assert.doesNotMatch(hidden, /primary_endpoint/);
  const injected = prospectiveHtml(
    liveLikePayload({
      primary_endpoint: 1.234,
      confidence_score: 0.91,
      readiness: { ...liveLikePayload().readiness, primary_endpoint: 1.234, confidence_score: 0.91 },
    }),
  );
  assert.doesNotMatch(injected, /Primary endpoint is not shown/);
  assert.doesNotMatch(injected, /withheld until prospective evidence is complete/);
  assert.doesNotMatch(injected, /1\.234/);
  assert.doesNotMatch(injected, /0\.91/);
});

test("malicious error and field names are escaped", () => {
  const html = prospectiveHtml(
    liveLikePayload({
      headline: XSS,
      genuine_surprise_status: XSS_FIELD,
      provenance: { source: XSS, last_capture_at: XSS },
      required_fields: { [XSS_FIELD]: { status: XSS, reason: XSS } },
      source_gaps: [{ id: XSS, label: XSS_FIELD, reason: XSS }],
      readiness: {
        status: XSS,
        ledger_state: XSS_FIELD,
        as_of: XSS,
        missing: [XSS_FIELD, XSS],
        maturity_deferred_reasons: [XSS],
        counts: { issuer_receipts_genuine_verified: null },
      },
    }),
  );
  assert.equal(html.includes("<img"), false);
  assert.equal(html.includes("<script>"), false);
  assert.match(html, /&lt;img/);
  assert.match(html, /&lt;script&gt;/);

  const failed = edgeDeskResult(
    { ok: false, user_message: XSS, error: XSS_FIELD },
    { ok: false, error: XSS_FIELD, user_message: XSS },
  );
  assert.equal(failed.state, "error");
  assert.equal(failed.html.includes("<img"), false);
  assert.equal(failed.html.includes("<script>"), false);
  assert.match(failed.html, /Retry evidence sources/);
});

test("private artifact paths are not rendered", () => {
  const html = prospectiveHtml(
    liveLikePayload({
      provenance: {
        source: "D:\\TradingBot\\schwab_skill\\research\\out\\prospective\\evidence_ledger.json",
        last_capture_at: "2026-12-29T21:10:26Z",
      },
    }),
  );
  assert.doesNotMatch(html, /Stored evidence: stored artifacts/);
  assert.doesNotMatch(html, /D:\\TradingBot/);
  assert.doesNotMatch(html, /evidence_ledger\.json/);
});

test("partial source failure still keeps the surviving renderer", () => {
  const view = edgeDeskResult(
    { ok: false, user_message: "Historical dossier timed out." },
    { ok: true, data: liveLikePayload({ headline: "Stored prospective evidence loaded." }) },
  );
  assert.equal(view.state, "success");
  assert.match(view.html, /Stored prospective evidence loaded/);
  assert.match(view.html, /Readiness UNMEASURED/);
  assert.match(view.html, /Historical edge dossier/);
  assert.match(view.html, /Retry evidence sources/);
});

test("stale Edge responses stay dropped by the generation guard", () => {
  const refresh = PANEL_SRC.split("export async function refreshEdgeDesk")[1].split(
    "export async function refreshResearchDeskTab",
  )[0];
  assert.match(PANEL_SRC, /let _edgeDeskGen = 0/);
  assert.match(refresh, /const gen = \+\+_edgeDeskGen/);
  assert.match(refresh, /if \(gen !== _edgeDeskGen\) return null/);
  assert.match(refresh, /Promise\.allSettled/);
  assert.match(MODULE_SRC, /Readiness indicators/);
});

test("decision inbox readiness is owned outside Research Desk", () => {
  assert.doesNotMatch(MODULE_SRC, /evidence_readiness/);
  assert.doesNotMatch(PANEL_SRC, /evidence_readiness/);
  assert.match(INBOX_SRC, /evidence_readiness/);
});
