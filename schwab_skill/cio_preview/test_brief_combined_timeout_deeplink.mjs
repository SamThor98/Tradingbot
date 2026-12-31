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
const hanging = [];
let hangSources = false;
const json = (p) => JSON.parse(readFileSync(p, "utf8"));
const contentType = { ".css": "text/css", ".js": "text/javascript", ".html": "text/html" };
const listed = new Set(
  [...readFileSync(join(R, "preview_app.py"), "utf8").matchAll(/^\s*"([^"]+)": (?:STATIC_DIR|PREVIEW_ROOT)/gm)].map((m) => m[1]),
);
const fixture = createServer((req, res) => {
  const url = new URL(req.url, "http://local");
  const path = url.pathname;
  if (path.startsWith("/api/research-desk/")) {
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
    if (hangSources && stem === "source-coverage") {
      res.writeHead(200, { "content-type": "application/json" });
      res.write('{"ok":true,"data":');
      hanging.push(res);
      return;
    }
    res.writeHead(200, { "content-type": "application/json" });
    res.end(JSON.stringify(payload));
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
const profile = join(R, "out", "qa_brief_combined_timeout_profile_v8");
assert(!existsSync(profile));
mkdirSync(profile);
const chrome = spawn(
  "C:/Program Files/Google/Chrome/Application/chrome.exe",
  ["--headless=new", "--disable-gpu", "--disable-background-networking", "--disable-sync", "--no-first-run", "--remote-debugging-port=0", `--user-data-dir=${profile}`, "about:blank"],
  { windowsHide: true, stdio: "ignore" },
);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
async function until(f, msg, ms = 25000) {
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
const report = { source: "brief combined timeout/deeplink fixture; not live", checks: [], errors: [] };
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
      () =>
        ev(
          "!!document.getElementById('cioOperatorPaletteOpen') && document.getElementById('cioPreviewTabBrief')?.getAttribute('aria-selected')==='true' && !!document.getElementById('operatorBriefHeading')",
        ),
      "brief initialized",
    );
  }

  hangSources = true;
  const started = Date.now();
  await openPreview();
  await until(() => ev("document.getElementById('operatorBriefPanel')?.dataset.asyncState === 'degraded'"), "source body timeout degraded", 20000);
  const elapsed = Date.now() - started;
  assert.ok(elapsed >= 11000, `timeout too fast ${elapsed}`);
  const timeoutText = await ev("document.getElementById('operatorBriefMount').innerText");
  assert.match(timeoutText, /Some envelopes unavailable or mismatched/);
  await ev("document.querySelector('.ob-loads')?.setAttribute('open','');true");
  const loadText = await ev("document.querySelector('.ob-loads')?.innerText || ''");
  assert.match(loadText, /Unavailable\s+sources/i);
  assert.equal(/Verified\s+sources/i.test(loadText), false);
  report.checks.push("hanging source-coverage JSON body times out and stays degraded");
  report.timeout_ms = elapsed;

  hangSources = false;
  for (const res of hanging) {
    try {
      res.end();
    } catch {}
  }
  hanging.length = 0;
  await ev("document.getElementById('operatorBriefRefresh').click();true");
  await until(
    () =>
      ev(
        "['ready','slow'].includes(document.getElementById('operatorBriefSection')?.dataset.obStatus) && /1469/.test(document.getElementById('operatorBriefMount')?.innerText || '') && /Stored evidence loaded/.test(document.getElementById('operatorBriefLive')?.textContent || '')",
      ),
    "brief recovered",
  );
  const recovered = await ev("document.getElementById('operatorBriefMount').innerText");
  assert.match(recovered, /1469/);
  assert.match(recovered, /1497/);
  await ev("document.querySelector('.ob-loads')?.setAttribute('open','');true");
  assert.match(await ev("document.querySelector('.ob-loads')?.innerText || ''"), /Loaded\s+sources/i);
  assert.equal(/Unavailable\s+sources/i.test(await ev("document.querySelector('.ob-loads')?.innerText || ''")), false);
  report.checks.push("Brief recovers measured screener 1469 / 1497 after timeout");

  const links = [
    ["researchCompanyOperatingHistorySection", "cioPreviewTabCompanyHistory", "researchCompanyOperatingHistorySection", "?tab=company-history"],
    ["researchDriverStudiesSection", "cioPreviewTabDrivers", "researchDriverStudiesSection", "?tab=drivers"],
    ["researchSourceCoverageSection", "cioPreviewTabSources", "researchSourceCoverageSection", "?tab=sources"],
  ];
  for (const [section, tabBtn, focusId, search] of links) {
    await ev("document.getElementById('cioPreviewTabBrief').click();true");
    await until(() => ev("document.getElementById('cioPreviewTabBrief')?.getAttribute('aria-selected')==='true'"), "back to brief");
    await until(() => ev("!!document.querySelector('[data-ob-deeplink]')"), "deeplinks ready");
    await ev(`document.querySelector('[data-ob-deeplink="${section}"]').click();true`);
    await until(() => ev(`document.getElementById('${tabBtn}')?.getAttribute('aria-selected')==='true'`), `${tabBtn} selected`);
    await until(
      () => ev(`document.activeElement?.id==='${focusId}' || document.getElementById('${focusId}')?.contains(document.activeElement)`),
      `${focusId} focused`,
    );
    const actualSearch = await ev("location.search");
    if (search === "?tab=company-history") {
      assert.match(actualSearch, /^\?tab=company-history(?:&ticker=AAPL&as_of=2026-12-29)?$/);
    } else {
      assert.equal(actualSearch, search);
    }
  }
  report.checks.push("Company, Drivers, and Sources deep links activate tab and focus actual section");

  await ev("document.getElementById('cioPreviewTabBrief').click();true");
  await until(() => ev("document.getElementById('cioPreviewTabBrief')?.getAttribute('aria-selected')==='true'"), "brief for closure");
  await until(
    () =>
      ev(
        "['ready','slow'].includes(document.getElementById('operatorBriefSection')?.dataset.obStatus) && !!document.querySelector('[data-ob-deeplink=\"researchCachedScreenerSection\"]')",
      ),
    "screener deeplink after brief reload",
  );
  await ev("document.querySelector('[data-ob-deeplink=\"researchCachedScreenerSection\"]').setAttribute('data-ob-deeplink','notARealSection');document.querySelector('[data-ob-deeplink=\"notARealSection\"]').click();true");
  await sleep(300);
  assert.equal(await ev("document.getElementById('cioPreviewTabBrief')?.getAttribute('aria-selected')"), "true");
  assert.equal(await ev("location.pathname + location.search"), "/");
  assert.match(await ev("document.getElementById('operatorBriefLive')?.textContent || ''"), /unsupported_id/);
  report.checks.push("unsupported Brief section id does not call host tab change");

  assert.equal(report.errors.length, 0, JSON.stringify(report.errors));
  console.log("PASS", report.checks.length, "brief combined timeout/deeplink checks");
} finally {
  for (const res of hanging) {
    try {
      res.end();
    } catch {}
  }
  if (ws) ws.close();
  chrome.kill();
  fixture.close();
  writeFileSync(join(R, "out", "brief_combined_timeout_deeplink_report_v8.json"), JSON.stringify(report, null, 2), { flag: "wx" });
}
