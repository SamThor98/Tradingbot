/**
 * Macro/cash consolidation host QA.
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
const OUT = join(R, "out", "macro_cash_ui");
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

function parseRgb(value) {
  const match = String(value || "").match(/rgba?\((\d+),\s*(\d+),\s*(\d+)/);
  return match ? [Number(match[1]), Number(match[2]), Number(match[3])] : null;
}

function relLum([r, g, b]) {
  const channel = (c) => {
    const n = c / 255;
    return n <= 0.03928 ? n / 12.92 : ((n + 0.055) / 1.055) ** 2.4;
  };
  return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b);
}

function contrastRatio(fg, bg) {
  const a = parseRgb(fg);
  const b = parseRgb(bg);
  if (!a || !b) return 0;
  const l1 = relLum(a);
  const l2 = relLum(b);
  const hi = Math.max(l1, l2);
  const lo = Math.min(l1, l2);
  return (hi + 0.05) / (lo + 0.05);
}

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
    const payload = json(join(R, "out", "annual_cash_conversion.json"));
    res.writeHead(200, { "content-type": "application/json" });
    res.end(JSON.stringify({ ok: true, data: payload, error: null }));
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
const profile = join(R, "out", `qa_macro_cash_profile_${Date.now()}`);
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
const report = { port, rows: [], errors: [], skipContrast: [] };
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
    await ev(`(() => {
      document.body.setAttribute("tabindex", "-1");
      document.body.focus();
      return document.activeElement === document.body;
    })()`);
    await send("Input.dispatchKeyEvent", { type: "keyDown", key: "Tab", code: "Tab", windowsVirtualKeyCode: 9 });
    await send("Input.dispatchKeyEvent", { type: "keyUp", key: "Tab", code: "Tab", windowsVirtualKeyCode: 9 });
    await sleep(400);
    const skip = await ev(`(() => {
      const node = document.querySelector(".cio-preview-skip");
      const box = node?.getBoundingClientRect();
      const style = node ? getComputedStyle(node) : null;
      return {
        active: document.activeElement === node,
        text: node?.innerText || "",
        top: box?.top ?? -999,
        left: box?.left ?? -999,
        right: box?.right ?? 9999,
        bottom: box?.bottom ?? 9999,
        width: box?.width ?? 0,
        height: box?.height ?? 0,
        zIndex: style?.zIndex || "",
        position: style?.position || "",
        color: style?.color || "",
        background: style?.backgroundColor || "",
        opacity: style?.opacity || "",
        filter: style?.filter || "",
        transition: style?.transitionProperty || "",
        transitionDuration: style?.transitionDuration || "",
        innerWidth: window.innerWidth,
        innerHeight: window.innerHeight,
        bodyOverflow: getComputedStyle(document.body).overflow,
        htmlOverflow: getComputedStyle(document.documentElement).overflow,
      };
    })()`);
    const skipContrast = contrastRatio(skip.color, skip.background);
    report.skipContrast.push({ width, theme, skipContrast, color: skip.color, background: skip.background });
    assert.equal(skip.active, true, JSON.stringify({ width, theme, skip }));
    assert.match(skip.text, /Skip to research content/);
    assert.equal(skip.position, "fixed", JSON.stringify({ width, theme, skip }));
    assert.ok(skip.top >= 0 && skip.left >= 0, JSON.stringify({ width, theme, skip }));
    assert.ok(skip.bottom <= skip.innerHeight && skip.right <= skip.innerWidth + 1, JSON.stringify({ width, theme, skip }));
    assert.ok(skip.width > 8 && skip.height > 8, JSON.stringify({ width, theme, skip }));
    assert.ok(Number(skip.zIndex) >= 50, JSON.stringify({ width, theme, skip }));
    assert.ok(skipContrast >= 4.5, JSON.stringify({ width, theme, skip, skipContrast }));
    assert.equal(skip.opacity, "1", JSON.stringify({ width, theme, skip }));
    assert.equal(skip.filter, "none", JSON.stringify({ width, theme, skip }));
    await shot(`skip_${width}_${theme}.png`);

    await ev("document.querySelector('[data-research-tab-btn=\"terrain\"]').click(); true");
    await until(
      () =>
        ev(
          "document.querySelector('#researchPpiMacroHost .rpm-root')?.dataset.ppiMacroStatus === 'ok' && document.querySelector('#researchRetailSalesHost [data-retail-sales-status]')?.dataset.retailSalesStatus === 'ok' && document.querySelector('#researchLaborMacroHost')?.dataset.laborMacroStatus === 'ok' && document.querySelector('#researchInflationCpiHost [data-inflation-cpi-status]')?.dataset.inflationCpiStatus === 'ok'",
        ),
      "terrain ppi",
    );
    const ppi = await ev(`(() => {
      const root = document.querySelector('#researchPpiMacroHost .rpm-root');
      const charts = [...document.querySelectorAll('#researchPpiMacroHost [data-ppi-chart]')];
      const texts = [...document.querySelectorAll('#researchPpiMacroHost figcaption, #researchPpiMacroHost svg text')];
      const bounds = texts.map((node) => {
        const box = node.getBoundingClientRect();
        return {
          text: node.textContent,
          left: box.left,
          right: box.right,
          top: box.top,
          bottom: box.bottom,
          width: box.width,
          height: box.height,
        };
      });
      return {
        overflow: document.documentElement.scrollWidth > window.innerWidth + 1,
        bodyOverflow: getComputedStyle(document.body).overflow,
        htmlOverflow: getComputedStyle(document.documentElement).overflow,
        bodyHidden: getComputedStyle(document.body).overflow === 'hidden' || getComputedStyle(document.documentElement).overflow === 'hidden',
        text: root?.innerText || '',
        charts: charts.length,
        bounds,
        innerWidth: window.innerWidth,
        labor: document.body.innerText.includes('4.0') || document.body.innerText.includes('Unemployment'),
        cpi: document.body.innerText.includes('337.196'),
        retail: document.body.innerText.includes('748.738'),
      };
    })()`);
    assert.equal(ppi.overflow, false, JSON.stringify({ width, theme, ppi }));
    assert.equal(ppi.bodyHidden, false, JSON.stringify({ width, theme, ppi }));
    assert.equal(ppi.charts, 2);
    assert.match(ppi.text, /159\.731/);
    assert.match(ppi.text, /145\.355/);
    assert.match(ppi.text, /base Nov 2009=100/);
    assert.match(ppi.text, /base Aug 2013=100/);
    assert.match(ppi.text, /computed SA YoY, not published NSA YoY/);
    assert.match(ppi.text, /-0\.12505393%/);
    assert.match(ppi.text, /\+5\.74430336%/);
    assert.match(ppi.text, /preliminary/);
    for (const box of ppi.bounds) {
      assert.ok(box.width > 0 && box.height > 0, JSON.stringify({ width, theme, box }));
      assert.ok(box.left >= -1 && box.right <= ppi.innerWidth + 1, JSON.stringify({ width, theme, box }));
    }
    await ev(`(() => {
      const host = document.getElementById('researchPpiMacroHost');
      const top = host.getBoundingClientRect().top + window.scrollY - 12;
      window.scrollTo({ top: Math.max(0, top), left: 0, behavior: 'instant' });
      return true;
    })()`);
    await sleep(150);
    await shot(`ppi_${width}_${theme}.png`);

    await ev("document.querySelector('[data-research-tab-btn=\"company-history\"]').click(); true");
    await until(
      () =>
        ev(
          "document.querySelector('#researchAnnualCashConversionHost .acc-root')?.dataset.accReady === 'true' && document.querySelector('#researchCvxReconciledHost .cvx-root')?.dataset.cvxReconciledStatus === 'ok' && document.querySelector('#researchFundamentalsComparisonHost .rfc-root')?.dataset.rfcReady === 'true'",
        ),
      "company annual",
    );
    const annual = await ev(`(() => {
      const host = document.getElementById('researchAnnualCashConversionHost');
      const card = host.querySelector('[data-acc-issuer="AAPL"]');
      card?.focus();
      const labels = [...host.querySelectorAll('h3, dt, dd, p')].map((node) => {
        const box = node.getBoundingClientRect();
        return { text: node.innerText, left: box.left, right: box.right, width: box.width, height: box.height };
      });
      return {
        overflow: document.documentElement.scrollWidth > window.innerWidth + 1,
        bodyHidden: getComputedStyle(document.body).overflow === 'hidden' || getComputedStyle(document.documentElement).overflow === 'hidden',
        text: host.innerText,
        focused: document.activeElement === card,
        tabindex: card?.getAttribute('tabindex'),
        tickerButtons: host.querySelectorAll('[data-acc-ticker]').length,
        labels,
        innerWidth: window.innerWidth,
        ttm: document.getElementById('researchFundamentalsComparisonHost')?.innerText.includes('365-day trailing four calendar quarters') || false,
        cvx: document.getElementById('researchCvxReconciledHost')?.innerText.includes('CVX') || false,
      };
    })()`);
    assert.equal(annual.overflow, false, JSON.stringify({ width, theme, annual }));
    assert.equal(annual.bodyHidden, false, JSON.stringify({ width, theme, annual }));
    assert.equal(annual.focused, true, JSON.stringify({ width, theme, annual }));
    assert.equal(annual.tabindex, "0");
    assert.ok(annual.tickerButtons >= 4, JSON.stringify({ width, theme, annual }));
    assert.match(annual.text, /Not TTM/);
    assert.match(annual.text, /elapsed start-to-end days \(exclusive\)/);
    assert.match(annual.text, /fy_duration_mismatch/);
    assert.match(annual.text, /revenue_taxonomy_mismatch/);
    assert.match(annual.text, /Unknown/);
    assert.equal(annual.ttm, true);
    assert.equal(annual.cvx, true);
    for (const box of annual.labels) {
      if (!box.text) continue;
      assert.ok(box.width > 0 && box.height > 0, JSON.stringify({ width, theme, box }));
      assert.ok(box.left >= -1 && box.right <= annual.innerWidth + 1, JSON.stringify({ width, theme, box }));
    }
    await ev(`(() => {
      const host = document.getElementById('researchAnnualCashConversionHost');
      const top = host.getBoundingClientRect().top + window.scrollY - 12;
      window.scrollTo({ top: Math.max(0, top), left: 0, behavior: 'instant' });
      return true;
    })()`);
    await sleep(150);
    await shot(`annual_${width}_${theme}.png`);

    await ev("document.querySelector('[data-research-tab-btn=\"valuation\"]')?.click(); true");
    await until(
      () => ev("document.querySelector('#researchValuationScopeHost')?.innerText.includes('37.756x')"),
      "valuation",
    );
    report.rows.push({ width, theme, skipContrast, ppi: true, annual: true, valuation: true });
  }
  assert.deepEqual(report.errors, []);
  writeFileSync(join(OUT, "ui_report.json"), JSON.stringify(report, null, 2) + "\n");
  console.log("PASS macro cash UI", report.rows.length);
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
