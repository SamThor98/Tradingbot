/**
 * Descriptive BLS PPI final-demand SA Macro panel.
 * Validates by full canonical equality against a deep-frozen static object.
 * Series bases differ; never compare level spread.
 * Computed SA YoY is not published NSA YoY. Latest vintage after cutoff, not PIT.
 */

import { PPI_MACRO_CANONICAL } from "./ppiMacroCanonical.js";

export const PPI_MACRO_SCHEMA = "research_ppi_macro_v1";
export const PPI_MACRO_PATH = "/api/research-desk/ppi-macro";
export const PPI_MACRO_AS_OF = "2026-12-29";
export const PPI_MACRO_DIGEST = "0c48610f218e5c12965687a3114c1e5eabdc3655065c47ed6ca6810a531ffffe";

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

export function validatePpiMacroPayload(payload) {
  const data = unwrap(payload);
  if (!isPlainObject(data)) return { ok: false };
  if (data.schema_id !== PPI_MACRO_SCHEMA || data.status !== "ok") return { ok: false };
  if (data.as_of !== PPI_MACRO_AS_OF || data.authorized !== true) return { ok: false };
  if (data.promotion !== false || data.pit_certified !== false) return { ok: false };
  if (data.latest_vintage_not_pit !== true || data.alpha_claim !== false) return { ok: false };
  if (data.causal_claim !== false || data.unit !== "index") return { ok: false };
  if (data.bases_differ !== true || data.level_spread_comparable !== false) return { ok: false };
  if (data.computed_sa_yoy_not_published_nsa_yoy !== true) return { ok: false };
  if (data.payload_digest !== PPI_MACRO_DIGEST) return { ok: false };
  if (!deepEqual(data, PPI_MACRO_CANONICAL)) return { ok: false };
  return { ok: true, data: PPI_MACRO_CANONICAL };
}

function closedHtml(reason) {
  return `<section class="rpm-root" data-ppi-macro-status="unknown" aria-label="BLS PPI prints"><h3>BLS PPI final demand seasonally adjusted</h3><p class="rpm-unknown">${UNKNOWN}</p><p class="rpm-muted">${escapeHtml(reason || "Pinned PPI receipt failed closed.")}</p></section>`;
}

function chartSvg(canonical, field, yMin, yMax, title, base, prelimField) {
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
  const points = months
    .map((row, index) => `${xAt(index).toFixed(2)},${yAt(Number(row[field])).toFixed(2)}`)
    .join(" ");
  const dots = months
    .map((row, index) => {
      const prelim = row[prelimField] === true;
      const r = prelim ? 3.1 : 2.2;
      return `<circle cx="${xAt(index).toFixed(2)}" cy="${yAt(Number(row[field])).toFixed(2)}" r="${r}" fill="currentColor"${prelim ? ' class="rpm-prelim"' : ""}></circle>`;
    })
    .join("");
  return `<figure class="rpm-chart" data-ppi-chart="${escapeHtml(field)}">
    <figcaption>${escapeHtml(title)} · y ${escapeHtml(yMin)} to ${escapeHtml(yMax)} ${escapeHtml(canonical.chart.y_unit)} · base ${escapeHtml(base)} · months ${escapeHtml(months[0].period)}–${escapeHtml(months[months.length - 1].period)} · Aug–Nov 2026 preliminary</figcaption>
    <svg viewBox="0 0 ${width} ${height}" role="img" aria-label="${escapeHtml(title)} index chart with labeled y range, base, and preliminary flags">
      <line x1="${padL}" y1="${padT}" x2="${padL}" y2="${height - padB}" stroke="currentColor" stroke-width="1"></line>
      <line x1="${padL}" y1="${height - padB}" x2="${width - padR}" y2="${height - padB}" stroke="currentColor" stroke-width="1"></line>
      <text x="8" y="${padT + 4}" class="rpm-axis">${escapeHtml(yMax)}</text>
      <text x="8" y="${height - padB}" class="rpm-axis">${escapeHtml(yMin)}</text>
      <text x="${padL}" y="${height - 12}" class="rpm-axis">${escapeHtml(months[0].period)}</text>
      <text x="${width - padR}" y="${height - 12}" text-anchor="end" class="rpm-axis">${escapeHtml(months[months.length - 1].period)}</text>
      <polyline fill="none" stroke="currentColor" stroke-width="2" points="${points}"></polyline>
      ${dots}
    </svg>
  </figure>`;
}

