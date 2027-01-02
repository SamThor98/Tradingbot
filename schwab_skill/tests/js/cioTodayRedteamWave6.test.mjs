/**
 * Today CIO wave 6 red team: href allowlist, ticker bound, aware clocks,
 * and real-only readiness. Offline fixtures only. No live dashboard or broker.
 */

import test from "node:test";
import assert from "node:assert/strict";

import {
  CIO_EDGE_HREF,
  allowCioHref,
  awareClockLabel,
  buildCioBriefing,
  cioBriefingHtml,
  cioProspectiveReadinessHtml,
  measuredTicker,
  summarizeCioProspectiveReadiness,
} from "../../webapp/static/modules/cioBriefing.js";

const SEVEN_IDS = ["changed", "portfolio", "hurt", "opportunity", "pending", "trust", "system"];

function loadedPayload(overrides = {}) {
  return {
    status: "loaded",
    ledger_available: true,
    enrollment: {
      consensus_snapshots: 56,
      receipt_verified_snapshots: 0,
      provisional_snapshots: 56,
      candidate_events: 0,
      eligible_events: 0,
    },
    provenance: { ledger_updated_at: "2026-12-29T21:10:27Z" },
    readiness: {
      status: "UNMEASURED",
      ledger_state: "provisional",
      as_of: "2026-12-29T21:10:27Z",
      counts: {
        real_events: 0,
        measurable_events: null,
        matured_events: null,
      },
    },
    promotion: false,
    ...overrides,
  };
}

function hrefsFrom(html) {
  return [...html.matchAll(/href="([^"]*)"/g)].map((match) => match[1].replace(/&amp;/g, "&"));
}

test("seven answers remain and briefing html has no order path", () => {
  const brief = buildCioBriefing({
    scan: { last_scan: { at: "2026-12-29T14:47:00Z", signals_found: 1, signals: [{ ticker: "UFPT" }] } },
  });
  assert.deepEqual(
    brief.items.map((item) => item.id),
    SEVEN_IDS,
  );
  const html = cioBriefingHtml(brief, {
    readiness: summarizeCioProspectiveReadiness(loadedPayload(), { ok: true }),
  });
  assert.doesNotMatch(html, /Decision support only. Nothing here places or prepares an order/i);
  assert.doesNotMatch(html, /approveTrade|placeOrder|data-approve|\/api\/pending-trades\/approve/i);
  assert.equal(brief.items.length, 7);
});

test("every default CIO href is on the exact internal allowlist", () => {
  const brief = buildCioBriefing({
    scan: { last_scan: { signals: [{ ticker: "BRK.B" }] } },
  });
  for (const item of brief.items) {
    assert.equal(allowCioHref(item.href), item.href);
  }
  const html = cioBriefingHtml(brief, {
    readiness: summarizeCioProspectiveReadiness(loadedPayload(), { ok: true }),
  });
  const hrefs = hrefsFrom(html);
  assert.ok(hrefs.length >= 1);
  for (const href of hrefs) {
    assert.equal(allowCioHref(href), href);
  }
  assert.ok(hrefs.includes("/?screen=research&section=company&ticker=BRK.B"));
  assert.ok(hrefs.includes(CIO_EDGE_HREF));
});

