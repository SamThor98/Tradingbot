---
source: schwab_skill/webapp/webapp.db (scan_results job cd09477fcb / scan_id 5ca23207b7fc, app_state last_scan); yfinance daily bars through 2026-11-13
created: 2026-11-16
updated: 2026-11-16
tags: [scan-quality, ranking, tracking, shadow, trend-breakout, weekly-swing, data-quality]
---

# Scan Quality 2026-11-16

> Scan desk premarket run after Sam asked to restart the hung dashboard and scan. The dashboard was already up at 08:06 CST (not restarted by scan desk). 4 WS qualifiers after stretch and Altman filters; no confirmed TB or both names after those filters. Both executable names (ABNB, CHRD) confirm on completed bars but are excluded (stretch and Altman). BIO has dropped off the weekly-swing trigger. MRK still passes WS and is missing from the results again.

## Dashboard restart

The Nov 13 09:27 CST uvicorn worker was no longer on 8182 when scan desk first got a connected shell at 08:09 CST. The hung-dashboard pattern had already returned within three days of that restart: around 08:02 CST the listener on 8182 accepted connections but returned empty replies, the same failure as on Nov 12 and 13. Sam approved "Restart and run," but the PC dropped offline before any processes could be stopped, and it stayed offline through several retries.

By 08:09 CST the machine was back and a fresh dashboard was already running. `scripts\start_local_dashboard.py --no-pull` (pid 13976, start 08:06:06 CST) had a uvicorn child on 127.0.0.1:8182 (pid 18228, start 08:06:09 CST). The parent was powershell pid 7332 running a temp script `ps-script-ae5d2bc2-72f7-446d-92e2-5c2e240034a8.ps1`. That start was two minutes before Sam's 08:08 CST "go," and it was not done by this scan-desk session. No `tradingbot-dashboard-20261116-*.log` files were created, unlike the official Start-Process launch on Nov 13. Working set at 08:09 CST was about 201–212 MB. `GET /api/scan/status` returned idle JSON (HTTP 200 in 49 ms). The Nov 13 err log (`tradingbot-dashboard-20261113-092713.err.log`) still has no traceback, only the normal startup banner; the earlier hang again left no stack trace.

Because the process was already healthy and idle, scan desk did not stop it and did not launch a second copy. The scheduler (`run_scheduler_forever.ps1` started 08:04:02 CST / `main.py` pid 7456) was left running. At 08:52:55 CST, about 47 minutes after the 08:06:09 CST start and just after today's scan finished, uvicorn's working set was 832.8 MB.

## Today's scan (job cd09477fcb, scan_id 5ca23207b7fc)

- Params: `universe_preset=sp1500`, `scan_timeframe=weekly`, `strategy_ids=[trend_breakout, weekly_swing]`. Started 08:10:29 CST, finished 08:52:38 CST (42m 9s). 42 signals, 2 `executable=true` (ABNB, CHRD), so a Discord Approve/Reject prompt may have gone out for those names. Scan desk did not click or send Approve/Reject.
- Stage 2 ran: `stage2_fail=1160`, `watchlist_size=1502`, Stage A evaluated 1502, Stage A candidates 70, shortlisted 42, Stage B 42, final 42 (`quality_gates_filtered=0`). Triggered plugins: weekly_swing 42, trend_breakout 2 (ABNB, CHRD), both 2 (ABNB, CHRD).
- Data: `data_provider_primary_count=1502` (Schwab), fallback 0, `data_quality=ok`, regime history from schwab. Minor: `df_empty=12` (up from 10 on 11-13), `bars_stale=2` (down from 3), `too_few_candles=2`, `unresolved_sector_symbols=1`, `silent_fallback_count=2`, `fallback_inconsistent_count=2`. `ranked_on_fallback_basis=0`. All 42 rows have `business_as_of=2026-11-16` and `data_provider=schwab`.
- Mixed price basis / unfinished daily bars: the job started at 08:10:29 CST, before the 08:30 open, and finished at 08:52:38 CST, after the open, so later evaluation could see today's incomplete regular-session bar. Session health at start used the completed 11-13 SPY close 754.37 (`bar_last_date=2026-11-13`, premarket `quote_last=749.4195`, `bar_age_calendar_days=3`). Ranking, stretch, ATR14, and the TB completed-bar check below use the 11-13 close only. Notable scan-price vs 11-13 close gaps: HNI 49.46 vs 48.31 (+2.4%), ASO 68.95 vs 67.59 (+2.0%), KNSL 401.00 vs 395.89, RLI 70.47 vs 69.65, WTRG 45.73 vs 45.23, DXC 14.89 vs 14.73, AMPH 29.68 vs 29.37, TTEK 39.18 vs 38.83, GME 25.58 vs 25.85 (-1.0%), TOST 34.41 vs 34.68 (-0.8%). CACI, DHR, ABNB, and CHRD matched the 11-13 close.
- Regime: regime_v2 70.45 (high), unchanged from 11-13, vs 73.18 on 11-11 and 75.45 on 11-04. SPY 754.37 vs SMA200 731.92.
- Buyout check (web search): no announced cash-buyout or merger of CACI, DHR, GME, or TTEK as targets. CACI is an acquirer (ARKA closed 2026-03-09; Datalynx on 2026-02-17). DHR remains an acquirer. TTEK has been an acquirer (Halvik, Providence) and reported FY2026 results on 11-11. A May 2026 proposal listed GameStop as the acquirer of eBay, not a takeout target.

