import test from "node:test";
import assert from "node:assert/strict";

import {
  formFromPrefill,
  journalShellHtml,
  normalizeJournalTicker,
  payloadFromForm,
  pillar4InflectionHtml,
  pillar4LabelFrom,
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
      { id: "business_about_to_inflect", score: 4, passed: true, evidence: "Revenue +8%" },
    ],
    suggested_entry: 42.5,
    suggested_stop: 37.4,
    pillar_4_label: "Business about to inflect",
    pillar_labels: { pillar_4: "Business about to inflect" },
    pillar4_inflection: {
      checks: {
        accelerating_revenue_growth: true,
        margins_inflecting_up: true,
        losses_narrowing: true,
        tier_1_2_catalyst_pending: true,
      },
      shrinking_revenue_note: "Shrinking revenue is allowed only when a Tier 1 (binary) catalyst is pending.",
    },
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
  const html = pillarCardsHtml(form.pillars, samplePrefill(), samplePrefill().pillar4_inflection);
  assert.match(html, /Capital flows/);
  assert.match(html, /Up-volume 1.8x/);
  assert.match(html, /data-pillar="business_about_to_inflect"/);
  assert.match(html, /Business about to inflect/);
  assert.doesNotMatch(html, /Quality growth/);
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

test("Pillar 4 label is config-driven and shows inflection evidence", () => {
  const custom = {
    pillar_4_label: "Custom inflection label",
    pillar_labels: { pillar_4: "Custom inflection label" },
  };
  assert.equal(pillar4LabelFrom(custom), "Custom inflection label");
  const html = [
    journalShellHtml(custom, samplePrefill().pillar4_inflection),
    pillarCardsHtml(samplePrefill().pillars, custom, samplePrefill().pillar4_inflection),
    pillar4InflectionHtml({
      checks: { accelerating_revenue_growth: true },
      shrinking_revenue_note: "Shrinking revenue is allowed only when a Tier 1 (binary) catalyst is pending.",
      tier1_shrinking_revenue_exception: true,
    }),
  ].join("");
  assert.match(html, /Custom inflection label/);
  assert.match(html, /Inflection evidence/);
  assert.match(html, /Accelerating revenue growth/);
  assert.match(html, /Tier 1 \(binary\) catalyst is pending/);
  assert.match(html, /Tier 1 catalyst pending: shrinking revenue is allowed/);
  assert.doesNotMatch(html, /Quality growth/);
  const escaped = pillarCardsHtml(
    [{ id: "business_about_to_inflect", score: 3, passed: false, evidence: "ok" }],
    { pillar_4_label: "<script>alert(1)</script>" },
    { shrinking_revenue_note: "<img src=x onerror=alert(1)>" },
  );
  assert.equal(escaped.includes("<script>"), false);
  assert.equal(escaped.includes("<img"), false);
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
