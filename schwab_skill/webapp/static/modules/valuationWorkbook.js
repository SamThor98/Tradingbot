/**
 * Interactive valuation workbook renderer.
 * Pure HTML plus an event binder. Manual inputs only. No fetch, no quotes,
 * no consensus download, no persistence, no orders.
 *
 * Host integration (do not edit consumers in this file):
 *   import {
 *     valuationWorkbookHtml,
 *     bindValuationWorkbook,
 *     createBlankWorkbookSet,
 *     createDemoWorkbookSet,
 *     reduceValuationWorkbook,
 *   } from "./modules/valuationWorkbook.js";
 *   host.innerHTML = valuationWorkbookHtml(state, uiState);
 *   bindValuationWorkbook(host, handlers);
 * Load `/static/valuationWorkbook.css` after readability.css.
 *
 * Math contract (valuationWorkbookMath.js):
 *   validateWorkbook, computeValuation, solveImpliedRevenueGrowth,
 *   sensitivityMatrix, endMarginSensitivityMatrix, createIllustrativeWorkbook,
 *   importWorkbook, exportWorkbook
 *   Optional case.endMargin is the explicit-horizon end-period operating margin.
 *   Case.terminalMargin is the mature margin. Absent endMargin uses the
 *   disclosed same-margin convention.
 *
 * Reducer events include prefillApply { payload, fieldIds } and prefillCancel.
 * Hosts should store prefillTicker/asOf/payload/selected in uiState and clear
 * the preview on cancel. This module never fetches.
 *
 * Callbacks (all optional):
 *   onSelectCompany(id)
 *   onAddCompany()
 *   onRemoveCompany(id)
 *   onFieldChange({ companyId, path, raw, value, unit })
 *   onLoadDemo()
 *   onLoadBlank()
 *   onExport()
 *   onImportText(text)
 *   onImportConfirm()
 *   onImportCancel()
 *   onProjectionCase(caseKey)
 *   onPrefillRequest({ ticker, asOf })
 *   onPrefillSelect({ fieldId, checked })
 *   onPrefillApply({ companyId, fieldIds })
 *   onPrefillCancel()
 *
 * State:
 *   { schemaVersion, kind, selectedId, companies: [{ id, draft, display, fieldMeta, fieldReceipts }] }
 *   Optional fieldReceipts are bounded provenance for applied measured fields.
 *   Host binds source identity; this module stores ticker/CIK from the payload only.
 * uiState:
 *   { importPreview, importError, projectionCase, solver,
 *     prefillTicker, prefillAsOf, prefillPayload, prefillError, prefillSelected }
 *
 * Prefill payload contract (host supplies; this module never fetches):
 *   schema_id: "valuation_workbook_sources_v1"
 *   ticker, as_of, status, candidates{}, warnings[], caveats[],
 *   share_price_basis{}, unmeasured[]
 *   Candidate fields may include status, value/raw/usd_millions/share_millions,
 *   provenance.tag/end/filed/accn/form, share_basis, price_basis, warnings.
 */

import { escapeHtml } from "./format.js";
import {
  WORKBOOK_KIND,
  WORKBOOK_SCHEMA_VERSION,
  computeValuation,
  createIllustrativeWorkbook,
  exportWorkbook,
  endMarginSensitivityMatrix,
  importWorkbook,
  solveImpliedRevenueGrowth,
  validateWorkbook,
} from "./valuationWorkbookMath.js";

export const VALUATION_WORKBOOK_CSS_HREF = "/static/valuationWorkbook.css";
export const VALUATION_WORKBOOK_SET_KIND = "valuation_workbook_set";
export const VALUATION_WORKBOOK_HEADING = "What growth does the entered price require?";
export const MAX_COMPANIES = 8;
export const MAX_IMPORT_CHARS = 200000;
export const MAX_NAME_CHARS = 120;
export const SOLVER_GROWTH_MIN = -0.2;
export const SOLVER_GROWTH_MAX = 0.8;
export const PREFILL_SCHEMA_ID = "valuation_workbook_sources_v1";
export const PREFILL_PAYLOAD_CONTRACT = Object.freeze({
  schema_id: PREFILL_SCHEMA_ID,
  request: Object.freeze({ ticker: "explicit uppercase ticker", asOf: "YYYY-MM-DD" }),
  payload_keys: Object.freeze([
    "schema_id",
    "ticker",
    "as_of",
    "status",
    "candidates",
    "warnings",
    "caveats",
    "share_price_basis",
    "unmeasured",
  ]),
  never_auto_fills: Object.freeze([
    "marketCase",
    "insideView",
    "wacc",
    "revenueCagr",
    "terminalMargin",
    "endMargin",
    "taxRate",
  ]),
});

const UNKNOWN = "Unknown";
const CASE_KEYS = Object.freeze(["marketCase", "insideView"]);
const RATE_PATHS = new Set([
  "actuals.operatingMargin",
  "display.grossMargin",
  "marketCase.revenueCagr",
  "marketCase.endMargin",
  "marketCase.terminalMargin",
  "marketCase.wacc",
  "marketCase.terminalGrowth",
  "marketCase.taxRate",
  "marketCase.terminalRoic",
  "insideView.revenueCagr",
  "insideView.endMargin",
  "insideView.terminalMargin",
  "insideView.wacc",
  "insideView.terminalGrowth",
  "insideView.taxRate",
  "insideView.terminalRoic",
]);
const INTEGER_PATHS = new Set(["marketCase.horizonYears", "insideView.horizonYears"]);
const TEXT_PATHS = new Set(["identity.name", "identity.ticker", "asOf", "source.sourceLabel", "notes"]);
const DISPLAY_PATHS = new Set(["display.grossMargin", "display.netIncome"]);
const URL_LIKE = /(?:[a-z][a-z0-9+.-]*:\/\/|javascript:|data:)/i;
const ABS_PATH_LIKE = /(?:^[a-zA-Z]:[\\/]|^\\\\|^\/(?:Users|home|tmp|var|etc)\/)/;
const ISO_DATE = /^\d{4}-\d{2}-\d{2}$/;
const ID_RE = /^[a-z][a-z0-9_-]{0,31}$/;
const CIK_RE = /^\d{1,10}$/;
const ACCN_RE = /^\d{10}-\d{2}-\d{6}$/;
const RECEIPT_PATHS = Object.freeze([
  "actuals.baseRevenue",
  "actuals.operatingMargin",
  "actuals.cash",
  "actuals.debt",
  "actuals.pricePerShare",
  "display.grossMargin",
]);
const RECEIPT_PATH_SET = new Set(RECEIPT_PATHS);
const RECEIPT_KEYS = Object.freeze([
  "path",
  "ticker",
  "cik",
  "cutoff",
  "periodStart",
  "periodEnd",
  "filed",
  "accession",
  "tag",
  "unit",
  "workbookUnit",
  "sourceLabel",
  "basis",
  "warnings",
  "value",
]);
const RECEIPT_KEY_SET = new Set(RECEIPT_KEYS);
const MAX_RECEIPT_WARNINGS = 8;
const MAX_RECEIPT_TEXT = 160;

const CASE_FIELDS = Object.freeze([
  { path: "revenueCagr", label: "Revenue CAGR", unit: "percent" },
  { path: "endMargin", label: "End-period operating margin (optional)", unit: "percent" },
  { path: "terminalMargin", label: "Mature operating margin", unit: "percent" },
  { path: "horizonYears", label: "Growth years", unit: "integer" },
  { path: "wacc", label: "Discount rate / WACC", unit: "percent" },
  { path: "terminalGrowth", label: "Terminal growth", unit: "percent" },
  { path: "terminalRoic", label: "Terminal ROIC", unit: "percent" },
  { path: "incrementalSalesToCapital", label: "Incremental sales / capital", unit: "number" },
  { path: "taxRate", label: "Cash tax rate", unit: "percent" },
]);

const ACTUAL_FIELDS = Object.freeze([
  { path: "actuals.baseRevenue", label: "Base revenue", unit: "number" },
  { path: "actuals.operatingMargin", label: "Starting operating margin", unit: "percent" },
  { path: "actuals.pricePerShare", label: "Entered price per share", unit: "number" },
  { path: "actuals.dilutedShares", label: "Diluted shares (manual; not a weighted-average)", unit: "number" },
  { path: "actuals.debt", label: "Debt", unit: "number" },
  { path: "actuals.cash", label: "Cash", unit: "number" },
  { path: "actuals.otherClaims", label: "Other claims", unit: "number" },
  { path: "display.grossMargin", label: "Gross margin (optional)", unit: "percent" },
  { path: "display.netIncome", label: "Net income for P/E (optional)", unit: "number" },
]);

function isPlainObject(value) {
  return Boolean(value) && typeof value === "object" && !Array.isArray(value);
}

function clone(value) {
  return JSON.parse(JSON.stringify(value));
}

function finiteOrNull(value) {
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}

function emptyCase() {
  return {
    revenueCagr: null,
    horizonYears: null,
    terminalMargin: null,
    wacc: null,
    terminalGrowth: null,
    taxRate: null,
    incrementalSalesToCapital: null,
    terminalRoic: null,
  };
}

function emptyDraft() {
  return {
    schemaVersion: WORKBOOK_SCHEMA_VERSION,
    kind: WORKBOOK_KIND,
    illustrative: false,
    fictional: false,
    asOf: "",
    source: {
      entryMode: "manual",
      assumptionOrigin: "user_entered_market_case",
      sourceLabel: "",
      labeledAsConsensus: false,
    },
    identity: { name: "", ticker: "" },
    units: {
      moneyScale: "millions",
      shareScale: "millions",
      rateUnit: "decimal",
      priceUnit: "currency_per_share",
    },
    actuals: {
      baseRevenue: null,
      operatingMargin: null,
      pricePerShare: null,
      dilutedShares: null,
      debt: null,
      cash: null,
      otherClaims: null,
    },
    marketCase: emptyCase(),
    insideView: emptyCase(),
    notes: "",
  };
}

function emptyDisplay() {
  return { grossMargin: null, netIncome: null };
}

function nextCompanyId(companies) {
  const used = new Set((companies || []).map((row) => row.id));
  for (let i = 1; i <= MAX_COMPANIES + 2; i += 1) {
    const id = `co${i}`;
    if (!used.has(id)) return id;
  }
  return `co${Date.now()}`;
}

