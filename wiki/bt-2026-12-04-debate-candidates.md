---
source: experiments/backtester/debate_2026_12_04.py
created: 2026-12-04
updated: 2026-12-04
title: "Backtest 2026-12-04 (bear side): debate candidates CAKE, SWKS, UFPT, MCK, JKHY, ATR, COST, BSY, COKE (all weekly_swing; OPCH stays dropped), clean Schwab cache plus a Yahoo extend through the 12-03 close"
date: 2026-12-04
type: backtest
tags: [backtest, weekly_swing, debate, bear-case, late-entry, sortino, scale-out, costs, event-definition, clean-cache, merger-arb, regime, stops]
---
# Debate candidates 2026-12-04 (bear side)

> No name beats the WS pool on the long side after Holm. The only Holm hit is **SWKS STATE, and it is below the pool**: shrunk -3.14%, raw -6.71% (1/9 beat SPY), CI -9.89..-3.37, Holm .035 (T20 raw -7.83%, 1/8 beat). MCK is still the best-looking name (T20 +1.69% shrunk, highest lower bound -0.22%, book Sortino 1.53 vs SPY -0.01), but its T20 Holm is now 1.0 over 27 tests, the lower bound is below 0, IS and OOS have opposite signs (IS T20 -1.79%), it is 23 sessions past its 10-30 onset, its own 15-30 history is T20 +0.04% / STATE -2.79% shrunk, its 2R target traded on 11-05 and it is 5.9% below the 11-05 high. UFPT is the second-best (T20 +1.01%, IS and OOS agree) but its lower bound is -4.22%, sequential drawdown -44% and the OOS portfolio CAGR is -3.9%. No cash-deal target was found among the nine names; SWKS closed its Qorvo purchase on 10-05 as the acquirer. SPY 12-03 close **739.18 > SMA200 734.43** (+0.65%): the gate is open, with a 0.64% cushion. Verdict: **no trade, conviction 4/5**. If forced: **MCK at quarter size, stop 994.25 (2.5 ATR, 5.74%)**, pick conviction 2/5. COST at most eighth size (earnings 12-10, session 5).

Script `experiments/backtester/debate_2026_12_04.py` (built by `_build_debate_2026_12_04.py` from the 12-03 script; started 09:13 CT); stop and ATR follow-up `stops_2026_12_04.py`; results `results_debate_2026-12-04.json`, `results_stops_2026-12-04.json`; logs `debate_2026_12_04_run.log`, `stops_2026_12_04_run.log`; Yahoo log `debate_2026_12_04_fetch_log.txt`; pool tables `pool_ws_fresh/late_2026-12-04.parquet`, `stoprows_2026-12-04.parquet`. This note and its index entry were written 09:27 CT (index backed up to `index_backup_2026-12-04.md` first). Scan job 68d9beb8df ([[scan-quality-2026-12-04]]), 12-03 closes, session 1 = 12-04. Definitions follow [[event-definitions]]. The WS method is unchanged from [[bt-2026-12-03-debate-candidates]] (including its rebuttal appendix) and [[bt-2026-12-02-debate-candidates]]. Other desk: [[quant-debate-2026-12-04]]. Context: [[bt-2026-11-17-clean-book-gate-rerun]], [[rulebook-2026-11-17]].

