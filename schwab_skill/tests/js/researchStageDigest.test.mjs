/**
 * Weekly stage view and alpha digest card: paths, payload guards, rendering.
 * Run: node --test tests/js/researchStageDigest.test.mjs
 */
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

import { alphaDigestHtml, validAlphaDigest } from "../../webapp/static/modules/researchAlphaDigest.js";
import {
  WEEKLY_STAGE_PATH,
  validWeeklyStage,
  weeklyStageHtml,
  weeklyStagePath,
} from "../../webapp/static/modules/researchWeeklyStage.js";

const metrics = { weekly_close: 110, ma30: 100, ma30_slope_pct: 1.5, close_vs_ma30_pct: 10, reason: null };
const empty = { weekly_close: null, ma30: null, ma30_slope_pct: null, close_vs_ma30_pct: null };

const stagePayload = (extra = {}) => ({
  schema_id: "research_weekly_stage_v1",
  audience: "operator",
  research_only: true,
  promotion: false,
  signal: false,
  places_order: false,
  status: "partial",
  as_of: "2026-12-29",
  latest_completed_week_close: "2026-12-24",
  newer_completed_week_missing: false,
  price_jump_list: "applied",
  count: 2,
  measured_count: 1,
  context_counts: { stage2_compatible: 1, stage4_compatible: 0, indeterminate: 0, unknown: 1 },
  rows: [
    { ticker: "UP", context: "stage2_compatible", ...metrics },
    { ticker: "GAP", context: "unknown", ...empty, reason: "missing_week_close" },
  ],
  ...extra,
});

const digestRow = (id, state, value, extra = {}) => ({ id, label: id, class: "measured", state, value, reviewed_value: null, ...extra });
const digestPayload = (extra = {}) => ({
  schema_id: "research_alpha_digest_v1",
  audience: "operator",
  research_only: true,
  promotion: false,
  qualification: false,
  alpha_claim: false,
  forecast: false,
  status: "partial",
  as_of: "2026-12-30",
  headline: "No alpha is qualified.",
  why: ["Because."],
  what_would_change: ["A new book."],
  ledger_updated: "2026-10-08",
  ledger_books: [{ run_id: "book_b", pf_mean: 1.21, worst_era_pf: 1.1, clears_floors: true, verdict: "proceed" }],
  review_gaps: ["book_b clears both floors."],
  sections: {
    measured: [digestRow("floors", "verified", "PF mean >= 1.20")],
    exploratory: [digestRow("fip20", "source_missing", null)],
    diagnostic: [],
    unmeasured: [digestRow("e1_m1", "changed_since_review", "140 / 2", { reviewed_value: "136 / 0" })],
  },
  ...extra,
});

test("weekly stage path keeps only exact inputs", () => {
  assert.equal(weeklyStagePath(), WEEKLY_STAGE_PATH);
  assert.equal(
    weeklyStagePath({ tickers: ["up", "UP", "BRK.B"], asOf: "2026-12-29" }),
    `${WEEKLY_STAGE_PATH}?tickers=UP,BRK.B&as_of=2026-12-29`,
  );
  assert.equal(weeklyStagePath({ tickers: [] }), "");
  assert.equal(weeklyStagePath({ tickers: ["A&B"] }), "");
  assert.equal(weeklyStagePath({ asOf: "12/29/2026" }), "");
});

test("weekly stage renders rows, dates, and the reason a name is unknown", () => {
  const html = weeklyStageHtml({ payload: stagePayload() }, { filter: "all" });
  assert.match(html, /data-weekly-stage-state="ready"/);
  assert.match(html, /As of <strong>2026-12-29<\/strong>\. Week ending <strong>2026-12-24<\/strong>/);
  assert.match(html, /<label class="rsd-field" for="weeklyStageAsOf">As of/);
  assert.match(html, /id="weeklyStageAsOf"[^>]*type="text"/);
  assert.match(html, /placeholder="YYYY-MM-DD"/);
  assert.doesNotMatch(html, /type="date"/);
  assert.match(html, /Stage 2-compatible<\/span>/);
  assert.match(html, /\+10\.00%/);
  assert.match(html, /A week-end close is missing/);
  assert.doesNotMatch(html, /has finished but is not in the local bar cache/);
  assert.match(weeklyStageHtml({ payload: stagePayload({ newer_completed_week_missing: true }) }), /has finished but is not in/);

  const filtered = weeklyStageHtml({ payload: stagePayload() }, { filter: "unknown" });
  assert.match(filtered, /data-weekly-stage-row="GAP"/);
  assert.doesNotMatch(filtered, /data-weekly-stage-row="UP"/);
});

test("weekly stage refuses payloads that claim more or disagree with themselves", () => {
  assert.equal(validWeeklyStage(stagePayload()), true);
  const mislabelled = [{ ticker: "UP", context: "stage2_compatible", ...empty }];
  const leaking = [{ ticker: "UP", context: "unknown", ...metrics }];
  for (const extra of [{ promotion: true }, { signal: true }, { audience: "tenant" }, { rows: mislabelled }, { rows: leaking }]) {
    const payload = stagePayload(extra);
    assert.equal(validWeeklyStage(payload), false);
    assert.match(weeklyStageHtml({ payload }), /data-weekly-stage-state="unavailable"/);
  }
});

