---
source: schwab_skill/webapp/webapp.db (morning interrupted weekly job 7ca4ea2dcf / scan_id 661c365f41eb, 0 scan_results; completed afternoon weekly job 5ceb26544f / scan_id 2518427f425f, 42 scan_results; earlier 08:49 last_scan daily scan_id 28aa2a867f24 was a different job); /api/scan/status snapshots logs/scan_status_2026-12-01-rerun.json and scan_status_live.json; yfinance daily bars through 2026-11-30 for completed-bar TB/WS recheck, ATR14, earnings, and cohort follow-up
created: 2026-12-01
updated: 2026-12-01
tags: [scan-quality, ranking, tracking, shadow, trend-breakout, weekly-swing, data-quality, interrupted-scan]
---
# Scan Quality 2026-12-01

> Morning: scan desk on-demand weekly run after the 08:05 routine missed because the PC was offline. Sam said "run scan" at 08:09 CST. The dashboard was already up, so it was not started or restarted by scan desk. Weekly job 7ca4ea2dcf (scan_id 661c365f41eb) started at 08:08:42 CST, got past the regime gate, and was still evaluating the universe at 09:13:22 CST when the dashboard process disappeared and a new dashboard and scheduler came up. That job never wrote scan_results. Sam said "Redo it and make sure it finishes" at 10:07 CST. The afternoon rerun, weekly job 5ceb26544f (scan_id 2518427f425f), ran 10:07:58-10:52:47 CST on the existing 09:13 dashboard (uvicorn pid 20580) and finished with 42 official signals / 42 scan_results rows. Ranking below is from that completed job only, rechecked on completed 11-30 daily bars and the week ending 11-27. Cohort follow-up is still marked to the 11-30 close. Scan desk did not POST a third scan and did not restart anything.

## Dashboard (no start or restart by scan desk)

Health at 08:10:55 CST: GET /api/health returned ok, version 0.2.0, uptime 147 seconds, curl exit 0. The process on 127.0.0.1:8182 was uvicorn pid 13608, started 08:08:26 CST, under scripts/start_local_dashboard.py --no-pull (starter pid 19668, started 08:08:25 CST). This scan-desk session did not start that process. Working set at first check was already 700 MB (private 1536.7 MB).

The scheduler was left alone at the start of the run: run_scheduler_forever.ps1 pid 7212 and main.py pid 12500, both started 11-30 17:29 CST.

Job 7ca4ea2dcf was already running at 08:11:24 CST (started 08:08:42 CST), so scan desk did not POST a second scan. /api/scan/status stayed a 303-304 byte running payload with empty diagnostics for the entire job, which is why progress had to be judged from CPU, cache writes, and feature_store.

## Weekly job 7ca4ea2dcf / scan_id 661c365f41eb — did not complete

- Started 08:08:42 CST. Last feature_store write was 09:13:22 CST (ticker KMT). Last running status poll was 09:13:14 CST, elapsed 3871 seconds (64.5 minutes), uvicorn working set about 855 MB. By 09:13:59 CST port 8182 was served by a new uvicorn pid 20580 and status was idle. Health on the new process at 09:19:24 CST showed uptime 344 seconds, consistent with a 09:13:38 CST start (scripts/start_local_dashboard.py --no-pull --no-sync-env, starter pid 10716). A new scheduler wrapper also started at 09:13:34 CST (pid 10944). Scan desk did not restart either process. Windows Application/System logs in the 08:00-09:30 window had no bugcheck, unexpected shutdown, or Python Application Error. The restarter's parent pid 8300 was already gone.
- The job was not regime-blocked. It wrote 1187 of about 1502 feature_store rows between 08:20:23 and 09:13:22 CST (910 stage2_fail, 9 stage2 pass, 250 entry_timing_blocked, plus a handful of df_empty / too_few_candles / bars_stale). Uvicorn CPU stayed busy through 09:10 (about 4.7-5.5 CPU-seconds per 3-second sample). .earnings_cache.json and webapp.db were still being written at 09:13:28 / 09:13:24. This was still working, not hung, when the process disappeared.
- scan_results has 0 rows for job_id 7ca4ea2dcf. The nine Stage 2 passes in the incomplete feature store (AMZN, AZTA, BRKR, CBOE, CHYM, DKS, OKE, SMTC, TRGP) are mid-scan features only: no signal scores, no Altman screen, and no completed shortlist. They are not ranked and are not confirmed or provisional candidates.
- Memory: working set was about 700 MB shortly after start, mostly 870-890 MB from about 08:22 onward, and 855-887 MB in the last running minutes. The historical 2.8 GB Stage A spike was not observed on this run. Private bytes stayed around 1750-1800 MB.
- Because the weekly job left no official results, there is no stretch/Altman/buyout ranking table and no completed-bar TB recheck from this scan.

