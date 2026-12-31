/**
 * Isolated CAT/AVGO consolidated net-income reconciliation renderer.
 * Pure HTML. No fetch, no fabricated filings, no orders, no fallback ticker.
 *
 * Later host integration (do not call from this file):
 *   import { researchCatAvgoNetIncomeHistoryHtml } from "./researchCatAvgoNetIncomeHistory.js";
 *   host.innerHTML = researchCatAvgoNetIncomeHistoryHtml(payload, { expectedTicker: "CAT" });
 *
 * Expected payload: report124 out/cat_net_income_result.json or avgo_net_income_result.json
 * schema_id research_company_operating_history_v1
 * source_profile cat_avgo_net_income_reconciled_quarantine
 * authorization canonical_quarantine
 * audience operator
 *
 * This module is not the production 3-name Company History renderer
 * and does not loosen the WMT reconciled renderer or original candidate policy.
 * CAT net income is consolidated Profit of consolidated and affiliated companies,
 * not parent/common Profit. AVGO net income is signed face Net income, including
 * discontinued operations when present. Historical quarters are not a backtest
 * and not alpha.
 */

export const CAT_AVGO_NI_SCHEMA_ID = "research_company_operating_history_v1";
export const CAT_AVGO_NI_FIXED_AS_OF = "2026-12-29";
export const CAT_AVGO_NI_SOURCE_PROFILE = "cat_avgo_net_income_reconciled_quarantine";
export const CAT_AVGO_NI_AUTHORIZATION = "canonical_quarantine";
export const CAT_AVGO_NI_AUDIENCE = "operator";
export const CAT_AVGO_NI_HEADING = "CAT/AVGO Reconciled Net Income History";
export const CAT_AVGO_NI_MAPPING_TAG = "ProfitLoss";
export const CAT_CAPTION = "Profit of consolidated and affiliated companies";
export const AVGO_CAPTION = "Net income";
export const REPORT124_ADAPTER_SHA256 = "3dff717c1080fd0ba82ee51170f451765fd4341e1aae2d95679b3497212fa849";
export const REPORT124_CAT_RESULT_SHA256 = "9b1ee0edeff459a93fd9fd6f74780bf083f6d88c3759bfac05af18470d947c38";
export const REPORT124_AVGO_RESULT_SHA256 = "c69695b55c46bac27693be182490cf3cf592b9761c4d0f9fb80a6d9b831885ca";
export const CAT_AVGO_NI_INTEGRATION = Object.freeze({
  mounted: false,
  autoFetch: false,
  fallbackTicker: "",
  allowlist: Object.freeze(["CAT", "AVGO"]),
  productionThreeNamePathUnchanged: true,
  candidateEightNamePathUnchanged: true,
  wmtReconciledPathUnchanged: true,
});

