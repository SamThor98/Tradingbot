---
source: schwab_skill/webapp/webapp.db (app_state last_scan job bc739bc2e2 / scan_id 31b965af874f, /api/scan/status); yfinance daily bars through 2026-11-18 for cohort and name follow-up only
created: 2026-11-19
updated: 2026-11-19
tags: [scan-quality, ranking, tracking, shadow, trend-breakout, weekly-swing, data-quality, regime-gate]
---

# Scan Quality 2026-11-19

> Scan desk premarket run after Sam said to recheck first and restart only if the dashboard was still hung. Health answered normally, so the dashboard was not restarted. The weekly SP1500 dual-strategy job ran and was blocked by the regime gate before Stage A: SPY's 11-18 close 730.20 is below the 200-day SMA 732.55. No candidates, no provisional list, and no universe-level data flags to compare with prior days. Cohort follow-up below uses yfinance through the 11-18 close, not today's scan results.

## Dashboard recheck (no restart)

The routine had seen curl exit 52 at 08:04 CST. Sam approved a restart only if the dashboard was still hung after a recheck.

At 08:06:47 CST a dashboard was already listening on `127.0.0.1:8182`. It was not the Nov 18 08:04 CST pair (starter 12252 / uvicorn 19464). The live processes were `scripts\start_local_dashboard.py` starter pid 19416 and uvicorn pid 21300, both started 11-18 20:52:43 CST, a start this scan-desk session did not perform. The scheduler was left alone: `run_scheduler_forever.ps1` pid 6752 (started 11-17 11:23:27 CST) and `main.py` pid 13620 (started 11-18 20:53:23 CST). No `tab_agent_lab.py` process was running.

Working set at 08:06:58 CST: uvicorn 145.2 MB (private 597.7 MB), starter 28.1 MB (private 18.7 MB).

`GET /api/health` was checked five times over about 2.4 minutes, all HTTP-successful with `ok` and a rising uptime:

- 08:06:48 CST, uptime 40443s (curl exit 0)
- 08:06:58 CST, uptime 40453s (curl exit 0)
- 08:07:43 CST, uptime 40498s (curl exit 0)
- 08:08:28 CST, uptime 40543s (curl exit 0)
- 08:09:13 CST, uptime 40588s (curl exit 0)

`GET /api/scan/status` at 08:09:13 CST was idle. Because health answered normally across the recheck window, scan desk did not restart the dashboard and ran today's scan on pids 19416 / 21300. PR #66 is still unmerged, so `/api/health` has no `memory_rss_mb`; RSS below is `Get-Process WorkingSet64`.

## Today's scan (job bc739bc2e2, scan_id 31b965af874f) — blocked

