/**
 * Joint 26-registry UI shard. Ephemeral loopback only; not 8182/8183/8000.
 */

import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { createHash } from "node:crypto";
import { createServer } from "node:http";
import { existsSync, mkdirSync, readFileSync, rmSync, statSync, writeFileSync } from "node:fs";
import { extname, join } from "node:path";
import { fileURLToPath } from "node:url";

const D = fileURLToPath(new URL(".", import.meta.url));
const R = D;
const S = "D:/TradingBot/schwab_skill/webapp/static";
const F = join(R, "out", "combined_asgi");
const WORKER = process.env.REGISTRY26_WORKER || "0";
const GLOBAL = process.env.REGISTRY26_GLOBAL === "1";
const OUT = join(D, "out", process.env.REGISTRY26_OUT || `registry26_joint_ui_w${WORKER}`);
const SHOTS = join(OUT, "screenshots");
mkdirSync(SHOTS, { recursive: true });
const ALL_VIEWPORTS = [
  [390, "light"],
  [390, "dark"],
  [768, "light"],
  [768, "dark"],
  [1440, "light"],
  [1440, "dark"],
];
const VIEWPORTS = (process.env.REGISTRY26_VIEWPORTS || "390:light,390:dark")
  .split(",")
  .map((item) => {
    const [width, theme] = item.split(":");
    return [Number(width), theme];
  });
if (!VIEWPORTS.length || VIEWPORTS.some(([width, theme]) => !ALL_VIEWPORTS.some((row) => row[0] === width && row[1] === theme))) {
  throw new Error("invalid shard viewports");
}
const DESTINATIONS = [
  ["source_coverage_catalog", "sources", "researchSourceCoverageBody"],
  ["cached_screener_leadership", "screener", "researchCachedScreenerSection"],
  ["company_profit_bridge_AAPL", "company-history", "researchProfitBridgeHost", "AAPL"],
  ["company_profit_bridge_NVDA", "company-history", "researchProfitBridgeHost", "NVDA"],
  ["company_profit_bridge_CVX", "company-history", "researchProfitBridgeHost", "CVX"],
  ["alphabet_profit_bridge", "company-history", "researchProfitBridgeHost", "GOOGL"],
  ["fundamentals_comparison_ttm", "company-history", "researchFundamentalsComparisonHost"],
  ["labor_macro", "terrain", "researchLaborMacroHost"],
  ["inflation_cpi", "terrain", "researchInflationCpiHost"],
  ["retail_sales", "terrain", "researchRetailSalesHost"],
  ["valuation_scope", "valuation", "researchValuationScopeHost"],
  ["cvx_reconciled_history", "company-history", "researchCvxReconciledHost", "CVX"],
  ["ppi_macro", "terrain", "researchPpiMacroHost"],
  ["annual_cash_conversion", "company-history", "researchAnnualCashConversionHost"],
  ["weekly_stage_context", "screener", "researchWeeklyStageHost"],
  ["current_sector_breadth", "terrain", "sector-breadth-card"],
  ["cvx_annual_tagged_cash", "company-history", "researchCvxAnnualCashHost", "CVX"],
  ["housing_rendered", "terrain", "researchHousingRenderedHost"],
  ["bea_pce_release", "terrain", "researchBeaPceHost"],
  ["fed_g17_table11", "terrain", "researchFedG17Host"],
  ["msft_annual_tagged_cash", "company-history", "researchMsftAnnualCashHost", "MSFT"],
  ["treasury_nominal_par_curve", "terrain", "researchTreasuryCurveHost"],
  ["bls_jolts", "terrain", "researchJoltsHost"],
  ["bea_gdp_release", "terrain", "researchBeaGdpHost"],
  ["bls_eci_table_a", "terrain", "researchEciHost"],
  ["fed_g19_release", "terrain", "researchG19Host"],
];
const json = (p) => JSON.parse(readFileSync(p, "utf8"));
const contentType = { ".css": "text/css", ".js": "text/javascript", ".mjs": "text/javascript", ".html": "text/html" };
const joltsPayload = json(join(R, "jolts", "out", "jolts.json"));

