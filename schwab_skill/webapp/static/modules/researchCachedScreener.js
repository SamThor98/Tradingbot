/**
 * Pure cached S&P 1500 screener filters, sort, export, HTML, and local binder.
 * No fetch, no live quotes, no recommendations, no promotion.
 * Missing metrics stay unknown and cannot match a condition.
 */

import { escapeHtml, htmlText } from "./format.js";

export const CACHED_SCREENER_SCHEMA = "research_cached_screener_v1";
export const CACHED_SCREENER_FIXED_AS_OF = "2026-12-29";
export const CACHED_SCREENER_PATH = "/api/research-desk/cached-screener";
export const RESEARCH_CACHED_SCREENER_CSS_HREF = "/static/researchCachedScreener.css";
export const CACHED_SCREENER_PAGE_SIZE = 50;
export const CACHED_SCREENER_FIELDS = Object.freeze([
  { id: "ret_5", label: "5-session return", type: "number", unit: "%", scale: 1 },
  { id: "ret_20", label: "20-session return", type: "number", unit: "%", scale: 1 },
  { id: "ret_60", label: "60-session return", type: "number", unit: "%", scale: 1 },
  { id: "ret_252", label: "252-session return", type: "number", unit: "%", scale: 1 },
  { id: "vs_spy_5", label: "5-session vs SPY", type: "number", unit: " pp", scale: 1 },
  { id: "vs_spy_20", label: "20-session vs SPY", type: "number", unit: " pp", scale: 1 },
  { id: "vs_spy_60", label: "60-session vs SPY", type: "number", unit: " pp", scale: 1 },
  { id: "vs_spy_252", label: "252-session vs SPY", type: "number", unit: " pp", scale: 1 },
  { id: "dist_52w_high_pct", label: "Distance from 52-week high", type: "number", unit: "%", scale: 1 },
  { id: "dist_sma_30w_pct", label: "Last completed-week close vs 30-week SMA", type: "number", unit: "%", scale: 1 },
  { id: "median_dollar_vol_20", label: "20-day median dollar volume", type: "number", unit: "", scale: 1 },
  { id: "realized_vol_20_pct", label: "20-session realized volatility", type: "number", unit: "%", scale: 1 },
  { id: "close", label: "Cached close", type: "number", unit: "", scale: 1 },
  { id: "unknown_start", label: "Unknown membership start", type: "boolean" },
]);
const FIELD_BY_ID = new Map(CACHED_SCREENER_FIELDS.map((field) => [field.id, field]));
const NUMERIC_OPS = Object.freeze([
  ["gt", "greater than"],
  ["gte", "at least"],
  ["lt", "less than"],
  ["lte", "at most"],
  ["eq", "equals"],
]);
const BOOL_OPS = Object.freeze([
  ["yes", "is yes"],
  ["no", "is no"],
]);
const SORTABLE = Object.freeze(["ticker", ...CACHED_SCREENER_FIELDS.filter((field) => field.type === "number").map((field) => field.id)]);
const MAX_CONDITIONS = 12;
const COMBINATORS = Object.freeze(["and", "or"]);
const AS_OF_RE = /^\d{4}-\d{2}-\d{2}$/;
const ABS_PATH_RE = /(?:[A-Za-z]:[\\/]|\\\\|\/(?:Users|home|tmp|var|opt)\/)/;
const EXPORT_KEYS = Object.freeze([
  "ticker",
  "close_date",
  "indexes",
  "status",
  ...CACHED_SCREENER_FIELDS.map((field) => field.id),
]);

function ticker(value) {
  return typeof value === "string" && /^[A-Z][A-Z0-9.-]{0,9}$/.test(value.trim().toUpperCase())
    ? value.trim().toUpperCase()
    : "";
}

function number(value) {
  if (typeof value === "number") return Number.isFinite(value) ? value : null;
  if (typeof value !== "string" || !/^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:e[+-]?\d+)?$/i.test(value.trim())) return null;
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : null;
}

function measured(field, value) {
  if (!field) return null;
  if (field.type === "boolean") return typeof value === "boolean" ? value : null;
  return number(value);
}

function plainRows(value) {
  return Array.isArray(value) ? value.filter((item) => item && typeof item === "object" && !Array.isArray(item)) : [];
}

function cloneValue(value) {
  if (Array.isArray(value)) return value.map((item) => cloneValue(item));
  if (value && typeof value === "object") {
    const out = {};
    for (const [key, item] of Object.entries(value)) out[key] = cloneValue(item);
    return out;
  }
  return value;
}

export function cachedScreenerField(id) {
  return FIELD_BY_ID.get(id) || null;
}

export function cachedScreenerOperators(id) {
  const field = cachedScreenerField(id);
  if (!field) return [];
  return field.type === "boolean" ? BOOL_OPS : NUMERIC_OPS;
}

export function normalizeCachedCombinator(value) {
  const text = typeof value === "string" ? value.trim().toLowerCase() : "and";
  return COMBINATORS.includes(text) ? text : null;
}

export function normalizeCachedCondition(raw) {
  if (!raw || typeof raw !== "object") return null;
  const { field, op } = raw;
  if (!cachedScreenerOperators(field).some(([key]) => key === op)) return null;
  if (cachedScreenerField(field)?.type === "boolean") return { field, op, value: null };
  const value = number(raw.value);
  return value === null ? null : { field, op, value };
}

export function normalizeCachedConditions(raw) {
  if (!Array.isArray(raw)) return [];
  const out = [];
  const seen = new Set();
  for (const item of raw) {
    const condition = normalizeCachedCondition(item);
    if (!condition) continue;
    const key = JSON.stringify(condition);
    if (!seen.has(key)) {
      seen.add(key);
      out.push(condition);
    }
    if (out.length === MAX_CONDITIONS) break;
  }
  return out;
}

