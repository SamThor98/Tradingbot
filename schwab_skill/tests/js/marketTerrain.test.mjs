import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import {
  altitudeGeometry,
  applySandboxScenario,
  bindMarketTerrain,
  buildMarketTerrainExport,
  classifyTerrainStatus,
  formatSignedPct,
  formatSignedPp,
  MARKET_TERRAIN_SECTORS,
  MARKET_TERRAIN_THEMES,
  marketTerrainHtml,
  measuredNumber,
  normalizeMarketTerrain,
  terrainLayout,
} from "../../webapp/static/modules/marketTerrain.js";

const CSS = readFileSync(new URL("../../webapp/static/marketTerrain.css", import.meta.url), "utf8");
const SRC = readFileSync(new URL("../../webapp/static/modules/marketTerrain.js", import.meta.url), "utf8");

function sector(ticker, returnPct, extra = {}) {
  return {
    ticker,
    name: extra.name || ticker,
    return_pct: returnPct,
    relative_pp: extra.relative_pp,
    start_date: extra.start_date || "2026-12-26",
    end_date: extra.end_date || "2026-12-29",
    start_close: extra.start_close ?? 100,
    end_close: extra.end_close ?? 101,
    n_sessions: extra.n_sessions ?? 1,
    n_matched_dates: extra.n_matched_dates ?? (extra.n_sessions ?? 1) + 1,
    status: extra.status || "ok",
    stale: extra.stale === true,
    family: extra.family,
  };
}

const MEASURED = {
  schema_id: "market_terrain_v1",
  status: "ok",
  as_of: "2026-12-29",
  session_date: "2026-12-29",
  session_start: "2026-12-26",
  session_end: "2026-12-29",
  horizon_sessions: 1,
  price_only: true,
  price_basis: "split_adjusted_close",
  source: { name: "eodhd_compact" },
  altitude_scale_pp: 5,
  benchmark: {
    ticker: "SPY",
    return_pct: 0.4,
    start_date: "2026-12-26",
    end_date: "2026-12-29",
    start_close: 500,
    end_close: 502,
    status: "ok",
  },
  sectors: [
    sector("XLB", 0.1, { relative_pp: -0.3 }),
    sector("XLC", 0.4, { relative_pp: 0 }),
    sector("XLE", 1.2, { relative_pp: 0.8 }),
    sector("XLF", -0.2, { relative_pp: -0.6 }),
    sector("XLI", 0.5, { relative_pp: 0.1 }),
    sector("XLK", 1.5, { relative_pp: 1.1 }),
    sector("XLP", 0.0, { relative_pp: -0.4 }),
    sector("XLRE", null, { relative_pp: null, status: "unknown", start_close: null, end_close: null }),
    sector("XLU", -0.8, { relative_pp: -1.2, status: "stale", stale: true }),
    sector("XLV", 0.7, { relative_pp: 0.3 }),
    sector("XLY", 0.9, { relative_pp: 0.5 }),
  ],
  themes: [sector("SMH", 2.0, { relative_pp: 1.6, family: "theme", name: "Semiconductors" })],
  horizons: {
    5: {
      session_start: "2026-12-22",
      session_end: "2026-12-29",
      benchmark: { ticker: "SPY", return_pct: 1.1, start_date: "2026-12-22", end_date: "2026-12-29", status: "ok" },
      sectors: [sector("XLK", 2.4, { relative_pp: 1.3, start_date: "2026-12-22", n_sessions: 5 })],
    },
    20: {
      session_start: "2026-12-01",
      session_end: "2026-12-29",
      benchmark: { ticker: "SPY", return_pct: -0.5, start_date: "2026-12-01", end_date: "2026-12-29", status: "ok" },
      sectors: [sector("XLE", -1.4, { relative_pp: -0.9, start_date: "2026-12-01", n_sessions: 20 })],
    },
  },
  macro: [
    { id: "VIX", label: "VIX index level", status: "ok", value: 14.2, unit: "index", as_of: "2026-12-29", source: "eodhd_compact" },
  ],
  caveats: ["Price-only ETF sample."],
};

