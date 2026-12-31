/**
 * Actual guarded source-registry host QA. Ephemeral loopback, not 8182/8183/8000.
 */

import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { createServer } from "node:http";
import { existsSync, mkdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { extname, join } from "node:path";
import { fileURLToPath } from "node:url";

const R = fileURLToPath(new URL(".", import.meta.url));
const P = "D:/TradingBot_cio_final_registry_complete_20261230";
const S = "D:/TradingBot/schwab_skill/webapp/static";
const F = join(P, "out", "combined_asgi");
const OUT = join(R, "housing_qa_verified");
mkdirSync(OUT, { recursive: true });
const VIEWPORTS = [
  [390, "light"],
  [390, "dark"],
  [1440, "light"],
  [1440, "dark"],
];
const json = (p) => JSON.parse(readFileSync(p, "utf8"));
const contentType = { ".css": "text/css", ".js": "text/javascript", ".mjs": "text/javascript", ".html": "text/html" };

let housingDelay = 0, housingTamper = false, housingRequests = 0;
const fixture = createServer((req, res) => {
  const url = new URL(req.url, "http://local");
  const path = url.pathname;
  const sendJson = (file) => {
    res.writeHead(200, { "content-type": "application/json" });
    res.end(readFileSync(file));
  };
  if (path === "/api/research-desk/housing-rendered") {
    housingRequests++;
    const payload = json(join(R, "data", "housing_payload.json"));
    if (housingTamper) payload.rows[12].permits_thousand_saar = 9999;
    const delay = housingDelay;
    setTimeout(() => { res.writeHead(200, { "content-type": "application/json" }); res.end(JSON.stringify({ok:true,data:payload,error:null})); }, delay);
    return;
  }
  if (path === "/api/research-desk/source-registry") {
    const payload = json(join(P, "out", "source_registry.json"));
    res.writeHead(200, { "content-type": "application/json" });
    res.end(JSON.stringify({ ok: true, data: payload, error: null }));
    return;
  }
  if (path === "/api/research-desk/cached-screener-leadership") {
    sendJson(join(P, "out", "screener_leadership", "cached-screener-leadership.json"));
    return;
  }
  if (path === "/api/research-desk/cached-screener") {
    sendJson(join(P, "out", "screener_leadership", "cached-screener.json"));
    return;
  }
  if (path === "/api/research-desk/fundamentals-comparison") {
    const payload = json(join(P, "out", "fundamentals_comparison.json"));
    res.writeHead(200, { "content-type": "application/json" });
    res.end(JSON.stringify({ ok: true, data: payload, error: null }));
    return;
  }
  if (path === "/api/research-desk/company-profit-bridge") {
    const ticker = (url.searchParams.get("ticker") || "AAPL").toUpperCase();
    sendJson(join(P, "out", "company_profit_bridge", `company-profit-bridge-${ticker}.json`));
    return;
  }
  if (path === "/api/research-desk/alphabet-profit-bridge") {
    const ticker = (url.searchParams.get("ticker") || "GOOG").toUpperCase();
    sendJson(join(P, "out", "profit_bridge", `alphabet-profit-bridge-${ticker}.json`));
    return;
  }
  if (path === "/api/research-desk/labor-macro") {
    sendJson(join(P, "out", "macro_valuation", "labor-macro.json"));
    return;
  }
  if (path === "/api/research-desk/inflation-cpi") {
    sendJson(join(P, "out", "inflation_cpi", "inflation-cpi.json"));
    return;
  }
  if (path === "/api/research-desk/valuation-scope") {
    sendJson(join(P, "out", "macro_valuation", "valuation-scope.json"));
    return;
  }
  if (path === "/api/research-desk/reconciled-cvx-operating-history") {
    sendJson(join(P, "out", "cvx_mount", "reconciled-cvx-operating-history.json"));
    return;
  }
  if (path === "/api/research-desk/retail-sales") {
    sendJson(join(P, "out", "retail_sales", "retail-sales.json"));
    return;
  }
  if (path === "/api/research-desk/ppi-macro") {
    sendJson(join(P, "out", "ppi_macro", "ppi-macro.json"));
    return;
  }
  if (path === "/api/research-desk/annual-cash-conversion") {
    const payload = json(join(P, "out", "annual_cash_conversion.json"));
    res.writeHead(200, { "content-type": "application/json" });
    res.end(JSON.stringify({ ok: true, data: payload, error: null }));
    return;
  }
  if (path === "/api/research-desk/rate-driver") {
    sendJson(join(P, "out", "consolidated", "rate-driver.json"));
    return;
  }
  if (path === "/api/research-desk/spread-2s10s") {
    sendJson(join(P, "out", "consolidated", "spread-2s10s.json"));
    return;
  }
  if (path === "/api/research-desk/earnings-calendar") {
    sendJson(join(P, "fixtures", "earnings_calendar", "representative.json"));
    return;
  }
  if (path.startsWith("/api/research-desk/")) {
    const stem = path.split("/").pop();
    const file = join(F, `${stem}.json`);
    const alt = join(P, "out", "company_profit_bridge", "parent_routes", `${stem}.json`);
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
const profile = join(R, "out", `qa_source_registry_guarded_profile_${Date.now()}`);
mkdirSync(profile);
const chrome = spawn(
  "C:/Program Files/Google/Chrome/Application/chrome.exe",
  [
    "--headless=new",
    "--disable-gpu",
    "--disable-background-networking",
    "--disable-sync",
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

  for (const [width, theme] of VIEWPORTS) {
    await send("Emulation.setDeviceMetricsOverride", {
      width,
      height: width === 390 ? 844 : 980,
      deviceScaleFactor: 1,
      mobile: width === 390,
    });
    await send("Page.navigate", { url: `http://127.0.0.1:${port}/` });
    await until(
      () =>
        ev(
          "(document.getElementById('operatorBriefPanel')?.dataset.asyncState === 'ready' || document.getElementById('operatorBriefPanel')?.dataset.asyncState === 'degraded') && !!document.querySelector('[data-research-tab-btn=\"sources\"]')",
        ),
      "brief",
    );
    await ev(`(() => {
      const theme = ${JSON.stringify(theme)};
      const select = document.getElementById("cioPreviewThemeSelect");
      if (select) {
        select.value = theme;
        select.dispatchEvent(new Event("change", { bubbles: true }));
      }
      document.documentElement.dataset.colorTheme = theme;
      document.body.dataset.colorTheme = theme;
      return true;
    })()`);
    await ev("document.querySelector('[data-research-tab-btn=\"terrain\"]').click(); true");
    await until(() => ev("document.querySelector('#researchHousingRenderedHost .housing-rendered tbody')?.children.length === 13"), "housing actual pinned payload");
    const metrics = await ev(`(() => {
      const node = document.querySelector('#researchHousingRenderedHost');
      const text = node.innerText, box = node.getBoundingClientRect();
      const rows = node.querySelectorAll('tbody tr').length;
      return {overflow: document.documentElement.scrollWidth-window.innerWidth, rows, width:box.width,
        exact:text.includes('1191') && text.includes('-8.2%') && text.includes('-15.8%') && text.includes('-7.1%') && text.includes('-9.7%'),
        interval:text.includes('-19.7 to 5.5') && text.includes('-21.6 to 2.2') && text.includes('Both include zero'),
        clocks:text.includes('2026-12-17T13:30:00Z') && text.includes('2026-12-30T21:04:55Z') && text.includes('not PIT') && text.includes('Raw PDF bytes and SHA unavailable'),
        placement:node.previousElementSibling?.id, official:node.querySelector('a')?.href,
        units:text.includes('SAAR') && text.includes('13/13 paired months') && text.includes('December 2026 absent'),
        tableContained:node.querySelector('.housing-table-wrap').getBoundingClientRect().width <= box.width};
    })()`);
    assert.equal(metrics.rows,13); assert.ok(metrics.exact && metrics.interval && metrics.clocks && metrics.units,JSON.stringify(metrics));
    assert.equal(metrics.placement,"researchPpiMacroHost"); assert.equal(metrics.official,"https://www.census.gov/construction/nrc/pdf/newresconst_202611.pdf");
    assert.ok(metrics.overflow<=1 && metrics.tableContained && metrics.width<=width,JSON.stringify(metrics));
    await ev("document.querySelector('#researchHousingRenderedHost').scrollIntoView({block:'start',behavior:'instant'}); true");
    await until(()=>ev("(() => {const b=document.querySelector('#researchHousingRenderedHost h2').getBoundingClientRect();return b.top>=0 && b.top<window.innerHeight/2;})()"),"housing heading visibly in viewport"); await sleep(500);
    const shot=await send("Page.captureScreenshot",{format:"png"}); const name=`housing_${width}_${theme}.png`;
    writeFileSync(join(OUT,name),Buffer.from(shot.result.data,"base64"));
    report.rows.push({width,theme,shot:name,...metrics});
  }
  const previous = housingRequests;
  housingDelay=1100;
  await ev("document.querySelector('[data-research-tab-btn=\"sources\"]').click(); document.querySelector('[data-research-tab-btn=\"terrain\"]').click(); true");
  await until(()=>housingRequests>previous,"delayed housing fetch");
  await ev("document.querySelector('[data-research-tab-btn=\"sources\"]').click(); true");
  await sleep(1500);
  assert.equal(await ev("Boolean(document.querySelector('#researchHousingRenderedHost'))"),false);
  report.stale_navigation_disposed=true;
  housingDelay=0; housingTamper=true;
  await ev("document.querySelector('[data-research-tab-btn=\"terrain\"]').click(); true");
  await until(()=>ev("document.querySelector('#researchHousingRenderedHost')?.innerText.includes('unavailable or unverified')"),"forged receipt fail closed");
  await sleep(300); assert.equal(await ev("Boolean(document.querySelector('#researchHousingRenderedHost tbody'))"),false);
  report.coherent_payload_tamper_closed=true;
  assert.equal(report.errors.length,0,JSON.stringify(report.errors));
  writeFileSync(join(OUT, "ui_report.json"), `${JSON.stringify(report, null, 2)}\n`);
  console.log(JSON.stringify({ ok: true, port, rows: report.rows.length, errors: report.errors.length }));
} finally {
  if (ws) ws.close();
  chrome.kill();
  fixture.close();
  for (let i = 0; i < 8; i += 1) {
    try {
      rmSync(profile, { recursive: true, force: true });
      break;
    } catch {
      await sleep(250);
    }
  }
}
