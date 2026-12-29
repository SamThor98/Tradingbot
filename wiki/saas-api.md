---
source: Brain/Architecture/SaaS API.md (retired 2026-12-21; content merged here, see git history)
created: 2026-04-13
updated: 2026-12-21
tags: [architecture, saas, api]
---

# SaaS API

> Multi-tenant production API with Supabase JWT auth, Stripe billing, and Celery workers.

## Stack

- **FastAPI** (`webapp/main_saas.py`) — API server
- **Supabase** — JWT auth, user management
- **Stripe** — subscription billing
- **Celery + Redis** — async scan and backtest workers
- **Postgres** — persistent storage via `DATABASE_URL`

```mermaid
flowchart TB
    Client[Browser] --> API[main_saas.py]
    API --> Postgres[(Postgres)]
    API --> Redis[(Redis)]
    API --> Supabase[Supabase JWT Auth]
    API --> Stripe[Stripe Webhooks]
    API --> CeleryBroker[Celery via Redis]
    CeleryBroker --> Workers[Celery Workers]
    Workers --> Postgres
    Workers --> SchwabAPI[Schwab API]
```

## Differences from the Local Dashboard

- **Authentication**: Supabase JWT instead of optional API key
- **Database**: Postgres with connection pooling instead of SQLite
- **Async work**: Celery task routes send scans and backtests to the `scan` queue and order execution to `orders`
- **Per-user tokens**: encrypted Schwab credentials per tenant in `user_credentials`, not shared token files
- **Billing**: Stripe subscription management
- **Rate limiting**: Redis-backed scan cooldown (`SAAS_SCAN_COOLDOWN_SEC`, default 60)
- **Audit**: database-persisted audit logs with `X-Request-ID`
- **Live execution**: gated behind an explicit enable endpoint (below)

## Key Endpoints

| Category | Examples |
|----------|---------|
| Auth | `GET /api/auth/session`, `GET /api/me` |
| Credentials | `POST /api/credentials/schwab`, `GET /api/credentials/status` |
| Scanning | `POST /api/scan` (async), `GET /api/scan/{task_id}`, `GET /api/scan-results` |
| Orders | `POST /api/orders/execute` (returns 410 — use pending trade flow) |
| Settings | `POST /api/settings/enable-live-trading`, `PATCH /api/settings/trading-halt` |
| Billing | `/api/billing/*` (Stripe) |
| Health | `GET /api/health/live`, `GET /api/health/ready` |
| Metrics | `GET /metrics` (Prometheus) |

## Live Execution Safety

- New users default to `live_execution_enabled=false`
- `POST /api/settings/enable-live-trading` requires `risk_acknowledged=true` and the typed phrase `ENABLE`
- The user must have linked Schwab account tokens plus a usable market token (per-user, or the platform market token unless `SAAS_DISABLE_PLATFORM_MARKET_FALLBACK` is set); otherwise 409
- `POST /api/orders/execute` returns **410** — orders go through pending trade + approve

## Tenant Dashboard Router

Includes [[tenant-dashboard-endpoints]] for the same operator dashboard as local: OAuth, portfolio, book, Intel (`/api/position-intel`), SEC analyze/compare, pending trades, decision cards (`brief` + rank v2 via shared `decision_card_service`).

Hosted write gates (plugin-mode edits, in-process ablation, SSE) stay off; see [[saas-endpoints]].

## Run

From `schwab_skill/`:

- API: `uvicorn webapp.main_saas:app --host 0.0.0.0 --port $PORT` (what `docker-entrypoint-web.sh` runs; it also runs `alembic upgrade head` when `SAAS_RUN_ALEMBIC=1`)
- Workers: `celery -A webapp.tasks worker -Q scan,orders,celery --loglevel=info`
- Migrations: `alembic upgrade head`

## Key Files

- `schwab_skill/webapp/main_saas.py` — API entry point
- `schwab_skill/webapp/tenant_dashboard.py` — per-tenant router
- `schwab_skill/webapp/security.py` — JWT validation and credential encryption
- `schwab_skill/webapp/tasks.py` — Celery task definitions
- `schwab_skill/docker-compose.saas.yml` — Docker Compose stack
- `schwab_skill/Dockerfile.saas` — container build
- `render.yaml` — Render Blueprint deployment
- `schwab_skill/docs/SAAS_DEPLOYMENT.md` — full deployment guide

## Related Pages

- [[saas-infrastructure]] — environment variables
- [[saas-endpoints]] — full API reference
- [[database-schema]] — Postgres tables
- [[schwab-auth]] — OAuth in SaaS context
- [[deployment]] — how to deploy
- [[system-overview]] — architecture context
- [[research-desk]] — tenant-scoped Research desk loaders
- [[cio-brain-gaps]] — tenant filing fail-closed and unverified hosted runtime

---

*Last compiled: 2026-12-21*
