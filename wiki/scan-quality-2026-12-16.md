---
source: /api/scan/status job 3df4a5ce18 (weekly, sp1500); webapp.db scan_results (0 rows for this job); yfinance daily closes through 2026-12-15
created: 2026-12-16
updated: 2026-12-16
tags: [scan-quality, regime-gate, tracking]
---
# Scan Quality 2026-12-16

On-demand weekly run after the 07:58 CST premarket routine missed because the PC was offline. Sam said "Yes, run the scan once my PC is back online" at 09:19 CST. The dashboard was already up (health ok, uvicorn pid 4768 started 08:50 CST), so scan desk did not start or restart it. No scan was running at 09:19 CST (status idle; last_scan was the scheduler's 08:30 CST default scan, also gate-blocked, SPY 691.40 vs SMA200 735.46). Scan desk posted the weekly scan once. It was gate-blocked. No ranked list and no candidates.

## Job 3df4a5ce18

Started 09:19:46 CST, finished 09:19:48 CST, status completed, signals_found 0, scan_results 0 rows. Diagnostics: scan_id 4c315fb65871, scan_timeframe weekly, universe_preset sp1500, scan_blocked 1, scan_blocked_reason bear_regime_spy_below_200sma, scan_allow_bear_regime False, watchlist_size 0, Stage A never ran. strategy_ids is null in the diagnostics, but the posted request carried trend_breakout and weekly_swing. data_quality ok. Headline: SPY $692.08 below 200 SMA $735.46. Not bypassed and not rerun.

## SPY gate

- In-session, used by the gate: unfinished 12-16 bar, last_daily_close 692.08, quote 692.05, bar_age_calendar_days 0, vs SMA200 735.46 (-5.90%).
- Last completed bar, 12-15: yfinance close 688.57 vs SMA200 735.40 (-6.37%). The 12-15 session fell from the 12-14 close of 697.43.
- This is the eighth completed close below the 200-day in a row (12-04, 12-07, 12-08, 12-09, 12-10, 12-11, 12-14, 12-15), and the blocked streak continues from 12-07. Both the completed close and the in-session print are below, so the block is not an in-session artifact.

## Ranked

None. No signals, so there is no completed-bar TB/WS recheck, no confirmed list and no provisional list. Stage 2 did not run because the gate stopped the scan first.

## SEC cache

The job reported data_quality ok, but a gate-blocked scan does not reach EDGAR. Scan desk ran scripts/refresh_sec_cache.py: 13 ok, QQQ and IWM CIK misses as expected, session_dq ok.

## Past picks vs SPY through the 12-15 close (descriptive, short window)

Entry = entry-date close. OPCH excluded (pending $32.05 cash buyout).

12-01 list (job 34baa76912). SPY 739.05 to 688.57, -6.83%.

| ticker | entry | 12-15 | return | excess |
|---|---|---|---|---|
| PAYC | 237.42 | 238.41 | +0.42% | +7.25% |
| TMO | 676.96 | 662.67 | -2.11% | +4.72% |
| GME | 25.61 | 20.64 | -19.41% | -12.58% |
| MCK | 1044.68 | 1043.31 | -0.13% | +6.70% |
| COKE | 214.30 | 207.33 | -3.25% | +3.58% |
| COST | 1077.06 | 1011.81 | -6.06% | +0.77% |
| USPH | 96.07 | 93.83 | -2.33% | +4.50% |
| ZBH | 105.37 | 104.67 | -0.66% | +6.17% |

Mean return -4.19%, mean excess +2.64% (was +2.46% through 12-14). 1 of 8 positive. GME is still the drag.

12-03 list (job 68d9beb8df). SPY 739.18 to 688.57, -6.85%.

| ticker | entry | 12-15 | return | excess |
|---|---|---|---|---|
| CAKE | 106.89 | 92.54 | -13.43% | -6.58% |
| SWKS | 81.94 | 76.43 | -6.72% | +0.12% |
| UFPT | 297.03 | 321.05 | +8.09% | +14.93% |
| MCK | 1054.86 | 1043.31 | -1.09% | +5.75% |
| JKHY | 172.65 | 145.03 | -16.00% | -9.15% |
| ATR | 142.23 | 135.34 | -4.84% | +2.00% |
| COST | 1095.26 | 1011.81 | -7.62% | -0.77% |
| BSY | 42.43 | 38.76 | -8.65% | -1.80% |
| COKE | 221.18 | 207.33 | -6.26% | +0.58% |

Mean return -6.28%, mean excess +0.57% (was +1.49% through 12-14). 1 of 9 positive. UFPT is the only gainer; JKHY and CAKE are the weakest. Both lists are down outright and still ahead of SPY. Sample is small; no ranking change.

## Related Pages

- [[scan-quality-2026-12-15]]
- [[scan-quality-2026-12-14]]
- [[signal-ranking]]

---

*Last compiled: 2026-12-16*
