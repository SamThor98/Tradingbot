/**
 * Bounded final polish verification. Actual ASGI dumps. Ephemeral loopback only.
 * Never 8182/8183/8000.
 */

import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { createServer } from "node:http";
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { extname, join } from "node:path";
import { fileURLToPath } from "node:url";

const R = fileURLToPath(new URL(".", import.meta.url));
const S = "D:/TradingBot/schwab_skill/webapp/static";
const ASGI = join(R, "out", "acceptance_asgi");
const OUT = join(R, "out", "operator_final");
mkdirSync(OUT, { recursive: true });
const INDEX = JSON.parse(readFileSync(join(ASGI, "index.json"), "utf8"));
const contentType = { ".css": "text/css", ".js": "text/javascript", ".html": "text/html" };
const localModule = new Set([
  "researchTickerContextCandidatePolicy.js", "researchSemicapHistory.js", "researchCatAvgoNetIncomeHistory.js",
  "researchWmtReconciledHistory.js", "researchWmtReconciledContextPolicy.js", "researchReconciledHistoryContextPolicy.js",
  "researchReconciledHistoryContextHost.js", "researchCatAvgoNetIncomeHistory.css", "researchWmtReconciledHistory.css",
  "researchReconciledHistoryContextHost.css", "researchOperatorNavigation.js", "researchOperatorNavigation.css",
  "researchAlphaDisposition.js", "researchAlphaDisposition.css", "operatorBrief.js", "operatorBrief.css",
  "operatorBriefContract.js", "researchSourceCoverage.js", "researchEarningsCalendar.js", "researchEarningsCalendar.css",
  "researchCompanyFinancing.js", "researchCompanyFinancing.css",
]);
const listed = new Set(
  [...readFileSync(join(R, "preview_app.py"), "utf8").matchAll(/^\s*"([^"]+)": (?:STATIC_DIR|PREVIEW_ROOT)/gm)].map((m) => m[1]),
);

function dumpFor(url) {
  const key = `${url.pathname}${url.search}`;
  const exact = INDEX.urls[key] || INDEX.ui_urls?.[key]?.file;
  if (exact) return join(ASGI, exact);
  const stem = url.pathname.split("/").pop();
  const query = url.search.startsWith("?") ? url.search.slice(1) : "";
  const named = query ? `${stem}__${query}.json` : `${stem}.json`;
  return existsSync(join(ASGI, named)) ? join(ASGI, named) : null;
}

