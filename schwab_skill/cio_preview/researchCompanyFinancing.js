/**
 * CIO Brain company financing / capital structure panel.
 * Read-only cached SEC context. Unknown stays Unknown. Capex sign is not reversed.
 *
 * Version: cio_company_financing_ui_v2
 */

export const COMPANY_FINANCING_VERSION = "cio_company_financing_ui_v2";
export const COMPANY_FINANCING_PATH = "/api/research-desk/company-financing";
export const COMPANY_FINANCING_CSS_HREF = "/researchCompanyFinancing.css";
export const COMPANY_FINANCING_HEADING = "Company financing";
export const COMPANY_FINANCING_TICKERS = Object.freeze(["AAPL", "NVDA", "CVX", "AMAT", "LRCX", "KLAC", "ACMR", "AEHR"]);
export const COMPANY_FINANCING_SCHEMA = "research_company_financing_v1";
export const COMPANY_FINANCING_AS_OF = "2026-12-29";

const UNKNOWN = "Unknown";
const DATE_RE = /^(\d{4})-(\d{2})-(\d{2})$/;
const ISO_RE = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})(?:\.\d{1,9})?Z$/;
const SHA_RE = /^[0-9a-fA-F]{64}$/;
const ACCN_RE = /^\d{10}-\d{2}-\d{6}$/;
const PERIOD_RE = /^[0-9]{4}(?:Q[1-4]|FY)$/;
const STATUSES = new Set(["ok", "partial", "unavailable", "invalid"]);
const BASE_METRICS = ["cash_usd", "debt_usd", "equity_usd", "operating_cash_flow_usd", "capex_usd"];
const DERIVED_METRICS = ["net_debt_usd", "debt_equity", "free_cash_flow_usd"];
const METRICS = [
  "cash_usd",
  "debt_usd",
  "net_debt_usd",
  "equity_usd",
  "debt_equity",
  "operating_cash_flow_usd",
  "capex_usd",
  "free_cash_flow_usd",
];
const RECEIPT_KEYS = ["accession", "accepted_at", "filed", "concept", "unit", "value", "source_sha256"];
const CIK_MAP_SHA256 = "737c2f45912dade2bb043ba3315c320736f70e18575383c0f8f81393f339d953";
const CONCEPT_MAP = Object.freeze({
  cash_usd: Object.freeze(["CashAndCashEquivalentsAtCarryingValue"]),
  debt_usd: Object.freeze([
    "LongTermDebt",
    "LongTermDebtCurrent",
    "LongTermDebtNoncurrent",
    "CommercialPaper",
    "ShortTermBorrowings",
    "DebtCurrent",
  ]),
  equity_usd: Object.freeze([
    "StockholdersEquity",
    "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest",
  ]),
  operating_cash_flow_usd: Object.freeze(["NetCashProvidedByUsedInOperatingActivities"]),
  capex_usd: Object.freeze(["PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets"]),
});
const REVIEWED_PINS = Object.freeze({
  AAPL: {
    cik: "0000320193",
    companyfacts_member: "CIK0000320193.json",
    companyfacts_sha256: "f085735b4d08fb116ade18d24247ffabe11df8eb52eae6556b165831f15ef1ad",
    submissions_sha256: "221a81c10669d7a810d5ced67d05a99b87751a0ea497564b2c52ac51786ee0b6",
    cik_map_sha256: CIK_MAP_SHA256,
  },
  NVDA: {
    cik: "0001045810",
    companyfacts_member: "CIK0001045810.json",
    companyfacts_sha256: "7988499a02062e73c52c5e49154dcd9c69f82a1d0809af3b5432f087e701de66",
    submissions_sha256: "eb8fee5ad3a03994d7bab7b41140ed84d7a3db7ba2887be2b3d6363b7dccde71",
    cik_map_sha256: CIK_MAP_SHA256,
  },
  CVX: {
    cik: "0000093410",
    companyfacts_member: "CIK0000093410.json",
    companyfacts_sha256: "43eaec6a9fa044700a81b6c2283acf92d0e29e710c1c33150429ef5e68e70336",
    submissions_sha256: "de3241d46a1f7a8b61024bd5da4a9713866c15e4e6b00bb17de6ffaa78362f76",
    cik_map_sha256: CIK_MAP_SHA256,
  },
  AMAT: {
    cik: "0000006951",
    companyfacts_member: "CIK0000006951.json",
    companyfacts_sha256: "7113a5f5e94e1c64fc1e6ce049e0f938af9a6d324bd38b696d460c8ab678eacf",
    submissions_sha256: "8828b860e4acf403ff26f24ed3b36b811c0cc141c00b96aecbf990842bac4cb2",
    cik_map_sha256: CIK_MAP_SHA256,
  },
  LRCX: {
    cik: "0000707549",
    companyfacts_member: "CIK0000707549.json",
    companyfacts_sha256: "46289dd93caeb9cf61ad8a0884f51999549c8179f17ad7b0ef9bdadfe9aff626",
    submissions_sha256: "98940affa0f846e923ced8dda46cd2a3cebfb0115c636ceecf4cc603d5819acf",
    cik_map_sha256: CIK_MAP_SHA256,
  },
  KLAC: {
    cik: "0000319201",
    companyfacts_member: "CIK0000319201.json",
    companyfacts_sha256: "8ea6c6f7736584ef70736dfcaea371bcad8d442708a590ad93332f13cff9125f",
    submissions_sha256: "3eb76cfb6d67ca130730955560ed1710edb7a8a18e30a046c2b0a8d0d361a45f",
    cik_map_sha256: CIK_MAP_SHA256,
  },
  ACMR: {
    cik: "0001680062",
    companyfacts_member: "CIK0001680062.json",
    companyfacts_sha256: "a8c14bb57c99cb5ee290961b9659da3e52e65d2b3c6107105a08636244ddddf1",
    submissions_sha256: "b1002c2bf4c398d64a01ff64071ad6bd28968a31c49cff4eaf10608f8083e3f9",
    cik_map_sha256: CIK_MAP_SHA256,
  },
  AEHR: {
    cik: "0001040470",
    companyfacts_member: "CIK0001040470.json",
    companyfacts_sha256: "2db889c59130bf07549930fcf6f0f38e3dc16ef4387c6f4668490c0c3de4fdf7",
    submissions_sha256: "a99cad9ac1d51feb1e78c5090af51e8cfadac8cfc858bc2328e91bc32085498a",
    cik_map_sha256: CIK_MAP_SHA256,
  },
});

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function isPlainObject(value) {
  return Boolean(value) && typeof value === "object" && !Array.isArray(value);
}

