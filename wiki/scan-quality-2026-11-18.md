---
source: schwab_skill/webapp/webapp.db (scan_results job daefef4143 / scan_id 9795ea5e0ce5, app_state prev_scan; /api/scan/status); yfinance daily bars through 2026-11-17
created: 2026-11-18
updated: 2026-11-18
tags: [scan-quality, ranking, tracking, shadow, trend-breakout, weekly-swing, data-quality]
---

# Scan Quality 2026-11-18

> Scan desk premarket run after Sam approved one dashboard restart and today's scan. 8 WS qualifiers after stretch and Altman filters (SDGR, SIG, ANF, RVTY, VEEV, APPF, EL, TTEK); no confirmed TB or both names after those filters. The only executable name (CBRL, both) confirms on completed bars but is excluded for stretch and Altman. DHR and GME dropped out of the results despite still passing WS. APPF reappeared; TTEK is back inside the ~8% line. GILD is now stretched out. CACI and MRK still pass WS and are still missing. DHR closed further below 230.

## Dashboard restart

The Nov 17 08:01 CST processes (starter pid 12344 / uvicorn pid 21752) were already gone this morning. Windows Event Log shows a clean, user-initiated restart of DESKTOP-B7O4H9H at 11:22:58 CST Nov 17 (User32 1074, winlogon.exe on behalf of DESKTOP-B7O4H9H\Sam Thoresen), with the OS back at 11:23:16 CST. That is why those PIDs died; it was not an unexpected Kernel-Power 41 like the 11-16 reboots, and there is no Python Application Error or WER report.

A later dashboard was already on 8182: scripts\start_local_dashboard.py starter pid 4044 (start 11-17 17:05:17 CST) and uvicorn pid 11536 (start 17:05:18 CST). That start was not done by this scan-desk session. Parent had reported curl exit 52 (empty reply) just before 08:02 CST, but at 08:03:30 CST GET /api/health answered (ok, uptime 53892s, matching the 17:05 CST start) and /api/scan/status was idle. Pre-kill working set at 08:03:46 CST: uvicorn 185.2 MB (private 636.5 MB), starter 28.0 MB (private 18.6 MB).

Sam approved one restart. After verifying command lines, scan desk stopped only pids 11536 and 4044. The scheduler was left running: 
un_scheduler_forever.ps1 pid 6752 (started 11-17 11:23:27 CST), main.py pid 12200 (11:23:33 CST), and its child 	ab_agent_lab.py pid 4748 (17:00:52 CST).

From D:\TradingBot\schwab_skill, scan desk launched Start-Process -WindowStyle Hidden on scripts\start_local_dashboard.py at 08:04:07 CST (starter pid 12252). Uvicorn child pid 19464 started 08:04:07 CST and was listening on 127.0.0.1:8182. GET /api/health answered at 08:04:10 CST (ok, uptime 1s, version 0.2.0). Working set at start was 145.6 MB (private 598.1 MB; starter 28.1 / 18.7 MB). PR #66 is still unmerged, so /api/health has no memory_rss_mb; RSS below is Get-Process WorkingSet64.

## Today's scan (job daefef4143, scan_id 9795ea5e0ce5)

