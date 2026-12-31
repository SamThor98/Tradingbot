/**
 * Descriptive BLS CPI-U SA Macro panel.
 * Validates by full canonical equality. Unknown stays Unknown.
 * Latest vintage after cutoff, not PIT. Not promotion or causal alpha.
 */

import { INFLATION_CPI_CANONICAL } from "./inflationCpiCanonical.js";

export const INFLATION_CPI_SCHEMA = "research_inflation_cpi_v1";
export const INFLATION_CPI_PATH = "/api/research-desk/inflation-cpi";
export const INFLATION_CPI_AS_OF = "2026-12-29";
export const INFLATION_CPI_DIGEST = "03815e04b771e712bab50c64943995130e288c6cb159973840fa5938bc23d626";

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

export function validateInflationCpiPayload(payload) {
  const data = unwrap(payload);
  if (!isPlainObject(data)) return { ok: false };
  if (data.schema_id !== INFLATION_CPI_SCHEMA || data.status !== "ok") return { ok: false };
  if (data.as_of !== INFLATION_CPI_AS_OF || data.authorized !== true) return { ok: false };
  if (data.promotion !== false || data.pit_certified !== false) return { ok: false };
  if (data.latest_vintage_not_pit !== true || data.alpha_claim !== false) return { ok: false };
  if (data.causal_claim !== false || data.unit !== "index" || data.base_period !== "unknown") return { ok: false };
  if (data.payload_digest !== INFLATION_CPI_DIGEST) return { ok: false };
  if (!deepEqual(data, INFLATION_CPI_CANONICAL)) return { ok: false };
  return { ok: true, data: INFLATION_CPI_CANONICAL };
}

function closedHtml(reason) {
  return `<section class="ric-root" data-inflation-cpi-status="unknown" aria-label="BLS CPI prints"><h3>BLS CPI-U seasonally adjusted</h3><p class="ric-unknown">${UNKNOWN}</p><p class="ric-muted">${escapeHtml(reason || "Pinned CPI receipt failed closed.")}</p></section>`;
}

function chartSvg(canonical, field, yMin, yMax, title) {
  const months = canonical.months;
  const width = 640;
  const height = 220;
  const padL = 58;
  const padR = 16;
  const padT = 18;
  const padB = 42;
  const innerW = width - padL - padR;
  const innerH = height - padT - padB;
  const min = Number(yMin);
  const max = Number(yMax);
  const span = max - min || 1;
  const xAt = (index) => padL + (months.length === 1 ? innerW / 2 : (index * innerW) / (months.length - 1));
  const yAt = (value) => padT + ((max - value) / span) * innerH;
  const segments = [];
  let current = [];
  months.forEach((row, index) => {
    const raw = row[field];
    if (raw === null || row.missing) {
      if (current.length) segments.push(current);
      current = [];
      return;
    }
    current.push(`${xAt(index).toFixed(2)},${yAt(Number(raw)).toFixed(2)}`);
  });
  if (current.length) segments.push(current);
  const lines = segments
    .map((points) => `<polyline fill="none" stroke="currentColor" stroke-width="2" points="${points.join(" ")}"></polyline>`)
    .join("");
  const gapIndex = months.findIndex((row) => row.period === canonical.chart.gap_period);
  const gapX = gapIndex >= 0 ? xAt(gapIndex) : padL;
  const dots = months
    .map((row, index) => {
      const raw = row[field];
      if (raw === null || row.missing) return "";
      return `<circle cx="${xAt(index).toFixed(2)}" cy="${yAt(Number(raw)).toFixed(2)}" r="2.2" fill="currentColor"></circle>`;
    })
    .join("");
  return `<figure class="ric-chart" data-inflation-chart="${escapeHtml(field)}">
    <figcaption>${escapeHtml(title)} · y ${escapeHtml(yMin)} to ${escapeHtml(yMax)} ${escapeHtml(canonical.chart.y_unit)} · same months ${escapeHtml(months[0].period)}–${escapeHtml(months[months.length - 1].period)}</figcaption>
    <svg viewBox="0 0 ${width} ${height}" role="img" aria-label="${escapeHtml(title)} index chart with labeled y range and October 2025 gap">
      <line x1="${padL}" y1="${padT}" x2="${padL}" y2="${height - padB}" stroke="currentColor" stroke-width="1"></line>
      <line x1="${padL}" y1="${height - padB}" x2="${width - padR}" y2="${height - padB}" stroke="currentColor" stroke-width="1"></line>
      <text x="8" y="${padT + 4}" class="ric-axis">${escapeHtml(yMax)}</text>
      <text x="8" y="${height - padB}" class="ric-axis">${escapeHtml(yMin)}</text>
      <text x="${padL}" y="${height - 12}" class="ric-axis">${escapeHtml(months[0].period)}</text>
      <text x="${width - padR}" y="${height - 12}" text-anchor="end" class="ric-axis">${escapeHtml(months[months.length - 1].period)}</text>
      <text x="${gapX.toFixed(2)}" y="${height - 26}" text-anchor="middle" class="ric-gap-label">2025-10 missing</text>
      <line x1="${gapX.toFixed(2)}" y1="${padT}" x2="${gapX.toFixed(2)}" y2="${height - padB}" class="ric-gap" stroke-dasharray="3 3"></line>
      ${lines}
      ${dots}
    </svg>
  </figure>`;
}