test("renderer rejects javascript, data, protocol-relative, and off-origin hrefs", () => {
  const attacks = [
    "javascript:alert(1)",
    "data:text/html,alert(1)",
    "//evil.example/x",
    "https://evil.example/?screen=research&section=edge",
    "/?screen=research&section=edge&next=https://evil.example",
    "/?screen=research&section=company&ticker=javascript:alert(1)",
    "/?screen=research&section=company&ticker=UFPT&x=1",
    "/?screen=operations&section=pending",
  ];
  for (const href of attacks) {
    assert.equal(allowCioHref(href), "");
    const html = cioBriefingHtml({
      headline: "x",
      items: [{ id: "x", question: "Q", answer: "A", href, hrefLabel: "Go" }],
    });
    assert.doesNotMatch(html, /href="/);
    assert.match(html, /Link unavailable/);
    assert.equal(html.includes(href), false);
  }
});

test("readiness href is allowlisted and javascript readiness links stay unavailable", () => {
  const safe = cioProspectiveReadinessHtml({
    href: CIO_EDGE_HREF,
    hrefLabel: "Open Edge",
    copy: "x",
    state: "unmeasured",
  });
  assert.match(safe, /href="\/\?screen=research&amp;section=edge"/);

  const blocked = cioProspectiveReadinessHtml({
    href: "javascript:alert(1)",
    hrefLabel: "Open Edge",
    copy: "x",
    state: "ready",
  });
  assert.doesNotMatch(blocked, /href="/);
  assert.match(blocked, /Edge link unavailable/);
  assert.equal(blocked.includes("javascript:alert(1)"), false);

  const protocolRelative = cioProspectiveReadinessHtml({
    href: "//evil.example/x",
    hrefLabel: "Open Edge",
    copy: "x",
    state: "ready",
  });
  assert.doesNotMatch(protocolRelative, /href="/);
  assert.match(protocolRelative, /Edge link unavailable/);
});

test("lead ticker must match the backend company regex", () => {
  assert.equal(measuredTicker("brk.b"), "BRK.B");
  assert.equal(measuredTicker("UFPT"), "UFPT");
  for (const bad of ["javascript:alert(1)", "123", "TOOLONGTICKER", ".AAPL", "AA$", "", "AAPL AAPL"]) {
    assert.equal(measuredTicker(bad), "");
  }
  const skipped = buildCioBriefing({
    scan: { last_scan: { signals: [{ ticker: "javascript:alert(1)" }, { ticker: "UFPT" }] } },
  });
  assert.equal(skipped.lead, "UFPT");
  assert.equal(skipped.items.find((item) => item.id === "opportunity").href, "/?screen=research&section=company&ticker=UFPT");

  const onlyBad = buildCioBriefing({
    scan: { signals: [{ ticker: "javascript:alert(1)" }] },
  });
  assert.equal(onlyBad.lead, "");
  assert.equal(onlyBad.items.find((item) => item.id === "opportunity").href, "/?screen=operations&section=scan");
  const html = cioBriefingHtml(onlyBad);
  assert.equal(onlyBad.items.find((item) => item.id === "opportunity").answer, "");
  assert.doesNotMatch(html, /JAVASCRIPT%3AALERT/);
  assert.doesNotMatch(html, /ticker=/);
  assert.doesNotMatch(html, /JAVASCRIPT:ALERT\(1\)/i);
  assert.doesNotMatch(html, /javascript:/i);
});

test("markup scan names are escaped and never become a company href", () => {
  const brief = buildCioBriefing({
    scan: { last_scan: { at: "2026-12-29T14:47:00Z", signals_found: 1, signals: [{ ticker: "<img src=x onerror=alert(1)>" }] } },
  });
  assert.equal(brief.lead, "");
  assert.equal(brief.items.find((item) => item.id === "opportunity").href, "/?screen=operations&section=scan");
  const html = cioBriefingHtml(brief);
  assert.equal(html.includes("<img"), false);
  assert.equal(html.includes("<img"), false);
  assert.doesNotMatch(html, /onerror/i);
  assert.doesNotMatch(html, /section=company/);
});

test("aware clocks accept valid offsets and reject naive, date-only, and impossible values", () => {
  assert.equal(awareClockLabel("2026-12-29T21:10:27Z"), "2026-12-29T21:10:27Z");
  assert.equal(awareClockLabel("2026-12-29T16:10:27-05:00"), "2026-12-29T16:10:27-05:00");
  assert.equal(awareClockLabel("2026-12-29T21:10:27.123Z"), "2026-12-29T21:10:27.123Z");
  for (const bad of [
    "2026-12-29T21:10:27",
    "2026-12-29",
    "2026-02-31T00:00:00Z",
    "2026-13-01T00:00:00Z",
    "2026-12-29T25:00:00Z",
    "2026-12-29T21:10:27+0000",
    "not-a-clock",
    "",
  ]) {
    assert.equal(awareClockLabel(bad), "Unknown");
  }
});

test("Today readiness as-of stays Unknown for naive, date-only, and impossible clocks", () => {
  for (const bad of ["2026-12-29T21:10:27", "2026-12-29", "2026-02-31T21:10:27Z"]) {
    const summary = summarizeCioProspectiveReadiness(
      loadedPayload({
        provenance: { ledger_updated_at: bad },
        readiness: {
          status: "UNMEASURED",
          ledger_state: "provisional",
          as_of: bad,
          counts: { real_events: 0, measurable_events: null, matured_events: null },
        },
      }),
      { ok: true },
    );
    assert.equal(summary.asOf, "Unknown");
    assert.equal(summary.asOf, "Unknown");
    assert.doesNotMatch(summary.copy, new RegExp(bad.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")));
  }

  const brief = buildCioBriefing({
    scan: { last_scan: { at: "2026-12-29T14:47:00", signals_found: 1 } },
    portfolio: {
      positions_count: 1,
      total_market_value: 10,
      provenance: { as_of: "2026-12-29", fetched_at: "2026-02-31T17:00:00Z" },
    },
    health: { quote_ok: true, quote_health: { as_of: "2026-12-29T17:00:00" }, provenance: { stale_after_sec: 600 } },
  });
  assert.doesNotMatch(brief.items.find((item) => item.id === "changed").answer, /2026-12-29T14:47:00/);
  assert.doesNotMatch(brief.items.find((item) => item.id === "portfolio").answer, /2026-12-29/);
  assert.doesNotMatch(brief.items.find((item) => item.id === "portfolio").answer, /2026-02-31/);
  assert.doesNotMatch(brief.items.find((item) => item.id === "trust").answer, /2026-12-29T17:00:00/);
});

test("old mixed fixture maturity is not genuine readiness", () => {
  const summary = summarizeCioProspectiveReadiness(
    loadedPayload({
      readiness: {
        status: "UNMEASURED",
        ledger_state: "provisional",
        as_of: "2026-12-29T21:10:27Z",
        counts: {
          real_events: 0,
          fixture_events: 2,
          measurable_events: 2,
          matured_events: 1,
        },
        events: [{ fixture: true, matured: true, peer_feasible: true }],
      },
    }),
    { ok: true },
  );
  assert.equal(summary.readinessCounts.real_events, "0");
  assert.equal(summary.readinessCounts.measurable_events, "Unknown");
  assert.equal(summary.readinessCounts.matured_events, "Unknown");
  assert.equal(summary.readinessCounts.fixture_events, "2");
  assert.match(summary.copy, /Real 0/);
  assert.doesNotMatch(summary.copy, /Measurable 2/);
  assert.doesNotMatch(summary.copy, /Matured 1/);
  assert.match(summary.copy, /Fixture events 2/);
  assert.doesNotMatch(summary.copy, /Measurable events 2/);
  assert.doesNotMatch(summary.copy, /Measurable events 2/);
  assert.doesNotMatch(summary.copy, /Matured events 1/);
  assert.doesNotMatch(summary.copy, /Peer readiness/i);
  assert.doesNotMatch(summary.copy, /feasible/);
});

test("explicit real-only keys win over mixed totals and keep zero versus Unknown", () => {
  const realOnly = summarizeCioProspectiveReadiness(
    loadedPayload({
      readiness: {
        status: "UNMEASURED",
        ledger_state: "provisional",
        as_of: "2026-12-29T21:10:27Z",
        counts: {
          real_events: 0,
          fixture_events: 2,
          measurable_events: 2,
          matured_events: 1,
          real_measurable_events: null,
          real_matured_events: null,
          fixture_measurable_events: 2,
          fixture_matured_events: 1,
        },
      },
    }),
    { ok: true },
  );
  assert.equal(realOnly.readinessCounts.measurable_events, "Unknown");
  assert.equal(realOnly.readinessCounts.matured_events, "Unknown");
  assert.equal(realOnly.readinessCounts.fixture_measurable_events, "2");
  assert.equal(realOnly.readinessCounts.fixture_matured_events, "1");
  assert.match(realOnly.copy, /Fixture measurable events 2/);
  assert.match(realOnly.copy, /Fixture matured events 1/);
  assert.doesNotMatch(realOnly.copy, /Measurable events 2/);
  assert.doesNotMatch(realOnly.copy, /Matured events 1/);

  const storedZero = summarizeCioProspectiveReadiness(
    loadedPayload({
      readiness: {
        status: "UNMEASURED",
        ledger_state: "empty",
        as_of: "2026-12-29T21:10:27Z",
        counts: {
          real_events: 0,
          fixture_events: 0,
          real_measurable_events: 0,
          real_matured_events: 0,
          measurable_events: 0,
          matured_events: 0,
        },
      },
    }),
    { ok: true },
  );
  assert.equal(storedZero.readinessCounts.measurable_events, "0");
  assert.equal(storedZero.readinessCounts.matured_events, "0");
  assert.match(storedZero.copy, /Measurable 0/);
  assert.match(storedZero.copy, /Matured 0/);
  assert.match(storedZero.copy, /Fixture events 0/);
});

test("real events zero with mixed positive maturity and no fixture key still stays Unknown", () => {
  const summary = summarizeCioProspectiveReadiness(
    loadedPayload({
      readiness: {
        status: "UNMEASURED",
        ledger_state: "provisional",
        as_of: "2026-12-29T21:10:27Z",
        counts: {
          real_events: 0,
          measurable_events: 2,
          matured_events: 1,
        },
      },
    }),
    { ok: true },
  );
  assert.equal(summary.readinessCounts.measurable_events, "Unknown");
  assert.equal(summary.readinessCounts.matured_events, "Unknown");
  assert.doesNotMatch(summary.copy, /Matured events 1/);
});
