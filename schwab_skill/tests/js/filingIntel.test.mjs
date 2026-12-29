import test from "node:test";
import assert from "node:assert/strict";

import { filingIntelHtml, filingIntelView, filingsBlockHtml } from "../../webapp/static/modules/filingIntel.js";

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
