/**
 * Keyboard return from the non-tab Company Financing panel.
 * Ephemeral loopback, not 8182/8183/8000. Synthetic financing fixture only.
 */

import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { createServer } from "node:http";
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { extname, join } from "node:path";
import { fileURLToPath } from "node:url";

const R = fileURLToPath(new URL(".", import.meta.url));
const S = "D:/TradingBot/schwab_skill/webapp/static";
const F = join(R, "out", "combined_asgi");
const CAL = join(R, "fixtures", "earnings_calendar", "representative.json");
const OUT = join(R, "out", "company_financing_nav");
mkdirSync(OUT, { recursive: true });

const json = (p) => JSON.parse(readFileSync(p, "utf8"));
const contentType = { ".css": "text/css", ".js": "text/javascript", ".html": "text/html" };
const localModule = new Set([
  "researchTickerContextCandidatePolicy.js",
  "researchSemicapHistory.js",
  "researchCatAvgoNetIncomeHistory.js",
  "researchWmtReconciledHistory.js",
  "researchWmtReconciledContextPolicy.js",
  "researchReconciledHistoryContextPolicy.js",
  "researchReconciledHistoryContextHost.js",
  "researchCatAvgoNetIncomeHistory.css",
  "researchWmtReconciledHistory.css",
  "researchReconciledHistoryContextHost.css",
  "researchOperatorNavigation.js",
  "researchOperatorNavigation.css",
  "researchAlphaDisposition.js",
  "researchAlphaDisposition.css",
  "operatorBrief.js",
  "operatorBrief.css",
  "operatorBriefContract.js",
  "researchSourceCoverage.js",
  "researchEarningsCalendar.js",
  "researchEarningsCalendar.css",
  "researchCompanyFinancing.js",
  "researchCompanyFinancing.css",
]);
const listed = new Set(
  [...readFileSync(join(R, "preview_app.py"), "utf8").matchAll(/^\s*"([^"]+)": (?:STATIC_DIR|PREVIEW_ROOT)/gm)].map((m) => m[1]),
);

