---
source: n/a (compiled from the 2026-12-26 TradingBot OS build)
created: 2026-12-26
updated: 2026-12-26
tags: [os, backtest, catalog, dashboard, research-loop]
---

# TradingBot OS

> One catalog and one folder per backtest, a keep/purge bar, a research loop that can run unattended, and an OS home on the Backtest tab.

## Source of truth

The queryable catalog is local SQLite (`os_strategy_runs`, `os_research_jobs`, `os_loop_state` in `webapp/webapp.db`). Supabase / `DATABASE_URL` is optional and not required. Run folders under `strategies/<strategy>/<YYYY-MM-DD>_<run-id>/` are the reproducible artifact copy: config, metrics, trades, equity, provenance.

See [[database-schema]], [[backtest]], [[webapp-dashboard]].

## Bar

`schwab_skill/os_bar.json` holds the keep rules. A run is kept when it clears the safety floors and its expectancy is within `keep_within_best_pct` (default 10) of the best expectancy so far for that strategy. Expectancy is the keep metric. Drawdown worse than 30% is never kept. The 2.0% wide-gap cap is account risk (slot weight times stop distance). Story intact means the weekly close is still above the 30-week SMA. Misses move to `strategies/_purge` for `purge_retention_days` before a hard delete.

## Loop

`python scripts/run_trading_os_loop.py` is research only. It tests new entry, exit, universe, and filter ideas first, and fine-tunes only after an idea beats the legacy winner. A trustworthy pass is ready for small live size; Sam places the order. It does not place orders and it does not sign [[signal-edge-ledger]] promotions. Stop with `--stop`. Resume is idempotent on job fingerprints.

## Dashboard

The OS home (`#osHome`) and library (`#osLibrary`) sit at the top of the Backtest tab on `https://127.0.0.1:8182/`. Use https, not http. `https://127.0.0.1:8182/os` redirects to `/?screen=backtest&section=os`. Restart the dashboard after pulling this branch; a process started from `main` does not serve the OS panels. The five top-level tabs stay Today / Research / Intel / System / Backtest. See [[frontend-route-contract]], [[backtest]].

## Related Pages

- [[backtest]] — existing replay harness and Backtest tab
- [[hypothesis-cards]] — signed research cards; OS variants do not replace them
- [[discord-integration]] — webhook alerts
- [[local-ops-box]] — Windows host for overnight jobs

---

*Last compiled: 2026-12-26*
