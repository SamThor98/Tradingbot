import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import {
  bindValuationWorkbook,
  createBlankWorkbookSet,
  createDemoWorkbookSet,
  parseManualInput,
  parseWorkbookSetText,
  applyPrefillSelection,
  normalizePrefillPayload,
  validateFieldReceipts,
  reduceValuationWorkbook,
  serializeWorkbookSet,
  valuationWorkbookHtml,
} from "../../webapp/static/modules/valuationWorkbook.js";
import {
  computeValuation,
  endMarginSensitivityMatrix,
  solveImpliedRevenueGrowth,
} from "../../webapp/static/modules/valuationWorkbookMath.js";

const CSS = readFileSync(new URL("../../webapp/static/valuationWorkbook.css", import.meta.url), "utf8");
const SRC = readFileSync(new URL("../../webapp/static/modules/valuationWorkbook.js", import.meta.url), "utf8");

function fakeRoot() {
  const listeners = { click: [], input: [], change: [], keydown: [], submit: [] };
  return {
    contains: () => true,
    addEventListener(type, fn) {
      listeners[type].push(fn);
    },
    removeEventListener(type, fn) {
      listeners[type] = (listeners[type] || []).filter((item) => item !== fn);
    },
    querySelectorAll() {
      return this._nodes || [];
    },
    querySelector() {
      return null;
    },
    getAttribute(name) {
      return name === "data-vw-selected" ? "co1" : null;
    },
    dispatch(type, event) {
      for (const fn of listeners[type] || []) fn(event);
    },
  };
}

function attrTarget(attrs) {
  return {
    value: attrs.value,
    files: attrs.files,
    getAttribute(name) {
      return attrs[name] ?? null;
    },
    closest(selector) {
      const match = selector.match(/^\[([^\]]+)\]$/);
      if (!match) return null;
      const key = match[1];
      return attrs[key] != null ? this : null;
    },
  };
}

test("blank template keeps missing figures Unknown and does not invent assumptions", () => {
  const html = valuationWorkbookHtml(createBlankWorkbookSet());
  assert.match(html, /Start blank workbook/);
  assert.doesNotMatch(html, /blank stays blank/);
  assert.match(html, /CUSTOM/);
  assert.doesNotMatch(html, />—</);
  assert.doesNotMatch(html, /ILLUSTRATIVE/);
  assert.doesNotMatch(html, /Northline Kilnworks/);
  const blank = createBlankWorkbookSet();
  assert.equal(blank.companies[0].draft.actuals.pricePerShare, null);
  assert.equal(blank.companies[0].draft.marketCase.wacc, null);
  assert.equal(blank.companies[0].fieldMeta["actuals.pricePerShare"], "unknown");
});

test("illustrative demo is labeled fictional and is not a user portfolio", () => {
  const demo = createDemoWorkbookSet();
  const html = valuationWorkbookHtml(demo);
  assert.equal(demo.fictional, true);
  assert.equal(demo.illustrative, true);
  assert.match(html, /ILLUSTRATIVE/);
  assert.doesNotMatch(html, /not the user portfolio/);
  assert.match(html, /Northline Kilnworks \(fictional\)/);
  assert.match(html, /Harbor Packworks \(fictional\)/);
  assert.match(html, /Market input/);
  assert.match(html, /Inside view/);
  const solved = solveImpliedRevenueGrowth(demo.companies[0].draft, {
    caseKey: "marketCase",
    growthMin: -0.2,
    growthMax: 0.8,
  });
  assert.equal(solved.solved, true);
  const pct = `${(solved.impliedRevenueCagr * 100).toFixed(1)}%`;
  assert.match(html, new RegExp(pct.replace("%", "\\%")));
});

test("optional P/E and gross margin stay blank when not supplied", () => {
  const html = valuationWorkbookHtml(createDemoWorkbookSet());
  assert.match(html, /34\.1%/);
  assert.match(html, /P \/ E/);
  assert.match(html, /Gross margin/);
  const harbor = html.split("Harbor Packworks (fictional)</button></td>")[1] || "";
  assert.doesNotMatch(harbor, /<td class="mono-nums">—<\/td>/);
  const blankHtml = valuationWorkbookHtml(createBlankWorkbookSet());
  assert.doesNotMatch(blankHtml, /P\/E and gross margin stay blank/);
});

