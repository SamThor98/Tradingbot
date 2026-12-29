# 02 Multi-era quantitative revalidation

Date: 2026-12-28. Machine-readable output: `validation_artifacts/omega2/experiments/summary.json`.

## Status

Complete on a pre-registered stratified sample of 1,201 of 2,617 tickers. All 265 chunks finished without failure. **No result is promotion evidence.**

The primary cell, the frozen operator stack with point-in-time membership and the `next_open_pending` clock, measured PF mean **0.999** and worst-era PF **0.780** over 8,751 trades. The chained portfolio returned −21.98% from 2015 through 2026-12-24. None of the eight cells clears the numeric floors (PF mean ≥ 1.20, worst-era PF ≥ 1.00).

Ledger quotes, unchanged: `signal_edge_ledger.json` reports `plugin_live: regime_v2_only` and a capped replay `stage2_pts52w_cap37` at PF mean 1.2137 / worst era 1.1054. `phase1_progress_signal_gate.json` ranks `control_legacy` at PF mean 1.089 / worst era 0.903. Those figures were produced on earlier code and are not directly comparable with this run.

## Setup

- **Frozen code.** The source tree, input caches, and research price stores were copied to a temporary snapshot before any experiment. Code revision is `39c02b887b7e514075fb8af90ff80bc5d84bbe5d` with uncommitted working-tree changes. Snapshot content hash: `08f3141e48822b48660b5184fe0332bdbb037b8011b2829684548b6788cded28`. The snapshot was unchanged at the end. A copy of the frozen Python is in `frozen_code_snapshot.zip`.
- **Clean environment.** Every worker started from an environment holding only operating-system variables plus the declared cell settings.
- **Frozen strategies.** Parameters were recorded in `preregistration.json` before the campaign and were not changed afterward.
  - `operator_stack` (`op_*`): the current `.env` and code defaults. `ENTRY_TIMING_SHADOW_MODE`, `PTS_52W_CAP_MODE`, `RANK_FILTER_V2_MODE`, `EXIT_MANAGER_MODE`, `EXEC_QUALITY_MODE`, and `EVENT_RISK_MODE` are live, and `QUALITY_GATES_MODE=soft`.
  - `control_legacy` (`ctrl_*`): the same configuration with the mode overrides from `research/env_overrides/control_legacy_aug.json`.
- **Sample.** Seed `20261228`. Tickers from the union of today's watchlist and every S&P 1500 member overlapping 2015–2026 were stratified by latest index and by whether they are in today's watchlist. The same fraction was drawn from each stratum. PIT cells use the sampled members of each era (750–826 tickers). Fixed cells use the 689 sampled tickers in today's watchlist.
- **Runner.** Chunks were produced by `_run_single_chunk` from `scripts/run_multi_era_backtest_schwab_only.py`. Each cell was then aggregated by that script's `main` with `--output-dir validation_artifacts/omega2/experiments/cells/<cell>`, `--universe-methodology`, and `--price-source research_local`. The harness restricted the universe loaders to the sample and pinned `recent_current` to end on 2026-12-28. Chunk size was the default 120, with 6 workers.
- **Costs.** Fees are $0.005 per share with a $1 minimum per order. Base slippage is 15 bps per side. Under `operator_stack`, the live execution-quality overlay reduced the observed mean to about 7.8–7.9 bps per side. `control_legacy` pays the flat 15 bps.
- **Frozen inputs.** Network access was blocked in every worker. Earnings and sector lookups read only the snapshot caches.

## Small-scale checks

On the synthetic fixture from `tests/test_next_open_clock.py`, both clocks ran on the same current code.

| Clock | Signal-day equity | First fill | Trades | Net return % |
|---|---:|---|---:|---:|
| `next_open_pending` | 100,000 | 2020-10-08 open 80 | 2 | 2.5 |
| Same-day booking variant | 102,500 | 2020-10-08 open 80 | 2 | 2.5 |

The variant reproduces the earlier 102,500 signal-day equity. The trade count stays at 2, so the earlier one-versus-two trade difference came from other changes between HEAD and the working tree.

A 36-ticker `crash_recovery` run was repeated and produced identical trades. The small runs took about 15–23 seconds. A 120-ticker chunk took 22–61 seconds for `operator_stack` and 73–84 seconds for `control_legacy`. The full campaign took 36 minutes.

## Results

Portfolio figures chain the five eras. Profit factor uses all chunk trades on an equal-weight basis. Sharpe, Sortino, and maximum drawdown use a daily mark-to-market curve. Turnover is annualized one-way bought notional divided by mean equity.

