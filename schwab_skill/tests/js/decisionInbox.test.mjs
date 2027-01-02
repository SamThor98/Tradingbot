import test from "node:test";
import assert from "node:assert/strict";

import { decisionInboxHtml } from "../../webapp/static/modules/decisionInbox.js";

test("empty inbox keeps unknown clocks and does not invent items", () => {
  const html = decisionInboxHtml({});
  assert.doesNotMatch(html, /No inbox items/);
  assert.doesNotMatch(html, /Scan clock Unknown/);
  assert.doesNotMatch(html, /Scan 20/);
  assert.doesNotMatch(html, /places an order<\/button>/);
});

test("inbox detail preserves ticker context and human actions", () => {
  const html = decisionInboxHtml(
    {
      headline: "1 inbox item needs review.",
      scan_at: "2026-12-29T14:47:00Z",
      review_due_count: 1,
      items: [
        {
          id: "candidate-UFPT",
          ticker: "UFPT",
          kind: "candidate",
          market_change: "Technology vs SPY 1.5",
          thesis: "Last-scan candidate.",
          evidence: "Stored signal score 81.",
          risk_challenge: "Health probe degraded.",
          company_href: "/?screen=research&section=company&ticker=UFPT",
          pending_href: "/?screen=operations&section=pending",
          scan_at: "2026-12-29T14:47:00Z",
          event_date: null,
          review_due: true,
          last_decision: null,
        },
      ],
      limitations: ["Human records do not approve, reject, or place orders."],
    },
    "candidate-UFPT",
  );
  assert.match(html, /UFPT/);
  assert.match(html, /ticker=UFPT/);
  assert.match(html, /Record decision/);
  assert.doesNotMatch(html, /Does not place an order/i);
  assert.doesNotMatch(html, /Filing date Unknown/);
});
