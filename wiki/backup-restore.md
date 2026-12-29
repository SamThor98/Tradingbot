---
source: Brain/Runbooks/Backup Restore.md (retired 2026-12-21; content merged here, see git history)
created: 2026-04-14
updated: 2026-12-21
tags: [runbook, backup, restore, dr]
---

# Backup Restore

> Backup and restore contract for local and SaaS deployments.

## Recovery Objectives

- SaaS: RPO 15m / RTO 60m
- Local: RPO 24h / RTO 30m

## Backup Scope

- Postgres primary data (`DATABASE_URL`)
- Local SQLite file (`schwab_skill/webapp/webapp.db`)
- Encrypted credential rows (`user_credentials`)
- Critical secret inventory (`CREDENTIAL_ENCRYPTION_KEY`, Supabase JWT vars, Schwab + Stripe keys)
- Redis-backed idempotency/rate-limit state is ephemeral, not a source of truth; do not rely on it for recovery

## SaaS Procedure

1. Ensure managed backups are enabled.
2. Take daily logical backup (`pg_dump` custom format), or rely on platform snapshots if guaranteed:
   - `pg_dump --format=custom --no-owner --no-privileges "$DATABASE_URL" > tradingbot_$(date +%F).dump`
3. Store encrypted artifacts with 14+ day retention.
4. Run weekly restore drill in staging:
   - Create scratch DB
   - `pg_restore --clean --if-exists --no-owner --dbname "$STAGING_DATABASE_URL" tradingbot_<date>.dump`
   - `python scripts/validate_all.py --profile ci --skip-backtest --strict`

## Local Procedure

1. Stop writes to the local dashboard process.
2. Copy `schwab_skill/webapp/webapp.db` to a timestamped backup path.
3. Optionally gzip/encrypt the backup before cloud sync.
4. Keep at least 7 daily versions.

## Restore (SaaS)

1. Declare incident and freeze deploys.
2. Restore latest healthy snapshot to a replacement Postgres instance.
3. Point `DATABASE_URL` to the restored instance.
4. Run `alembic upgrade head`.
5. Validate API: `/api/health`, `/api/health/ready`, authenticated `/api/me`.
6. Resume worker traffic and monitor `/metrics` plus queue depth.

## Restore (Local)

1. Stop the local process.
2. Replace `webapp.db` with the chosen backup file.
3. Start the app and check `/api/health`.
4. Validate pending trades and scan history in the UI.

## Restore Validation

- `/api/health` and `/api/health/ready` succeed
- Auth works (`/api/me`, `/api/auth/session`, or bearer JWT path)
- Latest scan/job records present
- Pending trades and order history readable
- No migration drift (`alembic current` equals `head`)

## Escalation

- If restore exceeds RTO, switch to maintenance mode and notify users.
- If an encryption key mismatch prevents decrypting tokens, rotate/re-link Schwab tokens immediately.

## Related Pages

- [[local-ops-box]] — keep `.env`, tokens, and SQLite on internal NVMe, not USB/OneDrive
- [[deployment]] — deployment flow and environment setup
- [[troubleshooting]] — incident diagnostics
- [[saas-infrastructure]] — runtime secret/config inventory
- [[incident-response-saas]] — incident workflow that invokes restore

---

*Last compiled: 2026-12-21*
