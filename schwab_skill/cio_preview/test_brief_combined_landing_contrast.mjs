import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { createServer } from "node:http";
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { join, extname } from "node:path";
import { fileURLToPath } from "node:url";

const R = fileURLToPath(new URL(".", import.meta.url));
const S = "D:/TradingBot/schwab_skill/webapp/static";
const F = join(R, "out", "combined_asgi");
const OUT = join(R, "out", "brief_combined_landing");
mkdirSync(OUT, { recursive: true });
const names = ["AMAT", "LRCX", "KLAC", "ACMR", "AEHR"];
const json = (p) => JSON.parse(readFileSync(p, "utf8"));
const contentType = { ".css": "text/css", ".js": "text/javascript", ".html": "text/html" };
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
    if (stem === "company-operating-history" && t !== "AAPL") payload = { ok: false, error: "fixture unavailable" };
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
const profile = join(R, "out", "qa_brief_combined_landing_profile_v1");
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
const report = { source: "brief combined landing/contrast fixture; not live", checks: [], errors: [], rows: [] };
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

  async function openBrief(width, theme) {
    await send("Emulation.setDeviceMetricsOverride", { width, height: 900, deviceScaleFactor: 1, mobile: width === 390 });
    await send("Page.navigate", { url: origin });
    await until(
      () =>
        ev(
          "!!document.getElementById('cioOperatorPaletteOpen') && document.getElementById('cioPreviewTabBrief')?.getAttribute('aria-selected')==='true' && !!document.getElementById('operatorBriefHeading') && !!document.getElementById('cioPreviewThemeSelect')?.dataset.previewThemeBound",
        ),
      "brief initialized",
    );
    await ev(
      `document.getElementById('cioPreviewThemeSelect').value=${JSON.stringify(theme)};document.getElementById('cioPreviewThemeSelect').dispatchEvent(new Event('change'));true`,
    );
    await until(
      () =>
        ev(
          "['ready','slow','degraded'].includes(document.getElementById('operatorBriefSection')?.dataset.obStatus) && /1469/.test(document.getElementById('operatorBriefMount')?.innerText || '')",
        ),
      "brief loaded",
    );
    await ev("window.scrollTo(0,0);true");
  }

  for (const [width, theme] of [
    [390, "light"],
    [390, "dark"],
    [1440, "light"],
    [1440, "dark"],
  ]) {
    await openBrief(width, theme);
    const snap = await ev(`(() => {
      const pick = (sel) => {
        const el = document.querySelector(sel);
        const cs = getComputedStyle(el);
        return { color: cs.color, bg: cs.backgroundColor, text: (el.innerText || '').trim() };
      };
      const heading = document.getElementById('operatorBriefHeading');
      const kicker = document.querySelector('.ob-kicker');
      const lead = document.querySelector('.ob-lead');
      const refresh = document.getElementById('operatorBriefRefresh');
      const link = document.querySelector('[data-ob-deeplink]');
      const surface = getComputedStyle(document.querySelector('.ob-header')).backgroundColor;
      const rootBg = getComputedStyle(document.querySelector('.ob-root')).backgroundColor;
      return {
        tab: document.querySelector('[data-research-tab-btn][aria-selected=true]')?.getAttribute('data-research-tab-btn'),
        kicker: kicker?.textContent || '',
        brief: /1469/.test(document.getElementById('operatorBriefMount')?.innerText || ''),
        headingTop: heading.getBoundingClientRect().top,
        headingVisible: heading.getBoundingClientRect().bottom > 0 && heading.getBoundingClientRect().top < innerHeight,
        heading: { color: getComputedStyle(heading).color, bg: surface },
        kickerStyle: { color: getComputedStyle(kicker).color, bg: surface },
        lead: { color: getComputedStyle(lead).color, bg: surface },
        refresh: { color: getComputedStyle(refresh).color, bg: getComputedStyle(refresh).backgroundColor },
        link: { color: getComputedStyle(link).color, bg: getComputedStyle(link).backgroundColor },
        rootBg,
        theme: document.documentElement.dataset.colorTheme,
        width: innerWidth,
      };
    })()`);
    assert.equal(snap.tab, "brief");
    assert.equal(snap.theme, theme);
    assert.equal(snap.width, width);
    assert.equal(snap.kicker, "Operator Brief · read-only research preview");
    assert.equal(snap.brief, true);
    const metrics = {
      heading: contrast(snap.heading.color, snap.heading.bg),
      kicker: contrast(snap.kickerStyle.color, snap.kickerStyle.bg),
      lead: contrast(snap.lead.color, snap.lead.bg),
      refresh: contrast(snap.refresh.color, snap.refresh.bg),
      link: contrast(snap.link.color, snap.link.bg),
    };
    for (const [name, value] of Object.entries(metrics)) {
      assert.ok(value >= 4.5, `${width} ${theme} ${name} ${value}`);
    }
    const landing = await send("Page.captureScreenshot", { format: "png", captureBeyondViewport: false });
    writeFileSync(join(OUT, `brief_landing_${width}_${theme}.png`), Buffer.from(landing.data, "base64"), { flag: "wx" });
    if (!snap.headingVisible) {
      await ev("document.getElementById('operatorBriefHeading').scrollIntoView({block:'start'});true");
    }
    const panel = await send("Page.captureScreenshot", { format: "png", captureBeyondViewport: false });
    writeFileSync(join(OUT, `brief_panel_${width}_${theme}.png`), Buffer.from(panel.data, "base64"), { flag: "wx" });
    report.rows.push({ width, theme, tab: snap.tab, kicker: snap.kicker, headingVisible: snap.headingVisible, headingTop: snap.headingTop, ...metrics });
  }
  report.checks.push("Brief landing 390/1440 light/dark captured with Brief selected and contrast >= 4.5");

  await openBrief(1440, "light");
  await ev("document.querySelector('[data-ob-deeplink=\"researchCachedScreenerSection\"]').click();true");
  await ev("document.getElementById('cioPreviewTabRisk').click();true");
  await until(() => ev("document.getElementById('cioPreviewTabRisk')?.getAttribute('aria-selected')==='true'"), "risk after stale brief focus");
  await sleep(400);
  assert.equal(await ev("document.getElementById('cioPreviewTabRisk')?.getAttribute('aria-selected')"), "true");
  assert.notEqual(await ev("document.activeElement?.id"), "researchCachedScreenerSection");
  report.checks.push("manual Risk tab after Brief deep link does not receive stale Screener focus");

  assert.equal(report.errors.length, 0, JSON.stringify(report.errors));
  console.log("PASS", report.checks.length, "brief landing/contrast checks");
  for (const row of report.rows) {
    console.log(row.width, row.theme, "heading", row.heading.toFixed(2), "kicker", row.kicker.toFixed(2), "refresh", row.refresh.toFixed(2), "link", row.link.toFixed(2), "headingVisible", row.headingVisible);
  }
} finally {
  if (ws) ws.close();
  chrome.kill();
  fixture.close();
  writeFileSync(join(OUT, "landing_contrast_report.json"), JSON.stringify(report, null, 2), { flag: "wx" });
}
