# 62 — Driver studies real-data source adapter

Date: 2026-12-29. Status: **REPAIRED LOCALLY / CACHED COMPACT ONLY / TENANT FAIL-CLOSED / NO PROMOTION**.

Branch: `dot/cio-evidence-readiness-20261229`. Uncommitted. Existing dirty files were preserved. No checkout, commit, stash, reset, or push.

Ledger quotes, unchanged from disk:

- `signal_edge_ledger.json` sha256 `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`, `plugin_live: regime_v2_only`
- `phase1_progress_signal_gate.json` sha256 `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f` ranks measured `control_legacy` at PF mean **1.089** / worst era **0.903**. Empty books are not a profit factor. Promotion floors remain PF mean ≥ 1.20 and worst-era PF ≥ 1.00.

## Overlap check

Owned files for this repair:

- `core/driver_study_sources.py`
- `tests/test_driver_study_sources.py`
- this report

Backup of the pre-repair files, hashes verified:

`%TEMP%\driver_studies_source_service_repair_20261230T022446Z`

| File | Pre-edit SHA-256 | Bytes |
|---|---|---|
| `core/driver_study_sources.py` | `768dfee271ee7a1f768ba07c5906f52ce05fe71a1a67bf9dad8cc0697c61d2f5` | 47126 |
| `tests/test_driver_study_sources.py` | `7cc5574fe7033697893fe0774ae98fa7a15c439d2c5c67f6fd566a64e302fda2` | 14668 |
| this report | `0153f8dc5ad32d34e777c9485f945434643721809942f039d28753048472b623` | 6992 |

`core/driver_studies.py`, `core/industry_study.py`, desk, router, routes, CSS, scanner, scoring, backtest, exits, gates, `.env`, ledgers, and original compact/research datasets were not edited.

## Identified cached daily-bar sources

No network, live API, fetch, credentials, Schwab, or portfolio read was used.

| Source | Local path | Vetted default | Price basis |
|---|---|---|---|
| EODHD compact | `data/eodhd/compact/eod` and `eod_extra` | yes, only when `compact_dir` is injected | `close` is split-adjusted, not dividend-adjusted |
| EODHD us_all compact | `data/eodhd/us_all/compact` | no | same schema; documented stale versus compact; SPY absent |
| Backtest `price_cache` | repo `price_cache` | no | `_meta.json` records yfinance `auto_adjust: true`, so close is total-return; typically staler |
| Dashboard bar caches | `validation_artifacts/price_cache`, `research/cache`, `.price_cache` | no | operator caches; unknown basis |
| Sharadar recovered sidecar | `validation_artifacts/omega2/recovered/sharadar` | no | operator recovery; excluded from tenant exposure |

The adapter does not splice stores. us_all and `price_cache` stay catalogued and unused.

## Contract

Pure JSON, `schema_id: driver_study_sources_v1`.

```text
load_driver_study_daily_bars(ticker, *, as_of, data_scope=None, audience="tenant", start=None, price_field="close")
load_driver_study_daily_bars_batch(tickers, *, as_of, data_scope=None, audience="tenant", start=None, price_field="close")
load_monthly_sector_etf_series(*, as_of, data_scope=None, audience="tenant", start=None, price_field="close")
inventory_driver_study_sources(*, data_scope=None, audience="tenant")
to_driver_study_series(payload)  # dates/values shape for run_driver_study
parse_iso_as_of(value)  # exact YYYY-MM-DD or full ISO datetime; trailing junk rejected
driver_study_source_contract()
```

`data_scope` must include `compact_dir`. Default `audience` is `tenant` and fail-closes with `tenant_scope_required` and no file read. Operator callers also fail closed until they inject a path. Payloads omit absolute paths (`abspath_omitted: true`) and carry `relpath` plus file `sha256`. Path-like tickers stay rejected.

Allowlist is static: 40 liquid names, SPY/QQQ/IWM, 11 sector SPDRs, SMH/SOXX/XBI/CIBR/HACK/ITA/QTUM, VIX as an index, and wanted-but-missing USO/GLD/SLV/TLT/HYG/UUP. `WTI` is rejected: the local extra file is an equity series, not crude. USO, when absent, stays a gap. XLE is labeled an energy-equity proxy. COP remains off the allowlist even though a local file exists.

## Red-team repairs in this pass

