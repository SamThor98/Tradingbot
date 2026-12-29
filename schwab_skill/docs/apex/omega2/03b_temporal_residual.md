# 03b Residual temporal-integrity fixes

Date: 2026-12-28

## Status

Complete for the ten assigned items. No strategy threshold, plugin mode, or locked paper-book rule changed. No full multi-era experiment was run, so no profit-factor effect is claimed. `signal_edge_ledger.json` still reports `plugin_live: regime_v2_only`.

## Changes

### 1. Multi-era runner

- `execution_clock`, `signal_date`, `entry_fill`, `decision_at` and `fill_at` are written to chunk trades and passed into `_simulate_portfolio_equity`. Chunk, era and run payloads carry `execution_clock`.
- `--universe-methodology pit_membership` loads, per era, the sorted members whose spell overlaps that era and gates each entry with per-session membership. `fixed_watchlist` keeps today's list in every era. The choice and its provenance are recorded on the run, each era and each chunk.
- Default: `pit_membership` for `sp1500` when a validated S&P 1500 membership file exists, and for `sp500` when an S&P 500 file exists. Otherwise the default is `fixed_watchlist` and the reason is recorded. An explicit `pit_membership` request fails when that file is missing. `sp1500` never falls back to the S&P 500-only file, so a hosted worker without the EODHD file keeps the fixed watchlist.
- `--output-dir` holds the result, progress and chunk files. A run refuses (exit 6) to overwrite or resume artifacts written before contract `omega2_temporal_v1`, or written with a different preset, methodology, price source, entry fill, chunk size or ticker limit. The legacy shared progress file is left untouched.
- `--price-source research_local` selects the offline research source and skips the Schwab auth preflight.

### 2. Research joins

`research/coverage.py`, `infer.attach_scores_to_trades`, `labels.strategy_label_frame_from_trades` and `scripts/analyze_scan_confidence.py` join on `signal_date` when present and on `entry_date` otherwise. `attach_scores_to_trades` keeps `entry_iso` as the fill date. `missing_trade_keys` returns the decision date in `entry_iso`, because its callers materialize features there. `analyze_scan_confidence.py` recovers `signal_date` from the chunk payloads.

### 3. Horizon replay

Open entries are sized and admitted before any exit of that session is booked, including same-bar stops of other new entries. `simulate_end` resolves to the last calendar session on or before that date. Risk, heat, sizing and exit rules are unchanged.

### 4. MiroFish in replay

Replay no longer calls `MarketSimulation`. Each candidate is counted in `diagnostics.mirofish_withheld`. The `_run_mirofish_for_entry` seam remains so existing tests can inject a fixed score.

### 5. Prediction-market snapshots

`HistoricalSnapshotProvider` drops snapshots without `updated_ts` and counts them in `rejected_missing_updated_ts`, which replay copies to `diagnostics.prediction_market_rejected_missing_updated_ts`.

### 6. Purge gap

`purge_gap_mask` treats `purge_days` as trading sessions on the NYSE calendar, or on an optional `sessions` calendar. A train row is kept only when its label window ends before the first test session.

### 7. forensic_sloan

`pit_safe` is now `false` in `research/feature_registry.json`. `enabled` is unchanged.

### 8. us_all scripts

`run_three_minds_us_all.py` uppercases codes on both sides of the `per_code` lookup, and also for file lookup and distribution events. `update_us_all_session.py` resumes after the latest us_all bar and leaves ETF files that are already ahead untouched.

### 9. Stage 2b diagnostics

`signal_scanner.py` records `stage_a_enforceable_candidates`, `entry_shadow_enforceable_would_filter` and `breakout_confirm_applied`. Breakout confirmation was not restored. `core/entry_timing_live_compare.py` prefers these counters in live and shadow mode. `feature_store.log_stage_a_result` stores `entry_timing_at_stage2` for rejected rows and `entry_family` for admitted rows inside `raw_features_json`.

### 10. Research price source