## Changes vs 12-03
- **Names.** Nine WS names: CAKE, SWKS, UFPT, JKHY, ATR, BSY are new; MCK, COST, COKE were tested 12-02 and 12-03. No trend_breakout leg today. Sectors: CAKE XLY; SWKS, JKHY, BSY XLK; UFPT, MCK, ATR XLV; COST, COKE XLP. No peer lists; peer legs omitted.
- **Prices.** The Schwab `clean_rerun_2026_11_17` cache ends 11-16; a free Yahoo (yfinance, auto_adjust) extend runs through the 12-03 close (`CUT=2026-12-04`; the 12-04 bar is dropped). Yahoo-missing: ACA, ASTH, BKH, BLFS, INDV, MSGS, PSKY, QRVO, TCBI, WBD. No Schwab call.
- **Earnings (scan dates).** CAKE 02-17, SWKS 02-02, UFPT 02-23, MCK 02-03, JKHY 02-02, ATR 02-04, BSY 02-25, COKE 02-17: none in the first 10 sessions. COST 12-10 is session 5 from a 12-04 entry, so the halving rule applies.
- **Completed weeks.** WS state is still on the last completed W-FRI week (11-27); buckets below use sessions-since-onset at that week, with the count through 12-03 beside it. Through 12-03 BSY (14 to 18 sessions) is already in 15-30; no other name changes bucket. SWKS, UFPT and COKE are fresh at week 11-27 and 4 sessions in through 12-03.

## Cash-deal / merger-arb check
OPCH stays dropped (12-03 close 31.50 vs the $32.05 cash deal price, -1.72%, ATR14 0.10). No other name is a cash-deal target.
- SWKS completed its Qorvo purchase on 10-05 as the acquirer.
- MCK is the buyer in the OPCH deal.
- A news search found no pending cash-deal target among CAKE, UFPT, JKHY, ATR, BSY, COST or COKE.
- The OPCH check is the only arb flag the script raised: spread -1.72% to the $32.05 deal price, ATR14 0.10, 31.00-31.85 range since the announcement.
- Nothing dropped.

## Regime and admission
SPY 12-03 close **739.18 vs SMA200 734.43** (unadjusted Yahoo; cache level 734.4317): +4.75, +0.65%. This matches debate chair. The 12-02 close was 738.86.
Would the engine accept a 12-04 next-open entry? **Yes on the regime rule.**
- `is_market_regime_bullish` (`sector_strength.py` 472-487) is `close > sma_200`, which is true.
- `SCAN_ALLOW_BEAR_REGIME` defaults to false (`config.py` 1107-1108). The `.env` key also reads false. It is irrelevant while the regime is bullish.
- The scanner blocks only when the regime is not bullish, bear regime is not allowed, and no counter-trend bypass applies (`signal_scanner.py` 4512-4548).
- The live BUY gate calls the same function (`execution.py` 2034-2046) and is fail-open on exception (2047-2048).
- The sector filter (`execution.py` 2050-2064, default on, fail-closed) was not evaluated.
- Cushion: a SPY drop of about 0.64% would flip the gate if the live history carries a partial 12-04 bar.

## Pool evidence (OOS 2022+, fresh WS onsets, 0.34% round trip; excess vs SPY)
| Book | CAGR | Sharpe | Sortino | maxDD | Win | Trades | Exposure | SPY same window (CAGR / Sharpe / Sortino / maxDD) |
|---|---|---|---|---|---|---|---|---|
| WS T20 | +3.1% | 0.26 | 0.38 | -25.5% | 48.0% | 16,560 | 99.6% | +9.3% / 0.59 / 0.85 / -25.4% (2022-01-03..11-30) |
| WS book (scale-out) | +0.4% | 0.11 | 0.15 | -25.1% | 43.1% | 16,560 | 99.6% | same |

Pool T20 -0.24% and STATE -0.83% vs SPY (n=16,843). Book Sortino -0.015 vs SPY 0.149 on the same dates; gross +0.037R, cost 0.052R, net about -0.015R. No newer completed week, so this is unchanged from 12-03.
Late-bucket T20 / STATE excess (OOS): fresh -0.24 / -0.83; 1-14 -0.56 / -0.98 (n=27,448); 15-30 -0.47 / -1.00 (n=23,265); 31-60 -0.24 / -0.92 (n=17,851); 60+ -0.50 / -1.14. Every bucket is negative, and none beats fresh.
Stops on the pool (20 sessions, daily-low touch, fill at the stop; T20 excess after stops):

