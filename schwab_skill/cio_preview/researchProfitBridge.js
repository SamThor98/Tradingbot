/**
 * Compact Alphabet same-quarter YoY operating-income bridge.
 * Shared issuer financials. GOOG and GOOGL stay separate securities.
 * Validates by full canonical equality and independent recompute.
 * Unknown stays Unknown. Self-reported digest is not trusted.
 */

import { PROFIT_BRIDGE_CANONICAL } from "./profitBridgeCanonical.js";
import { COMPANY_PROFIT_BRIDGE_CANONICAL } from "./companyProfitBridgeCanonical.js";

export const PROFIT_BRIDGE_SCHEMA = "research_alphabet_profit_bridge_v1";
export const PROFIT_BRIDGE_PATH = "/api/research-desk/alphabet-profit-bridge";
export const COMPANY_PROFIT_BRIDGE_SCHEMA = "research_company_profit_bridge_v1";
export const COMPANY_PROFIT_BRIDGE_PATH = "/api/research-desk/company-profit-bridge";
export const PROFIT_BRIDGE_AS_OF = "2026-12-29";
export const PROFIT_BRIDGE_DIGEST = "32b3261c934fd353a8ed6e975397edf542a994af2dcd93027aafd481cf6c3713";
export const PROFIT_BRIDGE_TICKERS = Object.freeze(["GOOG", "GOOGL"]);
export const COMPANY_PROFIT_BRIDGE_TICKERS = Object.freeze(["AAPL", "NVDA", "CVX"]);
export const ALL_PROFIT_BRIDGE_TICKERS = Object.freeze(["AAPL", "NVDA", "GOOG", "GOOGL", "CVX"]);

const UNKNOWN = "Unknown";
const ENVELOPE_KEYS = Object.freeze([
  "schema_id",
  "status",
  "reason",
  "ticker",
  "as_of",
  "authorized",
  "promotion",
  "qualification",
  "causal_claim",
  "predictive_claim",
  "alpha_claim",
  "read_only",
  "research_only",
  "pit_certified",
  "issuer_financials_shared",
  "cik",
  "identity",
  "source_pins",
  "measured_quarters",
  "pair_count",
  "rounding",
  "identity_formula",
  "pairs",
  "payload_digest",
  "q4_2025_revenue_unaudited",
  "abspath_omitted",
  "label",
  "caveats",
]);
const IDENTITY_KEYS = Object.freeze(["ticker", "share_class", "class_label", "cik", "paired_ticker"]);
const PIN_KEYS = Object.freeze(["issuer", "candidate"]);
const HASH_KEYS = Object.freeze(["sha256", "bytes"]);
const ROUNDING_KEYS = Object.freeze(["delta_oi_usd_bn", "effect_usd_bn", "yoy_pct", "margin_bp"]);
const PAIR_KEYS = Object.freeze([
  "fiscal_period",
  "current_period_end",
  "prior_period_end",
  "current_start",
  "prior_start",
  "cutoff",
  "revenue_current_usd",
  "revenue_prior_usd",
  "operating_income_current_usd",
  "operating_income_prior_usd",
  "margin_prior",
  "margin_current",
  "delta_operating_income_usd",
  "revenue_effect_usd",
  "margin_effect_usd",
  "identity",
  "yoy_revenue_pct",
  "yoy_operating_income_pct",
  "margin_change_bp",
  "display",
  "unaudited_2025q4_revenue",
  "receipts",
]);
const RATIONAL_KEYS = Object.freeze(["numerator", "denominator"]);
const DISPLAY_KEYS = Object.freeze([
  "delta_operating_income_usd_bn",
  "revenue_effect_usd_bn",
  "margin_effect_usd_bn",
  "yoy_revenue_pct",
  "yoy_operating_income_pct",
  "margin_change_bp",
]);
const RECEIPT_SET_KEYS = Object.freeze([
  "current_revenue",
  "current_operating_income",
  "prior_revenue",
  "prior_operating_income",
]);
const RECEIPT_KEYS = Object.freeze([
  "accession",
  "accepted_at",
  "filed",
  "concept",
  "unit",
  "value",
  "form",
  "receipt_type",
  "audited",
]);
const PAIR_DATES = Object.freeze({
  "2026Q3": Object.freeze({ current_period_end: "2026-09-30", prior_period_end: "2025-09-30", current_start: "2026-07-01", prior_start: "2025-07-01" }),
  "2026Q2": Object.freeze({ current_period_end: "2026-06-30", prior_period_end: "2025-06-30", current_start: "2026-04-01", prior_start: "2025-04-01" }),
  "2026Q1": Object.freeze({ current_period_end: "2026-03-31", prior_period_end: "2025-03-31", current_start: "2026-01-01", prior_start: "2025-01-01" }),
  "2025Q4": Object.freeze({ current_period_end: "2025-12-31", prior_period_end: "2024-12-31", current_start: "2025-10-01", prior_start: "2024-10-01" }),
  "2025Q3": Object.freeze({ current_period_end: "2025-09-30", prior_period_end: "2024-09-30", current_start: "2025-07-01", prior_start: "2024-07-01" }),
  "2025Q2": Object.freeze({ current_period_end: "2025-06-30", prior_period_end: "2024-06-30", current_start: "2025-04-01", prior_start: "2024-04-01" }),
  "2025Q1": Object.freeze({ current_period_end: "2025-03-31", prior_period_end: "2024-03-31", current_start: "2025-01-01", prior_start: "2024-01-01" }),
  "2024Q4": Object.freeze({ current_period_end: "2024-12-31", prior_period_end: "2023-12-31", current_start: "2024-10-01", prior_start: "2023-10-01" }),
});
const PAIR_ORDER = Object.freeze(["2026Q3", "2026Q2", "2026Q1", "2025Q4", "2025Q3", "2025Q2", "2025Q1", "2024Q4"]);

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function unwrap(payload) {
  if (payload && payload.ok === true && payload.data && typeof payload.data === "object") return payload.data;
  return payload;
}

function exactKeys(value, keys) {
  if (!value || typeof value !== "object" || Array.isArray(value)) return false;
  const actual = Object.keys(value);
  if (actual.length !== keys.length) return false;
  return keys.every((key) => Object.prototype.hasOwnProperty.call(value, key));
}

function safeInt(value) {
  return typeof value === "number" && Number.isSafeInteger(value);
}

