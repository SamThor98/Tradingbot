/**
 * Actual consolidated host visual QA. Ephemeral loopback, not 8182/8183/8000.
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
const OUT = join(R, "out", "consolidated_ui");
mkdirSync(OUT, { recursive: true });
const VIEWPORTS = [
  [390, "light"],
  [390, "dark"],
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
  "researchAlphabetIssuer.js",
  "researchAlphabetIssuer.css",
  "researchRateDriver.js",
  "researchRateDriver.css",
  "researchSpread2s10s.js",
  "researchProfitBridge.js",
  "researchProfitBridge.css",
  "profitBridgeCanonical.js",
  "companyProfitBridgeCanonical.js",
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
    res.writeHead(200, { "content-type": "application/json" });
    res.end(readFileSync(join(R, "out", `company-financing-${ticker}.json`)));
    return;
  }
  if (
    path === "/api/research-desk/alphabet-issuer-operating-history" ||
    path === "/api/research-desk/alphabet-issuer-financing"
  ) {
    const ticker = (url.searchParams.get("ticker") || "").toUpperCase();
    res.writeHead(200, { "content-type": "application/json" });
    res.end(readFileSync(join(R, "out", "alphabet_mount", `alphabet-issuer-${ticker}.json`)));
    return;
  }
  if (path === "/api/research-desk/rate-driver") {
    res.writeHead(200, { "content-type": "application/json" });
    res.end(readFileSync(join(R, "out", "consolidated", "rate-driver.json")));
    return;
  }
  if (path === "/api/research-desk/spread-2s10s") {
    res.writeHead(200, { "content-type": "application/json" });
    res.end(readFileSync(join(R, "out", "consolidated", "spread-2s10s.json")));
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
    path === "/researchRateDriver.js" ||
    path === "/researchRateDriver.css" ||
    path === "/researchSpread2s10s.js" ||
    path === "/researchAlphabetIssuer.js" ||
    path === "/researchAlphabetIssuer.css" ||
    path === "/researchProfitBridge.js" ||
    path === "/researchProfitBridge.css" ||
    path === "/profitBridgeCanonical.js" ||
    path === "/companyProfitBridgeCanonical.js"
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
const profile = join(R, "out", `qa_consolidated_profile_${Date.now()}`);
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
          "(document.getElementById('operatorBriefPanel')?.dataset.asyncState === 'ready' || document.getElementById('operatorBriefPanel')?.dataset.asyncState === 'degraded') && !!document.querySelector('[data-research-tab-btn=\"drivers\"]')",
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

    await ev("document.querySelector('[data-research-tab-btn=\"company-history\"]').click(); true");
    await until(
      () => ev("!!document.querySelector('#researchCompanyOperatingHistoryBody [data-alphabet-issuer-open=\"GOOG\"]')"),
      "company history",
    );
    await ev("document.querySelector('#researchCompanyOperatingHistoryBody [data-alphabet-issuer-open=\"GOOG\"]').click(); true");
    await until(
      () => ev("document.querySelector('#researchAlphabetIssuerBody .rcf-root')?.dataset.alphabetSelected === 'GOOG' && document.getElementById('researchAlphabetIssuerBody')?.innerText.includes('113.828 USD bn')"),
      "goog candidate",
    );
    await ev("document.querySelector('button[data-alphabet-ticker=\"GOOGL\"]').click(); true");
    await until(
      () => ev("document.querySelector('#researchAlphabetIssuerBody .rcf-root')?.dataset.alphabetClass === 'Class A'"),
      "googl candidate",
    );
    const alphabet = await ev("document.getElementById('researchAlphabetIssuerBody').innerText");
    assert.match(alphabet, /Alphabet Class A/);
    assert.match(alphabet, /113\.828 USD bn/);
    await ev("document.querySelector('[data-alphabet-return]').click(); true");
    await until(() => ev("document.getElementById('researchAlphabetIssuerSection')?.hidden === true"), "alphabet return");

    await ev("document.querySelector('[data-research-tab-btn=\"drivers\"]').click(); true");
    await until(
      () => ev("document.querySelector('#researchRateDriverHost .rrd-root')?.dataset.rateDriverStatus === 'ok' && document.getElementById('researchRateDriverHost')?.innerText.includes('Ordinary 95% t interval') && document.getElementById('researchDriverStudiesSection')?.getAttribute('data-async-state') === 'success' && document.getElementById('researchDriverStudiesBody')?.innerText.includes('Measured driver exposures')"),
      "rate driver",
    );
    await until(async () => {
      await ev(`(() => {
        const table = document.querySelector('#researchRateDriverHost .rrd-table-wrap') || document.getElementById('researchRateDriverHost');
        const top = table.getBoundingClientRect().top + window.scrollY - 12;
        window.scrollTo({ top: Math.max(0, top), left: 0, behavior: "instant" });
        return true;
      })()`);
      await sleep(150);
      return ev(`(() => {
        const box = document.querySelector('#researchRateDriverHost .rrd-table-wrap')?.getBoundingClientRect();
        return !!box && box.top >= 0 && box.top < window.innerHeight - 80 && box.bottom > 80;
      })()`);
    }, "rate driver in view");
    const drivers = await ev(`(() => {
      const root = document.querySelector('#researchRateDriverHost .rrd-root');
      const wrap = document.querySelector('#researchRateDriverHost .rrd-table-wrap');
      const box = wrap ? wrap.getBoundingClientRect() : { top: -1, bottom: -1 };
      return {
        innerWidth: window.innerWidth,
        overflow: document.documentElement.scrollWidth > window.innerWidth + 1,
        text: root ? root.innerText : '',
        tabindex: wrap?.getAttribute('tabindex') || '',
        status: root?.dataset.rateDriverStatus || '',
        inView: box.top >= 0 && box.top < window.innerHeight && box.bottom > 0,
      };
    })()`);
    assert.equal(drivers.inView, true, JSON.stringify({ width, theme, inView: drivers.inView }));
    assert.equal(drivers.innerWidth, width);
    assert.equal(drivers.overflow, false, JSON.stringify({ width, theme, overflow: drivers.overflow }));
    assert.equal(drivers.status, "ok");
    assert.equal(drivers.tabindex, "0");
    assert.match(drivers.text, /AAPL/);
    assert.match(drivers.text, /WMT/);
    assert.match(drivers.text, /Not HAC/);
    assert.match(drivers.text, /Not multiple-test adjusted/);
    assert.match(drivers.text, /22\/28/);
    await shot(`drivers_${width}_${theme}.png`);

    await ev("document.querySelector('[data-research-tab-btn=\"terrain\"]').click(); true");
    await until(
      () => ev("document.querySelector('[data-spread-2s10s=\"ok\"]')?.innerText.includes('+19 bp')"),
      "spread card",
    );
    await until(async () => {
      await ev(`(() => {
        const card = document.querySelector('[data-spread-2s10s]');
        const top = card.getBoundingClientRect().top + window.scrollY - 12;
        window.scrollTo({ top: Math.max(0, top), left: 0, behavior: "instant" });
        return true;
      })()`);
      await sleep(150);
      return ev(`(() => {
        const box = document.querySelector('[data-spread-2s10s]')?.getBoundingClientRect();
        return !!box && box.top >= 0 && box.top < window.innerHeight - 40 && box.bottom > 40;
      })()`);
    }, "spread card in view");
    const terrain = await ev(`(() => {
      const card = document.querySelector('[data-spread-2s10s]');
      const box = card ? card.getBoundingClientRect() : { top: -1, bottom: -1 };
      return {
        innerWidth: window.innerWidth,
        overflow: document.documentElement.scrollWidth > window.innerWidth + 1,
        text: card ? card.innerText : '',
        dgs10: document.querySelector('[data-verified-series=\"DGS10\"]')?.innerText || '',
        dgs2: document.querySelector('[data-verified-series=\"DGS2\"]')?.innerText || '',
        inView: box.top >= 0 && box.top < window.innerHeight && box.bottom > 0,
      };
    })()`);
    assert.equal(terrain.inView, true, JSON.stringify({ width, theme, inView: terrain.inView }));
    assert.equal(terrain.overflow, false);
    assert.match(terrain.text, /\+19 bp/);
    assert.match(terrain.text, /not TLT/);
    assert.match(terrain.dgs10, /5\.04/);
    assert.match(terrain.dgs2, /4\.85/);
    await shot(`terrain_${width}_${theme}.png`);
    report.rows.push({ width, theme, drivers: drivers.text.slice(0, 180), terrain: terrain.text.slice(0, 180) });
  }

  assert.equal(report.errors.length, 0, JSON.stringify(report.errors));
  writeFileSync(join(OUT, "ui_report.json"), `${JSON.stringify(report, null, 2)}\n`);
  console.log("PASS consolidated ui", report.rows.length);
} finally {
  if (ws) ws.close();
  chrome.kill();
  fixture.close();
}
