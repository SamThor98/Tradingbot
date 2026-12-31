/** Pure renderer for the read-only catalyst impact estimator. XSS-safe. */

import { safeHttpUrl } from "./format.js";

export function escapeHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

const TIER_BADGE_LABELS = {
  1: "T1 Binary",
  2: "T2 Major",
};

export const IMPACT_HEADER = "Tier 1 & 2 only · $0 local filings · Read-only";

export function formatUsd(value) {
  const number = Number(value);
  if (!Number.isFinite(number)) return "unmeasured";
  const sign = number < 0 ? "-" : "";
  const abs = Math.abs(number);
  if (abs >= 1_000_000_000) return `${sign}$${(abs / 1_000_000_000).toFixed(2)}B`;
  if (abs >= 1_000_000) return `${sign}$${(abs / 1_000_000).toFixed(2)}M`;
  if (abs >= 1_000) return `${sign}$${(abs / 1_000).toFixed(1)}K`;
  return `${sign}$${abs.toFixed(0)}`;
}

export function formatPctOfTtm(value) {
  const number = Number(value);
  if (!Number.isFinite(number)) return "unmeasured";
  return `${number.toFixed(1)}% of TTM revenue`;
}

export function materialityBadgeHtml(item) {
  const band = String(item?.materiality_band || "unmeasured").toLowerCase();
  const safeBand = ["transformative", "material", "moderate", "minor", "unmeasured"].includes(band)
    ? band
    : "unmeasured";
  return `<span class="catalyst-impact-materiality catalyst-impact-${safeBand}" data-materiality="${escapeHtml(safeBand)}">${escapeHtml(safeBand)}</span>`;
}

export function catalystTierBadgeHtml(event) {
  const tier = Number(event?.tier ?? event?.catalyst_tier);
  if (![1, 2].includes(tier)) {
    return "";
  }
  const label = event?.short_label || event?.catalyst_tier_label || TIER_BADGE_LABELS[tier];
  return `<span class="catalyst-tier-badge catalyst-tier-${tier}" data-catalyst-tier="${tier}">${escapeHtml(label)}</span>`;
}

export function citationHtml(citation) {
  const href = safeHttpUrl(citation?.url);
  const excerpt = escapeHtml(citation?.excerpt || "");
  const meta = [
    citation?.form_type,
    citation?.filing_date,
    citation?.accession_number,
    citation?.source_type,
  ]
    .filter(Boolean)
    .map((part) => escapeHtml(part))
    .join(" · ");
  const link = href
    ? `<a href="${escapeHtml(href)}" target="_blank" rel="noopener">${escapeHtml(citation?.form_type || "filing")}</a>`
    : escapeHtml(citation?.source_type || "source");
  return `<li class="catalyst-impact-citation">${link}${meta ? ` · ${meta}` : ""}${excerpt ? `<div class="muted">${excerpt}</div>` : ""}</li>`;
}

export function catalystImpactView(envelope) {
  if (!envelope?.ok) {
    return {
      state: "error",
      items: [],
      summary: {},
      pillar4Label: "",
      asOf: "",
      caveats: [],
      note: envelope?.error || envelope?.user_message || "Catalyst impact could not be loaded.",
    };
  }
  const data = envelope.data || {};
  const items = Array.isArray(data.items) ? data.items : [];
  return {
    state: items.length ? "ready" : "empty",
    items,
    summary: data.summary || {},
    pillar4Label: data.pillar_4_label || "",
    asOf: data.as_of || "",
    caveats: Array.isArray(data.caveats) ? data.caveats : [],
    note: "",
  };
}

