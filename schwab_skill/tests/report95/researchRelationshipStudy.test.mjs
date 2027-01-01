import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import {
  RESEARCH_RELATIONSHIP_REVIEWED_NAMES,
  RESEARCH_RELATIONSHIP_STUDY_SCHEMA_ID,
  bindResearchRelationshipStudy,
  researchRelationshipStudyHtml,
  validateRelationshipStudyPayload,
} from "../../webapp/static/modules/researchRelationshipStudy.js";

const actual = JSON.parse(readFileSync(new URL("./fixtures/six_name_payload.json", import.meta.url), "utf8"));
const five = JSON.parse(readFileSync(new URL("./fixtures/five_name_payload.json", import.meta.url), "utf8"));
const css = readFileSync(new URL("../../webapp/static/researchRelationshipStudy.css", import.meta.url), "utf8");

function clone(value) {
  return JSON.parse(JSON.stringify(value));
}

function attr(html, name) {
  const match = html.match(new RegExp(`${name}="([^"]*)"`));
  return match ? match[1] : "";
}

function fakeRoot(initialHtml) {
  const root = {
    html: "",
    focused: "",
    tabs: [],
    cells: [],
    rebuild() {
      this.tabs = [...this.html.matchAll(/<button type="button" role="tab"[^>]*>/g)].map((match) =>
        makeNode(root, {
          role: "tab",
          "data-rrs-metric": attr(match[0], "data-rrs-metric"),
        }),
      );
      this.cells = [...this.html.matchAll(/<button type="button" class="rrs-cell-btn"[^>]*>/g)].map((match) =>
        makeNode(root, {
          "data-rrs-left": attr(match[0], "data-rrs-left"),
          "data-rrs-right": attr(match[0], "data-rrs-right"),
          "data-rrs-metric": attr(match[0], "data-rrs-metric"),
        }),
      );
    },
    querySelector(selector) {
      return this.querySelectorAll(selector)[0] || null;
    },
    querySelectorAll(selector) {
      if (selector === "[data-rrs-theme]") {
        const theme = this.html.match(/data-rrs-theme="([^"]+)"/);
        return theme ? [{ getAttribute: () => theme[1] }] : [];
      }
      if (selector.includes("role='tab'")) {
        return this.tabs.filter((node) => {
          const metric = selector.match(/data-rrs-metric="([^"]+)"/);
          return !metric || node.attrs["data-rrs-metric"] === metric[1];
        });
      }
      if (selector.includes(".rrs-cell-btn") || selector.includes("rrs-cell-btn")) {
        return this.cells.filter((node) => {
          const left = selector.match(/data-rrs-left="([^"]+)"/);
          const right = selector.match(/data-rrs-right="([^"]+)"/);
          const metric = selector.match(/data-rrs-metric="([^"]+)"/);
          return (
            (!left || node.attrs["data-rrs-left"] === left[1]) &&
            (!right || node.attrs["data-rrs-right"] === right[1]) &&
            (!metric || node.attrs["data-rrs-metric"] === metric[1])
          );
        });
      }
      return [];
    },
  };
  Object.defineProperty(root, "innerHTML", {
    get() {
      return this.html;
    },
    set(value) {
      this.html = value;
      this.rebuild();
    },
  });
  root.innerHTML = initialHtml;
  return root;
}

function makeNode(root, attrs) {
  return {
    attrs,
    listeners: {},
    getAttribute(name) {
      return this.attrs[name] || "";
    },
    addEventListener(type, handler) {
      this.listeners[type] = handler;
    },
    scrollIntoView() {},
    focus() {
      root.focused = `${this.attrs["data-rrs-left"] || ""}:${this.attrs["data-rrs-right"] || ""}:${this.attrs["data-rrs-metric"] || ""}:${this.attrs.role || ""}`;
    },
    click() {
      if (this.listeners.click) this.listeners.click();
    },
  };
}