function deepEqual(left, right) {
  if (left === right) return true;
  if (left == null || right == null) return left === right;
  if (typeof left !== typeof right) return false;
  if (Array.isArray(left) || Array.isArray(right)) {
    if (!Array.isArray(left) || !Array.isArray(right) || left.length !== right.length) return false;
    return left.every((item, index) => deepEqual(item, right[index]));
  }
  if (typeof left === "object") {
    const leftKeys = Object.keys(left).sort();
    const rightKeys = Object.keys(right).sort();
    if (leftKeys.length !== rightKeys.length) return false;
    return leftKeys.every((key, index) => key === rightKeys[index] && deepEqual(left[key], right[key]));
  }
  return false;
}

function canonicalStringify(value) {
  if (value === null || typeof value !== "object") return JSON.stringify(value);
  if (Array.isArray(value)) return `[${value.map((item) => canonicalStringify(item)).join(",")}]`;
  const keys = Object.keys(value).sort();
  return `{${keys.map((key) => `${JSON.stringify(key)}:${canonicalStringify(value[key])}`).join(",")}}`;
}

function sha256Hex(text) {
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
  let h0 = 0x6a09e667;
  let h1 = 0xbb67ae85;
  let h2 = 0x3c6ef372;
  let h3 = 0xa54ff53a;
  let h4 = 0x510e527f;
  let h5 = 0x9b05688c;
  let h6 = 0x1f83d9ab;
  let h7 = 0x5be0cd19;
  const rr = (value, bits) => (value >>> bits) | (value << (32 - bits));
  for (let i = 0; i < words.length; i += 16) {
    const w = new Array(64);
    for (let t = 0; t < 16; t += 1) w[t] = words[i + t] | 0;
    for (let t = 16; t < 64; t += 1) {
      const s0 = rr(w[t - 15], 7) ^ rr(w[t - 15], 18) ^ (w[t - 15] >>> 3);
      const s1 = rr(w[t - 2], 17) ^ rr(w[t - 2], 19) ^ (w[t - 2] >>> 10);
      w[t] = (w[t - 16] + s0 + w[t - 7] + s1) | 0;
    }
    let a = h0;
    let b = h1;
    let c = h2;
    let d = h3;
    let e = h4;
    let f = h5;
    let g = h6;
    let h = h7;
    for (let t = 0; t < 64; t += 1) {
      const S1 = rr(e, 6) ^ rr(e, 11) ^ rr(e, 25);
      const ch = (e & f) ^ (~e & g);
      const temp1 = (h + S1 + ch + k[t] + w[t]) | 0;
      const S0 = rr(a, 2) ^ rr(a, 13) ^ rr(a, 22);
      const maj = (a & b) ^ (a & c) ^ (b & c);
      const temp2 = (S0 + maj) | 0;
      h = g;
      g = f;
      f = e;
      e = (d + temp1) | 0;
      d = c;
      c = b;
      b = a;
      a = (temp1 + temp2) | 0;
    }
    h0 = (h0 + a) | 0;
    h1 = (h1 + b) | 0;
    h2 = (h2 + c) | 0;
    h3 = (h3 + d) | 0;
    h4 = (h4 + e) | 0;
    h5 = (h5 + f) | 0;
    h6 = (h6 + g) | 0;
    h7 = (h7 + h) | 0;
  }
  return [h0, h1, h2, h3, h4, h5, h6, h7].map((value) => (value >>> 0).toString(16).padStart(8, "0")).join("");
}

function gcd(a, b) {
  let x = a < 0n ? -a : a;
  let y = b < 0n ? -b : b;
  while (y !== 0n) {
    const next = x % y;
    x = y;
    y = next;
  }
  return x || 1n;
}

function rational(numer, denom) {
  if (denom === 0n) return null;
  const sign = denom < 0n ? -1n : 1n;
  const n = numer * sign;
  const d = denom * sign;
  const g = gcd(n, d);
  return { numerator: Number(n / g), denominator: Number(d / g), n: n / g, d: d / g };
}

function roundHalfEven(numer, denom, places) {
  if (denom === 0n) return null;
  const sign = numer < 0n !== denom < 0n ? -1n : 1n;
  const n = numer < 0n ? -numer : numer;
  const d = denom < 0n ? -denom : denom;
  const scale = 10n ** BigInt(places);
  const scaled = n * scale;
  let q = scaled / d;
  const r = scaled % d;
  const twice = r * 2n;
  if (twice > d || (twice === d && q % 2n === 1n)) q += 1n;
  const whole = q / scale;
  const frac = (q % scale).toString().padStart(places, "0");
  const text = places === 0 ? `${whole}` : `${whole}.${frac}`;
  if (q === 0n) return text;
  return sign < 0n ? `-${text}` : text;
}

function signedText(text) {
  if (text == null) return null;
  if (text.startsWith("-")) return text;
  if (Number(text) === 0) return text;
  return `+${text}`;
}

function recomputeRow(row) {
  if (
    !safeInt(row.revenue_current_usd) ||
    !safeInt(row.revenue_prior_usd) ||
    !safeInt(row.operating_income_current_usd) ||
    !safeInt(row.operating_income_prior_usd)
  ) {
    return null;
  }
  if (row.revenue_current_usd <= 0 || row.revenue_prior_usd <= 0) return null;
  const R1 = BigInt(row.revenue_current_usd);
  const R0 = BigInt(row.revenue_prior_usd);
  const OI1 = BigInt(row.operating_income_current_usd);
  const OI0 = BigInt(row.operating_income_prior_usd);
  const revenueEffect = rational((R1 - R0) * OI0, R0);
  const marginEffect = rational(OI1 * R0 - OI0 * R1, R0);
  const m0 = rational(OI0, R0);
  const m1 = rational(OI1, R1);
  if (!revenueEffect || !marginEffect || !m0 || !m1) return null;
  if (revenueEffect.n * marginEffect.d + marginEffect.n * revenueEffect.d !== (OI1 - OI0) * revenueEffect.d * marginEffect.d) {
    return null;
  }
  const yoyRevenue = roundHalfEven((R1 - R0) * 100n, R0, 3);
  const yoyOi = OI0 === 0n ? null : roundHalfEven((OI1 - OI0) * 100n, OI0 < 0n ? -OI0 : OI0, 3);
  const yoyOiSigned = OI0 < 0n && yoyOi != null ? (yoyOi.startsWith("-") ? yoyOi.slice(1) : `-${yoyOi}`) : yoyOi;
  const marginBp = roundHalfEven((OI1 * R0 - OI0 * R1) * 10000n, R1 * R0, 2);
  return {
    delta: Number(OI1 - OI0),
    revenueEffect,
    marginEffect,
    m0,
    m1,
    yoy_revenue_pct: yoyRevenue,
    yoy_operating_income_pct: yoyOiSigned,
    margin_change_bp: marginBp,
    display: {
      delta_operating_income_usd_bn: signedText(roundHalfEven(OI1 - OI0, 1000000000n, 3)),
      revenue_effect_usd_bn: signedText(roundHalfEven(revenueEffect.n, revenueEffect.d * 1000000000n, 5)),
      margin_effect_usd_bn: signedText(roundHalfEven(marginEffect.n, marginEffect.d * 1000000000n, 5)),
      yoy_revenue_pct: signedText(yoyRevenue),
      yoy_operating_income_pct: signedText(yoyOiSigned),
      margin_change_bp: signedText(marginBp),
    },
  };
}

