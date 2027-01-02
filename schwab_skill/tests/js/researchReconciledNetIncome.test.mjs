/** Reconciled net income card. The payload fixture is checked against the Python engine. */

import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import {
  classifyReconciledNetIncome,
  formatUsdMillions,
  mountReconciledNetIncome,
  reconciledNetIncomeHtml,
  reconciledNetIncomePath,
} from "../../webapp/static/modules/researchReconciledNetIncome.js";
import { state } from "../../webapp/static/modules/state.js";

const read = (path) => readFileSync(new URL(path, import.meta.url), "utf8");
const PAYLOAD = JSON.parse(read("../fixtures/reconciled_net_income/synthetic_payload.json"));
const PANEL_SRC = read("../../webapp/static/panels/researchDesk.js");

function changed(edit) {
  const copy = structuredClone(PAYLOAD);
  edit(copy);
  return copy;
}

test("each reviewed ticker has one path and other tickers have none", () => {
  const query = (ticker) => `?ticker=${ticker}&as_of=2026-12-29`;
  assert.equal(reconciledNetIncomePath("cat"), `/api/research-desk/reconciled-net-income-operating-history${query("CAT")}`);
  assert.equal(reconciledNetIncomePath("AVGO"), `/api/research-desk/reconciled-net-income-operating-history${query("AVGO")}`);
  assert.equal(reconciledNetIncomePath("WMT"), `/api/research-desk/reconciled-wmt-operating-history${query("WMT")}`);
  assert.equal(reconciledNetIncomePath("CVX"), `/api/research-desk/reconciled-cvx-operating-history${query("CVX")}`);
  for (const ticker of ["MSFT", "", null, "constructor"]) assert.equal(reconciledNetIncomePath(ticker), "");
});

test("the table shows amounts, status, and the filing behind each one", () => {
  const html = reconciledNetIncomeHtml(PAYLOAD, "CAT");
  assert.match(html, /4 of 4 quarters match the original filing/);
  assert.doesNotMatch(html, /as of 2026-12-29/);
  assert.match(html, /Q4 FY2025/);
  assert.match(html, />130</);
  assert.match(html, /Calculated: full year less Q1 to Q3/);
  assert.match(html, /nine-month check/);
  assert.match(html, /0000000000-25-000003/);
  assert.match(html, /Consolidated Statements of Income/);
  assert.match(html, /2025-07-01 to 2025-09-30/);
  assert.doesNotMatch(html, /Research only/);
});

test("missing amounts render as a dash, not zero", () => {
  assert.equal(formatUsdMillions(null), "—");
  assert.equal(formatUsdMillions(0), "0");
  assert.equal(formatUsdMillions(-1_000_000), "-1");
});

test("an unavailable quarter keeps its reason visible", () => {
  const html = reconciledNetIncomeHtml(
    changed((p) => {
      Object.assign(p.quarters[3].net_income, {
        status: "unavailable",
        reason: "original_filing_not_fetched",
        value: null,
        statement_value: null,
      });
    }),
    "CAT",
  );
  assert.match(html, /data-rni-status="unavailable"/);
  assert.match(html, /The original filing has not been fetched/);
  // payload.counts still says 4; the headline follows the rows.
  assert.match(html, /3 of 4 quarters match the original filing\. 1 unavailable\./);
});

test("a blank comparison amount says why it is blank", () => {
  const withPoint = (point) =>
    reconciledNetIncomeHtml(
      changed((p) => Object.assign(p.quarters[1].comparisons.parent_net_income, { value: null }, point)),
      "CAT",
    );
  const missing = withPoint({ status: "unavailable", reason: "line_not_printed_in_filing", statement_value: null });
  assert.match(missing, /This line is not printed in the filing/);
  assert.doesNotMatch(missing, /Comparison amounts that do not match/);

  const differs = withPoint({ status: "mismatch", reason: "filing_and_companyfacts_differ", companyfacts_value: 1 });
  assert.match(differs, /data-rni-status="mismatch"/);
  assert.match(differs, /Comparison amounts that do not match: 1\./);
});

