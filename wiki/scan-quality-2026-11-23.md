---
source: schwab_skill/webapp/webapp.db (app_state last_scan job f0f4041774 / scan_id 0f549e1c72a6, /api/scan/status); earlier same-morning job a11e5ccb92 / scan_id 4cafdaf6950e; yfinance daily bars through 2026-11-20 for cohort and name follow-up only
created: 2026-11-23
updated: 2026-11-23
tags: [scan-quality, ranking, tracking, shadow, trend-breakout, weekly-swing, data-quality, regime-gate]
---

# Scan Quality 2026-11-23

> Scan desk run after the premarket routine missed because DESKTOP-B7O4H9H was off. Sam said the PC was on and connected at 08:36 CST. The dashboard was already up and answering, so it was not started or restarted (no restart approval today). The weekly SP1500 dual-strategy job ran after the 08:30 open and was blocked by the regime gate before Stage A. The job used an unfinished 11-23 bar (SPY 718.11 vs SMA200 730.45). The last completed close, Friday 11-20, is 689.81 vs yfinance SMA200 732.76, so the block also holds on completed bars. No candidates and no provisional list. Cohort follow-up below is marked to the 11-20 close with yfinance, not today's scan results.

## Dashboard (no start or restart)

Health at 08:37:39 CST: `GET /api/health` returned ok, version 0.2.0, uptime 411 seconds, curl exit 0 in 1.36s. `/api/health` still has no `memory_rss_mb` (PR #66 unmerged).

The process on `127.0.0.1:8182` was uvicorn pid 18924, started 08:30:40 CST, under `scripts\start_local_dashboard.py --no-pull` (starter pids 20388 / 20412, started 08:30:38 CST). This scan-desk session did not start that process. Working set at 08:37:39 CST was 460 MB (private 1326.9 MB), already elevated for a process that was only a few minutes old, likely from the earlier blocked job below.

The scheduler was left alone: `run_scheduler_forever.ps1` pid 6972 and `main.py` pid 11924, both started 08:28 CST. No `tab_agent_lab.py` process was running.

A weekly SP1500 job had already completed before this run: job a11e5ccb92 / scan_id 4cafdaf6950e, 08:31:10-08:32:07 CST, 0 signals, also blocked (`SPY $722.89 below 200 SMA $730.47`), `data_quality=degraded`. Scan desk still posted the requested weekly job on the existing dashboard.

## Today's scan (job f0f4041774, scan_id 0f549e1c72a6) — blocked

- Params: `universe_preset=sp1500`, `scan_timeframe=weekly`, `strategy_ids=[trend_breakout, weekly_swing]`. Started 08:37:57 CST, finished 08:38:25 CST (28 seconds). `signals_found=0`, no rows in `scan_results` for this job_id, `error=null`.
- Blocked by the hard regime gate before the watchlist was loaded: `scan_blocked=true`, `scan_blocked_reason=bear_regime_spy_below_200sma`, headline "Scan blocked by regime gate: SPY $718.11 below 200 SMA $730.45." `regime_bullish=false`, `scan_allow_bear_regime=false`, `regime_fail_closed_mode=true`. `regime_v2_score` is null and the bucket is `unknown` because that layer did not run. Regime history came from yfinance (291 bars), not Schwab.
- This is an intraday run. Session health used today's unfinished bar as the last daily close: `bar_last_date=2026-11-23`, `bar_age_calendar_days=0`, `last_daily_close=717.99`, `spy_price=718.11`. The live SPY quote was unavailable (`quote_failure_reason=http_error`, HTTP 500, `quote_last=null`).
- Independent completed-bar check (yfinance, Friday 11-20): SPY close 689.81 vs SMA200 732.76, 42.95 points / 5.86% below. Thursday 11-19 closed at 715.87. The Monday print the gate used is a bounce off Friday's close, and is still below the 200-day. The block holds on both the unfinished Monday bar and the last completed close. The gate was not bypassed.
- Funnel is empty because the universe was never evaluated: `watchlist_size=0`, Stage A candidates 0, `data_provider_primary_count=0`. `unresolved_sector_symbols=0` is not comparable to 356 on 11-18 or 475 on 11-17. `df_empty=0`, `too_few_candles=0`, `bars_stale=0`. `pruned_admits` is still absent (PR #67 unmerged).
- Data quality is `degraded`, reasons: `quote_unavailable`, and `sec_cache_stale_age_h_95.9_gt_72.0`. The SEC cache latest timestamp is 11-19 08:45:35 CST, about 95.9 hours old at job start, consistent with the PC having been off since late Thursday.
- Memory: uvicorn working set was 394 MB just after the POST and 383.6 MB at 08:39:07 CST. There was no 2.8 GB Stage A spike, because Stage A did not run.
- As of 08:39 CST, `last_scan` is this blocked weekly job. `prev_scan` is still the 11-19 08:46:53 CST daily scan (1 signal), not the 08:31 CST blocked weekly job. Ranking uses this job's `/api/scan/status`, which agrees with `last_scan`.

## Ranked

No confirmed table and no provisional list. The scan returned no signals, so there is nothing to sort by stretch, no Altman or buyout screen on today's results, and no completed-bar TB recheck from the scanner. If the gate had not blocked, any trend-breakout or "both" hit from this post-open run would have been marked provisional, because today's bar is unfinished. Weekly-swing names would have been judged on the now-completed week ending 11-20. The names below are yfinance follow-up on prior lists, marked to that Friday close; they are not today's scan output.

## Follow-up on the 11-18 confirmed list and missing names (yfinance, 11-20 close)

Friday completed a new weekly bar, so weekly-swing status is re-checked on the week ending 11-20, not carried forward from the week ending 11-13. Most of the prior names lost the trigger because the weekly close fell below the 10-week SMA.

Of yesterday's eight confirmed names (the 11-18 list), only TTEK still passes weekly swing:

- TTEK: 36.95, +1.9% vs SMA50, ATR14 1.602, earnings 01-27, still since the week ending 10-23. Weekly close 36.95 vs 10-week SMA 36.25. Still inside the ~8% line. SMA150 33.06 remains just below SMA200 33.18, so the daily stack does not hold.
- SDGR: 22.93, -16.8% vs SMA50, ATR14 2.68, earnings 02-24. WS now false (weekly close 22.93 vs 10-week SMA 27.13). Laggard of the 11-18 group.
- SIG: 98.19, -10.5% vs SMA50, ATR14 6.04, earnings 12-02. WS now false (98.19 vs 10-week 109.11).
- ANF: 137.92, -6.7% vs SMA50, ATR14 8.38, earnings 11-24 (tomorrow). WS now false (137.92 vs 10-week 145.98).
- RVTY: 145.22, -5.0% vs SMA50, ATR14 8.25, earnings 02-01. WS now false (145.22 vs 10-week 152.34).
- VEEV: 266.22, -9.1% vs SMA50, ATR14 10.15, earnings 12-03. WS now false (266.22 vs 10-week 292.82).
- APPF: 203.49, -4.2% vs SMA50, ATR14 8.62, earnings 01-28. WS now false (203.49 vs 10-week 211.86).
- EL: 99.46, -2.7% vs SMA50, ATR14 4.29, earnings 02-03. WS now false (99.46 vs 10-week 102.16). SMA200 still not rising.

Prior names that had still passed WS on the week ending 11-13:

- DHR: 220.36, -2.0% vs SMA50, ATR14 6.11, earnings 01-27. WS now false (weekly close 220.36 vs 10-week SMA 224.56). 9.64 points / 4.2% below 230. SMA200 not rising. Path since the 11-03 entry close 230.11, with later marks: 11-10 236.11, 11-12 232.16, 11-13 233.02, 11-16 229.91, 11-17 225.77, 11-18 228.58, 11-19 227.56, 11-20 220.36.
- GME: 26.66, +7.1% vs SMA50, ATR14 1.027, earnings 12-08. Still WS since the week ending 10-23, just inside the ~8% line.
- CACI: 587.81, -6.3% vs SMA50, ATR14 27.33, earnings 01-20. WS now false (587.81 vs 10-week 623.60).
- MRK: 133.72, -8.0% vs SMA50, ATR14 4.45, earnings 02-02. WS now false (133.72 vs 10-week 145.45).
- TOST: 31.42, -1.5% vs SMA50, ATR14 1.491, earnings 02-11. WS now false (31.42 vs 10-week 31.82).
- NSIT: 150.44, -8.2% vs SMA50, ATR14 10.08, earnings 02-04. WS now false (150.44 vs 10-week 162.56). Altman was z 0.86 on 11-18 and was not rescored today.

BIO remains off the weekly-swing trigger (358.90, -3.4% vs SMA50). Two other prior names still pass WS on the week ending 11-20: GILD 166.43, +5.8% vs SMA50, since the week ending 09-04; and MDT 99.94, +5.6% vs SMA50, since the week ending 10-30, with earnings 11-24 (tomorrow). Neither was emitted by today's blocked job.

## 11-04 pick follow-up (entry = 11-03 close, marked to the 11-20 close, excess vs SPY)

SPY 754.35 to 689.81, -8.56%.

| tk | arm (11-04) | entry | 11-20 | return | excess vs SPY |
|---|---|---|---|---|---|
| OKTA | WS | 189.68 | 191.46 | +0.94% | +9.49% |
| PTEN | WS | 11.75 | 9.47 | -19.40% | -10.85% |
| DHR | WS | 230.11 | 220.36 | -4.24% | +4.32% |
| RAL | TB | 71.31 | 63.24 | -11.32% | -2.76% |

Mean excess of the four improved from -2.19% through 11-18 to +0.05%, mostly because SPY fell harder than OKTA and DHR. PTEN remains the laggard in absolute and excess terms.

## 11-11 pick follow-up (entry = 11-10 close, marked to the 11-20 close, excess vs SPY)

SPY 749.92 to 689.81, -8.02%.

| tk | arm (11-11) | entry | 11-20 | return | excess vs SPY |
|---|---|---|---|---|---|
| APPF | WS | 224.76 | 203.49 | -9.46% | -1.45% |
| DHR | WS | 236.11 | 220.36 | -6.67% | +1.34% |

Mean excess of the two improved from -2.33% through 11-18 to -0.05%. Both names are down in absolute terms.

## 11-13 pick follow-up (entry = 11-12 close, marked to the 11-20 close, excess vs SPY)

SPY 757.12 to 689.81, -8.89%.

| tk | arm (11-13) | entry | 11-20 | return | excess vs SPY |
|---|---|---|---|---|---|
| BIO | WS | 370.48 | 358.90 | -3.13% | +5.76% |
| MRK | WS | 146.95 | 133.72 | -9.00% | -0.11% |
| ANF | WS | 150.49 | 137.92 | -8.35% | +0.54% |
| DHR | WS | 232.16 | 220.36 | -5.08% | +3.81% |
| TOST | WS | 33.52 | 31.42 | -6.26% | +2.63% |
| GME | WS | 25.62 | 26.66 | +4.06% | +12.95% |
| MDT | WS | 100.99 | 99.94 | -1.04% | +7.85% |

GME is the only name up in absolute terms and led excess. Mean excess of the seven improved from +2.78% through 11-18 to +4.77%. MRK is the only name slightly behind SPY.

## 11-16 pick follow-up (entry = 11-13 close, marked to the 11-20 close, excess vs SPY)

SPY 754.37 to 689.81, -8.56%.

| tk | arm (11-16) | entry | 11-20 | return | excess vs SPY |
|---|---|---|---|---|---|
| CACI | WS | 642.22 | 587.81 | -8.47% | +0.09% |
| DHR | WS | 233.02 | 220.36 | -5.43% | +3.13% |
| GME | WS | 25.85 | 26.66 | +3.13% | +11.69% |
| TTEK | WS | 38.83 | 36.95 | -4.84% | +3.72% |

Mean excess of the four improved from +1.64% through 11-18 to +4.65%. GME led. CACI is about flat vs SPY.

## 11-17 pick follow-up (entry = 11-16 close, marked to the 11-20 close, excess vs SPY)

SPY 739.95 to 689.81, -6.78%.

| tk | arm (11-17) | entry | 11-20 | return | excess vs SPY |
|---|---|---|---|---|---|
| ANF | WS | 145.77 | 137.92 | -5.39% | +1.39% |
| RVTY | WS | 148.85 | 145.22 | -2.44% | +4.34% |
| SIG | WS | 109.18 | 98.19 | -10.07% | -3.29% |
| SDGR | WS | 27.36 | 22.93 | -16.19% | -9.42% |
| DHR | WS | 229.91 | 220.36 | -4.15% | +2.62% |
| GME | WS | 25.60 | 26.66 | +4.14% | +10.92% |
| EL | WS | 108.61 | 99.46 | -8.42% | -1.65% |
| GILD | WS | 167.58 | 166.43 | -0.69% | +6.09% |

Mean excess of the eight slipped from +1.60% through 11-18 to +1.38%. GME led. SDGR was the laggard.

## 11-18 pick follow-up (entry = 11-17 close, marked to the 11-20 close, excess vs SPY)

SPY 732.44 to 689.81, -5.82%.

| tk | arm (11-18) | entry | 11-20 | return | excess vs SPY |
|---|---|---|---|---|---|
| SDGR | WS | 25.66 | 22.93 | -10.64% | -4.82% |
| SIG | WS | 104.18 | 98.19 | -5.75% | +0.07% |
| ANF | WS | 142.88 | 137.92 | -3.47% | +2.35% |
| RVTY | WS | 147.79 | 145.22 | -1.74% | +4.08% |
| VEEV | WS | 288.41 | 266.22 | -7.69% | -1.87% |
| APPF | WS | 211.98 | 203.49 | -4.01% | +1.82% |
| EL | WS | 104.52 | 99.46 | -4.84% | +0.98% |
| TTEK | WS | 38.40 | 36.95 | -3.78% | +2.04% |

Mean excess of the eight slipped from +1.63% through 11-18 to +0.58%. RVTY led. SDGR was the laggard. There was no 11-19 or 11-20 confirmed cohort: both sessions were blocked by the regime gate, and no 11-20 wiki page was in the catalog.

## Related Pages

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

*Last compiled: 2026-11-23*
