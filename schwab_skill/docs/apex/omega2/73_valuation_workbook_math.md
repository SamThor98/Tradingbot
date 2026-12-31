# 73 — Valuation workbook math (pure FCFF underwriting)

Date: 2026-12-29. Status: **IMPLEMENTED LOCALLY / NOT WIRED BY THIS PASS / NO PROMOTION**.

Branch: `dot/cio-evidence-readiness-20261229`. Uncommitted. Existing dirty work was preserved. Dashboard `https://127.0.0.1:8182/` was not restarted. Quick Check `webapp/static/panels/pricingModel.js` was not edited. UI files owned by the workbook UI agent were not edited.

Ledger quote, unchanged from disk: `signal_edge_ledger.json` reports `plugin_live: regime_v2_only`. `phase1_progress_signal_gate.json` still ranks measured `control_legacy` at PF mean **1.089** / worst era **0.903**. Empty books are not a profit factor. This pass does not score a trading book.

## Owned files

- `webapp/static/modules/valuationWorkbookMath.js`
- `tests/js/valuationWorkbookMath.test.mjs`
- this report

Backup before the end-margin overwrite:

`%TEMP%\omega2_valuation_workbook_math_endmargin_20261230T025038Z`

| File | Pre-edit SHA-256 | Bytes |
|---|---|---|
| `valuationWorkbookMath.js` | `6d3e3b80113df16c8365fb45dee88d503d946d5fa85de1f112acbc9d7d6a746e` | 34493 |
| `valuationWorkbookMath.test.mjs` | `417134436afef6e3a8a5c47f288228ec7a523fd776789461fe6c49da6ad3f4e1` | 14953 |
| `73_valuation_workbook_math.md` | `63f14fa2ba8e28fa32e6f39a504d04c8caf0008cca301352967a22521c76f662` | 5935 |

No shared router, panel, CSS, API, config, scanner, backtest, ledger, `.env`, or order path was edited.

## UI coordination exports

Use these exact names from `webapp/static/modules/valuationWorkbookMath.js`:

| Export | Role |
|---|---|
| `WORKBOOK_SCHEMA_VERSION` | Currently `1` |
| `validateWorkbook(input)` | Strict schema + numeric validation; returns `{ ok, errors, workbook }` |
| `computeValuation(input)` | Both cases, year schedule, equity bridge, multiples, terminal dependence, caveats |
| `solveImpliedRevenueGrowth(input, options)` | Bounded bisection reverse solve; `options.growthMin` and `options.growthMax` are required |
| `sensitivityMatrix(input, options)` | Implied revenue growth vs WACC and one declared margin axis |
| `endMarginSensitivityMatrix(input, options)` | Reference grid: vary `endMargin` and WACC while mature `terminalMargin` stays fixed |
| `createIllustrativeWorkbook()` | Optional fictional labeled example; not fetched data |
| `importWorkbook(raw)` | JSON text or object; rejects unexpected fields, URLs, malformed payloads |
| `exportWorkbook(input)` | Canonical validated JSON text |

`computeValuation` always sets `recommendation: null`. There is no buy/sell/order helper.

### Margin contract for UI

Each case still requires mature `terminalMargin`. Optional `endMargin` is the explicit-horizon end-period operating margin.

- If `endMargin` is present, it must be a finite decimal; `null`, strings, `NaN`, and magnitude `> 2` fail.
- Horizon operating margin converges linearly from `actuals.operatingMargin` to `endMargin`.
- Terminal-year NOPAT uses mature `terminalMargin`.
- If `endMargin` is absent, the disclosed same-margin convention sets the resolved end margin equal to `terminalMargin`. Canonical export does **not** write `endMargin` unless the caller entered it. `computeValuation(...).result.cases.<case>.assumptions.endMarginConvention` is `"explicit"` or `"same_as_terminal_margin"`.

Sensitivity:

- Legacy UI call with only `terminalMarginValues` still varies mature `terminalMargin`. Matrix field `variedMargin` is `"terminalMargin"`. `terminalMarginValues` remains on the matrix.
- Reference grid: `endMarginSensitivityMatrix(workbook, { caseKey, growthMin, growthMax, waccValues, endMarginValues })`, or `sensitivityMatrix(..., { marginAxis: "endMargin", endMarginValues, ... })`. Matrix fields: `variedMargin: "endMargin"`, `endMarginValues`, `terminalMarginHeldFixed`, `matureTerminalMarginHeldFixed: true`.
- Passing both grids without `marginAxis` is rejected.

## Model