function wrapCompany(id, draft, extras = {}) {
  return {
    id,
    draft: clone(draft),
    display: { ...emptyDisplay(), ...(extras.display || {}) },
    fieldMeta: { ...(extras.fieldMeta || {}) },
    fieldReceipts: { ...(extras.fieldReceipts || {}) },
  };
}

function markDraftSources(draft, source) {
  const meta = {};
  const walk = (prefix, value) => {
    if (value == null || value === "") {
      if (prefix) meta[prefix] = "unknown";
      return;
    }
    if (typeof value === "object") {
      for (const [key, child] of Object.entries(value)) {
        walk(prefix ? `${prefix}.${key}` : key, child);
      }
      return;
    }
    meta[prefix] = source;
  };
  walk("asOf", draft.asOf);
  walk("source.sourceLabel", draft.source?.sourceLabel);
  walk("identity.name", draft.identity?.name);
  walk("identity.ticker", draft.identity?.ticker);
  walk("actuals", draft.actuals);
  walk("marketCase", draft.marketCase);
  walk("insideView", draft.insideView);
  if (!hasOwn(draft.marketCase, "endMargin")) meta["marketCase.endMargin"] = "unknown";
  if (!hasOwn(draft.insideView, "endMargin")) meta["insideView.endMargin"] = "unknown";
  return meta;
}

export function createBlankCompany(id = "co1") {
  const draft = emptyDraft();
  return wrapCompany(id, draft, { fieldMeta: markDraftSources(draft, "unknown"), fieldReceipts: {} });
}

export function createBlankWorkbookSet() {
  const company = createBlankCompany("co1");
  return {
    schemaVersion: 1,
    kind: VALUATION_WORKBOOK_SET_KIND,
    illustrative: false,
    fictional: false,
    selectedId: company.id,
    companies: [company],
  };
}

function fictionalSecondCompany() {
  return {
    schemaVersion: WORKBOOK_SCHEMA_VERSION,
    kind: WORKBOOK_KIND,
    illustrative: true,
    fictional: true,
    asOf: "2026-12-15",
    source: {
      entryMode: "manual",
      assumptionOrigin: "user_inside_view",
      sourceLabel: "Fictional classroom figures; not a filing, quote, or consensus extract",
      labeledAsConsensus: false,
    },
    identity: { name: "Harbor Packworks (fictional)", ticker: "HPKW" },
    units: {
      moneyScale: "millions",
      shareScale: "millions",
      rateUnit: "decimal",
      priceUnit: "currency_per_share",
    },
    actuals: {
      baseRevenue: 312.0,
      operatingMargin: 0.094,
      pricePerShare: 18.2,
      dilutedShares: 28.0,
      debt: 74.0,
      cash: 19.5,
      otherClaims: 3.1,
    },
    marketCase: {
      revenueCagr: 0.038,
      horizonYears: 5,
      terminalMargin: 0.102,
      wacc: 0.087,
      terminalGrowth: 0.021,
      taxRate: 0.22,
      incrementalSalesToCapital: 1.9,
      terminalRoic: 0.108,
    },
    insideView: {
      revenueCagr: 0.051,
      horizonYears: 5,
      terminalMargin: 0.111,
      wacc: 0.085,
      terminalGrowth: 0.02,
      taxRate: 0.22,
      incrementalSalesToCapital: 2.05,
      terminalRoic: 0.116,
    },
    notes: "ILLUSTRATIVE FICTIONAL EXAMPLE. Not a user holding, live quote, or consensus extract.",
  };
}

export function createDemoWorkbookSet() {
  const first = wrapCompany("co1", createIllustrativeWorkbook(), {
    display: { grossMargin: 0.341, netIncome: 38.4 },
    fieldMeta: markDraftSources(createIllustrativeWorkbook(), "illustrative"),
    fieldReceipts: {},
  });
  const secondDraft = fictionalSecondCompany();
  const second = wrapCompany("co2", secondDraft, {
    display: { grossMargin: null, netIncome: null },
    fieldMeta: markDraftSources(secondDraft, "illustrative"),
    fieldReceipts: {},
  });
  first.fieldMeta["display.grossMargin"] = "illustrative";
  first.fieldMeta["display.netIncome"] = "illustrative";
  second.fieldMeta["display.grossMargin"] = "unknown";
  second.fieldMeta["display.netIncome"] = "unknown";
  return {
    schemaVersion: 1,
    kind: VALUATION_WORKBOOK_SET_KIND,
    illustrative: true,
    fictional: true,
    selectedId: first.id,
    companies: [first, second],
  };
}

export function defaultUiState() {
  return {
    importPreview: null,
    importError: null,
    projectionCase: "insideView",
    solver: { growthMin: SOLVER_GROWTH_MIN, growthMax: SOLVER_GROWTH_MAX },
    prefillTicker: "",
    prefillAsOf: "",
    prefillPayload: null,
    prefillError: null,
    prefillSelected: {},
  };
}

function getPath(root, path) {
  return path.split(".").reduce((acc, key) => (acc == null ? acc : acc[key]), root);
}

function setPath(root, path, value) {
  const keys = path.split(".");
  let cursor = root;
  for (let i = 0; i < keys.length - 1; i += 1) {
    const key = keys[i];
    if (!isPlainObject(cursor[key])) cursor[key] = {};
    cursor = cursor[key];
  }
  cursor[keys[keys.length - 1]] = value;
}

export function parseManualInput(raw, unit) {
  if (raw == null) return { status: "unknown", value: null, error: null };
  const text = String(raw).trim();
  if (!text) return { status: "unknown", value: null, error: null };
  if (URL_LIKE.test(text)) {
    return { status: "invalid", value: null, error: "URL-like text is not accepted." };
  }
  if (unit === "text") {
    if (text.length > 2000) return { status: "invalid", value: null, error: "Text is too long." };
    return { status: "manual", value: text, error: null };
  }
  if (unit === "date") {
    if (!ISO_DATE.test(text)) return { status: "invalid", value: null, error: "Use YYYY-MM-DD." };
    return { status: "manual", value: text, error: null };
  }
  if (!/^[+-]?(?:\d+(?:\.\d*)?|\.\d+)$/.test(text)) {
    return { status: "invalid", value: null, error: "Enter a finite number." };
  }
  const number = Number(text);
  if (!Number.isFinite(number)) return { status: "invalid", value: null, error: "Enter a finite number." };
  if (unit === "integer") {
    if (!Number.isInteger(number)) return { status: "invalid", value: null, error: "Enter a whole number of years." };
    if (number < 1 || number > 30) return { status: "invalid", value: null, error: "Growth years must be 1 to 30." };
    return { status: "manual", value: number, error: null };
  }
  if (unit === "percent") {
    if (Math.abs(number) > 200) return { status: "invalid", value: null, error: "Percent magnitude is too large." };
    return { status: "manual", value: number / 100, error: null };
  }
  if (Math.abs(number) > 1e12) return { status: "invalid", value: null, error: "Number is outside the workbook cap." };
  return { status: "manual", value: number, error: null };
}

function unitForPath(path) {
  if (path === "asOf") return "date";
  if (TEXT_PATHS.has(path)) return "text";
  if (INTEGER_PATHS.has(path)) return "integer";
  if (RATE_PATHS.has(path)) return "percent";
  return "number";
}

function selectedCompany(state) {
  const companies = Array.isArray(state?.companies) ? state.companies : [];
  return companies.find((row) => row.id === state.selectedId) || companies[0] || null;
}

function sourceLabelFor(company, path) {
  const meta = company?.fieldMeta?.[path];
  if (meta === "illustrative") return "Illustrative";
  if (meta === "local_measured") return "Local measured";
  if (meta === "manual") return "Manual";
  const value = path.startsWith("display.")
    ? getPath(company, path)
    : getPath(company?.draft, path);
  if (value == null || value === "") return "Unknown";
  return "Manual";
}

function sourceAttr(label) {
  if (label === "Unknown") return "unknown";
  if (label === "Illustrative") return "illustrative";
  if (label === "Local measured") return "local_measured";
  return "manual";
}

function hasOwn(obj, key) {
  return Boolean(obj) && Object.prototype.hasOwnProperty.call(obj, key);
}

function caseMarginCaption(caseObj, caseLabel) {
  if (!caseObj) return `${caseLabel}: ${UNKNOWN}`;
  if (hasOwn(caseObj, "endMargin") && finiteOrNull(caseObj.endMargin) != null) {
    return `${caseLabel}: explicit end-period margin ${formatPercentRatio(caseObj.endMargin)}; mature margin ${formatPercentRatio(caseObj.terminalMargin)}.`;
  }
  return `${caseLabel}: end-period margin was left blank, so the same-margin convention sets it equal to mature margin ${formatPercentRatio(caseObj.terminalMargin)}.`;
}

function formatUnknown(value, formatter) {
  if (value == null || value === "") return UNKNOWN;
  return formatter(value);
}

function formatNumber(value, digits = 2) {
  const number = finiteOrNull(value);
  if (number == null) return UNKNOWN;
  return number.toLocaleString("en-US", { maximumFractionDigits: digits, minimumFractionDigits: digits });
}

function formatPercentRatio(value, digits = 1) {
  const number = finiteOrNull(value);
  if (number == null) return UNKNOWN;
  return `${(number * 100).toFixed(digits)}%`;
}

function formatMultiple(entry) {
  if (!entry || entry.available !== true || finiteOrNull(entry.value) == null) return UNKNOWN;
  return `${entry.value.toFixed(1)}×`;
}

function displayInputValue(company, path, unit) {
  const value = path.startsWith("display.") ? getPath(company, path) : getPath(company.draft, path);
  if (value == null || value === "") return "";
  if (unit === "percent" && typeof value === "number") return String(Number((value * 100).toFixed(4)));
  return String(value);
}

function mathReady(draft) {
  return validateWorkbook(draft);
}

function solverOptions(uiState, caseKey) {
  const solver = uiState?.solver || {};
  return {
    caseKey,
    growthMin: finiteOrNull(solver.growthMin) ?? SOLVER_GROWTH_MIN,
    growthMax: finiteOrNull(solver.growthMax) ?? SOLVER_GROWTH_MAX,
  };
}

