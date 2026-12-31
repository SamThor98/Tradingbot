# 76 — Market terrain UI

Date: 2026-12-29. Status: **IMPLEMENTED LOCALLY / QA DEFECTS PATCHED / LABEL CROWDING POLISHED / NOT WIRED / NO PROMOTION / LIVE 8182 UNVERIFIED**.

Branch: `dot/cio-evidence-readiness-20261229`. Uncommitted. Existing dirty files were preserved. Dashboard `https://127.0.0.1:8182/` was not restarted. No live network, Schwab, orders, `.env`, ledgers, scanner, scoring, backtest, exits, or quality-gate edits.

Ledger quotes, unchanged from disk:

- `signal_edge_ledger.json` reports `plugin_live: regime_v2_only`
- `phase1_progress_signal_gate.json` still ranks measured `control_legacy` at PF mean **1.089** / worst era **0.903**. Empty books are not a profit factor.

This pass does not score a new return. Terrain height is not alpha.

## Owned files

This label-crowding pass edited only:

- `webapp/static/modules/marketTerrain.js`
- `webapp/static/marketTerrain.css`
- `tests/js/marketTerrain.test.mjs`
- this report

Pre-edit backup: `C:\Users\Sam Thoresen\AppData\Local\Temp\market_terrain_ui_label_backup_20261229T210030Z`

| File | SHA-256 | Bytes |
|---|---|---|
| `marketTerrain.js` | `F91144273A07805AD636833A428A86942F040AA2DD8D19CCB8B44FF472019A54` | 65974 |
| `marketTerrain.css` | `E21A1ED8985F9262E954E01676860E07A7E2B6DEE40EC35CC0BC4918313C6C7E` | 14286 |
| `marketTerrain.test.mjs` | `86669690BBFCDA0FCF0073E9738A3C3F31191999B84818D92720EF540732B044` | 24799 |
| `76_market_terrain_ui.md` | `8464123C4A6CE99D60F5B3B6BC829C7F700BF999282A21A6C20CE3671C0F953D` | 8709 |

Shared router, `index.html`, panels, routes, existing CSS, `core/market_terrain.py`, scanner, scoring, backtest, exits, gates, config, modes, ledgers, `.env`, and Schwab/order paths were not edited. Concurrent agents own those surfaces.

## Reference and original mapping

The assigned CIO Brain sandbox is illustrative: topographic peaks, height as daily importance, sector colors, perspective day/long, scenario switch, macro context, and sector exploration. This panel copies none of that branding, assets, or importance encoding.

Original local mapping:

- Eleven equal-footprint sector ETF tiles, optional theme proxies
- Altitude = matched SPY-relative return in percentage points on a **fixed symmetric** horizon scale
- Color = identity only
- Actual return (%) and relative move (pp) stay distinct
- Exact dated price-only window
- 2.5D SVG prisms and 2D diverging bars
- Separate hypothetical sandbox

Height is not daily importance, not cause, and not a forecast.

## Backend contract used

`core/market_terrain.py` was read, not edited. The renderer consumes `schema_id: market_terrain_v1`:

| Payload field | UI use |
|---|---|
| `market.return_pct`, `window.start/end` | Matched SPY sample |
| `sectors[]` / `themes[]` with `return_pct`, `vs_spy_pp`, `window_start/end`, `n_matched_dates`, `label`, `role` | Tiles, detail, table |
| `display.scale_pp` | Fixed scale; defaults 1→2, 5→5, 20→10 if omitted |
| `breadth.up/down/flat/unknown` with `basis: simple_etf_return_pct` | Breadth KPIs, labeled as simple ETF return |
| `dispersion.range_pp`, `stdev_vs_spy_pp` | Dispersion KPIs |
| `macro.vix.level`, `macro.unavailable[]` | Macro strip |
| `status` `ok/partial/unavailable/invalid` | Distinct banners |

Missing USO, GLD, TLT, HYG, UUP stay Unavailable. Rates / DGS10 stay Unavailable when the payload omits them. No substitute series is labeled as oil, gold, yields, credit, or the dollar. VIX is shown only when the payload supplies a level.

Horizon 1/5/20 is a native radio control. The host reloads the matching payload; this renderer does not fetch.

Detail shows **Matched dates** from `n_matched_dates` (2 / 6 / 21) and **Horizon sessions** from the selected horizon (1 / 5 / 20). Those counts stay distinct.

## Sandbox contract

Sandbox is a separate mode. Blank market shock is not treated as a live zero. Arithmetic follows `apply_market_terrain_scenario`:

```text
hypothetical_return_pct = market_shock_pct + residual_pp
```

The optional selected-sector relative shock is the residual. Unspecified residuals stay Unknown and are not filled with zero. An entered residual of `0` stays zero. Market `-2` plus residual `+3` equals hypothetical return `+1`. Other tickers stay Unknown. Labels state hypothetical, not live, not a forecast, not a trading decision, and not a portfolio allocation.