test("invalid manual input is rejected and stored zero stays zero", () => {
  assert.equal(parseManualInput("", "number").status, "unknown");
  assert.equal(parseManualInput("abc", "number").status, "invalid");
  assert.equal(parseManualInput("https://example.test", "text").status, "invalid");
  assert.equal(parseManualInput("0", "number").value, 0);
  assert.equal(parseManualInput("0", "percent").value, 0);
  let state = createBlankWorkbookSet();
  state = reduceValuationWorkbook(state, {
    type: "field",
    companyId: "co1",
    path: "actuals.cash",
    raw: "nope",
  });
  assert.equal(state.companies[0].draft.actuals.cash, null);
  assert.match(state.companies[0].fieldMeta["actuals.cash__error"], /finite number/);
  state = reduceValuationWorkbook(state, {
    type: "field",
    companyId: "co1",
    path: "actuals.cash",
    raw: "0",
  });
  assert.equal(state.companies[0].draft.actuals.cash, 0);
  const html = valuationWorkbookHtml(state);
  assert.match(html, /value="0"/);
});

test("demo hurdle chart uses full-width colored marks instead of a tiny SVG plot", () => {
  const html = valuationWorkbookHtml(createDemoWorkbookSet());
  assert.match(html, /vw-hurdle-track/);
  assert.match(html, /vw-mark-implied/);
  assert.match(html, /vw-mark-market/);
  assert.match(html, /vw-mark-inside/);
  assert.match(html, /style="left:calc\(0\.55rem \+ \(100% - 1\.1rem\) \* \d+\.\d+ \/ 100\)"/);
  assert.match(html, /role="img"/);
  assert.match(html, /Price-implied /);
  assert.match(html, /vw-hurdle-labels/);
  assert.doesNotMatch(html, /vw-mark-label/);
  assert.doesNotMatch(html, /viewBox="0 0 100 24"/);
  assert.doesNotMatch(html, /<circle /);
  assert.match(CSS, /\.vw-hurdle-track\s*\{[^}]*width:\s*100%/s);
  assert.match(CSS, /\.vw-mark-dot\s*\{[^}]*width:\s*0\.85rem/s);
  assert.match(CSS, /\.vw-mark-implied \.vw-mark-dot/);
  assert.match(CSS, /--ol-accent/);
  assert.match(CSS, /--ol-gold/);
  assert.match(CSS, /--ol-bad/);
  assert.doesNotMatch(CSS, /\.vw-chart svg/);
});

test("complete demo computes reverse DCF, scenario difference, sensitivity, and projection rows", () => {
  const demo = createDemoWorkbookSet();
  const html = valuationWorkbookHtml(demo, { projectionCase: "marketCase" });
  const valuation = computeValuation(demo.companies[0].draft);
  assert.equal(valuation.ok, true);
  assert.match(html, /price-implied revenue CAGR/);
  assert.match(html, /Scenario difference/);
  assert.match(html, /terminal-value dependence/);
  assert.match(html, /Growth hurdle sensitivity grid/);
  assert.match(html, /Annual projection rows/);
  assert.match(html, /NOPAT/);
  assert.match(html, /FCFF/);
  assert.doesNotMatch(html, /Growth hurdle sensitivity grid[\s\S]*?<tbody><tr><td colspan/);
  const blankHtml = valuationWorkbookHtml(createBlankWorkbookSet());
  assert.doesNotMatch(blankHtml, /sensitivity grid stays blank/);
});

