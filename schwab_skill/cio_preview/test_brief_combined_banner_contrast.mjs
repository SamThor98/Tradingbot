/**
 * Focused banner contrast + mobile shell QA. Frozen payloads. Not live 8182/8183.
 */

import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { createServer } from "node:http";
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { extname, join } from "node:path";
import { fileURLToPath } from "node:url";

const R = fileURLToPath(new URL(".", import.meta.url));
const S = "D:/TradingBot/schwab_skill/webapp/static";
const F = join(R, "out", "combined_asgi");
const OUT = join(R, "out", "brief_combined_visual");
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
const names = ["AMAT", "LRCX", "KLAC", "ACMR", "AEHR"];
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
  "researchAlphaDisposition.js",
  "researchAlphaDisposition.css",
]);
const listed = new Set(
  [...readFileSync(join(R, "preview_app.py"), "utf8").matchAll(/^\s*"([^"]+)": (?:STATIC_DIR|PREVIEW_ROOT)/gm)].map((m) => m[1]),
);

function parseRgb(value) {
  const match = String(value).match(/rgba?\((\d+),\s*(\d+),\s*(\d+)/);
  if (!match) throw new Error(`unparsed color ${value}`);
  return [Number(match[1]), Number(match[2]), Number(match[3])];
}

function relLum([r, g, b]) {
  const chan = [r, g, b].map((c) => {
    const x = c / 255;
    return x <= 0.03928 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * chan[0] + 0.7152 * chan[1] + 0.0722 * chan[2];
}

function contrast(fg, bg) {
  const l1 = relLum(parseRgb(fg));
  const l2 = relLum(parseRgb(bg));
  const [hi, lo] = l1 > l2 ? [l1, l2] : [l2, l1];
  return (hi + 0.05) / (lo + 0.05);
}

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
    if (stem === "company-operating-history" && t && t !== "AAPL") payload = { ok: false, error: "fixture unavailable" };
    res.writeHead(200, { "content-type": "application/json" });
    res.end(JSON.stringify(payload));
    return;
  }
  let p = null;
  if (path === "/" || path === "/index.html") p = join(R, "index.html");
  else if (listed.has(path) || path === "/preview.js" || path === "/preview.css") {
    const file = path.split("/").pop();
    p = localModule.has(file) || !path.startsWith("/static/") ? join(R, file) : join(S, path.slice(8));
  } else if (path.startsWith("/static/")) p = join(S, path.slice(8));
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

const profile = join(R, "out", "qa_brief_combined_banner_fill_profile_v2");
if (existsSync(profile)) throw new Error(`profile exists ${profile}`);
mkdirSync(profile);
const chrome = spawn(
  "C:/Program Files/Google/Chrome/Application/chrome.exe",
  ["--headless=new", "--disable-gpu", "--disable-background-networking", "--disable-sync", "--no-first-run", "--remote-debugging-port=0", `--user-data-dir=${profile}`, "about:blank"],
  { windowsHide: true, stdio: "ignore" },
);
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
async function until(fn, msg, ms = 20000) {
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
    await until(() => ev("!!document.getElementById('operatorBriefHeading') && document.getElementById('cioPreviewTabBrief')?.getAttribute('aria-selected')==='true' && !!document.getElementById('cioPreviewThemeSelect')?.dataset.previewThemeBound"), "init");
    await ev(`document.getElementById('cioPreviewThemeSelect').value=${JSON.stringify(theme)};document.getElementById('cioPreviewThemeSelect').dispatchEvent(new Event('change'));true`);
    await ev("document.getElementById('cioPreviewTabScreener').click();true");
    await until(() => ev("!!document.querySelector('[data-cached-screener-state=ready], #researchCachedScreenerBody')"), "screener");
    await sleep(250);
    const stats = await ev(`(() => {
      const banner = document.querySelector('.cio-preview-banner');
      const line = document.querySelector('.cio-op-banner-line');
      const strong = line.querySelector('strong');
      const panel = document.getElementById('researchCachedScreenerSection');
      const heading = panel.querySelector('h2, h3, p');
      const navButtons = [...document.querySelectorAll('#researchTabNav [data-research-tab-btn]')];
      const chip = document.querySelector('.cio-op-chip-warn');
      const lineBox = line.getBoundingClientRect();
      const chipBox = chip.getBoundingClientRect();
      return {
        innerWidth: window.innerWidth,
        theme: document.documentElement.dataset.colorTheme,
        overflow: document.documentElement.scrollWidth > window.innerWidth + 1,
        bannerBg: getComputedStyle(banner).backgroundColor,
        bannerFill: getComputedStyle(banner).webkitTextFillColor,
        lineColor: getComputedStyle(line).color,
        lineFill: getComputedStyle(line).webkitTextFillColor,
        strongColor: getComputedStyle(strong).color,
        strongFill: getComputedStyle(strong).webkitTextFillColor,
        chipColor: getComputedStyle(chip).color,
        chipFill: getComputedStyle(chip).webkitTextFillColor,
        chipBg: getComputedStyle(chip).backgroundColor,
        lineBox: { x: lineBox.x, y: lineBox.y, w: lineBox.width, h: lineBox.height },
        chipBox: { x: chipBox.x, y: chipBox.y, w: chipBox.width, h: chipBox.height },
        lineVisible: lineBox.width > 40 && lineBox.height > 10 && getComputedStyle(line).clip === 'auto' || lineBox.height > 10,
        lineText: line.innerText,
        headingTop: panel.getBoundingClientRect().top,
        warningTop: line.getBoundingClientRect().top,
        navCount: navButtons.length,
        navLabels: navButtons.map((btn) => btn.innerText.trim()),
        navAllVisible: navButtons.every((btn) => {
          const box = btn.getBoundingClientRect();
          return box.width > 8 && box.height > 8 && box.left >= -1 && box.right <= window.innerWidth + 1;
        }),
        researchOnly: document.body.innerText.includes('Research-only') || document.body.innerText.includes('Research-only cache preview'),
        notLive: /Not live/i.test(document.body.innerText),
        noBroker: /broker session/i.test(line.innerText),
      };
    })()`);
    const lineContrast = contrast(stats.lineFill || stats.lineColor, stats.bannerBg);
    const strongContrast = contrast(stats.strongFill || stats.strongColor, stats.bannerBg);
    const chipContrast = contrast(stats.chipFill || stats.chipColor, stats.chipBg);
    assert.equal(stats.innerWidth, width, JSON.stringify(stats));
    assert.equal(stats.theme, theme);
    assert.equal(stats.overflow, false, JSON.stringify({ width, theme, stats }));
    assert.equal(stats.lineVisible, true, JSON.stringify(stats));
    assert.match(stats.lineText, /Research-only cache preview/);
    assert.match(stats.lineText, /Not live/);
    assert.match(stats.lineText, /Not the operator dashboard/);
    assert.match(stats.lineText, /broker session/);
    assert.ok(lineContrast >= 4.5, JSON.stringify({ width, theme, lineContrast, stats }));
    assert.ok(strongContrast >= 4.5, JSON.stringify({ width, theme, strongContrast, stats }));
    assert.ok(chipContrast >= 4.5, JSON.stringify({ width, theme, chipContrast, stats }));
    assert.equal(stats.chipFill, "rgb(92, 61, 12)", JSON.stringify(stats));
    assert.equal(stats.navCount, 11);
    assert.equal(stats.navAllVisible, true, JSON.stringify({ width, theme, stats }));
    assert.equal(!!stats.headingTop || stats.headingTop === 0, true);
    assert.equal(await ev("!!document.getElementById('cioOperatorPaletteOpen')"), true);
    assert.equal(await ev("!!document.getElementById('operatorBriefMount')"), true);
    const img = await send("Page.captureScreenshot", { format: "png", captureBeyondViewport: false });
    writeFileSync(join(OUT, `screener_${width}_${theme}.png`), Buffer.from(img.data, "base64"));
    report.rows.push({ width, theme, lineContrast, strongContrast, chipContrast, ...stats });
  }
  assert.equal(report.errors.length, 0, JSON.stringify(report.errors));
  writeFileSync(join(OUT, "banner_contrast_report.json"), `${JSON.stringify(report, null, 2)}\n`);
  console.log("PASS banner contrast", report.rows.length, "combos");
  for (const row of report.rows) {
    console.log(row.width, row.theme, "line", row.lineContrast.toFixed(2), "chip", row.chipContrast.toFixed(2), "headingTop", row.headingTop);
  }
} finally {
  if (ws) ws.close();
  chrome.kill();
  fixture.close();
}
