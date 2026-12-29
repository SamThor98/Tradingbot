---
source: webapp.db (scan_results job e669a8ec12 = 0 rows; app_state last_scan scan_id 4c6d88c51d4d); /api/scan/status snapshot; scheduler log main_scheduler_2026-12-07.log; yfinance daily bars through 2026-12-04 for the SPY gate and past-pick follow-up
created: 2026-12-07
updated: 2026-12-07
tags: [scan-quality, regime-gate, tracking, data-quality]
---
# Scan Quality 2026-12-07

Gate-blocked day. No ranked list and no candidates for debate. Nothing was posted, approved, rejected, restarted, edited or re-scanned by scan desk.

## Job e669a8ec12

Started 09:47:57 CST, finished 09:47:59 CST (28 seconds reported, about 2.6 seconds wall), status completed, signals_found 0, scan_results 0 rows. Not started by scan desk. Diagnostics: scan_id 4c6d88c51d4d, scan_timeframe weekly, universe_preset sp1500, scan_blocked 1, scan_blocked_reason bear_regime_spy_below_200sma, scan_allow_bear_regime False, watchlist_size 0, Stage A never ran. strategy_ids is not recorded in the diagnostics (null), so whether the request carried trend_breakout plus weekly_swing cannot be confirmed from the job; the gate stopped it before any strategy ran. last_scan is now this blocked weekly job (updated 09:47:59 CST).

The scheduler's daily default scan at 08:30 CST was also blocked by the regime gate (SPY below 200 SMA), so the premarket scan produced 0 signals as well.

## SPY gate

- Last completed bar, 12-04: SPY 728.08 vs SMA200 734.65 (-0.89%), SMA50 753.89. The 12-04 session was -1.50% (12-03 close 739.18 vs SMA200 734.43 was above).
- In-session 12-07 (job's gate input): SPY 722.09 vs SMA200 734.81. 12-07 bar last_daily_close 722.10, quote 722.13, bar_age 0 (unfinished bar).
- The gate is below the 200-day on both the completed 12-04 bar and the in-session print. Not bypassed.

## Ranked

None. No scan_results rows exist for job e669a8ec12, and the completed-bar recheck has nothing to recheck.

## Data flags

The job reported data_quality degraded: sec_cache_stale_age_h_73.2_gt_72.0 (SEC cache last written 12-04 08:35 CST, over the 72 hour limit because no scan got past the gate since). Scan desk ran scripts/refresh_sec_cache.py afterwards: 13 ok, QQQ and IWM CIK misses as usual, session_dq ok, cache fresh.

## Past picks vs SPY through the 12-04 close (descriptive, short window)

SPY fell from 739 to 728 over the 12-01 to 12-04 window. Entry = the completed close each run used. OPCH is left out of the means because it is a pending $32.05 cash buyout and should not have been listed. Excess is the pick's return minus SPY's over the same dates.

| run | entry date | SPY | picks (mean excess ex-OPCH) | mean return | worst |
|---|---|---|---|---|---|
| job 5ceb26544f (7) | 11-30 | -0.66% | +3.22% (n=6) | +2.56% | GME -1.45% |
| job 34baa76912 (9) | 12-01 | -1.48% | +4.77% (n=8) | +3.29% | GME -1.60% |
| job 3264ea59b4 (6) | 12-02 | -1.46% | +2.83% (n=5) | +1.37% | none negative |
| job 68d9beb8df (9) | 12-03 | -1.50% | +2.65% (n=9) | +1.15% | SWKS -0.31% |

Best single picks: PAYC +7.2% from 11-30 and +8.1% from 12-01 (excess +7.8% and +9.6%), UFPT +3.6% from 12-03, TMO +4.3% from 12-01. COST (earnings 12-10) is at 1105.04, +0.9% to +2.6% depending on entry. GME reports 12-08 and is -0.2% to -1.6% across runs. Every list beat SPY because SPY fell; most of the picks still rose in absolute terms.

## Related Pages

- [[scan-quality-2026-12-04]]
- [[scan-quality-2026-12-03]]
- [[scan-quality-2026-12-02]]
- [[scan-quality-2026-12-01]]
- [[signal-ranking]]

---

*Last compiled: 2026-12-07*