function fakeRoot() {
  const listeners = { click: [], change: [], input: [], submit: [], keydown: [] };
  const root = {
    contains: () => true,
    addEventListener(type, fn) {
      listeners[type].push(fn);
    },
    removeEventListener(type, fn) {
      listeners[type] = (listeners[type] || []).filter((item) => item !== fn);
    },
    querySelector(selector) {
      if (selector === "[data-mt-controls]") {
        return {
          querySelector(inner) {
            if (inner.includes("marketTerrainHorizon")) return { value: "5" };
            if (inner.includes("marketTerrainMode")) return { value: "sandbox" };
            if (inner.includes("family")) return { value: "sector" };
            if (inner.includes("signFilter")) return { value: "positive" };
            if (inner.includes("view")) return { value: "bars" };
            return { value: "" };
          },
        };
      }
      if (selector === "[data-mt-sandbox-form]") {
        return {
          querySelector(inner) {
            if (inner.includes("marketShock")) return { value: "-2" };
            if (inner.includes("sectorShock")) return { value: "1.5" };
            if (inner.includes("sandboxTicker")) return { value: "XLK" };
            return { value: "" };
          },
        };
      }
      return null;
    },
    querySelectorAll() {
      return [];
    },
    dispatch(type, event) {
      for (const fn of listeners[type] || []) fn(event);
    },
  };
  return root;
}

test("measuredNumber keeps zero and rejects blanks", () => {
  assert.equal(measuredNumber(0), 0);
  assert.equal(measuredNumber("0"), 0);
  assert.equal(measuredNumber(""), null);
  assert.equal(measuredNumber(null), null);
  assert.equal(measuredNumber(undefined), null);
});

test("heading, eleven sectors, horizon, and dated sample render", () => {
  const html = marketTerrainHtml(MEASURED, { selectedTicker: "XLK" });
  assert.match(html, /Where did the sector ETFs sit versus SPY\?/);
  assert.match(html, /APEX Market Terrain/);
  for (const row of MARKET_TERRAIN_SECTORS) {
    assert.match(html, new RegExp(row.ticker));
  }
  assert.match(html, /1 session/);
  assert.match(html, /5 sessions/);
  assert.match(html, /20 sessions/);
  assert.match(html, /2026-12-26/);
  assert.match(html, /2026-12-29/);
  assert.match(html, /\+1\.50%/);
  assert.match(html, /\+1\.10 pp/);
  assert.match(html, /price-only/);
  assert.match(html, /not importance and not cause/);
  assert.match(html, /not daily importance|not importance/);
});

test("null stays Unknown and stored zero stays zero", () => {
  const html = marketTerrainHtml(MEASURED);
  assert.match(html, /XLRE/);
  assert.match(html, /Unknown/);
  assert.match(html, /0\.00 pp/);
  assert.match(html, /0\.00%/);
  assert.equal(formatSignedPct(0), "0.00%");
  assert.equal(formatSignedPp(0), "0.00 pp");
  assert.equal(formatSignedPct(null), "Unknown");
  assert.equal(formatSignedPp(null), "Unknown");
});

test("stale partial unknown and unavailable stay distinct", () => {
  assert.equal(classifyTerrainStatus({ status: "stale" }), "stale");
  assert.equal(classifyTerrainStatus({ status: "partial" }), "partial");
  assert.equal(classifyTerrainStatus({ status: "unknown" }), "unknown");
  assert.equal(classifyTerrainStatus({ status: "unavailable" }), "unavailable");
  const stale = marketTerrainHtml({ ...MEASURED, status: "stale", stale: true });
  const partial = marketTerrainHtml({ ...MEASURED, status: "partial" });
  const unknown = marketTerrainHtml({ status: "unknown" });
  assert.match(stale, /data-mt-status="stale"/);
  assert.match(stale, /data-terrain-state="stale"/);
  assert.match(partial, /data-mt-status="partial"/);
  assert.match(unknown, /data-mt-status="unknown"/);
  assert.match(unknown, /Unknown/);
});

