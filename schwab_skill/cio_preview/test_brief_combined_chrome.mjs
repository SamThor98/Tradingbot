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
let degradeSources = false;
let delayDrivers = 0;
const json = (p) => JSON.parse(readFileSync(p, "utf8"));
const contentType = { ".css": "text/css", ".js": "text/javascript", ".html": "text/html" };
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
    if (degradeSources && stem === "source-coverage") payload = { ok: false, error: "source coverage denied" };
    const send = () => {
      res.writeHead(200, { "content-type": "application/json" });
      res.end(JSON.stringify(payload));
    };
    if (delayDrivers && stem === "driver-studies") setTimeout(send, delayDrivers);
    else send();
    return;
  }
  if (path === "/favicon.ico") {
    res.writeHead(204);
    res.end();
    return;
  }
  let p = null;
  if (path === "/" || path === "/index.html") p = join(R, "index.html");
  else if (listed.has(path)) {
    const file = path.split("/").pop();
    const local = existsSync(join(R, file));
    p = local || !path.startsWith("/static/") ? join(R, file) : join(S, path.slice(8));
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
const profile = join(R, "out", "qa_brief_combined_chrome_v2");
assert(!existsSync(profile));
mkdirSync(profile);
const chrome = spawn(
  "C:/Program Files/Google/Chrome/Application/chrome.exe",
  ["--headless=new", "--disable-gpu", "--disable-background-networking", "--disable-sync", "--no-first-run", "--remote-debugging-port=0", `--user-data-dir=${profile}`, "about:blank"],
  { windowsHide: true, stdio: "ignore" },
);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
async function until(f, msg, ms = 20000) {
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
const report = { source: "brief combined chrome fixture; not live", checks: [], errors: [], rows: [] };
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
      () =>
        ev(
          "!!document.getElementById('cioOperatorPaletteOpen') && document.getElementById('cioPreviewTabBrief')?.getAttribute('aria-selected')==='true' && !!document.getElementById('operatorBriefHeading')",
        ),
      "brief initialized",
    );
    await ev(
      `document.getElementById('cioPreviewThemeSelect').value=${JSON.stringify(theme)};document.getElementById('cioPreviewThemeSelect').dispatchEvent(new Event('change'));true`,
    );
  }

  await openPreview();
  assert.equal(await ev("location.pathname + location.search"), "/");
  await until(() => ev("document.getElementById('operatorBriefPanel')?.dataset.asyncState === 'ready' || document.getElementById('operatorBriefPanel')?.dataset.asyncState === 'degraded'"), "brief loaded");
  const briefText = await ev("document.getElementById('operatorBriefMount')?.innerText || ''");
  assert.match(briefText, /1469/);
  assert.equal(/alpha claim|buy|sell|order/i.test(briefText) && /promote to live/i.test(briefText), false);
  assert.match(briefText, /No trade ideas, positions, orders, portfolio marks, performance, or alpha/);
  report.checks.push("decision-first Brief landing loads measured screener 1469");

  await ev("document.querySelector('[data-ob-deeplink=\"researchCachedScreenerSection\"]').click();true");
  await until(() => ev("document.getElementById('cioPreviewTabScreener')?.getAttribute('aria-selected')==='true'"), "screener deep link");
  await until(() => ev("!!document.querySelector('[data-cached-screener-state=ready]')"), "screener ready");
  await until(() => ev("document.activeElement?.id==='researchCachedScreenerSection' || document.getElementById('researchCachedScreenerSection')?.contains(document.activeElement)"), "screener focused");
  assert.match(await ev("document.getElementById('researchCachedScreenerBody').innerText"), /1469/);
  assert.equal(await ev("location.search"), "?tab=screener");
  report.checks.push("Brief Screener deep link activates tab, focuses section, shows exact 1469");

  await ev("document.getElementById('cioPreviewTabBrief').click();true");
  await until(() => ev("document.getElementById('cioPreviewTabBrief')?.getAttribute('aria-selected')==='true'"), "back to brief");
  await ev("document.querySelector('[data-ob-deeplink=\"researchAlphaDispositionHost\"]').click();true");
  await until(() => ev("document.getElementById('cioPreviewTabFoundations')?.getAttribute('aria-selected')==='true'"), "alpha foundations");
  await until(() => ev("document.activeElement?.id==='researchAlphaDispositionHost' || document.getElementById('researchAlphaDispositionHost')?.contains(document.activeElement)"), "alpha host focused");
  report.checks.push("Alpha Evidence deep link selects Foundations and focuses researchAlphaDispositionHost");

  delayDrivers = 800;
  await ev("document.getElementById('cioPreviewTabBrief').click();true");
  await until(() => ev("document.getElementById('cioPreviewTabBrief')?.getAttribute('aria-selected')==='true'"), "brief again");
  await sleep(50);
  await ev("document.getElementById('cioPreviewTabDrivers').click();true");
  await until(() => ev("document.getElementById('cioPreviewTabDrivers')?.getAttribute('aria-selected')==='true'"), "drivers after stale brief");
  await until(() => ev("document.getElementById('researchDriverStudiesSection')?.dataset.asyncState !== 'idle'"), "drivers loaded");
  await sleep(1000);
  assert.equal(await ev("document.getElementById('cioPreviewTabDrivers')?.getAttribute('aria-selected')"), "true");
  assert.equal(await ev("document.getElementById('operatorBriefPanel')?.hidden"), true);
  delayDrivers = 0;
  report.checks.push("stale Brief generation cannot replace Drivers after navigation");

  degradeSources = true;
  await openPreview();
  await until(() => ev("document.getElementById('operatorBriefPanel')?.dataset.asyncState === 'degraded'"), "brief degraded");
  const degraded = await ev("document.getElementById('operatorBriefMount').innerText");
  assert.match(degraded, /Unavailable|unavailable|denied|degraded|Some envelopes unavailable/i);
  assert.equal(degraded.includes("No current result was loaded") && degraded.includes("1469") && !degraded.includes("Unavailable"), false);
  degradeSources = false;
  report.checks.push("denied source coverage stays degraded and is not measured");

  await openPreview(`${origin}?ticker=GOOG&as_of=2026-12-29`);
  await until(() => ev("document.getElementById('cioOperatorStatus')?.textContent.includes('URL rejected: alias_substitution_forbidden')"), "rejection notice");
  assert.equal(await ev("document.getElementById('cioPreviewTabBrief')?.getAttribute('aria-selected')"), "true");
  await ev("document.getElementById('cioPreviewTabRisk').click();true");
  await until(() => ev("document.getElementById('cioPreviewTabRisk')?.getAttribute('aria-selected')==='true'"), "risk after rejection");
  assert.equal((await ev("document.getElementById('cioOperatorStatus').textContent")).includes("URL rejected"), false);
  report.checks.push("invalid URL lands on Brief; manual valid tab clears rejection");

  await openPreview();
  await ev("document.getElementById('cioPreviewTabScreener').click();true");
  await until(() => ev("location.search==='?tab=screener'"), "screener url");
  await ev("document.getElementById('cioOperatorReset').click();true");
  await until(() => ev("location.pathname + location.search === '/' && document.getElementById('cioPreviewTabBrief')?.getAttribute('aria-selected')==='true'"), "reset brief");
  report.checks.push("reset returns Brief and clears URL");

  const tabs = [
    ["brief", "cioPreviewTabBrief"],
    ["drivers", "cioPreviewTabDrivers"],
    ["foundations", "cioPreviewTabFoundations"],
    ["sources", "cioPreviewTabSources"],
    ["terrain", "cioPreviewTabTerrain"],
    ["valuation", "cioPreviewTabValuation"],
    ["watchlists", "cioPreviewTabWatchlists"],
    ["screener", "cioPreviewTabScreener"],
    ["relationships", "cioPreviewTabRelationships"],
    ["company-history", "cioPreviewTabCompanyHistory"],
    ["risk", "cioPreviewTabRisk"],
  ];
  for (const [width, theme] of [
    [390, "light"],
    [390, "dark"],
    [1440, "light"],
    [1440, "dark"],
  ]) {
    await openPreview(origin, width, theme);
    for (const [tab, btn] of tabs) {
      await ev(`document.getElementById('${btn}').click();true`);
      await until(() => ev(`document.getElementById('${btn}')?.getAttribute('aria-selected')==='true'`), `${tab} selected`);
      const stats = await ev(
        `(()=>({width:innerWidth,theme:document.documentElement.dataset.colorTheme,overflow:document.documentElement.scrollWidth>innerWidth+1,tab:document.querySelector('[data-research-tab-btn][aria-selected=true]')?.getAttribute('data-research-tab-btn'),role:document.getElementById('${btn}').getAttribute('role')}))()`,
      );
      assert.equal(stats.width, width);
      assert.equal(stats.theme, theme);
      assert.equal(stats.tab, tab);
      assert.equal(stats.role, "tab");
      assert.equal(stats.overflow, false, JSON.stringify({ width, theme, tab }));
      report.rows.push({ width, theme, tab, overflow: stats.overflow });
    }
    const img = await send("Page.captureScreenshot", { format: "png", captureBeyondViewport: false });
    writeFileSync(join(R, "out", `brief_combined_${width}_${theme}.png`), Buffer.from(img.data, "base64"), { flag: "wx" });
  }
  report.checks.push("eleven tabs at 390/1440 light/dark with tab roles");

  await openPreview();
  await ev("document.getElementById('cioOperatorPaletteOpen').click();true");
  await until(() => ev("document.getElementById('cioOperatorPaletteQuery')?.getAttribute('role')==='combobox'"), "combobox");
  await ev("document.getElementById('cioOperatorPaletteQuery').value='Brief';document.getElementById('cioOperatorPaletteQuery').dispatchEvent(new Event('input'));true");
  await until(() => ev("!!document.querySelector('[data-operator-command=\"tab:brief\"]')"), "brief command");
  await send("Input.dispatchKeyEvent", { type: "keyDown", key: "Escape", code: "Escape", windowsVirtualKeyCode: 27 });
  await send("Input.dispatchKeyEvent", { type: "keyUp", key: "Escape", code: "Escape", windowsVirtualKeyCode: 27 });
  await until(() => ev("document.getElementById('cioOperatorPalette')?.hidden===true"), "palette closed");
  await send("Input.dispatchKeyEvent", { type: "keyDown", key: "?", code: "Slash", windowsVirtualKeyCode: 191 });
  await send("Input.dispatchKeyEvent", { type: "keyUp", key: "?", code: "Slash", windowsVirtualKeyCode: 191 });
  await until(() => ev("document.getElementById('cioOperatorHelp')?.hidden===false"), "help open");
  assert.equal(await ev("document.getElementById('cioOperatorHelp').getAttribute('aria-modal')"), "true");
  await send("Input.dispatchKeyEvent", { type: "keyDown", key: "Escape", code: "Escape", windowsVirtualKeyCode: 27 });
  await send("Input.dispatchKeyEvent", { type: "keyUp", key: "Escape", code: "Escape", windowsVirtualKeyCode: 27 });
  await until(() => ev("document.getElementById('cioOperatorHelp')?.hidden===true"), "help closed");
  report.checks.push("palette Brief command and help keyboard accessibility");

  assert.equal(report.errors.length, 0, JSON.stringify(report.errors));
  assert.equal(misses.length, 0, JSON.stringify(misses));
  console.log("PASS", report.checks.length, "brief combined chrome checks");
} finally {
  report.missingAssets = misses;
  report.requests = apiRequests;
  if (ws) ws.close();
  chrome.kill();
  fixture.close();
  writeFileSync(join(R, "out", "brief_combined_chrome_report_v2.json"), JSON.stringify(report, null, 2), { flag: "wx" });
}
