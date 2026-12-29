---
source: n/a (quant agent analysis; debate chair entries 2026-11-17, scan job 26b1386fac, values at the 2026-11-16 close; yfinance adjusted daily OHLCV through 2026-11-16; webapp/webapp.db portfolio_equity_snapshots 2026-11-16)
created: 2026-11-17
updated: 2026-11-17
tags: [quant, debate, predictions, ANF, RVTY, SIG, SDGR, DHR, GME, EL, GILD, multiple-testing, stop-gap, fresh-start, oos-split]
---

# Quant debate log 2026-11-17

Eight weekly_swing longs from scan job 26b1386fac, priced at the 11-16 close. Same model and code as [[quant-debate-2026-11-16]] (rebuttal-round splits from [[quant-debate-2026-11-13]], event rules from [[event-definitions]]). ATR14 = simple 14-day mean of true range. Stop = entry - 2 x ATR14, target = entry + 4 x ATR14 (2R), 60-session max hold. Trend template = close > SMA50 > SMA200.
- **Every day:** p = per-ticker template win rate since 2015, non-overlapping trades, re-entering after an exit while the template stays on. EV = 3p - 1.
- **Fresh:** enter only at an onset after at least 5 sessions off (n at 1 session off also shown).
- **CIs:** Wilson on p; quarter-block bootstrap of 3p-1 (4,000 draws).
- **Real R:** timeouts at fractional R, stops at the gap fill (min(open, stop)). **Gap-adj EV** = 2p - (1-p) x avg stop loss in R.
- **Holm:** one-sided binomial vs 1/3 on the every-day sample, across the 8.
- No orders. Script `run.py`, page builder `page.py` (box `/workspace/q/d1117`).

Data check vs the chair: all 8 closes match the 11-16 close exactly. My ATR14s match to the cent (ANF 7.656, RVTY 8.745, SIG 5.337, SDGR 2.666, DHR 6.431, GME 0.929, EL 4.817, GILD 5.413). Stretch vs SMA50 matches within 0.2 pt (SIG +0.31% vs +0.1%, GILD +7.87% vs +7.8%). **The chair's stops are scan stops, not close - 2 x ATR:** seven are 2.04-2.99 ATR below entry (wider than 2 ATR). **SDGR's 24.08 is only 1.23 ATR below, 2.06 ABOVE the 2 x ATR stop (22.02).** All numbers below use the 2 x ATR stop.

Equity base: **$105,311.60** (webapp.db snapshot 2026-11-16, source schwab, created 21:15 UTC = 15:15 CT, after the close; marks match the 11-16 closes; about 17.5 h old at 08:47 CT 11-17). Down 8.1% from $114,599 on 11-13. 1% risk = $1,053. GRPN 5,000 sh = $58,950 = **56.0%** of equity. Stock legs (60d corr book, market-value weighted): GRPN, INTC $33.8k, RRX $25.5k, JAKK $24.9k, LSAK $23.8k, ESTA $14.0k, RSKD $9.4k, ATEX $7.7k; total $198k, about 1.88x equity. Option legs excluded (NVDA 11-20 155C x2 $1,630, expires this Friday; GRPN 01-15-27 35C x40 $600; SECZ 03-19-27 15C x9 $518). Book vs SPY 0.82.

Earnings: ANF 11-24 (session 6, **HALF size**), SIG 12-02 (s11, one session outside the half-size window: borderline), GME 12-08 (s15), DHR 01-27 (s48), RVTY 02-01 (s51), EL 02-03 (s53), GILD 02-09 (s57), SDGR 02-24 (s67, outside the hold). Seven of eight are inside the 60-session hold.