test("altered or mislabelled payloads close the card", () => {
  const cases = [
    [(p) => (p.quarters[1].net_income.statement_value += 1), "quarter_check_failed"],
    [(p) => (p.quarters[1].net_income.value = 0), "quarter_check_failed"],
    [(p) => (p.quarters[1].net_income.citation.accession = ""), "quarter_check_failed"],
    [(p) => (p.quarters[0].net_income.value += 1), "quarter_check_failed"],
    [(p) => (p.quarters[0].net_income.derivation = null), "quarter_check_failed"],
    [(p) => delete p.quarters[0].comparisons.parent_net_income, "quarter_check_failed"],
    [(p) => (p.quarters = []), "quarters_missing"],
    [(p) => delete p.comparison_lines, "comparison_lines_missing"],
    [(p) => (p.as_of = "2026-12-28"), "response_identity_mismatch"],
    [(p) => (p.backtest_eligible = true), "research_only_flags_missing"],
    [(p) => (p.schema_id = "other"), "response_schema_mismatch"],
    [(p) => Object.assign(p, { ok: false, reason: "pin_missing" }), "pin_missing"],
  ];
  assert.equal(classifyReconciledNetIncome(PAYLOAD, "CAT").ok, true);
  assert.equal(classifyReconciledNetIncome(PAYLOAD, "AVGO").reason, "response_identity_mismatch");
  assert.equal(classifyReconciledNetIncome(null, "CAT").reason, "response_missing");
  for (const [edit, reason] of cases) {
    const payload = changed(edit);
    assert.equal(classifyReconciledNetIncome(payload, "CAT").reason, reason);
    assert.match(reconciledNetIncomeHtml(payload, "CAT"), /data-rni-state="unavailable"/);
  }
});

test("payload text is escaped and only SEC links are clickable", () => {
  const html = reconciledNetIncomeHtml(
    changed((p) => {
      p.identity.entity_name = "<img src=x>";
      p.quarters[1].net_income.citation.url = "javascript:alert(1)";
    }),
    "CAT",
  );
  assert.doesNotMatch(html, /<img|javascript:/);
  assert.match(html, /href="https:\/\/www\.sec\.gov\/Archives\//);
});

/** Just enough DOM for mountReconciledNetIncome. */
function fakeBody() {
  const body = {
    host: null,
    querySelector: () => body.host,
    insertAdjacentHTML: () => {
      const hostEl = {
        innerHTML: "",
        isConnected: true,
        click: null,
        querySelector: () =>
          hostEl.innerHTML.includes("data-rni-load") ? { addEventListener: (_type, fn) => (hostEl.click = fn) } : null,
        remove: () => {
          hostEl.isConnected = false;
          body.host = null;
        },
      };
      body.host = hostEl;
    },
  };
  return body;
}

function fakeApi(reply) {
  return {
    calls: [],
    reply,
    async get(path) {
      this.calls.push(path);
      return this.reply;
    },
  };
}

test("mounting requests nothing until Load is clicked", async (t) => {
  globalThis.document = { querySelector: () => ({}) };
  t.after(() => delete globalThis.document);
  const body = fakeBody();
  const api = fakeApi({ ok: true, data: PAYLOAD });
  assert.equal(mountReconciledNetIncome(body, "MSFT", api), null);
  const hostEl = mountReconciledNetIncome(body, "CAT", api);
  assert.deepEqual(api.calls, []);
  await hostEl.click();
  assert.deepEqual(api.calls, [reconciledNetIncomePath("CAT")]);
  assert.match(hostEl.innerHTML, /4 of 4 quarters match/);
});

test("SaaS tenants get no card, because they have no route", (t) => {
  const saved = state.publicConfig;
  t.after(() => (state.publicConfig = saved));
  state.publicConfig = { saas_mode: true };
  const body = fakeBody();
  assert.equal(mountReconciledNetIncome(body, "CAT", fakeApi(null)), null);
  assert.equal(body.host, null);
});

test("failed requests show a reason and late replies are dropped", async (t) => {
  globalThis.document = { querySelector: () => ({}) };
  t.after(() => delete globalThis.document);
  const body = fakeBody();
  const missing = mountReconciledNetIncome(body, "CAT", fakeApi({ ok: false, status: 404 }));
  await missing.click();
  assert.match(missing.innerHTML, /does not serve the view yet/);

  const stale = mountReconciledNetIncome(body, "CAT", fakeApi({ ok: true, data: PAYLOAD }));
  const pending = stale.click();
  mountReconciledNetIncome(body, "WMT", fakeApi(null));
  await pending;
  assert.doesNotMatch(stale.innerHTML, /quarters match/);
  assert.match(body.host.innerHTML, /WMT/);
});

test("the company desk mounts the card on both load paths", () => {
  assert.equal(PANEL_SRC.match(/mountReconciledNetIncome\(.*, symbol, api\);/g)?.length, 2);
});