When a scenario is applied, table and detail use **Hypothetical return**, **Hypothetical vs market**, and **Hypothetical sign**. Measured breadth and dispersion remain visible only as **Historical measured baseline**. Sample counts are the measured payload counts. Unknown is not coerced to zero.

## QA defects patched

Independent offline visual QA reported 70 terrain/workbook scenarios. This pass patched the owned renderer only:

1. **390 sandbox select overflow.** `.mt-sandbox-form` is a min-width-0 grid. Labels and selects use `width/max-width: 100%`, `min-width: 0`, and `margin: 0`.
2. **SVG internal clipping.** The old fixed `originX 78` and `viewBox="0 0 720 420"` are gone. `terrainLayout` projects every visible tile, fits the viewBox to plane, prism, and label bounds, and keeps 18 / 11 / 7 maps inside the SVG on both sides. Labels nudge to avoid overlap. Desktop maps wider than the panel scroll horizontally. Narrow screens hide the SVG and show the diverging-bar fallback.
3. **Sessions vs matched dates.** Detail no longer labels `n_matched_dates` as Sessions.
4. **Sandbox semantics.** Scenario values are hypothetical. Measured baseline KPIs keep an explicit historical label.
5. **Crowded SVG labels.** Label boxes now use projected ticker and `pp` text width. Placement is deterministic: the selected prism is placed first, then other labels nudge by a fixed offset list or hide if the projected bounds still collide or sit inside the minimum center distance. Hidden map labels are not missing data. Every prism keeps its `<title>` and `aria-label`. Bars and the dated table still list every actual row. When any label is hidden, the chart shows: “Some map labels are hidden to prevent overlap. Hidden labels are not missing data.” Measured and hypothetical values are unchanged.

## Pure render / bind contract

```js
import { marketTerrainHtml, bindMarketTerrain, buildMarketTerrainExport } from "./modules/marketTerrain.js";
host.innerHTML = marketTerrainHtml(payload, uiState);
bindMarketTerrain(host, handlers);
```

Load `/static/marketTerrain.css` after `readability.css`. This pass does not wire that stylesheet.

`marketTerrainHtml(payload, uiState)` is pure. Missing numbers stay Unknown. Stored zero stays zero. Text is escaped. `terrainLayout(rows, scalePp, selectedTicker)` is exported for geometry and label-collision checks.

`uiState`:

| Field | Values |
|---|---|
| `horizon` | `1` (default), `5`, `20` |
| `view` | `terrain` (default) or `bars` |
| `mode` | `measured` (default) or `sandbox` |
| `family` | `all`, `sector`, `theme` |
| `signFilter` | `all`, `positive`, `negative`, `flat`, `unknown` |
| `selectedTicker` | measured ticker |
| `compareTickers` | ticker list |
| `marketShock` / `sectorShock` / `sandboxTicker` | sandbox inputs; blank stays blank |

Handlers, all optional:

- `onHorizonChange(horizon)`
- `onModeChange(mode)`
- `onFilterChange({ horizon, family, signFilter, view, mode })`
- `onSelectTicker(ticker)`
- `onCompareToggle(ticker)`
- `onSandboxChange(form)` / `onSandboxApply(form)`
- `onExport(kind)` where `kind` is `measured` or `hypothetical`

Export JSON is built by `buildMarketTerrainExport` and delivered only through `onExport`. The renderer creates no Blob and makes no network call. Keyboard: tiles are focusable options; arrows move selection; Enter/Space selects.

## Verification

From `schwab_skill/`:

```powershell
node --test tests/js/marketTerrain.test.mjs
```

Result: **23 passed, 0 failed, 0 skipped**. Covered: eleven sector slots, 1/5/20 horizon, dated window, actual % vs relative pp, null vs zero, stale/partial/unknown, USO/GLD/rates gaps, fixed symmetric altitude, theme optional, sandbox blank vs entered zero, backend residual formula, `-2 + 3 = +1` with other residuals Unknown, XSS escape, no fetch/WebGL, export kinds, bind handlers, CSS 390/1920/dark/focus, sandbox select containment, matched-dates vs horizon-sessions labels, hypothetical sandbox labels, historical measured-baseline KPI labels, native controls, clipping bounds for 18 / 11 / 7 projected tiles, and crowded 20-session label avoidance with selected-label priority.

Live `https://127.0.0.1:8182/` visual check was not taken. The panel is not wired into Research. Root visual QA can rerun against the owned files.

## Limitations

- Offline Node tests do not prove 390–1920 pixel layout on the live dashboard.
- Host must supply one horizon payload at a time and reload on `onHorizonChange`.
- Breadth KPIs follow the backend basis of simple ETF return, not relative-vs-SPY sign counts.
- Sandbox unspecified residuals stay Unknown, matching the backend scenario engine.
- No Research route, panel host, or live cache render was added in this pass.
- Crowded desktop maps may hide some SVG text labels. Those tickers remain in the bars, table, prism title, and ARIA label.

## Required next action

Root should wire the host, load the CSS, and rerun independent visual QA on `https://127.0.0.1:8182/` after an authorized restart. Keep plugin LIVE at `regime_v2_only`. Do not restart 8182 from this pass.
