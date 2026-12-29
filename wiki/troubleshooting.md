---
source: Brain/Runbooks/Troubleshooting.md (retired 2026-12-21; content merged here, see git history)
created: 2026-04-13
updated: 2026-12-21
tags: [runbook, troubleshooting]
---

# Troubleshooting

> Common issues and recovery paths.

Full troubleshooting guide: `schwab_skill/TROUBLESHOOTING.md`.

## Quick Diagnostics

| Check | How |
|-------|-----|
| Token health | `GET /api/health/deep` or `python healthcheck.py` |
| Scan status | `GET /api/scan/status` |
| Validation | `GET /api/validation/status` |
| System status | `GET /api/status` |

## Common Issues

### Schwab Auth Failures
Symptom: `market_token_ok: false` or `account_token_ok: false`. Re-run `python run_dual_auth.py` and complete browser auth. See [[schwab-oauth-setup]].

### Scan Blocked by Bear Regime
Symptom: `scan_blocked_reason: bear_regime_spy_below_200sma`. Wait for SPY > 200 SMA, or set `SCAN_ALLOW_BEAR_REGIME=true`. See [[signal-scanner]].

### Circuit Breaker Open
Symptom: scan or dashboard toasts `Schwab connection unstable (circuit breaker)` right after a scan or while finishing OAuth.

Cause: Stage A hits a Schwab read/connect timeout; older builds tripped the process-wide breaker on the **first** timeout and then **blocked OAuth code exchange** for five minutes.

Fix in current code: consecutive-failure threshold, one network retry, OAuth bypass + `record_success()` on a live token response. If you still see it: check network/DNS, wait for cooldown (`SCHWAB_CIRCUIT_COOLDOWN_SECONDS`, default 5 min) or restart the local dashboard process, then complete market OAuth again. See [[guardrails]], [[schwab-auth]].

### No Signals Found
Symptom: scan completes with `signals_found: 0`. Review diagnostics (`stage2_fail`, `vcp_fail`) to see where tickers are filtered. Consider loosening thresholds or expanding the watchlist. See [[scanner-tunables]].

### Data Quality Degraded
Symptom: `data_quality` is `degraded` or `stale` in scan results. Check Schwab API status, verify token freshness, and review `DATA_QUOTE_MAX_AGE_SEC`. See [[feature-flags]].

## Recovery Map

`GET /api/recovery/map?error=...&source=...` translates errors to actionable fixes; the dashboard uses it to show user-friendly error messages.

## Related Pages

- [[local-ops-box]] — sleep, USB disks, and Wi-Fi-only networking on the mini PC
- [[schwab-oauth-setup]] — auth troubleshooting
- [[schwab-auth]] — dual-session OAuth and breaker recovery
- [[guardrails]] — circuit breaker threshold and cooldown
- [[webapp-dashboard]] — health endpoints

---

*Last compiled: 2026-12-21*
