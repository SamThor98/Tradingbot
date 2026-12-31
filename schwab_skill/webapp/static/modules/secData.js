/**
 * Pure SEC data panel renderers. Ticker hub can reuse these JSON shapes.
 */

import { htmlText } from "./format.js";

export function noDataMessage(payload) {
  if (!payload || payload.status === "no_data_yet") {
    return payload?.message || "No data yet";
  }
  return "";
}

export function stampLine(payload) {
  const source = payload?.source || "sec_edgar";
  const asOf = payload?.accepted_at || payload?.as_of || "Unknown";
  return `${source} · accepted ${asOf}`;
}

export function secDataHtml(view) {
  const profile = view?.profile || {};
  const fundamentals = view?.fundamentals || {};
  const insiders = view?.insiders || {};
  const institutions = view?.institutions || {};
  const clusters = view?.clusters || {};
  return `
    <p class="muted">Research only. Point-in-time SEC EDGAR streams for thesis work. Missing cache stays "No data yet".</p>
    ${sectionHtml("Profile", profile, profileBody(profile))}
    ${sectionHtml("Fundamentals", fundamentals, fundamentalsBody(fundamentals))}
    ${sectionHtml("Insiders", insiders, insidersBody(insiders))}
    ${sectionHtml("Institutions", institutions, institutionsBody(institutions))}
    ${sectionHtml("Recent cluster buys", clusters, clustersBody(clusters))}
  `;
}

function sectionHtml(title, payload, body) {
  const empty = noDataMessage(payload);
  return `<section class="secdata-block"><h4>${htmlText(title)}</h4><p class="muted">${htmlText(stampLine(payload))}</p>${
    empty ? `<p class="muted">${htmlText(empty)}</p>` : body
  }</section>`;
}

function profileBody(profile) {
  return `<p><strong>${htmlText(profile.name || profile.symbol)}</strong> · SIC ${htmlText(profile.sic)} ${htmlText(
    profile.sic_description || "",
  )} · ${htmlText(profile.sic_division || "")}</p>`;
}

function fundamentalsBody(fundamentals) {
  const latest = fundamentals.latest || {};
  const inflection = fundamentals.inflection || {};
  return `<p>Quarter ${htmlText(latest.period_end)} revenue ${htmlText(latest.revenue)} · YoY ${fmtPct(
    latest.revenue_yoy,
  )} · gross margin ${fmtPct(latest.gross_margin)}</p>
    <p>Inflection score ${htmlText(inflection.score)} / ${htmlText(inflection.max_score)} · revenue accelerating ${yesNo(
      inflection.revenue_growth_accelerating,
    )} · margins turning up ${yesNo(inflection.margins_turning_up)} · losses narrowing ${yesNo(
      inflection.losses_narrowing,
    )} · dilution ≤10% ${yesNo(inflection.dilution_ok)}</p>`;
}

function insidersBody(insiders) {
  const rows = (insiders.transactions || [])
    .slice(0, 8)
    .map(
      (row) =>
        `<tr><td>${htmlText(row.filing_date)}</td><td>${htmlText(row.owner_name)}</td><td>${htmlText(
          row.role,
        )}</td><td>${htmlText(row.code)}</td><td>${htmlText(row.shares)}</td><td>${htmlText(row.price)}</td><td>${htmlText(
          row.value_usd,
        )}</td></tr>`,
    )
    .join("");
  const cluster = insiders.cluster_buy?.detected
    ? `Cluster buy: ${htmlText(insiders.cluster_buy.latest?.insider_count)} insiders`
    : "No cluster buy in the cached window.";
  return `<p>${cluster}</p><table class="filing-intel-table"><thead><tr><th>Filed</th><th>Insider</th><th>Role</th><th>Code</th><th>Shares</th><th>Price</th><th>Value</th></tr></thead><tbody>${
    rows || "<tr><td colspan='7' class='muted'>No data yet</td></tr>"
  }</tbody></table>`;
}

function institutionsBody(institutions) {
  return `<p>Period ${htmlText(institutions.period)} vs ${htmlText(institutions.prior_period)} · holders ${htmlText(
    institutions.holder_count,
  )} (${htmlText(institutions.holder_count_change)}) · shares ${htmlText(institutions.shares)} (${htmlText(
    institutions.shares_change,
  )})</p><p class="muted">${htmlText((institutions.limits || [])[0] || "")}</p>`;
}

function clustersBody(clusters) {
  const items = clusters.items || [];
  if (!items.length) return `<p class="muted">No data yet</p>`;
  return `<ul>${items
    .slice(0, 12)
    .map(
      (row) =>
        `<li><strong>${htmlText(row.symbol)}</strong> · ${htmlText(row.insider_count)} insiders · ${htmlText(
          row.window_start,
        )} to ${htmlText(row.window_end)}</li>`,
    )
    .join("")}</ul>`;
}

function fmtPct(value) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return "Unknown";
  return `${(Number(value) * 100).toFixed(1)}%`;
}

function yesNo(value) {
  if (value === true) return "yes";
  if (value === false) return "no";
  return "Unknown";
}