function finiteNumber(value) {
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}

function almostEqual(left, right) {
  if (left == null || right == null) return left == null && right == null;
  return Math.abs(left - right) <= 1e-9 * Math.max(1, Math.abs(left), Math.abs(right));
}

function gregorianUtc(year, month, day, hour = 0, minute = 0, second = 0) {
  if (month < 1 || month > 12 || day < 1 || day > 31) return null;
  if (hour > 23 || minute > 59 || second > 59) return null;
  const stamp = new Date(Date.UTC(year, month - 1, day, hour, minute, second));
  if (
    stamp.getUTCFullYear() !== year ||
    stamp.getUTCMonth() !== month - 1 ||
    stamp.getUTCDate() !== day ||
    stamp.getUTCHours() !== hour ||
    stamp.getUTCMinutes() !== minute ||
    stamp.getUTCSeconds() !== second
  ) {
    return null;
  }
  return stamp;
}

function parseDateOnly(value) {
  if (typeof value !== "string") return null;
  const match = DATE_RE.exec(value);
  if (!match) return null;
  return gregorianUtc(Number(match[1]), Number(match[2]), Number(match[3])) ? value : null;
}

function parseIso(value) {
  if (typeof value !== "string") return null;
  const match = ISO_RE.exec(value);
  if (!match) return null;
  return gregorianUtc(
    Number(match[1]),
    Number(match[2]),
    Number(match[3]),
    Number(match[4]),
    Number(match[5]),
    Number(match[6]),
  )
    ? value
    : null;
}

function isoDate(value) {
  return typeof value === "string" ? value.slice(0, 10) : null;
}

function unwrapPayload(payload) {
  if (!isPlainObject(payload)) return payload;
  if (payload.ok === true && isPlainObject(payload.data) && "read_only" in payload.data) {
    return payload.data;
  }
  if (payload.ok === false) {
    return {
      schema_id: COMPANY_FINANCING_SCHEMA,
      read_only: true,
      research_only: true,
      promotion: false,
      qualification: false,
      pit_eligible: false,
      status: "unavailable",
      ticker: "",
      as_of: null,
      rows: [],
      reason: payload.error || "unavailable",
    };
  }
  return payload;
}

