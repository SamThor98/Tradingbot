import test from "node:test";
import assert from "node:assert/strict";

import { buildCioBriefing, cioBriefingHtml, quoteClockVerdict } from "../../webapp/static/modules/cioBriefing.js";

test("briefing keeps unknown clocks and does not invent a lead name", () => {
  const brief = buildCioBriefing({});
  assert.match(brief.headline, /No measured scan name/);
  assert.equal(brief.lead, "");
  const html = cioBriefingHtml(brief);
  assert.match(html, /Last scan time is Unknown/);
  assert.match(html, /Portfolio coverage is Unknown/);
  assert.match(html, /Quote clock Unknown/);
  assert.match(html, /Plugin LIVE stays regime_v2_only/);
  assert.doesNotMatch(html, /PF /);
});

test("briefing uses measured scan, book, pending, and stale health", () => {
  const brief = buildCioBriefing({
    scan: { last_scan: { at: "2026-12-29T14:47:00Z", signals_found: 41, signals: [{ ticker: "UFPT" }] } },
    portfolio: {
      positions_count: 9,
      equity_count: 6,
      option_count: 3,
      total_market_value: 88927.83,
      provenance: { as_of: null, fetched_at: "2026-12-29T17:40:00Z" },
    },
    pending: [{ status: "pending", ticker: "UFPT" }],
    health: { connection_state: "degraded", quote_ok: false, freshness: "stale", provenance: { stale: true } },
    validation: { passed: false, run_status: "completed", failed_steps: ["inspect_effective_config"] },
  });
  assert.equal(brief.lead, "UFPT");
  assert.match(brief.headline, /Health is degraded|last scan is stale/);
  const html = cioBriefingHtml(brief);
  assert.match(html, /UFPT/);
  assert.match(html, /9 positions/);
  assert.match(html, /1 pending item/);
  assert.match(html, /UFPT/);
  assert.match(html, /Portfolio as-of null/);
  assert.match(html, /Quote clock Unknown|Quote stale/);
  assert.match(html, /Validation failed/);
  assert.match(html, /Scan is stale/);
});

test("health-deep cache stale is not treated as a stale quote clock", () => {
  const recent = new Date(Date.now() - 30_000).toISOString();
  const verdict = quoteClockVerdict({
    quote_ok: true,
    freshness: "stale",
    quote_health: { as_of: recent, price_basis: "live" },
    provenance: {
      as_of: recent,
      stale: true,
      stale_after_sec: 600,
      fallback: "health_deep_stale",
    },
  });
  assert.equal(verdict.stale, false);
  const brief = buildCioBriefing({
    health: {
      quote_ok: true,
      connection_state: "connected",
      freshness: "stale",
      quote_health: { as_of: recent },
      provenance: { as_of: recent, stale: true, stale_after_sec: 600, fallback: "health_deep_stale" },
    },
  });
  const html = cioBriefingHtml(brief);
  assert.match(html, /Quote stale flag is not set/);
  assert.match(html, /Health-deep cache freshness stale/);
  assert.doesNotMatch(brief.headline, /Health is degraded/);
});

test("failed pending rows are reported without becoming open approvals", () => {
  const brief = buildCioBriefing({
    pending: [{ status: "failed", ticker: "UTL" }],
  });
  const html = cioBriefingHtml(brief);
  assert.match(html, /No pending approvals are stored/);
  assert.match(html, /failed queue row/);
  assert.match(html, /UTL/);
  assert.doesNotMatch(html, /1 pending item/);
});