test("end-period and mature margins stay separate and blank endMargin keeps the same-margin convention", () => {
  const demo = createDemoWorkbookSet();
  const html = valuationWorkbookHtml(demo);
  assert.match(html, /End-period operating margin \(optional\)/);
  assert.match(html, /Mature operating margin/);
  assert.doesNotMatch(html, /End \/ mature operating margin/);
  assert.equal(demo.companies[0].draft.marketCase.endMargin, 0.132);
  assert.equal(demo.companies[0].draft.marketCase.terminalMargin, 0.125);
  assert.match(html, /explicit end-period margin 13\.2%/);
  let harbor = { ...demo, selectedId: "co2" };
  const harborHtml = valuationWorkbookHtml(harbor);
  assert.equal(Object.prototype.hasOwnProperty.call(harbor.companies[1].draft.marketCase, "endMargin"), false);
  assert.match(harborHtml, /same-margin convention/);
  let state = createBlankWorkbookSet();
  state = reduceValuationWorkbook(state, {
    type: "field",
    companyId: "co1",
    path: "marketCase.endMargin",
    raw: "14",
  });
  assert.equal(state.companies[0].draft.marketCase.endMargin, 0.14);
  state = reduceValuationWorkbook(state, {
    type: "field",
    companyId: "co1",
    path: "marketCase.endMargin",
    raw: "",
  });
  assert.equal(Object.prototype.hasOwnProperty.call(state.companies[0].draft.marketCase, "endMargin"), false);
  const exported = JSON.parse(serializeWorkbookSet(state));
  assert.equal(Object.prototype.hasOwnProperty.call(exported.companies[0].draft.marketCase, "endMargin"), false);
  const grid = endMarginSensitivityMatrix(demo.companies[0].draft, {
    caseKey: "marketCase",
    growthMin: -0.2,
    growthMax: 0.8,
    waccValues: [0.071, 0.091, 0.111],
    endMarginValues: [0.092, 0.132, 0.172],
  });
  assert.equal(grid.ok, true);
  assert.equal(grid.matrix.variedMargin, "endMargin");
  assert.equal(grid.matrix.matureTerminalMarginHeldFixed, true);
  assert.match(html, /Mature terminal margin stays fixed/);
});

test("malformed import is rejected and a valid preview requires replace confirmation", () => {
  const bad = parseWorkbookSetText("{nope");
  assert.equal(bad.ok, false);
  assert.match(bad.error, /not valid JSON/);
  const url = parseWorkbookSetText("https://example.test/workbook.json");
  assert.equal(url.ok, false);
  const htmlError = valuationWorkbookHtml(createBlankWorkbookSet(), { importError: bad.error });
  assert.match(htmlError, /Import rejected/);
  const exported = serializeWorkbookSet(createDemoWorkbookSet());
  const parsed = parseWorkbookSetText(exported);
  assert.equal(parsed.ok, true);
  const previewHtml = valuationWorkbookHtml(createBlankWorkbookSet(), { importPreview: parsed.preview });
  assert.match(previewHtml, /Import preview/);
  assert.match(previewHtml, /Replace workbook/);
  assert.match(previewHtml, /Keep current workbook/);
});

test("HTML and SVG escape untrusted company text", () => {
  let state = createBlankWorkbookSet();
  state = reduceValuationWorkbook(state, {
    type: "field",
    companyId: "co1",
    path: "identity.name",
    raw: "<img src=x onerror=alert(1)>",
  });
  const html = valuationWorkbookHtml(state);
  assert.match(html, /&lt;img src=x onerror=alert\(1\)&gt;/);
  assert.doesNotMatch(html, /<img src=x/);
  assert.match(SRC, /escapeHtml/);
  assert.doesNotMatch(SRC, /insertAdjacentHTML/);
});

