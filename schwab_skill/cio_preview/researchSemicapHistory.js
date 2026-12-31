import { escapeHtml as esc } from "./format.js";
import { canonicalCatAvgoNetIncomeDigest as digest } from "./researchCatAvgoNetIncomeHistory.js";

export const SEMICAP_TICKERS = Object.freeze(["AMAT","LRCX","KLAC","ACMR","AEHR"]);
export const SEMICAP_PROFILE = "semicap_candidate_quarantine";
export const SEMICAP_CUTOFF = "2026-12-29";
const PINS = Object.freeze({"AMAT":{"cik":"0000006951","status":"ok","receipts":69,"digest":"d1327f1a1528a9ba7bb45c577eeeef7ce9ce6894268680205a3572d335479182"},"LRCX":{"cik":"0000707549","status":"ok","receipts":74,"digest":"67bc239f1b8b4ebf93ee9631c09553b0f9bf3cf90f91d36eb812402ebad0478b"},"KLAC":{"cik":"0000319201","status":"partial","receipts":58,"digest":"97f6f22d0e3ff4e4bf2f52dec9a798577b9cd43bbf42279d695d2e395b4d49e4"},"ACMR":{"cik":"0001680062","status":"ok","receipts":84,"digest":"dc0dfa652ae85f4f1f65b71ff91f0be5fc75c02db5974a4629e02c5709d45bb7"},"AEHR":{"cik":"0001040470","status":"partial","receipts":64,"digest":"39dd94fcc5ece0fc53c00bb294266cc73ef42bef75298cbc413bd5c4ab9f3ec0"}});
const METRICS = Object.freeze([
 ["revenue","Revenue"],
 ["operating_income","Operating income"],
 ["net_income","NetIncomeLoss · tagged basis"],
 ["operating_margin","Operating margin"],
 ["operating_cash_flow","Operating cash flow"],
 ["capex","Capex · tagged basis"],
 ["eps_diluted","Diluted EPS"],
]);
const number=new Intl.NumberFormat("en-US",{maximumFractionDigits:3});
const integer=new Intl.NumberFormat("en-US",{maximumFractionDigits:0});
export function isSemicapHistoryTicker(ticker) { return typeof ticker==="string" && SEMICAP_TICKERS.includes(ticker); }
export function semicapHistoryPath(ticker,asOf) {
 return isSemicapHistoryTicker(ticker) && asOf===SEMICAP_CUTOFF ? "/api/research-desk/candidate-company-operating-history?ticker="+ticker+"&as_of="+SEMICAP_CUTOFF : "";
}
export function classifySemicapHistoryPayload(payload, expected={}) {
 const data=payload;
 const ticker=expected.ticker;
 if (!isSemicapHistoryTicker(ticker)||expected.asOf!==SEMICAP_CUTOFF||!data||typeof data!=="object"||Array.isArray(data)) return {ok:false,reason:"semicap_scope_required"};
 const pin=PINS[ticker];
 if (data.ticker!==ticker||data.as_of!==SEMICAP_CUTOFF||data.audience!=="operator"||data.source_profile!==SEMICAP_PROFILE||data.identity?.cik!==pin.cik||data.status!==pin.status||data.read_only!==true||data.alpha!==null||["pit_certified","pit_eligible","backtest_eligible","promotion","production_integration"].some(k=>data[k]!==false)||data.quarters?.length!==12||data.receipts?.length!==pin.receipts) return {ok:false,reason:"semicap_scope_or_flags_mismatch"};
 // Independently pin exact full semantic payload, including source clocks/legs, values, coverage, caveats,
 // not merely a hash field selected by the response. Every number and receipt is covered.
 try { if (digest(data)!==pin.digest) return {ok:false,reason:"semicap_snapshot_digest_mismatch"}; } catch { return {ok:false,reason:"semicap_snapshot_digest_mismatch"}; }
 return {ok:true,reason:"",data,lane:"semicap"};
}
function value(field,key) {
 if (field?.status!=="measured") return "Unknown";
 if (key==="operating_margin") return number.format(Number(field.raw)*100)+"%";
 if (field.raw_unit!=="USD") return "Unknown";
 return number.format(Number(field.usd_millions))+"m";
}
function evidenceCell(field,key) {
 if(field?.status!=="measured") return '<span class="muted" title="'+esc(field?.reason||"missing evidence")+'">Unknown</span>';
 const raw=key==="operating_margin"?String(field.raw):"$"+integer.format(Number(field.raw));
 return '<span title="'+esc(raw+(field?.provenance?.tag?" · "+field.provenance.tag:""))+'">'+esc(value(field,key))+(field.derived&&key!=="operating_margin"?' <small aria-label="derived">*</small>':"")+'</span>';
}
function receipt(leg) {
 const link=typeof leg.url==="string"&&/^https:\/\/www\.sec\.gov\/Archives\/edgar\/data\/\d+\/\d{18}\/\d{10}-\d{2}-\d{6}-index\.htm$/.test(leg.url)?'<a href="'+esc(leg.url)+'" target="_blank" rel="noopener noreferrer">'+esc(leg.accn)+'</a>':esc(leg.accn);
 return '<tr><td>'+link+'</td><td>'+esc(leg.tag)+'</td><td>'+esc(leg.start)+'–'+esc(leg.end)+'</td><td>'+esc(leg.filed)+'</td><td>'+esc(leg.accepted_at)+'</td><td class="mono-nums">'+esc(integer.format(Number(leg.raw)))+'</td></tr>';
}
function signedChart(data) {
 const rows=[...data.quarters].reverse();
 const observed=rows.flatMap(q=>["net_income","operating_income"].map(k=>q[k]).filter(f=>f.status==="measured").map(f=>Number(f.usd_millions)));
 const scale=Math.max(1,...observed.map(Math.abs)), base=82;
 const bars=rows.map((q,i)=>{
   const label=q.fiscal_year&&q.fiscal_period?String(q.fiscal_year).slice(-2)+q.fiscal_period:"?";
   return ["operating_income","net_income"].map((k,j)=>{
     const f=q[k],x=18+i*48+j*17;
     if(f.status!=="measured") return '<text x="'+x+'" y="84" class="rcch-axis-label">?</text>';
     const v=Number(f.usd_millions),h=Math.abs(v)/scale*62,y=v<0?base:base-h;
     return '<rect x="'+x+'" y="'+y.toFixed(2)+'" width="12" height="'+h.toFixed(2)+'" class="'+(j?"rcch-bar-income":"rcch-bar-revenue")+'"><title>'+esc(q.end+" "+k+" "+value(f,k))+'</title></rect>';
   }).join("")+'<text x="'+(i*48+14)+'" y="160" class="rcch-axis-label">'+esc(label)+'</text>';
 }).join("");
 return '<div class="rcch-chart-wrap" tabindex="0" role="region" aria-label="Signed historical operating income and tagged net income chart"><svg class="rcch-chart" style="min-width:620px" viewBox="0 0 620 170" role="img" aria-label="Signed monetary values in USD millions. Negative values below zero. Unknown values marked question mark."><line x1="0" y1="82" x2="620" y2="82" class="rcch-baseline"/><text x="2" y="15" class="rcch-axis-label">'+esc(number.format(scale))+'m</text><text x="2" y="80" class="rcch-axis-label">0</text><text x="2" y="149" class="rcch-axis-label">−'+esc(number.format(scale))+'m</text>'+bars+'</svg></div><div class="rcch-chart-legend"><span><i class="rcch-swatch rcch-bar-revenue"></i> Operating income</span><span><i class="rcch-swatch rcch-bar-income"></i> NetIncomeLoss (tagged, not consolidated)</span><span>? Unknown</span></div>';
}
export function researchSemicapHistoryHtml(payload,expected) {
 const cls=classifySemicapHistoryPayload(payload,expected);
 if(!cls.ok) return '<section class="research-candidate-company-history" data-semicap-unavailable="true" role="status"><h3>Semiconductor history unavailable</h3><p>'+esc(cls.reason)+'</p></section>';
 const h=cls.data,t=h.ticker,latest=h.quarters[0];
 const notes=[...h.caveats,
 "ACMR NetIncomeLoss is attributable to parent, not consolidated ProfitLoss; the tagged latest $1.544m is not consolidated income.",
 "LRCX capex may use PaymentsToAcquireProductiveAssets, not identical PP&E taxonomy.",
 "KLAC operating income and margin remain Unknown. EPS is Unknown for every issuer; no split-basis inference."];
 const cards=METRICS.map(([k,label])=>'<div class="rcch-kpi" data-semicap-metric="'+k+'"><small>'+esc(label)+'</small><strong>'+evidenceCell(latest[k],k)+'</strong><small>'+esc(h.coverage[k])+'/12 measured</small></div>').join("");
 const rows=h.quarters.map(q=>'<tr><th scope="row">'+esc(q.end)+' · FY '+esc(q.fiscal_year??"Unknown")+' '+esc(q.fiscal_period??"Unknown")+'</th>'+METRICS.map(([k])=>'<td class="mono-nums" data-semicap-field="'+k+'" data-status="'+esc(q[k].status)+'">'+evidenceCell(q[k],k)+'</td>').join("")+'</tr>').join("");
 return '<section class="research-candidate-company-history" data-semicap-ticker="'+esc(t)+'" data-semicap-profile="'+SEMICAP_PROFILE+'" data-semicap-status="'+esc(h.status)+'">'+
 '<p class="rcch-kicker">SEC semiconductor operating history · candidate snapshot</p><h2>'+esc(t)+' · '+esc(h.identity.sec_name)+'</h2><p class="rcch-lead">Fixed cutoff '+SEMICAP_CUTOFF+' · '+esc(h.status)+' coverage · '+esc(h.receipts.length)+' original fact receipts. Descriptive, not PIT, not backtest, not alpha.</p>'+
 '<p class="rcch-latest-period">Latest original reporting period '+esc(latest.end)+' · accepted '+esc(latest.report_receipt.accepted_at)+'</p><div class="rcch-kpis">'+cards+'</div>'+
 signedChart(h)+'<h3>Quarterly operating history</h3><p>USD millions (margin %). * Derived from original filings. Unknown is not zero. Hover or focus receipts for source details.</p>'+
 '<div class="rcch-table-wrap" tabindex="0" role="region" aria-label="Semiconductor quarterly operating history"><table class="rcch-table"><thead><tr><th scope="col">Report end / fiscal period</th>'+METRICS.map(([,label])=>'<th scope="col" class="rcch-num">'+esc(label)+'</th>').join("")+'</tr></thead><tbody>'+rows+'</tbody></table></div>'+
 '<details class="rcch-docs"><summary>Source evidence · '+esc(h.receipts.length)+' original receipts</summary><div class="rcch-receipt-scroll" tabindex="0" role="region" aria-label="Original SEC fact receipts"><table class="rcch-table"><thead><tr><th>Accession</th><th>US-GAAP tag</th><th>Original interval</th><th>Filed</th><th>Accepted UTC</th><th>Raw USD</th></tr></thead><tbody>'+h.receipts.map(receipt).join("")+'</tbody></table></div></details>'+
 '<h3>Evidence limits</h3><ul>'+notes.filter(x=>!x.startsWith("ACMR ")||t==="ACMR").filter(x=>!x.startsWith("LRCX ")||t==="LRCX").filter(x=>!x.startsWith("KLAC ")||t==="KLAC").map(x=>'<li>'+esc(x)+'</li>').join("")+'</ul></section>';
}

