import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import {
  bindDriverStudies,
  classifyStudyStatus,
  coefficientBarGeometry,
  driverStudiesHtml,
  formatEquity,
  formatRmse,
  formatSignedPct,
  formatVarianceShare,
  measuredNumber,
  rollingChartGeometry,
} from "../../webapp/static/modules/driverStudies.js";

const CSS = readFileSync(new URL("../../webapp/static/driverStudies.css", import.meta.url), "utf8");
const SRC = readFileSync(new URL("../../webapp/static/modules/driverStudies.js", import.meta.url), "utf8");

const MEASURED = {
  status: "ok",
  source: { name: "stored_bars", as_of: "2026-12-29T21:00:00Z", scope: "selected names" },
  as_of: "2026-12-29T21:00:00Z",
  scope: "selected names",
  frequency: "daily",
  driver: { id: "oil", label: "oil" },
  market_control: "SPY",
  period: { start: "2021-10-04", end: "2026-10-06", n: 1194 },
  finding: "Daily exposure is measurable in this stored sample.",
  exposures: [
    {
      ticker: "AAA",
      name: "Alpha Co",
      role: "Producer",
      coefficient: 0.44,
      ci_low: 0.38,
      ci_high: 0.51,
      residual_variance_explained: 0.361,
      holdout: {
        error_improvement: -3.09,
        rmse: 2.11,
        baseline_rmse: 2.08,
        n: 361,
        start: "2025-04-04",
        end: "2026-10-08",
      },
      rolling: [
        { start: "2021-10-04", end: "2022-10-17", coefficient: 0.5, ci_low: 0.4, ci_high: 0.6 },
        { start: "2022-04-11", end: "2023-04-27", coefficient: 0.58, ci_low: 0.47, ci_high: 0.68 },
      ],
    },
    {
      ticker: "BBB",
      name: "Beta Co",
      role: "Airline",
      coefficient: -0.14,
      ci_low: -0.19,
      ci_high: -0.09,
      residual_variance_explained: 0,
    },
  ],
  caveats: ["Spot change is not an investable total return."],
  methods: ["stock_return[t] = intercept + market_beta * market[t] + driver_beta * driver[t]"],
  industry: {
    status: "empty",
    datasets: [{ id: "local_industry", label: "Stored industry panel" }],
    signals: [{ id: "price_momentum", label: "Price momentum" }],
    form: { dataset: "local_industry", signal: "price_momentum" },
  },
};

function fakeRoot() {
  const listeners = { click: [], submit: [], keydown: [] };
  const nodes = [];
  const root = {
    contains: () => true,
    addEventListener(type, fn) {
      listeners[type].push(fn);
    },
    removeEventListener(type, fn) {
      listeners[type] = listeners[type].filter((item) => item !== fn);
    },
    querySelectorAll(selector) {
      return nodes.filter((node) => node.matches?.(selector));
    },
    dispatch(type, event) {
      for (const fn of listeners[type]) fn(event);
    },
    register(node) {
      nodes.push(node);
      return node;
    },
  };
  return root;
}

function fakeNode(attrs) {
  const node = {
    attrs,
    focused: false,
    getAttribute(name) {
      return Object.prototype.hasOwnProperty.call(attrs, name) ? attrs[name] : null;
    },
    hasAttribute(name) {
      return Object.prototype.hasOwnProperty.call(attrs, name);
    },
    closest(selector) {
      const key = selector.replace(/[\[\]]/g, "");
      return Object.prototype.hasOwnProperty.call(attrs, key) ? node : null;
    },
    focus() {
      node.focused = true;
    },
    matches(selector) {
      const key = selector.replace(/[\[\]]/g, "");
      return Object.prototype.hasOwnProperty.call(attrs, key);
    },
  };
  return node;
}