function impliedGrowth(draft, uiState, caseKey) {
  const checked = mathReady(draft);
  if (!checked.ok) return { solved: false, impliedRevenueCagr: null, reason: "incomplete" };
  return solveImpliedRevenueGrowth(checked.workbook, solverOptions(uiState, caseKey));
}

function companyView(company, uiState) {
  const draft = company?.draft || emptyDraft();
  const checked = mathReady(draft);
  const valuation = checked.ok ? computeValuation(checked.workbook) : { ok: false, result: null, errors: checked.errors };
  const marketImplied = impliedGrowth(draft, uiState, "marketCase");
  const insideImplied = impliedGrowth(draft, uiState, "insideView");
  const display = company?.display || emptyDisplay();
  const market = valuation.result?.market || null;
  const equity = finiteOrNull(market?.equityValue);
  const netIncome = finiteOrNull(display.netIncome);
  let pe = { available: false, value: null };
  if (equity != null && netIncome != null && netIncome > 0) {
    pe = { available: true, value: equity / (netIncome * scaleMoney(draft)) };
  }
  return {
    checked,
    valuation,
    marketImplied,
    insideImplied,
    pe,
    grossMargin: finiteOrNull(display.grossMargin),
  };
}

function scaleMoney(draft) {
  const scales = { ones: 1, thousands: 1e3, millions: 1e6, billions: 1e9 };
  return scales[draft?.units?.moneyScale] || 1e6;
}

function resolvedEndMargin(caseObj) {
  if (hasOwn(caseObj, "endMargin") && finiteOrNull(caseObj.endMargin) != null) return caseObj.endMargin;
  return finiteOrNull(caseObj?.terminalMargin);
}

function sensitivityFor(company, uiState, caseKey) {
  const draft = company?.draft;
  const checked = mathReady(draft);
  if (!checked.ok) return { ok: false, matrix: null, reason: "incomplete" };
  const baseWacc = checked.workbook[caseKey].wacc;
  const baseEnd = resolvedEndMargin(checked.workbook[caseKey]);
  if (baseEnd == null) return { ok: false, matrix: null, reason: "incomplete" };
  const waccValues = [baseWacc - 0.02, baseWacc, baseWacc + 0.02].map((n) => Number(n.toFixed(4)));
  const endMarginValues = [baseEnd - 0.04, baseEnd, baseEnd + 0.04].map((n) => Number(n.toFixed(4)));
  if (waccValues.some((wacc) => !(wacc > checked.workbook[caseKey].terminalGrowth))) {
    return { ok: false, matrix: null, reason: "wacc_grid_invalid" };
  }
  return endMarginSensitivityMatrix(checked.workbook, {
    ...solverOptions(uiState, caseKey),
    waccValues,
    endMarginValues,
  });
}

function chartScale(values) {
  const nums = values.filter((n) => finiteOrNull(n) != null);
  if (!nums.length) return { min: -0.2, max: 0.8 };
  let min = Math.min(-0.05, ...nums);
  let max = Math.max(0.2, ...nums);
  if (max - min < 0.1) {
    min -= 0.05;
    max += 0.05;
  }
  return { min, max };
}

function xPos(value, scale) {
  const number = finiteOrNull(value);
  if (number == null) return null;
  const span = scale.max - scale.min || 1;
  return Math.max(0, Math.min(100, ((number - scale.min) / span) * 100));
}

function hurdleChartHtml(state, uiState) {
  const companies = Array.isArray(state.companies) ? state.companies : [];
  const points = companies.map((company) => {
    const view = companyView(company, uiState);
    return {
      id: company.id,
      name: company.draft?.identity?.name || UNKNOWN,
      implied: view.marketImplied.solved ? view.marketImplied.impliedRevenueCagr : null,
      market: finiteOrNull(company.draft?.marketCase?.revenueCagr),
      inside: finiteOrNull(company.draft?.insideView?.revenueCagr),
    };
  });
  const scale = chartScale(points.flatMap((row) => [row.implied, row.market, row.inside]));
  const seriesMeta = [
    ["implied", "Price-implied", "vw-mark-implied"],
    ["market", "Market input", "vw-mark-market"],
    ["inside", "Inside view", "vw-mark-inside"],
  ];
  const rows = points
    .map((row) => {
      const marks = seriesMeta
        .map(([series, seriesLabel, cls]) => {
          const value = row[series];
          const x = xPos(value, scale);
          if (x == null) return "";
          const text = `${seriesLabel} ${formatPercentRatio(value)}`;
          return `<span class="vw-mark ${cls}" data-series="${series}" style="left:calc(0.55rem + (100% - 1.1rem) * ${x.toFixed(2)} / 100)" title="${escapeHtml(text)}">
            <span class="vw-mark-dot" aria-hidden="true"></span>
          </span>`;
        })
        .join("");
      const label = `${row.name}: price-implied ${formatPercentRatio(row.implied)}, market input ${formatPercentRatio(row.market)}, inside view ${formatPercentRatio(row.inside)}`;
      const captions = seriesMeta
        .map(([series, seriesLabel]) => `<span data-series="${series}">${escapeHtml(seriesLabel)} ${escapeHtml(formatPercentRatio(row[series]))}</span>`)
        .join("");
      return `<div class="vw-chart-row">
        <button type="button" data-vw-select="${escapeHtml(row.id)}" aria-pressed="${row.id === state.selectedId ? "true" : "false"}">${escapeHtml(row.name)}</button>
        <div class="vw-hurdle">
          <div class="vw-hurdle-track" role="img" tabindex="0" aria-label="${escapeHtml(label)}">
            <span class="vw-hurdle-axis" aria-hidden="true"></span>
            ${marks}
          </div>
          <p class="vw-hurdle-scale" aria-hidden="true"><span>${escapeHtml(formatPercentRatio(scale.min))}</span><span>${escapeHtml(formatPercentRatio(scale.max))}</span></p>
          <p class="vw-hurdle-labels">${captions}</p>
        </div>
      </div>`;
    })
    .join("");
  return `<section class="vw-panel" aria-labelledby="vwHurdleHeading">
    <h3 id="vwHurdleHeading">Price-implied growth versus the two manual cases</h3>
    <p class="vw-legend">
      <span data-series="implied">Price-implied</span>
      <span data-series="market">Market input</span>
      <span data-series="inside">Inside view</span>
    </p>
    <div class="vw-chart">${rows || `<p class="vw-muted">${UNKNOWN}</p>`}</div>
    <p class="vw-note">Each hurdle holds that company’s other market-input assumptions fixed. Missing inputs stay Unknown. These are not interchangeable forecasts.</p>
  </section>`;
}

function comparisonTableHtml(state, uiState) {
  const companies = Array.isArray(state.companies) ? state.companies : [];
  const body = companies
    .map((company) => {
      const view = companyView(company, uiState);
      const multiples = view.valuation.result?.market?.multiples;
      const name = company.draft?.identity?.name || UNKNOWN;
      return `<tr aria-selected="${company.id === state.selectedId ? "true" : "false"}">
        <td><button type="button" data-vw-select="${escapeHtml(company.id)}">${escapeHtml(name)}</button></td>
        <td class="mono-nums">${escapeHtml(formatMultiple(multiples?.evToRevenue))}</td>
        <td class="mono-nums">${escapeHtml(formatMultiple(multiples?.evToEbit))}</td>
        <td class="mono-nums">${escapeHtml(formatMultiple(view.pe))}</td>
        <td class="mono-nums">${escapeHtml(formatPercentRatio(view.grossMargin))}</td>
        <td class="mono-nums">${escapeHtml(formatPercentRatio(view.marketImplied.solved ? view.marketImplied.impliedRevenueCagr : null))}</td>
        <td class="mono-nums">${escapeHtml(formatPercentRatio(company.draft?.marketCase?.revenueCagr))}</td>
        <td class="mono-nums">${escapeHtml(formatPercentRatio(company.draft?.insideView?.revenueCagr))}</td>
      </tr>`;
    })
    .join("");
  return `<section class="vw-panel">
    <h3>Comparative multiples and growth hurdles</h3>
    <div class="vw-table-wrap" tabindex="0" role="region" aria-label="Comparative valuation table">
      <table class="vw-table" aria-label="Comparative valuation table">
        <thead>
          <tr>
            <th scope="col">Company</th>
            <th scope="col">EV / revenue</th>
            <th scope="col">EV / EBIT</th>
            <th scope="col">P / E</th>
            <th scope="col">Gross margin</th>
            <th scope="col">Price-implied CAGR</th>
            <th scope="col">Market input CAGR</th>
            <th scope="col">Inside CAGR</th>
          </tr>
        </thead>
        <tbody>${body}</tbody>
      </table>
    </div>
    <p class="vw-scroll-hint">Scroll sideways to read every column. P/E and gross margin stay Unknown unless those optional figures are entered.</p>
  </section>`;
}

function fieldHtml(company, path, label, unit) {
  const value = displayInputValue(company, path, unit);
  const source = sourceLabelFor(company, path);
  const invalid = company.fieldMeta?.[`${path}__error`];
  const inputId = `vw-${company.id}-${path.replace(/\./g, "-")}`;
  const described = invalid ? `${inputId}-error` : `${inputId}-source`;
  return `<label class="vw-field" for="${escapeHtml(inputId)}">
    <span>${escapeHtml(label)}</span>
    <input id="${escapeHtml(inputId)}" data-vw-field="${escapeHtml(path)}" data-vw-company="${escapeHtml(company.id)}"
      inputmode="${unit === "text" || unit === "date" ? "text" : "decimal"}"
      value="${escapeHtml(value)}" aria-invalid="${invalid ? "true" : "false"}" aria-describedby="${escapeHtml(described)}" />
    <span id="${escapeHtml(inputId)}-source" class="vw-flag" data-source="${escapeHtml(sourceAttr(source))}">${escapeHtml(source)}</span>
    ${invalid ? `<span id="${escapeHtml(inputId)}-error" class="vw-error">${escapeHtml(invalid)}</span>` : ""}
  </label>`;
}

