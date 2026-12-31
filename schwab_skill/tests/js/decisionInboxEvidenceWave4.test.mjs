/**
 * Wave-4 decision inbox evidence presentation.
 * Synthetic renderer fixtures only. No live dashboard, broker, or HTTP requests.
 */

import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import { decisionInboxHtml } from "../../webapp/static/modules/decisionInbox.js";

const MODULE_SRC = readFileSync(new URL("../../webapp/static/modules/decisionInbox.js", import.meta.url), "utf8");
const PANEL_SRC = readFileSync(new URL("../../webapp/static/panels/decisionInbox.js", import.meta.url), "utf8");
const XSS = "<img src=x onerror=alert(1)>";
const TENANT_FILING_GAP = "Filing intel tables are not tenant-scoped. Tenant desk views leave those rows empty.";

const MISSING_INPUTS = [
  "source_identity",
  "source_available_at",
  "time_horizon",
  "measurable_change",
  "falsifier",
  "contrasting_interpretation",
  "missing_inputs",
  "statement_kind",
  "facts",
];

function incompleteReadiness(overrides = {}) {
  return {
    status: "unknown",
    complete: false,
    ready: false,
    thesis_status: "unknown",
    missing_fields: MISSING_INPUTS,
    defects: ["incomplete_canned_thesis"],
    catalyst: null,
    conviction: null,
    trade_instruction: null,
    sends_decision: false,
    places_order: false,
    ...overrides,
  };
}

function baseItem(overrides = {}) {
  return {
    id: "candidate-UFPT",
    ticker: "UFPT",
    kind: "candidate",
    market_change: "Technology vs SPY 1.5",
    thesis: "Last-scan candidate. Rank is not a trade instruction.",
    evidence: "Stored signal score 81. Filing availability is Unknown. Stored filing date is not a verified release clock.",
    risk_challenge: "Health probe connected.",
    company_href: "/?screen=research&section=company&ticker=UFPT",
    pending_href: "/?screen=operations&section=pending",
    scan_at: "2026-12-29T14:47:00Z",
    event_date: null,
    filing_available_at: null,
    review_due: true,
    last_decision: null,
    evidence_readiness: incompleteReadiness(),
    ...overrides,
  };
}

function basePayload(overrides = {}) {
  return {
    headline: "1 inbox item needs review.",
    scan_at: "2026-12-29T14:47:00Z",
    item_count: 1,
    items_shown: 1,
    items_capped: false,
    review_due_count: 1,
    review_due_count_shown: 1,
    items: [baseItem()],
    evidence_assessment: {
      status: "not_ready",
      ready: false,
      as_of: "2026-12-29T21:00:00Z",
      as_of_valid: true,
      sends_decision: false,
      places_order: false,
      conviction: null,
      promotion: false,
    },
    provenance: {
      kind: "derived",
      as_of: "2026-12-29T21:00:00Z",
    },
    limitations: ["Human records do not approve, reject, or place orders."],
    places_order: false,
    sends_decision: false,
    ...overrides,
  };
}