| Cell | Net return % | CAGR % | PF mean | Worst-era PF | Sharpe | Sortino | Max DD % | Trades | Expectancy % | Exposure % | Turnover x/yr |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `op_pit_next_open` | -21.98 | -2.06 | 0.999 | 0.780 | -0.07 | -0.10 | -36.03 | 8751 | 0.070 | 76.3 | 14.3 |
| `op_pit_legacy_clock` | -33.13 | -3.31 | 0.999 | 0.780 | -0.13 | -0.17 | -46.47 | 8752 | 0.071 | 81.0 | 15.4 |
| `op_pit_same_close` | -15.35 | -1.38 | 1.007 | 0.759 | -0.02 | -0.03 | -41.98 | 9050 | 0.089 | 81.4 | 15.0 |
| `op_fixed_next_open` | 5.72 | 0.47 | 1.015 | 0.764 | 0.10 | 0.13 | -32.06 | 7133 | 0.129 | 75.8 | 14.2 |
| `op_fixed_same_close` | 9.98 | 0.80 | 1.055 | 0.798 | 0.13 | 0.17 | -30.04 | 7310 | 0.230 | 81.0 | 15.0 |
| `ctrl_pit_next_open` | -31.80 | -3.15 | 0.952 | 0.743 | -0.17 | -0.22 | -47.62 | 10293 | -0.109 | 78.8 | 14.5 |
| `ctrl_pit_legacy_clock` | -32.68 | -3.26 | 0.952 | 0.743 | -0.16 | -0.20 | -46.83 | 10293 | -0.109 | 83.0 | 15.3 |
| `ctrl_fixed_same_close` | -36.70 | -3.75 | 0.990 | 0.712 | -0.21 | -0.27 | -50.61 | 10122 | -0.018 | 83.9 | 15.0 |

### Uncertainty, costs, and concentration

The interval is a week-block bootstrap of pooled PF. Every interval includes 1.0.

| Cell | Pooled PF | 95% CI | Gross PF | Avg cost % | Win rate % | Top 5% trades share of gross profit % | Top 10 tickers share % | PF excl. top 1% | PF excl. top 5% | Portfolio admitted |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `op_pit_next_open` | 1.023 | 0.933–1.131 | 1.087 | 0.190 | 47.5 | 32.1 | 12.4 | 0.919 | 0.695 | 1677 |
| `op_pit_legacy_clock` | 1.023 | 0.934–1.131 | 1.087 | 0.190 | 47.5 | 32.1 | 12.4 | 0.919 | 0.695 | 1823 |
| `op_pit_same_close` | 1.029 | 0.942–1.132 | 1.095 | 0.190 | 47.7 | 32.3 | 12.1 | 0.924 | 0.697 | 1760 |
| `op_fixed_next_open` | 1.043 | 0.937–1.166 | 1.108 | 0.185 | 48.0 | 31.4 | 16.2 | 0.942 | 0.716 | 1630 |
| `op_fixed_same_close` | 1.079 | 0.966–1.195 | 1.147 | 0.185 | 48.8 | 31.3 | 14.7 | 0.972 | 0.741 | 1734 |
| `ctrl_pit_next_open` | 0.961 | 0.858–1.086 | 1.085 | 0.330 | 47.2 | 35.0 | 12.3 | 0.851 | 0.625 | 1658 |
| `ctrl_pit_legacy_clock` | 0.961 | 0.858–1.086 | 1.085 | 0.330 | 47.2 | 35.0 | 12.3 | 0.851 | 0.625 | 1732 |
| `ctrl_fixed_same_close` | 0.993 | 0.892–1.099 | 1.125 | 0.329 | 47.7 | 33.9 | 13.9 | 0.883 | 0.656 | 1719 |

### Per era, `op_pit_next_open`

| Era | Last session | Trades | PF | Net return % | CAGR % | Sharpe | Sortino | Max DD % | Expectancy % | Exposure % | Turnover x/yr |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| late_bull | 2017-12-29 | 2291 | 1.091 | -7.07 | -2.42 | -0.12 | -0.16 | -21.98 | 0.236 | 79.8 | 14.5 |
| volatility_chop | 2019-12-31 | 1412 | 1.057 | -13.44 | -6.97 | -0.44 | -0.56 | -22.97 | 0.150 | 80.9 | 15.4 |
| crash_recovery | 2021-12-31 | 1595 | 1.012 | 10.53 | 5.14 | 0.38 | 0.51 | -21.66 | 0.044 | 76.9 | 15.0 |
| bear_rates | 2023-12-29 | 878 | 0.780 | -16.04 | -8.41 | -0.66 | -0.81 | -28.54 | -0.764 | 53.7 | 10.0 |
| recent_current | 2026-12-24 | 2575 | 1.054 | 4.50 | 1.49 | 0.17 | 0.27 | -21.75 | 0.180 | 84.4 | 15.7 |

