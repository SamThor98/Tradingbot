---
source: schwab_skill/webapp/webapp.db (scan_results job 59ca39fb2e / scan_id eb8ac715f5d4, app_state last_scan); yfinance daily bars through 2026-11-10
created: 2026-11-11
updated: 2026-11-11
tags: [scan-quality, ranking, tracking, shadow, trend-breakout, weekly-swing, data-quality]
---

# Scan Quality 2026-11-11

> Scan desk premarket run after Sam asked to start the dashboard and scan. 5 qualifiers after stretch and Altman filters; 3 executable (all TB or both, and all provisional). No announced cash-buyout or merger targets among the qualifiers.

## Today's scan (job 59ca39fb2e, scan_id eb8ac715f5d4)

- Params: `universe_preset=sp1500`, `scan_timeframe=weekly`, `strategy_ids=[trend_breakout, weekly_swing]`. Started 08:25:54 CST, finished 09:08:35 CST (42m 41s). Stage A 1643.9 s, Stage B 317.0 s. 42 signals, 3 `executable=true` (CHEF, SWKS, UFPT), so a Discord Approve/Reject prompt may have gone out for those names. Scan desk did not click or send Approve/Reject.
- Stage 2 ran: `stage2_fail=1179`, `watchlist_size=1502`, Stage A evaluated 1502, shortlisted 54, Stage B 54, final 42. Triggered plugins: weekly_swing 39, trend_breakout 2 (CHEF, SWKS), both 1 (UFPT).
- Data: `data_provider_primary_count=1502` (Schwab), fallback 0, `data_quality=ok`, regime history from schwab. Minor: `df_empty=9`, `bars_stale=5` (up from 4 on 11-04 and 3 on the 11-10 daily scan), `too_few_candles=2`, `unresolved_sector_symbols=1`, `silent_fallback_count=5`, `fallback_inconsistent_count=5`. `ranked_on_fallback_basis=0`. Top-level `business_as_of` is null in diagnostics; row level shows 2026-11-11.
- Mixed price basis / unfinished daily bars: the job started at 08:25:54 CST (before the 08:30 open) and finished at 09:08:35 CST, so TB evaluation could see today's incomplete regular-session bar. Session health at start used the 11-10 SPY close 749.92 (`bar_last_date=2026-11-10`, premarket `quote_last=757.17`). Qualifier scan prices vs the 11-10 close: CHEF 110.00 vs 108.18, SWKS 84.25 vs 82.71, UFPT 320.67 vs 314.04, APPF 222.73 vs 224.76. DHR scan price 234.93 equals the 11-04 close, not the 11-10 close 236.11, so it may be one of the stale-bar names. Ranking, stretch, ATR14, and the TB completed-bar check below use the 11-10 close only.
- Regime: regime_v2 73.18 (high), vs 75.45 on 11-04 and 68.18 on the 11-10 daily scan. SPY 749.92 vs SMA200 730.99.
- Buyout check (web search): no announced cash-buyout or merger of CHEF, APPF, DHR, or UFPT (those firms have been acquirers, not targets). SWKS completed its combination with Qorvo on 10-05; SWKS is the surviving listed ticker, not a takeout target.

## Ranked (exclude >~8% over SMA50 on the 11-10 close, Altman distress <1.81, buyout targets; sort by low stretch)

Stop = scan `stop_pct` applied to scan price. ATR14 is the repo fallback (simple 14-day mean of true range) on completed bars through 11-10. Earnings from yfinance calendar / web (CHEF 02-10 and SWKS 02-02 confirmed).

