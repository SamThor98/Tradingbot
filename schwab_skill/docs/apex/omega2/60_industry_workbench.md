# 60 — Industry strategy workbench

Date: 2026-12-29. Status: **RESEARCH ENGINE ONLY / RED-TEAM CORRECTION / NO UI INTEGRATION / NO PROMOTION**.

Branch `dot/cio-evidence-readiness-20261229`. Owned files only:

- `core/industry_study.py`
- `tests/test_industry_study.py`
- `docs/apex/omega2/60_industry_workbench.md`

Existing production backtest, research desk, shared UI, routes, red-team tests, source adapter, and service mapper were not edited. Concurrent agents own those surfaces. No order, Schwab, `.env`, OAuth, plugin-mode, ledger, phase-1, scanner, scoring, exit, or quality-gate change. Dashboard `https://127.0.0.1:8182/` was not restarted.

Ledger quote, unchanged: `signal_edge_ledger.json` reports `plugin_live: regime_v2_only`. Phase-1 `control_legacy` PF mean **1.089** / worst era **0.903** remains the documented same-close measurement. This study is not a trading book and is not a profitability claim.

## Backup before edit

Owned bytes were copied to `%TEMP%\industry_engine_redteam_backup_20261230T022402Z` and SHA-256 verified before any edit:

| File | Pre-edit SHA-256 | Bytes |
|---|---|---|
| `core/industry_study.py` | `755f79d1ad8d47eaaf2076595ce3e210764292ba86354b42f9052af855f62dce` | 29840 |
| `tests/test_industry_study.py` | `773e6c1f99c072c3e5577c40d843c5ec835641f03c0dcc25d37c4466c5966db5` | 14248 |
| `docs/apex/omega2/60_industry_workbench.md` | `596b4ba4777d5fde7a216df7261a3a9826b6b45b2b20147f4bf3f46857e203d9` | 6201 |

## Reference and data choice

The public CIO Brain site requires sign-in for the workspace. This pass follows the assigned workbench rules and the operator correction that the observed CIO Brain industry reference leaves terminal positions open. The engine uses a monthly dataset, price momentum or acceleration, lookback and skip, trading cost bps, annual borrow bps, time range, monthly rebalance, equal-weight top and bottom quintile at 50% gross each, costs on traded notional including drift, no assumed market impact or locate, and no lookahead.

Local cached sector ETF daily bars exist at `data/eodhd/compact/eod_extra/{XLB,XLC,XLE,XLF,XLI,XLK,XLP,XLRE,XLU,XLV,XLY}.parquet`. The loader converts the explicit `close` series to month-end returns and labels the source **ETF proxy** with `price_field=close` and `price_basis=split_adjusted_close`. Compact `close` is split-adjusted price, not dividend total return. The loader does not switch to `adjusted_close` when both columns exist, and it fail-closes if `close` is absent. Measured local sector ETF `close` currently equals `adjusted_close` on all 11 tickers. That panel is not a Fama-French 49 industry dataset.

Measured local load on 2026-12-29: 11 tickers, 1,953 monthly rows, 2011-01-31 through 2026-11-30. December 2026 was dropped as an incomplete trailing month because the last bar is 2026-12-29. XLRE monthly returns start 2015-11-30. XLC monthly returns start 2018-07-31. A diagnostic 12-1 run from 2019-01-31 completed 95 holding months with `promotion=false` and `profitability_claim=false`. Measured open-book ending net equity was 1.0346231341924392, CAGR net 0.004308696552975055, max drawdown net 0.1781343714421617. Terminal open gross was 1.024326995656837. Estimated liquidation cost 0.001024326995656837 was **not** charged. After-estimated-close net equity 1.0335633417857548 is a separate diagnostic. That diagnostic is not an edge finding.

Kenneth French Data Library industry files are public to download, but the library forbids redistribution, including in distributed software. This engine does not download or bundle those files. An operator may still feed a lawfully held monthly CSV through the transparent `date,group,return` contract.

## Engine rules

Formation at month-end `t` uses only returns whose month-end is `<= t` and whose optional `publication_known` / `known_as_of` / `publication_date` is `<= t`. The book then earns calendar month `t+1`. That is the no-lookahead lag.

- **Dates:** accept `YYYY-MM`, exact `YYYY-MM-DD`, or a full ISO datetime. Trailing junk such as `2020-01-31xyz` fail-closes as `malformed_date`.
- **Calendar pairing:** holding date must be `add_months(formation, 1)`. A globally missing month fail-closes as `missing_month`. The engine does not pair formation `t` with the next available later month.
- **Momentum:** compound return over `lookback` months ending `skip` months before formation.
- **Acceleration:** current momentum minus the immediately preceding window of the same length.
- **Quintiles:** `k = eligible_count // 5`. Long the top `k` and short the bottom `k`, equal weight, `+0.50` and `-0.50` gross. Ties break by group name.
- **Warmup:** months before the first feasible quintile stay out of the performance window.
- **Insufficient groups after trading start:** hold cash. Flattening the prior book still counts as traded notional.
- **Missing selected holding return:** fail closed. No imputation and no silent reweight.
- **Duplicates, malformed dates/returns, missing required CSV fields:** fail closed. In-memory `PanelRow` lists use the same duplicate `(month_end, group)` rule as CSV parse.
- **Unknown extra CSV columns:** ignored.
- **Sparse group-months:** the group is ineligible for that formation; other groups may continue if quintiles still form. A month absent for every group is a global gap and fail-closes.
- **Costs:** `turnover * trading_cost_bps / 10000`, where turnover is `sum |target - drifted|`. Drifted weights use holding-month returns and the gross NAV factor. Borrow is `short_gross * annual_borrow_bps / 10000 / 12`. No impact or locate model.
- **Terminal book:** positions stay open after the last holding month. Baseline `ending_equity_net` is the open-book curve. The summary exposes `terminal_open_gross`, `terminal_estimated_liquidation_turnover`, `terminal_estimated_liquidation_cost`, `terminal_liquidation_charged=false`, and optional `ending_equity_net_after_estimated_close`. The estimated close is not applied to the baseline and is not a profitability claim.

