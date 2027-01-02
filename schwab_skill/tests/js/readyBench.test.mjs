import test from "node:test";
import assert from "node:assert/strict";

import { readyBenchHtml, readyBenchView } from "../../webapp/static/modules/readyBench.js";

function sampleRow(overrides = {}) {
  return {
    ticker: "KLIC",
    tags: ["Cyclical exception"],
    last_close: 54.1,
    last_date: "2026-12-30",
    stale: false,
    floor_low: 52.99,
    floor_high: 55.15,
    starter_low: 52.99,
    starter_high: 55.15,
    stop_low: 49.15,
    stop_high: 49.45,
    adds: [62.79, 66.19],
    action_label: "earnings ~Feb 3",
    zone_status: { id: "in_starter_zone", label: "In starter zone", color: "green" },
    distances: { floor_pct: -2.05, starter_pct: 0, stop_pct: -8.6, next_add_pct: 16.06 },
    days_to_trim: { calendar_days: 35, trading_days: 25, urgent: false },
    hard_stop_pct: -12,
    size_scale_vs_normal: 1,
    sizing_plan_r: {
      risk_per_share: 3.54,
      starter_risk_r: 0.5,
      add_risk_r: 0.25,
      hard_stop_pct: -12,
      size_scale_vs_normal: 1,
      adds: [
        { level: 62.79, within_add_rail: true },
        { level: 66.19, within_add_rail: false },
      ],
    },
    filing_intel: {
      event_count: 2,
      latest_event_date: "2026-12-15",
      latest_headline: "Capacity update",
      api_href: "/api/filing-intel/ticker/KLIC",
      ui_href: "/?screen=research&section=filings&ticker=KLIC",
    },
    ...overrides,
  };
}

function sampleData(overrides = {}) {
  return {
    display_only: true,
    execution_enabled: false,
    cash_banner: null,
    rails: {
      system: "B0_IWM",
      direction: "long_only",
      min_slots: 4,
      max_slots: 6,
      max_slots_label: "4-6",
      hard_stop_pct: -12,
      default_hard_stop_pct: -12,
      tier1_hard_stop_pct: -25,
      tier1_size_scale: 0.48,
      risk_per_trade_pct: 2,
      rails_note:
        "Tier 1: -25% hard stop and 0.48x starter size so dollar risk matches a -12% stop at normal size (2% risk rule). Tiers 2-4: -12% and 1.0x. Display & planning only — no order execution.",
      max_position_pct: 20,
      add_max_above_entry_pct: 20,
      pre_earnings_trim: true,
      sizing_plan: "Hard floor first: 1/2 starter at the low, then +1/4 on a new breakout or retest",
    },
    iwm_gate: {
      gate_open: true,
      state: "RISK_ON",
      last_close: 250.1,
      sma200: 240.0,
      pct_gap: 4.2,
      as_of: "2026-12-30",
    },
    rows: [sampleRow()],
    ...overrides,
  };
}

test("error envelope renders retry and no order controls", () => {
  const view = readyBenchView({ ok: false, error: "desk missing" });
  assert.equal(view.state, "error");
  const html = readyBenchHtml(view);
  assert.match(html, /Ready bench unavailable/);
  assert.match(html, /data-ready-bench-retry/);
  assert.doesNotMatch(html, /Place order|Approve/i);
});

test("success renderer shows gate, rails, KLIC tag, and filing link", () => {
  const view = readyBenchView({ ok: true, data: sampleData() });
  assert.equal(view.state, "success");
  const html = readyBenchHtml(view);
  assert.match(html, /Risk on/);
  assert.match(html, />IWM</);
  assert.doesNotMatch(html, /RISK_ON/);
  assert.doesNotMatch(html, /B0_IWM/);
  assert.match(html, /KLIC/);
  assert.match(html, /Cyclical exception/);
  assert.match(html, /ready-bench-tag--cyclical/);
  assert.match(html, /Buy zone/);
  assert.match(html, /ready-bench-zone--green/);
  assert.match(html, /Risk\/share 3\.54/);
  assert.match(html, /0\.5R/);
  assert.doesNotMatch(html, /within \+20% rail/);
  assert.doesNotMatch(html, /outside \+20% rail/);
  const rPlan = html.match(/ready-bench-sizing[\s\S]*?<\/div>/);
  assert.ok(rPlan);
  assert.doesNotMatch(rPlan[0], /1\/2 starter/);
  assert.doesNotMatch(rPlan[0], /normal starter/);
  assert.match(html, /\/api\/filing-intel\/ticker\/KLIC/);
  assert.match(html, /section=filings&amp;ticker=KLIC/);
  assert.match(html, /rb-rules-details/);
  assert.match(html, /Sizing rules/);
  assert.match(html, /Hard floor first/);
  assert.match(html, /0.48x/);
  assert.match(html, /-25/);
  assert.doesNotMatch(html, /Display only/);
  assert.doesNotMatch(html, /Display &amp; planning only/);
  assert.match(html, /Stop -12%/);
  assert.match(html, /1.00x starter/);
  assert.match(html, /aria-label="IWM gate Risk on"/);
  assert.match(html, /tabindex="0"/);
});

