# 59 — CIO driver studies backend

Date: 2026-12-29. Status: **P0 CHRONOLOGY FIX APPLIED / REDTEAM 27 PASSED / NOT INTEGRATED / NO PROMOTION**.

Branch `dot/cio-evidence-readiness-20261229`. Uncommitted. Existing dirty work was preserved. Concurrent agents own Research desk, industry, sources, service, routes, JS, and CSS; those files were not edited. Dashboard `https://127.0.0.1:8182/` was not restarted. No plugin mode, `.env`, ledger, phase gate, scanner, scoring, backtest, exit, quality-gate, order, Schwab, paid-data, or scheduler change.

Owned files:

- `core/driver_studies.py`
- `tests/test_driver_studies.py`
- `docs/apex/omega2/59_driver_studies_backend.md`

Backup of pre-edit bytes: `%TEMP%\driver_studies_backend_fix_backup_20261229T202406Z`.

Start hashes:

| File | SHA-256 | Bytes |
|---|---|---|
| `core/driver_studies.py` | `0b1a9454fce0d99b691c29dea55984809a9daeeee23409c417f41b48582ad77c` | 51131 |
| `tests/test_driver_studies.py` | `01b01aebe82a62012cac163bb9c9b201e09a722459f118f630f22e5dd03ddfe2` | 15109 |
| `docs/apex/omega2/59_driver_studies_backend.md` | `dde2a370b74516f04cbe9000e207510d2793292a8d4ec6d92c47f1dd6459710b` | 10752 |
| `core/driver_study_sources.py` | `768dfee271ee7a1f768ba07c5906f52ce05fe71a1a67bf9dad8cc0697c61d2f5` | 47126 |
| `core/industry_study.py` | `755f79d1ad8d47eaaf2076595ce3e210764292ba86354b42f9052af855f62dce` | 29840 |
| `core/driver_study_service.py` | `046351462abc1bf6f4280577bbc551bacdf032fea9d8bd7141298c7b953012e1` | 34609 |
| `tests/test_driver_studies_redteam.py` | `943440d79a7c27e087b29fe4eb8b4a2edfd1a42282590e1ffb6c6328e0b7e6ee` | 30140 |
| `signal_edge_ledger.json` | `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be` | 5558 |
| `phase1_progress_signal_gate.json` | `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f` | 8045 |

During this pass, concurrent owners changed `core/driver_study_sources.py`, `core/industry_study.py`, `core/driver_study_service.py`, and `tests/test_driver_studies_redteam.py`. Those hunks were left untouched. End hash of the redteam file: `bb11e2f3a3aada315211b803de72e35878ae5c75df9dcb6b57b95944794116b3`. Ledger hashes stayed the same.

Ledger quote, unchanged: `plugin_live` is `regime_v2_only`. `phase1_progress_signal_gate.json` still ranks measured `control_legacy` at PF mean **1.089** / worst era **0.903**. This pass does not score a trading book.

## What the engine does

`core.driver_studies.run_driver_study` is a pure function. Callers pass matched dated stock, market, and driver series. The engine:

1. Requires explicit provenance, frequency, and alignment.
2. Parses only exact `YYYY-MM-DD` or a full ISO datetime. Trailing junk is `invalid`.
3. Builds a session calendar from market-observed dates. It never forward-fills.
4. Rejects duplicate dates, length mismatches, and unparseable dates as `invalid`.
5. Drops missing and nonfinite values and counts them.
6. Cuts every series at inclusive `as_of`. Later observations are excluded.
7. Builds close/level moves from consecutive sessions on that calendar. A return whose prior session is missing is dropped, not spliced.
8. Inner-joins those session returns. Holdout lag uses the previous session date. If that session is missing, the holdout row is dropped.
9. Estimates same-period market-controlled exposure per 1% driver move.
10. Reports a Newey-West HAC 95% interval and partial residual variance explained.
11. Fits chronological 70/30 holdout models on the training slice only: lagged driver plus lagged market versus market-lag-only. Scores RMSE and error reduction on the later slice.
12. Re-estimates rolling exposure on trailing windows that end on each sample date.
13. Labels results as descriptive association. Caveats refuse causal and tradable-alpha claims.

