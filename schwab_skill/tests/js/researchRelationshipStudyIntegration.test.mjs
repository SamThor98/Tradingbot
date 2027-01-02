/**
 * CIO relationship-study Drivers-panel integration.
 * Actual report100 route envelopes only. No network, no dashboard reload, no data mutation.
 */

import test from "node:test";
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";

import {
  RESEARCH_RELATIONSHIP_FIXED_AS_OF,
  RESEARCH_RELATIONSHIP_STUDY_CSS_HREF,
  bindResearchRelationshipStudy,
  researchRelationshipStudyHtml,
  validateRelationshipStudyPayload,
} from "../../webapp/static/modules/researchRelationshipStudy.js";
import {
  RELATIONSHIP_STUDY_FIXED_FIVE,
  RELATIONSHIP_STUDY_PATH,
  RELATIONSHIP_STUDY_REVIEWED_NAMES,
  RESEARCH_PREVIEW_HREF,
  classifyRelationshipStudyPayload,
  createRelationshipStudyLoadGate,
  relationshipStudyPath,
  relationshipStudyRequestedTickers,
  relationshipStudyUnavailableHtml,
  relationshipStudyUpgradeHtml,
  researchBackendUpgradeHtml,
} from "../../webapp/static/panels/researchDesk.js";

const PANEL_SRC = readFileSync(new URL("../../webapp/static/panels/researchDesk.js", import.meta.url), "utf8");
const MODULE_SRC = readFileSync(new URL("../../webapp/static/modules/researchRelationshipStudy.js", import.meta.url), "utf8");
const CSS_SRC = readFileSync(new URL("../../webapp/static/researchRelationshipStudy.css", import.meta.url), "utf8");
const PANEL_CSS_SRC = readFileSync(new URL("../../webapp/static/researchRelationshipStudyPanel.css", import.meta.url), "utf8");
const COMPANY_SRC = readFileSync(new URL("../../webapp/static/modules/researchCompanyOperatingHistory.js", import.meta.url), "utf8");
const APP_SRC = readFileSync(new URL("../../webapp/static/app.js", import.meta.url), "utf8");
const INDEX_SRC = readFileSync(new URL("../../webapp/static/index.html", import.meta.url), "utf8");

function load(name) {
  return JSON.parse(
    readFileSync(new URL(`../fixtures/js_envelopes/report103_relationship_study_ui/${name}`, import.meta.url), "utf8"),
  );
}

// The reviewed hashes were taken from CRLF checkouts. Hash that form so Linux agrees.
function sha256(text) {
  return createHash("sha256").update(text.replace(/\r?\n/g, "\r\n")).digest("hex");
}

function cell(payload, left, right, metric) {
  const i = payload.tickers.indexOf(left);
  const j = payload.tickers.indexOf(right);
  return {
    value: payload.matrix[metric][i][j],
    n: payload.matrix[`${metric}_n`][i][j],
    status: payload.matrix[`${metric}_status`][i][j],
  };
}

function attr(html, name) {
  const match = html.match(new RegExp(`${name}="([^"]*)"`));
  return match ? match[1] : "";
}

