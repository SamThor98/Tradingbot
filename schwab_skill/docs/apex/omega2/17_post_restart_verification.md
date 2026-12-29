# 17 — Post-restart verification

Date: 2026-12-28. Dashboard: `https://127.0.0.1:8182/`. The process was not restarted. No plugin mode, `.env` value, ledger, or historical artifact was changed. No live order was placed. No file except this report and the listed `validation_artifacts/omega2/` outputs was edited.

Ledger quotes, unchanged: `signal_edge_ledger.json` reports `plugin_live: regime_v2_only`. Phase-1 `control_legacy` PF mean 1.089 / worst era 0.903 remains the documented same-close measurement. `phase1_progress_signal_gate.json` still ranks only measured samples.

## Status

**Restart identity holds. Import map, e2e, auth, and cache versioning passed. Visual, provenance-display, and latency defects remain open.**

`/api/health` reports `tree` `10b8abd137b1`, `revision` `39c02b8`, `uncommitted: true`, `started_at` `2026-12-29T01:36:26.509652+00:00` (about 19:36 local), `source_identity` `39c02b887b7e+dirty.10b8abd137b1`, and `asset_version` `39c02b887b7e-dirty-da4027a2bfd7`. Runtime identity stayed stable through the later benchmark (`stable_during_run: true`).

RT-12 asked for this remeasure on the restarted process and the current static tree. The import-map parse error is gone. Overflow clipping, compact provenance truncation, light-theme contrast, Today stale labeling, and several latency figures are still open.

## Runtime

| Field | Value |
|---|---|
| URL | `https://127.0.0.1:8182/` |
| PID during bench | 21560 |
| `tree` / `backend_tree` | `10b8abd137b1` |
| `asset_version` | `39c02b887b7e-dirty-da4027a2bfd7` |
| `build` | `da4027a2bfd7` |
| Identity schema | `omega2` |
| `X-Runtime-Tree` / `X-Asset-Version` | `10b8abd137b1` / `39c02b887b7e-dirty-da4027a2bfd7` |

## 1. Import map

Playwright Chromium loaded `https://127.0.0.1:8182/`. Artifact: `validation_artifacts/omega2/post_restart_importmap.json`.

Authenticated operator session:

| Check | Result |
|---|---|
| Placeholders `__ASSET_IMPORT_MAP__`, `__RUNTIME_IDENTITY_JSON__`, `__APP_VERSION__` | replaced |
| Import map parses | yes, 131 entries |
| Every map URL and every loaded `/static/*.js` URL carries `?v=39c02b887b7e-dirty-da4027a2bfd7` | yes, 128 JS resources |
| Duplicate module identity (same path with and without `?v=`, or two URLs) | none |
| `governmentNews.js`, `jobHeartbeat.js`, `scanStudio.js` | each loaded once, versioned |
| Console errors / page errors | none |
| `#runtimeIdentity` and `window.appVersion` match `/api/health` `identity` | yes |
| Dashboard boot | Today tab selected |

An earlier unauthenticated load of the same page recorded 15 console errors of the form `Failed to load resource: the server responded with a status of 401 (Unauthorized)`. Those are private API reads without a session. The authenticated operator path is the one that matches the cache-versioning browser checklist.

The authenticated Playwright load used a fresh browser profile, so `tradingbot.scan.auto_run_at` was empty. A scan then ran from `2026-12-29T01:55:07.909500+00:00` to `2026-12-29T01:57:01.626100+00:00` (`job_id` `3f97b0f13b`, `signals_found` 0). This verification did not POST `/api/scan`. Later browser work left auto-scan suppressed or unauthenticated.

## 2. Browser e2e

Command, from `schwab_skill/`:

```powershell
.venv\Scripts\python.exe -m pytest -q --override-ini addopts= tests/e2e --tb=short
```

Result: **30 passed**, 1 warning, 233.36 s. The warning is the pre-existing Starlette `BlockingPortal` deprecation. Artifact note: `validation_artifacts/omega2/e2e_post_restart.txt`.

## 3. Full visual matrix

Command:

```powershell
.venv\Scripts\python.exe scripts/omega2_visual_matrix.py --output validation_artifacts/omega2/visual_matrix_post.json --screenshot-prefix post_
```

Run: 160 combinations, Chrome 159.0.8154.113, 937.6 s, runtime tree `10b8abd137b1`. Screenshots: `validation_artifacts/omega2/visual/post_*.png`. Research warmup `settled=False`. Backtest warmup `settled=False`.