test("binder emits native input, template, and import-confirm events", () => {
  const root = fakeRoot();
  const seen = [];
  const unbind = bindValuationWorkbook(root, {
    onFieldChange(payload) {
      seen.push(["field", payload.path, payload.raw, payload.status]);
    },
    onLoadBlank() {
      seen.push(["blank"]);
    },
    onLoadDemo() {
      seen.push(["demo"]);
    },
    onSelectCompany(id) {
      seen.push(["select", id]);
    },
    onImportConfirm() {
      seen.push(["confirm"]);
    },
    onAddCompany() {
      seen.push(["add"]);
    },
  });
  root.dispatch("click", { target: attrTarget({ "data-vw-blank": "" }) });
  root.dispatch("click", { target: attrTarget({ "data-vw-demo": "" }) });
  root.dispatch("click", { target: attrTarget({ "data-vw-select": "co2" }) });
  root.dispatch("click", { target: attrTarget({ "data-vw-add": "" }) });
  root.dispatch("click", { target: attrTarget({ "data-vw-import-confirm": "" }) });
  root.dispatch("input", {
    target: attrTarget({
      "data-vw-field": "marketCase.revenueCagr",
      "data-vw-company": "co1",
      value: "4.5",
    }),
  });
  assert.deepEqual(seen[0], ["blank"]);
  assert.deepEqual(seen[1], ["demo"]);
  assert.deepEqual(seen[2], ["select", "co2"]);
  assert.deepEqual(seen[3], ["add"]);
  assert.deepEqual(seen[4], ["confirm"]);
  assert.deepEqual(seen[5], ["field", "marketCase.revenueCagr", "4.5", "manual"]);
  unbind();
});

test("company cap and CSS 390 layout contract", () => {
  let state = createBlankWorkbookSet();
  for (let i = 0; i < 12; i += 1) state = reduceValuationWorkbook(state, { type: "add" });
  assert.equal(state.companies.length, 8);
  assert.match(CSS, /@media \(max-width: 390px\)/);
  assert.match(CSS, /\.vw-toolbar button/);
  assert.match(CSS, /width: 100%/);
  assert.match(CSS, /overflow-x: clip/);
  assert.match(valuationWorkbookHtml(state), /Add company/);
});

test("source labels distinguish Unknown, Manual, and Illustrative", () => {
  const blankHtml = valuationWorkbookHtml(createBlankWorkbookSet());
  assert.match(blankHtml, /data-source="unknown"/);
  assert.doesNotMatch(blankHtml, />—</);
  const demoHtml = valuationWorkbookHtml(createDemoWorkbookSet());
  assert.match(demoHtml, /data-source="illustrative"/);
  let state = createBlankWorkbookSet();
  state = reduceValuationWorkbook(state, {
    type: "field",
    companyId: coId(state),
    path: "source.sourceLabel",
    raw: "Operator worksheet 2026-12-29",
  });
  const html = valuationWorkbookHtml(state);
  assert.match(html, /Operator worksheet 2026-12-29/);
  assert.match(html, /data-source="manual"/);
});

function coId(state) {
  return state.companies[0].id;
}

const PREFILL_PAYLOAD = {
  schema_id: "valuation_workbook_sources_v1",
  ticker: "EXM",
  as_of: "2026-12-15",
  identity: { ticker: "EXM", cik: "0000123456" },
  status: "partial",
  candidates: {
    baseRevenue: {
      status: "measured",
      value: "120.5",
      provenance: { tag: "Revenues", start: "2025-01-01", end: "2025-12-31", filed: "2026-02-20", accn: "0000000000-26-000001", form: "10-K" },
    },
    operatingMargin: { status: "unmeasured", reason: "operating_margin_unavailable", value: null },
    cash: {
      status: "measured",
      value: "8.2",
      provenance: { tag: "CashAndCashEquivalentsAtCarryingValue", end: "2025-12-31", filed: "2026-02-20", accn: "0000000000-26-000001" },
    },
    debt: { status: "unmeasured", reason: "interest_bearing_debt_incomplete", value: null },
    pricePerShare: {
      status: "measured",
      value: 19.4,
      price_basis: "split_adjusted_close",
      price_date: "2026-12-15",
      provenance: { tag: "close" },
    },
    grossMargin: { status: "unmeasured", value: null },
    coverShares: {
      status: "measured",
      value: "40",
      share_basis: "cover_page_actual_common_shares",
      provenance: { tag: "EntityCommonStockSharesOutstanding", end: "2026-01-31", filed: "2026-02-20", accn: "0000000000-26-000001" },
    },
    dilutedSharesWeightedAverage: {
      status: "measured",
      value: "41.2",
      share_basis: "historical_diluted_weighted_average",
      provenance: { tag: "WeightedAverageNumberOfDilutedSharesOutstanding", start: "2025-01-01", end: "2025-12-31", filed: "2026-02-20", accn: "0000000000-26-000001" },
    },
    otherClaims: { status: "unmeasured", reason: "no_other_claims_assumption", value: null },
  },
  warnings: ["share_price_basis_mismatch"],
  caveats: ["Analyst assumptions are not filled."],
  unmeasured: ["operatingMargin", "debt", "otherClaims"],
  share_price_basis: { mismatch: true, reason: "cover_page_shares_and_split_adjusted_close_are_not_certified_equivalent" },
};

