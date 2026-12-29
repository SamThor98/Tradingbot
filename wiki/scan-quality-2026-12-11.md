---
source: /api/scan/status job b441c9d3f2 (weekly, sp1500, strategy_ids_requested trend_breakout + weekly_swing); yfinance daily bars through 2026-12-10 for the SPY check and past-pick follow-up
created: 2026-12-11
updated: 2026-12-11
tags: [scan-quality, regime-gate, tracking]
---
# Scan Quality 2026-12-11

Gate-blocked again (fifth straight run counting 12-10). No ranked list and no candidates for debate. Nothing was approved, rejected, restarted, edited or re-scanned.

## Job b441c9d3f2

Started by scan desk 08:02:16 CST, completed within about 15 s, signals_found 0. scan_blocked_reason bear_regime_spy_below_200sma, watchlist 0, Stage A never ran (expected when gated). data_quality ok.

## SPY gate

SPY 12-10 completed close 703.50 vs SMA200 735.26 (-4.32%), matching yfinance. 12-10 was a -2.93% day (12-09 close 724.75). SMA200 still edging up (735.21 -> 735.26). Not bypassed.

## SEC cache

Gate-blocked, so scripts/refresh_sec_cache.py was run; .sec_cache.json rewritten 08:04 CST.

## Past picks vs SPY through the 12-10 close (descriptive, short window)

Chained from the 12-09 page's returns with the 12-08 -> 12-10 move. OPCH excluded (pending cash buyout).

| entry date | n | SPY | mean return | mean excess |
|---|---|---|---|---|
| 12-01 | 8 | -4.81% | +0.25% | +5.06% |
| 12-03 | 9 | -4.82% | -3.54% | +1.28% |

12-01 detail: PAYC +6.4, MCK +3.5, TMO -0.4, ZBH -0.7, USPH -0.9, COST -1.0, GME -1.5, COKE -3.4.
12-03 detail: MCK +2.5, UFPT +1.1, COST -2.7, ATR -2.8, BSY -4.1, CAKE -5.3, JKHY -6.2, COKE -6.4, SWKS -8.0.

Both lists still beat SPY through the selloff, but in absolute terms the 12-03 list is down. MCK is the only name positive on both lists. CAKE and SWKS (below SMA50 at entry) remain among the worst. Small sample; not a reason to change ranking yet.

## Related Pages

- [[scan-quality-2026-12-09]]
- [[scan-quality-2026-12-08]]
- [[signal-ranking]]

---

*Last compiled: 2026-12-11*