function assumptionsHtml(company) {
  const rows = CASE_FIELDS.map((field) => {
    const marketPath = `marketCase.${field.path}`;
    const insidePath = `insideView.${field.path}`;
    return `<div class="vw-assumption-row">
      <div class="vw-assumption-label">${escapeHtml(field.label)}</div>
      ${fieldHtml(company, marketPath, `Market input ${field.label}`, field.unit)}
      ${fieldHtml(company, insidePath, `Inside view ${field.label}`, field.unit)}
    </div>`;
  }).join("");
  return `<section class="vw-panel">
    <h3>Two manual assumption columns</h3>
    <div class="vw-assumption-row vw-muted"><div>Assumption</div><div>Market input</div><div>Inside view</div></div>
    <div class="vw-assumptions">${rows}</div>
    <p class="vw-note">Market input is a user-entered case. It is not a live consensus feed. Blank cells stay Unknown; the workbook does not invent missing assumptions.</p>
    <p class="vw-note">${escapeHtml(caseMarginCaption(company.draft?.marketCase, "Market input"))}</p>
    <p class="vw-note">${escapeHtml(caseMarginCaption(company.draft?.insideView, "Inside view"))}</p>
  </section>`;
}

function projectionHtml(company, uiState) {
  const view = companyView(company, uiState);
  const caseKey = CASE_KEYS.includes(uiState?.projectionCase) ? uiState.projectionCase : "insideView";
  const years = view.valuation.result?.cases?.[caseKey]?.years || [];
  const rows = years
    .map(
      (row) => `<tr>
        <td>${escapeHtml(String(row.year))}</td>
        <td class="mono-nums">${escapeHtml(formatNumber(row.revenue / scaleMoney(company.draft), 1))}</td>
        <td class="mono-nums">${escapeHtml(formatNumber(row.nopat / scaleMoney(company.draft), 1))}</td>
        <td class="mono-nums">${escapeHtml(formatNumber(row.reinvestment / scaleMoney(company.draft), 1))}</td>
        <td class="mono-nums">${escapeHtml(formatNumber(row.fcff / scaleMoney(company.draft), 1))}</td>
      </tr>`,
    )
    .join("");
  return `<section class="vw-panel">
    <h3>Projection rows</h3>
    <div class="vw-actions">
      <button type="button" data-vw-projection="marketCase" aria-pressed="${caseKey === "marketCase" ? "true" : "false"}">Market-input cash flows</button>
      <button type="button" data-vw-projection="insideView" aria-pressed="${caseKey === "insideView" ? "true" : "false"}">Inside-view cash flows</button>
    </div>
    <div class="vw-table-wrap" tabindex="0" role="region" aria-label="Annual projection rows">
      <table class="vw-table" aria-label="Annual projection rows">
        <thead><tr><th scope="col">Year</th><th scope="col">Revenue</th><th scope="col">NOPAT</th><th scope="col">Reinvestment</th><th scope="col">FCFF</th></tr></thead>
        <tbody>${rows || `<tr><td colspan="5">${UNKNOWN}</td></tr>`}</tbody>
      </table>
    </div>
  </section>`;
}

function sensitivityHtml(company, uiState) {
  const caseKey = CASE_KEYS.includes(uiState?.projectionCase) ? uiState.projectionCase : "marketCase";
  const grid = sensitivityFor(company, uiState, caseKey === "insideView" ? "insideView" : "marketCase");
  if (!grid.ok || !grid.matrix) {
    return `<section class="vw-panel vw-sensitivity">
      <h3>Growth required at other margins and discount rates</h3>
      <p>${UNKNOWN}</p>
      <p class="vw-note">The sensitivity grid stays Unknown until the selected case has a complete manual input set.</p>
    </section>`;
  }
  const header = (grid.matrix.endMarginValues || [])
    .map((margin) => `<th scope="col">${escapeHtml(formatPercentRatio(margin))}</th>`)
    .join("");
  const body = grid.matrix.rows
    .map((row) => {
      const cells = row.cells
        .map((cell) => `<td class="mono-nums vw-heat">${escapeHtml(cell.solved ? formatPercentRatio(cell.impliedRevenueCagr) : UNKNOWN)}</td>`)
        .join("");
      return `<tr><th scope="row">${escapeHtml(formatPercentRatio(row.wacc))}</th>${cells}</tr>`;
    })
    .join("");
  return `<section class="vw-panel vw-sensitivity">
    <h3>Growth required at other margins and discount rates</h3>
    <div class="vw-table-wrap" tabindex="0" role="region" aria-label="Growth hurdle sensitivity grid">
      <table class="vw-table" aria-label="Growth hurdle sensitivity grid">
        <thead><tr><th scope="col">WACC / margin</th>${header}</tr></thead>
        <tbody>${body}</tbody>
      </table>
    </div>
    <p class="vw-note">Rows vary WACC. Columns vary end-period operating margin. Mature terminal margin stays fixed at ${escapeHtml(formatPercentRatio(grid.matrix.terminalMarginHeldFixed))}. Unsolved cells stay Unknown.</p>
  </section>`;
}

function selectedDetailHtml(state, uiState) {
  const company = selectedCompany(state);
  if (!company) {
    return `<section class="vw-panel"><p>${UNKNOWN}</p></section>`;
  }
  const view = companyView(company, uiState);
  const result = view.valuation.result;
  const implied = view.marketImplied.solved ? view.marketImplied.impliedRevenueCagr : null;
  const insideDep = result?.cases?.insideView?.terminalDependence;
  const marketEv = result?.market?.enterpriseValue;
  const marketModelEv = result?.cases?.marketCase?.enterpriseValue;
  const insideModelEv = result?.cases?.insideView?.enterpriseValue;
  const money = scaleMoney(company.draft);
  const bridge = result?.cases?.insideView?.equityBridge;
  const name = company.draft?.identity?.name || UNKNOWN;
  return `<section class="vw-panel" aria-labelledby="vwSelectedHeading">
    <h3 id="vwSelectedHeading">${escapeHtml(name)}</h3>
    <p class="vw-meta">
      <span class="vw-flag" data-source="${company.draft?.illustrative ? "illustrative" : "manual"}">${company.draft?.fictional ? "Fictional" : "Manual workbook"}</span>
      <span>As of ${escapeHtml(company.draft?.asOf || UNKNOWN)}</span>
      <span>Source ${escapeHtml(company.draft?.source?.sourceLabel || UNKNOWN)}</span>
    </p>
    <div class="vw-identity-grid">
      ${fieldHtml(company, "identity.name", "Company name", "text")}
      ${fieldHtml(company, "identity.ticker", "Ticker label", "text")}
      ${fieldHtml(company, "asOf", "Source date", "date")}
      ${fieldHtml(company, "source.sourceLabel", "Source label", "text")}
    </div>
    <dl class="vw-kpis">
      <div class="vw-kpi"><dt>Entered-price EV</dt><dd class="mono-nums">${escapeHtml(formatUnknown(marketEv, (n) => formatNumber(n / money, 1)))}</dd></div>
      <div class="vw-kpi"><dt>Market-input model EV</dt><dd class="mono-nums">${escapeHtml(formatUnknown(marketModelEv, (n) => formatNumber(n / money, 1)))}</dd></div>
      <div class="vw-kpi"><dt>Inside-view model EV</dt><dd class="mono-nums">${escapeHtml(formatUnknown(insideModelEv, (n) => formatNumber(n / money, 1)))}</dd></div>
    </dl>
    <p><strong>${escapeHtml(implied == null ? UNKNOWN : `${formatPercentRatio(implied)} price-implied revenue CAGR`)}</strong></p>
    <p class="vw-note">Holding the other market-input assumptions fixed, this is one growth rate that reconciles the entered price. It is not a unique market forecast.</p>
    <p>Scenario difference, inside minus market-input implied price:
      <span class="mono-nums">${escapeHtml(formatUnknown(result?.comparison?.insideMinusMarketImpliedPrice, (n) => formatNumber(n, 2)))}</span>
    </p>
    <p class="vw-note">${escapeHtml(caseMarginCaption(company.draft?.marketCase, "Market-input margins"))}</p>
    <p class="vw-note">${escapeHtml(caseMarginCaption(company.draft?.insideView, "Inside-view margins"))}</p>
    <p>Inside-view terminal-value dependence:
      <span class="mono-nums">${escapeHtml(insideDep?.available ? formatPercentRatio(insideDep.value) : UNKNOWN)}</span>
    </p>
    <details>
      <summary>Equity bridge and operating inputs</summary>
      <div class="vw-bridge-grid">
        ${ACTUAL_FIELDS.map((field) => fieldHtml(company, field.path, field.label, field.unit)).join("")}
      </div>
      <p class="vw-note">EV = entered price × diluted shares + debt − cash + other claims. Units follow the workbook money and share scales.</p>
      <p>Inside-view equity value:
        <span class="mono-nums">${escapeHtml(formatUnknown(bridge?.equityValue, (n) => formatNumber(n / money, 1)))}</span>
      </p>
    </details>
    ${receiptsHtml(company)}
  </section>`;
}

const PREFILL_TICKER_RE = /^[A-Z][A-Z0-9.-]{0,9}$/;

function finiteCandidate(item) {
  if (typeof item === "number" && Number.isFinite(item)) return item;
  if (typeof item === "string" && /^[+-]?(?:\d+(?:\.\d*)?|\.\d+)$/.test(item.trim())) {
    const number = Number(item);
    if (Number.isFinite(number)) return number;
  }
  return null;
}

function parseCandidateNumber(field, kind) {
  if (!isPlainObject(field) || field.status !== "measured") return null;
  const preferred =
    kind === "money"
      ? [field.usd_millions, field.value]
      : kind === "shares"
        ? [field.share_millions, field.value]
        : kind === "price"
          ? [field.value, field.raw]
          : [field.value, field.raw];
  for (const item of preferred) {
    const number = finiteCandidate(item);
    if (number != null) return number;
  }
  return null;
}

function provenanceBits(field) {
  const prov = isPlainObject(field?.provenance) ? field.provenance : {};
  const tag =
    (typeof prov.tag === "string" && prov.tag) ||
    (typeof prov.formula === "string" && prov.formula) ||
    (typeof prov.field === "string" && prov.field) ||
    "";
  return {
    tag,
    period: [prov.start, prov.end].filter(Boolean).join(" → ") || (typeof field?.price_date === "string" ? field.price_date : ""),
    filed: typeof prov.filed === "string" ? prov.filed : "",
    accn: typeof prov.accn === "string" ? prov.accn : "",
    form: typeof prov.form === "string" ? prov.form : "",
    basis: field?.share_basis || field?.price_basis || field?.raw_unit || "",
  };
}