export function cachedScreenerConditionDescription(raw) {
  const condition = normalizeCachedCondition(raw);
  if (!condition) return "Unavailable condition";
  const field = cachedScreenerField(condition.field);
  const op = cachedScreenerOperators(condition.field).find(([id]) => id === condition.op)?.[1] || "";
  return field.label + " " + op + (field.type === "boolean" ? "" : " " + String(condition.value) + (field.unit || ""));
}

export function cachedScreenerPath(asOf) {
  return asOf === CACHED_SCREENER_FIXED_AS_OF ? `${CACHED_SCREENER_PATH}?as_of=${CACHED_SCREENER_FIXED_AS_OF}` : "";
}

export function defaultCachedScreenerUi() {
  return {
    combinator: "and",
    conditions: [],
    sortField: "ticker",
    sortDir: "asc",
    page: 1,
    pageSize: CACHED_SCREENER_PAGE_SIZE,
    selectedTicker: "",
    draftField: CACHED_SCREENER_FIELDS[0].id,
    draftOp: "gt",
    draftValue: "0",
  };
}

export function reduceCachedScreenerUi(rawState, action) {
  const state = { ...defaultCachedScreenerUi(), ...(rawState && typeof rawState === "object" ? rawState : {}) };
  state.conditions = normalizeCachedConditions(state.conditions);
  state.combinator = normalizeCachedCombinator(state.combinator) || "and";
  state.sortField = SORTABLE.includes(state.sortField) ? state.sortField : "ticker";
  state.sortDir = state.sortDir === "desc" ? "desc" : "asc";
  state.page = Number.isInteger(state.page) && state.page > 0 ? state.page : 1;
  if (!action || typeof action !== "object") return state;
  if (action.type === "combinator") {
    state.combinator = normalizeCachedCombinator(action.value) || state.combinator;
    state.page = 1;
    return state;
  }
  if (action.type === "draftField") {
    const field = cachedScreenerField(action.value);
    if (!field) return state;
    state.draftField = field.id;
    state.draftOp = cachedScreenerOperators(field.id)[0][0];
    if (field.type === "boolean") state.draftValue = "";
    return state;
  }
  if (action.type === "draftOp") {
    if (cachedScreenerOperators(state.draftField).some(([key]) => key === action.value)) state.draftOp = action.value;
    return state;
  }
  if (action.type === "draftValue") {
    state.draftValue = action.value == null ? "" : String(action.value);
    return state;
  }
  if (action.type === "add") {
    const next = normalizeCachedCondition({
      field: action.field || state.draftField,
      op: action.op || state.draftOp,
      value: action.value === undefined ? state.draftValue : action.value,
    });
    if (!next) return state;
    state.conditions = normalizeCachedConditions([...state.conditions, next]);
    state.page = 1;
    return state;
  }
  if (action.type === "remove") {
    const index = Number(action.index);
    if (!Number.isSafeInteger(index) || index < 0 || index >= state.conditions.length) return state;
    state.conditions = state.conditions.filter((_, i) => i !== index);
    state.page = 1;
    return state;
  }
  if (action.type === "reset") {
    return { ...defaultCachedScreenerUi(), selectedTicker: state.selectedTicker };
  }
  if (action.type === "sort") {
    const field = SORTABLE.includes(action.field) ? action.field : state.sortField;
    if (action.field && field === state.sortField && action.toggle !== false && action.dir == null) {
      state.sortDir = state.sortDir === "asc" ? "desc" : "asc";
    } else if (action.dir === "desc" || action.dir === "asc") {
      state.sortField = field;
      state.sortDir = action.dir;
    } else {
      state.sortField = field;
    }
    state.page = 1;
    return state;
  }
  if (action.type === "sortDir") {
    state.sortDir = action.dir === "desc" ? "desc" : action.dir === "asc" ? "asc" : state.sortDir === "asc" ? "desc" : "asc";
    state.page = 1;
    return state;
  }
  if (action.type === "page") {
    const page = Number(action.page);
    state.page = Number.isInteger(page) && page > 0 ? page : state.page;
    return state;
  }
  if (action.type === "select") {
    state.selectedTicker = ticker(action.ticker);
    return state;
  }
  if (action.type === "clearSelect") {
    state.selectedTicker = "";
    return state;
  }
  return state;
}

function preserveAcceptedRow(row, symbol) {
  const next = cloneValue(row);
  next.ticker = symbol;
  next.indexes = Array.isArray(row.indexes) ? row.indexes.filter((item) => typeof item === "string") : [];
  next.close_date = typeof row.close_date === "string" ? row.close_date : null;
  next.unknown_metrics = Array.isArray(row.unknown_metrics) ? row.unknown_metrics.filter((item) => typeof item === "string") : [];
  for (const field of CACHED_SCREENER_FIELDS) next[field.id] = measured(field, row[field.id]);
  return next;
}

export function cachedScreenerRows(data) {
  const unique = new Map();
  const quarantined = new Set();
  let rejected = 0;
  let duplicates = 0;
  for (const row of plainRows(data?.rows)) {
    const symbol = ticker(row.ticker);
    if (!symbol) {
      rejected += 1;
      continue;
    }
    const next = preserveAcceptedRow(row, symbol);
    if (quarantined.has(symbol)) {
      duplicates += 1;
      continue;
    }
    if (unique.has(symbol)) {
      duplicates += 1;
      unique.delete(symbol);
      quarantined.add(symbol);
      continue;
    }
    unique.set(symbol, next);
  }
  return {
    rows: [...unique.values()].sort((a, b) => a.ticker.localeCompare(b.ticker)),
    rejected,
    duplicates,
  };
}

