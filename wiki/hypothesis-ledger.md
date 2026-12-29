---
source: Brain/Strategies/Hypothesis Ledger.md (retired 2026-12-21; content merged here, see git history)
created: 2026-04-13
updated: 2026-12-21
tags: [strategy, calibration, learning]
---

# Hypothesis Ledger

> Tracks decision quality separately from P&L to calibrate predictive accuracy.

## Why Separate from P&L

P&L conflates signal quality with execution, sizing, and timing. The ledger isolates: "When the system said UP, did it actually go up?"

## Workflow

1. **Record**: with `HYPOTHESIS_LEDGER_ENABLED=true`, the post-scan experiment collector (`core/experiment_collector.py`) appends one row per ticker per ET date to `.hypothesis_ledger.json` on `data_quality=ok` scans. Each row carries ticker, source, `strategy_or_model_id`, `input_fingerprint`, and a structured prediction (direction, reference price, levels)
2. **Score**: run `python scripts/score_hypothesis_outcomes.py` after enough calendar time; it checks actual price movement at `HYPOTHESIS_SCORE_HORIZONS` (default T+1, T+5, T+20 trading days)
3. **Review**: with `HYPOTHESIS_SELF_STUDY_MERGE=true`, `run_self_study()` adds `hypothesis_calibration` to `.self_study.json`

PEAD paper canary names (`sleeve_id=S1`, `source=pead_canary`) are recorded from
capacity top-5 shadow admits on `data_quality=ok` scans. They are not executable.
R7 holds S1 promotion until T+5 N ≥ 40. See [[pead]].
4. **Gate**: with `HYPOTHESIS_PROMOTION_GUARD_ENABLED=true`, `scripts/decide_and_promote_advisory_model.py` vetoes advisory model promotion when the sample-weighted combined `signal_scanner` + `advisory` hit rate is below `HYPOTHESIS_PROMOTION_MIN_HIT_RATE` (0.45). `promotion_guard_reasons()` only evaluates once combined scored samples reach `HYPOTHESIS_PROMOTION_MIN_N`; below that it does not veto

## Full Reports

`python full_report.py TICKER --record-hypothesis` appends a hypothesis for the full-report conclusion when the ledger is enabled.

## Configuration

| Env Var | Default | Description |
|---------|---------|-------------|
| `HYPOTHESIS_LEDGER_ENABLED` | `false` | Enable recording |
| `HYPOTHESIS_SCORE_HORIZONS` | `1,5,20` | Trading-day horizons for scoring |
| `HYPOTHESIS_SELF_STUDY_MERGE` | `false` | Include calibration in self-study output |
| `HYPOTHESIS_PROMOTION_GUARD_ENABLED` | `false` | Gate advisory promotions on hit rate |
| `HYPOTHESIS_PROMOTION_MIN_N` | 30 | Combined scored samples before the guard evaluates |
| `HYPOTHESIS_PROMOTION_MIN_HIT_RATE` | 0.45 | Minimum combined hit rate |

## Key Files

- `hypothesis_ledger.py` — record, summarize, promotion guard
- `.hypothesis_ledger.json` — recorded predictions
- `scripts/score_hypothesis_outcomes.py` — outcome scorer
- `scripts/decide_and_promote_advisory_model.py` — checks promotion guard

## Related Pages

- [[advisory-model]] — calibration data source
- [[signal-scanner]] — source of predictions
- [[self-study]] — complementary analysis
- [[feature-flags]] — hypothesis env vars
- [[multi-sleeve-trading-system-constitution]] — R7 closed-loop promotion contract (sleeve-local N, veto rules)
- [[pead]] — S1 paper canary harvest into this ledger
- [[hypothesis-cards]] — Separate pre-registered backtest cards; the same research close copies their artifact metrics
- [[invented-edge-swarm]] — Locked PIT replay of unused mechanisms; not a live decision ledger

---

*Last compiled: 2026-12-21*