No source file was edited. Open defects:

### Document overflow and offscreen content

- Document overflow (`documentElement.scrollWidth > clientWidth + 1`): **0 / 160**
- `#mainContent` overflow: **0**
- Combinations with offscreen elements: **0**
- `body.scrollWidth` exceeds the viewport in **40 / 160** combinations, all at widths 768 and 390 (every theme, density, and screen). Example: 768 viewport, `body_scroll_width` 782; 390 viewport, `body_scroll_width` 403. `html`/`body` use `overflow-x: clip`, so document overflow stays false.

### Holdings, topbar, navigation, density, console

- Research first holding row fully visible: **32 / 32**
- Topbar controls clipped or overlapping: none. At 390 the sticky topbar is 188 px (22.3% of the viewport) and the dock is visible.
- Navigation inconsistencies: **0**
- Theme or density attribute mismatch: **0**
- Compact pairs without reduction: **0**. Compact pairs taller than comfortable: **0**
- Console errors during combinations: **0**
- Scan triage columns: **9**
- Combinations still loading after settle: **0**

### Provenance display

- Combinations with truncated provenance: **16**, all compact Research.
- `#portfolioMeta > small` clipped by `#portfolioMeta` in all 16. Sample text: `Positions come from this Schwab account pull. The payload ha`
- `#researchSummaryFreshHint` clipped by itself in 12 of those 16 (all compact Research widths except 1024 and 768). Sample text: `Market observation unknown`
- Title-only provenance details: **0**
- Combinations without provenance markers: **0**

The live `/api/cockpit/market` payload after the 01:57 scan reports a fresh 2026-12-28 cutoff. The compact Research hint still reading `Market observation unknown` is a display defect on that screen.

### Contrast

- Dark combinations with WCAG AA failures: **0 / 80**
- Light combinations with failures: **64 / 80**. Intel light is clean (0 / 16). Max failures in one combination: **6**

Distinct light-theme failures:

| Ratio | Need | Element | Sample text |
|---:|---:|---|---|
| 1.84 | 4.5 | `#performancePanel` muted / `Available` | Validation artifacts: Available |
| 2.36 | 4.5 | `#performancePanel` `.health-badge.bg-red-900` | DID NOT PASS |
| 3.60 | 4.5 | `#researchTabNav` `.research-tab-label` | Open Backtest |
| 4.27 | 4.5 | `#scanDiagnosticsPanel` muted hint | where symbols drop out of the pipeline |
| 4.27 | 4.5 | `#cockpitMergedPanel` muted hint | Regime, portfolio risk, blotter — with p |
| 4.27 | 4.5 | `#btQueueNowHint` | Same index and strategy as Edit settings |
| 4.33 | 4.5 | `#ribbonAuthReason` | Schwab market data and account APIs are |
| 4.33 | 4.5 | `#ribbonQuotesReason` | Live AAPL quote returned. |

`#performancePanel` failures appear in 15 of 16 light Research combinations. The 3840 comfortable Research combination recorded 2 failures and did not include that panel.

### Charts

Library loaded. Default Backtest `#tradingChart` is `empty_or_placeholder` in 32 combinations. Chart probe at 1440 and 390: `#cockpitSpyChart`, live-monitor bars, `#decisionEraPfChart`, and the scenario PF chart rendered and did not overflow. Live-monitor spark stayed `empty_or_placeholder`. No chart overflow.

### Loading and stale probes

Loading: every screen at 1440 and 390 showed a loading indicator while private GETs were held, and the indicator cleared after release, except Backtest at 390. That probe `settled=False` and `#threeMindsPaperSection` was still loading after release (`loading_count` 1). `threeMindsPaper.js` is operator-owned and was not edited.

Stale rewrite probe: Research, Intel, System, and Backtest showed stale markers at both widths. **Today / operations showed `stale_count` 0** at 1440 and 390, light and dark.

Live matrix (not the rewrite probe): 52 combinations carried a stale marker (System 32, Backtest 18, Intel 2). Sample System text: `Data as of 2026-12-29T00:59:28.785Z is marked stale. AAPL quote probe.` Sample Backtest text: `Backtest home is showing a stale snapshot while a refresh runs.`

## 4. Runtime benchmark

Command:

```powershell
.venv\Scripts\python.exe scripts/omega2_runtime_bench.py --out validation_artifacts/omega2/runtime_bench_post.json
```

