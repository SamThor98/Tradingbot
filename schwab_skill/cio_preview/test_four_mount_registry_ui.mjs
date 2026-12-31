/**
 * Actual guarded source-registry host QA. Ephemeral loopback, not 8182/8183/8000.
 */

import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { createServer } from "node:http";
import { existsSync, mkdirSync, readFileSync, rmSync, statSync, writeFileSync } from "node:fs";
import { extname, join } from "node:path";
import { fileURLToPath } from "node:url";

const D = fileURLToPath(new URL(".", import.meta.url));
const R = D;
const S = "D:/TradingBot/schwab_skill/webapp/static";
const F = join(R, "out", "combined_asgi");
const OUT = join(D, "out", "four_mount_registry_ui_retry");
mkdirSync(OUT, { recursive: true });
const VIEWPORTS = [
  [390, "light"],
  [390, "dark"],
  [768, "light"],
  [768, "dark"],
  [1440, "light"],
  [1440, "dark"],
];
const json = (p) => JSON.parse(readFileSync(p, "utf8"));
const contentType = { ".css": "text/css", ".js": "text/javascript", ".mjs": "text/javascript", ".html": "text/html" };

let weeklyDelayMs = 0, housingDelay = 0, sectorDelay = 0, sectorTamper=false;
const fixture = createServer((req, res) => {
  const url = new URL(req.url, "http://local");
  const path = url.pathname;
  const sendJson = (file) => {
    res.writeHead(200, { "content-type": "application/json" });
    res.end(readFileSync(file));
  };
  if (path === "/api/research-desk/current-sector-breadth") {
    const sendSector=()=>{const b=readFileSync(join(R,"out","sector_breadth.json"));if(sectorTamper)b[10]^=1;res.writeHead(200,{"content-type":"application/json"});res.end(b)};
    if(sectorDelay)setTimeout(sendSector,sectorDelay);else sendSector();
    return;
  }
  if(path==="/api/research-desk/housing-rendered"){
    const sendHousing=()=>{res.writeHead(200,{"content-type":"application/json"});res.end(JSON.stringify({ok:true,data:json(join(R,"data","housing_payload.json")),error:null}))};
    if(housingDelay)setTimeout(sendHousing,housingDelay);else sendHousing();
    return;
  }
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
    if (ticker === "NVDA") setTimeout(() => sendJson(join(R, "out", "company_profit_bridge", `company-profit-bridge-${ticker}.json`)), 550);
    else sendJson(join(R, "out", "company_profit_bridge", `company-profit-bridge-${ticker}.json`));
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
  if (path === "/api/research-desk/weekly-stage-context") {
    const sendWeekly = () => {
      res.writeHead(200, { "content-type": "application/json" });
      res.end(readFileSync(join(R, "snapshot.json")));
    };
    if (weeklyDelayMs > 0) setTimeout(sendWeekly, weeklyDelayMs);
    else sendWeekly();
    return;
  }
  if (path === "/api/research-desk/cvx-annual-cash") {
    const payload = json(join(R, "out", "cvx_annual_cash.json"));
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
  const local = join(D, path.slice(1));
  if (path !== "/" && existsSync(local) && statSync(local).isFile()) p = local;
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
const profile = join(D, "out", `qa_source_registry_guarded_profile_${Date.now()}`);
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
      mobile: width <= 768,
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
        hasCandidate: text.includes('Sealed research source coverage and clocks'),
        forgedOpen: Boolean(host?.querySelector('[data-rsr-open]')),
      };
    })()`);
    assert.equal(metrics.cards, 18);
    assert.equal(metrics.buttons, 18);
    assert.equal(metrics.catalogPresent, true);
    assert.equal(metrics.hasLeadership && metrics.hasLabor && metrics.hasCpi && metrics.hasRetail, true);
    assert.equal(metrics.hasTtm && metrics.hasCvxUnknown && metrics.hasCatalogClock && metrics.hasPit, true);
    assert.equal(metrics.hasCatalogPit && metrics.hasPpi && metrics.hasAnnual, true);
    assert.equal(metrics.hasCandidate, true);
    assert.equal(metrics.forgedOpen, false);
    assert.ok(metrics.overflow <= 1, `overflow ${metrics.overflow}`);
    const scrollHostIntoView = async (id, needle) => {
      const visible = await until(async () => {
        await ev(`(() => {
          const node = document.getElementById(${JSON.stringify(id)}) || document.querySelector(${JSON.stringify(id)});
          if (!node) return false;
          node.scrollIntoView({ block: 'start', inline: 'nearest' });
          const top = node.getBoundingClientRect().top + (window.pageYOffset || document.documentElement.scrollTop || 0) - 12;
          window.scrollTo(0, Math.max(0, top));
          document.documentElement.scrollTop = Math.max(0, top);
          document.body.scrollTop = Math.max(0, top);
          return true;
        })()`);
        await sleep(80);
        return ev(`(() => {
          const node = document.getElementById(${JSON.stringify(id)}) || document.querySelector(${JSON.stringify(id)});
          const text = node?.innerText || node?.textContent || '';
          const box = node?.getBoundingClientRect();
          return Boolean(box && box.top >= 0 && box.top < window.innerHeight * 0.45 && box.bottom > 0 && text.includes(${JSON.stringify(needle)}));
        })()`);
      }, `${id}-visible`);
      assert.equal(visible, true);
    };
    await scrollHostIntoView("[data-open-weekly-stage]", "Open weekly trend context");
    const sourcesLinks = await ev(`(() => {
      const weekly = document.querySelector('[data-open-weekly-stage]');
      const cvx = document.querySelector('[data-open-cvx-annual]');
      const note = document.body.innerText.includes('The staged expanded registry preserves 14 prior rows plus four reviewed candidate rows');
      const weeklyBox = weekly?.getBoundingClientRect();
      const cvxBox = cvx?.getBoundingClientRect();
      return {
        note,
        weekly: Boolean(weeklyBox && weeklyBox.top < window.innerHeight && weeklyBox.bottom > 0),
        cvx: Boolean(cvxBox && cvxBox.top < window.innerHeight && cvxBox.bottom > 0),
        cards: document.querySelectorAll('#researchSourceRegistryHost .rsr-card').length,
      };
    })()`);
    assert.equal(sourcesLinks.note && sourcesLinks.weekly && sourcesLinks.cvx, true, JSON.stringify(sourcesLinks));
    assert.equal(sourcesLinks.cards, 18);
    const sourcesShot = await send("Page.captureScreenshot", { format: "png" });
    writeFileSync(join(OUT, `sources_links_${width}_${theme}.png`), Buffer.from(sourcesShot.result.data, "base64"));
    const pivots = [];
    const returnSources = async () => {
      await ev("document.querySelector('[data-research-tab-btn=\"sources\"]').click(); true");
      await until(() => ev("document.querySelector('[data-research-tab-btn=\"sources\"]').getAttribute('aria-selected') === 'true'"), "sources-return-after-pivot");
    };
    const openSource = async id => {
      await ev(`document.querySelector('[data-rsr-nav="${id}"]').focus(); true`);
      await enter();
    };
    for (const [id, ticker, status] of [["company_profit_bridge_NVDA", "NVDA", "ok"], ["company_profit_bridge_AAPL", "AAPL", "ok"], ["company_profit_bridge_CVX", "CVX", "unknown"], ["alphabet_profit_bridge", "GOOGL", "ok"]]) {
      await openSource(id);
      await until(() => ev(`(() => { const n = document.querySelector('#researchProfitBridgeHost .rpb-root'); return n?.dataset.profitBridgeTicker === '${ticker}' && n?.dataset.profitBridgeStatus === '${status}' && new URLSearchParams(location.search).get('ticker') === '${ticker}'; })()`), `exact-${ticker}-${status}`);
      const focus = await ev("document.activeElement.id === 'researchProfitBridgeHost'");
      assert.equal(focus, true, `${ticker} focus`);
      pivots.push({ id, ticker, status, focus });
      const shot = await send("Page.captureScreenshot", { format: "png" });
      writeFileSync(join(OUT, `pivot_${ticker}_${width}_${theme}.png`), Buffer.from(shot.result.data, "base64"));
      await returnSources();
    }
    await openSource("cvx_reconciled_history");
    await until(() => ev("document.querySelector('#researchCvxReconciledHost [data-cvx-reconciled-status=ok]')?.dataset.cvxReconciledTicker === 'CVX' && new URLSearchParams(location.search).get('ticker') === 'CVX'"), "cvx-reconciled-pivot");
    assert.equal(await ev("document.activeElement.id === 'researchCvxReconciledHost'"), true);
    await returnSources();
    // Delay a genuine NVDA response, switch to AAPL before it returns, and verify old data/focus cannot win.
    await openSource("company_profit_bridge_NVDA");
    await returnSources();
    await openSource("company_profit_bridge_AAPL");
    await until(() => ev("document.querySelector('#researchProfitBridgeHost .rpb-root')?.dataset.profitBridgeTicker === 'AAPL' && document.querySelector('#researchProfitBridgeHost .rpb-root')?.dataset.profitBridgeStatus === 'ok'"), "race-current-AAPL");
    await sleep(750);
    const staleGuard = await ev("document.querySelector('#researchProfitBridgeHost .rpb-root')?.dataset.profitBridgeTicker === 'AAPL' && document.activeElement.id === 'researchProfitBridgeHost' && new URLSearchParams(location.search).get('ticker') === 'AAPL'");
    assert.equal(staleGuard, true);
    await returnSources();
    metrics.pivots = pivots;
    metrics.cvxReconciledPivot = true;
    metrics.staleGuard = staleGuard;
    await ev("document.querySelector('[data-open-weekly-stage]').focus(); true");
    await enter();
    await until(
      () => ev("document.querySelector('[data-research-tab-btn=\"screener\"]').getAttribute('aria-selected') === 'true' && (document.getElementById('researchWeeklyStageHost')?.innerText || '').includes('1462 measured')"),
      "weekly-stage-ready",
    );
    const weekly = await ev(`(() => {
      const host = document.getElementById('researchWeeklyStageHost');
      const text = host?.innerText || '';
      return {
        measured: text.includes('1462 measured / 1469 accepted') && text.includes('7 unknown'),
        counts: text.includes('All (1469)') && text.includes('(541)') && text.includes('(668)') && text.includes('(253)'),
        week: text.includes('2026-12-24'),
        signal: /trade signal/i.test(text) && text.includes('not a complete Weinstein stage classification, trade signal'),
        overflow: document.documentElement.scrollWidth - window.innerWidth,
      };
    })()`);
    assert.equal(weekly.measured && weekly.counts && weekly.week && weekly.signal, true, JSON.stringify(weekly));
    assert.ok(weekly.overflow <= 1, `weekly overflow ${weekly.overflow}`);
    await scrollHostIntoView("researchWeeklyStageHost", "1462 measured / 1469 accepted");
    const weeklyFit = await ev(`(() => {
      const host = document.getElementById('researchWeeklyStageHost');
      const box = host?.getBoundingClientRect();
      const text = host?.innerText || '';
      return {
        width: box?.width || 0,
        inner: window.innerWidth,
        accepted: text.includes('1469 accepted'),
        unknown: text.includes('7 unknown'),
      };
    })()`);
    assert.equal(weeklyFit.accepted && weeklyFit.unknown, true, JSON.stringify(weeklyFit));
    assert.ok(weeklyFit.width <= weeklyFit.inner + 1, `weekly host width ${weeklyFit.width} > ${weeklyFit.inner}`);
    if (width === 390) {
      const weeklyBounds = await ev(`(() => {
        const host = document.getElementById('researchWeeklyStageHost');
        const hostBox = host.getBoundingClientRect();
        return [...host.querySelectorAll('h2, p, label, select, input, [role="region"]')].map((node) => {
          const box = node.getBoundingClientRect();
          return {
            tag: node.tagName,
            role: node.getAttribute('role'),
            left: box.left,
            right: box.right,
            hostLeft: hostBox.left,
            hostRight: hostBox.right,
            ok: box.left >= hostBox.left - 1 && box.right <= hostBox.right + 1,
          };
        });
      })()`);
      assert.equal(weeklyBounds.every((row) => row.ok), true, JSON.stringify(weeklyBounds));
    }
    const weeklyShot = await send("Page.captureScreenshot", { format: "png" });
    writeFileSync(join(OUT, `weekly_${width}_${theme}.png`), Buffer.from(weeklyShot.result.data, "base64"));
    await ev(`(() => {
      const filter = document.querySelector('[data-weekly-filter]');
      filter.value = 'stage2_compatible';
      filter.dispatchEvent(new Event('change', { bubbles: true }));
      return true;
    })()`);
    await until(() => ev("(document.getElementById('researchWeeklyStageHost')?.innerText || '').includes('of 541')"), "weekly-filter-541");
    await ev(`document.querySelector('[data-weekly-page]:not([disabled])')?.focus(); true`);
    await enter();
    await until(() => ev("(document.getElementById('researchWeeklyStageHost')?.innerText || '').includes('page 2')"), "weekly-page-2");
    const weeklyFocus = await ev("document.activeElement?.hasAttribute('data-weekly-page') === true && document.activeElement?.disabled !== true");
    assert.equal(weeklyFocus, true);
    await ev("document.querySelector('[data-research-tab-btn=\"sources\"]').click(); true");
    await until(() => ev("document.querySelector('[data-research-tab-btn=\"sources\"]').getAttribute('aria-selected') === 'true'"), "sources-after-weekly");
    await ev("document.querySelector('[data-research-tab-btn=\"screener\"]').click(); true");
    await until(() => ev("document.querySelector('[data-research-tab-btn=\"screener\"]').getAttribute('aria-selected') === 'true'"), "screener-return");
    await ev("document.querySelector('[data-research-tab-btn=\"brief\"]').click(); true");
    await sleep(200);
    await ev("document.querySelector('[data-research-tab-btn=\"screener\"]').click(); true");
    await until(
      () => ev("document.querySelector('[data-research-tab-btn=\"screener\"]').getAttribute('aria-selected') === 'true' && (document.getElementById('researchWeeklyStageHost')?.innerText || '').includes('1462 measured') && !!document.querySelector('[data-weekly-filter]')"),
      "weekly-reload-after-stale-tab",
    );
    await ev(`(() => {
      const filter = document.querySelector('[data-weekly-filter]');
      filter.value = 'stage2_compatible';
      filter.dispatchEvent(new Event('change', { bubbles: true }));
      return true;
    })()`);
    await until(() => ev("(document.getElementById('researchWeeklyStageHost')?.innerText || '').includes('of 541')"), "weekly-rebind-filter-541");
    await ev(`document.querySelector('[data-weekly-page]:not([disabled])')?.focus(); true`);
    await enter();
    await until(() => ev("(document.getElementById('researchWeeklyStageHost')?.innerText || '').includes('page 2')"), "weekly-rebind-page-2");
    const weeklyRebindFocus = await ev("document.activeElement?.hasAttribute('data-weekly-page') === true && document.activeElement?.disabled !== true");
    assert.equal(weeklyRebindFocus, true);
    weeklyDelayMs = 700;
    await ev("document.querySelector('[data-research-tab-btn=\"sources\"]').click(); true");
    await until(() => ev("document.querySelector('[data-research-tab-btn=\"sources\"]').getAttribute('aria-selected') === 'true'"), "sources-before-weekly-stale");
    await ev("document.querySelector('[data-research-tab-btn=\"screener\"]').click(); true");
    await until(() => ev("document.querySelector('[data-research-tab-btn=\"screener\"]').getAttribute('aria-selected') === 'true'"), "screener-during-weekly-delay");
    await ev("document.querySelector('[data-research-tab-btn=\"brief\"]').click(); true");
    await until(() => ev("document.querySelector('[data-research-tab-btn=\"brief\"]').getAttribute('aria-selected') === 'true'"), "brief-during-weekly-delay");
    await sleep(850);
    const staleWeeklyClosed = await ev(`(() => {
      const text = document.getElementById('researchWeeklyStageHost')?.innerText || '';
      return text.includes('Unknown: reviewed weekly snapshot unavailable.') && !document.querySelector('[data-weekly-filter]');
    })()`);
    assert.equal(staleWeeklyClosed, true);
    weeklyDelayMs = 0;
    await ev("document.querySelector('[data-research-tab-btn=\"screener\"]').click(); true");
    await until(
      () => ev("document.querySelector('[data-research-tab-btn=\"screener\"]').getAttribute('aria-selected') === 'true' && (document.getElementById('researchWeeklyStageHost')?.innerText || '').includes('1462 measured') && !!document.querySelector('[data-weekly-filter]')"),
      "weekly-reload-after-stale-race",
    );
    await ev(`(() => {
      const filter = document.querySelector('[data-weekly-filter]');
      filter.value = 'stage4_compatible';
      filter.dispatchEvent(new Event('change', { bubbles: true }));
      return true;
    })()`);
    await until(() => ev("(document.getElementById('researchWeeklyStageHost')?.innerText || '').includes('of 668')"), "weekly-after-stale-filter-668");
    await ev("document.querySelector('[data-research-tab-btn=\"sources\"]').click(); true");
    await until(() => ev("document.querySelector('[data-research-tab-btn=\"sources\"]').getAttribute('aria-selected') === 'true'"), "sources-after-weekly-reload");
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
    await until(
      () => ev("(document.getElementById('researchCvxAnnualCashHost')?.innerText || '').includes('16.592') && (document.getElementById('researchCvxAnnualCashHost')?.innerText || '').includes('15.044')"),
      "cvx-annual-mounted",
    );
    const cvxAnnual = await ev(`(() => {
      const text = document.getElementById('researchCvxAnnualCashHost')?.innerText || '';
      return {
        surplus: text.includes('16.592') && text.includes('15.044'),
        notFcf: text.includes('not certified conventional FCF') || text.includes('Conventional FCF'),
        unknown: text.includes('operating income') && text.includes('Unknown'),
        ratios: text.includes('8.777%') && text.includes('7.418%'),
        cards: document.querySelectorAll('#researchCvxAnnualCashHost .cva-card').length,
      };
    })()`);
    assert.equal(cvxAnnual.surplus && cvxAnnual.notFcf && cvxAnnual.unknown && cvxAnnual.ratios, true, JSON.stringify(cvxAnnual));
    assert.equal(cvxAnnual.cards, 2);
    await ev("document.querySelector('#researchCvxAnnualCashHost .cva-card')?.focus(); true");
    assert.equal(await ev("document.activeElement?.classList.contains('cva-card') === true"), true);
    await scrollHostIntoView("researchCvxAnnualCashHost", "16.592");
    const cvxShot = await send("Page.captureScreenshot", { format: "png" });
    writeFileSync(join(OUT, `cvx_annual_${width}_${theme}.png`), Buffer.from(cvxShot.result.data, "base64"));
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
    await until(() => ev("!!document.querySelector('#researchSourceRegistryHost .rsr-card')"), "registry-card-after-return");
    const cardVisible = await until(async () => {
      await ev(`(() => {
        const card = document.querySelector('#researchSourceRegistryHost .rsr-card');
        if (!card) return false;
        card.scrollIntoView({ block: 'start', inline: 'nearest' });
        const top = card.getBoundingClientRect().top + (window.pageYOffset || document.documentElement.scrollTop || 0) - 12;
        window.scrollTo(0, Math.max(0, top));
        document.documentElement.scrollTop = Math.max(0, top);
        document.body.scrollTop = Math.max(0, top);
        return true;
      })()`);
      await sleep(80);
      return ev(`(() => {
        const card = document.querySelector('#researchSourceRegistryHost .rsr-card');
        const text = card?.innerText || '';
        const box = card?.getBoundingClientRect();
        return Boolean(box && box.top < window.innerHeight && box.bottom > 0 && text.includes('16 / 16 checked'));
      })()`);
    }, "registry-card-visible");
    assert.equal(cardVisible, true);
    const shot = await send("Page.captureScreenshot", { format: "png" });
    const name = `registry_${width}_${theme}.png`;
    if (width === 390) {
      const readable = await ev(`(() => {
        const card = document.querySelector('#researchSourceRegistryHost .rsr-card');
        const box = card?.getBoundingClientRect();
        return Boolean(box && box.width <= window.innerWidth && box.width > 200);
      })()`);
      assert.equal(readable, true, JSON.stringify(await ev("({width:document.querySelector('#researchSourceRegistryHost .rsr-card')?.getBoundingClientRect().width,viewport:window.innerWidth})")));
    }
    writeFileSync(join(OUT, name), Buffer.from(shot.result.data, "base64"));
    const newNav=[];
    for(const item of [
      {id:'weekly_stage_context',tab:'screener',anchor:'researchWeeklyStageHost',needle:'1462 measured'},
      {id:'current_sector_breadth',tab:'terrain',anchor:'sector-breadth-card',needle:'Observation cutoff 2026-12-29'},
      {id:'cvx_annual_tagged_cash',tab:'company-history',anchor:'researchCvxAnnualCashHost',needle:'16.592'},
      {id:'housing_rendered',tab:'terrain',anchor:'researchHousingRenderedHost',needle:'1191'},
    ]){
      await returnSources();
      await ev(`document.querySelector('[data-rsr-nav="${item.id}"]').focus();true`);
      await enter();
      await until(()=>ev(`document.querySelector('[data-research-tab-btn="${item.tab}"]').getAttribute('aria-selected')==='true' && (document.getElementById('${item.anchor}')?.innerText||'').includes(${JSON.stringify(item.needle)})`),item.id+" actual data");
      await until(()=>ev(`document.activeElement?.id===${JSON.stringify(item.anchor)}`),item.id+" keyboard target focus");
      const detail=await ev(`(() => {const n=document.getElementById('${item.anchor}');return {text:n.innerText,focus:document.activeElement===n,overflow:document.documentElement.scrollWidth-window.innerWidth}})()`);
      assert.equal(detail.focus,true,item.id);assert.ok(detail.overflow<=1,item.id+" overflow");
      if(item.id==='current_sector_breadth'){
        assert.match(detail.text,/Classification time Unknown/);assert.match(detail.text,/not a live feed/i);assert.equal(await ev("document.querySelectorAll('#sector-breadth-body tr').length"),12);
      }
      if(item.id==='cvx_annual_tagged_cash'){
        assert.match(detail.text,/15.044/);assert.match(detail.text,/8.777%/);assert.match(detail.text,/Unknown/);
        assert.ok((await ev("new URL(location.href).searchParams.get('ticker')"))==='CVX');
      }
      if(item.id==='housing_rendered'){
        assert.match(detail.text,/SAAR/);assert.match(detail.text,/19.7/);assert.match(detail.text,/21.6/);assert.match(detail.text,/checksum|raw PDF/i);
        assert.equal(await ev("document.querySelectorAll('#researchHousingRenderedHost tbody tr').length"),13);
      }
      if(item.id==='weekly_stage_context'){
        await ev("(()=>{const f=document.querySelector('[data-weekly-filter]');f.value='stage2_compatible';f.dispatchEvent(new Event('change',{bubbles:true}));return true})()");
        await until(()=>ev("document.getElementById('researchWeeklyStageHost').innerText.includes('of 541')"),"weekly-registry-filter");
        await ev("document.querySelector('[data-weekly-page]:not([disabled])').focus();true");await enter();
        await until(()=>ev("document.getElementById('researchWeeklyStageHost').innerText.includes('page 2')"),"weekly-registry-page");
      }
      await scrollHostIntoView(item.anchor,item.needle);
      const snap=await send("Page.captureScreenshot",{format:"png"});writeFileSync(join(OUT,`${item.id}_${width}_${theme}.png`),Buffer.from(snap.result.data,"base64"));
      newNav.push({id:item.id,focus:detail.focus});
    }
    // Delayed housing cannot paint after leaving; delayed mutated sector cannot overwrite hidden cached measured view.
    housingDelay=650;sectorDelay=650;sectorTamper=true;
    await returnSources();await ev("document.querySelector('[data-rsr-nav=\"housing_rendered\"]').focus();true");await enter();
    await until(()=>ev("document.querySelector('[data-research-tab-btn=\"terrain\"]').getAttribute('aria-selected')==='true'"),"terrain-delayed");
    await ev("document.querySelector('[data-research-tab-btn=\"sources\"]').click();true");await sleep(800);
    assert.equal(await ev("Boolean(document.getElementById('researchHousingRenderedHost'))"),false,"housing delayed disposed");
    assert.notEqual(await ev("document.getElementById('sector-breadth-card').dataset.sectorBreadthState"),"unavailable","sector stale rejected response not painted");
    housingDelay=0;sectorDelay=0;sectorTamper=false;
    await ev("document.querySelector('[data-rsr-nav=\"current_sector_breadth\"]').focus();true");await enter();
    await until(()=>ev("document.getElementById('sector-breadth-card').dataset.sectorBreadthState==='ready'"),"sector actual return");
    report.rows.push({ width, theme, shot: name, ...metrics, newNav, staleHousing:true, staleSector:true });
  }
  writeFileSync(join(OUT, "ui_report.json"), `${JSON.stringify(report, null, 2)}\n`);
  console.log(JSON.stringify({ ok: true, port, rows: report.rows.length, errors: report.errors.length }));
} finally {
  if (ws) ws.close();
  chrome.kill();
  fixture.close();
  // Preserve the isolated profile for diagnosis; it is not the user profile.
}
