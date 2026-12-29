---
source: /api/scan/status job 49ad40ba22 (weekly, sp1500, trend_breakout + weekly_swing); yfinance daily closes through 2026-12-14
created: 2026-12-15
updated: 2026-12-15
tags: [scan-quality, regime-gate, tracking]
---
# Scan Quality 2026-12-15

Gate-blocked again (seventh straight run). No ranked list, no candidates for debate. Nothing approved, rejected, restarted, edited or re-scanned.

## Job 49ad40ba22

Started by scan desk 07:56 CST, completed in seconds, signals_found 0, scan_blocked_reason bear_regime_spy_below_200sma, watchlist 0, Stage A never ran (expected when gated). data_quality ok. A separate default job (98a35bc9cb, 07:31 CST) was also gate-blocked.

## SPY gate

SPY 12-14 completed close 697.43 vs SMA200 735.39 (-5.16%), matches yfinance. 12-14 was -1.11%. Not bypassed.

## SEC cache

Gate-blocked, so scripts/refresh_sec_cache.py was run; passed, cache rewritten 07:58 CST.

## Past picks vs SPY through the 12-14 close (descriptive, short window)

Entry-date-close base; OPCH excluded (pending cash buyout).

| entry date | n | SPY | mean return | mean excess |
|---|---|---|---|---|
| 12-01 | 8 | -5.63% | -3.18% | +2.46% |
| 12-03 | 9 | -5.65% | -4.16% | +1.49% |

12-01: PAYC +0.7, MCK +1.0, ZBH +0.9, USPH -0.7, TMO -0.7, COST -3.8, COKE -1.6, GME -21.2.
12-03: UFPT +7.7, MCK 0.0, ATR -2.2, COST -5.4, SWKS -5.9, BSY -6.1, CAKE -9.6, JKHY -11.2, COKE -4.7.

Both lists still beat SPY (excess narrowed vs 12-11 on 12-01, widened on 12-03); GME -21.2% drives the 12-01 mean. Small sample; no ranking change.

## Related Pages

- [[scan-quality-2026-12-14]]
- [[signal-ranking]]

---

*Last compiled: 2026-12-15*
