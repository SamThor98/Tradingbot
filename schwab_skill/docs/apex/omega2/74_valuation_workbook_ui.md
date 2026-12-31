# 74 — Valuation workbook UI

Date: 2026-12-29. Status: **IMPLEMENTED LOCALLY / NOT WIRED / NO PROMOTION**.

Branch: `dot/cio-evidence-readiness-20261229`. Uncommitted.

This pass owns only:

- `webapp/static/modules/valuationWorkbook.js`
- `webapp/static/valuationWorkbook.css`
- `tests/js/valuationWorkbook.test.mjs`
- `docs/apex/omega2/74_valuation_workbook_ui.md`

Backup before the end-margin / prefill overwrite:

`%TEMP%\omega2_valuation_workbook_ui_endmargin_20261230T025255Z`

| File | Pre-edit SHA-256 | Bytes |
|---|---|---|
| `valuationWorkbook.js` | `ab845803ac9a5fdf4d7b2bd254d60b540974ae4d94d3e2339aaeb3100718c4a7` | 48380 |
| `valuationWorkbook.css` | `c1f89505f4ae4f5fba0f5c1b8c2155e0724a671661bccceb0a34305da288225e` | 6668 |
| `valuationWorkbook.test.mjs` | `61ef3fa03bdaa118f09e6e06b61356ed2047bb27239deeff8dbdeda3ecb2fdc5` | 9783 |
| `74_valuation_workbook_ui.md` | `cd46a58b68a2541ff2cd4b2dd630bc4d44e140817f72a2d8f080e7ad069c221a` | 5772 |

Backup before the hurdle-chart overwrite:

`%TEMP%\omega2_valuation_workbook_ui_chart_20261230T025618Z`

| File | Pre-edit SHA-256 | Bytes |
|---|---|---|
| `valuationWorkbook.js` | `5d05d092a67125bc2ef2f60659d01e2fe2713cf97f91e2d7047c66331c022700` | 65748 |
| `valuationWorkbook.css` | `5ea4b17af72806c617d190923d94afec7319cdc796238480e38ea9b24d41085c` | 7168 |
| `valuationWorkbook.test.mjs` | `ff6b13bd5ba8ccc5ff58e3de951683421aa2c2c879f145d3870ae3fca1d3e25f` | 18817 |
| `74_valuation_workbook_ui.md` | `182e010106af45bde04652f67e97f7faac7a5db28d4cc074cc5b1649c059d336` | 9808 |

Backup before the field-receipt overwrite:

`%TEMP%\omega2_valuation_workbook_ui_receipts_20261230T025929Z`

| File | Pre-edit SHA-256 | Bytes |
|---|---|---|
| `valuationWorkbook.js` | `f53bf02c7193c66d5a92662ead6613c374605bf8d300f70538e97951aae620d8` | 66484 |
| `valuationWorkbook.css` | `6baea10f9949ec47855c1144408321bf83304c7bbe828f2c6fdb34bb581bdd4a` | 8536 |
| `valuationWorkbook.test.mjs` | `3d85ee609cf6a86eaef6c4d2c0fdeeed1a912dd358d26e03f8a25abd0f6ebc6e` | 19851 |
| `74_valuation_workbook_ui.md` | `7c9fd2f17e4f70b8d37b6e29ba991ff638381d51b988003ed2a2998180ef9ae6` | 10846 |

`webapp/static/modules/valuationWorkbookMath.js` remains owned by the math pass. `core/valuation_workbook_sources.py` remains owned by the sources pass. Shared nav, router, `index.html`, `app.js`, `readability.css`, routes, panels, scanner, scoring, backtest, exits, quality gates, config, modes, ledgers, `.env`, and Schwab/order paths were not edited. The dashboard at `https://127.0.0.1:8182/` was not restarted.

Ledger quotes, unchanged from disk:

- `signal_edge_ledger.json` `plugin_live: regime_v2_only`
- `phase1_progress_signal_gate.json` ranks measured `control_legacy` at PF mean **1.089** / worst era **0.903**. Empty books are not a profit factor. Promotion floors remain PF mean ≥ 1.20 and worst-era PF ≥ 1.00.

This UI pass does not score a new return.

## Reference observed

Inspected the authorized CIO Brain valuation workbook at `https://ciobrain.ai/#valuation` on 2026-12-29. Used the rendered information architecture only: growth-hurdle comparison, comparative multiples, selected-company underwriting, two assumption columns, sensitivity grid, terminal-value dependence, equity bridge, cash-flow rows, and a labeled fictional example. Did not copy branding, proprietary text, datasets, or the reference semiconductor fixture.