## last_scan is a different job (daily default, do not rank as today's weekly list)

At 08:49:03 CST, last_scan was overwritten by the scheduler's daily default SP1500 scan (scan_id 28aa2a867f24, scan_timeframe=daily, no strategy_ids, watchlist 1502, Stage A 8/8, signals_found=1). That scan ran about 08:18-08:56 CST (data_quality=ok, Discord notification sent by the scheduler, not by scan desk). SPY 736.05 vs SMA200 733.87 on that job, which used an in-session Tuesday print and was not blocked. The one name was KNTK at 57.59, +7.0% vs SMA50 53.82, SMA200 50.15, score 27.76. The scheduler log says it was suppressed (tier=LOW, conviction=0). Altman z 1.10 is below the 1.81 distress line, so it would have been excluded anyway. This is not a weekly-swing or completed-bar confirmed name, and it must not be treated as the weekly job's output.

prev_scan is still the 11-19 daily scan. No weekly completed payload replaced last_scan at that morning check.

After the afternoon rerun finished at 10:52:47 CST, last_scan was this weekly job (scan_id 2518427f425f, scan_timeframe=weekly, strategy_ids trend_breakout and weekly_swing, signals_found=42). Rank from job 5ceb26544f status/scan_results, not from the 08:49 daily overwrite, and not from last_scan if a later scheduler job overwrites it again.

## Ranked (morning job 7ca4ea2dcf)

No confirmed table and no provisional list from the interrupted morning weekly job.

## Weekly job 5ceb26544f / scan_id 2518427f425f — completed (afternoon rerun)

Posted once on the already-idle 09:13 dashboard (uvicorn pid 20580, start_local_dashboard.py --no-pull --no-sync-env). Started 10:07:58 CST, finished 10:52:47 CST (44 minutes 49 seconds). The poller logged completed job=5ceb26544f elapsed=2730 sigs=42 at 10:53:29 CST. Status payload 1,120,665 bytes, HTTP 200. scan_results has 42 rows for this job_id. Feature store maps to scan_id 2518427f425f. Scan desk did not POST again and did not restart the dashboard or scheduler. Uvicorn pid 20580 was still alive after the job, working set about 877 MB.

Not regime-blocked. Params: universe_preset=sp1500, scan_timeframe=weekly, strategy_ids trend_breakout and weekly_swing, scan_allow_bear_regime=False, regime_bullish=True, watchlist_size=1502. Stage 2 ran: stage2_fail=1191 (feature_store pass 172 / fail 1191 / None 288). Other feature-store decisions included entry_timing_blocked 267, quality_filtered 12, df_empty 11, too_few_candles 2, bars_stale 4, and pts_52w_cap_blocked 4. stage_a_candidates=118, shortlisted=63, stage_a_pruned=0, horizon_admitted=95, live_signal_count=3. Official signals_found=42. All 42 official signals are labeled both (top_live=trend_breakout, and every one also passed weekly_swing). data_quality=ok.

The job used an unfinished 12-01 session bar for the gate and for signals (bar_last_date=2026-12-01, bar_age_calendar_days=0, last_daily_close=738.99, quote_last=738.98). Gate SPY 738.95 vs SMA200 733.89, so it ran. The last completed close, 11-30, was SPY 732.92 vs yfinance SMA200 733.60 (0.68 points / 0.09% below). TB and both legs were therefore rechecked on 11-30 completed daily bars only. WS confirmation uses the completed week ending 11-27.

Memory: working set started near 166 MB, ran mid-scan around 200-250 MB, spiked near 1419 MB working set / 1873 MB private around 10:36, then settled near 877-915 MB. PR #66 is still unmerged. CPU was almost flat about 10:43-10:51, then the job resumed and finished; webapp.db wrote at 10:52:02. That pause recovered, so it is not treated as a hang.

## Ranked (rerun job 5ceb26544f; completed 11-30 close)

setup_confidence is treated as neutral and signal_score is not used as an edge. Names more than about 8% above SMA50 on the 11-30 close, Altman z below 1.81 / distress, or announced cash-buyout/merger targets are excluded. Sort is lowest stretch above SMA50 on that completed close. Stops are the 11-30 close times (1 - scan stop_pct). ATR14 and earnings are from yfinance. No announced cash-buyout screen hit was applied from the payload; KNTK had 8-K 1.01 material-agreement language, which is not treated as a buyout.

