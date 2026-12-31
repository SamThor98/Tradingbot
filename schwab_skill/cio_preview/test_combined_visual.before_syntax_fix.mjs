import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import {createServer} from "node:http";
import {existsSync,mkdirSync,readFileSync,writeFileSync} from "node:fs";
import {resolve,join,extname} from "node:path";
import {fileURLToPath} from "node:url";
const R=fileURLToPath(new URL(".",import.meta.url)),S="D:/TradingBot/schwab_skill/webapp/static",F=join(R,"out","combined_asgi");
const names=["AMAT","LRCX","KLAC","ACMR","AEHR"], expected={AMAT:"ok",LRCX:"ok",KLAC:"partial",ACMR:"ok",AEHR:"partial"};
const apiRequests=[]; const misses=[]; let delayAMAT=0;
const json=p=>JSON.parse(readFileSync(p,"utf8"));
const contentType={".css":"text/css",".js":"text/javascript",".html":"text/html"};
const localModule=new Set(["researchTickerContextCandidatePolicy.js","researchSemicapHistory.js","researchCatAvgoNetIncomeHistory.js","researchWmtReconciledHistory.js","researchWmtReconciledContextPolicy.js","researchReconciledHistoryContextPolicy.js","researchReconciledHistoryContextHost.js","researchCatAvgoNetIncomeHistory.css","researchWmtReconciledHistory.css","researchReconciledHistoryContextHost.css"]);
const listed=new Set([...readFileSync(join(R,"preview_app.py"),"utf8").matchAll(/^\s*"([^"]+)": (?:STATIC_DIR|PREVIEW_ROOT)/gm)].map(m=>m[1]));
const fixture=createServer((req,res)=>{
 const url=new URL(req.url,"http://local"), path=url.pathname;
 if(path.startsWith("/api/research-desk/")){
  apiRequests.push(url.pathname+url.search);
  const t=url.searchParams.get("ticker"), stem=path.split("/").pop();
  const file=stem==="candidate-company-operating-history"&&names.includes(t)?t+".json":stem==="candidate-company-operating-history"&&["CAT","WMT"].includes(t)?t+"_candidate.json":stem==="reconciled-net-income-operating-history"&&t==="AVGO"?"AVGO_reconciled.json":stem+".json";
  let payload={ok:false,error:"fixture unavailable"};
  const p=join(F,file);
  if(existsSync(p)) payload=json(p);
  // Never substitute an original fixture when ticker differs; actual direct history fixture is AAPL.
  if(stem==="company-operating-history"&&t!=="AAPL") payload={ok:false,error:"fixture unavailable"};
  const send=()=>{res.writeHead(200,{"content-type":"application/json"});res.end(JSON.stringify(payload));};
  if(t==="AMAT"&&delayAMAT) setTimeout(send,delayAMAT); else send();return;
 }
 let p=null;
 if(path==="/"||path==="/index.html") p=join(R,"index.html");
 else if(listed.has(path)){const file=path.split("/").pop();p=localModule.has(file)||!path.startsWith("/static/")?join(R,file):join(S,path.slice(8));}
 if(!p||!existsSync(p)){misses.push(path);res.writeHead(404);res.end("missing");return;}
 res.writeHead(200,{"content-type":contentType[extname(p)]||"application/octet-stream"});res.end(readFileSync(p));
});
await new Promise(r=>fixture.listen(0,"127.0.0.1",r));
const port=fixture.address().port;assert(![8182,8183,8000].includes(port));
const profile=join(R,"out","qa_combined_chrome_profile");assert(!existsSync(profile));mkdirSync(profile);
const chrome=spawn("C:/Program Files/Google/Chrome/Application/chrome.exe",["--headless=new","--disable-gpu","--disable-background-networking","--disable-sync","--no-first-run","--remote-debugging-port=0","--user-data-dir="+profile,"about:blank"],{windowsHide:true,stdio:"ignore"});
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
async function until(f,msg,ms=15000){let last;const end=Date.now()+ms;while(Date.now()<end){try{last=await f();if(last)return last;}catch(e){last=String(e)}await sleep(100);}throw new Error(msg+" "+String(last));}
let ws;
const report={source:"actual combined guarded ASGI fixture responses; new ephemeral headless Chrome, not live",rows:[],checks:[],errors:[]};
try{
 const dbg=await until(()=>{const p=join(profile,"DevToolsActivePort");return existsSync(p)&&Number(readFileSync(p,"utf8").split(/\r?\n/)[0]);},"chrome debug port");
 assert(![8182,8183,8000].includes(dbg));
 const targets=await until(async()=>{const x=await fetch("http://127.0.0.1:"+dbg+"/json/list");return x.ok&&await x.json();},"CDP targets");
 const t=targets.find(q=>q.type==="page");ws=new WebSocket(t.webSocketDebuggerUrl);
 await new Promise((r,j)=>{ws.onopen=r;ws.onerror=j;});
 const pending=new Map();let id=0;
 ws.onmessage=e=>{const x=JSON.parse(e.data);if(x.id&&pending.has(x.id)){const [r,j]=pending.get(x.id);pending.delete(x.id);x.error?j(Error(JSON.stringify(x.error))):r(x.result);}if(x.method==="Runtime.exceptionThrown")report.errors.push(x.params.exceptionDetails.text);};
 const send=(method,params={})=>new Promise((r,j)=>{const next=++id;pending.set(next,[r,j]);ws.send(JSON.stringify({id:next,method,params}));});
 const ev=async expression=>{const x=await send("Runtime.evaluate",{expression,awaitPromise:true,returnByValue:true});if(x.exceptionDetails)throw Error(JSON.stringify(x.exceptionDetails));return x.result.value;};
 await send("Page.enable");await send("Runtime.enable");
 const origin="http://127.0.0.1:"+port+"/";
 for(const [width,theme] of [[390,"light"],[1440,"dark"]]){
  await send("Emulation.setDeviceMetricsOverride",{width,height:900,deviceScaleFactor:1,mobile:width===390});
  await send("Page.navigate",{url:origin});
  await until(()=>ev("document.getElementById('researchDriverStudiesSection')?.dataset.asyncState !== 'idle' && !!document.getElementById('cioPreviewThemeSelect')"),"preview initialized");
  await ev("document.getElementById('cioPreviewThemeSelect').value="+JSON.stringify(theme)+";document.getElementById('cioPreviewThemeSelect').dispatchEvent(new Event('change'));true");
  await ev("document.getElementById('cioPreviewTabCompanyHistory').click();true");
  await until(()=>ev("!!document.querySelector('[data-company-history-ticker=AMAT]')"),"semicap direct buttons");
  for(const name of ["AMAT","LRCX"]){
   await ev("document.querySelector('[data-company-history-ticker="+name+"]').click();true");
   await until(()=>ev("!!document.querySelector('[data-semicap-ticker="+name+"]')"),"render "+name);
   const stats=await ev(`(()=>{let e=document.querySelector('[data-semicap-ticker]');let tab=e.querySelector('.rcch-table-wrap');return {width:innerWidth,theme:document.documentElement.dataset.colorTheme,overflow:document.documentElement.scrollWidth>innerWidth+1,status:e.dataset.semicapStatus,ticker:e.dataset.semicapTicker,periodRows:e.querySelector('.rcch-table tbody').rows.length,tableFocusable:tab.tabIndex===0,receiptDetails:!!e.querySelector('details summary'),unknownEPS:e.querySelector('[data-semicap-metric=eps_diluted]').innerText.includes('Unknown'),content:e.innerText.slice(0,1800),chart:!!e.querySelector('svg')};})()`);
   assert.equal(stats.width,width);assert.equal(stats.theme,theme);assert.equal(stats.overflow,false,JSON.stringify({width,theme,name}));assert.equal(stats.status,expected[name]);assert.equal(stats.periodRows,12);assert(stats.tableFocusable&&stats.receiptDetails&&stats.unknownEPS&&stats.chart);
   if(name==="KLAC")assert(stats.content.includes("Operating income")&&stats.content.includes("Unknown"));
   if(name==="ACMR")assert(stats.content.includes("tagged basis"));
   report.rows.push({width,theme,name,status:stats.status,periodRows:stats.periodRows,overflow:stats.overflow,tableFocusable:stats.tableFocusable,receiptDetails:stats.receiptDetails,unknownEPS:stats.unknownEPS});
  }
  const img=await send("Page.captureScreenshot",{format:"png",captureBeyondViewport:false});writeFileSync(join(R,"out","combined_semicap_"+width+"_"+theme+".png"),Buffer.from(img.data,"base64"),{flag:"wx"});
 }
 // Validate entire signed response and tamper refusal, plus the carried policy's exact acceptance.
 const moduleResults=await ev(`(async()=>{const m=await import('/static/modules/researchSemicapHistory.js');const p=await import('/static/modules/researchTickerContextCandidatePolicy.js'); const s=(await(await fetch('/api/research-desk/cached-screener?as_of=2026-12-29')).json()).data; const am=(await(await fetch('/api/research-desk/candidate-company-operating-history?ticker=AMAT&as_of=2026-12-29')).json()).data; const lr=(await(await fetch('/api/research-desk/candidate-company-operating-history?ticker=LRCX&as_of=2026-12-29')).json()).data; const changed=structuredClone(am);changed.quarters[0].revenue.raw+=1;const sess=p.createResearchTickerContextCandidatePolicySession();const start=sess.beginFromScreener({selectedTicker:"AMAT"},{envelope:s});const moved=sess.navigate("company-history",start.token);const good=sess.acceptDestinationPayload(moved.token,am);const next=sess.beginFromScreener({selectedTicker:"LRCX"},{envelope:s});const nm=sess.navigate("company-history",next.token);return {tamper:m.classifySemicapHistoryPayload(changed,{ticker:"AMAT",asOf:"2026-12-29"}).ok,cross:m.classifySemicapHistoryPayload(am,{ticker:"LRCX",asOf:"2026-12-29"}).ok,origEleven:p.RESEARCH_TICKER_CONTEXT_ELEVEN_HISTORY_TICKERS.length,start:start.ok,moved:moved.ok,lane:moved.companyHistoryLane,good:good.ok,stale:sess.acceptDestinationPayload(moved.token,am).reason,new:sess.acceptDestinationPayload(nm.token,lr).ok};})()`);
 assert.deepEqual(moduleResults,{tamper:false,cross:false,origEleven:11,start:true,moved:true,lane:"semicap",good:true,stale:"stale_generation",new:true});report.checks.push(moduleResults);
 // Actual direct UI stale race: deliberately delay AMAT then switch to LRCX.
 delayAMAT=1000;await ev("document.querySelector('[data-company-history-ticker=AMAT]').click();true");
 await sleep(100);await ev("document.querySelector('[data-company-history-ticker=LRCX]').click();true");
 await until(()=>ev("!!document.querySelector('[data-semicap-ticker=LRCX]')"),"LRCX stale race");
 await sleep(1200);assert.equal(await ev("document.querySelector('[data-semicap-ticker]').dataset.semicapTicker"),"LRCX");delayAMAT=0;report.checks.push("stale direct AMAT→LRCX blocked");
 // Actual navigation with authorized real screener data; alphabetic sort then page until AMAT.
 await ev("document.getElementById('cioPreviewTabScreener').click();true");
 await until(()=>ev("!!document.querySelector('[data-cached-screener-state=ready]')"),"screener ready");
 await ev("document.querySelector('[data-cached-screener-sort=ticker]').click();true");
 // If sorting toggles descending, select ascending via button.
 await ev("document.querySelector('[data-cached-screener-sort-dir=asc]')?.click();true");
 for(let i=0;i<20;i++){if(await ev("!!document.querySelector('[data-cached-screener-detail=AMAT]')"))break; await ev("document.querySelector('[data-cached-screener-page=next]')?.click();true");await sleep(100);}
 assert(await ev("!!document.querySelector('[data-cached-screener-detail=AMAT]')"));
 await ev("document.querySelector('[data-cached-screener-detail=AMAT]').click();true");
 await until(()=>ev("!!document.querySelector('[data-rtc-history-lane=semicap][data-rtc-ticker=AMAT]')"),"semicap carried lane");
 const before=apiRequests.filter(x=>x.includes("candidate-company-operating-history?ticker=AMAT")).length;
 await ev("document.querySelector('[data-rtc-dest=company-history]').click();true");
 await until(()=>ev("!!document.querySelector('[data-rtc-company-load=AMAT]')"),"explicit carried Load");
 assert.equal(apiRequests.filter(x=>x.includes("candidate-company-operating-history?ticker=AMAT")).length,before);
 await ev("document.querySelector('[data-rtc-company-load=AMAT]').click();true");
 await until(()=>ev("!!document.querySelector('[data-semicap-ticker=AMAT]')"),"carried render AMAT");
 await ev("document.querySelector('[data-rtc-return]').click();true");
 await until(()=>ev("!!document.querySelector('[data-cached-screener-detail-pane=AMAT]')"),"return origin exact AMAT");
 report.checks.push("actual screener AMAT explicit Load + return exact origin");
 // Actual carried CAT reconciliation from the same combined build and actual source fixtures.
 for(let i=0;i<20;i++){if(await ev("!!document.querySelector('[data-cached-screener-detail=CAT]')"))break; await ev("document.querySelector('[data-cached-screener-page=next]')?.click();true");await sleep(100);}
 assert(await ev("!!document.querySelector('[data-cached-screener-detail=CAT]')"));
 await ev("document.querySelector('[data-cached-screener-detail=CAT]').click();true");
 await until(()=>ev("!!document.querySelector('[data-rtc-ticker=CAT] [data-rtc-dest=company-history], [data-rtc-ticker=CAT][data-rtc-dest=company-history]') || !!document.querySelector('[data-rtc-dest=company-history]')"),"CAT carried lane");
 const catRequests=()=>apiRequests.filter(x=>x.includes("reconciled-net-income-operating-history?ticker=CAT")).length;
 const catBefore=catRequests();
 await ev("document.querySelector('[data-rtc-dest=company-history]').click();true");
 await until(()=>ev("!!document.querySelector('[data-rtc-company-load=CAT]')"),"CAT explicit Load");
 await ev("document.querySelector('[data-rtc-company-load=CAT]').click();true");
 await until(()=>ev("!!document.querySelector('#researchReconciledHistoryCompanyHost [data-rhc-open]:not([disabled])')"),"CAT reconciliation candidate ready");
 assert.equal(catRequests(),catBefore,"no implicit reconciled API after candidate load");
 await ev("document.querySelector('#researchReconciledHistoryCompanyHost [data-rhc-open]').click();true");
 await until(()=>ev("!!document.querySelector('#researchReconciledHistoryCompanyHost [data-rhc-load]:not([disabled])')"),"CAT reconciled explicit Load");
 assert.equal(catRequests(),catBefore,"no implicit reconciled API after open");
 await ev("document.querySelector('#researchReconciledHistoryCompanyHost [data-rhc-load]').click();true");
 await until(()=>ev("!!document.querySelector('#researchReconciledHistoryCompanyHost [data-rhc-compare=ready]')"),"actual reconciled CAT render");
 const catStats=await ev(\`(()=>{let e=document.querySelector('#researchReconciledHistoryCompanyHost'); return {measured:e.querySelector('[data-rhc-reconciled-ni]')?.textContent,candidate:e.querySelector('[data-rhc-candidate-ni]')?.textContent,ticker:e.querySelector('[data-rni-ticker]')?.dataset.rniTicker,overflow:document.documentElement.scrollWidth>innerWidth+1,theme:document.documentElement.dataset.colorTheme};})()\`);
 assert(catStats.measured.includes("3,286"),JSON.stringify(catStats));
 assert(catStats.candidate.includes("Unknown"),JSON.stringify(catStats));
 assert.equal(catStats.ticker,"CAT");
 assert.equal(catStats.overflow,false);
 assert.equal(catRequests(),catBefore+1,"CAT explicit reconciliation one request");
 report.checks.push({actualReconciledCAT:catStats,explicitRequests:catRequests()-catBefore});
 const catImg=await send("Page.captureScreenshot",{format:"png",captureBeyondViewport:false});writeFileSync(join(R,"out","combined_reconciled_CAT.png"),Buffer.from(catImg.data,"base64"),{flag:"wx"});
 assert.equal(report.errors.length,0,JSON.stringify(report.errors));
 console.log("PASS",report.rows.length,"visual actual renders",report.checks.length,"validation sets");
}finally{
 report.missingAssets=misses; report.requests=apiRequests; if(ws)ws.close();chrome.kill();fixture.close();writeFileSync(join(R,"out","combined_visual_report.json"),JSON.stringify(report,null,2),{flag:"wx"});
}