Local original equivalent:

- Heading: “What growth does the entered price require?”
- Chart series: price-implied revenue CAGR, market input, inside view
- Hurdle chart: full-width CSS track with constant-diameter colored dots. Price-implied uses `--ol-accent`, market input uses `--ol-gold`, inside view uses `--ol-bad`. Each row has an accessible name, series captions, and scale ends.
- Two editable columns: Market input and Inside view
- Source labels: Unknown, Manual, Illustrative, Local measured
- No live quotes or consensus download

## Math alignment

Read `valuationWorkbookMath.js` after the report 73 end-margin update. UI calls:

- `validateWorkbook`
- `computeValuation`
- `solveImpliedRevenueGrowth`
- `endMarginSensitivityMatrix`
- `createIllustrativeWorkbook`
- `importWorkbook`
- `exportWorkbook`

Math schema is one company, decimal rates, `marketCase` / `insideView`, and actuals `baseRevenue`, `operatingMargin`, `pricePerShare`, `dilutedShares`, `debt`, `cash`, `otherClaims`. Each case now exposes two margin inputs:

- optional `endMargin` — explicit-horizon end-period operating margin
- required `terminalMargin` — mature operating margin

If `endMargin` is left blank, the UI deletes the key so the schema stays valid. Math then uses the disclosed same-margin convention and sets the resolved end margin equal to mature `terminalMargin`. Captions on the assumption columns and selected-company outputs state either the explicit pair or that same-margin convention. `null` is never written for `endMargin`.

Incomplete drafts stay in the UI; math is called only after `validateWorkbook` succeeds. Missing values stay Unknown. Stored `0` stays `0`.

The math module has no P/E or gross-margin fields. Those remain optional UI display inputs. P/E and gross margin print Unknown unless supplied.

Solver bounds are passed explicitly: `growthMin = -0.2`, `growthMax = 0.8`. The reference sensitivity grid calls `endMarginSensitivityMatrix` and varies WACC by ±2 percentage points and end-period margin by ±4 percentage points. Mature `terminalMargin` stays fixed. Unsolved cells stay Unknown.

The fictional Northline example uses distinct market-case margins `endMargin` 0.132 / `terminalMargin` 0.125. Harbor Packworks leaves `endMargin` absent so the same-margin convention is visible.

## Optional local measured prefill

The sources module is present. This UI never fetches it. The host supplies a payload after `onPrefillRequest({ ticker, asOf })`. Request requires an explicit ticker matching `^[A-Z][A-Z0-9.-]{0,9}$` and an exact `YYYY-MM-DD` as-of date.

Stable UI payload contract, aligned to `valuation_workbook_sources_v1`:

- `schema_id`, `ticker`, `as_of`, `status`, `candidates`, `warnings`, `caveats`, `share_price_basis`, `unmeasured`
- Candidate fields may include `status`, `value`, `raw`, `usd_millions`, `share_millions`, `raw_unit`, `share_basis`, `price_basis`, `price_date`, `reason`, `warnings`, and provenance `tag` / `formula` / `field` / `start` / `end` / `filed` / `accn` / `form`
- Money candidates prefer `usd_millions`; share candidates prefer `share_millions`; margins stay decimal ratios

Preview shows measured candidates with source tag, filing period/date/accession, basis, and missing/partial flags. Share/price basis mismatch stays visible. Candidates never auto-replace assumptions or existing actuals. Apply writes only individually selected empty safe fields after review and labels those fields **Local measured**. User-entered source labels stay as typed. `source.labeledAsConsensus` stays false. Prefill does not claim consensus.

Unsafe candidates require manual input and cannot be applied:

- cover-page shares are not the workbook diluted-share field
- historical diluted weighted-average shares are not a current share count
- other claims stay unmeasured; missing claims are not assumed to be zero
- conflict / invalid-unit / unmeasured rows stay disabled

Host integration events, without editing shared panel/routes:

- callback `onPrefillRequest({ ticker, asOf })`
- callback `onPrefillSelect({ fieldId, checked })`
- callback `onPrefillApply({ companyId, fieldIds })`
- callback `onPrefillCancel()`
- reducer `prefillApply` with `{ payload, fieldIds }`
- reducer `prefillCancel` (state unchanged; host clears preview uiState)

Exported helpers: `PREFILL_SCHEMA_ID`, `PREFILL_PAYLOAD_CONTRACT`, `normalizePrefillPayload`, `applyPrefillSelection`, `validateFieldReceipts`, `defaultUiState`.