GET only. Profile `full`. 1,435 requests, all HTTP 200, `errors.failures` empty. Duration 925.89 s. Identity schema `omega2`. Transfer 8.13 MB compressed / 69.64 MB decoded. Server RSS 392 MB to 462 MB, peak 505 MB. System CPU during the run averaged 41.9%. `--await-startup` was not used.

### Intel hydrate / poll

| Measure | Value |
|---|---|
| Mode | `background` |
| `GET /api/position-intel?hydrate=1` initial | 3,322 ms, `queued`, cache `miss_background` |
| Poll interval | 0.1 s |
| Poll latency | n=4, p50 3,281 ms, max 3,402 ms |
| Completion | **15.859 s**, `completed: true`, `final_status: complete` |
| Server research elapsed | 10,960 ms |
| Overview ready | 5.592 s |
| Conviction / volatility ready | 12.356 s |
| Options setup / covered calls ready | 15.858 s |
| Warm Intel GET p50 / p95 | 1,326 ms / 3,179 ms (n=60) |

The in-process Intel figures in `10_intel.md` (hydrate ~29 ms, warm hit ~4 ms) were not reproduced on this live HTTP run.

### Portfolio

| Measure | Value |
|---|---|
| First GET `/api/portfolio` | 1,099 ms |
| Warm p50 / p95 / max | **636 ms** / 1,273 ms / 1,690 ms (n=10) |
| Four-way burst p50 / p95 | 507 ms / 583 ms |

Pre-restart smoke warm p50 was 638.8 ms. Live HTTP portfolio latency did not move to the in-process `tls_get` p50 of 308 ms reported in `13_performance.md`.

### Other endpoints (warm)

| Endpoint | First ms | Warm p50 ms | Warm p95 ms |
|---|---:|---:|---:|
| health | 197.0 | 363.9 | 1,118.1 |
| dashboard HTML | 5,324.5 | 842.1 | 13,854.2 |
| public-config | 57.8 | 31.8 | 51.2 |
| runtime-contract | 353.6 | 45.1 | 65.4 |
| runtime-identity | 123.2 | 61.2 | 603.4 |
| config/effective | 3,341.1 | 2,319.0 | 6,522.0 |
| scan/status | 389.2 | 246.6 | 551.6 |
| hub summary | 384.6 | 57.2 | 522.0 |
| hub full | 9,038.0 | 66.3 | 505.5 |
| cockpit/market | 2,531.8 | 241.1 | 538.0 |
| portfolio | 1,099.2 | 636.1 | 1,273.1 |
| position-intel | 3,322.0 | 1,326.1 | 3,179.3 |

Forced hub misses: summary p50 8.20 s, full p50 11.66 s. Mixed load: 6.67 req/s, p95 3,075 ms. Health-only load: 36.79 req/s, p50 216 ms. `/api/scan/status` decoded 10,754 bytes on this run because the completed snapshot held 0 signals.

Health warm p50 364 ms is far above the pre-restart smoke p50 of 1.8 ms. Treat these live numbers as measured on a busy machine after the visual matrix, not as a quiet-idle baseline.

## 5. Provenance

Authenticated `GET /api/cockpit/market` after the 01:57 scan. Artifact: `validation_artifacts/omega2/post_restart_provenance.json`.

All seven clocks were present:

| Clock | Value |
|---|---|
| `market_observed_at` | `2026-12-28T21:00:00+00:00` |
| `last_completed_bar` | `2026-12-28` |
| `provider_retrieved_at` | `2026-12-29T01:55:13.607136+00:00` |
| `scan_completed_at` | `2026-12-29T01:57:01.626100+00:00` |
| `calculated_at` | `2026-12-29T01:55:13.617131+00:00` |
| `snapshot_generated_at` | request time |
| `requested_at` | request time |

Timeline state `fresh`. Reason: `Daily bar 2026-12-28 covers the latest completed session.` Envelope `is_stale: false`, `kind: computed`, `freshness_state: fresh`. Regime cutoff origin `diagnostics`, session `2026-12-28`, `bar_complete: true`. Nine observations, none with a missing `source_at`. Scan observation `fresh` / `Within budget.`

Scan diagnostics after that run:

