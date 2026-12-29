---
source: schwab_skill/webapp/webapp.db (scan_results job 26b1386fac / scan_id 5ba755a1470b, app_state last_scan); yfinance daily bars through 2026-11-16
created: 2026-11-17
updated: 2026-11-17
tags: [scan-quality, ranking, tracking, shadow, trend-breakout, weekly-swing, data-quality]
---

# Scan Quality 2026-11-17

> Scan desk premarket run after Sam approved one dashboard restart and today's scan. 8 WS qualifiers after stretch and Altman filters (ANF, RVTY, SIG, SDGR, DHR, GME, EL, GILD); no confirmed TB or both names after those filters. Both executable names (MOH, WWW) confirm on completed bars but are excluded for stretch. CACI dropped out of the results despite still passing WS. MRK and APPF still pass WS and are still missing. ANF reappeared. DHR closed below 230. TTEK is now just over the ~8% stretch line.

## Dashboard restart

Port 8182 was down at 07:56 CST (curl exit 7). The only leftover Python process was pid 296, main.py, started 11-16 12:28:30 CST by 
un_scheduler_forever.ps1 (powershell pid 6784, started 11-16 10:54:10 CST). That is the scheduler, not the dashboard, and it was left running. No start_local_dashboard.py or uvicorn process was alive, so nothing was stopped.

Sam approved one restart. From D:\TradingBot\schwab_skill, scan desk launched Start-Process -WindowStyle Hidden on scripts\start_local_dashboard.py at 08:01:32 CST (starter pid 12344). Uvicorn child pid 21752 started 08:01:33 CST and was listening on 127.0.0.1:8182. GET /api/health answered at 08:01:43 CST (ok, uptime 8s, version 0.2.0). Working set at start was 145.8 MB (starter 28.2 MB). No 	radingbot-dashboard-20261117-*.log files were created, same as the unofficial 11-16 launch. PR #66 is still unmerged, so /api/health has no memory_rss_mb; RSS below is Get-Process WorkingSet64.

Cause of the 11-16 08:06 CST dashboard death (uvicorn pid 18228): the process itself left no traceback, no WER report, no Application Error, and no 	radingbot-dashboard-20261116-*.log. Windows Event Log records an unexpected shutdown at 10:53:02 CST (Event 6008) and a Kernel-Power 41 at 10:54:00 CST with BugcheckCode=0 (not a logged BSOD; typical of a hang, hard reset, or power loss). The OS came back at 10:53:58 CST. That reboot killed pid 18228 about 2h 47m after the 08:06:09 CST start and about 2 hours after the 11-16 scan finished (08:52:38 CST; working set was 832.8 MB at 08:52:55 CST). After the 10:54 CST reboot the dashboard was not restarted, which is why 8182 was empty this morning. The same morning also had an earlier unexpected shutdown at 08:02:17 CST, before the 08:06 CST start.

## Today's scan (job 26b1386fac, scan_id 5ba755a1470b)