export function researchPpiMacroHtml(payload) {
  const checked = validatePpiMacroPayload(payload);
  if (!checked.ok) return closedHtml(unwrap(payload)?.reason || "canonical_mismatch");
  const data = checked.data;
  const latest = data.latest;
  const links = data.official_links
    .map((href) => `<a href="${escapeHtml(href)}" rel="noopener noreferrer">${escapeHtml(href)}</a>`)
    .join(" · ");
  return `<section class="rpm-root" data-ppi-macro-status="ok" data-ppi-macro-digest="${escapeHtml(data.payload_digest)}" aria-label="BLS PPI prints">
    <h3>BLS PPI final demand seasonally adjusted</h3>
    <p class="rpm-lead">Descriptive Macro panel. Units: index. WPSFD4 base Nov 2009=100. WPSFD49116 base Aug 2013=100. Series bases differ; level spread is not comparable.</p>
    <p class="rpm-muted">Observation period latest ${escapeHtml(data.observation_period_latest)}. Retrieved ${escapeHtml(data.retrieval_utc)}. Cutoff ${escapeHtml(data.observation_cutoff)}. Latest vintage after cutoff; not PIT.</p>
    <p class="rpm-muted">Official release separately observed ${escapeHtml(data.official_release_observed_utc)}. Publication and revision of each historical point ${escapeHtml(data.historical_point_publication_revision)}. August–November 2026 prints preliminary. Coverage ${escapeHtml(String(data.matched_months))}/35 months.</p>
    <div class="rpm-cards">
      <article class="rpm-card"><strong>Final demand WPSFD4</strong><span class="mono-nums">${escapeHtml(latest.final_demand_index)} index</span><small>Nov 2026 preliminary · base Nov 2009=100 · prior Oct ${escapeHtml(latest.prior_final_demand_index)} · Nov 2025 ${escapeHtml(latest.year_ago_final_demand_index)}</small></article>
      <article class="rpm-card"><strong>Final demand less foods, energy, and trade WPSFD49116</strong><span class="mono-nums">${escapeHtml(latest.core_index)} index</span><small>Nov 2026 preliminary · base Aug 2013=100 · prior Oct ${escapeHtml(latest.prior_core_index)} · Nov 2025 ${escapeHtml(latest.year_ago_core_index)}</small></article>
      <article class="rpm-card"><strong>Final demand MoM</strong><span class="mono-nums">${escapeHtml(latest.final_demand_mom_pct)}%</span><small>percent · denominator ${escapeHtml(latest.mom_denominator_period)} ${escapeHtml(latest.prior_final_demand_index)}</small></article>
      <article class="rpm-card"><strong>Core MoM</strong><span class="mono-nums">${escapeHtml(latest.core_mom_pct)}%</span><small>percent · denominator ${escapeHtml(latest.mom_denominator_period)} ${escapeHtml(latest.prior_core_index)}</small></article>
      <article class="rpm-card"><strong>Final demand computed SA YoY</strong><span class="mono-nums">${escapeHtml(latest.final_demand_sa_yoy_pct)}%</span><small>computed SA YoY, not published NSA YoY · denominator ${escapeHtml(latest.yoy_denominator_period)} ${escapeHtml(latest.year_ago_final_demand_index)}</small></article>
      <article class="rpm-card"><strong>Core computed SA YoY</strong><span class="mono-nums">${escapeHtml(latest.core_sa_yoy_pct)}%</span><small>computed SA YoY, not published NSA YoY · denominator ${escapeHtml(latest.yoy_denominator_period)} ${escapeHtml(latest.year_ago_core_index)}</small></article>
    </div>
    <div class="rpm-charts">
      ${chartSvg(data, "final_demand_index", data.chart.final_demand_y_min, data.chart.final_demand_y_max, "PPI final demand SA", data.chart.final_demand_base, "final_demand_preliminary")}
      ${chartSvg(data, "core_index", data.chart.core_y_min, data.chart.core_y_max, "PPI final demand less foods, energy, and trade SA", data.chart.core_base, "core_preliminary")}
    </div>
    <p class="rpm-source">Official source: ${links}</p>
    <p class="rpm-muted">Sanitized receipt does not reconstruct original retries. Opaque original receipt hash only. Not promotion, causal, predictive, or alpha. Read-only pinned receipt.</p>
  </section>`;
}