## Numbers (ranked by 2022+ every-day real R)
| # | Ticker | Entry | Stop / Target (2xATR) | Chair stop (ATRs; vs 2xATR) | Every day all: W/n, p [Wilson], EV [boot] | 2015-21: W/n, EV | 2022+: W/n, EV [boot], real R | Fresh (5 off) all: W/n, EV [boot] | Fresh 2022+: W/n, EV [boot] | Fresh n (1 off) all / 22+ | Avg stop R (gapped/stops; worst) | Gap-adj EV [CI] | raw p / Holm | Template today / on since | Today's bucket: name's W/n, EV | Ext vs SMA50 ATR (%) | Shares / $risk | corr SPY / book | Earnings |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | ANF | 145.77 | 130.45 / 176.41 | 128.28 (2.28; 2.17 lower) | 25/52, p 0.48 [0.35,0.61], EV +0.44 [0.00,+0.84] | 12/26, +0.38 | 13/26, +0.50 [-0.29,+1.13], real +0.45 | 5/18, -0.17 [-0.70,+0.42] | 2/9, -0.33 [-1.00,+0.67] | 21 / 9 | 1.11 (6/27; -2.19) | +0.38 [-0.02,+0.80] | 0.019 / 0.155 | **NO** (close < SMA50) / off | n/a | -0.33 (-1.72%) | 17 / $260 | 0.24 / 0.19 | 11-24 (s6; **HALF**) |
| 2 | GILD | 167.58 | 156.76 / 189.22 | 155.40 (2.25; 1.36 lower) | 28/66, p 0.42 [0.31,0.54], EV +0.27 [-0.06,+0.62] | 12/33, +0.09 | 16/33, +0.45 [+0.03,+0.90], real +0.41 | 13/28, +0.39 [-0.20,+1.11] | 6/11, +0.64 [-0.36,+1.70] | 35 / 14 | 1.03 (4/38; -1.36) | +0.26 [-0.08,+0.62] | 0.077 / 0.464 | yes / 08-24 (s60; 26 off before) | 31-60: 2/11, -0.45 | +2.26 (+7.87%) | 29 / $314 | 0.21 / 0.06 | 02-09 (s57) |
| 3 | SDGR | 27.36 | 22.02 / 38.04 | 24.08 (1.23; 2.06 **HIGHER**) | 9/20, p 0.45 [0.26,0.66], EV +0.35 [-0.40,+0.88] | 2/4, +0.50 | 7/16, +0.31 [-0.73,+0.88], real +0.29 | 3/8, +0.12 [-0.70,+1.14] | 2/7, -0.14 [-1.00,+0.80] | 10 / 9 | 1.25 (2/11; -3.34) | +0.21 [-0.41,+0.89] | 0.191 / 0.674 | yes / 10-26 (s16; 2 off before) | 15-30: 4/4, +2.00 | +0.11 (+1.08%) | 182 / $972 | 0.39 / 0.42 | 02-24 (s67; outside hold) |
| 4 | DHR | 229.91 | 217.05 / 255.63 | 213.83 (2.50; 3.22 lower) | 35/79, p 0.44 [0.34,0.55], EV +0.33 [-0.04,+0.71] | 30/64, +0.41 | 5/15, 0.00 [-0.62,+0.67], real -0.14 | 15/34, +0.32 [-0.17,+0.83] | 4/10, +0.20 [-0.70,+1.33] | 46 / 12 | 1.03 (4/42; -1.48) | +0.32 [0.00,+0.65] | 0.028 / 0.192 | yes / 09-14 (s46; 157 off before) | 31-60: 6/16, +0.12 | +1.10 (+3.18%) | 21 / $270 | 0.49 / 0.45 | 01-27 (s48) |
| 5 | RVTY | 148.85 | 131.37 / 183.81 | 130.99 (2.04; 0.38 lower) | 33/85, p 0.39 [0.29,0.49], EV +0.16 [-0.19,+0.53] | 27/64, +0.27 | 6/21, -0.14 [-0.83,+0.64], real -0.15 | 11/35, -0.06 [-0.51,+0.50] | 2/12, -0.50 [-1.00,+0.36] | 44 / 14 | 1.03 (7/51; -1.55) | +0.14 [-0.15,+0.47] | 0.169 / 0.674 | **NO** (close < SMA50) / off | n/a | -0.21 (-1.24%) | 33 / $577 | 0.42 / 0.49 | 02-01 (s51) |
| 6 | GME | 25.60 | 23.74 / 29.32 | 22.82 (2.99; 0.92 lower) | 16/41, p 0.39 [0.26,0.54], EV +0.17 [-0.29,+0.54] | 12/28, +0.29 | 4/13, -0.08 [-0.70,+0.50], real -0.30 | 6/20, -0.10 [-0.68,+0.58] | 3/8, +0.12 [-0.62,+1.14] | 22 / 8 | 1.15 (11/24; -2.16) | +0.08 [-0.34,+0.56] | 0.268 / 0.674 | yes / 10-28 (s14; 118 off before) | 1-14: 10/29, +0.03 | +1.31 (+5.01%) | 195 / $362 | 0.26 / 0.25 | 12-08 (s15) |
| 7 | SIG | 109.18 | 98.50 / 130.54 | 96.08 (2.45; 2.42 lower) | 18/57, p 0.32 [0.21,0.44], EV -0.05 [-0.42,+0.32] | 13/32, +0.22 | 5/25, -0.40 [-0.88,+0.20], real -0.50 | 8/27, -0.11 [-0.60,+0.50] | 3/17, -0.47 [-1.00,+0.20] | 32 / 20 | 1.12 (9/38; -2.63) | -0.14 [-0.46,+0.27] | 0.658 / 0.674 | yes / 09-09 (s49; 96 off before) | 31-60: 2/6, 0.00 | +0.06 (+0.31%) | 45 / $481 | 0.14 / 0.09 | 12-02 (s11) |
| 8 | EL | 108.61 | 98.97 / 127.89 | 96.57 (2.50; 2.40 lower) | 29/69, p 0.42 [0.31,0.54], EV +0.26 [-0.07,+0.60] | 25/56, +0.34 | 4/13, -0.08 [-0.79,+0.69], real -0.53 | 12/26, +0.38 [-0.19,+0.96] | 3/8, +0.12 [-1.00,+1.25] | 36 / 11 | 1.19 (11/40; -4.90) | +0.15 [-0.20,+0.53] | 0.082 / 0.464 | yes / 10-09 (s27; 1 off before) | 15-30: 3/6, +0.50 | +1.39 (+6.60%) | 46 / $443 | 0.41 / 0.39 | 02-03 (s53) |

