# 08 Property-based quantitative verification

Date: 2026-12-28

## Status

Complete. The suite has 72 passing tests and no expected failures, and it runs in 48 seconds. The three defects that were previously pinned as `xfail(strict=True)` are fixed, and those marks are removed. No strategy threshold, plugin mode, or promotion floor changed. `signal_edge_ledger.json` still reports `plugin_live: regime_v2_only`.

## Suite

| File | Area | Tests |
|---|---|---:|
| `tests/test_omega2_properties.py` | Portfolio accounting and execution | 18 |
| `tests/test_omega2_prop_metrics.py` | Financial metrics | 23 |
| `tests/test_omega2_prop_temporal.py` | Temporal integrity | 14 |
| `tests/test_omega2_prop_missing.py` | Missing values, empty-era gates, forensic hard mode | 17 |

Every Hypothesis property uses seed `20261228`, no example database, and shrinking. Failures print the minimized case and a `@reproduce_failure` blob. Replay properties reuse the `replay` fixture from `tests/test_omega2_temporal.py` and the price frames from `tests/test_next_open_clock.py`. A probe reads the live cash, positions, and pending orders inside `_run_backtest_core` on every session.

Covered properties:

- **Accounting:** cash moves only on fills and exits, signals alone create no position, equity equals cash plus marked positions, duplicate inputs do not duplicate trades, and slot and exposure caps apply at the fill.
- **Execution:** fills use the next available session open, later prices and the same session's close do not change earlier state, pending orders are not trades, invalid prices create no position or exit, and replay is deterministic.
- **Metrics:** empty books have no profit factor, all-losing books keep 0, missing values stay null through serialization, drawdown matches peak-to-trough, and weights reconcile to their stated denominator.
- **Temporal:** appended bars do not change earlier decisions, as-of membership excludes future constituents, and forensic, PIT, SEC, and earnings inputs respect availability dates.
- **Missing data:** empty eras have no profit factor, gates over eras fail closed when one era is empty, missing returns, telemetry, bars, and broker fields stay null, and forensic hard mode rejects candidates without a point-in-time snapshot.

## Defects fixed

| ID | Location | Counterexample | Fix |
|---|---|---|---|
| P1 | `backtest.py` exit and liquidation | Held at 100, close 0.0 exits at 0.0 | Skip unusable closes; liquidate at the last valid close |
| P2 | `backtest.py` volume | Volume `inf` raises `OverflowError` | Treat non-finite volume as missing |
| P3 | `backtest._simulate_portfolio_equity` | `net_return` NaN gives NaN equity | Skip non-finite returns |
| P4 | `core/portfolio_analytics._trade_return` | +5%, -1% gives PF 0.05 | Use the field's declared unit |
| P5 | `core/trading_os/metrics.py` | One flat trade raises `ZeroDivisionError` | Return `None` |
| P6 | `core/trading_os/metrics.py` | +300%, -50% gives PF 0.06 | One unit per book, also in `regime_split` |
| P7 | Four return-based drawdown helpers | [-10%, 0%] gives drawdown 0 | Start the peak at initial capital |
| P8 | `core/backtest_study.screen_utility` | Deeper negative drawdown is not penalized | Compare magnitudes |
| P9 | `normalize_weights`, `_weights_from_state` | 50% and 1% positions become 33% and 67% | One unit per map; use market value / equity |
| P10 | `_position_weights_pct` | 0.78% position stressed as 78% | Infer the unit from market value / equity |
| P11 | `PortfolioProvider.normalize_account` | Cash 0.0 becomes `None` | Fall back only when missing |

P7 covers `backtest._max_drawdown`, `scoring_metrics.portfolio_curve_by_date`, `setup_rule_search._max_drawdown`, and `portfolio_analytics_service._synthetic_equity_curve`. P9 also corrects `sleeve_weights.vol_target_weights`.

## Follow-up fixes

