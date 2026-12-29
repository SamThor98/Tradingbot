---
source: /api/scan/status job 7571ff7cc2 (scan_id 955bcc5e75e5, weekly, sp1500, strategy_ids_requested trend_breakout + weekly_swing); webapp.db app_state last_scan and scan_results (0 rows for this job); yfinance daily closes through 2026-12-17
created: 2026-12-18
updated: 2026-12-18
tags: [scan-quality, regime-gate, tracking]
---
# Scan Quality 2026-12-18

Premarket weekly run. Gate-blocked again. No ranked list, no confirmed list, no provisional list, and no candidates for debate. Nothing was approved, rejected, restarted, edited or re-scanned.

## Job 7571ff7cc2

Health ok at 07:57:48 CST (uptime 169509 s). A first POST at 07:58:21 CST was rejected with HTTP 422 (PowerShell stripped the JSON quotes from the inline body), so no job started and status still showed yesterday's 13cb74e631. Scan desk re-posted the same request from a JSON file at 07:58:33 CST: started 07:58:33 CST, finished 07:58:35 CST, status completed, signals_found 0. Diagnostics: scan_id 955bcc5e75e5, scan_timeframe weekly, universe_preset sp1500, strategy_ids_requested trend_breakout and weekly_swing, scan_blocked 1, scan_blocked_reason bear_regime_spy_below_200sma, scan_allow_bear_regime False, watchlist_size 0, stage2_fail 0 (Stage A never ran, expected when gated). Headline: "Scan blocked by regime gate: SPY $719.14 below 200 SMA $735.65." data_quality ok, no reasons. Not bypassed and not rerun.

## Source

The saved /api/scan/status payload (C:\Users\Public\scandesk\status_2026-12-18.json). app_state last_scan (updated 07:58:35 CST) is the same job: scan_id 955bcc5e75e5, weekly, blocked. scan_results has 0 rows for job 7571ff7cc2; the newest scan_results job is still 68d9beb8df from 12-04.

## SPY gate

- Gate input: bar_last_date 12-17, bar_age_calendar_days 1, last_daily_close 719.14, vs SMA200 735.65 (-2.24%). Premarket quote 715.09, also below.
- yfinance agrees: SPY 12-17 close 719.14, SMA200 735.65. SPY rose 3.30% on 12-17 from 696.15, its largest up day of this drawdown, and is still 2.24% under the 200-day.
- Tenth straight completed close below the 200-day (12-04 through 12-17). The blocked streak continues from 12-07.

## Ranked

None. No signals, so there is no completed-bar TB/WS recheck, no confirmed list and no provisional list. Stage 2 did not run because the gate stopped the scan first, so the universe and stage2_fail checks do not apply.

## Data problems

None beyond the gate. data_quality ok, bars not stale (bar_age 1 calendar day), SPY quote age 13 s at scan start. watchlist_size 0 is the gated state, not a short watchlist. No pending_trades created since 12-05 and the orders table is empty, so no executable signals.

## SEC cache

Gate-blocked, so scripts/refresh_sec_cache.py was run: ok=13, fail=2 (QQQ and IWM CIK misses, expected), session_dq ok, freshness PASS, .sec_cache.json rewritten 07:59:36 CST.

## Past picks vs SPY through the 12-17 close (descriptive, short window)

Entry = entry-date close. OPCH excluded (pending $32.05 cash buyout). Cohorts are the confirmed lists from the 12-01 to 12-04 scan pages.

| entry | cohort | type | n | SPY | mean return | mean excess | excess thru 12-16 | beat SPY |
|---|---|---|---|---|---|---|---|---|
| 11-30 | 12-01 page, job 5ceb26544f | WS | 6 | -1.88% | -5.05% | -3.17% | -0.82% | 2/6 |
| 12-01 | 12-02 page, job 34baa76912 | WS | 8 | -2.69% | -2.45% | +0.24% | +2.90% | 6/8 |
| 12-02 | 12-03 page, job 3264ea59b4 | TB | 2 | -2.67% | -1.60% | +1.07% | +4.23% | 1/2 |
| 12-02 | 12-03 page, job 3264ea59b4 | WS | 8 | -2.67% | -1.76% | +0.91% | +3.95% | 5/8 |
| 12-03 | 12-04 page, job 68d9beb8df | WS | 9 | -2.71% | -5.40% | -2.69% | +0.83% | 2/9 |

Pooled by type (names repeat across cohorts): WS n=31 mean -3.63%, excess -1.10% (was +1.85% through 12-16), 15/31 beat SPY. TB n=2 mean -1.60%, excess +1.07% (was +4.23%). No confirmed "both" names in these cohorts.

Detail (returns from entry close to 12-17 close):
- 11-30 WS: COR +0.15, PAYC -0.30, COKE -1.93, COST -5.56, TOST -5.69, GME -16.97.
- 12-01 WS: TMO +5.18, PAYC +0.58, USPH -0.04, COKE -0.40, ZBH -1.17, MCK -1.32, COST -5.33, GME -17.10.
- 12-02 TB: HAE +7.18, FDS -10.37. 12-02 WS: LFST +14.05, SWKS +1.80, COR +0.13, JJSF -0.82, MCK -2.31, COKE -3.12, COST -6.47, GME -17.36.
- 12-03 WS: UFPT +7.53, MCK -2.27, COKE -3.50, SWKS -3.97, ATR -6.51, COST -6.90, CAKE -9.53, BSY -10.06, JKHY -13.41.

On 12-17 SPY rose 3.30% while most of these names barely moved or fell: of the 20 distinct names, 11 lagged SPY's day, e.g. UFPT -2.76%, FDS -2.38%, ATR -2.03%, BSY -1.34%; only TOST (+2.80%) came close to SPY. The earlier excess came largely from the picks falling less than SPY in the selloff, and one rebound day erased it for the pooled WS set. Every cohort is still down outright; only the 12-01 and 12-02 cohorts still edge SPY. Small, overlapping samples and one day; no ranking change.

## Related Pages

- [[scan-quality-2026-12-17]]
- [[scan-quality-2026-12-16]]
- [[bt-2026-10-22-trend-breakout-vs-weekly-swing]]
- [[signal-ranking]]

---

*Last compiled: 2026-12-18*