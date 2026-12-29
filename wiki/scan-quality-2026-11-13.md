---
source: schwab_skill/webapp/webapp.db (scan_results job 85de6a1465 / scan_id 1dc262c5dbc0, app_state last_scan); yfinance daily bars through 2026-11-12
created: 2026-11-13
updated: 2026-11-13
tags: [scan-quality, ranking, tracking, shadow, trend-breakout, weekly-swing, data-quality]
---

# Scan Quality 2026-11-13

> Scan desk mid-session run after Sam asked to restart the hung dashboard and scan. 7 WS qualifiers after stretch and Altman filters; no confirmed TB or both names. The only executable (WMG, both) is provisional on completed bars and is excluded for Altman distress. No announced cash-buyout or merger targets among the qualifiers.

## Dashboard restart

The Nov 11 15:32 CST uvicorn worker (pid 15816, starter pid 21172, `start_local_dashboard.py --no-pull`) was still listening on 127.0.0.1:8182. Earlier this week it accepted connections but returned empty replies (`curl` exit 52). At restart time today it was responding again and still held yesterday afternoon's completed job `5fe760b001` in memory. Working set was 1.08 GB, CPU time 5830 s over ~42 hours.

Logs for that process (`tradingbot-dashboard-20261111-082532.*.log`) have no traceback. The last stderr writes are from the morning of 11-11 (before the 15:32 CST relaunch): Finnhub earnings rate-limit backoff (up to 24 s), many debate-committee request timeouts, then a Schwab market token-refresh 503. After the 15:32 CST relaunch, only the starter banner was written to stdout; uvicorn logs were not flushed to those files. Likely cause: a long-lived single uvicorn worker that leaked memory and intermittently wedged (TCP accept, empty HTTP body), possibly aggravated by debate-committee timeouts and the token-refresh failure.

Per Sam's "Restart and run," scan desk stopped only the starter and uvicorn (pids 21172 and 15816). The scheduler (`run_scheduler_forever.ps1` pid 14784 / `main.py` pid 8004) was left running. Relaunch at 09:27 CST used `scripts\start_local_dashboard.py` from `D:\TradingBot\schwab_skill` with new logs `tradingbot-dashboard-20261113-092713.{out,err}.log`. The starter re-exec'd as pid 19988 (`--no-pull`); uvicorn pid 4008 came up on 8182 with "Application startup complete." `GET /api/scan/status` returned idle JSON (HTTP 200), no Schwab 401.

## Today's scan (job 85de6a1465, scan_id 1dc262c5dbc0)

- Params: `universe_preset=sp1500`, `scan_timeframe=weekly`, `strategy_ids=[trend_breakout, weekly_swing]`. Started 09:27:51 CST, finished 10:08:28 CST (40m 37s). Stage A 1637.3 s, Stage B 268.7 s. 39 signals, 1 `executable=true` (WMG), so a Discord Approve/Reject prompt may have gone out for WMG. Scan desk did not click or send Approve/Reject.
- Stage 2 ran: `stage2_fail=1169`, `watchlist_size=1502`, Stage A evaluated 1502, shortlisted 41, Stage B 41, final 39 (`quality_gates_filtered=1`). Triggered plugins: weekly_swing 39, trend_breakout 1 (WMG), both 1 (WMG).
- Data: `data_provider_primary_count=1502` (Schwab), fallback 0, `data_quality=ok`, regime history from schwab. Minor: `df_empty=10`, `bars_stale=3`, `too_few_candles=2`, `unresolved_sector_symbols=1`, `silent_fallback_count=3`, `fallback_inconsistent_count=3`. `ranked_on_fallback_basis=0`. All 39 rows have `business_as_of=2026-11-13` and `data_provider=schwab`.
- Mixed price basis / unfinished daily bars: the job started at 09:27:51 CST, well after the 08:30 open, and finished at 10:08:28 CST, so evaluation used today's incomplete regular-session bar. Session health at start used the in-progress 11-13 SPY bar 748.64 (`bar_last_date=2026-11-13`, `quote_last=748.66`). Ranking, stretch, ATR14, and the TB completed-bar check below use the 11-12 close only. Notable scan-price vs 11-12 close gaps: VIR 9.88 vs 12.12 (-18.5%), ANF 147.06 vs 150.49, TOST 34.73 vs 33.52, WMG 32.70 vs 31.67, GME 26.25 vs 25.62, MDT 102.93 vs 100.99.
- Regime: regime_v2 70.45 (high), vs 73.18 on 11-11 and 75.45 on 11-04. The scan's SPY 748.66 vs SMA200 731.89 is the unfinished 11-13 bar; the 11-12 SPY close is 757.12.
- Buyout check (web search): no announced cash-buyout or merger of BIO, MRK, ANF, DHR, TOST, GME, or MDT. DHR remains an acquirer (Masimo closed earlier; StatLab via Leica). BIO has activist pressure from Elliott, not a takeout. WMG (excluded below) acquired Zebralution Music on 11-03; WMG is the acquirer, not a target.

## Ranked (exclude >~8% over SMA50 on the 11-12 close, Altman distress <1.81, buyout targets; sort by low stretch)

Stop = scan `stop_pct` applied to scan price (mid-session 11-13). ATR14 is the repo fallback (simple 14-day mean of true range) on completed bars through 11-12. Earnings from yfinance `get_earnings_dates`. All seven qualifiers are weekly-swing only, so they are confirmed under the completed-bar rule (that rule applies to TB and both).

### Confirmed

