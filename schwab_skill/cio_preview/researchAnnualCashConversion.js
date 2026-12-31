import {
  ANNUAL_CASH_CANONICAL,
  ANNUAL_CASH_DIGEST,
  ANNUAL_CASH_SHA256,
} from "/annualCashConversionCanonical.js";

const SCHEMA = "research_cio_annual_cash_conversion_v1";
const UNKNOWN = "Unknown";

function deepFreeze(value) {
  if (!value || typeof value !== "object") return value;
  for (const item of Object.values(value)) deepFreeze(item);
  if (!Object.isFrozen(value)) Object.freeze(value);
  return value;
}

deepFreeze(ANNUAL_CASH_CANONICAL);

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function wrapTag(tag) {
  return escapeHtml(tag || UNKNOWN).replace(/([a-z])([A-Z])/g, "$1<wbr>$2");
}

function canonical(value) {
  if (Array.isArray(value)) return `[${value.map(canonical).join(",")}]`;
  if (value && typeof value === "object") {
    return `{${Object.keys(value).sort().map((key) => `${JSON.stringify(key)}:${canonical(value[key])}`).join(",")}}`;
  }
  return JSON.stringify(value);
}

function fail(reason) {
  return { ok: false, reason };
}

function classifyAnnualCashConversion(payload, _callerTrustedIgnored) {
  const trusted = ANNUAL_CASH_CANONICAL;
  if (!trusted || typeof trusted !== "object") return fail("pinned_canonical_missing");
  if (!payload || typeof payload !== "object") return fail("unavailable");
  if (trusted.payload_digest !== ANNUAL_CASH_DIGEST) return fail("pinned_digest_mismatch");
  if (canonical(payload) !== canonical(trusted)) return fail("canonical_mismatch");
  if (payload.schema_id !== SCHEMA || payload.as_of !== "2026-12-29") return fail("schema_or_cutoff");
  if (payload.alpha_claim !== false || payload.recommendation !== false || payload.pit_certified !== false) {
    return fail("claim_flags");
  }
  if (!Array.isArray(payload.issuers) || payload.issuers.length !== 3) return fail("issuer_count");
  return { ok: true, data: deepFreeze(JSON.parse(JSON.stringify(trusted))) };
}

function usdBn(raw) {
  return `${(Number(raw) / 1e9).toFixed(3)} USD bn`;
}

function money(item) {
  if (!item || item.status !== "measured" || item.raw == null) return UNKNOWN;
  return `${usdBn(item.raw)} · raw ${escapeHtml(item.raw)} USD`;
}

function ratio(item) {
  if (!item || item.status !== "measured") return UNKNOWN;
  return escapeHtml(item.display || item.exact || UNKNOWN);
}

function durationLabel(days) {
  return `${escapeHtml(days)} elapsed start-to-end days (exclusive)`;
}

function capexLabel(issuerId, tag) {
  if (issuerId === "NVDA" && tag === "PaymentsToAcquireProductiveAssets") {
    return `${wrapTag(tag)} · productive assets, distinct from PP&amp;E`;
  }
  return wrapTag(tag);
}

function yearBlock(label, year, issuerId) {
  if (!year || year.status !== "measured") {
    return `<p>${escapeHtml(label)} ${UNKNOWN}</p>`;
  }
  return `<section class="acc-year">
    <h3>${escapeHtml(label)} FY end ${escapeHtml(year.end)} · ${durationLabel(year.duration_days)}</h3>
    <p class="acc-period">Period ${escapeHtml(year.start)} to ${escapeHtml(year.end)}. Filing clock is separate from period end.</p>
    <dl>
      <dt>Accession</dt><dd>${escapeHtml(year.accn)}<br>filed ${escapeHtml(year.filed)}<br>accepted ${escapeHtml(year.accepted_at)}</dd>
      <dt>Operating cash flow</dt><dd>${money(year.operating_cash_flow)} · ${wrapTag(year.operating_cash_flow.tag)} · ${escapeHtml(year.operating_cash_flow.unit)}</dd>
      <dt>Tagged capex</dt><dd>${money(year.capex)} · ${capexLabel(issuerId, year.capex.tag)} · sign ${escapeHtml(year.capex.sign)}</dd>
      <dt>Simple descriptive FCF</dt><dd>${money(year.free_cash_flow)} · CFO minus tagged capex</dd>
      <dt>Revenue</dt><dd>${money(year.revenue)} · ${wrapTag(year.revenue.tag)}</dd>
      <dt>Net income</dt><dd>${money(year.net_income)} · ${wrapTag(year.net_income.tag)}</dd>
      <dt>FCF / revenue</dt><dd>${ratio(year.fcf_to_revenue)}</dd>
      <dt>CFO / net income</dt><dd>${ratio(year.cfo_to_net_income)}</dd>
    </dl>
  </section>`;
}

function comparisonHtml(issuer) {
  if (issuer.issuer_id === "ALPHABET") {
    return `<p class="acc-unknown">Comparison ${UNKNOWN}: ${escapeHtml(issuer.comparison.reason)}</p>
      <p class="acc-unknown">Revenue comparison ${UNKNOWN}: revenue_taxonomy_mismatch</p>`;
  }
  if (issuer.comparison.status === "measured") {
    return `<p>Current and prior original fiscal years have the same exclusive elapsed length.</p>`;
  }
  return `<p class="acc-unknown">Comparison ${UNKNOWN}: ${escapeHtml(issuer.comparison.reason || UNKNOWN)}</p>`;
}

function renderAnnualCashConversion(host, payload, _callerTrustedIgnored) {
  const classified = classifyAnnualCashConversion(payload);
  if (!classified.ok) {
    host.innerHTML = `<section class="acc-root"><p class="acc-unknown">${UNKNOWN}</p><p>${escapeHtml(classified.reason)}</p></section>`;
    return classified;
  }
  const cards = classified.data.issuers.map((issuer) => {
    const links = issuer.tickers
      .map((ticker) => `<button type="button" class="acc-link" data-acc-ticker="${escapeHtml(ticker)}">${escapeHtml(ticker)}</button>`)
      .join(" ");
    return `<article class="acc-card" data-acc-issuer="${escapeHtml(issuer.issuer_id)}" tabindex="0">
      <h2>${escapeHtml(issuer.issuer_name)}</h2>
      <p class="acc-links">${links}</p>
      ${yearBlock("Current", issuer.current, issuer.issuer_id)}
      ${yearBlock("Prior", issuer.prior, issuer.issuer_id)}
      ${comparisonHtml(issuer)}
    </article>`;
  }).join("");
  host.innerHTML = `<section class="acc-root" data-acc-ready="true">
    <h1>Annual cash generation evidence</h1>
    <p class="acc-lead">Original full fiscal-year 10-K cash flow only. Not TTM, not quarterly, not YTD. Displayed cash amounts are USD billions; traces keep raw USD. Duration labels are elapsed start-to-end days (exclusive). Simple descriptive FCF equals CFO minus tagged capex. Latest-vintage archive is not PIT. No alpha or recommendation. Alphabet is one issuer with GOOGL and GOOG links.</p>
    ${cards}
  </section>`;
  return classified;
}

window.ResearchAnnualCashConversion = {
  classifyAnnualCashConversion,
  renderAnnualCashConversion,
  canonical,
  deepFreeze,
  ANNUAL_CASH_SHA256,
  ANNUAL_CASH_DIGEST,
};
