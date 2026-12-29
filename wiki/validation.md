---
source: Brain/Runbooks/Validation.md (retired 2026-12-21; content merged here, see git history)
created: 2026-04-13
updated: 2026-12-21
tags: [runbook, validation]
---

# Validation

> Unified validation pipeline for system correctness.

Source docs: `schwab_skill/VALIDATION_MATRIX.md` (validation matrix), `schwab_skill/VALIDATION_RUNBOOK.md` (validation runbook).

## Quick Start

```bash
# Full validation (local)
python scripts/validate_all.py --profile local --strict

# Hardening (skip backtest)
python scripts/validate_all.py --profile local --strict --skip-backtest

# CI fast checks (PR/push)
python scripts/validate_signal_quality.py
python scripts/validate_scanner_parallelization.py
python scripts/validate_shadow_mode.py
python scripts/validate_hypothesis_cards.py

# CI artifact-producing
python scripts/validate_all.py --profile ci --skip-backtest --strict

# Server heavy cycle (nightly/weekly)
python scripts/run_continuous_strategy_cycle.py --strict
```

## Artifacts

Written to `schwab_skill/validation_artifacts/`:
- `continuous_validation_status.json` — current status
- `validate_all_*.json` — per-run summaries

## Dashboard

- `GET /api/status` includes `validation_status`
- `GET /api/validation/status` for detailed status

## Related Pages

- [[canary-rollout]] — validation during canary
- [[signal-quality-rollout]] — quality-specific validation
- [[agent-session-handoff]] — handoff notes must cite validators that actually ran
- [[hypothesis-cards]] — schema check inside `validate_all`; scoring does not replay history
- [[cio-brain-gaps]] — `validate_backtest.py` not run for the CIO brain pass

---

*Last compiled: 2026-12-21*