test("prefill preview shows measured candidates and never auto-fills assumptions", () => {
  const html = valuationWorkbookHtml(createBlankWorkbookSet(), { prefillPayload: PREFILL_PAYLOAD });
  assert.match(html, /Optional local measured prefill/);
  assert.match(html, /Request local candidates/);
  assert.match(html, /Revenues/);
  assert.match(html, /0000000000-26-000001/);
  assert.match(html, /Historical Diluted Weighted Average/);
  assert.match(html, /not a current share count/i);
  assert.match(html, /Basis mismatch/);
  assert.doesNotMatch(html, /Share and price bases are not certified equivalent/);
  assert.doesNotMatch(html, /labeledAsConsensus/);
  const blank = createBlankWorkbookSet();
  assert.equal(blank.companies[0].draft.actuals.baseRevenue, null);
  assert.equal(blank.companies[0].draft.marketCase.wacc, null);
});

test("prefill apply writes only selected empty safe fields and keeps existing actuals", () => {
  let state = createBlankWorkbookSet();
  state = reduceValuationWorkbook(state, {
    type: "field",
    companyId: "co1",
    path: "actuals.cash",
    raw: "3",
  });
  state = applyPrefillSelection(state, PREFILL_PAYLOAD, [
    "baseRevenue",
    "cash",
    "pricePerShare",
    "dilutedSharesWeightedAverage",
    "coverShares",
  ]);
  assert.equal(state.companies[0].draft.actuals.baseRevenue, 120.5);
  assert.equal(state.companies[0].fieldMeta["actuals.baseRevenue"], "local_measured");
  assert.equal(state.companies[0].draft.actuals.cash, 3);
  assert.equal(state.companies[0].fieldMeta["actuals.cash"], "manual");
  assert.equal(state.companies[0].draft.actuals.pricePerShare, 19.4);
  assert.equal(state.companies[0].draft.actuals.dilutedShares, null);
  const millions = normalizePrefillPayload({
    schema_id: "valuation_workbook_sources_v1",
    ticker: "EXM",
    as_of: "2026-12-15",
    status: "partial",
    candidates: {
      baseRevenue: { status: "measured", value: 120.5, usd_millions: 120.5, raw: 120500000, provenance: { tag: "Revenues", end: "2025-12-31", filed: "2026-02-20", accn: "0000000000-26-000001" } },
      operatingMargin: { status: "measured", value: 0.118, raw_unit: "decimal", provenance: { formula: "OperatingIncomeLoss/Revenues", end: "2025-12-31", filed: "2026-02-20", accn: "0000000000-26-000001" } },
    },
  });
  assert.equal(millions.ok, true);
  assert.equal(millions.preview.rows.find((row) => row.id === "baseRevenue").value, 120.5);
  assert.equal(millions.preview.rows.find((row) => row.id === "operatingMargin").tag, "OperatingIncomeLoss/Revenues");
  assert.equal(state.companies[0].draft.marketCase.wacc, null);
  assert.equal(state.companies[0].draft.source.labeledAsConsensus, false);
  const html = valuationWorkbookHtml(state);
  assert.match(html, /data-source="local_measured"/);
  assert.match(html, />Local measured</);
  assert.equal(state.companies[0].fieldReceipts["actuals.baseRevenue"].tag, "Revenues");
  assert.equal(state.companies[0].fieldReceipts["actuals.baseRevenue"].accession, "0000000000-26-000001");
  assert.equal(state.companies[0].fieldReceipts["actuals.baseRevenue"].cutoff, "2026-12-15");
  assert.match(html, /Measured field receipts/);
  assert.match(html, /0000000000-26-000001/);
});

