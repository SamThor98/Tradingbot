/**
 * Brief + Sources clock UI and screener dark chip checks.
 * Frozen payloads, ephemeral loopback, not 8182/8183/8000.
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
const LIVE = join(R, "out", "session_clock_ui", "source-coverage.json");
const OUT = join(R, "out", "session_clock_ui");
mkdirSync(OUT, { recursive: true });

const VIEWPORTS = [
  [390, "light"],
  [390, "dark"],
  [1440, "light"],
  [1440, "dark"],
];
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
  "researchAlphaDisposition.js",
  "researchAlphaDisposition.css",
  "operatorBrief.js",
  "operatorBrief.css",
  "operatorBriefContract.js",
  "researchSourceCoverage.js",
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
    const stem = path.split("/").pop();
    const file = stem === "source-coverage" && existsSync(LIVE) ? LIVE : join(F, `${stem}.json`);
    let payload = { ok: false, error: "fixture unavailable" };
    if (existsSync(file)) payload = json(file);
    res.writeHead(200, { "content-type": "application/json" });
    res.end(JSON.stringify(payload));
    return;
  }
  let p = null;
  if (path === "/" || path === "/index.html") p = join(R, "index.html");
  else if (
    listed.has(path) ||
    path === "/preview.js" ||
    path === "/preview.css" ||
    path === "/researchOperatorNavigation.css" ||
    path === "/researchOperatorNavigation.js" ||
    path === "/operatorBrief.js" ||
    path === "/operatorBrief.css" ||
    path === "/operatorBriefContract.js"
  ) {
    const file = path.split("/").pop();
    p = localModule.has(file) || !path.startsWith("/static/") ? join(R, file) : join(S, path.slice(8));
  } else if (path.startsWith("/static/")) p = join(S, path.slice(8));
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
const profile = join(R, "out", "qa_session_clock_ui_profile");
if (existsSync(profile)) throw new Error(`profile exists ${profile}`);
mkdirSync(profile);
const chrome = spawn(
  "C:/Program Files/Google/Chrome/Application/chrome.exe",
  ["--headless=new", "--disable-gpu", "--disable-background-networking", "--disable-sync", "--no-first-run", "--remote-debugging-port=0", `--user-data-dir=${profile}`, "about:blank"],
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

  async function setTheme(theme) {
    await ev(
      `document.getElementById('cioPreviewThemeSelect').value=${JSON.stringify(theme)};document.getElementById('cioPreviewThemeSelect').dispatchEvent(new Event('change'));true`,
    );
    await until(
      () =>
        ev(
          `document.documentElement.dataset.colorTheme === ${JSON.stringify(theme)} && document.body.dataset.colorTheme === ${JSON.stringify(theme)}`,
        ),
      `theme ${theme}`,
    );
  }

  for (const [width, theme] of VIEWPORTS) {
    await send("Emulation.setDeviceMetricsOverride", {
      width,
      height: width === 390 ? 844 : 980,
      deviceScaleFactor: 1,
      mobile: width === 390,
    });
    await send("Page.navigate", { url: `http://127.0.0.1:${port}/` });
    await until(
      () => ev("document.getElementById('operatorBriefPanel')?.dataset.asyncState !== 'idle' && !!document.getElementById('cioOperatorPaletteOpen')"),
      "init",
    );
    await setTheme(theme);
    await until(
      () => ev("document.getElementById('operatorBriefMount')?.innerText.includes('Expected completed session')"),
      "brief clock",
    );
    const brief = await ev(`(() => {
      const text = document.getElementById('operatorBriefMount')?.innerText || '';
      return {
        overflow: document.documentElement.scrollWidth > window.innerWidth + 1,
        navCount: document.querySelectorAll('#researchTabNav [data-research-tab-btn]').length,
        expected: text.includes('2026-12-29'),
        stale: text.includes('Stale 5 / 16') || text.includes('stale 5'),
        partial: text.includes('partial 9') || text.includes('Partial 9'),
        ok: text.includes('ok 2') || text.includes('Ok 2'),
        coverageOnly: text.includes('coverage only') || text.includes('not full data'),
        textSample: text.slice(0, 400),
      };
    })()`);
    assert.equal(brief.navCount, 11);
    assert.equal(brief.overflow, false, JSON.stringify({ width, theme, brief }));
    assert.equal(brief.expected, true, JSON.stringify(brief));
    assert.equal(brief.coverageOnly, true, JSON.stringify(brief));
    await ev("document.getElementById('operatorBriefMount').scrollIntoView({block:'start'});true");
    await ev(`(() => {
      const nodes = [...document.querySelectorAll('#operatorBriefMount *')];
      const hit = nodes.find((el) => (el.innerText || '').includes('Expected completed session'));
      if (hit) hit.scrollIntoView({block:'center'});
      return true;
    })()`);
    await sleep(200);
    await shot(`brief_${width}_${theme}.png`);

    await ev("document.getElementById('cioPreviewTabSources').click();true");
    await until(
      () => ev("document.querySelector('#researchSourceCoverageBody .research-source-coverage') && document.getElementById('researchSourceCoverageBody').innerText.includes('2026-12-29')"),
      "sources clock",
    );
    const sources = await ev(`(() => {
      const text = document.getElementById('researchSourceCoverageBody')?.innerText || '';
      const stale = [...document.querySelectorAll('#researchSourceCoverageBody .rsc-kpi')].find((el) => el.innerText.includes('Stale'));
      return {
        expected: text.includes('expected completed session') && text.includes('2026-12-29'),
        staleHint: text.includes('older than expected completed session'),
        compact: text.includes('export_or_refresh_incomplete') || text.includes('EODHD compact'),
        driver: text.includes('driver_allowlist_present_22_of_28') || text.includes('Driver study allowlist'),
        benches: text.includes('coverage_only_not_qualification') || text.includes('Compact benchmark'),
        staleText: stale ? stale.innerText : '',
        overflow: document.documentElement.scrollWidth > window.innerWidth + 1,
      };
    })()`);
    assert.equal(sources.expected, true, JSON.stringify(sources));
    assert.equal(sources.staleHint, true, JSON.stringify(sources));
    assert.equal(sources.overflow, false, JSON.stringify(sources));
    assert.match(sources.staleText, /5/);
    await ev("document.querySelector('#researchSourceCoverageBody .rsc-banner')?.scrollIntoView({block:'center'});true");
    await sleep(200);
    await shot(`sources_${width}_${theme}.png`);

    await ev("document.getElementById('cioPreviewTabScreener').click();true");
    await until(
      () => ev("document.querySelectorAll('#researchCachedScreenerBody .research-cached-screener-badge').length === 3"),
      "badges",
    );
    const badges = await ev(`(() => {
      return [...document.querySelectorAll('#researchCachedScreenerBody .research-cached-screener-badge')].map((el) => {
        const style = getComputedStyle(el);
        return { text: el.innerText, fill: style.webkitTextFillColor || style.color, bg: style.backgroundColor };
      });
    })()`);
    assert.equal(badges.length, 3);
    if (theme === "dark") {
      for (const badge of badges) {
        assert.deepEqual(parseRgb(badge.bg), [34, 40, 36], JSON.stringify(badge));
        assert.deepEqual(parseRgb(badge.fill), [239, 234, 224], JSON.stringify(badge));
        assert.ok(contrast(badge.fill, badge.bg) >= 12.5, JSON.stringify(badge));
      }
    }
    await shot(`screener_${width}_${theme}.png`);
    report.rows.push({ width, theme, brief, sources, badges });
  }

  assert.equal(report.errors.length, 0, JSON.stringify(report.errors));
  writeFileSync(join(OUT, "ui_report.json"), `${JSON.stringify(report, null, 2)}\n`);
  console.log("PASS", report.rows.length);
} finally {
  if (ws) ws.close();
  chrome.kill();
  fixture.close();
}
