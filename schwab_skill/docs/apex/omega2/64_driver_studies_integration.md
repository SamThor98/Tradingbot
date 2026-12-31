# 64 — Driver studies last-mile integration

Date: 2026-12-29. Status: **REPAIRED LOCALLY / NOT PROMOTED / LIVE 8182 UNVERIFIED**.

Branch `dot/cio-evidence-readiness-20261229`. Uncommitted. Existing dirty work was preserved. No checkout, commit, stash, reset, or push. Dashboard `https://127.0.0.1:8182/` was not restarted.

Ledger quote, unchanged: `signal_edge_ledger.json` reports `plugin_live: regime_v2_only`. `phase1_progress_signal_gate.json` still ranks measured `control_legacy` at PF mean **1.089** / worst era **0.903**. Empty books are not a profit factor. This pass does not score a trading book.

## Owned files

This repair owned:

- `core/driver_study_service.py`
- `tests/test_driver_study_service.py`
- this report

Backup of the pre-repair files, hashes verified:

`%TEMP%\driver_studies_source_service_repair_20261230T022446Z`

| File | Pre-edit SHA-256 | Bytes |
|---|---|---|
| `core/driver_study_service.py` | `046351462abc1bf6f4280577bbc551bacdf032fea9d8bd7141298c7b953012e1` | 34609 |
| `tests/test_driver_study_service.py` | `92ea9f70c9816e9749b814852c8fe17c6e8500c15d20e86f566acfeb27ffe53f` | 12454 |
| this report | `8cfad8acde2dfac90786ac5883e95ece44b4481a1f7d71a2c15edc45167c3e83` | 6634 |

Not edited in this pass: routes, UI, nav, `core/driver_studies.py`, `core/industry_study.py`, scanner, scoring, backtest, exits, quality gates, `.env`, ledgers.

## Contract

Operator assembly still reads the vetted adapter with injected `compact_dir`. Tenant helpers return `unavailable`, `authorized: false`, empty exposures, and zero private artifacts. No operator compact read on the tenant path.

Operator industry assembly accepts only `local_sector_etf_proxy`, bounded lookback 1–36, skip 0–12, trading bps 0–200, borrow bps 0–500, and `from`/`through` months. CSV, paths, and uploads are rejected.

`as_of` now uses the adapter’s strict ISO parser. `2020-02-28 extra` is `invalid` and does not load bars.

Engine `run_driver_study` is one stock and one driver. Each selected name is a separate run against common SPY control. UI rows carry ticker/name/role, `coefficient` from `exposure_per_1pct` (stock percent per 1% driver move), `ci_low`/`ci_high`, `partial_r2` as a decimal fraction, holdout fields, and the **full** rolling series. Per-stock sample dates and counts stay on the row. No common period is fabricated.

USO is absent from the local compact cache. The measured driver is XLE, labeled an energy-equity proxy, not WTI spot. Local ticker WTI is not used.

Intended default cohort COP/EOG/CVX/VLO/DAL is fixed and not PIT. COP, EOG, VLO, and DAL remain off the adapter allowlist; local files are not treated as available measurements. The payload records those gaps and measures the labeled allowlisted alternative **CVX/XOM/CAT/GE/WMT**. That selected cohort is not PIT and not oil spot. CAT, GE, and WMT are included so the measured set is not only energy producers.

Industry mapping uses adapter monthly `points`, skips the first null return, requires consecutive calendar months, excludes the incomplete trailing month, and fail-closes on a missing realized month instead of compressing dates. A complete Friday month whose calendar end is a weekend stays in the panel. Result metrics are the engine net equity curve and summary. `promotion` and `profitability_claim` stay false.

Cold compute is bounded: cohort cap 5, 45-second budget, remaining names stay unmeasured if the budget is hit. Daily/monthly source bounds fail closed rather than silently dropping history. Rolling windows are exported in full.

## Local cache smoke, as_of 2026-12-29

Read-only compact cache. No network.

Inventory: allowlist 68, present 62, missing 6. USO absent. XLE present.

| Run | Status | Runtime | Measured names | n | Sample |
|---|---|---:|---|---:|---|
| daily | ok | 8.974 s | CVX, XOM, CAT, GE, WMT | 4016 / 4016 / 4016 / 4016 / 4016 | 2011-01-04 to 2026-12-29 |
| weekly | ok | 2.945 s | CVX, XOM, CAT, GE, WMT | 833 each | 2011-01-14 to 2026-12-24 |
| industry 12-1 | ok | 2.293 s | 11 sector ETFs | 178 holding months | 2012-02-29 to 2026-11-30 |

Daily same-period XLE association, stock percent per 1% driver move:

| Ticker | exposure_per_1pct | partial R² | rolling n | holdout error reduction |
|---|---:|---:|---:|---:|
| CVX | 0.86781977 | 0.71944114 | 3957 | -0.00054987 |
| XOM | 0.85466191 | 0.72708809 | 3957 | 0.00003641 |
| CAT | 0.29710577 | 0.08061536 | 3957 | 0.00068747 |
| GE | 0.19740896 | 0.02798992 | 3957 | 0.00028359 |
| WMT | -0.06658886 | 0.00602133 | 3957 | 0.00127932 |

Energy names remain strongly associated with XLE. CAT/GE/WMT show smaller or opposite associations. Lagged holdout error reduction is essentially zero. That is not tradable alpha and not oil-spot sensitivity. Daily rolling n 3957 equals 4016 − 60 + 1, so the full rolling series was exported.

Industry mapping: consecutive monthly rows through November 2026, 11 incomplete December 2026 exclusions, no calendar gaps. Engine summary: ending net equity 0.8834003081789282, CAGR net -0.008323157723829855, max drawdown net 0.2071862406766294. Research only. Not a profitability claim.

`as_of="2026-12-29 extra"` returned `invalid`. Tenant helper exposed no `eodhd` or `CVX`.

## Validation

From `schwab_skill/`:

- `python -m ruff check core/driver_study_service.py tests/test_driver_study_service.py` — pass
- `python -m ruff format --check` on those two files — pass
- `python -m pytest -q --override-ini addopts= -p no:cacheprovider tests/test_driver_study_sources.py tests/test_driver_study_service.py` plus assigned red-team cases — **37 passed**

Assigned red-team cases that now pass:

- `test_service_keeps_complete_friday_month_when_calendar_end_is_weekend`
- `test_service_as_of_suffix_is_invalid`

Both installed Pythons lack `httpx`. Route tests call handlers directly. No live app startup. `validate_all.py` was not run.

## Limitations

- COP/EOG/VLO/DAL remain off the source-adapter allowlist. This pass did not add them.
- Live 8182 visual check was not taken because the dashboard was not restarted.
- HTTP transport was not exercised.
- Compact closes are split-adjusted price, not dividend total return.
- Concurrent engine repairs can change matched `n` versus the earlier 4018-count smoke; this report quotes the measurement from this pass.

## Required next action

Keep plugin LIVE at `regime_v2_only`. After an authorized dashboard restart, open `https://127.0.0.1:8182/?screen=research&section=drivers`. Do not treat the selected CVX/XOM/CAT/GE/WMT cohort as PIT or as oil-spot sensitivity.
