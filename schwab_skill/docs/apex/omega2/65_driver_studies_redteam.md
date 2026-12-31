# 65 — Driver studies independent red team

Date: 2026-12-29. Status: **NOT READY / MATERIAL DEFECTS REPRODUCED / NO PROMOTION**.

Branch `dot/cio-evidence-readiness-20261229`. Uncommitted. This pass owned only:

- `tests/test_driver_studies_redteam.py`
- `docs/apex/omega2/65_driver_studies_redteam.md`

Engine, source, service, nav, route, and UI files were read and not edited. Dashboard `https://127.0.0.1:8182/` was not restarted. No TestClient, dotenv, Schwab, orders, paid APIs, ledger, phase-gate, scanner, scoring, backtest, exit, or quality-gate change.

Ledger quote, unchanged: `signal_edge_ledger.json` reports `plugin_live: regime_v2_only`. Phase-1 `control_legacy` PF mean **1.089** / worst era **0.903** remains the documented same-close measurement. This pass does not score a trading book and does not claim alpha.

Reports reviewed as they appeared: `59_driver_studies_backend.md`, `60_industry_workbench.md`, `61_driver_studies_ui.md`, `62_driver_studies_sources.md`, `63_driver_studies_navigation.md`, `64_driver_studies_integration.md`. Report 64 landed after the first test run. Its service mapper fail-closes calendar gaps and excludes a flagged incomplete trailing month. Those mitigations do not repair the engine, the Friday/weekend incomplete flag, or the date-suffix hole.

## Readiness decision

The Driver Studies / Industry research engine is **not ready** for operator reliance or tenant exposure. Same-period coefficient recovery, `as_of` future exclusion, skip ranking, cash-flatten turnover, source-adapter tenant fail-closed, USO/WTI labeling, and tenant unavailable helpers held on toy data. Chronology, monthly pairing, date strictness, path isolation, and price-basis handling did not.

## Verification

From `schwab_skill/`:

```text
python -m ruff check tests/test_driver_studies_redteam.py
python -m ruff format --check tests/test_driver_studies_redteam.py
python -m pytest -q --override-ini addopts= -p no:cacheprovider tests/test_driver_studies_redteam.py
```

Ruff check passed. Ruff format check passed. Pytest: **10 passed, 17 failed**. Failures are required-contract counterexamples, not retune targets.

## Checks that held

- Inclusive `as_of` drops later bars. Mutating a post-cutoff stock value does not change the fitted exposure. Caveats refuse causal and alpha claims.
- Hand linear toy: stock percent = 0.5 × driver percent recovers `exposure_per_1pct=0.5` with CI on the same scale. Decimal and percent return units match after the documented ×100 conversion. Close series that follow the driver 1-for-1 recover exposure 1.0.
- `error_reduction` reconstructs from the two holdout RMSEs after the engine’s 8-digit rounding. Service mapping sets coefficient `unit="pct"` and holdout `improvement_unit="fraction"`, which matches the UI percent-point / fraction display path for price-like drivers.
- Industry skip=1 uses the prior calendar month. After trading starts, a cash month charges flatten turnover 1.0 at 10 bp.
- Mixed close stock versus return driver fail-closes as `return_date_mismatch`. Yield-level versus close stock keeps `stock_percent_per_1_native_driver_unit`.
- `core.driver_study_sources` tenant default fail-closes with `tenant_scope_required` and empty dates. Path-like tickers are rejected. USO stays missing. Local ticker WTI is rejected.
- Tenant helper envelopes expose no operator artifacts. Tenant routes call those helpers and do not call `build_driver_study_payload`.

## Findings

### RT-01 — P0 — close returns splice across a missing session

`_align_three` inner-joins closes, then `_to_study_moves` builds returns from successive **matched** closes.

Toy: driver +1% every session; stock +1% except Thursday 2020-01-09 +10%. Drop Thursday on the driver only. Correct Friday one-day returns stay +1% / +1%, so exposure stays near 1. Observed gapped exposure **10.0**. `n_gap_returns` stayed **0** because Wednesday-to-Friday is 2 calendar days and the daily gap limit is 4.

