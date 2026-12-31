/**
 * CVX distinct tagged revenue measures. Separate from the original CVX
 * company-operating-history route, which remains Unknown.
 * Validates by full canonical equality and independent YoY recompute.
 * Unknown stays Unknown. Self-reported ratio and caller objects are not trusted.
 */

import { CVX_RECONCILED_CANONICAL } from "./cvxReconciledCanonical.js";

export const CVX_RECONCILED_PATH = "/api/research-desk/reconciled-cvx-operating-history";
export const CVX_RECONCILED_AS_OF = "2026-12-29";
export const CVX_RECONCILED_SCHEMA = "research_cvx_reconciled_operating_history_v1";
export const CVX_RECONCILED_TICKER = "CVX";
export const CVX_RECONCILED_HEADING = "CVX distinct tagged revenue measures";
export const CVX_RECONCILED_STATIC_SHA256 = "2840c86ef68be7a99435f94cc3c7aa8e3bda8b1e936924e6752c9ded4388b027";

const UNKNOWN = "Unknown";
const TOP_KEYS = Object.freeze([
  "alpha_claim",
  "as_of",
  "audience",
  "authorized",
  "backtest_eligible",
  "base_receipt_count",
  "caveats",
  "identity",
  "issuer_face_caption_blocker",
  "issuer_face_captions_available",
  "latest_yoy",
  "mapping_basis",
  "new_receipt_count",
  "ok",
  "operating_income_policy",
  "pit_certified",
  "pit_eligible",
  "promotion",
  "provenance",
  "quarter_count",
  "quarters",
  "read_only",
  "reason",
  "receipt_count",
  "receipts",
  "research_only",
  "reviewed_history_sha256",
  "reviewed_revenue_status",
  "schema_id",
  "status",
  "ticker",
  "trace_12q",
  "vintage",
]);
const IDENTITY_KEYS = Object.freeze([
  "cik",
  "cik_source",
  "entity_name",
  "historical_pit",
  "how",
  "identity_basis",
  "mapping_strength",
  "sec_name",
  "status",
  "ticker",
]);
const PROVENANCE_KEYS = Object.freeze([
  "abspath_omitted",
  "companyfacts_bytes",
  "companyfacts_member",
  "companyfacts_sha256",
  "reviewed_cvx_bytes",
  "reviewed_cvx_sha256",
  "submissions_bytes",
  "submissions_sha256",
]);
const YOY_KEYS = Object.freeze([
  "current_end",
  "prior_end",
  "us_gaap_contract_revenue_excluding_assessed_tax",
  "us_gaap_revenues",
]);
const YOY_LINE_KEYS = Object.freeze(["current_raw", "delta_raw", "prior_raw", "ratio", "status"]);
const TRACE_KEYS = Object.freeze([
  "end",
  "fiscal_period",
  "operating_income",
  "us_gaap_contract_revenue_excluding_assessed_tax",
  "us_gaap_revenues",
]);
const ENDS = Object.freeze([
  "2026-09-30",
  "2026-06-30",
  "2026-03-31",
  "2025-12-31",
  "2025-09-30",
  "2025-06-30",
  "2025-03-31",
  "2024-12-31",
  "2024-09-30",
  "2024-06-30",
  "2024-03-31",
  "2023-12-31",
]);
const PERIODS = Object.freeze(["Q3", "Q2", "Q1", "Q4", "Q3", "Q2", "Q1", "Q4", "Q3", "Q2", "Q1", "Q4"]);

function deepFreeze(value) {
  if (!value || typeof value !== "object" || Object.isFrozen(value)) {
    if (value && typeof value === "object") {
      for (const item of Object.values(value)) deepFreeze(item);
    }
    return value;
  }
  for (const item of Object.values(value)) deepFreeze(item);
  return Object.freeze(value);
}

const PINNED = deepFreeze(CVX_RECONCILED_CANONICAL);

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function unwrap(payload) {
  if (payload && payload.ok === true && payload.data && typeof payload.data === "object") return payload.data;
  return payload;
}

