/**
 * Wave-6 Edge renderer red-team checks for RT5-02 and RT5-03.
 * Synthetic payloads only. No network, no dashboard reload, no DOM fetch.
 */

import test from "node:test";
import assert from "node:assert/strict";

import {
  cacheStatusHtml,
  edgeDeskResult,
  edgeHtml,
  earningsHtml,
  prospectiveHtml,
  provenanceHtml,
} from "../../webapp/static/modules/researchDesk.js";

function liveLike(overrides = {}) {
  return {
    status: "loaded",
    ledger_available: true,
    capture_authorized: true,
    plugin_live: "regime_v2_only",
    parent_locked_at: "2026-12-29T19:12:00Z",
    enrollment: { eligible_events: 0, consensus_snapshots: 56, candidate_events: 0 },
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
      counts: {
        real_events: 0,
        fixture_events: 0,
        issuer_receipts_genuine_verified: null,
        issuer_receipts_fixture_verified: null,
        measurable_events: null,
        matured_events: null,
      },
      events: [],
      locks: { ok: true },
    },
    ...overrides,
  };
}

test("old mixed fixture maturity totals stay Unknown without real-only keys", () => {
  const html = prospectiveHtml(
    liveLike({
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
  assert.match(html, /Maturity readiness<\/span><strong>Unknown<\/strong>/);
  assert.match(html, /measurable Unknown/);
  assert.match(html, /Peer readiness<\/span><strong>Unknown<\/strong>/);
  assert.match(html, /Fixture events 2 are synthetic and are not live evidence/);
  assert.doesNotMatch(html, /Maturity readiness<\/span><strong>1<\/strong>/);
  assert.doesNotMatch(html, /Peer readiness<\/span><strong>1 feasible/);
});

test("real-only aliases keep stored zeros and leave fixture maturity separate", () => {
  const html = prospectiveHtml(
    liveLike({
      readiness: {
        status: "UNMEASURED",
        ledger_state: "loaded",
        counts_are_real_only: true,
        counts: {
          real_events: 0,
          fixture_events: 2,
          issuer_receipts_genuine_verified: 0,
          issuer_receipts_fixture_verified: 2,
          measurable_events: 0,
          matured_events: 0,
          real_measurable_events: 0,
          real_matured_events: 0,
          fixture_measurable_events: 2,
          fixture_matured_events: 1,
        },
        events: [{ ticker: "AAA", fixture: true, peer_feasible: true, matured: true }],
        missing: [],
        maturity_deferred: false,
      },
    }),
  );
  assert.match(html, /Maturity readiness<\/span><strong>0<\/strong>/);
  assert.match(html, /measurable 0/);
  assert.match(html, /Peer readiness<\/span><strong>Unknown<\/strong>/);
  assert.match(html, /Fixture measurable 2/);
  assert.match(html, /Fixture matured 1/);
  assert.match(html, /Fixture maturity is synthetic and is not live evidence/);
  assert.doesNotMatch(html, /Maturity readiness<\/span><strong>1<\/strong>/);
});

test("null real-only aliases stay Unknown rather than falling back to mixed totals", () => {
  const html = prospectiveHtml(
    liveLike({
      readiness: {
        status: "UNMEASURED",
        counts: {
          real_events: 0,
          fixture_events: 2,
          measurable_events: 2,
          matured_events: 1,
          real_measurable_events: null,
          real_matured_events: null,
        },
        events: [{ ticker: "AAA", fixture: true, peer_feasible: true }],
      },
    }),
  );
  assert.match(html, /Maturity readiness<\/span><strong>Unknown<\/strong>/);
  assert.match(html, /measurable Unknown/);
  assert.doesNotMatch(html, /Maturity readiness<\/span><strong>1<\/strong>/);
});

test("peer readiness excludes fixture rows and unknown flags", () => {
  const mixed = prospectiveHtml(
    liveLike({
      readiness: {
        status: "UNMEASURED",
        counts: { real_events: 2, fixture_events: 1, real_matured_events: 0, real_measurable_events: 0 },
        events: [
          { ticker: "AAA", fixture: true, peer_feasible: true },
          { ticker: "BBB", fixture: false, peer_feasible: true },
          { ticker: "CCC", fixture: false, peer_feasible: null },
          { ticker: "DDD", peer_feasible: false },
        ],
      },
    }),
  );
  assert.match(mixed, /Peer readiness<\/span><strong>1 feasible \/ 1 assessed<\/strong>/);
  assert.doesNotMatch(mixed, /2 feasible \/ 3 assessed/);

  const unknownOnly = prospectiveHtml(
    liveLike({
      readiness: {
        status: "UNMEASURED",
        counts: { real_events: 1, fixture_events: 0 },
        events: [{ ticker: "CCC", fixture: false, peer_feasible: null }],
      },
    }),
  );
  assert.match(unknownOnly, /Peer readiness<\/span><strong>Unknown<\/strong>/);

  const storedZero = prospectiveHtml(
    liveLike({
      readiness: {
        status: "UNMEASURED",
        counts: {
          real_events: 2,
          fixture_events: 0,
          real_peer_assessed_events: 2,
          real_peer_feasible_events: 0,
        },
        events: [],
      },
    }),
  );
  assert.match(storedZero, /Peer readiness<\/span><strong>0 feasible \/ 2 assessed<\/strong>/);
});

test("naive, date-only, impossible, and future clocks do not produce measured ages", () => {
  const html = prospectiveHtml({
    provenance: {
      source: "research/out/prospective",
      last_capture_at: "2026-12-29T21:10:26",
      ledger_updated_at: "2026-12-29",
      audit_at: "2026-02-30T12:00:00Z",
    },
    readiness: { as_of: "2099-01-01T00:00:00Z", counts: {} },
  });
  assert.match(html, /Last capture 2026-12-29T21:10:26\. Age Unknown/);
  assert.match(html, /Ledger updated 2026-12-29\. Age Unknown/);
  assert.match(html, /Readiness audit 2026-02-30T12:00:00Z\. Age Unknown/);
  assert.match(html, /Readiness as-of 2099-01-01T00:00:00Z\. Age Unknown/);
  assert.doesNotMatch(html, /Age 0s/);

  const aware = prospectiveHtml(liveLike());
  assert.match(aware, /Last capture 2026-12-29T21:10:26Z\. Age \d+s/);
  assert.match(aware, /Readiness as-of 2026-12-29T21:10:27Z\. Age \d+s/);
});

test("provenance age requires a timezone-aware valid clock", () => {
  const naive = provenanceHtml({ provenance: { source: "desk", as_of: "2026-12-29T18:00:00", stale: false } });
  assert.match(naive, /as-of 2026-12-29T18:00:00/);
  assert.match(naive, /as-of age Unknown/);
  const dateOnly = provenanceHtml({ provenance: { source: "desk", as_of: "2026-12-29", stale: false } });
  assert.match(dateOnly, /as-of 2026-12-29/);
  assert.match(dateOnly, /as-of age Unknown/);
  const aware = provenanceHtml({ provenance: { source: "desk", as_of: "2026-12-29T18:00:00Z", stale: false } });
  assert.match(aware, /as-of age \d+s/);
});

test("date-only earnings business dates stay distinct from availability clocks", () => {
  const html = earningsHtml({
    rows: [{ ticker: "AAA", earnings_date: "2026-01-01", reported: true, estimate: 1, actual: 1.1 }],
  });
  assert.match(html, /2026-01-01/);
  assert.doesNotMatch(html, /Age /);
});

test("cache age still uses a measured age_sec when the timestamp is naive", () => {
  const html = cacheStatusHtml({
    cache: { age_sec: 90, last_success_at: "2026-12-29T18:00:00" },
  });
  assert.match(html, /cache age 90s/);
  const naiveOnly = cacheStatusHtml({ cache: { last_success_at: "2026-12-29T18:00:00" } });
  assert.match(naiveOnly, /cache age Unknown/);
});

test("tenant prospective and historical gaps hide injected operator counts", () => {
  const prospective = prospectiveHtml({
    status: "loaded",
    authorization: "not_authorized",
    authorized: false,
    ledger_available: true,
    enrollment: { eligible_events: 9, consensus_snapshots: 56, candidate_events: 3 },
    provenance: {
      source: "research/out/prospective",
      last_capture_at: "2026-12-29T21:10:26Z",
    },
    readiness: {
      counts: {
        real_events: 4,
        matured_events: 2,
        real_matured_events: 2,
        issuer_receipts_genuine_verified: 4,
      },
    },
    source_gaps: [{ id: "prospective_scope", label: "Prospective evidence", reason: "not authorized" }],
  });
  assert.match(prospective, /Verified eligible events<\/span><strong>Unknown<\/strong>/);
  assert.match(prospective, /Consensus snapshots<\/span><strong>Unknown<\/strong>/);
  assert.match(prospective, /Maturity readiness<\/span><strong>Unknown<\/strong>/);
  assert.match(prospective, /Issuer receipt readiness<\/span><strong>Unknown<\/strong>/);
  assert.match(prospective, /Last capture Unknown/);
  assert.doesNotMatch(prospective, /Verified eligible events<\/span><strong>9<\/strong>/);
  assert.doesNotMatch(prospective, /research\/out\/prospective/);

  const historical = edgeHtml({
    status: "unavailable",
    authorization: "not_authorized",
    authorized: false,
    verdict: "no_survivor",
    strongest_candidate: "A1_secret",
    promotion: false,
    coverage: { tickers_requested: 2744, tickers_loaded: 2727, panel_rows: 666930, weeks: 612 },
    hypothesis_rows: [{ id: "C_dur_8_12", development_n: 2117, examined_n: 2841 }],
    book_diagnosis: { n_trades: 12, pf: 1.19, expectancy: 0.01, win_rate: 0.5 },
    floors: { pf_mean: 1.2, worst_era_pf: 1.0 },
    source_gaps: [{ id: "edge_scope", label: "Historical edge", reason: "not authorized" }],
  });
  assert.match(historical, /Operator dossier counts stay hidden/);
  assert.match(historical, /tickers requested —/);
  assert.match(historical, /Historical edge/);
  assert.doesNotMatch(historical, /2744/);
  assert.doesNotMatch(historical, /2117/);
  assert.doesNotMatch(historical, /A1_secret/);
  assert.doesNotMatch(historical, /1\.20/);
  assert.doesNotMatch(historical, /C_dur_8_12/);
});

test("partial Edge source UI still keeps the surviving renderer", () => {
  const view = edgeDeskResult(
    { ok: false, user_message: "Historical dossier timed out." },
    { ok: true, data: liveLike({ headline: "Stored prospective evidence loaded." }) },
  );
  assert.equal(view.state, "success");
  assert.match(view.html, /Stored prospective evidence loaded/);
  assert.match(view.html, /Historical edge dossier unavailable/);
  assert.match(view.html, /Retry evidence sources/);
});

test("explicit unknown peer aggregate cannot fall through to individual rows", () => {
  const html = prospectiveHtml(liveLike({
    readiness: {
      status: "UNMEASURED",
      counts: { real_peer_assessed_events: null, real_peer_feasible_events: null },
      events: [{ticker: "AAA", fixture: false, peer_feasible: true}],
    },
  }));
  assert.match(html, /Peer readiness<\/span><strong>Unknown<\/strong>/);
});