Required fix: compute each series’ session returns on its own calendar first, then inner-join returns. Drop a return whose prior session is missing. Count a gap when the prior matched session is not the previous trading session.

Repro: `test_missing_driver_session_must_not_splice_close_returns`

### RT-02 — P0 — holdout lag is previous matched row, not previous session

Toy: driver shock on day index 20, stock shock on day index 21. Full-sample lagged driver beta **0.9399**. After dropping only the driver shock date, beta becomes **-0.4531**. The engine treated the previous remaining row as lag-1.

Required fix: lag by the previous session date. If that session is missing, drop the holdout row. Do not relabel an earlier matched row as lag-1.

Repro: `test_holdout_lag_is_previous_session_not_previous_matched_row`

### RT-03 — P0 — weekly resample of daily returns takes Friday’s return, not the compound week

Toy: Monday +1%, Tuesday–Friday 0. Compound weekly return is +1%. `_weekly_last` keeps Friday’s 0. Observed weekly study status **unknown** (rank-deficient zero driver).

Required fix: if `value_kind` is `return` or `change`, compound or sum the week. Use last observation only for close/level series. Report 64’s operator path loads closes, so this defect hits return-kind callers rather than that close resample.

Repro: `test_weekly_resample_of_daily_returns_must_compound`

### RT-04 — P1 — mid-week `as_of` leaves an unlabeled partial week

`as_of=2020-05-13` is a Wednesday. Weekly `sample_end` is that Wednesday. No caveat says the last week is partial.

Required fix: exclude the incomplete last ISO week, or keep it and set an explicit partial-week flag and caveat.

Repro: `test_partial_week_as_of_wednesday_is_labeled_or_excluded`

### RT-05 — P0 — malformed date suffixes are accepted

`run_driver_study` accepted driver date `2020-03-06 extra` and returned `ok`. `parse_monthly_rows` accepted `2020-01-31xyz`. Service `_as_of_date` uses `text[:10]`, so `2020-02-28 extra` is not `invalid`.

Required fix: accept only exact `YYYY-MM-DD` or a full ISO datetime. Reject trailing junk.

Repro: `test_malformed_date_suffix_is_invalid`, `test_industry_malformed_date_suffix_fails_closed`, `test_service_as_of_suffix_is_invalid`

### RT-06 — P0 — industry engine pairs formation t with the next available month, not calendar t+1

Panel months: 2020-01-31, 2020-02-29, 2020-04-30, 2020-05-31. March is absent for every group. Observed February formation held **2020-04-30** and earned April’s +50% / −50% book (`gross_return=0.50`).

Report 64’s service mapper fail-closes calendar gaps on the operator industry route. Direct `run_industry_study` callers still compress the hole.

Required fix: holding date must be `add_months(formation, 1)`. A missing calendar month is cash or fail-closed, never a silent t+2 hold.

Repro: `test_industry_global_missing_month_does_not_pair_t_with_t_plus_2`

### RT-07 — P1 — terminal book is not flattened

Last holding month stays long A / short E. Drift turnover is charged; the closing trade is not. Report 60 says flattening counts as traded notional.

Required fix: after the last holding month, charge flatten turnover on the drifted book, or emit a terminal flatten record.

Repro: `test_industry_terminal_book_charges_flatten_turnover`

### RT-08 — P1 — in-memory duplicate month/group silently overwrites

CSV parse fail-closes duplicates. `run_industry_study` on `PanelRow` lists does not. A second January A return of −0.99 flipped the long/short book and still returned `ok`.

Required fix: reject duplicate `(month_end, group)` inside `run_industry_study`.

Repro: `test_industry_in_memory_duplicate_month_group_fails_closed`

### RT-09 — P0 — industry ETF loader silently prefers `adjusted_close`

Toy parquet: `close` 10 → 20, `adjusted_close` 10 → 10. Observed monthly return **0.0**. Driver-study and source-adapter defaults use `close` (split-adjusted price, not distributions).

