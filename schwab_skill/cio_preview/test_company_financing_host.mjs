/**
 * Host smoke for actual eight-name financing JSON. Ephemeral loopback only.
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
const OUT = join(R, "out", "company_financing_host");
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
const profile = join(R, "out", `qa_company_financing_host_profile_${Date.now()}`);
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

let ws;
const report = { port, rows: [], errors: [] };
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
  await ev("document.querySelector('[data-ob-company-financing]').click(); true");
  await until(() => ev("document.querySelector('.rcf-root')?.dataset.rcfSelected === 'AAPL' && document.getElementById('researchCompanyFinancingBody')?.innerText.includes('36.305 USD bn')"), "aapl actual");
  let text = await ev("document.getElementById('researchCompanyFinancingBody').innerText");
  assert.match(text, /80\.111 USD bn/);
  assert.match(text, /43\.806 USD bn/);
  assert.match(text, /112\.093 USD bn/);
  assert.match(text, /0\.714683/);
  assert.match(text, /2026FY annual closing instant/);
  assert.match(text, /interest-bearing debt/);
  assert.equal(text.includes("SYNTHETIC FIXTURE"), false);
  report.rows.push({ ticker: "AAPL", text: text.slice(0, 500) });

  await ev("document.querySelector('button[data-rcf-ticker=\"NVDA\"]').click(); true");
  await until(() => ev("document.querySelector('.rcf-root')?.dataset.rcfSelected === 'NVDA' && document.getElementById('researchCompanyFinancingBody')?.innerText.includes('29.089 USD bn')"), "nvda actual");
  text = await ev("document.getElementById('researchCompanyFinancingBody').innerText");
  assert.match(text, /32\.371 USD bn/);
  assert.match(text, /3\.282 USD bn/);
  assert.match(text, /266\.666 USD bn/);
  assert.match(text, /0\.121392/);
  report.rows.push({ ticker: "NVDA", text: text.slice(0, 500) });

  await ev("document.querySelector('button[data-rcf-ticker=\"CVX\"]').click(); true");
  await until(() => ev("document.querySelector('.rcf-root')?.dataset.rcfSelected === 'CVX' && document.getElementById('researchCompanyFinancingBody')?.innerText.includes('194.327 USD bn')"), "cvx actual");
  text = await ev("document.getElementById('researchCompanyFinancingBody').innerText");
  assert.match(text, /Unknown/);
  assert.match(text, /2025FY annual closing instant|2024FY annual closing instant/);
  report.rows.push({ ticker: "CVX", text: text.slice(0, 500) });

  await ev("document.querySelector('button[data-rcf-ticker=\"AMAT\"]').click(); true");
  await until(() => ev("document.querySelector('.rcf-root')?.dataset.rcfSelected === 'AMAT' && document.getElementById('researchCompanyFinancingBody')?.innerText.includes('7.239 USD bn')"), "amat actual");
  text = await ev("document.getElementById('researchCompanyFinancingBody').innerText");
  assert.match(text, /7\.732 USD bn/);
  assert.match(text, /26\.106 USD bn/);
  report.rows.push({ ticker: "AMAT", text: text.slice(0, 500) });

  await ev("document.querySelector('button[data-rcf-ticker=\"LRCX\"]').click(); true");
  await until(() => ev("document.querySelector('.rcf-root')?.dataset.rcfSelected === 'LRCX' && document.getElementById('researchCompanyFinancingBody')?.innerText.includes('7.437 USD bn')"), "lrcx actual");
  text = await ev("document.getElementById('researchCompanyFinancingBody').innerText");
  assert.match(text, /Unknown/);
  report.rows.push({ ticker: "LRCX", text: text.slice(0, 500) });

  await ev("document.querySelector('button[data-rcf-ticker=\"KLAC\"]').click(); true");
  await until(() => ev("document.querySelector('.rcf-root')?.dataset.rcfSelected === 'KLAC' && document.getElementById('researchCompanyFinancingBody')?.innerText.includes('5.723 USD bn')"), "klac actual");
  text = await ev("document.getElementById('researchCompanyFinancingBody').innerText");
  assert.match(text, /1\.532 USD bn/);
  report.rows.push({ ticker: "KLAC", text: text.slice(0, 500) });

  await ev("document.querySelector('button[data-rcf-ticker=\"ACMR\"]').click(); true");
  await until(() => ev("document.querySelector('.rcf-root')?.dataset.rcfSelected === 'ACMR' && document.getElementById('researchCompanyFinancingBody')?.innerText.includes('541.791 USD m')"), "acmr actual");
  text = await ev("document.getElementById('researchCompanyFinancingBody').innerText");
  assert.match(text, /Net cash/);
  assert.match(text, /884\.934 USD m/);
  report.rows.push({ ticker: "ACMR", text: text.slice(0, 500) });

  await ev("document.querySelector('button[data-rcf-ticker=\"AEHR\"]').click(); true");
  await until(() => ev("document.querySelector('.rcf-root')?.dataset.rcfSelected === 'AEHR' && document.getElementById('researchCompanyFinancingBody')?.innerText.includes('104.902 USD m')"), "aehr actual");
  text = await ev("document.getElementById('researchCompanyFinancingBody').innerText");
  assert.match(text, /Unknown/);
  report.rows.push({ ticker: "AEHR", text: text.slice(0, 500) });

  assert.equal(report.errors.length, 0, JSON.stringify(report.errors));
  writeFileSync(join(OUT, "host_report.json"), `${JSON.stringify(report, null, 2)}\n`);
  console.log("PASS company financing host", report.rows.length);
} finally {
  if (ws) ws.close();
  chrome.kill();
  fixture.close();
}