function fakeRoot(initialHtml) {
  const root = {
    html: "",
    focused: "",
    revealed: false,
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
      if (selector === "#rrs-pair-detail") {
        return this.html.includes('id="rrs-pair-detail"')
          ? [{ scrollIntoView() { root.revealed = true; } }]
          : [];
      }
      if (selector.includes(".rrs-scroll")) {
        return [{ scrollLeft: 24 }];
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
    scrollIntoView() {
      root.revealed = true;
    },
    focus() {
      root.focused = `${this.attrs["data-rrs-left"] || ""}:${this.attrs["data-rrs-right"] || ""}:${this.attrs["data-rrs-metric"] || ""}:${this.attrs.role || ""}`;
    },
    click() {
      if (this.listeners.click) this.listeners.click();
    },
  };
}

const FIVE = load("five_name_relationship_study.json");
const SIX = load("six_name_relationship_study.json");
const WRONG_TICKER = load("wrong_ticker_relationship_study.json");
const WRONG_DATE = load("wrong_date_relationship_study.json");
const TENANT = load("tenant_closed_relationship_study.json");

test("frozen report95 renderer hashes stay unchanged", () => {
  assert.equal(sha256(MODULE_SRC), "fed635737848514a3987b5854f5ff0a20b0aa54f61605864691eb1ee70cb4636");
  assert.equal(sha256(CSS_SRC), "d86b228b4b23f0fb4ca44d28428ce824c17f1fec13b8fcbc88b0fa5e390020a2");
  assert.equal(sha256(COMPANY_SRC), "57e87c0aac44e27ea2633f608a7f9870a321e0d3fea946c82b730d0f38f2ccbd");
});

test("actual five-name route payload keeps 10 pairs, n252/127, and NVDA/CAT raw versus residual", () => {
  const classified = classifyRelationshipStudyPayload(FIVE, {
    tickers: relationshipStudyRequestedTickers(false),
    asOf: RESEARCH_RELATIONSHIP_FIXED_AS_OF,
  });
  assert.equal(classified.ok, true, classified.reason);
  assert.equal(FIVE.status, "ok");
  assert.equal(FIVE.audience, "operator");
  assert.equal(FIVE.authorized, true);
  assert.equal(FIVE.authorization, "operator");
  assert.equal(FIVE.as_of, "2026-12-29");
  assert.deepEqual(FIVE.tickers, [...RELATIONSHIP_STUDY_FIXED_FIVE]);
  assert.equal(FIVE.pairs.length, 10);
  assert.equal(FIVE.coverage.pair_count, 10);
  const raw = cell(FIVE, "NVDA", "CAT", "raw");
  const residual = cell(FIVE, "NVDA", "CAT", "residual");
  const down = cell(FIVE, "NVDA", "CAT", "down_market");
  assert.equal(raw.value, 0.46442216861206254);
  assert.equal(residual.value, 0.0014640004932324421);
  assert.equal(raw.n, 252);
  assert.equal(residual.n, 252);
  assert.equal(down.n, 127);
  assert.equal(raw.status, "measured");
  const html = researchRelationshipStudyHtml(FIVE, { left: "NVDA", right: "CAT", metric: "raw" });
  assert.match(html, /\+0\.464422/);
  assert.match(html, /n=252/);
  assert.match(html, /n=127/);
  assert.match(html, /eod\/NVDA\.parquet sha256 /);
  assert.match(html, /eod\/CAT\.parquet sha256 /);
  assert.match(html, /Pair detail: NVDA \/ CAT/);
  const residualHtml = researchRelationshipStudyHtml(FIVE, { left: "NVDA", right: "CAT", metric: "residual" });
  assert.match(residualHtml, /\+0\.001464/);
  assert.doesNotMatch(html, /MSFT/);
  assert.doesNotMatch(html, /[A-Za-z]:[\\/]/);
});

test("actual six-name route payload keeps 15 pairs and null SPY residual", () => {
  const classified = classifyRelationshipStudyPayload(SIX, {
    tickers: relationshipStudyRequestedTickers(true),
    asOf: RESEARCH_RELATIONSHIP_FIXED_AS_OF,
  });
  assert.equal(classified.ok, true, classified.reason);
  assert.equal(SIX.status, "partial");
  assert.deepEqual(SIX.tickers, [...RELATIONSHIP_STUDY_REVIEWED_NAMES]);
  assert.equal(SIX.pairs.length, 15);
  assert.equal(SIX.coverage.pair_count, 15);
  assert.equal(SIX.coverage.pairs_residual_measured, 10);
  const spyResidual = cell(SIX, "AAPL", "SPY", "residual");
  assert.equal(spyResidual.value, null);
  assert.equal(spyResidual.status, "constant_series");
  assert.equal(spyResidual.n, 252);
  const html = researchRelationshipStudyHtml(SIX, { left: "AAPL", right: "SPY", metric: "residual", theme: "dark" });
  assert.match(html, /Near Constant Residual/);
  assert.match(html, /data-rrs-theme="dark"/);
  assert.match(html, /eod_extra\/SPY\.parquet sha256 /);
  assert.doesNotMatch(html, />0\.000000</);
  assert.equal(cell(SIX, "NVDA", "CAT", "raw").value, 0.46442216861206254);
  assert.equal(cell(SIX, "NVDA", "CAT", "residual").value, 0.0014640004932324421);
});

test("wrong date, wrong ticker, and tenant envelopes stay unavailable without fallback", () => {
  assert.equal(WRONG_TICKER.reason, "ticker_not_reviewed");
  assert.equal(WRONG_TICKER.status, "rejected");
  assert.deepEqual(WRONG_TICKER.pairs, []);
  assert.equal(validateRelationshipStudyPayload(WRONG_TICKER).ok, false);
  assert.equal(classifyRelationshipStudyPayload(WRONG_TICKER).ok, false);
  assert.equal(WRONG_DATE.reason, "as_of_must_be_fixed_cutoff");
  assert.equal(WRONG_DATE.as_of, "2026-12-28");
  assert.equal(classifyRelationshipStudyPayload(WRONG_DATE).ok, false);
  assert.equal(TENANT.reason, "tenant_local_reads_forbidden");
  assert.equal(TENANT.audience, "tenant");
  assert.equal(TENANT.authorized, false);
  assert.equal(TENANT.count, null);
  assert.deepEqual(TENANT.pairs, []);
  assert.equal(classifyRelationshipStudyPayload(TENANT).ok, false);
  const tenantHtml = researchRelationshipStudyHtml(TENANT);
  assert.match(tenantHtml, /Tenant Local Reads Forbidden/);
  assert.doesNotMatch(tenantHtml, /tenant_local_reads_forbidden/);
  assert.doesNotMatch(tenantHtml, /\+0\.464422/);
  const unavailable = relationshipStudyUnavailableHtml("tenant_local_reads_forbidden");
  assert.match(unavailable, /Tenant Local Reads Forbidden/);
  assert.doesNotMatch(unavailable, /tenant_local_reads_forbidden/);
  assert.doesNotMatch(unavailable, /No fallback matrix is shown/);
  assert.doesNotMatch(unavailable, /\+0\.464422/);
});

test("path builder accepts only the fixed five, optional SPY, and exact cutoff", () => {
  assert.equal(
    relationshipStudyPath(false, "2026-12-29"),
    "/api/research-desk/relationship-study?tickers=AAPL,NVDA,CVX,CAT,WMT&as_of=2026-12-29",
  );
  assert.equal(
    relationshipStudyPath(true, "2026-12-29"),
    "/api/research-desk/relationship-study?tickers=AAPL,NVDA,CVX,CAT,WMT,SPY&as_of=2026-12-29",
  );
  assert.equal(relationshipStudyPath(false, "2026-12-28"), "");
  assert.equal(RELATIONSHIP_STUDY_PATH, "/api/research-desk/relationship-study");
  const mismatched = classifyRelationshipStudyPayload(FIVE, {
    tickers: relationshipStudyRequestedTickers(true),
    asOf: "2026-12-29",
  });
  assert.equal(mismatched.ok, false);
  assert.equal(mismatched.reason, "response_identity_mismatch");
});

test("stale generation tokens drop older relationship responses", () => {
  const gate = createRelationshipStudyLoadGate();
  const first = gate.begin(relationshipStudyPath(false));
  const second = gate.begin(relationshipStudyPath(true));
  assert.equal(gate.isCurrent(first), false);
  assert.equal(gate.isCurrent(second), true);
  gate.invalidate();
  assert.equal(gate.isCurrent(second), false);
});

test("metric tabs and pair detail bind on the actual five-name payload", () => {
  const state = { metric: "raw", left: "", right: "", theme: "light" };
  const root = fakeRoot(researchRelationshipStudyHtml(FIVE, state));
  bindResearchRelationshipStudy(root, FIVE, state);
  const residualTab = root.querySelector("[data-rrs-metric=\"residual\"][role='tab']");
  residualTab.click();
  assert.equal(state.metric, "residual");
  assert.match(root.innerHTML, /aria-selected="true"[^>]*data-rrs-metric="residual"|data-rrs-metric="residual"[^>]*aria-selected="true"/);
  const cellBtn = root.querySelector('.rrs-cell-btn[data-rrs-left="NVDA"][data-rrs-right="CAT"][data-rrs-metric="residual"]');
  cellBtn.click();
  assert.equal(state.left, "NVDA");
  assert.equal(state.right, "CAT");
  assert.match(root.innerHTML, /Pair detail: NVDA \/ CAT/);
  assert.match(root.innerHTML, /\+0\.001464/);
  assert.equal(root.revealed, true);
});

test("panel mounts CIO Relationships inside Drivers without app.js or router edits", () => {
  const refresh = PANEL_SRC.split("export async function refreshDriverStudiesDesk")[1].split("async function runIndustryStudy")[0];
  assert.match(refresh, /mountRelationshipStudyHost/);
  assert.match(refresh, /loadRelationshipStudy/);
  const loader = PANEL_SRC.split("async function loadRelationshipStudy")[1].split("function ensureWatchlistSession")[0]
    || PANEL_SRC.split("async function loadRelationshipStudy")[1];
  assert.match(PANEL_SRC, /relationshipStudyPath/);
  assert.match(PANEL_SRC, /api\.get\(path/);
  assert.match(PANEL_SRC, /out\?\.status === 404/);
  assert.match(PANEL_SRC, /_relationshipStudyGen/);
  assert.match(PANEL_SRC, /classifyRelationshipStudyPayload/);
  assert.match(PANEL_SRC, /bindResearchRelationshipStudy/);
  assert.match(PANEL_SRC, /researchRelationshipStudyHost/);
  assert.match(PANEL_SRC, /researchDriverStudiesSection/);
  assert.match(PANEL_SRC, /researchRelationshipStudySpy/);
  assert.match(PANEL_SRC, /Reviewed names only/);
  assert.doesNotMatch(PANEL_SRC, /holdings.*relationship-study|scan.*relationship-study/i);
  assert.match(researchBackendUpgradeHtml(), /127\.0\.0\.1:8183/);
  assert.doesNotMatch(relationshipStudyUpgradeHtml(), /Not served by this backend/);
  assert.doesNotMatch(relationshipStudyUpgradeHtml(), /No fallback matrix is shown/);
  assert.equal(RESEARCH_PREVIEW_HREF, "http://127.0.0.1:8183/");
  assert.equal(RESEARCH_RELATIONSHIP_STUDY_CSS_HREF, "/static/researchRelationshipStudy.css");
  assert.doesNotMatch(MODULE_SRC, /\bfetch\s*\(/);
  assert.doesNotMatch(APP_SRC, /relationship-study/);
  assert.doesNotMatch(INDEX_SRC, /relationship-study/);
  assert.match(CSS_SRC, /@media \(max-width: 720px\)/);
  assert.match(CSS_SRC, /data-color-theme="dark"/);
  assert.match(CSS_SRC, /overflow-x: auto/);
  assert.match(CSS_SRC, /focus-visible/);
  assert.match(PANEL_CSS_SRC, /@media \(max-width: 720px\)/);
  assert.match(PANEL_CSS_SRC, /data-color-theme="dark"/);
  void loader;
});