test("heading, tabs, and measured source clocks render without invented names", () => {
  const html = driverStudiesHtml(MEASURED);
  assert.match(html, /Driver studies/);
  assert.match(html, /Driver sensitivity/);
  assert.match(html, /Industry strategy backtest/);
  assert.match(html, /Source: stored_bars/);
  assert.doesNotMatch(html, /As of:/);
  assert.match(html, /AAA/);
  assert.match(html, /\+0\.44%/);
  assert.match(html, /−0\.14%|-0\.14%/);
  assert.match(html, /36\.1%/);
  assert.match(html, /Export results/);
  assert.match(html, /Daily/);
  assert.match(html, /Weekly/);
});

test("null stays blank and stored zero stays zero", () => {
  assert.equal(measuredNumber(null), null);
  assert.equal(measuredNumber(0), 0);
  assert.equal(formatSignedPct(null), "—");
  assert.equal(formatSignedPct(0), "0.00%");
  assert.equal(formatVarianceShare(0), "0.0%");
  const html = driverStudiesHtml({
    status: "ok",
    exposures: [{ ticker: "ZZZ", coefficient: 0, residual_variance_explained: 0, ci_low: null, ci_high: null }],
  });
  assert.match(html, /0\.00%/);
  assert.match(html, /0\.0%/);
  assert.match(html, /95% confidence interval<\/dt><dd class="mono-nums">—/);
  assert.doesNotMatch(html, /—% /);
});

test("empty, unknown, stale, and error stay distinct", () => {
  assert.equal(classifyStudyStatus({}), "ok");
  assert.equal(classifyStudyStatus(null), "unknown");
  assert.equal(classifyStudyStatus({ status: "empty", exposures: [] }), "empty");
  assert.equal(classifyStudyStatus({ status: "unknown" }), "unknown");
  assert.equal(classifyStudyStatus({ stale: true, exposures: MEASURED.exposures }), "stale");
  assert.equal(classifyStudyStatus({ ok: false, error: "bars missing" }), "error");

  const empty = driverStudiesHtml({ status: "empty", exposures: [] });
  assert.match(empty, /data-study-status="empty"/);
  assert.doesNotMatch(empty, /No measured exposures/);

  const unknown = driverStudiesHtml(null);
  assert.match(unknown, /data-study-status="unknown"/);
  assert.doesNotMatch(unknown, /Study status is Unknown/);

  const stale = driverStudiesHtml({ ...MEASURED, stale: true });
  assert.match(stale, /data-study-status="stale"/);
  assert.match(stale, /data-study-status="stale"/);
  assert.doesNotMatch(stale, /Stored study is stale/);
  assert.match(stale, /\+0\.44%/);

  const error = driverStudiesHtml({ status: "error", error: "cache read failed" });
  assert.match(error, /data-study-status="error"/);
  assert.match(error, /cache read failed/);
  assert.doesNotMatch(error, /\+0\.44%/);
});

test("malicious text is escaped in HTML and SVG labels", () => {
  const html = driverStudiesHtml({
    status: "error",
    error: `<img src=x onerror=alert(1)>`,
    source: { name: `<script>alert(1)</script>` },
    finding: `"><svg onload=alert(1)>`,
    exposures: [
      {
        ticker: "EVIL",
        name: `<img src=x onerror=alert(1)>`,
        role: `"><script>`,
        coefficient: 0.1,
        note: `<b>nope</b>`,
      },
    ],
    caveats: [`<iframe src=javascript:alert(1)>`],
    industry: { error: `<svg/onload=alert(1)>`, status: "error" },
  });
  assert.doesNotMatch(html, /<img src=x/);
  assert.doesNotMatch(html, /<script>alert/);
  assert.doesNotMatch(html, /<iframe /);
  assert.match(html, /&lt;img src=x onerror=alert\(1\)&gt;/);
  assert.match(html, /&lt;script&gt;alert\(1\)&lt;\/script&gt;/);
});