export function normalizePrefillPayload(payload) {
  if (payload == null) return { ok: false, error: "No prefill payload.", preview: null };
  if (!isPlainObject(payload)) return { ok: false, error: "Prefill payload must be an object.", preview: null };
  if (payload.schema_id && payload.schema_id !== PREFILL_SCHEMA_ID) {
    return { ok: false, error: "Prefill schema_id is not valuation_workbook_sources_v1.", preview: null };
  }
  const candidates = isPlainObject(payload.candidates) ? payload.candidates : {};
  const rows = [
    { id: "baseRevenue", label: "Base revenue", target: "actuals.baseRevenue", field: candidates.baseRevenue, applyable: true, kind: "money" },
    { id: "operatingMargin", label: "Starting operating margin", target: "actuals.operatingMargin", field: candidates.operatingMargin, applyable: true, kind: "margin" },
    { id: "cash", label: "Cash", target: "actuals.cash", field: candidates.cash, applyable: true, kind: "money" },
    { id: "debt", label: "Debt", target: "actuals.debt", field: candidates.debt, applyable: true, kind: "money" },
    { id: "pricePerShare", label: "Entered price per share", target: "actuals.pricePerShare", field: candidates.pricePerShare, applyable: true, kind: "price" },
    { id: "grossMargin", label: "Gross margin", target: "display.grossMargin", field: candidates.grossMargin, applyable: true, kind: "margin" },
    {
      id: "coverShares",
      label: "Cover-page shares",
      target: null,
      field: candidates.coverShares,
      applyable: false,
      kind: "shares",
      unsafeReason: "Cover-page shares are a current share count, not the workbook diluted-share input. Enter diluted shares manually.",
    },
    {
      id: "dilutedSharesWeightedAverage",
      label: "Diluted weighted-average shares",
      target: null,
      field: candidates.dilutedSharesWeightedAverage,
      applyable: false,
      kind: "shares",
      unsafeReason: "Historical diluted weighted-average shares are not a current share count. Enter diluted shares manually.",
    },
    {
      id: "otherClaims",
      label: "Other claims",
      target: "actuals.otherClaims",
      field: candidates.otherClaims,
      applyable: false,
      kind: "money",
      unsafeReason: "Other claims stay unmeasured. Missing claims are not assumed to be zero.",
    },
  ].map((row) => {
    const field = isPlainObject(row.field) ? row.field : null;
    const status = field?.status || "unmeasured";
    const value = parseCandidateNumber(field, row.kind);
    const bits = provenanceBits(field);
    const measured = status === "measured" && value != null;
    const unsafeStatus = status === "conflict" || status === "invalid_unit";
    return {
      ...row,
      status,
      value: measured ? value : null,
      missing: !measured,
      partial: status !== "measured" || unsafeStatus,
      applyable: row.applyable && measured && !unsafeStatus && field?.stale !== true && field?.applicable !== false,
      stale: field?.stale === true,
      unit: typeof field?.raw_unit === "string" ? field.raw_unit : row.kind === "margin" ? "decimal" : "",
      periodStart: typeof field?.provenance?.start === "string" ? field.provenance.start : "",
      periodEnd:
        typeof field?.provenance?.end === "string"
          ? field.provenance.end
          : typeof field?.price_date === "string"
            ? field.price_date
            : "",
      ...bits,
      warnings: Array.isArray(field?.warnings) ? field.warnings.filter((item) => typeof item === "string") : [],
      reason: typeof field?.reason === "string" ? field.reason : typeof field?.apply_block_reason === "string" ? field.apply_block_reason : "",
    };
  });
  const identity = isPlainObject(payload.identity) ? payload.identity : {};
  return {
    ok: true,
    error: null,
    preview: {
      schema_id: payload.schema_id || PREFILL_SCHEMA_ID,
      ticker: typeof payload.ticker === "string" ? payload.ticker : typeof identity.ticker === "string" ? identity.ticker : "",
      cik: typeof identity.cik === "string" || typeof identity.cik === "number" ? String(identity.cik) : "",
      as_of: typeof payload.as_of === "string" ? payload.as_of : "",
      status: typeof payload.status === "string" ? payload.status : "unknown",
      reason: typeof payload.reason === "string" ? payload.reason : "",
      warnings: Array.isArray(payload.warnings) ? payload.warnings.filter((item) => typeof item === "string") : [],
      caveats: Array.isArray(payload.caveats) ? payload.caveats.filter((item) => typeof item === "string") : [],
      unmeasured: Array.isArray(payload.unmeasured) ? payload.unmeasured.filter((item) => typeof item === "string") : [],
      share_price_basis: isPlainObject(payload.share_price_basis) ? payload.share_price_basis : null,
      rows,
    },
  };
}

function currentTargetValue(company, path) {
  if (!path) return null;
  return path.startsWith("display.") ? getPath(company, path) : getPath(company?.draft, path);
}

function prefillPanelHtml(company, uiState) {
  const ticker = typeof uiState?.prefillTicker === "string" ? uiState.prefillTicker : "";
  const asOf = typeof uiState?.prefillAsOf === "string" ? uiState.prefillAsOf : "";
  const selected = isPlainObject(uiState?.prefillSelected) ? uiState.prefillSelected : {};
  const normalized = uiState?.prefillPayload ? normalizePrefillPayload(uiState.prefillPayload) : null;
  const preview = normalized?.ok ? normalized.preview : null;
  const error = uiState?.prefillError || (normalized && !normalized.ok ? normalized.error : "");
  const rows = (preview?.rows || [])
    .map((row) => {
      const existing = currentTargetValue(company, row.target);
      const occupied = existing != null && existing !== "";
      const canApply = row.applyable && !row.missing && !occupied;
      const checked = canApply && selected[row.id] === true;
      return `<tr>
        <td>
          <label>
            <input type="checkbox" data-vw-prefill-field="${escapeHtml(row.id)}" ${canApply ? "" : "disabled"} ${checked ? "checked" : ""} />
            ${escapeHtml(row.label)}
          </label>
        </td>
        <td class="mono-nums">${escapeHtml(row.missing ? UNKNOWN : row.kind === "margin" ? formatPercentRatio(row.value) : String(row.value))}</td>
        <td>${escapeHtml(row.partial ? `${row.status || UNKNOWN} / partial` : row.status || UNKNOWN)}</td>
        <td>${escapeHtml(row.tag || UNKNOWN)}</td>
        <td>${escapeHtml(row.period || UNKNOWN)}</td>
        <td>${escapeHtml(row.filed || UNKNOWN)}</td>
        <td>${escapeHtml(row.accn || UNKNOWN)}</td>
        <td>${escapeHtml(row.basis || UNKNOWN)}</td>
        <td>${escapeHtml(occupied ? "Existing value kept" : row.unsafeReason || (row.missing ? "Missing or partial" : "Review before apply"))}</td>
      </tr>`;
    })
    .join("");
  const basis = preview?.share_price_basis;
  const fictional = company?.draft?.fictional === true || company?.draft?.illustrative === true;
  return `<section class="vw-panel vw-prefill" aria-labelledby="vwPrefillHeading">
    <h3 id="vwPrefillHeading">Optional local measured prefill</h3>
    <p class="vw-note">Request local SEC/price candidates for an explicit ticker and as-of date. Candidates never replace assumptions or existing actuals. This is not consensus. Host binds source identity to the selected company.</p>
    ${fictional ? `<p class="vw-note">Measured facts cannot be applied to a fictional demo company. Start a blank workbook first.</p>` : ""}
    <form class="vw-prefill-form" data-vw-prefill-form>
      <label class="vw-field" for="vwPrefillTicker">
        <span>Ticker</span>
        <input id="vwPrefillTicker" name="ticker" data-vw-prefill-ticker value="${escapeHtml(ticker)}" autocomplete="off" />
      </label>
      <label class="vw-field" for="vwPrefillAsOf">
        <span>As-of date</span>
        <input id="vwPrefillAsOf" name="asOf" data-vw-prefill-asof value="${escapeHtml(asOf)}" placeholder="YYYY-MM-DD" />
      </label>
      <button type="submit">Request local candidates</button>
    </form>
    ${error ? `<p class="vw-error" role="alert">${escapeHtml(error)}</p>` : ""}
    ${preview ? `<p class="vw-meta"><span class="vw-flag">${escapeHtml(preview.status)}</span> ${escapeHtml(preview.ticker || UNKNOWN)} · ${escapeHtml(preview.as_of || UNKNOWN)}</p>` : `<p class="vw-muted">No local measured preview yet.</p>`}
    ${basis?.mismatch ? `<p class="vw-note">Share and price bases are not certified equivalent. ${escapeHtml(basis.reason || "Basis mismatch remains visible.")}</p>` : ""}
    ${(preview?.caveats || []).map((item) => `<p class="vw-note">${escapeHtml(item)}</p>`).join("")}
    ${preview ? `<div class="vw-table-wrap" tabindex="0" role="region" aria-label="Local measured prefill candidates">
      <table class="vw-table" aria-label="Local measured prefill candidates">
        <thead><tr><th scope="col">Candidate</th><th scope="col">Value</th><th scope="col">Status</th><th scope="col">Source tag</th><th scope="col">Period</th><th scope="col">Filed</th><th scope="col">Accession</th><th scope="col">Basis</th><th scope="col">Review</th></tr></thead>
        <tbody>${rows}</tbody>
      </table>
    </div>
    <div class="vw-actions">
      <button type="button" data-vw-prefill-apply ${fictional ? "disabled" : ""}>Apply selected reviewed fields</button>
      <button type="button" data-vw-prefill-cancel>Cancel prefill preview</button>
    </div>` : ""}
  </section>`;
}

function unsafeReceiptText(value) {
  return typeof value !== "string" || URL_LIKE.test(value) || ABS_PATH_LIKE.test(value);
}

function sanitizeReceiptText(value, maxLen = MAX_RECEIPT_TEXT) {
  if (typeof value !== "string") return "";
  if (unsafeReceiptText(value)) return "";
  return value.slice(0, maxLen);
}

function sanitizeReceiptDate(value) {
  return typeof value === "string" && ISO_DATE.test(value) ? value : "";
}

