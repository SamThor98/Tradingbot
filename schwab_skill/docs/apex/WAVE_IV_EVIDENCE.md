# Project Apex — Wave IV evidence package

Date: 2026-12-28. Dashboard: `https://127.0.0.1:8182/`. No live orders were placed.

Ledger quote: `plugin_live` is `regime_v2_only`. Phase-1 top measured row remains `control_legacy` PF mean 1.089 / worst era 0.903. Empty books are not a profit factor.

The application is **not** production-ready.

## Visual inspection (local 8182)

Inspected after reload, not from capture alone.

| Screen | Theme / density | Viewport | Observation |
|---|---|---|---|
| Backtest | Dark / Compact | ~989×796 pane | Landing first. Verdict `Single window clears 1.20 — nasdaq100`. Membership `named_universe_live_constituents`. Sample 461 trades. Fill `next_open entry · gap_open_else_close`. Copy states this is not LIVE-ready and not a PIT list. |
| Backtest | Light / Compact | desktop pane | Same landing and methodology labels. |
| Research | Dark / Compact | ~989×796 | KPIs readable: about $87k, 9 positions, 7 no stop. PARTIAL gaps disclosed. Holdings table still below the first viewport. Provenance copy truncates. |
| Research | Light / Compact | desktop pane | Same KPI desk. Run Scan opacity 0.45 while the scan is blocked. |
| Research | Dark / Compact | 390×844 | Topbar wraps. Theme and density selectors visible. Mobile dock present. Holdings still below the KPI stack. |
| Intel | Dark / Compact | desktop pane | Workspace shell with Overview / Thesis / Conviction / Volatility / Options / Evidence / Contrary / Sources. Status: computing missing sections. |
| System | Dark / Compact | desktop pane | Can-I-trade strip first after the LIVE-enforcement banner. Verdict FIX BLOCKERS. Regime blocked. Last scan blocked: bear regime, SPY below 200 SMA. |
| System | Dark / Compact | 390×844 | Same blocker copy. Topbar previously clipped; later wrap not re-shot on System. |

Viewport matrix 3840, 2560, 1920, 1440, 1280, 768 and comfortable density were not completed.

## Benchmarks (local HTTPS 8182, 2026-12-28T18:25Z)

Authorized with the gitignored local operator key. Secret not recorded.

| Call | Auth | HTTP | Time (s) | Transfer bytes | Decoded bytes | Freshness |
|---|---|---:|---:|---:|---:|---|
| `/api/health` | none | 200 | 0.005 | 128 | 128 | ok |
| `/api/portfolio` | none | 401 | 0.008 | 75 | 75 | — |
| `/api/backtest-hub?limit=15&view=summary` | key | 200 | 0.435 | 9986 gzip | 94514 | fresh |
| `/api/backtest-hub?limit=15&view=summary` repeat | key | 200 | 0.034 | 9986 gzip | 94515 | cached |
| `/api/backtest-hub?limit=15&view=full` | key | 200 | 0.443 | 25012 gzip | 425530 | fresh |
| `/api/government-news` | key | 200 | 0.006 | 1429 gzip | 3295 | cached |
| `/api/retest-status` | key | 200 | 0.005 | 803 gzip | 6680 | cached |
| `/api/health/deep` | key | 200 | 0.027 | 2860 gzip | 24617 | cached |

Sample is one authorized pass after the process was already warm. It is not a p95 study. Summary decoded size meets the 100 KB gate and misses the 50 KB preferred size. Full view remains available.

## Financial checks

- `python -m pytest -q tests/test_wave3_financial_reference.py tests/test_paper_book_clean_replay.py tests/test_no_lookahead.py` — 30 passed.
- Clean paper replay module documents next-open buys and gap-through stops filled at the open.
- `/api/three-minds-paper` reads a snapshot only. It does not call `run_clean_replay` and places no orders.
- Multi-era and 2×2 membership/execution attribution were not rerun. Parameters were not changed.
- S&P 500 PIT file: 1262 spells, 759 ended, 503 open, 1209 unique tickers. Local parquet coverage: 405 of 737 ended unique tickers have bars; 332 ended names have no local bars. Membership file presence is not price coverage.

## Security / reliability

- Unauthenticated `/api/portfolio` returned 401.
- Targeted pytest: `tests/test_wave4_hub_compact.py tests/test_backtest_hub_api.py tests/test_wave3_local_auth.py tests/test_government_news.py tests/test_retest_status.py` — 44 passed.
- `node --test tests/js/format.test.mjs` — 17 passed.
- XSS closures this continuation: SEC compare HTML, Intel tables and data-quality notes, quick-check cards, activity log, selected error banners. Remaining sinks still exist in other panels.

## Validation

- `python scripts/validate_all.py --profile local --strict --skip-backtest` — **FAIL** exit 1.
- Typecheck ratchet PASS, `current_errors=0`, `baseline_max=0`.
- Docs governance PASS, with wiki backup-link warnings.
- `validate_data_integrity` PASS this run.
- Stage 2b FAIL: live compare verdict `skip`; last scan profile missing; compare `stale_scan`. Last scan sqlite `2026-12-28T17:50:12.923530+00:00`. Validator was not weakened.
- Full backtest not run. Skipped is not passed.

## External blockers

- Fresh authorized live scan required for Stage 2b.
- Delisted price history incomplete.
- Live Discord typed-ticker path not exercised this wave.
- Operator unlock still required after dashboard restart.
