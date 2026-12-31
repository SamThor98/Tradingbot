import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import {
  bindResearchFoundations,
  classifyFoundationsStatus,
  formatCount,
  formatMetric,
  measuredNumber,
  researchFoundationsHtml,
  safePrimaryUrl,
} from "../../webapp/static/modules/researchFoundations.js";

const CSS = readFileSync(new URL("../../webapp/static/researchFoundations.css", import.meta.url), "utf8");
const SRC = readFileSync(new URL("../../webapp/static/modules/researchFoundations.js", import.meta.url), "utf8");

const MEASURED = {
  status: "ok",
  plugin_live: "regime_v2_only",
  promotion: false,
  counts: {
    annotated_sources: 2,
    planned_experiments: 1,
    baseline_runs: 3,
    baseline_failures: 2,
    falsification_conditions: 1,
    evidence_snapshots: 56,
    evidence_events: 0,
  },
  categories: ["short_term_reversal", "stage_breakout"],
  sources: [
    {
      id: "jegadeesh_1990",
      category: "short_term_reversal",
      title: "Evidence of Predictable Behavior of Security Returns",
      authors: ["Narasimhan Jegadeesh"],
      published: "1990-07",
      primary_url: "https://doi.org/10.1111/j.1540-6261.1990.tb05110.x",
      read_depth: "abstract",
      mechanism: "Monthly reversal.",
      limits: "Not a local PF.",
      proposed_experiment: "Keep the bounce screen labeled as a proxy.",
      local_result: { status: "UNMEASURED", pf: null, runs: [] },
    },
    {
      id: "weinstein_1988",
      category: "stage_breakout",
      title: "Stage analysis citation",
      authors: ["Stan Weinstein"],
      published: "1988",
      primary_url: null,
      read_depth: "citation_only",
      mechanism: "Stage 2 analog.",
      limits: "Citation only.",
      proposed_experiment: "Keep Stage 2 frozen.",
      local_result: {
        status: "failed_local_bar",
        runs: [{ id: "three_minds:weinstein_only:holdout", n: 198, pf: 1.11, failed: true }],
      },
    },
  ],
  hypotheses: [
    {
      id: "C_dur_8_12",
      result: "development_survivor_examined_fail",
      development_mean_excess_spy: 0.01,
      examined_mean_excess_spy: -0.03,
    },
  ],
  planned_experiments: [
    {
      id: "E1_eps_consensus_surprise",
      historical_status: "UNMEASURED",
      measured_pf: null,
      mechanism: "surprise versus vintage",
    },
  ],
  baseline_runs: [
    { id: "phase1:control_legacy", window: "multi_era", n: null, pf: 1.089, worst_era_pf: 0.903, failed: true, fail_reason: "below_promotion_floors" },
    { id: "phase1:breakout_vol_120", window: "multi_era", n: null, pf: null, worst_era_pf: null, failed: true, fail_reason: "insufficient_sample_empty_book" },
    { id: "zero_pf_fixture", window: "dev", n: 0, pf: 0, worst_era_pf: 0, failed: true, fail_reason: "stored_zero" },
  ],
  failed_tests: [
    { id: "phase1:breakout_vol_150", window: "multi_era", n: null, pf: null, worst_era_pf: null, failed: true, fail_reason: "process_rc_2" },
  ],
  data_blockers: [{ id: "B4_consensus_revisions", status: "blocked", reason: "no vintages" }],
  falsification: [{ id: "cycle4:E1", condition: "Falsified if excess is not positive." }],
  unmeasured: [{ id: "E1_eps_consensus_surprise", status: "UNMEASURED", reason: "locked" }],
  quarantined_alpha_audit: {
    note: "Diagnostic only.",
    cycle2_verdict: "no_survivor",
    strongest_candidate: null,
    examined_mean_excess_spy_15bps: -0.0301,
  },
  evidence_ledger: {
    status: "capturing",
    snapshot_count: 56,
    event_count: 0,
    note: "Counts only.",
  },
  caveats: ["UNMEASURED is not a pass."],
};

function fakeRoot() {
  const listeners = { input: [], change: [], submit: [] };
  const nodes = {
    "#researchFoundationsQuery": { value: "jegadeesh" },
    "#researchFoundationsCategory": { value: "all" },
    "#researchFoundationsDepth": { value: "all" },
  };
  return {
    contains: () => true,
    addEventListener(type, fn) {
      listeners[type].push(fn);
    },
    removeEventListener(type, fn) {
      listeners[type] = listeners[type].filter((item) => item !== fn);
    },
    querySelector(selector) {
      return nodes[selector] || null;
    },
    dispatch(type, event) {
      for (const fn of listeners[type]) fn(event);
    },
  };
}