- Params: universe_preset=sp1500, scan_timeframe=weekly, strategy_ids=[trend_breakout, weekly_swing]. Started 08:04:15 CST, finished 08:45:35 CST (41m 20s). 41 signals, 1 executable=true (CBRL), so a Discord Approve/Reject prompt may have gone out for that name. Scan desk did not click or send Approve/Reject.
- Stage 2 ran: stage2_fail=1221 (up from 1185 on 11-17), watchlist_size=1502, Stage A evaluated 1502, Stage A candidates 132, shortlisted 44, stage_a_pruned=0, Stage B 44, final 41 (quality_gates_filtered=2). Horizon arm: admitted 128, shortlisted 40 (HORIZON_STAGE_B_CAP is still 40; sort is still plugin_raw_score). Triggered plugins: weekly_swing 41, trend_breakout 1 (CBRL). Final arm counts: weekly_swing 40, both 1 (CBRL). scan_stage_a_ms=1670120 (27.8m), scan_stage_b_ms=270771 (4.5m).
- Data: data_provider_primary_count=1502 (Schwab), fallback 0, data_quality=ok, regime history from schwab. Minor: df_empty=11 (down from 12), ars_stale=3 (up from 2), 	oo_few_candles=3 (up from 2), silent_fallback_count=3 (up from 2), allback_inconsistent_count=3 (up from 2). 
anked_on_fallback_basis=0. All 41 rows have usiness_as_of=2026-11-18 and data_provider=schwab. unresolved_sector_symbols=356 and unresolved_sector_symbols_cache=360 (down from 475 / 475 on 11-17, still far above the 1 recorded on 11-16). pruned_admits is still absent (PR #67 unmerged).
- Price basis: the job started at 08:04:15 CST, before the 08:30 open, and finished at 08:45:35 CST, after the open. Session health at start used the completed 11-17 SPY close 732.44 (ar_last_date=2026-11-17, premarket quote_last=734.76, ar_age_calendar_days=1). Most scan prices match the 11-17 yfinance close, but seven names differ by more than \.02, notably SIG (103.58 vs 104.18), USPH (96.78 vs 97.34), TRUP (36.09 vs 36.55), NSIT (156.00 vs 156.32), VSXY (98.46 vs 98.70), XNCR (34.76 vs 34.50), and SDGR (25.68 vs 25.66). Ranking, stretch, ATR14, and the TB completed-bar check use the 11-17 close only. VSXY's scan stretch was +8.2% and would have been just over the line even before the completed-bar recheck (+9.0%).
- Regime: regime_v2 70.45 (high), unchanged from 11-13 through 11-17. SPY 732.44 vs SMA200 732.34, barely above. The Tuesday drop from the 11-16 close 739.95 is -1.01%.
- Memory (PR #66 still unmerged): uvicorn working set was 145.6 MB at start, 158–289 MB through 08:31 CST, then spiked to 2787.4 MB (private 3247.4 MB) at 08:32:56 CST, eased to 762.4 MB by 08:33:43 CST, climbed to 927.6 MB from 08:37 to 08:44 CST, and was 870.5 MB at 08:45:44 CST just after the scan finished (private 1343.7 MB). Health kept answering through the spike. CPU was nearly flat from about 08:37 to 08:45, then rose in the last minute as the job completed; it was not a hang.
- About 9 seconds after this job finished, a daily default scan (scan_timeframe=daily, no strategy_ids, scan_id 9104bedd434b) wrote last_scan at 08:45:44 CST with 1 signal (CBRL) and displaced the weekly job into prev_scan. Timing lines up with the scheduler, which was already running. Ranking uses /api/scan/status and scan_results for job daefef4143, not the 1-signal last_scan.
- Buyout check (web search): no announced cash-buyout or merger of SDGR, SIG, ANF, RVTY, VEEV, APPF, EL, or TTEK as targets. VEEV is an acquirer (Mergr: 2 deals in 2026). ANF reports Q3 on 11-24. SIG earnings 12-02. EL's merger talks with Puig ended in May 2026. TTEK remains an acquirer, as previously noted.

## Ranked (exclude >~8% over SMA50 on the 11-17 close, Altman distress <1.81, buyout targets; sort by low stretch)

Stop = scan stop_pct applied to the 11-17 close. ATR14 is the repo fallback (simple 14-day mean of true range) on completed bars through 11-17. Earnings from yfinance get_earnings_dates. All eight qualifiers are weekly-swing only, so they are confirmed under the completed-bar rule (that rule applies to TB and both).

### Confirmed

| # | tk | arm | close 11-17 | sma50 | sma200 | ext50 | stop | ATR14 | earnings | exec | prov | note |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | SDGR | WS | 25.66 | 27.18 | 17.57 | -5.6% | 22.58 | 2.54 | 02-24 | no | no | Repeat from 11-17. Carried since the week ending 11-06. Close is below SMA50. Stack does not hold. |
| 2 | SIG | WS | 104.18 | 109.47 | 93.54 | -4.8% | 91.68 | 5.47 | 12-02 | no | no | Repeat from 11-17. Carried since the week ending 10-09. Close is below SMA50. Scan price 103.58 was 0.60 below the 11-17 close. Stack does not hold. Earnings 12-02. |
| 3 | ANF | WS | 142.88 | 148.14 | 107.98 | -3.6% | 125.73 | 7.73 | 11-24 | no | no | Repeat from 11-17. Carried since the week ending 09-04. Close is below SMA50. Earnings in 6 days. |
| 4 | RVTY | WS | 147.79 | 151.18 | 114.44 | -2.2% | 130.06 | 8.56 | 02-01 | no | no | Repeat from 11-17. Long-running WS since the week ending 06-26. Close is below SMA50. Stack does not hold (SMA150 121.59 is above SMA200). |
| 5 | VEEV | WS | 288.41 | 292.38 | 214.43 | -1.4% | 262.27 | 8.71 | 12-03 | no | no | New to the confirmed table. Carried since the week ending 09-25. Close is below SMA50. Stack does not hold (SMA150 226.19 is above SMA200). |
| 6 | APPF | WS | 211.98 | 212.55 | 184.22 | -0.3% | 186.54 | 9.05 | 01-28 | no | no | Reappeared after missing 11-16 and 11-17. Carried since the week ending 11-06. Close is just below SMA50. Was an 11-11 qualifier. |
| 7 | EL | WS | 104.52 | 101.94 | 91.15 | +2.5% | 92.21 | 4.93 | 02-03 | no | no | Repeat from 11-17. Carried since the week ending 10-23. SMA200 not rising. Stage 2 stack does not hold (SMA150 91.12 is just below SMA200). |
| 8 | TTEK | WS | 38.40 | 36.18 | 33.22 | +6.2% | 34.74 | 1.629 | 01-27 | no | no | Back inside the ~8% line after being excluded at +8.2% on the 11-16 close. Carried since the week ending 10-23. Stack does not hold (SMA150 32.95 is below SMA200). |

### Provisional

No TB or both hit fails the completed-bar breakout check. The only such hit, CBRL, is executable and confirms on the 11-17 close (price > SMA50 > SMA150 > SMA200, SMA200 rising over 19 bars, close ≥ 85% of the 252-day high, close ≥ the prior day's high) but is already excluded below for stretch and Altman. If a Discord prompt went out for CBRL, do not treat it as a confirmed qualifier.

Excluded, Altman distress and not otherwise stretched past ~8%: NSIT (z 0.86, -4.6%, fresh WS, week ending 11-13; would have ranked near the top on stretch; in yesterday's results too), GO (z 0.80, -2.0%, WS since the week ending 10-23), GDDY (z 0.50, +1.6%, WS since the week ending 10-30; stack holds), ETSY (z 0.72 and Sloan high, +2.5%, WS since the week ending 10-16; stack holds), ECPG (z 0.60, +3.2%, WS since the week ending 10-30; also distressed yesterday).
Excluded, stretched (and some also distressed): ULTA (also Beneish), DXC (also z 0.22), MDT (+8.7%), VSXY (+9.0%; scan stretch was +8.2% on 98.46), ACN, GILD (+9.2%; was a confirmed qualifier yesterday at +7.8% on the 11-16 close), MSI, AMPH, RRC, QNST, OPCH, USPH, TYL, ALLE, PTC (Altman n/a), MCK, G, RLI (Altman n/a), STE, HAS, REGN, CBRL (+16.6%, both, executable, TB confirms on completed bars, also z 1.25; WS since the week ending 10-02; earnings 12-02), EXPO, BSY, VYX (also z 0.73), ASO (also Beneish), XNCR, TRUP (+30.1%).

## DHR, GME, CACI, MRK, APPF, and BIO

DHR and GME are not in job daefef4143. Both still pass the weekly-swing rule on the completed week ending 11-13 and would have made today's confirmed table.

- DHR: first true on the week ending 10-09, 11-17 close 225.77, +1.1% vs SMA50, SMA200 still not rising, stack barely holds (SMA150 201.31 vs SMA200 201.06), earnings 01-27. It was a confirmed qualifier from 11-04 through 11-17 and dropped out of the 41 even though the weekly trigger has not broken.
- GME: first true on the week ending 10-23, 11-17 close 25.36, +3.5% vs SMA50, earnings 12-08. Same drop-out pattern.

CACI and MRK are still absent and still pass WS:

- CACI: first true on the week ending 11-13 (still fresh on that week), 11-17 close 624.01, -0.6% vs SMA50, SMA150 562.52 still below SMA200 569.03, earnings 01-20. Missing since 11-17.
- MRK: first true on the week ending 10-30, 11-17 close 143.37, -1.7% vs SMA50, earnings 02-02. Missing since 11-16.

APPF, missing on 11-16 and 11-17, is back in today's 41 (see confirmed table). Horizon admitted 128 names and kept 40 (HORIZON_STAGE_B_CAP, sorted by raw score). That cut is the likely cause of the DHR / GME / CACI / MRK absences, but pruned_admits is still not stored, so this is still unproven. They are not added to the confirmed table because they were not in the scan results.

BIO remains off the trigger: the week ending 11-13 closed at 366.36, below the 10-week SMA 370.58. The 11-17 daily close 358.19 is -3.7% vs SMA50.

TOST still passes WS (since the week ending 11-06, 11-17 close 33.65, +5.5%) and is also absent from the 41; it is no longer a confirmed qualifier because of that absence, not because of stretch (it is back under 8%).

## DHR vs the 230 pullback level

11-17 close 225.77, which is 4.23 points / 1.84% below 230. Path since the 11-03 entry close 230.11: 11-04 234.93, 11-05 226.34, 11-06 230.25, 11-09 235.12, 11-10 236.11, 11-11 235.31, 11-12 232.16, 11-13 233.02, 11-16 229.91, 11-17 225.77. The WS trigger is still true, now at +1.1% vs SMA50, but DHR is not in today's scan results.

## Weekly-swing first-fire dates (completed W-FRI weeks)

Trigger: weekly close > 10w SMA > 30w SMA, 30w rising over 8 weeks, close ≥ 85% of the 52-week high. Date is the start of the current true streak.

- SDGR: carried forward since the week ending 11-06.
- SIG: carried forward since the week ending 10-09.
- ANF: carried forward since the week ending 09-04.
- RVTY: carried forward since the week ending 06-26.
- VEEV: carried forward since the week ending 09-25.
- APPF: carried forward since the week ending 11-06.
- EL: carried forward since the week ending 10-23.
- TTEK: carried forward since the week ending 10-23.
- DHR (not in results): carried forward since the week ending 10-09.
- GME (not in results): carried forward since the week ending 10-23.
- CACI (not in results): still true, week ending 11-13, still the start of the streak.
- MRK (not in results): carried forward since the week ending 10-30.
- TOST (not in results): carried forward since the week ending 11-06.
- GILD (stretched out): carried forward since the week ending 09-04.
- BIO (not in results): no longer true on the week ending 11-13.

## 11-04 pick follow-up (entry = 11-03 close, marked to the 11-17 close, excess vs SPY)

SPY 754.35 to 732.44, -2.90%.

| tk | arm (11-04) | entry | 11-17 | return | excess vs SPY |
|---|---|---|---|---|---|
| OKTA | WS | 189.68 | 174.54 | -7.98% | -5.08% |
| PTEN | WS | 11.75 | 9.93 | -15.49% | -12.58% |
| DHR | WS | 230.11 | 225.77 | -1.89% | +1.02% |
| RAL | TB | 71.31 | 67.29 | -5.64% | -2.73% |

DHR is still the only 11-04 qualifier ahead of SPY over this window. The mean excess of the four worsened from -4.34% through 11-16 to -4.84%. PTEN remains the laggard.

## 11-11 pick follow-up (entry = 11-10 close, marked to the 11-17 close, excess vs SPY)

SPY 749.92 to 732.44, -2.33%.

| tk | arm (11-11) | entry | 11-17 | return | excess vs SPY |
|---|---|---|---|---|---|
| APPF | WS | 224.76 | 211.98 | -5.69% | -3.36% |
| DHR | WS | 236.11 | 225.77 | -4.38% | -2.05% |

APPF is back in today's confirmed table after two missed scans. Mean excess of the two worsened from -0.49% through 11-16 to -2.70%.

## 11-13 pick follow-up (entry = 11-12 close, marked to the 11-17 close, excess vs SPY)

SPY 757.12 to 732.44, -3.26%.

| tk | arm (11-13) | entry | 11-17 | return | excess vs SPY |
|---|---|---|---|---|---|
| BIO | WS | 370.48 | 358.19 | -3.32% | -0.06% |
| MRK | WS | 146.95 | 143.37 | -2.44% | +0.82% |
| ANF | WS | 150.49 | 142.88 | -5.06% | -1.80% |
| DHR | WS | 232.16 | 225.77 | -2.75% | +0.51% |
| TOST | WS | 33.52 | 33.65 | +0.39% | +3.65% |
| GME | WS | 25.62 | 25.36 | -1.01% | +2.24% |
| MDT | WS | 100.99 | 102.32 | +1.32% | +4.58% |

MDT led, then TOST. Mean excess of the seven slipped from +1.93% through 11-16 to +1.42%.

## 11-16 pick follow-up (entry = 11-13 close, marked to the 11-17 close, excess vs SPY)

SPY 754.37 to 732.44, -2.91%.

| tk | arm (11-16) | entry | 11-17 | return | excess vs SPY |
|---|---|---|---|---|---|
| CACI | WS | 642.22 | 624.01 | -2.84% | +0.07% |
| DHR | WS | 233.02 | 225.77 | -3.11% | -0.20% |
| GME | WS | 25.85 | 25.36 | -1.90% | +1.01% |
| TTEK | WS | 38.83 | 38.40 | -1.11% | +1.80% |

Mean excess of the four slipped from +1.32% through 11-16 to +0.67%. TTEK still leads and is back in today's confirmed table. DHR is now slightly behind SPY over this window.

## 11-17 pick follow-up (entry = 11-16 close, marked to the 11-17 close, excess vs SPY)

SPY 739.95 to 732.44, -1.01%.

| tk | arm (11-17) | entry | 11-17 | return | excess vs SPY |
|---|---|---|---|---|---|
| ANF | WS | 145.77 | 142.88 | -1.98% | -0.97% |
| RVTY | WS | 148.85 | 147.79 | -0.71% | +0.30% |
| SIG | WS | 109.18 | 104.18 | -4.58% | -3.56% |
| SDGR | WS | 27.36 | 25.66 | -6.21% | -5.20% |
| DHR | WS | 229.91 | 225.77 | -1.80% | -0.79% |
| GME | WS | 25.60 | 25.36 | -0.94% | +0.08% |
| EL | WS | 108.61 | 104.52 | -3.77% | -2.75% |
| GILD | WS | 167.58 | 170.26 | +1.60% | +2.61% |

GILD led the one-day window but is now over the ~8% stretch line, so it drops out of today's confirmed table. Mean excess of the eight: -1.28%. SDGR was the laggard. DHR and GME are no longer in the scan results.

## Related Pages

- [[scan-quality-2026-11-17]]
- [[scan-quality-2026-11-16]]
- [[scan-quality-2026-11-13]]
- [[scan-quality-2026-11-11]]
- [[scan-quality-2026-11-04]]
- [[bt-2026-10-22-trend-breakout-vs-weekly-swing]]
- [[bt-2026-10-27-both-lookahead-free]]
- [[signal-ranking]]

---

*Last compiled: 2026-11-18*
