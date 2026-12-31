/**
 * Actual guarded source-registry host QA. Ephemeral loopback, not 8182/8183/8000.
 */

import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { createServer } from "node:http";
import { existsSync, mkdirSync, readFileSync, rmSync, statSync, writeFileSync } from "node:fs";
import { extname, join } from "node:path";
import { fileURLToPath } from "node:url";

const D = fileURLToPath(new URL(".", import.meta.url));
const R = D;
const S = "D:/TradingBot/schwab_skill/webapp/static";
const F = join(R, "out", "combined_asgi");
const OUT = join(D, "out", "four_mount_union_smoke");
mkdirSync(OUT, { recursive: true });
const VIEWPORTS = [
  [390, "light"],
  [1440, "dark"],
];
const json = (p) => JSON.parse(readFileSync(p, "utf8"));
const contentType = { ".css": "text/css", ".js": "text/javascript", ".mjs": "text/javascript", ".html": "text/html" };

let weeklyDelayMs = 0, housingDelay = 0, sectorDelay = 0, sectorTamper=false; let msftDelay=0,msftTamper=false,msftCalls=0;
const fixture = createServer((req, res) => {
  const url = new URL(req.url, "http://local");
  const path = url.pathname;
  const sendJson = (file) => {
    res.writeHead(200, { "content-type": "application/json" });
    res.end(readFileSync(file));
  };
  if(path==="/api/research-desk/bea-pce-release"||path==="/api/research-desk/fed-g17-table11"){
    const bea=path.endsWith('bea-pce-release');const payload=json(join(R,bea?'bea_evidence/data/bea_pce_payload.json':'g17_evidence/data/fed_g17_payload.json'));res.writeHead(200,{'content-type':'application/json'});res.end(JSON.stringify({ok:true,data:payload,error:null}));return;
  }
  if(path==="/api/research-desk/treasury-curve"){assert.equal(url.search,"?as_of=2026-12-29");sendJson(join(R,'treasury_curve.json'));return;}
  if(path==="/api/research-desk/msft-annual-cash"){
    assert.equal(url.search,"?ticker=MSFT&as_of=2026-12-29"); msftCalls++;
    const payload=json(join(R,"out","msft_annual_cash.json"));if(msftTamper)payload.rows[1].values_usd.simple_tagged_cash_surplus=1;
    const sendMsft=()=>{res.writeHead(200,{"content-type":"application/json"});res.end(JSON.stringify({ok:true,data:payload,error:null}));};
    if(msftDelay)setTimeout(sendMsft,msftDelay);else sendMsft();return;
  }
  if(path==="/api/research-desk/candidate-company-operating-history"&&url.searchParams.get("ticker")==="MSFT"){
    sendJson(join(R,"out","parent_live_51","candidate-company-operating-history__ticker-MSFT_as_of-2026-12-29.json"));return;
  }
  if(path==="/api/research-desk/company-operating-history"&&url.searchParams.get("ticker")==="AAPL"){
    sendJson(join(R,"out","parent_live_51","company-operating-history__ticker-AAPL_as_of-2026-12-29.json"));return;
  }
  if (path === "/api/research-desk/current-sector-breadth") {
    const sendSector=()=>{const b=readFileSync(join(R,"out","sector_breadth.json"));if(sectorTamper)b[10]^=1;res.writeHead(200,{"content-type":"application/json"});res.end(b)};
    if(sectorDelay)setTimeout(sendSector,sectorDelay);else sendSector();
    return;
  }
  if(path==="/api/research-desk/housing-rendered"){
    const sendHousing=()=>{res.writeHead(200,{"content-type":"application/json"});res.end(JSON.stringify({ok:true,data:json(join(R,"data","housing_payload.json")),error:null}))};
    if(housingDelay)setTimeout(sendHousing,housingDelay);else sendHousing();
    return;
  }
  if (path === "/api/research-desk/source-registry") {
    const payload = json(join(R, "out", "source_registry.json"));
    res.writeHead(200, { "content-type": "application/json" });
    res.end(JSON.stringify({ ok: true, data: payload, error: null }));
    return;
  }
  if (path === "/api/research-desk/cached-screener-leadership") {
    sendJson(join(R, "out", "screener_leadership", "cached-screener-leadership.json"));
    return;
  }
  if (path === "/api/research-desk/cached-screener") {
    sendJson(join(R, "out", "screener_leadership", "cached-screener.json"));
    return;
  }
  if (path === "/api/research-desk/fundamentals-comparison") {
    const payload = json(join(R, "out", "fundamentals_comparison.json"));
    res.writeHead(200, { "content-type": "application/json" });
    res.end(JSON.stringify({ ok: true, data: payload, error: null }));
    return;
  }
  if (path === "/api/research-desk/company-profit-bridge") {
    const ticker = (url.searchParams.get("ticker") || "AAPL").toUpperCase();
    if (ticker === "NVDA") setTimeout(() => sendJson(join(R, "out", "company_profit_bridge", `company-profit-bridge-${ticker}.json`)), 550);
    else sendJson(join(R, "out", "company_profit_bridge", `company-profit-bridge-${ticker}.json`));
    return;
  }
  if (path === "/api/research-desk/alphabet-profit-bridge") {
    const ticker = (url.searchParams.get("ticker") || "GOOG").toUpperCase();
    sendJson(join(R, "out", "profit_bridge", `alphabet-profit-bridge-${ticker}.json`));
    return;
  }
  if (path === "/api/research-desk/labor-macro") {
    sendJson(join(R, "out", "macro_valuation", "labor-macro.json"));
    return;
  }
  if (path === "/api/research-desk/inflation-cpi") {
    sendJson(join(R, "out", "inflation_cpi", "inflation-cpi.json"));
    return;
  }
  if (path === "/api/research-desk/valuation-scope") {
    sendJson(join(R, "out", "macro_valuation", "valuation-scope.json"));
    return;
  }
  if (path === "/api/research-desk/reconciled-cvx-operating-history") {
    sendJson(join(R, "out", "cvx_mount", "reconciled-cvx-operating-history.json"));
    return;
  }
  if (path === "/api/research-desk/retail-sales") {
    sendJson(join(R, "out", "retail_sales", "retail-sales.json"));
    return;
  }
  if (path === "/api/research-desk/ppi-macro") {
    sendJson(join(R, "out", "ppi_macro", "ppi-macro.json"));
    return;
  }
  if (path === "/api/research-desk/annual-cash-conversion") {
    const payload = json(join(R, "out", "annual_cash_conversion.json"));
    res.writeHead(200, { "content-type": "application/json" });
    res.end(JSON.stringify({ ok: true, data: payload, error: null }));
    return;
  }
  if (path === "/api/research-desk/weekly-stage-context") {
    const sendWeekly = () => {
      res.writeHead(200, { "content-type": "application/json" });
      res.end(readFileSync(join(R, "snapshot.json")));
    };
    if (weeklyDelayMs > 0) setTimeout(sendWeekly, weeklyDelayMs);
    else sendWeekly();
    return;
  }
  if (path === "/api/research-desk/cvx-annual-cash") {
    const payload = json(join(R, "out", "cvx_annual_cash.json"));
    res.writeHead(200, { "content-type": "application/json" });
    res.end(JSON.stringify({ ok: true, data: payload, error: null }));
    return;
  }
  if (path === "/api/research-desk/rate-driver") {
    sendJson(join(R, "out", "consolidated", "rate-driver.json"));
    return;
  }
  if (path === "/api/research-desk/spread-2s10s") {
    sendJson(join(R, "out", "consolidated", "spread-2s10s.json"));
    return;
  }
  if (path === "/api/research-desk/earnings-calendar") {
    sendJson(join(R, "fixtures", "earnings_calendar", "representative.json"));
    return;
  }
  if (path.startsWith("/api/research-desk/")) {
    const stem = path.split("/").pop();
    const file = join(F, `${stem}.json`);
    const alt = join(R, "out", "company_profit_bridge", "parent_routes", `${stem}.json`);
    const chosen = existsSync(file) ? file : alt;
    const payload = existsSync(chosen) ? json(chosen) : { ok: false, error: "fixture unavailable" };
    res.writeHead(200, { "content-type": "application/json" });
    res.end(JSON.stringify(payload.ok === undefined ? { ok: true, data: payload, error: null } : payload));
    return;
  }
  let p = null;
  if (path === "/" || path === "/index.html") p = join(R, "index.html");
  else if (path === "/static/modules/researchCachedScreener.js") p = join(R, "researchCachedScreener.js");
  else if (path === "/static/researchCachedScreener.css") p = join(R, "researchCachedScreener.css");
  else if (path.startsWith("/static/modules/")) {
    const file = path.split("/").pop();
    p = existsSync(join(R, file)) ? join(R, file) : join(S, "modules", file);
  } else if (path.startsWith("/static/")) p = join(S, path.slice(8));
  else {
    const file = path.slice(1);
    if (existsSync(join(R, file))) p = join(R, file);
  }
  const local = join(D, path.slice(1));
  if (path !== "/" && existsSync(local) && statSync(local).isFile()) p = local;
  if (path === "/favicon.ico") {
    res.writeHead(204);
    res.end();
    return;
  }
  if (!p || !existsSync(p)) {
    res.writeHead(404);
    res.end("missing");
    return;
  }
  res.writeHead(200, { "content-type": contentType[extname(p)] || "application/octet-stream" });
  res.end(readFileSync(p));
});