test("heading, counts, native filters, and stored zero render", () => {
  const html = researchFoundationsHtml(MEASURED);
  assert.match(html, /What the literature claims, and what this desk measured\./);
  assert.match(html, /id="researchFoundationsQuery"/);
  assert.match(html, /type="search"/);
  assert.match(html, /id="researchFoundationsCategory"/);
  assert.match(html, /id="researchFoundationsDepth"/);
  assert.match(html, /<select /);
  assert.match(html, /Evidence events/);
  assert.match(html, />0</);
  assert.match(html, /Promotion blocked/);
  assert.match(html, /regime_v2_only/);
  assert.match(html, /role="region"/);
  assert.match(html, /tabindex="0"/);
  assert.match(html, /aria-label="Baseline runs, including failures"/);
  assert.match(html, /aria-label="Failed tests"/);
  assert.match(html, /Scroll sideways to see all columns\./);
  assert.match(CSS, /research-foundations/);
  assert.match(CSS, /\.rf-field input,\s*\.rf-field select\s*\{[^}]*margin:\s*0/s);
  assert.match(CSS, /overflow-x:\s*clip/);
  assert.doesNotMatch(SRC, /fetch\(/);
});

test("null stays Unknown and stored zero stays zero", () => {
  assert.equal(measuredNumber(null), null);
  assert.equal(measuredNumber(0), 0);
  assert.equal(formatCount(null), "Unknown");
  assert.equal(formatCount(0), "0");
  assert.equal(formatMetric(null), "Unknown");
  assert.equal(formatMetric(0), "0.0000");
  const html = researchFoundationsHtml({
    ...MEASURED,
    counts: { ...MEASURED.counts, planned_experiments: null, evidence_events: 0 },
  });
  assert.match(html, /Planned experiments<\/dt><dd class="mono-nums">Unknown/);
  assert.match(html, /Evidence events<\/dt><dd class="mono-nums">0/);
});

test("unavailable unknown and error stay distinct from empty", () => {
  assert.equal(classifyFoundationsStatus(null), "unknown");
  assert.equal(classifyFoundationsStatus({ status: "unavailable", reason: "tenant_scope_required" }), "unavailable");
  assert.equal(classifyFoundationsStatus({ status: "unknown" }), "unknown");
  const unavailable = researchFoundationsHtml({ status: "unavailable", reason: "tenant_scope_required" });
  assert.match(unavailable, /Unavailable/);
  assert.match(unavailable, /tenant_scope_required/);
  assert.match(unavailable, /Annotated sources Unknown/);
  assert.doesNotMatch(unavailable, /Annotated sources 0/);
});

test("malicious text is escaped and unsafe links are dropped", () => {
  const html = researchFoundationsHtml({
    ...MEASURED,
    sources: [
      {
        id: "xss",
        category: "short_term_reversal",
        title: "<img src=x onerror=alert(1)>",
        authors: ["<script>alert(1)</script>"],
        published: "1990",
        primary_url: "javascript:alert(1)",
        read_depth: "abstract",
        mechanism: "<b>nope</b>",
        limits: "ok",
        proposed_experiment: "ok",
        local_result: { status: "UNMEASURED", pf: null },
      },
    ],
  });
  assert.match(html, /&lt;img src=x onerror=alert\(1\)&gt;/);
  assert.doesNotMatch(html, /<img src=x/);
  assert.doesNotMatch(html, /javascript:alert/);
  assert.match(html, /Primary link Unknown/);
  assert.equal(safePrimaryUrl("http://example.com/paper"), "");
  assert.equal(safePrimaryUrl("https://doi.org/10.1111/j.1540-6261.1990.tb05110.x").startsWith("https://"), true);
});

test("search and category filters hide non-matching cards", () => {
  const html = researchFoundationsHtml(MEASURED, { query: "weinstein", category: "all", readDepth: "all" });
  assert.match(html, /Stage analysis citation/);
  assert.doesNotMatch(html, /Evidence of Predictable Behavior/);
  const depth = researchFoundationsHtml(MEASURED, { query: "", category: "all", readDepth: "citation_only" });
  assert.match(depth, /Citation only/);
  assert.doesNotMatch(depth, /Evidence of Predictable Behavior/);
});

test("binder emits native filter values and does not invent results", () => {
  const root = fakeRoot();
  const seen = [];
  const unbind = bindResearchFoundations(root, {
    onFilterChange(state) {
      seen.push(state);
    },
  });
  root.dispatch("input", { target: { id: "researchFoundationsQuery", name: "query" } });
  assert.equal(seen.length, 1);
  assert.equal(seen[0].query, "jegadeesh");
  unbind();
});

test("failed insufficient PF stays Unknown not zero", () => {
  const html = researchFoundationsHtml(MEASURED);
  assert.match(html, /phase1:breakout_vol_120/);
  assert.match(html, /Unknown/);
  assert.match(html, /zero_pf_fixture/);
  assert.match(html, />0\.0000</);
});

test("stored foundations counts render without rewriting measured totals", () => {
  const html = researchFoundationsHtml({
    ...MEASURED,
    counts: {
      ...MEASURED.counts,
      annotated_sources: 15,
      baseline_runs: 32,
      baseline_failures: 30,
    },
  });
  assert.match(html, /Annotated sources<\/dt><dd class="mono-nums">15/);
  assert.match(html, /Baseline runs<\/dt><dd class="mono-nums">32/);
  assert.match(html, /Baseline failures<\/dt><dd class="mono-nums">30/);
});

test("horizontal tables expose a keyboard scroll region", () => {
  const html = researchFoundationsHtml(MEASURED);
  assert.match(
    html,
    /<div class="rf-table-wrap" tabindex="0" role="region" aria-label="Baseline runs, including failures">/,
  );
  assert.match(html, /<div class="rf-table-wrap" tabindex="0" role="region" aria-label="Failed tests">/);
  assert.match(CSS, /\.rf-scroll-hint/);
  assert.match(CSS, /\.rf-table-wrap:focus-visible/);
});
