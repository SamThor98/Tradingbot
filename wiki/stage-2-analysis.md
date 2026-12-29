---
source: Brain/Strategies/Stage 2 Analysis.md (retired 2026-12-21; content merged here, see git history)
created: 2026-04-13
updated: 2026-12-21
tags: [strategy, technical]
---

# Stage 2 Analysis

> Weinstein Stage 2 trend qualification — the optimal phase for momentum entries.

## Weinstein's Four Stages

1. **Stage 1** — Basing (accumulation)
2. **Stage 2** — Advancing (markup) — **buy here**
3. **Stage 3** — Topping (distribution)
4. **Stage 4** — Declining (markdown)

## Qualification Criteria

| Check | Env Var | Default | Logic |
|-------|---------|---------|-------|
| 52W high proximity | `STAGE2_52W_PCT` | 0.85 | Price within 15% of 52W high |
| 200 SMA trend | `STAGE2_SMA_UPWARD_DAYS` | 20 | 200-day SMA rising for 20+ days |
| SMA stack | — | — | Price > 50 SMA > 150 SMA > 200 SMA |

## Implementation

`is_stage_2(df)` in `stage_analysis.py`. `add_indicators(df)` adds the 50/150/200 SMA columns (plus 50-day average volume and ATR-14) to the price DataFrame, using TA-Lib when available and falling back to pandas.

## Why These Thresholds

- **85% of 52W high**: ensures the stock is in an uptrend, not a deep pullback
- **20 days upward SMA**: confirms the trend is sustained, not a short-term bounce
- Conservative defaults; tighten for higher selectivity, loosen for broader scans

## Tuning

- Raise `STAGE2_52W_PCT` to 0.90+ for breakout-oriented (fewer signals)
- Lower `STAGE2_SMA_UPWARD_DAYS` to 10 for faster detection (more noise)
- Scanner diagnostics show `stage2_fail` count

## Related Pages

- [[vcp-detection]] — next filter after Stage 2
- [[signal-scanner]] — Stage A first-pass filter
- [[scanner-tunables]] — env var reference
- [[scan-catalog]] — dashboard grouping of this sleeve as "Stage 2 / VCP breakout"
- [[horizon-strategies]] — extra sleeves do not replace this live gate
- [[invented-edge-swarm]] — Unused-mechanism research swarm; live Stage 2 unchanged

---

*Last compiled: 2026-12-21*