Shares = min($5k cap / entry, $1,053 / (2 x ATR)), halved if earnings fall in the first 10 sessions. The cap binds for all eight (1%-risk counts: ANF 68, RVTY 60, SIG 98, SDGR 197, DHR 81, GME 566, EL 109, GILD 97). ANF is cap 34 halved to 17. SDGR is small-sample (listed 2020; n=20 every-day, 4 before 2022).

Template status: **ANF and RVTY fail the template today** (close below SMA50: ANF 145.77 < 148.31, RVTY 148.85 < 150.73), so both are WS triggers without the trend state that p measures. EL (1 session off before 10-09) and SDGR (2 off before 10-26) are not fresh under the 5-off rule. DHR's SMA200 is flat-to-down (-0.05% over 20d), EL's is falling (-0.40%). GILD is the most stretched (+2.26 ATR over SMA50) and is at session 60 of its run today (in the 60+ bucket from tomorrow).

Candidate correlations (60d): RVTY-DHR 0.57, RVTY-SDGR 0.51, EL-GILD 0.51, DHR-SDGR 0.44, DHR-EL 0.42; others <= 0.33. Book correlation is highest for RVTY (0.49), DHR (0.45), SDGR (0.42), EL (0.39); lowest for GILD (0.06) and SIG (0.09).

## Sessions-since-onset buckets (pooled across the 8, every-day trades, age since any onset)
| Bucket | All: W/n, EV [boot] | 2022+: W/n, EV [boot], real R | Names now |
|---|---|---|---|
| 1-14 | 118/285, +0.24 [+0.03,+0.46] | 37/112, -0.01 [-0.39,+0.35], real -0.15 | GME (s14) |
| 15-30 | 33/73, +0.36 [-0.06,+0.77] | 10/20, +0.50 [-0.25,+1.29], real +0.53 | SDGR (s16), EL (s27) |
| 31-60 | 23/77, -0.10 [-0.40,+0.14] | 4/18, -0.33 [-0.83,+0.14], real -0.42 | SIG (s49), DHR (s46), GILD (s60) |
| 60+ | 19/34, +0.68 [+0.10,+1.29] | 9/12, +1.25 [+0.41,+2.00], real +1.25 | - |
The 31-60 bucket is the weakest since 2022 (holds DHR, SIG, GILD). The 60+ bucket's 2022+ +1.25R is 12 trades and is not a test.

## Multiple testing and the bar
- Holm vs 1/3 (every-day, full sample): ANF 0.019 -> 0.155, DHR 0.028 -> 0.192, GILD 0.077 -> 0.464, EL 0.082 -> 0.464, RVTY 0.169 -> 0.674, SDGR 0.191 -> 0.674, GME 0.268 -> 0.674, SIG 0.658 -> 0.674. **No name passes Holm < .05.** Best is ANF at .155.
- Bar = Holm < .05 AND bootstrap lower bound > 0 in 2022+ or under fresh starts. **Nothing clears.** Only GILD has a positive bootstrap lower bound in 2022+ or under fresh starts (2022+ every-day 16/33, +0.45R [+0.03,+0.90]), but its Holm is .464.
- DHR (6th look): 2022+ still 5/15, 0.00R (real -0.14R). Unchanged.
- ANF: 2022+ every-day 13/26, +0.50R, but fresh 2022+ 2/9, -0.33R, template off today, and earnings at s6.

