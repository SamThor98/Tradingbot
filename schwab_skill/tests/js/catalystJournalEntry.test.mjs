import test from "node:test";
import assert from "node:assert/strict";

import {
  formFromPrefill,
  journalShellHtml,
  normalizeJournalTicker,
  payloadFromForm,
  pillarCardsHtml,
  recentEntriesHtml,
  suggestedStopPrice,
  tierNeedsWarning,
  tierWarningHtml,
} from "../../webapp/static/modules/catalystJournalEntry.js";

function samplePrefill(overrides = {}) {
  return {
    ticker: "NTCT",
    catalyst: "Earnings and revenue guidance raised.",
    catalyst_tier: 2,
    pillars: [
      { id: "capital_flows", score: 4, passed: true, evidence: "Up-volume 1.8x" },
      { id: "price_action_confirms", score: 4, passed: true, evidence: "Close above 50d" },
      { id: "catalyst_significance", score: 5, passed: true, evidence: "Earnings beat" },
      { id: "quality_growth_business", score: 4, passed: true, evidence: "Revenue +8%" },
    ],
    suggested_entry: 42.5,
    suggested_stop: 37.4,
    ...overrides,
  };
}

test("form shell renders the fast logging fields", () => {
  const html = journalShellHtml();
  assert.match(html, /Pre-fill from Brief/);
  assert.match(html, /Log Call/);
  assert.match(html, /1 Binary/);
  assert.match(html, /2 Major/);
  assert.match(html, /3 Minor/);
  assert.match(html, /4 Noise/);
  assert.match(html, /-12% stop/);
  assert.match(html, /Sam's confidence/);
  assert.doesNotMatch(html, /Place order|Approve|Schwab/i);
});

test("prefill display fills ticker, catalyst, pillars, and plan levels", () => {
  const form = formFromPrefill(samplePrefill());
  assert.equal(form.ticker, "NTCT");
  assert.equal(form.catalyst, "Earnings and revenue guidance raised.");
  assert.equal(form.catalyst_tier, "2");
  assert.equal(form.entry_price, "42.5");
  assert.equal(form.stop_price, "37.4");
  assert.equal(form.pillars[0].passed, true);
  const html = pillarCardsHtml(form.pillars);
  assert.match(html, /Capital flows/);
  assert.match(html, /Up-volume 1.8x/);
  assert.match(html, /data-pillar="quality_growth_business"/);
});

test("Tier 3 and Tier 4 show a warning badge", () => {
  assert.equal(tierNeedsWarning(1), false);
  assert.equal(tierNeedsWarning(2), false);
  assert.equal(tierNeedsWarning(3), true);
  assert.equal(tierNeedsWarning(4), true);
  assert.match(tierWarningHtml(3), /Tier 3 Minor/);
  assert.match(tierWarningHtml(4), /Tier 4 Noise/);
  assert.equal(tierWarningHtml(2), "");
});

test("renderer escapes hostile ticker, catalyst, and evidence text", () => {
  const html = [
    pillarCardsHtml([
      {
        id: "capital_flows",
        score: 4,
        passed: true,
        evidence: "<script>alert(1)</script>",
      },
    ]),
    recentEntriesHtml([
      {
        logged_at: "2026-12-31T00:00:00Z",
        ticker: "<img src=x onerror=alert(1)>",
        catalyst: "<script>alert(1)</script>",
        catalyst_tier: 2,
        sam_confidence: "high",
        pillars_passed: 4,
      },
    ]),
    journalShellHtml(),
  ].join("");
  assert.equal(html.includes("<script>"), false);
  assert.equal(html.includes("<img"), false);
  assert.match(html, /&lt;script&gt;/);
  assert.match(html, /&lt;img/);
});

test("ticker normalize and -12 percent stop helper", () => {
  assert.equal(normalizeJournalTicker("ntct"), "NTCT");
  assert.equal(normalizeJournalTicker("bad ticker"), "");
  assert.equal(suggestedStopPrice(50), "44.00");
  const payload = payloadFromForm(formFromPrefill(samplePrefill()));
  assert.equal(payload.ticker, "NTCT");
  assert.equal(payload.catalyst_tier, 2);
  assert.equal(payload.pillars.length, 4);
});