| ID | Location | Change |
|---|---|---|
| O1 | `webapp/_shared.py` `build_portfolio_risk_analytics` | Missing `day_pl`, `market_value`, and `weight_pct` stay `None`. `day_pl_total` is `None` when no position reports a value. |
| O2 | `scripts/run_multi_era_backtest_schwab_only.py` `_aggregate_era` | An empty era stores `profit_factor_net=None` and `sample_status="empty"`. |
| O3 | `core/alex_strategy.py` `_summarize` | An empty or all-flat book reports profit factor `None`. All-losing books still report 0. |
| M1 | `backtest._build_telemetry_payload` | Missing telemetry values are `None`. |
| M2 | `backtest._build_ohlc_path` | Missing bar values are `None`. `replay_exit_overlay._path_to_df` and `_first_n_drawdown` handle them. |
| M3 | Trade returns | `_simulate_portfolio_equity`, `_aggregate_era`, and `phase2_common.load_trades` skip a missing `net_return`. Chunk projection keeps it `None`. |
| M4 | `scripts/validate_pf_robustness.py` | Missing profit factor stays `None`, and `_strategy_gates` fails with `pf_unavailable`. |
| M5 | `normalize_schwab_position` | Missing market value, day P/L, average cost, and last price stay `None`. `panels/portfolio.js` shows a dash. |
| M6 | `execution.py` and `webapp/main.py` `_build_standard_telemetry` | Missing or non-finite live-order telemetry is `None`. Order placement, guardrails, and approval are unchanged. |
| F1 | `backtest.py` forensic filter | In `hard` mode, a candidate without a point-in-time snapshot is rejected and counted in `diagnostics.forensic_pit_unavailable_rejected`. Shadow and soft modes are unchanged. |

No backend code reads the fields inside the live-order `telemetry` payload. Callers store or return the order result as a whole, so none needed a change.

## Empty-era gates

Gates that aggregate eras now fail closed when an era has no trades or no profit factor. Older artifacts that stored `0.0` for a zero-trade era are treated the same way.

- `run_alex_multi_era_backtest._gate_summary`, `compare_exit_grace_smoke._summarise`, and `run_legacy_universe_sweep._summarize_artifact` report `sample_status="insufficient_sample"` and a null mean.
- `phase1_overlay_sweep._summarise_per_era` lists `unmeasured_eras` and fails `passes_guardrails`.
- `phase2_edge_audit` returns `halt_insufficient_data` when an era that was run produced no trades.
- `core/artifact_registry.py` records `empty_eras` and adds an `empty eras` promotion blocker.
- `validate_pf_robustness`, `optimize_strategy_loop`, `rank_optimization_candidates`, and `prediction_market_experiment` no longer average a missing window profit factor as 0.

## Evidence

- `python -m pytest -q tests/test_omega2_properties.py tests/test_omega2_prop_metrics.py tests/test_omega2_prop_temporal.py tests/test_omega2_prop_missing.py`: 72 passed in 47.6s. Log: `validation_artifacts/omega2/08_properties_pytest.log`.
- Related backtest, portfolio, multi-era, gate, and omega2 tests across 69 files: 871 passed, 1 skipped. Log: `validation_artifacts/omega2/08_properties_regression.log`.
- Execution, approval, and onboarding tests after M6, together with `tests/test_omega2_prop_missing.py`: 550 passed. Log: `validation_artifacts/omega2/08_telemetry_regression.log`.
- `python -m ruff check` passed on all changed Python files.
- On `https://127.0.0.1:8182/`, a portfolio row with null fields rendered dashes for last, market value, weight, day P/L, and total P/L.
- Machine-readable results: `validation_artifacts/omega2/properties.json`.

## Limitations

- Most replay properties stub the Stage 2 and VCP gates. One property uses the real Stage 2 path, and indicators are checked on the real functions.
- Replay properties use short windows and 4 to 12 examples each to stay inside the time budget.
- `validate_all.py` and `validate_backtest.py` were not run because they can rewrite stored artifacts.
- `tests/test_omega2_performance.py` was excluded from the regression run because `psutil` is not installed in the virtual environment.
- `app.js` still reads `day_pl_total` and `day_pl` with `Number()`, which turns null into 0. That file was out of scope.
- Order results stored before M6 still hold the old zero-filled telemetry.
- `_simulate_portfolio_equity` does not deduplicate rows, because legacy chunks can lack tickers. An all-flat replay still reports profit factor `"inf"`.
- The running dashboard process still serves the previous Python code until it is restarted.

## Required next action

1. Restart the local dashboard and review the Portfolio and Risk tabs, since P4, P9, P10, O1, and M5 change previously mis-scaled or zero-filled values.
2. Have the `app.js` owner treat a null day P/L as unavailable.
3. Before running a replay with `FORENSIC_FILTER_MODE=hard`, confirm point-in-time forensic coverage. Names without coverage are now rejected.