- Params: universe_preset=sp1500, scan_timeframe=weekly, strategy_ids=[trend_breakout, weekly_swing]. Started 08:02:00 CST, finished 08:43:46 CST (41m 46s). 42 signals, 2 executable=true (MOH, WWW), so a Discord Approve/Reject prompt may have gone out for those names. Scan desk did not click or send Approve/Reject.
- Stage 2 ran: stage2_fail=1185 (up from 1160 on 11-16), watchlist_size=1502, Stage A evaluated 1502, Stage A candidates 103, shortlisted 52, stage_a_pruned=0, Stage B 52, final 42 (quality_gates_filtered=3, up from 0). Horizon arm: admitted 91, shortlisted 40 (HORIZON_STAGE_B_CAP is still 40; sort is still plugin_raw_score). Triggered plugins: weekly_swing 49, trend_breakout 9. Final arm counts: weekly_swing 40, both 2 (MOH, WWW). scan_stage_a_ms=1641095 (27.4m), scan_stage_b_ms=254910 (4.2m).
- Data: data_provider_primary_count=1502 (Schwab), fallback 0, data_quality=ok, regime history from schwab. Minor, unchanged from 11-16: df_empty=12, ars_stale=2, 	oo_few_candles=2, silent_fallback_count=2, allback_inconsistent_count=2. 
anked_on_fallback_basis=0. All 42 rows have usiness_as_of=2026-11-17 and data_provider=schwab. New flag: unresolved_sector_symbols=475 and unresolved_sector_symbols_cache=475 (was 1 on 11-16). The scan-scoped count is meant to exclude ETFs and option symbols sitting in the global cache, so 475 of 1502 scanned names lacking a sector is a real jump, not just cache inflation. pruned_admits is still absent (PR #67 unmerged).
- Price basis: the job started at 08:02:00 CST, before the 08:30 open, and finished at 08:43:46 CST, after the open. Session health at start used the completed 11-16 SPY close 739.95 (ar_last_date=2026-11-16, premarket quote_last=738.98, ar_age_calendar_days=1). Despite usiness_as_of=2026-11-17, all 42 scan prices match the 11-16 yfinance close (gaps ~0). Ranking, stretch, ATR14, and the TB completed-bar check use the 11-16 close. There is no mixed-price issue like 11-16.
- Regime: regime_v2 70.45 (high), unchanged from 11-13 and 11-16. SPY 739.95 vs SMA200 732.16. The Monday drop from the 11-13 close 754.37 is -1.91%.
- Memory (PR #66 still unmerged): uvicorn working set was 145.8 MB at start, 209–287 MB through about 08:25 CST, then spiked to 2790.9 MB at 08:30:34 CST, eased to 931.3 MB by 08:33:42 CST, and was 916.7 MB at 08:44:20 CST just after the scan finished (private bytes still about 1400 MB). Health kept answering through the spike. CPU was nearly flat from about 08:36 to 08:43, then rose again in the last minute as the job completed; it was not a hang.
- Buyout check (web search): no announced cash-buyout or merger of ANF, RVTY, SIG, SDGR, DHR, GME, EL, or GILD as targets. ANF is reporting Q3 on 11-24. SIG appointed a director today and has been buying back stock; earnings 12-02. EL's merger talks with Puig ended in May 2026; it remains a standalone and has been the acquirer in smaller brand deals. DHR remains an acquirer. GILD is an acquirer (Mergr: 3 deals in 2026). GME was previously discussed as an acquirer, not a takeout target.

## Ranked (exclude >~8% over SMA50 on the 11-16 close, Altman distress <1.81, buyout targets; sort by low stretch)

Stop = scan stop_pct applied to the 11-16 close. ATR14 is the repo fallback (simple 14-day mean of true range) on completed bars through 11-16. Earnings from yfinance get_earnings_dates. All eight qualifiers are weekly-swing only, so they are confirmed under the completed-bar rule (that rule applies to TB and both).

### Confirmed

| # | tk | arm | close 11-16 | sma50 | sma200 | ext50 | stop | ATR14 | earnings | exec | prov | note |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | ANF | WS | 145.77 | 148.31 | 107.77 | -1.7% | 128.28 | 7.66 | 11-24 | no | no | Reappeared after missing 11-16. Carried since the week ending 09-04. Close is below SMA50. Earnings in 7 days. |
| 2 | RVTY | WS | 148.85 | 150.77 | 114.23 | -1.3% | 130.99 | 8.74 | 02-01 | no | no | Long-running WS since the week ending 06-26. Close is below SMA50. Stage 2 stack does not hold (SMA150 121.23 is above SMA200). |
| 3 | SIG | WS | 109.18 | 109.04 | 93.49 | +0.1% | 96.08 | 5.34 | 12-02 | no | no | Carried since the week ending 10-09. Stack holds. Earnings 12-02. |
| 4 | SDGR | WS | 27.36 | 27.07 | 17.51 | +1.1% | 24.08 | 2.67 | 02-24 | no | no | Carried since the week ending 11-06. Stack holds. |
| 5 | DHR | WS | 229.91 | 222.95 | 201.05 | +3.1% | 213.83 | 6.43 | 01-27 | no | no | Repeat from 11-04, 11-11, 11-13, and 11-16. Carried since the week ending 10-09. 11-16 close is 1.09 / 0.47% below 230. SMA200 not rising. Stack barely holds (SMA150 201.12). |
| 6 | GME | WS | 25.60 | 24.38 | 22.82 | +5.0% | 22.82 | 0.929 | 12-08 | no | no | Carried since the week ending 10-23. Beneish manipulator flag; Altman z 2.36 is above the 1.81 line. Stage 2 stack does not hold (SMA150 22.52 is below SMA200). |
| 7 | EL | WS | 108.61 | 101.89 | 91.22 | +6.6% | 96.57 | 4.82 | 02-03 | no | no | Carried since the week ending 10-23. SMA200 not rising. Stage 2 stack does not hold (SMA150 90.93 is below SMA200). Puig talks ended in May. |
| 8 | GILD | WS | 167.58 | 155.43 | 141.85 | +7.8% | 155.40 | 5.41 | 02-09 | no | no | Carried since the week ending 09-04. Just inside the ~8% line (was excluded at +8.4% on the 11-13 close). Stage 2 stack does not hold (SMA150 140.86 is below SMA200). |

### Provisional

No TB or both hit fails the completed-bar breakout check. The only two such hits, both executable, confirm on the 11-16 close (price > SMA50 > SMA150 > SMA200, SMA200 rising over 19 bars, close ≥ 85% of the 252-day high, close ≥ the prior day's high) but are already excluded below for stretch. If a Discord prompt went out for MOH or WWW, do not treat them as confirmed qualifiers.

Excluded, Altman distress and not otherwise stretched past ~8%: NSIT (z 0.86, -5.3%, fresh WS, week ending 11-13; would have ranked first on stretch; earnings 02-04), ECPG (z 0.60, +4.8%, WS since the week ending 10-30), HRB (z 0.76, +6.1%, WS since the week ending 10-30).
Excluded, stretched (and some also distressed): TTEK (+8.2%, just over the line; was +7.7% on the 11-13 close 38.83 and inside the filter yesterday; Altman n/a; carried since the week ending 10-23), MDT (+9.6%), TOST (+9.8%), ULTA (also Beneish), KNSL (Altman n/a), ICE (also z 0.65), BJ, DXC (also z 0.22), AMPH, RSG, OPCH, CVCO, MSI, ACN, PTC (Altman n/a), MOH (+14.7%, both, executable, TB confirms on completed bars; WS since the week ending 11-06; earnings 02-04), USPH, RLI (Altman n/a), MCK, ALLE, REGN, STE, TYL, HAS, G, EXPO, BSY, ASO (also Beneish), WWW (+25.2%, both, executable, TB confirms on completed bars; WS since the week ending 10-30; earnings 02-25), TRUP, VYX (+29.9%, also z 0.74).

## CACI, MRK, APPF, and BIO

CACI, MRK, and APPF are not in job 26b1386fac. All three still pass the weekly-swing rule on the completed week ending 11-13 and would have made today's confirmed table.

- CACI: first true on the week ending 11-13 (still fresh on that week), 11-16 close 637.77, +1.5% vs SMA50, SMA150 561.91 still below SMA200 568.97, earnings 01-20. It was a confirmed qualifier yesterday and dropped out of the 42 even though the weekly trigger has not broken.
- MRK: first true on the week ending 10-30, 11-16 close 144.46, -1.1% vs SMA50, earnings 02-02. Missing since 11-16 (and earlier 11-11 / 11-12).
- APPF: first true on the week ending 11-06, 11-16 close 222.48, +4.7% vs SMA50, earnings 01-28. Missing since 11-16.

ANF, which was also missing yesterday, is back in today's 42. Horizon admitted 91 names and kept 40 (HORIZON_STAGE_B_CAP, sorted by raw score). That cut is the likely cause, but pruned_admits is still not stored, so this is still unproven. They are not added to the confirmed table because they were not in the scan results.

BIO remains off the trigger: the week ending 11-13 closed at 366.36, below the 10-week SMA 370.58. The 11-16 daily close 360.26 is -3.3% vs SMA50.

## DHR vs the 230 pullback level

11-16 close 229.91, which is 1.09 points / 0.47% below 230. Path since the 11-03 entry close 230.11: 11-04 234.93, 11-05 226.34, 11-06 230.25, 11-09 235.12, 11-10 236.11, 11-11 235.31, 11-12 232.16, 11-13 233.02, 11-16 229.91. Still a WS qualifier, now at +3.1% vs SMA50 (was +4.7% on the 11-13 close).

## Weekly-swing first-fire dates (completed W-FRI weeks)

Trigger: weekly close > 10w SMA > 30w SMA, 30w rising over 8 weeks, close ≥ 85% of the 52-week high. Date is the start of the current true streak.

- ANF: carried forward since the week ending 09-04.
- RVTY: carried forward since the week ending 06-26.
- SIG: carried forward since the week ending 10-09.
- SDGR: carried forward since the week ending 11-06.
- DHR: carried forward since the week ending 10-09 (unchanged).
- GME: carried forward since the week ending 10-23.
- EL: carried forward since the week ending 10-23.
- GILD: carried forward since the week ending 09-04.
- CACI (not in results): still true, week ending 11-13, still the start of the streak.
- MRK (not in results): carried forward since the week ending 10-30.
- APPF (not in results): carried forward since the week ending 11-06.
- TTEK (stretched out): carried forward since the week ending 10-23.
- BIO (not in results): no longer true on the week ending 11-13.

## 11-04 pick follow-up (entry = 11-03 close, marked to the 11-16 close, excess vs SPY)

SPY 754.35 to 739.95, -1.91%.

| tk | arm (11-04) | entry | 11-16 | return | excess vs SPY |
|---|---|---|---|---|---|
| OKTA | WS | 189.68 | 178.22 | -6.04% | -4.13% |
| PTEN | WS | 11.75 | 10.13 | -13.79% | -11.88% |
| DHR | WS | 230.11 | 229.91 | -0.09% | +1.82% |
| RAL | TB | 71.31 | 67.68 | -5.09% | -3.18% |

DHR is still the only 11-04 qualifier ahead of SPY over this window. The mean excess of the four worsened from -3.15% through 11-13 to -4.34%. PTEN remains the laggard and gave back the 11-13 bounce (-6.64% excess through 11-13).

## 11-11 pick follow-up (entry = 11-10 close, marked to the 11-16 close, excess vs SPY)

SPY 749.92 to 739.95, -1.33%.

| tk | arm (11-11) | entry | 11-16 | return | excess vs SPY |
|---|---|---|---|---|---|
| APPF | WS | 224.76 | 222.48 | -1.01% | +0.32% |
| DHR | WS | 236.11 | 229.91 | -2.63% | -1.30% |

APPF held up better than SPY on the Monday drop and still did not appear in today's 42, though the WS trigger is still true (see above). Mean excess of the two improved from -1.34% through 11-13 to -0.49%.

## 11-13 pick follow-up (entry = 11-12 close, marked to the 11-16 close, excess vs SPY)

SPY 757.12 to 739.95, -2.27%.

| tk | arm (11-13) | entry | 11-16 | return | excess vs SPY |
|---|---|---|---|---|---|
| BIO | WS | 370.48 | 360.26 | -2.76% | -0.49% |
| MRK | WS | 146.95 | 144.46 | -1.69% | +0.57% |
| ANF | WS | 150.49 | 145.77 | -3.14% | -0.87% |
| DHR | WS | 232.16 | 229.91 | -0.97% | +1.30% |
| TOST | WS | 33.52 | 35.00 | +4.42% | +6.68% |
| GME | WS | 25.62 | 25.60 | -0.08% | +2.19% |
| MDT | WS | 100.99 | 102.88 | +1.87% | +4.14% |

TOST still leads and remains over the ~8% stretch line. Mean excess of the seven improved from +1.07% through 11-13 to +1.93%.

## 11-16 pick follow-up (entry = 11-13 close, marked to the 11-16 close, excess vs SPY)

SPY 754.37 to 739.95, -1.91%.

| tk | arm (11-16) | entry | 11-16 | return | excess vs SPY |
|---|---|---|---|---|---|
| CACI | WS | 642.22 | 637.77 | -0.69% | +1.22% |
| DHR | WS | 233.02 | 229.91 | -1.33% | +0.58% |
| GME | WS | 25.85 | 25.60 | -0.97% | +0.94% |
| TTEK | WS | 38.83 | 39.07 | +0.62% | +2.53% |

All four beat SPY on the down day. TTEK led and is the only name up on the week, but it now fails the ~8% stretch filter. Mean excess of the four: +1.32%. CACI is no longer in the scan results.

## Related Pages

- [[scan-quality-2026-11-16]]
- [[scan-quality-2026-11-13]]
- [[scan-quality-2026-11-11]]
- [[scan-quality-2026-11-04]]
- [[bt-2026-10-22-trend-breakout-vs-weekly-swing]]
- [[bt-2026-10-27-both-lookahead-free]]
- [[signal-ranking]]

---

*Last compiled: 2026-11-17*