function buildFieldReceipt(path, row, preview, appliedValue, workbookUnit) {
  if (!RECEIPT_PATH_SET.has(path) || !row) return null;
  const warnings = (row.warnings || [])
    .filter((item) => typeof item === "string" && !unsafeReceiptText(item))
    .slice(0, MAX_RECEIPT_WARNINGS)
    .map((item) => item.slice(0, MAX_RECEIPT_TEXT));
  const cik = sanitizeReceiptText(preview?.cik || "", 10);
  return {
    path,
    ticker: sanitizeReceiptText(String(preview?.ticker || "").toUpperCase(), 10),
    cik: CIK_RE.test(cik) ? cik : "",
    cutoff: sanitizeReceiptDate(preview?.as_of || ""),
    periodStart: sanitizeReceiptDate(row.periodStart || ""),
    periodEnd: sanitizeReceiptDate(row.periodEnd || ""),
    filed: sanitizeReceiptDate(row.filed || ""),
    accession: ACCN_RE.test(row.accn || "") ? row.accn : "",
    tag: sanitizeReceiptText(row.tag || "", 120),
    unit: sanitizeReceiptText(row.unit || row.basis || "", 40),
    workbookUnit,
    sourceLabel: "Local measured candidate",
    basis: sanitizeReceiptText(row.basis || "", 80),
    warnings,
    value: finiteOrNull(appliedValue),
  };
}

export function validateFieldReceipts(raw) {
  if (raw == null) return { ok: true, receipts: {}, error: null };
  if (!isPlainObject(raw)) return { ok: false, receipts: null, error: "fieldReceipts must be an object." };
  const receipts = {};
  for (const [path, receipt] of Object.entries(raw)) {
    if (!RECEIPT_PATH_SET.has(path)) {
      return { ok: false, receipts: null, error: `fieldReceipts path is not allowlisted: ${path}` };
    }
    if (!isPlainObject(receipt)) return { ok: false, receipts: null, error: "Each field receipt must be an object." };
    for (const key of Object.keys(receipt)) {
      if (!RECEIPT_KEY_SET.has(key)) {
        return { ok: false, receipts: null, error: `Unexpected field receipt key: ${key}` };
      }
    }
    if (receipt.path != null && receipt.path !== path) {
      return { ok: false, receipts: null, error: "Field receipt path does not match its key." };
    }
    for (const key of ["ticker", "cik", "tag", "unit", "workbookUnit", "sourceLabel", "basis"]) {
      if (receipt[key] != null && (typeof receipt[key] !== "string" || unsafeReceiptText(receipt[key]))) {
        return { ok: false, receipts: null, error: `Field receipt ${key} is unsafe.` };
      }
    }
    for (const key of ["cutoff", "periodStart", "periodEnd", "filed"]) {
      if (receipt[key] != null && receipt[key] !== "" && !ISO_DATE.test(String(receipt[key]))) {
        return { ok: false, receipts: null, error: `Field receipt ${key} must be YYYY-MM-DD.` };
      }
    }
    if (receipt.accession != null && receipt.accession !== "" && !ACCN_RE.test(String(receipt.accession))) {
      return { ok: false, receipts: null, error: "Field receipt accession is invalid." };
    }
    if (receipt.cik != null && receipt.cik !== "" && !CIK_RE.test(String(receipt.cik))) {
      return { ok: false, receipts: null, error: "Field receipt CIK is invalid." };
    }
    if (receipt.value != null && finiteOrNull(receipt.value) == null) {
      return { ok: false, receipts: null, error: "Field receipt value must be a finite number." };
    }
    if (receipt.warnings != null) {
      if (!Array.isArray(receipt.warnings) || receipt.warnings.length > MAX_RECEIPT_WARNINGS) {
        return { ok: false, receipts: null, error: "Field receipt warnings are invalid." };
      }
      if (receipt.warnings.some((item) => typeof item !== "string" || unsafeReceiptText(item))) {
        return { ok: false, receipts: null, error: "Field receipt warnings are unsafe." };
      }
    }
    receipts[path] = {
      path,
      ticker: sanitizeReceiptText(receipt.ticker || "", 10),
      cik: sanitizeReceiptText(String(receipt.cik || ""), 10),
      cutoff: sanitizeReceiptDate(receipt.cutoff || ""),
      periodStart: sanitizeReceiptDate(receipt.periodStart || ""),
      periodEnd: sanitizeReceiptDate(receipt.periodEnd || ""),
      filed: sanitizeReceiptDate(receipt.filed || ""),
      accession: typeof receipt.accession === "string" && ACCN_RE.test(receipt.accession) ? receipt.accession : "",
      tag: sanitizeReceiptText(receipt.tag || "", 120),
      unit: sanitizeReceiptText(receipt.unit || "", 40),
      workbookUnit: sanitizeReceiptText(receipt.workbookUnit || "", 40),
      sourceLabel: sanitizeReceiptText(receipt.sourceLabel || "Local measured candidate", 80),
      basis: sanitizeReceiptText(receipt.basis || "", 80),
      warnings: Array.isArray(receipt.warnings) ? receipt.warnings.map((item) => item.slice(0, MAX_RECEIPT_TEXT)) : [],
      value: finiteOrNull(receipt.value),
    };
  }
  return { ok: true, receipts, error: null };
}

function applyReceiptMeta(company, receipts) {
  company.fieldReceipts = receipts || {};
  company.fieldMeta = company.fieldMeta || {};
  for (const path of Object.keys(company.fieldReceipts)) {
    company.fieldMeta[path] = "local_measured";
  }
}

function receiptsHtml(company) {
  const receipts = isPlainObject(company?.fieldReceipts) ? company.fieldReceipts : {};
  const paths = RECEIPT_PATHS.filter((path) => isPlainObject(receipts[path]));
  if (!paths.length) return "";
  const rows = paths
    .map((path) => {
      const receipt = receipts[path];
      const period = [receipt.periodStart, receipt.periodEnd].filter(Boolean).join(" → ") || UNKNOWN;
      return `<tr>
        <td>${escapeHtml(path)}</td>
        <td class="mono-nums">${escapeHtml(receipt.value == null ? UNKNOWN : String(receipt.value))}</td>
        <td>${escapeHtml(receipt.workbookUnit || "Legacy: scale not recorded")}</td>
        <td>${escapeHtml(receipt.unit || UNKNOWN)}</td>
        <td>${escapeHtml(receipt.ticker || UNKNOWN)}</td>
        <td>${escapeHtml(receipt.cik || UNKNOWN)}</td>
        <td>${escapeHtml(receipt.cutoff || UNKNOWN)}</td>
        <td>${escapeHtml(period)}</td>
        <td>${escapeHtml(receipt.filed || UNKNOWN)}</td>
        <td>${escapeHtml(receipt.accession || UNKNOWN)}</td>
        <td>${escapeHtml(receipt.tag || UNKNOWN)}</td>
        <td>${escapeHtml(receipt.basis || UNKNOWN)}</td>
        <td>${escapeHtml(receipt.sourceLabel || UNKNOWN)}</td>
        <td>${escapeHtml((receipt.warnings || []).join("; ") || UNKNOWN)}</td>
      </tr>`;
    })
    .join("");
  return `<details class="vw-receipts">
    <summary>Measured field receipts</summary>
    <p class="vw-note">These receipts keep the reviewed source tag, accession, filed date, period, and cutoff after the preview is cleared. Manual edits clear the matching receipt.</p>
    <div class="vw-table-wrap" tabindex="0" role="region" aria-label="Measured field receipts">
      <table class="vw-table" aria-label="Measured field receipts">
        <thead><tr><th scope="col">Field</th><th scope="col">Workbook value</th><th scope="col">Workbook unit</th><th scope="col">Raw source unit</th><th scope="col">Ticker</th><th scope="col">CIK</th><th scope="col">Cutoff</th><th scope="col">Period</th><th scope="col">Filed</th><th scope="col">Accession</th><th scope="col">Tag</th><th scope="col">Basis</th><th scope="col">Source</th><th scope="col">Warnings</th></tr></thead>
        <tbody>${rows}</tbody>
      </table>
    </div>
  </details>`;
}

function convertPrefillToWorkbook(row, draft) {
  const value = finiteOrNull(row.value);
  if (value == null) return null;
  if (["actuals.baseRevenue", "actuals.cash", "actuals.debt"].includes(row.target)) {
    const scales = { ones: 1, thousands: 1000, millions: 1000000, billions: 1000000000 };
    const moneyScale = draft?.units?.moneyScale;
    if (!hasOwn(scales, moneyScale)) return null;
    const converted = value * 1e6 / scales[moneyScale];
    return Number.isFinite(converted) ? { value: converted, unit: "USD " + moneyScale } : null;
  }
  if (row.target === "actuals.pricePerShare") return {value, unit: "USD per share"};
  if (row.target === "actuals.operatingMargin" || row.target === "display.grossMargin") return {value, unit: "decimal"};
  return null;
}

export function applyPrefillSelection(state, payload, fieldIds) {
  const current = isPlainObject(state) ? clone(state) : createBlankWorkbookSet();
  const company = selectedCompany(current);
  const normalized = normalizePrefillPayload(payload);
  if (!company || !normalized.ok) return current;
  if (company.draft?.fictional === true || company.draft?.illustrative === true) return current;
  const wanted = new Set(Array.isArray(fieldIds) ? fieldIds : []);
  company.fieldReceipts = isPlainObject(company.fieldReceipts) ? company.fieldReceipts : {};
  for (const row of normalized.preview.rows) {
    if (!wanted.has(row.id) || !row.applyable || row.missing || !row.target) continue;
    const existing = currentTargetValue(company, row.target);
    if (existing != null && existing !== "") continue;
    const applied = convertPrefillToWorkbook(row, company.draft);
    if (!applied) continue;
    if (row.target.startsWith("display.")) setPath(company, row.target, applied.value);
    else setPath(company.draft, row.target, applied.value);
    company.fieldMeta = company.fieldMeta || {};
    company.fieldMeta[row.target] = "local_measured";
    const receipt = buildFieldReceipt(row.target, row, normalized.preview, applied.value, applied.unit);
    if (receipt) company.fieldReceipts[row.target] = receipt;
    company.draft.source.labeledAsConsensus = false;
  }
  current.illustrative = current.companies.every((item) => item.draft.illustrative === true);
  current.fictional = current.companies.every((item) => item.draft.fictional === true);
  return current;
}

