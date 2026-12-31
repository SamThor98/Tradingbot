/**
 * Consolidated host QA for profit bridge, leadership screener, and TTM comparison.
 * Ephemeral loopback only. Not 8182/8183/8000.
 */

import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { createServer } from "node:http";
import { existsSync, mkdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { extname, join } from "node:path";
import { fileURLToPath } from "node:url";

const R = fileURLToPath(new URL(".", import.meta.url));
const S = "D:/TradingBot/schwab_skill/webapp/static";
const F = join(R, "out", "combined_asgi");
const OUT = join(R, "out", "macro_valuation_ui");
mkdirSync(OUT, { recursive: true });
const VIEWPORTS = [
  [390, "light"],
  [390, "dark"],
  [768, "light"],
  [768, "dark"],
  [1440, "light"],
  [1440, "dark"],
  [1920, "light"],
  [1920, "dark"],
];
const json = (p) => JSON.parse(readFileSync(p, "utf8"));
const contentType = { ".css": "text/css", ".js": "text/javascript", ".html": "text/html" };

const fixture = createServer((req, res) => {
  const url = new URL(req.url, "http://local");
  const path = url.pathname;
  const sendJson = (file) => {
    res.writeHead(200, { "content-type": "application/json" });
    res.end(readFileSync(file));
  };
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
    sendJson(join(R, "out", "company_profit_bridge", `company-profit-bridge-${ticker}.json`));
    return;
  }
  if (path === "/api/research-desk/alphabet-profit-bridge") {
    const ticker = (url.searchParams.get("ticker") || "GOOG").toUpperCase();
    sendJson(join(R, "out", "profit_bridge", `alphabet-profit-bridge-${ticker}.json`));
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
  if (path === "/api/research-desk/earnings-calendar") {
    sendJson(join(R, "fixtures", "earnings_calendar", "representative.json"));
    return;
  }
  if (path === "/api/research-desk/company-financing") {
    const ticker = (url.searchParams.get("ticker") || "AAPL").toUpperCase();
    const local = join(R, "out", `company-financing-${ticker}.json`);
    sendJson(existsSync(local) ? local : join(R, "out", "alphabet_mount", `company-financing-${ticker}.json`));
    return;
  }
  if (
    path === "/api/research-desk/alphabet-issuer-operating-history" ||
    path === "/api/research-desk/alphabet-issuer-financing"
  ) {
    const ticker = (url.searchParams.get("ticker") || "GOOG").toUpperCase();
    sendJson(join(R, "out", "alphabet_mount", `alphabet-issuer-${ticker}.json`));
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
const profile = join(R, "out", `qa_macro_valuation_profile_${Date.now()}`);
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
      height: width <= 768 ? 900 : 1080,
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
      () =>
        ev(
          "document.querySelector('#researchProfitBridgeHost .rpb-root')?.dataset.profitBridgeTicker === 'AAPL' && document.getElementById('researchProfitBridgeHost')?.innerText.includes('+3.204') && document.querySelector('#researchFundamentalsComparisonHost .rfc-root')?.dataset.rfcReady === 'true'",
        ),
      "company surfaces",
    );
    const company = await ev(`(() => {
      const bridge = document.getElementById('researchProfitBridgeHost');
      const comparison = document.getElementById('researchFundamentalsComparisonHost');
      const rows = [...comparison.querySelectorAll('[data-rfc-issuer]')];
      const alphabet = comparison.querySelector('[data-rfc-issuer="ALPHABET"]');
      return {
        overflow: document.documentElement.scrollWidth > window.innerWidth + 1,
        bridgeText: bridge.innerText,
        comparisonText: comparison.innerText,
        issuerRows: rows.length,
        goog: !!alphabet?.querySelector('[data-rfc-ticker="GOOG"]'),
        googl: !!alphabet?.querySelector('[data-rfc-ticker="GOOGL"]'),
        apple: comparison.innerText.includes('+478.834') && comparison.innerText.includes('+158.063') && comparison.innerText.includes('+33.010%'),
        nvda: comparison.innerText.includes('+361.807') && comparison.innerText.includes('+239.089') && comparison.innerText.includes('+66.082%'),
        alphabet: comparison.innerText.includes('+471.097') && comparison.innerText.includes('+156.976') && comparison.innerText.includes('+33.321%'),
        unknownYoy: alphabet ? alphabet.innerText.includes('Unknown') : false,
        unaudited: comparison.innerText.includes('unaudited 8-K'),
        trailing: comparison.innerText.includes('365-day trailing four calendar quarters'),
        receipts: comparison.innerText.includes('Receipts 135') || comparison.innerText.includes('Receipts'),
        source: comparison.innerText.includes('dd52bdabf06c3abf08f719ec8519fc7bdd3f6381d0ee53d5f783ea0337022977'),
      };
    })()`);
    assert.equal(company.overflow, false, JSON.stringify({ width, theme, company }));
    assert.equal(company.issuerRows, 3);
    assert.equal(company.goog, true);
    assert.equal(company.googl, true);
    assert.equal(company.apple, true);
    assert.equal(company.nvda, true);
    assert.equal(company.alphabet, true);
    assert.equal(company.unknownYoy, true);
    assert.equal(company.unaudited, true);
    assert.equal(company.trailing, true);
    assert.equal(company.source, true);
    assert.match(company.bridgeText, /\+3\.204/);

    await ev(`(() => {
      const button = document.querySelector('#researchProfitBridgeHost [data-profit-bridge-ticker="CVX"]');
      button.focus();
      button.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true }));
      button.click();
      return true;
    })()`);
    await until(
      () => ev("document.querySelector('#researchProfitBridgeHost .rpb-root')?.dataset.profitBridgeTicker === 'CVX' && document.getElementById('researchProfitBridgeHost')?.innerText.includes('Unknown')"),
      "cvx unknown",
    );

    await ev(`(() => {
      const button = document.querySelector('#researchFundamentalsComparisonHost [data-rfc-sort="revenue"]');
      button.focus();
      button.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true }));
      button.click();
      return true;
    })()`);
    await until(
      () => ev("document.querySelector('#researchFundamentalsComparisonHost .rfc-root')?.dataset.rfcReady === 'true'"),
      "comparison resort",
    );

    await ev(`(() => {
      const host = document.getElementById('researchProfitBridgeHost');
      const top = host.getBoundingClientRect().top + window.scrollY - 12;
      window.scrollTo({ top: Math.max(0, top), left: 0, behavior: 'instant' });
      return true;
    })()`);
    await sleep(150);
    await shot(`bridge_${width}_${theme}.png`);
    await ev(`(() => {
      const host = document.getElementById('researchFundamentalsComparisonHost');
      const top = host.getBoundingClientRect().top + window.scrollY - 12;
      window.scrollTo({ top: Math.max(0, top), left: 0, behavior: 'instant' });
      return true;
    })()`);
    await sleep(150);
    const comparisonView = await ev(`(() => {
      const host = document.getElementById('researchFundamentalsComparisonHost');
      const table = host.querySelector('.rfc-table');
      const box = host.getBoundingClientRect();
      return {
        inView: box.top < window.innerHeight && box.bottom > 0,
        text: host.innerText,
        tableWidth: table ? table.getBoundingClientRect().width : 0,
        hostWidth: box.width,
      };
    })()`);
    assert.equal(comparisonView.inView, true, JSON.stringify({ width, theme, comparisonView }));
    assert.match(comparisonView.text, /\+478\.834/);
    assert.match(comparisonView.text, /GOOG/);
    assert.match(comparisonView.text, /GOOGL/);
    assert.ok(
      comparisonView.tableWidth <= comparisonView.hostWidth + 2,
      JSON.stringify({ width, theme, comparisonView }),
    );
    await shot(`comparison_${width}_${theme}.png`);

    await ev("document.querySelector('[data-research-tab-btn=\"screener\"]').click(); true");
    await until(
      () => ev("document.querySelector('.research-cached-screener')?.dataset.cachedScreenerState === 'ready'"),
      "screener ready",
    );
    const screener = await ev(`(() => {
      const root = document.querySelector('.research-cached-screener');
      return {
        overflow: document.documentElement.scrollWidth > window.innerWidth + 1,
        visible: root.querySelector('[data-cached-screener-visible]')?.innerText || '',
        exportBtn: !!root.querySelector('[data-cached-screener-export]'),
        headers: [...root.querySelectorAll('th')].map((node) => node.innerText),
        text: root.innerText,
      };
    })()`);
    assert.equal(screener.overflow, false, JSON.stringify({ width, theme, screener }));
    assert.match(screener.visible, /of 1469/);
    assert.equal(screener.exportBtn, true);
    assert.ok(screener.headers.some((text) => text.includes("63-session return")));
    await ev(`(() => {
      const button = document.querySelector('[data-cached-screener-preset="leadership63"]');
      button.focus();
      button.click();
      return true;
    })()`);
    await until(
      () => ev("document.querySelector('[data-cached-screener-visible]')?.innerText.includes('of 756')"),
      "leadership preset",
    );
    await ev(`(() => {
      const root = document.querySelector('.research-cached-screener');
      const top = root.getBoundingClientRect().top + window.scrollY - 12;
      window.scrollTo({ top: Math.max(0, top), left: 0, behavior: 'instant' });
      return true;
    })()`);
    await sleep(150);
    await shot(`screener_${width}_${theme}.png`);

    await ev("document.querySelector('[data-research-tab-btn=\"terrain\"]').click(); true");
    await until(
      () =>
        ev(
          "document.querySelector('#researchLaborMacroHost')?.dataset.laborMacroStatus === 'ok' && document.querySelector('#researchInflationCpiHost [data-inflation-cpi-status]')?.dataset.inflationCpiStatus === 'ok' && document.querySelector('[data-spread-2s10s=\"ok\"]')?.innerText.includes('+19 bp')",
        ),
      "terrain macro",
    );
    const terrain = await ev(`(() => {
      const labor = document.querySelector('#researchLaborMacroHost');
      const cpi = document.querySelector('#researchInflationCpiHost');
      const nodes = [...document.querySelectorAll('#researchLaborMacroHost .rlm-tick-label, #researchLaborMacroHost .rlm-xtick-label, #researchLaborMacroHost .rlm-legend, #researchLaborMacroHost .rlm-source-link, #researchInflationCpiHost .ric-axis, #researchInflationCpiHost .ric-gap-label, #researchInflationCpiHost figcaption, #researchInflationCpiHost .ric-source')];
      const boxes = nodes.map((node) => ({
        node,
        text: (node.textContent || node.getAttribute('href') || node.className || '').slice(0, 80),
        box: node.getBoundingClientRect(),
      }));
      let overlap = false;
      const pairs = [];
      for (let i = 0; i < boxes.length; i += 1) {
        for (let j = i + 1; j < boxes.length; j += 1) {
          if (boxes[i].node.contains(boxes[j].node) || boxes[j].node.contains(boxes[i].node)) continue;
          const a = boxes[i].box;
          const b = boxes[j].box;
          if (a.width && b.width && a.left < b.right - 1 && a.right > b.left + 1 && a.top < b.bottom - 1 && a.bottom > b.top + 1) {
            overlap = true;
            pairs.push([boxes[i].text, boxes[j].text]);
          }
        }
      }
      return {
        overflow: document.documentElement.scrollWidth > window.innerWidth + 1,
        laborText: labor?.innerText || '',
        cpiText: cpi?.innerText || '',
        charts: document.querySelectorAll('#researchLaborMacroHost svg.rlm-chart').length,
        cpiCharts: document.querySelectorAll('#researchInflationCpiHost [data-inflation-chart]').length,
        gaps: [...document.querySelectorAll('#researchLaborMacroHost [data-labor-gap]')].map((node) => node.textContent),
        yticks: [...document.querySelectorAll('#researchLaborMacroHost .rlm-tick-label')].map((node) => node.textContent),
        laborLinks: [...document.querySelectorAll('#researchLaborMacroHost .rlm-source-link a')].map((node) => node.getAttribute('href')),
        cpiLinks: [...document.querySelectorAll('#researchInflationCpiHost .ric-source a')].map((node) => node.getAttribute('href')),
        overlap,
        pairs,
      };
    })()`);
    assert.equal(terrain.overflow, false, JSON.stringify({ width, theme, terrain }));
    assert.equal(terrain.charts, 2);
    assert.equal(terrain.cpiCharts, 2);
    assert.deepEqual(terrain.gaps, ["Oct 2025 missing", "Oct 2025 missing"]);
    assert.equal(terrain.yticks.includes("4.0%") && terrain.yticks.includes("4.5%"), true);
    assert.equal(terrain.yticks.includes("61.4%") && terrain.yticks.includes("62.6%"), true);
    assert.match(terrain.laborText, /4\.0%/);
    assert.match(terrain.laborText, /61\.8%/);
    assert.match(terrain.laborText, /not PIT/);
    assert.match(terrain.cpiText, /337\.196 index/);
    assert.match(terrain.cpiText, /340\.732 index/);
    assert.match(terrain.cpiText, /2025-10 missing/);
    assert.match(terrain.cpiText, /Units: index/);
    assert.deepEqual(terrain.laborLinks, [
      "https://www.bls.gov/cps/",
      "https://data.bls.gov/timeseries/LNS14000000",
      "https://data.bls.gov/timeseries/LNS11300000",
    ]);
    assert.equal(terrain.cpiLinks.includes("https://www.bls.gov/cpi/"), true);
    assert.equal(terrain.overlap, false, JSON.stringify({ width, theme, overlap: terrain.overlap, pairs: terrain.pairs }));
    await ev(`(() => {
      const host = document.getElementById('researchLaborMacroHost');
      const top = host.getBoundingClientRect().top + window.scrollY - 12;
      window.scrollTo({ top: Math.max(0, top), left: 0, behavior: 'instant' });
      return true;
    })()`);
    await sleep(150);
    await shot(`labor_${width}_${theme}.png`);
    await ev(`(() => {
      const host = document.getElementById('researchInflationCpiHost');
      const top = host.getBoundingClientRect().top + window.scrollY - 12;
      window.scrollTo({ top: Math.max(0, top), left: 0, behavior: 'instant' });
      return true;
    })()`);
    await sleep(150);
    await shot(`cpi_${width}_${theme}.png`);

    await ev("document.querySelector('[data-research-tab-btn=\"valuation\"]').click(); true");
    await until(
      () => ev("document.querySelector('#researchValuationScopeHost .rvs-root')?.dataset.rvsReady === 'true'"),
      "valuation scope",
    );
    const valuation = await ev(`(() => {
      const host = document.getElementById('researchValuationScopeHost');
      return {
        overflow: document.documentElement.scrollWidth > window.innerWidth + 1,
        text: host?.innerText || '',
        ready: host?.querySelector('.rvs-root')?.dataset.rvsReady || '',
        aapl: !!host?.querySelector('[data-rvs-ticker="AAPL"]'),
        nvda: !!host?.querySelector('[data-rvs-ticker="NVDA"]'),
      };
    })()`);
    assert.equal(valuation.overflow, false, JSON.stringify({ width, theme, valuation }));
    assert.equal(valuation.ready, "true");
    assert.equal(valuation.aapl, true);
    assert.equal(valuation.nvda, true);
    assert.match(valuation.text, /4\.990T/);
    assert.match(valuation.text, /37\.756x/);
    assert.match(valuation.text, /3\.36264T/);
    assert.match(valuation.text, /14\.862x/);
    assert.match(valuation.text, /illustrative/);
    assert.match(valuation.text, /ex-post/);
    assert.match(valuation.text, /cash_debt_clock_mismatch_vs_shares_date/);
    assert.match(valuation.text, /no splits detected/);
    await ev(`(() => {
      const host = document.getElementById('researchValuationScopeHost');
      const top = host.getBoundingClientRect().top + window.scrollY - 12;
      window.scrollTo({ top: Math.max(0, top), left: 0, behavior: 'instant' });
      return true;
    })()`);
    await sleep(150);
    await shot(`valuation_${width}_${theme}.png`);
    report.rows.push({ width, theme, company: true, screener: screener.visible, terrain: true, valuation: true });
  }
  assert.deepEqual(report.errors, []);
  writeFileSync(join(OUT, "ui_report.json"), JSON.stringify(report, null, 2) + "\n");
  console.log("PASS macro valuation UI", report.rows.length);
} finally {
  try {
    ws?.close();
  } catch {}
  chrome.kill();
  fixture.close();
  await sleep(300);
  try {
    rmSync(profile, { recursive: true, force: true });
  } catch {
    await sleep(1000);
    try {
      rmSync(profile, { recursive: true, force: true });
    } catch {}
  }
}
