# Project Apex — Omega intervention evidence

Date: 2026-12-28. Dashboard: `https://127.0.0.1:8182/`. No live orders were placed.

Ledger quote: `plugin_live` is `regime_v2_only`. Phase-1 top measured row remains `control_legacy` PF mean 1.089 / worst era 0.903. Empty books are not a profit factor.

The application remains **DEVELOPMENT**.

## 1. Root cause

`_run_backtest_core` treated `BACKTEST_ENTRY_FILL=next_open` as a same-day booking. On the signal close it called `resolve_entry_fill`, read the next session open, sized with that price, deducted cash, created the position, and marked equity. The recorded `entry_date` was already the fill bar. The leak was accounting and capacity, not the fill-price field.

HEAD `39c02b8` still has that path. The working tree does not.

A later last-bar skip (`idx >= len(df) - 1`) hid sliced end-of-backtest next-open signals. Full-window `screen_price_quality` had also dropped whole series for reversals that were not yet known on the signal day. Both were corrected: last-bar next-open signals queue then cancel, and quality blocks apply from the confirming bar.

## 2. Corrected chronology

`execution_clock=next_open_pending`:

1. Session open: fill prior pending intents at this open. Size, cash, slots, and position creation happen here.
2. Session close: exits, including a same-session stop after a valid open fill.
3. Session close: observe signals through this close. Queue a pending order. Do not read the next open.
4. Mark equity from cash and filled positions only.
5. If no later executable session exists, cancel the pending order.

`same_close` still books on the signal close.

## 3. Fixtures

`tests/test_next_open_clock.py` covers Monday→Tuesday, Friday→Monday, holiday/missing bar, competing signals, insufficient capital at fill, opening-gap sizing, invalid open cancel, same-session stop, signal-day equity ignoring a future open, duplicate replay, end-of-backtest cancel, and sliced last-bar queue/cancel.

Targeted clock/PF/intel/hub/quality run this continuation: 83 passed.

## 4. Former xfail

`tests/test_no_lookahead.py::test_next_open_portfolio_clock_does_not_book_on_the_signal_day` runs the portfolio clock and asserts signal-day equity stays at starting cash while the fill session moves equity. No `xfail` remains on that test.

## 5. Historical results potentially affected

Potentially superseded: any `_run_backtest_core` book filled with `next_open` before the pending clock. Stored multi-era artifacts generally do not stamp `execution_clock`. The live hub now labels those rows `clock unstamped`. Unstamped books cannot be assumed same-close.

Not this defect: `same_close` Phase-1/July books, `run_clean_replay` / three-minds paper, live paper.

Preserved, not rewritten: `signal_edge_ledger.json`, `phase1_progress_signal_gate.json`, canonical `.backtest_results.json` restored to the 2026-05-18 six-trade file, copy at `validation_artifacts/backtest_results_pre_clock_fix.json`.

## 6. Legacy vs corrected comparison

Same synthetic AAA fixture, matched monkeypatches (`validation_artifacts/next_open_clock_legacy_vs_corrected.json`):

| Clock | Signal-day equity | First fill | Trades |
|---|---|---|---|
| HEAD leaky next_open | 102500 | 2020-10-08 open 80 | 1 |
| Working-tree pending clock | 100000 | 2020-10-08 open 80 | 2 |

Fill price and fill date match. Signal-day equity is the clock check. Trade-count and PF deltas are not clock-isolated: working-tree `backtest.py` also contains other uncommitted exit/universe changes. HEAD PF on that one-trade fixture was `inf`.

Independent rerun this continuation: `python scripts/validate_backtest.py --warn-on-regression --tickers 12 --start 2023-01-01` completed with 199 trades, net PF 1.195, net return 9.29%, max DD -9.38%, `execution_clock=next_open_pending`, pending queued 201 / filled 199 / cancelled no session 2. Sharpe was not reported by that validator. Not a promotion book. Canonical May file restored afterward.

Phase-1 `control_legacy` 1.089 / 0.903 remains the quoted measured ranking for the same-close family. It is not a next-open pending-clock result. Multi-era books were not rerun. Ledger figures were not replaced.

## 7–8. Runtime revision

Controlled restarts after idle scan, no active backtests, and pending trades limited to one failed row.

- Listener after the last restart started `2026-12-28T21:07:55.517239+00:00`
- `/api/health` `revision=39c02b8`, `tree=c854c6c6814d`, `uncommitted=true`
- Disk fingerprint of the loaded Python modules matches `c854c6c6814d`
- Tree hash now includes leaderboard, market-provider, and Trading OS PF fallback modules
- Unauthenticated `/api/portfolio`, `/api/backtest-hub`, `/api/cockpit/market`, `/api/position-intel`, `/api/three-minds-paper`, and `/api/health/deep` remain 401
- Hub compact summary stamps `execution_clock=unstamped` on stored historical rows
- Pending-clock podium is empty (`qualified_n=0`); 55 unstamped books sit in `legacy`
- Leaderboard UI: ranked pending next-open books only; unstamped rows labeled `clock unstamped` and not comparable
- Empty 0-trade hub rows render `PF —`
- Paper UI: Closed trades 0, Profit factor —
- Cockpit market: `kind=computed`, `as_of=2026-12-28T19:59:36.346306Z`, `fetched_at` later than `as_of`, `is_stale=true` because the last scan is older than 1 hour
- Decision dashboard tiles show stored artifact PF 1.21 / worst-era 1.04, not `0.00`

Git SHA alone does not identify the loaded tree. The content hash does. Hub snapshots hydrate only when the stored tree hash matches the running process.

## 9. Profit factor edge cases