function digestPairs(pairs) {
  const canonical = pairs.map((row) => ({
    fiscal_period: row.fiscal_period,
    current_period_end: row.current_period_end,
    prior_period_end: row.prior_period_end,
    revenue_current_usd: row.revenue_current_usd,
    revenue_prior_usd: row.revenue_prior_usd,
    operating_income_current_usd: row.operating_income_current_usd,
    operating_income_prior_usd: row.operating_income_prior_usd,
    delta_operating_income_usd: row.delta_operating_income_usd,
    revenue_effect_usd: row.revenue_effect_usd,
    margin_effect_usd: row.margin_effect_usd,
  }));
  return sha256Hex(canonicalStringify(canonical));
}

function receiptShapeOk(item) {
  return (
    exactKeys(item, RECEIPT_KEYS) &&
    typeof item.accession === "string" &&
    item.accession &&
    typeof item.accepted_at === "string" &&
    item.accepted_at &&
    typeof item.filed === "string" &&
    item.filed &&
    typeof item.concept === "string" &&
    item.concept &&
    item.unit === "USD" &&
    safeInt(item.value) &&
    (item.form == null || typeof item.form === "string") &&
    (item.receipt_type == null || typeof item.receipt_type === "string") &&
    (item.audited == null || typeof item.audited === "boolean")
  );
}

export function validateProfitBridgePayload(payload, { expectedTicker = "" } = {}) {
  const data = unwrap(payload);
  if (!data || typeof data !== "object" || Array.isArray(data)) return { ok: false, reason: "unavailable" };
  if (!exactKeys(data, ENVELOPE_KEYS)) return { ok: false, reason: "schema_mismatch" };
  if (data.schema_id !== PROFIT_BRIDGE_SCHEMA) return { ok: false, reason: "schema_mismatch" };
  if (data.authorized !== true) return { ok: false, reason: "unauthorized" };
  if (data.status !== "ok" || data.reason !== null) return { ok: false, reason: data.reason || "unavailable" };
  if (data.as_of !== PROFIT_BRIDGE_AS_OF) return { ok: false, reason: "cutoff_mismatch" };
  if (
    data.promotion !== false ||
    data.qualification !== false ||
    data.causal_claim !== false ||
    data.predictive_claim !== false ||
    data.alpha_claim !== false ||
    data.read_only !== true ||
    data.research_only !== true ||
    data.pit_certified !== false ||
    data.issuer_financials_shared !== true ||
    data.q4_2025_revenue_unaudited !== true ||
    data.abspath_omitted !== true
  ) {
    return { ok: false, reason: "claim" };
  }
  const ticker = typeof data.ticker === "string" ? data.ticker : "";
  if (!PROFIT_BRIDGE_TICKERS.includes(ticker)) return { ok: false, reason: "ticker_not_reviewed" };
  if (expectedTicker && ticker !== String(expectedTicker).trim().toUpperCase()) return { ok: false, reason: "ticker_mismatch" };
  const pinned = PROFIT_BRIDGE_CANONICAL[ticker];
  if (!pinned) return { ok: false, reason: "ticker_not_reviewed" };
  if (!exactKeys(data.identity, IDENTITY_KEYS) || !deepEqual(data.identity, pinned.identity)) {
    return { ok: false, reason: "class_mismatch" };
  }
  if (data.cik !== "0001652044" || data.identity.cik !== "0001652044") return { ok: false, reason: "issuer_mismatch" };
  if (!exactKeys(data.source_pins, PIN_KEYS) || !exactKeys(data.source_pins.issuer, HASH_KEYS) || !exactKeys(data.source_pins.candidate, HASH_KEYS)) {
    return { ok: false, reason: "issuer_pin" };
  }
  if (!exactKeys(data.rounding, ROUNDING_KEYS) || !deepEqual(data.rounding, pinned.rounding)) {
    return { ok: false, reason: "rounding_mismatch" };
  }
  if (!safeInt(data.measured_quarters) || data.measured_quarters !== 12 || !safeInt(data.pair_count) || data.pair_count !== 8) {
    return { ok: false, reason: "pair_count" };
  }
  if (!Array.isArray(data.pairs) || data.pairs.length !== 8) return { ok: false, reason: "pair_count" };
  if (!Array.isArray(data.caveats) || data.caveats.length !== pinned.caveats.length) return { ok: false, reason: "schema_mismatch" };
  for (let i = 0; i < PAIR_ORDER.length; i += 1) {
    const row = data.pairs[i];
    if (!exactKeys(row, PAIR_KEYS) || row.fiscal_period !== PAIR_ORDER[i]) return { ok: false, reason: "pair_order" };
    const dates = PAIR_DATES[row.fiscal_period];
    if (
      row.current_period_end !== dates.current_period_end ||
      row.prior_period_end !== dates.prior_period_end ||
      row.current_start !== dates.current_start ||
      row.prior_start !== dates.prior_start ||
      row.cutoff !== PROFIT_BRIDGE_AS_OF
    ) {
      return { ok: false, reason: "date_mismatch" };
    }
    if (!exactKeys(row.margin_prior, RATIONAL_KEYS) || !exactKeys(row.margin_current, RATIONAL_KEYS)) {
      return { ok: false, reason: "margin_mismatch" };
    }
    if (!exactKeys(row.revenue_effect_usd, RATIONAL_KEYS) || !exactKeys(row.margin_effect_usd, RATIONAL_KEYS)) {
      return { ok: false, reason: "identity_mismatch" };
    }
    if (!exactKeys(row.display, DISPLAY_KEYS) || !exactKeys(row.receipts, RECEIPT_SET_KEYS)) {
      return { ok: false, reason: "schema_mismatch" };
    }
    if (
      !safeInt(row.margin_prior.numerator) ||
      !safeInt(row.margin_prior.denominator) ||
      !safeInt(row.margin_current.numerator) ||
      !safeInt(row.margin_current.denominator) ||
      !safeInt(row.revenue_effect_usd.numerator) ||
      !safeInt(row.revenue_effect_usd.denominator) ||
      !safeInt(row.margin_effect_usd.numerator) ||
      !safeInt(row.margin_effect_usd.denominator) ||
      !safeInt(row.delta_operating_income_usd)
    ) {
      return { ok: false, reason: "unsafe_integer" };
    }
    const computed = recomputeRow(row);
    if (!computed) return { ok: false, reason: "identity_mismatch" };
    if (row.delta_operating_income_usd !== computed.delta) return { ok: false, reason: "delta_mismatch" };
    if (row.revenue_effect_usd.numerator !== computed.revenueEffect.numerator || row.revenue_effect_usd.denominator !== computed.revenueEffect.denominator) {
      return { ok: false, reason: "revenue_effect_mismatch" };
    }
    if (row.margin_effect_usd.numerator !== computed.marginEffect.numerator || row.margin_effect_usd.denominator !== computed.marginEffect.denominator) {
      return { ok: false, reason: "margin_effect_mismatch" };
    }
    if (
      row.margin_prior.numerator !== computed.m0.numerator ||
      row.margin_prior.denominator !== computed.m0.denominator ||
      row.margin_current.numerator !== computed.m1.numerator ||
      row.margin_current.denominator !== computed.m1.denominator
    ) {
      return { ok: false, reason: "margin_mismatch" };
    }
    if (
      row.yoy_revenue_pct !== computed.yoy_revenue_pct ||
      row.yoy_operating_income_pct !== computed.yoy_operating_income_pct ||
      row.margin_change_bp !== computed.margin_change_bp ||
      !deepEqual(row.display, computed.display)
    ) {
      return { ok: false, reason: "display_mismatch" };
    }
    for (const key of RECEIPT_SET_KEYS) {
      const list = row.receipts[key];
      if (!Array.isArray(list) || list.length === 0 || !list.every(receiptShapeOk)) {
        return { ok: false, reason: "receipt_mismatch" };
      }
    }
  }
  const recomputedDigest = digestPairs(data.pairs);
  if (recomputedDigest !== PROFIT_BRIDGE_DIGEST || recomputedDigest !== pinned.payload_digest) {
    return { ok: false, reason: "digest_mismatch" };
  }
  if (data.payload_digest !== recomputedDigest) return { ok: false, reason: "digest_mismatch" };
  if (!deepEqual(data, pinned)) return { ok: false, reason: "canonical_mismatch" };
  return { ok: true, reason: null, data: pinned };
}