test("coefficient bars diverge around zero and omit missing intervals", () => {
  const pos = coefficientBarGeometry(0.4, 0.3, 0.5, 0.5);
  const neg = coefficientBarGeometry(-0.2, -0.3, -0.1, 0.5);
  const zero = coefficientBarGeometry(0, 0, 0, 0.5);
  assert.equal(pos.sign, "positive");
  assert.ok(pos.x > 50);
  assert.equal(neg.sign, "negative");
  assert.ok(neg.x < 50);
  assert.equal(zero.x, 50);
  assert.equal(coefficientBarGeometry(null, 0, 1, 1), null);

  const html = driverStudiesHtml(MEASURED);
  assert.match(html, /class="driver-studies-zero"/);
  assert.match(html, /95 percent interval/);
  const missingCi = driverStudiesHtml({
    exposures: [{ ticker: "AAA", coefficient: 0.2 }],
  });
  assert.doesNotMatch(missingCi, /95 percent interval Unknown/);
});

test("rolling chart keeps a zero line and unavailable state", () => {
  const geom = rollingChartGeometry([
    { end: "2022-10-17", coefficient: 0.5, ciLow: 0.4, ciHigh: 0.6, unit: "pct" },
    { end: "2023-04-27", coefficient: 0.1, ciLow: -0.05, ciHigh: 0.2, unit: "pct" },
  ]);
  assert.ok(geom);
  assert.equal(geom.points.length, 2);
  assert.ok(geom.zeroY > 0);
  const html = driverStudiesHtml(MEASURED);
  assert.match(html, /Rolling sensitivity/);
  assert.match(html, /Rolling market-controlled sensitivity/);
  const empty = driverStudiesHtml({ exposures: [{ ticker: "AAA", coefficient: 0.2, rolling: [] }] });
  assert.doesNotMatch(empty, /Rolling sensitivity is unavailable/);
});

test("holdout zero is not treated as missing, and unavailable holdout stays empty", () => {
  const html = driverStudiesHtml({
    exposures: [
      {
        ticker: "AAA",
        coefficient: 0.2,
        holdout: { error_improvement: 0, rmse: 0, baseline_rmse: 0, n: 0, start: "2025-01-01", end: "2025-02-01" },
      },
    ],
  });
  assert.match(html, /data-driver-holdout="measured"/);
  assert.match(html, /0\.00%/);
  assert.match(html, /0\.0000 pp/);
  assert.doesNotMatch(html, /\+0\.0000 pp/);
  assert.match(html, />0</);
  const missing = driverStudiesHtml({ exposures: [{ ticker: "AAA", coefficient: 0.2 }] });
  assert.doesNotMatch(missing, /Holdout diagnostics are unavailable/);
});

test("tabs hide the inactive panel and industry form uses native controls", () => {
  const sensitivity = driverStudiesHtml(MEASURED, { tab: "sensitivity" });
  assert.match(sensitivity, /id="driverStudiesPanelIndustry"[^>]*hidden/);
  const industry = driverStudiesHtml(MEASURED, { tab: "industry" });
  assert.match(industry, /id="driverStudiesPanelSensitivity"[^>]*hidden/);
  assert.match(industry, /Backtest workbench/);
  assert.match(industry, /aria-label="Backtest dataset"/);
  assert.match(industry, /name="lookback"/);
  assert.match(industry, /name="skip"/);
  assert.match(industry, /name="trading_bps"/);
  assert.match(industry, /name="borrow_bps"/);
  assert.match(industry, /name="from"/);
  assert.match(industry, /name="through"/);
  assert.match(industry, /Run test/);
  assert.doesNotMatch(industry, /No measured industry result is stored/);
  assert.match(industry, /data-industry-empty="result"/);
  assert.match(sensitivity, /data-driver-export="sensitivity"/);
  assert.match(industry, /data-driver-export="industry"/);
  assert.match(industry, /data-driver-export="industry"[^>]*disabled|disabled[^>]*data-driver-export="industry"/);
  assert.doesNotMatch(industry, /profit factor|guaranteed|alpha confirmed/i);
});

