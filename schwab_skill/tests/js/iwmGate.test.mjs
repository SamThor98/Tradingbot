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