test("field receipts survive export/import and old sets without receipts stay compatible", () => {
  let state = createBlankWorkbookSet();
  state = applyPrefillSelection(state, PREFILL_PAYLOAD, ["baseRevenue", "pricePerShare"]);
  const exported = serializeWorkbookSet(state);
  const parsed = parseWorkbookSetText(exported);
  assert.equal(parsed.ok, true);
  const receipt = parsed.preview.companies[0].fieldReceipts["actuals.baseRevenue"];
  assert.equal(receipt.tag, "Revenues");
  assert.equal(receipt.accession, "0000000000-26-000001");
  assert.equal(receipt.filed, "2026-02-20");
  assert.equal(receipt.periodStart, "2025-01-01");
  assert.equal(receipt.periodEnd, "2025-12-31");
  assert.equal(receipt.cik, "0000123456");
  assert.equal(parsed.preview.companies[0].fieldMeta["actuals.baseRevenue"], "local_measured");
  const html = valuationWorkbookHtml(parsed.preview);
  assert.match(html, /Measured field receipts/);
  const legacy = parseWorkbookSetText(serializeWorkbookSet(createDemoWorkbookSet()));
  assert.equal(legacy.ok, true);
  assert.equal(legacy.preview.companies[0].fieldReceipts["actuals.baseRevenue"], undefined);
});

test("unsafe extra receipt keys and URLs are rejected on import", () => {
  const extra = validateFieldReceipts({
    "actuals.baseRevenue": { path: "actuals.baseRevenue", tag: "Revenues", abspath: "C:\\\\secret" },
  });
  assert.equal(extra.ok, false);
  const url = validateFieldReceipts({
    "actuals.baseRevenue": { path: "actuals.baseRevenue", tag: "https://example.test/x" },
  });
  assert.equal(url.ok, false);
  let state = createBlankWorkbookSet();
  state = applyPrefillSelection(state, PREFILL_PAYLOAD, ["baseRevenue"]);
  const payload = JSON.parse(serializeWorkbookSet(state));
  payload.companies[0].fieldReceipts["actuals.baseRevenue"].rawObject = { leak: true };
  const rejected = parseWorkbookSetText(JSON.stringify(payload));
  assert.equal(rejected.ok, false);
  payload.companies[0].fieldReceipts = {
    "actuals.dilutedShares": { path: "actuals.dilutedShares", tag: "shares" },
  };
  const shares = parseWorkbookSetText(JSON.stringify(payload));
  assert.equal(shares.ok, false);
});

test("manual edit clears that field receipt and relabels the field manual", () => {
  let state = createBlankWorkbookSet();
  state = applyPrefillSelection(state, PREFILL_PAYLOAD, ["baseRevenue", "pricePerShare"]);
  state = reduceValuationWorkbook(state, {
    type: "field",
    companyId: "co1",
    path: "actuals.baseRevenue",
    raw: "99",
  });
  assert.equal(state.companies[0].draft.actuals.baseRevenue, 99);
  assert.equal(state.companies[0].fieldMeta["actuals.baseRevenue"], "manual");
  assert.equal(state.companies[0].fieldReceipts["actuals.baseRevenue"], undefined);
  assert.equal(state.companies[0].fieldReceipts["actuals.pricePerShare"].tag, "close");
  const html = valuationWorkbookHtml(state);
  assert.match(html, /data-source="manual"/);
});