- Params: `universe_preset=sp1500`, `scan_timeframe=weekly`, `strategy_ids=[trend_breakout, weekly_swing]`. Started 08:09:25 CST, finished 08:09:28 CST (3 seconds). `signals_found=0`, no rows in `scan_results` for this job_id, `error=null`.
- The job was blocked by the hard regime gate before the watchlist was loaded: `scan_blocked=true`, `scan_blocked_reason=bear_regime_spy_below_200sma`, headline "Scan blocked by regime gate: SPY $730.2 below 200 SMA $732.55." `regime_bullish=false`, `scan_allow_bear_regime=false`, `regime_fail_closed_mode=true`. `regime_v2_score` is null and the bucket is `unknown` because that layer did not run. Regime history still came from Schwab (290 bars). Session health at start used the completed 11-18 SPY close 730.20 (`bar_last_date=2026-11-18`, premarket `quote_last=737.92`, `bar_age_calendar_days=1`). The premarket quote was above the 200-day SMA; the gate correctly used the last completed close, which was not.
- Independent check: yfinance 11-18 SPY close 730.20 vs SMA200 732.55, 2.35 points / 0.32% below. That matches the scanner's Schwab figures.
- Funnel is empty because the universe was never evaluated: `watchlist_size=0`, Stage A evaluated 0, candidates 0, shortlisted 0, horizon admitted 0, Stage B 0, `data_provider_primary_count=0`. `unresolved_sector_symbols=0` is not comparable to 356 on 11-18 or 475 on 11-17; those counts only exist after a watchlist is loaded. `data_quality=ok`. `pruned_admits` is still absent (PR #67 unmerged), and would not have been informative here anyway.
- Memory: uvicorn working set was 145.4 MB just before the POST, 160.4 MB at 08:09:34 CST when status flipped to completed, 165.2 MB at 08:09:58 CST, and 177.2 MB at 08:11:00 CST. There was no 2.8 GB Stage A spike, because Stage A did not run.
- As of 08:11 CST, `last_scan` is still this blocked weekly job (0 signals). `prev_scan` is the 11-18 08:45:44 CST daily default scan (1 signal, CBRL, scan_id `9104bedd434b`) that overwrote yesterday's weekly results. No new daily overwrite had landed yet in the minutes after this job. Ranking uses this job's `/api/scan/status` and `last_scan`, which agree.

## Ranked

No confirmed table and no provisional list. The scan returned no signals, so there is nothing to sort by stretch, no Altman or buyout screen on today's results, and no completed-bar TB recheck from the scanner. The names below are follow-up on prior lists, marked to the 11-18 close with yfinance; they are not today's scan output.

## Follow-up on yesterday's confirmed list and missing names (yfinance, 11-18 close)

Yesterday's eight confirmed WS names all still pass the weekly-swing rule on the completed week ending 11-13. First-fire dates are unchanged. None of this was emitted by today's blocked job.

- SDGR: 27.20, -0.5% vs SMA50, ATR14 2.65, earnings 02-24, still since the week ending 11-06. Led the new 11-18 cohort.
- SIG: 109.12, -0.4% vs SMA50, ATR14 5.67, earnings 12-02, still since the week ending 10-09.
- ANF: 147.01, -0.7% vs SMA50, ATR14 8.04, earnings 11-24 (5 days). Still since the week ending 09-04.
- RVTY: 152.43, +0.5% vs SMA50, ATR14 8.71, earnings 02-01, still since the week ending 06-26. Close is back above SMA50, the Stage 2 stack now holds, and the completed-bar TB rule would pass (price > SMA50 > SMA150 > SMA200, SMA200 rising, close >= 85% of the 252-day high, close >= the prior day's high). That is a market observation only; it is not a scan candidate today.
- VEEV: 277.20, -5.3% vs SMA50, ATR14 9.11, earnings 12-03, still since the week ending 09-25. Laggard of the 11-18 group.
- APPF: 209.65, -1.4% vs SMA50, ATR14 9.20, earnings 01-28, still since the week ending 11-06.
- EL: 104.04, +2.0% vs SMA50, ATR14 4.93, earnings 02-03, still since the week ending 10-23. SMA200 still not rising; the 50/150/200 stack now holds (SMA150 91.31 vs SMA200 91.09).
- TTEK: 38.11, +5.2% vs SMA50, ATR14 1.592, earnings 01-27, still since the week ending 10-23. Still inside the ~8% line.

Prior names that still pass WS on the week ending 11-13, but were already missing from the 11-18 scan results and were not scanned today:

- DHR: 228.58, +2.1% vs SMA50, 1.42 points / 0.62% below 230, carried since the week ending 10-09. SMA200 not rising. Stack barely holds (SMA150 201.54 vs SMA200 201.12).
- GME: 26.53, +7.7% vs SMA50, ATR14 0.984, still since the week ending 10-23, just inside the ~8% line.
- CACI: 609.32, -3.0% vs SMA50, ATR14 27.35, still fresh on the week ending 11-13. SMA150 563.05 remains below SMA200 568.98.
- MRK: 137.78, -5.5% vs SMA50, ATR14 4.16, still since the week ending 10-30.
- TOST: 34.00, +6.5% vs SMA50, ATR14 1.502, still since the week ending 11-06, and back under 8%. Stack holds; SMA200 is now rising.
- NSIT: 161.81, -1.3% vs SMA50, ATR14 10.67, still fresh on the week ending 11-13. Today's scan did not recompute Altman; on 11-18 it was z 0.86 (distress).

BIO remains off the weekly-swing trigger (11-18 close 370.17, -0.5% vs SMA50). GILD is +8.1% vs SMA50, just over the ~8% line.

## DHR vs the 230 pullback level

11-18 close 228.58, which is 1.42 points / 0.62% below 230. Path since the 11-03 entry close 230.11: 11-04 234.93, 11-05 226.34, 11-06 230.25, 11-09 235.12, 11-10 236.11, 11-11 235.31, 11-12 232.16, 11-13 233.02, 11-16 229.91, 11-17 225.77, 11-18 228.58. The WS trigger is still true. DHR was already absent from the 11-18 scan results and was not evaluated today.

## 11-04 pick follow-up (entry = 11-03 close, marked to the 11-18 close, excess vs SPY)

SPY 754.35 to 730.20, -3.20%.

| tk | arm (11-04) | entry | 11-18 | return | excess vs SPY |
|---|---|---|---|---|---|
| OKTA | WS | 189.68 | 195.61 | +3.13% | +6.33% |
| PTEN | WS | 11.75 | 9.71 | -17.36% | -14.16% |
| DHR | WS | 230.11 | 228.58 | -0.66% | +2.54% |
| RAL | TB | 71.31 | 66.57 | -6.65% | -3.45% |

The mean excess of the four improved from -4.84% through 11-17 to -2.19%, almost entirely from OKTA's bounce. DHR is still ahead of SPY. PTEN remains the laggard.

## 11-11 pick follow-up (entry = 11-10 close, marked to the 11-18 close, excess vs SPY)

SPY 749.92 to 730.20, -2.63%.

| tk | arm (11-11) | entry | 11-18 | return | excess vs SPY |
|---|---|---|---|---|---|
| APPF | WS | 224.76 | 209.65 | -6.72% | -4.09% |
| DHR | WS | 236.11 | 228.58 | -3.19% | -0.56% |

Mean excess of the two improved slightly from -2.70% through 11-17 to -2.33%.

## 11-13 pick follow-up (entry = 11-12 close, marked to the 11-18 close, excess vs SPY)

SPY 757.12 to 730.20, -3.56%.

| tk | arm (11-13) | entry | 11-18 | return | excess vs SPY |
|---|---|---|---|---|---|
| BIO | WS | 370.48 | 370.17 | -0.08% | +3.47% |
| MRK | WS | 146.95 | 137.78 | -6.24% | -2.68% |
| ANF | WS | 150.49 | 147.01 | -2.31% | +1.24% |
| DHR | WS | 232.16 | 228.58 | -1.54% | +2.01% |
| TOST | WS | 33.52 | 34.00 | +1.43% | +4.99% |
| GME | WS | 25.62 | 26.53 | +3.55% | +7.11% |
| MDT | WS | 100.99 | 100.72 | -0.27% | +3.29% |

GME led, then TOST. Mean excess of the seven improved from +1.42% through 11-17 to +2.78%. MRK is the only name behind SPY in this group.

## 11-16 pick follow-up (entry = 11-13 close, marked to the 11-18 close, excess vs SPY)

SPY 754.37 to 730.20, -3.20%.

| tk | arm (11-16) | entry | 11-18 | return | excess vs SPY |
|---|---|---|---|---|---|
| CACI | WS | 642.22 | 609.32 | -5.12% | -1.92% |
| DHR | WS | 233.02 | 228.58 | -1.91% | +1.30% |
| GME | WS | 25.85 | 26.53 | +2.63% | +5.83% |
| TTEK | WS | 38.83 | 38.11 | -1.85% | +1.35% |

Mean excess of the four improved from +0.67% through 11-17 to +1.64%. GME led. CACI is the only name behind SPY.

## 11-17 pick follow-up (entry = 11-16 close, marked to the 11-18 close, excess vs SPY)

SPY 739.95 to 730.20, -1.32%.

| tk | arm (11-17) | entry | 11-18 | return | excess vs SPY |
|---|---|---|---|---|---|
| ANF | WS | 145.77 | 147.01 | +0.85% | +2.17% |
| RVTY | WS | 148.85 | 152.43 | +2.41% | +3.72% |
| SIG | WS | 109.18 | 109.12 | -0.05% | +1.26% |
| SDGR | WS | 27.36 | 27.20 | -0.58% | +0.73% |
| DHR | WS | 229.91 | 228.58 | -0.58% | +0.74% |
| GME | WS | 25.60 | 26.53 | +3.63% | +4.95% |
| EL | WS | 108.61 | 104.04 | -4.21% | -2.89% |
| GILD | WS | 167.58 | 168.98 | +0.84% | +2.15% |

Mean excess of the eight improved from -1.28% through 11-17 to +1.60%. GME led, then RVTY. EL is the only name behind SPY.

## 11-18 pick follow-up (entry = 11-17 close, marked to the 11-18 close, excess vs SPY)

SPY 732.44 to 730.20, -0.31%.

| tk | arm (11-18) | entry | 11-18 | return | excess vs SPY |
|---|---|---|---|---|---|
| SDGR | WS | 25.66 | 27.20 | +6.00% | +6.31% |
| SIG | WS | 104.18 | 109.12 | +4.74% | +5.05% |
| ANF | WS | 142.88 | 147.01 | +2.89% | +3.20% |
| RVTY | WS | 147.79 | 152.43 | +3.14% | +3.45% |
| VEEV | WS | 288.41 | 277.20 | -3.89% | -3.58% |
| APPF | WS | 211.98 | 209.65 | -1.10% | -0.79% |
| EL | WS | 104.52 | 104.04 | -0.46% | -0.15% |
| TTEK | WS | 38.40 | 38.11 | -0.76% | -0.45% |

Mean excess of the eight: +1.63%. SDGR led. VEEV was the laggard. These are yesterday's confirmed names marked forward; today's scan did not re-confirm them.

## Related Pages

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

*Last compiled: 2026-11-19*