## Ranked (exclude >~8% over SMA50 on the 11-13 close, Altman distress <1.81, buyout targets; sort by low stretch)

Stop = scan `stop_pct` applied to the 11-13 close. ATR14 is the repo fallback (simple 14-day mean of true range) on completed bars through 11-13. Earnings from yfinance `get_earnings_dates`. All four qualifiers are weekly-swing only, so they are confirmed under the completed-bar rule (that rule applies to TB and both).

### Confirmed

| # | tk | arm | close 11-13 | sma50 | sma200 | ext50 | stop | ATR14 | earnings | exec | prov | note |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | CACI | WS | 642.22 | 627.74 | 568.88 | +2.3% | 576.59 | 26.25 | 01-20 | no | no | Fresh WS, week ending 11-13. SMA150 561.21 is below SMA200, so Stage 2 does not hold. |
| 2 | DHR | WS | 233.02 | 222.51 | 201.00 | +4.7% | 216.83 | 6.47 | 01-27 | no | no | Repeat from 11-04, 11-11, and 11-13. Carried since the week ending 10-09. 11-13 close is +3.02 / +1.3% above 230. SMA200 not rising. |
| 3 | GME | WS | 25.85 | 24.25 | 22.81 | +6.6% | 23.14 | 0.921 | 12-08 | no | no | Carried since the week ending 10-23. Scan price 25.58 is 1.0% below the 11-13 close. Beneish manipulator flag; Altman z 2.35 is above the 1.81 line. Stage 2 stack does not hold. |
| 4 | TTEK | WS | 38.83 | 36.06 | 33.21 | +7.7% | 35.31 | 1.59 | 01-27 | no | no | Carried since the week ending 10-23. Altman n/a. Scan stretch was +8.5% on 39.18 (would have failed the ~8% filter); the 11-13 close brings it just inside. Reported FY2026 earnings 11-11. Close is below the 11-12 high 41.77. |

### Provisional

