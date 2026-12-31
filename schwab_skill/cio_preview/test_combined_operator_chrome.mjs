import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { createServer } from "node:http";
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { join, extname } from "node:path";
import { fileURLToPath } from "node:url";

const R = fileURLToPath(new URL(".", import.meta.url));
const S = "D:/TradingBot/schwab_skill/webapp/static";
const F = join(R, "out", "combined_asgi");
const names = ["AMAT", "LRCX", "KLAC", "ACMR", "AEHR"];
const apiRequests = [];
const misses = [];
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
]);
const listed = new Set(
  [...readFileSync(join(R, "preview_app.py"), "utf8").matchAll(/^\s*"([^"]+)": (?:STATIC_DIR|PREVIEW_ROOT)/gm)].map((m) => m[1]),
);
const fixture = createServer((req, res) => {
  const url = new URL(req.url, "http://local");
  const path = url.pathname;
  if (path.startsWith("/api/research-desk/")) {
    apiRequests.push(url.pathname + url.search);
    const t = url.searchParams.get("ticker");
    const stem = path.split("/").pop();
    const file =
      stem === "candidate-company-operating-history" && names.includes(t)
        ? `${t}.json`
        : stem === "candidate-company-operating-history" && ["CAT", "WMT"].includes(t)
          ? `${t}_candidate.json`
          : stem === "reconciled-net-income-operating-history" && t === "AVGO"
            ? "AVGO_reconciled.json"
            : `${stem}.json`;
    let payload = { ok: false, error: "fixture unavailable" };
    const p = join(F, file);
    if (existsSync(p)) payload = json(p);
    if (stem === "company-operating-history" && t !== "AAPL") payload = { ok: false, error: "fixture unavailable" };
    res.writeHead(200, { "content-type": "application/json" });
    res.end(JSON.stringify(payload));
    return;
  }
  let p = null;
  if (path === "/" || path === "/index.html") p = join(R, "index.html");
  else if (listed.has(path)) {
    const file = path.split("/").pop();
    p = localModule.has(file) || !path.startsWith("/static/") ? join(R, file) : join(S, path.slice(8));
  }
  if (path === "/favicon.ico") {
    res.writeHead(204);
    res.end();
    return;
  }
  if (!p || !existsSync(p)) {
    misses.push(path);
    res.writeHead(404);
    res.end("missing");
    return;
  }
  res.writeHead(200, { "content-type": contentType[extname(p)] || "application/octet-stream" });
  res.end(readFileSync(p));
});
await new Promise((r) => fixture.listen(0, "127.0.0.1", r));
const port = fixture.address().port;
assert(![8182, 8183, 8000].includes(port));
const profile = join(R, "out", "qa_combined_operator_chrome_v3");
assert(!existsSync(profile));
mkdirSync(profile);
const chrome = spawn(
  "C:/Program Files/Google/Chrome/Application/chrome.exe",
  ["--headless=new", "--disable-gpu", "--disable-background-networking", "--disable-sync", "--no-first-run", "--remote-debugging-port=0", `--user-data-dir=${profile}`, "about:blank"],
  { windowsHide: true, stdio: "ignore" },
);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
async function until(f, msg, ms = 15000) {
  let last;
  const end = Date.now() + ms;
  while (Date.now() < end) {
    try {
      last = await f();
      if (last) return last;
    } catch (e) {
      last = String(e);
    }
    await sleep(100);
  }
  throw new Error(`${msg} ${String(last)}`);
}
let ws;
const report = { source: "combined operator chrome fixture; not live", checks: [], errors: [], rows: [] };
try {
  const dbg = await until(() => {
    const p = join(profile, "DevToolsActivePort");
    return existsSync(p) && Number(readFileSync(p, "utf8").split(/\r?\n/)[0]);
  }, "chrome debug port");
  assert(![8182, 8183, 8000].includes(dbg));
  const targets = await until(async () => {
    const x = await fetch(`http://127.0.0.1:${dbg}/json/list`);
    return x.ok && (await x.json());
  }, "CDP targets");
  const t = targets.find((q) => q.type === "page");
  ws = new WebSocket(t.webSocketDebuggerUrl);
  await new Promise((r, j) => {
    ws.onopen = r;
    ws.onerror = j;
  });
  const pending = new Map();
  let id = 0;
  ws.onmessage = (e) => {
    const x = JSON.parse(e.data);
    if (x.id && pending.has(x.id)) {
      const [r, j] = pending.get(x.id);
      pending.delete(x.id);
      if (x.error) j(Error(JSON.stringify(x.error)));
      else r(x.result);
    }
    if (x.method === "Runtime.exceptionThrown") report.errors.push(x.params.exceptionDetails.text);
  };
  const send = (method, params = {}) =>
    new Promise((r, j) => {
      const next = ++id;
      pending.set(next, [r, j]);
      ws.send(JSON.stringify({ id: next, method, params }));
    });
  const ev = async (expression) => {
    const x = await send("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true });
    if (x.exceptionDetails) throw Error(JSON.stringify(x.exceptionDetails));
    return x.result.value;
  };
  await send("Page.enable");
  await send("Runtime.enable");
  const origin = `http://127.0.0.1:${port}/`;
  async function openPreview(url = origin, width = 1440, theme = "light") {
    await send("Emulation.setDeviceMetricsOverride", { width, height: 900, deviceScaleFactor: 1, mobile: width === 390 });
    await send("Page.navigate", { url });
    await until(
      () => ev("document.getElementById('researchDriverStudiesSection')?.dataset.asyncState !== 'idle' && !!document.getElementById('cioOperatorPaletteOpen')"),
      "preview initialized",
    );
    await ev(
      `document.getElementById('cioPreviewThemeSelect').value=${JSON.stringify(theme)};document.getElementById('cioPreviewThemeSelect').dispatchEvent(new Event('change'));true`,
    );
  }

  await openPreview(`${origin}?ticker=GOOG&as_of=2026-12-29`);
  await until(() => ev("document.getElementById('cioOperatorStatus')?.textContent.includes('URL rejected: alias_substitution_forbidden')"), "rejection notice");
  assert.equal(await ev("location.search"), "");
  await ev("document.getElementById('cioPreviewTabRisk').click();true");
  await until(() => ev("document.getElementById('cioPreviewTabRisk')?.getAttribute('aria-selected')==='true'"), "risk after rejection");
  assert.equal((await ev("document.getElementById('cioOperatorStatus').textContent")).includes("URL rejected"), false);
  report.checks.push("manual valid tab clears URL rejection");

  await openPreview(`${origin}?tab=risk&ticker=AMAT&as_of=2026-12-29`);
  await until(() => ev("document.getElementById('cioOperatorStatus')?.textContent.includes('URL rejected: ticker_requires_company_history')"), "conflict notice");
  await ev("document.getElementById('cioOperatorPaletteOpen').click();true");
  await until(() => ev("!!document.getElementById('cioOperatorPaletteQuery')"), "palette after rejection");
  await ev("document.getElementById('cioOperatorPaletteQuery').value='AAPL';document.getElementById('cioOperatorPaletteQuery').dispatchEvent(new Event('input'));true");
  await ev("document.querySelector('[data-operator-command=\"ticker:AAPL\"]').click();true");
  await until(() => ev("!!document.querySelector('[data-operator-armed=AAPL]')"), "armed AAPL after rejection");
  assert.equal((await ev("document.getElementById('cioOperatorStatus').textContent")).includes("URL rejected"), false);
  assert.match(await ev("document.getElementById('cioOperatorStatus').textContent"), /explicit Load required/);
  report.checks.push("manual valid arm clears URL rejection and keeps explicit Load");

  await openPreview();
  await ev("document.getElementById('cioPreviewTabCompanyHistory').click();true");
  await until(() => ev("!!document.querySelector('[data-company-history-ticker=AAPL]')"), "AAPL button");
  await ev("document.querySelector('[data-company-history-ticker=AAPL]').click();true");
  await until(() => ev("!!document.querySelector('.research-company-operating-history, [data-company-history-ticker=AAPL][aria-pressed=true]')"), "direct AAPL loaded");
  await until(() => ev("document.getElementById('cioOperatorStatus').textContent.includes('loaded')"), "direct AAPL chrome loaded");
  await ev("document.getElementById('cioPreviewTabScreener').click();true");
  await until(() => ev("!!document.querySelector('[data-cached-screener-state=ready]')"), "screener ready");
  await ev("document.querySelector('[data-cached-screener-sort=ticker]').click();true");
  await ev("document.querySelector('[data-cached-screener-sort-dir=asc]')?.click();true");
  for (let i = 0; i < 20; i += 1) {
    if (await ev("!!document.querySelector('[data-cached-screener-detail=AAPL]')")) break;
    await ev("document.querySelector('[data-cached-screener-page=next]')?.click();true");
    await sleep(100);
  }
  assert.equal(await ev("!!document.querySelector('[data-cached-screener-detail=AAPL]')"), true);
  await ev("document.querySelector('[data-cached-screener-detail=AAPL]').click();true");
  await until(() => ev("!!document.querySelector('[data-rtc-dest=company-history]')"), "AAPL carried dest");
  const beforeCarry = apiRequests.filter((x) => x.includes("company-operating-history?ticker=AAPL")).length;
  await ev("document.querySelector('[data-rtc-dest=company-history]').click();true");
  await until(() => ev("!!document.querySelector('[data-rtc-company-load=AAPL]')"), "carried AAPL explicit Load");
  const carriedStatus = await ev("document.getElementById('cioOperatorStatus').textContent");
  assert.match(carriedStatus, /explicit Load required/);
  assert.equal(carriedStatus.includes("loaded"), false, carriedStatus);
  assert.equal(apiRequests.filter((x) => x.includes("company-operating-history?ticker=AAPL")).length, beforeCarry);
  await ev("document.querySelector('[data-rtc-company-load=AAPL]').click();true");
  await until(() => ev("document.getElementById('cioOperatorStatus').textContent.includes('loaded')"), "carried AAPL loaded after explicit Load");
  report.checks.push("carried same ticker previously direct-loaded stays unloaded until explicit carried Load");

  await openPreview();
  await ev("document.getElementById('cioOperatorReset').click();true");
  await until(() => ev("location.pathname + location.search === '/' && document.getElementById('cioPreviewTabDrivers')?.getAttribute('aria-selected')==='true'"), "reset drivers");
  report.checks.push("reset returns Drivers and clears URL");

  const tabs = ["drivers", "foundations", "sources", "terrain", "valuation", "watchlists", "screener", "relationships", "company-history", "risk"];
  for (const [width, theme] of [
    [390, "light"],
    [390, "dark"],
    [1440, "light"],
    [1440, "dark"],
  ]) {
    await openPreview(origin, width, theme);
    for (const tab of tabs) {
      const btn = {
        drivers: "cioPreviewTabDrivers",
        foundations: "cioPreviewTabFoundations",
        sources: "cioPreviewTabSources",
        terrain: "cioPreviewTabTerrain",
        valuation: "cioPreviewTabValuation",
        watchlists: "cioPreviewTabWatchlists",
        screener: "cioPreviewTabScreener",
        relationships: "cioPreviewTabRelationships",
        "company-history": "cioPreviewTabCompanyHistory",
        risk: "cioPreviewTabRisk",
      }[tab];
      await ev(`document.getElementById('${btn}').click();true`);
      await until(() => ev(`document.getElementById('${btn}')?.getAttribute('aria-selected')==='true'`), `${tab} selected`);
      const stats = await ev(
        `(()=>({width:innerWidth,theme:document.documentElement.dataset.colorTheme,overflow:document.documentElement.scrollWidth>innerWidth+1,tab:document.querySelector('[data-research-tab-btn][aria-selected=true]')?.getAttribute('data-research-tab-btn'),banner:document.querySelector('.cio-preview-banner')?.innerText||''}))()`,
      );
      assert.equal(stats.width, width);
      assert.equal(stats.theme, theme);
      assert.equal(stats.tab, tab);
      report.rows.push({ width, theme, tab, overflow: stats.overflow, banner: stats.banner.slice(0, 180) });
    }
    const img = await send("Page.captureScreenshot", { format: "png", captureBeyondViewport: false });
    writeFileSync(join(R, "out", `combined_operator_v3_${width}_${theme}.png`), Buffer.from(img.data, "base64"), { flag: "wx" });
  }
  report.checks.push("ten current tabs at 390/1440 light/dark");
  assert.match(await ev("document.querySelector('.cio-op-banner-line')?.innerText || ''"), /Unknown stays Unknown/);
  assert.equal(await ev("document.querySelectorAll('.cio-op-chip').length"), 5);
  assert.equal(await ev("!!document.getElementById('operatorBriefMount')"), false);
  report.checks.push("visual banner chips present and Brief remains unmounted");

  await openPreview();
  await ev("document.getElementById('cioOperatorPaletteOpen').click();true");
  await until(() => ev("document.getElementById('cioOperatorPaletteQuery')?.getAttribute('role')==='combobox'"), "combobox");
  await send("Input.dispatchKeyEvent", { type: "keyDown", key: "Escape", code: "Escape", windowsVirtualKeyCode: 27 });
  await send("Input.dispatchKeyEvent", { type: "keyUp", key: "Escape", code: "Escape", windowsVirtualKeyCode: 27 });
  await until(() => ev("document.getElementById('cioOperatorPalette')?.hidden===true"), "palette closed");
  await send("Input.dispatchKeyEvent", { type: "keyDown", key: "?", code: "Slash", windowsVirtualKeyCode: 191 });
  await send("Input.dispatchKeyEvent", { type: "keyUp", key: "?", code: "Slash", windowsVirtualKeyCode: 191 });
  await until(() => ev("document.getElementById('cioOperatorHelp')?.hidden===false"), "help open");
  await send("Input.dispatchKeyEvent", { type: "keyDown", key: "Escape", code: "Escape", windowsVirtualKeyCode: 27 });
  await send("Input.dispatchKeyEvent", { type: "keyUp", key: "Escape", code: "Escape", windowsVirtualKeyCode: 27 });
  await until(() => ev("document.getElementById('cioOperatorHelp')?.hidden===true"), "help closed");
  report.checks.push("palette and help keyboard open/close");

  assert.equal(report.errors.length, 0, JSON.stringify(report.errors));
  assert.equal(misses.length, 0, JSON.stringify(misses));
  console.log("PASS", report.checks.length, "combined chrome checks");
} finally {
  report.missingAssets = misses;
  report.requests = apiRequests;
  if (ws) ws.close();
  chrome.kill();
  fixture.close();
  writeFileSync(join(R, "out", "combined_operator_chrome_report_v3.json"), JSON.stringify(report, null, 2), { flag: "wx" });
}
