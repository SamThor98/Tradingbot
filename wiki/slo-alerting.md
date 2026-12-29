---
source: Brain/Runbooks/SLO and Alerting.md (retired 2026-12-21; content merged here, see git history)
created: 2026-04-14
updated: 2026-12-21
tags: [runbook, slo, sli, alerting]
---

# SLO Alerting

> Service level objectives, indicators, and paging thresholds for production.

## Core SLIs

- API availability: successful `/api/health/ready` responses
- Scan success ratio: successful scan tasks / queued scan tasks
- Order execution success ratio: executed orders / approved trade attempts
- Queue latency: p95 time from task queued to completion (scan/order)
- API 5xx error rate: 5xx responses / total API requests

## Initial Targets

- Availability: 99.5% monthly
- Scan success: >=97% daily
- Order success: >=99% daily
- Queue latency p95: <=120s scans, <=30s orders
- API 5xx rate: <1% per 15m window

## Paging Thresholds

- Readiness failing >5m
- API 5xx >2% for 10m
- Scan backlog >100 tasks for 10m
- Order backlog >20 tasks for 5m
- Stripe webhook failures >5 consecutive

## Alert Routing

1. Primary: pager/on-call system
2. Secondary: Discord notifications
3. Escalate after 15 minutes with no ack

## Error Budget Policy

- >50% burn in first half of month: freeze non-essential launches
- >80% burn anytime: release freeze until mitigations reviewed

## Dashboard Requirements

- API request volume, latency, and error rate
- Celery queue depth by queue
- Task success/failure counters
- Dependency health (DB/Redis/JWKS)

## Release Gate Linkage

Before production promotion:

1. Last 24h SLOs within targets
2. No unresolved SEV-1/SEV-2 incidents
3. Validation profile passes (`python scripts/validate_all.py --profile ci --strict`)

## Related Pages

- [[incident-response-saas]] — incident workflow
- [[backup-restore]] — recovery operations
- [[validation]] — pre-release validation gates

---

*Last compiled: 2026-12-21*
