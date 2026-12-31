/**
 * Candidate company operating-history renderer.
 * Pure HTML. No fetch, no fabricated filings, no orders, no fallback ticker.
 *
 * Later host integration (do not call from this file):
 *   import { researchCandidateCompanyHistoryHtml } from "./modules/researchCandidateCompanyHistory.js";
 *   host.innerHTML = researchCandidateCompanyHistoryHtml(payload, { expectedTicker });
 *
 * Expected payload schema_id: research_company_operating_history_v1
 * First five: source_profile candidate_reviewed_quarantine
 * META/GOOGL/WMT: source_profile shard_reviewed_quarantine
 * authorization: canonical_quarantine
 * audience: operator
 *
 * This module is not the production 3-name Company History renderer.
 * Candidate historical quarters are not a backtest and not alpha.
 * Missing numbers stay Unknown. A stored zero stays zero.
 */

import { escapeHtml } from "./format.js";

export const CANDIDATE_COMPANY_HISTORY_SCHEMA_ID = "research_company_operating_history_v1";
export const CANDIDATE_COMPANY_HISTORY_FIXED_AS_OF = "2026-12-29";
export const CANDIDATE_COMPANY_HISTORY_SOURCE_PROFILE = "candidate_reviewed_quarantine";
export const SHARD_COMPANY_HISTORY_SOURCE_PROFILE = "shard_reviewed_quarantine";
export const CANDIDATE_COMPANY_HISTORY_AUTHORIZATION = "canonical_quarantine";
export const CANDIDATE_COMPANY_HISTORY_AUDIENCE = "operator";
export const CANDIDATE_COMPANY_HISTORY_HEADING = "Candidate Company Operating History";
export const CANDIDATE_COMPANY_HISTORY_TICKERS = Object.freeze([
  "MSFT",
  "CAT",
  "AMZN",
  "AVGO",
  "AMD",
  "META",
  "GOOGL",
  "WMT",
]);
export const CANDIDATE_COMPANY_HISTORY_INTEGRATION = Object.freeze({
  mounted: false,
  autoFetch: false,
  fallbackTicker: "",
  allowlist: CANDIDATE_COMPANY_HISTORY_TICKERS,
  productionThreeNamePathUnchanged: true,
});
export const HARDENED_REPORT108_ADAPTER_SHA256 = "00dd5aa2dc52a709d5ddabc0f3f03681628a46c4151c174b8886cb4ff104815f";
export const APPROVED_REPORT111_ADAPTER_SHA256 = "fd80ed7fe7c685c4c906a6d594d97439812a446ab57b693c7eb35ea86868e565";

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
const AMD_OCF_CONFLICT_ENDS = Object.freeze(["2025-12-27", "2025-09-27", "2025-06-28"]);
const WMT_REVENUE_CONFLICT_ENDS = Object.freeze([
  "2026-10-31",
  "2026-07-31",
  "2026-04-30",
  "2026-01-31",
  "2025-10-31",
  "2025-07-31",
  "2025-04-30",
  "2025-01-31",
  "2024-10-31",
  "2024-07-31",
  "2024-04-30",
  "2024-01-31",
]);
const REVIEWED_PINS = Object.freeze({
  MSFT: Object.freeze({
    source_profile: "candidate_reviewed_quarantine",
    source_id: "candidate_quarantine_reviewed_artifacts",
    review_key: "report106_review",
    cik: "0000789019",
    sec_name: "MICROSOFT CORP",
    how: "symbol+name",
    status: "ok",
    reason: null,
    receipt_count: 65,
    history_sha256: "af2ec700950d67dd7c4c7a18d8b5abaeb0fdf188254f58b6b6f6b5a6f9cbb9a2",
    history_bytes: 151346,
    history_relpath: "out/msft_validated_history.json",
    submissions_sha256: "79ffac766dceefdf0106ec4152e1b7d401cb804c791cf99c05abe3f59dbf1ff4",
    submissions_bytes: 186996,
    member_sha256: "8c1903c041f5c27e86ed15f37debb1f41882b7904bba129ef9edc76478b1e8ea",
    member_bytes: 4938072,
    quarters_sha256: "35e3ca4e096047113f3dbcfc13a8e36a9316ff4949ca872eb0f406230b0da9f1",
    receipts_sha256: "04d44533f2358efeac28443705fe389f3a4b6f445a7bd272e68791c1f5fa8e25",
    identity_sha256: "6fe1f2600587f8d709f35b747299d18cba0dfe60df8b6402a462eadcff33b4ce",
  }),
  CAT: Object.freeze({
    source_profile: "candidate_reviewed_quarantine",
    source_id: "candidate_quarantine_reviewed_artifacts",
    review_key: "report106_review",
    cik: "0000018230",
    sec_name: "CATERPILLAR INC",
    how: "symbol+name",
    status: "partial",
    reason: "partial_measured_coverage",
    receipt_count: 60,
    history_sha256: "3877f82dcf444333e9007630f5622b2dc9680d1384054721dd1c9a4de5af1158",
    history_bytes: 145913,
    history_relpath: "out/cat_validated_history.json",
    submissions_sha256: "5f259c8148a54fdefeda3847a5c59f5c28c73a201180127d0579cc70e1ea6822",
    submissions_bytes: 167163,
    member_sha256: "0fe50d57bf90ee91f2997ca309353b4b86c2adc192ba9c469623ea7c2f52cfb7",
    member_bytes: 5937122,
    quarters_sha256: "c5071617027156a341832d0e2dba4b28ccd0727d5f0162077dbddfb934e02043",
    receipts_sha256: "0b40d961accd13d4e5ae4380173107760372f1eb6c42b4bf13b3d7058a02482a",
    identity_sha256: "a19c551a2cefb81f055502ae37ac1cf6ea78bcce57b8d7da5ccb0e381ca19fc1",
    required_unknown: Object.freeze({ net_income: 12 }),
  }),
  AMZN: Object.freeze({
    source_profile: "candidate_reviewed_quarantine",
    source_id: "candidate_quarantine_reviewed_artifacts",
    review_key: "report106_review",
    cik: "0001018724",
    sec_name: "AMAZON.COM, INC.",
    how: "symbol+name",
    status: "ok",
    reason: null,
    receipt_count: 75,
    history_sha256: "32e19880be28bf67a7ec89ef362690fd67eefafdb77207cdb112ecf35f382c26",
    history_bytes: 157602,
    history_relpath: "out/amzn_validated_history.json",
    submissions_sha256: "718793cf61a484505c028d5d5fa3e0ae623a76f8e30f3b1a095fe36d00119d7b",
    submissions_bytes: 159820,
    member_sha256: "acddb7c0a6973a1fd08372de3b292298a34eae7f42a7eedc4bdebd3ac659c8fd",
    member_bytes: 4554378,
    quarters_sha256: "a449ce0b858d9dd8f71524fa6f7532b37e975b8bf1ac38b9a327227e9a93d4c6",
    receipts_sha256: "f3ff974c77d52857613b13753bd22f372d49869fde7469f9ed2dbbb1c1288726",
    identity_sha256: "e094187d5553f832390e7d17534a9bbea3ae6d111021ef2957ccbc9f1716e2e3",
  }),
  AVGO: Object.freeze({
    source_profile: "candidate_reviewed_quarantine",
    source_id: "candidate_quarantine_reviewed_artifacts",
    review_key: "report106_review",
    cik: "0001730168",
    sec_name: "Broadcom Inc.",
    how: "symbol+name",
    status: "partial",
    reason: "partial_measured_coverage",
    receipt_count: 48,
    history_sha256: "ea246c066d7e9f7efe709d891190e0d34ab4829e68c62af337f19b3d163157b8",
    history_bytes: 141575,
    history_relpath: "out/avgo_validated_history.json",
    submissions_sha256: "1543a9f1133cfb0586a20a44a8e08c51d3bff860c37188c86b4b9bb94ff753d7",
    submissions_bytes: 161304,
    member_sha256: "41cb318ed73daae2eff67e236942c4eaeb39eb8971baa6a3416e8da627967011",
    member_bytes: 2436735,
    quarters_sha256: "09714b5ab9b72809e8b5269fd5f71c6604db83c3c17ca40066fc5d784be68660",
    receipts_sha256: "edd3afa6a500b98710e82d5ba94f88ddb420e73135deccd7054894537b87a79e",
    identity_sha256: "fe2e4469283e21f3304e5cbdc4d626e60542e7b00e89d92367e7a9b3c2a7a31d",
    required_unknown: Object.freeze({ net_income: 12 }),
  }),
  AMD: Object.freeze({
    source_profile: "candidate_reviewed_quarantine",
    source_id: "candidate_quarantine_reviewed_artifacts",
    review_key: "report106_review",
    cik: "0000002488",
    sec_name: "ADVANCED MICRO DEVICES INC",
    how: "symbol+name",
    status: "partial",
    reason: "partial_measured_coverage",
    receipt_count: 72,
    history_sha256: "f4bc53878699bb27732f31d4486cbf01ff4e257227503382374b7e4f79ec4881",
    history_bytes: 162226,
    history_relpath: "out/amd_validated_history.json",
    submissions_sha256: "52cdbe2a661456d66d72c69bee5104e7ca19bf1317044cf8924f715686827874",
    submissions_bytes: 162078,
    member_sha256: "dcde3491321ccee802ee64ede0c7253ea4f7e4708709122b685ba2a1d7488be8",
    member_bytes: 3733700,
    quarters_sha256: "fd5ec70befb7e33e7e364cf3152db90c6e864fd7c9274ff6240d72d6d2717741",
    receipts_sha256: "e4533e3a8bafff20ac2a0ff9c77452283c3a391535fc959da4b723ba4a1721a5",
    identity_sha256: "dbca978d9a9ef88105d28f4c661f06b439d1ad520365d01b3cbcf5cba14afd52",
    required_conflict: Object.freeze({ operating_cash_flow: AMD_OCF_CONFLICT_ENDS }),
  }),
  META: Object.freeze({
    source_profile: "shard_reviewed_quarantine",
    source_id: "shard_quarantine_reviewed_artifacts",
    review_key: "report109_review",
    cik: "0001326801",
    sec_name: "Meta Platforms, Inc.",
    how: "symbol+name",
    status: "ok",
    reason: null,
    receipt_count: 75,
    history_sha256: "113ebc016d2ec11dee2253f71e9b689a2872fee8ea776120ee5103b0f60f3688",
    history_bytes: 169552,
    history_relpath: "out/meta_validated_history.json",
    submissions_sha256: "7f68af56c34b2643fc905cfce4e61518d4a083c9c883237cc8ef1b8497f73131",
    submissions_bytes: 596078,
    member_sha256: "f8e539cea9d363752df2f9bb33078c19ae897ff7f34d49fe4d9a732d032b94f7",
    member_bytes: 2810958,
    quarters_sha256: "ed1cdb16974fb326036f07f357c8a0098971ba6e7af993bf138546eed6b26765",
    receipts_sha256: "8ca80e39372d331b5c072617c62b1ae1a3e14f15ae4fa6cffacc7a51b383e99f",
    identity_sha256: "8e290cfc32253f621e583322e26313289922531551f50bf07efa1a673321236a",
  }),
  GOOGL: Object.freeze({
    source_profile: "shard_reviewed_quarantine",
    source_id: "shard_quarantine_reviewed_artifacts",
    review_key: "report109_review",
    cik: "0001652044",
    sec_name: "Alphabet Inc.",
    how: "symbol+name",
    status: "partial",
    reason: "partial_measured_coverage",
    receipt_count: 74,
    history_sha256: "93c535ff16e23682983c9f2a2448dc928db42b1e3eb20994bf99a8ce119d8970",
    history_bytes: 164653,
    history_relpath: "out/googl_validated_history.json",
    submissions_sha256: "12ceceabada5b9f4c0776ddedc9bacbc8d773f7711f7f7e1d8630877cd0f295e",
    submissions_bytes: 390494,
    member_sha256: "e4b7685f57b8d6fc9be74c23dc891dfd81de5716d0551338914385fa11bf43a6",
    member_bytes: 3251685,
    quarters_sha256: "abe6a33d568da0e4039c4cd4cd184ae31d6d802eddd5eaf2ab048870bfc6de5c",
    receipts_sha256: "72e876a146340e50d18c6904cae14b4fad35aceb0a5722bcda0cdaf34ab83946",
    identity_sha256: "c4403c56a7589c51858e3626b235f07635bd378bd7ae253049c990ac0996e8e2",
    required_unknown: Object.freeze({ revenue: 1, operating_margin: 1 }),
    required_unknown_ends: Object.freeze({
      revenue: Object.freeze(["2025-12-31"]),
      operating_margin: Object.freeze(["2025-12-31"]),
    }),
    required_unknown_reasons: Object.freeze({
      revenue: "q4_derivation_unavailable",
      operating_margin: "operating_margin_unavailable",
    }),
  }),
  WMT: Object.freeze({
    source_profile: "shard_reviewed_quarantine",
    source_id: "shard_quarantine_reviewed_artifacts",
    review_key: "report109_review",
    cik: "0000104169",
    sec_name: "Walmart Inc.",
    how: "symbol+name",
    status: "partial",
    reason: "partial_measured_coverage",
    receipt_count: 60,
    history_sha256: "0233ebd1a634b3bd2f986d358bd90b3076ecddb5368eec6d96dd2490d4191e83",
    history_bytes: 128490,
    history_relpath: "out/wmt_validated_history.json",
    submissions_sha256: "bd26f0f2663da0582ab51ff084d80862b5328add2e1b9dd3bf9f770f65c42809",
    submissions_bytes: 625791,
    member_sha256: "05aff527f9a1343daa31292b3747885b9dc4dade59223c65e2e142698f9fe93b",
    member_bytes: 3818425,
    quarters_sha256: "50aed42d3cbc08bab410ff199ad43c647a25b651285f500f457938571d541aa9",
    receipts_sha256: "75fec1c53e39c82f8f82b98736dc818002a2c129165dc197007cb3fdae8c9b99",
    identity_sha256: "98e3b361d9bbd48e2694b66225e34c5d2a93a53092ec244ca7262fda92794844",
    required_unknown: Object.freeze({ revenue: 12, operating_margin: 12 }),
    required_conflict: Object.freeze({ revenue: WMT_REVENUE_CONFLICT_ENDS }),
  }),
});
const STANDING_LIMITS = Object.freeze([
  "Latest-vintage SEC companyfacts archive is not a certified point-in-time dataset.",
  "Ticker-to-CIK identity is the latest-known compact map, not a historical point-in-time identity.",
  "This candidate renderer serves only the eight independently reviewed names.",
  "Missing values, unit conflicts, and alias conflicts stay unknown. Missing is not zero.",
  "CAT and AVGO net income remain unknown on all twelve reviewed quarters.",
  "AMD operating cash flow remains unknown on the three alias-conflict quarters.",
  "GOOGL 2025-12-31 revenue and operating margin remain unknown.",
  "WMT revenue and operating margin remain unknown on all twelve quarters.",
  "No vendor consensus, price recommendation, tradable valuation, or alpha claim.",
  "This candidate history is historical operating data, not a backtest.",
  "This renderer is not mounted on the current 3-name production route.",
]);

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

