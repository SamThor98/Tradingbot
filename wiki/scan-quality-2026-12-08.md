---
source: /api/scan/status job 71b0d53a8e (scan_id f3535da1421d, weekly, sp1500, strategy_ids_requested trend_breakout + weekly_swing); yfinance daily bars through 2026-12-07 for past-pick follow-up
created: 2026-12-08
updated: 2026-12-08
tags: [scan-quality, regime-gate, tracking]
---
# Scan Quality 2026-12-08

Gate-blocked again. No ranked list and no candidates for debate. Nothing was approved, rejected, restarted, edited or re-scanned.

## Job 71b0d53a8e

Started by scan desk 08:04:21 CST, completed 08:04:23 CST, signals_found 0. scan_blocked_reason bear_regime_spy_below_200sma, watchlist_size 0, stage2_fail 0 (Stage A never ran, expected when gated). strategy_ids_requested is now recorded in diagnostics: trend_breakout, weekly_swing. data_quality ok (SPY quote age 1.4 s, bar_last_date 12-07, bar_age 1 day, so the gate used the completed bar).

## SPY gate

SPY 12-07 completed close 721.14 vs SMA200 734.81 (-1.86%). Second straight completed close below the 200-day (12-04: 728.08 vs 734.65). Not bypassed.

## SEC cache

No stale flag this run, but the scan was gate-blocked so scripts/refresh_sec_cache.py was run: .sec_cache.json rewritten 08:05:42 CST.

## Past picks vs SPY through the 12-07 close (descriptive, short window)

Entry = the completed close each run used. OPCH excluded (pending cash buyout). Lists for 12-01 and 12-02 entries are the confirmed names from the 12-02 and 12-03 pages.

| run | entry date | n | SPY | mean return | mean excess | best | worst |
|---|---|---|---|---|---|---|---|
| job 5ceb26544f | 11-30 | 6 | -1.61% | +2.69% | +4.30% | PAYC +8.0% | GME +0.5% |
| job 34baa76912 | 12-01 | 8 | -2.42% | +3.79% | +6.21% | PAYC +8.9% | GME +0.4% |
| job 3264ea59b4 | 12-02 | 5 | -2.40% | +1.16% | +3.56% | HAE +2.6% | FDS -0.6% |
| job 68d9beb8df | 12-03 | 9 | -2.44% | -0.25% | +2.19% | MCK +2.4% | SWKS -4.6% |

12-03 list detail: MCK +2.4, UFPT +1.0, JKHY +0.6, COKE +0.5, ATR +0.3, COST +0.1, BSY -0.3, CAKE -2.2, SWKS -4.6. The two names below their SMA50 at entry (CAKE, SWKS) were the two worst; one week of data, worth watching rather than acting on. Every list still beats SPY in a falling tape; the 12-03 list is the first with a negative absolute mean.

## Related Pages

- [[scan-quality-2026-12-07]]
- [[scan-quality-2026-12-04]]
- [[signal-ranking]]

---

*Last compiled: 2026-12-08*
