import test from "node:test";
import assert from "node:assert/strict";

import {
  CLOCK_NAMES,
  applyFreshness,
  applyProvenance,
  buildClocks,
  clockFor,
  dailyBarFreshness,
  dailyBarObservation,
  freshnessLabel,
  intelProvenance,
  observationLabel,
  quoteFreshness,
  quoteObservation,
  readProvenance,
} from "../../webapp/static/modules/freshness.js";
import { laneTimeline, marketTimeline } from "../../webapp/static/panels/cockpit.js";
import { healthQuoteView, healthScanView } from "../../webapp/static/panels/healthRibbon.js";
import { scanProvenance, scanSurface } from "../../webapp/static/modules/todayBoot.js";
import { researchCheckFreshness, researchPortfolioFreshness } from "../../webapp/static/screens/research.js";

const MONDAY_OPEN = Date.parse("2026-12-28T16:00:00Z");
const AFTER_CHRISTMAS = Date.parse("2026-12-26T17:00:00Z");

function fakeEl() {
  const attrs = {};
  return {
    attrs,
    dataset: {},
    textContent: "",
    hidden: false,
    children: [],
    closest(sel) {
      const s = String(sel || "");
      if (!s || s.includes("dataStreamsHealth") || s.includes("researchSourceCoverageSection") || s.includes("platformRefreshSection")) {
        return { id: "dataStreamsHealth" };
      }
      return null;
    },
    setAttribute(k, v) { attrs[k] = String(v); },
    getAttribute(k) { return attrs[k] ?? null; },
    replaceChildren(...kids) { this.children = kids; },
    appendChild(kid) { this.children.push(kid); },
  };
}

test("a partial session bar is judged by the last completed bar", () => {
  const obs = dailyBarObservation("2026-12-28", { capturedAt: "2026-12-28T15:00:00Z", now: MONDAY_OPEN });
  assert.equal(obs.barComplete, false);
  assert.equal(obs.lastCompletedBar, "2026-12-24");
  assert.equal(obs.state, "fresh");
  assert.match(obs.reason, /^Partial session bar 2026-12-28\./);
  assert.equal(obs.reason.includes("2026-12-28 covers"), false);
  assert.match(observationLabel(obs), /partial session/);
});

test("daily bars age by NYSE sessions", () => {
  assert.equal(dailyBarFreshness("2026-12-24", AFTER_CHRISTMAS).state, "fresh");
  assert.equal(dailyBarFreshness("2026-12-23", AFTER_CHRISTMAS).state, "stale");
  assert.equal(dailyBarFreshness("2026-12-18", Date.parse("2026-12-20T17:00:00Z")).state, "fresh");
  assert.equal(dailyBarFreshness("2026-12-18", Date.parse("2026-12-21T21:30:00Z")).sessionsBehind, 1);
  assert.equal(dailyBarFreshness(null, MONDAY_OPEN).state, "unknown");
  assert.equal(observationLabel(dailyBarObservation(null)), "Market-data cutoff unknown");
});

test("quotes are live only with a recent in-session print", () => {
  const recent = new Date(MONDAY_OPEN - 30_000).toISOString();
  assert.equal(quoteFreshness(recent, MONDAY_OPEN).live, true);
  const closed = quoteObservation("2026-12-24T18:00:00Z", { now: AFTER_CHRISTMAS });
  assert.equal(closed.state, "fresh");
  assert.equal(closed.live, false);
  assert.match(observationLabel(closed), /market closed/);
  assert.equal(quoteFreshness(null, MONDAY_OPEN).state, "unknown");
});

test("stale live provenance is downgraded", () => {
  const old = new Date(Date.now() - 10 * 86_400_000).toISOString();
  const read = readProvenance({ kind: "live", source: "schwab", as_of: old, fetched_at: new Date().toISOString() });
  assert.equal(read.kind, "delayed");
  assert.equal(read.stale, true);
  const bar = readProvenance({ kind: "live", basis: "daily_bar", as_of: "2020-01-02" });
  assert.equal(bar.kind, "delayed");
  assert.equal(bar.clock, "market_cutoff");
  assert.equal(readProvenance({ kind: "live", as_of: null }).label, "Unknown");
});

test("freshness labels name their clock", () => {
  const iso = new Date(Date.now() - 5_000).toISOString();
  assert.equal(clockFor({ surface: "scan_results", source: "/api/scan" }), "scan_completed_at");
  assert.match(freshnessLabel({ asOf: iso, surface: "scan_results" }), /^scan \d+s ago/);
  assert.match(freshnessLabel({ asOf: iso, surface: "intel" }), /^calculated /);
  const el = fakeEl();
  applyFreshness(el, { asOf: null, surface: "portfolio", unavailable: "no quote" });
  assert.equal(el.attrs["data-freshness"], "unknown");
  assert.match(el.attrs.title, /Market observation: unknown/);
  assert.deepEqual(Object.keys(buildClocks()), [...CLOCK_NAMES]);
});