test("existing decision-record form and human actions stay present", () => {
  const html = decisionInboxHtml(basePayload(), "candidate-UFPT");
  assert.match(html, /Record decision/);
  assert.match(html, /does not approve or place an order/);
  assert.match(html, /data-inbox-form="candidate-UFPT"/);
  assert.match(html, /name="action"/);
  assert.match(html, /value="acknowledge"/);
  assert.match(html, /value="defer"/);
  assert.match(html, /value="challenge"/);
  assert.match(html, /value="watch"/);
  assert.match(html, /value="pass"/);
  assert.doesNotMatch(html, /places an order<\/button>/);
  assert.match(PANEL_SRC, /api\.post\("\/api\/decision-inbox"/);
  assert.match(MODULE_SRC, /decision-inbox-form/);
});

test("real totals stay distinct from shown and capped rows", () => {
  const html = decisionInboxHtml(
    basePayload({
      item_count: 30,
      items_shown: 24,
      items_capped: true,
      review_due_count: 30,
      review_due_count_shown: 24,
    }),
  );
  assert.match(html, /Items: 30 total, 24 shown, capped yes/);
  assert.match(html, /Review due: 30 total, 24 shown/);
  assert.doesNotMatch(html, /Items: 24 total/);
});

test("stored zero counts print 0 and missing counts stay Unknown", () => {
  const zero = decisionInboxHtml({
    headline: "No measured inbox items are stored.",
    scan_at: null,
    item_count: 0,
    items_shown: 0,
    items_capped: false,
    review_due_count: 0,
    review_due_count_shown: 0,
    items: [],
    evidence_assessment: { as_of: null, status: "as_of_invalid" },
    provenance: { as_of: null },
  });
  assert.match(zero, /Items: 0 total, 0 shown, capped no/);
  assert.match(zero, /Review due: 0 total, 0 shown/);
  assert.match(zero, /Scan clock Unknown/);
  assert.match(zero, /As-of Unknown/);
  assert.doesNotMatch(zero, /Items: Unknown total/);

  const missing = decisionInboxHtml({});
  assert.match(missing, /Items: Unknown total, Unknown shown, capped Unknown/);
  assert.match(missing, /Review due: Unknown total, Unknown shown/);
  assert.doesNotMatch(missing, /Items: 0 total/);
});

test("malformed counts stay Unknown and are not coerced", () => {
  for (const bad of [true, false, -1, 1.5, "0", "24", "", null]) {
    const html = decisionInboxHtml(
      basePayload({
        item_count: bad,
        items_shown: bad,
        review_due_count: bad,
        review_due_count_shown: bad,
        items_capped: "yes",
      }),
    );
    assert.match(html, /Items: Unknown total, Unknown shown, capped Unknown/);
    assert.match(html, /Review due: Unknown total, Unknown shown/);
    assert.doesNotMatch(html, /Items: 0 total/);
    assert.doesNotMatch(html, /Items: 1 total/);
    assert.doesNotMatch(html, /Review due: 0 total/);
  }
});

test("unknown and malformed clocks stay Unknown", () => {
  const html = decisionInboxHtml(
    basePayload({
      scan_at: "2026-12-29",
      evidence_assessment: { as_of: "2026-12-29T21:00:00", as_of_valid: false },
      provenance: { as_of: "not-a-clock" },
      items: [
        baseItem({
          scan_at: "2026-12-29",
          event_date: "2026-12-28",
          filing_available_at: "2026-12-28",
        }),
      ],
    }),
  );
  assert.match(html, /As-of Unknown/);
  assert.match(html, /Filing date 2026-12-28/);
  assert.match(html, /Filing availability unavailable/);
  assert.doesNotMatch(html, /Verified filing availability/);
  assert.doesNotMatch(html, /As-of 2026-12-29T21:00:00[^Z]/);
});

test("verified filing availability renders the stored aware clock", () => {
  const html = decisionInboxHtml(
    basePayload({
      items: [
        baseItem({
          ticker: "JAKK",
          id: "holding-JAKK",
          kind: "holding",
          evidence: "Buyback. Source 8-K.",
          event_date: "2026-12-28",
          filing_available_at: "2026-12-28T21:05:00Z",
        }),
      ],
    }),
    "holding-JAKK",
  );
  assert.match(html, /Filing date 2026-12-28/);
  assert.match(html, /Verified filing availability 2026-12-28T21:05:00Z/);
  assert.doesNotMatch(html, /Filing availability unavailable/);
});

test("unverified filing availability stays unavailable even when a filing date is stored", () => {
  const html = decisionInboxHtml(
    basePayload({
      items: [
        baseItem({
          event_date: "2026-12-28",
          filing_available_at: null,
          evidence: "Filing availability is Unknown. Stored filing date is not a verified release clock.",
        }),
      ],
    }),
  );
  assert.match(html, /Filing date 2026-12-28/);
  assert.match(html, /Filing availability unavailable/);
  assert.doesNotMatch(html, /Verified filing availability 2026-12-28/);
});

test("incomplete thesis lists actual missing inputs and stores no catalyst or trade instruction", () => {
  const html = decisionInboxHtml(basePayload(), "candidate-UFPT");
  assert.match(html, /Evidence readiness unknown/);
  assert.match(html, /Thesis unknown/);
  for (const field of MISSING_INPUTS) {
    assert.match(html, new RegExp(field));
  }
  assert.match(html, /Catalyst: none stored/);
  assert.match(html, /Conviction: none stored/);
  assert.match(html, /Trade instruction: none stored/);
  assert.doesNotMatch(html, /Catalyst: earnings/);
  assert.doesNotMatch(html, /buy now/i);
  assert.match(html, /Rank is not a trade instruction/);
});

test("missing readiness annotation stays Unknown and does not invent inputs", () => {
  const html = decisionInboxHtml(
    basePayload({
      items: [baseItem({ evidence_readiness: undefined })],
    }),
  );
  assert.match(html, /Evidence readiness Unknown/);
  assert.match(html, /Missing inputs: Unknown/);
  assert.match(html, /Catalyst: none stored/);
  assert.doesNotMatch(html, /source_identity/);
});

test("tenant-safe filing gap stays labeled and does not invent operator filing availability", () => {
  const html = decisionInboxHtml(
    basePayload({
      items: [
        baseItem({
          ticker: "JAKK",
          id: "holding-JAKK",
          kind: "holding",
          evidence: "No stored filing event for this holding.",
          event_date: null,
          filing_available_at: null,
        }),
      ],
      limitations: [
        "Human records do not approve, reject, or place orders.",
        TENANT_FILING_GAP,
      ],
    }),
    "holding-JAKK",
  );
  assert.match(html, /Filing intel tables are not tenant-scoped/);
  assert.match(html, /Filing availability unavailable/);
  assert.match(html, /Filing date Unknown/);
  assert.doesNotMatch(html, /Verified filing availability/);
  assert.doesNotMatch(html, /Buyback/);
  assert.doesNotMatch(html, /research\/out\/prospective/);
});

test("untrusted text and invalid clocks are escaped", () => {
  const html = decisionInboxHtml(
    basePayload({
      headline: XSS,
      scan_at: XSS,
      evidence_assessment: { as_of: XSS },
      provenance: { as_of: XSS },
      limitations: [XSS],
      items: [
        baseItem({
          ticker: XSS,
          kind: XSS,
          thesis: XSS,
          evidence: XSS,
          market_change: XSS,
          risk_challenge: XSS,
          event_date: XSS,
          filing_available_at: XSS,
          evidence_readiness: incompleteReadiness({
            status: XSS,
            thesis_status: XSS,
            missing_fields: [XSS, "falsifier"],
            catalyst: XSS,
            conviction: XSS,
            trade_instruction: XSS,
          }),
        }),
      ],
    }),
  );
  assert.doesNotMatch(html, /<img src=x/);
  assert.match(html, /&lt;img src=x onerror=alert\(1\)&gt;/);
  assert.match(html, /Filing availability unavailable/);
  assert.match(html, /As-of Unknown/);
});

test("aware as-of prefers evidence assessment over a missing provenance clock", () => {
  const html = decisionInboxHtml(
    basePayload({
      evidence_assessment: { as_of: "2026-12-29T21:00:00Z", as_of_valid: true },
      provenance: { as_of: null },
    }),
  );
  assert.match(html, /As-of 2026-12-29T21:00:00Z/);
});


test("inbox rejects unsafe or mismatched navigation links and preserves valid same-origin routes", () => {
  const valid = decisionInboxHtml(basePayload());
  assert.match(valid, /href="\/\?screen=research&amp;section=company&amp;ticker=UFPT"/);
  assert.match(valid, /href="\/\?screen=operations&amp;section=pending"/);
  const unsafe = decisionInboxHtml(basePayload({ items: [baseItem({ company_href: "javascript:alert(1)", pending_href: "//evil.example/pending" })] }));
  assert.doesNotMatch(unsafe, /href="(?:javascript:|\/\/)/i);
  assert.match(unsafe, /Company file unavailable/);
  assert.match(unsafe, /Pending queue unavailable/);
  assert.match(decisionInboxHtml(basePayload({ items: [baseItem({ ticker: "ABCD" })] })), /Company file unavailable/);
});

test("malformed inbox rows, impossible clocks and future filing evidence fail closed", () => {
  const broken = decisionInboxHtml(basePayload({ scan_at: "2026-02-30T16:00:00Z", items: [null, false, baseItem({ review_due: null, scan_at: "2026-12-29", filing_available_at: "2026-12-30T21:00:00Z" })] }));
  assert.match(broken, /Scan clock Unknown/);
  assert.match(broken, /review status unknown/);
  assert.match(broken, /Filing availability unavailable/);
  assert.doesNotMatch(broken, /Verified filing availability/);
  const unknownAsOf = decisionInboxHtml(basePayload({ evidence_assessment: {as_of: "2026-12-29T21:00:00Z", as_of_valid: false}, provenance: {}, items: [baseItem({filing_available_at: "2026-12-28T21:05:00Z"})] }));
  assert.match(unknownAsOf, /As-of Unknown/);
  assert.match(unknownAsOf, /Filing availability unavailable/);
});
