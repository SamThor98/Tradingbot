---
source: /api/scan/status job 0a77734f0b (weekly, sp1500, strategy_ids_requested trend_breakout + weekly_swing); yfinance daily closes through 2026-12-11 for past-pick follow-up
created: 2026-12-14
updated: 2026-12-14
tags: [scan-quality, regime-gate, tracking]
---
# Scan Quality 2026-12-14

Gate-blocked again (sixth straight run). No ranked list and no candidates for debate. Nothing was approved, rejected, restarted, edited or re-scanned.

## Job 0a77734f0b

Started by scan desk 07:59:06 CST, completed in about 6 s, signals_found 0. scan_blocked_reason bear_regime_spy_below_200sma, watchlist 0, Stage A never ran (expected when gated). data_quality ok.

## SPY gate

SPY 12-11 completed close 705.29 vs SMA200 735.34 (-4.09%); close matches yfinance. 12-11 was +0.25% after the -2.93% 12-10 day. SMA200 still edging up (735.26 -> 735.34). Not bypassed.

## SEC cache

Gate-blocked, so scripts/refresh_sec_cache.py was run; .sec_cache.json rewritten 08:00 CST (15 entries refreshed in that run).

## Past picks vs SPY through the 12-11 close (descriptive, short window)

Base = entry-date close (matches the 12-11 page's 12-10 figures within 0.01 pt on the means). OPCH excluded (pending cash buyout).

| entry date | n | SPY | mean return | mean excess |
|---|---|---|---|---|
| 12-01 | 8 | -4.57% | -2.27% | +2.30% |
| 12-03 | 9 | -4.58% | -3.66% | +0.92% |

12-01 detail: PAYC +2.8, MCK +2.5, ZBH +1.3, USPH +0.3, TMO -0.8, COST -2.6, COKE -2.8, GME -18.8.
12-03 detail: UFPT +7.7, MCK +1.5, ATR -2.5, COST -4.2, SWKS -4.6, BSY -5.3, COKE -5.9, CAKE -8.6, JKHY -11.1.

Note: per-name figures differ from the chained numbers on the 12-11 page (e.g. GME, PAYC); this page recomputes directly from entry-date closes, which is the cleaner method going forward. GME's -18.8% drives most of the 12-01 list's slide. Both lists still beat SPY, but the excess has narrowed from +5.06 / +1.28 at 12-10. MCK is again positive on both lists. Small sample; not a reason to change ranking.

## Related Pages

- [[scan-quality-2026-12-11]]
- [[scan-quality-2026-12-09]]
- [[signal-ranking]]

---

*Last compiled: 2026-12-14*