test("painted provenance exposes its clock", () => {
  const prior = globalThis.document;
  globalThis.document = { createElement: () => fakeEl() };
  try {
    const host = fakeEl();
    applyProvenance(host, { kind: "delayed", basis: "daily_bar", as_of: "2020-01-02", source: "schwab" });
    assert.equal(host.dataset.clock, "market_cutoff");
    assert.equal(host.dataset.freshness, "stale");
    assert.match(host.children[1].textContent, /behind the last completed session/);
  } finally {
    globalThis.document = prior;
  }
});

test("cockpit keeps scan completion apart from the regime cutoff", () => {
  const legacy = marketTimeline(
    { provenance: { as_of: "2026-12-28T15:59:00Z", is_stale: false } },
    { requestedAt: "2026-12-28T16:00:00Z", now: MONDAY_OPEN },
  );
  assert.equal(legacy.state, "unknown");
  assert.notEqual(legacy.state, "fresh");
  assert.equal(legacy.observations.scan.state, "fresh");
  assert.equal(legacy.clocks.requested_at, "2026-12-28T16:00:00.000Z");

  const timeline = {
    primary: "regime",
    clocks: { scan_completed_at: "2026-12-28T15:59:00+00:00" },
    observations: {
      regime: { name: "regime", basis: "daily_bar", source_at: "2026-12-22", cutoff: { bar_complete: true } },
    },
  };
  const read = marketTimeline({ timeline }, { now: MONDAY_OPEN });
  assert.equal(read.state, "stale");
  assert.equal(read.primary.sourceAt, "2026-12-22");
  assert.equal(laneTimeline({ provenance: { as_of: "2026-12-28T16:00:00Z" } }, "portfolio").state, "unknown");
});

test("System does not call an answered probe live without a current quote", () => {
  const base = { quoteOk: true, deepReachable: true, now: MONDAY_OPEN };
  assert.equal(healthQuoteView(base).label, "answered");
  assert.equal(healthQuoteView({ ...base, quoteHealth: { as_of: "2026-12-28T15:59:30Z" } }).label, "live");
  assert.equal(healthQuoteView({ ...base, quoteHealth: { as_of: "2026-12-28T14:00:00Z" } }).label, "stale");
  assert.equal(
    healthQuoteView({ ...base, quoteHealth: { as_of: "2026-12-28T15:59:30Z", fallback: "prior_close" } }).label,
    "prior close",
  );
  const scan = healthScanView({ at: "2026-12-28T15:59:00Z", diagnostics: {} }, MONDAY_OPEN);
  assert.equal(scan.scan.state, "fresh");
  assert.equal(scan.regime.state, "unknown");
});

test("Today, Research and Intel share the same vocabulary", () => {
  const surface = scanSurface({ phase: "ready", scanAt: "2026-12-28T15:59:00Z", rowCount: 0, now: MONDAY_OPEN });
  assert.equal(typeof surface.detail, "string");
  const today = scanProvenance({
    scanAt: "2026-12-28T15:59:00Z",
    diagnostics: { regime_market_cutoff: "2026-12-24" },
    now: MONDAY_OPEN,
  });
  assert.equal(today.regime.state, "fresh");

  assert.equal(researchPortfolioFreshness({ provenance: { kind: "live", as_of: null } }, MONDAY_OPEN).value, "");
  const recorded = researchPortfolioFreshness(
    { provenance: { kind: "live", as_of: null, fetched_at: "2026-12-28T15:59:00Z", source: "schwab account positions" } },
    MONDAY_OPEN,
  );
  assert.equal(recorded.value, "");
  assert.equal(recorded.obs, null);
  assert.equal(researchCheckFreshness({ ticker: "AAPL", asOf: "2026-12-24" }, MONDAY_OPEN).obs.state, "dated");
  assert.equal(researchCheckFreshness({ asOf: "2026-12-28T16:00:00.000Z" }, MONDAY_OPEN).obs.state, "unknown");

  const intel = intelProvenance(
    { computed_at: "2026-12-28T15:59:00Z", sources: { history_as_of: "2026-12-22T00:00:00" } },
    MONDAY_OPEN,
  );
  assert.equal(intel.calculated.state, "fresh");
  assert.equal(intel.bars.state, "stale");
  assert.equal(intel.chain.state, "unknown");
});
