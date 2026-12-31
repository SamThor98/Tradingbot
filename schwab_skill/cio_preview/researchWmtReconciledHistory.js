/**
 * Isolated WMT Total revenues reconciliation renderer.
 * Pure HTML. No fetch, no fabricated filings, no orders, no fallback ticker.
 *
 * Later host integration (do not call from this file):
 *   import { researchWmtReconciledHistoryHtml } from "./researchWmtReconciledHistory.js";
 *   host.innerHTML = researchWmtReconciledHistoryHtml(payload, { expectedTicker: "WMT" });
 *
 * Expected payload: report115 out/wmt_reconciled_result.json
 * schema_id research_company_operating_history_v1
 * source_profile wmt_reconciled_quarantine
 * authorization canonical_quarantine
 * audience operator
 *
 * This module is not the production 3-name Company History renderer
 * and does not loosen the eight-name candidate renderer.
 * WMT revenue is consolidated Total revenues, not Net sales.
 * Historical quarters are not a backtest and not alpha.
 */

export const WMT_RECONCILED_SCHEMA_ID = "research_company_operating_history_v1";
export const WMT_RECONCILED_FIXED_AS_OF = "2026-12-29";
export const WMT_RECONCILED_SOURCE_PROFILE = "wmt_reconciled_quarantine";
export const WMT_RECONCILED_AUTHORIZATION = "canonical_quarantine";
export const WMT_RECONCILED_AUDIENCE = "operator";
export const WMT_RECONCILED_HEADING = "WMT Reconciled Operating History";
export const WMT_RECONCILED_TICKER = "WMT";
export const WMT_RECONCILED_MAPPING_CAPTION = "Total revenues";
export const WMT_RECONCILED_MAPPING_TAG = "Revenues";
export const REPORT115_ADAPTER_SHA256 = "16531eacce5f616ef652f313988443b163d7a10765bc04dde05f4273a2e31289";
export const REPORT115_RESULT_SHA256 = "2d57d132a7600831c520d0d265e226a5d839eeb14a426dd1a19fe6039dc8130b";
export const WMT_RECONCILED_INTEGRATION = Object.freeze({
  mounted: false,
  autoFetch: false,
  fallbackTicker: "",
  allowlist: Object.freeze(["WMT"]),
  productionThreeNamePathUnchanged: true,
  candidateEightNamePathUnchanged: true,
});

const UNKNOWN = "Unknown";
const USD_MILLIONS_TOLERANCE = 1e-9;
const DATE_RE = /^\d{4}-\d{2}-\d{2}$/;
const ACCEPTANCE_RE = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z$/;
const ACCESSION_RE = /^\d{10}-\d{2}-\d{6}$/;
const SHA256_RE = /^[0-9a-f]{64}$/;
const FISCAL_PERIODS = Object.freeze(["Q1", "Q2", "Q3", "Q4"]);
const DRIVER_COLUMNS = Object.freeze([
  ["revenue", "Total revenues"],
  ["operating_income", "Operating income"],
  ["operating_margin", "Operating margin"],
  ["net_income", "Net income"],
  ["operating_cash_flow", "Operating cash flow"],
  ["capex", "Capex"],
]);
const MONEY_KEYS = Object.freeze(["revenue", "operating_income", "net_income", "operating_cash_flow", "capex"]);
const REVIEWED_PINS = Object.freeze({
  cik: "0000104169",
  sec_name: "Walmart Inc.",
  how: "symbol+name",
  status: "ok",
  reason: null,
  receipt_count: 78,
  base_receipt_count: 60,
  new_receipt_count: 18,
  identity_sha256: "98e3b361d9bbd48e2694b66225e34c5d2a93a53092ec244ca7262fda92794844",
  quarters_sha256: "0798d84f7b6fdd68e8b39093a7f4269fc0676b65a87a1cee85888fbafe7b148a",
  receipts_sha256: "17913f88e6b1fc509c9d8beff8e5dbe5eac3d6885a32b8012a7baac12a656b9c",
  base_receipts_sha256: "75fec1c53e39c82f8f82b98736dc818002a2c129165dc197007cb3fdae8c9b99",
  new_receipts_sha256: "a93294b218d3a3b8a479e26905b9a29cc4be3aa2fdb818c4466805a3206fc09d",
  history_sha256: "0233ebd1a634b3bd2f986d358bd90b3076ecddb5368eec6d96dd2490d4191e83",
  history_bytes: 128490,
  history_relpath: "out/wmt_validated_history.json",
  report111_adapter_sha256: "fd80ed7fe7c685c4c906a6d594d97439812a446ab57b693c7eb35ea86868e565",
  report111_adapter_bytes: 40934,
  report112_manifest_sha256: "b2b2d007422e6e7d67e6706d5ecf71e9d9885d2a15588d079da2d818477b0ee3",
  report112_manifest_bytes: 14666,
  latest_revenue_raw: 188835000000,
  latest_operating_income_raw: 7770000000,
  latest_operating_margin_raw: "0.0411470331",
});
const STANDING_LIMITS = Object.freeze([
  "Latest-vintage SEC companyfacts archive is not a certified point-in-time dataset.",
  "Ticker-to-CIK identity is the latest-known compact map, not a historical point-in-time identity.",
  "This renderer serves only WMT after issuer-face Total revenues reconciliation.",
  "WMT revenue is original consolidated Total revenues tagged us-gaap:Revenues, not Net sales.",
  "Q4 Total revenues are annual minus the first three 3-month Total revenues.",
  "Missing values stay unknown. Missing is not zero.",
  "No vendor consensus, price recommendation, tradable valuation, or alpha claim.",
  "This renderer is not mounted on the current production or preview routes.",
]);

