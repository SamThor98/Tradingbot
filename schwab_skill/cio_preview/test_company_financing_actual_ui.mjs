/**
 * Actual eight-name financing visual QA. Ephemeral loopback, not 8182/8183/8000.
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
const OUT = join(R, "out", "company_financing_actual_ui");
mkdirSync(OUT, { recursive: true });
const TICKERS = ["AAPL", "NVDA", "CVX", "AMAT", "LRCX", "KLAC", "ACMR", "AEHR"];
const VIEWPORTS = [
  [390, "light"],
  [390, "dark"],
  [768, "light"],
  [768, "dark"],
  [1440, "light"],
  [1440, "dark"],
];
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
    const name = TICKERS.includes(ticker) ? ticker : "AAPL";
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
const profile = join(R, "out", `qa_company_financing_actual_ui_profile_${Date.now()}`);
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
  const shot = async (name) => {
    const img = await send("Page.captureScreenshot", { format: "png", captureBeyondViewport: false });
    writeFileSync(join(OUT, name), Buffer.from(img.data, "base64"));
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
          "(document.getElementById('operatorBriefPanel')?.dataset.asyncState === 'ready' || document.getElementById('operatorBriefPanel')?.dataset.asyncState === 'degraded') && !!document.querySelector('[data-ob-company-financing]')",
        ),
      "brief",
    );
    await ev(`document.documentElement.dataset.colorTheme=${JSON.stringify(theme)}; document.body.dataset.colorTheme=${JSON.stringify(theme)}; true`);
    await ev("document.querySelector('[data-ob-company-financing]').click(); true");
    await until(() => ev("document.querySelector('.rcf-root')?.dataset.rcfSelected === 'AAPL' && document.getElementById('researchCompanyFinancingBody')?.innerText.includes('36.305 USD bn')"), "aapl actual");
    const stats = await ev(`(() => {
      const root = document.querySelector('.rcf-root');
      const text = root ? root.innerText : '';
      return {
        innerWidth: window.innerWidth,
        theme: document.body.dataset.colorTheme,
        overflow: document.documentElement.scrollWidth > window.innerWidth + 1,
        text,
        heading: document.getElementById('researchCompanyFinancingHeading')?.textContent || '',
        tabs: document.querySelectorAll('#researchTabNav [data-research-tab-btn]').length,
      };
    })()`);
    assert.equal(stats.innerWidth, width);
    assert.equal(stats.theme, theme);
    assert.equal(stats.overflow, false, JSON.stringify({ width, theme, overflow: stats.overflow }));
    assert.equal(stats.heading, "Company financing");
    assert.equal(stats.tabs, 11);
    assert.match(stats.text, /36\.305 USD bn/);
    assert.match(stats.text, /2026FY annual closing instant/);
    assert.equal(stats.text.includes("SYNTHETIC FIXTURE"), false);
    await shot(`actual_aapl_${width}_${theme}.png`);
    await ev("document.querySelector('button[data-rcf-ticker=\"ACMR\"]').click(); true");
    await until(() => ev("document.querySelector('.rcf-root')?.dataset.rcfSelected === 'ACMR' && document.getElementById('researchCompanyFinancingBody')?.innerText.includes('541.791 USD m')"), "acmr actual");
    const acmr = await ev("document.getElementById('researchCompanyFinancingBody').innerText");
    assert.match(acmr, /Net cash/);
    await shot(`actual_acmr_${width}_${theme}.png`);
    report.rows.push({ width, theme, aapl: stats.text.slice(0, 240), acmr: acmr.slice(0, 240) });
  }

  assert.equal(report.errors.length, 0, JSON.stringify(report.errors));
  writeFileSync(join(OUT, "actual_ui_report.json"), `${JSON.stringify(report, null, 2)}\n`);
  console.log("PASS company financing actual ui", report.rows.length);
} finally {
  if (ws) ws.close();
  chrome.kill();
  fixture.close();
}
