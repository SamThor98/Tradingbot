/**
 * Guarded source coverage/status registry.
 * Trust is the independent static canonical pin. Caller trusted, response
 * self-report, and window globals are ignored. Navigation uses an allowlist.
 */

import {
  SOURCE_REGISTRY_CANONICAL,
  SOURCE_REGISTRY_DIGEST,
} from "./sourceRegistryCanonical.js";

export const SOURCE_REGISTRY_SCHEMA = "research_source_registry_v1";
export const SOURCE_REGISTRY_AS_OF = "2026-12-29";
export const SOURCE_REGISTRY_AUDIENCE = "operator";

const UNKNOWN = "Unknown";
const SOURCE_IDS = Object.freeze([
  "source_coverage_catalog",
  "cached_screener_leadership",
  "company_profit_bridge_AAPL",
  "company_profit_bridge_NVDA",
  "company_profit_bridge_CVX",
  "alphabet_profit_bridge",
  "fundamentals_comparison_ttm",
  "labor_macro",
  "inflation_cpi",
  "retail_sales",
  "valuation_scope",
  "cvx_reconciled_history",
  "ppi_macro",
  "annual_cash_conversion",
  "weekly_stage_context",
  "current_sector_breadth",
  "cvx_annual_tagged_cash",
  "housing_rendered",
  "bea_pce_release",
  "fed_g17_table11",
  "msft_annual_tagged_cash",
  "treasury_nominal_par_curve",
  "bls_jolts",
  "bea_gdp_release",
  "bls_eci_table_a",
  "fed_g19_release",
]);
const NAV = Object.freeze({
  source_coverage_catalog: Object.freeze({
    tab: "sources",
    label: "Open Data Sources catalog",
    anchor: "researchSourceCoverageBody",
  }),
  cached_screener_leadership: Object.freeze({
    tab: "screener",
    label: "Open Screener",
    anchor: "researchCachedScreenerSection",
  }),
  company_profit_bridge_AAPL: Object.freeze({
    tab: "company-history",
    label: "Open Company History · AAPL",
    anchor: "researchProfitBridgeHost",
    ticker: "AAPL",
  }),
  company_profit_bridge_NVDA: Object.freeze({
    tab: "company-history",
    label: "Open Company History · NVDA",
    anchor: "researchProfitBridgeHost",
    ticker: "NVDA",
  }),
  company_profit_bridge_CVX: Object.freeze({
    tab: "company-history",
    label: "Open Company History · CVX",
    anchor: "researchProfitBridgeHost",
    ticker: "CVX",
  }),
  alphabet_profit_bridge: Object.freeze({
    tab: "company-history",
    label: "Open Company History · GOOGL Class A (shared issuer)",
    anchor: "researchProfitBridgeHost",
    ticker: "GOOGL",
  }),
  fundamentals_comparison_ttm: Object.freeze({
    tab: "company-history",
    label: "Open Company History",
    anchor: "researchFundamentalsComparisonHost",
  }),
  labor_macro: Object.freeze({
    tab: "terrain",
    label: "Open Market Terrain",
    anchor: "researchLaborMacroHost",
  }),
  inflation_cpi: Object.freeze({
    tab: "terrain",
    label: "Open Market Terrain",
    anchor: "researchInflationCpiHost",
  }),
  retail_sales: Object.freeze({
    tab: "terrain",
    label: "Open Market Terrain",
    anchor: "researchRetailSalesHost",
  }),
  valuation_scope: Object.freeze({
    tab: "valuation",
    label: "Open Valuation",
    anchor: "researchValuationScopeHost",
  }),
  cvx_reconciled_history: Object.freeze({
    tab: "company-history",
    label: "Open Company History · CVX revenue",
    anchor: "researchCvxReconciledHost",
    ticker: "CVX",
  }),
  ppi_macro: Object.freeze({
    tab: "terrain",
    label: "Open Market Terrain",
    anchor: "researchPpiMacroHost",
  }),
  annual_cash_conversion: Object.freeze({
    tab: "company-history",
    label: "Open Company History",
    anchor: "researchAnnualCashConversionHost",
  }),
  weekly_stage_context: Object.freeze({
    tab: "screener", label: "Open Weekly Trend Context", anchor: "researchWeeklyStageHost",
  }),
  current_sector_breadth: Object.freeze({
    tab: "terrain", label: "Open Current Sector Breadth", anchor: "sector-breadth-card",
  }),
  cvx_annual_tagged_cash: Object.freeze({
    tab: "company-history", label: "Open Chevron Annual Tagged Cash", anchor: "researchCvxAnnualCashHost", ticker: "CVX",
  }),
  housing_rendered: Object.freeze({
    tab: "terrain", label: "Open Housing Rendered Release", anchor: "researchHousingRenderedHost",
  }),
  bea_pce_release: Object.freeze({ tab: "terrain", label: "Open BEA Personal Income & PCE", anchor: "researchBeaPceHost" }),
  fed_g17_table11: Object.freeze({ tab: "terrain", label: "Open Federal Reserve G.17", anchor: "researchFedG17Host" }),
  msft_annual_tagged_cash: Object.freeze({ tab: "company-history", label: "Open Microsoft Annual Tagged Cash", anchor: "researchMsftAnnualCashHost", ticker: "MSFT" }),
  treasury_nominal_par_curve: Object.freeze({ tab: "terrain", label: "Open Treasury Nominal Par Curve", anchor: "researchTreasuryCurveHost" }),
  bls_jolts: Object.freeze({ tab: "terrain", label: "Open BLS JOLTS", anchor: "researchJoltsHost" }),
  bea_gdp_release: Object.freeze({ tab: "terrain", label: "Open BEA Q3 GDP", anchor: "researchBeaGdpHost" }),
  bls_eci_table_a: Object.freeze({ tab: "terrain", label: "Open BLS ECI Table A", anchor: "researchEciHost" }),
  fed_g19_release: Object.freeze({ tab: "terrain", label: "Open Federal Reserve G.19", anchor: "researchG19Host" }),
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

deepFreeze(SOURCE_REGISTRY_CANONICAL);

function fail(reason) {
  return { ok: false, reason };
}

function navFor(sourceId) {
  if (!SOURCE_IDS.includes(sourceId)) {
    return { tab: "sources", label: "Open related desk", anchor: "" };
  }
  return NAV[sourceId] || { tab: "sources", label: "Open related desk", anchor: "" };
}

export function classifySourceRegistry(payload, _trustedIgnored) {
  const trusted = SOURCE_REGISTRY_CANONICAL;
  if (!trusted || typeof trusted !== "object") return fail("pinned_canonical_missing");
  if (!payload || typeof payload !== "object") return fail("unavailable");
  if (trusted.payload_digest !== SOURCE_REGISTRY_DIGEST) return fail("pinned_digest_mismatch");
  if (canonical(payload) !== canonical(trusted)) return fail("canonical_mismatch");
  if (payload.schema_id !== SOURCE_REGISTRY_SCHEMA || payload.as_of !== SOURCE_REGISTRY_AS_OF) {
    return fail("schema_or_cutoff");
  }
  if (payload.audience !== SOURCE_REGISTRY_AUDIENCE || payload.authorized !== true) return fail("audience");
  if (
    payload.promotion !== false ||
    payload.qualification !== false ||
    payload.alpha_claim !== false
  ) {
    return fail("claim_flags");
  }
  if (!Array.isArray(payload.sources) || payload.sources.length !== 26) return fail("row_count");
  if (payload.sources.map((row) => row.id).join("|") !== SOURCE_IDS.join("|")) return fail("ids");
  if (payload.catalog_checked_at !== "2026-12-30T18:52:58Z") return fail("catalog_clock");
  if (payload.sources[0].retrieval_date !== "Unknown") return fail("catalog_retrieval_claim");
  if (payload.sources[1].coverage_label !== "1469 accepted / 28 rejected") return fail("leadership_count");
  if (payload.sources[1].pit_status !== "partial_membership_not_pit_certified") {
    return fail("leadership_pit");
  }
  if (payload.sources[0].pit_status !== "partial historical membership, not PIT certified") {
    return fail("catalog_pit");
  }
  if (payload.ppi_included !== true || payload.annual_included !== true) return fail("ppi_annual");
  if (payload.sources[12].coverage_label !== "35 / 35 matched months · both series") {
    return fail("ppi_count");
  }
  if (payload.sources[13].coverage_label !== "3 issuers · 6 full FY rows · 24 original receipts") {
    return fail("annual_count");
  }
  if (payload.sources[4].coverage_present !== 0 || payload.sources[4].status !== "unknown") {
    return fail("cvx_measured_claim");
  }
  if (payload.ttm_unique_receipts !== 135 || payload.ttm_receipts_additive !== false) {
    return fail("ttm_receipts");
  }
  if (payload.registered_rows !== 26 || payload.deployed_registered_rows !== 18 ||
      payload.staged_candidate_rows !== 8 || payload.existing_catalog_sources !== 16 ||
      payload.present_on_deployed_parent !== false || payload.new_products_live_availability_claim !== false ||
      payload.staged_until_root_activates !== true || payload.required_mount_ids.join("|") !== SOURCE_IDS.slice(18).join("|"))
    return fail("staged_scope");
  return { ok: true, data: trusted };
}

function text(value) {
  if (value === null || value === undefined) return UNKNOWN;
  const raw = String(value).trim();
  return raw ? raw : UNKNOWN;
}

export function researchSourceRegistryHtml(payload, _trustedIgnored) {
  const classified = classifySourceRegistry(payload, _trustedIgnored);
  if (!classified.ok) {
    return `<section class="rsr-panel" data-rsr-status="unavailable"><p>Source registry unavailable. Unknown stays Unknown.</p><p>${escapeHtml(classified.reason)}</p></section>`;
  }
  const data = classified.data;
  const cards = data.sources
    .map((row) => {
      const nav = navFor(row.id);
      const pin = row.pin && typeof row.pin === "object" ? row.pin : {};
      const clockLabel = row.id === "source_coverage_catalog" ? "Catalog checked-at" : "Retrieval date";
      const clockValue = row.id === "source_coverage_catalog" ? row.catalog_checked_at : row.retrieval_date;
      return `<article class="rsr-card" data-rsr-card="${escapeHtml(row.id)}" data-rsr-status="${escapeHtml(text(row.status))}">
        <header>
          <p class="rsr-kicker">${escapeHtml(text(row.kind))}</p>
          <h3>${escapeHtml(text(row.label))}</h3>
          <p class="rsr-flag">${escapeHtml(text(row.status))}</p>
        </header>
        <dl>
          <div><dt>Coverage</dt><dd>${escapeHtml(text(row.coverage_label))}</dd></div>
          <div><dt>Unknown / no data</dt><dd>${escapeHtml(text(row.unknown_label))}</dd></div>
          <div><dt>Observation cutoff</dt><dd>${escapeHtml(text(row.observation_cutoff))}</dd></div>
          <div><dt>${escapeHtml(clockLabel)}</dt><dd>${escapeHtml(text(clockValue))}</dd></div>
          <div><dt>Vintage</dt><dd>${escapeHtml(text(row.vintage))}</dd></div>
          <div><dt>PIT</dt><dd>${escapeHtml(text(row.pit_status))}</dd></div>
          <div><dt>Pin</dt><dd class="rsr-pin">${escapeHtml(text(pin.sha256))} · ${escapeHtml(text(pin.bytes))} bytes</dd></div>
        </dl>
        <p class="rsr-note">${escapeHtml(text(row.note).replace("Present on the current deployed parent and in this candidate. This sibling is staged until root activates.", "Mounted research evidence in this read-only preview."))}</p>
        <button type="button" class="rsr-open" data-rsr-nav="${escapeHtml(row.id)}">${escapeHtml(nav.label)}</button>
      </article>`;
    })
    .join("");
  return `<section class="rsr-panel" data-rsr-status="${escapeHtml(text(data.status))}" data-rsr-ready="true" aria-labelledby="researchSourceRegistryHeading">
    <header>
      <p class="rsr-kicker">CIO Brain source registry</p>
      <h2 id="researchSourceRegistryHeading">Verified source coverage and clocks</h2>
      <p>Sealed research source coverage and clocks. 23 prior registered rows plus 3 staged candidate rows. The three additions require host acceptance; no live availability claim. Existing 16-source Data Sources catalog stays below. No alpha or qualification.</p>
      <p>Observation cutoff ${escapeHtml(text(data.observation_cutoff))} · catalog checked-at ${escapeHtml(text(data.catalog_checked_at))} · registered ${escapeHtml(text(data.registered_rows))}</p>
      <p>4 issuer contexts / 5 securities tracked · 3 measured issuer bridges / 4 securities · CVX Unknown. TTM 135 unique receipt records are not additive across products.</p>
    </header>
    <div class="rsr-cards">${cards}</div>
    <p class="rsr-note">PPI, annual, and five new reviewed products use separate sealed payloads. Receipt counts are not additive across products. New navigation requires the exact host anchors and accepted mounts.</p>
    <button type="button" class="rsr-return" data-rsr-return="sources">Return to Data Sources</button>
  </section>`;
}

export function bindResearchSourceRegistry(root, handlers = {}) {
  if (!root || typeof root.addEventListener !== "function") return () => {};
  if (typeof root._researchSourceRegistryUnbind === "function") root._researchSourceRegistryUnbind();
  const onClick = (event) => {
    const back = event.target?.closest?.("[data-rsr-return]");
    if (back) {
      handlers.onOpen?.("sources", "");
      return;
    }
    const btn = event.target?.closest?.("[data-rsr-nav]");
    if (!btn) return;
    const sourceId = btn.getAttribute("data-rsr-nav") || "";
    if (!SOURCE_IDS.includes(sourceId)) return;
    const nav = navFor(sourceId);
    handlers.onOpen?.(nav.tab, nav.anchor, nav.ticker || "");
  };
  root.addEventListener("click", onClick);
  const unbind = () => {
    root.removeEventListener?.("click", onClick);
    if (root._researchSourceRegistryUnbind === unbind) root._researchSourceRegistryUnbind = null;
  };
  root._researchSourceRegistryUnbind = unbind;
  return unbind;
}

export function sourceRegistryNav(sourceId) {
  return navFor(sourceId);
}
