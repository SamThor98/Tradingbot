---
source: n/a (compiled from the 2026-12-26 TradingBot OS build)
created: 2026-12-26
updated: 2026-12-26
tags: [os, backtest, catalog, dashboard, research-loop]
---

# TradingBot OS

> One catalog and one folder per backtest, a keep/purge bar, a research loop that can run unattended, and a minimal home at `/os`.

## Source of truth

The queryable catalog is the dashboard database (`os_strategy_runs`, `os_research_jobs`, `os_loop_state`). Locally that is SQLite. If `DATABASE_URL` is Supabase Postgres, the catalog lives there. Run folders under `strategies/<strategy>/<YYYY-MM-DD>_<run-id>/` are the reproducible artifact copy: config, metrics, trades, equity, provenance.

See [[database-schema]], [[backtest]], [[webapp-dashboard]].

## Bar

`schwab_skill/os_bar.json` holds the keep rules. Defaults follow Sam's 30% drawdown limit, 5-slot equal-weight book, 50/50 breakout-plus-retest entry, and 2.0% wide-gap risk cap. Misses move to `strategies/_purge` for `purge_retention_days` before a hard delete.

## Loop

`python scripts/run_trading_os_loop.py` is research only. It does not place orders and it does not sign [[signal-edge-ledger]] promotions. Stop with `--stop`. Resume is idempotent on job fingerprints.

## Dashboard

`https://127.0.0.1:8182/os` is the OS home and library. The five-tab operator dashboard is unchanged. See [[frontend-route-contract]].

## Related Pages

- [[backtest]] — existing replay harness and Backtest tab
- [[hypothesis-cards]] — signed research cards; OS variants do not replace them
- [[discord-integration]] — webhook alerts
- [[local-ops-box]] — Windows host for overnight jobs

---

*Last compiled: 2026-12-26*
