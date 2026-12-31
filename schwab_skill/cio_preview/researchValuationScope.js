/**
 * AAPL/NVDA illustrative valuation evidence.
 * Trust is the independent static canonical pin. Caller trusted, response
 * self-report, and window globals are ignored.
 */

import {
  VALUATION_SCOPE_CANONICAL,
  VALUATION_SCOPE_DIGEST,
  VALUATION_SCOPE_SHA256,
} from "./valuationScopeCanonical.js";

export const VALUATION_SCOPE_SCHEMA = "research_cio_valuation_scope_v1";
export const VALUATION_SCOPE_PATH = "/api/research-desk/valuation-scope";
export const VALUATION_SCOPE_AS_OF = "2026-12-29";

const UNKNOWN = "Unknown";
const TRILLION_LABEL = Object.freeze({
  4990351298800: "4.990T",
  3362640000000: "3.36264T",
});

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

export function canonical(value) {
  if (Array.isArray(value)) return `[${value.map(canonical).join(",")}]`;
  if (value && typeof value === "object") {
    return `{${Object.keys(value)
      .sort()
      .map((key) => `${JSON.stringify(key)}:${canonical(value[key])}`)
      .join(",")}}`;
  }
  return JSON.stringify(value);
}

function deepFreeze(value) {
  if (!value || typeof value !== "object") return value;
  for (const item of Object.values(value)) deepFreeze(item);
  if (!Object.isFrozen(value)) Object.freeze(value);
  return value;
}

deepFreeze(VALUATION_SCOPE_CANONICAL);

function fail(reason) {
  return { ok: false, reason };
}

export function classifyValuationScope(payload, _trustedIgnored) {
  const trusted = VALUATION_SCOPE_CANONICAL;
  if (!trusted || typeof trusted !== "object") return fail("pinned_canonical_missing");
  if (!payload || typeof payload !== "object") return fail("unavailable");
  if (trusted.payload_digest !== VALUATION_SCOPE_DIGEST) return fail("pinned_digest_mismatch");
  if (canonical(payload) !== canonical(trusted)) return fail("canonical_mismatch");
  if (payload.schema_id !== VALUATION_SCOPE_SCHEMA || payload.as_of !== VALUATION_SCOPE_AS_OF) {
    return fail("schema_or_cutoff");
  }
  if (payload.forecast !== false || payload.price_target !== false || payload.recommendation !== false) {
    return fail("claim_flags");
  }
  if (payload.pit_certified !== false || payload.alpha_claim !== false || payload.promotion !== false) {
    return fail("claim_flags");
  }
  if (!Array.isArray(payload.cards) || payload.cards.length !== 2) return fail("card_count");
  for (const card of payload.cards) {
    if (!(card.cover_shares.raw > 0) || !card.latest_close.close || !card.illustrative_equity_value.exact) {
      return fail("forged_equity");
    }
    if (card.cover_shares.tag !== "EntityCommonStockSharesOutstanding") return fail("forged_shares_tag");
    if (card.historic_equity_value.pit_certified !== false || card.historic_equity_value.ex_post !== true) {
      return fail("historic_pit_claim");
    }
    if (card.enterprise_value_estimate.status !== "unknown") return fail("enterprise_value_claimed");
    if (card.enterprise_value_estimate.reason !== "cash_debt_clock_mismatch_vs_shares_date") {
      return fail("enterprise_value_reason");
    }
    if (card.split_reconciliation.corporate_action_equivalence_certified !== false) {
      return fail("split_equivalence_claimed");
    }
    if (card.split_reconciliation.empty_export_means !== "no_splits_detected") {
      return fail("split_export_claim");
    }
  }
  return { ok: true, data: trusted };
}

function metric(item) {
  if (!item || item.status !== "measured") return UNKNOWN;
  return item.display || item.close || String(item.raw);
}

function trillion(card) {
  return TRILLION_LABEL[card.illustrative_equity_value.raw] || UNKNOWN;
}