await new Promise((resolve) => fixture.listen(0, "127.0.0.1", resolve));
const port = fixture.address().port;
assert(![8182, 8183, 8000].includes(port));
const profile = join(D, "out", `qa_msft_annual_host_profile_${Date.now()}`);
mkdirSync(profile);
const chrome = spawn(
  "C:/Program Files/Google/Chrome/Application/chrome.exe",
  [
    "--headless=new",
    "--disable-gpu",
    "--disable-background-networking",
    "--disable-sync",
    "--disable-component-update",
    "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1",
    "--no-first-run",
    "--remote-debugging-port=0",
    `--user-data-dir=${profile}`,
    "about:blank",
  ],
  { windowsHide: true, stdio: "ignore" },
);
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
async function until(fn, msg, ms = 25000) {
  let last;
  const end = Date.now() + ms;
  while (Date.now() < end) {
    try {
      last = await fn();
      if (last) return last;
    } catch (error) {
      last = String(error);
    }
    await sleep(100);
  }
  throw new Error(`${msg} ${String(last)}`);
}

let ws;
const report = { port, rows: [], errors: [] };
try {
  const dbg = await until(() => {
    const p = join(profile, "DevToolsActivePort");
    return existsSync(p) && Number(readFileSync(p, "utf8").split(/\r?\n/)[0]);
  }, "chrome debug port");
  assert(![8182, 8183, 8000].includes(dbg));
  const tabs = await fetch(`http://127.0.0.1:${dbg}/json/list`).then((r) => r.json());
  const page = tabs.find((row) => row.type === "page") || tabs[0];
  ws = new WebSocket(page.webSocketDebuggerUrl);
  await new Promise((resolve, reject) => {
    ws.addEventListener("open", resolve);
    ws.addEventListener("error", reject);
  });
  let nextId = 0;
  const pending = new Map();
  ws.addEventListener("message", (event) => {
    const msg = JSON.parse(event.data);
    if (msg.id && pending.has(msg.id)) {
      pending.get(msg.id)(msg);
      pending.delete(msg.id);
    }
    if (msg.method === "Runtime.consoleAPICalled" && msg.params?.type === "error") {
      report.errors.push(msg.params.args?.map((arg) => arg.value || arg.description).join(" "));
    }
    if (msg.method === "Runtime.exceptionThrown") {
      report.errors.push(msg.params?.exceptionDetails?.text || "exception");
    }
  });
  const send = (method, params = {}) =>
    new Promise((resolve) => {
      const id = ++nextId;
      pending.set(id, resolve);
      ws.send(JSON.stringify({ id, method, params }));
    });
  const ev = async (expression) => {
    const out = await send("Runtime.evaluate", { expression, returnByValue: true, awaitPromise: true });
    if (out.result?.exceptionDetails) throw new Error(out.result.exceptionDetails.text || "eval");
    return out.result?.result?.value;
  };
  const enter = async () => {
    await send("Input.dispatchKeyEvent", {
      type: "keyDown",
      key: "Enter",
      code: "Enter",
      windowsVirtualKeyCode: 13,
      nativeVirtualKeyCode: 13,
      text: "\r",
    });
    await send("Input.dispatchKeyEvent", {
      type: "keyUp",
      key: "Enter",
      code: "Enter",
      windowsVirtualKeyCode: 13,
      nativeVirtualKeyCode: 13,
    });
  };
  await send("Page.enable");
  await send("Runtime.enable");


  const select=(ticker)=>ev(`(()=>{const b=document.querySelector('[data-company-history-ticker="${ticker}"]');if(!b||document.getElementById("researchCompanyOperatingHistorySection")?.dataset.asyncState==="loading")return false;b.focus();return document.activeElement===b;})()`);
  const ready=()=>ev("document.querySelector('#researchMsftAnnualCashHost .msfta-panel')!==null");
  const hidden=()=>ev("(()=>{const n=document.getElementById('researchMsftAnnualCashHost');return n.hidden&&!n.textContent.trim()})()");
  for(const [width,theme] of VIEWPORTS){
    await send('Emulation.setDeviceMetricsOverride',{width,height:width===390?844:980,deviceScaleFactor:1,mobile:width<=768});
    await send('Page.navigate',{url:`http://127.0.0.1:${port}/`});
    await until(()=>ev("!!document.querySelector('[data-research-tab-btn=\"terrain\"]') && ['ready','degraded'].includes(document.getElementById('operatorBriefPanel')?.dataset.asyncState)"),'brief');
    await ev(`(()=>{const s=document.getElementById('cioPreviewThemeSelect');if(s){s.value=${JSON.stringify(theme)};s.dispatchEvent(new Event('change',{bubbles:true}));}document.documentElement.dataset.colorTheme=${JSON.stringify(theme)};document.body.dataset.colorTheme=${JSON.stringify(theme)};return true})()`);
    await ev("document.querySelector('[data-research-tab-btn=\"terrain\"]').click();true");
    await until(()=>ev("document.querySelector('#researchBeaPceHost tbody')?.children.length===7&&document.querySelector('#researchFedG17Host tbody')?.children.length===35&&document.getElementById('researchTreasuryCurveHost').dataset.treasuryState==='success'&&document.querySelector('#researchHousingRenderedHost tbody')?.children.length===13"),'four terrain mounts');
    const terrain=await ev(`(()=>{const head=['researchBeaPceHost','researchFedG17Host','researchTreasuryCurveHost','researchHousingRenderedHost'];return {bounded:head.every(id=>{const b=document.getElementById(id).getBoundingClientRect();return b.left>=-1&&b.right<=innerWidth+1}),overflow:document.documentElement.scrollWidth>innerWidth+1,treasury:document.getElementById('researchTreasuryCurveHost').innerText.includes('5.07%'),bea:document.getElementById('researchBeaPceHost').innerText.includes('4.2'),g17:document.getElementById('researchFedG17Host').innerText.includes('76.7')}})()`);assert(terrain.bounded&&!terrain.overflow&&terrain.treasury&&terrain.bea&&terrain.g17,JSON.stringify(terrain));
    await ev("document.getElementById('researchTreasuryCurveHost').scrollIntoView({block:'start'});true");await sleep(200);let cap=await send('Page.captureScreenshot',{format:'png'});writeFileSync(join(OUT,`terrain_${width}_${theme}.png`),Buffer.from(cap.result.data,'base64'),{flag:'wx'});
    const startCalls=msftCalls;await ev("document.querySelector('[data-research-tab-btn=\"company-history\"]').focus();true");await enter();await until(()=>select('MSFT'),'MSFT stable control');assert.equal(msftCalls,startCalls);assert(await hidden());await enter();await until(ready,'MSFT actual panel');await until(()=>ev("document.activeElement?.classList.contains('msfta-card')"),'MSFT keyboard focus');
    const msft=await ev(`(()=>{const h=document.getElementById('researchMsftAnnualCashHost');return{cards:h.querySelectorAll('.msfta-card').length,labels:h.innerText.includes('66.987')&&h.innerText.includes('71.611')&&h.innerText.includes('Unknown'),overflow:document.documentElement.scrollWidth>innerWidth+1,focus:document.activeElement?.classList.contains('msfta-card'),treasuryIdle:document.getElementById('researchTreasuryCurveHost').dataset.treasuryState==='idle',macroGone:!document.querySelector('#researchBeaG17Host')}})()`);assert(msft.cards===2&&msft.labels&&!msft.overflow&&msft.focus&&msft.treasuryIdle&&msft.macroGone,JSON.stringify(msft));
    await ev("document.querySelector('#researchMsftAnnualCashHost .msfta-panel').scrollIntoView({block:'start'});true");cap=await send('Page.captureScreenshot',{format:'png'});writeFileSync(join(OUT,`msft_${width}_${theme}.png`),Buffer.from(cap.result.data,'base64'),{flag:'wx'});
    await ev("document.querySelector('[data-research-tab-btn=\"sources\"]').click();true");await until(()=>ev("document.querySelector('#researchSourceRegistryHost .rsr-panel')?.dataset.rsrReady==='true'"),'registry');assert.equal(await ev("document.querySelectorAll('#researchSourceRegistryHost .rsr-card').length"),18);assert(await hidden());report.rows.push({width,theme,terrain,msft,registry18:true});
  }
  assert.equal(report.errors.length,0,JSON.stringify(report.errors));writeFileSync(join(OUT,'ui_report.json'),JSON.stringify(report,null,2),{flag:'wx'});console.log(JSON.stringify(report));
}finally{if(ws)ws.close();chrome.kill();fixture.close();}