- Empty book / `n_closed=0` and PF 0 → `null`, status `unavailable`
- `n_closed>0` and PF 0 → kept, status `zero`
- Missing `n_closed` and PF 0 → kept, status `ambiguous`
- String `"0"` follows the same sample rule
- Hub `result_metrics_summary` nulls PF when `total_trades==0` and keeps 0 when trades were counted
- Compact hub keeps explicit `profit_factor_net: null`
- Live run list previously showed `PF 0.00 · 0 trades`; after the summary coercion it shows `PF — · 0 trades`
- `formatPf(null)` and `pfNumber(null)` no longer become `0.00`
- Decision surfaces use `finitePf`, which rejects null and keeps 0
- Trading OS PF fallback keeps `profit_factor_net=0` instead of falling through with `or`

A live counted all-losing hub row with PF 0 was not present in the latest 20 runs. The unit test keeps that case at 0.

## 10. Provenance

Cockpit market `kind=computed`, `as_of=2026-12-28T19:59:36.346306Z` (last completed scan). After the 21:07 restart, `fetched_at=2026-12-28T21:09:45.707864Z` is later than `as_of`. Confidence `medium`. `is_stale=true` with reason `Last scan diagnostics are older than 1 hour.` Missing scan stamps are now stale. Intel SWR numbers below are from the previous restart; this follow-up did not rerun the full bench.

## 11. Runtime benchmarks (n=13 warm, p99 not meaningful)

Artifact: `validation_artifacts/apex_omega_runtime_bench.json`. Bench numbers below were recorded after the 20:50 restart. This follow-up restarted again at 21:07 and rechecked health, hub, cockpit, paper, and decision PF; it did not rerun the full p50/p95 bench.

| Endpoint | Cold s | Warm p50 | Warm p95 | Gzip B | Decoded B | Freshness |
|---|---|---|---|---|---|---|
| hub summary | 0.012 | 0.029 | 0.031 | 8238 | 57598 | cached |
| hub full | 0.549 | 0.042 | 0.045 | 25113 | 429241 | cached |
| cockpit market | 0.049 | 0.046 | 0.051 | 1575 | 4548 | — |
| position intel | 12.821 | 0.016 | 0.029 | 1197 | 3710 | cached |
| government-news | 0.008 | 0.024 | 0.031 | 1844 | 6672 | stale |
| retest-status | 0.005 | 0.024 | 0.031 | 757 | 6667 | stale |
| deep-health | 0.018 | 0.030 | 0.032 | 2507 | 22551 | stale |
| portfolio | 0.484 | 0.508 | 0.573 | 1372 | 6137 | — |

Hub summary remains above the 50 KB preferred size.

## 12. Strict validation

`python scripts/validate_all.py --profile local --strict --skip-backtest` failed.

- Stage 2b `compare_live_entry_shadow_to_offline`: live would-filter 231/1142 = 20.2% outside [30, 90]. Profile present. Not a regime skip.
- `validate_data_integrity` skipped: `missing_data_integrity_inputs`. Skipped is not passed.
- Typecheck ratchet: `current_errors=0`.
- `validate_plugin_modes` passed.

Validator was not weakened. Regime gate was not bypassed.

## 13. Full regression

`python -m pytest -q --override-ini addopts= --ignore=tests/test_property_historical_fixes.py --ignore=tests/test_property_invariants.py`: 2364 passed, 13 failed, 2 skipped. Hypothesis modules were not collected (`hypothesis` missing). Failures remain env/operator-tree issues (conviction paper defaults, OpenAI default, dirty `refresh_backtest_bars.py`, SaaS worker token, chart SRI, SEC user agent, static router, swing paper script, tab-agent sample floor). Clock, hub compact, and empty-book PF tests were not in the failure list.

Touched Python files passed ruff.

## 14. Red team

Material findings reopened and closed:

- Compact hub dropped `execution_clock`. Compact keep-list and leaderboard now carry the stamp.
- Hub snapshot could hydrate a previous tree's compact payload. Snapshots now require a matching tree hash.
- Empty-book hub rows displayed `PF 0.00`. Summary coercion now returns null; UI shows `PF —`.
- `pfNumber(null)`, decision `safeNum(null)`, and Trading OS `or` fallbacks treated missing or zero PF incorrectly. Those call sites now keep 0 and reject null.
- Leaderboard ranked unstamped historical PFs on the same podium as pending-clock books. The podium now keeps only `next_open_pending`; unstamped and same-close books are listed separately.
- Missing cockpit scan stamps were not stale. They now are.
- Campaign mean PF still averaged mixed historical books. The hub now states those figures are not pending-clock comparable.

Still open / not closed by this pass:

- Nested static imports still cache-bust only by git SHA `39c02b8`; working-tree JS needs revalidation/reload.
- `_prepare_context` still records full-window `screen_price_quality` on `data_integrity.price_quality_excluded`. Entries use `price_quality_block_idx`.
- Historical next-open books remain unstamped until rerun.
- Cockpit freshness is last-scan age, not the SPY bar timestamp.
- Intel local cache remains process-global.
- Dashboard backtests can use env overlays while clock unit tests use `all_off`.
- Forensic snapshot still uses present-day fundamentals in shadow.
- Live plugin roster can report more LIVE modes than ledger `regime_v2_only`. Modes were not changed.
- Full pytest still has 13 env/operator-tree failures.
- Full runtime bench was not rerun after the 21:07 restart.

## 15. Remaining external blockers

- Stage 2b live-enforcement rate 20.2%
- Multi-era next-open pending-clock rerun not done
- us_all / delisted bar coverage incomplete
- Data-integrity inputs missing
- Hub summary still >50 KB
- Application stays DEVELOPMENT