export function researchValuationScopeHtml(payload, _trustedIgnored) {
  const classified = classifyValuationScope(payload, _trustedIgnored);
  if (!classified.ok) {
    return `<section class="rvs-root" data-rvs-ready="false" data-valuation-scope-status="unknown"><p class="rvs-unknown">${UNKNOWN}</p><p>${escapeHtml(classified.reason)}</p></section>`;
  }
  const cards = classified.data.cards
    .map(
      (card) => `
      <article class="rvs-card" data-rvs-ticker="${escapeHtml(card.ticker)}">
        <h2>${escapeHtml(card.issuer_name)} · ${escapeHtml(card.ticker)}</h2>
        <p class="rvs-headline"><strong>${escapeHtml(trillion(card))}</strong> · ${escapeHtml(metric(card.approximate_trailing_earnings_multiple))} · illustrative</p>
        <dl>
          <dt>Cover shares</dt><dd>${escapeHtml(card.cover_shares.raw)} on ${escapeHtml(card.cover_shares.end)}; filed ${escapeHtml(card.cover_shares.filed)}</dd>
          <dt>Latest close</dt><dd>${escapeHtml(card.latest_close.close)} on ${escapeHtml(card.latest_close.date)}</dd>
          <dt>Shares-date close</dt><dd>${escapeHtml(card.shares_date_close.close)} on ${escapeHtml(card.shares_date_close.date)}</dd>
          <dt>Illustrative equity value</dt><dd>${escapeHtml(trillion(card))} · ${escapeHtml(metric(card.illustrative_equity_value))} USD bn · not official market cap</dd>
          <dt>Ex-post cover-date equity</dt><dd>${escapeHtml(metric(card.historic_equity_value))} USD bn · not PIT; shares disclosed ${escapeHtml(card.historic_equity_value.shares_filed)}</dd>
          <dt>TTM net income</dt><dd>${escapeHtml(card.ttm_net_income.raw)} through ${escapeHtml(card.ttm_net_income.end)}</dd>
          <dt>Approx. trailing multiple</dt><dd>${escapeHtml(metric(card.approximate_trailing_earnings_multiple))} · illustrative</dd>
          <dt>Cash</dt><dd>${escapeHtml(card.cash.raw)} on ${escapeHtml(card.cash.end)}</dd>
          <dt>Enterprise-value estimate</dt><dd class="rvs-unknown">${escapeHtml(metric(card.enterprise_value_estimate))} · ${escapeHtml(card.enterprise_value_estimate.reason)}</dd>
          <dt>Split export</dt><dd>no splits detected; not proof of equivalent corporate-action basis</dd>
          <dt>Accession</dt><dd>${escapeHtml(card.cover_shares.accn)} accepted ${escapeHtml(card.cover_shares.accepted_at)}</dd>
        </dl>
      </article>`,
    )
    .join("");
  return `<section class="rvs-root" data-rvs-ready="true" data-valuation-scope-status="ok" data-valuation-scope-digest="${escapeHtml(classified.data.payload_digest)}" data-valuation-scope-sha="${escapeHtml(VALUATION_SCOPE_SHA256)}">
      <h1>CIO Brain valuation evidence</h1>
      <p class="rvs-lead">AAPL and NVDA only. Illustrative equity value is last reported cover-page common shares times the approved split-adjusted close. AAPL 4.990T / 37.756x. NVDA 3.36264T / 14.862x. Not official market cap. Historic cover-date equity is an ex-post estimate, not PIT. Empty split export means no splits detected, not equivalent corporate-action basis. Enterprise value stays Unknown because cash and debt clocks differ from the cover shares date. No forecast, price target, recommendation, or alpha. Alphabet, CVX, and other companies remain Unknown.</p>
      ${cards}
    </section>`;
}

export function renderValuationScope(host, payload, trusted) {
  if (!host) return classifyValuationScope(payload, trusted);
  host.innerHTML = researchValuationScopeHtml(payload, trusted);
  return classifyValuationScope(payload, trusted);
}

if (typeof window !== "undefined") {
  window.ResearchValuationScope = {
    classify: classifyValuationScope,
    classifyValuationScope,
    render: renderValuationScope,
    renderValuationScope,
    canonical,
    html: researchValuationScopeHtml,
  };
}