function importPreviewHtml(uiState) {
  if (uiState?.importError) {
    return `<section class="vw-banner" data-import-state="error" role="alert">
      <strong>Import rejected.</strong>
      <p>${escapeHtml(uiState.importError)}</p>
    </section>`;
  }
  const preview = uiState?.importPreview;
  if (!preview) return "";
  const names = (preview.companies || []).map((row) => row.draft?.identity?.name || UNKNOWN).join(", ");
  return `<section class="vw-preview" data-import-state="preview">
    <h3>Import preview</h3>
    <p>${escapeHtml(String(preview.companies?.length || 0))} companies: ${escapeHtml(names || UNKNOWN)}</p>
    <p class="vw-note">Replace the current workbook only after confirmation. Nothing is uploaded or saved on a server.</p>
    <div class="vw-actions">
      <button type="button" data-vw-import-confirm>Replace workbook</button>
      <button type="button" data-vw-import-cancel>Keep current workbook</button>
    </div>
  </section>`;
}

export function valuationWorkbookHtml(state, uiState = defaultUiState()) {
  const workbook = isPlainObject(state) ? state : createBlankWorkbookSet();
  const ui = { ...defaultUiState(), ...(uiState || {}) };
  const companies = Array.isArray(workbook.companies) ? workbook.companies.slice(0, MAX_COMPANIES) : [];
  const selected = selectedCompany({ ...workbook, companies });
  const demo = workbook.illustrative === true || workbook.fictional === true;
  const list = companies
    .map(
      (company) => `<button type="button" data-vw-select="${escapeHtml(company.id)}" aria-pressed="${company.id === workbook.selectedId ? "true" : "false"}">${escapeHtml(company.draft?.identity?.name || "Untitled company")}</button>`,
    )
    .join("");
  return `<article class="valuation-workbook" data-workbook-kind="${demo ? "illustrative" : "custom"}" data-vw-selected="${escapeHtml(selected?.id || "")}">
    <header>
      <p class="vw-kicker">Manual underwriting</p>
      <h2>${escapeHtml(VALUATION_WORKBOOK_HEADING)}</h2>
      <p class="vw-lead">Compare the growth already in an entered price with a market-input case and an inside view. Figures are typed here, or applied only after review of local measured candidates. This module does not fetch.</p>
      <div class="vw-toolbar">
        <button type="button" data-vw-demo>Load fictional example</button>
        <button type="button" data-vw-blank>Start blank workbook</button>
        <button type="button" data-vw-add ${companies.length >= MAX_COMPANIES ? "disabled" : ""}>Add company</button>
        <button type="button" data-vw-remove ${companies.length <= 1 ? "disabled" : ""}>Remove selected</button>
        <button type="button" data-vw-export>Export JSON</button>
        <label class="vw-file-label">Import JSON
          <input type="file" accept="application/json,.json" data-vw-import aria-label="Import valuation workbook JSON" />
        </label>
      </div>
    </header>
    <section class="vw-banner" data-workbook-kind="${demo ? "illustrative" : "custom"}">
      <span class="vw-flag">${demo ? "ILLUSTRATIVE" : "CUSTOM"}</span>
      <p>${demo
        ? "Fictional businesses and invented figures. This example is not the user portfolio, a live quote, or licensed analyst consensus."
        : "Blank or custom workbook. Enter every figure manually. Unknown stays Unknown."}</p>
    </section>
    ${importPreviewHtml(ui)}
    <div class="vw-company-list" role="group" aria-label="Companies in this workbook">${list}</div>
    ${hurdleChartHtml({ ...workbook, companies }, ui)}
    ${comparisonTableHtml({ ...workbook, companies }, ui)}
    ${selected ? selectedDetailHtml({ ...workbook, companies }, ui) : ""}
    ${selected ? prefillPanelHtml(selected, ui) : ""}
    ${selected ? assumptionsHtml(selected) : ""}
    ${selected ? sensitivityHtml(selected, ui) : ""}
    ${selected ? projectionHtml(selected, ui) : ""}
    <section class="vw-panel">
      <h3>Model boundaries</h3>
      <p class="vw-note">Simplified revenue-driven FCFF: linear margin path from the starting margin to the end-period margin, then mature terminal margin for terminal-year NOPAT. Sales-to-capital reinvestment, no automatic capital release on contraction, and no loss tax benefit. Outputs are underwriting arithmetic only.</p>
    </section>
  </article>`;
}

function sanitizeText(value, maxLen) {
  if (typeof value !== "string") return "";
  if (URL_LIKE.test(value)) return "";
  return value.slice(0, maxLen);
}

function draftFromUnknown(raw) {
  const draft = emptyDraft();
  if (!isPlainObject(raw)) return draft;
  draft.illustrative = raw.illustrative === true;
  draft.fictional = raw.fictional === true;
  draft.asOf = typeof raw.asOf === "string" && ISO_DATE.test(raw.asOf) ? raw.asOf : "";
  if (isPlainObject(raw.source)) {
    draft.source.sourceLabel = sanitizeText(raw.source.sourceLabel || "", 240);
    draft.source.assumptionOrigin = ["user_inside_view", "user_entered_market_case", "user_provided_verified_source"].includes(
      raw.source.assumptionOrigin,
    )
      ? raw.source.assumptionOrigin
      : "user_entered_market_case";
    draft.source.labeledAsConsensus = false;
  }
  if (isPlainObject(raw.identity)) {
    draft.identity.name = sanitizeText(raw.identity.name || "", MAX_NAME_CHARS);
    draft.identity.ticker = sanitizeText(raw.identity.ticker || "", 16);
  }
  if (isPlainObject(raw.units)) {
    if (["ones", "thousands", "millions", "billions"].includes(raw.units.moneyScale)) draft.units.moneyScale = raw.units.moneyScale;
    if (["ones", "thousands", "millions", "billions"].includes(raw.units.shareScale)) draft.units.shareScale = raw.units.shareScale;
  }
  const copyNums = (target, source, keys) => {
    if (!isPlainObject(source)) return;
    for (const key of keys) {
      target[key] = finiteOrNull(source[key]);
    }
  };
  copyNums(draft.actuals, raw.actuals, Object.keys(draft.actuals));
  copyNums(draft.marketCase, raw.marketCase, Object.keys(draft.marketCase));
  copyNums(draft.insideView, raw.insideView, Object.keys(draft.insideView));
  for (const caseKey of CASE_KEYS) {
    if (isPlainObject(raw[caseKey]) && hasOwn(raw[caseKey], "endMargin")) {
      const endMargin = finiteOrNull(raw[caseKey].endMargin);
      if (endMargin != null) draft[caseKey].endMargin = endMargin;
    }
  }
  draft.notes = sanitizeText(raw.notes || "", 2000);
  return draft;
}

export function parseWorkbookSetText(text) {
  if (typeof text !== "string") return { ok: false, error: "Import text is missing.", preview: null };
  if (text.length > MAX_IMPORT_CHARS) return { ok: false, error: "Import file exceeds the local size cap.", preview: null };
  const trimmed = text.trim();
  if (!trimmed) return { ok: false, error: "Import text is empty.", preview: null };
  if (URL_LIKE.test(trimmed) && !trimmed.startsWith("{")) {
    return { ok: false, error: "Import payload must be JSON, not a URL.", preview: null };
  }
  let parsed;
  try {
    parsed = JSON.parse(trimmed);
  } catch {
    return { ok: false, error: "Import text is not valid JSON.", preview: null };
  }
  return validateWorkbookSet(parsed);
}

export function validateWorkbookSet(parsed) {
  if (!isPlainObject(parsed)) return { ok: false, error: "Workbook must be a JSON object.", preview: null };
  if (parsed.kind === WORKBOOK_KIND) {
    const complete = importWorkbook(parsed);
    const draft = complete.ok ? complete.workbook : draftFromUnknown(parsed);
    if (!complete.ok && parsed.schemaVersion !== WORKBOOK_SCHEMA_VERSION) {
      return { ok: false, error: complete.errors?.[0]?.message || "Single workbook schema is invalid.", preview: null };
    }
    const company = wrapCompany("co1", draft, {
      fieldMeta: markDraftSources(draft, complete.ok ? "manual" : "unknown"),
      fieldReceipts: {},
    });
    return {
      ok: true,
      error: null,
      preview: {
        schemaVersion: 1,
        kind: VALUATION_WORKBOOK_SET_KIND,
        illustrative: draft.illustrative === true,
        fictional: draft.fictional === true,
        selectedId: "co1",
        companies: [company],
      },
    };
  }
  if (parsed.kind !== VALUATION_WORKBOOK_SET_KIND) {
    return { ok: false, error: "JSON kind must be valuation_workbook or valuation_workbook_set.", preview: null };
  }
  if (parsed.schemaVersion !== 1) return { ok: false, error: "schemaVersion must be 1.", preview: null };
  if (!Array.isArray(parsed.companies) || parsed.companies.length === 0) {
    return { ok: false, error: "Workbook set must include at least one company.", preview: null };
  }
  if (parsed.companies.length > MAX_COMPANIES) {
    return { ok: false, error: `Workbook set exceeds the ${MAX_COMPANIES}-company cap.`, preview: null };
  }
  const companies = [];
  for (const row of parsed.companies) {
    if (!isPlainObject(row) || !isPlainObject(row.draft)) {
      return { ok: false, error: "Each company needs a draft workbook object.", preview: null };
    }
    const id = typeof row.id === "string" && ID_RE.test(row.id) ? row.id : nextCompanyId(companies);
    const complete = validateWorkbook(row.draft);
    const draft = complete.ok ? complete.workbook : draftFromUnknown(row.draft);
    const display = emptyDisplay();
    if (isPlainObject(row.display)) {
      display.grossMargin = finiteOrNull(row.display.grossMargin);
      display.netIncome = finiteOrNull(row.display.netIncome);
    }
    const checkedReceipts = validateFieldReceipts(row.fieldReceipts);
    if (!checkedReceipts.ok) return { ok: false, error: checkedReceipts.error, preview: null };
    const company = wrapCompany(id, draft, {
      display,
      fieldMeta: markDraftSources(draft, complete.ok ? "manual" : "unknown"),
      fieldReceipts: checkedReceipts.receipts,
    });
    applyReceiptMeta(company, checkedReceipts.receipts);
    companies.push(company);
  }
  const selectedId = companies.some((row) => row.id === parsed.selectedId) ? parsed.selectedId : companies[0].id;
  return {
    ok: true,
    error: null,
    preview: {
      schemaVersion: 1,
      kind: VALUATION_WORKBOOK_SET_KIND,
      illustrative: parsed.illustrative === true,
      fictional: parsed.fictional === true,
      selectedId,
      companies,
    },
  };
}