export function cachedFieldUnknownCounts(data) {
  const { rows } = cachedScreenerRows(data);
  const counts = {};
  for (const field of CACHED_SCREENER_FIELDS) {
    counts[field.id] = rows.filter((row) => row[field.id] === null).length;
  }
  return counts;
}

function compare(row, condition) {
  const field = cachedScreenerField(condition.field);
  const value = measured(field, row[condition.field]);
  if (value === null) return null;
  if (field.type === "boolean") return condition.op === "yes" ? value === true : value === false;
  const threshold = condition.value / field.scale;
  switch (condition.op) {
    case "gt":
      return value > threshold;
    case "gte":
      return value >= threshold;
    case "lt":
      return value < threshold;
    case "lte":
      return value <= threshold;
    case "eq":
      return value === threshold;
    default:
      return null;
  }
}

function verdictFor(row, conditions, combinator) {
  if (!conditions.length) return true;
  const verdicts = conditions.map((condition) => compare(row, condition));
  if (combinator === "or") {
    if (verdicts.some((item) => item === true)) return true;
    if (verdicts.some((item) => item === null)) return null;
    return false;
  }
  if (verdicts.some((item) => item === null)) return null;
  return verdicts.every((item) => item === true);
}

export function evaluateCachedScreener(data, rawState = {}) {
  const state = rawState && typeof rawState === "object" ? rawState : {};
  const combinator = normalizeCachedCombinator(state.combinator) || "and";
  const conditions = normalizeCachedConditions(state.conditions);
  const { rows, rejected, duplicates } = cachedScreenerRows(data);
  const sortField = SORTABLE.includes(state.sortField) ? state.sortField : "ticker";
  const sortDir = state.sortDir === "desc" ? "desc" : "asc";
  const fieldUnknown = cachedFieldUnknownCounts(data);
  if (!conditions.length) {
    const sorted = sortCachedRows(rows, sortField, sortDir);
    return {
      rows,
      matches: sorted,
      conditions,
      combinator,
      observed: rows.length,
      eligible: null,
      unknown: null,
      matchCount: null,
      notMatching: null,
      rejected,
      duplicates,
      sortField,
      sortDir,
      fieldUnknown,
    };
  }
  const matches = [];
  let unknown = 0;
  let eligible = 0;
  for (const row of rows) {
    const verdict = verdictFor(row, conditions, combinator);
    if (verdict === null) {
      unknown += 1;
      continue;
    }
    eligible += 1;
    if (verdict === true) matches.push(row);
  }
  const matchCount = eligible === 0 && unknown > 0 ? null : matches.length;
  return {
    rows,
    matches: sortCachedRows(matches, sortField, sortDir),
    conditions,
    combinator,
    observed: rows.length,
    eligible,
    unknown,
    matchCount,
    notMatching: eligible - matches.length,
    rejected,
    duplicates,
    sortField,
    sortDir,
    fieldUnknown,
  };
}

export function sortCachedRows(rows, field = "ticker", direction = "asc") {
  const key = SORTABLE.includes(field) ? field : "ticker";
  const dir = direction === "desc" ? -1 : 1;
  return [...rows].sort((left, right) => {
    if (key === "ticker") return dir * left.ticker.localeCompare(right.ticker);
    const a = number(left[key]);
    const b = number(right[key]);
    if (a === null && b === null) return left.ticker.localeCompare(right.ticker);
    if (a === null) return 1;
    if (b === null) return -1;
    if (a === b) return left.ticker.localeCompare(right.ticker);
    return dir * (a < b ? -1 : 1);
  });
}

function csvExportValue(value) {
  if (value === null || value === undefined) return "";
  if (Array.isArray(value)) return value.filter((item) => typeof item === "string").join("|");
  return value;
}

