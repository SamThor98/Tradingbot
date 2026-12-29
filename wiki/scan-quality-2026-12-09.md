---
source: /api/scan/status job 0c54dcef76 (scan_id 2f6c40f5e2c2, weekly, sp1500, strategy_ids_requested trend_breakout + weekly_swing); yfinance daily bars through 2026-12-08 for the SPY check and past-pick follow-up
created: 2026-12-09
updated: 2026-12-09
tags: [scan-quality, regime-gate, tracking]
---
# Scan Quality 2026-12-09

Gate-blocked for the third straight run. No ranked list and no candidates for debate. Nothing was approved, rejected, restarted, edited or re-scanned.

## Job 0c54dcef76

Started by scan desk 08:01:18 CST, completed 08:01:20 CST, signals_found 0. scan_blocked_reason bear_regime_spy_below_200sma, watchlist_size 0, stage2_fail 0 (Stage A never ran, expected when gated). data_quality ok. regime_history_provider schwab, 289 bars.

## SPY gate

SPY 12-08 completed close 724.36 vs SMA200 735.02 (-1.45%), matching yfinance. Third straight completed close below the 200-day (12-04 728.08, 12-07 721.14). SMA200 still rising (734.81 -> 735.02). Not bypassed.

## SEC cache

Gate-blocked, so scripts/refresh_sec_cache.py was run: ok=13, fail=2 (QQQ/IWM as usual), session_dq ok, .sec_cache.json rewritten 08:02 CST.

## Past picks vs SPY through the 12-08 close (descriptive, short window)

Entry = the completed close used on the earlier pages. OPCH excluded (pending cash buyout).

| entry date | n | SPY | mean return | mean excess |
|---|---|---|---|---|
| 12-01 | 8 | -1.99% | +3.43% | +5.42% |
| 12-03 | 9 | -2.00% | -1.52% | +0.49% |

12-01 detail: PAYC +10.3, TMO +5.5, COKE +4.0, MCK +3.8, USPH +1.9, ZBH +1.9, COST +0.8, GME -0.8.
12-03 detail: MCK +2.8, UFPT +2.8, COKE +0.8, BSY +0.1, ATR -0.7, COST -0.9, CAKE -5.4, JKHY -5.9, SWKS -7.2.

The 12-03 list's edge over SPY shrank from +2.19% to +0.49% in one session. JKHY fell 6.5% on 12-08 alone. CAKE and SWKS, the two names below their SMA50 at entry, are still among the three worst. Small sample, so this is something to watch and not yet a reason to change the ranking. MCK and COKE were on both lists and are positive on both.

## Related Pages

- [[scan-quality-2026-12-08]]
- [[scan-quality-2026-12-07]]
- [[signal-ranking]]

---

*Last compiled: 2026-12-09*
