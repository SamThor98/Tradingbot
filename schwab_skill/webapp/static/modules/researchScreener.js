import { escapeHtml, htmlText } from "./format.js";

export const SCREENER_FIELDS = Object.freeze([
  { id:"stage2", label:"Last scan marked Stage 2", type:"boolean" },
  { id:"pead_shadow", label:"PEAD shadow name", type:"boolean" },
  { id:"filing_ready", label:"Filing floor ready", type:"boolean" },
  { id:"ret_5", label:"5-session return", type:"number", unit:"%", scale:1, abs:true },
  { id:"ret_20", label:"20-session return", type:"number", unit:"%", scale:1, abs:true },
  { id:"roe", label:"Return on equity", type:"number", unit:"%", scale:100 },
  { id:"netmargin", label:"Net margin", type:"number", unit:"%", scale:100 },
  { id:"currentratio", label:"Current ratio", type:"number", unit:"x", scale:1 },
  { id:"signal_score", label:"Stored scan score", type:"number", unit:"", scale:1 },
  { id:"scan_price", label:"Stored scan price (USD)", type:"number", unit:" USD", scale:1 },
]);
const FIELD_BY_ID = new Map(SCREENER_FIELDS.map((f)=>[f.id,f]));
const NUMERIC_OPS = Object.freeze([["gt","greater than"],["gte","at least"],["lt","less than"],["lte","at most"],["eq","equals"]]);
const BOOL_OPS = Object.freeze([["yes","is yes"],["no","is no"]]);
const DEFAULT_VALUE={ret_5:0,ret_20:10,roe:0,netmargin:0,currentratio:1,signal_score:0,scan_price:10};
const B=(field)=>({field,op:"yes",value:null});
const N=(field,op,value)=>({field,op,value});
const P=(id,title,conditions,sentence)=>({id,title,conditions,sentence});
const stage=[B("stage2")],pead=[B("pead_shadow")],filing=[B("filing_ready")];
const quiet=[N("ret_20","gt",0),N("ret_5","abs_lt",3)],leaders=[N("ret_20","gte",10)];
const quality=[N("roe","gt",0),N("netmargin","gt",0),N("currentratio","gte",1)];
const ready=[
  P("stage2_scan","Stage 2 on the last scan",stage,"Last scan marked Stage 2."),
  P("pead_shadow","PEAD shadow names",pead,"The persisted scan identified a PEAD shadow name."),
  P("filing_ready","Filing floor ready",filing,"A returned filing-intel row is marked ready."),
  P("quiet_strength","Quiet strength",quiet,"Positive 20-session return and a 5-session move inside 3%."),
  P("momentum_leaders","20-session leaders",leaders,"20-session return of at least 10%."),
  P("sharadar_quality","Sharadar quality",quality,"Positive ROE and net margin, with current ratio at least 1."),
  P("stage2_leaders","Stage 2 · leaders",[...stage,...leaders],"Stage 2 and at least 10% over 20 sessions."),
  P("stage2_quiet","Stage 2 · quiet",[...stage,...quiet],"Stage 2 with positive 20-session return and a 5-session move inside 3%."),
  P("pead_leaders","PEAD · leaders",[...pead,...leaders],"PEAD shadow name and at least 10% over 20 sessions."),
  P("filing_quality","Filing-ready quality",[...filing,...quality],"Filing ready, positive ROE and net margin, current ratio at least 1."),
  P("profitable_trend","Profitable trend",[N("roe","gt",0),N("netmargin","gt",0),N("ret_20","gt",0)],"Positive ROE, net margin and 20-session return."),
  P("two_window","Two-window positive",[N("ret_5","gt",0),N("ret_20","gt",0)],"Positive 5- and 20-session returns."),
];
export const SCREENER_PRESETS=Object.freeze(ready.map((p)=>Object.freeze({...p,conditions:Object.freeze(p.conditions.map((c)=>Object.freeze({...c})))})));
const LEGACY_IDS=SCREENER_PRESETS.slice(0,6).map((p)=>p.id);
const LEGACY_TITLE=new Map(SCREENER_PRESETS.slice(0,6).map((p)=>[p.id,p.title]));
const MAX_CONDITIONS=12;

