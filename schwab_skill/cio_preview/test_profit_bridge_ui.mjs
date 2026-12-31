/**
 * Actual profit-bridge host visual QA. Ephemeral loopback, not 8182/8183/8000.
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
const OUT = join(R, "out", "profit_bridge_ui");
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

let delayGoogMs = 0;
let delayAaplMs = 0;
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
    const file = join(R, "out", "profit_bridge", `alphabet-profit-bridge-${ticker}.json`);
    const send = () => {
      res.writeHead(200, { "content-type": "application/json" });
      res.end(readFileSync(file));
    };
    if (ticker === "GOOG" && delayGoogMs > 0) setTimeout(send, delayGoogMs);
    else send();
    return;
  }
  if (path === "/api/research-desk/company-profit-bridge") {
    const ticker = (url.searchParams.get("ticker") || "AAPL").toUpperCase();
    const file = join(R, "out", "company_profit_bridge", `company-profit-bridge-${ticker}.json`);
    const send = () => {
      res.writeHead(200, { "content-type": "application/json" });
      res.end(readFileSync(file));
    };
    if (ticker === "AAPL" && delayAaplMs > 0) setTimeout(send, delayAaplMs);
    else send();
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
const profile = join(R, "out", `qa_profit_bridge_profile_${Date.now()}`);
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
    delayGoogMs = 0;
    delayAaplMs = 0;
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
          "(document.getElementById('operatorBriefPanel')?.dataset.asyncState === 'ready' || document.getElementById('operatorBriefPanel')?.dataset.asyncState === 'degraded') && !!document.querySelector('[data-research-tab-btn=\"company-history\"]')",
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
      () => ev("document.querySelector('#researchProfitBridgeHost .rpb-root')?.dataset.profitBridgeStatus === 'ok' && document.querySelector('#researchProfitBridgeHost .rpb-root')?.dataset.profitBridgeTicker === 'AAPL' && document.getElementById('researchProfitBridgeHost')?.innerText.includes('+3.204')"),
      "aapl profit bridge",
    );
    await until(async () => {
      await ev(`(() => {
        const card = document.querySelector('#researchProfitBridgeHost .rpb-table-wrap') || document.querySelector('#researchProfitBridgeHost .rpb-root');
        const top = card.getBoundingClientRect().top + window.scrollY - 12;
        window.scrollTo({ top: Math.max(0, top), left: 0, behavior: "instant" });
        return true;
      })()`);
      await sleep(150);
      return ev(`(() => {
        const box = document.querySelector('#researchProfitBridgeHost .rpb-table-wrap')?.getBoundingClientRect();
        return !!box && box.top >= 0 && box.top < window.innerHeight - 40 && box.bottom > 40;
      })()`);
    }, "profit bridge in view");

    const goog = await ev(`(() => {
      const root = document.querySelector('#researchProfitBridgeHost .rpb-root');
      const wrap = document.querySelector('#researchProfitBridgeHost .rpb-table-wrap');
        const box = wrap ? wrap.getBoundingClientRect() : (root ? root.getBoundingClientRect() : { top: -1, bottom: -1, left: -1, right: -1 });
      const wrapBox = wrap ? wrap.getBoundingClientRect() : { left: -1, right: -1 };
      const lastCell = document.querySelector('#researchProfitBridgeHost .rpb-table tbody tr:first-child td:last-child');
      const lastBox = lastCell ? lastCell.getBoundingClientRect() : { left: -1, right: -1 };
      return {
        innerWidth: window.innerWidth,
        overflow: document.documentElement.scrollWidth > window.innerWidth + 1,
        text: root ? root.innerText : '',
        tabindex: wrap?.getAttribute('tabindex') || '',
        status: root?.dataset.profitBridgeStatus || '',
        ticker: root?.dataset.profitBridgeTicker || '',
        shareClass: root?.dataset.profitBridgeClass || '',
        inView: box.top >= 0 && box.top < window.innerHeight && box.bottom > 0,
        clipped: box.left < -1 || box.right > window.innerWidth + 1 || wrapBox.left < -1 || wrapBox.right > window.innerWidth + 1,
        wrapScrollable: wrap ? wrap.scrollWidth > wrap.clientWidth + 1 : false,
        lastCellText: lastCell ? lastCell.innerText : '',
        firstDelta: document.querySelector('#researchProfitBridgeHost .rpb-table tbody tr:first-child td')?.innerText || '',
      };
    })()`);
    assert.equal(goog.inView, true, JSON.stringify({ width, theme, inView: goog.inView }));
    assert.equal(goog.innerWidth, width);
    assert.equal(goog.overflow, false, JSON.stringify({ width, theme, overflow: goog.overflow }));
    assert.equal(goog.clipped, false, JSON.stringify({ width, theme, clipped: goog.clipped }));
    assert.match(goog.firstDelta, /\+3\.204 USD bn/);
    assert.match(goog.lastCellText, /-52\.16 bp/);
    if (width === 390) {
      const stacked = await ev(`(() => {
        const lastCell = document.querySelector('#researchProfitBridgeHost .rpb-table tbody tr:first-child td:last-child');
        const first = document.querySelector('#researchProfitBridgeHost .rpb-table tbody tr:first-child td');
        const lastBox = lastCell.getBoundingClientRect();
        const firstBox = first.getBoundingClientRect();
        return {
          first: first.innerText,
          last: lastCell.innerText,
          firstVisible: firstBox.right <= window.innerWidth + 1 && firstBox.left >= -1,
          lastVisible: lastBox.right <= window.innerWidth + 1 && lastBox.left >= -1,
        };
      })()`);
      assert.equal(stacked.firstVisible, true, JSON.stringify({ width, theme, stacked }));
      assert.equal(stacked.lastVisible, true, JSON.stringify({ width, theme, stacked }));
      assert.match(stacked.first, /\+3\.204 USD bn/);
      assert.match(stacked.last, /-52\.16 bp/);
    } else {
      const lastVisible = await ev(`(() => {
        const lastCell = document.querySelector('#researchProfitBridgeHost .rpb-table tbody tr:first-child td:last-child');
        const box = lastCell.getBoundingClientRect();
        return box.right <= window.innerWidth + 1 && box.left >= -1;
      })()`);
      assert.equal(lastVisible, true);
    }
    assert.equal(goog.status, "ok");
    assert.equal(goog.ticker, "AAPL");
    assert.equal(goog.tabindex, "0");
    assert.match(goog.text, /Apple Inc/);
    assert.match(goog.text, /\+3\.204/);
    assert.match(goog.text, /\+3\.80107/);
    assert.match(goog.text, /-0\.59707/);
    assert.match(goog.text, /\+7\.493/);
    assert.match(goog.text, /Not causal, predictive, valuation, or alpha/);
    assert.match(goog.text, /Source receipts for FY2026Q4/);
    assert.match(goog.text, /Source receipts for FY2025Q1/);
    await shot(`bridge_aapl_${width}_${theme}.png`);

    await ev("document.querySelector('#researchProfitBridgeHost button[data-profit-bridge-ticker=\"NVDA\"]').click(); true");
    await until(
      () => ev("document.querySelector('#researchProfitBridgeHost .rpb-root')?.dataset.profitBridgeTicker === 'NVDA' && document.getElementById('researchProfitBridgeHost')?.innerText.includes('+41.510')"),
      "nvda profit bridge",
    );
    const nvda = await ev("document.getElementById('researchProfitBridgeHost').innerText");
    assert.match(nvda, /\+41\.510/);
    assert.match(nvda, /\+37\.16725/);
    assert.match(nvda, /\+4\.34275/);
    assert.match(nvda, /\+31\.898/);
    assert.match(nvda, /\+4\.729/);
    assert.match(nvda, /Source receipts for FY2027Q3/);
    await shot(`bridge_nvda_${width}_${theme}.png`);

    await ev("document.querySelector('#researchProfitBridgeHost button[data-profit-bridge-ticker=\"CVX\"]').click(); true");
    await until(
      () => ev("document.querySelector('#researchProfitBridgeHost .rpb-root')?.dataset.profitBridgeTicker === 'CVX' && document.getElementById('researchProfitBridgeHost')?.innerText.includes('Unknown')"),
      "cvx unknown",
    );
    const cvx = await ev("document.getElementById('researchProfitBridgeHost').innerText");
    assert.match(cvx, /Unknown/);
    assert.match(cvx, /alias_same_period_conflict/);
    assert.match(cvx, /Net income is not substituted/);
    assert.doesNotMatch(cvx, /\+3\.204/);
    await shot(`bridge_cvx_${width}_${theme}.png`);

    await ev("document.querySelector('#researchProfitBridgeHost button[data-profit-bridge-ticker=\"GOOG\"]').click(); true");
    await until(
      () => ev("document.querySelector('#researchProfitBridgeHost .rpb-root')?.dataset.profitBridgeTicker === 'GOOG' && document.getElementById('researchProfitBridgeHost')?.innerText.includes('+9.348')"),
      "goog profit bridge",
    );
    const googAlpha = await ev(`(() => {
      const root = document.querySelector('#researchProfitBridgeHost .rpb-root');
      return { ticker: root?.dataset.profitBridgeTicker || '', shareClass: root?.dataset.profitBridgeClass || '', text: root ? root.innerText : '' };
    })()`);
    assert.equal(googAlpha.ticker, "GOOG");
    assert.equal(googAlpha.shareClass, "Class C");
    assert.match(googAlpha.text, /Alphabet Class C/);
    assert.match(googAlpha.text, /\+9\.348/);
    assert.match(googAlpha.text, /Source receipts for 2024Q4/);
    await shot(`bridge_${width}_${theme}.png`);

    delayAaplMs = 700;
    await ev("document.querySelector('#researchProfitBridgeHost button[data-profit-bridge-ticker=\"AAPL\"]').click(); true");
    await ev("document.querySelector('#researchProfitBridgeHost button[data-profit-bridge-ticker=\"NVDA\"]').click(); true");
    try {
      await until(
        () => ev("document.querySelector('#researchProfitBridgeHost .rpb-root')?.dataset.profitBridgeTicker === 'NVDA' && document.getElementById('researchProfitBridgeHost')?.innerText.includes('+41.510')"),
        "nvda stale winner",
      );
    } catch (error) {
      const dump = await ev(`(() => {
        const root = document.querySelector('#researchProfitBridgeHost .rpb-root');
        return {
          status: root?.dataset.profitBridgeStatus || '',
          ticker: root?.dataset.profitBridgeTicker || '',
          text: root?.innerText?.slice(0, 500) || '',
          buttons: [...document.querySelectorAll('#researchProfitBridgeHost button[data-profit-bridge-ticker]')].map((node) => node.getAttribute('data-profit-bridge-ticker')),
        };
      })()`);
      throw new Error(`${error.message} ${JSON.stringify(dump)}`);
    }
    await sleep(900);
    const staleNvda = await ev("document.querySelector('#researchProfitBridgeHost .rpb-root')?.dataset.profitBridgeTicker || ''");
    assert.equal(staleNvda, "NVDA");
    delayAaplMs = 0;

    delayGoogMs = 700;
    await ev("document.querySelector('#researchProfitBridgeHost button[data-profit-bridge-ticker=\"GOOG\"]').click(); true");
    await ev("document.querySelector('#researchProfitBridgeHost button[data-profit-bridge-ticker=\"GOOGL\"]').click(); true");
    try {
      await until(
        () => ev("document.querySelector('#researchProfitBridgeHost .rpb-root')?.dataset.profitBridgeClass === 'Class A'"),
        "googl stale winner",
      );
    } catch (error) {
      const dump = await ev(`(() => {
        const root = document.querySelector('#researchProfitBridgeHost .rpb-root');
        return {
          status: root?.dataset.profitBridgeStatus || '',
          ticker: root?.dataset.profitBridgeTicker || '',
          cls: root?.dataset.profitBridgeClass || '',
          text: root?.innerText?.slice(0, 500) || '',
          buttons: [...document.querySelectorAll('#researchProfitBridgeHost button[data-profit-bridge-ticker]')].map((node) => node.getAttribute('data-profit-bridge-ticker')),
        };
      })()`);
      throw new Error(`${error.message} ${JSON.stringify(dump)}`);
    }
    await sleep(900);
    const googl = await ev(`(() => {
      const root = document.querySelector('#researchProfitBridgeHost .rpb-root');
      return {
        ticker: root?.dataset.profitBridgeTicker || '',
        shareClass: root?.dataset.profitBridgeClass || '',
        text: root ? root.innerText : '',
        overflow: document.documentElement.scrollWidth > window.innerWidth + 1,
      };
    })()`);
    assert.equal(googl.ticker, "GOOGL");
    assert.equal(googl.shareClass, "Class A");
    assert.match(googl.text, /Alphabet Class A/);
    assert.match(googl.text, /\+9\.348/);
    assert.equal(googl.overflow, false);
    await shot(`bridge_googl_${width}_${theme}.png`);

    await ev("document.querySelector('[data-research-tab-btn=\"drivers\"]').click(); true");
    await until(
      () => ev("document.querySelector('#researchRateDriverHost .rrd-root')?.dataset.rateDriverStatus === 'ok' && document.getElementById('researchRateDriverHost')?.innerText.includes('22/28')"),
      "rate driver",
    );
    await ev("document.querySelector('[data-research-tab-btn=\"terrain\"]').click(); true");
    await until(
      () => ev("document.querySelector('[data-spread-2s10s=\"ok\"]')?.innerText.includes('+19 bp')"),
      "spread card",
    );
    report.rows.push({ width, theme, aapl: goog.text.slice(0, 220), googl: googl.text.slice(0, 180) });
  }

  assert.equal(report.errors.length, 0, JSON.stringify(report.errors));
  writeFileSync(join(OUT, "ui_report.json"), `${JSON.stringify(report, null, 2)}\n`);
  console.log("PASS profit bridge ui", report.rows.length);
} finally {
  if (ws) ws.close();
  chrome.kill();
  fixture.close();
}
