---
source: schwab_skill/webapp/webapp.db (scan_results job 5cc80a07d4, app_state last_scan); yfinance daily closes through 2026-11-03
created: 2026-11-04
updated: 2026-11-04
tags: [scan-quality, ranking, tracking, shadow, trend-breakout, weekly-swing, data-quality]
---

# Scan Quality 2026-11-04

> Scan desk premarket routine (first premarket run since 10-29; 10-30, 11-02, 11-03 were missed because DESKTOP-B7O4H9H was offline). Thin day: 4 qualifiers, 1 executable, no "both" names.

## Today's scan (job 5cc80a07d4)

- Params: `universe_preset=sp1500`, `scan_timeframe=weekly`, `strategy_ids=[trend_breakout, weekly_swing]`. Ran 08:02-08:41 CST (2369 s). 27 signals, 1 `executable=true` (RAL), so a Discord Approve/Reject prompt may have gone out for RAL.
- Stage 2 ran: `stage2_fail=1188`, `watchlist_size=1503`, Stage 2 pass 301, final 27. Triggered: weekly_swing 28, trend_breakout 4. Final 27: 26 WS only, 1 TB only (RAL), 0 both.
- Data: `data_provider_primary_count=1503` (Schwab), fallback 0, `data_quality=ok`, regime history from schwab. Minor: `df_empty=9`, `bars_stale=4` (up from 1), `too_few_candles=1`, `unresolved_sector_symbols=1`, `silent_fallback_count=4`, `fallback_inconsistent_count=4`. 0 zero scores. Top-level `business_as_of` is null in diagnostics (row level shows 2026-11-04).
- Regime: regime_v2 75.45 (high), up from 66.45 on 11-02.
- Final list is mostly the same stretched WS names as 11-02 (CACI, AGYS, J, TTEK, AJG, GILD, MORN, VLTO, ALLE, ROP, HAS, EXPO, REGN, ACN, DFIN).
- Other scans found in scan_results that scan desk did not start: b11a3245ed at 10:21 CST 11-03 (23 rows, `scan_timeframe=daily`, multi-strategy: trend_breakout, range_expansion, breakout_confirm, gap_and_go; every ticker starts A-C, which looks like a partial or alphabetically cut run) and 1312013f00 at 15:17 CST 11-02 (6 rows).
- Buyout check (web search): no announced deal for RAL or PTEN; OKTA and DHR none known.

## Ranked (exclude >~8% over SMA50, Altman distress <1.81, buyout targets; sort by low stretch)

| # | tk | arm | price | sma50 | sma200 | ext50 | stop | earnings | exec | note |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | OKTA | WS | 189.68 | 194.95 | 125.47 | -2.7% | 166.92 | 12-01 | no | below SMA50; was "both" 10-28 (that cohort -14% vs SPY) |
| 2 | PTEN | WS | 11.75 | 11.88 | 10.61 | -1.1% | 10.34 | reported 10-28 | no | below SMA50; Altman n/a |
| 3 | DHR | WS | 230.11 | 219.33 | 201.02 | +4.9% | 214.30 | 01-27 | no | repeat from 11-02 |
| 4 | RAL | TB | 71.31 | 67.88 | 58.70 | +5.1% | 62.75 | reported 11-04 premarket | yes | Q3 beat + raised guide, ~+5% premarket; a gap that size puts it ~10% over SMA50 at the open, i.e. stretched |

Stop = scan stop_pct applied to scan price. Earnings from yfinance calendar / web.
Excluded, Altman distress: IQV (-1.3%, z 1.66), PRGS (z 0.83), SBH (z 1.74), DXC, GDDY.
Excluded, stretched: CACI (+8.6%, borderline), AJG, AGYS, GILD, J, TTEK, EXLS, MORN, MHK, QTWO, VLTO, ALLE, ROP, HAS, EXPO, REGN, ACN, DFIN (+34.0%).

## "Both" and past-pick tracking (to the 11-03 close, entry = close before scan date, excess vs SPY)

| cohort | SPY | n | <=8% & no distress: mean excess | failed: mean excess | "both" names (excess) |
|---|---|---|---|---|---|
| 10-23 | -1.26% | 45 | +0.25% (20) | +2.40% (25) | LTC +6.96, CENTA +3.99, LQDT +1.44, UTL +0.86, TREX -0.84, SJM -2.80, WLY -4.74, DBX -5.47; mean -0.07 |
| 10-27 | -1.44% | 37 | -0.67% (17) | +1.91% (20) | MTN +4.09, PKG +1.92, FBNC -0.79, CART -2.78, NTNX -9.60; mean -1.43 |
| 10-28 | -1.99% | 32 | +1.38% (13) | +1.03% (19) | MTUS -4.83, OKTA -14.11, NTAP -14.18; mean -11.04 |
| 10-29 | -2.33% | 33 | +4.94% (14) | +2.36% (19) | RVTY +1.21, SWKS +0.23, CRL -3.59; mean -0.72 |
| 11-02 | -0.18% | 40 | -0.43% (12) | +1.11% (28) | FULT +1.67, STBA +1.61, WOR +2.05, TILE +3.25, HQY -0.25; mean +1.67 |

Read:
- The 10-23 "both" cohort slipped back to roughly flat vs SPY (-0.07%, was +1.17% on 11-02). Only 11-02 "both" is ahead, after one day. Four of five "both" cohorts trail SPY. No edge claim.
- Filter-failed names beat filtered names in 3 of 5 cohorts (10-23, 10-27, 11-02). The two cohorts where the filter helped (10-28, 10-29) are the ones with the biggest SPY drawdown. Still short, overlapping windows with SPY falling; keep the stretch rule and recheck at T+10/T+20 (10-23 cohort hits T+10 around 11-06).
- Method note: classification here uses payload `extension_pct_sma50` and Altman <1.81, so counts differ by one name from 11-02 in the 10-27/10-28 rows.

## Related Pages

- [[scan-quality-2026-11-02]]
- [[bt-2026-10-22-trend-breakout-vs-weekly-swing]]
- [[bt-2026-10-27-both-lookahead-free]]
- [[signal-ranking]]

---

*Last compiled: 2026-11-04*