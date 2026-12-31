import test from "node:test";
import assert from "node:assert/strict";

import {
  benchHealthHtml,
  benchHealthView,
  flipBannerHtml,
  pillarChipsHtml,
  renderBenchHealthCard,
} from "../../webapp/static/modules/benchHealth.js";

const LABELS = {
  p1_flow: "Capital flows in",
  p2_price: "Price action confirms",
  p3_catalyst: "Catalyst significance",
  p4_inflect: "Business about to inflect",
};

const ROW = {
  ticker: "NTCT",
  last_close: 10.5,
  last_bar_date: "2026-12-30",
  entry_zone_low: 10,
  entry_zone_high: 12,
  stop_price: 9,
  trim_target: 15,
  zone_status: "in_buy_zone",
  pct_to_stop: -14.29,
  pct_to_buy_low: -4.76,
  pct_to_trim_target: 42.86,
  calendar_days_to_trim: 20,
  trading_days_to_trim: 14,
  countdown_state: "upcoming",
  pillar_states: {
    p1_flow: "pass",
    p2_price: "pass",
    p3_catalyst: "fail",
    p4_inflect: "fail",
  },
  any_pillar_flipped: true,
  compared_to_date: "2026-12-30",
  pillar_flips: [
    {
      pillar_key: "p1_flow",
      pillar_label: "Capital flows in",
      previous: "fail",
      current: "pass",
      direction: "upgraded",
    },
  ],
};

test("card rendering shows ticker, zones, countdown, and config-driven P4 label", () => {
  const html = renderBenchHealthCard(ROW, LABELS);
  assert.match(html, /NTCT/);
  assert.match(html, /10\.50/);
  assert.match(html, /2026-12-30/);
  assert.match(html, /In buy zone/);
  assert.match(html, /to trim/);
  assert.match(html, /P4 Business about to inflect fail/);
  assert.match(pillarChipsHtml(ROW, LABELS), /Business about to inflect/);
  assert.doesNotMatch(html, /quality growth business/i);
  assert.doesNotMatch(html, /Place order|Approve/i);
});

test("flip highlight is prominent when any pillar flipped", () => {
  const banner = flipBannerHtml(ROW);
  assert.match(banner, /Pillar flip/);
  assert.match(banner, /P1 Capital flows in: fail -&gt; pass/);
  const html = renderBenchHealthCard(ROW, LABELS);
  assert.match(html, /data-flipped="true"/);
  const quiet = { ...ROW, any_pillar_flipped: false, pillar_flips: [] };
  assert.equal(flipBannerHtml(quiet), "");
  assert.doesNotMatch(renderBenchHealthCard(quiet, LABELS), /data-flipped="true"/);
});

test("empty state stays empty and read only", () => {
  const view = benchHealthView({ ok: true, data: { items: [], summary: { total: 0 } } });
  assert.equal(view.state, "empty");
  const html = benchHealthHtml(view);
  assert.match(html, /No Ready Bench names to show/);
  assert.doesNotMatch(html, /class="bench-health-card"/);
  assert.doesNotMatch(html, /Place order|Approve/i);
});

test("canonical Pillar 4 label from the API is rendered", () => {
  const html = renderBenchHealthCard(ROW, { ...LABELS, p4_inflect: "Inflection watch" });
  assert.match(html, /Inflection watch/);
  assert.doesNotMatch(html, /quality growth business/i);
});

test("hostile ticker, labels, and error text are escaped", () => {
  const view = benchHealthView({
    ok: true,
    data: {
      as_of: "2026-12-31",
      pillar_labels: { ...LABELS, p4_inflect: `<b>Inflect</b>` },
      items: [
        {
          ...ROW,
          ticker: `<img src=x onerror=alert(1)>`,
          pillar_flips: [
            {
              pillar_key: "p4_inflect",
              pillar_label: `<script>alert(1)</script>`,
              previous: "pass",
              current: "fail",
              direction: "downgraded",
            },
          ],
        },
      ],
    },
  });
  const html = benchHealthHtml(view);
  assert.doesNotMatch(html, /<img src=x/);
  assert.doesNotMatch(html, /<script>alert/);
  assert.match(html, /&lt;img src=x onerror=alert\(1\)&gt;/);
  assert.match(html, /&lt;script&gt;alert\(1\)&lt;\/script&gt;/);
  assert.match(html, /&lt;b&gt;Inflect&lt;\/b&gt;/);
  const failed = benchHealthView({ ok: false, error: `<script>alert(1)</script>` });
  const failedHtml = benchHealthHtml(failed);
  assert.doesNotMatch(failedHtml, /<script>alert/);
  assert.match(failedHtml, /&lt;script&gt;alert\(1\)&lt;\/script&gt;/);
});