function barWidth(value, scale) {
  const n = Math.abs(Number(value));
  if (!Number.isFinite(n) || scale <= 0) return 0;
  return Math.max(4, Math.round((n / scale) * 100));
}

function receiptList(list) {
  return `<ul>${list
    .map(
      (item) =>
        `<li>Accession ${escapeHtml(item.accession)} · accepted ${escapeHtml(item.accepted_at)} · filed ${escapeHtml(item.filed)} · ${escapeHtml(item.concept)} · raw ${escapeHtml(String(item.value))} USD</li>`,
    )
    .join("")}</ul>`;
}

function receiptBlock(row) {
  return `<details class="rpb-receipts">
      <summary>Source receipts for ${escapeHtml(row.fiscal_period)}</summary>
      <p>Current ${escapeHtml(row.current_period_end)} revenue</p>${receiptList(row.receipts.current_revenue)}
      <p>Current ${escapeHtml(row.current_period_end)} operating income</p>${receiptList(row.receipts.current_operating_income)}
      <p>Prior ${escapeHtml(row.prior_period_end)} revenue</p>${receiptList(row.receipts.prior_revenue)}
      <p>Prior ${escapeHtml(row.prior_period_end)} operating income</p>${receiptList(row.receipts.prior_operating_income)}
    </details>`;
}

function tickerButtons(activeTicker) {
  return ALL_PROFIT_BRIDGE_TICKERS.map((ticker) => {
    const label =
      ticker === "GOOG" || ticker === "GOOGL"
        ? `${ticker} ${PROFIT_BRIDGE_CANONICAL[ticker].identity.share_class}`
        : ticker === "CVX"
          ? "CVX Unknown"
          : ticker;
    return `<button type="button" data-profit-bridge-ticker="${ticker}" aria-pressed="${ticker === activeTicker ? "true" : "false"}">${label}</button>`;
  }).join("");
}