| # | tk | arm | close 11-12 | sma50 | sma200 | ext50 | stop | ATR14 | earnings | exec | prov | note |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | BIO | WS | 370.48 | 373.38 | 316.63 | -0.8% | 333.71 | 13.65 | 02-11 | no | no | Clean WS; 11-12 close is below SMA50, so Stage 2 does not hold. |
| 2 | MRK | WS | 146.95 | 146.22 | 128.45 | +0.5% | 136.25 | 4.46 | 02-02 | no | no | Clean WS; Stage 2 holds on completed bars but TB did not trigger. Close is below the 11-11 high 147.62. |
| 3 | ANF | WS | 150.49 | 148.28 | 107.26 | +1.5% | 129.41 | 7.85 | 11-24 | no | no | Clean WS; earnings in 11 days. Stage 2 holds, but close is below the 11-11 high 157.29. |
| 4 | DHR | WS | 232.16 | 222.07 | 200.93 | +4.5% | 215.30 | 6.45 | 01-27 | no | no | Repeat from 11-04 and 11-11. 11-12 close is +2.16 / +0.9% above the 230 pullback level. SMA200 not rising. |
| 5 | TOST | WS | 33.52 | 31.85 | 29.39 | +5.2% | 31.45 | 1.43 | 02-11 | no | no | Was excluded on 11-11 at +8.4% vs the 11-10 close; the 11-12 close brings it back inside. SMA200 not rising. |
| 6 | GME | WS | 25.62 | 24.12 | 22.80 | +6.2% | 23.95 | 0.946 | 12-08 | no | no | Clean WS. Stage 2 stack does not hold. |
| 7 | MDT | WS | 100.99 | 93.53 | 88.25 | +8.0% | 97.07 | 2.56 | 11-24 | no | no | Just inside the ~8% line (scan stretch was +9.8% on the unfinished bar). Earnings in 11 days. SMA200 not rising. |

### Provisional

No qualifier is provisional. The only TB/both hit is WMG, which fails the completed-bar breakout check (11-12 close 31.67 is below the 11-11 high 31.92) but is already excluded for Altman distress (see below). If a Discord prompt went out for WMG, treat it as an artifact of the unfinished 11-13 bar plus a distressed name.

Excluded, Altman distress and not otherwise stretched past ~8%: IQV (z 1.65, +1.3%), AWK (z 0.85, +7.3%), WTRG (z 0.77, +7.7%), WMG (z 1.06, +7.8%, both, executable, provisional on completed bars; earnings 11-19).
Excluded, stretched (and some also distressed): VIR (+8.5%, just over the line; scan price 9.88 is 18.5% below the 11-12 close 12.12, the largest price-basis gap), GILD (+8.5%), EL, PG, SKY, ZBH, ICE (also z 0.66), ULTA, BJ, RSG, AMPH, MSI, RLI (Altman n/a), SMP (also z 1.54), MCK, CVCO, DXC (also z 0.22), USPH, PTC (Altman n/a), MRNA, ALLE, ACN, REGN, TYL, EXPO, HAS, BSY, TRUP (+24.2%).

## DHR vs the 230 pullback level

11-12 close 232.16, which is 2.16 points / 0.9% above 230. Path since the 11-03 entry close 230.11: 11-04 234.93, 11-05 226.34 (broke 230), 11-06 230.25, 11-09 235.12, 11-10 236.11, 11-11 235.31, 11-12 232.16. Still a WS qualifier, now at +4.5% vs SMA50 (was +6.8% on the 11-10 close).

## APPF and DHR since 11-11

APPF, a clean WS qualifier on 11-11, did not trigger today. 11-11 close 224.85, 11-12 close 222.80 (-0.9%). Stretch vs SMA50 is still +5.0%, inside the filter.

DHR stayed on the list. 11-11 close 235.31, 11-12 close 232.16 (-1.3%), still above 230.

## 11-04 pick follow-up (entry = 11-03 close, marked to the 11-12 close, excess vs SPY)

SPY 754.35 to 757.12, +0.37%.

| tk | arm (11-04) | entry | 11-12 | return | excess vs SPY |
|---|---|---|---|---|---|
| OKTA | WS | 189.68 | 182.54 | -3.76% | -4.13% |
| PTEN | WS | 11.75 | 10.67 | -9.19% | -9.56% |
| DHR | WS | 230.11 | 232.16 | +0.89% | +0.52% |
| RAL | TB | 71.31 | 70.57 | -1.04% | -1.40% |

DHR is still the only 11-04 qualifier ahead of SPY over this window, but the lead has shrunk from +3.19% on 11-10 to +0.52%. PTEN remains the laggard. Mean excess of the four: -3.64%.

## Scans not started by scan desk since 11-11

- 11-12 weekly job `5fe760b001` / scan_id `48976fb75b05`: 40 signals, started 14:39 CST, finished 16:12 CST, `data_quality=ok`, 1502 Schwab primary, `bars_stale=3`. Timing lines up with the scheduler (`run_scheduler_forever.ps1` started 14:41 CST that afternoon). Not written up as a scan-quality page.
- 11-13 morning daily default scan, scan_id `ab028b44676d`: `strategy_ids_requested=[]`, 1 signal (CPF), finished 08:46 CST, `data_quality=ok`, 1501 Schwab / 1 fallback, `bars_stale=3`, regime_v2 73.18. Not present in `scan_results`. This is the scheduler's morning daily default, not the weekly dual-strategy run. Its job_id was not retained after today's weekly job overwrote `last_scan` (it is now in `prev_scan`).

## Related Pages

- [[scan-quality-2026-11-11]]
- [[scan-quality-2026-11-04]]
- [[scan-quality-2026-11-02]]
- [[bt-2026-10-22-trend-breakout-vs-weekly-swing]]
- [[bt-2026-10-27-both-lookahead-free]]
- [[signal-ranking]]

---

*Last compiled: 2026-11-13*