test("actual six-name payload renders signed matrix, n, coverage, freshness, and SPY residual null", () => {
  const gate = validateRelationshipStudyPayload(actual);
  assert.equal(gate.ok, true);
  assert.equal(actual.schema_id, RESEARCH_RELATIONSHIP_STUDY_SCHEMA_ID);
  assert.deepEqual(actual.tickers, [...RESEARCH_RELATIONSHIP_REVIEWED_NAMES]);
  assert.equal(actual.status, "partial");
  const html = researchRelationshipStudyHtml(actual, { left: "AAPL", right: "SPY", metric: "residual" });
  for (const name of RESEARCH_RELATIONSHIP_REVIEWED_NAMES) assert.match(html, new RegExp(name));
  assert.match(html, /\+0\.115290/);
  assert.match(html, /-0\.223039/);
  assert.match(html, /\+0\.361469/);
  assert.match(html, /Near Constant Residual/);
  assert.match(html, /diagonal null/);
  assert.match(html, /n=252/);
  assert.match(html, /n=127/);
  assert.match(html, /Raw measured 15/);
  assert.match(html, /Residual measured 10/);
  assert.match(html, /SPY-down measured 15/);
  assert.match(html, /2026-12-29/);
  assert.match(html, /Split Adjusted Close/);
  assert.match(html, /strictly less than zero/);
  assert.doesNotMatch(html, /Source freshness/);
  assert.match(html, /eod\/AAPL\.parquet sha256 314922553aa73c3bc084f4342b89ba8724b08ff634d6d092586c791b1c527f93/);
  assert.match(html, /eod_extra\/SPY\.parquet sha256 f3cdcf26655d606bbe4dd1c5e1c9834e861f95d4cd2de9227e16e429d02efd94/);
  assert.match(html, /Further names are unavailable/);
  assert.match(html, /role="tablist"/);
  assert.match(html, /OLS residual/);
  assert.match(html, /SPY-down Pearson/);
  assert.match(html, /No paid, global catalog, holdings, or live quote/);
  assert.match(html, /Not a ranking, hedge, or trade recommendation/);
  assert.match(html, /Pair detail: AAPL \/ SPY/);
  assert.doesNotMatch(html, /[A-Za-z]:[\\/]/);
  assert.doesNotMatch(html, /\/Users\//);
  assert.doesNotMatch(html, /D:\/TradingBot/);
  assert.doesNotMatch(html, /MSFT/);
  assert.doesNotMatch(html, />0\.000000</);
});

test("strict envelope, authorization, date, scope, duplicates, and nonfinite stay closed", () => {
  const wrong = researchRelationshipStudyHtml({ ...clone(actual), schema_id: "research_cached_screener_v1" });
  assert.match(wrong, /Invalid Schema/);
  assert.doesNotMatch(wrong, /\+0\.115290/);

  const tenant = clone(actual);
  tenant.audience = "tenant";
  tenant.authorized = false;
  tenant.reason = "tenant_local_reads_forbidden";
  assert.equal(validateRelationshipStudyPayload(tenant).reason, "tenant_local_reads_forbidden");

  const unauthorized = clone(actual);
  unauthorized.authorized = false;
  assert.equal(validateRelationshipStudyPayload(unauthorized).ok, false);

  const envelope = clone(actual);
  envelope.abspath_omitted = false;
  assert.equal(validateRelationshipStudyPayload(envelope).reason, "invalid_envelope");

  const forged = clone(actual);
  forged.as_of = "2026-12-28";
  assert.equal(validateRelationshipStudyPayload(forged).reason, "forged_or_unsupported_as_of");
  assert.match(researchRelationshipStudyHtml(forged), /Forged Or Unsupported As Of/);

  const missingDate = clone(actual);
  missingDate.window.window_end = "";
  assert.equal(validateRelationshipStudyPayload(missingDate).ok, false);

  const missingSeriesDate = clone(actual);
  missingSeriesDate.series[0].close_date = "";
  assert.equal(validateRelationshipStudyPayload(missingSeriesDate).reason, "forged_or_missing_series_date");

  const scope = clone(actual);
  scope.series[0].provenance.relpath = "D:/TradingBot/data/eodhd/compact/eod/AAPL.parquet";
  assert.equal(validateRelationshipStudyPayload(scope).reason, "invalid_scope_or_provenance");

  const paid = clone(actual);
  paid.benchmark.provenance.source = "paid_global_catalog";
  assert.equal(validateRelationshipStudyPayload(paid).reason, "invalid_scope_or_provenance");

  const extra = clone(actual);
  extra.tickers = ["AAPL", "NVDA", "CVX", "CAT", "WMT", "GE"];
  extra.matrix.tickers = extra.tickers;
  assert.equal(validateRelationshipStudyPayload(extra).reason, "names_unavailable");
  assert.match(researchRelationshipStudyHtml(extra), /Names Unavailable/);

  const dup = clone(actual);
  dup.tickers = ["AAPL", "AAPL", "CVX", "CAT", "WMT", "SPY"];
  assert.equal(validateRelationshipStudyPayload(dup).reason, "duplicate_or_invalid_tickers");

  const nonfinite = clone(actual);
  nonfinite.matrix.raw[0][1] = Number.POSITIVE_INFINITY;
  assert.equal(validateRelationshipStudyPayload(nonfinite).reason, "nonfinite_or_forged_raw_cell");
  assert.match(researchRelationshipStudyHtml(nonfinite), /Nonfinite Or Forged Raw Cell/);
});

test("measured negative and zero stay distinct from null, constant, and sample states", () => {
  const payload = clone(actual);
  payload.matrix.raw[0][1] = -1;
  payload.matrix.raw[1][0] = -1;
  payload.matrix.raw[0][2] = 0;
  payload.matrix.raw[2][0] = 0;
  payload.matrix.raw_status[0][3] = "constant_series";
  payload.matrix.raw[0][3] = null;
  payload.matrix.raw_status[3][0] = "constant_series";
  payload.matrix.raw[3][0] = null;
  payload.matrix.raw_status[0][4] = "insufficient_sample";
  payload.matrix.raw[0][4] = null;
  payload.matrix.raw_n[0][4] = 10;
  payload.matrix.raw_status[4][0] = "insufficient_sample";
  payload.matrix.raw[4][0] = null;
  payload.matrix.raw_n[4][0] = 10;
  payload.pairs[0].raw.value = -1;
  payload.pairs[1].raw.value = 0;
  const insuf = payload.pairs.find((row) => (row.left === "AAPL" && row.right === "WMT") || (row.left === "WMT" && row.right === "AAPL"));
  insuf.raw = { value: null, status: "insufficient_sample", n: 10 };
  const constant = payload.pairs.find((row) => (row.left === "AAPL" && row.right === "CAT") || (row.left === "CAT" && row.right === "AAPL"));
  constant.raw = { value: null, status: "constant_series", n: 252 };
  const html = researchRelationshipStudyHtml(payload);
  assert.match(html, />-1\.000000</);
  assert.match(html, />0\.000000</);
  assert.match(html, /Constant Series/);
  assert.match(html, /Insufficient Sample/);
  assert.match(html, /Near Constant Residual/);
  assert.doesNotMatch(html, /Near Constant Residual<\/span>\s*<span class="rrs-n">n=252<\/span>\s*<span class="rrs-coeff">0/);
  const zero = researchRelationshipStudyHtml(payload, { left: "AAPL", right: "CVX", metric: "raw" });
  assert.match(zero, /Pair detail: AAPL \/ CVX/);
  assert.match(zero, /0\.000000/);
});

test("pair detail includes sample coverage, freshness, and relative provenance", () => {
  const html = researchRelationshipStudyHtml(actual, { left: "NVDA", right: "CAT", metric: "residual" });
  assert.match(html, /Pair detail: NVDA \/ CAT/);
  assert.match(html, /Pairwise matched returns/);
  assert.match(html, /eod\/NVDA\.parquet/);
  assert.match(html, /eod\/CAT\.parquet/);
  assert.match(html, /sha256/);
  assert.match(html, /NVDA close 2026-12-29/);
  assert.match(html, /aria-label="NVDA CAT residual/);
  const spy = researchRelationshipStudyHtml(actual, { left: "SPY", right: "SPY", metric: "residual" });
  assert.match(spy, /Pair detail: SPY \/ SPY/);
  assert.match(spy, /Near Constant Residual/);
  assert.doesNotMatch(spy, /Coefficient<\/dt><dd[^>]*>0/);
});

test("keyboard focus and cell detail update from bound controls", () => {
  const root = fakeRoot(researchRelationshipStudyHtml(actual, { theme: "light" }));
  bindResearchRelationshipStudy(root, actual, { metric: "raw", left: "NVDA", right: "CAT", theme: "light" });
  const residualTab = root.querySelectorAll("[role='tab']").find((node) => node.getAttribute("data-rrs-metric") === "residual");
  residualTab.click();
  assert.match(root.innerHTML, /aria-selected="true"[^>]*data-rrs-metric="residual"|data-rrs-metric="residual"[^>]*aria-selected="true"/);
  assert.equal(root.focused, "::residual:tab");
  const spyCell = root
    .querySelectorAll(".rrs-cell-btn")
    .find(
      (node) =>
        node.getAttribute("data-rrs-left") === "AAPL" &&
        node.getAttribute("data-rrs-right") === "SPY" &&
        node.getAttribute("data-rrs-metric") === "residual",
    );
  spyCell.click();
  assert.match(root.innerHTML, /Pair detail: AAPL \/ SPY/);
  assert.match(root.innerHTML, /Near Constant Residual/);
  assert.equal(root.focused, "AAPL:SPY:residual:");
  const selected = root.querySelectorAll("[role='tab']").find((node) => node.getAttribute("data-rrs-metric") === "residual");
  let prevented = false;
  selected.listeners.keydown({ key: "ArrowRight", preventDefault() { prevented = true; } });
  assert.equal(prevented, true);
  assert.match(root.innerHTML, /data-rrs-metric="down_market"[^>]*aria-selected="true"|aria-selected="true"[^>]*data-rrs-metric="down_market"/);
  assert.equal(root.focused, "::down_market:tab");
  const down = root.querySelectorAll("[role='tab']").find((node) => node.getAttribute("data-rrs-metric") === "down_market");
  down.listeners.keydown({ key: "Home", preventDefault() {} });
  assert.equal(root.focused, "::raw:tab");
  const raw = root.querySelectorAll("[role='tab']").find((node) => node.getAttribute("data-rrs-metric") === "raw");
  raw.listeners.keydown({ key: "End", preventDefault() {} });
  assert.equal(root.focused, "::down_market:tab");
});

test("actual five-name payload still validates and renders the retained ten pairs", () => {
  const gate = validateRelationshipStudyPayload(five);
  assert.equal(gate.ok, true);
  assert.equal(five.status, "ok");
  assert.deepEqual(five.tickers, ["AAPL", "NVDA", "CVX", "CAT", "WMT"]);
  const html = researchRelationshipStudyHtml(five, { left: "NVDA", right: "CAT", metric: "raw" });
  assert.match(html, /\+0\.464422/);
  assert.match(html, /n=252/);
  assert.match(html, /n=127/);
  assert.doesNotMatch(html, /MSFT/);
});

test("SPY-down diagonal detail derives pairwise and SPY matches from raw and residual n", () => {
  const html = researchRelationshipStudyHtml(actual, { left: "SPY", right: "SPY", metric: "down_market" });
  assert.match(html, /Pair detail: SPY \/ SPY/);
  assert.match(html, /Sample n<\/dt><dd>127<\/dd>/);
  assert.match(html, /Pairwise matched returns<\/dt><dd>252<\/dd>/);
  assert.match(html, /Matched with SPY<\/dt><dd>252<\/dd>/);
  assert.match(html, /Down-market matched SPY&lt;0<\/dt><dd>127<\/dd>/);
});

test("malformed matrix, pair, universe, provenance, freshness, and diagonal states stay closed", () => {
  const nZero = clone(actual);
  nZero.matrix.raw[0][1] = 0.1;
  nZero.matrix.raw_n[0][1] = 0;
  nZero.matrix.raw[1][0] = 0.1;
  nZero.matrix.raw_n[1][0] = 0;
  assert.equal(validateRelationshipStudyPayload(nZero).ok, false);

  const unknown = clone(actual);
  unknown.matrix.raw_status[0][1] = "mystery";
  unknown.matrix.raw[0][1] = null;
  unknown.matrix.raw_status[1][0] = "mystery";
  unknown.matrix.raw[1][0] = null;
  assert.equal(validateRelationshipStudyPayload(unknown).reason, "nonfinite_or_forged_raw_cell");

  const diag = clone(actual);
  diag.matrix.raw[0][0] = 0.5;
  assert.equal(validateRelationshipStudyPayload(diag).reason, "nonfinite_or_forged_raw_cell");

  const spyDiag = clone(actual);
  spyDiag.matrix.residual[5][5] = 1;
  spyDiag.matrix.residual_status[5][5] = "measured";
  assert.equal(validateRelationshipStudyPayload(spyDiag).reason, "nonfinite_or_forged_residual_cell");

  const spyOff = clone(actual);
  spyOff.matrix.residual[0][5] = 0.2;
  spyOff.matrix.residual_status[0][5] = "measured";
  spyOff.matrix.residual[5][0] = 0.2;
  spyOff.matrix.residual_status[5][0] = "measured";
  assert.equal(validateRelationshipStudyPayload(spyOff).reason, "nonfinite_or_forged_residual_cell");

  const asym = clone(actual);
  asym.matrix.raw[0][1] = 0.2;
  assert.equal(validateRelationshipStudyPayload(asym).reason, "asymmetric_matrix");

  const floor = clone(actual);
  floor.matrix.raw_n[0][1] = 59;
  floor.matrix.raw_n[1][0] = 59;
  assert.equal(validateRelationshipStudyPayload(floor).ok, false);

  const slots = clone(actual);
  slots.matrix.raw_n[0][1] = 253;
  slots.matrix.raw_n[1][0] = 253;
  assert.equal(validateRelationshipStudyPayload(slots).ok, false);

  const missingPair = clone(actual);
  missingPair.pairs.pop();
  assert.equal(validateRelationshipStudyPayload(missingPair).reason, "pair_count_mismatch");

  const dupPair = clone(actual);
  dupPair.pairs[1] = clone(dupPair.pairs[0]);
  assert.equal(validateRelationshipStudyPayload(dupPair).reason, "duplicate_pair");

  const pairMismatch = clone(actual);
  pairMismatch.pairs[0].raw.value = 0.99;
  assert.equal(validateRelationshipStudyPayload(pairMismatch).reason, "pair_matrix_mismatch");

  const universe = clone(actual);
  universe.universe.accepted_universe = ["AAPL", "NVDA", "CVX", "CAT", "WMT", "SPY", "MSFT"];
  assert.equal(validateRelationshipStudyPayload(universe).reason, "malformed_universe");

  const basename = clone(actual);
  basename.series[0].provenance.relpath = "eod/NVDA.parquet";
  assert.equal(validateRelationshipStudyPayload(basename).reason, "invalid_scope_or_provenance");

  const spyPath = clone(actual);
  spyPath.benchmark.provenance.relpath = "eod/SPY.parquet";
  assert.equal(validateRelationshipStudyPayload(spyPath).reason, "invalid_scope_or_provenance");

  const freshMismatch = clone(actual);
  freshMismatch.series[0].close_date = "2026-12-28";
  freshMismatch.series[0].stale = false;
  assert.equal(validateRelationshipStudyPayload(freshMismatch).reason, "fresh_close_date_mismatch");
});

test("scoped CSS keeps internal matrix overflow, app theme, signed scale, and contrast tokens", () => {
  assert.match(css, /\.research-relationship-study \.rrs-scroll \{[^}]*overflow-x:\s*auto/s);
  assert.match(css, /overflow-x:\s*clip/);
  assert.match(css, /min-width:\s*42rem/);
  assert.match(css, /data-rrs-theme="dark"/);
  assert.match(css, /data-color-theme="dark"/);
  assert.match(css, /data-rrs-sign="pos"/);
  assert.match(css, /--rrs-text:\s*#111418/);
  assert.match(css, /--rrs-text:\s*#f3f5f8/);
  assert.match(css, /focus-visible/);
  const html = researchRelationshipStudyHtml(actual);
  assert.match(html, /Signed coefficient scale/);
  assert.match(html, /\+0\.80 to \+1\.00 very strong positive/);
  assert.match(html, /data-rrs-sign="pos"/);
});
