import test from "node:test";
import assert from "node:assert/strict";

import { iwmGateHtml, iwmGateView, iwmSparklineSvg } from "../../webapp/static/modules/iwmGate.js";

const cashPayload = {
  status: "ok",
  symbol: "IWM",
  as_of: "2026-12-30",
  close: 262.43,
  sma200: 280.65,
  gap_pct: -6.49,
  gap_dollars: -18.22,
  gate_open: false,
  state: "CASH",
  days_in_current_state: 12,
  rule_label: "B0_IWM: Long-only when IWM >= 200-day SMA; 100% cash below",
  history: [
    { date: "2026-12-29", close: 266.58, sma200: 280.7, gap_pct: -5.03 },
    { date: "2026-12-30", close: 262.43, sma200: 280.65, gap_pct: -6.49 },
  ],
};

test("CASH rendering shows the closed-gate badge and measured gap", () => {
  const view = iwmGateView({ ok: true, data: cashPayload });
  assert.equal(view.state, "blocked");
  assert.equal(view.badge, "CASH — GATE CLOSED");
  const html = iwmGateHtml(view);
  assert.match(html, /CASH — GATE CLOSED/);
  assert.match(html, /262\.43 vs 280\.65 \(-6\.49%\)/);
  assert.match(html, /2026-12-30/);
  assert.match(html, /Days in state/);
  assert.doesNotMatch(html, /Place order|Approve/i);
});

test("RISK ON rendering uses the open-gate badge", () => {
  const view = iwmGateView({
    ok: true,
    data: {
      ...cashPayload,
      close: 285.1,
      sma200: 280.65,
      gap_pct: 1.59,
      gap_dollars: 4.45,
      gate_open: true,
      state: "RISK_ON",
    },
  });
  assert.equal(view.state, "success");
  assert.equal(view.badge, "RISK ON");
  assert.match(iwmGateHtml(view), /RISK ON/);
});

test("sparkline SVG includes close and dashed SMA curves with an accessible title", () => {
  const svg = iwmSparklineSvg(cashPayload.history);
  assert.match(svg, /<svg[^>]*role="img"/);
  assert.match(svg, /aria-label="IWM close versus 200-day SMA over 2 sessions"/);
  assert.match(svg, /<title>IWM close versus 200-day SMA over 2 sessions<\/title>/);
  assert.match(svg, /class="iwm-gate-close"/);
  assert.match(svg, /class="iwm-gate-sma"/);
  assert.match(svg, /<polyline /);
  const html = iwmGateHtml(iwmGateView({ ok: true, data: cashPayload }));
  assert.match(html, /<svg /);
});

test("missing cache stays unknown and offers retry", () => {
  const view = iwmGateView({ ok: true, data: { status: "unavailable", reason: "cache_missing" } });
  assert.equal(view.state, "empty");
  assert.match(iwmGateHtml(view), /data-iwm-gate-retry/);
  assert.doesNotMatch(iwmGateHtml(view), /262\.43/);
});

test("insufficient history stays partial and does not invent an SMA", () => {
  const view = iwmGateView({ ok: true, data: { status: "insufficient_history", bars: 199 } });
  assert.equal(view.state, "partial");
  assert.equal(view.badge, "INSUFFICIENT HISTORY");
  const html = iwmGateHtml(view);
  assert.match(html, /Need 200 IWM sessions/);
  assert.match(html, /Bars on file: 199/);
  assert.doesNotMatch(html, /<svg /);
});

function sparklineNumbers(svg) {
  return [...svg.matchAll(/-?\d+(?:\.\d+)?/g)].map((match) => Number(match[0]));
}

test("flat sparkline series keeps finite coordinates and an accessible label", () => {
  const svg = iwmSparklineSvg([
    { date: "2026-12-29", close: 100, sma200: 100, gap_pct: 0 },
    { date: "2026-12-30", close: 100, sma200: 100, gap_pct: 0 },
    { date: "2026-12-31", close: 100, sma200: 100, gap_pct: 0 },
  ]);
  assert.match(svg, /role="img"/);
  assert.match(svg, /aria-label="IWM close versus 200-day SMA over 3 sessions"/);
  assert.match(svg, /<title>IWM close versus 200-day SMA over 3 sessions<\/title>/);
  assert.doesNotMatch(svg, /NaN|Infinity/);
  for (const value of sparklineNumbers(svg)) {
    assert.equal(Number.isFinite(value), true);
  }
});

test("sparkline drops NaN and Infinity rows instead of emitting bad coordinates", () => {
  const svg = iwmSparklineSvg([
    { date: "2026-12-28", close: Number.NaN, sma200: 100 },
    { date: "2026-12-29", close: 101, sma200: Number.POSITIVE_INFINITY },
    { date: "2026-12-30", close: 102, sma200: 100.5 },
    { date: "2026-12-31", close: 103, sma200: 100.75 },
  ]);
  assert.match(svg, /over 2 sessions/);
  assert.doesNotMatch(svg, /NaN|Infinity/);
  for (const value of sparklineNumbers(svg)) {
    assert.equal(Number.isFinite(value), true);
  }
  assert.equal(iwmSparklineSvg([{ close: 100, sma200: 100 }]), "");
});

test("tile HTML escapes hostile as-of and rule text", () => {
  const html = iwmGateHtml(
    iwmGateView({
      ok: true,
      data: {
        ...cashPayload,
        as_of: '"><img src=x onerror=alert(1)>',
        rule_label: "<script>alert(1)</script>",
      },
    }),
  );
  assert.doesNotMatch(html, /<script>/);
  assert.doesNotMatch(html, /<img /);
  assert.match(html, /&quot;&gt;&lt;img src=x onerror=alert\(1\)&gt;/);
  assert.match(html, /&lt;script&gt;alert\(1\)&lt;\/script&gt;/);
});