function fail(reason, extra = {}) {
  return {
    ok: false,
    status: extra.status || "invalid",
    reason,
    ticker: extra.ticker || "",
    as_of: extra.as_of || null,
    rows: [],
  };
}

function syntheticMarker(data) {
  const reason = typeof data?.reason === "string" ? data.reason.toLowerCase() : "";
  const pins = isPlainObject(data?.source_pins) ? data.source_pins : {};
  const member = typeof pins.companyfacts_member === "string" ? pins.companyfacts_member : "";
  return reason.includes("synthetic") || pins.cik === "0000000000" || member.startsWith("SYNTHETIC_");
}

function pinsOk(data, ticker) {
  const pins = data.source_pins;
  if (!isPlainObject(pins)) return false;
  if (pins.abspath_omitted !== true) return false;
  if (typeof pins.cik !== "string" || typeof pins.companyfacts_member !== "string") return false;
  if (!SHA_RE.test(pins.companyfacts_sha256 || "") || !SHA_RE.test(pins.submissions_sha256 || "") || !SHA_RE.test(pins.cik_map_sha256 || "")) {
    return false;
  }
  if (syntheticMarker(data)) return false;
  const expected = REVIEWED_PINS[ticker];
  return Boolean(
    expected &&
      pins.cik === expected.cik &&
      pins.companyfacts_member === expected.companyfacts_member &&
      pins.companyfacts_sha256 === expected.companyfacts_sha256 &&
      pins.submissions_sha256 === expected.submissions_sha256 &&
      pins.cik_map_sha256 === expected.cik_map_sha256,
  );
}

function clocksPrecedePeriod(periodEnd, filed, acceptedAt) {
  return periodEnd <= filed && periodEnd <= isoDate(acceptedAt);
}

function receiptOk(item, row, asOf, sourceSha, metric) {
  if (!isPlainObject(item)) return false;
  if (RECEIPT_KEYS.some((key) => !(key in item))) return false;
  if (typeof item.accession !== "string" || !ACCN_RE.test(item.accession)) return false;
  if (!parseIso(item.accepted_at) || !parseDateOnly(item.filed)) return false;
  if (item.accession !== row.accession || item.accepted_at !== row.accepted_at || item.filed !== row.filed) return false;
  if (item.filed > asOf || isoDate(item.accepted_at) > asOf) return false;
  if (!clocksPrecedePeriod(row.period_end, item.filed, item.accepted_at)) return false;
  if (typeof item.concept !== "string" || !CONCEPT_MAP[metric]?.includes(item.concept)) return false;
  if (item.unit !== "USD") return false;
  if (finiteNumber(item.value) == null) return false;
  if (typeof item.source_sha256 !== "string" || !SHA_RE.test(item.source_sha256)) return false;
  if (sourceSha && item.source_sha256 !== sourceSha) return false;
  return true;
}

function conceptValue(receipts, concept) {
  const hit = receipts.find((item) => item.concept === concept);
  return hit ? hit.value : null;
}

function debtParity(debt, receipts) {
  if (debt == null) return receipts.length === 0;
  if (!receipts.length) return false;
  const ltd = conceptValue(receipts, "LongTermDebt");
  const current = conceptValue(receipts, "LongTermDebtCurrent");
  const noncurrent = conceptValue(receipts, "LongTermDebtNoncurrent");
  const commercial = conceptValue(receipts, "CommercialPaper");
  const shortTerm = conceptValue(receipts, "ShortTermBorrowings");
  const debtCurrent = conceptValue(receipts, "DebtCurrent");
  const extra = (commercial || 0) + (shortTerm || 0);
  if (ltd != null && current != null && noncurrent != null) {
    if (!almostEqual(ltd, current + noncurrent)) return false;
    if (debtCurrent != null && !almostEqual(debtCurrent, current + extra)) return false;
    return almostEqual(debt, ltd + extra);
  }
  if (ltd == null && current != null && noncurrent != null) {
    if (shortTerm != null && almostEqual(shortTerm, current)) return false;
    if (debtCurrent != null && !almostEqual(debtCurrent, current + extra)) return false;
    return almostEqual(debt, current + noncurrent + extra);
  }
  if (
    ltd != null &&
    current == null &&
    noncurrent == null &&
    commercial == null &&
    shortTerm == null &&
    debtCurrent == null
  ) {
    return receipts.length === 1 && almostEqual(ltd, debt);
  }
  return false;
}

