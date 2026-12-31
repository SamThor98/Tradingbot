/**
 * Union host QA. Ephemeral loopback, not 8182/8183/8000.
 */

import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { createServer } from "node:http";
import { existsSync, mkdirSync, readFileSync, statSync, writeFileSync } from "node:fs";
import { extname, join } from "node:path";
import { fileURLToPath } from "node:url";

const D = fileURLToPath(new URL(".", import.meta.url));
const R = D;
const S = "D:/TradingBot/schwab_skill/webapp/static";
const F = join(R, "out", "combined_asgi");
const OUT = join(D, "out", "macro_digest_union26");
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
const contentType = {
  ".css": "text/css",
  ".js": "text/javascript",
  ".mjs": "text/javascript",
  ".html": "text/html",
  ".json": "application/json",
};
const PINNED = readFileSync(join(R, "MACRO_BRIEF_PUBLIC.json"));
const DIGEST = readFileSync(join(R, "out", "qualification_digest.json"));

let payloadMode = "good";
let payloadDelayMs = 0;
let payloadFetches = 0;
let digestMode = "good";
let digestDelayMs = 0;
let digestFetches = 0;
const fixture = createServer((req, res) => {
  const url = new URL(req.url, "http://local");
  const path = url.pathname;
  const sendJson = (file) => {
    res.writeHead(200, { "content-type": "application/json" });
    res.end(readFileSync(file));
  };
  if (path === "/MACRO_BRIEF_PUBLIC.json") {
    payloadFetches += 1;
    const sendPayload = () => {
      if (payloadMode === "missing") {
        res.writeHead(404, { "content-type": "text/plain" });
        res.end("missing");
        return;
      }
      let body = Buffer.from(PINNED);
      if (payloadMode === "tamper") body[20] ^= 1;
      if (payloadMode === "oversize" || payloadMode === "oversize_no_cl" || payloadMode === "oversize_forged_cl") {
        body = Buffer.concat([body, Buffer.from("xxxx")]);
      }
      if (payloadMode === "invalid") body = Buffer.from("{not-json");
      const headers = { "content-type": "application/json", "cache-control": "no-store" };
      if (payloadMode === "oversize_forged_cl") headers["content-length"] = "12";
      else if (payloadMode !== "oversize_no_cl") headers["content-length"] = String(body.length);
      res.writeHead(200, headers);
      res.end(body);
    };
    if (payloadDelayMs > 0) setTimeout(sendPayload, payloadDelayMs);
    else sendPayload();
    return;
  }
  if (path === "/api/research-desk/alpha-qualification-digest") {
    digestFetches += 1;
    const sendDigest = () => {
      if (digestMode === "missing") {
        res.writeHead(404, { "content-type": "application/json" });
        res.end(JSON.stringify({ authorized: false, reason: "digest_unavailable" }));
        return;
      }
      let body = Buffer.from(DIGEST);
      if (digestMode === "tamper") body[20] ^= 1;
      res.writeHead(200, {
        "content-type": "application/json",
        "cache-control": "no-store",
        "content-length": String(body.length),
      });
      res.end(body);
    };
    if (digestDelayMs > 0) setTimeout(sendDigest, digestDelayMs);
    else sendDigest();
    return;
  }
  if (path === "/api/research-desk/bea-gdp-release") {
    res.writeHead(200, { "content-type": "application/json" });
    res.end(JSON.stringify({ ok: true, data: json(join(R, "data", "bea_gdp_payload.json")), error: null }));
    return;
  }
  if (path === "/api/research-desk/bls-eci-table-a") {
    res.writeHead(200, { "content-type": "application/json" });
    res.end(JSON.stringify({ ok: true, data: json(join(R, "eci_evidence", "data", "eci_payload.json")), error: null }));
    return;
  }
  if (path === "/api/research-desk/fed-g19-release") {
    res.writeHead(200, { "content-type": "application/json" });
    res.end(JSON.stringify({ ok: true, data: json(join(R, "g19_evidence", "data", "g19_payload.json")), error: null }));
    return;
  }
  if (path === "/api/research-desk/current-sector-breadth") {
    res.writeHead(200, { "content-type": "application/json" });
    res.end(readFileSync(join(R, "out", "sector_breadth.json")));
    return;
  }
  if (path === "/api/research-desk/housing-rendered") {
    res.writeHead(200, { "content-type": "application/json" });
    res.end(JSON.stringify({ ok: true, data: json(join(R, "data", "housing_payload.json")), error: null }));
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
  if (path === "/api/research-desk/weekly-stage-context") {
    res.writeHead(200, { "content-type": "application/json" });
    res.end(readFileSync(join(R, "snapshot.json")));
    return;
  }
  if (path === "/api/research-desk/cvx-annual-cash") {
    const payload = json(join(R, "out", "cvx_annual_cash.json"));
    res.writeHead(200, { "content-type": "application/json" });
    res.end(JSON.stringify({ ok: true, data: payload, error: null }));
    return;
  }
  if (path === "/api/research-desk/msft-annual-cash") {
    const payload = json(join(R, "out", "msft_annual_cash.json"));
    res.writeHead(200, { "content-type": "application/json" });
    res.end(JSON.stringify({ ok: true, data: payload, error: null }));
    return;
  }
  if (path === "/api/research-desk/treasury-curve") {
    res.writeHead(200, { "content-type": "application/json" });
    res.end(readFileSync(join(R, "treasury_curve.json")));
    return;
  }
  if (path === "/api/research-desk/jolts") {
    const payload = json(join(R, "jolts", "out", "jolts.json"));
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
const profile = join(D, "out", `qa_macro_digest_union26_profile_${Date.now()}`);
mkdirSync(profile);
const chrome = spawn(
  "C:/Program Files/Google/Chrome/Application/chrome.exe",
  [
    "--headless=new",
    "--disable-gpu",
    "--disable-background-networking",
    "--disable-sync",
    "--disable-http-cache",
    "--disk-cache-size=0",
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
const report = { port, rows: [], failClosed: [], errors: [] };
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
  await send("Page.enable");
  await send("Runtime.enable");

  async function openOverview() {
    await until(
      () => ev("document.getElementById('macroOverviewDetails')?.dataset.macroOverviewHostBound === 'true'"),
      "overview host bound",
    );
    const collapsed = await ev("document.getElementById('macroOverviewDetails').open === false");
    assert.equal(collapsed, true);
    await ev("document.getElementById('macroOverviewSummary').focus()");
    await send("Input.dispatchKeyEvent", { type: "rawKeyDown", key: "Enter", code: "Enter", windowsVirtualKeyCode: 13, nativeVirtualKeyCode: 13 });
    await send("Input.dispatchKeyEvent", { type: "char", key: "Enter", code: "Enter", text: "\r", unmodifiedText: "\r", windowsVirtualKeyCode: 13 });
    await send("Input.dispatchKeyEvent", { type: "keyUp", key: "Enter", code: "Enter", windowsVirtualKeyCode: 13, nativeVirtualKeyCode: 13 });
    let openedBy = "enter";
    if (!(await ev("document.getElementById('macroOverviewDetails').open === true"))) {
      await send("Input.dispatchKeyEvent", { type: "rawKeyDown", key: " ", code: "Space", windowsVirtualKeyCode: 32, nativeVirtualKeyCode: 32 });
      await send("Input.dispatchKeyEvent", { type: "char", key: " ", code: "Space", text: " ", unmodifiedText: " ", windowsVirtualKeyCode: 32 });
      await send("Input.dispatchKeyEvent", { type: "keyUp", key: " ", code: "Space", windowsVirtualKeyCode: 32, nativeVirtualKeyCode: 32 });
      openedBy = "space";
    }
    if (!(await ev("document.getElementById('macroOverviewDetails').open === true"))) {
      await ev("document.getElementById('macroOverviewSummary').click()");
      openedBy = "click_after_keyboard_focus";
    }
    await until(() => ev("document.getElementById('macroOverviewDetails').open === true"), "overview expanded");
    return openedBy;
  }

  async function openFoundations() {
    await ev("document.querySelector('[data-research-tab-btn=\"foundations\"]').click(); true");
    await until(() => ev("document.getElementById('researchFoundationsSection').hidden === false"), "foundations visible");
  }

  for (const [width, theme] of VIEWPORTS) {
    payloadMode = "good";
    digestMode = "good";
    payloadDelayMs = 0;
    digestDelayMs = 0;
    await send("Emulation.setDeviceMetricsOverride", {
      width,
      height: 900,
      deviceScaleFactor: 1,
      mobile: width < 800,
    });
    await send("Page.navigate", { url: `http://127.0.0.1:${port}/` });
    await until(
      () => ev("document.getElementById('cioPreviewThemeSelect')?.dataset.previewThemeBound === '1' && document.getElementById('macroOverviewMount') !== null"),
      "theme bound",
    );
    await ev(`(() => {
      const theme = ${JSON.stringify(theme)};
      const select = document.getElementById("cioPreviewThemeSelect");
      select.value = theme;
      select.dispatchEvent(new Event("change", { bubbles: true }));
      return document.documentElement.dataset.colorTheme === theme;
    })()`);
    await until(() => ev(`document.documentElement.dataset.colorTheme === ${JSON.stringify(theme)}`), "theme applied");
    const fetchesBefore = payloadFetches;
    const idle = await ev(`(() => ({
      open: document.getElementById('macroOverviewDetails').open,
      rows: document.querySelectorAll('#macroOverviewMount [data-indicator-id]').length,
    }))()`);
    assert.equal(idle.open, false);
    assert.equal(idle.rows, 0);
    assert.equal(payloadFetches, fetchesBefore);
    const openedBy = await openOverview();
    await until(
      () => ev("document.getElementById('macroOverviewMount').getAttribute('data-macro-overview-state') === 'ready'"),
      "overview ready",
    );
    const macro = await ev(`(() => {
      const root = document.getElementById('macroOverviewMount');
      const text = root.innerText;
      return {
        rows: root.querySelectorAll('[data-indicator-id]').length,
        groups: root.querySelectorAll('[data-dataset-id]').length,
        iframe: document.querySelectorAll('iframe').length,
        overflow: document.documentElement.scrollWidth > document.documentElement.clientWidth + 1,
        g17: text.includes('fed_g17 publication is date-only. Publication time Unknown.'),
        g19: text.includes('fed_g19 publication is date-only. Publication time Unknown.'),
        theme: document.documentElement.dataset.colorTheme,
      };
    })()`);
    assert.equal(macro.rows, 29);
    assert.equal(macro.groups, 12);
    assert.equal(macro.iframe, 0);
    assert.equal(macro.overflow, false);
    assert.equal(macro.g17, true);
    assert.equal(macro.g19, true);
    assert.equal(macro.theme, theme);
    await openFoundations();
    await until(
      () => ev("document.querySelector('#researchAlphaQualificationDigestHost [data-aqd-status=\"ready\"]') !== null"),
      "digest ready",
    );
    const digest = await ev(`(() => {
      const host = document.getElementById('researchAlphaQualificationDigestHost');
      return {
        ready: host.querySelector('[data-aqd-status="ready"]') !== null,
        headline: host.innerText.includes('No alpha is qualified.'),
        promotion: host.querySelector('[data-aqd-promotion="false"]') !== null,
        overflow: document.documentElement.scrollWidth > document.documentElement.clientWidth + 1,
        macroRows: document.querySelectorAll('#macroOverviewMount [data-indicator-id]').length,
        macroOpen: document.getElementById('macroOverviewDetails').open,
      };
    })()`);
    assert.equal(digest.ready, true);
    assert.equal(digest.headline, true);
    assert.equal(digest.promotion, true);
    assert.equal(digest.overflow, false);
    assert.equal(digest.macroOpen, false);
    report.rows.push({ width, theme, openedBy, ...macro, digestReady: digest.ready, digestHeadline: digest.headline });
    if (width === 1440 && theme === "light") {
      const shot = await send("Page.captureScreenshot", { format: "png" });
      writeFileSync(join(OUT, "viewport_1440_light.png"), Buffer.from(shot.result.data, "base64"));
    }
  }

  payloadMode = "good";
  digestMode = "good";
  payloadDelayMs = 700;
  digestDelayMs = 700;
  await send("Page.navigate", { url: `http://127.0.0.1:${port}/` });
  await until(() => ev("document.getElementById('macroOverviewDetails')?.dataset.macroOverviewHostBound === 'true'"), "cross page");
  await openOverview();
  await until(() => ev("document.getElementById('macroOverviewMount').getAttribute('data-macro-overview-state') === 'loading'"), "cross macro loading");
  await openFoundations();
  await sleep(1100);
  const crossed = await ev(`(() => ({
    briefHidden: document.getElementById('operatorBriefPanel').hidden,
    macroRows: document.querySelectorAll('#macroOverviewMount [data-indicator-id]').length,
    macroFail: document.getElementById('macroOverviewMount').innerText.includes('Fail closed'),
    digestReady: document.querySelector('#researchAlphaQualificationDigestHost [data-aqd-status="ready"]') !== null,
    digestIdle: document.getElementById('researchAlphaQualificationDigestHost').innerText.includes('Open Foundations to load the sealed qualification digest'),
  }))()`);
  assert.equal(crossed.briefHidden, true);
  assert.equal(crossed.macroRows, 0);
  assert.equal(crossed.macroFail, false);
  assert.equal(crossed.digestReady, true);
  payloadDelayMs = 0;
  digestDelayMs = 0;
  await ev("document.querySelector('[data-research-tab-btn=\"brief\"]').click(); true");
  await until(() => ev("document.getElementById('operatorBriefPanel').hidden === false"), "cross return brief");
  const returned = await ev(`(() => ({
    digestIdle: document.getElementById('researchAlphaQualificationDigestHost').innerText.includes('Open Foundations to load the sealed qualification digest'),
    digestReady: document.querySelector('#researchAlphaQualificationDigestHost [data-aqd-status="ready"]') !== null,
    macroOpen: document.getElementById('macroOverviewDetails').open,
  }))()`);
  assert.equal(returned.digestIdle, true);
  assert.equal(returned.digestReady, false);
  assert.equal(returned.macroOpen, false);
  report.crossNav = { crossed, returned };

  digestMode = "good";
  digestDelayMs = 700;
  await send("Page.navigate", { url: `http://127.0.0.1:${port}/` });
  await until(() => ev("document.getElementById('cioPreviewThemeSelect')?.dataset.previewThemeBound === '1'"), "digest overlay page");
  await openFoundations();
  await sleep(80);
  await ev("document.getElementById('cioOperatorEarningsOpen').click(); true");
  await until(() => ev("document.getElementById('researchEarningsCalendarSection').hidden === false"), "digest overlay");
  await sleep(1000);
  const overlayDigest = await ev(`(() => ({
    ready: document.querySelector('#researchAlphaQualificationDigestHost [data-aqd-status="ready"]') !== null,
    idle: document.getElementById('researchAlphaQualificationDigestHost').innerText.includes('Open Foundations to load the sealed qualification digest'),
  }))()`);
  assert.equal(overlayDigest.ready, false);
  assert.equal(overlayDigest.idle, true);
  await ev("document.querySelector('[data-rec-return]')?.click(); true");
  await until(() => ev("document.getElementById('researchFoundationsSection').hidden === false"), "digest overlay return");
  await until(
    () => ev("document.querySelector('#researchAlphaQualificationDigestHost [data-aqd-status=\"ready\"]') !== null"),
    "digest after overlay return",
  );
  digestDelayMs = 0;
  report.digestOverlay = overlayDigest;

  payloadMode = "good";
  payloadDelayMs = 700;
  await send("Page.navigate", { url: `http://127.0.0.1:${port}/` });
  await until(() => ev("document.getElementById('macroOverviewDetails')?.dataset.macroOverviewHostBound === 'true'"), "macro overlay page");
  await openOverview();
  await until(() => ev("document.getElementById('macroOverviewMount').getAttribute('data-macro-overview-state') === 'loading'"), "macro overlay loading");
  await ev("document.getElementById('cioOperatorFinancingOpen').click(); true");
  await until(() => ev("document.getElementById('researchCompanyFinancingSection').hidden === false"), "macro financing overlay");
  await sleep(1000);
  const overlayMacro = await ev(`(() => ({
    rows: document.querySelectorAll('#macroOverviewMount [data-indicator-id]').length,
    fail: document.getElementById('macroOverviewMount').innerText.includes('Fail closed'),
    open: document.getElementById('macroOverviewDetails').open,
  }))()`);
  assert.equal(overlayMacro.rows, 0);
  assert.equal(overlayMacro.fail, false);
  assert.equal(overlayMacro.open, false);
  payloadDelayMs = 0;
  report.macroOverlay = overlayMacro;

  payloadMode = "tamper";
  digestMode = "tamper";
  await send("Page.navigate", { url: `http://127.0.0.1:${port}/` });
  await until(() => ev("document.getElementById('macroOverviewDetails')?.dataset.macroOverviewHostBound === 'true'"), "tamper page");
  await openOverview();
  await until(() => ev("document.getElementById('macroOverviewMount').getAttribute('data-macro-overview-state') === 'fail'"), "macro tamper");
  const macroTamper = await ev(`(() => ({
    rows: document.querySelectorAll('#macroOverviewMount [data-indicator-id]').length,
    fail: document.getElementById('macroOverviewMount').innerText.includes('Fail closed'),
  }))()`);
  assert.equal(macroTamper.rows, 0);
  assert.equal(macroTamper.fail, true);
  await openFoundations();
  await until(
    () => ev("document.querySelector('#researchAlphaQualificationDigestHost [data-aqd-status=\"denied\"]') !== null"),
    "digest tamper",
  );
  const digestTamper = await ev(`(() => ({
    denied: document.querySelector('#researchAlphaQualificationDigestHost [data-aqd-status="denied"]') !== null,
    ready: document.querySelector('#researchAlphaQualificationDigestHost [data-aqd-status="ready"]') !== null,
    alpha: document.getElementById('researchAlphaQualificationDigestHost').innerText.includes('No alpha is qualified.'),
  }))()`);
  assert.equal(digestTamper.denied, true);
  assert.equal(digestTamper.ready, false);
  report.failClosed.push({ mode: "tamper", macroTamper, digestTamper });

  payloadMode = "good";
  digestMode = "good";
  for (const mode of ["missing", "oversize", "invalid"]) {
    payloadMode = mode;
    await send("Page.navigate", { url: `http://127.0.0.1:${port}/` });
    await until(
      () => ev("document.getElementById('macroOverviewDetails')?.dataset.macroOverviewHostBound === 'true'"),
      mode,
    );
    await openOverview();
    await until(
      () => ev("document.getElementById('macroOverviewMount').getAttribute('data-macro-overview-state') === 'fail'"),
      mode + " fail",
    );
    const state = await ev(`(() => ({
      rows: document.querySelectorAll('#macroOverviewMount [data-indicator-id]').length,
      fail: document.getElementById('macroOverviewMount').innerText.includes('Fail closed'),
    }))()`);
    assert.equal(state.rows, 0);
    assert.equal(state.fail, true);
    report.failClosed.push({ mode, ...state });
  }

  writeFileSync(join(OUT, "ui_verify.json"), `${JSON.stringify(report, null, 2)}\n`);
  console.log(JSON.stringify({
    ok: true,
    port,
    viewports: report.rows.length,
    failClosed: report.failClosed.length,
    crossNav: Boolean(report.crossNav),
    errors: report.errors,
  }));
} finally {
  if (ws) ws.close();
  chrome.kill();
  fixture.close();
}
