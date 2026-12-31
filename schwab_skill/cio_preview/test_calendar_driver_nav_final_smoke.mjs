/**
 * Actual merged calendar + driver smoke. Stored ledger dumps only.
 * Ephemeral loopback, not 8182/8183/8000.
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
const LIVE = join(R, "out", "calendar_driver_final");
const OUT = join(R, "out", "calendar_driver_nav_smoke");
mkdirSync(OUT, { recursive: true });

const VIEWPORTS = [
  [390, "light"],
  [390, "dark"],
  [768, "light"],
  [768, "dark"],
  [1440, "light"],
  [1440, "dark"],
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
  "researchOperatorNavigation.js",
  "researchOperatorNavigation.css",
  "researchAlphaDisposition.js",
  "researchAlphaDisposition.css",
  "operatorBrief.js",
  "operatorBrief.css",
  "operatorBriefContract.js",
  "researchSourceCoverage.js",
  "researchEvidenceAuditCards.js",
  "researchEarningsCalendar.js",
  "researchEarningsCalendar.css",
  "driverStudies.js",
]);
const listed = new Set(
  [...readFileSync(join(R, "preview_app.py"), "utf8").matchAll(/^\s*"([^"]+)": (?:STATIC_DIR|PREVIEW_ROOT)/gm)].map((m) => m[1]),
);

const fixture = createServer((req, res) => {
  const url = new URL(req.url, "http://local");
  const path = url.pathname;
  if (path.startsWith("/api/research-desk/")) {
    const t = url.searchParams.get("ticker");
    const stem = path.split("/").pop();
    const liveFile = join(LIVE, `${stem}.json`);
    const file =
      stem === "candidate-company-operating-history" && names.includes(t)
        ? `${t}.json`
        : `${stem}.json`;
    let payload = { ok: false, error: "fixture unavailable" };
    const p = existsSync(liveFile) ? liveFile : join(F, file);
    if (existsSync(p)) payload = json(p);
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
    path === "/operatorBriefContract.js" ||
    path === "/researchEarningsCalendar.js" ||
    path === "/researchEarningsCalendar.css" ||
    path === "/static/modules/researchEvidenceAuditCards.js" ||
    path === "/static/modules/researchSourceCoverage.js" ||
    path === "/static/modules/driverStudies.js"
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
const profile = join(R, "out", "qa_calendar_driver_nav_smoke_profile");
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
const report = { port, rows: [], errors: [], actual_data: true, fixture_claim: false };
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

  async function navAgree(tab) {
    return ev(`(() => {
      const selected = document.querySelector('#researchTabNav [aria-selected="true"]')?.getAttribute('data-research-tab-btn') || '';
      const status = document.getElementById('cioOperatorStatus')?.textContent || '';
      const url = location.search || '';
      const expected = ${JSON.stringify(tab)} === 'brief' ? '' : '?tab=' + ${JSON.stringify(tab)};
      return {
        selected,
        status,
        url,
        agree: selected === ${JSON.stringify(tab)} && url === expected && status.includes('Tab ' + ${JSON.stringify(tab)}),
      };
    })()`);
  }

  async function setTheme(theme) {
    await ev(
      `document.getElementById('cioPreviewThemeSelect').value=${JSON.stringify(theme)};document.getElementById('cioPreviewThemeSelect').dispatchEvent(new Event('change'));true`,
    );
    await until(
      () => ev(`document.documentElement.dataset.colorTheme === ${JSON.stringify(theme)} && document.body.dataset.colorTheme === ${JSON.stringify(theme)}`),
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
      () => ev("document.getElementById('operatorBriefMount')?.innerText.includes('Expected completed session') && document.getElementById('operatorBriefMount')?.innerText.includes('Receipt-verified snapshots 80 / 136 total')"),
      "brief combined",
    );
    const brief = await ev(`(() => {
      const text = document.getElementById('operatorBriefMount')?.innerText || '';
      const chip = document.querySelector('.cio-op-chip-warn');
      const style = chip ? getComputedStyle(chip) : null;
      return {
        overflow: document.documentElement.scrollWidth > window.innerWidth + 1,
        navCount: document.querySelectorAll('#researchTabNav [data-research-tab-btn]').length,
        expected: text.includes('2026-12-29'),
        verified: text.includes('Receipt-verified snapshots 80 / 136 total'),
        provisional: text.includes('provisional unverified 56'),
        calendarBtn: !!document.querySelector('[data-ob-earnings-calendar]'),
        chipText: chip?.textContent || '',
        chipColor: style?.color || '',
        chipFill: style?.webkitTextFillColor || '',
        url: location.search,
      };
    })()`);
    assert.equal(brief.navCount, 11);
    assert.equal(brief.overflow, false, JSON.stringify({ width, theme, brief }));
    assert.equal(brief.expected, true, JSON.stringify(brief));
    assert.equal(brief.verified, true, JSON.stringify(brief));
    assert.equal(brief.provisional, true, JSON.stringify(brief));
    assert.equal(brief.calendarBtn, true);
    if (theme === "dark") {
      assert.match(brief.chipText, /Research-only/i);
      assert.equal(brief.chipColor, "rgb(92, 61, 12)");
    }
    await shot(`brief_${width}_${theme}.png`);

    await ev("document.querySelector('[data-ob-earnings-calendar]').focus(); document.querySelector('[data-ob-earnings-calendar]').click(); true");
    await until(
      () => ev("document.querySelector('.rec-root')?.dataset.recStatus === 'partial' && document.getElementById('researchEarningsCalendarSection')?.hidden === false"),
      "calendar actual",
    );
    const calendar = await ev(`(() => {
      const root = document.querySelector('.rec-root');
      const text = root ? root.innerText : '';
      const filter = document.getElementById('recTickerFilter');
      const selected = document.querySelector('#researchTabNav [aria-selected="true"]');
      return {
        overflow: document.documentElement.scrollWidth > window.innerWidth + 1,
        navCount: document.querySelectorAll('#researchTabNav [data-research-tab-btn]').length,
        text,
        visible: root?.dataset.recVisible || '',
        heading: document.getElementById('researchEarningsCalendarHeading')?.textContent || '',
        filterVisible: !!(filter && filter.getClientRects().length),
        syna: text.includes('SYNA'),
        pastOption: text.includes('Show stored dates before as-of'),
        issuer: text.includes('not a verified issuer clock'),
        selectedTab: selected?.getAttribute('data-research-tab-btn') || '',
        selectedIndex: selected?.tabIndex,
        url: location.search,
      };
    })()`);
    assert.equal(calendar.navCount, 11);
    assert.equal(calendar.overflow, false, JSON.stringify({ width, theme, calendar: { ...calendar, text: calendar.text.slice(0, 300) } }));
    assert.equal(calendar.heading, "Earnings calendar");
    assert.equal(calendar.syna, false);
    assert.equal(calendar.pastOption, false);
    assert.equal(calendar.filterVisible, true);
    assert.equal(calendar.issuer, true);
    assert.equal(calendar.visible, "80");
    assert.equal(calendar.selectedTab, "brief");
    assert.equal(calendar.selectedIndex, 0);
    assert.equal(calendar.url.includes("earnings-calendar"), false);
    await ev("document.getElementById('recTickerFilter').focus(); document.getElementById('recTickerFilter').value='A'; true");
    await ev("document.querySelector('.rec-filters').requestSubmit(); true");
    await until(() => ev("document.getElementById('recTickerFilter')?.value === 'A'"), "filter applied");
    const filtered = await ev(`(() => {
      const root = document.querySelector('.rec-root');
      return {
        overflow: document.documentElement.scrollWidth > window.innerWidth + 1,
        visible: Number(root?.dataset.recVisible || '0'),
      };
    })()`);
    assert.equal(filtered.overflow, false);
    assert.ok(filtered.visible >= 1 && filtered.visible < 80, JSON.stringify(filtered));
    await ev("document.querySelector('[data-rec-reset]').click(); true");
    await until(() => ev("document.querySelector('.rec-root')?.dataset.recVisible === '80'"), "reset 80");
    await shot(`calendar_${width}_${theme}.png`);
    await ev("document.dispatchEvent(new KeyboardEvent('keydown', {key:'Escape', bubbles:true})); true");
    await until(
      () => ev("document.getElementById('researchEarningsCalendarSection')?.hidden === true && document.activeElement?.getAttribute('data-ob-earnings-calendar') === 'true'"),
      "escape return",
    );
    const returned = await ev(`({
      url: location.search,
      tab: document.querySelector('#researchTabNav [aria-selected="true"]')?.getAttribute('data-research-tab-btn') || '',
    })`);
    assert.equal(returned.tab, "brief");
    assert.equal(returned.url.includes("earnings-calendar"), false);

    await ev("document.getElementById('cioPreviewTabSources').click();true");
    await until(
      () => ev("document.querySelector('#researchSourceCoverageBody .research-source-coverage') && document.getElementById('researchSourceCoverageBody').innerText.includes('2026-12-29')"),
      "sources clock",
    );
    const sources = await ev(`(() => {
      const text = document.getElementById('researchSourceCoverageBody')?.innerText || '';
      return {
        expected: text.includes('expected completed session') && text.includes('2026-12-29'),
        overflow: document.documentElement.scrollWidth > window.innerWidth + 1,
      };
    })()`);
    assert.equal(sources.expected, true, JSON.stringify(sources));
    assert.equal(sources.overflow, false);
    await shot(`sources_${width}_${theme}.png`);

    await ev("document.getElementById('cioPreviewTabFoundations').click();true");
    await until(
      () => ev("document.querySelector('[data-reac-kind=prospective]')?.innerText.includes('Provisional unverified') && !!document.getElementById('researchEarningsCalendarFoundationsOpen')"),
      "foundations",
    );
    const foundationsNav = await navAgree("foundations");
    assert.equal(foundationsNav.agree, true, JSON.stringify({ width, theme, foundationsNav }));
    await ev("document.getElementById('cioPreviewTabDrivers').click();true");
    await until(() => ev("Boolean(document.querySelector('[data-driver-gaps=\"matrix\"]'))"), "drivers after foundations");
    const driversAfterFoundations = await navAgree("drivers");
    assert.equal(driversAfterFoundations.agree, true, JSON.stringify({ width, theme, driversAfterFoundations }));
    await ev("document.getElementById('cioPreviewTabFoundations').click();true");
    await until(
      () => ev("document.querySelector('[data-reac-kind=prospective]')?.innerText.includes('Provisional unverified') && !!document.getElementById('researchEarningsCalendarFoundationsOpen')"),
      "foundations again",
    );
    await ev("document.getElementById('researchEarningsCalendarFoundationsOpen').click();true");
    await until(() => ev("document.querySelector('.rec-root')?.dataset.recVisible === '80'"), "foundations calendar");
    await ev("document.querySelector('[data-rec-return]').click(); true");
    await until(
      () => ev("document.getElementById('researchEarningsCalendarSection')?.hidden === true"),
      "foundations return",
    );
    await ev("document.getElementById('cioPreviewTabDrivers').click();true");
    await until(() => ev("Boolean(document.querySelector('[data-driver-gaps=\"matrix\"]'))"), "drivers after calendar return");
    const driversAfterReturn = await navAgree("drivers");
    assert.equal(driversAfterReturn.agree, true, JSON.stringify({ width, theme, driversAfterReturn }));
    await ev("document.getElementById('cioPreviewTabFoundations').click();true");
    await until(
      () => ev("document.querySelector('[data-reac-kind=prospective]')?.innerText.includes('136')"),
      "foundations after drivers return",
    );
    const foundations = await ev(`(() => {
      const card = document.querySelector('[data-reac-kind=prospective]');
      const text = card ? card.innerText : '';
      return {
        overflow: document.documentElement.scrollWidth > window.innerWidth + 1,
        has136: text.includes('136'),
        has80: text.includes('80'),
        has56: text.includes('56'),
      };
    })()`);
    assert.equal(foundations.overflow, false);
    assert.equal(foundations.has136 && foundations.has80 && foundations.has56, true);
    await shot(`foundations_${width}_${theme}.png`);

    for (const tab of ["drivers", "foundations", "sources", "terrain", "valuation"]) {
      const id = {
        drivers: "cioPreviewTabDrivers",
        foundations: "cioPreviewTabFoundations",
        sources: "cioPreviewTabSources",
        terrain: "cioPreviewTabTerrain",
        valuation: "cioPreviewTabValuation",
      }[tab];
      await ev(`document.getElementById(${JSON.stringify(id)}).click();true`);
      await until(async () => (await navAgree(tab)).agree, `nav ${tab}`);
    }
    await ev("document.getElementById('cioPreviewTabDrivers').click();true");
    await until(() => ev("Boolean(document.querySelector('[data-driver-gaps=\"matrix\"]'))"), "gap matrix");
    const drivers = await ev(`(() => {
      const matrix = document.querySelector('[data-driver-gaps="matrix"]');
      const text = matrix ? matrix.innerText : '';
      return {
        overflow: document.documentElement.scrollWidth > window.innerWidth + 1,
        heading: matrix?.querySelector('h4')?.textContent || '',
        text,
        gaps: [...document.querySelectorAll('[data-driver-gap]')].map((el) => el.getAttribute('data-driver-gap')),
        uso: document.querySelector('[data-driver-gap="USO"]')?.innerText || '',
      };
    })()`);
    assert.equal(drivers.overflow, false, JSON.stringify({ width, theme, drivers: { ...drivers, text: drivers.text.slice(0, 300) } }));
    assert.match(drivers.heading, /22\/28/);
    assert.match(drivers.text, /Latest inventory cutoff 2026-12-29/);
    assert.match(drivers.text, /Not historical PIT/);
    assert.match(drivers.text, /Not study-as-of/);
    assert.deepEqual(drivers.gaps, ["USO", "GLD", "SLV", "TLT", "HYG", "UUP"]);
    assert.match(drivers.uso, /Unknown/);
    assert.match(drivers.uso, /DCOILWTICO/);
    await shot(`drivers_${width}_${theme}.png`);

    await ev("document.getElementById('cioPreviewTabScreener').click();true");
    await until(
      () => ev("document.querySelectorAll('#researchCachedScreenerBody .research-cached-screener-badge').length === 3"),
      "badges",
    );
    const screenerOverflow = await ev("document.documentElement.scrollWidth > window.innerWidth + 1");
    assert.equal(screenerOverflow, false);
    await shot(`screener_${width}_${theme}.png`);

    await ev("document.getElementById('cioOperatorPaletteOpen').click();true");
    await until(() => ev("document.getElementById('cioOperatorPaletteQuery')?.getAttribute('role')==='combobox'"), "palette");
    await ev("document.getElementById('cioOperatorPaletteQuery').value='Open Earnings Calendar';document.getElementById('cioOperatorPaletteQuery').dispatchEvent(new Event('input'));true");
    await ev("document.getElementById('cioOperatorPaletteQuery').dispatchEvent(new KeyboardEvent('keydown', {key:'Enter', bubbles:true}));true");
    await until(() => ev("document.querySelector('.rec-root')?.dataset.recVisible === '80'"), "palette calendar");
    await ev("document.dispatchEvent(new KeyboardEvent('keydown', {key:'Escape', bubbles:true})); true");
    await until(() => ev("document.getElementById('researchEarningsCalendarSection')?.hidden === true"), "palette escape");
    await ev(`
      history.pushState({operatorNav:true}, '', '/?tab=sources');
      window.dispatchEvent(new PopStateEvent('popstate'));
      true
    `);
    await until(async () => (await navAgree("sources")).agree, "popstate sources");
    await ev("document.getElementById('cioPreviewTabDrivers').click();true");
    await until(async () => (await navAgree("drivers")).agree, "drivers after popstate");
    await ev("history.back(); true");
    await sleep(250);
    const backSamples = [];
    for (let i = 0; i < 4; i += 1) {
      backSamples.push(await ev("location.search"));
      await sleep(80);
    }
    assert.equal(new Set(backSamples).size, 1, JSON.stringify(backSamples));
    await ev("history.forward(); true");
    await sleep(250);
    const forwardSamples = [];
    for (let i = 0; i < 4; i += 1) {
      forwardSamples.push(await ev("location.search"));
      await sleep(80);
    }
    assert.equal(new Set(forwardSamples).size, 1, JSON.stringify(forwardSamples));
    const after = await ev(`({ search: location.search, status: document.getElementById('cioOperatorStatus')?.textContent || '', selected: document.querySelector('#researchTabNav [aria-selected="true"]')?.getAttribute('data-research-tab-btn') || '' })`);
    assert.equal(after.status.includes(`Tab ${after.selected}`), true, JSON.stringify(after));
    report.rows.push({
      nav: { foundationsNav, driversAfterFoundations, driversAfterReturn, after },
      width,
      theme,
      brief,
      calendar: { ...calendar, text: calendar.text.slice(0, 400) },
      filtered,
      sources,
      foundations,
      drivers: { ...drivers, text: drivers.text.slice(0, 400) },
    });
  }

  assert.equal(report.errors.length, 0, JSON.stringify(report.errors));
  writeFileSync(join(OUT, "ui_report.json"), `${JSON.stringify(report, null, 2)}\n`);
  console.log("PASS", report.rows.length);
} finally {
  if (ws) ws.close();
  chrome.kill();
  fixture.close();
}