test("macro strip shows real VIX and explicit USO GLD rates gaps", () => {
  const html = marketTerrainHtml(MEASURED);
  assert.match(html, /VIX/);
  assert.match(html, /14\.2/);
  assert.match(html, /USO/);
  assert.match(html, /GLD/);
  assert.match(html, /DGS10/);
  assert.match(html, /Unavailable/);
  assert.match(html, /10-year Treasury yield/);
  assert.doesNotMatch(html, /USO[\s\S]{0,80}14\.2/);
});

test("altitude scale is fixed, symmetric, and does not treat null as zero height label", () => {
  const up = altitudeGeometry(2.5, 5);
  const down = altitudeGeometry(-2.5, 5);
  const zero = altitudeGeometry(0, 5);
  const missing = altitudeGeometry(null, 5);
  const clipped = altitudeGeometry(9, 5);
  assert.equal(up.height, 0.5);
  assert.equal(down.height, -0.5);
  assert.equal(zero.height, 0);
  assert.equal(zero.measured, true);
  assert.equal(missing.measured, false);
  assert.equal(missing.sign, "unknown");
  assert.equal(clipped.clipped, true);
  assert.equal(clipped.height, 1);
});

test("horizon five uses the nested dated sample", () => {
  const model = normalizeMarketTerrain(MEASURED, { horizon: 5 });
  assert.equal(model.horizon, 5);
  assert.equal(model.benchmark.returnPct, 1.1);
  const xlk = model.sectors.find((row) => row.ticker === "XLK");
  assert.equal(xlk.returnPct, 2.4);
  assert.equal(xlk.relativePp, 1.3);
  const html = marketTerrainHtml(MEASURED, { horizon: 5 });
  assert.match(html, /data-mt-horizon="5"/);
  assert.match(html, /2026-12-22/);
});

test("theme proxy appears when supplied and stays optional", () => {
  const withTheme = marketTerrainHtml(MEASURED);
  const without = marketTerrainHtml({ ...MEASURED, themes: [] });
  assert.match(withTheme, /SMH/);
  assert.doesNotMatch(without, /data-mt-select="SMH"/);
});

test("sandbox blank inputs are not disguised as a live zero", () => {
  const html = marketTerrainHtml(MEASURED, { mode: "sandbox" });
  assert.match(html, /HYPOTHETICAL|Hypothetical sandbox|SANDBOX/);
  assert.match(html, /not a forecast/);
  assert.match(html, /placeholder="Enter shock"/);
  assert.match(html, /Blank is not a live zero/);
  assert.doesNotMatch(html, /data-mt-sandbox-field="marketShock"[^>]*value="0"/);
  const model = normalizeMarketTerrain(MEASURED);
  const idle = applySandboxScenario(model, { marketShock: "" });
  assert.equal(idle.ready, false);
  assert.equal(idle.marketShock, null);
});