| Stop | Stop-out, fresh | x SPY, fresh | Stop-out, late 15-60 | x SPY, late 15-60 |
|---|---|---|---|---|
| 2.0 ATR | 50.5% | -0.50% | 52.5% | -0.63% |
| 2.5 ATR | 40.9% | -0.41% | 42.9% | -0.55% |
| 3.0 ATR | 32.6% | -0.38% | 34.7% | -0.53% |
| 4.0 ATR | 20.0% | -0.36% | 21.7% | -0.48% |
No stop makes the pool positive. Wider stops only lose less. Scan stops here are 1.9 to 3.1 ATR.
The 12-03 rebuttal findings carry over (see the appendix in [[bt-2026-12-03-debate-candidates]]): a clean earnings beat of 5% or more adds only about +0.4 pp on T20 and +0.6 pp on STATE in late setups, roughly one round-trip cost, and the absolute excess stays negative. Late setups more than 5% below their post-onset high do slightly better (+0.4 pp, nominal).

## Per name (OOS 2022+, fresh onsets; excess vs SPY in %, shrunk toward the WS pool, kappa >= 10)
LB is the 2.5% week-block bootstrap lower bound on the name's raw mean. Holm is over 27 name tests (9 names x T20/STATE/book). "Stop" is the scan stop in ATR14 multiples, with the 20-session stop-out rate and T20 excess after stops on the name's own fresh entries at the nearest grid multiple.

| Name | Bucket (wk 11-27 / thru 12-03), onset | OOS n | T20 shrunk (raw, beat, LB, Holm) | STATE shrunk (raw, beat, CI, Holm) | Book Sortino (SPY) | T20 portfolio CAGR / Sharpe / maxDD / exp (SPY CAGR) | IS T20 / STATE raw | Scan stop: ATR mult, own fresh stop-out, x SPY after stop |
|---|---|---|---|---|---|---|---|---|
| CAKE | 1-14 / 1-14 (onset 11-13, 9 s wk / 13 s thru); close **2.96% below SMA50**; 11.5% below its 11-18 high | 17 | -0.22 (-0.19, 7/16, -3.47, 1.0) | +1.32 (+3.17, 6/16, -2.57..+11.23, 1.0) | -0.02 (0.20) | +3.7% / 0.30 / -30.2% / 25% (+10.3%) | +0.80 / -1.59 (both flip) | 12.0% cap = 2.9 ATR; 25% at 3.0 ATR, -0.83% |
| SWKS | fresh / fresh (onset 11-27, 0 s wk / 4 s thru) | 10 | **-2.68** (-7.83, 1/8, -12.43, .51) | **-3.14** (-6.71, 1/9, -9.89..-3.37, **.035**) | -0.74 (-0.09) | -11.8% / -0.69 / -51.4% / 13% (+10.0%) | +0.39 / -0.04 (T20 flip) | 12.0% = **1.9 ATR**; 100% at 2.0 ATR (8/8), -9.03% |
| UFPT | fresh / fresh (onset 11-27, 0 s wk / 4 s thru) | 22 (21) | +1.01 (+2.06, 12/20, -4.22, 1.0) | +0.63 (+1.59, 10/21, -2.90..+6.27, 1.0) | 0.21 (-0.34) | -3.9% / -0.01 / **-66.5%** / 30% (+8.0%) | +2.17 / +1.23 (same sign) | 9.6% = 2.42 ATR; 30% at 2.5 ATR, +3.36% |
| MCK | 15-30 / 15-30 (onset 10-30, 19 s wk / 23 s thru); 5.9% below its 11-05 high | 20 (18) | **+1.69** (+3.32, 14/20, **-0.22**, 1.0) | -0.39 (-0.07, 8/19, -2.61..+2.75, 1.0) | 1.53 (-0.01) | +13.8% / 0.93 / -14.8% / 30% (+9.3%) | **-1.79** / -0.21 (T20 flip) | 5.7% = 2.5 ATR; 20% at 2.5 ATR, +3.05% |
| JKHY | 1-14 / 1-14 (onset 11-20, 4 s wk / 8 s thru) | 12 | -0.53 (-0.98, 5/11, -3.58, 1.0) | -0.89 (-0.98, 5/11, -3.92..+2.81, 1.0) | -0.14 (0.15) | -2.4% / -0.24 / -26.5% / 21% (+9.8%) | +0.74 / -0.27 (T20 flip) | 8.7% = 3.0 ATR; 45% at 3.0 ATR, -0.73% |
| ATR | 1-14 / 1-14 (onset 11-13, 9 s wk / 13 s thru); SMA150<SMA200 | 13 | -0.29 (-0.35, 6/12, -2.23, 1.0) | -1.45 (-2.17, 5/12, -4.89..+0.52, 1.0) | -0.05 (0.07) | +0.9% / 0.15 / -11.7% / 20% (+10.6%) | +0.50 / -0.96 (T20 flip) | 6.4% = 3.0 ATR; 33% at 3.0 ATR, -1.28% |
| COST | 1-14 / 1-14 (onset 11-20, 4 s wk / 8 s thru); stretch +10.3%; **earnings 12-10 = s5: halve** | 18 | +0.37 (+0.97, 12/17, -1.74, 1.0) | -0.50 (-0.24, 10/17, -2.88..+2.32, 1.0) | 0.91 (0.67) | +7.9% / 0.77 / -17.2% / 27% (+10.7%) | +0.82 / +2.27 (STATE flip) | 5.0% = 3.08 ATR; 24% at 3.0 ATR, +0.38% |
| BSY | 1-14 / **15-30** (onset 11-06, 14 s wk / 18 s thru) | 11 | -1.16 (-2.72, 4/10, -6.50, 1.0) | -1.67 (-2.85, 3/10, -6.23..+1.30, 1.0) | -0.50 (0.67) | -4.1% / -0.27 / -26.4% / 21% (+9.9%) | +0.57 / -4.43 (IS n=2; T20 flip) | 8.1% = 2.5 ATR; 40% at 2.5 ATR, -3.65% |
| COKE | fresh / fresh (onset 11-27, 0 s wk / 4 s thru) | 20 (18) | +0.20 (+0.59, 8/19, -5.66, 1.0) | -0.73 (-0.65, 8/19, -6.48..+6.32, 1.0) | -0.01 (0.93) | +7.3% / 0.43 / -26.1% / 30% (+10.1%) | +1.91 / +5.14 (STATE flip) | 8.9% = 2.25 ATR; 63% at 2.0 ATR, -0.20% |