export function researchProfitBridgeHtml(payload, { expectedTicker = "" } = {}) {
  const wanted = String(expectedTicker || unwrap(payload)?.ticker || "").trim().toUpperCase();
  if (COMPANY_PROFIT_BRIDGE_TICKERS.includes(wanted) || unwrap(payload)?.schema_id === COMPANY_PROFIT_BRIDGE_SCHEMA) {
    return researchCompanyProfitBridgeHtml(payload, { expectedTicker: wanted });
  }
  const checked = validateProfitBridgePayload(payload, { expectedTicker });
  if (!checked.ok) {
    return `<article class="rpb-root" data-profit-bridge-status="unknown" data-profit-bridge-ticker="${escapeHtml(expectedTicker)}">
      <h3>Alphabet operating-income bridge</h3>
      <div class="rpb-tickers" role="group" aria-label="Company profit bridge securities">${tickerButtons(expectedTicker)}</div>
      <p class="rpb-unknown">${UNKNOWN}</p>
      <p class="rpb-muted">${escapeHtml(checked.reason || "Bridge evidence is unavailable.")}. Shared issuer financials. Unknown stays Unknown.</p>
    </article>`;
  }
  const data = checked.data;
  const latest = data.pairs[0];
  const scale = Math.max(
    Math.abs(latest.delta_operating_income_usd),
    Math.abs(latest.revenue_effect_usd.numerator / latest.revenue_effect_usd.denominator),
    Math.abs(latest.margin_effect_usd.numerator / latest.margin_effect_usd.denominator),
  );
  const rows = data.pairs
    .map((row) => {
      const q4 = row.unaudited_2025q4_revenue ? " · unaudited 8-K revenue" : "";
      return `<tr>
        <th scope="row">${escapeHtml(row.fiscal_period)}${escapeHtml(q4)}</th>
        <td data-label="ΔOI">${escapeHtml(row.display.delta_operating_income_usd_bn)} USD bn</td>
        <td data-label="Revenue effect">${escapeHtml(row.display.revenue_effect_usd_bn)}</td>
        <td data-label="Margin effect">${escapeHtml(row.display.margin_effect_usd_bn)}</td>
        <td data-label="Revenue YoY">${escapeHtml(row.display.yoy_revenue_pct)}%</td>
        <td data-label="OI YoY">${escapeHtml(row.display.yoy_operating_income_pct)}%</td>
        <td data-label="Margin">${escapeHtml(row.display.margin_change_bp)} bp</td>
      </tr>`;
    })
    .join("");
  return `<article class="rpb-root" data-profit-bridge-status="ok" data-profit-bridge-ticker="${escapeHtml(data.ticker)}" data-profit-bridge-class="${escapeHtml(data.identity.share_class)}">
    <h3>Alphabet operating-income bridge</h3>
    <p class="rpb-lead">${escapeHtml(data.identity.class_label)} · CIK ${escapeHtml(data.cik)}. GOOG and GOOGL share issuer financials and stay separate securities. Same fiscal quarter year-over-year. m = OI/R. ΔOI = (R1−R0)·m0 + R1·(m1−m0). Arithmetic identity only. Not causal, predictive, valuation, or alpha.</p>
    <div class="rpb-tickers" role="group" aria-label="Company profit bridge securities">
      ${tickerButtons(data.ticker)}
    </div>
    <p class="rpb-latest">Latest ${escapeHtml(latest.fiscal_period)} ΔOI ${escapeHtml(latest.display.delta_operating_income_usd_bn)} USD bn = revenue effect ${escapeHtml(latest.display.revenue_effect_usd_bn)} + margin effect ${escapeHtml(latest.display.margin_effect_usd_bn)}. Revenue ${escapeHtml(latest.display.yoy_revenue_pct)}%. Operating income ${escapeHtml(latest.display.yoy_operating_income_pct)}%. Margin ${escapeHtml(latest.display.margin_change_bp)} bp.</p>
    <div class="rpb-bars" aria-hidden="true">
      <div class="rpb-bar" data-rpb-sign="${latest.delta_operating_income_usd >= 0 ? "pos" : "neg"}"><span>ΔOI</span><i style="width:${barWidth(latest.delta_operating_income_usd, scale)}%"></i></div>
      <div class="rpb-bar" data-rpb-sign="${latest.revenue_effect_usd.numerator >= 0 ? "pos" : "neg"}"><span>Revenue effect</span><i style="width:${barWidth(latest.revenue_effect_usd.numerator / latest.revenue_effect_usd.denominator, scale)}%"></i></div>
      <div class="rpb-bar" data-rpb-sign="${latest.margin_effect_usd.numerator >= 0 ? "pos" : "neg"}"><span>Margin effect</span><i style="width:${barWidth(latest.margin_effect_usd.numerator / latest.margin_effect_usd.denominator, scale)}%"></i></div>
    </div>
    <div class="rpb-table-wrap" tabindex="0">
      <table class="rpb-table">
        <caption>Eight same-fiscal-quarter YoY bridges. Display rounding half-even: ΔOI 3 dp USD bn, effects 5 dp USD bn, growth 3 dp percent, margin 2 dp bp. Raw USD stays exact.</caption>
        <thead>
          <tr>
            <th scope="col">Quarter</th>
            <th scope="col">ΔOI</th>
            <th scope="col">Revenue effect</th>
            <th scope="col">Margin effect</th>
            <th scope="col">Revenue YoY</th>
            <th scope="col">OI YoY</th>
            <th scope="col">Margin</th>
          </tr>
        </thead>
        <tbody>${rows}</tbody>
      </table>
    </div>
    ${data.pairs.map((row) => receiptBlock(row)).join("")}
    <p class="rpb-muted">2025Q4 revenue 113.828 USD bn is the direct unaudited issuer 8-K EX-99.1 print. Recomputed digest ${escapeHtml(digestPairs(data.pairs))}. No annual or YTD substitution. Unknown stays Unknown. No promotion.</p>
  </article>`;
}

const COMPANY_ENVELOPE_OK_KEYS = Object.freeze([
  "schema_id",
  "status",
  "reason",
  "ticker",
  "as_of",
  "authorized",
  "promotion",
  "qualification",
  "causal_claim",
  "predictive_claim",
  "alpha_claim",
  "read_only",
  "research_only",
  "pit_certified",
  "cik",
  "identity",
  "source_pins",
  "rounding",
  "identity_formula",
  "net_income_substituted",
  "abspath_omitted",
  "label",
  "measured_quarters",
  "pair_count",
  "pairs",
  "payload_digest",
  "unknown_quarters",
  "caveats",
]);
const COMPANY_IDENTITY_KEYS = Object.freeze(["ticker", "cik", "entity_name"]);
const COMPANY_PIN_KEYS = Object.freeze(["asgi", "report93"]);
const COMPANY_ASGI_PIN_KEYS = Object.freeze(["sha256", "bytes", "receipt_count"]);
const COMPANY_REPORT93_KEYS = Object.freeze([
  "source_id",
  "filed_cutoff",
  "companyfacts_sha256",
  "companyfacts_bytes",
  "submissions_sha256",
  "submissions_bytes",
  "cik_map_sha256",
  "cik_map_bytes",
]);
const COMPANY_PAIR_KEYS = Object.freeze([
  "fiscal_period",
  "prior_fiscal_period",
  "current_period_end",
  "prior_period_end",
  "current_start",
  "prior_start",
  "current_days",
  "prior_days",
  "cutoff",
  "revenue_current_usd",
  "revenue_prior_usd",
  "operating_income_current_usd",
  "operating_income_prior_usd",
  "margin_prior",
  "margin_current",
  "delta_operating_income_usd",
  "revenue_effect_usd",
  "margin_effect_usd",
  "identity",
  "yoy_revenue_pct",
  "yoy_operating_income_pct",
  "margin_change_bp",
  "display",
  "current_revenue_derived",
  "current_operating_income_derived",
  "prior_revenue_derived",
  "prior_operating_income_derived",
  "receipts",
]);
const COMPANY_RECEIPT_KEYS = Object.freeze([
  "accession",
  "accepted_at",
  "filed",
  "concept",
  "unit",
  "value",
  "form",
  "derived",
  "derivation",
  "source",
  "start",
  "end",
  "rounding_residual_raw",
  "alternate_raw",
  "components",
]);
const COMPANY_COMPONENT_KEYS = Object.freeze(["accession", "accepted_at", "filed", "concept", "unit", "value"]);
const COMPANY_UNKNOWN_QUARTER_KEYS = Object.freeze([
  "fiscal_period",
  "start",
  "end",
  "revenue_status",
  "revenue_reason",
  "operating_income_status",
  "operating_income_reason",
]);