test("sandbox arithmetic applies uniform market shock and optional sector shock", () => {
  const model = normalizeMarketTerrain(MEASURED);
  const marketOnly = applySandboxScenario(model, { marketShock: "-2" });
  assert.equal(marketOnly.ready, true);
  assert.equal(marketOnly.spyReturnPct, -2);
  const xlk = marketOnly.sectors.find((row) => row.ticker === "XLK");
  assert.equal(xlk.returnPct, null);
  assert.equal(xlk.relativePp, null);
  const shocked = applySandboxScenario(model, { marketShock: "-2", sectorShock: "1.5", sandboxTicker: "XLK" });
  const xlk2 = shocked.sectors.find((row) => row.ticker === "XLK");
  const xle = shocked.sectors.find((row) => row.ticker === "XLE");
  const xlfZero = applySandboxScenario(model, { marketShock: "1", sectorShock: "0", sandboxTicker: "XLF" });
  assert.equal(xlk2.returnPct, -0.5);
  assert.equal(xlk2.relativePp, 1.5);
  assert.equal(xle.returnPct, null);
  assert.equal(xlfZero.sectors.find((row) => row.ticker === "XLF").returnPct, 1);
  assert.equal(xlfZero.sectors.find((row) => row.ticker === "XLF").relativePp, 0);
  const html = marketTerrainHtml(MEASURED, {
    mode: "sandbox",
    marketShock: "-2",
    sectorShock: "1.5",
    sandboxTicker: "XLK",
    selectedTicker: "XLK",
  });
  assert.match(html, /not a trading decision/);
  assert.match(html, /not a portfolio allocation/);
  assert.match(html, /hypothetical/);
  assert.match(html, /Unspecified residuals stay Unknown/);
});

test("entered zero shock is allowed and distinct from blank", () => {
  const model = normalizeMarketTerrain(MEASURED);
  const zero = applySandboxScenario(model, { marketShock: "0" });
  assert.equal(zero.ready, true);
  assert.equal(zero.marketShock, 0);
  assert.equal(zero.spyReturnPct, 0);
});

test("HTML injection in labels is escaped", () => {
  const html = marketTerrainHtml({
    ...MEASURED,
    source: { name: "<script>alert(1)</script>" },
    sectors: [sector("XLK", 1, { name: "<img src=x onerror=alert(1)>" })],
    caveats: ["<svg onload=alert(1)>"],
  });
  assert.doesNotMatch(html, /<script>alert\(1\)<\/script>/);
  assert.doesNotMatch(html, /<img src=x onerror=alert\(1\)>/);
  assert.match(html, /&lt;script&gt;alert\(1\)&lt;\/script&gt;/);
});