export function canonicalCandidateHistoryDigest(value) {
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
  return receiptForm === "10-K+10-Q" && (fieldForm === "10-Q" || fieldForm === "10-K");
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

function receiptIndex(receipts) {
  const byAccn = new Map();
  if (!Array.isArray(receipts)) return byAccn;
  for (const row of receipts) {
    if (!isPlainObject(row) || !accessionOk(row.accn)) continue;
    if (!byAccn.has(row.accn)) byAccn.set(row.accn, []);
    byAccn.get(row.accn).push(row);
  }
  return byAccn;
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

function derivedFieldOk(field, provenance, quarter, kind) {
  if (field.derived !== true) return true;
  if (kind === "operating_margin") {
    return field.derivation === "operating_income/revenue" || Boolean(provenance.numerator_accn && provenance.denominator_accn);
  }
  if (provenance.fy != null && provenance.fy !== quarter.fiscal_year) return false;
  const basis = provenance.derivation_basis || field.derivation_basis || field.derivation;
  if (quarter.fiscal_period === "Q4" && (field.derivation === "derived_q4_annual_minus_first_three" || basis === "annual_minus_first_three")) {
    if (basis !== "annual_minus_first_three" && field.derivation !== "derived_q4_annual_minus_first_three") return false;
    if (provenance.method_switched === true) return false;
    const comps = Array.isArray(provenance.component_accessions) ? provenance.component_accessions : [];
    if (comps.length < 4 || comps.some((accn) => !accessionOk(accn))) return false;
    if (Array.isArray(provenance.component_filed) && provenance.component_filed.some((filed) => !measuredDate(filed))) {
      return false;
    }
    return true;
  }
  if (field.derivation === "derived_ytd_minus_prior_same_fiscal_year" || basis === "derived_ytd_minus_prior_same_fiscal_year") {
    const comps = Array.isArray(provenance.component_accessions) ? provenance.component_accessions : [];
    return comps.length >= 2 && comps.every((accn) => accessionOk(accn));
  }
  return Boolean(field.derivation || basis);
}

function legReceiptOk(receipts, accn, tag, filed, accepted, form, asOf) {
  if (!accessionOk(accn) || typeof tag !== "string" || !tag) return false;
  if (!clocksOnOrBeforeCutoff(filed, accepted, asOf)) return false;
  const hits = matchingReceipts(receipts, accn, tag, filed, accepted);
  if (!hits.length) return false;
  return hits.some((row) => formCompatible(form || row.form, row.form) && receiptDisplayable(row, asOf));
}

function fieldReceiptCrossmatchOk(field, kind, quarter, receipts, asOf) {
  const provenance = field.provenance;
  if (kind === "operating_margin") {
    const tags = Array.isArray(provenance.component_tags) ? provenance.component_tags : [];
    const filed = Array.isArray(provenance.component_filed) ? provenance.component_filed : [];
    const accepted = Array.isArray(provenance.component_accepted_at) ? provenance.component_accepted_at : [];
    if (tags.length < 2 || filed.length < 2 || accepted.length < 2) return false;
    const legs = [
      [
        provenance.numerator_accn,
        provenance.numerator_tag || tags[0],
        provenance.numerator_filed || filed[0],
        provenance.numerator_accepted_at || accepted[0],
      ],
      [
        provenance.denominator_accn,
        provenance.denominator_tag || tags[1],
        provenance.denominator_filed || filed[1],
        provenance.denominator_accepted_at || accepted[1],
      ],
    ];
    return legs.every(([accn, tag, legFiled, legAccepted]) =>
      legReceiptOk(receipts, accn, tag, legFiled, legAccepted, provenance.form, asOf),
    );
  }
  if (field.derived === true) {
    const accns = Array.isArray(provenance.component_accessions) ? provenance.component_accessions : [];
    const tags = Array.isArray(provenance.component_tags) ? provenance.component_tags : [];
    const filed = Array.isArray(provenance.component_filed) ? provenance.component_filed : [];
    const accepted = Array.isArray(provenance.component_accepted_at) ? provenance.component_accepted_at : [];
    if (!accns.length || accns.length !== tags.length || accns.length !== filed.length || accns.length !== accepted.length) {
      return false;
    }
    return accns.every((accn, index) =>
      legReceiptOk(receipts, accn, tags[index], filed[index], accepted[index], provenance.form, asOf),
    );
  }
  if (!legReceiptOk(receipts, provenance.accn, provenance.tag, provenance.filed, provenance.accepted_at, provenance.form, asOf)) {
    return false;
  }
  const hits = matchingReceipts(receipts, provenance.accn, provenance.tag, provenance.filed, provenance.accepted_at);
  return hits.some((row) => {
    const period = receiptPeriod(row);
    if (period && period === quarter.end) {
      if (row.fp != null && row.fp !== quarter.fiscal_period) return false;
      if (row.fiscal_period != null && row.fiscal_period !== quarter.fiscal_period) return false;
      if (row.fy != null && row.fy !== quarter.fiscal_year) return false;
    }
    return formCompatible(provenance.form, row.form);
  });
}

function fieldDisplayable(field, asOf, kind, quarter, receiptsByAccn) {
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
  const accn = provenance.accn || provenance.numerator_accn;
  if (!accessionOk(accn)) return false;
  if (kind === "operating_margin") {
    if (!accessionOk(provenance.numerator_accn) || !accessionOk(provenance.denominator_accn)) return false;
    const tags = Array.isArray(provenance.component_tags) ? provenance.component_tags : [];
    if (tags.length < 2 || tags.some((tag) => typeof tag !== "string" || !tag)) return false;
  } else if (!provenance.tag || typeof provenance.tag !== "string") {
    return false;
  }
  if (quarter && !provenancePeriodOk(provenance, quarter)) return false;
  const receipts = receiptsByAccn && receiptsByAccn._rows ? receiptsByAccn._rows : null;
  if (receipts && quarter && !fieldReceiptCrossmatchOk(field, kind, quarter, receipts, asOf)) return false;
  if (quarter && !derivedFieldOk(field, provenance, quarter, kind)) return false;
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

function identityOk(ticker, identity, pin) {
  if (!isPlainObject(identity)) return false;
  if (identity.ticker !== ticker) return false;
  if (identity.cik !== pin.cik) return false;
  if (identity.sec_name !== pin.sec_name) return false;
  if (identity.entity_name !== pin.sec_name) return false;
  if (identity.how !== pin.how) return false;
  if (identity.historical_pit !== false) return false;
  if (identity.identity_basis !== "latest_known_cik_map") return false;
  if (identity.status !== "measured") return false;
  if (canonicalCandidateHistoryDigest(identity) !== pin.identity_sha256) return false;
  return true;
}

function signedProvenanceOk(ticker, provenance, pin) {
  if (!isPlainObject(provenance)) return false;
  if (provenance.abspath_omitted !== true) return false;
  if (provenance.source_id !== pin.source_id) return false;
  if (provenance.filed_cutoff !== CANDIDATE_COMPANY_HISTORY_FIXED_AS_OF) return false;
  if (provenance.pit_eligible !== false || provenance.backtest_eligible !== false) return false;
  if (provenance.later_restatement_leakage !== false) return false;
  if (provenance[pin.review_key] !== "independent_raw_reviewer_approved") return false;
  if (provenance.ticker !== ticker) return false;
  const history = provenance.reviewed_history;
  if (!isPlainObject(history)) return false;
  if (history.sha256 !== pin.history_sha256 || history.bytes !== pin.history_bytes) return false;
  if (history.relpath !== pin.history_relpath || history.abspath_omitted !== true) return false;
  if (!SHA256_RE.test(String(history.sha256 || ""))) return false;
  const submissions = provenance.submissions;
  const facts = provenance.companyfacts;
  if (!isPlainObject(submissions) || !isPlainObject(facts)) return false;
  if (submissions.sha256 !== pin.submissions_sha256 || submissions.bytes !== pin.submissions_bytes) return false;
  if (facts.sha256 !== pin.member_sha256 || facts.bytes !== pin.member_bytes) return false;
  if (submissions.abspath_omitted !== true || facts.abspath_omitted !== true) return false;
  return true;
}

function reviewedDigestsOk(payload, pin) {
  if (canonicalCandidateHistoryDigest(payload.quarters) !== pin.quarters_sha256) return false;
  if (canonicalCandidateHistoryDigest(payload.receipts) !== pin.receipts_sha256) return false;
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
    if (row.end > CANDIDATE_COMPANY_HISTORY_FIXED_AS_OF) return false;
    if (!FISCAL_PERIODS.includes(row.fiscal_period) || !Number.isInteger(row.fiscal_year)) return false;
    const periodKey = `${row.fiscal_year}|${row.fiscal_period}`;
    if (seenEnd.has(row.end) || seenPeriod.has(periodKey)) return false;
    seenEnd.add(row.end);
    seenPeriod.add(periodKey);
    if (index > 0) {
      const newer = quarters[index - 1];
      if (row.end >= newer.end) return false;
      if (newer.start !== nextDay(row.end)) return false;
      if (row.start < newer.start && row.end >= newer.start) return false;
      const expected = previousFiscal(newer.fiscal_year, newer.fiscal_period);
      if (!expected || row.fiscal_year !== expected.fy || row.fiscal_period !== expected.fp) return false;
    }
    for (const [key] of DRIVER_COLUMNS) {
      if (!isPlainObject(row[key])) return false;
    }
  }
  return true;
}

function unknownFieldClean(field) {
  if (!isPlainObject(field) || field.status === "measured") return false;
  if (field.status !== "unmeasured" && field.status !== "conflict") return false;
  if (field.raw != null || field.value != null || field.usd_millions != null) return false;
  return true;
}

function requiredUnknownsOk(ticker, quarters, pin) {
  if (pin.required_unknown) {
    for (const [key, count] of Object.entries(pin.required_unknown)) {
      let unknown = 0;
      for (const row of quarters) {
        const field = row[key];
        if (field.status === "measured") continue;
        if (!unknownFieldClean(field)) return false;
        unknown += 1;
      }
      if (unknown !== count) return false;
    }
  }
  if (pin.required_unknown_ends) {
    for (const [key, ends] of Object.entries(pin.required_unknown_ends)) {
      for (const row of quarters) {
        const shouldUnknown = ends.includes(row.end);
        if (shouldUnknown) {
          if (!unknownFieldClean(row[key])) return false;
          if (pin.required_unknown_reasons && row[key].reason !== pin.required_unknown_reasons[key]) return false;
        }
      }
    }
  }
  if (pin.required_conflict) {
    for (const [key, expectedEnds] of Object.entries(pin.required_conflict)) {
      const conflictEnds = [];
      for (const row of quarters) {
        const field = row[key];
        if (!isPlainObject(field)) return false;
        if (field.status === "conflict") {
          if (!unknownFieldClean(field)) return false;
          if (field.reason !== "alias_same_period_conflict") return false;
          conflictEnds.push(row.end);
        }
      }
      if (conflictEnds.length !== expectedEnds.length) return false;
      if (expectedEnds.some((end, index) => conflictEnds[index] !== end)) return false;
    }
  }
  if (ticker === "CAT" || ticker === "AVGO") {
    if (quarters.some((row) => row.net_income.status === "measured")) return false;
  }
  return true;
}

function receiptsOk(payload, pin) {
  const receipts = payload.receipts;
  if (!Array.isArray(receipts) || receipts.length !== pin.receipt_count) return false;
  const seen = new Set();
  for (const row of receipts) {
    if (!receiptDisplayable(row, CANDIDATE_COMPANY_HISTORY_FIXED_AS_OF)) return false;
    if (!accessionOk(row.accn) || typeof row.tag !== "string" || !row.tag) return false;
    if (typeof row.form !== "string" || !row.form) return false;
    const key = canonicalJson(row);
    if (seen.has(key)) return false;
    seen.add(key);
  }
  return seen.size === receipts.length;
}

function measuredMoneyOk(payload) {
  const receiptsByAccn = receiptIndex(payload.receipts);
  receiptsByAccn._rows = payload.receipts;
  for (const row of payload.quarters) {
    for (const key of MONEY_KEYS) {
      const field = row[key];
      if (field.status === "measured") {
        if (!fieldDisplayable(field, CANDIDATE_COMPANY_HISTORY_FIXED_AS_OF, key, row, receiptsByAccn)) return false;
      } else if (!unknownFieldClean(field)) {
        return false;
      }
    }
    if (row.operating_margin.status === "measured") {
      if (!fieldDisplayable(row.operating_margin, CANDIDATE_COMPANY_HISTORY_FIXED_AS_OF, "operating_margin", row, receiptsByAccn)) {
        return false;
      }
    } else if (!unknownFieldClean(row.operating_margin)) {
      return false;
    }
  }
  return true;
}

export function isCandidateCompanyHistoryTicker(ticker) {
  return CANDIDATE_COMPANY_HISTORY_TICKERS.includes(String(ticker || "").trim().toUpperCase());
}

export function candidateCompanyHistoryPath() {
  return "";
}

export function classifyCandidateCompanyHistoryPayload(payload, options = {}) {
  if (!isPlainObject(payload)) return closed("Candidate company history payload is missing.", "unverified");
  if (payload.schema_id !== CANDIDATE_COMPANY_HISTORY_SCHEMA_ID) {
    return closed("Candidate company history schema is not reviewed.", "unverified");
  }
  if (payload.ok !== true) {
    return closed(payload.reason || "Candidate company history is unavailable.", payload.status || "unavailable");
  }
  if (payload.audience !== CANDIDATE_COMPANY_HISTORY_AUDIENCE) {
    return closed("Candidate company history audience is not authorized.", "unavailable");
  }
  if (payload.authorized !== true || payload.authorization !== CANDIDATE_COMPANY_HISTORY_AUTHORIZATION) {
    return closed("Candidate company history is not authorized for this audience.", "unavailable");
  }
  if (payload.as_of !== CANDIDATE_COMPANY_HISTORY_FIXED_AS_OF) {
    return closed("Candidate company history cutoff is not the reviewed as-of date.", "invalid");
  }
  const ticker = String(payload.ticker || "").trim().toUpperCase();
  const expected = options.expectedTicker == null ? "" : String(options.expectedTicker).trim().toUpperCase();
  if (expected && expected !== ticker) {
    return closed("Candidate company history ticker does not match the selected company.", "rejected");
  }
  if (!isCandidateCompanyHistoryTicker(ticker)) {
    return closed("This ticker is not in the candidate reviewed set. No fallback quarters are shown.", "rejected");
  }
  const pin = REVIEWED_PINS[ticker];
  if (payload.source_profile !== pin.source_profile) {
    return closed("Candidate company history source profile does not match the reviewed source.", "unverified");
  }
  if (payload.status !== pin.status || (payload.reason ?? null) !== pin.reason) {
    return closed("Candidate company history status does not match the reviewed pin.", "unverified");
  }
  if (payload.pit_certified !== false || payload.pit_eligible !== false || payload.backtest_eligible !== false) {
    return closed("Candidate company history cannot claim PIT or backtest eligibility.", "unverified");
  }
  if (payload.alpha != null || payload.consensus != null || payload.recommendation != null || payload.valuation != null) {
    return closed("Candidate company history cannot claim alpha, consensus, recommendation, or valuation.", "unverified");
  }
  if (payload.promotion !== false || payload.production_integration !== false) {
    return closed("Candidate company history is not a production or promotion payload.", "unverified");
  }
  if (!identityOk(ticker, payload.identity, pin)) {
    return closed("Candidate company history identity does not match the reviewed CIK and name.", "unverified");
  }
  if (!signedProvenanceOk(ticker, payload.provenance, pin)) {
    return closed("Candidate company history signed provenance does not match the reviewed pins.", "unverified");
  }
  if (!quarterWindowOk(payload.quarters) || payload.quarter_count !== 12 || payload.max_quarters !== 12) {
    return closed("Candidate company history does not contain twelve contiguous reviewed quarters.", "unverified");
  }
  if (!requiredUnknownsOk(ticker, payload.quarters, pin)) {
    return closed("Candidate company history unknown metrics do not match the reviewed gaps.", "unverified");
  }
  if (!receiptsOk(payload, pin)) {
    return closed("Candidate company history receipts are incomplete, duplicated, or ineligible.", "unverified");
  }
  if (!measuredMoneyOk(payload)) {
    return closed("Candidate company history monetary fields failed USD raw/millions or receipt checks.", "unverified");
  }
  if (!reviewedDigestsOk(payload, pin)) {
    return closed("Candidate company history row or receipt digest does not match the reviewed adapter output.", "unverified");
  }
  return { ok: true, status: payload.status, reason: payload.reason, ticker };
}

function clockHtml(value) {
  const clock = measuredDate(value);
  if (!clock) return `<span class="rcch-unknown">${UNKNOWN}</span>`;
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
  if (!dateOnly && !intra) return `<span class="rcch-unknown">${UNKNOWN}</span>`;
  const dateBit = dateOnly ? `date-only ${clockHtml(dateOnly)}` : `date-only ${UNKNOWN}`;
  const intraBit = intra
    ? `intraday <time datetime="${escapeHtml(intra)}" title="${escapeHtml(intra)}">${escapeHtml(intra)}</time>`
    : "intraday Unknown";
  return `${dateBit} · ${intraBit} · ${html(basis)} · not PIT/backtest eligible`;
}

function driverValue(field, kind, asOf, quarter, receiptsByAccn) {
  if (!fieldDisplayable(field, asOf, kind, quarter, receiptsByAccn)) return UNKNOWN;
  if (kind === "operating_margin") {
    const ratio = measuredNumber(field.raw ?? field.value);
    return ratio == null ? UNKNOWN : `${formatMeasured(ratio * 100, 2)}%`;
  }
  const raw = jsUsdRaw(field);
  if (raw == null) return UNKNOWN;
  return `${formatMeasured(raw / 1e6)}m`;
}

function driverCell(field, kind, asOf, quarter, receiptsByAccn) {
  const value = driverValue(field, kind, asOf, quarter, receiptsByAccn);
  const displayable = fieldDisplayable(field, asOf, kind, quarter, receiptsByAccn);
  const derived = displayable && field.derived === true;
  const reason = isPlainObject(field) && field.status !== "measured" ? field.reason : "";
  const label = derived ? ` <small class="rcch-derived">${html(field.derivation, "derived")}</small>` : "";
  const provenance = isPlainObject(field) && isPlainObject(field.provenance) ? field.provenance : null;
  const residual =
    displayable && provenance && provenance.rounding_residual_raw != null && provenance.rounding_residual_raw !== 0
      ? ` <small class="rcch-residual">basis ${html(provenance.derivation_basis, "annual_minus_first_three")}; nine-month residual ${html(
          provenance.rounding_residual_raw,
        )}; method not switched</small>`
      : "";
  const note = reason ? ` <small class="rcch-reason">${html(reason)}</small>` : "";
  return `<td class="mono-nums" data-rcch-driver="${escapeHtml(kind)}">${html(value)}${label}${residual}${note}</td>`;
}

function receiptLine(field, asOf, kind, quarter, receiptsByAccn) {
  if (!fieldDisplayable(field, asOf, kind, quarter, receiptsByAccn)) {
    return UNKNOWN;
  }
  const p = field.provenance;
  const accnBits = [p.numerator_accn, p.denominator_accn, p.accn].filter(Boolean);
  const bits = [
    p.tag,
    p.form,
    ...accnBits,
    p.filed,
    p.accepted_at,
    p.availability_basis,
    p.derivation_basis,
    p.rounding_residual_raw != null && p.rounding_residual_raw !== 0 ? `residual ${p.rounding_residual_raw}` : "",
    p.start && p.end ? `${p.start}→${p.end}` : p.end,
  ]
    .filter(Boolean)
    .map((item) => displayText(item, ""));
  return bits.length ? bits.join(" · ") : UNKNOWN;
}

function tableHtml(quarters, asOf, receiptsByAccn) {
  const body = quarters
    .map((row) => {
      const period = `${displayText(row.fiscal_period, "")} ${displayText(row.fiscal_year, "")}`.trim();
      return `<tr data-period-end="${html(row.end, "")}" data-fiscal-period="${html(row.fiscal_period, "")}">
        <th scope="row">${html(period || UNKNOWN)}</th>
        <td>${clockHtml(row.start)}</td>
        <td>${clockHtml(row.end)}</td>
        ${DRIVER_COLUMNS.map(([key]) => driverCell(row[key], key, asOf, row, receiptsByAccn)).join("")}
        <td>${html(row.derived === true ? "derived" : "reported")}</td>
      </tr>`;
    })
    .join("");
  return `<p class="rcch-scroll-hint">Scroll sideways to see all columns.</p>
  <div class="rcch-table-wrap" tabindex="0" role="region" aria-label="Candidate quarterly operating drivers">
    <table class="rcch-table">
      <caption>Original 10-Q/10-K prints cut off by filed date. Derived quarters stay labeled. Missing stays Unknown.</caption>
      <thead>
        <tr>
          <th scope="col">Fiscal period</th>
          <th scope="col">Start</th>
          <th scope="col">End</th>
          ${DRIVER_COLUMNS.map(([, label]) => `<th scope="col" class="rcch-num">${html(label)}</th>`).join("")}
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

function latestProofHtml(row, asOf, receiptsByAccn) {
  if (!row) return "";
  const revenue = row.revenue;
  const proofField = fieldDisplayable(revenue, asOf, "revenue", row, receiptsByAccn) ? revenue : row.net_income;
  const provenance = isPlainObject(proofField) && isPlainObject(proofField.provenance) ? proofField.provenance : {};
  const filed = provenance.filed || "";
  const accepted = provenance.accepted_at || "";
  return `<section class="rcch-latest" aria-labelledby="rcch-latest-heading">
    <h3 id="rcch-latest-heading">Latest quarter and filing proof</h3>
    <p class="rcch-latest-period">${html(row.fiscal_period)} ${html(row.fiscal_year, "")} ending ${clockHtml(row.end)} · ${html(
      row.derived === true ? "derived" : "reported",
    )}</p>
    <div class="rcch-kpis">
      <article class="rcch-kpi"><span>Revenue</span><strong class="mono-nums">${html(
        driverValue(row.revenue, "revenue", asOf, row, receiptsByAccn),
      )}</strong></article>
      <article class="rcch-kpi"><span>Operating income</span><strong class="mono-nums">${html(
        driverValue(row.operating_income, "operating_income", asOf, row, receiptsByAccn),
      )}</strong></article>
      <article class="rcch-kpi"><span>Net income</span><strong class="mono-nums">${html(
        driverValue(row.net_income, "net_income", asOf, row, receiptsByAccn),
      )}</strong></article>
      <article class="rcch-kpi"><span>Operating cash flow</span><strong class="mono-nums">${html(
        driverValue(row.operating_cash_flow, "operating_cash_flow", asOf, row, receiptsByAccn),
      )}</strong></article>
    </div>
    <p class="rcch-proof">Accession ${html(provenance.accn)} · filed ${clockHtml(filed)} · accepted ${
      measuredAcceptance(accepted)
        ? `<time datetime="${escapeHtml(accepted)}">${escapeHtml(accepted)}</time>`
        : UNKNOWN
    } · date-only filing and intraday acceptance stay distinct · not PIT/backtest eligible</p>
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

function chartHtml(quarters, asOf, receiptsByAccn) {
  const ordered = [...quarters].sort((left, right) => String(left.end || "").localeCompare(String(right.end || "")));
  const series = ordered.map((row) => ({
    label: compactQuarterLabel(row),
    fullLabel: `${displayText(row.fiscal_period, "")} ${displayText(row.fiscal_year, "")}`.trim(),
    revenue: fieldDisplayable(row.revenue, asOf, "revenue", row, receiptsByAccn) ? jsUsdRaw(row.revenue) : null,
    netIncome: fieldDisplayable(row.net_income, asOf, "net_income", row, receiptsByAccn) ? jsUsdRaw(row.net_income) : null,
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
          ? `<rect class="rcch-bar-unknown" x="${x + 4}" y="${zeroY - 8}" width="${barW}" height="8"><title>${escapeHtml(
              item.fullLabel,
            )} revenue Unknown</title></rect>`
          : (() => {
              const y = item.revenue >= 0 ? yFor(item.revenue) : zeroY;
              const h = Math.max(Math.abs(yFor(item.revenue) - zeroY), item.revenue === 0 ? 0 : 1);
              return `<rect class="rcch-bar-revenue" data-rcch-sign="${item.revenue < 0 ? "negative" : "nonnegative"}" x="${x + 4}" y="${y}" width="${barW}" height="${h}"><title>${escapeHtml(
                item.fullLabel,
              )} revenue ${escapeHtml(formatMeasured(item.revenue, 0))}</title></rect>`;
            })();
      const niBar =
        item.netIncome == null
          ? `<rect class="rcch-bar-unknown" x="${x + group / 2}" y="${zeroY - 8}" width="${barW}" height="8"><title>${escapeHtml(
              item.fullLabel,
            )} net income Unknown</title></rect>`
          : (() => {
              const y = item.netIncome >= 0 ? yFor(item.netIncome) : zeroY;
              const h = Math.max(Math.abs(yFor(item.netIncome) - zeroY), item.netIncome === 0 ? 0 : 1);
              return `<rect class="rcch-bar-income" data-rcch-sign="${item.netIncome < 0 ? "negative" : "nonnegative"}" x="${x + group / 2}" y="${y}" width="${barW}" height="${h}"><title>${escapeHtml(
                item.fullLabel,
              )} net income ${escapeHtml(formatMeasured(item.netIncome, 0))}</title></rect>`;
            })();
      const labelX = x + group / 2;
      return `${revBar}${niBar}<text class="rcch-axis-label" x="${labelX}" y="${height - 12}" text-anchor="middle">${escapeHtml(
        item.label,
      )}</text>`;
    })
    .join("");
  const axis = `<line class="rcch-baseline" x1="${padL}" y1="${zeroY}" x2="${width - padR}" y2="${zeroY}"></line>
    <text class="rcch-axis-label" x="${padL - 6}" y="${yFor(maxV) + 4}" text-anchor="end">${escapeHtml(axisLabel(maxV))}</text>
    <text class="rcch-axis-label" x="${padL - 6}" y="${zeroY + 4}" text-anchor="end">0</text>
    ${
      minV < 0
        ? `<text class="rcch-axis-label" x="${padL - 6}" y="${yFor(minV) + 4}" text-anchor="end">${escapeHtml(axisLabel(minV))}</text>`
        : ""
    }`;
  return `<section class="rcch-chart-section" aria-labelledby="rcch-chart-heading">
    <h3 id="rcch-chart-heading">Twelve-quarter revenue and net income</h3>
    <p class="rcch-chart-legend"><span class="rcch-swatch rcch-bar-revenue"></span> Revenue <span class="rcch-swatch rcch-bar-income"></span> Net income <span class="rcch-swatch rcch-bar-unknown"></span> Unknown</p>
    <div class="rcch-chart-wrap" tabindex="0" role="region" aria-label="Candidate twelve-quarter operating chart">
      <svg class="rcch-chart" viewBox="0 0 ${width} ${height}" role="img" aria-label="Signed revenue and net income by quarter. Unknown net income stays unlabeled as a measured bar.">${axis}${bars}</svg>
    </div>
  </section>`;
}

function receiptsHtml(payload, quarters, asOf, receiptsByAccn) {
  const receipts = Array.isArray(payload.receipts)
    ? payload.receipts.filter((row) => receiptDisplayable(row, asOf))
    : [];
  const receiptItems = receipts
    .map((row) => {
      return `<li>
        <strong>${html(row.accn)}</strong>
        · filed ${clockHtml(row.filed)}
        · ${availabilityHtml(row)}
        · ${html(row.form)}
        · ${html(row.tag)}
        · ${html(row.fiscal_period)} ending ${clockHtml(row.period_end || row.end)}
        ${row.derived_use === true ? "· used in derived quarter" : ""}
      </li>`;
    })
    .join("");
  const pointItems = quarters
    .map((row) => {
      const lines = DRIVER_COLUMNS.map(([key, label]) => {
        return `<li>${html(label)}: ${html(receiptLine(row[key], asOf, key, row, receiptsByAccn))}</li>`;
      }).join("");
      return `<article class="rcch-receipt">
        <h4>${html(row.fiscal_period)} ${html(row.fiscal_year, "")} ending ${clockHtml(row.end)}</h4>
        <ul>${lines}</ul>
      </article>`;
    })
    .join("");
  return `<section class="rcch-section" aria-labelledby="rcch-receipts">
    <h3 id="rcch-receipts">Filing receipts</h3>
    <p>Each measured point keeps accession, tag, period, original filed date, and date-only versus intraday availability. Availability is not PIT or backtest eligible.</p>
    <div class="rcch-receipt-scroll" tabindex="0" role="region" aria-label="Candidate filing receipt evidence">
      <ul class="rcch-receipt-list">${receiptItems || `<li>No filing receipts.</li>`}</ul>
      <div class="rcch-receipts">${pointItems || `<p class="rcch-unknown">No point receipts.</p>`}</div>
    </div>
  </section>`;
}

function docsHtml(payload) {
  const caveats = Array.isArray(payload.caveats) && payload.caveats.length ? payload.caveats : STANDING_LIMITS;
  const history = isPlainObject(payload.provenance) && isPlainObject(payload.provenance.reviewed_history)
    ? payload.provenance.reviewed_history
    : {};
  return `<details class="rcch-docs">
    <summary>Sources, vintage, signed provenance, and limits</summary>
    <ul>${caveats.map((item) => `<li>${html(item)}</li>`).join("")}</ul>
    <p>Vintage: ${html(payload.vintage, "latest_vintage_non_pit")}. Point-in-time certified: no. PIT eligible: no. Backtest eligible: no.</p>
    <p class="rcch-signed">Reviewed quarter digest ${html(isPlainObject(payload) && payload.ticker && REVIEWED_PINS[payload.ticker] ? REVIEWED_PINS[payload.ticker].quarters_sha256 : "")} · receipt digest ${html(isPlainObject(payload) && payload.ticker && REVIEWED_PINS[payload.ticker] ? REVIEWED_PINS[payload.ticker].receipts_sha256 : "")}</p>
  </details>`;
}

function closedHtml(reason, status) {
  const safeStatus = displayText(status, "unavailable").toLowerCase();
  return `<div class="research-candidate-company-history" data-rcch-status="${escapeHtml(safeStatus)}">
    <header class="rcch-hero">
      <p class="rcch-kicker">APEX Candidate Company Operating History</p>
      <h2>${html(CANDIDATE_COMPANY_HISTORY_HEADING)}</h2>
      <p class="rcch-lead">Candidate historical quarterly operating data. This is not a backtest, not alpha, and not the production 3-name Company History view.</p>
      <p class="rcch-banner" data-rcch-banner="${escapeHtml(safeStatus)}">${html(reason || "Candidate company operating history is unavailable.")}</p>
    </header>
    ${docsHtml({})}
  </div>`;
}

export function candidateCompanyHistoryUnsupportedHtml(ticker) {
  return `<div class="research-candidate-company-history" data-rcch-status="unverified" role="status">
    <p class="rcch-kicker">APEX Candidate Company Operating History</p>
    <h2>${html(CANDIDATE_COMPANY_HISTORY_HEADING)}</h2>
    <p>${html(ticker || "This ticker")} is not in the candidate reviewed set. Coverage is MSFT, CAT, AMZN, AVGO, AMD, META, GOOGL, and WMT as of ${html(
      CANDIDATE_COMPANY_HISTORY_FIXED_AS_OF,
    )}.</p>
    <p class="muted">Not yet verified is not a measured zero. No fallback quarters are shown.</p>
  </div>`;
}

export function researchCandidateCompanyHistoryHtml(payload, options = {}) {
  const gate = classifyCandidateCompanyHistoryPayload(payload, options);
  if (!gate.ok) return closedHtml(gate.reason, gate.status);
  const data = payload;
  const status = displayText(data.status, "unknown").toLowerCase();
  const asOf = measuredDate(data.as_of);
  const quarters = data.quarters;
  const receiptsByAccn = receiptIndex(data.receipts);
  receiptsByAccn._rows = data.receipts;
  const identity = data.identity;
  const banner =
    "Candidate historical operating history from independently reviewed quarantine artifacts. Identity is latest-known, not historical point-in-time. Original filed-date cutoff. Not consensus, not a recommendation, not alpha, and not a backtest.";
  return `<div class="research-candidate-company-history" data-rcch-status="${escapeHtml(status)}" data-rcch-ticker="${escapeHtml(data.ticker)}">
    <header class="rcch-hero">
      <p class="rcch-kicker">APEX Candidate Company Operating History</p>
      <h2>${html(CANDIDATE_COMPANY_HISTORY_HEADING)}</h2>
      <p class="rcch-lead">${html(identity.entity_name)} · CIK ${html(identity.cik)} · identity latest-known, not historical PIT</p>
      <p class="rcch-banner" data-rcch-banner="${escapeHtml(status)}">${banner}</p>
      <p class="rcch-asof">As of ${clockHtml(data.as_of)} · ${html(String(quarters.length))} quarters · vintage ${html(
        data.vintage,
        "latest_vintage_non_pit",
      )} · status ${html(status)}</p>
    </header>
    <div class="rcch-kpis">
      <article class="rcch-kpi"><span>Ticker</span><strong>${html(data.ticker)}</strong></article>
      <article class="rcch-kpi"><span>Quarters</span><strong class="mono-nums">${html(formatMeasured(quarters.length, 0))}</strong></article>
      <article class="rcch-kpi"><span>As-of cutoff</span><strong>${html(measuredDate(data.as_of) || UNKNOWN)}</strong></article>
      <article class="rcch-kpi"><span>PIT certified</span><strong>no</strong></article>
      <article class="rcch-kpi"><span>PIT / backtest eligible</span><strong>no</strong></article>
      <article class="rcch-kpi"><span>Coverage</span><strong>${html(status)}</strong></article>
    </div>
    ${latestProofHtml(latestQuarter(quarters), asOf, receiptsByAccn)}
    ${chartHtml(quarters, asOf, receiptsByAccn)}
    ${tableHtml(quarters, asOf, receiptsByAccn)}
    ${receiptsHtml(data, quarters, asOf, receiptsByAccn)}
    ${docsHtml(data)}
  </div>`;
}
