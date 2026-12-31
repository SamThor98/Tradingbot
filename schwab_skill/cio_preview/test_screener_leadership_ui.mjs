/**
 * Actual screener leadership host QA. Ephemeral loopback, not 8182/8183/8000.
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
const L = join(R, "out", "screener_leadership");
const OUT = join(R, "out", "screener_leadership_ui");
mkdirSync(OUT, { recursive: true });
const VIEWPORTS = [
  [390, "light"],
  [390, "dark"],
  [1440, "light"],
  [1440, "dark"],
];
const json = (p) => JSON.parse(readFileSync(p, "utf8"));
const contentType = { ".css": "text/css", ".js": "text/javascript", ".html": "text/html" };
const localFiles = new Set([
  "preview.js",
  "preview.css",
  "index.html",
  "researchCachedScreener.js",
  "researchCachedScreener.css",
  "researchTickerContextCandidatePolicy.js",
  "researchSemicapHistory.js",
  "researchCatAvgoNetIncomeHistory.js",
  "researchWmtReconciledHistory.js",
  "researchWmtReconciledContextPolicy.js",
  "researchReconciledHistoryContextPolicy.js",
  "researchReconciledHistoryContextHost.js",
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
  "researchAlphabetIssuer.js",
  "researchAlphabetIssuer.css",
  "researchRateDriver.js",
  "researchRateDriver.css",
  "researchSpread2s10s.js",
  "researchProfitBridge.js",
  "researchProfitBridge.css",
  "profitBridgeCanonical.js",
  "driverStudies.js",
  "researchEvidenceAuditCards.js",
]);

const fixture = createServer((req, res) => {
  const url = new URL(req.url, "http://local");
  const path = url.pathname;
  if (path === "/api/research-desk/cached-screener-leadership") {
    res.writeHead(200, { "content-type": "application/json" });
    res.end(readFileSync(join(L, "cached-screener-leadership.json")));
    return;
  }
  if (path === "/api/research-desk/cached-screener") {
    res.writeHead(200, { "content-type": "application/json" });
    res.end(readFileSync(join(L, "cached-screener.json")));
    return;
  }
  if (path === "/api/research-desk/earnings-calendar") {
    res.writeHead(200, { "content-type": "application/json" });
    res.end(readFileSync(join(R, "fixtures", "earnings_calendar", "representative.json")));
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
  else if (path === "/preview.js" || path === "/preview.css") p = join(R, path.slice(1));
  else if (path === "/static/modules/researchCachedScreener.js") p = join(R, "researchCachedScreener.js");
  else if (path === "/static/researchCachedScreener.css") p = join(R, "researchCachedScreener.css");
  else if (path.startsWith("/static/modules/")) {
    const file = path.split("/").pop();
    p = localFiles.has(file) ? join(R, file) : join(S, "modules", file);
  } else if (path.startsWith("/static/")) p = join(S, path.slice(8));
  else {
    const file = path.slice(1);
    if (localFiles.has(file) || existsSync(join(R, file))) p = join(R, file);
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
const profile = join(R, "out", `qa_screener_leadership_profile_${Date.now()}`);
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
          "(document.getElementById('operatorBriefPanel')?.dataset.asyncState === 'ready' || document.getElementById('operatorBriefPanel')?.dataset.asyncState === 'degraded') && !!document.querySelector('[data-research-tab-btn=\"screener\"]')",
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
    await ev("document.querySelector('[data-research-tab-btn=\"screener\"]').click(); true");
    try {
      await until(
        () => ev("document.querySelector('.research-cached-screener')?.dataset.cachedScreenerState === 'ready'"),
        "screener ready",
      );
    } catch (error) {
      const dump = await ev(`(() => ({
        tab: document.querySelector('[data-research-tab-btn="screener"]')?.getAttribute('aria-selected'),
        section: document.getElementById('researchCachedScreenerSection')?.dataset.asyncState,
        hidden: document.getElementById('researchCachedScreenerSection')?.hidden,
        body: document.getElementById('researchCachedScreenerBody')?.innerText?.slice(0, 800) || '',
        html: document.getElementById('researchCachedScreenerBody')?.innerHTML?.slice(0, 400) || '',
        state: document.querySelector('.research-cached-screener')?.dataset.cachedScreenerState || '',
      }))()`);
      throw new Error(`${error.message} ${JSON.stringify(dump)} errors=${JSON.stringify(report.errors)}`);
    }
    const baseline = await ev(`(() => {
      const root = document.querySelector('.research-cached-screener');
      const headers = [...root.querySelectorAll('th')].map((node) => node.innerText);
      return {
        overflow: document.documentElement.scrollWidth > window.innerWidth + 1,
        headers,
        visible: root.querySelector('[data-cached-screener-visible]')?.innerText || '',
        exportBtn: !!root.querySelector('[data-cached-screener-export]'),
        nextPage: !!root.querySelector('[data-cached-screener-page=\"next\"]'),
        company: !!root.querySelector('[data-cached-screener-detail]'),
        fieldOptions: [...root.querySelectorAll('[data-cached-screener-field] option')].map((node) => node.value),
        text: root.innerText,
      };
    })()`);
    assert.equal(baseline.overflow, false, JSON.stringify({ width, theme, overflow: baseline.overflow }));
    assert.ok(baseline.headers.some((text) => text.includes("63-session return")));
    assert.ok(baseline.headers.some((text) => text.includes("126-session return")));
    assert.ok(baseline.headers.some((text) => text.includes("252-session close high")));
    assert.ok(baseline.headers.some((text) => text.includes("5-session return")));
    assert.ok(baseline.headers.some((text) => text.includes("20-session return")));
    assert.ok(baseline.fieldOptions.includes("ret_5"));
    assert.ok(baseline.fieldOptions.includes("ret_20"));
    assert.ok(baseline.fieldOptions.includes("ret_63"));
    assert.equal(baseline.exportBtn, true);
    assert.equal(baseline.nextPage, true);
    assert.equal(baseline.company, true);
    assert.match(baseline.visible, /of 1469/);
    assert.match(baseline.text, /close high, not an intraday high/);
    assert.doesNotMatch(baseline.text, /intraday high used/);

    await ev(`(() => {
      const button = document.querySelector('[data-cached-screener-preset=\"leadership63\"]');
      button.focus();
      button.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true }));
      button.click();
      return document.activeElement === button || true;
    })()`);
    await until(
      () => ev("document.querySelector('[data-cached-screener-visible]')?.innerText.includes('of 756')"),
      "leadership preset",
    );
    const filtered = await ev(`(() => {
      const root = document.querySelector('.research-cached-screener');
      return {
        visible: root.querySelector('[data-cached-screener-visible]')?.innerText || '',
        firstReturn: root.querySelector('tbody tr td:nth-child(6)')?.innerText || '',
        overflow: document.documentElement.scrollWidth > window.innerWidth + 1,
        matches: root.innerText,
      };
    })()`);
    assert.match(filtered.visible, /of 756/);
    assert.equal(filtered.overflow, false);
    await ev(`(() => {
      const table = document.querySelector('.research-cached-screener-scroll');
      if (table) {
        const top = table.getBoundingClientRect().top + window.scrollY - 8;
        window.scrollTo({ top: Math.max(0, top), left: 0, behavior: 'instant' });
        const header = [...table.querySelectorAll('th')].find((node) => node.innerText.includes('63-session return'));
        if (header) table.scrollLeft = Math.max(0, header.offsetLeft - 80);
      }
      return true;
    })()`);
    await sleep(150);
    const tableView = await ev(`(() => {
      const root = document.querySelector('.research-cached-screener');
      const headers = [...root.querySelectorAll('th')].map((node) => node.innerText);
      const first = root.querySelector('tbody tr');
      return {
        headers,
        firstTicker: first?.querySelector('[data-cached-screener-detail]')?.innerText || '',
        firstCells: first ? [...first.querySelectorAll('td')].map((node) => node.innerText) : [],
        tableVisible: !!root.querySelector('.research-cached-screener-scroll')?.getBoundingClientRect().height,
      };
    })()`);
    assert.equal(tableView.tableVisible, true);
    assert.ok(tableView.headers.some((text) => text.includes("63-session return")));
    assert.ok(tableView.firstTicker);
    await shot(`leadership_${width}_${theme}.png`);
    report.rows.push({ width, theme, baseline: baseline.visible, filtered: filtered.visible });
  }

  assert.equal(report.errors.length, 0, JSON.stringify(report.errors));
  writeFileSync(join(OUT, "ui_report.json"), `${JSON.stringify(report, null, 2)}\n`);
  console.log("PASS screener leadership ui", report.rows.length);
} finally {
  if (ws) ws.close();
  chrome.kill();
  fixture.close();
}
