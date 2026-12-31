/**
 * Synthetic company financing visual QA. Ephemeral loopback, not 8182/8183/8000.
 */

import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { createServer } from "node:http";
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { extname, join } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = fileURLToPath(new URL(".", import.meta.url));
const OUT = join(ROOT, "out", "company_financing_ui");
mkdirSync(OUT, { recursive: true });

const VIEWPORTS = [
  [390, "light"],
  [390, "dark"],
  [768, "light"],
  [768, "dark"],
  [1440, "light"],
  [1440, "dark"],
];
const contentType = {
  ".css": "text/css",
  ".js": "text/javascript",
  ".html": "text/html",
  ".json": "application/json",
};

const fixture = createServer((req, res) => {
  const url = new URL(req.url, "http://local");
  const path = url.pathname;
  const send = (file) => {
    if (!existsSync(file)) {
      res.writeHead(404);
      res.end("missing");
      return;
    }
    const delay = Number(url.searchParams.get("delay") || 0);
    const write = () => {
      res.writeHead(200, { "content-type": contentType[extname(file)] || "application/octet-stream" });
      res.end(readFileSync(file));
    };
    if (delay > 0) setTimeout(write, delay);
    else write();
  };
  if (path === "/" || path === "/company_financing_harness.html") {
    send(join(ROOT, "company_financing_harness.html"));
    return;
  }
  if (path === "/researchCompanyFinancing.js" || path === "/researchCompanyFinancing.css") {
    send(join(ROOT, path.slice(1)));
    return;
  }
  if (path.startsWith("/fixtures/company_financing/")) {
    send(join(ROOT, path.slice(1)));
    return;
  }
  res.writeHead(404);
  res.end("missing");
});

await new Promise((resolve) => fixture.listen(0, "127.0.0.1", resolve));
const port = fixture.address().port;
assert(![8182, 8183, 8000].includes(port));
const profile = join(ROOT, "out", `qa_company_financing_ui_profile_${Date.now()}`);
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
const report = { port, rows: [], errors: [], contrast: [] };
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
      height: width === 390 ? 844 : 980,
      deviceScaleFactor: 1,
      mobile: width === 390,
    });
    await send("Page.navigate", { url: `http://127.0.0.1:${port}/company_financing_harness.html` });
    await until(() => ev("document.querySelector('.rcf-root')?.dataset.rcfStatus === 'ok'"), "financing");
    await ev(
      `document.getElementById('harnessTheme').value=${JSON.stringify(theme)};document.getElementById('harnessTheme').dispatchEvent(new Event('change'));true`,
    );
    await until(() => ev(`document.body.dataset.colorTheme === ${JSON.stringify(theme)}`), "theme");
    const stats = await ev(`(() => {
      const root = document.querySelector('.rcf-root');
      const text = root ? root.innerText : '';
      const heading = document.getElementById('researchCompanyFinancingHeading');
      const tableWrap = document.querySelector('.rcf-table-wrap');
      const cards = document.querySelector('.rcf-cards');
      const style = heading ? getComputedStyle(heading) : null;
      const bg = root ? getComputedStyle(root).backgroundColor : '';
      return {
        innerWidth: window.innerWidth,
        theme: document.body.dataset.colorTheme,
        overflow: document.documentElement.scrollWidth > window.innerWidth + 1,
        text,
        heading: heading ? heading.textContent : '',
        tableTabIndex: tableWrap ? tableWrap.getAttribute('tabindex') : null,
        cardsDisplay: cards ? getComputedStyle(cards).display : '',
        tableDisplay: tableWrap ? getComputedStyle(tableWrap).display : '',
        headingColor: style ? style.color : '',
        rootBg: bg,
        hoverOnly: [...document.querySelectorAll('button, input, a, summary')].some((node) => getComputedStyle(node).visibility === 'hidden'),
      };
    })()`);
    assert.equal(stats.innerWidth, width);
    assert.equal(stats.theme, theme);
    assert.equal(stats.overflow, false, JSON.stringify(stats));
    assert.equal(stats.heading, "Company financing");
    assert.match(stats.text, /AAPL/);
    assert.match(stats.text, /Net debt/);
    assert.match(stats.text, /Net cash/);
    assert.match(stats.text, /USD bn/);
    assert.match(stats.text, /raw /);
    assert.match(stats.text, /Unknown/);
    assert.match(stats.text, /as stored; sign not reversed/);
    assert.equal(stats.text.includes("SYNTHETIC FIXTURE"), false);
    assert.equal(stats.hoverOnly, false);
    if (width <= 768) {
      assert.equal(stats.cardsDisplay, "block");
    } else {
      assert.equal(stats.tableTabIndex, "0");
      assert.notEqual(stats.tableDisplay, "none");
    }
    await shot(`financing_${width}_${theme}.png`);
    await ev("document.querySelector('.rcf-kpis')?.scrollIntoView({block:'start'}); true");
    await sleep(150);
    await shot(`financing_rows_${width}_${theme}.png`);
    report.rows.push({ width, theme, ...stats, text: stats.text.slice(0, 500) });
  }

  await send("Emulation.setDeviceMetricsOverride", {
    width: 1440,
    height: 980,
    deviceScaleFactor: 1,
    mobile: false,
  });
  await send("Page.navigate", { url: `http://127.0.0.1:${port}/company_financing_harness.html` });
  await until(() => ev("document.querySelector('.rcf-root')?.dataset.rcfStatus === 'ok'"), "financing again");
  await ev("document.querySelector('[data-fixture=partial]').click(); true");
  await until(() => ev("document.querySelector('.rcf-root')?.dataset.rcfStatus === 'partial' && document.querySelector('.rcf-root')?.innerText.includes('Unknown')"), "partial");
  await ev("document.querySelector('[data-fixture=unavailable]').click(); true");
  await until(() => ev("document.querySelector('.rcf-root')?.innerText.includes('failed closed')"), "unavailable");
  await ev("document.querySelector('[data-fixture=malformed]').click(); true");
  await until(() => ev("document.querySelector('.rcf-root')?.innerText.includes('failed closed')"), "malformed");
  await ev("document.getElementById('harnessStaleRace').click(); true");
  await until(() => ev("document.getElementById('companyFinancingHost')?.dataset.fixture === 'stale-race' && document.querySelector('.rcf-root')?.dataset.rcfSelected === 'NVDA'"), "stale");
  await shot("financing_fail_closed_1440_light.png");
  assert.equal(report.errors.length, 0, JSON.stringify(report.errors));
  writeFileSync(join(OUT, "ui_report.json"), `${JSON.stringify(report, null, 2)}\n`);
  console.log("PASS company financing ui", report.rows.length);
} finally {
  if (ws) ws.close();
  chrome.kill();
  fixture.close();
}
