import test from "node:test";
import assert from "node:assert/strict";

import { catalystTierBadgeHtml, filingIntelHtml, filingIntelView, filingsBlockHtml } from "../../webapp/static/modules/filingIntel.js";

test("empty filing intel view renders empty state", () => {
  const view = filingIntelView({ ok: true, data: { regime: { open: false } } }, { ok: true, data: { rows: [] } }, { ok: true, data: { events: [] } });
  assert.equal(view.state, "empty");
  const html = filingIntelHtml(view);
  assert.match(html, /No floor-screen rows/);
  assert.match(html, /Ask filings/);
});

test("ready view escapes evidence and lists floor rows", () => {
  const view = filingIntelView(
    { ok: true, data: { llm_available: false, regime: { open: false, iwm_close: 1, iwm_sma200: 2 } } },
    { ok: true, data: { rows: [{ ticker: "PLAB", tier: "base_watch", hard_floor: 17.85, chart_floor_weeks: 3, ttm_fcf: -1, through_cycle_fcf: 10, action: "wait_for_base" }] } },
    { ok: true, data: { events: [{ ticker: "PLAB", event_date: "2026-12-28", severity: 3, summary: "Buyback", evidence: "<script>x</script>", source: "8-K", cik: "0000318833", accession: "0000318833-26-000001" }] } },
  );
  const html = filingIntelHtml(view);
  assert.match(html, /PLAB/);
  assert.match(html, /Through-cycle FCF/);
  assert.match(html, /&lt;script&gt;/);
  assert.doesNotMatch(html, /<script>x<\/script>/);
  assert.match(html, /Stored excerpt/);
  assert.match(html, /8-K/);
  assert.match(html, /2026-12-28/);
  assert.match(html, /Full document/);
});

test("long filing evidence is excerpted instead of dumped", () => {
  const evidence = `FORM 8-K CURRENT REPORT ${"Pursuant to Section 13 ".repeat(40)}`;
  const view = filingIntelView(
    { ok: true, data: { regime: { open: false } } },
    { ok: true, data: { rows: [{ ticker: "UFPI", tier: "watch" }] } },
    { ok: true, data: { events: [{ ticker: "UFPI", event_date: "2026-11-04", severity: 2, summary: "8-K", evidence }] } },
  );
  const html = filingIntelHtml(view);
  assert.match(html, /Stored excerpt/);
  assert.ok(html.length < evidence.length + 800);
  assert.match(html, /…/);
});

test("filings block empty and populated states", () => {
  assert.match(filingsBlockHtml(null), /No filing changes stored/);
  const html = filingsBlockHtml({
    ticker: "PLAB",
    filings_block: { tier: "base_watch", plan_line: "wait", events: [{ severity: 3, event_date: "2026-12-28", summary: "Buyback" }] },
  });
  assert.match(html, /What changed in filings/);
  assert.match(html, /Open in Filings/);
});

test("filing intel events render color-coded catalyst tier badges", () => {
  const view = filingIntelView(
    { ok: true, data: { regime: { open: false } } },
    { ok: true, data: { rows: [{ ticker: "PLAB", tier: "base_watch" }] } },
    {
      ok: true,
      data: {
        events: [
          { ticker: "PLAB", event_date: "2026-12-20", severity: 2, summary: "Earnings", catalyst_tier: 2, catalyst_tier_label: "T2 Major" },
          { ticker: "PLAB", event_date: "2026-12-21", severity: 1, summary: "Upgrade", catalyst_tier: 4, catalyst_tier_label: "T4 Noise — dip buy banned" },
        ],
      },
    },
  );
  const html = filingIntelHtml(view);
  assert.match(html, /catalyst-tier-badge catalyst-tier-2/);
  assert.match(html, /T2 Major/);
  assert.match(html, /catalyst-tier-badge catalyst-tier-4/);
  assert.match(html, /T4 Noise — dip buy banned/);
  assert.match(catalystTierBadgeHtml({ catalyst_tier: 1 }), /T1 Binary/);
  const block = filingsBlockHtml({
    ticker: "PLAB",
    filings_block: {
      tier: "base_watch",
      plan_line: "wait",
      events: [{ severity: 3, event_date: "2026-12-28", summary: "Phase 3", catalyst_tier: 1, catalyst_tier_label: "T1 Binary" }],
    },
  });
  assert.match(block, /T1 Binary/);
});

test("catalyst labels, sources, dates, and apostrophes are escaped", () => {
  const view = filingIntelView(
    { ok: true, data: { regime: { open: false } } },
    { ok: true, data: { rows: [{ ticker: "PLAB", tier: "base_watch" }] } },
    {
      ok: true,
      data: {
        events: [
          {
            ticker: "PLAB",
            event_date: `<img src=x onerror=alert(1)>`,
            severity: 1,
            summary: `O'Reilly <script>alert(1)</script>`,
            source: `<svg onload=alert(1)>`,
            catalyst_tier: 4,
            catalyst_tier_label: `T4 Noise <img src=x onerror=alert(1)>`,
          },
        ],
      },
    },
  );
  const html = filingIntelHtml(view);
  assert.doesNotMatch(html, /<script>alert/);
  assert.doesNotMatch(html, /<img src=x/);
  assert.doesNotMatch(html, /<svg onload/);
  assert.match(html, /O&#39;Reilly/);
  assert.match(html, /&lt;img src=x onerror=alert\(1\)&gt;/);
  const badge = catalystTierBadgeHtml({
    catalyst_tier: 1,
    catalyst_tier_label: `T1 Binary' onclick='alert(1)`,
  });
  assert.doesNotMatch(badge, /onclick='alert/);
  assert.match(badge, /T1 Binary&#39; onclick=&#39;alert\(1\)/);
});