No TB or both hit fails the completed-bar breakout check. The only two such hits, both executable, confirm on the 11-13 close (price > SMA50 > SMA150 > SMA200, SMA200 rising over 19 bars, close ≥ 85% of the 252-day high, close ≥ the prior day's high) but are already excluded below. If a Discord prompt went out for ABNB or CHRD, do not treat them as confirmed qualifiers.

Excluded, Altman distress and not otherwise stretched past ~8%: CHRD (z 1.34, +3.5%, both, executable, TB confirms on completed bars; fresh WS, week ending 11-13; earnings 02-24), HNI (z 1.35, +2.1%, also Beneish; scan price 49.46 is 2.4% above the 11-13 close 48.31).
Excluded, stretched (and some also distressed): GILD (+8.4%), TOST (+8.8%, just over the line; scan stretch was +7.9% on 34.41, 0.8% below the 11-13 close 34.68, so the scan print would have kept it inside), WTRG (+8.9%, also z 0.78), MDT (+9.8%; was just inside at +8.0% on the 11-12 close), EL, KNSL (Altman n/a), PG, BJ, ABNB (+10.4%, both, executable, TB confirms on completed bars; earnings 02-11), RSG, ICE (also z 0.66), SMP (also z 1.54), ATR, MSI, ULTA, MSCI, OPCH, DXC (also z 0.22), AMPH, RLI (Altman n/a), CVCO, PTC (Altman n/a), MCK, USPH, ACN, ALLE, TYL, REGN, G, STE, HAS, EXPO, ASO, BSY, TRUP, VYX (+31.3%, also z 0.75).

## BIO, MRK, and other WS names missing from today's 42

BIO and MRK are not in job `cd09477fcb`. That continues the 11-11 / 11-12 absence, with one important change: BIO no longer passes the weekly-swing rule on the completed week ending 11-13. The 11-13 weekly close 366.36 fell below the 10-week SMA 370.58 (30-week SMA is still rising; close is still ≥ 85% of the 52-week high). BIO was a fresh trigger on the week ending 11-06, which was still the last completed Friday week during the 11-13 morning scan. After Friday's week closed, the signal should drop, so today's absence is expected.

MRK still passes WS on the week ending 11-13, first true on the week ending 10-30, 11-13 close 147.76, +1.1% vs SMA50. It would have ranked at the top of today's table if it had appeared. ANF (WS since the week ending 09-04, close 148.88, +0.3%) and APPF (WS since the week ending 11-06, close 224.34, +5.7%) also still pass and are absent. The shortlist cap trimmed Stage A from 70 candidates to 42, which is a possible cause, but the prune list is not stored in diagnostics, so this is still unexplained. They are not added to the confirmed table because they were not in the scan results.

## DHR vs the 230 pullback level

11-13 close 233.02, which is 3.02 points / 1.3% above 230. Path since the 11-03 entry close 230.11: 11-04 234.93, 11-05 226.34 (broke 230), 11-06 230.25, 11-09 235.12, 11-10 236.11, 11-11 235.31, 11-12 232.16, 11-13 233.02. Still a WS qualifier, now at +4.7% vs SMA50 (was +4.5% on the 11-12 close).

## Weekly-swing first-fire dates (completed W-FRI weeks)

Trigger: weekly close > 10w SMA > 30w SMA, 30w rising over 8 weeks, close ≥ 85% of the 52-week high. Date is the start of the current true streak.

- CACI: fresh, week ending 11-13.
- DHR: carried forward since the week ending 10-09 (unchanged).
- GME: carried forward since the week ending 10-23.
- TTEK: carried forward since the week ending 10-23.
- MRK (not in results): carried forward since the week ending 10-30.
- ANF (not in results): carried forward since the week ending 09-04.
- APPF (not in results): carried forward since the week ending 11-06.
- BIO (not in results): no longer true on the week ending 11-13.

## 11-04 pick follow-up (entry = 11-03 close, marked to the 11-13 close, excess vs SPY)

SPY 754.35 to 754.37, +0.00%.

| tk | arm (11-04) | entry | 11-13 | return | excess vs SPY |
|---|---|---|---|---|---|
| OKTA | WS | 189.68 | 182.87 | -3.59% | -3.59% |
| PTEN | WS | 11.75 | 10.97 | -6.64% | -6.64% |
| DHR | WS | 230.11 | 233.02 | +1.26% | +1.26% |
| RAL | TB | 71.31 | 68.73 | -3.62% | -3.62% |

DHR is still the only 11-04 qualifier ahead of SPY over this window. The mean excess of the four improved from -3.64% through 11-12 to -3.15%. PTEN remains the laggard but recovered some of the 11-12 drawdown (-9.56% excess through 11-12). RAL slipped from -1.40% excess through 11-12 to -3.62%.

## 11-11 pick follow-up (entry = 11-10 close, marked to the 11-13 close, excess vs SPY)

SPY 749.92 to 754.37, +0.59%.

| tk | arm (11-11) | entry | 11-13 | return | excess vs SPY |
|---|---|---|---|---|---|
| APPF | WS | 224.76 | 224.34 | -0.19% | -0.78% |
| DHR | WS | 236.11 | 233.02 | -1.31% | -1.90% |

APPF is slightly below its 11-10 entry and did not appear in today's 42, though the WS trigger is still true (see above). Mean excess of the two: -1.34%.

## 11-13 pick follow-up (entry = 11-12 close, marked to the 11-13 close, excess vs SPY)

SPY 757.12 to 754.37, -0.36%.

| tk | arm (11-13) | entry | 11-13 | return | excess vs SPY |
|---|---|---|---|---|---|
| BIO | WS | 370.48 | 366.36 | -1.11% | -0.75% |
| MRK | WS | 146.95 | 147.76 | +0.55% | +0.91% |
| ANF | WS | 150.49 | 148.88 | -1.07% | -0.71% |
| DHR | WS | 232.16 | 233.02 | +0.37% | +0.73% |
| TOST | WS | 33.52 | 34.68 | +3.46% | +3.82% |
| GME | WS | 25.62 | 25.85 | +0.90% | +1.26% |
| MDT | WS | 100.99 | 102.86 | +1.85% | +2.21% |

TOST led the one-day window but is now just over the ~8% stretch line, so it drops out of today's confirmed table. Mean excess of the seven: +1.07%.

## Scans not started by scan desk

- 11-16 08:47 CST artifact now in `prev_scan`: 2 signals (ELV, MOH), `at=2026-11-16T14:47:49+00:00`. This finished while today's weekly job was still running and was displaced when job `cd09477fcb` wrote `last_scan`. Timing lines up with the scheduler, which was already running (`run_scheduler_forever.ps1` started 08:04 CST). It is not in `scan_results` under a retained job_id. This looks like a daily default scan, not the weekly dual-strategy run.
- 11-13 afternoon jobs written after that morning's scan-quality page: `d1d66de502` (40 signals, 12:38 CST) and `4f555d1082` (39 signals, 13:41 CST). Neither included BIO, MRK, or DHR; only `d1d66de502` had ANF. Not written up as scan-quality pages.

## Related Pages

- [[scan-quality-2026-11-13]]
- [[scan-quality-2026-11-11]]
- [[scan-quality-2026-11-04]]
- [[bt-2026-10-22-trend-breakout-vs-weekly-swing]]
- [[bt-2026-10-27-both-lookahead-free]]
- [[signal-ranking]]

---

*Last compiled: 2026-11-16*