| Key | Value |
|---|---|
| `regime_market_cutoff` | `2026-12-28` |
| `spy_prev_bar_date` | `2026-12-24` |
| `spy_retrieved_at` | `2026-12-29T01:55:13.607136+00:00` |
| `regime_calculated_at` | `2026-12-29T01:55:13.617131+00:00` |
| `regime_v2_market_cutoff` | `2026-12-28` |
| `regime_v2_calculated_at` | `2026-12-29T01:57:00.708599+00:00` |
| `vix_market_cutoff` | `2026-12-28` |
| `sector_market_cutoff` | `2026-12-28` |

An earlier `/api/scan/status` read during the in-flight scan had `diagnostics: null`. Cutoffs were recorded on the completed scan. `last_scan_methodology` is present only when `/api/scan/status` is idle; the completed snapshot did not include it.

Missing-stamp contract, evaluated with the loaded `core.providers.market_provider` helpers (the live market payload had no missing stamp):

- Missing daily bar or quote: observation `state` is `unknown`, `live` is false.
- Envelope from that timeline: `is_stale: true`, `freshness_state: unknown`, `stale_reason` `Daily bar date is unknown.`
- Empty diagnostics / missing scan stamp: timeline `unknown`, envelope `is_stale: true`, reason `SPY bar cutoff used by the regime calculation was not recorded.`

Unknown stays distinct from fresh. Consumers that treat only `fresh` as fresh will treat a missing stamp as stale.

## 6. Cache busting

`/api/health` `asset_version` was recorded repeatedly while no source file was touched:

1. First identity read
2. Second read in the same cache check
3. After e2e, visual matrix, and the runtime bench

Every read returned `39c02b887b7e-dirty-da4027a2bfd7`. `tree` stayed `10b8abd137b1`. `started_at` stayed `2026-12-29T01:36:26.509652+00:00`.

Static responses:

- `/`, `/static/app.js`, `/static/styles.css`: `Cache-Control: no-cache, must-revalidate`
- `/api/health`: `Cache-Control: no-store`
- Versioned `/static/app.js?v=39c02b887b7e-dirty-da4027a2bfd7`: HTTP 200
- `/legal.html` CSS links and `/static/connect-schwab-guide.html` CSS links carry the same `?v=`
- Dashboard HTML module and stylesheet URLs that point at `/static/*.js` or `/static/*.css` carry that version
- Unversioned HTML hrefs still present: `/static/legal.html`, `/static/connect-schwab-guide.html` (document links, not ES modules)

`/api/*` responses carry `X-Asset-Version`. The versioned `app.js` response recorded `Cache-Control` and did not include `X-Asset-Version`.

## 7. Auth

Unauthenticated GET, no cookie and no `X-API-Key`:

| Path | Status | Body |
|---|---:|---|
| `/api/portfolio` | 401 | `Invalid or missing operator credentials.` |
| `/api/config/effective` | 401 | same |
| `/api/position-intel` | 401 | same |
| `/api/backtest-hub` | 401 | same |

Artifact: `validation_artifacts/omega2/post_restart_api_checks.json`.

## Evidence

- `validation_artifacts/omega2/post_restart_importmap.json`
- `validation_artifacts/omega2/e2e_post_restart.txt`
- `validation_artifacts/omega2/visual_matrix_post.json`
- `validation_artifacts/omega2/visual/post_*.png`
- `validation_artifacts/omega2/runtime_bench_post.json`
- `validation_artifacts/omega2/post_restart_provenance.json`
- `validation_artifacts/omega2/post_restart_api_checks.json`

## Limitations

- The dashboard was already running. Startup time to first healthy response was not observed.
- An authenticated Playwright load can trigger auto-scan. One scan completed during this verification; this pass did not POST `/api/scan`.
- Visual contrast sampling ignores pseudo-elements, hover, focus, and closed disclosures.
- Benchmark latencies include background server work and a busy host after the visual matrix.
- Intel and portfolio live HTTP numbers are one run each.
- Compact Research still shows `Market observation unknown` even though `/api/cockpit/market` reported a fresh cutoff after the scan.

## Required next action

1. Fix the open visual defects: 768/390 `body` overflow, compact Research provenance clipping, light-theme contrast (especially `#performancePanel`), Today stale labeling, and the 390 Backtest loading settle on `#threeMindsPaperSection`.
2. Recheck compact Research `Market observation unknown` against the live cockpit cutoff.
3. Investigate live Intel hydrate (3.3 s), poll (~3.3 s), warm Intel (1.3 s p50), `/api/health` warm p50 (364 ms), and `/api/config/effective` warm p50 (2.3 s).
4. Keep plugin LIVE at `regime_v2_only`. This verification does not change promotion gates.