function escapeHtml(value) {
  return String(value)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function isPlainObject(value) {
  return Boolean(value) && typeof value === "object" && !Array.isArray(value);
}

function measuredDate(value) {
  if (typeof value !== "string" || !DATE_RE.test(value)) return "";
  const parsed = Date.parse(`${value}T00:00:00Z`);
  if (!Number.isFinite(parsed)) return "";
  return new Date(parsed).toISOString().slice(0, 10) === value ? value : "";
}

function measuredAcceptance(value) {
  return typeof value === "string" && ACCEPTANCE_RE.test(value) ? value : "";
}

function accessionOk(value) {
  return typeof value === "string" && ACCESSION_RE.test(value);
}

function measuredNumber(value) {
  if (typeof value === "number" && Number.isFinite(value)) return value;
  if (typeof value === "string" && value.trim() !== "" && Number.isFinite(Number(value))) return Number(value);
  return null;
}

function formatMeasured(value, digits = 0) {
  if (typeof value !== "number" || !Number.isFinite(value)) return UNKNOWN;
  return value.toLocaleString("en-US", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
}

function displayText(value, fallback = UNKNOWN) {
  if (value == null || value === "") return fallback;
  return String(value);
}

function html(value, fallback = UNKNOWN) {
  return escapeHtml(displayText(value, fallback));
}

function aliasesMatch(row) {
  if (row.availability_date_only != null && row.availability_date_only !== "" && row.availability_date_only !== row.filed) {
    return false;
  }
  if (
    row.availability_intraday != null &&
    row.availability_intraday !== "" &&
    row.accepted_at &&
    row.availability_intraday !== row.accepted_at
  ) {
    return false;
  }
  return true;
}

function closed(reason, status = "unavailable") {
  return { ok: false, status, reason };
}

function nextDay(iso) {
  const parsed = Date.parse(`${iso}T00:00:00Z`);
  if (!Number.isFinite(parsed)) return "";
  return new Date(parsed + 86400000).toISOString().slice(0, 10);
}

function previousFiscal(fy, fp) {
  if (fp === "Q1") return { fy: fy - 1, fp: "Q4" };
  if (fp === "Q2") return { fy, fp: "Q1" };
  if (fp === "Q3") return { fy, fp: "Q2" };
  if (fp === "Q4") return { fy, fp: "Q3" };
  return null;
}

function canonicalJson(value) {
  if (value === null || typeof value !== "object") return JSON.stringify(value);
  if (Array.isArray(value)) return `[${value.map((item) => canonicalJson(item)).join(",")}]`;
  const keys = Object.keys(value).sort();
  return `{${keys.map((key) => `${JSON.stringify(key)}:${canonicalJson(value[key])}`).join(",")}}`;
}

function rotr(value, bits) {
  return (value >>> bits) | (value << (32 - bits));
}

function sha256Hex(text) {
  const bytes = new TextEncoder().encode(text);
  const bitLen = bytes.length * 8;
  const withPad = new Uint8Array(((bytes.length + 9 + 63) >> 6) << 6);
  withPad.set(bytes);
  withPad[bytes.length] = 0x80;
  const view = new DataView(withPad.buffer);
  view.setUint32(withPad.length - 4, bitLen >>> 0);
  view.setUint32(withPad.length - 8, Math.floor(bitLen / 0x100000000));
  const k = [
    0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5, 0xd807aa98,
    0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174, 0xe49b69c1, 0xefbe4786,
    0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da, 0x983e5152, 0xa831c66d, 0xb00327c8,
    0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967, 0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13,
    0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85, 0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819,
    0xd6990624, 0xf40e3585, 0x106aa070, 0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a,
    0x5b9cca4f, 0x682e6ff3, 0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7,
    0xc67178f2,
  ];
  let h0 = 0x6a09e667;
  let h1 = 0xbb67ae85;
  let h2 = 0x3c6ef372;
  let h3 = 0xa54ff53a;
  let h4 = 0x510e527f;
  let h5 = 0x9b05688c;
  let h6 = 0x1f83d9ab;
  let h7 = 0x5be0cd19;
  const w = new Uint32Array(64);
  for (let offset = 0; offset < withPad.length; offset += 64) {
    for (let i = 0; i < 16; i += 1) w[i] = view.getUint32(offset + i * 4);
    for (let i = 16; i < 64; i += 1) {
      const s0 = rotr(w[i - 15], 7) ^ rotr(w[i - 15], 18) ^ (w[i - 15] >>> 3);
      const s1 = rotr(w[i - 2], 17) ^ rotr(w[i - 2], 19) ^ (w[i - 2] >>> 10);
      w[i] = (w[i - 16] + s0 + w[i - 7] + s1) >>> 0;
    }
    let a = h0;
    let b = h1;
    let c = h2;
    let d = h3;
    let e = h4;
    let f = h5;
    let g = h6;
    let h = h7;
    for (let i = 0; i < 64; i += 1) {
      const S1 = rotr(e, 6) ^ rotr(e, 11) ^ rotr(e, 25);
      const ch = (e & f) ^ (~e & g);
      const temp1 = (h + S1 + ch + k[i] + w[i]) >>> 0;
      const S0 = rotr(a, 2) ^ rotr(a, 13) ^ rotr(a, 22);
      const maj = (a & b) ^ (a & c) ^ (b & c);
      const temp2 = (S0 + maj) >>> 0;
      h = g;
      g = f;
      f = e;
      e = (d + temp1) >>> 0;
      d = c;
      c = b;
      b = a;
      a = (temp1 + temp2) >>> 0;
    }
    h0 = (h0 + a) >>> 0;
    h1 = (h1 + b) >>> 0;
    h2 = (h2 + c) >>> 0;
    h3 = (h3 + d) >>> 0;
    h4 = (h4 + e) >>> 0;
    h5 = (h5 + f) >>> 0;
    h6 = (h6 + g) >>> 0;
    h7 = (h7 + h) >>> 0;
  }
  return [h0, h1, h2, h3, h4, h5, h6, h7].map((item) => item.toString(16).padStart(8, "0")).join("");
}

export function canonicalWmtReconciledDigest(value) {
  return sha256Hex(canonicalJson(value));
}

function clocksOnOrBeforeCutoff(filed, accepted, asOf) {
  if (!measuredDate(filed) || filed > asOf) return false;
  const clock = measuredAcceptance(accepted);
  if (!clock) return false;
  return clock.slice(0, 10) <= asOf;
}

function formCompatible(fieldForm, receiptForm) {
  if (typeof fieldForm !== "string" || !fieldForm || typeof receiptForm !== "string" || !receiptForm) return false;
  if (fieldForm === receiptForm) return true;
  if (receiptForm === "10-K+10-Q" && (fieldForm === "10-Q" || fieldForm === "10-K")) return true;
  return fieldForm === "10-K+10-Q" && (receiptForm === "10-Q" || receiptForm === "10-K");
}

function receiptPeriod(row) {
  return measuredDate(row.end) || measuredDate(row.period_end);
}

function jsUsdRaw(field) {
  if (!isPlainObject(field) || field.status !== "measured") return null;
  if (field.raw_unit !== "USD") return null;
  if (typeof field.raw !== "number" || !Number.isFinite(field.raw)) return null;
  return field.raw;
}

function usdMillionsMatch(field, raw) {
  const millions = measuredNumber(field.usd_millions);
  if (millions == null) return false;
  return Math.abs(millions - raw / 1e6) <= USD_MILLIONS_TOLERANCE;
}

function matchingReceipts(receipts, accn, tag, filed, accepted) {
  if (!Array.isArray(receipts)) return [];
  return receipts.filter(
    (row) =>
      isPlainObject(row) &&
      row.accn === accn &&
      row.tag === tag &&
      row.filed === filed &&
      row.accepted_at === accepted,
  );
}

function provenanceEligible(provenance) {
  if (provenance.pit_eligible === true || provenance.backtest_eligible === true) return false;
  if (provenance.pit_certified === true) return false;
  return true;
}

function provenancePeriodOk(provenance, quarter) {
  if (provenance.start && (!measuredDate(provenance.start) || provenance.start !== quarter.start)) return false;
  if (provenance.end && (!measuredDate(provenance.end) || provenance.end !== quarter.end)) return false;
  if (provenance.fy != null && provenance.fy !== quarter.fiscal_year) return false;
  if (provenance.fp != null && provenance.fp !== quarter.fiscal_period) return false;
  return true;
}

function receiptDisplayable(row, asOf) {
  if (!isPlainObject(row)) return false;
  if (!clocksOnOrBeforeCutoff(row.filed, row.accepted_at, asOf)) return false;
  if (!aliasesMatch(row)) return false;
  if (row.period_end && !measuredDate(row.period_end) && !measuredDate(row.end)) return false;
  if (row.end && !measuredDate(row.end)) return false;
  if ((row.period_end && row.period_end > asOf) || (row.end && row.end > asOf)) return false;
  if (row.pit_eligible !== false || row.backtest_eligible !== false) return false;
  if (row.availability_basis !== "intraday_acceptance") return false;
  return true;
}

function legReceiptOk(receipts, accn, tag, filed, accepted, form, asOf) {
  if (!accessionOk(accn) || typeof tag !== "string" || !tag) return false;
  if (tag === "SalesRevenueNet" || tag === "NetSales") return false;
  if (!clocksOnOrBeforeCutoff(filed, accepted, asOf)) return false;
  const hits = matchingReceipts(receipts, accn, tag, filed, accepted);
  if (!hits.length) return false;
  return hits.some((row) => formCompatible(form || row.form, row.form) && receiptDisplayable(row, asOf));
}

function derivedLegsOk(provenance, asOf, receipts) {
  const accns = Array.isArray(provenance.component_accessions) ? provenance.component_accessions : [];
  const tags = Array.isArray(provenance.component_tags) ? provenance.component_tags : [];
  const filed = Array.isArray(provenance.component_filed) ? provenance.component_filed : [];
  const accepted = Array.isArray(provenance.component_accepted_at) ? provenance.component_accepted_at : [];
  if (accns.length < 2 || accns.length !== tags.length || accns.length !== filed.length || accns.length !== accepted.length) {
    return false;
  }
  return accns.every((accn, index) =>
    legReceiptOk(receipts, accn, tags[index], filed[index], accepted[index], provenance.form, asOf),
  );
}

function fieldReceiptCrossmatchOk(field, kind, quarter, receipts, asOf) {
  const provenance = field.provenance;
  if (kind === "operating_margin") {
    if (provenance.mapping_caption !== WMT_RECONCILED_MAPPING_CAPTION) return false;
    if (provenance.denominator_tag !== WMT_RECONCILED_MAPPING_TAG) return false;
    if (provenance.numerator_tag !== "OperatingIncomeLoss") return false;
    if (provenance.formula !== "OperatingIncomeLoss/TotalRevenues") return false;
    return (
      legReceiptOk(receipts, provenance.accn, provenance.numerator_tag, provenance.filed, provenance.accepted_at, provenance.form, asOf) &&
      legReceiptOk(receipts, provenance.accn, provenance.denominator_tag, provenance.filed, provenance.accepted_at, provenance.form, asOf)
    );
  }
  if (kind === "revenue") {
    if (provenance.mapping_caption !== WMT_RECONCILED_MAPPING_CAPTION) return false;
    if (provenance.tag !== WMT_RECONCILED_MAPPING_TAG) return false;
  }
  if (field.derived === true) {
    if (kind === "revenue") {
      if (quarter.fiscal_period !== "Q4") return false;
      if (field.derivation !== "derived_q4_annual_minus_first_three") return false;
      if ((provenance.derivation_basis || field.derivation_basis) !== "annual_minus_first_three") return false;
      if (!Array.isArray(provenance.component_accessions) || provenance.component_accessions.length < 4) return false;
    }
    return derivedLegsOk(provenance, asOf, receipts);
  }
  if (!legReceiptOk(receipts, provenance.accn, provenance.tag, provenance.filed, provenance.accepted_at, provenance.form, asOf)) {
    return false;
  }
  const hits = matchingReceipts(receipts, provenance.accn, provenance.tag, provenance.filed, provenance.accepted_at);
  return hits.some((row) => {
    if (!formCompatible(provenance.form, row.form)) return false;
    if (row.start && provenance.start && row.start === provenance.start && receiptPeriod(row) === quarter.end) {
      return true;
    }
    const period = receiptPeriod(row);
    if (period && period === quarter.end && row.derived_use !== true) {
      if (row.fp != null && row.fp !== quarter.fiscal_period) return false;
      if (row.fiscal_period != null && row.fiscal_period !== quarter.fiscal_period) return false;
      if (row.fy != null && row.fy !== quarter.fiscal_year) return false;
    }
    return true;
  });
}

function fieldDisplayable(field, asOf, kind, quarter, receipts) {
  if (!isPlainObject(field) || field.status !== "measured") return false;
  if (field.pit_eligible === true || field.backtest_eligible === true) return false;
  if (kind === "operating_margin") {
    if (field.raw_unit != null && field.raw_unit !== "decimal") return false;
    if (measuredNumber(field.raw ?? field.value) == null) return false;
  } else {
    const raw = jsUsdRaw(field);
    if (raw == null || !usdMillionsMatch(field, raw)) return false;
  }
  const provenance = isPlainObject(field.provenance) ? field.provenance : null;
  if (!provenance) return false;
  if (!provenanceEligible(provenance)) return false;
  if (!clocksOnOrBeforeCutoff(provenance.filed, provenance.accepted_at, asOf)) return false;
  if (!aliasesMatch({ ...provenance, filed: provenance.filed, accepted_at: provenance.accepted_at })) return false;
  if (!accessionOk(provenance.accn)) return false;
  if (kind !== "operating_margin" && (!provenance.tag || typeof provenance.tag !== "string")) return false;
  if (quarter && !provenancePeriodOk(provenance, quarter)) return false;
  if (receipts && quarter && !fieldReceiptCrossmatchOk(field, kind, quarter, receipts, asOf)) return false;
  return true;
}

function identityOk(identity) {
  if (!isPlainObject(identity)) return false;
  if (identity.ticker !== WMT_RECONCILED_TICKER) return false;
  if (identity.cik !== REVIEWED_PINS.cik) return false;
  if (identity.sec_name !== REVIEWED_PINS.sec_name) return false;
  if (identity.entity_name !== REVIEWED_PINS.sec_name) return false;
  if (identity.how !== REVIEWED_PINS.how) return false;
  if (identity.historical_pit !== false) return false;
  if (identity.identity_basis !== "latest_known_cik_map") return false;
  if (identity.status !== "measured") return false;
  if (canonicalWmtReconciledDigest(identity) !== REVIEWED_PINS.identity_sha256) return false;
  return true;
}

function signedProvenanceOk(provenance) {
  if (!isPlainObject(provenance)) return false;
  if (provenance.abspath_omitted !== true) return false;
  if (provenance.source_id !== "wmt_reconciled_quarantine") return false;
  if (provenance.filed_cutoff !== WMT_RECONCILED_FIXED_AS_OF) return false;
  if (provenance.pit_eligible !== false || provenance.backtest_eligible !== false) return false;
  if (provenance.later_restatement_leakage !== false) return false;
  if (provenance.recomputed_from_raw !== true || provenance.trusted_supplied_values !== false) return false;
  if (provenance.report111_review !== "pinned_shard_output") return false;
  if (provenance.report112_review !== "independent_original_filing_receipts") return false;
  const history = provenance.reviewed_history;
  if (!isPlainObject(history)) return false;
  if (history.sha256 !== REVIEWED_PINS.history_sha256 || history.bytes !== REVIEWED_PINS.history_bytes) return false;
  if (history.relpath !== REVIEWED_PINS.history_relpath || history.abspath_omitted !== true) return false;
  if (!SHA256_RE.test(String(history.sha256 || ""))) return false;
  const adapter = provenance.report111_adapter;
  const manifest = provenance.report112_manifest;
  if (!isPlainObject(adapter) || !isPlainObject(manifest)) return false;
  if (adapter.sha256 !== REVIEWED_PINS.report111_adapter_sha256 || adapter.bytes !== REVIEWED_PINS.report111_adapter_bytes) {
    return false;
  }
  if (manifest.sha256 !== REVIEWED_PINS.report112_manifest_sha256 || manifest.bytes !== REVIEWED_PINS.report112_manifest_bytes) {
    return false;
  }
  if (manifest.filing_count !== 19) return false;
  if (adapter.abspath_omitted !== true || manifest.abspath_omitted !== true) return false;
  return true;
}

function quarterWindowOk(quarters) {
  if (!Array.isArray(quarters) || quarters.length !== 12) return false;
  const seenEnd = new Set();
  const seenPeriod = new Set();
  for (let index = 0; index < quarters.length; index += 1) {
    const row = quarters[index];
    if (!isPlainObject(row)) return false;
    if (!measuredDate(row.start) || !measuredDate(row.end)) return false;
    if (row.start >= row.end) return false;
    if (row.end > WMT_RECONCILED_FIXED_AS_OF) return false;
    if (!FISCAL_PERIODS.includes(row.fiscal_period) || !Number.isInteger(row.fiscal_year)) return false;
    const periodKey = `${row.fiscal_year}|${row.fiscal_period}`;
    if (seenEnd.has(row.end) || seenPeriod.has(periodKey)) return false;
    seenEnd.add(row.end);
    seenPeriod.add(periodKey);
    if (index > 0) {
      const newer = quarters[index - 1];
      if (row.end >= newer.end) return false;
      if (newer.start !== nextDay(row.end)) return false;
      const expected = previousFiscal(newer.fiscal_year, newer.fiscal_period);
      if (!expected || row.fiscal_year !== expected.fy || row.fiscal_period !== expected.fp) return false;
    }
    for (const [key] of DRIVER_COLUMNS) {
      if (!isPlainObject(row[key])) return false;
    }
  }
  return true;
}

function receiptsOk(payload) {
  const receipts = payload.receipts;
  if (!Array.isArray(receipts) || receipts.length !== REVIEWED_PINS.receipt_count) return false;
  if (payload.base_receipt_count !== REVIEWED_PINS.base_receipt_count) return false;
  if (payload.new_receipt_count !== REVIEWED_PINS.new_receipt_count) return false;
  if (payload.receipt_count !== REVIEWED_PINS.receipt_count) return false;
  const seen = new Set();
  for (let index = 0; index < receipts.length; index += 1) {
    const row = receipts[index];
    if (!receiptDisplayable(row, WMT_RECONCILED_FIXED_AS_OF)) return false;
    if (!accessionOk(row.accn) || typeof row.tag !== "string" || !row.tag) return false;
    if (typeof row.form !== "string" || !row.form) return false;
    if (row.tag === "SalesRevenueNet" || row.tag === "NetSales") return false;
    if (index >= REVIEWED_PINS.base_receipt_count) {
      if (row.tag !== WMT_RECONCILED_MAPPING_TAG) return false;
      if (row.mapping_caption !== WMT_RECONCILED_MAPPING_CAPTION) return false;
    }
    const key = canonicalJson(row);
    if (seen.has(key)) return false;
    seen.add(key);
  }
  if (canonicalWmtReconciledDigest(receipts.slice(0, 60)) !== REVIEWED_PINS.base_receipts_sha256) return false;
  if (canonicalWmtReconciledDigest(receipts.slice(60)) !== REVIEWED_PINS.new_receipts_sha256) return false;
  return seen.size === receipts.length;
}

function measuredMoneyOk(payload) {
  const receipts = payload.receipts;
  for (const row of payload.quarters) {
    for (const key of MONEY_KEYS) {
      if (!fieldDisplayable(row[key], WMT_RECONCILED_FIXED_AS_OF, key, row, receipts)) {
        return false;
      }
    }
    if (!fieldDisplayable(row.operating_margin, WMT_RECONCILED_FIXED_AS_OF, "operating_margin", row, receipts)) {
      return false;
    }
    if (row.revenue.provenance.mapping_caption !== WMT_RECONCILED_MAPPING_CAPTION) return false;
    if (row.revenue.provenance.tag !== WMT_RECONCILED_MAPPING_TAG) return false;
  }
  const latest = payload.quarters[0];
  if (latest.revenue.raw !== REVIEWED_PINS.latest_revenue_raw) return false;
  if (latest.operating_income.raw !== REVIEWED_PINS.latest_operating_income_raw) return false;
  if (String(latest.operating_margin.raw) !== REVIEWED_PINS.latest_operating_margin_raw) return false;
  return true;
}

function reviewedDigestsOk(payload) {
  if (canonicalWmtReconciledDigest(payload.quarters) !== REVIEWED_PINS.quarters_sha256) return false;
  if (canonicalWmtReconciledDigest(payload.receipts) !== REVIEWED_PINS.receipts_sha256) return false;
  return true;
}

export function isWmtReconciledTicker(ticker) {
  return String(ticker || "").trim().toUpperCase() === WMT_RECONCILED_TICKER;
}

export function wmtReconciledHistoryPath() {
  return "";
}

export function classifyWmtReconciledHistoryPayload(payload, options = {}) {
  if (!isPlainObject(payload)) return closed("WMT reconciled history payload is missing.", "unverified");
  if (payload.schema_id !== WMT_RECONCILED_SCHEMA_ID) {
    return closed("WMT reconciled history schema is not reviewed.", "unverified");
  }
  if (payload.ok !== true) {
    return closed(payload.reason || "WMT reconciled history is unavailable.", payload.status || "unavailable");
  }
  if (payload.audience !== WMT_RECONCILED_AUDIENCE) {
    return closed("WMT reconciled history audience is not authorized.", "unavailable");
  }
  if (payload.authorized !== true || payload.authorization !== WMT_RECONCILED_AUTHORIZATION) {
    return closed("WMT reconciled history is not authorized for this audience.", "unavailable");
  }
  if (payload.as_of !== WMT_RECONCILED_FIXED_AS_OF) {
    return closed("WMT reconciled history cutoff is not the reviewed as-of date.", "invalid");
  }
  const ticker = String(payload.ticker || "").trim().toUpperCase();
  const expected = options.expectedTicker == null ? "" : String(options.expectedTicker).trim().toUpperCase();
  if (expected && expected !== ticker) {
    return closed("WMT reconciled history ticker does not match the selected company.", "rejected");
  }
  if (!isWmtReconciledTicker(ticker)) {
    return closed("This ticker is not WMT. No fallback quarters are shown.", "rejected");
  }
  if (payload.source_profile !== WMT_RECONCILED_SOURCE_PROFILE) {
    return closed("WMT reconciled history source profile does not match the reviewed source.", "unverified");
  }
  if (payload.mapping_caption !== WMT_RECONCILED_MAPPING_CAPTION || payload.mapping_tag !== WMT_RECONCILED_MAPPING_TAG) {
    return closed("WMT reconciled history mapping is not consolidated Total revenues.", "unverified");
  }
  if (payload.net_sales_equivalent !== false) {
    return closed("WMT reconciled history cannot treat Net sales as Total revenues.", "unverified");
  }
  if (payload.status !== REVIEWED_PINS.status || (payload.reason ?? null) !== REVIEWED_PINS.reason) {
    return closed("WMT reconciled history status does not match the reviewed pin.", "unverified");
  }
  if (payload.pit_certified !== false || payload.pit_eligible !== false || payload.backtest_eligible !== false) {
    return closed("WMT reconciled history cannot claim PIT or backtest eligibility.", "unverified");
  }
  if (payload.alpha != null || payload.consensus != null || payload.recommendation != null || payload.valuation != null) {
    return closed("WMT reconciled history cannot claim alpha, consensus, recommendation, or valuation.", "unverified");
  }
  if (payload.promotion !== false || payload.production_integration !== false) {
    return closed("WMT reconciled history is not a production or promotion payload.", "unverified");
  }
  if (!identityOk(payload.identity)) {
    return closed("WMT reconciled history identity does not match the reviewed CIK and name.", "unverified");
  }
  if (!signedProvenanceOk(payload.provenance)) {
    return closed("WMT reconciled history signed provenance does not match the reviewed pins.", "unverified");
  }
  if (!quarterWindowOk(payload.quarters) || payload.quarter_count !== 12 || payload.max_quarters !== 12) {
    return closed("WMT reconciled history does not contain twelve contiguous reviewed quarters.", "unverified");
  }
  if (!receiptsOk(payload)) {
    return closed("WMT reconciled history receipts are incomplete, duplicated, or ineligible.", "unverified");
  }
  if (!measuredMoneyOk(payload)) {
    return closed("WMT reconciled history monetary fields failed USD raw/millions or receipt checks.", "unverified");
  }
  if (!reviewedDigestsOk(payload)) {
    return closed("WMT reconciled history row or receipt digest does not match the reviewed adapter output.", "unverified");
  }
  return { ok: true, status: payload.status, reason: payload.reason, ticker };
}

function clockHtml(value) {
  const clock = measuredDate(value);
  if (!clock) return `<span class="rwmt-unknown">${UNKNOWN}</span>`;
  return `<time datetime="${escapeHtml(clock)}" title="${escapeHtml(clock)}">${escapeHtml(clock)}</time>`;
}

function availabilityHtml(row) {
  const filed = measuredDate(row.filed);
  const accepted = measuredAcceptance(row.accepted_at);
  const dateOnly =
    row.availability_date_only == null || row.availability_date_only === ""
      ? filed
      : row.availability_date_only === filed
        ? filed
        : "";
  const intra =
    row.availability_intraday == null || row.availability_intraday === ""
      ? accepted
      : row.availability_intraday === accepted
        ? accepted
        : "";
  const basis = displayText(row.availability_basis, intra ? "intraday_acceptance" : "date_only_filing");
  if (!dateOnly && !intra) return `<span class="rwmt-unknown">${UNKNOWN}</span>`;
  const dateBit = dateOnly ? `date-only ${clockHtml(dateOnly)}` : `date-only ${UNKNOWN}`;
  const intraBit = intra
    ? `intraday <time datetime="${escapeHtml(intra)}" title="${escapeHtml(intra)}">${escapeHtml(intra)}</time>`
    : "intraday Unknown";
  return `${dateBit} · ${intraBit} · ${html(basis)} · not PIT/backtest eligible`;
}

function driverValue(field, kind, asOf, quarter, receipts) {
  if (!fieldDisplayable(field, asOf, kind, quarter, receipts)) return UNKNOWN;
  if (kind === "operating_margin") {
    const ratio = measuredNumber(field.raw ?? field.value);
    return ratio == null ? UNKNOWN : `${formatMeasured(ratio * 100, 4)}%`;
  }
  const raw = jsUsdRaw(field);
  if (raw == null) return UNKNOWN;
  return `${formatMeasured(raw / 1e6)}m`;
}

function driverCell(field, kind, asOf, quarter, receipts) {
  const value = driverValue(field, kind, asOf, quarter, receipts);
  const displayable = fieldDisplayable(field, asOf, kind, quarter, receipts);
  const derived = displayable && field.derived === true;
  const label = derived ? ` <small class="rwmt-derived">${html(field.derivation, "derived")}</small>` : "";
  const caption =
    displayable && kind === "revenue" ? ` <small class="rwmt-caption">${html(WMT_RECONCILED_MAPPING_CAPTION)}</small>` : "";
  const denom =
    displayable && kind === "operating_margin"
      ? ` <small class="rwmt-caption">OperatingIncomeLoss/Total revenues</small>`
      : "";
  return `<td class="mono-nums" data-rwmt-driver="${escapeHtml(kind)}">${html(value)}${caption}${denom}${label}</td>`;
}

function receiptLine(field, asOf, kind, quarter, receipts) {
  if (!fieldDisplayable(field, asOf, kind, quarter, receipts)) return UNKNOWN;
  const p = field.provenance;
  const bits = [
    p.mapping_caption,
    p.tag || p.denominator_tag,
    p.form,
    p.accn,
    p.filed,
    p.accepted_at,
    p.availability_basis,
    p.derivation_basis,
    p.start && p.end ? `${p.start}→${p.end}` : p.end,
  ]
    .filter(Boolean)
    .map((item) => displayText(item, ""));
  if (field.derived === true && Array.isArray(p.component_accessions)) {
    bits.push(`legs ${p.component_accessions.join(", ")}`);
  }
  if (kind === "operating_margin") {
    bits.push(`denominator ${p.denominator_tag || UNKNOWN}`);
  }
  return bits.length ? bits.join(" · ") : UNKNOWN;
}

function tableHtml(quarters, asOf, receipts) {
  const body = quarters
    .map((row) => {
      const period = `${displayText(row.fiscal_period, "")} ${displayText(row.fiscal_year, "")}`.trim();
      return `<tr data-period-end="${html(row.end, "")}" data-fiscal-period="${html(row.fiscal_period, "")}">
        <th scope="row">${html(period || UNKNOWN)}</th>
        <td>${clockHtml(row.start)}</td>
        <td>${clockHtml(row.end)}</td>
        ${DRIVER_COLUMNS.map(([key]) => driverCell(row[key], key, asOf, row, receipts)).join("")}
        <td>${html(row.derived === true || row.revenue.derived === true ? "derived" : "reported")}</td>
      </tr>`;
    })
    .join("");
  return `<p class="rwmt-scroll-hint">Scroll sideways to see all columns.</p>
  <div class="rwmt-table-wrap" tabindex="0" role="region" aria-label="WMT quarterly operating drivers">
    <table class="rwmt-table">
      <caption>Consolidated Total revenues, not Net sales. Q4 stays labeled derived. Missing stays Unknown.</caption>
      <thead>
        <tr>
          <th scope="col">Fiscal period</th>
          <th scope="col">Start</th>
          <th scope="col">End</th>
          ${DRIVER_COLUMNS.map(([, label]) => `<th scope="col" class="rwmt-num">${html(label)}</th>`).join("")}
          <th scope="col">Print</th>
        </tr>
      </thead>
      <tbody>${body}</tbody>
    </table>
  </div>`;
}

function latestQuarter(quarters) {
  return [...quarters].sort((left, right) => String(right.end || "").localeCompare(String(left.end || "")))[0] || null;
}

function latestProofHtml(row, asOf, receipts) {
  if (!row) return "";
  const provenance = isPlainObject(row.revenue) && isPlainObject(row.revenue.provenance) ? row.revenue.provenance : {};
  return `<section class="rwmt-latest" aria-labelledby="rwmt-latest-heading">
    <h3 id="rwmt-latest-heading">Latest quarter and filing proof</h3>
    <p class="rwmt-latest-period">${html(row.fiscal_period)} ${html(row.fiscal_year, "")} ending ${clockHtml(row.end)} · ${html(
      row.revenue.derived === true ? "derived" : "reported",
    )} · caption ${html(WMT_RECONCILED_MAPPING_CAPTION)} · tag ${html(WMT_RECONCILED_MAPPING_TAG)} · not Net sales</p>
    <div class="rwmt-kpis">
      <article class="rwmt-kpi"><span>Total revenues</span><strong class="mono-nums">${html(
        driverValue(row.revenue, "revenue", asOf, row, receipts),
      )}</strong></article>
      <article class="rwmt-kpi"><span>Operating income</span><strong class="mono-nums">${html(
        driverValue(row.operating_income, "operating_income", asOf, row, receipts),
      )}</strong></article>
      <article class="rwmt-kpi"><span>Operating margin</span><strong class="mono-nums">${html(
        driverValue(row.operating_margin, "operating_margin", asOf, row, receipts),
      )}</strong></article>
      <article class="rwmt-kpi"><span>Net income</span><strong class="mono-nums">${html(
        driverValue(row.net_income, "net_income", asOf, row, receipts),
      )}</strong></article>
    </div>
    <p class="rwmt-proof">Accession ${html(provenance.accn)} · filed ${clockHtml(provenance.filed)} · accepted ${
      measuredAcceptance(provenance.accepted_at)
        ? `<time datetime="${escapeHtml(provenance.accepted_at)}">${escapeHtml(provenance.accepted_at)}</time>`
        : UNKNOWN
    } · date-only filing and intraday acceptance stay distinct · not PIT/backtest eligible</p>
  </section>`;
}

function q4ReconciliationHtml(quarters, asOf, receipts) {
  const rows = quarters.filter((row) => row.fiscal_period === "Q4");
  const items = rows
    .map((row) => {
      const p = isPlainObject(row.revenue.provenance) ? row.revenue.provenance : {};
      const legs = Array.isArray(p.component_accessions)
        ? p.component_accessions
            .map((accn, index) => {
              const tag = Array.isArray(p.component_tags) ? p.component_tags[index] : "";
              const filed = Array.isArray(p.component_filed) ? p.component_filed[index] : "";
              const accepted = Array.isArray(p.component_accepted_at) ? p.component_accepted_at[index] : "";
              return `<li>${html(accn)} · ${html(tag)} · filed ${clockHtml(filed)} · accepted ${
                measuredAcceptance(accepted)
                  ? `<time datetime="${escapeHtml(accepted)}">${escapeHtml(accepted)}</time>`
                  : UNKNOWN
              }</li>`;
            })
            .join("")
        : `<li>${UNKNOWN}</li>`;
      return `<article class="rwmt-q4">
        <h4>Q4 ${html(row.fiscal_year, "")} ending ${clockHtml(row.end)}</h4>
        <p>Total revenues ${html(driverValue(row.revenue, "revenue", asOf, row, receipts))} · derived annual minus first three 3-month Total revenues · margin denominator ${html(
          (row.operating_margin.provenance || {}).denominator_tag,
        )} / ${html(WMT_RECONCILED_MAPPING_CAPTION)}</p>
        <ul>${legs}</ul>
      </article>`;
    })
    .join("");
  return `<section class="rwmt-section" aria-labelledby="rwmt-q4-heading">
    <h3 id="rwmt-q4-heading">Q4 Total revenues reconciliation</h3>
    <p>Each Q4 print is annual consolidated Total revenues minus the first three 3-month Total revenues. Net sales is a different caption and is not used.</p>
    <div class="rwmt-q4-list">${items}</div>
  </section>`;
}

function compactQuarterLabel(row) {
  const period = displayText(row.fiscal_period, "");
  const year = Number.isInteger(row.fiscal_year) ? String(row.fiscal_year).slice(-2) : "";
  return `${period}'${year}`.replace(/^'|'$/g, "") || UNKNOWN;
}

function axisLabel(value) {
  if (value == null) return "";
  return `${formatMeasured(value / 1e6, 0)}m`;
}

function chartHtml(quarters, asOf, receipts) {
  const ordered = [...quarters].sort((left, right) => String(left.end || "").localeCompare(String(right.end || "")));
  const series = ordered.map((row) => ({
    label: compactQuarterLabel(row),
    fullLabel: `${displayText(row.fiscal_period, "")} ${displayText(row.fiscal_year, "")}`.trim(),
    revenue: fieldDisplayable(row.revenue, asOf, "revenue", row, receipts) ? jsUsdRaw(row.revenue) : null,
    netIncome: fieldDisplayable(row.net_income, asOf, "net_income", row, receipts) ? jsUsdRaw(row.net_income) : null,
  }));
  const measured = series.flatMap((item) => [item.revenue, item.netIncome]).filter((value) => value != null);
  const minV = measured.length ? Math.min(0, ...measured) : 0;
  const maxV = measured.length ? Math.max(0, ...measured) : 0;
  const span = maxV - minV || 1;
  const width = 640;
  const height = 220;
  const padL = 58;
  const padR = 10;
  const padT = 14;
  const padB = 34;
  const plotH = height - padT - padB;
  const group = series.length ? (width - padL - padR) / series.length : 0;
  const yFor = (value) => padT + ((maxV - value) / span) * plotH;
  const zeroY = yFor(0);
  const bars = series
    .map((item, index) => {
      const x = padL + index * group;
      const barW = Math.max(group / 2 - 6, 4);
      const revBar =
        item.revenue == null
          ? `<rect class="rwmt-bar-unknown" x="${x + 4}" y="${zeroY - 8}" width="${barW}" height="8"><title>${escapeHtml(
              item.fullLabel,
            )} Total revenues Unknown</title></rect>`
          : (() => {
              const y = item.revenue >= 0 ? yFor(item.revenue) : zeroY;
              const h = Math.max(Math.abs(yFor(item.revenue) - zeroY), item.revenue === 0 ? 0 : 1);
              return `<rect class="rwmt-bar-revenue" x="${x + 4}" y="${y}" width="${barW}" height="${h}"><title>${escapeHtml(
                item.fullLabel,
              )} Total revenues ${escapeHtml(formatMeasured(item.revenue, 0))}</title></rect>`;
            })();
      const niBar =
        item.netIncome == null
          ? `<rect class="rwmt-bar-unknown" x="${x + group / 2}" y="${zeroY - 8}" width="${barW}" height="8"><title>${escapeHtml(
              item.fullLabel,
            )} net income Unknown</title></rect>`
          : (() => {
              const y = item.netIncome >= 0 ? yFor(item.netIncome) : zeroY;
              const h = Math.max(Math.abs(yFor(item.netIncome) - zeroY), item.netIncome === 0 ? 0 : 1);
              return `<rect class="rwmt-bar-income" x="${x + group / 2}" y="${y}" width="${barW}" height="${h}"><title>${escapeHtml(
                item.fullLabel,
              )} net income ${escapeHtml(formatMeasured(item.netIncome, 0))}</title></rect>`;
            })();
      const labelX = x + group / 2;
      return `${revBar}${niBar}<text class="rwmt-axis-label" x="${labelX}" y="${height - 12}" text-anchor="middle">${escapeHtml(
        item.label,
      )}</text>`;
    })
    .join("");
  const axis = `<line class="rwmt-baseline" x1="${padL}" y1="${zeroY}" x2="${width - padR}" y2="${zeroY}"></line>
    <text class="rwmt-axis-label" x="${padL - 6}" y="${yFor(maxV) + 4}" text-anchor="end">${escapeHtml(axisLabel(maxV))}</text>
    <text class="rwmt-axis-label" x="${padL - 6}" y="${zeroY + 4}" text-anchor="end">0</text>`;
  return `<section class="rwmt-chart-section" aria-labelledby="rwmt-chart-heading">
    <h3 id="rwmt-chart-heading">Twelve-quarter Total revenues and net income</h3>
    <p class="rwmt-chart-legend"><span class="rwmt-swatch rwmt-bar-revenue"></span> Total revenues <span class="rwmt-swatch rwmt-bar-income"></span> Net income</p>
    <div class="rwmt-chart-wrap" tabindex="0" role="region" aria-label="WMT twelve-quarter operating chart">
      <svg class="rwmt-chart" viewBox="0 0 ${width} ${height}" role="img" aria-label="Signed Total revenues and net income by quarter.">${axis}${bars}</svg>
    </div>
  </section>`;
}

function receiptsHtml(payload, quarters, asOf, receipts) {
  const visible = Array.isArray(payload.receipts) ? payload.receipts.filter((row) => receiptDisplayable(row, asOf)) : [];
  const receiptItems = visible
    .map((row, index) => {
      const kind = index < 60 ? "original receipt" : "supplemental Total revenues receipt";
      return `<li>
        <strong>${html(row.accn)}</strong>
        · ${html(kind)}
        · filed ${clockHtml(row.filed)}
        · ${availabilityHtml(row)}
        · ${html(row.form)}
        · ${html(row.tag)}
        ${row.mapping_caption ? `· ${html(row.mapping_caption)}` : ""}
        · ${html(row.fiscal_period)} ending ${clockHtml(row.period_end || row.end)}
        ${row.derived_use === true ? "· used in derived quarter" : ""}
      </li>`;
    })
    .join("");
  const pointItems = quarters
    .map((row) => {
      const lines = DRIVER_COLUMNS.map(([key, label]) => {
        return `<li>${html(label)}: ${html(receiptLine(row[key], asOf, key, row, receipts))}</li>`;
      }).join("");
      return `<article class="rwmt-receipt">
        <h4>${html(row.fiscal_period)} ${html(row.fiscal_year, "")} ending ${clockHtml(row.end)}</h4>
        <ul>${lines}</ul>
      </article>`;
    })
    .join("");
  return `<section class="rwmt-section" aria-labelledby="rwmt-receipts">
    <h3 id="rwmt-receipts">Filing receipts</h3>
    <p>Sixty original receipts stay pinned. Eighteen supplemental receipts carry verified raw SEC Total revenues provenance. Each measured point keeps accession, tag, period, original filed date, and date-only versus intraday availability.</p>
    <div class="rwmt-receipt-scroll" tabindex="0" role="region" aria-label="WMT filing receipt evidence">
      <ul class="rwmt-receipt-list">${receiptItems || `<li>No filing receipts.</li>`}</ul>
      <div class="rwmt-receipts">${pointItems || `<p class="rwmt-unknown">No point receipts.</p>`}</div>
    </div>
  </section>`;
}

function docsHtml(payload) {
  const caveats = Array.isArray(payload.caveats) && payload.caveats.length ? payload.caveats : STANDING_LIMITS;
  return `<details class="rwmt-docs">
    <summary>Sources, vintage, signed provenance, and limits</summary>
    <ul>${caveats.map((item) => `<li>${html(item)}</li>`).join("")}</ul>
    <p>Vintage: ${html(payload.vintage, "latest_vintage_non_pit")}. Point-in-time certified: no. PIT eligible: no. Backtest eligible: no. Promotion: no.</p>
    <p class="rwmt-signed">Reviewed quarter digest ${html(REVIEWED_PINS.quarters_sha256)} · receipt digest ${html(
      REVIEWED_PINS.receipts_sha256,
    )} · identity digest ${html(REVIEWED_PINS.identity_sha256)}</p>
  </details>`;
}

function closedHtml(reason, status) {
  const safeStatus = displayText(status, "unavailable").toLowerCase();
  return `<div class="research-wmt-reconciled-history" data-rwmt-status="${escapeHtml(safeStatus)}">
    <header class="rwmt-hero">
      <p class="rwmt-kicker">APEX WMT Reconciled Operating History</p>
      <h2>${html(WMT_RECONCILED_HEADING)}</h2>
      <p class="rwmt-lead">WMT historical quarterly Total revenues. This is not Net sales, not a backtest, not alpha, and not the production 3-name Company History view.</p>
      <p class="rwmt-banner" data-rwmt-banner="${escapeHtml(safeStatus)}">${html(reason || "WMT reconciled operating history is unavailable.")}</p>
    </header>
    ${docsHtml({})}
  </div>`;
}

export function wmtReconciledHistoryUnsupportedHtml(ticker) {
  return `<div class="research-wmt-reconciled-history" data-rwmt-status="unverified" role="status">
    <p class="rwmt-kicker">APEX WMT Reconciled Operating History</p>
    <h2>${html(WMT_RECONCILED_HEADING)}</h2>
    <p>${html(ticker || "This ticker")} is not WMT. Coverage is WMT Total revenues as of ${html(
      WMT_RECONCILED_FIXED_AS_OF,
    )}.</p>
    <p class="rwmt-unknown">Not yet verified is not a measured zero. No fallback quarters are shown.</p>
  </div>`;
}

export function researchWmtReconciledHistoryHtml(payload, options = {}) {
  const gate = classifyWmtReconciledHistoryPayload(payload, options);
  if (!gate.ok) return closedHtml(gate.reason, gate.status);
  const data = payload;
  const status = displayText(data.status, "unknown").toLowerCase();
  const asOf = measuredDate(data.as_of);
  const quarters = data.quarters;
  const receipts = data.receipts;
  const identity = data.identity;
  const banner =
    "WMT historical operating history from the independently approved Total revenues reconciliation. Identity is latest-known, not historical point-in-time. Original filed-date cutoff. Revenue is consolidated Total revenues, not Net sales. Not consensus, not a recommendation, not alpha, and not a backtest.";
  return `<div class="research-wmt-reconciled-history" data-rwmt-status="${escapeHtml(status)}" data-rwmt-ticker="${escapeHtml(data.ticker)}">
    <header class="rwmt-hero">
      <p class="rwmt-kicker">APEX WMT Reconciled Operating History</p>
      <h2>${html(WMT_RECONCILED_HEADING)}</h2>
      <p class="rwmt-lead">${html(identity.entity_name)} · CIK ${html(identity.cik)} · identity latest-known, not historical PIT</p>
      <p class="rwmt-banner" data-rwmt-banner="${escapeHtml(status)}">${banner}</p>
      <p class="rwmt-asof">As of ${clockHtml(data.as_of)} · ${html(String(quarters.length))} quarters · vintage ${html(
        data.vintage,
        "latest_vintage_non_pit",
      )} · status ${html(status)} · 60 original receipts · 18 supplemental Total revenues receipts</p>
    </header>
    <div class="rwmt-kpis">
      <article class="rwmt-kpi"><span>Ticker</span><strong>${html(data.ticker)}</strong></article>
      <article class="rwmt-kpi"><span>Quarters</span><strong class="mono-nums">${html(formatMeasured(quarters.length, 0))}</strong></article>
      <article class="rwmt-kpi"><span>As-of cutoff</span><strong>${html(measuredDate(data.as_of) || UNKNOWN)}</strong></article>
      <article class="rwmt-kpi"><span>Mapping</span><strong>${html(WMT_RECONCILED_MAPPING_CAPTION)}</strong></article>
      <article class="rwmt-kpi"><span>Net sales equivalent</span><strong>no</strong></article>
      <article class="rwmt-kpi"><span>PIT / backtest eligible</span><strong>no</strong></article>
    </div>
    ${latestProofHtml(latestQuarter(quarters), asOf, receipts)}
    ${q4ReconciliationHtml(quarters, asOf, receipts)}
    ${chartHtml(quarters, asOf, receipts)}
    ${tableHtml(quarters, asOf, receipts)}
    ${receiptsHtml(data, quarters, asOf, receipts)}
    ${docsHtml(data)}
  </div>`;
}