function impactValueHtml(item) {
  const basis = String(item?.impact_basis || "unmeasured");
  if (basis === "unmeasured" || item?.materiality_band === "unmeasured") {
    if (Number.isFinite(Number(item?.estimated_annual_revenue_impact_usd)) || Number.isFinite(Number(item?.estimated_tam_usd))) {
      const dollars = formatUsd(item.estimated_tam_usd ?? item.estimated_annual_revenue_impact_usd);
      return `${escapeHtml(dollars)} · unmeasured vs TTM`;
    }
    return "unmeasured";
  }
  if (basis === "phase3_tam_vs_ttm") {
    return `TAM ${escapeHtml(formatUsd(item.estimated_tam_usd))} vs TTM ${escapeHtml(formatUsd(item.ttm_revenue_usd))} · ${escapeHtml(formatPctOfTtm(item.pct_of_ttm_revenue))}`;
  }
  return `${escapeHtml(formatUsd(item.estimated_annual_revenue_impact_usd))} · ${escapeHtml(formatPctOfTtm(item.pct_of_ttm_revenue))}`;
}

function pillar4Html(item, label) {
  const text = label || item?.pillar_4_label || "";
  if (!text) return "";
  const flag = item?.pillar4_trajectory_inflection ? "inflection" : "watch";
  const shrink = item?.allows_shrinking_revenue_exception ? " · Tier 1 shrinking-revenue exception" : "";
  return `<span class="catalyst-impact-pillar4" data-pillar4="${escapeHtml(flag)}">${escapeHtml(text)} · ${escapeHtml(flag)}${escapeHtml(shrink)}</span>`;
}

export function catalystImpactHtml(view) {
  const header = `<p class="catalyst-impact-kicker">${escapeHtml(IMPACT_HEADER)}</p>`;
  const pillar = view.pillar4Label
    ? `<p class="catalyst-impact-pillar-label">${escapeHtml(view.pillar4Label)}</p>`
    : "";
  const stamp = view.asOf ? `<p class="muted">Snapshot as of ${escapeHtml(view.asOf)}</p>` : "";
  const caveats = (view.caveats || [])
    .map((line) => `<p class="muted">${escapeHtml(line)}</p>`)
    .join("");
  if (view.state === "error") {
    return `${header}${pillar}${stamp}<p class="error">${escapeHtml(view.note || "Catalyst impact could not be loaded.")}</p>`;
  }
  if (view.state === "empty") {
    return `${header}${pillar}${stamp}${caveats}<p class="muted">No Tier 1 or Tier 2 catalyst impact rows in this window.</p>`;
  }
  const rows = view.items
    .map((item) => {
      const citations = Array.isArray(item.citations) ? item.citations : [];
      const citationBlock = citations.length
        ? `<details class="catalyst-impact-citations"><summary>Filing citations (${citations.length})</summary><ul>${citations.map(citationHtml).join("")}</ul></details>`
        : `<p class="muted">No filing citation available.</p>`;
      return `<article class="catalyst-impact-card" data-ticker="${escapeHtml(item.ticker)}" data-tier="${escapeHtml(item.tier)}" data-materiality="${escapeHtml(item.materiality_band || "unmeasured")}">
        <header>
          ${catalystTierBadgeHtml(item)}
          <strong>${escapeHtml(item.ticker)}</strong>
          ${materialityBadgeHtml(item)}
        </header>
        <p>${escapeHtml(item.title || item.event_type || "—")} · ${escapeHtml(item.event_date || "—")}</p>
        <p>${impactValueHtml(item)}</p>
        <p>${pillar4Html(item, view.pillar4Label)}</p>
        <p class="muted">Confidence: ${escapeHtml(item.confidence || "unmeasured")}</p>
        ${citationBlock}
      </article>`;
    })
    .join("");
  const summary = view.summary || {};
  const summaryLine = `Measured ${escapeHtml(summary.measured ?? 0)} · unmeasured ${escapeHtml(summary.unmeasured ?? 0)} · inflection ${escapeHtml(summary.pillar4_inflection ?? 0)}`;
  return `${header}${pillar}${stamp}${caveats}<p class="muted">${summaryLine}</p><div class="catalyst-impact-list">${rows}</div>`;
}