On completed 11-30 daily bars, only AZTA still passed the TB rule, and it is +25.56% stretched, so it is not ranked. Every name in the table failed completed-bar TB. All seven still triggered WS on the week ending 11-27, so the confirmed list is WS only.

| ticker | setup | conf | close 11-30 | SMA50 | SMA200 | stop | stretch | ATR14 | earnings | why ranked |
|---|---|---|---|---|---|---|---|---|---|---|
| PAYC | WS | 60.81 | 239.51 | 243.10 | 174.88 | 215.19 | -1.48% | 8.20 | 2027-02-10 | Lowest stretch (below SMA50). First WS fire week ending 11-27 (fresh). Altman 2.04. TB does not pass the 11-30 recheck. |
| GME | WS | 45.00 | 25.57 | 25.35 | 22.91 | 23.44 | +0.88% | 0.96 | 2026-12-08 | Next-lowest stretch. WS since the week ending 10-23. Altman 2.38. Earnings in a week. TB does not pass the 11-30 recheck. |
| COR | WS | 81.12 | 348.85 | 332.63 | 316.29 | 328.87 | +4.88% | 8.02 | 2027-02-03 | Inside ~8%. First WS fire week ending 11-20. Altman unavailable in the scan payload. SMA200 not rising. TB does not pass the 11-30 recheck. |
| TOST | WS | 64.15 | 34.26 | 32.15 | 29.65 | 30.78 | +6.55% | 1.41 | 2027-02-11 | Inside ~8% on the completed close (in-session scan print was +9.33%). First WS fire week ending 11-27 (fresh). Altman 12.34. Stack holds. Marked executable. TB does not pass the 11-30 recheck. |
| OPCH | WS | 76.91 | 31.63 | 29.62 | 26.00 | 30.05 | +6.80% | 0.10 | 2027-02-23 | Inside ~8%. First WS fire week ending 11-13. Altman 2.41. SMA200 not rising. ATR14 of 0.10 on a 31.63 close looks unreliable. TB does not pass the 11-30 recheck. |
| COKE | WS | 59.86 | 217.65 | 203.13 | 192.57 | 196.57 | +7.15% | 8.73 | 2027-02-17 | Inside ~8%. First WS fire week ending 11-27 (fresh). Altman 2.36. TB does not pass the 11-30 recheck. |
| COST | WS | 52.24 | 1079.73 | 1005.75 | 981.53 | 1025.74 | +7.36% | 17.84 | 2026-12-10 | Inside ~8% on the completed close (in-session scan print was +9.60%). First WS fire week ending 11-20. Altman 7.08. Earnings 12-10. TB does not pass the 11-30 recheck. |

Confirmed (completed-bar): the seven rows above, as WS only.

Provisional (information only): all 42 official signals fired as both on the unfinished 12-01 bar. After the 11-30 TB recheck, none of the stretch/Altman-eligible names confirm a TB leg. AZTA is the only completed-bar TB pass in the official 42, but it is +25.56% vs SMA50 (close 49.76, Altman 5.46, sec=high, first WS fire week ending 11-13, also marked executable) and is excluded. Names that would have been inside ~8% on the 11-30 close but fail Altman z < 1.81: KNTK 56.38, +4.92%, z 1.12, executable, first WS fire week ending 11-27; HNI 49.36, +3.43%, z 1.36 (also Beneish manipulator flag), first fire 11-13; HCA 490.66, +5.32%, z 1.10, first fire 11-27; NWL 5.95, +6.25%, z 0.01, first fire 11-27. Just over the stretch line on the completed close: BSY +8.29%, MCK +8.49% (in-session was +5.55%), ICE +8.71% and Altman 0.66, USPH +10.39% (in-session was +7.74%).

Executable official signals (live_signal_count=3). Discord may have shown Approve/Reject. Scan desk did not Approve or Reject and did not post to Discord: KNTK (excluded, Altman distress), TOST (in the confirmed WS table), AZTA (excluded, stretched).

