import test from "node:test";
import assert from "node:assert/strict";

import {
  TICKER_HUB_SECTION_ORDER,
  buildTickerHubUrl,
  normalizeTicker,
  renderTickerHub,
  renderTickerHubSection,
  tickerHubAnchor,
} from "../../webapp/static/modules/tickerHub.js";
import { filingIntelHtml, filingIntelView } from "../../webapp/static/modules/filingIntel.js";
import { scorecardHtml, scorecardView } from "../../webapp/static/modules/catalystScorecard.js";
import { briefHtml, tickerLink } from "../../webapp/static/modules/researchDesk.js";

test("normalizeTicker and hub URLs stay on the ticker screen", () => {
  assert.equal(normalizeTicker(" plab "), "PLAB");
  assert.equal(normalizeTicker("nope!"), "");
  assert.equal(buildTickerHubUrl("PLAB"), "/?screen=ticker&symbol=PLAB#tickerHubSection");
  assert.match(tickerHubAnchor("PLAB", "PLAB"), /screen=ticker&amp;symbol=PLAB|screen=ticker&symbol=PLAB/);
  assert.match(tickerHubAnchor("PLAB"), /ticker-hub-link/);
});

test("empty hub and missing sections fail closed", () => {
  assert.match(renderTickerHub(null), /Search a ticker/);
  const html = renderTickerHubSection({
    id: "insiders",
    title: "Insider transactions",
    why: "Open-market insider buying is a low-weight Pillar 1 input.",
    status: "no_data",
    as_of: null,
    source: "sec_form4_store",
    message: "No data yet",
    data: null,
  });
  assert.match(html, /No data yet/);
  assert.match(html, /As of Unknown/);
  assert.match(html, /why this matters|Pillar 1|insider buying/i);
  assert.match(html, /data-ticker-hub-section="insiders"/);
});

test("hub render lists every section with stamps", () => {
  const sections = {};
  for (const id of TICKER_HUB_SECTION_ORDER) {
    sections[id] = {
      id,
      title: id,
      why: `${id} matters`,
      status: "no_data",
      as_of: "2026-12-29",
      source: "fixture",
      message: "No data yet",
      data: null,
    };
  }
  sections.price_action = {
    id: "price_action",
    title: "Price chart and key levels",
    why: "Price action shows whether the tape is confirming a thesis.",
    status: "ok",
    as_of: "2026-12-29",
    source: "fixture",
    message: null,
    data: {
      last_close: 24.1,
      sma50: 23.4,
      sma200: 21.2,
      return_1m: 0.05,
      levels: { high_20d: 25, low_20d: 22, high_52w: 28, low_52w: 18 },
      bars: [{ date: "2026-12-29", open: 24, high: 24.5, low: 23.8, close: 24.1 }],
    },
  };
  const html = renderTickerHub({
    ticker: "PLAB",
    as_of: "2026-12-29",
    completeness: { measured: 1, total: 11 },
    sections,
  });
  assert.match(html, /id="tickerHubHeading"/);
  assert.match(html, /PLAB/);
  assert.match(html, /tickerHubChart/);
  assert.match(html, /50-day/);
  for (const id of TICKER_HUB_SECTION_ORDER) {
    assert.match(html, new RegExp(`data-ticker-hub-section="${id}"`));
  }
  assert.equal((html.match(/As of /g) || []).length >= TICKER_HUB_SECTION_ORDER.length, true);
});

test("hub error and hostile section text stay escaped", () => {
  const html = renderTickerHubSection({
    id: "catalysts",
    title: "Catalysts and tiers",
    why: "Tier 1 matters",
    status: "ok",
    as_of: "2026-12-29",
    source: "fixture",
    data: { items: [{ tier_label: "<img src=x>", date: "2026-12-29", title: "<script>alert(1)</script>" }] },
  });
  assert.equal(html.includes("<script>alert(1)</script>"), false);
  assert.match(html, /&lt;script&gt;alert\(1\)&lt;\/script&gt;/);
  assert.match(html, /&lt;img src=x&gt;/);
});

test("ticker lists deep-link into the hub", () => {
  const filings = filingIntelHtml(
    filingIntelView(
      { ok: true, data: { regime: { open: false } } },
      { ok: true, data: { rows: [{ ticker: "PLAB", tier: "base_watch" }] } },
      { ok: true, data: { events: [{ ticker: "PLAB", event_date: "2026-12-28", severity: 3, summary: "Buyback" }] } },
    ),
  );
  assert.match(filings, /screen=ticker/);
  assert.match(filings, /PLAB/);

  const scorecard = scorecardHtml(
    scorecardView({
      ok: true,
      data: {
        call_count: 1,
        resolved_count: 1,
        first_read_at: 24,
        ready: false,
        calls: [{ ticker: "UFPI", event_date: "2026-01-06", event: "earnings", resolved: true, excess_return_20d: 0.01 }],
      },
    }),
  );
  assert.match(scorecard, /screen=ticker/);
  assert.match(scorecard, /UFPI/);

  assert.match(tickerLink("NVDA"), /screen=ticker/);
  assert.match(tickerLink("NVDA"), /Hub/);
  const brief = briefHtml({
    for_you: [{ ticker: "PLAB", headline: "Stored observation", flags: [], source: "scan", as_of: "2026-12-29" }],
  });
  assert.match(brief, /screen=ticker/);
});