test("measured facts cannot be applied to fictional demo companies", () => {
  const demo = createDemoWorkbookSet();
  const html = valuationWorkbookHtml(demo, { prefillPayload: PREFILL_PAYLOAD });
  assert.doesNotMatch(html, /Start a blank workbook first/);
  assert.match(html, /data-workbook-kind="illustrative"/);
  const next = applyPrefillSelection(demo, PREFILL_PAYLOAD, ["baseRevenue"]);
  assert.equal(next.companies[0].draft.actuals.baseRevenue, demo.companies[0].draft.actuals.baseRevenue);
  assert.equal(next.companies[0].fieldReceipts["actuals.baseRevenue"], undefined);
  assert.equal(next.companies[0].draft.fictional, true);
});

test("binder emits explicit prefill request, apply, and cancel events", () => {
  const root = fakeRoot();
  root._nodes = [
    { checked: true, disabled: false, getAttribute: () => "baseRevenue" },
    { checked: true, disabled: true, getAttribute: () => "dilutedSharesWeightedAverage" },
  ];
  const seen = [];
  const unbind = bindValuationWorkbook(root, {
    onPrefillRequest(payload) {
      seen.push(["request", payload.ticker, payload.asOf]);
    },
    onPrefillApply(payload) {
      seen.push(["apply", payload.companyId, payload.fieldIds.join(",")]);
    },
    onPrefillCancel() {
      seen.push(["cancel"]);
    },
  });
  root.dispatch("submit", {
    preventDefault() {},
    target: {
      getAttribute: (name) => (name === "data-vw-prefill-form" ? "" : null),
      querySelector(selector) {
        if (selector === "[data-vw-prefill-ticker]") return { value: "exm" };
        if (selector === "[data-vw-prefill-asof]") return { value: "2026-12-15" };
        return null;
      },
    },
  });
  root.dispatch("click", { target: attrTarget({ "data-vw-prefill-apply": "" }) });
  root.dispatch("click", { target: attrTarget({ "data-vw-prefill-cancel": "" }) });
  assert.deepEqual(seen[0], ["request", "EXM", "2026-12-15"]);
  assert.deepEqual(seen[1], ["apply", "co1", "baseRevenue"]);
  assert.deepEqual(seen[2], ["cancel"]);
  root.dispatch("submit", {
    preventDefault() {},
    target: {
      getAttribute: (name) => (name === "data-vw-prefill-form" ? "" : null),
      querySelector(selector) {
        if (selector === "[data-vw-prefill-ticker]") return { value: "" };
        if (selector === "[data-vw-prefill-asof]") return { value: "2026-12-15" };
        return null;
      },
    },
  });
  assert.equal(seen.length, 3);
  const bad = normalizePrefillPayload({ schema_id: "other" });
  assert.equal(bad.ok, false);
  unbind();
});

test("measured monetary candidates convert from USD millions into imported workbook scale", () => {
  const state = createBlankWorkbookSet();
  const measuredPayload = structuredClone(PREFILL_PAYLOAD);
  measuredPayload.candidates.baseRevenue.raw_unit = "USD";
  measuredPayload.candidates.baseRevenue.provenance.unit = "USD";
  const base = applyPrefillSelection(state, measuredPayload, ["baseRevenue"]);
  const measuredMillions = base.companies[0].draft.actuals.baseRevenue;
  assert.ok(Number.isFinite(measuredMillions) && measuredMillions > 0);
  for (const [moneyScale, divisor] of [["ones", 1], ["thousands", 1000], ["millions", 1000000], ["billions", 1000000000]]) {
    const custom = createBlankWorkbookSet();
    custom.companies[0].draft.units.moneyScale = moneyScale;
    const next = applyPrefillSelection(custom, measuredPayload, ["baseRevenue"]);
    const company = next.companies[0];
    assert.equal(company.draft.actuals.baseRevenue, measuredMillions * 1e6 / divisor);
    assert.equal(company.fieldReceipts["actuals.baseRevenue"].workbookUnit, "USD " + moneyScale);
    assert.equal(company.fieldReceipts["actuals.baseRevenue"].value, company.draft.actuals.baseRevenue);
    assert.equal(company.fieldReceipts["actuals.baseRevenue"].unit, "USD");
  }
});
