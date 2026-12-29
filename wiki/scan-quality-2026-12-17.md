---
source: /api/scan/status job 13cb74e631 (scan_id f04c19470c8d, weekly, sp1500, strategy_ids_requested trend_breakout + weekly_swing); webapp.db app_state last_scan and scan_results (0 rows for this job); yfinance daily closes through 2026-12-16
created: 2026-12-17
updated: 2026-12-17
tags: [scan-quality, regime-gate, tracking]
---
# Scan Quality 2026-12-17

Premarket weekly run. Gate-blocked again. No ranked list, no confirmed list, no provisional list, and no candidates for debate. Nothing was approved, rejected, restarted, edited or re-scanned.

## Job 13cb74e631

Health ok at 08:00:21 CST (uptime 83263 s). Started by scan desk 08:00:32 CST, finished 08:00:34 CST, status completed, signals_found 0. Diagnostics: scan_id f04c19470c8d, scan_timeframe weekly, universe_preset sp1500, strategy_ids_requested trend_breakout and weekly_swing, scan_blocked 1, scan_blocked_reason bear_regime_spy_below_200sma, scan_allow_bear_regime False, watchlist_size 0, stage2_fail 0 (Stage A never ran, expected when gated). Headline: "Scan blocked by regime gate: SPY $696.15 below 200 SMA $735.48." data_quality ok, no reasons. Not bypassed and not rerun.

## Source

The saved /api/scan/status payload (C:\Users\Public\scandesk\status_13cb74e631.json). app_state last_scan (updated 08:00:34 CST) is the same job: scan_id f04c19470c8d, weekly, blocked. scan_results has 0 rows for job 13cb74e631.

## SPY gate

- Gate input: bar_last_date 12-16, bar_age_calendar_days 1, last_daily_close 696.15, vs SMA200 735.48 (-5.35%). Premarket quote 704.26, also below.
- yfinance agrees: SPY 12-16 close 696.15, SMA200 735.48.
- Ninth straight completed close below the 200-day (12-04 through 12-16). The blocked streak continues from 12-07.

## SEC cache

Gate-blocked, so scripts/refresh_sec_cache.py was run: ok=13, fail=2 (QQQ and IWM CIK misses, expected), session_dq ok, freshness PASS, .sec_cache.json rewritten 08:01:54 CST.

## Past picks vs SPY through the 12-16 close (descriptive, short window)

Entry = entry-date close. OPCH excluded (pending $32.05 cash buyout). Cohorts are the confirmed lists from the 12-01 to 12-04 scan pages.

| entry | cohort | type | n | SPY | mean return | mean excess | beat SPY |
|---|---|---|---|---|---|---|---|
| 11-30 | 12-01 page, job 5ceb26544f | WS | 6 | -5.02% | -5.84% | -0.82% | 3/6 |
| 12-01 | 12-02 page, job 34baa76912 | WS | 8 | -5.80% | -2.91% | +2.90% | 6/8 |
| 12-02 | 12-03 page, job 3264ea59b4 | TB | 2 | -5.78% | -1.55% | +4.23% | 1/2 |
| 12-02 | 12-03 page, job 3264ea59b4 | WS | 8 | -5.78% | -1.83% | +3.95% | 6/8 |
| 12-03 | 12-04 page, job 68d9beb8df | WS | 9 | -5.82% | -4.99% | +0.83% | 5/9 |

Pooled by type (names repeat across cohorts): WS n=31 mean -3.80%, excess +1.85%, 20/31 beat SPY. TB n=2 mean -1.55%, excess +4.23%. No confirmed "both" names in these cohorts.

Detail:
- 11-30 WS: PAYC +0.31, COR +0.16, COKE -2.65, COST -6.13, TOST -8.26, GME -18.46.
- 12-01 WS: TMO +3.17, PAYC +1.20, USPH -0.08, MCK -0.78, COKE -1.12, ZBH -1.16, COST -5.90, GME -18.59. Mean excess was +2.64% through 12-15.
- 12-02 TB: HAE +5.09, FDS -8.19. 12-02 WS: LFST +15.06, SWKS +2.10, COR +0.15, JJSF -0.45, MCK -1.77, COKE -3.83, COST -7.04, GME -18.84.
- 12-03 WS: UFPT +10.58, MCK -1.73, SWKS -3.69, COKE -4.20, ATR -4.57, COST -7.46, BSY -8.84, CAKE -11.01, JKHY -14.02. Mean excess was +0.57% through 12-15.

Every cohort is down outright. Three of four cohorts still beat SPY; the 11-30 cohort now trails it. GME (after its 12-08 earnings drop) is the drag on the 11-30, 12-01 and 12-02 lists. UFPT and LFST are the strongest. Small, overlapping samples; no ranking change.

## Related Pages

- [[scan-quality-2026-12-16]]
- [[scan-quality-2026-12-15]]
- [[signal-ranking]]

---

*Last compiled: 2026-12-17*
