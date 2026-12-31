/**
 * Descriptive Census retail and food services sales Macro card.
 * Validates by full canonical equality. Unknown stays Unknown.
 * Raw header does not state SA/units; labels follow verified parent-table semantics.
 * Latest vintage after cutoff, not PIT. Not promotion or causal alpha.
 */

import { RETAIL_SALES_CANONICAL } from "./retailSalesCanonical.js";

export const RETAIL_SALES_SCHEMA = "research_retail_sales_v1";
export const RETAIL_SALES_PATH = "/api/research-desk/retail-sales";
export const RETAIL_SALES_AS_OF = "2026-12-29";
export const RETAIL_SALES_DIGEST = "a0f73e95bbc0694275670a8e36ecff9b9faf364f7884f1cce204a3ab32e9b505";

const UNKNOWN = "Unknown";

function isPlainObject(value) {
  return Boolean(value) && typeof value === "object" && !Array.isArray(value);
}

function escapeHtml(value) {
  return String(value)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function deepEqual(left, right) {
  if (left === right) return true;
  if (typeof left !== typeof right) return false;
  if (left === null || right === null) return left === right;
  if (Array.isArray(left) || Array.isArray(right)) {
    if (!Array.isArray(left) || !Array.isArray(right) || left.length !== right.length) return false;
    return left.every((item, index) => deepEqual(item, right[index]));
  }
  if (!isPlainObject(left) || !isPlainObject(right)) return false;
  const leftKeys = Object.keys(left);
  const rightKeys = Object.keys(right);
  if (leftKeys.length !== rightKeys.length) return false;
  return leftKeys.every((key) => Object.prototype.hasOwnProperty.call(right, key) && deepEqual(left[key], right[key]));
}

function unwrap(payload) {
  if (isPlainObject(payload) && payload.ok === true && isPlainObject(payload.data)) return payload.data;
  return payload;
}

export function validateRetailSalesPayload(payload) {
  const data = unwrap(payload);
  if (!isPlainObject(data)) return { ok: false };
  if (data.schema_id !== RETAIL_SALES_SCHEMA || data.status !== "ok") return { ok: false };
  if (data.as_of !== RETAIL_SALES_AS_OF || data.authorized !== true) return { ok: false };
  if (data.promotion !== false || data.pit_certified !== false) return { ok: false };
  if (data.latest_vintage_not_pit !== true || data.alpha_claim !== false) return { ok: false };
  if (data.causal_claim !== false || data.nominal_not_real !== true) return { ok: false };
  if (data.raw_header_states_sa_or_units !== false) return { ok: false };
  if (data.payload_digest !== RETAIL_SALES_DIGEST) return { ok: false };
  if (!deepEqual(data, RETAIL_SALES_CANONICAL)) return { ok: false };
  return { ok: true, data: RETAIL_SALES_CANONICAL };
}

function closedHtml(reason) {
  return `<section class="rrs-root" data-retail-sales-status="unknown" aria-label="Census retail sales"><h3>Census retail and food services sales</h3><p class="rrs-unknown">${UNKNOWN}</p><p class="rrs-muted">${escapeHtml(reason || "Pinned retail receipt failed closed.")}</p></section>`;
}

function chartSvg(canonical) {
  const months = canonical.months;
  const width = 640;
  const height = 220;
  const padL = 62;
  const padR = 16;
  const padT = 18;
  const padB = 42;
  const innerW = width - padL - padR;
  const innerH = height - padT - padB;
  const min = Number(canonical.chart.y_min_billions_usd);
  const max = Number(canonical.chart.y_max_billions_usd);
  const span = max - min || 1;
  const xAt = (index) => padL + (months.length === 1 ? innerW / 2 : (index * innerW) / (months.length - 1));
  const yAt = (value) => padT + ((max - value) / span) * innerH;
  const points = months
    .map((row, index) => `${xAt(index).toFixed(2)},${yAt(Number(row.sales_billions_usd)).toFixed(2)}`)
    .join(" ");
  const dots = months
    .map((row, index) => `<circle cx="${xAt(index).toFixed(2)}" cy="${yAt(Number(row.sales_billions_usd)).toFixed(2)}" r="2.2" fill="currentColor"></circle>`)
    .join("");
  return `<figure class="rrs-chart" data-retail-chart="sales">
    <figcaption>Retail and food services sales · y ${escapeHtml(canonical.chart.y_min_billions_usd)} to ${escapeHtml(canonical.chart.y_max_billions_usd)} ${escapeHtml(canonical.chart.y_unit)} · x ${escapeHtml(canonical.chart.x_unit)} ${escapeHtml(months[0].period)}–${escapeHtml(months[months.length - 1].period)} · December 2026 absent</figcaption>
    <svg viewBox="0 0 ${width} ${height}" role="img" aria-label="Census retail sales chart with labeled USD billions axis">
      <line x1="${padL}" y1="${padT}" x2="${padL}" y2="${height - padB}" stroke="currentColor" stroke-width="1"></line>
      <line x1="${padL}" y1="${height - padB}" x2="${width - padR}" y2="${height - padB}" stroke="currentColor" stroke-width="1"></line>
      <text x="6" y="${padT + 4}" class="rrs-axis">${escapeHtml(canonical.chart.y_max_billions_usd)}</text>
      <text x="6" y="${height - padB}" class="rrs-axis">${escapeHtml(canonical.chart.y_min_billions_usd)}</text>
      <text x="${padL}" y="${height - 12}" class="rrs-axis">${escapeHtml(months[0].period)}</text>
      <text x="${width - padR}" y="${height - 12}" text-anchor="end" class="rrs-axis">${escapeHtml(months[months.length - 1].period)}</text>
      <polyline fill="none" stroke="currentColor" stroke-width="2" points="${points}"></polyline>
      ${dots}
    </svg>
  </figure>`;
}

export function researchRetailSalesHtml(payload) {
  const checked = validateRetailSalesPayload(payload);
  if (!checked.ok) return closedHtml(unwrap(payload)?.reason || "canonical_mismatch");
  const data = checked.data;
  const latest = data.latest;
  return `<section class="rrs-root" data-retail-sales-status="ok" data-retail-sales-digest="${escapeHtml(data.payload_digest)}" aria-label="Census retail sales">
    <h3>Census retail and food services sales</h3>
    <p class="rrs-lead">Descriptive Macro card. Display units: USD billions. Raw table units: millions of dollars. Nominal sales, not real/inflation-adjusted.</p>
    <p class="rrs-muted">Raw header does not state seasonal adjustment or units. Official Census parent-table semantics: seasonally adjusted, including holiday and trading-day adjustment.</p>
    <p class="rrs-muted">Observation period latest ${escapeHtml(data.observation_period_latest)}. Retrieved ${escapeHtml(data.retrieval_utc)}. Cutoff ${escapeHtml(data.observation_cutoff)}. Latest vintage after cutoff; not PIT.</p>
    <p class="rrs-muted">Publication and revision clocks unknown. Window coverage ${escapeHtml(String(data.coverage.window_months_present))}/${escapeHtml(String(data.coverage.window_months_expected))} months. December 2026 absent. Seasonal factors not used.</p>
    <div class="rrs-cards">
      <article class="rrs-card"><strong>November 2026 sales</strong><span class="mono-nums">$${escapeHtml(latest.sales_billions_usd)} billion</span><small>${escapeHtml(String(latest.sales_millions_usd))} million USD · observation ${escapeHtml(latest.period)}</small></article>
      <article class="rrs-card"><strong>October 2026 sales</strong><span class="mono-nums">$${escapeHtml(latest.prior_sales_billions_usd)} billion</span><small>MoM denominator · ${escapeHtml(latest.mom_denominator_period)}</small></article>
      <article class="rrs-card"><strong>November 2025 sales</strong><span class="mono-nums">$${escapeHtml(latest.year_ago_sales_billions_usd)} billion</span><small>YoY denominator · ${escapeHtml(latest.yoy_denominator_period)}</small></article>
      <article class="rrs-card"><strong>MoM</strong><span class="mono-nums">${escapeHtml(latest.mom_pct)}%</span><small>percent · denominator ${escapeHtml(latest.mom_denominator_period)} $${escapeHtml(latest.mom_denominator_billions_usd)} billion · coverage present</small></article>
      <article class="rrs-card"><strong>YoY</strong><span class="mono-nums">${escapeHtml(latest.yoy_pct)}%</span><small>percent · denominator ${escapeHtml(latest.yoy_denominator_period)} $${escapeHtml(latest.yoy_denominator_billions_usd)} billion · coverage present</small></article>
    </div>
    ${chartSvg(data)}
    <p class="rrs-source">Official source: <a href="${escapeHtml(data.source_url)}" rel="noopener noreferrer">${escapeHtml(data.source_url)}</a> · parent table <a href="${escapeHtml(data.parent_table_url)}" rel="noopener noreferrer">${escapeHtml(data.parent_table_url)}</a> · MARTS <a href="${escapeHtml(data.marts_url)}" rel="noopener noreferrer">${escapeHtml(data.marts_url)}</a></p>
    <p class="rrs-muted">Not promotion, causal, predictive, or alpha. Read-only pinned receipt. Transfer synthetic fixtures omitted; full test-bundle verification not claimed.</p>
  </section>`;
}