function directParity(metric, value, receipts) {
  if (value == null) return receipts.length === 0;
  if (!receipts.length) return false;
  if (metric === "debt_usd") return debtParity(value, receipts);
  return receipts.every((item) => almostEqual(item.value, value));
}

function derivedOk(row) {
  const net = row.cash_usd == null || row.debt_usd == null ? null : row.debt_usd - row.cash_usd;
  if (!almostEqual(row.net_debt_usd, net)) return false;
  const ratio =
    row.debt_usd == null || row.equity_usd == null || !(row.equity_usd > 0) ? null : row.debt_usd / row.equity_usd;
  if (!almostEqual(row.debt_equity, ratio)) return false;
  let fcf = null;
  if (row.operating_cash_flow_usd != null && row.capex_usd != null && row.capex_usd >= 0) {
    fcf = row.operating_cash_flow_usd - row.capex_usd;
  }
  return almostEqual(row.free_cash_flow_usd, fcf);
}

function classifyRow(row, asOf, sourceSha) {
  if (!isPlainObject(row)) return { ok: false, reason: "row_not_object" };
  if (!parseDateOnly(row.period_end)) return { ok: false, reason: "period_end_invalid" };
  if (typeof row.fiscal_period !== "string" || !PERIOD_RE.test(row.fiscal_period)) {
    return { ok: false, reason: "fiscal_period_invalid" };
  }
  if (typeof row.accession !== "string" || !ACCN_RE.test(row.accession)) return { ok: false, reason: "accession_invalid" };
  if (!parseIso(row.accepted_at) || !parseDateOnly(row.filed)) return { ok: false, reason: "row_clock_invalid" };
  if (row.filed > asOf || isoDate(row.accepted_at) > asOf || row.period_end > asOf) {
    return { ok: false, reason: "row_after_as_of" };
  }
  if (!clocksPrecedePeriod(row.period_end, row.filed, row.accepted_at)) {
    return { ok: false, reason: "period_clock_invalid" };
  }
  for (const key of METRICS) {
    if (!(key in row)) return { ok: false, reason: "metric_missing" };
    if (row[key] !== null && finiteNumber(row[key]) == null) return { ok: false, reason: "metric_not_finite" };
  }
  if (row.fiscal_period.endsWith("FY")) {
    if (row.operating_cash_flow_usd != null || row.capex_usd != null || row.free_cash_flow_usd != null) {
      return { ok: false, reason: "fy_flow_not_null" };
    }
  }
  if (!isPlainObject(row.receipts)) return { ok: false, reason: "receipts_missing" };
  for (const key of DERIVED_METRICS) {
    const list = row.receipts[key];
    if (Array.isArray(list) && list.length) return { ok: false, reason: "derived_receipt_fabricated" };
  }
  for (const key of BASE_METRICS) {
    const list = row.receipts[key];
    if (!Array.isArray(list) || list.some((item) => !receiptOk(item, row, asOf, sourceSha, key))) {
      return { ok: false, reason: "receipt_invalid" };
    }
    if (!directParity(key, row[key], list)) return { ok: false, reason: row[key] == null ? "receipt_invalid" : "receipt_parity_invalid" };
  }
  if (!derivedOk(row)) return { ok: false, reason: "derived_mismatch" };
  if (row.reason != null && typeof row.reason !== "string") return { ok: false, reason: "row_reason_invalid" };
  return { ok: true, row };
}

