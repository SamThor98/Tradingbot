---
source: Brain/Strategies/VCP Detection.md (retired 2026-12-21; content merged here, see git history)
created: 2026-04-13
updated: 2026-12-21
tags: [strategy, technical]
---

# VCP Detection

> Volume Contraction Pattern (Mark Minervini) — identifies stocks where selling pressure is exhausted before breakout.

## The Pattern

1. Stock in uptrend ([[stage-2-analysis]])
2. Price consolidates in tightening ranges
3. Volume contracts progressively
4. Breakout on expanding volume signals institutional accumulation

## Configuration

| Env Var | Default | Logic |
|---------|---------|-------|
| `VCP_DAYS` | 4 | Consecutive days with volume below 50-day average |

## Implementation

`check_vcp_volume(df)` in `stage_analysis.py` compares each of the last `VCP_DAYS` daily volumes to the 50-day volume moving average; every one must be below it.

## Why Volume Contraction Matters

- Declining volume during consolidation means sellers are running out
- When buyers return on increased volume, the breakout is more likely to sustain
- Combined with [[stage-2-analysis]], this filters for higher-probability setups

## Breakout Confirmation

- `BREAKOUT_CONFIRM_ENABLED` (default true) — require intraday price above prior high
- `BREAKOUT_CONFIRM_MIN_TIME` (default 570 = 9:30 AM ET, minutes from midnight) — the check applies only at or after this time
- `QUALITY_REQUIRE_BREAKOUT_VOLUME` (default false) — compare entry volume with the 50-day average that includes the entry bar; `QUALITY_BREAKOUT_VOLUME_MIN_RATIO` (default 0.90) is the floor. In soft mode a miss is one reason. Hard mode drops it alone. `expansion_volume_ratio` (entry volume over the 50-day average of the bars before the entry) is recorded and is not a gate.

## Tuning

- Increase `VCP_DAYS` to 6-8 for stricter (fewer but higher-quality signals)
- Decrease to 2-3 for looser (more signals, more noise)
- Diagnostics show `vcp_fail` count

## Related Pages

- [[vcp-invalidation-exit]] — replay of skipping the VCP exit under grace; not live
- [[stage-2-analysis]] — prerequisite for VCP
- [[signal-scanner]] — VCP is second filter in Stage A
- [[scanner-tunables]] — env var reference
- [[scan-catalog]] — VCP described as part of the live daily breakout sleeve
- [[horizon-strategies]] — VCP hard gate is skipped for horizon-only admits

---

*Last compiled: 2026-12-21*