CSV returns are decimals, not percents. Incomplete trailing ETF months are dropped when the last bar is before that month's last weekday.

## Red-team conflict: terminal flatten

`tests/test_driver_studies_redteam.py::test_industry_terminal_book_charges_flatten_turnover` and report `65_driver_studies_redteam.md` RT-07 require a charged terminal flatten or a `flatten_terminal` record. The observed CIO Brain industry reference leaves terminal positions open. This engine keeps that open-book baseline, reports estimated liquidation separately, and does not silently rewrite the curve to manufacture a flatten charge.

Red-team owners should treat RT-07 as a contract conflict, not as an unimplemented flatten. Mid-sample cash months still charge flatten turnover. Terminal liquidation remains uncharged unless a later signed contract changes the baseline.

## UI contract for later integration

`core.industry_study.ui_contract()` is the integration seam. Do not wire it until the research-desk owners are ready.

Controls:

| Control | Values |
|---|---|
| Monthly dataset | `csv` or `local_sector_etf_proxy` |
| Signal | `momentum` or `acceleration` |
| Lookback | integer months `>= 1` |
| Skip | integer months `>= 0` |
| Trading cost | bps `>= 0` |
| Annual borrow | bps `>= 0` |
| Time range | start/end month |

Result display must keep `ok`, `status`, `reason`, `source.label`, `source.etf_proxy`, monthly `holding_date`, `weights`, `turnover`, `gross_return`, `net_return`, `summary.cagr_net`, `summary.max_drawdown_net`, terminal open/liquidation fields, and `caveats`. Null metrics stay Unknown. Fail-closed reasons stay verbatim. The screen must show research-only, promotion false, and no profitability claim. ETF proxy must be labeled when `source.etf_proxy` is true. Terminal positions stay open in the baseline curve.

Suggested later route, not implemented here: read-only `GET` that returns `ApiResponse` wrapping `run_industry_study(...)`. No order ticket, no plugin mode write, no live data fetch.

## Export

`export_result_json(result, path)` writes dates, weights, turnover, gross/net returns, CAGR, drawdown, source, terminal open/liquidation fields, and caveats. Every export forces `promotion=false` and `profitability_claim=false`.

## Validation

From `schwab_skill/`:

```text
python -m ruff check core/industry_study.py tests/test_industry_study.py
python -m ruff format --check core/industry_study.py tests/test_industry_study.py
python -m pytest -q --noconftest --override-ini addopts= -p no:cacheprovider tests/test_industry_study.py
python -m pytest -q --noconftest --override-ini addopts= -p no:cacheprovider tests/test_driver_studies_redteam.py::test_industry_malformed_date_suffix_fails_closed tests/test_driver_studies_redteam.py::test_industry_global_missing_month_does_not_pair_t_with_t_plus_2 tests/test_driver_studies_redteam.py::test_industry_in_memory_duplicate_month_group_fails_closed tests/test_driver_studies_redteam.py::test_industry_etf_loader_does_not_silently_switch_to_adjusted_close tests/test_driver_studies_redteam.py::test_industry_terminal_book_charges_flatten_turnover tests/test_driver_studies_redteam.py::test_industry_skip_uses_prior_calendar_month tests/test_driver_studies_redteam.py::test_industry_cash_flatten_charges_turnover
```

Pre-edit red-team industry defects reproduced: malformed date suffix accepted, February formation held April after a global March gap, in-memory duplicate January A still returned `ok`, ETF loader used `adjusted_close` and returned 0.0 instead of +100% close return, and the terminal book stayed open.

This pass: Ruff check passed. Ruff format check passed. Owned pytest: **18 passed**. Assigned red-team corrections: malformed suffix, global missing month, in-memory duplicate, and close-basis loader **passed**. Skip ranking and cash-flatten turnover **passed**. Terminal flatten red-team test **failed** because the open-book baseline was preserved. Full `validate_all` was not run.

## Limitations

- No Research UI, route, or dashboard restart in this pass.
- ETF proxy coverage is 11 sector SPDRs, with XLRE from 2015-10 and XLC from 2018-06. It is not industry-neutral stock membership.
- French official industry files were not loaded.
- Equal-weight eligible-group return is descriptive only.
- A completed diagnostic curve is not evidence of edge, promotion, or live readiness.
- RT-07 remains open as a documented contract conflict with the red-team flatten assertion.

## Next action

Red-team owners should re-read the terminal-open CIO Brain baseline and decide whether RT-07 stays a required flatten. Research-desk owners can bind `ui_contract()` after their current UI work lands. Keep the study isolated until that integration is separately authorized. Do not promote.