export function serializeWorkbookSet(state) {
  const workbook = isPlainObject(state) ? state : createBlankWorkbookSet();
  const payload = {
    schemaVersion: 1,
    kind: VALUATION_WORKBOOK_SET_KIND,
    illustrative: workbook.illustrative === true,
    fictional: workbook.fictional === true,
    selectedId: workbook.selectedId,
    companies: (workbook.companies || []).slice(0, MAX_COMPANIES).map((company) => {
      const receipts = validateFieldReceipts(company.fieldReceipts);
      const row = {
        id: company.id,
        draft: company.draft,
        display: company.display || emptyDisplay(),
      };
      if (receipts.ok && Object.keys(receipts.receipts).length) row.fieldReceipts = receipts.receipts;
      return row;
    }),
  };
  return `${JSON.stringify(payload, null, 2)}\n`;
}

export function downloadWorkbookSet(state, filename = "valuation-workbook.json") {
  const text = serializeWorkbookSet(state);
  if (typeof Blob === "undefined" || typeof document === "undefined") return { ok: true, text, downloaded: false };
  const blob = new Blob([text], { type: "application/json" });
  const href = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = href;
  link.download = filename;
  link.rel = "noopener";
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(href);
  return { ok: true, text, downloaded: true };
}

export function reduceValuationWorkbook(state, event) {
  const current = isPlainObject(state) ? clone(state) : createBlankWorkbookSet();
  const type = event?.type;
  if (type === "loadDemo") return createDemoWorkbookSet();
  if (type === "loadBlank") return createBlankWorkbookSet();
  if (type === "select" && current.companies.some((row) => row.id === event.id)) {
    current.selectedId = event.id;
    return current;
  }
  if (type === "add") {
    if (current.companies.length >= MAX_COMPANIES) return current;
    const company = createBlankCompany(nextCompanyId(current.companies));
    current.companies.push(company);
    current.selectedId = company.id;
    current.illustrative = false;
    current.fictional = false;
    return current;
  }
  if (type === "remove") {
    if (current.companies.length <= 1) return current;
    current.companies = current.companies.filter((row) => row.id !== (event.id || current.selectedId));
    if (!current.companies.some((row) => row.id === current.selectedId)) current.selectedId = current.companies[0].id;
    return current;
  }
  if (type === "field") {
    const company = current.companies.find((row) => row.id === event.companyId);
    if (!company) return current;
    const path = String(event.path || "");
    const unit = unitForPath(path);
    const parsed = parseManualInput(event.raw, unit);
    company.fieldMeta = company.fieldMeta || {};
    if (parsed.status === "invalid") {
      company.fieldMeta[`${path}__error`] = parsed.error;
      return current;
    }
    delete company.fieldMeta[`${path}__error`];
    if (DISPLAY_PATHS.has(path)) setPath(company, path, parsed.value);
    else if (/\.endMargin$/.test(path) && parsed.status === "unknown") {
      const caseKey = path.split(".")[0];
      if (isPlainObject(company.draft[caseKey])) delete company.draft[caseKey].endMargin;
    } else setPath(company.draft, path, parsed.status === "unknown" ? (unit === "text" || unit === "date" ? "" : null) : parsed.value);
    company.fieldMeta[path] = parsed.status === "unknown" ? "unknown" : "manual";
    if (isPlainObject(company.fieldReceipts) && hasOwn(company.fieldReceipts, path)) delete company.fieldReceipts[path];
    if (path.startsWith("identity.") || path.startsWith("actuals.") || path.startsWith("marketCase.") || path.startsWith("insideView.")) {
      company.draft.illustrative = false;
    }
    current.illustrative = current.companies.every((row) => row.draft.illustrative === true);
    current.fictional = current.companies.every((row) => row.draft.fictional === true);
    return current;
  }
  if (type === "replace" && isPlainObject(event.preview)) return clone(event.preview);
  if (type === "prefillApply") return applyPrefillSelection(current, event.payload, event.fieldIds);
  if (type === "prefillCancel") return current;
  return current;
}

function closestAttr(node, attr) {
  if (!node || typeof node.closest !== "function") return null;
  return node.closest(`[${attr}]`);
}

export function bindValuationWorkbook(root, handlers = {}) {
  if (!root || typeof root.addEventListener !== "function") return () => {};
  if (typeof root._valuationWorkbookUnbind === "function") root._valuationWorkbookUnbind();

  const onClick = (event) => {
    const select = closestAttr(event.target, "data-vw-select");
    if (select) {
      handlers.onSelectCompany?.(select.getAttribute("data-vw-select"));
      return;
    }
    if (closestAttr(event.target, "data-vw-add")) {
      handlers.onAddCompany?.();
      return;
    }
    if (closestAttr(event.target, "data-vw-remove")) {
      handlers.onRemoveCompany?.();
      return;
    }
    if (closestAttr(event.target, "data-vw-demo")) {
      handlers.onLoadDemo?.();
      return;
    }
    if (closestAttr(event.target, "data-vw-blank")) {
      handlers.onLoadBlank?.();
      return;
    }
    if (closestAttr(event.target, "data-vw-export")) {
      handlers.onExport?.();
      return;
    }
    if (closestAttr(event.target, "data-vw-import-confirm")) {
      handlers.onImportConfirm?.();
      return;
    }
    if (closestAttr(event.target, "data-vw-import-cancel")) {
      handlers.onImportCancel?.();
      return;
    }
    if (closestAttr(event.target, "data-vw-prefill-apply")) {
      const fieldIds = [...(root.querySelectorAll?.("[data-vw-prefill-field]") || [])]
        .filter((node) => node.checked && !node.disabled)
        .map((node) => node.getAttribute("data-vw-prefill-field"));
      handlers.onPrefillApply?.({ companyId: root.getAttribute?.("data-vw-selected") || null, fieldIds });
      return;
    }
    if (closestAttr(event.target, "data-vw-prefill-cancel")) {
      handlers.onPrefillCancel?.();
      return;
    }
    const projection = closestAttr(event.target, "data-vw-projection");
    if (projection) handlers.onProjectionCase?.(projection.getAttribute("data-vw-projection"));
  };

  const onSubmit = (event) => {
    const form = event.target;
    if (!form || form.getAttribute?.("data-vw-prefill-form") == null) return;
    event.preventDefault?.();
    const ticker = String(form.querySelector?.("[data-vw-prefill-ticker]")?.value || "")
      .trim()
      .toUpperCase();
    const asOf = String(form.querySelector?.("[data-vw-prefill-asof]")?.value || "").trim();
    if (!PREFILL_TICKER_RE.test(ticker) || !ISO_DATE.test(asOf)) return;
    handlers.onPrefillRequest?.({ ticker, asOf });
  };

  const onPrefillToggle = (event) => {
    const field = closestAttr(event.target, "data-vw-prefill-field");
    if (!field) return;
    handlers.onPrefillSelect?.({
      fieldId: field.getAttribute("data-vw-prefill-field"),
      checked: Boolean(field.checked),
    });
  };

  const emitField = (event) => {
    const field = closestAttr(event.target, "data-vw-field");
    if (!field) return;
    const path = field.getAttribute("data-vw-field");
    const companyId = field.getAttribute("data-vw-company");
    const raw = field.value;
    const parsed = parseManualInput(raw, unitForPath(path));
    handlers.onFieldChange?.({ companyId, path, raw, value: parsed.value, unit: unitForPath(path), status: parsed.status, error: parsed.error });
  };

  const onFile = (event) => {
    const input = event.target;
    if (!input || input.getAttribute?.("data-vw-import") == null) return;
    const file = input.files && input.files[0];
    if (!file) return;
    if (typeof FileReader === "undefined") {
      handlers.onImportText?.("");
      return;
    }
    const reader = new FileReader();
    reader.onload = () => {
      handlers.onImportText?.(typeof reader.result === "string" ? reader.result : "");
    };
    reader.onerror = () => {
      handlers.onImportText?.("");
    };
    reader.readAsText(file);
  };

  const onKey = (event) => {
    const key = event.key;
    if (key !== "ArrowRight" && key !== "ArrowLeft" && key !== "Home" && key !== "End") return;
    const button = closestAttr(event.target, "data-vw-select");
    if (!button) return;
    const group = [...(root.querySelectorAll?.("[data-vw-select]") || [])];
    const unique = [];
    for (const node of group) {
      const id = node.getAttribute("data-vw-select");
      if (!unique.some((item) => item.getAttribute("data-vw-select") === id)) unique.push(node);
    }
    if (!unique.length) return;
    const index = unique.findIndex((node) => node.getAttribute("data-vw-select") === button.getAttribute("data-vw-select"));
    let next = index < 0 ? 0 : index;
    if (key === "ArrowRight") next = (next + 1) % unique.length;
    if (key === "ArrowLeft") next = (next - 1 + unique.length) % unique.length;
    if (key === "Home") next = 0;
    if (key === "End") next = unique.length - 1;
    unique[next]?.focus?.();
    handlers.onSelectCompany?.(unique[next].getAttribute("data-vw-select"));
    event.preventDefault?.();
  };

  root.addEventListener("click", onClick);
  root.addEventListener("input", emitField);
  root.addEventListener("change", emitField);
  root.addEventListener("change", onFile);
  root.addEventListener("change", onPrefillToggle);
  root.addEventListener("submit", onSubmit);
  root.addEventListener("keydown", onKey);
  const unbind = () => {
    root.removeEventListener?.("click", onClick);
    root.removeEventListener?.("input", emitField);
    root.removeEventListener?.("change", emitField);
    root.removeEventListener?.("change", onFile);
    root.removeEventListener?.("change", onPrefillToggle);
    root.removeEventListener?.("submit", onSubmit);
    root.removeEventListener?.("keydown", onKey);
    if (root._valuationWorkbookUnbind === unbind) root._valuationWorkbookUnbind = null;
  };
  root._valuationWorkbookUnbind = unbind;
  return unbind;
}

export { exportWorkbook, validateWorkbook };
