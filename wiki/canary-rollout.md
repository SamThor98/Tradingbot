---
source: Brain/Runbooks/Canary Rollout.md (retired 2026-12-21; content merged here, see git history)
created: 2026-04-13
updated: 2026-12-21
tags: [runbook, canary]
---

# Canary Rollout

> Controlled live testing of new plugins and configuration changes.

Detailed single-trade live canary procedure: `schwab_skill/CANARY_RUNBOOK.md`.

## Process

### Phase 1: Shadow (3-5 sessions)
Set plugin to `shadow` (e.g. `EXEC_QUALITY_MODE=shadow`), run normally for 3-5 trading sessions, and monitor diagnostics for stability (no sharp jump in block/error rates).

### Phase 2: Live Canary (1 week)
Promote to `live` for a reduced-size canary account/session. Run daily validation:

```
python scripts/validate_all.py --profile local --strict --skip-backtest
```

Monitor execution events against baseline.

### Phase 3: Full Rollout
If the canary week passes cleanly, enable for full production and monitor an additional week.

## Rollback

1. Switch plugin mode back to `off`
2. Re-run validation
3. Verify execution events return to baseline
4. If a strategy promotion was applied, restore prior champion params/artifact

## Weekly Checklist

- Profit factor trend (`profit_factor_net`)
- Expectancy non-negative (`avg_return_net_pct`)
- Worst drawdown within cap (`max_drawdown_net_pct`)
- Slippage/spread pressure
- Block/resize rates (event risk, regime v2, guardrails)

## Related Pages

- [[plugin-modes]] — plugins to canary
- [[validation]] — validation pipeline
- [[execution-engine]] — execution metrics
- [[multi-sleeve-phased-build-plan]] — S1 canary sits in Phase 5–7 of the multi-sleeve roadmap

---

*Last compiled: 2026-12-21*
