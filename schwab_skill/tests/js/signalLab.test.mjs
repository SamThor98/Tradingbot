import test from "node:test";
import assert from "node:assert/strict";

import { registryHtml, signalLabHtml, signalLabView } from "../../webapp/static/modules/signalLab.js";

test("empty and error states stay research-only", () => {
  const empty = signalLabView({ ok: true, data: { status: "no data yet", reason: "no data yet: local bar cache is missing" } });
  assert.equal(empty.state, "empty");
  const html = signalLabHtml(empty);
  assert.doesNotMatch(html, /No data yet/);
  assert.doesNotMatch(html, /Place order|Approve|Buy /i);
});

test("honesty warnings and candidate wording render from the payload", () => {
  const view = signalLabView({
    ok: true,
    data: {
      status: "ok",
      signal_ids: ["accumulation", "high_52w"],
      n_events: 12,
      return_basis: "price_only",
      return_basis_note: "Price-only: dividend / adj_close data is not in the local bar cache.",
      entry_rule: "next_open_after_event_close",
      horizons: {
        5: { raw: { n: 12, mean: 0.01, median: 0.0, hit_rate: 0.5, ci95: { lo: -0.01, hi: 0.02 } }, excess_spy: { n: 12 }, excess_iwm: { n: 12 }, excess_rsp: { n: 12 } },
        20: {
          raw: { n: 12, mean: 0.02, median: 0.01, hit_rate: 0.55, ci95: { lo: -0.01, hi: 0.04 } },
          excess_spy: { n: 12, mean: 0.01, median: 0.0, hit_rate: 0.5, ci95: { lo: -0.02, hi: 0.03 } },
          excess_iwm: { n: 12 },
          excess_rsp: { n: 12 },
          year_by_year_excess_spy: [{ year: "2018", n: 12, mean: 0.01, median: 0.0, hit_rate: 0.5 }],
        },
        60: { raw: { n: 10 }, excess_spy: { n: 10 }, excess_iwm: { n: 10 }, excess_rsp: { n: 10 } },
      },
      splits: { dev: { n: 12 }, holdout: { n: 0 } },
      honesty: {
        verdict: "inconclusive",
        window_label: "dev",
        session_tests: 2,
        bonferroni_alpha: 0.025,
        bh_note: "Benjamini-Hochberg controls false discovery rate and is less conservative than Bonferroni.",
        holdout_window: { start: "2020-01-01", end: null },
        warnings: ["Sample size n=12 is below 30. Treat the interval as unstable.", "Research only. This screen does not place orders. Nothing is labeled edge."],
      },
      provenance: { source: "local_bar_cache", as_of: "2019-12-31" },
    },
  });
  const html = signalLabHtml(view);
  assert.match(html, /Verdict: inconclusive/);
  assert.match(html, /Not labeled edge/);
  assert.match(html, /below 30/);
  assert.match(html, /Price-only/);
  assert.match(html, /holdout starts 2020-01-01/);
  assert.match(html, /Bonferroni alpha 0.025/);
  assert.match(html, /Benjamini-Hochberg/);
  assert.doesNotMatch(html, />edge</i);
});

test("unavailable adapters stay disabled in the registry", () => {
  const html = registryHtml([
    { id: "volume_breakout", label: "Breakout on 1.5x volume", available: true, reason: "ready" },
    { id: "insider_cluster_buy", label: "Insider cluster buys", available: false, reason: "no data yet: adapter is feature-flagged off" },
  ]);
  assert.match(html, /value="volume_breakout"/);
  assert.match(html, /insider_cluster_buy"[^>]*disabled/);
  assert.doesNotMatch(html, /no data yet/);
});
