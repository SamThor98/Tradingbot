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
const S = "D:/TradingBot/schwab_skill/webapp/static";
const F = join(R, "out", "combined_asgi");
const OUT = join(R, "out", "final_registry_ui");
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
  if (path === "/api/research-desk/source-registry") {
    const payload = json(join(R, "out", "source_registry.json"));
    res.writeHead(200, { "content-type": "application/json" });
    res.end(JSON.stringify({ ok: true, data: payload, error: null }));
    return;
  }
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
  if (path === "/api/research-desk/rate-driver") {
    sendJson(join(R, "out", "consolidated", "rate-driver.json"));
    return;
  }
  if (path === "/api/research-desk/spread-2s10s") {
    sendJson(join(R, "out", "consolidated", "spread-2s10s.json"));
    return;
  }
  if (path === "/api/research-desk/earnings-calendar") {
    sendJson(join(R, "fixtures", "earnings_calendar", "representative.json"));
    return;
  }
  if (path.startsWith("/api/research-desk/")) {
    const stem = path.split("/").pop();
    const file = join(F, `${stem}.json`);
    const alt = join(R, "out", "company_profit_bridge", "parent_routes", `${stem}.json`);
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
    await ev("document.querySelector('[data-research-tab-btn=\"sources\"]').click(); true");
    await until(
      () =>
        ev(
          "document.querySelector('[data-research-tab-btn=\"sources\"]').getAttribute('aria-selected') === 'true' && document.getElementById('researchSourceCoverageBody')?.dataset.loaded === '1' && document.getElementById('researchSourceRegistryHost')?.dataset && document.querySelector('#researchSourceRegistryHost .rsr-panel')?.dataset.rsrReady === 'true'",
        ),
      "registry",
    );
    const metrics = await ev(`(() => {
      const host = document.getElementById('researchSourceRegistryHost');
      const catalog = document.getElementById('researchSourceCoverageBody');
      const text = host?.innerText || '';
      return {
        overflow: document.documentElement.scrollWidth - window.innerWidth,
        cards: host?.querySelectorAll('.rsr-card').length || 0,
        buttons: host?.querySelectorAll('[data-rsr-nav]').length || 0,
        catalogPresent: Boolean(catalog),
        hasLeadership: text.includes('1469 accepted / 28 rejected'),
        hasLabor: text.includes('22 / 23 paired months'),
        hasCpi: text.includes('34 / 35 valid paired months'),
        hasRetail: text.includes('35 / 35 matched months'),
        hasTtm: text.includes('135 unique receipt records'),
        hasCvxUnknown: text.includes('0 measured pairs') && text.includes('operating income Unknown'),
        hasCatalogClock: text.includes('2026-12-30T18:52:58Z'),
        hasPit: text.includes('partial_membership_not_pit_certified'),
        hasCatalogPit: text.includes('partial historical membership, not PIT certified'),
        hasPpi: text.includes('35 / 35 matched months · both series'),
        hasAnnual: text.includes('3 issuers · 6 full FY rows · 24 original receipts'),
        hasCandidate: text.includes('Present on the current deployed parent'),
        forgedOpen: Boolean(host?.querySelector('[data-rsr-open]')),
      };
    })()`);
    assert.equal(metrics.cards, 14);
    assert.equal(metrics.buttons, 14);
    assert.equal(metrics.catalogPresent, true);
    assert.equal(metrics.hasLeadership && metrics.hasLabor && metrics.hasCpi && metrics.hasRetail, true);
    assert.equal(metrics.hasTtm && metrics.hasCvxUnknown && metrics.hasCatalogClock && metrics.hasPit, true);
    assert.equal(metrics.hasCatalogPit && metrics.hasPpi && metrics.hasAnnual, true);
    assert.equal(metrics.hasCandidate, true);
    assert.equal(metrics.forgedOpen, false);
    assert.ok(metrics.overflow <= 1, `overflow ${metrics.overflow}`);
    await ev("document.querySelector('[data-rsr-nav=\"cached_screener_leadership\"]').focus(); true");
    await enter();
    await until(
      () => ev("document.querySelector('[data-research-tab-btn=\"screener\"]').getAttribute('aria-selected') === 'true'"),
      "screener-clickthrough",
    );
    await ev("document.querySelector('[data-research-tab-btn=\"sources\"]').click(); true");
    await until(
      () => ev("document.querySelector('[data-research-tab-btn=\"sources\"]').getAttribute('aria-selected') === 'true'"),
      "sources-return",
    );
    await ev("document.querySelector('[data-rsr-nav=\"labor_macro\"]').focus(); true");
    await enter();
    await until(
      () => ev("document.querySelector('[data-research-tab-btn=\"terrain\"]').getAttribute('aria-selected') === 'true'"),
      "terrain-clickthrough",
    );
    await ev("document.querySelector('[data-research-tab-btn=\"sources\"]').click(); true");
    await until(
      () => ev("document.querySelector('[data-research-tab-btn=\"sources\"]').getAttribute('aria-selected') === 'true'"),
      "sources-return-2",
    );
    await ev("document.querySelector('[data-rsr-nav=\"ppi_macro\"]').focus(); true");
    await enter();
    await until(
      () => ev("document.querySelector('[data-research-tab-btn=\"terrain\"]').getAttribute('aria-selected') === 'true' && !!document.getElementById('researchPpiMacroHost')"),
      "ppi-clickthrough",
    );
    await ev("document.querySelector('[data-research-tab-btn=\"sources\"]').click(); true");
    await until(
      () => ev("document.querySelector('[data-research-tab-btn=\"sources\"]').getAttribute('aria-selected') === 'true'"),
      "sources-return-3",
    );
    await ev("document.querySelector('[data-rsr-nav=\"annual_cash_conversion\"]').focus(); true");
    await enter();
    await until(
      () => ev("document.querySelector('[data-research-tab-btn=\"company-history\"]').getAttribute('aria-selected') === 'true' && !!document.getElementById('researchAnnualCashConversionHost')"),
      "annual-clickthrough",
    );
    await ev("document.querySelector('[data-research-tab-btn=\"sources\"]').click(); true");
    await until(
      () => ev("document.querySelector('[data-research-tab-btn=\"sources\"]').getAttribute('aria-selected') === 'true'"),
      "sources-return-4",
    );
    await ev("document.querySelector('[data-rsr-return=\"sources\"]').focus(); true");
    await enter();
    await until(
      () => ev("document.querySelector('[data-research-tab-btn=\"sources\"]').getAttribute('aria-selected') === 'true'"),
      "visible-return",
    );
    await ev(`(() => {
      const card = document.querySelector('#researchSourceRegistryHost .rsr-card');
      if (!card) return false;
      const top = card.getBoundingClientRect().top + window.pageYOffset - 12;
      window.scrollTo(0, Math.max(0, top));
      return true;
    })()`);
    await sleep(150);
    const cardVisible = await ev(`(() => {
      const card = document.querySelector('#researchSourceRegistryHost .rsr-card');
      const text = card?.innerText || '';
      const box = card?.getBoundingClientRect();
      return Boolean(box && box.top < window.innerHeight && box.bottom > 0 && text.includes('16 / 16 checked'));
    })()`);
    assert.equal(cardVisible, true);
    const shot = await send("Page.captureScreenshot", { format: "png" });
    const name = `registry_${width}_${theme}.png`;
    if (width === 390) {
      const readable = await ev(`(() => {
        const card = document.querySelector('#researchSourceRegistryHost .rsr-card');
        const box = card?.getBoundingClientRect();
        return Boolean(box && box.width <= window.innerWidth && box.width > 200);
      })()`);
      assert.equal(readable, true);
    }
    writeFileSync(join(OUT, name), Buffer.from(shot.result.data, "base64"));
    report.rows.push({ width, theme, shot: name, ...metrics });
  }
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