test("industry result visualization uses stored series only", () => {
  const html = driverStudiesHtml(
    {
      industry: {
        status: "ok",
        result: {
          n: 24,
          cumulative_return: 0,
          series: [
            { date: "2024-01", value: 0 },
            { date: "2024-02", value: 1.5 },
          ],
        },
      },
    },
    { tab: "industry" },
  );
  assert.match(html, /Stored industry result series/);
  assert.match(html, /0\.00%/);
  assert.doesNotMatch(html, /Not a profitability claim/);
  assert.match(html, /data-driver-export="industry"/);
  assert.doesNotMatch(html, /data-driver-export="industry"[^>]*disabled/);
});

test("weekly frequency without a weekly block stays unavailable", () => {
  const html = driverStudiesHtml(MEASURED, { frequency: "weekly" });
  assert.doesNotMatch(html, /weekly exposures are unavailable/);
  assert.doesNotMatch(html, /Alpha Co/);
});

test("binder calls host callbacks and does not invent results", () => {
  const root = fakeRoot();
  const calls = [];
  bindDriverStudies(root, {
    onTabChange: (tab) => calls.push(["tab", tab]),
    onFrequencyChange: (freq) => calls.push(["freq", freq]),
    onSelectTicker: (ticker) => calls.push(["ticker", ticker]),
    onExport: (kind) => calls.push(["export", kind]),
    onIndustryRun: (form) => calls.push(["run", form]),
  });
  root.dispatch("click", { target: fakeNode({ "data-driver-tab": "industry" }) });
  root.dispatch("click", { target: fakeNode({ "data-driver-frequency": "weekly" }) });
  root.dispatch("click", { target: fakeNode({ "data-driver-ticker": "BBB" }) });
  root.dispatch("click", { target: fakeNode({ "data-driver-export": "sensitivity" }) });
  const form = {
    getAttribute: (name) => (name === "data-driver-industry-form" ? "" : null),
    querySelector(selector) {
      const values = {
        '[name="dataset"]': { value: "local_industry" },
        '[name="signal"]': { value: "price_momentum" },
        '[name="lookback"]': { value: "12" },
        '[name="skip"]': { value: "0" },
        '[name="trading_bps"]': { value: "10" },
        '[name="borrow_bps"]': { value: "0" },
        '[name="from"]': { value: "2010-01" },
        '[name="through"]': { value: "2026-08" },
      };
      return values[selector] || { value: "" };
    },
  };
  let prevented = false;
  root.dispatch("submit", {
    target: form,
    preventDefault() {
      prevented = true;
    },
  });
  assert.equal(prevented, true);
  assert.deepEqual(calls[0], ["tab", "industry"]);
  assert.deepEqual(calls[1], ["freq", "weekly"]);
  assert.deepEqual(calls[2], ["ticker", "BBB"]);
  assert.deepEqual(calls[3], ["export", "sensitivity"]);
  assert.equal(calls[4][0], "run");
  assert.equal(calls[4][1].skip, 0);
  assert.equal(calls[4][1].borrow_bps, 0);
  assert.equal(calls[4][1].lookback, 12);
});

test("binder without handlers does not throw or fabricate", () => {
  const root = fakeRoot();
  bindDriverStudies(root, {});
  root.dispatch("click", { target: fakeNode({ "data-driver-export": "sensitivity" }) });
  root.dispatch("submit", {
    target: { getAttribute: () => "", querySelector: () => ({ value: "" }) },
    preventDefault() {},
  });
  assert.equal(typeof root._driverStudiesUnbind, "function");
});

test("keyboard arrows move tabs through the host callback", () => {
  const root = fakeRoot();
  const first = root.register(fakeNode({ "data-driver-tab": "sensitivity" }));
  const second = root.register(fakeNode({ "data-driver-tab": "industry" }));
  const calls = [];
  bindDriverStudies(root, { onTabChange: (tab) => calls.push(tab) });
  root.dispatch("keydown", {
    key: "ArrowRight",
    target: first,
    preventDefault() {},
  });
  assert.deepEqual(calls, ["industry"]);
  assert.equal(second.focused, true);
});