- Trailing-month completeness uses SPY sessions when the reference calendar is present, otherwise the last weekday. A Friday last session is complete when the calendar month-end is a weekend. `2020-02-28` with `as_of=2020-02-28` is not flagged incomplete.
- `incomplete_trailing_month` is copied onto `panel_rows`. An incomplete trailing month does not emit a finished monthly return.
- Monthly returns are consecutive-month only. A missing month is not bridged.
- Batch duplicates are reported in `duplicate_tickers`. `requested_count` stays the clipped request length, `unique_requested_count` and `loaded` count unique names, and a collapsed request is not full `ok`.
- `as_of` parsing accepts only exact `YYYY-MM-DD` or a full ISO datetime. Prefix slices such as `2020-02-28 extra` are invalid.
- Daily series longer than 6,000 bars, and monthly histories longer than 360 points, fail closed with an explicit bound reason. Bars and months are not silently truncated.
- SPY calendar reads are cached by path and sha256 so monthly loads do not re-read the reference file for every ticker.

Reader rules still include as-of clip, no forward fill, duplicate/invalid dates rejected, non-positive closes rejected, and coverage versus SPY including leading sessions before the series starts. Batch cap remains 40.

## Real cached availability, read-only smoke

Injected `compact_dir=d:\TradingBot\data\eodhd\compact`, `as_of=2026-12-29`. Original files were not modified. No live API.

Allowlist 68: **62 present**, **6 missing** (`USO`, `GLD`, `SLV`, `TLT`, `HYG`, `UUP`).

Measured spans:

- SPY 4020 bars, 2010-12-31 to 2026-12-29, truncated false
- XLE 4022 bars, 2010-12-31 to 2026-12-29, labeled energy-equity proxy
- CVX / XOM / CAT / GE / WMT 4021 bars each, 2011-01-03 to 2026-12-29
- USO unavailable, reason `uso_missing_not_wti_spot`
- WTI rejected, reason `false_oil_proxy_rejected`
- COP rejected, reason `ticker_not_allowlisted`

Monthly sector ETF series loaded all 11 names. Point counts: XLB/XLE/XLF/XLI/XLK/XLP/XLU/XLV/XLY **193**, XLRE **135**, XLC **103**. Last point is December 2026 session `2026-12-29` with `incomplete_trailing_month: true` on both the series point and the panel row, and panel `return` is null. `price_only: true`.

Duplicate batch smoke `["SPY","SPY","spy"]`: `status=partial`, `requested_count=3`, `unique_requested_count=1`, `loaded=1`, `duplicate_tickers=["SPY"]`.

Tenant default smoke: `load_driver_study_daily_bars("SPY", as_of="2026-12-29")` returned `unavailable` / `tenant_scope_required` / `authorized: false`.

## Verification

From `schwab_skill/`:

- `python -m ruff check core/driver_study_sources.py tests/test_driver_study_sources.py` — pass
- `python -m ruff format --check` on those two files — pass
- `python -m pytest -q --override-ini addopts= -p no:cacheprovider tests/test_driver_study_sources.py tests/test_driver_study_service.py` plus the five assigned red-team cases and the tenant/USO/WTI red-team holds — **37 passed**

Assigned red-team cases that now pass:

- `test_sources_complete_friday_month_is_not_flagged_incomplete`
- `test_sources_incomplete_trailing_month_is_flagged_on_panel_rows`
- `test_duplicate_batch_tickers_do_not_inflate_loaded_ok`

No orders, Schwab calls, `.env` reads, paid APIs, dashboard restart, `validate_all`, or promotion.

## Limitations

- Compact extra ETF `adjusted_close` currently matches `close`; total-return sector studies are not supported from this store.
- Same-day bars dated on `as_of` are included; session-close completeness is not certified.
- us_all and yfinance `price_cache` remain unused alternate stores with different freshness and, for `price_cache`, a different close basis.
- COP/EOG/VLO/DAL local files may exist; this adapter still rejects them as not allowlisted.
- Tenant routes were not rewired in this pass.

## Required next action

1. Keep tenant calls fail-closed unless a tenant-scoped path is injected. Do not pass the operator compact root to tenants.
2. Do not treat XLE, USO, or local ticker WTI as WTI spot.
3. Engine, UI, and industry owners still own their remaining red-team cases. This pass does not promote plugin LIVE.