export function classifyCompanyFinancingPayload(payload, { expectedTicker = "" } = {}) {
  const data = unwrapPayload(payload);
  if (!isPlainObject(data)) return fail("payload_not_object", { status: "unavailable" });
  if (data.schema_id !== COMPANY_FINANCING_SCHEMA) return fail("schema_invalid");
  if (data.read_only !== true || data.research_only !== true) return fail("research_flags_required");
  if (data.promotion !== false || data.qualification !== false) return fail("promotion_or_qualification");
  if (data.pit_eligible !== false) return fail("pit_eligible");
  if (!STATUSES.has(data.status)) return fail("status_invalid");
  if (data.status === "unavailable" || data.status === "invalid") {
    return {
      ok: false,
      status: data.status,
      reason: typeof data.reason === "string" && data.reason ? data.reason : data.status,
      ticker: typeof data.ticker === "string" ? data.ticker : "",
      as_of: data.as_of == null ? null : parseDateOnly(data.as_of),
      rows: [],
    };
  }
  const ticker = typeof data.ticker === "string" ? data.ticker.trim().toUpperCase() : "";
  if (!COMPANY_FINANCING_TICKERS.includes(ticker)) return fail("ticker_not_reviewed");
  if (expectedTicker && ticker !== String(expectedTicker).trim().toUpperCase()) {
    return fail("ticker_mismatch");
  }
  const asOf = parseDateOnly(data.as_of);
  if (!asOf || asOf !== COMPANY_FINANCING_AS_OF) return fail("as_of_invalid");
  if (!pinsOk(data, ticker)) return fail("source_pins_invalid");
  if (!Array.isArray(data.rows)) return fail("rows_missing");
  if (data.status === "ok" && (data.rows.length < 4 || data.rows.length > 8)) {
    return fail("quarter_count_invalid");
  }
  if (data.status === "partial" && (data.rows.length < 1 || data.rows.length > 8)) {
    return fail("quarter_count_invalid");
  }
  const rows = [];
  const seenEnds = new Set();
  const sourceSha = data.source_pins.companyfacts_sha256;
  for (const raw of data.rows) {
    const classified = classifyRow(raw, asOf, sourceSha);
    if (!classified.ok) return fail(classified.reason);
    if (seenEnds.has(classified.row.period_end)) return fail("duplicate_period");
    seenEnds.add(classified.row.period_end);
    rows.push(classified.row);
  }
  rows.sort((left, right) => (left.period_end < right.period_end ? -1 : left.period_end > right.period_end ? 1 : 0));
  return {
    ok: true,
    status: data.status,
    reason: typeof data.reason === "string" ? data.reason : null,
    ticker,
    as_of: asOf,
    rows,
    source_pins: data.source_pins,
    pit_eligible: false,
  };
}

function formatBillions(value) {
  if (value == null) return { text: UNKNOWN, raw: UNKNOWN, kind: "unknown" };
  const sign = value < 0 ? "negative" : value === 0 ? "zero" : "positive";
  const abs = Math.abs(value);
  if (abs > 0 && abs < 1_000_000_000) {
    const millions = value / 1_000_000;
    return {
      text: `${millions.toLocaleString("en-US", { maximumFractionDigits: 3, minimumFractionDigits: 3 })} USD m`,
      raw: `${value.toLocaleString("en-US")} USD`,
      kind: sign,
    };
  }
  const billions = value / 1_000_000_000;
  return {
    text: `${billions.toLocaleString("en-US", { maximumFractionDigits: 3, minimumFractionDigits: 2 })} USD bn`,
    raw: `${value.toLocaleString("en-US")} USD`,
    kind: sign,
  };
}

function formatRatio(value) {
  if (value == null) return { text: UNKNOWN, raw: UNKNOWN, kind: "unknown" };
  return {
    text: value.toLocaleString("en-US", { maximumFractionDigits: 6, minimumFractionDigits: 6 }),
    raw: String(value),
    kind: value < 0 ? "negative" : value === 0 ? "zero" : "positive",
  };
}

export function signedNetPosition(netDebt) {
  if (netDebt == null) return { label: UNKNOWN, kind: "unknown", text: UNKNOWN };
  if (netDebt > 0) {
    const amount = formatBillions(netDebt);
    return { label: "Net debt", kind: "debt", text: amount.text, raw: amount.raw };
  }
  if (netDebt < 0) {
    const amount = formatBillions(Math.abs(netDebt));
    return { label: "Net cash", kind: "cash", text: amount.text, raw: `${netDebt.toLocaleString("en-US")} USD signed net debt` };
  }
  return { label: "Net cash/debt zero", kind: "zero", text: "0.00 USD bn", raw: "0 USD" };
}

function trendLabel(current, prior) {
  if (current == null || prior == null) return UNKNOWN;
  if (current > prior) return "higher than prior reporting instant";
  if (current < prior) return "lower than prior reporting instant";
  return "unchanged versus prior reporting instant";
}

function latestRow(rows) {
  return rows.reduce((best, row) => (!best || row.period_end > best.period_end ? row : best), null);
}

