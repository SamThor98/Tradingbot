ISSUES

# Wave 6 stream_scheduler — Cursor report

Branch: `tb/w6-stream-scheduler`  
Worktree: `D:\TradingBot_w6_stream_scheduler`  
Final commit SHA: `80484acb75332f1867a7b2e61cb33ba7e761b746`  
Implementation SHA: `18def9a16ee361ae56f49434350d0b73cd20d22f`  
Base: `f2f84843cc674cc44b88d47ea61aab3ce0c678ba`  
Date: 2026-12-31

## Goal

Unified $0 data-stream refresh CLI and status tracker for SEC Form 4, 13F, SIC, XBRL, FINRA short interest, earnings calendar, and extended FRED macro. Research and display only.

## Files changed

- `schwab_skill/platform_refresh.py` — CLI and library: stream groups, universe resolution, cache dir, dry-run planning, weekday 15:00–16:45 CT quiet-window guard, EDGAR UA/rate cap, adapter registry, `refresh_manifest.json`, `scheduled_refresh()`
- `schwab_skill/webapp/routes/platform_refresh.py` — read-only `GET /api/platform/refresh/status`
- `schwab_skill/tests/test_platform_refresh.py` — offline unit, CLI, and ASGI tests

Owned-file rule: `webapp/main.py`, `index.html`, and the process scheduler were not edited.

## Tests run

Python: `C:\Users\Sam Thoresen\AppData\Local\Programs\Python\Python312\python.exe` from `schwab_skill/`

| Command | Result |
|---|---|
| `python -m pytest -q --override-ini addopts= -p no:cacheprovider tests/test_platform_refresh.py --tb=short` | **19 passed** in 55.70s |
| `python -m ruff check platform_refresh.py webapp/routes/platform_refresh.py tests/test_platform_refresh.py` | All checks passed |
| `python -m ruff format --check platform_refresh.py webapp/routes/platform_refresh.py tests/test_platform_refresh.py` | 3 files already formatted |
| `python -m mypy platform_refresh.py webapp/routes/platform_refresh.py tests/test_platform_refresh.py` | Success: no issues found in 3 source files |

JS tests were not required; this slice did not touch JS.

## Behavior

- `--streams all\|sec\|market\|fred\|finra\|earnings\|form4\|13f\|xbrl\|sic`
- `--universe bench\|scanner\|tickers` with `--tickers AAPL,MSFT`
- Cache dir: `--cache-dir` or `TRADINGBOT_PLATFORM_CACHE_DIR`; default `%LOCALAPPDATA%\TradingBot\platform_cache` (outside the repo)
- `--dry-run` plans without adapter calls or network and does not write the manifest
- `--respect-market-window` defaults true; heavy refresh is refused on NYSE session weekdays from 15:00 through 16:45 America/Chicago unless `--force-window`
- Weekends, NYSE holidays, evenings, and dry-run are allowed
- Adapters import `secdata` / `mktdata` (and `core.secdata` / `core.mktdata`) when present. Missing adapters record `unavailable` / `adapter_missing`
- Fresh `ok`/`skipped_fresh` rows inside cadence are `skipped_fresh`
- Manifest fields per stream: `status`, `as_of`, `duration_ms`, `items_updated`, `cost_usd: 0.0`
- Status API fails closed with `available: false`, `reason: no_data_yet` when no manifest exists
- EDGAR User-Agent is `Sam Thoresen samthoresen1@gmail.com`; rate limiter is capped at 10 req/s
- Paid adapter `cost_usd > 0` is rejected
- Scanner universe reads `.watchlist_cache.json` only; this CLI does not fetch Wikipedia
- Bench universe reads `READY_BENCH_CONFIG_PATH` or `config/ready_bench.json`; missing config yields an empty universe

CLI exit codes: `0` ok, `1` stream error, `2` quiet-window block, `3` usage error.

## Integration hooks

`webapp/main.py` import:

```python
from .routes.platform_refresh import router as platform_refresh_router
```

`webapp/main.py` include:

```python
app.include_router(platform_refresh_router)
```

Nightly scheduler (disabled until an operator enables it; do not restart the live scheduler from this slice):

```python
from platform_refresh import scheduled_refresh
```

Suggested CLI for a 18:15 CT job:

```text
python platform_refresh.py --streams all --universe bench
```

Expected adapter callables (kwargs filtered to the function signature):

- `secdata.refresh_form4` / `refresh_insiders`
- `secdata.refresh_13f` / `refresh_institutions`
- `secdata.refresh_xbrl` / `refresh_fundamentals`
- `secdata.refresh_sic` / `refresh_profile`
- `mktdata.refresh_finra` / `refresh_short_interest`
- `mktdata.refresh_earnings`
- `mktdata.refresh_fred` / `refresh_macro`

Each adapter should accept `tickers`, `cache_dir`, `dry_run`, `user_agent`, `max_rps`, `rate_limiter`, `as_of` and return `{status, as_of, items_updated, cost_usd}`.

## Proven issues

- `secdata` and `mktdata` are not on this branch, so a live `--streams all` run records every stream `unavailable` until those slices land.
- `config/ready_bench.json` is absent, so `--universe bench` currently resolves to an empty ticker list and ticker-scoped streams fail closed with `empty_universe`.
- The status route is not mounted until the `include_router` hook above is applied.
- The process scheduler is not wired; `scheduled_refresh()` is the library entry point only.
- `schwab_skill/phase1_progress_signal_gate.json` is not present at the skill root. Only `tests/fixtures/phase1_progress_signal_gate.json` exists. This slice does not change scanner, backtest, scoring, exits, or quality gates.
- `signal_edge_ledger.json` still quotes `plugin_live: regime_v2_only`. Protected hash `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be` was unchanged. This slice does not promote plugins.

## Sam decisions

- Whether the nightly job should use `--universe bench` or `--universe scanner` once the watchlist cache is the intended coverage set.
- Whether dataops should call `scheduled_refresh()` or shell out to `platform_refresh.py`.