test("Tier 1 row shows the wider stop and smaller starter size", () => {
  const view = readyBenchView({
    ok: true,
    data: sampleData({
      rows: [
        sampleRow({
          ticker: "NTCT",
          catalyst_tier: 1,
          hard_stop_pct: -25,
          size_scale_vs_normal: 0.48,
          sizing_plan_r: {
            risk_per_share: 3.54,
            starter_risk_r: 0.24,
            add_risk_r: 0.12,
            hard_stop_pct: -25,
            size_scale_vs_normal: 0.48,
            adds: [],
          },
        }),
      ],
    }),
  });
  const html = readyBenchHtml(view);
  assert.match(html, /Stop -25%/);
  assert.match(html, /0.48x starter/);
  assert.match(html, /rb-rules-details/);
  assert.doesNotMatch(html, /Display &amp; planning only/);
});

test("cash gate surfaces the IWM banner", () => {
  const view = readyBenchView({
    ok: true,
    data: sampleData({
      cash_banner: "CASH — IWM below 200-day SMA",
      iwm_gate: { gate_open: false, state: "CASH", last_close: 200, sma200: 220, pct_gap: -9.1, as_of: "2026-12-30" },
    }),
  });
  const html = readyBenchHtml(view);
  assert.match(html, /Cash/);
  assert.match(html, /ready-bench-pill--bad/);
  assert.match(html, /200\.00/);
  assert.match(html, /220\.00/);
  assert.match(html, /-9\.10%/);
  assert.doesNotMatch(html, /Cash — IWM below 200d/);
});

test("renderer escapes filing headlines", () => {
  const view = readyBenchView({
    ok: true,
    data: sampleData({
      rows: [sampleRow({ filing_intel: { event_count: 1, latest_headline: "<script>x</script>", api_href: "/api/filing-intel/ticker/KLIC", ui_href: "#filingIntelSection" } })],
    }),
  });
  const html = readyBenchHtml(view);
  assert.match(html, /&lt;script&gt;x&lt;\/script&gt;/);
  assert.doesNotMatch(html, /<script>x<\/script>/);
});

test("ready bench desk displays four-pillar candidates without order controls", () => {
  const view = readyBenchView({
    ok: true,
    data: sampleData({
      pillar_4_label: "Inflection watch",
      four_pillar_candidates: [
        {
          ticker: "NTCT",
          rank: 1,
          pillars_passed: 4,
          catalyst_tier: 2,
          flow_score: 70.5,
          brief_url: "/api/research-briefs/NTCT",
          bench_member: true,
          summary: "4/4 pillars; bench",
        },
      ],
    }),
  });
  const html = readyBenchHtml(view);
  assert.match(html, /Four-pillar candidates/);
  assert.match(html, /NTCT/);
  assert.match(html, /Inflection watch/);
  assert.match(html, /\/api\/research-briefs\/NTCT/);
  assert.doesNotMatch(html, /Place order|Approve/i);
});

test("renderer rejects unsafe filing hrefs and unknown zone colors", () => {
  const view = readyBenchView({
    ok: true,
    data: sampleData({
      rows: [
        sampleRow({
          zone_status: { id: "in_starter_zone", label: "In starter zone", color: "green\" onclick=\"alert(1)" },
          filing_intel: {
            event_count: 1,
            latest_headline: "Capacity update",
            api_href: "/api/filing-intel/ticker/KLIC",
            ui_href: "javascript:alert(1)",
          },
        }),
      ],
    }),
  });
  const html = readyBenchHtml(view);
  assert.doesNotMatch(html, /javascript:/i);
  assert.doesNotMatch(html, /onclick=/i);
  assert.match(html, /href="#filingIntelSection"/);
  assert.match(html, /ready-bench-zone--muted/);
});

test("zone pills stay short and filing summaries collapse long bracketed text", () => {
  const view = readyBenchView({
    ok: true,
    data: sampleData({
      rows: [
        sampleRow({
          zone_status: { id: "between_starter_and_stop", label: "between starter and stop", color: "amber" },
          filing_intel: {
            event_count: 208,
            latest_event_date: "2020-11-06",
            latest_headline: "[Working-capital drain widened after the 10-Q restated inventory and receivables]",
            api_href: "/api/filing-intel/ticker/KLIC",
            ui_href: "/?screen=research&section=filings&ticker=KLIC",
          },
        }),
      ],
    }),
  });
  const html = readyBenchHtml(view);
  assert.match(html, /Near stop/);
  assert.doesNotMatch(html, /between starter and stop/);
  assert.match(html, /rb-filing-details/);
  assert.match(html, /208 events/);
  assert.doesNotMatch(html, /\[Working-capital/);
  assert.match(html, /Working-capital drain widened/);
  const summary = html.match(/rb-filing-details[\s\S]*?<summary>([^<]*)<\/summary>/);
  assert.ok(summary);
  assert.ok(summary[1].length <= 64);
});