Daily `return` series resampled to weekly are compounded. Daily `change` series are summed. Close/level series keep the last observation of the ISO week. An incomplete trailing ISO week is excluded.

Price proxies, physical spot, and total-return series stay distinct. Compact local closes are split-adjusted, not dividend total return.

## Root integration signature

```python
from core.driver_studies import (
    load_cached_close_series,
    local_driver_catalog,
    run_driver_study,
)

run_driver_study(
    stock: Mapping[str, Any],
    market: Mapping[str, Any],
    drivers: Sequence[Mapping[str, Any]],
    *,
    frequency: str,  # "daily" | "weekly"
    as_of: str | date | datetime | None = None,
    holdout_fraction: float = 0.30,
    rolling_window: int | None = None,  # default 60 daily / 26 weekly
    min_obs: int | None = None,         # default 40 daily / 30 weekly
    hac_lags: int | None = None,        # default floor(4 * (n/100)**(2/9)), at least 1
) -> dict[str, Any]
```

```python
load_cached_close_series(
    symbol: str,
    *,
    compact_dir: Path | None = None,
    series_kind: str | None = None,
    role: str = "driver",
    audience: str = "tenant",
    data_scope: Mapping[str, Any] | None = None,
) -> dict[str, Any]

local_driver_catalog(compact_dir: Path | None = None) -> dict[str, Any]
default_compact_dir(skill_dir: Path | None = None) -> Path
```

`load_cached_close_series` defaults to `audience="tenant"` and fail-closes with `tenant_scope_required` and empty values. Operator callers must pass `audience="operator"` and an injected `compact_dir` or `data_scope["compact_dir"]`. Tickers must match `^[A-Z][A-Z0-9.-]{0,9}$`. Resolved parquet paths must stay inside the injected compact dir. The helper reads only `eod_extra/{SYMBOL}.parquet` then `eod/`. A missing file returns `status="unknown"` and `reason="local_cache_missing"`. It never fetches. Tenant routes must not use this helper; the vetted source adapter remains the tenant-safe reader.

### Series mapping

Required: `dates`, `values` of equal length.

| Field | Values | Default |
|---|---|---|
| `id` | ticker or driver name | `None` |
| `value_kind` | `close`, `level`, `return`, `change` | `close` |
| `return_unit` | `decimal` or `percent` when `value_kind="return"` | `decimal` |
| `series_kind` | `equity_price`, `price_proxy`, `physical_spot`, `total_return`, `volatility_index`, `yield_level`, `index_level`, `unknown` | `unknown` |
| `price_basis` | `split_adjusted_close`, `total_return_adjusted`, `spot`, `index_level`, `unknown` | `unknown` |
| `source` | free text provenance | `None` |
| `frequency` | `daily` or `weekly` | `daily` |
| `proxy_for` / `not_equivalent_to` | optional labels | catalog values when loaded locally |

`series_kind="unknown"` withholds the exposure. Daily inputs may be resampled to weekly when `frequency="weekly"`. Any other frequency mismatch is `invalid`.

Yield-level drivers use first differences in native units versus the previous session. Their exposure is stock percent per 1 native unit, not per 1% relative move.

## JSON contract

Top-level keys: `status`, `frequency`, `source`, `period`, `exposures`, `caveats`. The engine also returns `reason` and `engine`.

| Key | Meaning |
|---|---|
| `status` | `ok`, `partial`, `unknown`, `insufficient`, `invalid` |
| `frequency` | `daily` or `weekly` |
| `source` | engine id, HAC method, alignment, stock/market/driver provenance |
| `period` | `as_of`, `start`, `end`, `n_matched`, alignment, holdout fraction, rolling window, `min_obs` |
| `exposures` | one object per driver |
| `caveats` | association-only, no fill, session chronology, proxy distinction, HAC limits |

Each `exposures[]` object:

| Field | Meaning |
|---|---|
| `driver_id`, `driver_kind`, `price_basis` | identity and classification |
| `status`, `reason` | per-driver outcome |
| `exposure_per_1pct` | same-period stock percent return per 1% driver move, market-controlled |
| `ci95_low`, `ci95_high` | Newey-West HAC 95% interval, Student-t critical value |
| `partial_r2` | residual variance explained after market control |
| `market_beta` | same-period market coefficient |
| `n`, `sample_start`, `sample_end` | matched return sample |
| `hac_lags` | Newey-West lag used |
| `fit_sample` | `full_matched_descriptive` for the headline exposure |
| `train_exposure_per_1pct` | same-period exposure fit on the chronological training slice |
| `holdout` | lagged 70/30 check |
| `rolling` | trailing-window exposures |
| `limits`, `counts`, `caveats` | sample limits, drop counts, driver caveats |
| `exposure_unit` | `stock_percent_per_1pct_driver_move` or yield native-unit label |

`holdout` fields: `status`, `reason`, `baseline="market_lag_only"`, `model="market_lag_plus_driver_lag"`, `fit="training_only"`, `n_lagged`, `n_train`, `n_test`, `train_start`, `train_end`, `test_start`, `test_end`, `rmse_baseline`, `rmse_lagged_driver`, `rmse_delta`, `error_reduction`, `baseline_beta_market_lag`, `model_beta_market_lag`, `model_beta_driver_lag`. When a prior session is missing, `dropped_missing_prior_session` is set.

`error_reduction = (rmse_baseline - rmse_lagged_driver) / rmse_baseline`. A negative value means the lagged driver did not reduce holdout error.

Each `rolling[]` row: `start`, `end`, `n`, `exposure_per_1pct`, `ci95_low`, `ci95_high`, `partial_r2`, `status`. A window ending on date `t` uses only observations through `t`.

Unknown numeric fields are `null`, never a fabricated zero.

## Local cache inventory

Checked on disk under `D:\TradingBot\data\eodhd\compact`. No network.

Available proxies in `eod_extra`: `SPY`, `QQQ`, `IWM`, sector SPDRs, `SMH`, `SOXX`, `XBI`, `VIX`. `XLE` is an energy-equity basket, not crude spot. `VIX` is an implied-vol index, not a VIX-futures total return. `XOM` loaded from `eod/`.

Not in the local compact cache: `USO`, `GLD`, `SLV`, `TLT`, `HYG`, `UUP`, WTI/Brent/gold physical spot, `DGS10`. Those stay unavailable. Integration must not relabel `XLE` as crude.

## Local smoke, not a promotion input

Read-only compact closes, operator loader, `as_of=2026-12-29`, daily then weekly. Stock `XOM`, market `SPY`, driver `XLE` labeled `price_proxy` / not crude spot.

| Frequency | Status | n | sample | exposure per 1% | 95% CI | partial R² | holdout error reduction |
|---|---|---:|---|---:|---|---:|---:|
| daily | ok | 4016 | 2011-01-04 to 2026-12-29 | 0.85466191 | 0.8118738 to 0.89745003 | 0.72708809 | 0.00003641 |
| weekly | ok | 833 | 2011-01-14 to 2026-12-24 | 0.86265587 | 0.81437773 to 0.91093402 | 0.74998131 | -0.02127182 |

Daily holdout: train 2810 / test 1203, RMSE baseline 1.66662196, RMSE lagged driver 1.66656128. Same-period XOM–XLE association is large because both are energy equities. Lagged holdout error reduction is essentially zero. That is not tradable alpha.

The earlier report quoted daily n 4018 and weekly n 834 through 2026-12-29. Session-gap drops and incomplete-week exclusion changed those counts. These figures are descriptive cache measurements, not a promotion input.

## Validation

From `schwab_skill/`:

- `python -m ruff check core/driver_studies.py tests/test_driver_studies.py` — pass
- `python -m ruff format --check core/driver_studies.py tests/test_driver_studies.py` — pass
- `python -m pytest -q --override-ini addopts= -p no:cacheprovider --noconftest tests/test_driver_studies.py` — 20 passed
- `python -m pytest -q --override-ini addopts= -p no:cacheprovider --noconftest tests/test_driver_studies_redteam.py` — **27 passed**

Assigned driver-engine redteam results after this fix, against the current redteam file:

| Test | Result |
|---|---|
| `test_missing_driver_session_must_not_splice_close_returns` | pass |
| `test_holdout_lag_is_previous_session_not_previous_matched_row` | pass |
| `test_weekly_resample_of_daily_returns_must_compound` | pass |
| `test_partial_week_as_of_wednesday_is_labeled_or_excluded` | pass |
| `test_malformed_date_suffix_is_invalid` | pass |
| `test_cached_close_loader_rejects_path_escape` | pass |
| `test_cached_close_loader_has_no_tenant_scope_gate` | pass |

`validate_all.py` was not run.

## Counterexample conflicts observed before the concurrent redteam revision

Root independently ran 17 failed / 59 passed across the redteam files. This pass reproduced the seven assigned driver-engine failures on the start redteam bytes. After the engine fix, the original RT-01 / RT-02 / RT-03 assertions conflicted with session-true chronology. This pass did not edit `tests/test_driver_studies_redteam.py`. A concurrent redteam owner later revised those three toys. The notes below record the original conflict; the current revised tests pass.

### RT-01 — Friday cannot stay a one-session driver return after Thursday is removed

Required semantics: compute consecutive-session returns; drop a return whose prior session is missing; do not splice Wednesday-to-Friday closes.

Toy: driver `+1%` every session, stock `+1%` except Thursday `2020-01-09` `+10%`. Drop Thursday on the driver only. Thursday is still a market-observed session because stock and SPY have it. Friday driver return needs Thursday’s close, which is absent, so Friday is dropped. Thursday is also dropped. Remaining stock and driver returns are both constant `+1%`. OLS is `rank_deficient`, status `unknown`.

The same toy’s full sample is also `rank_deficient` on the original engine and on this fix, because the driver never varies. The original gapped run returned status `ok` and exposure `10.0` only because splicing created Friday variation. The test comment asks for Friday `+1% / +1%` to remain and for exposure near `1`. That cannot happen once Thursday’s driver close is gone. A varying-driver owned test confirms the splice is gone and exposure stays near `1`.

### RT-02 — dropping the missing shock session removes the only lag pair

Required semantics: lag by the previous session; if that session is missing, drop the holdout row; do not relabel day-19 as lag-1 for day 21.

Toy: driver shock on index 20, stock shock on index 21. Full-sample training lag beta is `0.93990468`. After dropping driver index 20, previous-session lag drops day 21. Training beta becomes `-0.01767322`. The compressed previous-row bug was `-0.45314132`. The test requires the gapped beta to stay within `0.20` of `0.94`. That assertion holds only if the shock pair is kept. Session-true lag cannot keep it, because day 21’s lag is the missing day-20 driver.

### RT-03 — compounding this toy makes every week `+1%`

Required semantics: compound daily returns inside the ISO week.

Toy: Monday `+1%`, Tuesday–Friday `0`. Compound weekly stock and driver returns are both constant `+1%`. Last-observation resampling left Friday `0` and was rank-deficient. Compounding repairs the zero-driver bug and still leaves zero weekly variance, so OLS remains `rank_deficient`. Daily frequency on the same toy recovers exposure `1.0` because Monday versus other days still varies. An owned weekly test with week-to-week scale variation recovers exposure near `1`.

## Limitations

- Routes, Research UI, and tenant isolation are unwired from this engine pass. Concurrent owners must call this engine; this pass did not edit those files.
- Headline same-period exposure is full-sample descriptive. Holdout coefficients are training-only.
- HAC intervals assume the Newey-West lag rule above. They are not a trading band.
- Compact cache has no physical commodity spot, Treasury yield, or credit-spread series.
- Live 8182 was not restarted, so no dashboard surface exists yet.
- Report 65 still records the earlier 10 passed / 17 failed snapshot. Current measured redteam count after this engine fix is 27 passed.

## Required next action

Root integration may load operator-scoped cached closes, call `run_driver_study`, and render `status`, `frequency`, `source`, `period`, `exposures[]` (`holdout`, `rolling`), and `caveats`. Keep unknown as Unknown. Do not present XLE as crude, do not claim causality or alpha, and do not promote. Plugin LIVE stays `regime_v2_only`. Tenant callers must use the source adapter, not `load_cached_close_series`.