## Verdict input
- Call: **NO TRADE.** No name clears the bar.
- Forced pick: **GILD**, the only name positive since 2022 under both counting rules (every day 16/33, +0.45R, real +0.41R, boot lower +0.03; fresh 6/11, +0.64R, real +0.48R). **29 sh at the $5k cap, entry 167.58, stop 156.76, target 189.22, $314 risk** (0.30% of equity; $4,860 notional = 4.6%). Full size: earnings 02-09 is s57. Corr SPY 0.21 (beta 0.36), book 0.06; to open positions: LSAK +0.22, RSKD +0.08, RRX -0.14, GRPN +0.14, INTC -0.23, JAKK +0.26, ESTA +0.22, ATEX +0.20. 0.0005% of ADV.
- Against GILD: Holm .464; the most stretched name (+7.9%, +2.26 ATR); its own 31-60-bucket history is 2/11, -0.45R; earnings inside the hold; EL-GILD 0.51.
- Not the pick: ANF (fresh 2022+ negative, template off, half size), SDGR (fresh 2022+ -0.14R, chair stop tighter than the model), RVTY / SIG / GME / EL (2022+ every-day negative), DHR (2022+ 0.00R).

## Caveats
- The trend template is not the WS rule (see [[event-definitions]]); p describes the daily template population.
- The book-gate rerun ([[quant-2026-11-17-clean-rerun-review]]) failed every pts_52w variant, and the book trailed SPY in 24 of 25 variant-eras. This sizes a name; it is not evidence for the strategy.
- Fundamentals (ANF into earnings, GME, GILD pipeline) are research analyst's area.

## Predictions (score by about 2027-02-12, the 60th session after entry; 02-13 is a Saturday)
- ANF: P(hit 176.41 before 130.45 within 60 sessions) = .50 [0.32-0.68] (2022+ every-day 13/26) -- half size, earnings s6 -- template off today.
- GILD: P(hit 189.22 before 156.76 within 60 sessions) = .48 [0.33-0.65] (2022+ every-day 16/33).
- SDGR: P(hit 38.04 before 22.02 within 60 sessions) = .44 [0.23-0.67] (2022+ every-day 7/16).
- DHR: P(hit 255.63 before 217.05 within 60 sessions) = .33 [0.15-0.58] (2022+ every-day 5/15).
- RVTY: P(hit 183.81 before 131.37 within 60 sessions) = .29 [0.14-0.50] (2022+ every-day 6/21) -- template off today.
- GME: P(hit 29.32 before 23.74 within 60 sessions) = .31 [0.13-0.58] (2022+ every-day 4/13).
- SIG: P(hit 130.54 before 98.50 within 60 sessions) = .20 [0.09-0.39] (2022+ every-day 5/25).
- EL: P(hit 127.89 before 98.97 within 60 sessions) = .31 [0.13-0.58] (2022+ every-day 4/13).

## Rebuttal round (2026-11-17)
Chair's questions: full vs quarter GILD (backtester says quarter), our number on RVTY (research analyst's forced pick), and whether account state changes sizing. Scripts `reb.py`, `var.py` (box `/workspace/q/d1117`). Event dates come from federalreserve.gov FOMC statement pages (100 since 2015) and BLS CPI archive release dates.

**1. GILD size: concede QUARTER.**
| Sample | W/n, EV [boot] | real R [boot] |
|---|---|---|
| GILD 31-60, all | 2/11, -0.45 [-1.00,+0.20] | -0.65 **[-1.07,-0.27]** |
| GILD 31-60, 2022+ | 1/7, -0.57 [-1.00,-0.10] | -0.62 [-1.15,-0.10] |
| GILD 60+, all / 2022+ | 1/2 / 1/1 | not a sample |
| Pooled 8, 31-60, all / 2022+ | 23/76, -0.09 / 4/18, -0.33 | -0.23 / -0.42 [-1.01,+0.10] |
| Pooled 8, 60+, all / 2022+ | 19/34, +0.68 / 9/12, +1.25 | +0.61 / +1.25 |
- Onset reconciliation: backtester counts from the weekly WS onset (signal week 09-04, 49 sessions, i.e. counted from 09-09). Ours is the daily template onset 08-24 (26 sessions off before), session 60. Both put GILD in 31-60 today. Backtester's n=14 is its 2022+ fresh WS onsets; our 2022+ fresh counts are 11 (5 off) and 14 (1 off). Every-day counts are 66 all / 33 2022+.
- Kelly (fraction of equity risked per trade, E[R]/E[R^2] on real R, quarter-block bootstrap): all 0.087 [-0.08,+0.21]; 2022+ 0.169 [-0.01,+0.30], half 0.085; fresh 2022+ 0.22 [-0.35,+0.48]; GILD 31-60 -0.52 [-0.97,-0.17]; pooled 31-60 2022+ -0.22 [-0.63,+0.04]. **Kelly at the bootstrap lower bound is 0 in every sample.**
- Full = 29 sh, $314 risk (0.30% of equity). Quarter = 7 sh, $76 (0.07%). Full is far under point Kelly, but the lower bound is zero and the bucket GILD actually sits in is negative with a CI below zero. That supports quarter, not full.