### Per era, `ctrl_pit_next_open`

| Era | Last session | Trades | PF | Net return % | CAGR % | Sharpe | Sortino | Max DD % | Expectancy % | Exposure % | Turnover x/yr |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| late_bull | 2017-12-29 | 2434 | 1.115 | 24.32 | 7.55 | 0.69 | 0.95 | -13.57 | 0.241 | 82.4 | 14.1 |
| volatility_chop | 2019-12-31 | 1937 | 0.815 | -16.59 | -8.69 | -0.67 | -0.81 | -24.63 | -0.495 | 83.3 | 15.6 |
| crash_recovery | 2021-12-31 | 1721 | 1.117 | 16.37 | 7.88 | 0.54 | 0.68 | -18.52 | 0.350 | 80.7 | 15.0 |
| bear_rates | 2023-12-29 | 1282 | 0.743 | -22.29 | -11.90 | -1.06 | -1.12 | -27.92 | -0.836 | 55.1 | 10.6 |
| recent_current | 2026-12-24 | 2919 | 0.969 | -27.27 | -10.14 | -0.68 | -0.94 | -36.46 | -0.095 | 86.5 | 16.4 |

### Profit factor by era, all cells

| Era | `op_pit_next_open` | `op_pit_legacy_clock` | `op_pit_same_close` | `op_fixed_next_open` | `op_fixed_same_close` | `ctrl_pit_next_open` | `ctrl_pit_legacy_clock` | `ctrl_fixed_same_close` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| late_bull | 1.091 | 1.091 | 1.089 | 1.177 | 1.168 | 1.115 | 1.115 | 1.128 |
| volatility_chop | 1.057 | 1.057 | 1.048 | 0.996 | 1.063 | 0.815 | 0.815 | 0.927 |
| crash_recovery | 1.012 | 1.012 | 1.127 | 1.044 | 1.151 | 1.117 | 1.117 | 1.250 |
| bear_rates | 0.780 | 0.780 | 0.759 | 0.764 | 0.798 | 0.743 | 0.743 | 0.712 |
| recent_current | 1.054 | 1.054 | 1.013 | 1.093 | 1.095 | 0.969 | 0.969 | 0.934 |

### Regime-level performance

Regimes are tagged on the signal day. No bear trades occur because `SCAN_ALLOW_BEAR_REGIME=false`.

| Cell | Bull trades | Bull PF | Bull expectancy % | Chop trades | Chop PF | Chop expectancy % |
|---|---:|---:|---:|---:|---:|---:|
| `op_pit_next_open` | 7793 | 1.000 | -0.001 | 958 | 1.202 | 0.652 |
| `op_pit_legacy_clock` | 7794 | 1.000 | -0.001 | 958 | 1.202 | 0.652 |
| `op_pit_same_close` | 8074 | 1.018 | 0.053 | 976 | 1.119 | 0.384 |
| `op_fixed_next_open` | 6354 | 1.038 | 0.112 | 779 | 1.083 | 0.270 |
| `op_fixed_same_close` | 6523 | 1.085 | 0.247 | 787 | 1.028 | 0.088 |
| `ctrl_pit_next_open` | 8833 | 0.968 | -0.088 | 1460 | 0.926 | -0.234 |
| `ctrl_pit_legacy_clock` | 8833 | 0.968 | -0.088 | 1460 | 0.926 | -0.234 |
| `ctrl_fixed_same_close` | 8781 | 1.002 | 0.006 | 1341 | 0.943 | -0.176 |

## Clock isolation

The legacy variant is an in-memory copy of the current `_run_backtest_core`. It reads the next open on the signal day, books the position immediately with signal-day equity, and skips the last bar, as HEAD did. Exits and every other rule stay as in the current code. Production code was not modified.

The legacy cells also use the old aggregate-book ordering, which lets a same-session exit fund a next-open entry.

