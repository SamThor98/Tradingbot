export const STAGE_SHA="c86d44effaf94f8808c5b2839f6af2f9acbb0335eb4f285c0ea36168d8cc7794";
export const STAGE_BYTES=922377;
export const CUTOFF="2026-12-29";
export const PARENT_ENVELOPE_SHA="3957a05ab8e2d4afcd87e6fd134ddbd8b1711704b846e8de8b44dfdeb80590a2";
export const PARENT_ENVELOPE_BYTES=1261739;
const PARENT_SNAPSHOT_SHA="bd070c052af052b51b5543fd99bf8e6d8fbab8f6bede18329c3a6c3f0f765e4f";
const PARENT_METADATA_SHA="22a57c8285ff70d2ca8253e8c9493106f474ed3bfaa44be4723a787bbe2a6e20";
const verifiedStages=new WeakSet();
const verifiedParents=new WeakSet();
const rootBindings=new WeakMap();
const digestFn=globalThis.crypto?.subtle?.digest.bind(globalThis.crypto.subtle);
const hex=bytes=>Array.from(new Uint8Array(bytes),n=>n.toString(16).padStart(2,"0")).join("");
function deepFreeze(value){
  if(value!==null&&typeof value==="object"){
    for(const child of Object.values(value))deepFreeze(child);
    Object.freeze(value);
  }
  return value;
}
function canonical(value){
  if(value===null||typeof value==="boolean"||typeof value==="string")return JSON.stringify(value);
  if(typeof value==="number"){if(!Number.isFinite(value))throw new Error("nonfinite");return JSON.stringify(value);}
  if(Array.isArray(value))return "["+value.map(canonical).join(",")+"]";
  if(value!==null&&typeof value==="object"&&[Object.prototype,null].includes(Object.getPrototypeOf(value))){
    const ds=Object.getOwnPropertyDescriptors(value);
    if(Object.values(ds).some(d=>!Object.hasOwn(d,"value")||!d.enumerable)||Object.getOwnPropertySymbols(value).length)throw new Error("non-json");
    return "{"+Object.keys(ds).sort().map(k=>JSON.stringify(k)+":"+canonical(ds[k].value)).join(",")+"}";
  }
  throw new Error("non-json");
}
function validScope(p){
  if(!Array.isArray(p.rows)||p.rows.length!==1469||!Array.isArray(p.rejected)||p.rejected.length!==28)return false;
  const seen=new Set();
  for(const row of [...p.rows,...p.rejected]){
    if(!validTicker(row.ticker)||seen.has(row.ticker))return false;
    seen.add(row.ticker);
  }
  return seen.size===1497;
}
export async function decodeWeeklyStageParent(input){
  if(!digestFn)return null;
  try{
    // Canonicalize into our own immutable bytes BEFORE the await. No caller-supplied digest function.
    const text=canonical(input);
    const bytes=new TextEncoder().encode(text);
    if(bytes.length!==PARENT_ENVELOPE_BYTES||hex(await digestFn("SHA-256",bytes))!==PARENT_ENVELOPE_SHA)return null;
    const p=JSON.parse(text);
    if(p.audience!=="operator"||p.authorized!==true||p.as_of!==CUTOFF||
      p.snapshot_sha256!==PARENT_SNAPSHOT_SHA||p.metadata_sha256!==PARENT_METADATA_SHA||
      p.promotion!==false||p.historical_qualification!==false||p.places_order!==false||
      p.price_basis!=="split_adjusted_close"||!validScope(p))return null;
    for(const row of p.rows){
      if(row.close_date!==CUTOFF||typeof row.provenance?.sha256!=="string"||!(/^[0-9a-f]{64}$/).test(row.provenance.sha256))return null;
    }
    deepFreeze(p);verifiedParents.add(p);return p;
  }catch{return null;}
}
const LABEL={
  stage2_compatible:"Above rising 30-week MA (Stage 2-compatible)",
  stage4_compatible:"Below falling 30-week MA (Stage 4-compatible)",
  mixed_or_flat_indeterminate:"Mixed / flat — stage indeterminate",
  unknown:"Unknown"
};
const esc=x=>String(x??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const pct=x=>Number.isFinite(x)?(x>=0?"+":"")+x.toFixed(2)+"%":"Unknown";
const num=x=>Number.isFinite(x)?x.toFixed(2):"Unknown";
const validTicker=t=>typeof t==="string"&&/^[A-Z][A-Z0-9.\-]{0,9}$/.test(t);
export async function decodeWeeklyStage(bytes){
  if (!(bytes instanceof Uint8Array)||bytes.length!==STAGE_BYTES||!digestFn)return null;
  try{
    // Own the exact byte copy; later mutation of the caller buffer cannot affect parsing.
    const own=new Uint8Array(bytes);
    if(hex(await digestFn("SHA-256",own))!==STAGE_SHA)return null;
    const p=JSON.parse(new TextDecoder("utf-8",{fatal:true}).decode(own));
    if(p.schema!=="cio_weekly_stage_context_v1"||p.as_of!==CUTOFF||p.latest_completed_week_close!=="2026-12-24"||p.incomplete_current_week_excluded!==true||p.promotion!==false||p.signal!==false||p.places_order!==false||p.pit!==false||p.rows.length!==1469)return null;
    const keys=new Set(),count=Object.fromEntries(Object.keys(LABEL).map(k=>[k,0]));
    for(const r of p.rows){
      if(!validTicker(r.ticker)||keys.has(r.ticker)||!Object.hasOwn(LABEL,r.context)||r.week_closes.length!==34)return null;
      keys.add(r.ticker);count[r.context]++;
      const complete=r.week_closes.every(v=>Number.isFinite(v)&&v>0);
      if(complete!==(r.status==="measured")||complete===(r.context==="unknown"))return null;
      if(!complete&&[r.ma30,r.ma30_four_weeks_prior,r.slope4_pct,r.distance_ma30_pct].some(v=>v!==null))return null;
    }
    if(Object.keys(count).some(k=>count[k]!==p.counts.context[k]))return null;
    deepFreeze(p);verifiedStages.add(p);return p;
  }catch{return null;}
}
export function mergeWeeklyStage(base,p){
  if(!verifiedStages.has(p)||!verifiedParents.has(base)||!validScope(base))return null;
  const byTicker=new Map(p.rows.map(r=>[r.ticker,r]));
  if(byTicker.size!==1469||base.rows.some(r=>!byTicker.has(r.ticker)||r.provenance?.sha256!==byTicker.get(r.ticker).source_sha256))return null;
  return deepFreeze({...base,weekly_stage_as_of:p.latest_completed_week_close,weekly_stage_counts:p.counts,rows:base.rows.map(r=>({...r,weekly_stage_context:byTicker.get(r.ticker).context,weekly_ma30:byTicker.get(r.ticker).ma30,weekly_ma30_slope4_pct:byTicker.get(r.ticker).slope4_pct,weekly_close_vs_ma30_pct:byTicker.get(r.ticker).distance_ma30_pct}))});
}
// One gate per host root. A stale, cancelled, or rejected request can never paint.
export function createWeeklyStageRequestGate(){
  let generation=0;
  return Object.freeze({
    invalidate(){generation++;},
    async request(readParent,readStage,commit){
      const ticket=++generation;
      const current=()=>ticket===generation;
      try{
        const [base,bytes]=await Promise.all([readParent(),readStage()]);
        if(!current())return false;
        const [parent,stage]=await Promise.all([decodeWeeklyStageParent(base),decodeWeeklyStage(bytes)]);
        if(!current())return false;
        const merged=mergeWeeklyStage(parent,stage);
        if(!current())return false;
        commit(merged===null?null:Object.freeze({parent,stage,merged}));
        return merged!==null;
      }catch{
        if(!current())return false;
        commit(null);return false;
      }
    }
  });
}
export function weeklyStageHtml(p,filter="all",search="",page=1){
  if(!verifiedStages.has(p))return '<section class="weekly-stage"><h2>Weekly trend context</h2><p role="status">Unknown: reviewed weekly snapshot unavailable.</p></section>';
  const selected=filter==="all"||Object.hasOwn(LABEL,filter)?filter:"all";
  const q=String(search).trim().toUpperCase().slice(0,10);
  const rows=p.rows.filter(r=>(selected==="all"||r.context===selected)&&r.ticker.includes(q));
  const pages=Math.max(1,Math.ceil(rows.length/30));
  const current=Math.max(1,Math.min(pages,Number.isSafeInteger(page)?page:1));
  const start=(current-1)*30;
  return `<section class="weekly-stage" aria-label="Weekly trend context"><h2>Weekly trend context</h2>
  <p>Completed week: <strong>${esc(p.latest_completed_week_close)}</strong> · ${p.counts.measured} measured / ${p.counts.accepted} accepted · ${p.counts.unknown} unknown · 28 excluded by the reviewed source screen.</p>
  <p>30-week moving average and 4-week slope. Current partial week excluded. Split-adjusted closing prices. Stage-compatible context only; not a complete Weinstein stage classification, trade signal, PIT history or alpha evidence.</p>
  <label>Context <select data-weekly-filter><option value="all"${selected==="all"?" selected":""}>All (1469)</option>${Object.entries(LABEL).map(([k,v])=>`<option value="${k}"${selected===k?" selected":""}>${esc(v)} (${p.counts.context[k]})</option>`).join("")}</select></label>
  <label>Ticker <input type="search" maxlength="10" data-weekly-search value="${esc(q)}"></label>
  <div role="region" aria-label="Weekly trend results" tabindex="0"><table><caption>Weekly close metrics · USD and percent</caption><thead><tr><th>Ticker</th><th>Context</th><th>Close</th><th>30-week MA</th><th>4-week MA slope</th><th>Close vs MA</th><th>Weeks</th></tr></thead><tbody>
  ${rows.slice(start,start+30).map(r=>`<tr><th scope="row">${esc(r.ticker)}</th><td>${esc(LABEL[r.context])}</td><td>${num(r.weekly_close)}</td><td>${num(r.ma30)}</td><td>${pct(r.slope4_pct)}</td><td>${pct(r.distance_ma30_pct)}</td><td>${r.present_weeks}/34</td></tr>`).join("")||'<tr><td colspan="7">No matches.</td></tr>'}</tbody></table></div><p role="status">Showing ${rows.length?start+1:0}–${Math.min(start+30,rows.length)} of ${rows.length}; page ${current} of ${pages}.</p>
  <button data-weekly-page="${current-1}"${current<=1?" disabled":""}>Previous</button><button data-weekly-page="${current+1}"${current>=pages?" disabled":""}>Next</button></section>`;
}
export function bindWeeklyStage(root,p){
  rootBindings.get(root)?.();
  let filter="all",search="",page=1;
  const draw=()=>{root.innerHTML=weeklyStageHtml(p,filter,search,page)};
  const onChange=e=>{if(e.target.matches("[data-weekly-filter]")){filter=e.target.value;page=1;draw();root.querySelector("[data-weekly-filter]")?.focus()}else if(e.target.matches("[data-weekly-search]")){search=e.target.value;page=1;draw();root.querySelector("[data-weekly-search]")?.focus()}};
  const onClick=e=>{const b=e.target.closest("[data-weekly-page]");if(!b||b.disabled)return;page=Number(b.dataset.weeklyPage);draw();(root.querySelector(`[data-weekly-page="${page+1}"]:not(:disabled)`)||root.querySelector("[data-weekly-page]:not(:disabled)"))?.focus()};
  root.addEventListener("change",onChange);root.addEventListener("click",onClick);draw();
  const cleanup=()=>{root.removeEventListener("change",onChange);root.removeEventListener("click",onClick);if(rootBindings.get(root)===cleanup)rootBindings.delete(root)};
  rootBindings.set(root,cleanup);return cleanup;
}