function companyReceiptOk(item) {
  if (!exactKeys(item, COMPANY_RECEIPT_KEYS)) return false;
  if (typeof item.accession !== "string" || !item.accession) return false;
  if (typeof item.accepted_at !== "string" || !item.accepted_at) return false;
  if (typeof item.filed !== "string" || !item.filed) return false;
  if (typeof item.concept !== "string" || !item.concept) return false;
  if (item.unit !== "USD" || !safeInt(item.value)) return false;
  if (typeof item.derived !== "boolean") return false;
  if (!Array.isArray(item.components)) return false;
  if (item.derived && item.components.length === 0) return false;
  if (!item.derived && item.components.length !== 0) return false;
  return item.components.every(
    (component) =>
      exactKeys(component, COMPANY_COMPONENT_KEYS) &&
      typeof component.accession === "string" &&
      component.accession &&
      typeof component.accepted_at === "string" &&
      component.accepted_at &&
      typeof component.filed === "string" &&
      component.filed &&
      typeof component.concept === "string" &&
      component.concept &&
      component.unit === "USD" &&
      (component.value == null || safeInt(component.value)),
  );
}

export function validateCompanyProfitBridgePayload(payload, { expectedTicker = "" } = {}) {
  const data = unwrap(payload);
  if (!data || typeof data !== "object" || Array.isArray(data)) return { ok: false, reason: "unavailable" };
  if (!exactKeys(data, COMPANY_ENVELOPE_OK_KEYS)) return { ok: false, reason: "schema_mismatch" };
  if (data.schema_id !== COMPANY_PROFIT_BRIDGE_SCHEMA) return { ok: false, reason: "schema_mismatch" };
  if (data.authorized !== true) return { ok: false, reason: "unauthorized" };
  if (data.as_of !== PROFIT_BRIDGE_AS_OF) return { ok: false, reason: "cutoff_mismatch" };
  if (
    data.promotion !== false ||
    data.qualification !== false ||
    data.causal_claim !== false ||
    data.predictive_claim !== false ||
    data.alpha_claim !== false ||
    data.read_only !== true ||
    data.research_only !== true ||
    data.pit_certified !== false ||
    data.net_income_substituted !== false ||
    data.abspath_omitted !== true
  ) {
    return { ok: false, reason: "claim" };
  }
  const ticker = typeof data.ticker === "string" ? data.ticker : "";
  if (!COMPANY_PROFIT_BRIDGE_TICKERS.includes(ticker)) return { ok: false, reason: "ticker_not_reviewed" };
  if (expectedTicker && ticker !== String(expectedTicker).trim().toUpperCase()) return { ok: false, reason: "ticker_mismatch" };
  const pinned = COMPANY_PROFIT_BRIDGE_CANONICAL[ticker];
  if (!pinned) return { ok: false, reason: "ticker_not_reviewed" };
  if (!exactKeys(data.identity, COMPANY_IDENTITY_KEYS) || !deepEqual(data.identity, pinned.identity)) {
    return { ok: false, reason: "issuer_mismatch" };
  }
  if (data.cik !== pinned.cik || data.identity.cik !== pinned.cik) return { ok: false, reason: "issuer_mismatch" };
  if (
    !exactKeys(data.source_pins, COMPANY_PIN_KEYS) ||
    !exactKeys(data.source_pins.asgi, COMPANY_ASGI_PIN_KEYS) ||
    !exactKeys(data.source_pins.report93, COMPANY_REPORT93_KEYS) ||
    !deepEqual(data.source_pins, pinned.source_pins)
  ) {
    return { ok: false, reason: "source_mismatch" };
  }
  if (!exactKeys(data.rounding, ROUNDING_KEYS) || !deepEqual(data.rounding, pinned.rounding)) {
    return { ok: false, reason: "rounding_mismatch" };
  }
  if (ticker === "CVX") {
    if (data.status !== "unknown" || data.reason !== "alias_same_period_conflict") return { ok: false, reason: "unknown_mismatch" };
    if (data.pair_count !== 0 || data.measured_quarters !== 0 || data.payload_digest !== null) {
      return { ok: false, reason: "unknown_mismatch" };
    }
    if (!Array.isArray(data.pairs) || data.pairs.length !== 0) return { ok: false, reason: "unknown_mismatch" };
    if (!Array.isArray(data.unknown_quarters) || data.unknown_quarters.length !== 12) {
      return { ok: false, reason: "unknown_mismatch" };
    }
    if (!data.unknown_quarters.every((row) => exactKeys(row, COMPANY_UNKNOWN_QUARTER_KEYS))) {
      return { ok: false, reason: "unknown_mismatch" };
    }
    if (!deepEqual(data, pinned)) return { ok: false, reason: "canonical_mismatch" };
    return { ok: true, reason: null, data: pinned, unknown: true };
  }
  if (data.status !== "ok" || data.reason !== null) return { ok: false, reason: data.reason || "unavailable" };
  if (!safeInt(data.measured_quarters) || data.measured_quarters !== 12 || !safeInt(data.pair_count) || data.pair_count !== 8) {
    return { ok: false, reason: "pair_count" };
  }
  if (!Array.isArray(data.pairs) || data.pairs.length !== 8) return { ok: false, reason: "pair_count" };
  if (!Array.isArray(data.unknown_quarters) || data.unknown_quarters.length !== 0) return { ok: false, reason: "schema_mismatch" };
  if (!Array.isArray(data.caveats) || data.caveats.length !== pinned.caveats.length) return { ok: false, reason: "schema_mismatch" };
  for (let i = 0; i < data.pairs.length; i += 1) {
    const row = data.pairs[i];
    const canon = pinned.pairs[i];
    if (!exactKeys(row, COMPANY_PAIR_KEYS) || row.fiscal_period !== canon.fiscal_period) return { ok: false, reason: "pair_order" };
    if (
      row.current_period_end !== canon.current_period_end ||
      row.prior_period_end !== canon.prior_period_end ||
      row.current_start !== canon.current_start ||
      row.prior_start !== canon.prior_start ||
      row.cutoff !== PROFIT_BRIDGE_AS_OF ||
      row.current_days !== 91 ||
      row.prior_days !== 91
    ) {
      return { ok: false, reason: "date_mismatch" };
    }
    if (!exactKeys(row.margin_prior, RATIONAL_KEYS) || !exactKeys(row.margin_current, RATIONAL_KEYS)) {
      return { ok: false, reason: "margin_mismatch" };
    }
    if (!exactKeys(row.revenue_effect_usd, RATIONAL_KEYS) || !exactKeys(row.margin_effect_usd, RATIONAL_KEYS)) {
      return { ok: false, reason: "identity_mismatch" };
    }
    if (!exactKeys(row.display, DISPLAY_KEYS) || !exactKeys(row.receipts, RECEIPT_SET_KEYS)) {
      return { ok: false, reason: "schema_mismatch" };
    }
    const computed = recomputeRow(row);
    if (!computed) return { ok: false, reason: "identity_mismatch" };
    if (row.delta_operating_income_usd !== computed.delta) return { ok: false, reason: "delta_mismatch" };
    if (
      row.revenue_effect_usd.numerator !== computed.revenueEffect.numerator ||
      row.revenue_effect_usd.denominator !== computed.revenueEffect.denominator
    ) {
      return { ok: false, reason: "revenue_effect_mismatch" };
    }
    if (
      row.margin_effect_usd.numerator !== computed.marginEffect.numerator ||
      row.margin_effect_usd.denominator !== computed.marginEffect.denominator
    ) {
      return { ok: false, reason: "margin_effect_mismatch" };
    }
    if (
      row.margin_prior.numerator !== computed.m0.numerator ||
      row.margin_prior.denominator !== computed.m0.denominator ||
      row.margin_current.numerator !== computed.m1.numerator ||
      row.margin_current.denominator !== computed.m1.denominator
    ) {
      return { ok: false, reason: "margin_mismatch" };
    }
    if (
      row.yoy_revenue_pct !== computed.yoy_revenue_pct ||
      row.yoy_operating_income_pct !== computed.yoy_operating_income_pct ||
      row.margin_change_bp !== computed.margin_change_bp ||
      !deepEqual(row.display, computed.display)
    ) {
      return { ok: false, reason: "display_mismatch" };
    }
    for (const key of RECEIPT_SET_KEYS) {
      const list = row.receipts[key];
      if (!Array.isArray(list) || list.length === 0 || !list.every(companyReceiptOk)) {
        return { ok: false, reason: "receipt_mismatch" };
      }
      if (!deepEqual(list, canon.receipts[key])) return { ok: false, reason: "receipt_mismatch" };
    }
  }
  const recomputedDigest = digestPairs(data.pairs);
  if (recomputedDigest !== pinned.payload_digest) return { ok: false, reason: "digest_mismatch" };
  if (data.payload_digest !== recomputedDigest) return { ok: false, reason: "digest_mismatch" };
  if (!deepEqual(data, pinned)) return { ok: false, reason: "canonical_mismatch" };
  return { ok: true, reason: null, data: pinned, unknown: false };
}