`research/price_source.py` is opt-in through `BACKTEST_PRICE_SOURCE=research_local`, `run_backtest(price_source="research_local")`, or `--price-source research_local`. The default path is unchanged.

- Each membership spell is resolved to a Sharadar permanent id with the dated resolver from `scripts/report_data_coverage.py`.
- One security and one series are used per ticker per replay window. Series are clipped to that security's lifetime and split at gaps over 30 days. Nothing is spliced.
- Sources are `data/eodhd/compact/eod` and the Sharadar sidecar for delisted or ended members. `data/eodhd/us_all/compact` is used only when it covers more sessions and its returns agree with a known series of the same security. SPY and sector ETFs come from `compact/eod_extra`.
- The 30 recorded identity disagreements are excluded by ticker and security. A runtime return disagreement below 0.8 is also excluded.
- With PIT membership on the compact S&P 1500 file, the spells excluded at build time are added back.
- Prices are split-adjusted OHLC without dividends.
- `data_integrity` reports `member_sessions_total`, `member_sessions_covered`, `member_sessions_eligible` and the matching percentages whenever a membership book is active.

## Usage

```powershell
python scripts/run_multi_era_backtest_schwab_only.py `
  --output-dir validation_artifacts/omega2/exp_pit_next_open `
  --run-tag pit_next_open `
  --universe-methodology pit_membership `
  --price-source research_local
```

For a 2x2, vary `--universe-methodology` between `pit_membership` and `fixed_watchlist` and set `$env:BACKTEST_ENTRY_FILL` to `next_open` or `same_close`, with a distinct `--output-dir` or `--run-tag` for each cell.

```powershell
$env:BACKTEST_PRICE_SOURCE = "research_local"
```

```python
from backtest import run_backtest
result = run_backtest(start_date="2018-01-01", end_date="2019-12-31", price_source="research_local", pit_membership="sp1500")
```

## Evidence

- `python -m ruff check` on all changed Python files passed.
- Backtest, research, prediction-market, us_all and Stage 2b tests: 476 passed, 1 skipped. Log: `validation_artifacts/omega2/03b_temporal_residual_pytest.log`.
- Scanner tests: 139 passed. Log: `validation_artifacts/omega2/03b_temporal_residual_scan_pytest.log`.
- Final rerun of `tests/test_omega2_temporal_residual.py` and `tests/test_multi_era_data_outage_gate.py`: 31 passed. Log: `validation_artifacts/omega2/03b_temporal_residual_final_pytest.log`.
- A 12-ticker smoke run of the multi-era runner with `research_local` into a temporary directory exited 0 and recorded the stamped clock, PIT membership and coverage. It is not a performance measurement.

Research-source member-session coverage for S&P 1500 PIT membership (`validation_artifacts/omega2/03b_research_price_coverage.json`):

| Era | Covered | Replay-eligible |
|---|---:|---:|
| late_bull | 96.82% | 95.22% |
| volatility_chop | 98.77% | 98.11% |
| crash_recovery | 99.02% | 98.68% |
| bear_rates | 99.26% | 98.68% |
| recent_current | 99.64% | 99.28% |

## Limitations

- Existing callers that reuse a historical `--run-tag` in `validation_artifacts`, including the phase-1 sweep and hosted SaaS regeneration, now exit 6 until they use a new tag or output directory.
- A bare `--single-chunk` call still uses its supplied ticker list and writes to the caller's `--out-file`.
- `--warm-earnings-cache` still warms today's watchlist.
- When two securities share a ticker inside one replay window, only the one with more member-sessions is kept. This affected 0 to 3 tickers per era.
- Earnings, SEC and sector lookups in replay are still keyed by ticker.
- The research source depends on ignored local stores.
- `prepare_us_all` is shared with the three-minds paper book, so the recovered `_old` codes also enter that universe.
- `research/purged_cv.py` and other scripts that join on `entry_date` were outside this assignment.
- `validate_all.py` was not run because it rewrites stored artifacts.

## Required next action

Run the 2x2 multi-era experiment with separate output directories and review per-era member-session coverage before comparing results.
