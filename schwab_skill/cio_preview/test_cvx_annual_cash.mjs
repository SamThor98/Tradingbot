import assert from 'node:assert/strict';
import fs from 'node:fs';
import { CVX_ANNUAL_CASH_CANONICAL as data } from './cvxAnnualCashCanonical.js';
import { classifyCvxAnnualCash, cvxAnnualCashHtml } from './researchCvxAnnualCash.js';
const raw=JSON.parse(fs.readFileSync(new URL('./out/cvx_annual_cash.json',import.meta.url),'utf8'));
assert.deepEqual(data,raw); assert(Object.isFrozen(data.rows[0].values_usd));assert(Object.isFrozen(data.receipts[0]));
assert.equal(classifyCvxAnnualCash(raw).ok,true);
for (const mutate of [x=>x.rows[0].values_usd.cfo=999,x=>x.rows[0].issuer_face_revenue_caption='Fake',x=>x.rows[0].fcf_to_tagged_revenues_ratio='999',x=>x.receipts[0].accepted_at='2099',x=>x.promotion=true,x=>x.rows[0].operating_income=123,x=>x.rows[0].conventional_fcf=123,x=>x.comparison.status='measured']) {
  const copy=structuredClone(raw);mutate(copy);assert.equal(classifyCvxAnnualCash(copy,copy).ok,false);assert(!cvxAnnualCashHtml(copy).includes('16.592'));
}
const html=cvxAnnualCashHtml(raw);
for(const label of ['FY 2025','365 inclusive days','FY 2024','366 inclusive days','16.592','15.044','8.777%','8.996%','PaymentsToAcquireProductiveAssets','PaymentsToAcquireOilAndGasPropertyAndEquipment','Unknown','not quarterly, YTD, or TTM','tabindex="0"','Original SEC receipts · 6']) assert(html.includes(label),label);
assert.equal((html.match(/<article class="cva-card"/g)||[]).length,2);
const css=fs.readFileSync(new URL('./researchCvxAnnualCash.css',import.meta.url),'utf8');
for (const w of [390,1440]) for (const theme of ['light','dark']) {
 const dark=theme==='dark';const page=`<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><style>body{font:16px Arial,sans-serif;margin:0;color:${dark?'#f4f4f4':'#202620'};background:${dark?'#202620':'#faf8f1'};padding:8px}*{box-sizing:border-box}${css}</style><main>${html}</main><script>document.documentElement.dataset.layout=String(document.documentElement.scrollWidth<=innerWidth);document.documentElement.dataset.cards=String(document.querySelectorAll('.cva-card').length);</script></html>`;
 fs.writeFileSync(new URL(`./out/fixture_${w}_${theme}.html`,import.meta.url),page,{flag:'wx'});
}
console.log('PASS exact canonical + 8 tamper cases + responsive fixture generation');
