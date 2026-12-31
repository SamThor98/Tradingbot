# 61 — Driver studies UI

Date: 2026-12-29. Status: **ACTUAL-DATA VISUAL DEFECTS PATCHED LOCALLY / NOT PROMOTED / LIVE 8182 UNVERIFIED**.

Branch: `dot/cio-evidence-readiness-20261229`. Uncommitted. Existing dirty files were preserved. Dashboard `https://127.0.0.1:8182/` was not restarted. No live network, Schwab, orders, `.env`, ledgers, scanner, scoring, backtest, exits, or quality-gate edits.

This pass owned only:

- `webapp/static/modules/driverStudies.js`
- `webapp/static/driverStudies.css`
- `tests/js/driverStudies.test.mjs`
- `docs/apex/omega2/61_driver_studies_ui.md`

Before overwrite, those files were copied to `%TEMP%\driver_studies_ui_precision_backup_20261230T022513Z`:

| File | Pre-edit SHA-256 | Bytes |
|---|---|---|
| `webapp/static/modules/driverStudies.js` | `29F646EFD545A0EF5CA12DB0C1C44335EDBB89128186D223B8FF96A0F01FC2FA` | 47309 |
| `webapp/static/driverStudies.css` | `7E77B10DED078C980B457EF03E295501530FE06B650B5F4E73830DB0F56BEC9A` | 9048 |
| `tests/js/driverStudies.test.mjs` | `63409E26393F922C4F4DE03B4631618D852E8B6DB58B57900072CEF120C2F06F` | 17253 |
| `docs/apex/omega2/61_driver_studies_ui.md` | `C7EF52B15E41EA0B82C9FD01977FCF23BFA0B4BA75C5BB787F9880C32530933E` | 5329 |

Shared JS, router, `index.html`, `readability.css`, backend routes, and engine files were not edited. Actual fixtures were read only from `D:/TradingBot_alpha_evidence_20261229/driver_studies_actual_smoke/{daily,weekly,industry}.json`.

## Root QA defects addressed

Root visual QA after the tablet fix: 40 synthetic scenarios passed. The saved actual payload 24-scenario pass failed six industry precision assertions because ending equity `0.8834003081789282` rendered as `0.883`. The same actual review also found header, provenance, rolling-chart, color, and RMSE display defects.

| Defect | Local fix |
|---|---|
| Ending equity rounded to 3 decimals | Equity now prints 4 decimals: `0.8834`. Stored `0` stays `0.0000`. Missing stays Unknown. |
| Header `Period Unknown` despite per-name dates/counts | Per-stock payloads print `Per-name samples below` plus the selected name’s measured start, end, and `n`. No common period is fabricated. |
| Industry tab inherited daily XLE / WTI source header | Industry header uses the industry source label, as-of, ETF-proxy scope, and holding-date span. Missing industry source stays Unknown. |
| Thousands of daily rolling CI markers formed a solid band | Series longer than 80 windows draw every stored point as a thin line plus a 95% envelope. Marker omission is disclosed. Export still keeps the raw series. |
| Positive/negative chart colors disagreed with the legend | Positive dots/intervals use `--ol-ok`; negative use `--ol-warn`. |
| RMSE showed a plus and two decimals | RMSE prints 4 decimals with no plus on nonnegative error. |

The renderer still labels associations as historical measurements. Price-only / split-adjusted caveats and “not tradable alpha” / “not a profitability claim” notes are shown when the payload supplies them. A terminal-open caveat or `terminal_positions_open: true` is shown on the industry tab when provided. The saved actual industry fixture does not include that caveat; this pass does not invent it. The tablet stack at `max-width: 1024px` and coefficient `max-width: 220px` are unchanged.

## Renderer contract

`driverStudiesHtml(payload, uiState)` is pure. `bindDriverStudies(root, handlers)` attaches click/submit/keyboard listeners and calls host handlers only.

`uiState`:

| Field | Values |
|---|---|
| `tab` | `sensitivity` (default) or `industry` |
| `frequency` | `daily` (default) or `weekly` |
| `selectedTicker` | measured ticker |
| `methodsOpen` / `industryMethodsOpen` | boolean |
| `industryForm` | optional form overrides |

Handlers (all optional; missing handlers are ignored, never faked):

- `onTabChange(tab)`
- `onFrequencyChange(frequency)`
- `onSelectTicker(ticker)`
- `onExport(kind)`
- `onIndustryRun(form)`

Status labels stay distinct: `error`, `loading`, `stale`, `empty`, `unknown`. Stored `0` prints as zero. Missing numbers print `Unknown`.

## Verification

From `schwab_skill/`:

```powershell
node --test tests/js/driverStudies.test.mjs
```

Result: **21 passed, 0 failed, 0 skipped**. Covered: previous renderer contracts plus equity/RMSE precision, per-name sample headers, industry source isolation, visible price-only / no-alpha notes, dense rolling envelope, CSS 1024/220/sign colors, and the saved actual daily/weekly/industry artifacts.

Ledger quote, unchanged: `signal_edge_ledger.json` reports `plugin_live: regime_v2_only`. `phase1_progress_signal_gate.json` still ranks measured `control_legacy` at PF mean **1.089** / worst era **0.903**. Empty books are not a profit factor. This UI pass does not score a new return.

Live `https://127.0.0.1:8182/` visual check was not taken. Root independent QA is the remaining visual gate.

## Limitations

- Offline Node tests do not prove 390–1920 pixel layout on the live dashboard.
- Dense rolling display omits markers only; it does not drop raw windows from geometry or from host export.
- Industry run only emits the form to the host. It does not compute a backtest.
- Associations and stored industry returns are labeled as historical measurements, not causal effects, alpha, or profitability.
- The saved actual industry artifact omits the engine terminal-open caveat; the UI shows that caveat only when a later payload provides it.

## Required next action

Root should rerun the independent actual-payload visual QA. Keep plugin LIVE at `regime_v2_only`. Do not restart 8182 from this pass.