test("engine envelopes map exposure, holdout, rolling, and industry months", () => {
  const html = driverStudiesHtml({
    status: "ok",
    frequency: "daily",
    source: { stock: { id: "COP" }, market: { id: "SPY" } },
    period: { start: "2021-10-04", end: "2026-10-06", n_matched: 80, as_of: "2026-10-06" },
    exposures: [
      {
        driver_id: "XLE",
        driver_kind: "price_proxy",
        status: "ok",
        exposure_per_1pct: 0.44,
        ci95_low: 0.38,
        ci95_high: 0.51,
        partial_r2: 0.361,
        holdout: {
          status: "ok",
          error_reduction: -0.0309,
          rmse_lagged_driver: 2.11,
          rmse_baseline: 2.08,
          n_test: 24,
          test_start: "2025-04-04",
          test_end: "2026-10-08",
        },
        rolling: [
          { start: "2021-10-04", end: "2022-10-17", exposure_per_1pct: 0.5, ci95_low: 0.4, ci95_high: 0.6 },
          { start: "2022-04-11", end: "2023-04-27", exposure_per_1pct: 0.58, ci95_low: 0.47, ci95_high: 0.68 },
        ],
      },
    ],
    caveats: ["Same-period exposure is descriptive and uses the full matched sample."],
    industry: {
      ok: true,
      status: "complete",
      spec: {
        signal: "momentum",
        lookback: 12,
        skip: 1,
        trading_cost_bps: 10,
        annual_borrow_bps: 50,
        start: "2010-01",
        end: "2026-08",
      },
      months: [
        { holding_date: "2024-01-31", equity_net: 1.0 },
        { holding_date: "2024-02-29", equity_net: 1.02 },
      ],
      summary: { n_months: 2, cagr_net: 0.04, max_drawdown_net: 0.01, ending_equity_net: 1.02 },
      caveats: ["Research only. Results are not a promotion, not a profitability claim, and not an input to live orders or plugin LIVE."],
    },
  });
  assert.match(html, /XLE/);
  assert.match(html, /\+0\.44%/);
  assert.match(html, /36\.1%/);
  assert.match(html, /-3\.09%/);
  assert.match(html, /2\.1100 pp/);
  assert.doesNotMatch(html, /\+2\.1100 pp/);
  assert.match(html, /2025-04-04/);
  assert.match(html, /Rolling market-controlled sensitivity/);
  const industry = driverStudiesHtml(
    {
      industry: {
        ok: true,
        status: "complete",
        spec: { signal: "momentum", lookback: 12, skip: 0, trading_cost_bps: 10, annual_borrow_bps: 0, start: "2010-01", end: "2026-08" },
        months: [
          { holding_date: "2024-01-31", equity_net: 1 },
          { holding_date: "2024-02-29", equity_net: 1.02 },
        ],
        summary: { n_months: 2, ending_equity_net: 1.02, cagr_net: null, max_drawdown_net: 0 },
      },
    },
    { tab: "industry" },
  );
  assert.match(industry, /value="12"/);
  assert.match(industry, /value="0"/);
  assert.match(industry, /Stored industry result series/);
  assert.match(industry, /1\.0200/);
  assert.match(industry, /—/);
  assert.match(industry, /0\.0%/);
  assert.doesNotMatch(industry, /profitable|live-ready|promotion approved/i);
});

