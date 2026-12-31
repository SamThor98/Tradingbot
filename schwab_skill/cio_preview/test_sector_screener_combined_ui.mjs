/**
 * Combined sector + screener host QA. Ephemeral loopback, not 8182/8183/8000.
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
const OUT = join(R, "out", "sector_screener_combined_ui");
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
const contentType = { ".css": "text/css", ".js": "text/javascript", ".html": "text/html" };

const fixture = createServer((req, res) => {
  const url = new URL(req.url, "http://local");
  const path = url.pathname;
  const sendJson = (file) => {
    res.writeHead(200, { "content-type": "application/json" });
    res.end(readFileSync(file));
  };
  if (path === "/api/research-desk/current-sector-breadth") {
    if (url.search !== "?as_of=2026-12-29") {
      res.writeHead(400, { "content-type": "application/json" });
      res.end(JSON.stringify({ status: "invalid", reason: "fixed_cutoff_required" }));
      return;
    }
    res.writeHead(200, { "content-type": "application/json" });
    res.end(readFileSync(join(R, "out", "sector_breadth.json")));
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
    const alt = join(R, "out", "parent_live_51", `${stem}.json`);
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
const profile = join(R, "out", `qa_sector_screener_combined_profile_${Date.now()}`);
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
          "(document.getElementById('operatorBriefPanel')?.dataset.asyncState === 'ready' || document.getElementById('operatorBriefPanel')?.dataset.asyncState === 'degraded') && !!document.querySelector('[data-research-tab-btn=\"terrain\"]')",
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
    await ev("document.querySelector('[data-research-tab-btn=\"terrain\"]').click(); true");
    await until(
      () => ev("document.getElementById('sector-breadth-card')?.dataset.sectorBreadthState === 'ready'"),
      "sector-ready",
    );
    const sector = await ev(`(() => {
      const card = document.getElementById("sector-breadth-card");
      const rows = [...document.querySelectorAll("#sector-breadth-body tr")];
      const unknown = rows.find((row) => row.dataset.unknown === "true");
      return {
        state: card.dataset.sectorBreadthState,
        summary: document.getElementById("sector-breadth-summary").innerText,
        rowCount: rows.length,
        unknownText: unknown ? unknown.textContent : "",
        unknownNames: unknown ? unknown.querySelector("td")?.textContent : "",
        unknownList: document.getElementById("sector-breadth-unknown").innerText,
        unknownCount: document.querySelectorAll("#sector-breadth-unknown li").length,
      };
    })()`);
    assert.equal(sector.state, "ready");
    assert.equal(sector.rowCount, 12);
    assert.match(sector.summary, /1452/);
    assert.match(sector.summary, /17/);
    assert.match(sector.summary, /Unknown sector/);
    assert.match(sector.unknownText, /Unknown sector \(UNKNOWN\)/);
    assert.equal(sector.unknownNames, "17");
    assert.equal(sector.unknownCount, 17);
    assert.match(sector.unknownList, /AVPT/);
    await ev("document.getElementById('sector-breadth-card').scrollIntoView({behavior:'instant', block:'start'}); true");
    const sectorShot = await send("Page.captureScreenshot", { format: "png" });
    writeFileSync(join(OUT, `sector_${width}_${theme}.png`), Buffer.from(sectorShot.result.data, "base64"));
    await ev("document.querySelector('#sector-breadth-body tr[data-unknown=\"true\"]').scrollIntoView({behavior:'instant', block:'center'}); true");
    const unknownShot = await send("Page.captureScreenshot", { format: "png" });
    writeFileSync(join(OUT, `sector_unknown_${width}_${theme}.png`), Buffer.from(unknownShot.result.data, "base64"));

    await ev("document.querySelector('[data-research-tab-btn=\"screener\"]').click(); true");
    await until(
      () =>
        ev(
          "document.querySelector('[data-research-tab-btn=\"screener\"]').getAttribute('aria-selected') === 'true' && !!document.querySelector('[data-cached-screener-retrieval]')",
        ),
      "screener",
    );
    await ev("document.querySelector('[data-cached-screener-retrieval]')?.scrollIntoView({behavior:'instant', block:'center'}); true");
    const retrievalShot = await send("Page.captureScreenshot", { format: "png" });
    writeFileSync(join(OUT, `screener_retrieval_${width}_${theme}.png`), Buffer.from(retrievalShot.result.data, "base64"));
    await ev("document.querySelector('[data-cached-screener-sort-field]')?.scrollIntoView({behavior:'instant', block:'center'}); document.getElementById('researchCachedScreenerSection')?.focus(); true");
    let focusedSort = false;
    for (let i = 0; i < 40; i += 1) {
      await send("Input.dispatchKeyEvent", { type: "keyDown", key: "Tab", code: "Tab", windowsVirtualKeyCode: 9 });
      await send("Input.dispatchKeyEvent", { type: "keyUp", key: "Tab", code: "Tab", windowsVirtualKeyCode: 9 });
      focusedSort = await ev("document.activeElement?.hasAttribute('data-cached-screener-sort-field') === true");
      if (focusedSort) break;
    }
    const screener = await ev(`(() => {
      const retrieval = document.querySelector("[data-cached-screener-retrieval]");
      const text = document.getElementById("researchCachedScreenerBody")?.innerText || "";
      const sort = document.querySelector("[data-cached-screener-sort-field]");
      const outline = sort ? getComputedStyle(sort).outlineStyle : "";
      return {
        retrieval: retrieval ? retrieval.textContent : "",
        has1469: text.includes("1469"),
        has28: text.includes("28"),
        focused: document.activeElement === sort,
        outline,
        empty: Boolean(document.querySelector("[data-cached-screener-empty]")),
      };
    })()`);
    assert.equal(screener.retrieval, "Retrieval Unknown");
    assert.equal(screener.has1469, true);
    assert.equal(screener.has28, true);
    assert.equal(screener.focused, true);
    assert.notEqual(screener.outline, "none");
    await ev("document.querySelector('[data-cached-screener-sort-field], [data-cached-screener-sort]')?.scrollIntoView({behavior:'instant', block:'center'}); true");
    const screenerShot = await send("Page.captureScreenshot", { format: "png" });
    writeFileSync(join(OUT, `screener_${width}_${theme}.png`), Buffer.from(screenerShot.result.data, "base64"));

    await ev(`(() => {
      const field = document.querySelector("[data-cached-screener-field]");
      if (field) {
        field.value = "ret_5";
        field.dispatchEvent(new Event("change", { bubbles: true }));
      }
      const op = document.querySelector("[data-cached-screener-op]");
      const value = document.querySelector("[data-cached-screener-value]");
      if (op) {
        op.value = "eq";
        op.dispatchEvent(new Event("change", { bubbles: true }));
      }
      const liveValue = document.querySelector("[data-cached-screener-value]") || value;
      if (liveValue) {
        liveValue.value = "999999";
        liveValue.dispatchEvent(new Event("input", { bubbles: true }));
        liveValue.dispatchEvent(new Event("change", { bubbles: true }));
      }
      document.querySelector("[data-cached-screener-add]")?.requestSubmit();
      return true;
    })()`);
    await until(
      () => ev("Boolean(document.querySelector('[data-cached-screener-empty]'))"),
      "screener-empty",
    );
    const empty = await ev(`(() => {
      const node = document.querySelector("[data-cached-screener-empty]");
      return { present: Boolean(node), text: node ? node.textContent : "" };
    })()`);
    assert.equal(empty.present, true);
    assert.match(empty.text, /Measured matches: 0/);
    await ev("document.querySelector('[data-cached-screener-empty]')?.scrollIntoView({behavior:'instant', block:'center'}); true");
    const emptyShot = await send("Page.captureScreenshot", { format: "png" });
    writeFileSync(join(OUT, `screener_empty_${width}_${theme}.png`), Buffer.from(emptyShot.result.data, "base64"));

    await ev("document.querySelector('[data-research-tab-btn=\"sources\"]').click(); true");
    await until(
      () => ev("document.querySelector('[data-research-tab-btn=\"sources\"]').getAttribute('aria-selected') === 'true'"),
      "sources",
    );
    await ev("document.querySelector('[data-research-tab-btn=\"terrain\"]').click(); true");
    await until(
      () => ev("document.getElementById('sector-breadth-card')?.dataset.sectorBreadthState === 'ready'"),
      "sector-return",
    );
    const stale = await ev(`(() => {
      const summary = document.getElementById("sector-breadth-summary").innerText;
      return {
        ready: document.getElementById("sector-breadth-card").dataset.sectorBreadthState === "ready",
        classified: summary.includes("1452"),
        unknown: summary.includes("17"),
        rows: document.querySelectorAll("#sector-breadth-body tr").length,
      };
    })()`);
    assert.equal(stale.ready && stale.classified && stale.unknown && stale.rows === 12, true);
    report.rows.push({
      width,
      theme,
      sectorRows: sector.rowCount,
      retrieval: screener.retrieval,
      focused: screener.focused,
      outline: screener.outline,
      emptyPresent: empty.present,
      staleReturn: stale.ready,
    });
  }
  assert.deepEqual(report.errors, []);
  writeFileSync(join(OUT, "ui_report.json"), JSON.stringify(report, null, 2) + "\n");
  console.log("PASS", report.rows.length, "port", port);
} finally {
  try {
    ws?.close();
  } catch (_error) {
    /* ignore */
  }
  chrome.kill();
  fixture.close();
  await sleep(400);
  try {
    rmSync(profile, { recursive: true, force: true });
  } catch (_error) {
    await sleep(800);
    rmSync(profile, { recursive: true, force: true });
  }
}
