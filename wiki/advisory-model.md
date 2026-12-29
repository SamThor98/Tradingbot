---
source: Brain/Architecture/Advisory Model.md (retired 2026-12-21; content merged here, see git history)
created: 2026-04-13
updated: 2026-12-21
tags: [architecture, model, calibration]
---

# Advisory Model

> Calibrated P(up in 10 days) probability scoring overlaid on scanner signals.

## Purpose

Phase 1 is advisory-only: it adds a calibrated `P(up_10d)` estimate to each scan signal without changing execution behavior. It helps with signal ranking and human decision-making.

## How It Works

- Trained on historical signal outcomes
- `score_signal_advisory()` in `advisory_model.py` loads the model artifact and computes `P(up_10d)` for each signal during Stage B enrichment
- Confidence bands (`_confidence_bucket`): HIGH (>= 0.62), MEDIUM (>= 0.52), LOW (< 0.52)
- Results appear in signal payloads under the `advisory` key
- Model artifact at `ADVISORY_MODEL_PATH` (default `advisory_model_v1.json`, resolved relative to `schwab_skill/`); `artifacts/advisory_model_v1.json` is still checked as a compatibility fallback

## Features Used

`FEATURE_COLUMNS` in `advisory_model.py`:

- Signal score (composite technical score)
- Stage 2 / VCP structure: `pct_from_52w_high`, `avg_vcp_volume_ratio`, `close_vs_sma50_pct`, `close_vs_sma200_pct`
- Volatility and momentum: `atr_pct`, `ret_5d_prev`, `ret_20d_prev`, `volume_ratio`
- Sector relative strength (`sector_rel_21d`)
- SEC risk (`sec_risk_score`)
- `miro_continuation_prob` and `miro_bull_trap_prob` (from [[mirofish-engine]] output; default 0.5 when absent)

## Configuration

| Env Var | Default | Description |
|---------|---------|-------------|
| `ADVISORY_MODEL_ENABLED` | true | Enable advisory scoring |
| `ADVISORY_MODEL_PATH` | `advisory_model_v1.json` | Model artifact |
| `ADVISORY_CONFIDENCE_HIGH` | 0.62 | High confidence threshold |
| `ADVISORY_CONFIDENCE_LOW` | 0.52 | Medium confidence threshold |
| `ADVISORY_REQUIRE_MODEL` | false | Fail validation if model missing |

## Champion/Challenger

- Champion model serves production scores
- Challenger tested via A/B in [[hypothesis-ledger]]
- Promotion gated on `HYPOTHESIS_PROMOTION_MIN_HIT_RATE` (0.45)
- Scripts: `scripts/decide_and_promote_advisory_model.py`

Workflow (from `schwab_skill/`):

1. Train challenger: `python scripts/train_and_evaluate_challenger.py --profile promotion`
2. Evaluate: `python scripts/decide_and_promote_advisory_model.py --strict --promotion`
3. Approve: `python scripts/promotion_ledger.py append --target advisory_model --reason "<why>"`
4. Promote: `python scripts/decide_and_promote_advisory_model.py --strict --promotion --apply --notify`

`--apply` is blocked without a signed ledger entry for target `advisory_model`. The legacy `MANUAL_PROMOTION_APPROVED=1` knob still works but is deprecated.

## Key Files

- `schwab_skill/advisory_model.py`
- `schwab_skill/ADVISORY_MODEL_SPEC.md` — full specification

## Related Pages

- [[signal-scanner]] — advisory scoring in Stage B
- [[signal-ranking]] — P(up) overlays composite score
- [[hypothesis-ledger]] — calibration data source
- [[feature-flags]] — advisory config vars

---

*Last compiled: 2026-12-21*