Required fix: use `close` for the price-proxy panel, or label a distinct total-return basis. Do not switch fields silently.

Repro: `test_industry_etf_loader_does_not_silently_switch_to_adjusted_close`

### RT-10 — P0 — monthly incomplete flag uses calendar month-end, not last weekday

2020-02-28 is a Friday and the last weekday of February 2020. Calendar month-end is Saturday 2020-02-29. Source adapter set `incomplete_trailing_month=true` on that complete Friday month. `panel_rows` omitted the flag and still emitted `return=0.10`. Service mapping then excluded February for all 11 sector ETFs (`excluded_incomplete=11`).

Required fix: a trailing month is incomplete only when the last session is before that month’s last weekday. Copy the flag onto `panel_rows`. Do not emit a finished monthly return for a truly incomplete month.

Repro: `test_sources_complete_friday_month_is_not_flagged_incomplete`, `test_sources_incomplete_trailing_month_is_flagged_on_panel_rows`, `test_service_keeps_complete_friday_month_when_calendar_end_is_weekend`

### RT-11 — P0 — `load_cached_close_series` path escape

Ticker `../eod/SPY` loaded `eod/SPY.parquet` through `eod_extra`. Ticker `../../RT_ESCAPE_OUTSIDE` loaded a parquet **outside** the injected compact dir and returned close 7.77. The helper has no allowlist and no `resolve().relative_to(compact_dir)` check. Default `compact_dir` is the operator repo cache.

The vetted source adapter rejects path-like tickers. Report 59 still documents `load_cached_close_series` as the local loader.

Required fix: allowlist the ticker, reject `..` / separators, resolve the path, and require it to stay inside the injected compact dir. Tenant callers must not use this helper.

Repro: `test_cached_close_loader_rejects_path_escape`, `test_cached_close_loader_has_no_tenant_scope_gate`

### RT-12 — P2 — duplicate batch tickers collapse and still report `ok`

Batch `["SPY","SPY","spy"]` returned `requested_count=3`, `loaded=1`, `status=ok`.

Required fix: reject or de-duplicate with an explicit `duplicate_tickers` field, and do not report full `ok` for a collapsed request.

Repro: `test_duplicate_batch_tickers_do_not_inflate_loaded_ok`

## Exact owner fixes

| Owner | File | Fix |
|---|---|---|
| Driver engine | `core/driver_studies.py` | Session-first returns; session lag; compound weekly returns; partial-week rule; strict dates; gap count on missing sessions |
| Industry engine | `core/industry_study.py` | Calendar t+1 hold; duplicate fail-closed; terminal flatten; strict dates; `close` basis |
| Source adapter | `core/driver_study_sources.py` | Last-weekday incomplete rule; flag `panel_rows`; duplicate-ticker handling |
| Legacy loader | `core/driver_studies.py` `load_cached_close_series` | Allowlist and path confinement, or retire in favor of the source adapter |
| Service | `core/driver_study_service.py` | Strict `as_of`; inherits RT-10 until the adapter flag is fixed. Keep the calendar-gap fail-close. |
| UI | `webapp/static/modules/driverStudies.js` | No coefficient-unit defect found for service-mapped price drivers. Keep yield native units labeled if that series is ever wired |

After those fixes, rerun `tests/test_driver_studies_redteam.py`. All 27 tests must pass before this engine is treated as research-ready. Plugin LIVE stays `regime_v2_only`.

## Limitations

- Live 8182 was not opened. HTTPX is unavailable in this interpreter, so routes were not exercised through TestClient.
- Toy panels are synthetic. Report 64 quotes a local compact-cache smoke; this pass did not recompute those figures and does not treat them as edge.
- Report 64’s `as_of=2026-12-29` smoke does not land on a Friday whose calendar month-end is a weekend, so RT-10 can hide on that date.
- Passing coefficient recovery is descriptive association, not tradable edge.

## Required next action

Engine, source, and service owners should apply the table above and leave this red-team file as the regression lock. Do not promote. Do not treat XLE as crude. Do not restart 8182 from this pass.