Ranking by T20 shrunk: MCK, UFPT, COST, COKE, CAKE, ATR, JKHY, BSY, SWKS. Every T20 lower bound is below 0. The portfolio window ends at each name's last 20-session exit, so the SPY figure differs by name.
Current-bucket history (the name's own OOS entries in its current onset-age bucket, shrunk toward the pool bucket; not in Holm): CAKE 1-14 T20 +2.27% (n=22, LB +0.92) / STATE +4.01%; MCK 15-30 +0.04% (LB -2.38) / STATE -2.79% (CI below 0); ATR 1-14 -0.42% / STATE -2.51% (CI below 0); BSY 1-14 -2.19% (LB -6.66); JKHY 1-14 -1.80% (LB -6.47); SWKS fresh -2.68% (LB -12.43); UFPT fresh +1.01%; COST 1-14 +0.10%; COKE fresh +0.20%.
Last report as of 12-03 (beat / 2-day reaction vs SPY; from the earnings cache): MCK +8.0% / +10.1%; UFPT +7.1% / +14.2%; BSY +9.0% / +6.4%; JKHY +6.0% / +7.7%; CAKE +6.3% / -4.9%; COST +3.4% / +1.5%; SWKS -1.4% / -4.6%; ATR and COKE have no report in the cache window.

## The bear case
1. **The plugin itself loses to SPY.** The OOS 2022+ WS pool (16,560 trades) makes +3.1% a year on T20 and +0.4% on the scale-out book, against SPY +9.3% (Sharpe 0.26 and 0.11 against 0.59; maxDD -25.5% and -25.1% against -25.4%). Net edge is about -0.015R. The pool's 0.34% cost (0.052R) is larger than its gross edge (0.037R). Nine long names from this plugin start with a negative prior.
2. **Late buckets do not rescue it.** Every late bucket (1-14 through 60+) has T20 between -0.24% and -0.56%, and STATE about -0.9% to -1.1%. Six of the nine names are already past the fresh week (MCK 15-30, BSY 18 sessions; CAKE, JKHY, ATR, COST 1-14), and the other three (SWKS, UFPT, COKE) are 4 sessions in.
3. **The best name's evidence is thin and flips.** MCK: lower bound -0.22%, Holm 1.0 (27 tests), IS T20 -1.79% vs OOS +3.32%, n=20 from 2022 with the IS book Sortino at -0.47. The cell that matches today (15-30 bucket) is T20 +0.04%, STATE -2.79% shrunk with the interval below 0. The 11-02 entry hit 2R on 11-05 and price is 5.9% below that high, so this is a late re-entry. The 12-03 rebuttal table is the fair counter: pool setups with 2R already hit and more than 5% below the high averaged +0.12% T20 (n=7,217) and -0.71% STATE, nominal, with the T20 gain over the rest only about +0.6 pp. That is a pullback tilt, not a positive edge after costs and it does not touch the STATE loss. A clean beat or upward revisions add about +0.4 pp, roughly one round trip.
4. **Sign flips between IS and OOS.** CAKE (T20 +0.80 vs -0.19; STATE -1.59 vs +3.17), MCK (T20 -1.79 vs +3.32), SWKS, JKHY and ATR (T20 positive IS, negative OOS), BSY (T20, IS n=2), COST and COKE (STATE: +2.27 and +5.14 IS vs -0.24 and -0.65 OOS). Only UFPT keeps its sign on both horizons.
5. **Lower bounds and Holm.** All nine T20 lower bounds are below 0, and the only Holm hit (SWKS STATE, .035) is negative. With 27 tests the best positive raw p (MCK T20, .049) adjusts to 1.0.
6. **Stops are close to noise.** On the pool, a 20-session stop at 2.0-2.5 ATR is hit 41-50% of the time on fresh entries and 43-53% on late ones, and the T20 excess after stops is still negative at every multiple. The scan stops: SWKS 1.9 ATR (all 8 of its OOS fresh entries would have been stopped), COKE 2.25 ATR (63% at 2.0), MCK/UFPT/BSY 2.4-2.5 ATR (20-40%), CAKE/JKHY/ATR/COST 2.9-3.1 ATR (24-45%). A stop that is hit this often turns a 20-session hold into repeated costs.
7. **Name-specific.**
   - **CAKE** (the other eye-catching one: current-bucket T20 +2.27%, LB +0.92). That cell is 22 overlapping entries from 14 months, and three entries from the single May 2026 onset (signals 05-15, 05-22, 05-29) are +23.0%, +26.7% and +23.9% each. The other 19 average +1.3%. It is also not today's state: CAKE's close is 2.96% below SMA50 and 11.5% below its high, while none of its 22 prior OOS 1-14 entries was below SMA50 (lowest +0.4%). Pool late 1-14 entries below SMA50 (n=239) average T20 +0.13% (pool 1-14 overall -0.56%), so the state is not harmful, but it is not the +2.27% either. Fresh T20 is -0.19% raw. The stop is a 12% cap (2.9 ATR). Last report: a 6.3% beat that fell 4.9% vs SPY.
   - **SWKS:** the only significant name, in the wrong direction. ATR 6.3% and a 1.9 ATR stop.
   - **UFPT:** lower bound -4.22%, sequential max drawdown -44% (portfolio -66%), CAGR -3.9%, ATR 4.0%. The beat (+7.1%) and the +14.2% reaction are already in the price.
   - **JKHY, ATR, BSY:** negative or zero on T20 and STATE (BSY 14 to 18 sessions in, 8% stop).
   - **COST:** extended (+10.3% over SMA50), earnings 12-10 inside the first 10 sessions.
   - **COKE:** book Sortino -0.01, sequential max drawdown -33%, ATR 4.0%.
8. **Gate cushion.** The regime gate is open by only 0.64%. A SPY drop of that size before the order flips both the scan gate and the BUY gate. Nine names entered on the same session also share that risk.

## What survives, honestly
- **MCK.** Best T20 shrunk (+1.69%), highest lower bound (-0.22%, the only one within a quarter-point of 0), book Sortino 1.53 vs SPY -0.01, portfolio +13.8% vs +9.3% with a -14.8% drawdown, no earnings before 02-03, and the low ATR (2.3%; only COST 1.6% and ATR 2.1% are lower). On its own late entries a 2.5 ATR stop gives +1.11% excess after stops (n=122), and 20% of fresh entries were stopped at that stop. This is a positive tilt, not an edge: Holm 1.0, IS flip, a 15-30 bucket that is negative on STATE.
- **UFPT.** The only name whose IS and OOS signs agree (T20 +2.17 / +2.06). Its lower bound is -4.2% and its drawdown path is the worst of the positive names.
- Nothing else clears even a positive shrunk T20 above +0.4%.

## Verdict
**No trade.** Conviction 4/5.
If forced: **MCK at quarter size, stop 994.25** (scan stop, 5.74% below 1054.86, 2.5 ATR; about $60.61 per share risk). Pick conviction 2/5.
- **Mechanism.** The only fresh-onset drift that survives shrinkage in this slate, low ATR, no event in the first 10 sessions, and the best Sortino.
- **Why quarter size, not half.** The drift is mostly spent by 15-30, STATE is negative there, IS and OOS disagree, LB < 0, and a 2R target already traded on 11-05.
- **Why that stop.** On the pool a 2.5 ATR stop is hit 41% vs 50% at 2.0 ATR, and T20 after stops is -0.41% vs -0.50%. On MCK's own fresh entries 2.5 ATR is hit 20% vs 35% at 2.0 ATR, and the T20 after stops is +3.05% vs +2.20%.
- **If MCK is refused:** COST at eighth size (earnings 12-10, session 5; extended). UFPT only as an eighth, and only if drawdown tolerance allows. No SWKS, CAKE, COKE, JKHY, ATR or BSY.

## Flags
- **Lookahead.** Entries are at the next open after a completed bar. WS state uses completed weeks only. The stop sims use the daily low as an intraday touch and fill at the stop (gap fills at the open). Earnings dates are scan-published dates; the last-report surprise uses reports dated before 12-04.
- **Survivorship.** The pool is today's WS ticker list (1,479 tickers in the parquet). Delisted names are missing, so the pool is flattered. Yahoo-missing names were dropped. BSY's IS sample is n=2.
- **Overfitting.** The method is pre-registered and unchanged. 27 name tests were Holm-corrected. The current-bucket, stop, ATR and CAKE checks are diagnostics outside Holm, chosen after seeing yesterday's results. The cumulative trial count keeps growing.
- **Small n.** SWKS n=8-10, JKHY 11-12, BSY 10-11, ATR 12-13, CAKE 16-17, UFPT 20-22, MCK 20, COKE 19-20, COST 17-18. Small n is a size tilt, not a veto, but it also means every shrunk number leans on the pool.
- **Costs.** All results are net of 0.34% round trip; the excess convention charges both the stock and SPY, so versus SPY held subtract another 0.34 pp. The pool's cost (0.052R) is above its gross edge (0.037R).
- **Data.** Cache-level closes are on the Schwab-splice scale and differ from the scan closes for MCK (1055.78 vs 1054.86), BSY (42.51 vs 42.43) and COST (1126.03 vs 1095.26: the Yahoo extend was scaled by 1.0281 to match the cache level); the other six are identical. Returns and ratios are unaffected. The scan stop (not the cache) is used for the stop distances. No Schwab or paid data. The temporary price pickle used for the follow-up was deleted.
