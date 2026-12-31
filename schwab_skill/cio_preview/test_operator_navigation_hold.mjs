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
let delayKey = "";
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
        : stem === "candidate-company-operating-history" && ["CAT", "WMT", "MSFT"].includes(t)
          ? t === "MSFT"
            ? "candidate-company-operating-history.json"
            : `${t}_candidate.json`
          : `${stem}.json`;
    let payload = { ok: false, error: "fixture unavailable" };
    const p = join(F, file);
    if (existsSync(p)) payload = json(p);
    if (stem === "company-operating-history" && t !== "AAPL") payload = { ok: false, error: "fixture unavailable" };
    if (stem === "candidate-company-operating-history" && t === "MSFT" && payload?.data?.ticker !== "MSFT") {
      payload = { ok: false, error: "fixture unavailable" };
    }
    const send = () => {
      res.writeHead(200, { "content-type": "application/json" });
      res.end(JSON.stringify(payload));
    };
    if (delayKey && `${stem}:${t || ""}` === delayKey) setTimeout(send, 1000);
    else send();
    return;
  }
  let p = null;
  if (path === "/" || path === "/index.html") p = join(R, "index.html");
  else if (listed.has(path)) {
    const file = path.split("/").pop();
    p = localModule.has(file) || !path.startsWith("/static/") ? join(R, file) : join(S, path.slice(8));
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
const profile = join(R, "out", "qa_operator_nav_hold_chrome_v4");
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
const report = { source: "targeted HOLD fixture; not live", checks: [], errors: [] };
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
  async function openPreview(url = origin) {
    await send("Emulation.setDeviceMetricsOverride", { width: 1440, height: 900, deviceScaleFactor: 1, mobile: false });
    await send("Page.navigate", { url });
    await until(
      () => ev("document.getElementById('researchDriverStudiesSection')?.dataset.asyncState !== 'idle' && !!document.getElementById('cioOperatorPaletteOpen')"),
      "preview initialized",
    );
  }

  delayKey = "company-operating-history:AAPL";
  await openPreview();
  await ev("document.getElementById('cioPreviewTabCompanyHistory').click();true");
  await until(() => ev("!!document.querySelector('[data-company-history-ticker=AAPL]')"), "company buttons");
  await ev("document.querySelector('[data-company-history-ticker=AAPL]').click();true");
  await sleep(80);
  await ev("document.getElementById('cioOperatorReset').click();true");
  await until(() => ev("document.getElementById('cioPreviewTabDrivers')?.getAttribute('aria-selected')==='true' && location.search===''"), "reset drivers");
  await sleep(1200);
  assert.equal(await ev("document.getElementById('cioPreviewTabDrivers')?.getAttribute('aria-selected')"), "true");
  assert.equal(await ev("!!document.querySelector('[data-company-history-ticker=AAPL][aria-pressed=true]') && !!document.querySelector('.research-company-operating-history, [data-company-history-ticker]') && document.getElementById('researchCompanyOperatingHistorySection')?.hidden === false"), false);
  assert.equal(await ev("location.pathname + location.search"), "/");
  delayKey = "";
  report.checks.push("delayed AAPL load cannot repaint after Reset");

  await openPreview(`${origin}?ticker=GOOG&as_of=2026-12-29`);
  await until(() => ev("document.getElementById('cioOperatorStatus')?.textContent.includes('URL rejected: alias_substitution_forbidden')"), "rejection notice");
  assert.equal(await ev("location.search"), "");
  report.checks.push("URL rejection notice preserved");

  await openPreview(`${origin}?tab=risk&ticker=AMAT&as_of=2026-12-29`);
  await until(() => ev("document.getElementById('cioOperatorStatus')?.textContent.includes('URL rejected: ticker_requires_company_history')"), "conflict notice");
  report.checks.push("non-company tab+ticker rejected");

  await openPreview();
  await ev("document.getElementById('cioPreviewTabCompanyHistory').click();true");
  await until(() => ev("!!document.querySelector('[data-company-history-ticker=AMAT]')"), "semicap buttons");
  await ev("document.querySelector('[data-company-history-ticker=AMAT]').click();true");
  await until(() => ev("!!document.querySelector('[data-semicap-ticker=AMAT]')"), "AMAT loaded");
  assert.match(await ev("location.search"), /ticker=AMAT/);
  await ev("document.querySelector('[data-company-history-ticker=LRCX]').click();true");
  await until(() => ev("!!document.querySelector('[data-semicap-ticker=LRCX]')"), "LRCX loaded");
  assert.match(await ev("location.search"), /ticker=LRCX/);
  assert.equal((await ev("location.search")).includes("AMAT"), false);
  const reloadUrl = origin.replace(/\/$/, "") + (await ev("location.pathname + location.search"));
  await openPreview(reloadUrl.startsWith("http") ? reloadUrl : origin + (await ev("location.search")));
  await until(() => ev("!!document.querySelector('[data-operator-company-load=LRCX]')"), "reload armed LRCX");
  assert.match(await ev("location.search"), /ticker=LRCX/);
  report.checks.push("direct AMAT to LRCX syncs URL and reload restores LRCX");

  await ev("document.querySelector('[data-operator-company-load=LRCX]').click();true");
  await until(() => ev("!!document.querySelector('[data-semicap-ticker=LRCX]')"), "reload load LRCX");
  await ev("document.getElementById('cioPreviewTabDrivers').click();true");
  await until(() => ev("document.getElementById('cioPreviewTabDrivers')?.getAttribute('aria-selected')==='true'"), "drivers");
  assert.equal((await ev("location.search")).includes("ticker="), false);
  await ev("document.getElementById('cioPreviewTabRisk').click();true");
  await until(() => ev("document.getElementById('cioPreviewTabRisk')?.getAttribute('aria-selected')==='true'"), "risk");
  assert.equal(await ev("location.search"), "?tab=risk");
  report.checks.push("Drivers then Risk after Company drop retained ticker");

  await ev("document.getElementById('cioPreviewTabCompanyHistory').click();true");
  await until(() => ev("!!document.querySelector('[data-company-history-ticker=NVDA]')"), "nvda button");
  await ev("document.querySelector('[data-company-history-ticker=NVDA]').click();true");
  await until(() => ev("location.search.includes('ticker=NVDA')"), "missing NVDA url");
  report.checks.push("missing direct NVDA load still syncs URL");

  await openPreview();
  await ev("document.getElementById('cioOperatorPaletteOpen').click();true");
  await until(() => ev("document.getElementById('cioOperatorPaletteQuery')?.getAttribute('role')==='combobox'"), "combobox");
  const firstActive = await ev("document.getElementById('cioOperatorPaletteQuery').getAttribute('aria-activedescendant')");
  assert.equal(firstActive, "cioOperatorOption0");
  await send("Input.dispatchKeyEvent", { type: "keyDown", key: "ArrowDown", code: "ArrowDown", windowsVirtualKeyCode: 40 });
  await send("Input.dispatchKeyEvent", { type: "keyUp", key: "ArrowDown", code: "ArrowDown", windowsVirtualKeyCode: 40 });
  await until(() => ev("document.getElementById('cioOperatorPaletteQuery')?.getAttribute('aria-activedescendant')==='cioOperatorOption1'"), "active descendant");
  assert.equal(await ev("document.getElementById('cioOperatorOption1')?.classList.contains('cio-operator-active')"), true);
  await ev("document.getElementById('cioOperatorPaletteQuery').value='AAPL';document.getElementById('cioOperatorPaletteQuery').dispatchEvent(new Event('input'));true");
  await ev("document.querySelector('[data-operator-command=\"ticker:AAPL\"]').click();true");
  await until(() => ev("document.querySelector('[data-operator-armed=AAPL]')?.dataset.operatorProfile==='reviewed_live'"), "AAPL profile");
  assert.equal(await ev("document.querySelector('[data-operator-armed=AAPL]').dataset.operatorLane"), "original");
  await ev("document.getElementById('cioOperatorPaletteOpen').click();true");
  await ev("document.getElementById('cioOperatorPaletteQuery').value='MSFT';document.getElementById('cioOperatorPaletteQuery').dispatchEvent(new Event('input'));true");
  await until(() => ev("!!document.querySelector('[data-operator-command=\"ticker:MSFT\"]')"), "MSFT command");
  await ev("document.querySelector('[data-operator-command=\"ticker:MSFT\"]').click();true");
  await until(() => ev("document.querySelector('[data-operator-armed=MSFT]')?.dataset.operatorProfile==='candidate_reviewed_quarantine'"), "MSFT profile");
  await ev("document.getElementById('cioOperatorPaletteOpen').click();true");
  await ev("document.getElementById('cioOperatorPaletteQuery').value='WMT';document.getElementById('cioOperatorPaletteQuery').dispatchEvent(new Event('input'));true");
  await until(() => ev("!!document.querySelector('[data-operator-command=\"ticker:WMT\"]')"), "WMT command");
  await ev("document.querySelector('[data-operator-command=\"ticker:WMT\"]').click();true");
  await until(() => ev("document.querySelector('[data-operator-armed=WMT]')?.dataset.operatorProfile==='shard_reviewed_quarantine'"), "WMT profile");
  report.checks.push("combobox active descendant and exact source profiles");

  await openPreview();
  await ev("document.getElementById('cioOperatorPaletteOpen').focus();true");
  await ev("document.getElementById('cioOperatorPaletteOpen').click();true");
  await until(() => ev("document.activeElement?.id==='cioOperatorPaletteQuery'"), "palette open");
  await ev("document.getElementById('cioOperatorPaletteQuery').value='help';document.getElementById('cioOperatorPaletteQuery').dispatchEvent(new Event('input'));true");
  await ev("document.querySelector('[data-operator-command=help]').click();true");
  await until(() => ev("document.activeElement?.id==='cioOperatorHelpClose'"), "help focused");
  await send("Input.dispatchKeyEvent", { type: "keyDown", key: "Tab", code: "Tab", windowsVirtualKeyCode: 9 });
  await send("Input.dispatchKeyEvent", { type: "keyUp", key: "Tab", code: "Tab", windowsVirtualKeyCode: 9 });
  assert.equal(await ev("document.getElementById('cioOperatorHelp').contains(document.activeElement)"), true);
  await send("Input.dispatchKeyEvent", { type: "keyDown", key: "Escape", code: "Escape", windowsVirtualKeyCode: 27 });
  await send("Input.dispatchKeyEvent", { type: "keyUp", key: "Escape", code: "Escape", windowsVirtualKeyCode: 27 });
  await until(() => ev("document.getElementById('cioOperatorHelp')?.hidden===true"), "help closed");
  assert.equal(await ev("document.activeElement?.id"), "cioOperatorPaletteOpen");
  report.checks.push("palette to help keeps original invoker and traps Tab");

  assert.equal(report.errors.length, 0, JSON.stringify(report.errors));
  console.log("PASS", report.checks.length, "HOLD checks");
} finally {
  report.missingAssets = misses;
  report.requests = apiRequests;
  if (ws) ws.close();
  chrome.kill();
  fixture.close();
  writeFileSync(join(R, "out", "operator_navigation_hold_report_v4.json"), JSON.stringify(report, null, 2), { flag: "wx" });
}