test("weekly stage states an unavailable reason and escapes text", () => {
  const closed = weeklyStageHtml({
    payload: stagePayload({ rows: [], reason: "cache_behind_as_of", cache_through: "2026-12-10" }),
  });
  assert.match(closed, /does not reach the last completed week for this date\. The cache ends 2026-12-10\./);
  const unread = weeklyStageHtml({
    payload: stagePayload({ rows: [], reason: "price_jump_list_unreadable", cache_through: "2026-12-29" }),
  });
  assert.match(unread, /price-jump list could not be read/);
  assert.match(weeklyStageHtml({ loading: true }), /data-weekly-stage-state="loading"/);
  assert.doesNotMatch(weeklyStageHtml({ error: "<img src=x>" }), /<img/);
  const group = { name: "<b>Mine</b>", tickers: ["UP"] };
  const html = weeklyStageHtml({ loading: true }, { scope: "group", group });
  assert.match(html, /value="group" selected>Group: &lt;b&gt;Mine/);
});

test("a group view reloads when the selected group changes", async (t) => {
  globalThis.localStorage = { getItem: () => null, setItem() {}, removeItem() {} };
  globalThis.document = { getElementById: () => null, querySelector: () => ({}), dispatchEvent() {} };
  t.after(() => {
    delete globalThis.localStorage;
    delete globalThis.document;
  });
  const seen = [];
  t.mock.method(globalThis, "fetch", async (path) => {
    if (String(path).startsWith(WEEKLY_STAGE_PATH)) seen.push(String(path));
    const ticker = String(path).includes("tickers=BBB") ? "BBB" : "AAA";
    const data = stagePayload({ rows: [{ ticker, context: "stage2_compatible", ...metrics }] });
    return new Response(JSON.stringify({ ok: true, data }), { status: 200, headers: { "Content-Type": "application/json" } });
  });
  const { mountWeeklyStage } = await import("../../webapp/static/panels/researchStageDigest.js");

  let submit = null;
  const form = { addEventListener: (_type, handler) => (submit = handler) };
  const fields = { "[data-weekly-stage-form]": form, "[data-weekly-stage-scope]": { value: "group" } };
  const hostEl = { innerHTML: "", querySelector: (selector) => fields[selector] || null };
  const body = { querySelector: () => hostEl, insertAdjacentHTML() {} };
  let group = { name: "First", tickers: ["AAA"] };
  const mount = () => mountWeeklyStage(body, { getGroup: () => group });
  const settle = () => new Promise((resolve) => setTimeout(resolve, 20));

  await mount();
  submit({ preventDefault() {} });
  await settle();
  assert.match(hostEl.innerHTML, /data-weekly-stage-row="AAA"/);
  await mount();
  assert.equal(seen.length, 2, "an unchanged group repaints without a new read");

  group = { name: "Second", tickers: ["BBB"] };
  await mount();
  assert.match(hostEl.innerHTML, /Group: Second/);
  assert.match(hostEl.innerHTML, /data-weekly-stage-row="BBB"/);
  assert.doesNotMatch(hostEl.innerHTML, /data-weekly-stage-row="AAA"/);
});

test("alpha digest shows checked figures, withheld figures, and review gaps", () => {
  const html = alphaDigestHtml({ payload: digestPayload() });
  assert.match(html, /No alpha is qualified\./);
  assert.match(html, /Reviewed 2026-12-30/);
  assert.match(html, /book_b clears both floors\./);
  assert.match(html, /<td>Unavailable<\/td><td>Withheld: source not on this machine<\/td>/);
  const unread = digestPayload({
    sections: {
      measured: [digestRow("floors", "verified", "PF mean >= 1.20")],
      exploratory: [digestRow("fip20", "source_unreadable", null)],
      diagnostic: [],
      unmeasured: [],
    },
  });
  assert.match(alphaDigestHtml({ payload: unread }), /Withheld: source could not be read/);
  assert.match(html, /140 \/ 2<br><small class="rsd-muted">Reviewed as: 136 \/ 0/);
});

test("alpha digest refuses claims and explains an unavailable digest", () => {
  for (const extra of [{ promotion: true }, { qualification: true }, { forecast: true }, { sections: {} }]) {
    assert.equal(validAlphaDigest(digestPayload(extra)), false);
    assert.doesNotMatch(alphaDigestHtml({ payload: digestPayload(extra) }), /No alpha is qualified/);
  }
  const sections = { measured: [], exploratory: [], diagnostic: [], unmeasured: [] };
  const closed = alphaDigestHtml({ payload: digestPayload({ headline: null, sections, reason: "signal_edge_ledger_missing" }) });
  assert.match(closed, /The signal edge ledger is missing/);
  assert.doesNotMatch(closed, /<table>/);
});

test("the Research Desk mounts both views and neither module calls fetch", () => {
  const read = (path) => readFileSync(new URL(`../../webapp/static/${path}`, import.meta.url), "utf8");
  const desk = read("panels/researchDesk.js");
  assert.match(desk, /void mountWeeklyStage\(host\("researchFollowingBody"\)/);
  assert.match(desk, /void mountAlphaDigest\(body\b/);
  for (const path of ["modules/researchWeeklyStage.js", "modules/researchAlphaDigest.js"]) {
    assert.doesNotMatch(read(path), /\bfetch\(|api\./);
  }
  assert.doesNotMatch(read("panels/researchStageDigest.js"), /api\.(post|put|delete|request)/);
});