test("renderer source has no network, WebGL, or null-to-zero coercion", () => {
  assert.doesNotMatch(SRC, /\bfetch\s*\(/);
  assert.doesNotMatch(SRC, /XMLHttpRequest/);
  assert.doesNotMatch(SRC, /WebGL/);
  assert.doesNotMatch(SRC, /getContext\(/);
  assert.match(SRC, /Missing values stay Unknown/);
});

test("export payloads stay local and label hypothetical separately", () => {
  const measured = buildMarketTerrainExport(MEASURED, { horizon: 1 });
  const hypo = buildMarketTerrainExport(MEASURED, {
    exportKind: "hypothetical",
    marketShock: "-2",
    sandboxTicker: "XLK",
    sectorShock: "1.5",
  });
  assert.equal(measured.kind, "measured");
  assert.equal(measured.sectors.length, 11);
  assert.equal(measured.sectors.find((row) => row.ticker === "XLRE").return_pct, null);
  assert.equal(hypo.kind, "hypothetical");
  assert.match(hypo.label, /Not a forecast/);
  assert.equal(hypo.market_shock_pct, -2);
});

test("bind emits horizon, selection, sandbox, and export without fetching", () => {
  const root = fakeRoot();
  const seen = [];
  bindMarketTerrain(root, {
    onHorizonChange: (value) => seen.push(["horizon", value]),
    onModeChange: (value) => seen.push(["mode", value]),
    onFilterChange: (value) => seen.push(["filter", value.horizon, value.view]),
    onSelectTicker: (value) => seen.push(["select", value]),
    onCompareToggle: (value) => seen.push(["compare", value]),
    onSandboxChange: (value) => seen.push(["sandbox", value.marketShock]),
    onSandboxApply: (value) => seen.push(["apply", value.sandboxTicker]),
    onExport: (kind) => seen.push(["export", kind]),
  });
  root.dispatch("change", { target: { name: "marketTerrainHorizon", value: "5", closest: () => ({}) } });
  root.dispatch("click", {
    target: {
      closest(selector) {
        if (selector === "[data-mt-select]") return { getAttribute: () => "XLE" };
        return null;
      },
    },
  });
  root.dispatch("click", {
    target: {
      closest(selector) {
        if (selector === "[data-mt-export]") return { getAttribute: () => "hypothetical" };
        return null;
      },
    },
  });
  root.dispatch("submit", {
    target: { getAttribute: (name) => (name === "data-mt-sandbox-form" ? "" : null) },
    preventDefault() {},
  });
  assert.deepEqual(
    seen.filter((row) => row[0] === "horizon" || row[0] === "select" || row[0] === "export" || row[0] === "apply"),
    [
      ["horizon", 5],
      ["select", "XLE"],
      ["export", "hypothetical"],
      ["apply", "XLK"],
    ],
  );
});

test("CSS covers 390 and 1920, dark tokens, focus, and no WebGL", () => {
  assert.match(CSS, /max-width:\s*390px/);
  assert.match(CSS, /min-width:\s*1920px/);
  assert.match(CSS, /data-color-theme="dark"/);
  assert.match(CSS, /:focus-visible/);
  assert.match(CSS, /--ol-text/);
  assert.doesNotMatch(CSS, /WebGL/);
  assert.match(CSS, /overflow-x:\s*auto/);
});

test("actual market_terrain_v1 contract fields render without inventing values", () => {
  const payload = {
    schema_id: "market_terrain_v1",
    status: "partial",
    as_of: "2026-12-29",
    horizon: 5,
    horizon_sessions: 5,
    price_only: true,
    price_basis: "split_adjusted_close",
    window: { start: "2026-12-22", end: "2026-12-29", n_dates: 6 },
    display: { scale_pp: 5, fitted_to_sample: false, altitude_is_importance: false },
    market: {
      ticker: "SPY",
      return_pct: 1.25,
      window_start: "2026-12-22",
      window_end: "2026-12-29",
      start_close: 500,
      end_close: 506.25,
      status: "ok",
      provenance: { source_id: "eodhd_compact" },
    },
    sectors: [
      {
        ticker: "XLK",
        role: "sector_etf",
        label: "Technology SPDR ETF",
        return_pct: 2.4,
        vs_spy_pp: 1.15,
        window_start: "2026-12-22",
        window_end: "2026-12-29",
        start_close: 100,
        end_close: 102.4,
        n_matched_dates: 6,
        status: "ok",
      },
      {
        ticker: "XLE",
        role: "sector_etf",
        label: "Energy SPDR ETF",
        return_pct: null,
        vs_spy_pp: null,
        status: "unavailable",
        reason: "missing_matched_session",
      },
      {
        ticker: "XLP",
        role: "sector_etf",
        label: "Consumer Staples SPDR ETF",
        return_pct: 0,
        vs_spy_pp: -1.25,
        window_start: "2026-12-22",
        window_end: "2026-12-29",
        status: "ok",
      },
    ],
    themes: [
      {
        ticker: "SMH",
        role: "theme_etf",
        label: "VanEck Semiconductor ETF proxy",
        return_pct: 3.1,
        vs_spy_pp: 1.85,
        status: "ok",
      },
    ],
    breadth: { up: 4, down: 6, flat: 1, unknown: 0, measured: 11, universe: 11, basis: "simple_etf_return_pct" },
    dispersion: { n: 10, range_pp: 2.4, stdev_vs_spy_pp: 0.8, min_vs_spy_pp: -1.25, max_vs_spy_pp: 1.15 },
    macro: {
      spy: { ticker: "SPY", status: "ok", return_pct: 1.25, start: "2026-12-22", end: "2026-12-29" },
      vix: { ticker: "VIX", status: "ok", level: 14.8, level_change: -0.3, label: "CBOE VIX index level" },
      unavailable: [
        { ticker: "USO", status: "unavailable", reason: "uso_missing_not_wti_spot", note: "USO is absent. XLE is not used as an oil substitute.", return_pct: null, level: null },
        { ticker: "GLD", status: "unavailable", reason: "gld_missing_not_gold_spot", note: "GLD is absent. No gold proxy is substituted.", return_pct: null, level: null },
        { ticker: "TLT", status: "unavailable", reason: "tlt_missing_not_treasury_yield", note: "TLT is absent. No Treasury yield series is substituted.", return_pct: null, level: null },
      ],
    },
    caveats: ["Relative moves are percentage points versus the matched SPY return."],
  };
  const model = normalizeMarketTerrain(payload, { horizon: 5 });
  assert.equal(model.horizon, 5);
  assert.equal(model.scale, 5);
  assert.equal(model.benchmark.returnPct, 1.25);
  assert.equal(model.sessionStart, "2026-12-22");
  const xlk = model.sectors.find((row) => row.ticker === "XLK");
  const xle = model.sectors.find((row) => row.ticker === "XLE");
  const xlp = model.sectors.find((row) => row.ticker === "XLP");
  assert.equal(xlk.relativePp, 1.15);
  assert.equal(xlk.name, "Technology SPDR ETF");
  assert.equal(xle.returnPct, null);
  assert.equal(xlp.returnPct, 0);
  assert.equal(model.breadth.positive, 4);
  assert.equal(model.dispersion.stdevPp, 0.8);
  const html = marketTerrainHtml(payload, { horizon: 5, selectedTicker: "XLK" });
  assert.match(html, /Technology SPDR ETF/);
  assert.match(html, /\+1\.15 pp/);
  assert.match(html, /0\.00%/);
  assert.match(html, /missing_matched_session|Unknown|unavailable/);
  assert.match(html, /14\.8/);
  assert.match(html, /USO is absent/);
  assert.match(html, /GLD is absent/);
  assert.match(html, /DGS10|rates/i);
  assert.match(html, /Unavailable/);
  assert.match(html, /simple_etf_return_pct|simple ETF return/);
  assert.doesNotMatch(html, /XLE[\s\S]{0,40}\+0\.00%/);
});

function assertLayoutInsideViewBox(layout) {
  const { viewBox, tiles, plane } = layout;
  const points = [...plane];
  for (const tile of tiles) {
    points.push(...tile.prism.top, ...tile.prism.left, ...tile.prism.right, tile.labelAt);
  }
  for (const point of points) {
    assert.ok(point[0] >= viewBox.x - 0.05, `x ${point[0]} clipped left of ${viewBox.x}`);
    assert.ok(point[0] <= viewBox.x + viewBox.width + 0.05, `x ${point[0]} clipped right`);
    assert.ok(point[1] >= viewBox.y - 0.05, `y ${point[1]} clipped top`);
    assert.ok(point[1] <= viewBox.y + viewBox.height + 0.05, `y ${point[1]} clipped bottom`);
  }
  const visible = tiles.filter((tile) => tile.labelVisible !== false);
  for (let i = 0; i < visible.length; i += 1) {
    for (let j = i + 1; j < visible.length; j += 1) {
      const a = visible[i].labelBox;
      const b = visible[j].labelBox;
      const overlap = a.minX < b.maxX && a.maxX > b.minX && a.minY < b.maxY && a.maxY > b.minY;
      assert.equal(overlap, false, `labels ${visible[i].row.ticker} and ${visible[j].row.ticker} overlap`);
    }
  }
}

test("terrain layout fits 18, 11, and 7 tiles without clipping", () => {
  const model = normalizeMarketTerrain(MEASURED);
  const all = model.sectors.concat(model.themes);
  assert.equal(all.length, 12);
  const eighteen = model.sectors.concat(
    MARKET_TERRAIN_THEMES.map((item) => ({
      ticker: item.ticker,
      name: item.name,
      family: "theme",
      returnPct: 0.2,
      relativePp: 0.1,
      status: "ok",
    })),
  );
  assert.equal(eighteen.length, 18);
  for (const rows of [eighteen, model.sectors, eighteen.filter((row) => row.family === "theme")]) {
    const layout = terrainLayout(rows, model.scale);
    assert.equal(layout.tiles.length, rows.length);
    assertLayoutInsideViewBox(layout);
    assert.ok(layout.viewBox.x <= layout.bounds.minX);
    assert.ok(layout.viewBox.x + layout.viewBox.width >= layout.bounds.maxX);
    const html = marketTerrainHtml(
      {
        ...MEASURED,
        themes: MARKET_TERRAIN_THEMES.map((item) => sector(item.ticker, 0.2, { relative_pp: 0.1, family: "theme" })),
      },
      { family: rows.length === 11 ? "sector" : rows.length === 7 ? "theme" : "all" },
    );
    assert.match(html, /viewBox="/);
    assert.doesNotMatch(html, /viewBox="0 0 720 420"/);
    assert.match(html, new RegExp(`data-mt-tile-count="${rows.length}"`));
  }
});

test("detail labels matched dates separately from horizon sessions", () => {
  const one = marketTerrainHtml(MEASURED, { selectedTicker: "XLK" });
  assert.match(one, /Matched dates<\/dt><dd class="mono-nums">2<\/dd>/);
  assert.match(one, /Horizon sessions<\/dt><dd class="mono-nums">1<\/dd>/);
  const html = marketTerrainHtml(
    {
      ...MEASURED,
      horizons: {
        ...MEASURED.horizons,
        5: {
          ...MEASURED.horizons[5],
          sectors: [sector("XLK", 2.4, { relative_pp: 1.3, start_date: "2026-12-22", n_sessions: 5, n_matched_dates: 6 })],
        },
      },
    },
    { horizon: 5, selectedTicker: "XLK" },
  );
  assert.match(html, /Matched dates/);
  assert.match(html, /Horizon sessions/);
  assert.doesNotMatch(html, /<dt>Sessions<\/dt>/);
  assert.match(html, /Matched dates<\/dt><dd class="mono-nums">6<\/dd>/);
  assert.match(html, /Horizon sessions<\/dt><dd class="mono-nums">5<\/dd>/);
});

test("sandbox labels hypothetical values and keeps measured baseline KPIs labeled", () => {
  const html = marketTerrainHtml(MEASURED, {
    mode: "sandbox",
    marketShock: "-2",
    sectorShock: "3",
    sandboxTicker: "XLK",
    selectedTicker: "XLK",
  });
  assert.match(html, /Hypothetical return/);
  assert.match(html, /Hypothetical sign/);
  assert.match(html, /\+1\.00%/);
  assert.match(html, /Historical measured baseline/);
  assert.doesNotMatch(html, /<dt>Actual return<\/dt>/);
  assert.doesNotMatch(html, /<dt>Measured sign<\/dt>/);
  assert.match(html, /<th scope="col">Hypothetical<\/th>/);
  assert.match(html, /Hypothetical sign/);
  assert.match(html, /not a forecast/);
  assert.match(html, /Unknown/);
  const model = normalizeMarketTerrain(MEASURED);
  const shocked = applySandboxScenario(model, { marketShock: "-2", sectorShock: "3", sandboxTicker: "XLK" });
  assert.equal(shocked.sectors.find((row) => row.ticker === "XLK").returnPct, 1);
  assert.equal(shocked.sectors.find((row) => row.ticker === "XLE").returnPct, null);
  assert.equal(model.breadth.measured, 10);
});

test("sandbox form controls and CSS keep native selects inside the panel", () => {
  const html = marketTerrainHtml(MEASURED, { mode: "sandbox" });
  assert.match(html, /<select name="sandboxTicker"/);
  assert.match(html, /<select name="family"/);
  assert.match(html, /name="marketTerrainHorizon"/);
  assert.match(html, /mt-bars-fallback/);
  assert.match(CSS, /\.mt-sandbox-form select/);
  assert.match(CSS, /max-width:\s*100%/);
  assert.match(CSS, /min-width:\s*0/);
  assert.match(CSS, /margin:\s*0/);
  assert.match(CSS, /mt-bars-fallback/);
});

test("crowded 20-session labels avoid overlap and keep selected priority", () => {
  const crowded = MARKET_TERRAIN_SECTORS.concat(MARKET_TERRAIN_THEMES).map((item) => ({
    ticker: item.ticker,
    name: item.name,
    family: item.family,
    returnPct: item.family === "theme" ? 10 : -10,
    relativePp: item.family === "theme" ? 10 : -10,
    status: "ok",
  }));
  const layout = terrainLayout(crowded, 10, "CIBR");
  assert.equal(layout.tiles.length, 18);
  assertLayoutInsideViewBox(layout);
  const selected = layout.tiles.find((tile) => tile.row.ticker === "CIBR");
  assert.equal(selected.labelVisible, true);
  const visible = layout.tiles.filter((tile) => tile.labelVisible);
  assert.ok(visible.length >= 1);
  assert.ok(layout.hiddenLabelCount >= 1);
  assert.equal(layout.hiddenLabelCount, layout.tiles.length - visible.length);
  const payload = {
    ...MEASURED,
    horizons: null,
    horizon_sessions: 20,
    display: { scale_pp: 10 },
    sectors: MARKET_TERRAIN_SECTORS.map((item) =>
      sector(item.ticker, -10, { relative_pp: -10, name: item.name, n_sessions: 20, n_matched_dates: 21 }),
    ),
    themes: MARKET_TERRAIN_THEMES.map((item) =>
      sector(item.ticker, 10, {
        relative_pp: 10,
        name: item.name,
        family: "theme",
        n_sessions: 20,
        n_matched_dates: 21,
      }),
    ),
  };
  const html = marketTerrainHtml(payload, { horizon: 20, selectedTicker: "CIBR" });
  assert.match(html, /data-mt-tile-count="18"/);
  assert.match(html, /aria-label="CIBR /);
  assert.match(html, /<title>CIBR /);
  assert.match(html, /data-mt-select="HACK"/);
  assert.match(html, /data-mt-select="XLB"/);
  assert.match(html, /data-mt-select="XLC"/);
  assert.match(html, /data-mt-select="XLY"/);
  assert.match(html, /Some map labels are hidden to prevent overlap/);
  assert.match(html, /not missing data/);
  assert.match(html, /mt-bar-tile/);
  assert.match(html, /Dated sample table/);
  for (const ticker of ["CIBR", "HACK", "XLB", "XLC", "XLY"]) {
    assert.match(html, new RegExp(`<th scope="row">${ticker}</th>`));
  }
  assert.match(html, /-10\.00 pp/);
  assert.match(html, /\+10\.00 pp/);
  const model = normalizeMarketTerrain(payload, { horizon: 20 });
  assert.equal(model.sectors.find((row) => row.ticker === "XLB").relativePp, -10);
  assert.equal(model.themes.find((row) => row.ticker === "CIBR").relativePp, 10);
});

test("compare table and bars view render selected detail", () => {
  const html = marketTerrainHtml(MEASURED, {
    view: "bars",
    selectedTicker: "XLE",
    compareTickers: ["XLE", "XLK"],
  });
  assert.match(html, /data-mt-view="bars"/);
  assert.match(html, /mt-bar-tile/);
  assert.match(html, /Compare/);
  assert.match(html, /XLE/);
  assert.match(html, /XLK/);
  assert.match(html, /Selected sample|XLE · Energy/);
});