| # | tk | arm | close 11-10 | sma50 | sma200 | ext50 | stop | ATR14 | earnings | exec | prov | note |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | CHEF | TB | 108.18 | 109.68 | 88.40 | -1.4% | 96.80 | 5.44 | 02-10 | yes | yes | 11-10 close is below SMA50, so Stage 2 does not hold on completed bars (scan used 110.00). Reported 10-28. |
| 2 | SWKS | TB | 82.71 | 82.79 | 68.51 | -0.1% | 75.21 | 4.04 | 02-02 | yes | yes | Almost flat vs SMA50; 11-10 close is below the prior high 84.14, so TB does not hold on completed bars (scan used 84.25). Altman n/a. Reported 11-03. |
| 3 | APPF | WS | 224.76 | 212.29 | 183.82 | +5.9% | 199.93 | 10.88 | 01-28 | no | no | Clean WS; SMA200 not rising on completed bars. |
| 4 | DHR | WS | 236.11 | 221.06 | 200.90 | +6.8% | 218.59 | 6.97 | 01-27 | no | no | Repeat from 11-04. 11-10 close is +6.11 / +2.7% above the 230 pullback level (dipped to 226.34 on 11-05, then recovered). Scan price 234.93 looks stale (11-04 close). |
| 5 | UFPT | both | 314.04 | 291.91 | 250.78 | +7.6% | 282.19 | 17.84 | 02-23 | yes | yes | Plain both hit, no edge claim. Scan stretch was +9.7% (would have failed the 8% filter on the unfinished bar); 11-10 close keeps it just inside. Completed-bar TB does not hold (close below prior high 327.26). Reported 11-03. |

Excluded, Altman distress and not otherwise stretched: RDNT (z 1.56), ECPG (z 0.61).
Excluded, stretched (and some also distressed): TOST (+8.4%, just over the line), GDDY, MDT, WTRG, RSG, AWK, QNST, ICE, GILD, BJ, EL, MSI, ZBH, RLI, JLL, REGN, BILL, AMPH, ULTA, MCK, SMP, EXLS, ALLE, PTC, USPH, CVCO, TYL, EXPO, DXC, ACN, HAS, TRUP, BSY, DFIN, ADT (+35.3%).

## DHR vs the 230 pullback level

11-10 close 236.11, which is 6.11 points / 2.7% above 230. Path since the 11-03 entry close 230.11: 11-04 234.93, 11-05 226.34 (broke 230), 11-06 230.25, 11-09 235.12, 11-10 236.11. Still a WS qualifier at +6.8% vs SMA50.

## 11-04 pick follow-up (entry = 11-03 close, marked to the 11-10 close, excess vs SPY)

SPY 754.35 to 749.92, -0.59%.

| tk | arm (11-04) | entry | 11-10 | return | excess vs SPY |
|---|---|---|---|---|---|
| OKTA | WS | 189.68 | 178.36 | -5.97% | -5.38% |
| PTEN | WS | 11.75 | 10.05 | -14.47% | -13.88% |
| DHR | WS | 230.11 | 236.11 | +2.61% | +3.19% |
| RAL | TB | 71.31 | 69.93 | -1.94% | -1.35% |

DHR is the only 11-04 qualifier ahead of SPY over this window. PTEN is the laggard. Mean excess of the four: -4.35%.

## Nov 9 job 431c5038cb

Not in `scan_results` and not preserved as `last_scan` / `prev_scan`. That on-demand weekly job started around 08:32 CST on 11-09 and was interrupted before results were written. The only 11-09 artifact still in app_state (later moved to `prev_scan`) is a different job, `ace471d0714b`, a daily default scan (empty `strategy_ids`), 2 TB names (EQH, FIVE), finished 08:48 CST, `data_quality=ok`. That is not the weekly dual-strategy rerun. A later 11-10 daily scan (`5c1440b11f9f`, 0 signals) also was not started by scan desk.

## Related Pages

- [[scan-quality-2026-11-04]]
- [[scan-quality-2026-11-02]]
- [[bt-2026-10-22-trend-breakout-vs-weekly-swing]]
- [[bt-2026-10-27-both-lookahead-free]]
- [[signal-ranking]]

---

*Last compiled: 2026-11-11*