function priorRow(rows, latest) {
  return rows.filter((row) => row.period_end < latest.period_end).reduce((best, row) => (!best || row.period_end > best.period_end ? row : best), null);
}

function periodLabel(row) {
  return row.fiscal_period.endsWith("FY") ? `${row.fiscal_period} annual closing instant` : row.fiscal_period;
}

function metricCell(value, kind = "usd") {
  const formatted = kind === "ratio" ? formatRatio(value) : formatBillions(value);
  return `<span data-rcf-kind="${escapeHtml(formatted.kind)}">${escapeHtml(formatted.text)}</span>
    <span class="rcf-raw">raw ${escapeHtml(formatted.raw)}</span>`;
}

function receiptListHtml(list) {
  if (!list.length) return UNKNOWN;
  return `<ul>${list
    .map(
      (item) => `<li>
          <span>Accession ${escapeHtml(item.accession)}</span>
          <span>Accepted ${escapeHtml(item.accepted_at)}</span>
          <span>Filed ${escapeHtml(item.filed)}</span>
          <span>${escapeHtml(item.concept)} · ${escapeHtml(item.unit)}</span>
          <span>raw ${escapeHtml(String(item.value))}</span>
          <span>SHA-256 ${escapeHtml(item.source_sha256)}</span>
        </li>`,
    )
    .join("")}</ul>`;
}

function receiptsHtml(row) {
  const base = BASE_METRICS.map((metric) => {
    const list = Array.isArray(row.receipts?.[metric]) ? row.receipts[metric] : [];
    return `<div><dt>${escapeHtml(metric)}</dt><dd>${receiptListHtml(list)}</dd></div>`;
  }).join("");
  const derived = `<div><dt>net_debt_usd</dt><dd>debt − cash &amp; equivalents. Dependent receipts: debt_usd, cash_usd. No direct receipt.</dd></div>
    <div><dt>debt_equity</dt><dd>interest-bearing debt / equity, positive denominator only. Dependent receipts: debt_usd, equity_usd. No direct receipt.</dd></div>
    <div><dt>free_cash_flow_usd</dt><dd>operating cash flow − source-positive capex outflow. Dependent receipts: operating_cash_flow_usd, capex_usd. No direct receipt.</dd></div>`;
  return `<details class="rcf-receipts">
    <summary>Source receipts for ${escapeHtml(periodLabel(row))}</summary>
    <p class="rcf-note">Accepted time and filed date stay separate. Missing receipts stay Unknown. FY rows keep cash-flow Unknown.</p>
    <dl>${base}${derived}</dl>
  </details>`;
}

function failClosedHtml(classified) {
  return `<section class="rcf-root" data-rcf-status="${escapeHtml(classified.status || "unavailable")}" data-rcf-version="${COMPANY_FINANCING_VERSION}">
    <header class="rcf-header">
      <p class="rcf-kicker">CIO Brain · read-only research</p>
      <h2 id="researchCompanyFinancingHeading" tabindex="-1">${COMPANY_FINANCING_HEADING}</h2>
      <p class="rcf-banner" role="status">Financing context failed closed. ${escapeHtml(classified.reason || UNKNOWN)}. ${UNKNOWN} stays ${UNKNOWN}.</p>
      <p class="rcf-lead">Cached SEC capital-structure rows only. This panel does not repeat operating history or valuation.</p>
    </header>
    <p><button type="button" data-rcf-return="true">Return to previous section</button></p>
  </section>`;
}

