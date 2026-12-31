/**
 * 23-registry five-mount candidate UI QA. Ephemeral loopback only; not 8182/8183/8000.
 * Navigation focus/return acceptance is HOLD pending the separate approved nav patch.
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
const OUT = join(D, "out", "registry23_five_mount_ui");
mkdirSync(OUT, { recursive: true });
const VIEWPORTS = [
  [390, "light"],
  [390, "dark"],
  [768, "light"],
  [768, "dark"],
  [1440, "light"],
  [1440, "dark"],
];
const json = (p) => JSON.parse(readFileSync(p, "utf8"));
const contentType = { ".css": "text/css", ".js": "text/javascript", ".mjs": "text/javascript", ".html": "text/html" };
const joltsPayload = json(join(R, "jolts", "out", "jolts.json"));

let joltsDelayMs = 0;
let joltsTamper = false;
let registryDelayMs = 0;
let registryTamper = false;
let msftCalls = 0;
const fixture = createServer((req, res) => {
  const url = new URL(req.url, "http://local");
  const path = url.pathname;
  const sendJson = (file) => {
    res.writeHead(200, { "content-type": "application/json" });
    res.end(readFileSync(file));
  };
  const sendWrapped = (file) => {
    res.writeHead(200, { "content-type": "application/json" });
    res.end(JSON.stringify({ ok: true, data: json(file), error: null }));
  };
  if (path === "/api/research-desk/bea-pce-release" || path === "/api/research-desk/fed-g17-table11") {
    const bea = path.endsWith("bea-pce-release");
    sendWrapped(join(R, bea ? "bea_evidence/data/bea_pce_payload.json" : "g17_evidence/data/fed_g17_payload.json"));
    return;
  }
  if (path === "/api/research-desk/treasury-curve") {
    assert.equal(url.search, "?as_of=2026-12-29");
    sendJson(join(R, "treasury_curve.json"));
    return;
  }
  if (path === "/api/research-desk/msft-annual-cash") {
    assert.equal(url.search, "?ticker=MSFT&as_of=2026-12-29");
    msftCalls += 1;
    sendWrapped(join(R, "out", "msft_annual_cash.json"));
    return;
  }
  if (path === "/api/research-desk/jolts") {
    const send = () => {
      const data = structuredClone(joltsPayload);
      if (joltsTamper) data.latest[0].value = "1";
      res.writeHead(200, { "content-type": "application/json" });
      res.end(JSON.stringify({ ok: true, data, error: null }));
    };
    if (joltsDelayMs) setTimeout(send, joltsDelayMs);
    else send();
    return;
  }
  if (path === "/api/research-desk/candidate-company-operating-history" && url.searchParams.get("ticker") === "MSFT") {
    sendJson(join(R, "out", "parent_live_51", "candidate-company-operating-history__ticker-MSFT_as_of-2026-12-29.json"));
    return;
  }
  if (path === "/api/research-desk/company-operating-history" && url.searchParams.get("ticker") === "AAPL") {
    sendJson(join(R, "out", "parent_live_51", "company-operating-history__ticker-AAPL_as_of-2026-12-29.json"));
    return;
  }
  if (path === "/api/research-desk/current-sector-breadth") {
    sendJson(join(R, "out", "sector_breadth.json"));
    return;
  }
  if (path === "/api/research-desk/housing-rendered") {
    sendWrapped(join(R, "data", "housing_payload.json"));
    return;
  }
  if (path === "/api/research-desk/source-registry") {
    const send = () => {
      const data = json(join(R, "out", "source_registry.json"));
      if (registryTamper) data.registered_rows = 24;
      res.writeHead(200, { "content-type": "application/json" });
      res.end(JSON.stringify({ ok: true, data, error: null }));
    };
    if (registryDelayMs) setTimeout(send, registryDelayMs);
    else send();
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
    sendWrapped(join(R, "out", "fundamentals_comparison.json"));
    return;
  }
  if (path === "/api/research-desk/company-profit-bridge") {
    const ticker = (url.searchParams.get("ticker") || "AAPL").toUpperCase();
    sendJson(join(R, "out", "company_profit_bridge", `company-profit-bridge-${ticker}.json`));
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
    sendWrapped(join(R, "out", "annual_cash_conversion.json"));
    return;
  }
  if (path === "/api/research-desk/weekly-stage-context") {
    sendJson(join(R, "snapshot.json"));
    return;
  }
  if (path === "/api/research-desk/cvx-annual-cash") {
    sendWrapped(join(R, "out", "cvx_annual_cash.json"));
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
  if (!p || !existsSync(p) || !statSync(p).isFile()) {
    res.writeHead(404);
    res.end("missing");
    return;
  }
  res.writeHead(200, { "content-type": contentType[extname(p)] || "application/octet-stream" });
  res.end(readFileSync(p));
});

await new Promise((resolve) => fixture.listen(0, "127.0.0.1", resolve));
const port = fixture.address().port;
assert.equal([8182, 8183, 8000].includes(port), false);
const profile = join(OUT, `chrome_${Date.now()}`);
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
  const end = Date.now() + ms;
  let last;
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

const dbg = await until(() => {
  const p = join(profile, "DevToolsActivePort");
  return existsSync(p) && Number(readFileSync(p, "utf8").split(/\r?\n/)[0]);
}, "chrome debug port");
assert.equal([8182, 8183, 8000].includes(dbg), false);
const tabs = await fetch(`http://127.0.0.1:${dbg}/json/list`).then((r) => r.json());
const tab = tabs.find((row) => row.type === "page") || tabs[0];
const ws = new WebSocket(tab.webSocketDebuggerUrl);
await new Promise((resolve, reject) => {
  ws.addEventListener("open", resolve);
  ws.addEventListener("error", reject);
});
let nextId = 0;
const pending = new Map();
const errors = [];
ws.addEventListener("message", (event) => {
  const msg = JSON.parse(event.data);
  if (msg.id && pending.has(msg.id)) {
    pending.get(msg.id)(msg);
    pending.delete(msg.id);
  }
  if (msg.method === "Runtime.consoleAPICalled" && msg.params?.type === "error") {
    errors.push(msg.params.args?.map((arg) => arg.value || arg.description).join(" "));
  }
  if (msg.method === "Runtime.exceptionThrown") {
    errors.push(msg.params?.exceptionDetails?.text || "exception");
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

await send("Page.enable");
await send("Runtime.enable");
const report = {
  port,
  rows: [],
  errors,
  staleTab: false,
  staleOverlay: false,
  staleRegistry: false,
  tamper: false,
  registryTamper: false,
  armedAapl: false,
  msftExplicit: false,
  registry: 0,
  navFocusReturnHold: true,
};

async function settle(selector) {
  await ev(`document.querySelector(${JSON.stringify(selector)})?.scrollIntoView({block:'start'}); true`);
  let previous = "";
  await until(async () => {
    const box = await ev(`(() => { const n = document.querySelector(${JSON.stringify(selector)}); if (!n) return null; const b = n.getBoundingClientRect(); return [Math.round(b.top), Math.round(b.bottom), Math.round(b.width), window.scrollY].join(','); })()`);
    if (!box) return false;
    if (box === previous) return true;
    previous = box;
    return false;
  }, `settle ${selector}`, 8000);
  await sleep(150);
}

async function shot(name) {
  const cap = await send("Page.captureScreenshot", { format: "png" });
  writeFileSync(join(OUT, name), Buffer.from(cap.result.data, "base64"));
}

async function openSources() {
  await ev("document.querySelector('[data-research-tab-btn=sources]')?.click(); true");
  await until(() => ev("document.querySelector('#researchSourceRegistryHost .rsr-panel')?.dataset.rsrReady==='true' && document.querySelectorAll('#researchSourceRegistryHost .rsr-card').length===23"), "registry 23");
}

try {
  for (const [width, theme] of VIEWPORTS) {
    joltsDelayMs = 0;
    joltsTamper = false;
    registryDelayMs = 0;
    registryTamper = false;
    await send("Emulation.setDeviceMetricsOverride", {
      width,
      height: width === 390 ? 844 : 980,
      deviceScaleFactor: 1,
      mobile: width <= 768,
    });
    await send("Page.navigate", { url: `http://127.0.0.1:${port}/` });
    await until(() => ev("document.readyState === 'complete' && Boolean(document.querySelector('[data-research-tab-btn=terrain]')) && ['ready','degraded'].includes(document.getElementById('operatorBriefPanel')?.dataset.asyncState)"), "index");
    await ev(`(()=>{const s=document.getElementById('cioPreviewThemeSelect');if(s){s.value=${JSON.stringify(theme)};s.dispatchEvent(new Event('change',{bubbles:true}));}document.documentElement.dataset.colorTheme=${JSON.stringify(theme)};document.body.dataset.colorTheme=${JSON.stringify(theme)};return true})()`);
    await openSources();
    const cards = await ev(`(() => {
      const host = document.getElementById('researchSourceRegistryHost');
      const text = host?.innerText || '';
      return {
        cards: host.querySelectorAll('.rsr-card').length,
        nav: host.querySelectorAll('[data-rsr-nav]').length,
        clocks: text.includes('2026-12-30T18:52:58Z') && text.includes('Unknown'),
        overflow: document.documentElement.scrollWidth - innerWidth,
        bea: Boolean(host.querySelector('[data-rsr-nav=bea_pce_release]')),
        g17: Boolean(host.querySelector('[data-rsr-nav=fed_g17_table11]')),
        msft: Boolean(host.querySelector('[data-rsr-nav=msft_annual_tagged_cash]')),
        treasury: Boolean(host.querySelector('[data-rsr-nav=treasury_nominal_par_curve]')),
        jolts: Boolean(host.querySelector('[data-rsr-nav=bls_jolts]')),
      };
    })()`);
    assert.equal(cards.cards === 23 && cards.nav === 23 && cards.clocks && cards.bea && cards.g17 && cards.msft && cards.treasury && cards.jolts, true, JSON.stringify(cards));
    assert.ok(cards.overflow <= 1, `registry overflow ${cards.overflow}`);
    await settle("#researchSourceRegistryHost");
    await shot(`registry_${width}_${theme}.png`);

    await ev("document.querySelector('[data-rsr-nav=bea_pce_release]')?.click(); true");
    await until(() => ev("document.querySelector('#researchBeaPceHost tbody')?.children.length===7 && document.getElementById('researchBeaPceHost').innerText.includes('4.2')"), "bea anchor");
    await settle("#researchBeaPceHost");
    await shot(`bea_${width}_${theme}.png`);

    await openSources();
    await ev("document.querySelector('[data-rsr-nav=fed_g17_table11]')?.click(); true");
    await until(() => ev("document.querySelector('#researchFedG17Host tbody')?.children.length===35 && document.getElementById('researchFedG17Host').innerText.includes('76.7')"), "g17 anchor");
    await settle("#researchFedG17Host");
    await shot(`g17_${width}_${theme}.png`);

    await openSources();
    await ev("document.querySelector('[data-rsr-nav=treasury_nominal_par_curve]')?.click(); true");
    await until(() => ev("document.getElementById('researchTreasuryCurveHost')?.dataset.treasuryState==='success' && document.getElementById('researchTreasuryCurveHost').innerText.includes('5.07%')"), "treasury anchor");
    await settle("#researchTreasuryCurveHost");
    await shot(`treasury_${width}_${theme}.png`);

    await openSources();
    await ev("document.querySelector('[data-rsr-nav=bls_jolts]')?.click(); true");
    await until(() => ev("document.querySelector('#researchJoltsHost')?.innerText.includes('7739') && document.querySelector('#researchJoltsHost')?.innerText.includes('Dec 29, 2026')"), "jolts anchor");
    await settle("#researchJoltsHost");
    await shot(`jolts_${width}_${theme}.png`);

    await openSources();
    const startCalls = msftCalls;
    await ev("document.querySelector('[data-rsr-nav=msft_annual_tagged_cash]')?.click(); true");
    await until(() => ev("document.querySelector('#researchMsftAnnualCashHost .msfta-panel')!==null"), "msft explicit load");
    const msft = await ev(`(() => {
      const h = document.getElementById('researchMsftAnnualCashHost');
      return {
        cards: h.querySelectorAll('.msfta-card').length,
        labels: h.innerText.includes('66.987') && h.innerText.includes('71.611') && h.innerText.includes('Unknown'),
        armed: Boolean(document.querySelector('[data-operator-armed]')),
        overflow: document.documentElement.scrollWidth - innerWidth,
        ticker: document.querySelector('[data-company-history-ticker=MSFT]')?.getAttribute('aria-pressed') === 'true',
      };
    })()`);
    assert.equal(msft.cards === 2 && msft.labels && msft.armed === false && msft.ticker, true, JSON.stringify(msft));
    assert.ok(msftCalls > startCalls, "MSFT explicit load requested");
    assert.ok(msft.overflow <= 1, `msft overflow ${msft.overflow}`);
    await settle("#researchMsftAnnualCashHost .msfta-panel");
    await shot(`msft_${width}_${theme}.png`);
    report.rows.push({ width, theme, cards, msft, overflow: cards.overflow });
  }

  await send("Page.navigate", { url: `http://127.0.0.1:${port}/` });
  await until(() => ev("document.readyState === 'complete' && Boolean(document.querySelector('[data-research-tab-btn=sources]'))"), "armed index");
  await openSources();
  await ev("document.querySelector('[data-rsr-nav=company_profit_bridge_AAPL]')?.click(); true");
  await until(() => ev("document.querySelector('[data-operator-armed=AAPL]')!==null"), "aapl armed");
  assert.equal(await ev("Boolean(document.querySelector('[data-operator-company-load=AAPL]'))"), true);
  assert.equal(await ev("document.querySelector('#researchMsftAnnualCashHost .msfta-panel')!==null"), false);
  report.armedAapl = true;

  await openSources();
  await ev("document.querySelector('[data-rsr-nav=msft_annual_tagged_cash]')?.click(); true");
  await until(() => ev("document.querySelector('#researchMsftAnnualCashHost .msfta-panel')!==null"), "msft after armed");
  assert.equal(await ev("Boolean(document.querySelector('[data-operator-armed]'))"), false);
  report.msftExplicit = true;

  joltsDelayMs = 700;
  await send("Page.navigate", { url: `http://127.0.0.1:${port}/` });
  await until(() => ev("document.readyState === 'complete' && Boolean(document.querySelector('[data-research-tab-btn=sources]'))"), "stale tab index");
  await openSources();
  await ev("document.querySelector('[data-rsr-nav=bls_jolts]')?.click(); true");
  await sleep(80);
  await ev("document.querySelector('[data-research-tab-btn=sources]')?.click(); true");
  await sleep(900);
  assert.equal(await ev("Boolean(document.querySelector('#researchJoltsHost'))"), false);
  assert.equal(await ev("(document.getElementById('researchSourceRegistryHost')?.innerText || '').includes('7739')"), false);
  report.staleTab = true;

  joltsDelayMs = 700;
  await send("Page.navigate", { url: `http://127.0.0.1:${port}/` });
  await until(() => ev("document.readyState === 'complete' && Boolean(document.querySelector('[data-research-tab-btn=terrain]'))"), "stale overlay index");
  await ev("document.querySelector('[data-research-tab-btn=terrain]')?.click(); true");
  await sleep(80);
  await ev("document.getElementById('cioOperatorEarningsOpen')?.click(); true");
  await until(() => ev("Boolean(document.querySelector('[data-rec-return]'))"), "earnings overlay");
  await sleep(900);
  assert.equal(await ev("Boolean(document.querySelector('#researchJoltsHost'))"), false);
  await ev("document.querySelector('[data-rec-return]')?.click(); true");
  report.staleOverlay = true;

  joltsDelayMs = 0;
  registryDelayMs = 700;
  await send("Page.navigate", { url: `http://127.0.0.1:${port}/` });
  await until(() => ev("document.readyState === 'complete' && Boolean(document.querySelector('[data-research-tab-btn=sources]'))"), "stale registry index");
  await ev("document.querySelector('[data-research-tab-btn=sources]')?.click(); true");
  await sleep(80);
  await ev("document.querySelector('[data-research-tab-btn=brief]')?.click(); true");
  await sleep(900);
  assert.equal(await ev("document.querySelectorAll('#researchSourceRegistryHost .rsr-card').length === 23 && document.getElementById('researchSourceCoverageSection')?.hidden === false"), false);
  report.staleRegistry = true;

  registryDelayMs = 0;
  joltsTamper = true;
  await send("Page.navigate", { url: `http://127.0.0.1:${port}/#tamper` });
  await until(() => ev("document.readyState === 'complete' && Boolean(document.querySelector('[data-research-tab-btn=terrain]'))"), "tamper index");
  await ev("document.querySelector('[data-research-tab-btn=terrain]')?.click(); true");
  await until(() => ev("Boolean(document.querySelector('#researchJoltsHost'))"), "tamper host");
  const tamperText = await until(async () => {
    const text = await ev("document.querySelector('#researchJoltsHost')?.innerText || ''");
    return text.includes("Unknown") || text.includes("7739") ? text : "";
  }, "tamper unknown");
  assert.equal(String(tamperText).includes("Unknown"), true, String(tamperText));
  assert.equal(String(tamperText).includes("7739"), false, String(tamperText));
  report.tamper = true;

  joltsTamper = false;
  registryTamper = true;
  await send("Page.navigate", { url: `http://127.0.0.1:${port}/#registry-tamper` });
  await until(() => ev("document.readyState === 'complete' && Boolean(document.querySelector('[data-research-tab-btn=sources]'))"), "registry tamper index");
  await ev("document.querySelector('[data-research-tab-btn=sources]')?.click(); true");
  await until(() => ev("document.querySelector('#researchSourceRegistryHost .rsr-panel')?.dataset.rsrStatus==='unavailable'"), "registry forgery");
  assert.equal(await ev("document.querySelectorAll('#researchSourceRegistryHost .rsr-card').length"), 0);
  report.registryTamper = true;

  registryTamper = false;
  await send("Page.navigate", { url: `http://127.0.0.1:${port}/` });
  await until(() => ev("document.readyState === 'complete' && Boolean(document.querySelector('[data-research-tab-btn=sources]'))"), "registry restore");
  await openSources();
  report.registry = await ev("document.querySelectorAll('[data-rsr-nav]').length");
} finally {
  ws.close();
  chrome.kill();
  fixture.close();
  try {
    rmSync(profile, { recursive: true, force: true });
  } catch {
    /* Chrome may keep the profile locked briefly. */
  }
}

writeFileSync(join(OUT, "ui_report.json"), `${JSON.stringify(report, null, 2)}\n`);
assert.equal(errors.length, 0, JSON.stringify(errors));
assert.equal(report.rows.length, 6);
assert.equal(report.staleTab && report.staleOverlay && report.staleRegistry && report.tamper && report.registryTamper && report.armedAapl && report.msftExplicit && report.registry === 23 && report.navFocusReturnHold, true);
console.log(JSON.stringify({ ok: true, port, rows: report.rows.length, errors: errors.length, navFocusReturnHold: true }));
