---
source: Brain/Architecture/Database Schema.md (retired 2026-12-21; content merged here, see git history)
created: 2026-04-13
updated: 2026-12-21
tags: [architecture, database, schema]
---

# Database Schema

> SQLAlchemy ORM models and table relationships.

Models live in `schwab_skill/webapp/models.py` and are shared by the local dashboard (SQLite) and the SaaS API (Postgres). JSON payload columns use `JSON` (JSONB on Postgres).

## Entity Relationship

Foreign keys to `users.id` (cascade delete, except `pending_trades` which sets NULL):

```mermaid
erDiagram
    users ||--o| user_credentials : has
    users ||--o{ orders : places
    users ||--o{ positions : holds
    users ||--o{ scan_results : generates
    users ||--o{ app_state : stores
    users ||--o{ backtest_runs : runs
    users ||--o{ pending_trades : queues
    event_probability_events ||--o{ event_probability_history : records
```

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

### users

| Column | Type | Notes |
|--------|------|-------|
| id | String(128) | PK |
| email | String(255) | nullable, indexed |
| auth_provider | String(32) | default "supabase" |
| stripe_customer_id | String(64) | nullable, indexed |
| stripe_subscription_id | String(64) | nullable |
| subscription_status | String(32) | nullable |
| subscription_current_period_end | DateTime(tz) | nullable |
| live_execution_enabled | Boolean | default false |
| trading_halted | Boolean | default false |
| created_at, updated_at | DateTime(tz) | auto-managed |

### user_credentials

| Column | Type | Notes |
|--------|------|-------|
| user_id | String(128) | PK, FK -> users.id |
| access_token_enc | Text | encrypted |
| refresh_token_enc | Text | encrypted |
| market_token_payload_enc | Text | encrypted market OAuth |
| account_token_payload_enc | Text | encrypted account OAuth |
| token_type, scopes, expires_at | various | OAuth metadata |

### pending_trades

| Column | Type | Notes |
|--------|------|-------|
| id | String(32) | PK |
| user_id | String(128) | FK -> users.id, nullable |
| ticker | String(16) | indexed |
| qty | Integer | |
| price | Float | nullable |
| status | String(24) | default "pending" (pending/executed/rejected/failed) |
| signal_json | Text | full signal payload |
| note | String(255) | nullable |

### orders

| Column | Type | Notes |
|--------|------|-------|
| id | String(40) | PK |
| user_id | String(128) | FK -> users.id |
| ticker, qty, side, order_type, price | various | order details |
| status | String(24) | default "pending" |
| broker_order_id | String(128) | Schwab order ID |
| result_json | JSON | execution result |
| error_message | Text | nullable |

### scan_results

| Column | Type | Notes |
|--------|------|-------|
| id | Integer | PK, auto |
| user_id | String(128) | FK -> users.id |
| job_id | String(64) | scan job identifier |
| ticker | String(16) | |
| signal_score | Float | nullable |
| payload_json | JSON | full signal payload |

### Other Tables

- **positions** — synced position snapshots (symbol, qty, avg_cost, market_value, as_of)
- **app_state** — key/value JSON store per user (dashboard state, last scan, onboarding, etc.)
- **backtest_runs** — async backtest job tracking (celery_task_id, spec_json, result_json, status)
- **audit_logs** — action audit trail (action, detail_json, request_id); `user_id` is indexed but has no FK
- **stripe_webhook_events** — Stripe idempotency (id = event ID)

## Engine Configuration

- Local: SQLite at `webapp/webapp.db`
- SaaS: Postgres via `DATABASE_URL` with connection pool (`pool_size=5`, `max_overflow=10`, `pool_pre_ping=True`)
- Render: auto-appended `?sslmode=require`

## Migrations

- Alembic for schema changes, in `schwab_skill/alembic/versions/` (`saas001` through `saas006` cover audit logs and dual tokens, Stripe subscription, backtest runs, pending trade user scope, live execution flag, trading halt; `saas007` through `saas010` add `email_verified_at`, portfolio equity snapshots, book tables, and event probability)
- SQLite: auto-upgrade on startup
- Postgres: `SAAS_RUN_ALEMBIC=1` or manual `alembic upgrade head`
- Bootstrap: `SAAS_BOOTSTRAP_SCHEMA=1` or `python scripts/saas_bootstrap.py`

## Related Pages

- [[saas-infrastructure]] — DB connection config
- [[saas-api]] — multi-tenant API that uses the Postgres engine
- [[event-probability-layer]] — Owner of the `event_probability_*` tables
- [[system-overview]] — where DB fits in architecture
- [[webapp-dashboard]] — routes that query these tables
- [[tradingbot-os]] — `os_strategy_runs`, `os_research_jobs`, `os_loop_state`, `os_catalyst_journal`, and `os_alert_state`

---

*Last compiled: 2026-12-21*
