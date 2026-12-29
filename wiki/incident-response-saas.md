---
source: Brain/Runbooks/Incident Response SaaS.md (retired 2026-12-21; content merged here, see git history)
created: 2026-04-14
updated: 2026-12-21
tags: [runbook, incident, saas, ops]
---

# Incident Response SaaS

> Operational playbook for SaaS incidents affecting availability, safety, or tenant isolation.

## Severity

- SEV-1: full outage, cross-tenant risk, or live-trade safety risk
- SEV-2: major degradation (queue backlog, degraded scans/orders, billing webhooks failing)
- SEV-3: partial degradation with workaround

## Response Flow

1. Acknowledge and assign incident commander
2. Stabilize (enable kill switch if execution risk exists)
3. Triage with health, queue, and dependency signals
4. Mitigate with the smallest safe change
5. Recover and validate
6. Publish postmortem within 24 hours

## Core Checks

- API liveness/readiness: `GET /api/health/live`, `GET /api/health/ready`
- Worker pressure: Celery queue depth and active tasks
- Redis connectivity: `redis` field in the readiness payload (from `redis_ping()`)
- DB connectivity: `SELECT 1` and Alembic head check

## Scenario Playbooks

### Redis Down / Degraded
Expected: rate limits fail closed in production-like envs, so scans/orders may be rejected.
1. Confirm Redis endpoint health.
2. Scale/restart the Redis service.
3. Keep fail-closed mode: leave `SAAS_RATE_LIMIT_FAIL_OPEN` unset/false. When `ENV`/`APP_ENV` is `prod`, `production`, or `staging`, unset means fail closed; in other envs an unset value fails open, so set it explicitly to false there.
4. Recheck `/api/health/ready`.

### Postgres Down / Slow
1. Confirm DB connectivity from API and worker.
2. Enable maintenance mode for write-heavy endpoints if required.
3. Fail over or restore per [[backup-restore]].
4. Verify Alembic head and API read paths.

### Celery Backlog / Stuck Tasks
1. Inspect queue depth and worker concurrency settings.
2. Scale worker count or reduce scan concurrency env vars.
3. Check for repeated task failure patterns.
4. Replay failed user-visible jobs where safe.

### JWT Verification Failures
1. Confirm `SUPABASE_JWT_SECRET`, `SUPABASE_JWT_AUDIENCE`, `SUPABASE_JWT_ISSUER`.
2. Validate Supabase project URL and JWKS accessibility.
3. Roll forward config and verify `/api/me`.

### Stripe Webhook Failures
1. Validate `STRIPE_WEBHOOK_SECRET`.
2. Confirm webhook signature header and retries.
3. Replay failed events after the fix.

## Communications

- SEV-1 updates every 15 minutes
- SEV-2 updates every 30 minutes
- Include impact, mitigation, ETA, next update time

## Related Pages

- [[backup-restore]] — restore steps and DR targets
- [[slo-alerting]] — paging thresholds and error budget policy
- [[troubleshooting]] — diagnostics matrix

---

*Last compiled: 2026-12-21*
