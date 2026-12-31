/**
 * CSS-only mobile HOLD QA. Frozen payloads, ephemeral loopback, not 8182/8183/8000.
 * Usage: node test_mobile_hold_fix.mjs
 */

import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { createServer } from "node:http";
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { extname, join } from "node:path";
import { fileURLToPath } from "node:url";

const R = fileURLToPath(new URL(".", import.meta.url));
const S = "D:/TradingBot/schwab_skill/webapp/static";
const HAS_BRIEF = existsSync(join(R, "operatorBrief.js"));
const F = join(R, "out", HAS_BRIEF ? "brief_combined_asgi" : "combined_asgi");
const OUT = join(R, "out", "mobile_hold_fix");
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
const profile = join(R, "out", "qa_mobile_hold_fix_profile");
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
const report = { hasBrief: HAS_BRIEF, port, rows: [], errors: [] };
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
  const shot = async (name, clip) => {
    const params = { format: "png", captureBeyondViewport: false };
    if (clip) params.clip = { ...clip, scale: 1 };
    const img = await send("Page.captureScreenshot", params);
    writeFileSync(join(OUT, name), Buffer.from(img.data, "base64"));
  };
  await send("Page.enable");
  await send("Runtime.enable");
  await send("DOM.enable");

  const expectedTabs = HAS_BRIEF ? 11 : 10;
  const landingTab = HAS_BRIEF ? "brief" : "drivers";

  async function setTheme(theme) {
    await ev(
      `document.getElementById('cioPreviewThemeSelect').value=${JSON.stringify(theme)};document.getElementById('cioPreviewThemeSelect').dispatchEvent(new Event('change'));true`,
    );
    await until(() => ev(`document.documentElement.dataset.colorTheme === ${JSON.stringify(theme)}`), `theme ${theme}`);
  }

  async function measure(view, tab) {
    return ev(`(() => {
      const banner = document.querySelector('.cio-preview-banner');
      const line = document.querySelector('.cio-op-banner-line');
      const chip = document.querySelector('.cio-op-chip-warn');
      const panel = document.getElementById(${JSON.stringify(tab === "brief" ? "operatorBriefPanel" : tab === "screener" ? "researchCachedScreenerSection" : "researchDriverStudiesSection")});
      const select = document.getElementById('cioPreviewThemeSelect');
      const selectStyle = getComputedStyle(select);
      const selectBox = select.getBoundingClientRect();
      const navButtons = [...document.querySelectorAll('#researchTabNav [data-research-tab-btn]')];
      const actions = ['cioOperatorPaletteOpen','cioOperatorHelpOpen','cioOperatorReset'].map((id) => {
        const el = document.getElementById(id);
        const box = el.getBoundingClientRect();
        return { id, visible: box.width > 8 && box.height > 8, text: el.innerText };
      });
      const active = document.querySelector('#researchTabNav [aria-selected="true"]');
      const leadBox = document.querySelector('.cio-op-lead').getBoundingClientRect();
      const themeBox = document.querySelector('.cio-preview-theme').getBoundingClientRect();
      const dd = document.querySelector('.cio-op-decision dd');
      return {
        innerWidth: window.innerWidth,
        theme: document.documentElement.dataset.colorTheme,
        overflow: document.documentElement.scrollWidth > window.innerWidth + 1,
        panelTop: panel.getBoundingClientRect().top,
        bannerBg: getComputedStyle(banner).backgroundColor,
        lineFill: getComputedStyle(line).webkitTextFillColor || getComputedStyle(line).color,
        chipFill: getComputedStyle(chip).webkitTextFillColor || getComputedStyle(chip).color,
        chipBg: getComputedStyle(chip).backgroundColor,
        lineText: line.innerText,
        warningVisible: line.getBoundingClientRect().height > 10,
        lineBox: ((box) => ({ x: box.x, y: box.y, w: box.width, h: box.height }))(line.getBoundingClientRect()),
        chipBox: ((box) => ({ x: box.x, y: box.y, w: box.width, h: box.height }))(chip.getBoundingClientRect()),
        select: {
          value: select.value,
          selectedText: select.options[select.selectedIndex].text,
          height: selectBox.height,
          width: selectBox.width,
          minHeight: selectStyle.minHeight,
          maxHeight: selectStyle.maxHeight,
          overflow: selectStyle.overflow,
          paddingTop: selectStyle.paddingTop,
          paddingBottom: selectStyle.paddingBottom,
          lineHeight: selectStyle.lineHeight,
          fontSize: selectStyle.fontSize,
          clip: select.scrollHeight > select.clientHeight + 1,
          box: { x: selectBox.x, y: selectBox.y, width: selectBox.width, height: selectBox.height },
        },
        ddFont: getComputedStyle(dd).fontSize,
        leadThemeOverlap: !(leadBox.right < themeBox.left || leadBox.left > themeBox.right || leadBox.bottom < themeBox.top || leadBox.top > themeBox.bottom),
        ids: document.querySelectorAll('[id]').length,
        navCount: navButtons.length,
        navAllVisible: navButtons.every((btn) => {
          const box = btn.getBoundingClientRect();
          return box.width > 8 && box.height > 8 && box.left >= -1 && box.right <= window.innerWidth + 1;
        }),
        activeTab: active.getAttribute('data-research-tab-btn'),
        actions,
        bodyBg: getComputedStyle(document.body).backgroundColor,
      };
    })()`);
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
      () =>
        ev(
          HAS_BRIEF
            ? "document.getElementById('operatorBriefPanel')?.dataset.asyncState !== 'idle' && !!document.getElementById('cioOperatorPaletteOpen')"
            : "document.getElementById('researchDriverStudiesSection')?.dataset.asyncState !== 'idle' && !!document.getElementById('cioOperatorPaletteOpen')",
        ),
      "init",
    );
    await setTheme(theme);
    const tabs = HAS_BRIEF ? ["brief", "screener"] : ["screener"];
    for (const tab of tabs) {
      if (tab === "screener") {
        await ev("document.getElementById('cioPreviewTabScreener').click();true");
        await until(() => ev("document.getElementById('researchCachedScreenerBody')?.innerText.includes('1469') || document.querySelector('[data-cached-screener-state=ready]')"), "screener");
      } else if (tab === "brief") {
        await ev("document.getElementById('cioPreviewTabBrief').click();true");
        await until(() => ev("document.getElementById('operatorBriefMount')?.innerText.includes('1469') || document.getElementById('operatorBriefPanel')?.dataset.asyncState === 'ready'"), "brief");
      }
      await sleep(250);
      const stats = await measure(width, tab);
      const lineContrast = contrast(stats.lineFill, stats.bannerBg);
      const chipContrast = contrast(stats.chipFill, stats.chipBg);
      assert.equal(stats.innerWidth, width);
      assert.equal(stats.theme, theme);
      assert.equal(stats.overflow, false, JSON.stringify({ width, theme, tab, stats }));
      assert.equal(stats.warningVisible, true);
      assert.match(stats.lineText, /Research-only cache preview/);
      assert.match(stats.lineText, /Unknown stays Unknown/);
      assert.match(stats.lineText, /No promotion/);
      assert.equal(stats.navCount, expectedTabs);
      assert.equal(stats.navAllVisible, true, JSON.stringify(stats));
      assert.equal(stats.activeTab, tab === "screener" ? "screener" : landingTab === "brief" && tab === "brief" ? "brief" : stats.activeTab);
      assert.ok(stats.actions.every((row) => row.visible), JSON.stringify(stats.actions));
      assert.ok(lineContrast >= 4.5, JSON.stringify({ lineContrast, stats }));
      assert.ok(chipContrast >= 4.5, JSON.stringify({ chipContrast, stats }));
      assert.equal(stats.leadThemeOverlap, false, JSON.stringify(stats));
      if (width <= 600) {
        assert.ok(stats.select.height >= 34, JSON.stringify(stats.select));
        assert.equal(stats.select.maxHeight, "none");
        assert.equal(stats.select.clip, false, JSON.stringify(stats.select));
        assert.equal(stats.select.selectedText, theme === "dark" ? "Dark" : "Light");
        assert.ok(parseFloat(stats.ddFont) >= 11.5, stats.ddFont);
      }
      await shot(`${tab}_${width}_${theme}.png`);
      if (width === 390) {
        const box = stats.select.box;
        await shot(`theme_glyph_${tab}_390_${theme}.png`, {
          x: Math.max(0, box.x - 4),
          y: Math.max(0, box.y - 4),
          width: box.width + 8,
          height: box.height + 8,
        });
      }
      report.rows.push({ width, theme, tab, lineContrast, chipContrast, ...stats });
    }
  }

  await send("Emulation.setDeviceMetricsOverride", { width: 390, height: 844, deviceScaleFactor: 1, mobile: true });
  await ev("localStorage.setItem('cio.preview.color_theme','light'); true");
  await send("Page.navigate", { url: `http://127.0.0.1:${port}/` });
  await until(() => ev("!!document.getElementById('cioOperatorPaletteOpen')"), "keyboard init");
  await setTheme("light");
  await sleep(200);
  assert.equal(await ev("document.documentElement.dataset.colorTheme"), "light");
  assert.equal(await ev("document.getElementById('cioPreviewThemeSelect').value"), "light");
  const doc = await send("DOM.getDocument");
  const themeNode = await send("DOM.querySelector", { nodeId: doc.root.nodeId, selector: "#cioPreviewThemeSelect" });
  await send("DOM.focus", { nodeId: themeNode.nodeId });
  await sleep(150);
  const focusState = await ev(`({
    active: document.activeElement && document.activeElement.id,
    theme: document.documentElement.dataset.colorTheme,
    bodyTheme: document.body.dataset.colorTheme,
    value: document.getElementById('cioPreviewThemeSelect').value,
    stored: localStorage.getItem('cioPreviewTheme') || localStorage.getItem('cio-preview-theme') || Object.keys(localStorage).join(','),
  })`);
  const focused = focusState.active === "cioPreviewThemeSelect" && focusState.theme === "light";
  assert.equal(focused, true, JSON.stringify(focusState));
  await shot("theme_focus_390_light.png");
  await send("Input.dispatchKeyEvent", { type: "keyDown", key: "ArrowDown", code: "ArrowDown", windowsVirtualKeyCode: 40 });
  await send("Input.dispatchKeyEvent", { type: "keyUp", key: "ArrowDown", code: "ArrowDown", windowsVirtualKeyCode: 40 });
  await until(() => ev("document.getElementById('cioPreviewThemeSelect').value === 'dark' && document.documentElement.dataset.colorTheme === 'dark'"), "keyboard dark");
  await shot("theme_keyboard_390_dark.png");
  const darkGlyph = await ev(`(() => {
    const select = document.getElementById('cioPreviewThemeSelect');
    const box = select.getBoundingClientRect();
    return { text: select.options[select.selectedIndex].text, height: box.height, clip: select.scrollHeight > select.clientHeight + 1, box: { x: box.x, y: box.y, width: box.width, height: box.height } };
  })()`);
  assert.equal(darkGlyph.text, "Dark");
  assert.ok(darkGlyph.height >= 34);
  assert.equal(darkGlyph.clip, false);
  await shot("theme_glyph_keyboard_390_dark.png", {
    x: Math.max(0, darkGlyph.box.x - 4),
    y: Math.max(0, darkGlyph.box.y - 4),
    width: darkGlyph.box.width + 8,
    height: darkGlyph.box.height + 8,
  });
  await send("Input.dispatchKeyEvent", { type: "keyDown", key: "ArrowUp", code: "ArrowUp", windowsVirtualKeyCode: 38 });
  await send("Input.dispatchKeyEvent", { type: "keyUp", key: "ArrowUp", code: "ArrowUp", windowsVirtualKeyCode: 38 });
  await until(() => ev("document.getElementById('cioPreviewThemeSelect').value === 'light' && document.documentElement.dataset.colorTheme === 'light'"), "keyboard light");
  await shot("theme_keyboard_390_light.png");

  await ev("document.body.focus(); document.getElementById('cioPreviewTabScreener')?.focus(); true");
  await send("Input.dispatchKeyEvent", { type: "keyDown", key: "Control", code: "ControlLeft", windowsVirtualKeyCode: 17, modifiers: 2 });
  await send("Input.dispatchKeyEvent", { type: "keyDown", key: "k", code: "KeyK", windowsVirtualKeyCode: 75, modifiers: 2 });
  await send("Input.dispatchKeyEvent", { type: "keyUp", key: "k", code: "KeyK", windowsVirtualKeyCode: 75, modifiers: 2 });
  await send("Input.dispatchKeyEvent", { type: "keyUp", key: "Control", code: "ControlLeft", windowsVirtualKeyCode: 17 });
  const paletteOpen = await until(async () => ev("document.getElementById('cioOperatorPalette') && !document.getElementById('cioOperatorPalette').hidden"), "palette ctrl-k").catch(() => false);
  if (!paletteOpen) {
    await ev("document.dispatchEvent(new KeyboardEvent('keydown', {key:'k', ctrlKey:true, bubbles:true})); true");
    await until(() => ev("document.getElementById('cioOperatorPalette') && !document.getElementById('cioOperatorPalette').hidden"), "palette open");
  }
  await sleep(200);
  const paletteState = await ev(`(() => {
    const overlay = document.getElementById('cioOperatorPalette');
    const panel = overlay.querySelector('.cio-operator-palette-panel');
    const box = overlay.getBoundingClientRect();
    const panelBox = panel ? panel.getBoundingClientRect() : { width: 0, height: 0 };
    return {
      theme: document.documentElement.dataset.colorTheme,
      bodyBg: getComputedStyle(document.body).backgroundColor,
      visible: !overlay.hidden && box.width > 200 && box.height > 200 && panelBox.width > 120 && panelBox.height > 80,
    };
  })()`);
  assert.equal(paletteState.theme, "light");
  assert.equal(paletteState.visible, true);
  await shot("palette_390_light.png");
  await send("Input.dispatchKeyEvent", { type: "keyDown", key: "Escape", code: "Escape", windowsVirtualKeyCode: 27 });
  await send("Input.dispatchKeyEvent", { type: "keyUp", key: "Escape", code: "Escape", windowsVirtualKeyCode: 27 });
  await until(() => ev("document.getElementById('cioOperatorPalette').hidden"), "palette close");
  await send("Input.dispatchKeyEvent", { type: "keyDown", key: "?", code: "Slash", windowsVirtualKeyCode: 191 });
  await send("Input.dispatchKeyEvent", { type: "keyUp", key: "?", code: "Slash", windowsVirtualKeyCode: 191 });
  const helpOpen = await until(async () => ev("document.getElementById('cioOperatorHelp') && !document.getElementById('cioOperatorHelp').hidden"), "help open").catch(() => false);
  if (!helpOpen) {
    await ev("document.dispatchEvent(new KeyboardEvent('keydown', {key:'?', bubbles:true})); true");
    await until(() => ev("!document.getElementById('cioOperatorHelp').hidden"), "help key open");
  }
  await sleep(200);
  const helpState = await ev(`(() => {
    const overlay = document.getElementById('cioOperatorHelp');
    const panel = overlay.querySelector('.cio-operator-help');
    const box = overlay.getBoundingClientRect();
    const panelBox = panel ? panel.getBoundingClientRect() : { width: 0, height: 0 };
    return {
      theme: document.documentElement.dataset.colorTheme,
      visible: !overlay.hidden && box.width > 200 && box.height > 200 && panelBox.width > 120 && panelBox.height > 80,
    };
  })()`);
  assert.equal(helpState.theme, "light");
  assert.equal(helpState.visible, true);
  await shot("help_390_light.png");
  report.palette = paletteState;
  report.help = helpState;
  report.themeKeyboard = { dark: darkGlyph };
  assert.equal(report.errors.length, 0, JSON.stringify(report.errors));
  writeFileSync(join(OUT, "hold_fix_report.json"), `${JSON.stringify(report, null, 2)}\n`);
  console.log("PASS", report.rows.length, HAS_BRIEF ? "brief" : "density");
  for (const row of report.rows) {
    console.log(row.tab, row.width, row.theme, "panelTop", row.panelTop, "selectH", row.select.height, "dd", row.ddFont, "line", row.lineContrast.toFixed(2), "chip", row.chipContrast.toFixed(2));
  }
} finally {
  if (ws) ws.close();
  chrome.kill();
  fixture.close();
}