Twenty-one shortlist names were not in the official 42, including ULTA as the only weekly_swing-only extra (exec=false, in-session stretch +7.59%, Altman 4.94). Those were not promoted into the ranked table. HORIZON_STAGE_B_CAP=40 may still be dropping WS-only names; pruned_admits logging is still absent (PR #67 unmerged).

## Data flags and SEC cache

Morning job 7ca4ea2dcf: incomplete. Feature-store decisions on that interrupted run included df_empty 13, too_few_candles 3, and bars_stale 1, from 1187 of about 1502 names only.

Afternoon job 5ceb26544f: data_quality=ok, reasons empty. Major flag: unresolved_sector_symbols=1002. Also forensic_filtered=3, forensic_altman_flags=32, quality_gates_filtered=12, df_empty=11, too_few_candles=2, bars_stale=4. Gate and signals used the unfinished 12-01 bar, flagged above. OPCH ATR14 from yfinance looks too low. COR, JJSF, ERIE, KNSL, and RYAN had no Altman z in the scan payload; only COR is in the ranked table.

The SEC cache was updated at 10:39 CST during this completed run, under the 72-hour limit. refresh_sec_cache.py was not run.

## Follow-up on earlier names (yfinance, 11-30 close)

These are not today's scan results. The last completed weekly bar is the week ending 11-27. Monday 11-30 SPY close was 732.92 vs yfinance SMA200 733.60, 0.68 points / 0.09% below, which is why a completed-bar gate might still have blocked, while this morning's in-session prints were above the 200-day.

Of the 11-18 confirmed list:

- TTEK: 36.82, +1.2% vs SMA50, still WS since the week ending 10-23. Stack now holds. Earnings 01-27.
- SDGR: 26.03, -5.4% vs SMA50. WS still false.
- SIG: 113.30, +2.8% vs SMA50. WS still false. Completed-bar TB would pass; earnings 12-02. Informational only.
- ANF: 186.12, +23.2% vs SMA50. WS re-fired, fresh on the week ending 11-27, and completed-bar TB would pass, but it is far past the ~8% stretch line after the post-earnings bounce. Earnings now 03-03.
- RVTY: 153.86, flat vs SMA50. WS still false.
- VEEV: 264.85, -9.7% vs SMA50. WS still false. Earnings 12-03.
- APPF: 208.94, -1.2% vs SMA50. WS re-fired, fresh on the week ending 11-27. Earnings 01-28.
- EL: 114.94, +10.9% vs SMA50. WS re-fired, fresh on the week ending 11-27, but stretched and SMA200 still not rising.

Prior names:

- DHR: 228.98, +1.0% vs SMA50, 1.02 points / 0.44% below 230. WS re-fired, fresh on the week ending 11-27. Stack holds; SMA200 rising.
- GME: 25.57, +0.9% vs SMA50. Still WS since the week ending 10-23. Earnings 12-08.
- CACI: 626.76, +0.3% vs SMA50. WS re-fired, fresh on the week ending 11-27.
- MRK: 142.16, -1.8% vs SMA50. WS still false.
- TOST: 34.26, +6.6% vs SMA50. WS re-fired, fresh on the week ending 11-27, inside ~8%.
- NSIT: 150.27, -8.1% vs SMA50. WS still false.
- BIO remains off WS (364.96, -1.5%). GILD still passes WS since the week ending 09-04 but is +9.4% stretched. MDT still passes WS since the week ending 10-30 (94.74, -0.3% vs SMA50); SMA200 not rising. OKTA, from the 11-04 group, is +7.1% vs SMA50, WS fresh on the week ending 11-27, and completed-bar TB would pass; earnings 12-01 (today). None of these were emitted by the unfinished weekly job.

## 11-04 pick follow-up (entry = 11-03 close, marked to the 11-30 close, excess vs SPY)

SPY 754.35 to 732.92, -2.84%.

| tk | arm (11-04) | entry | 11-30 | return | excess vs SPY |
|---|---|---|---|---|---|
| OKTA | WS | 189.68 | 216.20 | +13.98% | +16.82% |
| PTEN | WS | 11.75 | 10.63 | -9.53% | -6.69% |
| DHR | WS | 230.11 | 228.98 | -0.49% | +2.35% |
| RAL | TB | 71.31 | 68.10 | -4.50% | -1.66% |

Mean excess of the four: +2.71% (was +0.05% through 11-20). OKTA led. PTEN remains the laggard.

## 11-11 pick follow-up (entry = 11-10 close, marked to the 11-30 close, excess vs SPY)

SPY 749.92 to 732.92, -2.27%.

| tk | arm (11-11) | entry | 11-30 | return | excess vs SPY |
|---|---|---|---|---|---|
| APPF | WS | 224.76 | 208.94 | -7.04% | -4.77% |
| DHR | WS | 236.11 | 228.98 | -3.02% | -0.75% |

Mean excess of the two: -2.76% (was -0.05% through 11-20). Both names are still down in absolute terms.

## 11-13 pick follow-up (entry = 11-12 close, marked to the 11-30 close, excess vs SPY)

SPY 757.12 to 732.92, -3.20%.

| tk | arm (11-13) | entry | 11-30 | return | excess vs SPY |
|---|---|---|---|---|---|
| BIO | WS | 370.48 | 364.96 | -1.49% | +1.71% |
| MRK | WS | 146.95 | 142.16 | -3.26% | -0.06% |
| ANF | WS | 150.49 | 186.12 | +23.68% | +26.87% |
| DHR | WS | 232.16 | 228.98 | -1.37% | +1.83% |
| TOST | WS | 33.52 | 34.26 | +2.21% | +5.40% |
| GME | WS | 25.62 | 25.57 | -0.20% | +3.00% |
| MDT | WS | 100.99 | 94.74 | -6.19% | -2.99% |

Mean excess of the seven: +5.11% (was +4.77% through 11-20). ANF's post-earnings bounce dominates. MDT is the laggard.

## 11-16 pick follow-up (entry = 11-13 close, marked to the 11-30 close, excess vs SPY)

SPY 754.37 to 732.92, -2.84%.

| tk | arm (11-16) | entry | 11-30 | return | excess vs SPY |
|---|---|---|---|---|---|
| CACI | WS | 642.22 | 626.76 | -2.41% | +0.44% |
| DHR | WS | 233.02 | 228.98 | -1.73% | +1.11% |
| GME | WS | 25.85 | 25.57 | -1.08% | +1.76% |
| TTEK | WS | 38.83 | 36.82 | -5.18% | -2.33% |

Mean excess of the four: +0.24% (was +4.65% through 11-20). TTEK is the laggard.

## 11-17 pick follow-up (entry = 11-16 close, marked to the 11-30 close, excess vs SPY)

SPY 739.95 to 732.92, -0.95%.

| tk | arm (11-17) | entry | 11-30 | return | excess vs SPY |
|---|---|---|---|---|---|
| ANF | WS | 145.77 | 186.12 | +27.68% | +28.63% |
| RVTY | WS | 148.85 | 153.86 | +3.37% | +4.32% |
| SIG | WS | 109.18 | 113.30 | +3.77% | +4.72% |
| SDGR | WS | 27.36 | 26.03 | -4.86% | -3.91% |
| DHR | WS | 229.91 | 228.98 | -0.40% | +0.55% |
| GME | WS | 25.60 | 25.57 | -0.12% | +0.83% |
| EL | WS | 108.61 | 114.94 | +5.83% | +6.78% |
| GILD | WS | 167.58 | 175.06 | +4.46% | +5.41% |

Mean excess of the eight: +5.92% (was +1.38% through 11-20). ANF led. SDGR was the laggard.

## 11-18 pick follow-up (entry = 11-17 close, marked to the 11-30 close, excess vs SPY)

SPY 732.44 to 732.92, +0.07%.

| tk | arm (11-18) | entry | 11-30 | return | excess vs SPY |
|---|---|---|---|---|---|
| SDGR | WS | 25.66 | 26.03 | +1.44% | +1.38% |
| SIG | WS | 104.18 | 113.30 | +8.75% | +8.69% |
| ANF | WS | 142.88 | 186.12 | +30.26% | +30.20% |
| RVTY | WS | 147.79 | 153.86 | +4.11% | +4.04% |
| VEEV | WS | 288.41 | 264.85 | -8.17% | -8.23% |
| APPF | WS | 211.98 | 208.94 | -1.43% | -1.50% |
| EL | WS | 104.52 | 114.94 | +9.97% | +9.90% |
| TTEK | WS | 38.40 | 36.82 | -4.11% | -4.18% |

Mean excess of the eight: +5.04% (was +0.58% through 11-20). ANF led. VEEV was the laggard. There was no later confirmed cohort until today: scans from 11-19 through 11-27 were gate-blocked or missed, and the morning weekly job 7ca4ea2dcf did not finish. The afternoon rerun's confirmed WS names are in Ranked above (GME and TOST appear again).

## Related Pages

- [[scan-quality-2026-11-23]]
- [[scan-quality-2026-11-19]]
- [[scan-quality-2026-11-18]]
- [[scan-quality-2026-11-17]]
- [[scan-quality-2026-11-16]]
- [[scan-quality-2026-11-13]]
- [[scan-quality-2026-11-11]]
- [[scan-quality-2026-11-04]]
- [[bt-2026-10-22-trend-breakout-vs-weekly-swing]]
- [[bt-2026-10-27-both-lookahead-free]]
- [[signal-ranking]]

---

*Last compiled: 2026-12-01*
