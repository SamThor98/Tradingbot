---
source: Brain/Runbooks/Deployment.md (retired 2026-12-21; content merged here, see git history)
created: 2026-04-13
updated: 2026-12-21
tags: [runbook, deployment]
---

# Deployment

> How to deploy the TradingBot to production.

Full deployment guide: `schwab_skill/docs/SAAS_DEPLOYMENT.md`.

## Options

### Render (Recommended)
`render.yaml` Blueprint: Postgres + Redis + Web (Docker, built from `schwab_skill/Dockerfile.saas`) + Worker (Celery, same Docker image).

### Docker Compose
For local/self-hosted production:
```
docker-compose -f schwab_skill/docker-compose.saas.yml up
```

### Manual
```
uvicorn webapp.main_saas:app --host 0.0.0.0 --port 8000
celery -A webapp.tasks worker -Q scan,orders,celery --loglevel=info
alembic upgrade head
```

Port 8000 here is the SaaS API bind, not the local operator dashboard (https://127.0.0.1:8182 via `python scripts/start_local_dashboard.py`).

## Required Env Vars

Critical: `DATABASE_URL`, `REDIS_URL`, `SUPABASE_JWT_SECRET`, `SCHWAB_MARKET_APP_KEY`, `SCHWAB_ACCOUNT_APP_KEY`, `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET`, `CREDENTIAL_ENCRYPTION_KEY`.

See [[saas-infrastructure]] for the full list.

## Database Bootstrap

- Empty Postgres: `python scripts/saas_bootstrap.py`, or `SAAS_BOOTSTRAP_SCHEMA=1` for one-time auto-create on API boot
- Migrations: `SAAS_RUN_ALEMBIC=1` or `alembic upgrade head`

## Related Pages

- [[local-ops-box]] — always-on Windows mini PC (local dashboard, not Render)
- [[saas-api]] — what gets deployed
- [[saas-infrastructure]] — env vars
- [[schwab-oauth-setup]] — token setup

---

*Last compiled: 2026-12-21*