| Profile | Measure | `next_open_pending` | Legacy core, current aggregate ordering | Legacy core, legacy aggregate ordering |
|---|---|---:|---:|---:|
| operator_stack | PF mean | 0.9987 | 0.9989 | 0.9989 |
| operator_stack | Net return % | -21.98 | -21.98 | -33.13 |
| operator_stack | Max DD % | -36.03 | -36.03 | -46.47 |
| control_legacy | PF mean | 0.9519 | 0.9519 | 0.9519 |
| control_legacy | Net return % | -31.80 | -31.80 | -32.68 |
| control_legacy | Max DD % | -47.62 | -47.62 | -46.83 |

The core booking change has almost no effect on trade selection here. One extra legacy trade appeared in `operator_stack` and none in `control_legacy`. The small return differences on matched trades come from position sizing. The visible portfolio difference comes from aggregate-book ordering, and its sign varies by era, which reflects path dependence in a capacity-limited book.

## 2x2 membership and execution attribution

Run on `operator_stack`. Effects are the change from `fixed_watchlist` to `pit_membership` and from `same_close` to `next_open_pending`.

| Metric | Fixed, same_close | PIT, same_close | Fixed, next_open | PIT, next_open | Membership effect (same_close / next_open) | Execution effect (fixed / PIT) | Interaction |
|---|---:|---:|---:|---:|---|---|---:|
| PF mean | 1.055 | 1.007 | 1.015 | 0.999 | -0.048 / -0.016 | -0.040 / -0.009 | +0.032 |
| Worst-era PF | 0.798 | 0.759 | 0.764 | 0.780 | -0.039 / +0.017 | -0.035 / +0.021 | +0.056 |
| CAGR % | 0.80 | -1.38 | 0.47 | -2.06 | -2.18 / -2.52 | -0.33 / -0.67 | -0.34 |
| Sharpe | 0.13 | -0.02 | 0.10 | -0.07 | -0.15 / -0.18 | -0.02 / -0.05 | -0.03 |
| Max DD % | -30.04 | -41.98 | -32.06 | -36.03 | -11.95 / -3.96 | -2.03 / +5.96 | +7.99 |

Both corrections lower PF mean. The membership effect is confounded by the fixed-watchlist coverage gap described below. Within `op_pit_next_open`, trades in names absent from today's watchlist had PF 0.919 (1,956 trades), against 1.058 (6,795 trades) for current names. In `op_fixed_next_open`, 405 trades taken outside the ticker's membership period had PF 1.105.

## Trade-level differences

Trades are matched on era, ticker, and signal date. Deltas are A minus B.

| Comparison (A vs B) | Matched | Mean matched delta bps | Mean entry price delta bps | Matched PF A / B | Only A trades (PF) | Only B trades (PF) |
|---|---:|---:|---:|---|---|---|
| `op_pit_next_open` vs `op_pit_legacy_clock` | 8751 | 0.00 | 0.00 | 1.023 / 1.023 | 0 (—) | 1 (—) |
| `ctrl_pit_next_open` vs `ctrl_pit_legacy_clock` | 10293 | 0.00 | 0.00 | 0.961 / 0.961 | 0 (—) | 0 (—) |
| `op_pit_next_open` vs `op_pit_same_close` | 7733 | -0.93 | 5.14 | 1.047 / 1.051 | 1018 (0.869) | 1317 (0.919) |
| `op_fixed_next_open` vs `op_fixed_same_close` | 6382 | -7.03 | 6.13 | 1.088 / 1.115 | 751 (0.761) | 928 (0.880) |
| `op_pit_next_open` vs `op_fixed_next_open` | 4555 | -0.02 | 0.00 | 1.099 / 1.099 | 4196 (0.948) | 2578 (0.951) |
| `op_pit_same_close` vs `op_fixed_same_close` | 4714 | -0.03 | 0.00 | 1.118 / 1.118 | 4336 (0.946) | 2596 (1.013) |
| `ctrl_pit_next_open` vs `ctrl_fixed_same_close` | 3326 | 1.63 | -0.04 | 1.025 / 1.019 | 6967 (0.930) | 6796 (0.980) |

## Coverage

| Era | PIT tickers | PIT member-session coverage % | PIT eligible % | Fixed tickers | Fixed no data | Listed with us_all bars | Of which index members |
|---|---:|---:|---:|---:|---:|---:|---:|
| late_bull | 826 | 96.97 | 95.47 | 689 | 302 | 209 | 46 |
| volatility_chop | 763 | 98.60 | 97.94 | 689 | 230 | 169 | 32 |
| crash_recovery | 750 | 99.05 | 98.83 | 689 | 167 | 139 | 16 |
| bear_rates | 770 | 99.18 | 98.66 | 689 | 73 | 57 | 4 |
| recent_current | 825 | 99.52 | 99.08 | 689 | 0 | 0 | 0 |