function companyReceiptList(list) {
  return `<ul>${list
    .map((item) => {
      const derived = item.derived ? " · derived" : " · original";
      const components = item.components.length
        ? `<ul>${item.components
            .map(
              (component) =>
                `<li>Component accession ${escapeHtml(component.accession)} · accepted ${escapeHtml(component.accepted_at)} · filed ${escapeHtml(component.filed)} · ${escapeHtml(component.concept)}${component.value == null ? "" : ` · raw ${escapeHtml(String(component.value))} USD`}</li>`,
            )
            .join("")}</ul>`
        : "";
      return `<li>Accession ${escapeHtml(item.accession)} · accepted ${escapeHtml(item.accepted_at)} · filed ${escapeHtml(item.filed)} · ${escapeHtml(item.concept)} · raw ${escapeHtml(String(item.value))} USD${derived}${components}</li>`;
    })
    .join("")}</ul>`;
}

function companyReceiptBlock(row) {
  return `<details class="rpb-receipts">
      <summary>Source receipts for ${escapeHtml(row.fiscal_period)}</summary>
      <p>Current ${escapeHtml(row.current_period_end)} revenue</p>${companyReceiptList(row.receipts.current_revenue)}
      <p>Current ${escapeHtml(row.current_period_end)} operating income</p>${companyReceiptList(row.receipts.current_operating_income)}
      <p>Prior ${escapeHtml(row.prior_period_end)} revenue</p>${companyReceiptList(row.receipts.prior_revenue)}
      <p>Prior ${escapeHtml(row.prior_period_end)} operating income</p>${companyReceiptList(row.receipts.prior_operating_income)}
    </details>`;
}

