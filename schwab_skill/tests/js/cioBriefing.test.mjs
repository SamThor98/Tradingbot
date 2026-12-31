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

test("missing or malformed book value stays Unknown and stored zero stays zero", () => {
  const missing = buildCioBriefing({
    portfolio: {
      positions_count: 2,
      total_market_value: null,
      provenance: { as_of: "2026-12-29T17:00:00Z", fetched_at: "2026-12-29T17:00:00Z" },
    },
  });
  const missingAnswer = missing.items.find((item) => item.id === "portfolio").answer;
  assert.match(missingAnswer, /2 positions/);
  assert.match(missingAnswer, /Book value Unknown/);
  assert.doesNotMatch(missingAnswer, /Book value \$0/);

  for (const bad of ["", "  ", true, false, Number.NaN, Number.POSITIVE_INFINITY]) {
    const brief = buildCioBriefing({
      portfolio: { positions_count: 1, total_market_value: bad, provenance: { as_of: "2026-12-29T17:00:00Z" } },
    });
    assert.match(brief.items.find((item) => item.id === "portfolio").answer, /Book value Unknown/);
  }

  const zero = buildCioBriefing({
    portfolio: { positions_count: 0, total_market_value: 0, provenance: { as_of: "2026-12-29T17:00:00Z" } },
  });
  assert.match(zero.items.find((item) => item.id === "portfolio").answer, /0 positions/);
  assert.match(zero.items.find((item) => item.id === "portfolio").answer, /Book value \$0/);
});

test("missing or malformed qualified-name counts stay Unknown and stored zero stays zero", () => {
  const cases = [null, "", "  ", true, false, -1, 1.5, "0", Number.NaN];
  for (const bad of cases) {
    const fromCount = buildCioBriefing({
      scan: { last_scan: { at: "2026-12-29T14:47:00Z", signals_count: bad } },
    });
    assert.match(fromCount.items.find((item) => item.id === "changed").answer, /Qualified names: Unknown/);
    const fromFound = buildCioBriefing({
      scan: { last_scan: { at: "2026-12-29T14:47:00Z", signals_found: bad } },
    });
    assert.match(fromFound.items.find((item) => item.id === "changed").answer, /Qualified names: Unknown/);
  }
  const zero = buildCioBriefing({
    scan: { last_scan: { at: "2026-12-29T14:47:00Z", signals_found: 0, signals: [] } },
  });
  assert.match(zero.items.find((item) => item.id === "changed").answer, /Qualified names: 0/);
});

test("malformed portfolio counts stay Unknown", () => {
  const brief = buildCioBriefing({
    portfolio: {
      positions_count: true,
      equity_count: -2,
      option_count: "",
      total_market_value: 100,
      provenance: { as_of: "2026-12-29T17:00:00Z" },
    },
  });
  const answer = brief.items.find((item) => item.id === "portfolio").answer;
  assert.match(answer, /Portfolio coverage is Unknown|Unknown positions/);
  assert.doesNotMatch(answer, /1 positions/);
  assert.doesNotMatch(answer, /-2 equities/);
});

test("failed pending, portfolio, and scan feeds are unavailable rather than empty books", () => {
  const brief = buildCioBriefing({
    scan: {},
    portfolio: {},
    pending: [],
    feeds: {
      scan: { ok: false, error: "scan timeout" },
      portfolio: { ok: false, error: "portfolio timeout" },
      pending: { ok: false, error: "pending timeout" },
      health: { ok: true },
      validation: { ok: true },
    },
  });
  const byId = Object.fromEntries(brief.items.map((item) => [item.id, item.answer]));
  assert.match(byId.changed, /unavailable/i);
  assert.doesNotMatch(byId.changed, /Last scan time is Unknown/);
  assert.match(byId.portfolio, /unavailable/i);
  assert.doesNotMatch(byId.portfolio, /Holdings were not loaded/);
  assert.match(byId.pending, /unavailable/i);
  assert.doesNotMatch(byId.pending, /No pending approvals are stored/);
  assert.match(byId.opportunity, /unavailable/i);
  assert.equal(brief.lead, "");
});

test("stale scan copy uses the payload freshness budget", () => {
  const oldScan = new Date(Date.now() - 180_000).toISOString();
  const brief = buildCioBriefing({
    scan: {
      last_scan: { at: oldScan, signals_found: 1 },
      provenance: { as_of: oldScan, stale_after_sec: 120 },
    },
  });
  const answer = brief.items.find((item) => item.id === "changed").answer;
  assert.match(answer, /Scan freshness budget 120s/);
  assert.match(answer, /older than the 120s freshness budget/);
  assert.doesNotMatch(answer, /3600s freshness budget/);
});