export function companyFinancingHtml(payload, { expectedTicker = "" } = {}) {
  const classified =
    payload && typeof payload.ok === "boolean" && Array.isArray(payload.rows)
      ? payload
      : classifyCompanyFinancingPayload(payload, { expectedTicker });
  if (!classified.ok) return failClosedHtml(classified);
  const latest = latestRow(classified.rows);
  const prior = latest ? priorRow(classified.rows, latest) : null;
  const net = signedNetPosition(latest?.net_debt_usd ?? null);
  const tableRows = classified.rows
    .map((row, index) => {
      const previous = index > 0 ? classified.rows[index - 1] : null;
      const position = signedNetPosition(row.net_debt_usd);
      return `<tr data-rcf-period="${escapeHtml(row.fiscal_period)}">
        <th scope="row">${escapeHtml(periodLabel(row))}</th>
        <td>${escapeHtml(row.period_end)}</td>
        <td>${metricCell(row.cash_usd)}</td>
        <td>${metricCell(row.debt_usd)}</td>
        <td><span data-rcf-net="${escapeHtml(position.kind)}">${escapeHtml(position.label)}</span> ${escapeHtml(position.text)}<span class="rcf-raw">raw ${escapeHtml(position.raw || UNKNOWN)}</span></td>
        <td>${metricCell(row.equity_usd)}</td>
        <td>${metricCell(row.debt_equity, "ratio")}</td>
        <td>${metricCell(row.operating_cash_flow_usd)}</td>
        <td>${metricCell(row.capex_usd)}<span class="rcf-note">as stored; sign not reversed</span></td>
        <td>${metricCell(row.free_cash_flow_usd)}</td>
        <td>${escapeHtml(trendLabel(row.net_debt_usd, previous?.net_debt_usd ?? null))}</td>
      </tr>`;
    })
    .join("");
  const cards = classified.rows
    .map((row) => {
      const position = signedNetPosition(row.net_debt_usd);
      return `<article class="rcf-card" data-rcf-period="${escapeHtml(row.fiscal_period)}">
        <h3>${escapeHtml(periodLabel(row))} · ${escapeHtml(row.period_end)}</h3>
        <dl>
          <div><dt>Cash &amp; equivalents</dt><dd>${metricCell(row.cash_usd)}</dd></div>
          <div><dt>Interest-bearing debt</dt><dd>${metricCell(row.debt_usd)}</dd></div>
          <div><dt>${escapeHtml(position.label)}</dt><dd>${escapeHtml(position.text)}<span class="rcf-raw">raw ${escapeHtml(position.raw || UNKNOWN)}</span></dd></div>
          <div><dt>Equity</dt><dd>${metricCell(row.equity_usd)}</dd></div>
          <div><dt>Debt / equity</dt><dd>${metricCell(row.debt_equity, "ratio")}</dd></div>
          <div><dt>Operating cash flow</dt><dd>${metricCell(row.operating_cash_flow_usd)}</dd></div>
          <div><dt>Capex</dt><dd>${metricCell(row.capex_usd)} · as stored; sign not reversed</dd></div>
          <div><dt>Free cash flow</dt><dd>${metricCell(row.free_cash_flow_usd)}</dd></div>
        </dl>
        ${receiptsHtml(row)}
      </article>`;
    })
    .join("");
  const receiptBlocks = classified.rows.map((row) => receiptsHtml(row)).join("");
  return `<section class="rcf-root" data-rcf-status="${escapeHtml(classified.status)}" data-rcf-version="${COMPANY_FINANCING_VERSION}" data-rcf-selected="${escapeHtml(classified.ticker)}">
    <header class="rcf-header">
      <p class="rcf-kicker">CIO Brain · read-only research</p>
      <h2 id="researchCompanyFinancingHeading" tabindex="-1">${COMPANY_FINANCING_HEADING}</h2>
      <p class="rcf-lead">Same-period cash, interest-bearing debt, equity, and comparable-quarter cash-flow context for ${escapeHtml(classified.ticker)}. Debt is measured interest-bearing debt, not all liabilities. Net debt deducts only cash and cash equivalents, not marketable securities. FY rows are annual closing instants; YTD and annual cash flow stay Unknown. USD billions are display only. Raw values stay accessible. Capex keeps the source sign.</p>
      <p class="rcf-banner" role="status">${
        classified.status === "partial"
          ? "Partial stored financing. Missing fields stay Unknown."
          : "Stored financing rows only. This is not operating history or a valuation workbook."
      }</p>
    </header>
    <div class="rcf-tickers" role="group" aria-label="Reviewed financing names">
      ${COMPANY_FINANCING_TICKERS.map(
        (ticker) =>
          `<button type="button" data-rcf-ticker="${ticker}" aria-pressed="${ticker === classified.ticker ? "true" : "false"}">${ticker}</button>`,
      ).join("")}
    </div>
    <dl class="rcf-kpis">
      <div><dt>Selected ticker</dt><dd>${escapeHtml(classified.ticker)}</dd></div>
      <div><dt>As of</dt><dd>${escapeHtml(classified.as_of)}</dd></div>
      <div><dt>Latest signed position</dt><dd data-rcf-net="${escapeHtml(net.kind)}">${escapeHtml(net.label)} · ${escapeHtml(net.text)}</dd></div>
      <div><dt>Latest cash &amp; equivalents</dt><dd>${metricCell(latest?.cash_usd ?? null)}</dd></div>
      <div><dt>Latest interest-bearing debt</dt><dd>${metricCell(latest?.debt_usd ?? null)}</dd></div>
      <div><dt>Latest equity</dt><dd>${metricCell(latest?.equity_usd ?? null)}</dd></div>
      <div><dt>Latest debt / equity</dt><dd>${metricCell(latest?.debt_equity ?? null, "ratio")}</dd></div>
      <div><dt>Net debt trend</dt><dd>${escapeHtml(trendLabel(latest?.net_debt_usd ?? null, prior?.net_debt_usd ?? null))}</dd></div>
      <div><dt>Reporting instants shown</dt><dd>${classified.rows.length}</dd></div>
    </dl>
    <div class="rcf-table-wrap" tabindex="0" role="region" aria-label="Financing reporting instants for ${escapeHtml(classified.ticker)}">
      <table class="rcf-table">
        <caption>Stored reporting instants, including FY annual closing instants. Unknown is not zero. No chart is drawn from missing values.</caption>
        <thead>
          <tr>
            <th scope="col">Fiscal period</th>
            <th scope="col">Period end</th>
            <th scope="col">Cash &amp; equivalents</th>
            <th scope="col">Interest-bearing debt</th>
            <th scope="col">Signed net cash / debt</th>
            <th scope="col">Equity</th>
            <th scope="col">Debt / equity</th>
            <th scope="col">Operating cash flow</th>
            <th scope="col">Capex</th>
            <th scope="col">Free cash flow</th>
            <th scope="col">Net debt trend</th>
          </tr>
        </thead>
        <tbody>${tableRows}</tbody>
      </table>
    </div>
    <div class="rcf-cards">${cards}</div>
    <div class="rcf-receipt-stack">${receiptBlocks}</div>
    <div class="rcf-actions">
      <button type="button" data-rcf-retry="true">Reload stored financing</button>
      <button type="button" data-rcf-return="true">Return to previous section</button>
    </div>
    <p class="rcf-limits">Research-only. No orders, holdings, valuation, operating-history rewrite, alpha, qualification, or promotion. PIT eligible: false.</p>
  </section>`;
}