function ticker(value){return typeof value==="string"&&/^[A-Z][A-Z0-9.-]{0,9}$/.test(value.trim().toUpperCase())?value.trim().toUpperCase():"";}
function number(value){
  if(typeof value==="number")return Number.isFinite(value)?value:null;
  if(typeof value!=="string"||!/^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:e[+-]?\d+)?$/i.test(value.trim()))return null;
  const n=Number(value);return Number.isFinite(n)?n:null;
}
function measured(field,value){return field.type==="boolean"?(typeof value==="boolean"?value:null):number(value);}
function plainRows(value){return Array.isArray(value)?value.filter((x)=>x&&typeof x==="object"&&!Array.isArray(x)):[];}
export function screenerMode(data){return Array.isArray(data?.rows)?"rows":"legacy";}
export function screenerField(id){return FIELD_BY_ID.get(id)||null;}
export function screenerDefaultValue(id){return DEFAULT_VALUE[id]??0;}
export function screenerOperators(id,mode="rows"){
  if(mode==="legacy")return LEGACY_IDS.includes(id)?[["listed","is a returned match"]]:[];
  const f=screenerField(id);if(!f)return [];
  return f.type==="boolean"?BOOL_OPS:f.abs?[...NUMERIC_OPS,["abs_lt","absolute move below"]]:NUMERIC_OPS;
}
export function normalizeScreenerCondition(raw,mode="rows"){
  if(!raw||typeof raw!=="object")return null;
  const {field,op}=raw;
  if(!screenerOperators(field,mode).some(([key])=>key===op))return null;
  if(mode==="legacy"||screenerField(field)?.type==="boolean")return {field,op,value:null};
  const value=number(raw.value);
  return value===null||(op==="abs_lt"&&value<0)?null:{field,op,value};
}
export function normalizeScreenerConditions(raw,mode="rows"){
  if(!Array.isArray(raw))return [];
  const out=[],seen=new Set();
  for(const item of raw){
    const c=normalizeScreenerCondition(item,mode);if(!c)continue;
    const key=JSON.stringify(c);if(!seen.has(key)){seen.add(key);out.push(c);}
    if(out.length===MAX_CONDITIONS)break;
  }
  return out;
}
export function screenerAddCondition(current,raw,mode="rows"){
  const conditions=normalizeScreenerConditions(current,mode),c=normalizeScreenerCondition(raw,mode);
  if(!c)return {conditions,error:"Choose a valid condition and enter a finite number where required."};
  if(conditions.length>=MAX_CONDITIONS)return {conditions,error:"Maximum of 12 conditions reached. Remove one first."};
  if(conditions.some((x)=>JSON.stringify(x)===JSON.stringify(c)))return {conditions,error:"That condition is already selected."};
  return {conditions:[...conditions,c],error:""};
}
export function screenerConditionDescription(raw,mode="rows"){
  const c=normalizeScreenerCondition(raw,mode);if(!c)return "Unavailable condition";
  if(mode==="legacy")return LEGACY_TITLE.get(c.field)+" is a returned match";
  const f=screenerField(c.field),op=screenerOperators(c.field,mode).find(([id])=>id===c.op)?.[1]||"";
  return f.label+" "+op+(f.type==="boolean"?"":" "+String(c.value)+(f.unit||""));
}
// Repeated conflicting values are unknown rather than cherry-picked.
export function screenerRows(data){
  const unique=new Map();let rejected=0,duplicates=0;
  for(const row of plainRows(data?.rows)){
    const symbol=ticker(row.ticker);if(!symbol){rejected++;continue;}
    const next={ticker:symbol,sector_etf:ticker(row.sector_etf)||null};
    for(const f of SCREENER_FIELDS)next[f.id]=measured(f,row[f.id]);
    const previous=unique.get(symbol);
    if(previous){duplicates++;for(const f of [...SCREENER_FIELDS,{id:"sector_etf"}])if(previous[f.id]!==next[f.id])previous[f.id]=null;}
    else unique.set(symbol,next);
  }
  return {rows:[...unique.values()].sort((a,b)=>a.ticker.localeCompare(b.ticker)),rejected,duplicates};
}
function compare(row,c){
  const f=screenerField(c.field),v=measured(f,row[c.field]);if(v===null)return null;
  if(f.type==="boolean")return c.op==="yes"?v===true:v===false;
  const t=c.value/f.scale;
  switch(c.op){case"gt":return v>t;case"gte":return v>=t;case"lt":return v<t;case"lte":return v<=t;case"eq":return v===t;case"abs_lt":return Math.abs(v)<t;default:return null;}
}
export function evaluateScreenerRows(data,rawConditions){
  const conditions=normalizeScreenerConditions(rawConditions,"rows"),{rows,rejected,duplicates}=screenerRows(data);
  if(!conditions.length)return {rows,matches:rows,conditions,observed:rows.length,eligible:null,unknown:null,matchCount:null,notMatching:null,rejected,duplicates};
  const matches=[];let unknown=0,eligible=0;
  for(const row of rows){
    const verdicts=conditions.map((c)=>compare(row,c));
    if(verdicts.some((v)=>v===null)){unknown++;continue;}
    eligible++;if(verdicts.every((v)=>v===true))matches.push(row);
  }
  return {rows,matches,conditions,observed:rows.length,eligible,unknown,matchCount:eligible?matches.length:null,notMatching:eligible-matches.length,rejected,duplicates};
}
function legacyRecords(data){
  return plainRows(data?.screens).map((screen)=>{
    const id=LEGACY_IDS.includes(screen.id)?screen.id:"";
    const names=screen.available===true&&Array.isArray(screen.tickers)?[...new Set(screen.tickers.map(ticker).filter(Boolean))]:[];
    const reported=number(screen.count);
    const available=screen.available===true&&Array.isArray(screen.tickers);
    return {screen,id,names,available,completeCount:available&&Number.isSafeInteger(reported)&&reported>=0&&reported===names.length};
  });
}
export function legacyScreenerFields(data){
  return legacyRecords(data).filter((x)=>x.id&&x.available).map((x)=>({id:x.id,label:LEGACY_TITLE.get(x.id),type:"legacy"}));
}
export function evaluateLegacyScreener(data,rawConditions){
  const records=legacyRecords(data),map=new Map(records.filter((x)=>x.id).map((x)=>[x.id,x]));
  const rows=[...new Set(records.filter((x)=>x.available).flatMap((x)=>x.names))].sort().map((ticker)=>({
    ticker,evidence:records.filter((x)=>x.available&&x.names.includes(ticker)),
  }));
  const conditions=normalizeScreenerConditions(rawConditions,"legacy");
  if(!conditions.length)return {rows,matches:rows,conditions,observed:rows.length,eligible:null,unknown:null,matchCount:null,notMatching:null};
  const selected=conditions.map((c)=>map.get(c.field)),usable=selected.every((x)=>x?.available);
  const matches=usable?rows.filter((r)=>selected.every((x)=>x.names.includes(r.ticker))):[];
  const measuredZero=usable&&selected.every((x)=>x.completeCount);
  return {rows,matches,conditions,observed:rows.length,eligible:matches.length,unknown:rows.length-matches.length,
    matchCount:matches.length||measuredZero?matches.length:null,notMatching:null};
}
const LB=(field)=>({field,op:"listed",value:null});
export function screenerPresets(data){
  if(screenerMode(data)==="rows")return SCREENER_PRESETS;
  const fields=legacyScreenerFields(data),have=new Set(fields.map((x)=>x.id));
  const combos=[
    ["stage2_leaders","Stage 2 · leaders",["stage2_scan","momentum_leaders"]],
    ["stage2_quiet","Stage 2 · quiet",["stage2_scan","quiet_strength"]],
    ["pead_leaders","PEAD · leaders",["pead_shadow","momentum_leaders"]],
    ["filing_quality","Filing-ready quality",["filing_ready","sharadar_quality"]],
    ["stage2_quality","Stage 2 · quality",["stage2_scan","sharadar_quality"]],
    ["filing_leaders","Filing-ready leaders",["filing_ready","momentum_leaders"]],
  ];
  return [...fields.map((x)=>P(x.id,x.label,[LB(x.id)],"Confirmed returned list membership.")),
    ...combos.filter(([, ,ids])=>ids.every((id)=>have.has(id))).map(([id,title,ids])=>P(id,title,ids.map(LB),"Returned by every selected list."))];
}
export function evaluateScreener(data,c){return screenerMode(data)==="rows"?evaluateScreenerRows(data,c):evaluateLegacyScreener(data,c);}
function count(v){return v===null||v===undefined?"—":String(v);}
function formatMetric(f,v){
  if(v===null)return "—";
  if(f.type==="boolean")return v?"Yes":"No";
  const n=v*f.scale;
  return (f.id.startsWith("ret_")&&n>0?"+":"")+n.toFixed(2)+(f.unit||"");
}
function presetHtml(p,r,active){
  return `<button type="button" class="research-screener-preset research-desk-screen" data-screener-preset="${escapeHtml(p.id)}" aria-pressed="${active===p.id}" data-available="${r.matchCount!==null}">
    <strong>${htmlText(p.title)}</strong><span class="research-screener-preset-copy">${htmlText(p.sentence)}</span>
    <strong class="mono-nums">${escapeHtml(count(r.matchCount))}</strong><span class="muted research-desk-source-note">${r.matchCount===null?"No measured eligibility":"Observed matches"} · ${count(r.eligible)} eligible · ${count(r.unknown)} incomplete / unlisted</span></button>`;
}
function legacyCards(payload,ui,active){
  return legacyRecords(payload).map((r)=>{
    const s=r.screen,matching=r.available&&r.completeCount?r.names.length:null,selectable=r.id&&r.available;
    const head=selectable?`<button type="button" class="research-screener-preset research-desk-screen" data-screener-preset="${escapeHtml(r.id)}" aria-pressed="${active===r.id}" data-available="${r.available}">`:`<article class="research-screener-preset research-desk-screen" data-available="${r.available}">`;
    return head+`<strong>${htmlText(s.title||"Stored preset")}</strong><span>${htmlText(s.sentence||"")}</span>
      <strong class="mono-nums">${escapeHtml(count(matching))}</strong><span class="muted">${htmlText(r.available?(r.completeCount?"Returned names":"Returned list count incomplete"):(s.reason||"Unavailable"))}</span><span class="muted research-desk-source-note">${htmlText(s.source||"Source unknown")}</span>${selectable?"</button>":"</article>"}`+
      (r.available&&!selectable&&r.names.length?`<div class="research-desk-pills">${r.names.map(ui.tickerLink).join(" ")}</div>`:"");
  }).join("");
}
function builderHtml(payload,state,r,mode){
  const fields=mode==="rows"?SCREENER_FIELDS:legacyScreenerFields(payload),first=fields[0];
  const pills=r.conditions.map((c,i)=>`<span class="research-screener-condition-pill">${i>0?'<span class="muted">AND</span> ':""}${htmlText(screenerConditionDescription(c,mode))}<button type="button" data-screener-remove="${i}" aria-label="${escapeHtml("Remove "+screenerConditionDescription(c,mode))}">×</button></span>`).join("");
  const ops=first?screenerOperators(first.id,mode):[];
  return `<section class="research-screener-builder" aria-label="Research condition builder"><div class="research-screener-sentence"><strong>Show companies that</strong><div class="research-screener-condition-list">${pills||'<span class="muted">add a condition or choose a ready screen below</span>'}</div></div>
    ${first?`<details class="research-screener-add-menu"${r.conditions.length?" open":""}><summary>+ Add a condition</summary><form class="research-screener-condition research-desk-filterbar" data-screener-add><label>Condition <select data-screener-field>${fields.map((f)=>`<option value="${escapeHtml(f.id)}">${htmlText(f.label)}</option>`).join("")}</select></label>
      <label>Comparison <select data-screener-op>${ops.map(([id,name])=>`<option value="${escapeHtml(id)}">${htmlText(name)}</option>`).join("")}</select></label>
      <label data-screener-value-wrap${first.type!=="number"?" hidden":""}>Value <span data-screener-unit>${htmlText(first.unit||"")}</span> <input type="number" inputmode="decimal" step="any" data-screener-value value="${escapeHtml(String(screenerDefaultValue(first.id)))}"${first.type==="number"?" required":" disabled"}></label>
      <button type="submit" class="btn small secondary">+ Add condition</button><button type="button" class="btn small secondary" data-screener-reset${r.conditions.length?"":" disabled"}>Reset</button></form></details>`:`<p class="muted">This payload contains no available condition rows. No matching universe can be inferred.</p>`}
    <p class="research-screener-status research-desk-source-note" role="status" aria-live="polite">${htmlText(state.error||(mode==="rows"?"All selected conditions use AND. Incomplete observations cannot match.":"Legacy response: positive-list intersection only; absence means unknown, not failure."))}</p></section>`;
}
function coverageHtml(r,mode){
  const tiles=[["Observed names",r.observed,"unique valid returned tickers"],["Eligible",r.eligible,mode==="rows"?"all selected comparisons measured":"confirmed positive evidence only"],["Matches",r.matchCount,"passes every selected condition"],["Unknown",r.unknown,mode==="rows"?"one or more selected fields unmeasured":"not confirmed by every returned list"]];
  return `<div class="research-desk-kpis term-kpi-strip">${tiles.map(([title,value,copy])=>`<div class="research-desk-kpi term-kpi"><span class="kpi-lbl">${title}</span><strong class="mono-nums kpi-val">${escapeHtml(count(value))}</strong><small class="muted kpi-sub">${htmlText(copy)}</small></div>`).join("")}</div>`;
}
function resultsHtml(r,mode,ui){
  const selected=r.conditions.length>0,rows=r.matches,header=selected?"Confirmed matches":"Observed cached names";
  const table=mode==="rows"?ui.deskTable("Screener measured results",["Ticker","Sector ETF","Stage 2","PEAD shadow","Filing ready","5-session","20-session","ROE","Net margin","Current ratio","Scan score","Scan price"],
    rows.map((x)=>`<tr><td>${ui.tickerLink(x.ticker)}</td><td>${htmlText(x.sector_etf||"—")}</td>${SCREENER_FIELDS.map((f)=>`<td class="mono-nums" data-measured="${x[f.id]!==null}">${escapeHtml(formatMetric(f,x[f.id]))}</td>`).join("")}</tr>`).join(""),[2,3,4,5,6,7,8,9,10,11])
    :ui.deskTable("Returned preset membership",["Ticker","Returned in"],rows.map((x)=>`<tr><td>${ui.tickerLink(x.ticker)}</td><td>${x.evidence.map((y)=>htmlText(y.screen.title||LEGACY_TITLE.get(y.id)||"Stored list")).join(" · ")}</td></tr>`).join(""));
  return `<section class="research-screener-results research-desk-panel term-card"><h3>${header}</h3>${coverageHtml(r,mode)}
    ${mode==="legacy"?'<p class="muted research-desk-source-note">Eligible source denominator unavailable. These are returned positive lists only — not proof that other names fail.</p>':'<p class="muted research-desk-source-note">Eligible means every selected predicate is measured. Zero is shown only with measured eligibility; unknown is excluded.</p>'}
    ${!selected?'<p class="muted">No conditions selected. The returned cached names are displayed, not a count of qualifying stocks.</p>':""}
    ${rows.length?table:`<p class="muted">${selected?(r.matchCount===null?"No fully measured qualifying comparison is available.":"No names match the selected measured conditions."):"No valid cached names returned."}</p>`}</section>`;
}
export function renderScreener(data,rawState={},ui){
  const payload=data&&typeof data==="object"?data:{},state=rawState&&typeof rawState==="object"?rawState:{},mode=screenerMode(payload),r=evaluateScreener(payload,state.conditions);
  const active=typeof state.activePreset==="string"?state.activePreset:"";
  const grid=mode==="rows"?SCREENER_PRESETS.map((p)=>presetHtml(p,evaluateScreener(payload,p.conditions),active)).join("")
    :legacyCards(payload,ui,active)+screenerPresets(payload).filter((p)=>p.conditions.length>1).map((p)=>presetHtml(p,evaluateScreener(payload,p.conditions),active)).join("");
  const declared=number(payload.universe_count),discrepancy=mode==="rows"&&((declared!==null&&declared!==r.observed)||r.rejected||r.duplicates);
  return `<section class="research-screener term-card"><header class="research-screener-header research-desk-editorial"><div><p class="research-desk-kicker">Ideas / Screener</p><h2 class="research-desk-headline">Screener</h2><p class="muted">Explore the stored scan, filing floor and cached daily bars / Sharadar data. Counts describe observed coverage, not the full market or an execution list.</p></div><div class="research-screener-current">${ui.leadMeta(payload,"Snapshot source clock")}</div></header>
    ${mode==="legacy"?'<p class="muted research-desk-source-note">Legacy payload: returned list intersections only, not an implemented arbitrary condition builder over numeric measures. Numeric thresholds require stored per-name observations.</p>':'<p class="muted research-desk-source-note">Return windows use available cached close observations, not a live price or verified total return. Financial ratios use stored Sharadar fields. Source clocks may differ.</p>'}
    ${discrepancy?'<p class="muted research-desk-source-note">Returned universe metadata or row identity needs reconciliation; only unique valid rows are shown, and conflicting duplicates remain unknown.</p>':""}
    ${builderHtml(payload,state,r,mode)}
    <section><h3>Start with a ready screen</h3><div class="research-screener-grid">${grid||'<p class="muted">No measured presets returned.</p>'}</div></section>
    ${resultsHtml(r,mode,ui)}
    ${ui.evidenceFooter(payload)}</section>`;
}
