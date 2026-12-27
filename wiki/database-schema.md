---
source: Brain/Architecture/Database Schema.md
created: 2026-04-13
updated: 2026-04-13
tags: [architecture, database, schema]
---

# Database Schema

> SQLAlchemy ORM models and table relationships.

## Key Tables

| Table | Purpose | Mode |
|-------|---------|------|
| `users` | User accounts | SaaS |
| `orders` | Trade orders and execution records | Both |
| `pending_trades` | Trades awaiting approval | Both |
| `scan_results` | Stored scan outputs and diagnostics | Both |
| `user_credentials` | Encrypted Schwab OAuth tokens | SaaS |
| `backtest_runs` | Async backtest job results | Both |
| `os_strategy_runs` | TradingBot OS catalog of scored backtests | Both |
| `os_research_jobs` | Autonomous research-loop queue | Both |
| `os_loop_state` | Research-loop heartbeat | Both |
| `os_catalyst_journal` | Operator Took / Passed catalyst decisions and local-bar outcomes | Local |
| `os_alert_state` | Deduped OS watchdog and drift Discord alert state | Local |
| `event_probability_events` | Current normalized state of a prediction-market event (global, not user-scoped) | Both |
| `event_probability_history` | Append-only observation log behind point-in-time reads; unique on `(event_id, timestamp)` | Both |

The two `event_probability_*` tables back the [[event-probability-layer]]. History
rows are never updated or deleted by the ingest path — that is what makes a
historical replay reproducible.

## Engine Configuration

- Local: SQLite at `webapp/webapp.db`
- SaaS: Postgres via `DATABASE_URL` with connection pool (`pool_size=5`, `max_overflow=10`, `pool_pre_ping=True`)
- Render: auto-appended `?sslmode=require`

## Migrations

- Alembic for schema changes
- SQLite: auto-upgrade on startup
- Postgres: `SAAS_RUN_ALEMBIC=1` or manual `alembic upgrade head`
- Bootstrap: `SAAS_BOOTSTRAP_SCHEMA=1` or `python scripts/saas_bootstrap.py`

## Related Pages

- [[saas-infrastructure]] — DB connection config
- [[event-probability-layer]] — Owner of the `event_probability_*` tables
- [[system-overview]] — where DB fits in architecture
- [[webapp-dashboard]] — routes that query these tables
- [[tradingbot-os]] — `os_strategy_runs`, `os_research_jobs`, `os_loop_state`, `os_catalyst_journal`, and `os_alert_state`

---

*Last compiled: 2026-04-13*