`ResearchPriceSource._fixed_history` reads only `compact/eod` and `compact/eod_extra`. Many fixed-watchlist names were listed and have `us_all` bars, but those bars are not used. Earnings history was available for 480 of 689 current names and 10 of 512 historical-only names. Sector mappings were available for 534 and 1 respectively.

## Comparison with the September control artifact

`validation_artifacts/multi_era_backtest_schwab_only_control_legacy_aug_sp1500_full.json` used Schwab bars, 80-ticker chunks, and earlier code. This comparison is descriptive only.

| Era | Historical full PF | Historical PF on this sample | Rerun PF | Matched trades | Matched historical PF | Matched rerun PF |
|---|---:|---:|---:|---:|---:|---:|
| late_bull | 1.200 | 1.245 | 1.128 | 403 | 1.209 | 1.187 |
| volatility_chop | 1.071 | 1.016 | 0.927 | 212 | 1.043 | 1.037 |
| crash_recovery | 1.456 | 1.402 | 1.250 | 315 | 1.540 | 1.513 |
| bear_rates | 1.027 | 0.917 | 0.712 | 249 | 0.986 | 0.994 |
| recent_current | 1.009 | 0.970 | 0.934 | 485 | 0.858 | 0.820 |

Matched trades behave similarly, so most of the gap lies in which trades are selected. This run does not isolate the cause.

## Financial reference checks

| Suite | Result |
|---|---|
| `tests/test_wave3_financial_reference.py` | 8 passed |
| Wave 5 quant reference set | 34 passed, 2 warnings |
| `tests/test_next_open_clock.py`, `tests/test_omega2_temporal.py`, `tests/test_omega2_temporal_residual.py` | 91 passed |

The Wave 5 set now collects 34 tests against 33 previously, because `tests/test_no_lookahead.py` has one more test. The ledger and phase-1 quotes stored in `wave5_quant_reference.json` still match the current files.

## Evidence

All paths are under `validation_artifacts/omega2/experiments/`.

- `preregistration.json`, `sample.json`, `universe_population.json`
- `manifests/<cell>.json`, one per cell
- `config/operator_stack.json`, `config/control_legacy.json` (redacted)
- `cells/<cell>/` runner artifacts, chunks, and sidecars
- `small/`, `timing/`, `reference/`
- `fixed_watchlist_coverage_gap.json`, `historical_control_comparison.json`
- Harness: `omega2_experiments.py`, `omega2_campaign.py`, `omega2_analysis.py`

```powershell
python validation_artifacts/omega2/experiments/omega2_campaign.py preregister --skill <snapshot>/schwab_skill --root validation_artifacts/omega2/experiments
python validation_artifacts/omega2/experiments/omega2_campaign.py execute --skill <snapshot>/schwab_skill --root validation_artifacts/omega2/experiments
python validation_artifacts/omega2/experiments/omega2_analysis.py --skill <snapshot>/schwab_skill --root validation_artifacts/omega2/experiments
```

## Limitations

- The results cover a 45.9% sample. The full S&P 1500 was not run.
- The fixed-watchlist coverage gap confounds the membership attribution.
- Earnings and sector inputs are nearly absent for historical-only names.
- The aggregate portfolio admits only 16–24% of chunk trades, so return and drawdown are path-dependent and can disagree in sign with trade-level PF.
- Each 120-ticker chunk is an independent 10-position book with its own rank filter.
- Prices exclude dividends. Membership is partial operational history with 1,087 blank starts.
- `control_legacy` keeps the current `QUALITY_GATES_MODE=soft` and other current `.env` values, so it does not reproduce the historical control exactly.
- The full 2x2 was run only for `operator_stack`.
- Mark-to-market between entry and exit ignores the timing of partial exits.
- Other agents changed 46 source files, including `backtest.py`, after the snapshot. These results describe the frozen snapshot.

## Required next action

1. Extend the fixed-watchlist research price path to verified `us_all` history and rerun the fixed cells.
2. Provide point-in-time earnings and sector inputs for historical members.
3. Run the primary cell on the full universe with the final Omega II code before any comparison with the ledger.
4. Investigate the selection difference from the September control and the persistent weakness in `bear_rates`.