function researchCompanyProfitBridgeHtml(payload, { expectedTicker = "" } = {}) {
  const checked = validateCompanyProfitBridgePayload(payload, { expectedTicker });
  if (!checked.ok) {
    return `<article class="rpb-root" data-profit-bridge-status="unknown" data-profit-bridge-ticker="${escapeHtml(expectedTicker)}">
      <h3>Company operating-income bridge</h3>
      <div class="rpb-tickers" role="group" aria-label="Company profit bridge securities">${tickerButtons(expectedTicker)}</div>
      <p class="rpb-unknown">${UNKNOWN}</p>
      <p class="rpb-muted">${escapeHtml(checked.reason || "Bridge evidence is unavailable.")}. Unknown stays Unknown. Net income is not substituted.</p>
    </article>`;
  }
  const data = checked.data;
  if (checked.unknown) {
    const reasons = data.unknown_quarters
      .map(
        (row) =>
          `<li>${escapeHtml(row.fiscal_period)} ${escapeHtml(row.start)} to ${escapeHtml(row.end)} · revenue ${escapeHtml(row.revenue_reason)} · operating income ${escapeHtml(row.operating_income_reason)}</li>`,
      )
      .join("");
    return `<article class="rpb-root" data-profit-bridge-status="unknown" data-profit-bridge-ticker="CVX">
      <h3>Company operating-income bridge</h3>
      <p class="rpb-lead">${escapeHtml(data.identity.entity_name)} · CIK ${escapeHtml(data.cik)}. Same fiscal quarter year-over-year. Unknown stays Unknown. Net income is not substituted. Not causal, predictive, valuation, or alpha.</p>
      <div class="rpb-tickers" role="group" aria-label="Company profit bridge securities">${tickerButtons("CVX")}</div>
      <p class="rpb-unknown">${UNKNOWN}</p>
      <p class="rpb-muted">CVX revenue aliases conflict in the same period. Operating income original quarterly facts are unavailable. Q4 derivation is unavailable.</p>
      <ul>${reasons}</ul>
    </article>`;
  }
  const latest = data.pairs[0];
  const scale = Math.max(
    Math.abs(latest.delta_operating_income_usd),
    Math.abs(latest.revenue_effect_usd.numerator / latest.revenue_effect_usd.denominator),
    Math.abs(latest.margin_effect_usd.numerator / latest.margin_effect_usd.denominator),
  );
  const rows = data.pairs
    .map((row) => {
      const derived = row.current_revenue_derived || row.current_operating_income_derived ? " · derived Q4" : "";
      return `<tr>
        <th scope="row">${escapeHtml(row.fiscal_period)}${escapeHtml(derived)}</th>
        <td data-label="ΔOI">${escapeHtml(row.display.delta_operating_income_usd_bn)} USD bn</td>
        <td data-label="Revenue effect">${escapeHtml(row.display.revenue_effect_usd_bn)}</td>
        <td data-label="Margin effect">${escapeHtml(row.display.margin_effect_usd_bn)}</td>
        <td data-label="Revenue YoY">${escapeHtml(row.display.yoy_revenue_pct)}%</td>
        <td data-label="OI YoY">${escapeHtml(row.display.yoy_operating_income_pct)}%</td>
        <td data-label="Margin">${escapeHtml(row.display.margin_change_bp)} bp</td>
      </tr>`;
    })
    .join("");
  return `<article class="rpb-root" data-profit-bridge-status="ok" data-profit-bridge-ticker="${escapeHtml(data.ticker)}" data-profit-bridge-class="${escapeHtml(data.identity.entity_name)}">
    <h3>Company operating-income bridge</h3>
    <p class="rpb-lead">${escapeHtml(data.identity.entity_name)} · CIK ${escapeHtml(data.cik)}. Same fiscal quarter year-over-year. 91-day quarters. m = OI/R. ΔOI = (R1−R0)·m0 + R1·(m1−m0). Arithmetic identity only. Not causal, predictive, valuation, or alpha.</p>
    <div class="rpb-tickers" role="group" aria-label="Company profit bridge securities">${tickerButtons(data.ticker)}</div>
    <p class="rpb-latest">Latest ${escapeHtml(latest.fiscal_period)} ΔOI ${escapeHtml(latest.display.delta_operating_income_usd_bn)} USD bn = revenue effect ${escapeHtml(latest.display.revenue_effect_usd_bn)} + margin effect ${escapeHtml(latest.display.margin_effect_usd_bn)}. Revenue ${escapeHtml(latest.display.yoy_revenue_pct)}%. Operating income ${escapeHtml(latest.display.yoy_operating_income_pct)}%. Margin ${escapeHtml(latest.display.margin_change_bp)} bp.</p>
    <div class="rpb-bars" aria-hidden="true">
      <div class="rpb-bar" data-rpb-sign="${latest.delta_operating_income_usd >= 0 ? "pos" : "neg"}"><span>ΔOI</span><i style="width:${barWidth(latest.delta_operating_income_usd, scale)}%"></i></div>
      <div class="rpb-bar" data-rpb-sign="${latest.revenue_effect_usd.numerator >= 0 ? "pos" : "neg"}"><span>Revenue effect</span><i style="width:${barWidth(latest.revenue_effect_usd.numerator / latest.revenue_effect_usd.denominator, scale)}%"></i></div>
      <div class="rpb-bar" data-rpb-sign="${latest.margin_effect_usd.numerator >= 0 ? "pos" : "neg"}"><span>Margin effect</span><i style="width:${barWidth(latest.margin_effect_usd.numerator / latest.margin_effect_usd.denominator, scale)}%"></i></div>
    </div>
    <div class="rpb-table-wrap" tabindex="0">
      <table class="rpb-table">
        <caption>Eight same-fiscal-quarter YoY bridges. Display rounding half-even: ΔOI 3 dp USD bn, effects 5 dp USD bn, growth 3 dp percent, margin 2 dp bp. Raw USD stays exact.</caption>
        <thead>
          <tr>
            <th scope="col">Quarter</th>
            <th scope="col">ΔOI</th>
            <th scope="col">Revenue effect</th>
            <th scope="col">Margin effect</th>
            <th scope="col">Revenue YoY</th>
            <th scope="col">OI YoY</th>
            <th scope="col">Margin</th>
          </tr>
        </thead>
        <tbody>${rows}</tbody>
      </table>
    </div>
    ${data.pairs.map((row) => companyReceiptBlock(row)).join("")}
    <p class="rpb-muted">Recomputed digest ${escapeHtml(digestPairs(data.pairs))}. No annual or YTD substitution. Unknown stays Unknown. No promotion.</p>
  </article>`;
}

export function bindProfitBridge(root, { onTicker } = {}) {
  root.querySelectorAll("button[data-profit-bridge-ticker]").forEach((button) => {
    button.addEventListener("click", (event) => {
      event.stopPropagation();
      const ticker = button.getAttribute("data-profit-bridge-ticker") || "";
      if (typeof onTicker === "function") onTicker(ticker);
    });
  });
}