const fixture = createServer((req, res) => {
  const url = new URL(req.url, "http://local");
  const path = url.pathname;
  if (path === "/api/research-desk/earnings-calendar") {
    res.writeHead(200, { "content-type": "application/json" });
    res.end(readFileSync(CAL));
    return;
  }
  if (path === "/api/research-desk/company-financing") {
    const ticker = (url.searchParams.get("ticker") || "AAPL").toUpperCase();
    const name = ["AAPL", "NVDA", "CVX", "AMAT", "LRCX", "KLAC", "ACMR", "AEHR"].includes(ticker) ? ticker : "AAPL";
    res.writeHead(200, { "content-type": "application/json" });
    res.end(readFileSync(join(R, "out", `company-financing-${name}.json`)));
    return;
  }
  if (path === "/api/research-desk/alphabet-profit-bridge") {
    const ticker = (url.searchParams.get("ticker") || "GOOG").toUpperCase();
    res.writeHead(200, { "content-type": "application/json" });
    res.end(readFileSync(join(R, "out", "profit_bridge", `alphabet-profit-bridge-${ticker}.json`)));
    return;
  }
  if (path === "/api/research-desk/company-profit-bridge") {
    const ticker = (url.searchParams.get("ticker") || "AAPL").toUpperCase();
    res.writeHead(200, { "content-type": "application/json" });
    res.end(readFileSync(join(R, "out", "company_profit_bridge", `company-profit-bridge-${ticker}.json`)));
    return;
  }
  if (path.startsWith("/api/research-desk/")) {
    const stem = path.split("/").pop();
    const file = join(F, `${stem}.json`);
    const payload = existsSync(file) ? json(file) : { ok: false, error: "fixture unavailable" };
    res.writeHead(200, { "content-type": "application/json" });
    res.end(JSON.stringify(payload));
    return;
  }
  let p = null;
  if (path === "/" || path === "/index.html") p = join(R, "index.html");
  else if (
    listed.has(path) ||
    path === "/preview.js" ||
    path === "/preview.css" ||
    path === "/researchOperatorNavigation.css" ||
    path === "/researchOperatorNavigation.js" ||
    path === "/operatorBrief.js" ||
    path === "/operatorBrief.css" ||
    path === "/operatorBriefContract.js" ||
    path === "/researchEarningsCalendar.js" ||
    path === "/researchEarningsCalendar.css" ||
    path === "/researchCompanyFinancing.js" ||
    path === "/researchCompanyFinancing.css"
  ) {
    const file = path.split("/").pop();
    p = localModule.has(file) || !path.startsWith("/static/") ? join(R, file) : join(S, path.slice(8));
  } else if (path.startsWith("/static/")) p = join(S, path.slice(8));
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
const profile = join(R, "out", `qa_company_financing_nav_profile_${Date.now()}`);
mkdirSync(profile);
const chrome = spawn(
  "C:/Program Files/Google/Chrome/Application/chrome.exe",
  ["--headless=new", "--disable-gpu", "--disable-background-networking", "--disable-sync", "--no-first-run", "--remote-debugging-port=0", `--user-data-dir=${profile}`, "about:blank"],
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
async function dump(ev, label) {
  const state = await ev(`(() => ({
    heading: document.getElementById('researchCompanyFinancingHeading')?.textContent || null,
    body: document.getElementById('researchCompanyFinancingBody')?.innerText?.slice(0, 800) || null,
    hidden: document.getElementById('researchCompanyFinancingSection')?.hidden ?? null,
    focus: document.activeElement?.outerHTML?.slice(0, 180) || null,
    briefBtn: !!document.querySelector('[data-ob-company-financing]'),
    overlay: document.body.dataset.operatorOverlay || null,
  }))()`);
  throw new Error(`${label} ${JSON.stringify(state)}`);
}

let ws;
const report = { port, steps: [], errors: [] };
try {
  const dbg = await until(() => {
    const p = join(profile, "DevToolsActivePort");
    return existsSync(p) && Number(readFileSync(p, "utf8").split(/\r?\n/)[0]);
  }, "chrome debug port");
  assert(![8182, 8183, 8000].includes(dbg));
  const targets = await until(async () => {
    const response = await fetch(`http://127.0.0.1:${dbg}/json/list`);
    return response.ok && (await response.json());
  }, "CDP targets");
  ws = new WebSocket(targets.find((row) => row.type === "page").webSocketDebuggerUrl);
  await new Promise((resolve, reject) => {
    ws.onopen = resolve;
    ws.onerror = reject;
  });
  const pending = new Map();
  let id = 0;
  ws.onmessage = (event) => {
    const message = JSON.parse(event.data);
    if (message.id && pending.has(message.id)) {
      const [resolve, reject] = pending.get(message.id);
      pending.delete(message.id);
      if (message.error) reject(Error(JSON.stringify(message.error)));
      else resolve(message.result);
    }
    if (message.method === "Runtime.exceptionThrown") report.errors.push(message.params.exceptionDetails.text);
  };
  const send = (method, params = {}) =>
    new Promise((resolve, reject) => {
      const next = ++id;
      pending.set(next, [resolve, reject]);
      ws.send(JSON.stringify({ id: next, method, params }));
    });
  const ev = async (expression) => {
    const result = await send("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true });
    if (result.exceptionDetails) throw Error(JSON.stringify(result.exceptionDetails));
    return result.result.value;
  };
  const key = async (name, extras = {}) => {
    const enter = name === "Enter" ? { code: "Enter", windowsVirtualKeyCode: 13, nativeVirtualKeyCode: 13, text: "\r" } : {};
    await send("Input.dispatchKeyEvent", { type: "keyDown", key: name, ...enter, ...extras });
    await send("Input.dispatchKeyEvent", { type: "keyUp", key: name, ...enter, ...extras });
  };
  const chord = async (name, modifiers) => {
    await send("Input.dispatchKeyEvent", { type: "keyDown", key: name, modifiers, windowsVirtualKeyCode: name.toUpperCase().charCodeAt(0) });
    await send("Input.dispatchKeyEvent", { type: "keyUp", key: name, modifiers, windowsVirtualKeyCode: name.toUpperCase().charCodeAt(0) });
  };

  await send("Page.enable");
  await send("Runtime.enable");
  await send("Emulation.setDeviceMetricsOverride", { width: 1440, height: 980, deviceScaleFactor: 1, mobile: false });
  await send("Page.navigate", { url: `http://127.0.0.1:${port}/` });
  await until(
    () =>
      ev(
        "(document.getElementById('operatorBriefPanel')?.dataset.asyncState === 'ready' || document.getElementById('operatorBriefPanel')?.dataset.asyncState === 'degraded') && !!document.querySelector('[data-ob-company-financing]')",
      ),
    "brief",
  );
  await sleep(400);

  const openState = async () =>
    ev(`(() => {
      const tabs = [...document.querySelectorAll('#researchTabNav [data-research-tab-btn]')];
      return {
        financingHidden: document.getElementById('researchCompanyFinancingSection')?.hidden === true,
        briefHidden: document.getElementById('operatorBriefPanel')?.hidden === true,
        companyHidden: document.getElementById('researchCompanyOperatingHistorySection')?.hidden === true,
        selected: tabs.filter((btn) => btn.getAttribute('aria-selected') === 'true').map((btn) => btn.getAttribute('data-research-tab-btn')),
        tabCount: tabs.length,
        tabIndexes: tabs.map((btn) => btn.tabIndex),
        focus: document.activeElement?.id || document.activeElement?.getAttribute('data-ob-focus') || document.activeElement?.getAttribute('data-company-financing-open') || document.activeElement?.getAttribute('data-research-tab-btn') || document.activeElement?.tagName,
        focusTag: document.activeElement?.tagName || null,
        url: location.pathname + location.search,
        status: document.getElementById('cioOperatorStatus')?.textContent || '',
        heading: document.getElementById('researchCompanyFinancingHeading')?.textContent || '',
        ticker: document.querySelector('.rcf-root')?.dataset.rcfSelected || '',
        body: document.getElementById('researchCompanyFinancingBody')?.innerText?.slice(0, 700) || '',
      };
    })()`);

  await ev("document.querySelector('[data-ob-company-financing]').focus(); true");
  await key("Enter");
  try {
    await until(() => ev("document.getElementById('researchCompanyFinancingHeading')?.textContent === 'Company financing' && document.activeElement?.id === 'researchCompanyFinancingHeading'"), "brief open");
  } catch (error) {
    await dump(ev, String(error));
  }
  let state = await openState();
  assert.equal(state.financingHidden, false);
  assert.equal(state.briefHidden, true);
  assert.deepEqual(state.selected, ["brief"]);
  assert.equal(state.tabCount, 11);
  assert.equal(state.tabIndexes.includes(0), true);
  assert.equal(state.tabIndexes.every((value) => value === -1), false);
  assert.equal(state.url.includes("financing"), false);
  assert.match(state.body, /36\.305 USD bn/);
  assert.match(await ev("document.getElementById('researchCompanyFinancingBody')?.innerText || ''"), /2026FY annual closing instant/);
  report.steps.push({ from: "brief", open: state });
  await key("Escape");
  await until(() => ev("document.getElementById('operatorBriefPanel')?.hidden === false"), "brief return");
  try {
    await until(() => ev("document.activeElement?.getAttribute('data-ob-company-financing') === 'true' && document.activeElement?.tagName !== 'BODY'"), "brief focus restore");
  } catch (error) {
    await dump(ev, String(error));
  }
  state = await openState();
  assert.equal(state.financingHidden, true);
  assert.deepEqual(state.selected, ["brief"]);
  assert.equal(state.url === "/" || state.url === "", true);
  assert.notEqual(state.focus, "BODY");
  assert.notEqual(state.focusTag, "BODY");
  assert.equal(state.focus, "company-financing");
  report.steps.push({ from: "brief", closed: state });

  await ev("document.querySelector('[data-ob-company-financing]').focus(); true");
  await key("Enter");
  await until(() => ev("document.getElementById('researchCompanyFinancingHeading')?.textContent === 'Company financing'"), "brief reopen");
  await until(() => ev("document.activeElement?.id === 'researchCompanyFinancingHeading'"), "brief reopen focus");
  await ev("document.querySelector('[data-rcf-return]').focus(); true");
  await key("Enter");
  await until(() => ev("document.getElementById('operatorBriefPanel')?.hidden === false"), "brief return button");
  try {
    await until(() => ev("document.activeElement?.getAttribute('data-ob-company-financing') === 'true' && document.activeElement?.tagName !== 'BODY'"), "brief return focus restore");
  } catch (error) {
    await dump(ev, String(error));
  }
  state = await openState();
  assert.equal(state.financingHidden, true);
  assert.notEqual(state.focus, "BODY");
  assert.notEqual(state.focusTag, "BODY");
  assert.equal(state.focus, "company-financing");
  report.steps.push({ from: "brief-return-button", closed: state });

  await ev("document.getElementById('cioOperatorPaletteOpen').focus(); true");
  await chord("k", 2);
  await until(() => ev("!!document.getElementById('cioOperatorPaletteQuery')"), "palette");
  await ev("document.getElementById('cioOperatorPaletteQuery').focus(); true");
  await send("Input.insertText", { text: "Company Financing" });
  await ev("document.getElementById('cioOperatorPaletteQuery').dispatchEvent(new Event('input', { bubbles: true })); true");
  await until(() => ev("[...document.querySelectorAll('[data-operator-command]')].some((node) => node.textContent.includes('Open Company Financing'))"), "palette command");
  await key("Enter");
  await until(() => ev("document.getElementById('researchCompanyFinancingHeading')?.textContent === 'Company financing' && document.activeElement?.id === 'researchCompanyFinancingHeading'"), "palette open");
  state = await openState();
  assert.equal(state.financingHidden, false);
  assert.equal(state.tabIndexes.every((value) => value === -1), false);
  assert.equal(state.url.includes("financing"), false);
  report.steps.push({ from: "palette", open: state });
  await key("Escape");
  await until(() => ev("document.getElementById('researchCompanyFinancingSection')?.hidden === true"), "palette return");
  try {
    await until(() => ev("document.activeElement?.id === 'cioOperatorPaletteOpen' || document.activeElement?.getAttribute('data-research-tab-btn') === 'brief'"), "palette focus restore");
  } catch (error) {
    await dump(ev, String(error));
  }
  state = await openState();
  assert.equal(state.financingHidden, true);
  assert.deepEqual(state.selected, ["brief"]);
  assert.equal(state.url === "/" || state.url === "", true);
  assert.notEqual(state.focus, "BODY");
  assert.notEqual(state.focusTag, "BODY");
  assert.notEqual(state.focus, "researchCompanyFinancingHeading");
  assert.equal(state.focus === "cioOperatorPaletteOpen" || state.focus === "brief", true);
  report.steps.push({ from: "palette", closed: state });

  await ev("document.getElementById('cioPreviewTabCompanyHistory').focus(); true");
  await key("Enter");
  await until(() => ev("document.getElementById('researchCompanyOperatingHistorySection')?.hidden === false"), "company history");
  await until(() => ev("!!document.querySelector('[data-company-financing-open]')"), "company financing button");
  await ev("document.querySelector('[data-company-history-ticker=\"NVDA\"]').click(); true");
  await until(() => ev("document.querySelector('[data-company-history-ticker=\"NVDA\"]')?.getAttribute('aria-pressed') === 'true'"), "nvda selected");
  await ev("document.querySelector('[data-company-financing-open]').focus(); true");
  await key("Enter");
  await until(() => ev("document.getElementById('researchCompanyFinancingHeading')?.textContent === 'Company financing' && document.querySelector('.rcf-root')?.dataset.rcfSelected === 'NVDA' && document.activeElement?.id === 'researchCompanyFinancingHeading'"), "company open nvda");
  state = await openState();
  assert.equal(state.financingHidden, false);
  assert.equal(state.companyHidden, true);
  assert.deepEqual(state.selected, ["company-history"]);
  assert.equal(state.ticker, "NVDA");
  assert.match(state.url, /tab=company-history/);
  assert.equal(state.url.includes("financing"), false);
  assert.match(state.body, /29\.089 USD bn/);
  assert.match(await ev("document.getElementById('researchCompanyFinancingBody')?.innerText || ''"), /2026FY annual closing instant|2025FY annual closing instant/);
  report.steps.push({ from: "company-history", open: state });
  await key("Escape");
  await until(() => ev("document.getElementById('researchCompanyOperatingHistorySection')?.hidden === false"), "company return");
  try {
    await until(() => ev("document.activeElement?.getAttribute('data-company-financing-open') === 'true' && document.activeElement?.tagName !== 'BODY'"), "company focus restore");
  } catch (error) {
    await dump(ev, String(error));
  }
  state = await openState();
  assert.equal(state.financingHidden, true);
  assert.deepEqual(state.selected, ["company-history"]);
  assert.match(state.url, /tab=company-history/);
  assert.notEqual(state.focus, "BODY");
  assert.notEqual(state.focusTag, "BODY");
  assert.equal(state.focus, "true");
  report.steps.push({ from: "company-history", closed: state });

  await ev("document.querySelector('[data-company-history-ticker=\"AMAT\"]').click(); true");
  await until(() => ev("document.querySelector('[data-company-history-ticker=\"AMAT\"]')?.getAttribute('aria-pressed') === 'true'"), "amat selected");
  await ev("document.querySelector('[data-company-financing-open]').focus(); true");
  await key("Enter");
  await until(() => ev("document.getElementById('researchCompanyFinancingHeading')?.textContent === 'Company financing' && document.querySelector('.rcf-root')?.dataset.rcfSelected === 'AMAT' && document.activeElement?.id === 'researchCompanyFinancingHeading'"), "company open amat");
  state = await openState();
  assert.equal(state.financingHidden, false);
  assert.equal(state.ticker, "AMAT");
  assert.match(state.url, /tab=company-history/);
  assert.equal(state.url.includes("financing"), false);
  assert.match(await ev("document.getElementById('researchCompanyFinancingBody')?.innerText || ''"), /7\.239 USD bn/);
  report.steps.push({ from: "company-history-amat", open: state });
  await key("Escape");
  await until(() => ev("document.getElementById('researchCompanyOperatingHistorySection')?.hidden === false"), "amat return");
  try {
    await until(() => ev("document.activeElement?.getAttribute('data-company-financing-open') === 'true' && document.activeElement?.tagName !== 'BODY'"), "amat focus restore");
  } catch (error) {
    await dump(ev, String(error));
  }
  state = await openState();
  assert.equal(state.financingHidden, true);
  assert.notEqual(state.focusTag, "BODY");
  report.steps.push({ from: "company-history-amat", closed: state });

  assert.equal(report.errors.length, 0, JSON.stringify(report.errors));
  writeFileSync(join(OUT, "nav_report.json"), `${JSON.stringify(report, null, 2)}\n`);
  console.log("PASS company financing nav", report.steps.length);
} finally {
  if (ws) ws.close();
  chrome.kill();
  fixture.close();
}