export function bindCompanyFinancing(host, handlers = {}) {
  if (!host) return null;
  host.querySelectorAll("button[data-rcf-ticker]").forEach((button) => {
    button.addEventListener("click", () => handlers.onTicker?.(button.getAttribute("data-rcf-ticker") || ""));
  });
  host.querySelector("[data-rcf-retry]")?.addEventListener("click", () => handlers.onRetry?.());
  host.querySelector("[data-rcf-return]")?.addEventListener("click", () => handlers.onReturn?.());
  return host;
}

export function createCompanyFinancingSession({ fetchJson, expectedTicker = "AAPL" } = {}) {
  let generation = 0;
  let abort = null;
  let ticker = COMPANY_FINANCING_TICKERS.includes(expectedTicker) ? expectedTicker : "AAPL";
  let classified = classifyCompanyFinancingPayload(null, { expectedTicker: ticker });

  async function load(nextTicker = ticker) {
    const symbol = String(nextTicker || "").trim().toUpperCase();
    if (!COMPANY_FINANCING_TICKERS.includes(symbol)) {
      classified = fail("ticker_not_reviewed", { status: "unavailable", ticker: symbol });
      ticker = symbol;
      return { stale: false, classified, ticker };
    }
    ticker = symbol;
    const token = ++generation;
    abort?.abort();
    abort = typeof AbortController === "function" ? new AbortController() : null;
    try {
      const payload = await fetchJson(`${COMPANY_FINANCING_PATH}?ticker=${encodeURIComponent(ticker)}`, abort ? { signal: abort.signal } : {});
      if (token !== generation) return { stale: true, classified, ticker };
      classified = classifyCompanyFinancingPayload(payload, { expectedTicker: ticker });
      return { stale: false, classified, ticker };
    } catch (error) {
      if (token !== generation || error?.name === "AbortError") {
        return { stale: true, classified, ticker };
      }
      classified = fail("unavailable", { status: "unavailable", ticker });
      return { stale: false, classified, ticker };
    }
  }

  return {
    load,
    getTicker: () => ticker,
    getClassified: () => classified,
    html: () => companyFinancingHtml(classified, { expectedTicker: ticker }),
  };
}