let joltsDelayMs = 0;
let joltsTamper = false;
let registryDelayMs = 0;
let registryTamper = false;
let housingDelayMs = 0;
let msftCalls = 0;
const fixture = createServer((req, res) => {
  const url = new URL(req.url, "http://local");
  const path = url.pathname;
  const sendJson = (file) => {
    res.writeHead(200, { "content-type": "application/json" });
    res.end(readFileSync(file));
  };
  const sendWrapped = (file) => {
    res.writeHead(200, { "content-type": "application/json" });
    res.end(JSON.stringify({ ok: true, data: json(file), error: null }));
  };
  if (path === "/api/research-desk/bea-gdp-release") {
    sendWrapped(join(R, "data", "bea_gdp_payload.json"));
    return;
  }
  if (path === "/api/research-desk/bls-eci-table-a") {
    sendWrapped(join(R, "eci_evidence", "data", "eci_payload.json"));
    return;
  }
  if (path === "/api/research-desk/fed-g19-release") {
    sendWrapped(join(R, "g19_evidence", "data", "g19_payload.json"));
    return;
  }
  if (path === "/api/research-desk/bea-pce-release" || path === "/api/research-desk/fed-g17-table11") {
    const bea = path.endsWith("bea-pce-release");
    sendWrapped(join(R, bea ? "bea_evidence/data/bea_pce_payload.json" : "g17_evidence/data/fed_g17_payload.json"));
    return;
  }
  if (path === "/api/research-desk/treasury-curve") {
    assert.equal(url.search, "?as_of=2026-12-29");
    sendJson(join(R, "treasury_curve.json"));
    return;
  }
  if (path === "/api/research-desk/msft-annual-cash") {
    assert.equal(url.search, "?ticker=MSFT&as_of=2026-12-29");
    msftCalls += 1;
    sendWrapped(join(R, "out", "msft_annual_cash.json"));
    return;
  }
  if (path === "/api/research-desk/jolts") {
    const send = () => {
      const data = structuredClone(joltsPayload);
      if (joltsTamper) data.latest[0].value = "1";
      res.writeHead(200, { "content-type": "application/json" });
      res.end(JSON.stringify({ ok: true, data, error: null }));
    };
    if (joltsDelayMs) setTimeout(send, joltsDelayMs);
    else send();
    return;
  }
  if (path === "/api/research-desk/candidate-company-operating-history" && url.searchParams.get("ticker") === "MSFT") {
    sendJson(join(R, "out", "parent_live_51", "candidate-company-operating-history__ticker-MSFT_as_of-2026-12-29.json"));
    return;
  }
  if (path === "/api/research-desk/company-operating-history" && url.searchParams.get("ticker") === "AAPL") {
    sendJson(join(R, "out", "parent_live_51", "company-operating-history__ticker-AAPL_as_of-2026-12-29.json"));
    return;
  }
  if (path === "/api/research-desk/current-sector-breadth") {
    sendJson(join(R, "out", "sector_breadth.json"));
    return;
  }
  if (path === "/api/research-desk/housing-rendered") {
    const sendHousing = () => {
      res.writeHead(200, { "content-type": "application/json" });
      res.end(JSON.stringify({ ok: true, data: json(join(R, "data", "housing_payload.json")), error: null }));
    };
    if (housingDelayMs > 0) setTimeout(sendHousing, housingDelayMs);
    else sendHousing();
    return;
  }
  if (path === "/api/research-desk/source-registry") {
    const send = () => {
      const data = json(join(R, "out", "source_registry.json"));
      if (registryTamper) data.registered_rows = 27;
      res.writeHead(200, { "content-type": "application/json" });
      res.end(JSON.stringify({ ok: true, data, error: null }));
    };
    if (registryDelayMs) setTimeout(send, registryDelayMs);
    else send();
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
    sendWrapped(join(R, "out", "fundamentals_comparison.json"));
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
    sendWrapped(join(R, "out", "annual_cash_conversion.json"));
    return;
  }
  if (path === "/api/research-desk/weekly-stage-context") {
    sendJson(join(R, "snapshot.json"));
    return;
  }
  if (path === "/api/research-desk/cvx-annual-cash") {
    sendWrapped(join(R, "out", "cvx_annual_cash.json"));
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
  else if (existsSync(join(R, path.slice(1)))) p = join(R, path.slice(1));
  if (path === "/favicon.ico") {
    res.writeHead(204);
    res.end();
    return;
  }
  if (!p || !existsSync(p) || !statSync(p).isFile()) {
    res.writeHead(404);
    res.end("missing");
    return;
  }
  res.writeHead(200, { "content-type": contentType[extname(p)] || "application/octet-stream" });
  res.end(readFileSync(p));
});

await new Promise((resolve) => fixture.listen(0, "127.0.0.1", resolve));
const port = fixture.address().port;
assert.equal([8182, 8183, 8000].includes(port), false);
const profile = join(OUT, `chrome_w${WORKER}_${Date.now()}`);
mkdirSync(profile);
const chrome = spawn(
  "C:/Program Files/Google/Chrome/Application/chrome.exe",
  [
    "--headless=new",
    "--disable-gpu",
    "--disable-background-networking",
    "--disable-sync",
    "--disable-component-update",
    "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1",
    "--no-first-run",
    "--remote-debugging-port=0",
    `--user-data-dir=${profile}`,
    "about:blank",
  ],
  { windowsHide: true, stdio: "ignore" },
);
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
async function until(fn, msg, ms = 25000) {
  const end = Date.now() + ms;
  let last;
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

const report = {
  port,
  destinations: [],
  variants: [],
  checks: {},
  screenshots: [],
  errors: [],
  opens: 0,
};

let ws;
try {
  const dbg = await until(() => {
    const p = join(profile, "DevToolsActivePort");
    return existsSync(p) && Number(readFileSync(p, "utf8").split(/\r?\n/)[0]);
  }, "chrome debug port");
  assert.equal([8182, 8183, 8000].includes(dbg), false);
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
  const key = async (name) => {
    const map = {
      Enter: { code: "Enter", windowsVirtualKeyCode: 13, text: "\r" },
      Escape: { code: "Escape", windowsVirtualKeyCode: 27 },
    };
    const spec = { key: name, ...(map[name] || {}) };
    await send("Input.dispatchKeyEvent", { type: "keyDown", ...spec });
    await send("Input.dispatchKeyEvent", { type: "keyUp", ...spec, text: undefined });
  };
  const shot = async (name) => {
    const cap = await send("Page.captureScreenshot", { format: "png", fromSurface: true });
    const buf = Buffer.from(cap.result.data, "base64");
    writeFileSync(join(SHOTS, name), buf);
    report.screenshots.push({
      file: `screenshots/${name}`,
      sha256: createHash("sha256").update(buf).digest("hex"),
      bytes: buf.length,
    });
  };
  const setView = (width, theme) =>
    send("Emulation.setDeviceMetricsOverride", {
      width,
      height: width === 390 ? 844 : 980,
      deviceScaleFactor: 1,
      mobile: width <= 768,
    }).then(() => theme);
  const openFresh = async (width, theme, path = "/") => {
    await setView(width, theme);
    await send("Page.navigate", { url: `http://127.0.0.1:${port}${path}` });
    await until(
      () =>
        ev(
          "document.readyState === 'complete' && Boolean(document.querySelector('[data-research-tab-btn=sources]')) && (['ready','degraded'].includes(document.getElementById('operatorBriefPanel')?.dataset.asyncState) || location.search.includes('tab=') || location.search.includes('ticker='))",
        ),
      "page ready",
    );
    await sleep(200);
    await ev(`(() => {
      const theme = ${JSON.stringify(theme)};
      const select = document.getElementById("cioPreviewThemeSelect");
      if (select) { select.value = theme; select.dispatchEvent(new Event("change", { bubbles: true })); }
      document.documentElement.dataset.colorTheme = theme;
      document.body.dataset.colorTheme = theme;
      return true;
    })()`);
  };
  const openRegistry = async () => {
    await ev("document.getElementById('cioPreviewTabSources')?.focus(); true");
    await key("Enter");
    await until(
      () =>
        ev(
          "document.querySelector('#researchSourceRegistryHost .rsr-panel')?.dataset.rsrReady === 'true' && document.querySelectorAll('#researchSourceRegistryHost .rsr-card').length===26",
        ),
      "registry 26",
    );
  };
  const cardState = (anchor) =>
    ev(`(() => {
      const host = document.getElementById(${JSON.stringify(anchor)});
      const r = host?.getBoundingClientRect();
      const ret = document.getElementById("cioRegistryReturn");
      const card = document.querySelector("#researchMsftAnnualCashHost .msfta-card");
      return {
        href: location.href,
        search: location.search,
        path: location.pathname + location.search,
        historyLength: history.length,
        scrollY: window.scrollY,
        overflow: document.documentElement.scrollWidth - innerWidth,
        activeTab: document.querySelector('[data-research-tab-btn][aria-selected="true"]')?.getAttribute("data-research-tab-btn") || "",
        activeId: document.activeElement?.id || "",
        activeRsr: document.activeElement?.getAttribute?.("data-rsr-nav") || "",
        loadFocused: Boolean(document.activeElement?.hasAttribute?.("data-operator-company-load")),
        loadTicker: document.querySelector("[data-operator-company-load]")?.getAttribute("data-operator-company-load") || "",
        armed: document.querySelector("[data-operator-armed]")?.getAttribute("data-operator-armed") || "",
        hostPresent: Boolean(host),
        hostFocused: document.activeElement === host,
        cardFocused: document.activeElement === card,
        hostTop: r ? r.top : null,
        hostInView: Boolean(r && r.height > 0 && r.top >= 0 && r.top <= Math.max(96, Math.min(window.innerHeight * 0.42, window.innerHeight - 120))),
        returnVisible: Boolean(ret && !ret.hidden),
        overlay: document.body.dataset.operatorOverlay || "",
        text: host?.innerText || "",
      };
    })()`);
  const armPalette = async (ticker) => {
    await ev("document.getElementById('cioOperatorPaletteOpen')?.click(); true");
    await until(() => ev("document.getElementById('cioOperatorPalette')?.hidden === false"), "palette open");
    await ev(`(() => {
      const input = document.getElementById("cioOperatorPaletteQuery");
      input.value = ${JSON.stringify(ticker)};
      input.dispatchEvent(new Event("input", { bubbles: true }));
      return true;
    })()`);
    await until(() => ev(`Boolean(document.querySelector('[data-operator-command="ticker:${ticker}"]'))`), `palette ${ticker}`);
    await ev(`document.querySelector('[data-operator-command="ticker:${ticker}"]')?.click(); true`);
    await until(() => ev(`Boolean(document.querySelector('[data-operator-company-load="${ticker}"]'))`), `armed ${ticker}`);
  };

  await send("Page.enable");
  await send("Runtime.enable");

  for (const [width, theme] of VIEWPORTS) {
    await openFresh(width, theme);
    await openRegistry();
    const cards = await ev(`(() => {
      const host = document.getElementById('researchSourceRegistryHost');
      const text = host?.innerText || '';
      return {
        cards: host.querySelectorAll('.rsr-card').length,
        nav: host.querySelectorAll('[data-rsr-nav]').length,
        clocks: text.includes('2026-12-30T18:52:58Z') && text.includes('Unknown'),
        overflow: document.documentElement.scrollWidth - innerWidth,
      };
    })()`);
    assert.equal(cards.cards === 26 && cards.nav === 26 && cards.clocks, true, JSON.stringify(cards));
    assert.ok(cards.overflow <= 0, `registry overflow ${cards.overflow}`);
    await shot(`registry_${width}_${theme}.png`);

    for (const [sourceId, tab, anchor, ticker] of DESTINATIONS) {
      await openFresh(width, theme);
      await openRegistry();
      await ev(`document.querySelector('[data-rsr-nav="${sourceId}"]')?.focus(); true`);
      await key("Enter");
      report.opens += 1;
      await until(
        () => ev(`document.querySelector('[data-research-tab-btn="${tab}"]')?.getAttribute("aria-selected") === "true"`),
        `${sourceId} tab`,
      );
      let lastState = null;
      try {
        await until(async () => {
          lastState = await cardState(anchor);
          if (sourceId === "source_coverage_catalog") {
            return lastState.activeTab === "sources";
          }
          if (sourceId === "msft_annual_tagged_cash") {
            return (
              lastState.hostPresent &&
              lastState.text.includes("71.611") &&
              lastState.text.includes("66.987") &&
              lastState.text.includes("Unknown") &&
              lastState.armed === "" &&
              lastState.cardFocused
            );
          }
          if (ticker) {
            return lastState.loadFocused && lastState.loadTicker === ticker && lastState.search.includes(`ticker=${ticker}`);
          }
          if (sourceId === "bea_gdp_release") {
            return lastState.hostPresent && lastState.hostInView && lastState.hostFocused && lastState.text.includes("4.3");
          }
          if (sourceId === "bls_eci_table_a") {
            return lastState.hostPresent && lastState.hostInView && lastState.hostFocused && lastState.text.includes("September 2026");
          }
          if (sourceId === "fed_g19_release") {
            return lastState.hostPresent && lastState.hostInView && lastState.hostFocused && lastState.text.includes("5,224.4");
          }
          return lastState.hostPresent && lastState.hostInView && lastState.hostFocused;
        }, `${sourceId} settle`, 10000);
      } catch (error) {
        report.failedDestination = { sourceId, width, theme, lastState, error: String(error) };
        writeFileSync(join(OUT, "ui_report.json"), JSON.stringify(report, null, 2));
        throw error;
      }
      const state = await cardState(anchor);
      try {
        assert.ok(state.overflow <= 0, `${sourceId} overflow ${state.overflow}`);
        if (sourceId === "bea_pce_release") assert.ok(state.text.includes("4.2"));
        if (sourceId === "fed_g17_table11") assert.ok(state.text.includes("76.7"));
        if (sourceId === "treasury_nominal_par_curve") assert.ok(state.text.includes("5.07%"));
        if (sourceId === "bls_jolts") assert.ok(state.text.includes("7739") && state.text.includes("Dec 29, 2026"));
        if (sourceId === "bea_gdp_release") assert.ok(state.text.includes("4.3"));
        if (sourceId === "bls_eci_table_a") assert.ok(state.text.includes("September 2026"));
        if (sourceId === "fed_g19_release") assert.ok(state.text.includes("5,224.4"));
      } catch (error) {
        report.failedDestination = { sourceId, width, theme, lastState: state, error: String(error) };
        writeFileSync(join(OUT, "ui_report.json"), JSON.stringify(report, null, 2));
        throw error;
      }
      await shot(`${sourceId}_${width}_${theme}.png`);
      let returned = { tab: state.activeTab, rsr: state.activeRsr };
      if (sourceId !== "source_coverage_catalog") {
        await key("Escape");
        await until(
          () =>
            ev(
              `document.querySelector('[data-research-tab-btn="sources"]').getAttribute('aria-selected')==='true' && document.activeElement?.getAttribute('data-rsr-nav')==='${sourceId}'`,
            ),
          `${sourceId} escape return`,
        );
        returned = await ev(`({
          tab: document.querySelector('[data-research-tab-btn][aria-selected="true"]')?.getAttribute("data-research-tab-btn") || "",
          rsr: document.activeElement?.getAttribute?.("data-rsr-nav") || "",
        })`);
        if (["bea_pce_release", "company_profit_bridge_AAPL"].includes(sourceId) && width === 390 && theme === "light") {
          await shot(`${sourceId}_return_${width}_${theme}.png`);
        }
      }
      report.destinations.push({
        width,
        theme,
        sourceId,
        tab,
        anchor,
        ticker: ticker || "",
        ...state,
        returnTab: returned.tab,
        returnRsr: returned.rsr,
      });
    }
  }

  for (const [width, theme] of VIEWPORTS) {
    const variant = { width, theme };
    await openFresh(width, theme);
    await ev(`(() => {
      window.__navHist = [];
      const push = history.pushState.bind(history);
      const replace = history.replaceState.bind(history);
      history.pushState = (...args) => { window.__navHist.push(["push", String(args[2] || "")]); return push(...args); };
      history.replaceState = (...args) => { window.__navHist.push(["replace", String(args[2] || "")]); return replace(...args); };
      return true;
    })()`);
    await armPalette("AAPL");
    const afterAapl = await ev("({ search: location.search, historyLength: history.length, load: document.querySelector('[data-operator-company-load]')?.getAttribute('data-operator-company-load') || '', hist: window.__navHist.slice() })");
    await ev("window.__navHist = []; true");
    await armPalette("NVDA");
    const afterNvda = await ev("({ search: location.search, historyLength: history.length, load: document.querySelector('[data-operator-company-load]')?.getAttribute('data-operator-company-load') || '', hist: window.__navHist.slice() })");
    await ev("history.back(); true");
    await sleep(250);
    const afterBack = await ev("({ search: location.search, load: document.querySelector('[data-operator-company-load]')?.getAttribute('data-operator-company-load') || '', tab: document.querySelector('[data-research-tab-btn][aria-selected=\"true\"]')?.getAttribute('data-research-tab-btn') || '' })");
    await ev("history.forward(); true");
    await sleep(250);
    const afterForward = await ev("({ search: location.search, load: document.querySelector('[data-operator-company-load]')?.getAttribute('data-operator-company-load') || '' })");
    await ev("window.__navHist = []; true");
    await armPalette("NVDA");
    const afterDup = await ev("({ historyLength: history.length, load: document.querySelector('[data-operator-company-load]')?.getAttribute('data-operator-company-load') || '', hist: window.__navHist.slice() })");
    variant.palette = { afterAapl, afterNvda, afterBack, afterForward, afterDup };
    await shot(`palette_back_forward_${width}_${theme}.png`);
    report.variants.push(variant);
  }

  if (GLOBAL) {
    await openFresh(390, "light", "/?tab=company-history&ticker=GOOG&as_of=2026-12-29");
  await until(() => ev("(document.getElementById('cioOperatorStatus')?.innerText || '').includes('Reset to Brief')"), "goog rejected");
  const googBefore = await ev("({ path: location.pathname + location.search, historyLength: history.length, status: document.getElementById('cioOperatorStatus')?.innerText || '' })");
  await ev(`(() => {
    window.__navHist = [];
    const push = history.pushState.bind(history);
    const replace = history.replaceState.bind(history);
    history.pushState = (...args) => { window.__navHist.push(['push', String(args[2] || '')]); return push(...args); };
    history.replaceState = (...args) => { window.__navHist.push(['replace', String(args[2] || '')]); return replace(...args); };
    return true;
  })()`);
  await ev("document.getElementById('cioOperatorReset')?.click(); true");
  await until(() => ev("location.pathname + location.search === '/'"), "goog reset slash");
  report.checks.googReset = {
    before: googBefore,
    after: await ev("({ path: location.pathname + location.search, historyLength: history.length, hist: window.__navHist, tab: document.querySelector('[data-research-tab-btn][aria-selected=\"true\"]')?.getAttribute('data-research-tab-btn') || '' })"),
  };

  await openFresh(390, "light", "/?tab=brief&tab=screener");
  await until(() => ev("(document.getElementById('cioOperatorStatus')?.innerText || '').includes('Reset to Brief')"), "dup rejected");
  await ev(`(() => {
    window.__navHist = [];
    const push = history.pushState.bind(history);
    const replace = history.replaceState.bind(history);
    history.pushState = (...args) => { window.__navHist.push(['push', String(args[2] || '')]); return push(...args); };
    history.replaceState = (...args) => { window.__navHist.push(['replace', String(args[2] || '')]); return replace(...args); };
    return true;
  })()`);
  await ev("document.getElementById('cioOperatorReset')?.click(); true");
  await until(() => ev("location.pathname + location.search === '/'"), "dup reset slash");
  report.checks.dupReset = await ev("({ path: location.pathname + location.search, hist: window.__navHist, tab: document.querySelector('[data-research-tab-btn][aria-selected=\"true\"]')?.getAttribute('data-research-tab-btn') || '' })");

  await openFresh(390, "light");
  await ev("document.getElementById('cioPreviewTabBrief')?.focus(); true");
  await ev("document.getElementById('cioPreviewTabScreener')?.focus(); true");
  await key("Enter");
  await until(() => ev("location.search.includes('tab=screener')"), "direct screener");
  await ev("history.back(); true");
  await sleep(250);
  report.checks.directBack = await ev("({ search: location.search, activeTab: document.querySelector('[data-research-tab-btn][aria-selected=\"true\"]')?.getAttribute('data-research-tab-btn') || '', href: location.href })");
  await ev("history.forward(); true");
  await sleep(250);
  report.checks.directForward = await ev("({ search: location.search, activeTab: document.querySelector('[data-research-tab-btn][aria-selected=\"true\"]')?.getAttribute('data-research-tab-btn') || '' })");

  housingDelayMs = 900;
  await openFresh(390, "light");
  await openRegistry();
  await ev(`document.querySelector('[data-rsr-nav="housing_rendered"]')?.focus(); true`);
  await key("Enter");
  await until(() => ev("location.search.includes('tab=terrain')"), "housing start");
  await ev("document.getElementById('cioPreviewTabBrief')?.focus(); true");
  await key("Enter");
  await sleep(1400);
  report.checks.staleAsync = await ev(`({
    activeTab: document.querySelector('[data-research-tab-btn][aria-selected="true"]')?.getAttribute("data-research-tab-btn") || "",
    housingFocused: document.activeElement === document.getElementById("researchHousingRenderedHost"),
  })`);
  housingDelayMs = 0;

  joltsDelayMs = 700;
  await openFresh(390, "light");
  await openRegistry();
  await ev("document.querySelector('[data-rsr-nav=bls_jolts]')?.focus(); true");
  await key("Enter");
  await sleep(80);
  await ev("document.querySelector('[data-research-tab-btn=sources]')?.click(); true");
  await sleep(900);
  report.checks.staleTab = await ev("({ jolts: Boolean(document.querySelector('#researchJoltsHost')), tab: document.querySelector('[data-research-tab-btn][aria-selected=\"true\"]')?.getAttribute('data-research-tab-btn') || '' })");
  joltsDelayMs = 0;

  await openFresh(390, "light");
  await openRegistry();
  await ev(`document.querySelector('[data-rsr-nav="bls_jolts"]')?.focus(); true`);
  await key("Enter");
  await until(async () => (await cardState("researchJoltsHost")).hostInView, "jolts for overlay", 8000);
  await ev("document.getElementById('cioOperatorHelpOpen')?.click(); true");
  await until(() => ev("document.body.dataset.operatorOverlay === 'help' || !document.getElementById('cioOperatorHelp')?.hidden"), "help open");
  await key("Escape");
  await sleep(200);
  report.checks.overlayPrecedence = await ev(`({
    overlay: document.body.dataset.operatorOverlay || "",
    helpHidden: document.getElementById("cioOperatorHelp")?.hidden !== false,
    activeTab: document.querySelector('[data-research-tab-btn][aria-selected="true"]')?.getAttribute("data-research-tab-btn") || "",
    returnVisible: Boolean(document.getElementById("cioRegistryReturn") && !document.getElementById("cioRegistryReturn").hidden),
  })`);
  await shot("overlay_escape_keeps_terrain_390_light.png");

  joltsTamper = true;
  await openFresh(1440, "dark", "/#tamper");
  await ev("document.querySelector('[data-research-tab-btn=terrain]')?.click(); true");
  await until(() => ev("Boolean(document.querySelector('#researchJoltsHost'))"), "tamper host");
  const tamperText = await until(async () => {
    const text = await ev("document.querySelector('#researchJoltsHost')?.innerText || ''");
    return text.includes("Unknown") || text.includes("7739") ? text : "";
  }, "tamper unknown");
  assert.equal(String(tamperText).includes("Unknown"), true, String(tamperText));
  assert.equal(String(tamperText).includes("7739"), false, String(tamperText));
  report.checks.tamper = true;
  joltsTamper = false;

  registryTamper = true;
  await openFresh(1440, "light", "/#registry-tamper");
  await ev("document.querySelector('[data-research-tab-btn=sources]')?.click(); true");
  await until(() => ev("document.querySelector('#researchSourceRegistryHost .rsr-panel')?.dataset.rsrStatus==='unavailable'"), "registry forgery");
  assert.equal(await ev("document.querySelectorAll('#researchSourceRegistryHost .rsr-card').length"), 0);
  report.checks.registryTamper = true;
  registryTamper = false;

  }
  report.worker = WORKER;
  report.viewports = VIEWPORTS;
  report.global = GLOBAL;
  writeFileSync(join(OUT, "ui_report.json"), JSON.stringify(report, null, 2));
  assert.equal(report.opens, DESTINATIONS.length * VIEWPORTS.length);
  assert.equal(report.destinations.length, DESTINATIONS.length * VIEWPORTS.length);
  const failedDest = report.destinations.filter((row) => row.activeTab !== row.tab);
  if (failedDest.length) throw new Error(`destination tab failures ${failedDest.map((row) => row.sourceId).join(",")}`);
  const failedReturn = report.destinations.filter(
    (row) => row.sourceId !== "source_coverage_catalog" && (row.returnTab !== "sources" || row.returnRsr !== row.sourceId),
  );
  if (failedReturn.length) throw new Error(`return failures ${failedReturn.map((row) => row.sourceId).join(",")}`);
  for (const variant of report.variants) {
    if (!variant.palette.afterAapl.search.includes("ticker=AAPL")) throw new Error("palette AAPL");
    if (!variant.palette.afterNvda.search.includes("ticker=NVDA")) throw new Error("palette NVDA");
    if (!(variant.palette.afterNvda.hist || []).some((row) => row[0] === "push" && String(row[1]).includes("ticker=NVDA"))) throw new Error("palette push");
    if ((variant.palette.afterNvda.hist || []).some((row) => row[0] === "replace" && String(row[1]).includes("ticker=NVDA"))) throw new Error("palette replace");
    if (!variant.palette.afterBack.search.includes("ticker=AAPL") || variant.palette.afterBack.load !== "AAPL") throw new Error("palette back");
    if (!variant.palette.afterForward.search.includes("ticker=NVDA") || variant.palette.afterForward.load !== "NVDA") throw new Error("palette forward");
    if ((variant.palette.afterDup.hist || []).some((row) => row[0] === "push")) throw new Error("duplicate ticker push");
  }
  if (GLOBAL) if (report.checks.googReset.after.path !== "/" || report.checks.googReset.after.tab !== "brief") throw new Error("goog reset");
  if (GLOBAL) if ((report.checks.googReset.after.hist || []).some((row) => row[0] === "push")) throw new Error("goog reset pushed");
  if (GLOBAL) if (!(report.checks.googReset.after.hist || []).some((row) => row[0] === "replace" && row[1] === "/")) throw new Error("goog reset replace");
  if (GLOBAL) if (report.checks.dupReset.path !== "/" || report.checks.dupReset.tab !== "brief") throw new Error("dup reset");
  if (GLOBAL) if ((report.checks.dupReset.hist || []).some((row) => row[0] === "push")) throw new Error("dup reset pushed");
  if (GLOBAL) if (report.checks.directBack.activeTab !== "brief" || report.checks.directBack.href === "about:blank") throw new Error("direct back");
  if (GLOBAL) if (report.checks.directForward.activeTab !== "screener") throw new Error("direct forward");
  if (GLOBAL) if (report.checks.staleAsync.activeTab !== "brief" || report.checks.staleAsync.housingFocused) throw new Error("stale async steal");
  if (GLOBAL) if (report.checks.staleTab.tab !== "sources" || report.checks.staleTab.jolts) throw new Error("stale tab");
  if (GLOBAL) if (report.checks.overlayPrecedence.activeTab !== "terrain" || report.checks.overlayPrecedence.helpHidden !== true) throw new Error("overlay precedence");
  assert.equal(report.errors.length, 0, JSON.stringify(report.errors));
} catch (error) {
  report.fatal = String(error?.stack || error);
  writeFileSync(join(OUT, "ui_report.json"), JSON.stringify(report, null, 2));
  throw error;
} finally {
  try {
    ws?.close();
  } catch {}
  chrome.kill();
  fixture.close();
  await sleep(400);
  try {
    rmSync(profile, { recursive: true, force: true });
  } catch {}
}

writeFileSync(join(OUT, "ui_report.json"), `${JSON.stringify(report, null, 2)}\n`);
console.log(JSON.stringify({ ok: true, port, opens: report.opens, errors: report.errors.length, screenshots: report.screenshots.length }));