This is an original revenue-driven FCFF workbook. It is not the Quick Check FCF-growth DCF (`last_fcf`, growth, WACC, terminal growth).

Required manual actuals: base revenue, operating margin, price per share, diluted shares, debt, cash, other claims, explicit `asOf`, and source metadata. Units must be declared: `moneyScale`, `shareScale`, `rateUnit: "decimal"`, `priceUnit: "currency_per_share"`.

Two assumption cases are stored separately:

- `marketCase` — user-entered analyst/market-case assumptions
- `insideView` — investor inside view

Neither case is labeled consensus unless `source.labeledAsConsensus === true`, `assumptionOrigin === "user_provided_verified_source"`, and a non-empty source label is present.

Each case requires: revenue CAGR, horizon years, mature terminal operating margin, WACC, terminal growth, tax rate, incremental sales/capital, terminal ROIC. Optional `endMargin` is the horizon-end operating margin.

Year-by-year: revenue, EBIT, NOPAT, reinvestment, FCFF, present value. Loss-making EBIT is not given an automatic tax benefit. Revenue contraction sets reinvestment to 0; capital is not released. Terminal FCFF is next-year after-tax EBIT times `(1 - g/ROIC)` when `g > 0`. Non-positive terminal growth does not release capital. WACC must be strictly greater than terminal growth. Diluted shares must be `> 0`. A negative implied price is reported as computed and is not floored at zero.

Equity bridge: enterprise value − debt + cash − other claims. Multiples: EV/revenue and EV/EBIT. A zero or negative denominator returns `{ available: false, value: null, reason }`.

Reverse DCF solves implied revenue CAGR to the entered share price by bounded bisection. The solver checks a sign bracket and sampled monotonicity. Failure reasons include `no_sign_bracket`, `not_monotonic`, `non_finite_price`, and `invalid_input`. Search bounds are never defaulted.

`0` is a valid entered value. `null` is missing and is not treated as zero. Numeric strings, `NaN`, and infinities fail. Missing required fields are not filled with hidden company defaults.

## Illustrative example

`createIllustrativeWorkbook()` returns fictional Northline Kilnworks figures, labeled `illustrative` and `fictional`, with `entryMode: "manual"`. Market-case `endMargin` is `0.132` and mature `terminalMargin` is `0.125`. Inside-view `endMargin` is `0.148` and mature `terminalMargin` is `0.138`. The UI may offer it as a typed example. It is not market data and must not be presented as an observed filing or quote.

## Validation

```text
node --test tests/js/valuationWorkbookMath.test.mjs
```

Result: **26 passed, 0 failed**.

Legacy hand-computed fixture remains valid under the same-margin convention: base revenue 100, current margin 10%, CAGR 10%, horizon 2, terminal margin 12%, tax 25%, sales/capital 2, WACC 10%, terminal growth 2%, terminal ROIC 10%, debt 20, cash 5, shares 10.

- Year 1 FCFF 4.075, PV 4.075/1.1
- Year 2 FCFF 5.39, PV 5.39/1.21
- Terminal FCFF 8.88624, TV 111.078, PV 91.8

Distinct-margin fixture on the same horizon: `endMargin` 0.14, mature `terminalMargin` 0.12.

- Year 1 margin 0.12, FCFF 4.9
- Year 2 margin 0.14, FCFF 7.205
- Terminal FCFF unchanged at 8.88624 because mature margin is still 0.12

Also covered: reverse recovery of 10% CAGR, missing sign bracket, required bounds, non-monotone capital-heavy path, invalid WACC, 0 vs null cash, unavailable EV/EBIT, import/export rejection of extra fields and URLs, invalid `endMargin`, and the end-margin sensitivity helper.

## Limitations

- This pass did not edit the active UI module. Existing UI still labels `terminalMargin` as “End / mature operating margin” and still calls `sensitivityMatrix` with `terminalMarginValues`.
- No live prices, filings, consensus feeds, or paid APIs.
- End-of-year discounting only; no mid-year convention.
- Reverse solve is one-dimensional in revenue CAGR; other assumptions stay at the selected case.
- Sensitivity cells inherit the same bracket/monotonicity limits as the reverse solver.
- Numerical solver uses price tolerance `1e-8` and 80 bisection iterations; those are solver controls, not company actuals.

## Required next action

The UI agent may adopt optional `endMargin`, disclose the same-margin convention when it is absent, and switch the reference sensitivity grid to `endMarginSensitivityMatrix`. Do not change `pricingModel.js`. Do not promote plugins or restart 8182 for this math-only delivery. After wiring, verify on `https://127.0.0.1:8182/` only.