Applied measured fields keep a bounded optional `fieldReceipts` object on each company. Allowlisted paths are `actuals.baseRevenue`, `actuals.operatingMargin`, `actuals.cash`, `actuals.debt`, `actuals.pricePerShare`, and `display.grossMargin`. Each receipt stores only ticker, CIK if present, cutoff, period dates, filed date, accession, tag, unit, source label, basis, warnings, and the applied value. Absolute paths, URLs, and extra keys are rejected on import. Receipts serialize with the workbook set and restore on import. Old sets without `fieldReceipts` remain valid. A manual edit clears that field’s receipt and relabels the field Manual. Measured facts cannot be applied to fictional demo companies; start a blank workbook first. Host binds source identity. Existing nonempty actuals are not overwritten, share counts are not auto-filled, and other claims stay Unknown.

## Renderer contract

`valuationWorkbookHtml(state, uiState)` is pure. `bindValuationWorkbook(root, handlers)` attaches native click/input/change/submit/keydown listeners and calls host handlers only.

Host integration:

```js
import {
  valuationWorkbookHtml,
  bindValuationWorkbook,
  createBlankWorkbookSet,
  createDemoWorkbookSet,
  reduceValuationWorkbook,
  defaultUiState,
} from "./modules/valuationWorkbook.js";
host.innerHTML = valuationWorkbookHtml(state, uiState);
bindValuationWorkbook(host, handlers);
```

Load `/static/valuationWorkbook.css` after `readability.css`.

Callbacks: `onSelectCompany`, `onAddCompany`, `onRemoveCompany`, `onFieldChange`, `onLoadDemo`, `onLoadBlank`, `onExport`, `onImportText`, `onImportConfirm`, `onImportCancel`, `onProjectionCase`, `onPrefillRequest`, `onPrefillSelect`, `onPrefillApply`, `onPrefillCancel`.

Workbook-set state:

- `kind: "valuation_workbook_set"`
- up to 8 companies
- each company: math draft + optional `display.grossMargin` / `display.netIncome` + field source labels + optional `fieldReceipts`

Import is client-side `FileReader` only. Malformed JSON shows an error. A valid file opens a preview; replace requires an explicit confirm. Export uses a local Blob. Nothing is uploaded or persisted on a server.

Demo companies are fictional (`Northline Kilnworks`, `Harbor Packworks`) and labeled as not the user portfolio. `Start blank workbook` opens one untitled company with Unknown inputs and no automatic assumptions.

## Verification

From `schwab_skill/`:

```powershell
node --test tests/js/valuationWorkbook.test.mjs
node --test tests/js/valuationWorkbookMath.test.mjs
```

UI result: **19 passed, 0 failed, 0 skipped**. Covered Unknown blanks, invalid input, stored zero, blank vs illustrative templates, binder input events, reverse-DCF / end-margin sensitivity / projection rows, separate end-period and mature margins, blank `endMargin` schema preservation, same-margin caption, full-width colored hurdle marks, malformed import plus replace preview, HTML escaping, company cap, source labels, local measured prefill preview/apply/cancel, unsafe share candidates, no overwrite of existing actuals, field-receipt export/import round trip, unsafe receipt rejection, manual-edit receipt clearing, fictional-demo apply block, and the CSS `@media (max-width: 390px)` contract.

Math result, read-only confirmation of the report 73 contract: **26 passed, 0 failed**.

A standalone demo fixture was rendered for chart QA. At 390 px the hurdle tracks spanned the available row width, marks stayed circular, and the three series used distinct theme colors. The module is still not wired into the dashboard shell at `https://127.0.0.1:8182/`.

## Limitations

- Offline Node tests do not prove 390–1920 pixel layout on the live dashboard.
- Host wiring into Research, including the local prefill route, is a later integration pass.
- Reverse DCF, FCFF, and sensitivity figures come from `valuationWorkbookMath.js`; this UI does not reimplement that math.
- Prefill candidates come only from a host-supplied payload. This module does not read SEC caches or prices.
- No claim of valuation accuracy, consensus coverage, or trading edge.

## Required next action

Keep the files uncommitted. After an authorized host integration, load the CSS/JS on `https://127.0.0.1:8182/` and visually check the blank workbook, fictional demo hurdle chart, end/mature margin fields, sensitivity grid, prefill preview, import preview, and 390 px layout. Do not restart the current dashboard from this pass.