const fixture = createServer((req, res) => {
  const url = new URL(req.url, "http://local");
  const path = url.pathname;
  if (path.startsWith("/api/research-desk/")) {
    const file = dumpFor(url);
    res.writeHead(200, { "content-type": "application/json" });
    res.end(file ? readFileSync(file) : JSON.stringify({ ok: false, error: "dump missing" }));
    return;
  }
  let p = null;
  if (path === "/" || path === "/index.html") p = join(R, "index.html");
  else if (
    listed.has(path) ||
    ["/preview.js", "/preview.css", "/researchOperatorNavigation.css", "/researchOperatorNavigation.js", "/operatorBrief.js", "/operatorBrief.css", "/operatorBriefContract.js", "/researchEarningsCalendar.js", "/researchEarningsCalendar.css", "/researchCompanyFinancing.js", "/researchCompanyFinancing.css"].includes(path)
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
const profile = join(R, "out", `qa_operator_final_profile_${Date.now()}`);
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
    await sleep(80);
  }
  throw new Error(`${msg} ${String(last)}`);
}

function parseRgb(value) {
  const m = String(value).match(/rgba?\((\d+),\s*(\d+),\s*(\d+)/);
  return m ? [Number(m[1]), Number(m[2]), Number(m[3])] : null;
}
function relLum([r, g, b]) {
  const chan = [r, g, b].map((v) => {
    const x = v / 255;
    return x <= 0.03928 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * chan[0] + 0.7152 * chan[1] + 0.0722 * chan[2];
}
function contrast(a, b) {
  const l1 = relLum(a);
  const l2 = relLum(b);
  const hi = Math.max(l1, l2);
  const lo = Math.min(l1, l2);
  return (hi + 0.05) / (lo + 0.05);
}

let ws;
const report = { port, live_ports_called: false, views: [], races: {}, contrast: {}, findings: [] };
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
  const key = async (name) => {
    const enter = name === "Enter" ? { code: "Enter", windowsVirtualKeyCode: 13, nativeVirtualKeyCode: 13, text: "\r" } : {};
    await send("Input.dispatchKeyEvent", { type: "keyDown", key: name, ...enter });
    await send("Input.dispatchKeyEvent", { type: "keyUp", key: name, ...enter });
  };
  const note = (severity, area, detail, proof) => report.findings.push({ severity, area, detail, proof });

  await send("Page.enable");
  await send("Runtime.enable");

  async function boot(width, theme) {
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
          "(document.getElementById('operatorBriefPanel')?.dataset.asyncState === 'ready' || document.getElementById('operatorBriefPanel')?.dataset.asyncState === 'degraded') && !!document.querySelector('[data-ob-company-financing]')",
        ),
      "brief",
    );
    await ev(
      `document.getElementById('cioPreviewThemeSelect').value=${JSON.stringify(theme)};document.getElementById('cioPreviewThemeSelect').dispatchEvent(new Event('change'));true`,
    );
    await until(() => ev(`document.body.dataset.colorTheme === ${JSON.stringify(theme)}`), "theme");
  }

  const inspectKpi = () =>
    ev(`(() => {
      const cards = [...document.querySelectorAll('.rms-kpi')].map((node) => {
        const span = node.querySelector('span');
        const strong = node.querySelector('strong');
        const small = node.querySelector('small');
        const cs = (el) => el ? getComputedStyle(el) : null;
        return {
          text: node.innerText,
          spanDisplay: cs(span)?.display,
          strongDisplay: cs(strong)?.display,
          smallDisplay: cs(small)?.display,
          span: span?.textContent || '',
          strong: strong?.textContent || '',
          small: small?.textContent || '',
          color: cs(strong)?.color,
          bg: cs(node)?.backgroundColor,
          overflow: cs(strong)?.overflow,
          wrap: cs(strong)?.overflowWrap,
        };
      });
      const table = document.querySelector('.rms-table-wrap');
      return {
        cards,
        tableOverflowX: table ? getComputedStyle(table).overflowX : null,
        body: document.getElementById('researchMarketTerrainBody')?.innerText || '',
        pageOverflow: document.documentElement.scrollWidth > window.innerWidth + 1,
      };
    })()`);

  const inspectFinancingBtn = () =>
    ev(`(() => {
      const btn = document.querySelector('[data-company-financing-open="true"]');
      const neighbor = document.querySelector('[data-company-history-ticker="AMAT"]');
      if (!btn) return null;
      const b = getComputedStyle(btn);
      const n = neighbor ? getComputedStyle(neighbor) : null;
      return {
        text: btn.innerText,
        border: b.borderTopWidth,
        borderStyle: b.borderTopStyle,
        bg: b.backgroundColor,
        color: b.color,
        minHeight: b.minHeight,
        padding: b.paddingTop,
        neighborBorder: n?.borderTopWidth || null,
        neighborBg: n?.backgroundColor || null,
        neighborMinHeight: n?.minHeight || null,
      };
    })()`);

  for (const [width, theme] of [[1440, "light"], [1440, "dark"], [390, "light"], [390, "dark"]]) {
    await boot(width, theme);
    await ev("document.querySelector('[data-research-tab-btn=\"terrain\"]').click(); true");
    await until(() => ev("document.getElementById('researchMarketTerrainBody')?.innerText.includes('5.04') && document.querySelector('.rms-kpi strong')"), "terrain");
    await ev("document.querySelector('.rms-kpi')?.scrollIntoView({block:'center'}); true");
    await sleep(120);
    const kpi = await inspectKpi();
    await shot(`terrain_kpis_${width}_${theme}.png`);
    const separated = kpi.cards.every((row) => row.spanDisplay === "block" && row.strongDisplay === "block" && row.smallDisplay === "block");
    const readable = kpi.cards.every((row) => row.text.includes("\n"));
    const values = {
      dgs10: kpi.body.includes("5.04"),
      dgs2: kpi.body.includes("4.85"),
      wti: kpi.body.includes("86.64"),
      dollar: kpi.body.includes("125.3748"),
      stamp: kpi.cards.some((row) => row.strong.includes("2026-12-30T03:36:56.907914Z")),
    };
    const kpiContrast = kpi.cards.map((row) => {
      const fg = parseRgb(row.color);
      const bg = parseRgb(row.bg);
      return fg && bg ? Number(contrast(fg, bg).toFixed(2)) : null;
    });
    report.views.push({ width, theme, surface: "terrain", separated, readable, values, kpiContrast, tableOverflowX: kpi.tableOverflowX, pageOverflow: kpi.pageOverflow, cards: kpi.cards.map((row) => row.text) });
    if (!separated) note("P1", "spacing", `rms-kpi not block ${width} ${theme}`, `terrain_kpis_${width}_${theme}.png`);
    if (!values.dgs10 || !values.dgs2 || !values.wti || !values.dollar) note("P0", "source", `macro values missing ${width} ${theme}`, `terrain_kpis_${width}_${theme}.png`);
    if (!values.stamp) note("P1", "clipping", `retrieval clock truncated ${width} ${theme}`, `terrain_kpis_${width}_${theme}.png`);
    if (kpi.tableOverflowX !== "auto") note("P1", "scroll", `terrain table overflow ${kpi.tableOverflowX}`, `terrain_kpis_${width}_${theme}.png`);
    if (kpiContrast.some((n) => n != null && n < 4.5)) note("P1", "contrast", `kpi contrast ${kpiContrast.join(",")}`, `terrain_kpis_${width}_${theme}.png`);

    await ev("document.getElementById('cioPreviewTabCompanyHistory').click(); true");
    await until(() => ev("!!document.querySelector('[data-company-financing-open=\"true\"]') && !!document.querySelector('[data-company-history-ticker=\"AEHR\"]')"), "history");
    await ev("document.querySelector('[data-company-financing-open=\"true\"]').scrollIntoView({block:'center'}); true");
    await sleep(120);
    const btn = await inspectFinancingBtn();
    await shot(`company_financing_btn_${width}_${theme}.png`);
    const fg = parseRgb(btn.color);
    const bg = parseRgb(btn.bg);
    const btnContrast = fg && bg ? Number(contrast(fg, bg).toFixed(2)) : null;
    report.views.push({ width, theme, surface: "company-history", button: btn, btnContrast });
    if (!btn || btn.border === "0px" || btn.bg === "rgba(0, 0, 0, 0)") note("P1", "controls", `financing button unstyled ${width} ${theme}`, `company_financing_btn_${width}_${theme}.png`);
    if (btnContrast != null && btnContrast < 4.5) note("P1", "contrast", `financing button contrast ${btnContrast}`, `company_financing_btn_${width}_${theme}.png`);

    await ev("document.getElementById('cioOperatorFinancingOpen').click(); true");
    await until(() => ev("document.getElementById('researchCompanyFinancingBody')?.innerText.includes('80.111 USD bn')"), "aapl financing");
    const finText = await ev("document.getElementById('researchCompanyFinancingBody').innerText");
    await shot(`financing_aapl_${width}_${theme}.png`);
    report.views.push({
      width,
      theme,
      surface: "financing-aapl",
      cash: finText.includes("36.305 USD bn"),
      debt: finText.includes("80.111 USD bn"),
      equity: finText.includes("112.093 USD bn"),
      netDebt: finText.includes("43.806 USD bn"),
      signedLine: (finText.match(/Latest signed position[\\s\\S]{0,40}/) || [""])[0],
    });
    await key("Escape");
    await until(() => ev("document.getElementById('researchCompanyFinancingSection')?.hidden === true"), "financing close");
  }

  async function race(from, to) {
    await boot(1440, "light");
    if (from === "calendar") {
      await ev("document.getElementById('cioOperatorEarningsOpen').focus(); true");
      await key("Enter");
      await until(() => ev("document.activeElement?.id === 'researchEarningsCalendarHeading'"), "cal open");
    } else {
      await ev("document.getElementById('cioOperatorFinancingOpen').focus(); true");
      await key("Enter");
      await until(() => ev("document.activeElement?.id === 'researchCompanyFinancingHeading'"), "fin open");
    }
    await key("Escape");
    if (from === "calendar") await until(() => ev("document.getElementById('researchEarningsCalendarSection')?.hidden === true"), "cal close");
    else await until(() => ev("document.getElementById('researchCompanyFinancingSection')?.hidden === true"), "fin close");
    if (to === "financing") {
      await ev("document.getElementById('cioOperatorFinancingOpen').focus(); true");
      await key("Enter");
      await until(() => ev("document.getElementById('researchCompanyFinancingBody')?.innerText.includes('80.111 USD bn')"), "fin load");
    } else {
      await ev("document.getElementById('cioOperatorEarningsOpen').focus(); true");
      await key("Enter");
      await until(() => ev("document.getElementById('researchEarningsCalendarBody')?.innerText.includes('136')"), "cal load");
    }
    const samples = [];
    for (let i = 0; i < 30; i += 1) {
      samples.push(await ev(`({
        id: document.activeElement?.id || null,
        heading: document.activeElement?.id === ${JSON.stringify(to === "financing" ? "researchCompanyFinancingHeading" : "researchEarningsCalendarHeading")},
        stolen: document.activeElement?.id === ${JSON.stringify(from === "calendar" ? "cioOperatorEarningsOpen" : "cioOperatorFinancingOpen")},
      })`));
      await sleep(50);
    }
    return {
      headingHits: samples.filter((row) => row.heading).length,
      stolenHits: samples.filter((row) => row.stolen).length,
      last: samples[samples.length - 1],
    };
  }

  report.races.calendarThenFinancing = await race("calendar", "financing");
  report.races.financingThenCalendar = await race("financing", "calendar");
  if (report.races.calendarThenFinancing.headingHits !== 30 || report.races.calendarThenFinancing.stolenHits !== 0) {
    note("P1", "focus", `calendar->financing ${JSON.stringify(report.races.calendarThenFinancing)}`, "verify_operator_final.json");
  }
  if (report.races.financingThenCalendar.headingHits !== 30 || report.races.financingThenCalendar.stolenHits !== 0) {
    note("P1", "focus", `financing->calendar ${JSON.stringify(report.races.financingThenCalendar)}`, "verify_operator_final.json");
  }

  writeFileSync(join(OUT, "verify_operator_final.json"), `${JSON.stringify(report, null, 2)}\n`);
  const material = report.findings.filter((row) => row.severity === "P0" || row.severity === "P1");
  console.log("FINAL", report.views.length, "views", report.findings.length, "findings", material.length, "material");
  console.log(JSON.stringify({ races: report.races, findings: report.findings, views: report.views }, null, 2));
  if (material.length) process.exitCode = 2;
} catch (error) {
  report.errors = [String(error)];
  writeFileSync(join(OUT, "verify_operator_final.json"), `${JSON.stringify(report, null, 2)}\n`);
  throw error;
} finally {
  if (ws) ws.close();
  chrome.kill();
  fixture.close();
}
