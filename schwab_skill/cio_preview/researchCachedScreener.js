/**
 * Pure cached S&P 1500 screener filters, sort, export, HTML, and local binder.
 * No fetch, no live quotes, no recommendations, no promotion.
 * Missing metrics stay unknown and cannot match a condition.
 */

import { escapeHtml, htmlText } from "./format.js";

export const CACHED_SCREENER_SCHEMA = "research_cached_screener_v1";
export const CACHED_SCREENER_FIXED_AS_OF = "2026-12-29";
export const CACHED_SCREENER_PATH = "/api/research-desk/cached-screener";
export const CACHED_SCREENER_LEADERSHIP_PATH = "/api/research-desk/cached-screener-leadership";
export const CACHED_SCREENER_LEADERSHIP_SCHEMA = "research_cached_screener_leadership_v1";
export const CACHED_SCREENER_LEADERSHIP_SNAPSHOT_SHA256 = "c9b7412ba64f6ef74591d79055e81bc5b7c1b46c777e62f055eb3c53733b996c";
export const CACHED_SCREENER_LEADERSHIP_SNAPSHOT_BYTES = 1620019;
export const CACHED_SCREENER_LEADERSHIP_METADATA_SHA256 = "70500e81e3673f733bbf29012a2c9f6c1c8332ed5dba06326c64d05702ff2528";
export const CACHED_SCREENER_LEADERSHIP_METADATA_BYTES = 5031;
export const CACHED_SCREENER_LEADERSHIP_ENVELOPE_SHA256 = "d5897022ffe9ac582c82218a8e10b5c90f2d426f2dddb499922dbe6daaf2548e";
export const RESEARCH_CACHED_SCREENER_CSS_HREF = "/static/researchCachedScreener.css";
export const CACHED_SCREENER_PAGE_SIZE = 50;
export const CACHED_SCREENER_LEADERSHIP_FIELDS = Object.freeze([
  "ret_63",
  "ret_126",
  "vs_spy_63",
  "vs_spy_126",
  "dist_252_close_high_pct",
]);
export const CACHED_SCREENER_FIELDS = Object.freeze([
  { id: "ret_5", label: "5-session return", type: "number", unit: "%", scale: 1 },
  { id: "ret_20", label: "20-session return", type: "number", unit: "%", scale: 1 },
  { id: "ret_60", label: "60-session return", type: "number", unit: "%", scale: 1 },
  { id: "ret_63", label: "63-session return", type: "number", unit: "%", scale: 1 },
  { id: "ret_126", label: "126-session return", type: "number", unit: "%", scale: 1 },
  { id: "ret_252", label: "252-session return", type: "number", unit: "%", scale: 1 },
  { id: "vs_spy_5", label: "5-session vs SPY", type: "number", unit: " pp", scale: 1 },
  { id: "vs_spy_20", label: "20-session vs SPY", type: "number", unit: " pp", scale: 1 },
  { id: "vs_spy_60", label: "60-session vs SPY", type: "number", unit: " pp", scale: 1 },
  { id: "vs_spy_63", label: "63-session vs SPY", type: "number", unit: " pp", scale: 1 },
  { id: "vs_spy_126", label: "126-session vs SPY", type: "number", unit: " pp", scale: 1 },
  { id: "vs_spy_252", label: "252-session vs SPY", type: "number", unit: " pp", scale: 1 },
  { id: "dist_52w_high_pct", label: "Distance from 52-week high", type: "number", unit: "%", scale: 1 },
  { id: "dist_252_close_high_pct", label: "Distance from 252-session close high", type: "number", unit: "%", scale: 1 },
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

export function cachedScreenerLeadershipPath(asOf) {
  return asOf === CACHED_SCREENER_FIXED_AS_OF
    ? `${CACHED_SCREENER_LEADERSHIP_PATH}?as_of=${CACHED_SCREENER_FIXED_AS_OF}`
    : "";
}

function leadershipCanonical(value) {
  if (value === null) return "null";
  if (typeof value === "boolean") return value ? "true" : "false";
  if (typeof value === "number") {
    if (!Number.isFinite(value)) throw new Error("nonfinite");
    return JSON.stringify(value);
  }
  if (typeof value === "string") return JSON.stringify(value);
  if (Array.isArray(value)) return `[${value.map((item) => leadershipCanonical(item)).join(",")}]`;
  if (value && typeof value === "object") {
    if (Object.getPrototypeOf(value) !== Object.prototype && Object.getPrototypeOf(value) !== null) {
      throw new Error("unsafe");
    }
    const keys = Object.keys(value).sort();
    return `{${keys.map((key) => `${JSON.stringify(key)}:${leadershipCanonical(value[key])}`).join(",")}}`;
  }
  throw new Error("unsupported");
}

function leadershipSha256(text) {
  const bytes = new TextEncoder().encode(text);
  const words = [];
  for (let i = 0; i < bytes.length; i += 1) words[i >> 2] |= bytes[i] << (24 - (i % 4) * 8);
  const bitLen = bytes.length * 8;
  words[bitLen >> 5] |= 0x80 << (24 - (bitLen % 32));
  words[(((bitLen + 64) >> 9) << 4) + 15] = bitLen;
  const k = [
    0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
    0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
    0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
    0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
    0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
    0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
    0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
    0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2,
  ];
  let h0 = 0x6a09e667, h1 = 0xbb67ae85, h2 = 0x3c6ef372, h3 = 0xa54ff53a;
  let h4 = 0x510e527f, h5 = 0x9b05688c, h6 = 0x1f83d9ab, h7 = 0x5be0cd19;
  const rr = (x, n) => (x >>> n) | (x << (32 - n));
  for (let i = 0; i < words.length; i += 16) {
    const w = new Array(64);
    for (let t = 0; t < 16; t += 1) w[t] = words[i + t] | 0;
    for (let t = 16; t < 64; t += 1) {
      const s0 = rr(w[t - 15], 7) ^ rr(w[t - 15], 18) ^ (w[t - 15] >>> 3);
      const s1 = rr(w[t - 2], 17) ^ rr(w[t - 2], 19) ^ (w[t - 2] >>> 10);
      w[t] = (w[t - 16] + s0 + w[t - 7] + s1) | 0;
    }
    let a = h0, b = h1, c = h2, d = h3, e = h4, f = h5, g = h6, h = h7;
    for (let t = 0; t < 64; t += 1) {
      const S1 = rr(e, 6) ^ rr(e, 11) ^ rr(e, 25);
      const ch = (e & f) ^ (~e & g);
      const temp1 = (h + S1 + ch + k[t] + w[t]) | 0;
      const S0 = rr(a, 2) ^ rr(a, 13) ^ rr(a, 22);
      const maj = (a & b) ^ (a & c) ^ (b & c);
      const temp2 = (S0 + maj) | 0;
      h = g; g = f; f = e; e = (d + temp1) | 0; d = c; c = b; b = a; a = (temp1 + temp2) | 0;
    }
    h0 = (h0 + a) | 0; h1 = (h1 + b) | 0; h2 = (h2 + c) | 0; h3 = (h3 + d) | 0;
    h4 = (h4 + e) | 0; h5 = (h5 + f) | 0; h6 = (h6 + g) | 0; h7 = (h7 + h) | 0;
  }
  return [h0, h1, h2, h3, h4, h5, h6, h7].map((item) => (item >>> 0).toString(16).padStart(8, "0")).join("");
}

export function leadershipEnvelopeDigest(payload) {
  return leadershipSha256(leadershipCanonical(payload));
}

function closeEnough(left, right) {
  if (left == null && right == null) return true;
  if (typeof left !== "number" || typeof right !== "number") return false;
  return Number.isFinite(left) && Number.isFinite(right) && Math.abs(left - right) <= 1e-9;
}

function simpleReturn(start, end) {
  if (typeof start !== "number" || typeof end !== "number" || !(start > 0) || !(end > 0)) return null;
  const value = (end / start - 1) * 100;
  return Number.isFinite(value) ? value : null;
}

function leadershipRowIssue(row) {
  if (!row || typeof row !== "object" || Array.isArray(row)) return "Leadership row is invalid.";
  const symbol = ticker(row.ticker);
  if (!symbol || symbol !== row.ticker) return "Leadership ticker is invalid.";
  if (row.close_date !== CACHED_SCREENER_FIXED_AS_OF) return "Leadership close_date is not the pinned cutoff.";
  if (row.price_basis !== "split_adjusted_close") return "Leadership row price basis is inconsistent.";
  if (row.status !== "ok" && row.status !== "partial") return "Leadership row status is unknown.";
  if (!Array.isArray(row.unknown_metrics)) return "Leadership unknown metrics are invalid.";
  for (const horizon of [63, 126]) {
    const ret = row[`ret_${horizon}`];
    const vs = row[`vs_spy_${horizon}`];
    const expectedRet = simpleReturn(row[`start_close_${horizon}`], row[`end_close_${horizon}`]);
    const spyRet = simpleReturn(row[`spy_start_close_${horizon}`], row[`spy_end_close_${horizon}`]);
    const expectedVs = expectedRet != null && spyRet != null ? expectedRet - spyRet : null;
    if (ret == null) {
      if (expectedRet != null) return "Leadership return math is inconsistent.";
      if (!row.unknown_metrics.includes(`ret_${horizon}`)) return "Leadership unknown return is unlisted.";
    } else if (typeof ret !== "number" || !Number.isFinite(ret) || !closeEnough(ret, expectedRet)) {
      return "Leadership return math is inconsistent.";
    }
    if (vs == null) {
      if (expectedVs != null) return "Leadership relative return math is inconsistent.";
    } else if (typeof vs !== "number" || !Number.isFinite(vs) || !closeEnough(vs, expectedVs)) {
      return "Leadership relative return math is inconsistent.";
    }
    if (ret === 0 && row.unknown_metrics.includes(`ret_${horizon}`)) return "Leadership unknown metric is a fake zero.";
  }
  const dist = row.dist_252_close_high_pct;
  const expectedDist =
    typeof row.close === "number" && typeof row.close_high_252 === "number" && row.close_high_252 > 0
      ? (row.close / row.close_high_252 - 1) * 100
      : null;
  if (dist == null) {
    if (expectedDist != null) return "Leadership close-high math is inconsistent.";
    if (!row.unknown_metrics.includes("dist_252_close_high_pct")) return "Leadership unknown close-high is unlisted.";
  } else if (
    typeof dist !== "number" ||
    !Number.isFinite(dist) ||
    !closeEnough(dist, expectedDist) ||
    dist > 0 ||
    dist <= -100
  ) {
    return "Leadership close-high distance is invalid.";
  }
  const expectedStatus = row.unknown_metrics.length ? "partial" : "ok";
  if (row.status !== expectedStatus) return "Leadership row status is inconsistent.";
  return "";
}

export function classifyCachedScreenerLeadershipPayload(payload) {
  if (!payload || typeof payload !== "object" || Array.isArray(payload)) {
    return { ok: false, reason: "Leadership payload is missing." };
  }
  if (payload.schema_id !== CACHED_SCREENER_LEADERSHIP_SCHEMA) {
    return { ok: false, reason: "Leadership schema is unrecognized." };
  }
  if (payload.as_of !== CACHED_SCREENER_FIXED_AS_OF) {
    return { ok: false, reason: "Leadership as-of is not the fixed 2026-12-29 cutoff." };
  }
  if (payload.audience !== "operator" || payload.authorized !== true) {
    return { ok: false, reason: payload.reason || "Leadership authorization is not operator." };
  }
  if (payload.status !== "ok" && payload.status !== "partial") {
    return { ok: false, reason: payload.reason || "Leadership status is not ok or partial." };
  }
  if (payload.promotion !== false || payload.price_basis !== "split_adjusted_close" || payload.forward_fill !== false) {
    return { ok: false, reason: "Leadership descriptive flags are inconsistent." };
  }
  if (payload.pit_status !== "separate_snapshot_not_pit" || payload.lookahead !== false || payload.price_field !== "close") {
    return { ok: false, reason: "Leadership snapshot is not marked separate from PIT." };
  }
  if (
    payload.snapshot_sha256 !== CACHED_SCREENER_LEADERSHIP_SNAPSHOT_SHA256 ||
    payload.metadata_sha256 !== CACHED_SCREENER_LEADERSHIP_METADATA_SHA256
  ) {
    return { ok: false, reason: "Leadership trusted snapshot hash is inconsistent." };
  }
  if (!Array.isArray(payload.rows) || payload.rows.length !== 1469) {
    return { ok: false, reason: "Leadership accepted scope is inconsistent." };
  }
  if (!Array.isArray(payload.rejected) || payload.rejected.length !== 28) {
    return { ok: false, reason: "Leadership rejected scope is inconsistent." };
  }
  const accepted = new Set();
  const unknown = { ret_63: 0, ret_126: 0, vs_spy_63: 0, vs_spy_126: 0, dist_252_close_high_pct: 0 };
  for (const row of payload.rows) {
    const issue = leadershipRowIssue(row);
    if (issue) return { ok: false, reason: issue };
    if (accepted.has(row.ticker)) return { ok: false, reason: "Leadership ticker is invalid." };
    accepted.add(row.ticker);
    for (const field of CACHED_SCREENER_LEADERSHIP_FIELDS) {
      if (row[field] == null) unknown[field] += 1;
    }
  }
  const rejected = new Set();
  for (const row of payload.rejected) {
    if (!row || typeof row !== "object" || Array.isArray(row)) return { ok: false, reason: "Leadership rejected row is invalid." };
    const symbol = ticker(row.ticker);
    if (!symbol || symbol !== row.ticker || rejected.has(symbol) || accepted.has(symbol)) {
      return { ok: false, reason: "Leadership accepted and rejected identity is inconsistent." };
    }
    if (!String(row.reason || "").trim()) return { ok: false, reason: "Leadership rejection reason is missing." };
    rejected.add(symbol);
  }
  const counts = payload.counts && typeof payload.counts === "object" ? payload.counts : null;
  if (!counts || counts.accepted_rows !== 1469 || counts.rejected_rows !== 28 || counts.current_unique_tickers !== 1497) {
    return { ok: false, reason: "Leadership counts are inconsistent." };
  }
  if (!counts.metric_unknown || !counts.metric_measured || !counts.metric_denominator) {
    return { ok: false, reason: "Leadership counts are inconsistent." };
  }
  for (const field of CACHED_SCREENER_LEADERSHIP_FIELDS) {
    if (counts.metric_denominator[field] !== 1469) return { ok: false, reason: "Leadership denominators are inconsistent." };
    if (counts.metric_unknown[field] !== unknown[field]) return { ok: false, reason: "Leadership unknown counts are inconsistent." };
    if (counts.metric_measured[field] !== 1469 - unknown[field]) return { ok: false, reason: "Leadership measured counts are inconsistent." };
  }
  const calendar = payload.calendar && typeof payload.calendar === "object" ? payload.calendar : null;
  if (
    !calendar ||
    calendar.spy_last_date !== CACHED_SCREENER_FIXED_AS_OF ||
    calendar.spy_calendar_sessions !== 4020 ||
    calendar.start_date_63 !== "2026-09-29" ||
    calendar.start_date_126 !== "2026-06-30" ||
    calendar.start_date_252 !== "2025-12-29"
  ) {
    return { ok: false, reason: "Leadership calendar is inconsistent." };
  }
  let digest = "";
  try {
    digest = leadershipEnvelopeDigest(payload);
  } catch {
    return { ok: false, reason: "Leadership payload is not canonical JSON." };
  }
  if (digest !== CACHED_SCREENER_LEADERSHIP_ENVELOPE_SHA256) {
    return { ok: false, reason: "Leadership envelope digest is inconsistent." };
  }
  return { ok: true, reason: "" };
}

export function mergeCachedScreenerLeadership(screener, leadership) {
  if (!screener || typeof screener !== "object" || !Array.isArray(screener.rows)) return screener;
  const classified = classifyCachedScreenerLeadershipPayload(leadership);
  const byTicker = new Map();
  if (classified.ok) {
    for (const row of leadership.rows) byTicker.set(row.ticker, row);
    const screenerTickers = screener.rows.map((row) => row && row.ticker).filter(Boolean).sort();
    const leadershipTickers = [...byTicker.keys()].sort();
    if (screenerTickers.join(",") !== leadershipTickers.join(",")) {
      byTicker.clear();
    }
  }
  const rows = screener.rows.map((row) => {
    const next = { ...row };
    const extra = byTicker.get(row.ticker);
    for (const field of CACHED_SCREENER_LEADERSHIP_FIELDS) {
      next[field] = extra && extra[field] !== undefined ? extra[field] : null;
    }
    if (extra) {
      next.start_date_63 = extra.start_date_63 ?? null;
      next.start_date_126 = extra.start_date_126 ?? null;
      next.close_high_252_date = extra.close_high_252_date ?? null;
    }
    return next;
  });
  return {
    ...screener,
    rows,
    leadership_merged: classified.ok && byTicker.size === screener.rows.length,
    leadership_reason: classified.ok ? "" : classified.reason,
    leadership_counts: classified.ok ? leadership.counts : null,
    leadership_calendar: classified.ok ? leadership.calendar : null,
  };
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
  if (action.type === "preset") {
    if (action.id === "leadership63") {
      state.combinator = "and";
      state.conditions = normalizeCachedConditions([{ field: "ret_63", op: "gt", value: 0 }]);
      state.sortField = "ret_63";
      state.sortDir = "desc";
      state.page = 1;
      return state;
    }
    if (action.id === "closeHigh252") {
      state.combinator = "and";
      state.conditions = normalizeCachedConditions([{ field: "dist_252_close_high_pct", op: "gte", value: -5 }]);
      state.sortField = "dist_252_close_high_pct";
      state.sortDir = "desc";
      state.page = 1;
      return state;
    }
    return state;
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

function tickerOrder(left, right) {
  if (left.ticker < right.ticker) return -1;
  if (left.ticker > right.ticker) return 1;
  return 0;
}

export function sortCachedRows(rows, field = "ticker", direction = "asc") {
  const key = SORTABLE.includes(field) ? field : "ticker";
  const dir = direction === "desc" ? -1 : 1;
  return [...rows].sort((left, right) => {
    if (key === "ticker") return dir * tickerOrder(left, right);
    const a = number(left[key]);
    const b = number(right[key]);
    if (a === null && b === null) return tickerOrder(left, right);
    if (a === null) return 1;
    if (b === null) return -1;
    if (a === b) return tickerOrder(left, right);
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
  if (formula) text = "'" + text;
  const quote = formula || /[",\r\n\t]/.test(text);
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
  "data-cached-screener-preset",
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
  if (!Object.keys(snapshot).length) return null;
  const genHost =
    (typeof root.closest === "function" && root.closest("[data-cached-screener-gen]")) ||
    (root.getAttribute?.("data-cached-screener-gen") != null ? root : null);
  const generation = genHost?.getAttribute?.("data-cached-screener-gen");
  if (generation != null) snapshot.generation = generation;
  return snapshot;
}

export function restoreCachedScreenerFocus(root, snapshot) {
  if (!root || !snapshot || typeof root.querySelector !== "function") return null;
  const genHost =
    (typeof root.closest === "function" && root.closest("[data-cached-screener-gen]")) ||
    (root.getAttribute?.("data-cached-screener-gen") != null ? root : null);
  const generation = genHost?.getAttribute?.("data-cached-screener-gen");
  if (snapshot.generation != null && generation != null && String(snapshot.generation) !== String(generation)) {
    return null;
  }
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
  if (el?.disabled) {
    const pageDir = snapshot["data-cached-screener-page"];
    const fallback =
      pageDir === "next"
        ? root.querySelector('[data-cached-screener-page="prev"]:not([disabled])')
        : pageDir === "prev"
          ? root.querySelector('[data-cached-screener-page="next"]:not([disabled])')
          : null;
    el =
      fallback ||
      root.querySelector('.research-cached-screener-scroll[role="region"]') ||
      root.querySelector("[data-cached-screener-visible]") ||
      root.querySelector("[data-cached-screener-empty]");
  }
  if (typeof el?.focus === "function") el.focus({ preventScroll: true });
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
    return `<th aria-sort="${aria}"><button type="button" data-cached-screener-sort="${escapeHtml(id)}">${htmlText(label)}${active ? (result.sortDir === "desc" ? " ↓" : " ↑") : ""}</button></th>`;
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
  const headerButtons = `${sortHeader("ticker", "Ticker")}<th>Close date</th>${CACHED_SCREENER_FIELDS.map((field) =>
    field.type === "number" ? sortHeader(field.id, field.label) : `<th>${htmlText(field.label)}</th>`,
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
        <span class="research-cached-screener-badge" data-cached-screener-asof>Observation cutoff ${htmlText(payload.as_of || "Unknown")}</span>
        <span class="research-cached-screener-badge" data-cached-screener-retrieval>Retrieval Unknown</span>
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
        <button type="button" data-cached-screener-preset="leadership63">Leadership: 63-session return &gt; 0</button>
        <button type="button" data-cached-screener-preset="closeHigh252">Within 5% of 252-session close high</button>
      </form>
      <p class="muted">Leadership columns use split-adjusted closes on every adjacent SPY session. Missing slots stay unknown. 252-session high is a close high, not an intraday high. Separate snapshot, not PIT.</p>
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
      <p class="muted" data-cached-screener-visible tabindex="-1">${visible}. Page ${page.page} of ${page.pages}. Table is paginated; export keeps all ${result.matches.length} matches.</p>
      ${matchZero}
      ${
        page.rows.length
          ? ""
          : `<p class="research-cached-screener-empty" data-cached-screener-empty role="status" tabindex="-1">${htmlText(emptyCopy)}</p>`
      }
      <div class="research-cached-screener-pager">
        <button type="button" data-cached-screener-page="prev"${page.page <= 1 ? " disabled" : ""}>Previous page</button>
        <button type="button" data-cached-screener-page="next"${page.page >= page.pages ? " disabled" : ""}>Next page</button>
      </div>
      <div class="research-cached-screener-scroll" tabindex="0" role="region" aria-label="Cached screener results table">
      ${
        page.rows.length
          ? `<table><thead><tr>${headerButtons}</tr></thead><tbody>${tableRows}</tbody></table>`
          : ""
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
    const preset = closestAttr(event.target, "data-cached-screener-preset");
    if (preset) {
      emit({ type: "preset", id: preset.getAttribute("data-cached-screener-preset") });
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
