import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { createServer } from "node:http";
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { extname, join } from "node:path";
import { fileURLToPath } from "node:url";

const R = fileURLToPath(new URL(".", import.meta.url));
const S = "D:/TradingBot/schwab_skill/webapp/static";
const ASGI = join(R, "out", "acceptance_asgi");
const OUT = join(R, "out", "operator_final");
mkdirSync(OUT, { recursive: true });
const INDEX = JSON.parse(readFileSync(join(ASGI, "index.json"), "utf8"));
const contentType = { ".css": "text/css", ".js": "text/javascript", ".html": "text/html" };
const localModule = new Set([
  "researchTickerContextCandidatePolicy.js", "researchSemicapHistory.js", "researchCatAvgoNetIncomeHistory.js",
  "researchWmtReconciledHistory.js", "researchWmtReconciledContextPolicy.js", "researchReconciledHistoryContextPolicy.js",
  "researchReconciledHistoryContextHost.js", "researchCatAvgoNetIncomeHistory.css", "researchWmtReconciledHistory.css",
  "researchReconciledHistoryContextHost.css", "researchOperatorNavigation.js", "researchOperatorNavigation.css",
  "researchAlphaDisposition.js", "researchAlphaDisposition.css", "operatorBrief.js", "operatorBrief.css",
  "operatorBriefContract.js", "researchSourceCoverage.js", "researchEarningsCalendar.js", "researchEarningsCalendar.css",
  "researchCompanyFinancing.js", "researchCompanyFinancing.css",
]);
const listed = new Set(
  [...readFileSync(join(R, "preview_app.py"), "utf8").matchAll(/^\s*"([^"]+)": (?:STATIC_DIR|PREVIEW_ROOT)/gm)].map((m) => m[1]),
);

function dumpFor(url) {
  const key = `${url.pathname}${url.search}`;
  const exact = INDEX.urls[key] || INDEX.ui_urls?.[key]?.file;
  if (exact) return join(ASGI, exact);
  const stem = url.pathname.split("/").pop();
  const query = url.search.startsWith("?") ? url.search.slice(1) : "";
  const named = query ? `${stem}__${query}.json` : `${stem}.json`;
  return existsSync(join(ASGI, named)) ? join(ASGI, named) : null;
}

const fixture = createServer((req, res) => {
  const url = new URL(req.url, "http://local");
  const path = url.pathname;
  if (path.startsWith("/api/research-desk/")) {
    const file = dumpFor(url);
    res.writeHead(200, { "content-type": "application/json" });
    res.end(file ? readFileSync(file) : JSON.stringify({ ok: false, error: "dump missing" }));
    return;
  }
  let p = null;
  if (path === "/" || path === "/index.html") p = join(R, "index.html");
  else if (
    listed.has(path) ||
    ["/preview.js", "/preview.css", "/researchOperatorNavigation.css", "/researchOperatorNavigation.js", "/operatorBrief.js", "/operatorBrief.css", "/operatorBriefContract.js", "/researchEarningsCalendar.js", "/researchEarningsCalendar.css", "/researchCompanyFinancing.js", "/researchCompanyFinancing.css"].includes(path)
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
const profile = join(R, "out", `qa_financing_390_${Date.now()}`);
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
    await sleep(80);
  }
  throw new Error(`${msg} ${String(last)}`);
}

let ws;
try {
  const dbg = await until(() => {
    const p = join(profile, "DevToolsActivePort");
    return existsSync(p) && Number(readFileSync(p, "utf8").split(/\r?\n/)[0]);
  }, "chrome debug port");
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
  const proof = {};
  for (const theme of ["light", "dark"]) {
    await send("Emulation.setDeviceMetricsOverride", { width: 390, height: 844, deviceScaleFactor: 1, mobile: true });
    await send("Page.navigate", { url: `http://127.0.0.1:${port}/` });
    await until(
      () =>
        ev(
          "(document.getElementById('operatorBriefPanel')?.dataset.asyncState === 'ready' || document.getElementById('operatorBriefPanel')?.dataset.asyncState === 'degraded') && !!document.querySelector('[data-ob-company-financing]')",
        ),
      "brief",
    );
    await ev(
      `document.getElementById('cioPreviewThemeSelect').value=${JSON.stringify(theme)};document.getElementById('cioPreviewThemeSelect').dispatchEvent(new Event('change'));true`,
    );
    await until(() => ev(`document.body.dataset.colorTheme === ${JSON.stringify(theme)}`), "theme");
    await ev("document.getElementById('cioOperatorFinancingOpen').click(); true");
    await until(() => ev("document.getElementById('researchCompanyFinancingBody')?.innerText.includes('80.111 USD bn')"), "aapl");
    await ev("document.querySelector('[data-rcf-net]')?.scrollIntoView({block:'center'}); true");
    await sleep(120);
    const text = await ev("document.querySelector('[data-rcf-net]')?.innerText || ''");
    const table = await ev("getComputedStyle(document.querySelector('.rcf-table-wrap, .table-wrap, [class*=table-wrap]') || document.body).overflowX");
    proof[theme] = { signed: text, tableOverflowX: table };
    const img = await send("Page.captureScreenshot", { format: "png", captureBeyondViewport: false });
    writeFileSync(join(OUT, `financing_aapl_390_${theme}_signed.png`), Buffer.from(img.data, "base64"));
  }
  writeFileSync(join(OUT, "financing_390_signed.json"), `${JSON.stringify(proof, null, 2)}\n`);
  console.log(JSON.stringify(proof));
} finally {
  if (ws) ws.close();
  chrome.kill();
  fixture.close();
}