test("css covers both themes, focus, and 390px layout", () => {
  assert.match(CSS, /data-color-theme="dark"/);
  assert.match(CSS, /:focus-visible/);
  assert.match(CSS, /max-width: 390px/);
  assert.match(CSS, /max-width: 1024px/);
  assert.match(CSS, /max-width: 220px/);
  assert.match(CSS, /--ol-text/);
  assert.match(CSS, /driver-studies-dot\[data-sign="positive"\]/);
  assert.match(CSS, /driver-studies-dot\[data-sign="negative"\]/);
  assert.match(CSS, /--ol-ok/);
  assert.match(CSS, /--ol-warn/);
  assert.doesNotMatch(SRC, /fetch\(/);
  assert.doesNotMatch(SRC, /Schwab|placeOrder|approveTrade/);
});

test("equity and RMSE keep measured precision without a plus on error", () => {
  assert.equal(formatEquity(0.8834003081789282), "0.8834");
  assert.equal(formatEquity(0), "0.0000");
  assert.equal(formatEquity(null), "—");
  assert.equal(formatRmse(1.60495377), "1.6050 pp");
  assert.equal(formatRmse(0), "0.0000 pp");
  assert.equal(formatRmse(null), "—");
  assert.doesNotMatch(formatRmse(2.11), /^\+/);
});

test("per-name samples replace Period Unknown and keep selected dates", () => {
  const html = driverStudiesHtml({
    status: "ok",
    frequency: "daily",
    market_control: "SPY",
    period: {
      as_of: "2026-12-29",
      sample_scope: "per_stock",
      common_period_fabricated: false,
      note: "Each exposure carries its own sample_start, sample_end, and n.",
    },
    exposures: [
      {
        ticker: "CVX",
        coefficient: 0.87,
        n: 4018,
        sample_start: "2011-01-04",
        sample_end: "2026-12-29",
      },
    ],
  });
  assert.match(html, /Per-name samples below/);
  assert.match(html, /CVX 2011-01-04 — 2026-12-29/);
  assert.match(html, /4018 matched observations/);
  assert.doesNotMatch(html, /Period Unknown/);
});

test("industry tab uses industry source, ETF proxy scope, and four-decimal equity", () => {
  const html = driverStudiesHtml(
    {
      status: "ok",
      source: { name: "eodhd_compact", label: "XLE energy-equity proxy, not WTI spot" },
      as_of: "2026-12-29",
      scope: "fixed selected tickers, not PIT",
      exposures: [{ ticker: "CVX", coefficient: 0.87 }],
      industry: {
        status: "ok",
        as_of: "2026-12-29",
        dataset: "local_sector_etf_proxy",
        source: { kind: "local_sector_etf_proxy", label: "ETF proxy", etf_proxy: true },
        summary: {
          n_months: 178,
          first_holding_date: "2012-02-29",
          last_holding_date: "2026-11-30",
          ending_equity_net: 0.8834003081789282,
          cagr_net: -0.008323157723829855,
          max_drawdown_net: 0.2071862406766294,
        },
        months: [
          { holding_date: "2012-02-29", equity_net: 0.9767 },
          { holding_date: "2026-11-30", equity_net: 0.8834003081789282 },
        ],
        caveats: [
          "ETF proxy, not a Fama-French industry dataset.",
          "Research only. Stored net equity is a historical measurement, not a profitability claim.",
          "Terminal positions remain open at the end of the study window.",
        ],
      },
    },
    { tab: "industry" },
  );
  const header = html.match(/<header[\s\S]*?<\/header>/)?.[0] || "";
  assert.match(header, /Source: ETF proxy/);
  assert.doesNotMatch(header, /As of:/);
  assert.match(header, /ETF proxy · 2012-02-29 — 2026-11-30/);
  assert.doesNotMatch(header, /WTI|XLE energy-equity|eodhd_compact|fixed selected tickers/);
  assert.match(html, /0\.8834/);
  assert.doesNotMatch(html, />0\.883</);
  assert.doesNotMatch(html, /Terminal positions remain open/);
  assert.doesNotMatch(html, /not a profitability claim/);
});

test("missing source stays blank and price-only caveats stay hidden", () => {
  const missing = driverStudiesHtml({ status: "ok", exposures: [{ ticker: "AAA", coefficient: 0.2 }] });
  assert.match(missing, /Source:/);
  assert.doesNotMatch(missing, /eodhd_compact|XLE energy-equity|WTI spot/);
  const priced = driverStudiesHtml({
    status: "ok",
    caveats: [
      "Compact close is split-adjusted price, not dividend total return.",
      "Associations are descriptive, not causal, and not tradable alpha.",
    ],
    exposures: [{ ticker: "AAA", coefficient: 0.2 }],
  });
  assert.doesNotMatch(priced, /data-driver-limits="sensitivity"/);
  assert.doesNotMatch(priced, /split-adjusted price, not dividend total return/);
  assert.doesNotMatch(priced, /not tradable alpha/);
});

test("dense rolling series uses an envelope and discloses display versus full counts", () => {
  const rolling = Array.from({ length: 240 }, (_, i) => ({
    start: "2011-01-04",
    end: `2020-01-${String((i % 28) + 1).padStart(2, "0")}`,
    coefficient: 0.5 + (i % 7) * 0.01,
    ci_low: 0.3,
    ci_high: 0.8,
  }));
  const html = driverStudiesHtml({
    exposures: [{ ticker: "AAA", coefficient: 0.5, rolling }],
  });
  assert.match(html, /data-rolling-display="envelope"/);
  assert.match(html, /data-rolling-windows="240"/);
  assert.match(html, /data-rolling-display-count="240"/);
  assert.match(html, /data-rolling-full-count="240"/);
  assert.match(html, /driver-studies-roll-band/);
  assert.match(html, /Rolling sensitivity/);
  assert.match(html, /240 \/ 240/);
  assert.doesNotMatch(html, /Raw full export is available/);
  assert.doesNotMatch(html, /All 240 stored windows are drawn/);
  assert.doesNotMatch(html, /driver-studies-roll-ci/);
  const geom = rollingChartGeometry(
    rolling.map((row) => ({
      end: row.end,
      coefficient: row.coefficient,
      ciLow: row.ci_low,
      ciHigh: row.ci_high,
      unit: "pct",
    })),
  );
  assert.equal(geom.points.length, 240);
});

test("sampled rolling caption uses display_count and full_count without claiming every window", () => {
  const rolling = Array.from({ length: 12 }, (_, i) => ({
    start: "2011-01-04",
    end: `2020-02-${String((i % 28) + 1).padStart(2, "0")}`,
    coefficient: 0.4,
    ci_low: 0.2,
    ci_high: 0.6,
  }));
  const html = driverStudiesHtml({
    exposures: [
      {
        ticker: "AAA",
        coefficient: 0.4,
        rolling,
        rolling_display_count: 12,
        rolling_full_count: 3957,
        chart_label:
          "Interactive chart shows 12 of 3957 rolling windows using endpoint_bucket_minmax_coefficient_and_interval_extremes. Raw full export is available. Not all points are shown.",
      },
    ],
  });
  assert.match(html, /12 \/ 3957/);
  assert.doesNotMatch(html, /Raw full export is available/);
  assert.doesNotMatch(html, /Not all points are shown/);
  assert.match(html, /data-rolling-display-count="12"/);
  assert.match(html, /data-rolling-full-count="3957"/);
  assert.doesNotMatch(html, /All .* stored windows are drawn/);
});

test("compact industry summary charts the canonical equity series without monthly books", () => {
  const html = driverStudiesHtml(
    {
      industry: {
        status: "ok",
        summary: {
          n_months: 2,
          ending_equity_net: 0.8834003081789282,
          cagr_net: -0.008323157723829855,
          max_drawdown_net: 0.2071862406766294,
          terminal_positions_open: true,
          terminal_estimated_liquidation_cost: 0.001024326995656837,
        },
        months: [],
        result: {
          months: [],
          metrics: {
            n: 2,
            n_months: 2,
            ending_equity_net: 0.8834003081789282,
            cagr_net: -0.008323157723829855,
            max_drawdown_net: 0.2071862406766294,
            unit: "equity",
          },
          series: [
            { date: "2012-02-29", value: 0.9767, equity_net: 0.9767, net_return: -0.0233 },
            { date: "2026-11-30", value: 0.8834003081789282, equity_net: 0.8834003081789282, net_return: 0.01 },
          ],
        },
        caveats: ["Terminal positions remain open at the end of the study window."],
      },
    },
    { tab: "industry" },
  );
  assert.match(html, /Stored industry result series/);
  assert.match(html, /0\.8834/);
  assert.doesNotMatch(html, /Terminal positions remain open/);
  assert.match(html, /data-driver-export="industry"/);
  assert.doesNotMatch(html, /data-driver-export="industry"[^>]*disabled/);
});

const ACTUAL_DIR =
  process.env.CIO_DRIVER_ACTUAL_DIR || "D:/TradingBot_alpha_evidence_20261229/driver_studies_actual_smoke";

function readActual(name) {
  const path = `${ACTUAL_DIR.replace(/\\/g, "/")}/${name}`;
  try {
    return JSON.parse(readFileSync(path, "utf8").replace(/^\uFEFF/, ""));
  } catch {
    return null;
  }
}

test("actual daily/weekly/industry artifacts keep measured precision and provenance", (t) => {
  const daily = readActual("daily.json");
  const weekly = readActual("weekly.json");
  const industry = readActual("industry.json");
  if (!daily || !weekly || !industry) {
    t.skip("Actual driver-study artifacts are not available");
    return;
  }
  const dailyHtml = driverStudiesHtml(daily, { tab: "sensitivity", frequency: "daily", selectedTicker: "CVX" });
  assert.match(dailyHtml, /Per-name samples below/);
  assert.match(dailyHtml, /CVX 2011-01-04 — 2026-12-29/);
  assert.match(dailyHtml, /4018 matched observations/);
  assert.doesNotMatch(dailyHtml, /Period Unknown/);
  assert.match(dailyHtml, /not WTI spot/);
  assert.doesNotMatch(dailyHtml, /split-adjusted price, not dividend total return/);
  assert.doesNotMatch(dailyHtml, /not tradable alpha/);
  assert.match(dailyHtml, /1\.6050 pp/);
  assert.match(dailyHtml, /1\.6040 pp/);
  assert.doesNotMatch(dailyHtml, /\+1\.6050 pp|\+1\.6040 pp/);
  assert.match(dailyHtml, /data-rolling-display="envelope"/);
  assert.doesNotMatch(dailyHtml, /driver-studies-roll-ci/);
  assert.equal(daily.exposures[0].rolling.length > 80, true);

  const weeklyHtml = driverStudiesHtml(weekly, { tab: "sensitivity", frequency: "weekly", selectedTicker: "XOM" });
  assert.match(weeklyHtml, /Per-name samples below/);
  assert.match(weeklyHtml, /XOM 2011-01-14 — 2026-12-29/);
  assert.match(weeklyHtml, /834 matched observations/);
  assert.match(weeklyHtml, /3\.8660 pp/);
  assert.doesNotMatch(weeklyHtml, /\+3\.8660 pp/);

  const industryPayload = { ...daily, industry: industry.industry || industry };
  const industryHtml = driverStudiesHtml(industryPayload, { tab: "industry" });
  const header = industryHtml.match(/<header[\s\S]*?<\/header>/)?.[0] || "";
  assert.match(header, /Source: ETF proxy/);
  assert.match(header, /ETF proxy/);
  assert.match(header, /2012-02-29 — 2026-11-30/);
  assert.doesNotMatch(header, /WTI|XLE energy-equity|eodhd_compact/);
  assert.match(industryHtml, /0\.8834/);
  assert.match(industryHtml, /-0\.83%/);
  assert.doesNotMatch(industryHtml, />0\.883</);
  assert.equal(industry.summary.ending_equity_net, 0.8834003081789282);
});
