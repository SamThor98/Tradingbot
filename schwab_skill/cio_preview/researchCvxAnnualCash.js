import { CVX_ANNUAL_CASH_CANONICAL as PINNED } from './cvxAnnualCashCanonical.js';
const esc = value => String(value ?? '').replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;').replaceAll('"', '&quot;').replaceAll("'", '&#39;');
const compact = value => (value / 1e9).toFixed(3);
const percent = value => (Number(value) * 100).toFixed(3) + '%';
const canonical = x => Array.isArray(x) ? `[${x.map(canonical).join(',')}]` : (x && typeof x === 'object' ? `{${Object.keys(x).sort().map(k => `${JSON.stringify(k)}:${canonical(x[k])}`).join(',')}}` : JSON.stringify(x));

export function classifyCvxAnnualCash(payload, _callerTrustedIgnored) {
  const incoming = payload?.data || payload;
  if (!incoming || canonical(incoming) !== canonical(PINNED)) return {ok:false, reason:'canonical_mismatch'};
  if (incoming.as_of !== '2026-12-29' || incoming.ticker !== 'CVX' || incoming.receipt_count !== 12 || incoming.promotion !== false || incoming.pit_certified !== false || incoming.alpha_claim !== false) return {ok:false,reason:'scope_mismatch'};
  for (const row of incoming.rows) {
    const v = row.values_usd;
    if (!Object.values(v).every(n => Number.isSafeInteger(n) && n > 0)) return {ok:false,reason:'invalid_amount'};
    if (v.cfo - v.productive_asset_payments !== row.simple_cfo_minus_tagged_productive_asset_payments_usd) return {ok:false,reason:'arithmetic_mismatch'};
    if (row.operating_income !== null || row.operating_margin !== null || row.conventional_fcf !== null || row.issuer_face_revenue_caption !== null) return {ok:false,reason:'unknown_filled'};
  }
  return {ok:true,data:PINNED};
}

const metric = (label,value,tag='') => `<div class="cva-metric"><dt>${esc(label)}${tag ? `<span class="cva-tag">${esc(tag)}</span>` : ''}</dt><dd>${esc(value)}</dd></div>`;
function receiptTable(row, data) {
  const rs=data.receipts.filter(r=>r.fiscal_year===row.fiscal_year);
  return `<details class="cva-receipts"><summary>Original SEC receipts · ${rs.length}</summary><ul>${rs.map(r=>`<li><strong>${esc(r.tag)}</strong><span>${esc(r.raw)} USD</span><span>${esc(r.accn)} · ${esc(r.form)} · FY</span><span>${esc(r.start)} to ${esc(r.end)}</span><span>Filed ${esc(r.filed)} · accepted ${esc(r.accepted_at)}</span></li>`).join('')}</ul></details>`;
}
function card(row,data) {
  const v=row.values_usd;
  return `<article class="cva-card" tabindex="0" aria-label="Chevron FY ${esc(row.fiscal_year)} annual cash evidence"><h3>FY ${esc(row.fiscal_year)} · ${esc(row.inclusive_calendar_days)} inclusive days</h3><p class="cva-muted">${esc(row.start)} to ${esc(row.end)} · original 10-K</p><dl class="cva-metrics">
  ${metric('Operating cash flow',compact(v.cfo),'NetCashProvidedByUsedInOperatingActivities')}
  ${metric('Productive-assets payments',compact(v.productive_asset_payments),'PaymentsToAcquireProductiveAssets')}
  ${metric('Simple tagged cash surplus',compact(row.simple_cfo_minus_tagged_productive_asset_payments_usd),'CFO minus productive-assets payments; not certified conventional FCF')}
  ${metric('Oil/gas equipment payments',compact(v.oil_gas_equipment_payments),'PaymentsToAcquireOilAndGasPropertyAndEquipment · separate, do not add')}
  ${metric('Tagged revenues',compact(v.tagged_revenues),'Revenues')}
  ${metric('Tagged contract revenue',compact(v.tagged_contract_revenue),'RevenueFromContractWithCustomerExcludingAssessedTax')}
  ${metric('Cash surplus / tagged revenues',percent(row.fcf_to_tagged_revenues_ratio))}
  ${metric('Cash surplus / tagged contract revenue',percent(row.fcf_to_tagged_contract_revenue_ratio))}
  ${metric('CFO / reported NetIncomeLoss',Number(row.cfo_to_reported_net_income_ratio).toFixed(3)+'x')}
  </dl>${receiptTable(row,data)}</article>`;
}
export function cvxAnnualCashHtml(payload) {
  const checked=classifyCvxAnnualCash(payload);
  if (!checked.ok) return '<p class="cva-unknown" role="status">CVX annual tagged cash evidence: Unknown.</p>';
  const d=checked.data;
  return `<section class="cva-panel" aria-label="Chevron annual tagged cash generation"><h2>Chevron · annual tagged cash generation</h2><p class="cva-muted">USD billions. Original complete fiscal-year 10-K facts only; not quarterly, YTD, or TTM. Distinct taxonomy tags, not issuer face captions. Latest-vintage data, not PIT.</p><div class="cva-grid">${d.rows.map(r=>card(r,d)).join('')}</div><p class="cva-unknown"><strong>Comparison: Unknown</strong> · strict equal-duration requirement (365 vs 366 inclusive days). Conventional FCF, issuer face revenue captions, operating income, operating margin and profit bridge: Unknown.</p><p class="cva-muted">Neither oil/gas payments nor the two revenue tags are added together. CFO / reported net income uses the tagged NetIncomeLoss, not an asserted consolidated denominator. Descriptive arithmetic only; no forecast, recommendation or alpha claim.</p></section>`;
}
export function renderCvxAnnualCash(host,payload) {
  const checked=classifyCvxAnnualCash(payload);
  if(host) host.innerHTML=cvxAnnualCashHtml(payload);
  return checked;
}