function fail(reason) {
  return { ok: false, reason };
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

function decimalDiv(numer, denom, prec = 28) {
  if (denom === 0n) return null;
  const negative = numer < 0n !== denom < 0n;
  const n = numer < 0n ? -numer : numer;
  const d = denom < 0n ? -denom : denom;
  const integer = n / d;
  let rem = n % d;
  const intText = integer.toString();
  const intDigits = integer === 0n ? 0 : intText.length;
  const fracNeeded = Math.max(prec - intDigits, 0) + 1;
  let frac = "";
  for (let i = 0; i < fracNeeded; i += 1) {
    rem *= 10n;
    frac += String(rem / d);
    rem %= d;
  }
  let digits = `${integer === 0n ? "" : intText}${frac}`.split("").map(Number);
  if (digits.length > prec) {
    const roundDigit = digits.pop();
    const last = digits[digits.length - 1] ?? 0;
    if (roundDigit > 5 || (roundDigit === 5 && (last % 2 === 1 || rem !== 0n))) {
      for (let i = digits.length - 1; i >= 0; i -= 1) {
        if (digits[i] < 9) {
          digits[i] += 1;
          break;
        }
        digits[i] = 0;
        if (i === 0) digits.unshift(1);
      }
    }
  }
  while (digits.length > 1 && digits[0] === 0) digits.shift();
  const keptInt = Math.max(digits.length - Math.max(prec - intDigits, 0), integer === 0n ? 0 : 1);
  let text;
  if (integer === 0n && digits[0] !== 1) {
    const fracDigits = digits.join("").replace(/0+$/, "");
    text = fracDigits ? `0.${fracDigits}` : "0";
  } else if (keptInt >= digits.length) {
    text = digits.join("");
  } else {
    const left = digits.slice(0, keptInt).join("") || "0";
    const right = digits.slice(keptInt).join("").replace(/0+$/, "");
    text = right ? `${left}.${right}` : left;
  }
  return negative ? `-${text}` : text;
}

function yoyRatioFromDollars(current, prior) {
  if (!safeInt(current) || !safeInt(prior) || prior === 0) return null;
  return decimalDiv(BigInt(current) - BigInt(prior), BigInt(prior), 28);
}

function roundHalfEvenRatio(numer, denom, places) {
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
  const text = `${whole}.${frac}`;
  if (q === 0n) return text;
  return sign < 0n ? `-${text}` : text;
}

function signedText(text) {
  if (text == null) return null;
  if (text.startsWith("-")) return text;
  if (Number(text) === 0) return text;
  return `+${text}`;
}

function yoyDisplayFromDollars(current, prior) {
  if (!safeInt(current) || !safeInt(prior) || prior === 0) return null;
  return signedText(roundHalfEvenRatio((BigInt(current) - BigInt(prior)) * 100n, BigInt(prior), 3));
}

function formatUsdBn(raw) {
  if (raw == null || !Number.isFinite(raw)) return UNKNOWN;
  const sign = raw < 0 ? "-" : "";
  return `${sign}${(Math.abs(raw) / 1_000_000_000).toLocaleString("en-US", {
    minimumFractionDigits: 3,
    maximumFractionDigits: 3,
  })}`;
}

function pathLeak(value) {
  if (typeof value === "string") {
    return /D:[\\/]|TradingBot|companyfacts\.zip|schwab_skill/i.test(value);
  }
  if (Array.isArray(value)) return value.some(pathLeak);
  if (value && typeof value === "object") return Object.values(value).some(pathLeak);
  return false;
}

function yoyLineOk(line, current, prior) {
  if (!exactKeys(line, YOY_LINE_KEYS)) return false;
  if (!safeInt(line.current_raw) || !safeInt(line.prior_raw) || !safeInt(line.delta_raw)) return false;
  if (line.prior_raw === 0) return false;
  if (line.current_raw !== current || line.prior_raw !== prior) return false;
  if (line.delta_raw !== current - prior) return false;
  if (line.status !== "measured") return false;
  const ratio = yoyRatioFromDollars(current, prior);
  return ratio != null && line.ratio === ratio;
}

export function validateCvxReconciledPayload(payload, { expectedTicker = CVX_RECONCILED_TICKER } = {}) {
  const data = unwrap(payload);
  if (!data || typeof data !== "object" || Array.isArray(data)) return fail("unavailable");
  if (data.status === "unavailable" || data.status === "invalid") {
    return fail(typeof data.reason === "string" && data.reason ? data.reason : "unavailable");
  }
  if (!exactKeys(data, TOP_KEYS)) return fail("canonical_mismatch");
  if (data.schema_id !== CVX_RECONCILED_SCHEMA) return fail("unavailable");
  if (data.authorized !== true) return fail("unauthorized");
  if (data.audience !== "operator") return fail("audience");
  if (data.ticker !== CVX_RECONCILED_TICKER || data.as_of !== CVX_RECONCILED_AS_OF) return fail("unavailable");
  if (expectedTicker && String(expectedTicker).trim().toUpperCase() !== CVX_RECONCILED_TICKER) {
    return fail("ticker_mismatch");
  }
  if (
    data.read_only !== true ||
    data.research_only !== true ||
    data.promotion !== false ||
    data.alpha_claim !== false ||
    data.pit_certified !== false ||
    data.pit_eligible !== false ||
    data.backtest_eligible !== false ||
    data.issuer_face_captions_available !== false ||
    data.ok !== true
  ) {
    return fail("claim");
  }
  if (!exactKeys(data.identity, IDENTITY_KEYS) || !deepEqual(data.identity, PINNED.identity)) {
    return fail("class_mismatch");
  }
  if (data.identity.entity_name !== "Chevron Corp" || data.identity.cik !== "0000093410") {
    return fail("class_mismatch");
  }
  if (!exactKeys(data.provenance, PROVENANCE_KEYS) || !deepEqual(data.provenance, PINNED.provenance)) {
    return fail("source_pin");
  }
  if (data.provenance.abspath_omitted !== true) return fail("source_pin");
  if (!exactKeys(data.latest_yoy, YOY_KEYS)) return fail("canonical_mismatch");
  if (data.latest_yoy.current_end !== "2026-09-30" || data.latest_yoy.prior_end !== "2025-09-30") {
    return fail("date_mismatch");
  }
  if (!yoyLineOk(data.latest_yoy.us_gaap_revenues, 67798000000, 49726000000)) {
    return fail(data.latest_yoy.us_gaap_revenues?.prior_raw === 0 ? "invalid_denominator" : "yoy_mismatch");
  }
  if (!yoyLineOk(data.latest_yoy.us_gaap_contract_revenue_excluding_assessed_tax, 65237000000, 48169000000)) {
    return fail(
      data.latest_yoy.us_gaap_contract_revenue_excluding_assessed_tax?.prior_raw === 0
        ? "invalid_denominator"
        : "yoy_mismatch",
    );
  }
  if (data.receipt_count !== 75 || data.base_receipt_count !== 45 || data.new_receipt_count !== 30) {
    return fail("unavailable");
  }
  if (!Array.isArray(data.quarters) || data.quarters.length !== 12) return fail("unavailable");
  if (!Array.isArray(data.trace_12q) || data.trace_12q.length !== 12) return fail("unavailable");
  if (!Array.isArray(data.receipts) || data.receipts.length !== 75) return fail("unavailable");
  for (let index = 0; index < 12; index += 1) {
    const trace = data.trace_12q[index];
    if (!exactKeys(trace, TRACE_KEYS)) return fail("canonical_mismatch");
    if (trace.end !== ENDS[index] || trace.fiscal_period !== PERIODS[index]) return fail("date_mismatch");
    if (trace.operating_income != null) return fail("unavailable");
  }
  if (pathLeak(data)) return fail("unavailable");
  if (!deepEqual(data, PINNED)) return fail("canonical_mismatch");
  const recomputedRevenues = yoyRatioFromDollars(67798000000, 49726000000);
  const recomputedContract = yoyRatioFromDollars(65237000000, 48169000000);
  if (recomputedRevenues !== PINNED.latest_yoy.us_gaap_revenues.ratio) return fail("yoy_mismatch");
  if (recomputedContract !== PINNED.latest_yoy.us_gaap_contract_revenue_excluding_assessed_tax.ratio) {
    return fail("yoy_mismatch");
  }
  return { ok: true, data: PINNED };
}

function chartHtml(data) {
  const revenues = data.trace_12q.map((row) => row.us_gaap_revenues);
  const contract = data.trace_12q.map((row) => row.us_gaap_contract_revenue_excluding_assessed_tax);
  const scale = Math.max(...revenues, ...contract);
  const groups = data.trace_12q
    .map((row, index) => {
      const revH = Math.max(2, Math.round((Math.abs(row.us_gaap_revenues) / scale) * 88));
      const conH = Math.max(2, Math.round((Math.abs(row.us_gaap_contract_revenue_excluding_assessed_tax) / scale) * 88));
      const invert = index === 11 ? " data-cvx-invert='true'" : "";
      return `<g${invert} transform="translate(${index * 28},0)">
        <rect class="cvx-bar-revenues" x="2" y="${96 - revH}" width="10" height="${revH}"></rect>
        <rect class="cvx-bar-contract" x="14" y="${96 - conH}" width="10" height="${conH}"></rect>
        <text x="13" y="110" text-anchor="middle">${escapeHtml(PERIODS[index])}</text>
      </g>`;
    })
    .join("");
  return `<figure class="cvx-chart">
    <svg viewBox="0 0 336 118" role="img" aria-label="Signed twelve-quarter CVX tagged revenue chart. Two distinct measures. 2023 Q4 derived Revenues is below derived contract revenue.">
      ${groups}
    </svg>
    <figcaption>Signed 12Q chart. <span class="cvx-legend-revenues">us-gaap:Revenues</span> uses the accent fill. <span class="cvx-legend-contract">RevenueFromContractWithCustomerExcludingAssessedTax</span> uses the contract fill. Distinct tagged measures. No assertion that one contains the other.</figcaption>
  </figure>`;
}

function tableHtml(data) {
  const rows = data.quarters
    .map((quarter) => {
      const revenues = quarter.revenue_lines.us_gaap_revenues.raw;
      const contract = quarter.revenue_lines.us_gaap_contract_revenue_excluding_assessed_tax.raw;
      const derived = quarter.derived ? " derived" : "";
      return `<tr data-cvx-end="${escapeHtml(quarter.end)}">
        <th scope="row">${escapeHtml(quarter.fiscal_period)} ${escapeHtml(quarter.end)}${escapeHtml(derived)}</th>
        <td data-label="us-gaap:Revenues">${escapeHtml(formatUsdBn(revenues))} USD bn</td>
        <td data-label="Contract revenue">${escapeHtml(formatUsdBn(contract))} USD bn</td>
        <td data-label="Operating income">${UNKNOWN}</td>
        <td data-label="Operating margin">${UNKNOWN}</td>
      </tr>`;
    })
    .join("");
  return `<div class="cvx-table-wrap" tabindex="0">
    <table class="cvx-table">
      <caption>Twelve original or derived quarters. Taxonomy labels only. Operating income and operating margin stay Unknown. Net income is not a proxy.</caption>
      <thead>
        <tr>
          <th scope="col">Quarter</th>
          <th scope="col">us-gaap:Revenues</th>
          <th scope="col">Contract revenue excl. assessed tax</th>
          <th scope="col">Operating income</th>
          <th scope="col">Operating margin</th>
        </tr>
      </thead>
      <tbody>${rows}</tbody>
    </table>
  </div>`;
}

function receiptHtml(data) {
  const items = data.receipts
    .map((row, index) => {
      const accepted = row.accepted_at || UNKNOWN;
      const end = row.end || row.period_end || UNKNOWN;
      return `<li>
        <span>${escapeHtml(String(index + 1))}. ${escapeHtml(row.accn || UNKNOWN)}</span>
        <span>tag ${escapeHtml(row.tag || UNKNOWN)}</span>
        <span>filed ${escapeHtml(row.filed || UNKNOWN)}</span>
        <span>accepted ${escapeHtml(accepted)}</span>
        <span>end ${escapeHtml(end)}</span>
      </li>`;
    })
    .join("");
  return `<details class="cvx-receipts">
    <summary>Source receipts (${escapeHtml(String(data.receipt_count))}: ${escapeHtml(String(data.base_receipt_count))} prior + ${escapeHtml(String(data.new_receipt_count))} new)</summary>
    <ol>${items}</ol>
  </details>`;
}

export function researchCvxReconciledHistoryHtml(payload, { expectedTicker = CVX_RECONCILED_TICKER } = {}) {
  if (payload && payload.status === "loading") {
    return `<article class="cvx-root" data-cvx-reconciled-status="loading">
      <h3 id="researchCvxReconciledHeading">${escapeHtml(CVX_RECONCILED_HEADING)}</h3>
      <p class="cvx-muted">Loading signed CVX tagged revenue measures. Missing stays Unknown.</p>
    </article>`;
  }
  const checked = validateCvxReconciledPayload(payload, { expectedTicker });
  if (!checked.ok) {
    return `<article class="cvx-root" data-cvx-reconciled-status="unknown">
      <h3 id="researchCvxReconciledHeading">${escapeHtml(CVX_RECONCILED_HEADING)}</h3>
      <p class="cvx-unknown">${UNKNOWN}</p>
      <p class="cvx-muted">${escapeHtml(checked.reason || "CVX reconciled history is unavailable.")}. Original CVX company-operating-history route remains Unknown. Unknown stays Unknown.</p>
      <p><button type="button" data-cvx-reconciled-load="true">Load CVX reconciled revenue</button></p>
    </article>`;
  }
  const data = checked.data;
  const yoyRevenues = yoyDisplayFromDollars(
    data.latest_yoy.us_gaap_revenues.current_raw,
    data.latest_yoy.us_gaap_revenues.prior_raw,
  );
  const yoyContract = yoyDisplayFromDollars(
    data.latest_yoy.us_gaap_contract_revenue_excluding_assessed_tax.current_raw,
    data.latest_yoy.us_gaap_contract_revenue_excluding_assessed_tax.prior_raw,
  );
  return `<article class="cvx-root" data-cvx-reconciled-status="ok" data-cvx-reconciled-ticker="CVX">
    <h3 id="researchCvxReconciledHeading">${escapeHtml(CVX_RECONCILED_HEADING)}</h3>
    <p class="cvx-lead">Chevron Corp · CIK ${escapeHtml(data.identity.cik)} · cutoff ${escapeHtml(data.as_of)}. Separate concept. Original CVX company-operating-history route remains Unknown because reviewed revenue is still alias_same_period_conflict. This card does not override that route.</p>
    <p class="cvx-lead">Two distinct tagged measures: us-gaap:Revenues and us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax. Taxonomy labels only. Issuer face captions unavailable. No assertion that one necessarily contains the other.</p>
    <p class="cvx-latest">Latest Q3 2026 us-gaap:Revenues ${escapeHtml(formatUsdBn(data.quarters[0].revenue_lines.us_gaap_revenues.raw))} USD bn vs ${escapeHtml(formatUsdBn(data.quarters[4].revenue_lines.us_gaap_revenues.raw))} USD bn prior, YoY ${escapeHtml(yoyRevenues)}%. Contract revenue ${escapeHtml(formatUsdBn(data.quarters[0].revenue_lines.us_gaap_contract_revenue_excluding_assessed_tax.raw))} USD bn vs ${escapeHtml(formatUsdBn(data.quarters[4].revenue_lines.us_gaap_contract_revenue_excluding_assessed_tax.raw))} USD bn prior, YoY ${escapeHtml(yoyContract)}%.</p>
    <p class="cvx-invert">2023 Q4 derived inversion is genuine arithmetic: us-gaap:Revenues ${escapeHtml(formatUsdBn(data.quarters[11].revenue_lines.us_gaap_revenues.raw))} USD bn vs contract revenue ${escapeHtml(formatUsdBn(data.quarters[11].revenue_lines.us_gaap_contract_revenue_excluding_assessed_tax.raw))} USD bn. Reported, not repaired.</p>
    <p class="cvx-unknown">Operating income Unknown. Operating margin Unknown. CVX profit bridge stays Unknown. Net income is not operating income.</p>
    ${chartHtml(data)}
    ${tableHtml(data)}
    ${receiptHtml(data)}
    <p class="cvx-muted">Latest-vintage original clocks. Not PIT. Not backtest eligible. Promotion stays false. 75 receipts = 45 prior + 30 new. Canonical static ${escapeHtml(CVX_RECONCILED_STATIC_SHA256)}.</p>
    <p><button type="button" data-cvx-reconciled-load="true">Reload CVX reconciled revenue</button></p>
  </article>`;
}

export function bindCvxReconciledHistory(root, { onLoad } = {}) {
  root.querySelectorAll("[data-cvx-reconciled-load]").forEach((button) => {
    button.addEventListener("click", (event) => {
      event.stopPropagation();
      if (typeof onLoad === "function") onLoad();
    });
  });
}