test("unknown quote and portfolio clocks are not labeled stale", () => {
  const unknown = quoteClockVerdict({ quote_ok: true, quote_health: {}, provenance: {} });
  assert.equal(unknown.stale, null);
  assert.equal(unknown.asOf, null);
  const unknownHtml = cioBriefingHtml(buildCioBriefing({ health: { quote_ok: true, quote_health: {}, provenance: {} } }));
  assert.match(unknownHtml, /Quote clock Unknown/);
  assert.doesNotMatch(unknownHtml, /Quote stale vs/);

  const failedNoClock = quoteClockVerdict({ quote_ok: false });
  assert.equal(failedNoClock.asOf, null);
  assert.notEqual(failedNoClock.stale, true);
  const failedHtml = cioBriefingHtml(buildCioBriefing({ health: { quote_ok: false, connection_state: "degraded" } }));
  assert.match(failedHtml, /Quote clock Unknown|Quote probe failed/);
  assert.doesNotMatch(failedHtml, /Quote stale vs/);

  const missingAsOf = buildCioBriefing({
    portfolio: { positions_count: 1, total_market_value: 10, provenance: { fetched_at: "2026-12-29T17:00:00Z" } },
  });
  const trust = missingAsOf.items.find((item) => item.id === "trust").answer;
  assert.match(trust, /Portfolio as-of Unknown/);
  assert.doesNotMatch(trust, /Portfolio as-of .*stale/i);

  const storedNull = buildCioBriefing({
    portfolio: { positions_count: 1, total_market_value: 10, provenance: { as_of: null } },
  });
  const storedNullTrust = storedNull.items.find((item) => item.id === "trust").answer;
  assert.match(storedNullTrust, /Portfolio as-of null/);
  assert.match(storedNullTrust, /Portfolio freshness Unknown/);
  assert.doesNotMatch(storedNullTrust, /stale/i);
});

test("stale portfolio as-of is labeled stale against its budget", () => {
  const old = new Date(Date.now() - 900_000).toISOString();
  const brief = buildCioBriefing({
    portfolio: {
      positions_count: 1,
      total_market_value: 10,
      provenance: { as_of: old, fetched_at: old, stale_after_sec: 300 },
    },
  });
  const trust = brief.items.find((item) => item.id === "trust").answer;
  assert.match(trust, /Portfolio as-of .* stale/i);
  assert.match(trust, /300s/);
});

test("briefing html stays backward compatible and can announce partial retry", () => {
  const brief = buildCioBriefing({});
  const plain = cioBriefingHtml(brief);
  assert.match(plain, /CIO briefing/);
  assert.match(plain, /Decision support only/);
  assert.doesNotMatch(plain, /data-cio-retry/);

  const partial = cioBriefingHtml(brief, { state: "partial", retry: true });
  assert.match(partial, /data-cio-retry/);
  assert.match(partial, /Retry briefing feeds/);
  assert.match(partial, /role="status"/);
});

test("opportunity link is correct on first render without DOM mutation", () => {
  const brief = buildCioBriefing({
    scan: { last_scan: { signals: [{ ticker: "BRK.B" }] } },
  });
  const opportunity = brief.items.find((item) => item.id === "opportunity");
  assert.equal(opportunity.href, "/?screen=research&section=company&ticker=BRK.B");
  assert.match(cioBriefingHtml(brief), /section=company&amp;ticker=BRK\.B/);
  const missing = buildCioBriefing({});
  assert.equal(missing.items.find((item) => item.id === "opportunity").href, "/?screen=operations&section=scan");
});

test("invalid lead ticker is rejected and opportunity stays on the scan alias", () => {
  const brief = buildCioBriefing({
    scan: { last_scan: { signals: [{ ticker: "javascript:alert(1)" }, { ticker: "123" }, { ticker: "TOOLONGTICKER" }] } },
  });
  assert.equal(brief.lead, "");
  const opportunity = brief.items.find((item) => item.id === "opportunity");
  assert.equal(opportunity.href, "/?screen=operations&section=scan");
  assert.match(opportunity.answer, /Opportunity rank is Unknown/);
  assert.match(opportunity.answer, /not a valid company ticker/);
  const html = cioBriefingHtml(brief);
  assert.doesNotMatch(html, /ticker=JAVASCRIPT/);
  assert.doesNotMatch(html, /section=company/);
  assert.match(html, /Decision support only/);
  assert.doesNotMatch(html, /place(?:s)? an order|approveTrade|data-approve/i);
});

test("editorial briefing renders measured KPI metrics and keeps unknown distinct from zero", () => {
  const now = new Date().toISOString();
  const b = buildCioBriefing({
    scan: { last_scan: { at: now, signals_found: 0 } },
    portfolio: { positions_count: 0, total_market_value: 0, provenance: { as_of: null } },
    pending: [],
    health: { quote_ok: true, quote_health: { as_of: now }, provenance: { stale_after_sec: 600 } },
  });
  const metrics = Object.fromEntries(b.metrics.map((m) => [m.id, m.value]));
  assert.deepEqual(metrics, { scan: "0", book: "$0", decisions: "0", clock: "Within budget" });
  const html = cioBriefingHtml(b);
  assert.match(html, /class="cio-briefing-metrics" aria-label="Measured desk status"/);
  assert.match(html, /data-cio-metric="book"/);
  assert.match(html, /as-of not supplied/);
  assert.match(html, /<time datetime="/);
  assert.ok(html.includes(now));
  assert.equal((html.match(/data-cio-item="/g) || []).length, 7);
  const unknown = buildCioBriefing({ feeds: { scan: { ok: false }, pending: { ok: false } } });
  assert.equal(unknown.metrics.find((m) => m.id === "scan").value, "Unavailable");
  assert.equal(unknown.metrics.find((m) => m.id === "decisions").value, "Unavailable");
  assert.equal(buildCioBriefing({}).metrics.find((m) => m.id === "decisions").value, "Unknown");
});