const UNKNOWN = "Unknown";
const USD_MILLIONS_TOLERANCE = 1e-9;
const DATE_RE = /^\d{4}-\d{2}-\d{2}$/;
const ACCEPTANCE_RE = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z$/;
const ACCESSION_RE = /^\d{10}-\d{2}-\d{6}$/;
const SHA256_RE = /^[0-9a-f]{64}$/;
const FISCAL_PERIODS = Object.freeze(["Q1", "Q2", "Q3", "Q4"]);
const DRIVER_COLUMNS = Object.freeze([
  ["revenue", "Revenue"],
  ["operating_income", "Operating income"],
  ["operating_margin", "Operating margin"],
  ["net_income", "Net income"],
  ["operating_cash_flow", "Operating cash flow"],
  ["capex", "Capex"],
]);
const MONEY_KEYS = Object.freeze(["revenue", "operating_income", "net_income", "operating_cash_flow", "capex"]);
const REVIEWED_PINS = Object.freeze({
  CAT: Object.freeze({
    cik: "0000018230",
    sec_name: "CATERPILLAR INC",
    how: "symbol+name",
    status: "partial",
    reason: "partial_measured_coverage",
    receipt_count: 73,
    base_receipt_count: 60,
    supplemental_receipt_count: 13,
    measured_net_income_count: 11,
    mapping_caption: CAT_CAPTION,
    parent_equivalent: false,
    continuing_equivalent: null,
    identity_sha256: "a19c551a2cefb81f055502ae37ac1cf6ea78bcce57b8d7da5ccb0e381ca19fc1",
    quarters_sha256: "efc82089b22d17fb171102ff878efb2473635fc5eec5911ddb3dc0042e947ae4",
    receipts_sha256: "8405cf70068129d4fbbd39361a5d73748e915731196fadadb506815bbe7a18c9",
    base_receipts_sha256: "0b40d961accd13d4e5ae4380173107760372f1eb6c42b4bf13b3d7058a02482a",
    supplemental_receipts_sha256: "2b03a86375ba56e3a4ba0347c26edc3e631bd91f58df2c2472b3cc5543f4af6a",
    history_sha256: "3877f82dcf444333e9007630f5622b2dc9680d1384054721dd1c9a4de5af1158",
    history_bytes: 145913,
    latest_end: "2026-09-30",
    latest_net_income_raw: 3286000000,
    latest_parent_raw: 3287000000,
    latest_nci_raw: -1000000,
    unknown_end: "2023-12-31",
  }),
  AVGO: Object.freeze({
    cik: "0001730168",
    sec_name: "Broadcom Inc.",
    how: "symbol+name",
    status: "ok",
    reason: null,
    receipt_count: 63,
    base_receipt_count: 48,
    supplemental_receipt_count: 15,
    measured_net_income_count: 12,
    mapping_caption: AVGO_CAPTION,
    parent_equivalent: null,
    continuing_equivalent: false,
    identity_sha256: "fe2e4469283e21f3304e5cbdc4d626e60542e7b00e89d92367e7a9b3c2a7a31d",
    quarters_sha256: "cf217389d5ca57ca52ab3e64d5b6f88ddaac5fb33f219517d97ab510fc46272b",
    receipts_sha256: "d3c857b2ebb36b4bb5142bce097fda9f0dd8389a58b67e9ca820482d123a47f1",
    base_receipts_sha256: "edd3afa6a500b98710e82d5ba94f88ddb420e73135deccd7054894537b87a79e",
    supplemental_receipts_sha256: "aeba45b0ebbf2f1f7b9184a74da587aa36092dec48d3bb7aec97227e6563c860",
    history_sha256: "ea246c066d7e9f7efe709d891190e0d34ab4829e68c62af337f19b3d163157b8",
    history_bytes: 141575,
    latest_end: "2026-11-01",
    latest_net_income_raw: 15719000000,
    loss_end: "2024-08-04",
    loss_net_income_raw: -1875000000,
    loss_continuing_raw: -1432000000,
    loss_discontinued_raw: -443000000,
  }),
});
const REPORT121_MANIFEST_SHA256 = "d5a2080410862871b77130068f3d53001d84a7ce8da436ca7c1d64ac32a1a94e";
const REPORT121_MANIFEST_BYTES = 17576;
const REPORT121_CANDIDATE_SHA256 = "c7767093ef69a2cb3807eafde587c48f7542fcdf6582678e3961c97287db9126";
const REPORT121_CANDIDATE_BYTES = 100016;
const STANDING_LIMITS = Object.freeze([
  "Latest-vintage SEC companyfacts archive is not a certified point-in-time dataset.",
  "Ticker-to-CIK identity is the latest-known compact map, not a historical point-in-time identity.",
  "This renderer serves only CAT and AVGO after issuer-face consolidated net-income reconciliation.",
  "CAT net income is original consolidated Profit of consolidated and affiliated companies tagged us-gaap:ProfitLoss, not parent/common Profit.",
  "AVGO net income is original face Net income tagged us-gaap:ProfitLoss, including discontinued operations when present.",
  "CAT 2023 Q4 consolidated profit remains unknown because the original 2023 Q1/Q2/Q3 legs were not fetched.",
  "Missing values stay unknown. Missing is not zero.",
  "No vendor consensus, price recommendation, tradable valuation, EPS, or alpha claim.",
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

export function canonicalCatAvgoNetIncomeDigest(value) {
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

function forbiddenIncomeTag(tag) {
  return tag === "NetIncomeLossAvailableToCommonStockholdersBasic" || tag === "EarningsPerShareBasic" || tag === "EarningsPerShareDiluted";
}

function legReceiptOk(receipts, accn, tag, filed, accepted, form, asOf) {
  if (!accessionOk(accn) || typeof tag !== "string" || !tag) return false;
  if (forbiddenIncomeTag(tag)) return false;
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
    if (provenance.numerator_tag !== "OperatingIncomeLoss") return false;
    if (provenance.formula !== "OperatingIncomeLoss/Revenue") return false;
    return (
      legReceiptOk(receipts, provenance.accn, provenance.numerator_tag, provenance.filed, provenance.accepted_at, provenance.form, asOf) &&
      legReceiptOk(
        receipts,
        provenance.denominator_accn || provenance.accn,
        provenance.denominator_tag,
        provenance.denominator_filed || provenance.filed,
        provenance.denominator_accepted_at || provenance.accepted_at,
        provenance.form,
        asOf,
      )
    );
  }
  if (kind === "net_income") {
    if (provenance.tag !== CAT_AVGO_NI_MAPPING_TAG) return false;
    if (forbiddenIncomeTag(provenance.tag)) return false;
  }
  if (field.derived === true) {
    if (kind === "net_income") {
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

function unknownNetIncomeOk(field, ticker, quarter) {
  if (ticker !== "CAT" || quarter.end !== "2023-12-31") return false;
  if (!isPlainObject(field) || field.status !== "unmeasured") return false;
  if (field.raw != null || field.value != null || field.usd_millions != null) return false;
  if (field.reason !== "q4_derivation_unavailable") return false;
  return true;
}

function identityOk(identity, ticker) {
  const pin = REVIEWED_PINS[ticker];
  if (!pin || !isPlainObject(identity)) return false;
  if (identity.ticker !== ticker) return false;
  if (identity.cik !== pin.cik) return false;
  if (identity.sec_name !== pin.sec_name) return false;
  if (identity.entity_name !== pin.sec_name) return false;
  if (identity.how !== pin.how) return false;
  if (identity.historical_pit !== false) return false;
  if (identity.identity_basis !== "latest_known_cik_map") return false;
  if (identity.status !== "measured") return false;
  if (canonicalCatAvgoNetIncomeDigest(identity) !== pin.identity_sha256) return false;
  return true;
}

function signedProvenanceOk(provenance) {
  if (!isPlainObject(provenance)) return false;
  if (provenance.abspath_omitted !== true) return false;
  if (provenance.source_id !== CAT_AVGO_NI_SOURCE_PROFILE) return false;
  if (provenance.filed_cutoff !== CAT_AVGO_NI_FIXED_AS_OF) return false;
  if (provenance.pit_eligible !== false || provenance.backtest_eligible !== false) return false;
  if (provenance.later_restatement_leakage !== false) return false;
  if (provenance.recomputed_from_raw !== true || provenance.trusted_supplied_values !== false) return false;
  if (provenance.report108_review !== "pinned_candidate_history") return false;
  if (provenance.report121_review !== "independent_original_filing_receipts") return false;
  const candidate = provenance.report121_candidate;
  const manifest = provenance.report121_manifest;
  if (!isPlainObject(candidate) || !isPlainObject(manifest)) return false;
  if (candidate.sha256 !== REPORT121_CANDIDATE_SHA256 || candidate.bytes !== REPORT121_CANDIDATE_BYTES) return false;
  if (candidate.trusted_values !== false || candidate.abspath_omitted !== true) return false;
  if (manifest.sha256 !== REPORT121_MANIFEST_SHA256 || manifest.bytes !== REPORT121_MANIFEST_BYTES) return false;
  if (manifest.filing_count !== 24 || manifest.abspath_omitted !== true) return false;
  if (!SHA256_RE.test(String(candidate.sha256 || "")) || !SHA256_RE.test(String(manifest.sha256 || ""))) return false;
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
    if (row.end > CAT_AVGO_NI_FIXED_AS_OF) return false;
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

function receiptsOk(payload, ticker) {
  const pin = REVIEWED_PINS[ticker];
  const receipts = payload.receipts;
  if (!Array.isArray(receipts) || receipts.length !== pin.receipt_count) return false;
  if (payload.base_receipt_count !== pin.base_receipt_count) return false;
  if (payload.supplemental_receipt_count !== pin.supplemental_receipt_count) return false;
  if (payload.receipt_count !== pin.receipt_count) return false;
  const seen = new Set();
  for (let index = 0; index < receipts.length; index += 1) {
    const row = receipts[index];
    if (!receiptDisplayable(row, CAT_AVGO_NI_FIXED_AS_OF)) return false;
    if (!accessionOk(row.accn) || typeof row.tag !== "string" || !row.tag) return false;
    if (typeof row.form !== "string" || !row.form) return false;
    if (forbiddenIncomeTag(row.tag)) return false;
    if (index >= pin.base_receipt_count) {
      if (row.tag !== CAT_AVGO_NI_MAPPING_TAG) return false;
      if (row.mapping_caption !== pin.mapping_caption) return false;
      if (row.supplemental !== true) return false;
      if (row.label !== "supplemental_original_consolidated_profitloss") return false;
    } else if (row.supplemental === true) {
      return false;
    }
    const key = canonicalJson(row);
    if (seen.has(key)) return false;
    seen.add(key);
  }
  if (canonicalCatAvgoNetIncomeDigest(receipts.slice(0, pin.base_receipt_count)) !== pin.base_receipts_sha256) return false;
  if (canonicalCatAvgoNetIncomeDigest(receipts.slice(pin.base_receipt_count)) !== pin.supplemental_receipts_sha256) {
    return false;
  }
  return seen.size === receipts.length;
}

function measuredMoneyOk(payload, ticker) {
  const pin = REVIEWED_PINS[ticker];
  const receipts = payload.receipts;
  let measuredNi = 0;
  for (const row of payload.quarters) {
    for (const key of MONEY_KEYS) {
      if (key === "net_income" && unknownNetIncomeOk(row.net_income, ticker, row)) continue;
      if (!fieldDisplayable(row[key], CAT_AVGO_NI_FIXED_AS_OF, key, row, receipts)) {
        return false;
      }
    }
    if (!fieldDisplayable(row.operating_margin, CAT_AVGO_NI_FIXED_AS_OF, "operating_margin", row, receipts)) {
      return false;
    }
    if (row.net_income.status === "measured") {
      measuredNi += 1;
      if (row.net_income.provenance.mapping_caption !== pin.mapping_caption) return false;
      if (row.net_income.provenance.tag !== CAT_AVGO_NI_MAPPING_TAG) return false;
    }
  }
  if (measuredNi !== pin.measured_net_income_count) return false;
  if (payload.measured_net_income_count !== pin.measured_net_income_count) return false;
  const latest = payload.quarters[0];
  if (latest.end !== pin.latest_end) return false;
  if (latest.net_income.raw !== pin.latest_net_income_raw) return false;
  if (ticker === "CAT") {
    if (latest.net_income.provenance.parent_raw !== pin.latest_parent_raw) return false;
    if (latest.net_income.provenance.nci_raw !== pin.latest_nci_raw) return false;
    if (latest.net_income.raw === latest.net_income.provenance.parent_raw) return false;
    if (payload.parent_equivalent !== false) return false;
    const unknown = payload.quarters[11];
    if (!unknownNetIncomeOk(unknown.net_income, ticker, unknown)) return false;
  }
  if (ticker === "AVGO") {
    if (payload.continuing_equivalent !== false) return false;
    const loss = payload.quarters.find((row) => row.end === pin.loss_end);
    if (!loss || loss.net_income.raw !== pin.loss_net_income_raw) return false;
    if (loss.net_income.provenance.continuing_raw !== pin.loss_continuing_raw) return false;
    if (loss.net_income.provenance.discontinued_raw !== pin.loss_discontinued_raw) return false;
    if (loss.net_income.raw === loss.net_income.provenance.continuing_raw) return false;
  }
  return true;
}

function reviewedDigestsOk(payload, ticker) {
  const pin = REVIEWED_PINS[ticker];
  if (canonicalCatAvgoNetIncomeDigest(payload.quarters) !== pin.quarters_sha256) return false;
  if (canonicalCatAvgoNetIncomeDigest(payload.receipts) !== pin.receipts_sha256) return false;
  return true;
}

export function isCatAvgoNetIncomeTicker(ticker) {
  const symbol = String(ticker || "").trim().toUpperCase();
  return symbol === "CAT" || symbol === "AVGO";
}

export function catAvgoNetIncomeHistoryPath() {
  return "";
}

export function classifyCatAvgoNetIncomeHistoryPayload(payload, options = {}) {
  if (!isPlainObject(payload)) return closed("CAT/AVGO reconciled net-income payload is missing.", "unverified");
  if (payload.schema_id !== CAT_AVGO_NI_SCHEMA_ID) {
    return closed("CAT/AVGO reconciled net-income schema is not reviewed.", "unverified");
  }
  if (payload.ok !== true) {
    return closed(payload.reason || "CAT/AVGO reconciled net-income history is unavailable.", payload.status || "unavailable");
  }
  if (payload.audience !== CAT_AVGO_NI_AUDIENCE) {
    return closed("CAT/AVGO reconciled net-income audience is not authorized.", "unavailable");
  }
  if (payload.authorized !== true || payload.authorization !== CAT_AVGO_NI_AUTHORIZATION) {
    return closed("CAT/AVGO reconciled net-income history is not authorized for this audience.", "unavailable");
  }
  if (payload.as_of !== CAT_AVGO_NI_FIXED_AS_OF) {
    return closed("CAT/AVGO reconciled net-income cutoff is not the reviewed as-of date.", "invalid");
  }
  const ticker = String(payload.ticker || "").trim().toUpperCase();
  const expected = options.expectedTicker == null ? "" : String(options.expectedTicker).trim().toUpperCase();
  if (expected && expected !== ticker) {
    return closed("CAT/AVGO reconciled net-income ticker does not match the selected company.", "rejected");
  }
  if (!isCatAvgoNetIncomeTicker(ticker)) {
    return closed("This ticker is not CAT or AVGO. No fallback quarters are shown.", "rejected");
  }
  const pin = REVIEWED_PINS[ticker];
  if (payload.source_profile !== CAT_AVGO_NI_SOURCE_PROFILE) {
    return closed("CAT/AVGO reconciled net-income source profile does not match the reviewed source.", "unverified");
  }
  if (payload.mapping_caption !== pin.mapping_caption || payload.mapping_tag !== CAT_AVGO_NI_MAPPING_TAG) {
    return closed("CAT/AVGO reconciled net-income mapping is not the reviewed consolidated caption.", "unverified");
  }
  if (payload.status !== pin.status || (payload.reason ?? null) !== pin.reason) {
    return closed("CAT/AVGO reconciled net-income status does not match the reviewed pin.", "unverified");
  }
  if (payload.pit_certified !== false || payload.pit_eligible !== false || payload.backtest_eligible !== false) {
    return closed("CAT/AVGO reconciled net-income history cannot claim PIT or backtest eligibility.", "unverified");
  }
  if (payload.alpha != null || payload.consensus != null || payload.recommendation != null || payload.valuation != null) {
    return closed("CAT/AVGO reconciled net-income history cannot claim alpha, consensus, recommendation, or valuation.", "unverified");
  }
  if (payload.promotion !== false || payload.production_integration !== false) {
    return closed("CAT/AVGO reconciled net-income history is not a production or promotion payload.", "unverified");
  }
  if (!identityOk(payload.identity, ticker)) {
    return closed("CAT/AVGO reconciled net-income identity does not match the reviewed CIK and name.", "unverified");
  }
  if (!signedProvenanceOk(payload.provenance)) {
    return closed("CAT/AVGO reconciled net-income signed provenance does not match the reviewed pins.", "unverified");
  }
  if (!quarterWindowOk(payload.quarters) || payload.quarter_count !== 12 || payload.max_quarters !== 12) {
    return closed("CAT/AVGO reconciled net-income history does not contain twelve contiguous reviewed quarters.", "unverified");
  }
  if (!receiptsOk(payload, ticker)) {
    return closed("CAT/AVGO reconciled net-income receipts are incomplete, duplicated, or ineligible.", "unverified");
  }
  if (!measuredMoneyOk(payload, ticker)) {
    return closed("CAT/AVGO reconciled net-income monetary fields failed USD raw/millions or receipt checks.", "unverified");
  }
  if (!reviewedDigestsOk(payload, ticker)) {
    return closed("CAT/AVGO reconciled net-income row or receipt digest does not match the reviewed adapter output.", "unverified");
  }
  return { ok: true, status: payload.status, reason: payload.reason, ticker };
}

function clockHtml(value) {
  const clock = measuredDate(value);
  if (!clock) return `<span class="rni-unknown">${UNKNOWN}</span>`;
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
  if (!dateOnly && !intra) return `<span class="rni-unknown">${UNKNOWN}</span>`;
  const dateBit = dateOnly ? `date-only ${clockHtml(dateOnly)}` : `date-only ${UNKNOWN}`;
  const intraBit = intra
    ? `intraday <time datetime="${escapeHtml(intra)}" title="${escapeHtml(intra)}">${escapeHtml(intra)}</time>`
    : "intraday Unknown";
  return `${dateBit} · ${intraBit} · ${html(basis)} · not PIT/backtest eligible`;
}

function moneyDisplay(field) {
  const raw = jsUsdRaw(field);
  if (raw == null) return UNKNOWN;
  return `${formatMeasured(raw / 1e6)}m · raw ${formatMeasured(raw, 0)}`;
}

function driverValue(field, kind, asOf, quarter, receipts, ticker) {
  if (kind === "net_income" && unknownNetIncomeOk(field, ticker, quarter)) return UNKNOWN;
  if (!fieldDisplayable(field, asOf, kind, quarter, receipts)) return UNKNOWN;
  if (kind === "operating_margin") {
    const ratio = measuredNumber(field.raw ?? field.value);
    return ratio == null ? UNKNOWN : `${formatMeasured(ratio * 100, 4)}%`;
  }
  return moneyDisplay(field);
}

function driverCell(field, kind, asOf, quarter, receipts, ticker) {
  const value = driverValue(field, kind, asOf, quarter, receipts, ticker);
  const displayable = fieldDisplayable(field, asOf, kind, quarter, receipts);
  const derived = displayable && field.derived === true;
  const label = derived ? ` <small class="rni-derived">${html(field.derivation, "derived")}</small>` : "";
  const caption =
    displayable && kind === "net_income"
      ? ` <small class="rni-caption">${html(REVIEWED_PINS[ticker].mapping_caption)}</small>`
      : "";
  return `<td class="mono-nums" data-rni-driver="${escapeHtml(kind)}">${html(value)}${caption}${label}</td>`;
}

function receiptLine(field, asOf, kind, quarter, receipts, ticker) {
  if (kind === "net_income" && unknownNetIncomeOk(field, ticker, quarter)) {
    return `${UNKNOWN} · ${html(field.reason, "q4_derivation_unavailable")}`;
  }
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
  return bits.length ? bits.join(" · ") : UNKNOWN;
}

function tableHtml(quarters, asOf, receipts, ticker) {
  const body = quarters
    .map((row) => {
      const period = `${displayText(row.fiscal_period, "")} ${displayText(row.fiscal_year, "")}`.trim();
      return `<tr data-period-end="${html(row.end, "")}" data-fiscal-period="${html(row.fiscal_period, "")}">
        <th scope="row">${html(period || UNKNOWN)}</th>
        <td>${clockHtml(row.start)}</td>
        <td>${clockHtml(row.end)}</td>
        ${DRIVER_COLUMNS.map(([key]) => driverCell(row[key], key, asOf, row, receipts, ticker)).join("")}
        <td>${html(row.net_income.derived === true ? "derived" : row.net_income.status === "measured" ? "reported" : UNKNOWN)}</td>
      </tr>`;
    })
    .join("");
  return `<p class="rni-scroll-hint">Scroll sideways to see all columns.</p>
  <div class="rni-table-wrap" tabindex="0" role="region" aria-label="${html(ticker)} quarterly operating drivers">
    <table class="rni-table">
      <caption>Consolidated net income uses the reviewed issuer-face caption. Parent, continuing, and EPS are not substituted. Missing stays Unknown.</caption>
      <thead>
        <tr>
          <th scope="col">Fiscal period</th>
          <th scope="col">Start</th>
          <th scope="col">End</th>
          ${DRIVER_COLUMNS.map(([, label]) => `<th scope="col" class="rni-num">${html(label)}</th>`).join("")}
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

function latestProofHtml(row, asOf, receipts, ticker) {
  if (!row) return "";
  const pin = REVIEWED_PINS[ticker];
  const provenance = isPlainObject(row.net_income) && isPlainObject(row.net_income.provenance) ? row.net_income.provenance : {};
  const distinction =
    ticker === "CAT"
      ? `parent/common Profit raw ${html(formatMeasured(pin.latest_parent_raw, 0))} · NCI raw ${html(
          formatMeasured(pin.latest_nci_raw, 0),
        )} · parent is not consolidated`
      : `face Net income includes discontinued operations when present · continuing operations are not substituted`;
  return `<section class="rni-latest" aria-labelledby="rni-latest-heading">
    <h3 id="rni-latest-heading">Latest quarter and filing proof</h3>
    <p class="rni-latest-period">${html(row.fiscal_period)} ${html(row.fiscal_year, "")} ending ${clockHtml(row.end)} · ${html(
      row.net_income.derived === true ? "derived" : "reported",
    )} · caption ${html(pin.mapping_caption)} · tag ${html(CAT_AVGO_NI_MAPPING_TAG)}</p>
    <div class="rni-kpis">
      <article class="rni-kpi"><span>Consolidated net income</span><strong class="mono-nums">${html(
        driverValue(row.net_income, "net_income", asOf, row, receipts, ticker),
      )}</strong></article>
      <article class="rni-kpi"><span>Revenue</span><strong class="mono-nums">${html(
        driverValue(row.revenue, "revenue", asOf, row, receipts, ticker),
      )}</strong></article>
      <article class="rni-kpi"><span>Operating income</span><strong class="mono-nums">${html(
        driverValue(row.operating_income, "operating_income", asOf, row, receipts, ticker),
      )}</strong></article>
      <article class="rni-kpi"><span>Operating margin</span><strong class="mono-nums">${html(
        driverValue(row.operating_margin, "operating_margin", asOf, row, receipts, ticker),
      )}</strong></article>
    </div>
    <p class="rni-proof">${distinction}. Accession ${html(provenance.accn)} · filed ${clockHtml(provenance.filed)} · accepted ${
      measuredAcceptance(provenance.accepted_at)
        ? `<time datetime="${escapeHtml(provenance.accepted_at)}">${escapeHtml(provenance.accepted_at)}</time>`
        : UNKNOWN
    } · date-only filing and intraday acceptance stay distinct · not PIT/backtest eligible</p>
  </section>`;
}

function q4ReconciliationHtml(quarters, asOf, receipts, ticker) {
  const rows = quarters.filter((row) => row.fiscal_period === "Q4");
  const items = rows
    .map((row) => {
      if (unknownNetIncomeOk(row.net_income, ticker, row)) {
        return `<article class="rni-q4">
          <h4>Q4 ${html(row.fiscal_year, "")} ending ${clockHtml(row.end)}</h4>
          <p>Consolidated net income ${UNKNOWN}. Original 2023 Q1/Q2/Q3 legs were not fetched. Annual minus first three is not inferred.</p>
        </article>`;
      }
      const p = isPlainObject(row.net_income.provenance) ? row.net_income.provenance : {};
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
      return `<article class="rni-q4">
        <h4>Q4 ${html(row.fiscal_year, "")} ending ${clockHtml(row.end)}</h4>
        <p>Net income ${html(driverValue(row.net_income, "net_income", asOf, row, receipts, ticker))} · derived annual minus first three 3-month consolidated amounts · Q3 YTD agreement required</p>
        <ul>${legs}</ul>
      </article>`;
    })
    .join("");
  return `<section class="rni-section" aria-labelledby="rni-q4-heading">
    <h3 id="rni-q4-heading">Q4 consolidated net-income reconciliation</h3>
    <p>Each measured Q4 print is annual consolidated ProfitLoss minus the first three 3-month consolidated amounts, and only when that first-three sum equals original Q3 YTD.</p>
    <div class="rni-q4-list">${items}</div>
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

function chartHtml(quarters, asOf, receipts, ticker) {
  const ordered = [...quarters].sort((left, right) => String(left.end || "").localeCompare(String(right.end || "")));
  const series = ordered.map((row) => ({
    label: compactQuarterLabel(row),
    fullLabel: `${displayText(row.fiscal_period, "")} ${displayText(row.fiscal_year, "")}`.trim(),
    revenue: fieldDisplayable(row.revenue, asOf, "revenue", row, receipts) ? jsUsdRaw(row.revenue) : null,
    netIncome:
      unknownNetIncomeOk(row.net_income, ticker, row) || !fieldDisplayable(row.net_income, asOf, "net_income", row, receipts)
        ? null
        : jsUsdRaw(row.net_income),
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
          ? `<rect class="rni-bar-unknown" x="${x + 4}" y="${zeroY - 8}" width="${barW}" height="8"><title>${escapeHtml(
              item.fullLabel,
            )} revenue Unknown</title></rect>`
          : (() => {
              const y = item.revenue >= 0 ? yFor(item.revenue) : zeroY;
              const h = Math.max(Math.abs(yFor(item.revenue) - zeroY), item.revenue === 0 ? 0 : 1);
              return `<rect class="rni-bar-revenue" x="${x + 4}" y="${y}" width="${barW}" height="${h}"><title>${escapeHtml(
                item.fullLabel,
              )} revenue ${escapeHtml(formatMeasured(item.revenue, 0))}</title></rect>`;
            })();
      const niBar =
        item.netIncome == null
          ? `<rect class="rni-bar-unknown" x="${x + group / 2}" y="${zeroY - 8}" width="${barW}" height="8"><title>${escapeHtml(
              item.fullLabel,
            )} net income Unknown</title></rect>`
          : (() => {
              const y = item.netIncome >= 0 ? yFor(item.netIncome) : zeroY;
              const h = Math.max(Math.abs(yFor(item.netIncome) - zeroY), item.netIncome === 0 ? 0 : 1);
              const signedClass = item.netIncome < 0 ? "rni-bar-income rni-bar-negative" : "rni-bar-income";
              return `<rect class="${signedClass}" x="${x + group / 2}" y="${y}" width="${barW}" height="${h}" data-rni-signed="${
                item.netIncome < 0 ? "negative" : "nonnegative"
              }"><title>${escapeHtml(item.fullLabel)} net income ${escapeHtml(formatMeasured(item.netIncome, 0))}</title></rect>`;
            })();
      const labelX = x + group / 2;
      return `${revBar}${niBar}<text class="rni-axis-label" x="${labelX}" y="${height - 12}" text-anchor="middle">${escapeHtml(
        item.label,
      )}</text>`;
    })
    .join("");
  const minAxis =
    minV < 0
      ? `<text class="rni-axis-label" x="${padL - 6}" y="${yFor(minV) + 4}" text-anchor="end">${escapeHtml(axisLabel(minV))}</text>`
      : "";
  const axis = `<line class="rni-baseline" x1="${padL}" y1="${zeroY}" x2="${width - padR}" y2="${zeroY}"></line>
    <text class="rni-axis-label" x="${padL - 6}" y="${yFor(maxV) + 4}" text-anchor="end">${escapeHtml(axisLabel(maxV))}</text>
    <text class="rni-axis-label" x="${padL - 6}" y="${zeroY + 4}" text-anchor="end">0</text>
    ${minAxis}`;
  return `<section class="rni-chart-section" aria-labelledby="rni-chart-heading">
    <h3 id="rni-chart-heading">Twelve-quarter revenue and signed consolidated net income</h3>
    <p class="rni-chart-legend"><span class="rni-swatch rni-bar-revenue"></span> Revenue <span class="rni-swatch rni-bar-income"></span> Net income · negative values plot below zero</p>
    <div class="rni-chart-wrap" tabindex="0" role="region" aria-label="${html(ticker)} twelve-quarter operating chart">
      <svg class="rni-chart" viewBox="0 0 ${width} ${height}" role="img" aria-label="Signed revenue and consolidated net income by quarter.">${axis}${bars}</svg>
    </div>
  </section>`;
}

function receiptsHtml(payload, quarters, asOf, receipts, ticker) {
  const pin = REVIEWED_PINS[ticker];
  const visible = Array.isArray(payload.receipts) ? payload.receipts.filter((row) => receiptDisplayable(row, asOf)) : [];
  const receiptItems = visible
    .map((row, index) => {
      const kind = row.supplemental === true ? "supplemental consolidated ProfitLoss receipt" : "original receipt";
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
        return `<li>${html(label)}: ${receiptLine(row[key], asOf, key, row, receipts, ticker)}</li>`;
      }).join("");
      return `<article class="rni-receipt">
        <h4>${html(row.fiscal_period)} ${html(row.fiscal_year, "")} ending ${clockHtml(row.end)}</h4>
        <ul>${lines}</ul>
      </article>`;
    })
    .join("");
  return `<section class="rni-section" aria-labelledby="rni-receipts">
    <h3 id="rni-receipts">Filing receipts</h3>
    <p>${html(String(pin.base_receipt_count))} original receipts stay pinned. ${html(
      String(pin.supplemental_receipt_count),
    )} supplemental receipts carry verified raw SEC consolidated ProfitLoss provenance. Each measured point keeps accession, tag, period, original filed date, and date-only versus intraday availability.</p>
    <div class="rni-receipt-scroll" tabindex="0" role="region" aria-label="${html(ticker)} filing receipt evidence">
      <ul class="rni-receipt-list">${receiptItems || `<li>No filing receipts.</li>`}</ul>
      <div class="rni-receipts">${pointItems || `<p class="rni-unknown">No point receipts.</p>`}</div>
    </div>
  </section>`;
}

function docsHtml(payload, ticker) {
  const pin = ticker && REVIEWED_PINS[ticker] ? REVIEWED_PINS[ticker] : null;
  const caveats = Array.isArray(payload.caveats) && payload.caveats.length ? payload.caveats : STANDING_LIMITS;
  const digestLine = pin
    ? `<p class="rni-signed">Reviewed quarter digest ${html(pin.quarters_sha256)} · receipt digest ${html(
        pin.receipts_sha256,
      )} · identity digest ${html(pin.identity_sha256)}</p>`
    : "";
  return `<details class="rni-docs">
    <summary>Sources, vintage, signed provenance, and limits</summary>
    <ul>${caveats.map((item) => `<li>${html(item)}</li>`).join("")}</ul>
    <p>Vintage: ${html(payload.vintage, "latest_vintage_non_pit")}. Point-in-time certified: no. PIT eligible: no. Backtest eligible: no. Promotion: no.</p>
    ${digestLine}
  </details>`;
}

function closedHtml(reason, status) {
  const safeStatus = displayText(status, "unavailable").toLowerCase();
  return `<div class="research-cat-avgo-net-income-history" data-rni-status="${escapeHtml(safeStatus)}">
    <header class="rni-hero">
      <p class="rni-kicker">APEX CAT/AVGO Reconciled Net Income History</p>
      <h2>${html(CAT_AVGO_NI_HEADING)}</h2>
      <p class="rni-lead">CAT and AVGO historical quarterly consolidated net income. This is not parent Profit, not continuing-only income, not EPS, not a backtest, not alpha, and not the production 3-name Company History view.</p>
      <p class="rni-banner" data-rni-banner="${escapeHtml(safeStatus)}">${html(reason || "CAT/AVGO reconciled net-income history is unavailable.")}</p>
    </header>
    ${docsHtml({})}
  </div>`;
}

export function catAvgoNetIncomeUnsupportedHtml(ticker) {
  return `<div class="research-cat-avgo-net-income-history" data-rni-status="unverified" role="status">
    <p class="rni-kicker">APEX CAT/AVGO Reconciled Net Income History</p>
    <h2>${html(CAT_AVGO_NI_HEADING)}</h2>
    <p>${html(ticker || "This ticker")} is not CAT or AVGO. Coverage is CAT/AVGO consolidated net income as of ${html(
      CAT_AVGO_NI_FIXED_AS_OF,
    )}.</p>
    <p class="rni-unknown">Not yet verified is not a measured zero. No fallback quarters are shown.</p>
  </div>`;
}

export function catAvgoCandidateUnknownHtml(ticker) {
  const symbol = String(ticker || "").trim().toUpperCase();
  if (!isCatAvgoNetIncomeTicker(symbol)) return catAvgoNetIncomeUnsupportedHtml(symbol);
  return `<div class="research-cat-avgo-net-income-history" data-rni-status="candidate-unknown" data-rni-lane="original-candidate">
    <p class="rni-kicker">Original candidate Company History</p>
    <h2>${html(symbol)} candidate net income remains Unknown</h2>
    <p>The original report108 candidate envelope still serves ${html(symbol)} net income as Unknown. That Unknown stays separate from this reconciled lane and is not filled by parent, continuing, EPS, or same-vendor inference.</p>
    <p class="rni-unknown">Not yet verified is not a measured zero.</p>
  </div>`;
}

export function researchCatAvgoNetIncomeHistoryHtml(payload, options = {}) {
  const gate = classifyCatAvgoNetIncomeHistoryPayload(payload, options);
  if (!gate.ok) return closedHtml(gate.reason, gate.status);
  const data = payload;
  const ticker = gate.ticker;
  const pin = REVIEWED_PINS[ticker];
  const status = displayText(data.status, "unknown").toLowerCase();
  const asOf = measuredDate(data.as_of);
  const quarters = data.quarters;
  const receipts = data.receipts;
  const identity = data.identity;
  const banner =
    ticker === "CAT"
      ? "CAT historical operating history from the independently approved consolidated ProfitLoss reconciliation. Identity is latest-known, not historical point-in-time. Original filed-date cutoff. Net income is Profit of consolidated and affiliated companies, not parent/common Profit. Not consensus, not a recommendation, not alpha, and not a backtest."
      : "AVGO historical operating history from the independently approved face Net income reconciliation. Identity is latest-known, not historical point-in-time. Original filed-date cutoff. Net income is signed consolidated ProfitLoss, including discontinued operations when present. Not consensus, not a recommendation, not alpha, and not a backtest.";
  return `<div class="research-cat-avgo-net-income-history" data-rni-status="${escapeHtml(status)}" data-rni-ticker="${escapeHtml(
    data.ticker,
  )}" data-rni-lane="reconciled">
    <header class="rni-hero">
      <p class="rni-kicker">APEX CAT/AVGO Reconciled Net Income History</p>
      <h2>${html(CAT_AVGO_NI_HEADING)}</h2>
      <p class="rni-lead">${html(identity.entity_name)} · CIK ${html(identity.cik)} · identity latest-known, not historical PIT</p>
      <p class="rni-banner" data-rni-banner="${escapeHtml(status)}">${banner}</p>
      <p class="rni-asof">As of ${clockHtml(data.as_of)} · ${html(String(quarters.length))} quarters · vintage ${html(
        data.vintage,
        "latest_vintage_non_pit",
      )} · status ${html(status)} · ${html(String(pin.base_receipt_count))} original receipts · ${html(
        String(pin.supplemental_receipt_count),
      )} supplemental consolidated ProfitLoss receipts</p>
    </header>
    <div class="rni-kpis">
      <article class="rni-kpi"><span>Ticker</span><strong>${html(data.ticker)}</strong></article>
      <article class="rni-kpi"><span>Quarters</span><strong class="mono-nums">${html(formatMeasured(quarters.length, 0))}</strong></article>
      <article class="rni-kpi"><span>Measured net income</span><strong class="mono-nums">${html(
        formatMeasured(pin.measured_net_income_count, 0),
      )}/12</strong></article>
      <article class="rni-kpi"><span>As-of cutoff</span><strong>${html(measuredDate(data.as_of) || UNKNOWN)}</strong></article>
      <article class="rni-kpi"><span>Mapping</span><strong>${html(pin.mapping_caption)}</strong></article>
      <article class="rni-kpi"><span>PIT / backtest eligible</span><strong>no</strong></article>
    </div>
    ${latestProofHtml(latestQuarter(quarters), asOf, receipts, ticker)}
    ${q4ReconciliationHtml(quarters, asOf, receipts, ticker)}
    ${chartHtml(quarters, asOf, receipts, ticker)}
    ${tableHtml(quarters, asOf, receipts, ticker)}
    ${receiptsHtml(data, quarters, asOf, receipts, ticker)}
    ${docsHtml(data, ticker)}
  </div>`;
}
