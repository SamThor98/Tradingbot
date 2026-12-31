import test from "node:test";
import assert from "node:assert/strict";

import {
  catalystTierBadgeHtml,
  fourPillarScreenerHtml,
  fourPillarScreenerView,
  pillar4LabelFrom,
  pillarChipsHtml,
  renderFourPillarTable,
} from "../../webapp/static/modules/fourPillarScreener.js";

const ROW = {
  rank: 1,
  ticker: "NTCT",
  bench_member: true,
  pillars_passed: 4,
  pillar_states: {
    p1_flow: { state: "pass", summary: "flow in" },
    p2_price: { state: "pass", summary: "price confirms" },
    p3_catalyst: { state: "pass", summary: "tier 1" },
    p4_quality: { state: "fail", summary: "quality short" },
  },
  catalyst_tier: 1,
  catalyst_tier_label: "T1 Binary",
  flow_score: 81.2,
  instant_pass_failed: false,
  instant_pass_reasons: [],
};

test("unrun snapshot is an empty ranked table", () => {
  const view = fourPillarScreenerView({ ok: true, data: { status: "unrun", rows: [] } });
  assert.equal(view.state, "empty");
  const html = fourPillarScreenerHtml(view);
  assert.match(html, /No four-pillar screen on file/);
  assert.match(html, /Discord hook: disabled/);
  assert.doesNotMatch(html, /<table/);
  assert.doesNotMatch(html, /Place order|Approve/i);
});

test("ranked table renders required columns, chips, and tier badges", () => {
  const view = fourPillarScreenerView({
    ok: true,
    data: { status: "ok", as_of: "2026-12-30", rows: [ROW], discord_hook_enabled: false },
  });
  assert.equal(view.state, "success");
  const table = renderFourPillarTable(view.rows);
  assert.match(table, /Rank/);
  assert.match(table, /Ticker/);
  assert.match(table, /Pillars Passed/);
  assert.match(table, /Catalyst Tier/);
  assert.match(table, /Flow Score/);
  assert.match(table, /Instant-Pass/);
  assert.match(table, /NTCT/);
  assert.match(table, /Bench/);
  assert.match(table, /4\/4/);
  assert.match(table, /Brief/);
  assert.match(table, /Flow Scan/);
  assert.match(pillarChipsHtml(ROW), /P1 pass/);
  assert.match(pillarChipsHtml(ROW), /P4 fail/);
  assert.match(catalystTierBadgeHtml(ROW), /T1 Binary/);
  const html = fourPillarScreenerHtml(view);
  assert.match(html, /81\.2/);
  assert.match(html, /Discord hook: disabled/);
});

test("empty ranked list after a finished screen stays empty", () => {
  const view = fourPillarScreenerView({ ok: true, data: { status: "empty", rows: [] } });
  assert.equal(view.state, "empty");
  assert.match(fourPillarScreenerHtml(view), /no ranked rows/);
});

test("hostile ticker, reasons, and error text are escaped", () => {
  const view = fourPillarScreenerView({
    ok: true,
    data: {
      status: "ok",
      as_of: "2026-12-30",
      rows: [
        {
          ...ROW,
          ticker: `<img src=x onerror=alert(1)>`,
          instant_pass_failed: true,
          instant_pass_reasons: [`<script>alert(1)</script>`],
          catalyst_tier_label: `<b>T1</b>`,
        },
      ],
    },
  });
  const html = fourPillarScreenerHtml(view);
  assert.doesNotMatch(html, /<img src=x/);
  assert.doesNotMatch(html, /<script>alert/);
  assert.match(html, /&lt;img src=x onerror=alert\(1\)&gt;/);
  assert.match(html, /&lt;script&gt;alert\(1\)&lt;\/script&gt;/);
  assert.match(html, /&lt;b&gt;T1&lt;\/b&gt;/);
  const failed = fourPillarScreenerView({ ok: false, error: `<script>alert(1)</script>` });
  const failedHtml = fourPillarScreenerHtml(failed);
  assert.doesNotMatch(failedHtml, /<script>alert/);
  assert.match(failedHtml, /&lt;script&gt;alert\(1\)&lt;\/script&gt;/);
});

test("P4 chip and column use the config-driven Pillar 4 label", () => {
  const label = "Business about to inflect";
  const view = fourPillarScreenerView({
    ok: true,
    data: {
      status: "ok",
      as_of: "2026-12-30",
      rows: [ROW],
      discord_hook_enabled: false,
      pillar_4_label: label,
      pillar_labels: { pillar_4: label },
    },
  });
  assert.equal(view.pillar4Label, label);
  assert.equal(pillar4LabelFrom({ pillar_labels: { pillar_4: "Custom inflection" } }), "Custom inflection");
  const html = fourPillarScreenerHtml(view);
  assert.match(html, /Business about to inflect/);
  assert.match(html, /data-pillar4-label="Business about to inflect"/);
  assert.doesNotMatch(html, /Quality growth/);
  assert.match(pillarChipsHtml(ROW, label), /P4 Business about to inflect fail/);
  const custom = fourPillarScreenerHtml(
    fourPillarScreenerView({
      ok: true,
      data: {
        status: "ok",
        as_of: "2026-12-30",
        rows: [ROW],
        pillar_4_label: `<img src=x onerror=alert(1)>`,
      },
    }),
  );
  assert.doesNotMatch(custom, /<img src=x/);
  assert.match(custom, /&lt;img src=x onerror=alert\(1\)&gt;/);
});