export function csvCell(value) {
  if (value === null || value === undefined) return "";
  if (typeof value === "number") return Number.isFinite(value) ? String(value) : "";
  if (typeof value === "boolean") return value ? "true" : "false";
  let text = String(csvExportValue(value));
  const formula = /^[\s\u0000-\u001f]*[=+\-@]/.test(text);
  const leadingBreak = /^[\t\r\n]/.test(text);
  if (formula) text = "'" + text;
  const quote = formula || leadingBreak || /[",\r\n\t]/.test(text);
  return quote ? `"${text.replace(/"/g, '""')}"` : text;
}

export function exportCachedScreener(data, rawState = {}) {
  const result = evaluateCachedScreener(data, rawState);
  const header = [...EXPORT_KEYS];
  const lines = [header.join(",")];
  for (const row of result.matches) {
    lines.push(header.map((key) => csvCell(row[key])).join(","));
  }
  return {
    combinator: result.combinator,
    conditions: result.conditions,
    sortField: result.sortField,
    sortDir: result.sortDir,
    observed: result.observed,
    eligible: result.eligible,
    unknown: result.unknown,
    matchCount: result.matchCount,
    csv: lines.join("\n") + "\n",
    tickers: result.matches.map((row) => row.ticker),
    exported: result.matches.length,
  };
}

export function paginateCachedMatches(matches, page = 1, pageSize = CACHED_SCREENER_PAGE_SIZE) {
  const size = Number.isInteger(pageSize) && pageSize > 0 ? pageSize : CACHED_SCREENER_PAGE_SIZE;
  const total = matches.length;
  const pages = Math.max(1, Math.ceil(total / size) || 1);
  const current = Math.min(Math.max(1, Number(page) || 1), pages);
  const start = (current - 1) * size;
  const visibleStart = total ? start + 1 : 0;
  const visibleEnd = total ? Math.min(start + size, total) : 0;
  return {
    page: current,
    pages,
    pageSize: size,
    total,
    visibleStart,
    visibleEnd,
    rows: matches.slice(start, start + size),
  };
}

function count(value) {
  return value === null || value === undefined ? "—" : String(value);
}

function formatMetric(field, value) {
  if (value === null || value === undefined) return "—";
  if (field.type === "boolean") return value ? "Yes" : "No";
  const scaled = value * field.scale;
  const prefix = field.id.startsWith("ret_") || field.id.startsWith("vs_spy_") || field.id.startsWith("dist_") ? (scaled > 0 ? "+" : "") : "";
  return prefix + scaled.toFixed(2) + (field.unit || "");
}

function rejectedState(payload) {
  if (!payload || typeof payload !== "object" || !Array.isArray(payload.rejected)) {
    return { known: false, rows: [] };
  }
  return { known: true, rows: payload.rejected.filter((row) => row && typeof row === "object") };
}

function displayValue(value) {
  if (value === null || value === undefined) return "Unknown";
  if (typeof value === "boolean") return value ? "Yes" : "No";
  if (typeof value === "number") return Number.isFinite(value) ? String(value) : "Unknown";
  if (Array.isArray(value)) return value.map((item) => displayValue(item)).join(", ");
  if (typeof value === "object") {
    return Object.entries(value)
      .map(([key, item]) => `${key}: ${displayValue(item)}`)
      .join("; ");
  }
  const text = String(value);
  return ABS_PATH_RE.test(text) ? "omitted" : text;
}

function tickerButton(symbol, selected) {
  const current = selected === symbol ? ' aria-current="true"' : "";
  return `<button type="button" class="research-desk-ticker research-cached-screener-ticker" data-cached-screener-detail="${escapeHtml(symbol)}"${current}>${htmlText(symbol)}</button>`;
}

function findDetailRow(payload, symbol) {
  if (!symbol) return null;
  const accepted = cachedScreenerRows(payload).rows.find((row) => row.ticker === symbol);
  if (accepted) return { kind: "accepted", row: accepted };
  const rejected = rejectedState(payload).rows.find((row) => ticker(row.ticker) === symbol);
  if (rejected) return { kind: "rejected", row: cloneValue(rejected) };
  return null;
}

function detailHtml(payload, selectedTicker) {
  const found = findDetailRow(payload, selectedTicker);
  if (!found) return "";
  const entries = Object.entries(found.row)
    .map(
      ([key, value]) =>
        `<div class="research-cached-screener-detail-row"><dt>${htmlText(key)}</dt><dd>${htmlText(displayValue(value))}</dd></div>`,
    )
    .join("");
  const reason =
    found.kind === "rejected"
      ? `<p class="research-cached-screener-exclusion">Exclusion reason: ${htmlText(found.row.reason || "rejected")}</p>`
      : `<p class="muted">Accepted cached snapshot row. Descriptive research detail only.</p>`;
  return `<aside class="research-cached-screener-detail" data-cached-screener-detail-pane="${escapeHtml(selectedTicker)}" tabindex="-1">
    <header>
      <h3>${htmlText(selectedTicker)} research detail</h3>
      <button type="button" data-cached-screener-detail-close>Close detail</button>
    </header>
    ${reason}
    <dl>${entries}</dl>
    <p><button type="button" class="research-desk-ticker" data-research-ticker="${escapeHtml(selectedTicker)}">Open company research</button></p>
  </aside>`;
}

function provenanceIssue(row) {
  if (row.price_basis != null && row.price_basis !== "split_adjusted_close") {
    return "Cached screener row price basis is inconsistent.";
  }
  const provenance = row.provenance;
  if (provenance == null) return "";
  if (!provenance || typeof provenance !== "object" || Array.isArray(provenance)) {
    return "Cached screener provenance is inconsistent.";
  }
  if (provenance.price_basis != null && provenance.price_basis !== "split_adjusted_close") {
    return "Cached screener provenance is inconsistent.";
  }
  if (provenance.abspath_omitted === false) return "Cached screener provenance is inconsistent.";
  const blob = JSON.stringify(provenance);
  if (ABS_PATH_RE.test(blob)) return "Cached screener provenance is inconsistent.";
  return "";
}

export function inspectCachedScreenerIdentity(payload) {
  if (!payload || typeof payload !== "object" || !Array.isArray(payload.rows) || !Array.isArray(payload.rejected)) {
    return "Cached screener rows are unavailable.";
  }
  const accepted = new Set();
  for (const row of payload.rows) {
    if (!row || typeof row !== "object" || Array.isArray(row)) return "Cached screener accepted row is invalid.";
    const symbol = ticker(row.ticker);
    if (!symbol || symbol !== row.ticker) return "Cached screener accepted ticker is invalid.";
    if (accepted.has(symbol)) return "Cached screener has duplicate accepted tickers.";
    accepted.add(symbol);
    if (row.close_date !== CACHED_SCREENER_FIXED_AS_OF) {
      return "Cached screener close_date is not the pinned cutoff.";
    }
    if (row.status !== "ok" && row.status !== "partial") return "Cached screener row status is unknown.";
    const provenance = provenanceIssue(row);
    if (provenance) return provenance;
  }
  const rejected = new Set();
  for (const row of payload.rejected) {
    if (!row || typeof row !== "object" || Array.isArray(row)) return "Cached screener rejected row is invalid.";
    const symbol = ticker(row.ticker);
    if (!symbol || symbol !== row.ticker) return "Cached screener rejected ticker is invalid.";
    if (rejected.has(symbol)) return "Cached screener has duplicate rejected tickers.";
    if (accepted.has(symbol)) return "Cached screener accepted and rejected tickers overlap.";
    if (!String(row.reason || "").trim()) return "Cached screener rejection reason is missing.";
    rejected.add(symbol);
  }
  const counts = payload.counts && typeof payload.counts === "object" ? payload.counts : null;
  if (!counts) return "Cached screener counts are unavailable.";
  if (counts.accepted_rows !== payload.rows.length) return "Cached screener counts are inconsistent.";
  if (counts.rejected_rows !== payload.rejected.length) return "Cached screener counts are inconsistent.";
  if (counts.current_unique_tickers !== payload.rows.length + payload.rejected.length) {
    return "Cached screener counts are inconsistent.";
  }
  return "";
}

export function classifyCachedScreenerPayload(payload) {
  if (!payload || typeof payload !== "object" || Array.isArray(payload)) {
    return { ok: false, unavailable: true, reason: "Cached screener payload is missing." };
  }
  if (payload.schema_id !== CACHED_SCREENER_SCHEMA) {
    return { ok: false, unavailable: true, reason: "Cached screener schema is unrecognized." };
  }
  if (payload.as_of !== CACHED_SCREENER_FIXED_AS_OF) {
    return { ok: false, unavailable: true, reason: "Cached screener as-of is not the fixed 2026-12-29 cutoff." };
  }
  if (payload.audience !== "operator" || payload.authorized !== true || payload.authorization !== "operator") {
    return { ok: false, unavailable: true, reason: payload.reason || "Cached screener authorization is not operator." };
  }
  if (payload.status !== "ok" && payload.status !== "partial") {
    return { ok: false, unavailable: true, reason: payload.reason || "Cached screener status is not ok or partial." };
  }
  if (payload.promotion !== false) {
    return { ok: false, unavailable: true, reason: "Cached screener promotion flag is not allowed." };
  }
  if (payload.price_basis !== "split_adjusted_close") {
    return { ok: false, unavailable: true, reason: "Cached screener price basis is unrecognized." };
  }
  if (
    payload.historical_qualification !== false ||
    payload.present_certified_membership !== false ||
    payload.forward_fill !== false ||
    payload.universe_kind !== "descriptive_current_membership"
  ) {
    return { ok: false, unavailable: true, reason: "Cached screener descriptive flags are inconsistent." };
  }
  if (!Array.isArray(payload.rows) || !Array.isArray(payload.rejected)) {
    return { ok: false, unavailable: true, reason: "Cached screener rows are unavailable." };
  }
  const identity = inspectCachedScreenerIdentity(payload);
  if (identity) return { ok: false, unavailable: true, reason: identity };
  return { ok: true, unavailable: false, reason: "" };
}

export function cachedScreenerClassifiedView(payload) {
  const classified = classifyCachedScreenerPayload(payload);
  if (!classified.ok) {
    return { ok: false, unavailable: true, reason: classified.reason, rows: [], rejected: [] };
  }
  return { ok: true, unavailable: false, reason: "", rows: payload.rows, rejected: payload.rejected };
}

const FOCUS_ATTRS = Object.freeze([
  "data-cached-screener-sort",
  "data-cached-screener-sort-dir",
  "data-cached-screener-page",
  "data-cached-screener-combinator",
  "data-cached-screener-field",
  "data-cached-screener-op",
  "data-cached-screener-value",
  "data-cached-screener-sort-field",
  "data-cached-screener-remove",
  "data-cached-screener-detail",
  "data-cached-screener-detail-pane",
  "data-cached-screener-detail-close",
  "data-cached-screener-reset",
  "data-cached-screener-export",
  "data-cached-screener-retry",
]);

function cssAttrValue(value) {
  return String(value).replace(/\\/g, "\\\\").replace(/"/g, '\\"');
}

function closestCachedScreenerFocusTarget(node, root) {
  let current = node;
  while (current && current !== root) {
    if (typeof current.getAttribute === "function") {
      for (const attr of FOCUS_ATTRS) {
        if (current.getAttribute(attr) != null) return current;
      }
      if (current.getAttribute("data-cached-screener-add") != null) return current;
      if (current.classList?.contains?.("research-cached-screener-scroll")) return current;
      if (current.getAttribute("role") === "region" && current.getAttribute("aria-label") === "Cached screener results table") {
        return current;
      }
    }
    current = current.parentElement || current.parentNode;
  }
  return null;
}

export function captureCachedScreenerFocus(root, active) {
  const node = active || (typeof document !== "undefined" ? document.activeElement : null);
  if (!root || !node) return null;
  if (typeof root.contains === "function" && node !== root && !root.contains(node)) return null;
  const target = closestCachedScreenerFocusTarget(node, root);
  if (!target || typeof target.getAttribute !== "function") return null;
  const snapshot = {};
  for (const attr of FOCUS_ATTRS) {
    const value = target.getAttribute(attr);
    if (value != null) snapshot[attr] = value;
  }
  if (target.classList?.contains?.("research-cached-screener-scroll") || target.getAttribute("role") === "region") {
    snapshot.scrollRegion = true;
  }
  if (target.getAttribute("data-cached-screener-add") != null || (target.tagName === "BUTTON" && target.getAttribute("type") === "submit")) {
    snapshot.submit = true;
  }
  return Object.keys(snapshot).length ? snapshot : null;
}

export function restoreCachedScreenerFocus(root, snapshot) {
  if (!root || !snapshot || typeof root.querySelector !== "function") return null;
  let el = null;
  if (snapshot.scrollRegion) el = root.querySelector(".research-cached-screener-scroll");
  else if (snapshot.submit) el = root.querySelector("[data-cached-screener-add] button[type='submit']");
  else {
    for (const attr of FOCUS_ATTRS) {
      if (snapshot[attr] == null) continue;
      el = root.querySelector(`[${attr}="${cssAttrValue(snapshot[attr])}"]`);
      if (el) break;
    }
  }
  if (!el) el = root.querySelector(".research-cached-screener-scroll");
  el?.focus?.();
  el?.scrollIntoView?.({ block: "nearest", inline: "nearest" });
  return el;
}

export function focusCachedScreenerDetail(root) {
  if (!root || typeof root.querySelector !== "function") return null;
  const pane = root.querySelector("[data-cached-screener-detail-pane]");
  pane?.focus?.();
  pane?.scrollIntoView?.({ block: "start", inline: "nearest" });
  return pane;
}

export function restoreCachedScreenerTickerFocus(root, symbol) {
  if (!root || typeof root.querySelector !== "function") return null;
  const tickerId = ticker(symbol);
  const button = tickerId ? root.querySelector(`[data-cached-screener-detail="${cssAttrValue(tickerId)}"]`) : null;
  const target = button || root.querySelector(".research-cached-screener-scroll");
  target?.focus?.();
  target?.scrollIntoView?.({ block: "nearest", inline: "nearest" });
  return target;
}

export function cachedScreenerLoadingHtml() {
  return `<section class="research-cached-screener" data-cached-screener-state="loading" aria-busy="true">
    <p class="research-desk-kicker">Research desk</p>
    <h2>Cached S&amp;P 1500 screener</h2>
    <p data-research-desk-loading>Loading cached descriptive snapshot…</p>
  </section>`;
}

export function cachedScreenerUnavailableHtml(reason, { retry = true } = {}) {
  return `<section class="research-cached-screener" data-cached-screener-state="unavailable" role="status">
    <p class="research-desk-kicker">Research desk</p>
    <h2>Cached S&amp;P 1500 screener</h2>
    <p>Cached screener is unavailable. ${htmlText(reason || "No snapshot was loaded.")}</p>
    <p class="muted">Unavailable is not a measured zero. No fallback names are shown.</p>
    ${retry ? '<button type="button" data-cached-screener-retry>Retry cached screener</button>' : ""}
  </section>`;
}

export function cachedScreenerErrorHtml(reason) {
  return `<section class="research-cached-screener" data-cached-screener-state="error" role="status">
    <p class="research-desk-kicker">Research desk</p>
    <h2>Cached S&amp;P 1500 screener</h2>
    <p>Cached screener request failed. ${htmlText(reason || "Request failed.")}</p>
    <p class="muted">The last-scan screener is unchanged. No fallback names are shown.</p>
    <button type="button" data-cached-screener-retry>Retry cached screener</button>
  </section>`;
}

export function cachedScreenerUpgradeHtml() {
  return `<section class="research-cached-screener" data-cached-screener-state="upgrade" role="status">
    <p class="research-desk-kicker">Research desk</p>
    <h2>Cached S&amp;P 1500 screener</h2>
    <p>This dashboard backend is an older deployment and does not expose GET /api/research-desk/cached-screener.</p>
    <p class="muted">No fallback names are shown. The last-scan screener is unchanged.</p>
  </section>`;
}

export function renderCachedScreener(data, rawState = {}) {
  const payload = data && typeof data === "object" ? data : {};
  const state = { ...defaultCachedScreenerUi(), ...(rawState && typeof rawState === "object" ? rawState : {}) };
  const result = evaluateCachedScreener(payload, state);
  const counts = payload.counts && typeof payload.counts === "object" ? payload.counts : {};
  const rejected = rejectedState(payload);
  const page = paginateCachedMatches(result.matches, state.page, state.pageSize);
  const draftField = cachedScreenerField(state.draftField) || CACHED_SCREENER_FIELDS[0];
  const draftOps = cachedScreenerOperators(draftField.id);
  const draftOp = draftOps.some(([id]) => id === state.draftOp) ? state.draftOp : draftOps[0][0];
  const selectedTicker = ticker(state.selectedTicker);
  const pills = result.conditions
    .map(
      (condition, index) =>
        `<span class="research-screener-condition-pill">${index > 0 ? `<span class="muted">${htmlText(result.combinator.toUpperCase())}</span> ` : ""}${htmlText(cachedScreenerConditionDescription(condition))}<button type="button" data-cached-screener-remove="${index}" aria-label="${escapeHtml("Remove " + cachedScreenerConditionDescription(condition))}">×</button></span>`,
    )
    .join("");
  const rejectedCount = rejected.known ? (counts.rejected_rows ?? rejected.rows.length) : null;
  const tiles = [
    ["Observed names", result.observed, "accepted snapshot rows"],
    ["Eligible", result.eligible, result.combinator === "or" ? "OR: at least one selected field measured true, or all measured false" : "AND: every selected comparison measured"],
    ["Matches", result.matchCount, "three-valued " + result.combinator.toUpperCase() + " result"],
    ["Unknown", result.unknown, "selected comparison cannot be decided"],
    ["Rejected", rejectedCount, rejected.known ? "flagged, identity, stale, or invalid dates" : "rejected list unavailable"],
    ["Unknown starts", counts.unknown_start_tickers ?? null, "blank membership start; partial PIT"],
  ];
  const tableRows = page.rows
    .map((row) => {
      const cells = CACHED_SCREENER_FIELDS.map(
        (field) =>
          `<td class="mono-nums" data-measured="${row[field.id] !== null}">${escapeHtml(formatMetric(field, row[field.id]))}</td>`,
      ).join("");
      return `<tr data-cached-screener-row="${escapeHtml(row.ticker)}"><td>${tickerButton(row.ticker, selectedTicker)}</td><td>${htmlText(row.close_date || "—")}</td>${cells}</tr>`;
    })
    .join("");
  const sortHeader = (id, label) => {
    const active = result.sortField === id;
    const aria = active ? (result.sortDir === "desc" ? "descending" : "ascending") : "none";
    return `<th scope="col" aria-sort="${aria}"><button type="button" data-cached-screener-sort="${escapeHtml(id)}">${htmlText(label)}${active ? (result.sortDir === "desc" ? " ↓" : " ↑") : ""}</button></th>`;
  };
  const rejectedHtml = !rejected.known
    ? '<p class="muted">Rejected current-member list is unavailable. Absence is unknown, not zero.</p>'
    : rejected.rows.length
      ? `<ul>${rejected.rows
          .map((row) => {
            const symbol = ticker(row.ticker) || String(row.ticker || "");
            return `<li>${tickerButton(symbol, selectedTicker)} — ${htmlText(row.reason || "rejected")}</li>`;
          })
          .join("")}</ul>`
      : '<p class="muted" data-cached-screener-measured-zero="rejected">Rejected count is measured at zero.</p>';
  const unknownBits = CACHED_SCREENER_FIELDS.map(
    (field) => `${htmlText(field.label)} unknown ${escapeHtml(String(result.fieldUnknown[field.id] ?? "—"))}`,
  ).join(" · ");
  const sortOptions = ["ticker", ...CACHED_SCREENER_FIELDS.filter((field) => field.type === "number").map((field) => field.id)]
    .map((id) => {
      const label = id === "ticker" ? "Ticker" : cachedScreenerField(id).label;
      return `<option value="${escapeHtml(id)}"${result.sortField === id ? " selected" : ""}>${htmlText(label)}</option>`;
    })
    .join("");
  const headerButtons = `${sortHeader("ticker", "Ticker")}<th scope="col">Close date</th>${CACHED_SCREENER_FIELDS.map((field) =>
    field.type === "number" ? sortHeader(field.id, field.label) : `<th scope="col">${htmlText(field.label)}</th>`,
  ).join("")}`;
  const visible =
    page.total === 0
      ? "Showing 0 of 0"
      : `Showing ${page.visibleStart}–${page.visibleEnd} of ${page.total}`;
  const emptyCopy = result.conditions.length
    ? result.matchCount === null
      ? "No fully measured qualifying comparison is available."
      : result.matchCount === 0
        ? "Measured matches: 0. No names match the selected measured conditions."
        : "No names match the selected measured conditions."
    : result.observed === 0
      ? "Measured accepted names: 0."
      : "No accepted cached names.";
  const matchZero =
    result.conditions.length && result.matchCount === 0
      ? '<p class="muted" data-cached-screener-measured-zero="matches">Measured matches: 0.</p>'
      : "";
  return `<section class="research-cached-screener" data-cached-screener-state="ready">
    <header>
      <p class="research-desk-kicker">Research desk</p>
      <h2>Cached S&amp;P 1500 screener</h2>
      <p class="research-cached-screener-badges">
        <span class="research-cached-screener-badge" data-cached-screener-asof>As of ${htmlText(payload.as_of || "unknown")}</span>
        <span class="research-cached-screener-badge" data-cached-screener-basis>Basis ${htmlText(payload.price_basis || "unknown")}</span>
        <span class="research-cached-screener-badge" data-cached-screener-pit>Partial PIT · not certified</span>
      </p>
      <p class="muted">Descriptive current membership as of ${htmlText(payload.as_of || "unknown")}. Not historical qualification, not present-certified membership, not a live quote, and not a recommendation.</p>
    </header>
    <p class="muted">Partial PIT. Unknown starts are reported. Missing metrics stay unknown and cannot match. CIK master flags may be stale. Stage, PEAD, scores, and fundamentals are not shown. Table order is a local sort, not a trade rank.</p>
    <div class="research-desk-kpis">${tiles
      .map(
        ([title, value, copy]) =>
          `<div class="research-desk-kpi"><span>${htmlText(title)}</span><strong class="mono-nums">${escapeHtml(count(value))}</strong><small class="muted">${htmlText(copy)}</small></div>`,
      )
      .join("")}</div>
    <p class="muted research-desk-source-note">${unknownBits}</p>
    <section class="research-screener-builder" aria-label="Cached screener condition builder">
      <form data-cached-screener-add>
        <label>Combinator
          <select data-cached-screener-combinator>
            <option value="and"${result.combinator === "and" ? " selected" : ""}>AND</option>
            <option value="or"${result.combinator === "or" ? " selected" : ""}>OR</option>
          </select>
        </label>
        <label>Condition
          <select data-cached-screener-field>${CACHED_SCREENER_FIELDS.map((field) => `<option value="${escapeHtml(field.id)}"${draftField.id === field.id ? " selected" : ""}>${htmlText(field.label)}</option>`).join("")}</select>
        </label>
        <label>Comparison
          <select data-cached-screener-op>${draftOps.map(([id, name]) => `<option value="${escapeHtml(id)}"${draftOp === id ? " selected" : ""}>${htmlText(name)}</option>`).join("")}</select>
        </label>
        <label>Value <input type="number" inputmode="decimal" step="any" data-cached-screener-value value="${escapeHtml(draftField.type === "boolean" ? "" : state.draftValue || "0")}"${draftField.type === "boolean" ? " disabled" : ""}></label>
        <button type="submit">Add condition</button>
        <button type="button" data-cached-screener-reset>Reset</button>
        <button type="button" data-cached-screener-export>Export filtered CSV</button>
      </form>
      <div class="research-screener-condition-list">${pills || '<span class="muted">add a condition</span>'}</div>
      <p class="muted">AND requires every selected field measured. OR matches any measured true. If OR has no measured true and any selected field is missing, the row stays unknown. Unknown stays unknown.</p>
      <div class="research-cached-screener-sort">
        <label>Sort
          <select data-cached-screener-sort-field>${sortOptions}</select>
        </label>
        <button type="button" data-cached-screener-sort-dir="${result.sortDir === "asc" ? "desc" : "asc"}" aria-pressed="${result.sortDir === "desc" ? "true" : "false"}">${result.sortDir === "asc" ? "Ascending" : "Descending"}</button>
      </div>
    </section>
    <section>
      <h3>${result.conditions.length ? "Confirmed matches" : "Accepted cached names"}</h3>
      <p class="muted" data-cached-screener-visible>${visible}. Page ${page.page} of ${page.pages}. Table is paginated; export keeps all ${result.matches.length} matches.</p>
      ${matchZero}
      <div class="research-cached-screener-pager">
        <button type="button" data-cached-screener-page="prev"${page.page <= 1 ? " disabled" : ""}>Previous page</button>
        <button type="button" data-cached-screener-page="next"${page.page >= page.pages ? " disabled" : ""}>Next page</button>
      </div>
      <div class="research-cached-screener-scroll" tabindex="0" role="region" aria-label="Cached screener results table">
      ${
        page.rows.length
          ? `<table aria-label="Cached screener results"><thead><tr>${headerButtons}</tr></thead><tbody>${tableRows}</tbody></table>`
          : `<p class="muted">${emptyCopy}</p>`
      }
      </div>
    </section>
    ${detailHtml(payload, selectedTicker)}
    <section><h3>Rejected current members</h3>${rejectedHtml}</section>
  </section>`;
}

function closestAttr(node, attr) {
  let current = node;
  while (current) {
    if (typeof current.getAttribute === "function" && current.getAttribute(attr) != null) return current;
    current = current.parentElement || current.parentNode;
  }
  return null;
}

export function bindCachedScreener(root, handlers = {}) {
  if (!root || typeof root.addEventListener !== "function") return () => {};
  if (typeof root._researchCachedScreenerUnbind === "function") root._researchCachedScreenerUnbind();

  const emit = (action) => {
    handlers.onAction?.(action);
  };

  const onClick = (event) => {
    const retry = closestAttr(event.target, "data-cached-screener-retry");
    if (retry) {
      handlers.onRetry?.();
      return;
    }
    const exportBtn = closestAttr(event.target, "data-cached-screener-export");
    if (exportBtn) {
      handlers.onExport?.();
      return;
    }
    const reset = closestAttr(event.target, "data-cached-screener-reset");
    if (reset) {
      emit({ type: "reset" });
      return;
    }
    const remove = closestAttr(event.target, "data-cached-screener-remove");
    if (remove) {
      emit({ type: "remove", index: Number(remove.getAttribute("data-cached-screener-remove")) });
      return;
    }
    const sort = closestAttr(event.target, "data-cached-screener-sort");
    if (sort) {
      emit({ type: "sort", field: sort.getAttribute("data-cached-screener-sort") });
      return;
    }
    const sortDir = closestAttr(event.target, "data-cached-screener-sort-dir");
    if (sortDir) {
      emit({ type: "sortDir", dir: sortDir.getAttribute("data-cached-screener-sort-dir") });
      return;
    }
    const page = closestAttr(event.target, "data-cached-screener-page");
    if (page && !page.disabled) {
      const dir = page.getAttribute("data-cached-screener-page");
      handlers.onPage?.(dir);
      return;
    }
    const detail = closestAttr(event.target, "data-cached-screener-detail");
    if (detail) {
      emit({ type: "select", ticker: detail.getAttribute("data-cached-screener-detail") });
      return;
    }
    const close = closestAttr(event.target, "data-cached-screener-detail-close");
    if (close) emit({ type: "clearSelect" });
  };

  const onChange = (event) => {
    const combinator = closestAttr(event.target, "data-cached-screener-combinator");
    if (combinator) {
      emit({ type: "combinator", value: combinator.value });
      return;
    }
    const field = closestAttr(event.target, "data-cached-screener-field");
    if (field) {
      emit({ type: "draftField", value: field.value });
      return;
    }
    const op = closestAttr(event.target, "data-cached-screener-op");
    if (op) {
      emit({ type: "draftOp", value: op.value });
      return;
    }
    const sortField = closestAttr(event.target, "data-cached-screener-sort-field");
    if (sortField) emit({ type: "sort", field: sortField.value, toggle: false });
  };

  const onInput = (event) => {
    const value = closestAttr(event.target, "data-cached-screener-value");
    if (value) emit({ type: "draftValue", value: value.value });
  };

  const onSubmit = (event) => {
    const form =
      (typeof event.target?.closest === "function" && event.target.closest("[data-cached-screener-add]")) ||
      closestAttr(event.target, "data-cached-screener-add");
    if (!form) return;
    event.preventDefault?.();
    emit({
      type: "add",
      field: form.querySelector?.("[data-cached-screener-field]")?.value,
      op: form.querySelector?.("[data-cached-screener-op]")?.value,
      value: form.querySelector?.("[data-cached-screener-value]")?.value,
    });
  };

  const onKeydown = (event) => {
    if (event.key === "Escape") emit({ type: "clearSelect" });
  };

  root.addEventListener("click", onClick);
  root.addEventListener("change", onChange);
  root.addEventListener("input", onInput);
  root.addEventListener("submit", onSubmit);
  root.addEventListener("keydown", onKeydown);
  const unbind = () => {
    root.removeEventListener?.("click", onClick);
    root.removeEventListener?.("change", onChange);
    root.removeEventListener?.("input", onInput);
    root.removeEventListener?.("submit", onSubmit);
    root.removeEventListener?.("keydown", onKeydown);
    if (root._researchCachedScreenerUnbind === unbind) root._researchCachedScreenerUnbind = null;
  };
  root._researchCachedScreenerUnbind = unbind;
  return unbind;
}