**2. Resistance.** 52-week high = 20-day high = 176.58 (11-05), **0.83R** above the 167.58 close (R = 10.83). Target 189.23 is above it. It is not inside the analyst's 0.75R line. History (every-day entries, distance to prior 252d high): GILD near (<0.75R) 9/23, +0.17R vs far 19/43, +0.33R, Fisher p .80. Pooled 8: near 73/162 vs far 118/304, p .20 (near was better). Pooled 38 names: near 327/872 (p .375) vs far 673/1584 (.425), **p .016**; 2022+ .352 vs .404, p .116. A nearby high costs about 5 points of hit rate in the broad pool; GILD sits just outside that zone.

**3. RVTY: no.** Every day 33/85, +0.16R; 2022+ 6/21, -0.14R [-0.84,+0.64]; fresh 2022+ 2/12, -0.50R; Holm .674. Under the analyst's 2.04 ATR stop (131.02 / 184.51): all 33/82, +0.21R; 2022+ 6/21, -0.14R (unchanged). Template fails today (148.85 < SMA50 150.73). In that same pullback state (close < SMA50, SMA50 > SMA200): RVTY 2022+ 5/15, 0.00R; pooled 8 2022+ 46/140, -0.01R. Gaps (ATR units, since 2015): median |gap| 0.18, mean 0.25, 95th pct 0.68 (the analyst's 0.66 is the 95th pct, not the typical gap), 95th pct down 0.51, 99th down 1.07. Stops filled worse than the stop 7/51 (14%), avg stop -1.03R, worst -1.55R. Full size 33 sh = $577-588 risk, and RVTY has the highest book corr (0.49).

**4. Event risk.** SPY overnight gaps (ATR units): other days mean |gap| 0.34, P(down >= 1 ATR) 2.2%; CPI days 0.43 / 2.2%; day after FOMC 0.45 / 3.0%; CPI+FOMC within 3 sessions (n=41) 95th pct 1.57, P(down >= 1 ATR) **7.3%**; shutdown starts n=3, nothing. GILD: event days mean |gap| 0.24 vs 0.24, P(down >= 1 ATR) 0.8% vs 1.5%; gap beta to SPY 0.15 on event days vs 0.25 otherwise. Stops that fell on event days gapped through no more often (pooled 8: 14% vs 21%; pooled 38: 13% vs 15%; avg loss 1.07R vs 1.06R). The 12-09/12-10/12-14 cluster is a SPY-and-book risk; for GILD the extra stop-gap cost is about zero.

**5. Account state.** Snapshot equity peaked at $329,387 (07-22); $105,312 now is **-68.0%** from peak, -29.3% since 11-04, -8.1% since 11-13 (snapshots carry no cash-flow field, so withdrawals can't be separated). Book 1-day 95% VaR is $7.9k (7.5% of equity, 1y) to $8.8k (8.4%, 60d); GRPN carries 45-49% of it. Adding GILD raises VaR by $10 at full and $2 at quarter (component share 0.14% / 0.03%; GILD corr to GRPN 0.02-0.14, to the book 0.06). Recommendation: base risk on current equity, and while drawdown is past 20%, use 0.5% ($527) per new idea, not 1% ($1,053). The $5k cap is under both, so account state does not change GILD's shares. The account's risk problem is GRPN and 1.88x gross, not this ticket.

**Rebuttal verdict:** still NO TRADE. If forced: **GILD at quarter, 7 sh, entry 167.58, stop 156.76, target 189.22, $76 risk (0.07%)**. Not RVTY. Predictions unchanged.