export function researchInflationCpiHtml(payload) {
  const checked = validateInflationCpiPayload(payload);
  if (!checked.ok) return closedHtml(unwrap(payload)?.reason || "canonical_mismatch");
  const data = checked.data;
  const latest = data.latest;
  const links = data.official_links
    .map((href) => `<a href="${escapeHtml(href)}" rel="noopener noreferrer">${escapeHtml(href)}</a>`)
    .join(" · ");
  return `<section class="ric-root" data-inflation-cpi-status="ok" data-inflation-cpi-digest="${escapeHtml(data.payload_digest)}" aria-label="BLS CPI prints">
    <h3>BLS CPI-U seasonally adjusted</h3>
    <p class="ric-lead">Descriptive Macro panel. Units: index. Base period: unknown. Seasonally adjusted. Not a proxy.</p>
    <p class="ric-muted">Observation period latest ${escapeHtml(data.observation_period_latest)}. Retrieved ${escapeHtml(data.retrieval_utc)}. Cutoff ${escapeHtml(data.observation_cutoff)}. Latest vintage after cutoff; not PIT.</p>
    <p class="ric-muted">Publication and revision clocks unverified. October 2025 missing: ${escapeHtml(data.missing_reason)}. No fill.</p>
    <div class="ric-cards">
      <article class="ric-card"><strong>All items CUSR0000SA0</strong><span class="mono-nums">${escapeHtml(latest.all_items_index)} index</span><small>Nov 2026 · prior Oct ${escapeHtml(latest.prior_all_items_index)} · Nov 2025 ${escapeHtml(latest.year_ago_all_items_index)}</small></article>
      <article class="ric-card"><strong>Core ex food and energy CUSR0000SA0L1E</strong><span class="mono-nums">${escapeHtml(latest.core_index)} index</span><small>Nov 2026 · prior Oct ${escapeHtml(latest.prior_core_index)} · Nov 2025 ${escapeHtml(latest.year_ago_core_index)}</small></article>
      <article class="ric-card"><strong>All items MoM</strong><span class="mono-nums">${escapeHtml(latest.all_items_mom_pct)}%</span><small>percent change · unit percent</small></article>
      <article class="ric-card"><strong>Core MoM</strong><span class="mono-nums">${escapeHtml(latest.core_mom_pct)}%</span><small>percent change · unit percent</small></article>
      <article class="ric-card"><strong>All items YoY</strong><span class="mono-nums">${escapeHtml(latest.all_items_yoy_pct)}%</span><small>percent change · unit percent</small></article>
      <article class="ric-card"><strong>Core YoY</strong><span class="mono-nums">${escapeHtml(latest.core_yoy_pct)}%</span><small>percent change · unit percent</small></article>
    </div>
    <p class="ric-unknown">Oct 2026 YoY ${UNKNOWN}. Nov 2025 MoM ${UNKNOWN}. October 2025 source-missing.</p>
    <div class="ric-charts">
      ${chartSvg(data, "all_items_index", data.chart.all_items_y_min, data.chart.all_items_y_max, "All items CPI-U SA")}
      ${chartSvg(data, "core_index", data.chart.core_y_min, data.chart.core_y_max, "Core CPI-U SA ex food and energy")}
    </div>
    <p class="ric-source">Official source: ${links}</p>
    <p class="ric-muted">Not promotion, causal, predictive, or alpha. Read-only pinned receipt.</p>
  </section>`;
}
