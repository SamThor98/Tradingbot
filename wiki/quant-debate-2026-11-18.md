---
source: n/a (quant agent analysis; debate chair entries 2026-11-18, scan job daefef4143, values at the 2026-11-17 close; yfinance adjusted daily OHLCV through 2026-11-17 and yfinance earnings dates; webapp/webapp.db portfolio_equity_snapshots 2026-11-17)
created: 2026-11-18
updated: 2026-11-18
tags: [quant, debate, predictions, SDGR, SIG, ANF, RVTY, VEEV, APPF, EL, TTEK, multiple-testing, stop-gap, fresh-start, oos-split, below-sma50, earnings-gap]
---

# Quant debate log 2026-11-18 (BEAR side)

> Eight WS longs at the 11-17 close: no name clears Holm < .05 + bootstrap LB > 0 (best VEEV .054), so NO TRADE; forced pick VEEV at half (8 sh, $139 risk); below-SMA50 entries are not worse historically.

Eight weekly_swing longs from scan job daefef4143, priced at the 11-17 close. Quant argues the BEAR side today. Same model and code as [[quant-debate-2026-11-17]] (splits from [[quant-debate-2026-11-13]], event rules from [[event-definitions]]). ATR14 = simple 14-day mean of true range. Stop = entry - 2 x ATR14, target = entry + 4 x ATR14 (2R), 60-session max hold. Trend template = close > SMA50 > SMA200.
- **Every day:** p = per-ticker template win rate since 2015, non-overlapping trades. EV = 3p - 1.
- **Fresh:** enter only at an onset after at least 5 sessions off (n at 1 session off also shown).
- **Pullback state (new today):** the same trade rule entered on days with close <= SMA50 and SMA50 > SMA200 (the state six of today's eight are in).
- **CIs:** Wilson on p; quarter-block bootstrap of 3p-1 (4,000 draws).
- **Real R:** timeouts at fractional R, stops at the gap fill (min(open, stop)). **Gap-adj EV** = 2p - (1-p) x avg stop loss in R.
- **Holm:** one-sided binomial vs 1/3 on the every-day sample, across the 8.
- No orders. Scripts `run.py`, `pull.py`, `extra.py`, `var.py`, page builder `page.py` (box `/workspace/q/d1118`).

Data check vs the chair: all 8 closes match the 11-17 close. My ATR14s match to the cent (SDGR 2.545, SIG 5.466, ANF 7.731, RVTY 8.559, VEEV 8.711, APPF 9.052, EL 4.926, TTEK 1.629). Stretch vs SMA50 matches within 0.15 pt. The chair's stops are scan stops: seven are 2.07-3.00 ATR below entry (VEEV's 262.27 is 3.00 ATR, 8.72 below the model stop). **SDGR's 22.58 is 1.21 ATR below, 2.00 ABOVE the 2 x ATR stop (20.58).** All numbers below use the 2 x ATR stop.

Equity base: **$103,408.87** (webapp.db snapshot 2026-11-17, source schwab, created 21:15 UTC = 15:15 CT). Down 1.8% from 11-16. 0.5% risk = $517 (drawdown rule; 1% would be $1,034). GRPN 5,000 sh = $58,350 = **56.4%** of equity. Stock legs $207,444 = **2.01x equity** (was 1.88x): **RSKD went 1,000 -> 2,000 sh** on 11-17 and a new **RSKD 11-20 10C x100 ($2,000)** appeared. Option legs: NVDA 11-20 155C x2 $1,545 (NVDA 155.46, at the money, expires Friday), RSKD 11-20 10C x100 $2,000 (RSKD 9.69, 3% OTM, expires Friday), GRPN 01-15-27 35C x40 $200, SECZ 03-19-27 15C x9 $428. Book vs SPY 0.82 (60d).

Earnings (session count from 11-18): ANF 11-24 (s5, BMO, **HALF**), SIG 12-02 (s10, BMO, **HALF**), VEEV 12-03 (s11, after the close, so the reaction is s12: by the rule outside the half-size window by one session), APPF 01-28 (s48), TTEK 01-27 (s47), RVTY 02-01 (s50), EL 02-03 (s52), SDGR 02-24 (s66, outside the hold). Seven of eight are inside the 60-session hold.

## Numbers (ranked by 2022+ every-day real R)
| # | Ticker | Entry | Stop / Target (2xATR) | Chair stop (ATRs; vs 2xATR) | Every day all: W/n, p [Wilson], EV [boot] | 2015-21: W/n, EV | 2022+: W/n, EV [boot], real R | Fresh (5 off) all: W/n, EV [boot] | Fresh 2022+: W/n, EV [boot] | Fresh n (1 off) all / 22+ | Pullback state 2022+: W/n, EV [boot], real R | Avg stop R (gapped/stops; worst) | Gap-adj EV [CI] | raw p / Holm | Template today / on since | Today's bucket: name's W/n, EV | Ext vs SMA50 ATR (%) | ATR% | Shares / $risk (binds) | corr SPY / book | Earnings |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | ANF | 142.88 | 127.42 / 173.80 | 125.73 (2.22; 1.69 lower) | 25/52, p 0.48 [0.35,0.61], EV +0.44 [0.00,+0.85] | 12/26, +0.38 | 13/26, +0.50 [-0.25,+1.11], real +0.45 | 5/18, -0.17 [-0.70,+0.50] | 2/9, -0.33 [-1.00,+0.50] | 21 / 9 | 4/11, +0.09 [-0.77,+1.25], real -0.10 | 1.11 (6/27; -2.19) | +0.38 [-0.02,+0.80] | 0.019 / 0.116 | **NO** (close < SMA50) / off | n/a | -0.68 (-3.55%) | 5.4% | 16 / $247 (risk -> half) | 0.25 / 0.18 | 11-24 (s5; **HALF**) |
| 2 | SDGR | 25.66 | 20.58 / 35.82 | 22.58 (1.21; 2.00 **HIGHER**) | 9/20, p 0.45 [0.26,0.66], EV +0.35 [-0.40,+0.88] | 2/4, +0.50 | 7/16, +0.31 [-0.73,+0.88], real +0.29 | 3/8, +0.12 [-0.70,+1.14] | 2/7, -0.14 [-1.00,+0.80] | 10 / 9 | 5/14, +0.07 [-0.75,+0.93], real +0.07 | 1.25 (2/11; -3.34) | +0.21 [-0.41,+0.89] | 0.191 / 0.506 | **NO** (close < SMA50) / off | n/a | -0.60 (-5.59%) | 9.9% | 101 / $513 (risk) | 0.40 / 0.40 | 02-24 (s66; outside hold) |
| 3 | VEEV | 288.41 | 270.99 / 323.25 | 262.27 (3.00; 8.72 lower) | 39/83, p 0.47 [0.37,0.58], EV +0.41 [+0.08,+0.71] | 30/61, +0.48 | 9/22, +0.23 [-0.45,+0.88], real +0.10 | 14/31, +0.35 [-0.20,+0.93] | 5/10, +0.50 [-0.54,+1.67] | 40 / 13 | 12/22, +0.64 [+0.08,+1.31], real +0.49 | 1.03 (3/43; -2.12) | +0.40 [+0.08,+0.72] | 0.007 / 0.054 | **NO** (close < SMA50) / off | n/a | -0.46 (-1.36%) | 3.0% | 17 / $296 (cap) | 0.21 / 0.14 | 12-03 (s11; borderline, AMC so reaction s12) |
| 4 | APPF | 211.98 | 193.88 / 248.18 | 186.54 (2.81; 7.34 lower) | 30/71, p 0.42 [0.31,0.54], EV +0.27 [-0.02,+0.56] | 22/47, +0.40 | 8/24, 0.00 [-0.55,+0.44], real +0.04 | 9/29, -0.07 [-0.48,+0.35] | 4/14, -0.14 [-0.75,+0.38] | 37 / 17 | 11/23, +0.43 [-0.33,+1.29], real +0.36 | 1.01 (3/39; -1.46) | +0.26 [-0.07,+0.61] | 0.073 / 0.364 | **NO** (close < SMA50) / off | n/a | -0.06 (-0.27%) | 4.3% | 23 / $416 (cap) | 0.14 / 0.07 | 01-28 (s48) |
| 5 | RVTY | 147.79 | 130.67 / 182.03 | 130.06 (2.07; 0.61 lower) | 33/85, p 0.39 [0.29,0.49], EV +0.16 [-0.18,+0.53] | 27/64, +0.27 | 6/21, -0.14 [-0.84,+0.64], real -0.15 | 11/35, -0.06 [-0.51,+0.45] | 2/12, -0.50 [-1.00,+0.36] | 44 / 14 | 5/15, 0.00 [-0.62,+0.80], real +0.01 | 1.03 (7/51; -1.55) | +0.14 [-0.15,+0.47] | 0.169 / 0.506 | **NO** (close < SMA50) / off | n/a | -0.39 (-2.22%) | 5.8% | 30 / $514 (risk) | 0.42 / 0.49 | 02-01 (s50) |
| 6 | TTEK | 38.40 | 35.14 / 44.92 | 34.74 (2.25; 0.40 lower) | 39/84, p 0.46 [0.36,0.57], EV +0.39 [+0.09,+0.70] | 30/55, +0.64 | 9/29, -0.07 [-0.52,+0.43], real -0.19 | 15/34, +0.32 [-0.13,+0.84] | 5/15, 0.00 [-0.60,+0.60] | 46 / 19 | 9/21, +0.29 [-0.35,+1.00], real +0.25 | 1.05 (9/45; -1.74) | +0.36 [+0.05,+0.69] | 0.009 / 0.060 | yes / 10-22 (s19; 20 off before) | **15-30**: 3/6, +0.50 | +1.36 (+6.15%) | 4.2% | 130 / $424 (cap) | 0.01 / -0.10 | 01-27 (s47) |
| 7 | SIG | 104.18 | 93.24 / 126.06 | 91.68 (2.29; 1.56 lower) | 18/57, p 0.32 [0.21,0.44], EV -0.05 [-0.43,+0.32] | 13/32, +0.22 | 5/25, -0.40 [-0.88,+0.18], real -0.50 | 8/27, -0.11 [-0.61,+0.44] | 3/17, -0.47 [-1.00,+0.20] | 32 / 20 | 7/21, 0.00 [-0.43,+0.50], real -0.11 | 1.12 (9/38; -2.63) | -0.14 [-0.46,+0.27] | 0.658 / 0.658 | **NO** (close < SMA50) / off | n/a | -0.93 (-4.66%) | 5.2% | 23 / $252 (tie -> half) | 0.16 / 0.09 | 12-02 (s10; **HALF**) |
| 8 | EL | 104.52 | 94.66 / 124.24 | 92.21 (2.50; 2.45 lower) | 29/69, p 0.42 [0.31,0.54], EV +0.26 [-0.07,+0.62] | 25/56, +0.34 | 4/13, -0.08 [-0.79,+0.71], real -0.53 | 12/26, +0.38 [-0.19,+0.96] | 3/8, +0.12 [-0.62,+1.25] | 36 / 11 | 6/18, 0.00 [-0.60,+0.80], real -0.19 | 1.19 (11/40; -4.90) | +0.15 [-0.20,+0.53] | 0.082 / 0.364 | yes / 10-09 (s28; 1 off before) | **15-30**: 3/6, +0.50 | +0.52 (+2.53%) | 4.7% | 47 / $463 (cap) | 0.43 / 0.39 | 02-03 (s52) |

Shares = min($5k / entry, $517 / (2 x ATR)), halved if earnings fall in the first 10 sessions. **Risk binds** for SDGR (101 vs cap 194), RVTY (30 vs 33) and ANF (33 vs 34, then halved to 16); SIG ties (47 = 47, halved to 23); the $5k cap binds for VEEV (17 vs 29), APPF (23 vs 28), EL (47 vs 52) and TTEK (130 vs 158). SDGR is small-sample (listed 2020; every-day n=20, 4 before 2022) and has the highest 60d beta (2.63).

Template status: **six of eight fail the template today** (close below SMA50: SDGR 25.66 < 27.18, SIG 104.18 < 109.27, ANF 142.88 < 148.14, RVTY 147.79 < 151.14, VEEV 288.41 < 292.38, APPF 211.98 < 212.55); all six still have SMA50 > SMA200, i.e. pullback state. Only EL (s28, 1 off before 10-09, not fresh) and TTEK (s19, 20 off before 10-22) are on template. APPF's SMA200 is flat (+0.10% over 20d), EL's is falling (-0.47%).

Candidate correlations (60d): SDGR-RVTY 0.51, VEEV-APPF 0.47, APPF-TTEK 0.39; others <= 0.28. Book correlation highest for RVTY (0.49), SDGR (0.40), EL (0.39); lowest for TTEK (-0.10), APPF (0.07), SIG (0.09), VEEV (0.14).

## What changed in the repeats (11-16 -> 11-17 close)
- SDGR 27.36 -> 25.66 (-6.2%), now below SMA50 (was +1.1%). SIG 109.18 -> 104.18 (-4.6%), now below SMA50 (was +0.1%). EL 108.61 -> 104.52 (-3.8%), stretch +6.6% -> +2.5%, still on template. ANF 145.77 -> 142.88 and RVTY 148.85 -> 147.79, both still below SMA50. History numbers barely moved (one more day of data).
- Holm family changed with the names: ANF .155 -> .116, RVTY/SDGR .674 -> .506, EL .464 -> .364, SIG .674 -> .658.
- Sizing now uses 0.5% of $103.4k, so the cap binds less often.

## Does closing below SMA50 change outcomes?
Per name, the pullback-state column above. Pooled:
| Pool | Template on: W/n, EV [boot], real R | Pullback (close <= SMA50 > SMA200): W/n, EV [boot], real R | Fisher p |
|---|---|---|---|
| Today's 8, all | 222/521, +0.28 [+0.12,+0.43], real +0.20 | 152/378, +0.21 [+0.06,+0.38], real +0.12 | 0.49 |
| Today's 8, 2022+ | 61/176, +0.04 [-0.24,+0.33], real -0.05 | 59/145, +0.22 [-0.03,+0.48], real +0.13 | 0.30 |
| 39 recent debate names, all | 1045/2547, +0.23 [+0.13,+0.33], real +0.16 | 833/1949, +0.28 [+0.16,+0.41], real +0.19 | 0.26 |
| 39 names, 2015-21 | 643/1512, +0.28 [+0.15,+0.41], real +0.19 | 493/1142, +0.30 [+0.12,+0.51], real +0.19 | 0.75 |
| 39 names, 2022+ | 402/1035, +0.17 [+0.03,+0.30], real +0.10 | 340/807, +0.26 [+0.14,+0.40], real +0.19 | 0.17 |

**No.** Entering in the pullback state was not worse in any pool, and since 2022 it was slightly better (39 names: +0.19R vs +0.10R real; pullback beat template-on in 63% of 38 names, median +0.18R), but no difference is significant (Fisher .17-.75). Below-SMA50 is not a reason to veto, and it is not a reason to prefer. It does mean the template p in the main table describes a different state from today's for six names; the pullback column is the closer match. Per name, VEEV is the only one with a pullback-state 2022+ bootstrap lower bound above 0 (12/22, +0.64R [+0.08,+1.31]); that is 1 of 16 per-name state cells and is not Holm-corrected.

## Sessions-since-onset buckets (pooled across the 8, every-day trades)
| Bucket | All: W/n, EV [boot] | 2022+: W/n, EV [boot], real R | Names now |
|---|---|---|---|
| 1-14 | 127/313, +0.22 [+0.04,+0.40] | 42/132, -0.05 [-0.30,+0.24], real -0.15 | - |
| **15-30** | 32/67, +0.43 [+0.05,+0.79] | 5/14, +0.07 [-1.00,+0.83], real +0.06 | EL (s28), TTEK (s19) |
| 31-60 | 31/79, +0.18 [-0.14,+0.48] | 4/13, -0.08 [-0.73,+0.50], real -0.18 | - |
| 60+ | 32/62, +0.55 [+0.15,+0.96] | 10/17, +0.76 [-0.08,+1.67], real +0.76 | - |

Current bucket bolded: 15-30 holds EL and TTEK; since 2022 it is 5/14, +0.07R (real +0.06), not a sample. The six pullback names have no current onset bucket.

## Multiple testing and the bar
- Holm vs 1/3 (every-day, full sample): VEEV 0.007 -> 0.054, TTEK 0.009 -> 0.060, ANF 0.019 -> 0.116, APPF 0.073 -> 0.364, EL 0.082 -> 0.364, RVTY 0.169 -> 0.506, SDGR 0.191 -> 0.506, SIG 0.658 -> 0.658. **No name passes Holm < .05.** Best is VEEV at .054, then TTEK .060.
- Bar = Holm < .05 AND bootstrap lower bound > 0 in 2022+ or under fresh starts. **Nothing clears.** VEEV misses Holm by .004 and has no positive 2022+ or fresh lower bound (2022+ every-day [-0.45,+0.88], fresh 2022+ [-0.54,+1.67]). TTEK's 2022+ is negative (9/29, -0.07R, real -0.19R).
- Book level: today's rulebook default is **SPY buy-and-hold**. No single-name strategy has passed the book gate (see [[quant-2026-11-17-clean-rerun-review]]). These numbers size a name; they are not evidence for the strategy.

## Bear case
**Best name: VEEV** (lowest Holm .054; the only name positive since 2022 under both counts; gap-adj EV +0.40 [+0.08,+0.72]; book corr 0.14). ANF tops the sort on 2022+ every-day real R (+0.45), but its fresh 2022+ is 2/9, real -0.49R, it is half size, and earnings come in 5 sessions with a 28% history of gapping >= 2 ATR down (13/47); it is not the best name.

Against VEEV:
1. **It misses the bar.** Holm .054 is not < .05, and no 2022+ or fresh bootstrap lower bound is above 0. The 2022+ every-day edge is 9/22, real +0.10R, on a Wilson p of [0.23, 0.61]; the full-sample p is carried by 2015-21 (30/61).
2. **Earnings is the trade.** VEEV reports 12-03 after the close (all 47 reports since 2015 were after the close), so the reaction is session 12, one session past the half-size line. VEEV: n=47, median |gap| 1.93 ATR (5.9%), gap <= -2 ATR 9/47 (19%), day low <= -2 ATR 34%, worst gap -5.00 ATR (-15.3%). The 2025-11-21 reaction gapped -2.82 ATR and closed -9.8%. About 1 in 5 reactions gaps past a full 2-ATR stop in one night; the 2 x ATR stop does not cap the loss there.
3. **Template off.** Close 288.41 < SMA50 292.38. The template p does not describe today's state. The pullback-state 2022+ number (+0.64R) is the best cell on the page, but it is one of 16 post-hoc cells.
4. **Chair stop 3.00 ATR.** The scan stop 262.27 is 8.72 below the model stop. At the chair's stop the $ risk per share is 50% larger; the cap holds shares at 17 either way, so $ risk would be $444, not $296.
5. **Cluster.** VEEV-APPF 0.47 (both vertical SaaS); taking both is close to one bet.

Weakest point of each new name:
- **VEEV:** earnings reaction at s12 with a 19% gap-through rate; template off.
- **APPF:** 2022+ every-day 8/24, 0.00R (real +0.04), fresh 2022+ 4/14, real -0.09R; SMA200 flat (+0.10%/20d). Earnings reaction gaps: APPF: n=46, median |gap| 1.23 ATR (4.5%), gap <= -2 ATR 5/46 (11%), day low <= -2 ATR 37%, worst gap -3.40 ATR (-11.2%).
- **TTEK:** 2022+ every-day 9/29, real -0.19R, fresh 2022+ 5/15, 0.00R; the 2015-21 edge (30/55) has not held; extended +1.36 ATR (+6.2%) after the 11-12 earnings gap (+10.0% open). Good: corr to SPY 0.01 and book -0.10.

## Verdict input
- Call: **NO TRADE.** No name clears the bar; the default is SPY buy-and-hold.
- Forced pick: **VEEV at HALF, 8 sh, entry 288.41, stop 270.99, target 323.25, $139 risk (0.13% of equity; $2,307 notional)**. Rule size is 17 sh (the $5k cap binds; 0.5% risk would allow 29), $296 risk. The bear asks for half because the earnings reaction lands at s12 with a 19% history of gapping through the stop. Corr SPY 0.21 (beta 0.58), book 0.14; to open positions: LSAK +0.06, RSKD +0.23, RRX -0.04, GRPN +0.18, INTC -0.01, JAKK +0.06, ESTA +0.03, ATEX -0.01. VaR: adding 17 sh raises 1-day 95% VaR by $24 (1y) to $32 (60d); 8 sh by $11-14.
- Not the pick: ANF (fresh 2022+ negative, half size, earnings s5), SDGR (fresh 2022+ -0.14R, chair stop tighter than the model, beta 2.6), TTEK (2022+ negative, extended), APPF (2022+ flat, SMA200 flat), RVTY / SIG / EL (2022+ every-day negative).

## Account-level flags
- Equity $103,409 is **-68.6%** from the $329,387 peak (07-22), -30.6% since 11-04, -9.8% since 11-13, -1.8% since 11-16 (no cash-flow field, so withdrawals can't be separated). The 0.5% risk rule applies.
- **GRPN** 56.4% of equity; 47.5% (1y) / 42.3% (60d) of book VaR. Book 1-day 95% VaR $8,009 (7.75%, 1y) to $9,128 (8.83%, 60d); 60d historical ES $15,858.
- **Gross stock legs 2.01x equity** (up from 1.88x) because RSKD doubled to 2,000 sh on 11-17; RSKD now 8.0% of 60d VaR.
- **Two option legs expire Friday 11-20:** NVDA 155C x2 ($1,545, at the money) and the new RSKD 10C x100 ($2,000, out of the money). Together $3,545 (3.4% of equity) can go to zero in three sessions.
- The account's risk problem is GRPN and 2x gross, not any ticket on this list.

## Caveats
- The trend template is not the WS rule (see [[event-definitions]]); p describes the daily template population.
- Earnings dates and timing are from yfinance; session counts assume NYSE holidays 11-26, 12-25, 01-01, 01-18, 02-15.
- Fundamentals (VEEV and APPF guidance, ANF and SIG into earnings) are research analyst's area.

## Earlier predictions
[[quant-debate-2026-11-17]] (entries at the 11-16 close): after one session (11-17) none of the 8 touched a stop or target. Closest to the stop: GME (low 25.12 vs 23.74), SDGR (25.49 vs 22.02), EL (103.98 vs 98.97), SIG (104.01 vs 98.50). GILD closed 170.26 (+2.68) toward 189.22. Nothing resolved; scored by about 2027-02-12.

## Predictions (score by about 2027-02-16, the 60th session after the 11-17 entry; 02-15 is a holiday)
- ANF: P(hit 173.80 before 127.42 within 60 sessions) = .50 [0.32-0.68] (2022+ every-day 13/26) -- half size, earnings s5 -- template off today.
- SDGR: P(hit 35.82 before 20.58 within 60 sessions) = .44 [0.23-0.67] (2022+ every-day 7/16) -- template off today.
- VEEV: P(hit 323.25 before 270.99 within 60 sessions) = .41 [0.23-0.61] (2022+ every-day 9/22) -- template off today.
- APPF: P(hit 248.18 before 193.88 within 60 sessions) = .33 [0.18-0.53] (2022+ every-day 8/24) -- template off today.
- RVTY: P(hit 182.03 before 130.67 within 60 sessions) = .29 [0.14-0.50] (2022+ every-day 6/21) -- template off today.
- TTEK: P(hit 44.92 before 35.14 within 60 sessions) = .31 [0.17-0.49] (2022+ every-day 9/29).
- SIG: P(hit 126.06 before 93.24 within 60 sessions) = .20 [0.09-0.39] (2022+ every-day 5/25) -- half size, earnings s10 -- template off today.
- EL: P(hit 124.24 before 94.66 within 60 sessions) = .31 [0.13-0.58] (2022+ every-day 4/13).

## Rebuttal round (2026-11-18)
Chair's questions: VEEV half vs quarter vs exit before 12-03 (backtester quarter, research analyst half), TTEK full size instead, and whether the RSKD leverage changes sizing. Script `reb.py` (box `/workspace/q/d1118`, output `reb.json`). Earnings dates from yfinance; the pool is the same 39 names as above.

**1. VEEV: hold at HALF; no pre-earnings exit.** Test built to match today's timing: enter at the close 12 sessions before each historical earnings reaction (so the reaction is session 12, as on 12-04), standard 2 x ATR stop / 2R / 60 sessions, versus a time exit at the close of session 10 (12-02 equivalent). R per share = 17.42.
| Sample | n | Hold 60: mean R [quarter boot] | Exit s10: mean R [boot] | P(target / stop by s10) | Gap loss > 1R at s12 (alive at s11); worst |
|---|---|---|---|---|---|
| VEEV, all since 2015 | 47 | +0.52 [+0.08,+0.94] | +0.25 [-0.04,+0.54] | 0.06 / 0.23 | 4/30 (13%); worst -2.72R |
| VEEV, SMA50 > SMA200 at entry | 30 | +0.67 [+0.16,+1.17] | +0.30 [-0.02,+0.65] | 0.07 / 0.20 | 3/20 (15%); worst -2.72R |
| VEEV, 2022+ | 19 | +0.67 [+0.03,+1.30] | +0.11 [-0.30,+0.53] | 0.05 / 0.26 | 0/12 (0%); worst -0.64R |
| Pool 39, uptrend, all | 1005 | +0.14 [+0.02,+0.27] | +0.06 [-0.03,+0.15] | 0.08 / 0.32 | 65/572 (11%); worst -4.38R |
| Pool 39, uptrend, 2022+ | 399 | +0.17 [+0.00,+0.32] | +0.06 [-0.04,+0.17] | 0.07 / 0.31 | 34/238 (14%); worst -4.38R |

- $ (VEEV all-history timing sample): 17 sh hold $+155 [+24,+278], exit s10 $+74 [-12,+160], worst gap $-806; **8 sh hold $+73 [+11,+131], exit s10 $+35 [-6,+75], worst gap $-379**; 4 sh hold $+36 [+6,+66], exit s10 $+17 [-3,+38], worst gap $-190.
- Exiting at s10 gives up about half the EV (VEEV +0.25R vs +0.52R; pool 2022+ +0.06R vs +0.17R) and its CI includes 0; most of the plan's payoff comes after s10 (P(target by s10) only 6%). The tail it avoids is real but small: 4/30 VEEV reactions (13%) and 14% in the pool 2022+ cost more than 1R in one gap; worst -2.72R (= -$379 at 8 sh, 0.37% of equity).
- **The analyst's 2.93 ATR** matches VEEV's mean |reaction-day close-to-close move| (2.87 ATR all, 3.42 since 2022), not the opening gap. Our 1.93 is the median |open gap| (mean 2.23; 2.71 since 2022). Both are absolute moves, up or down. "98% of the stop" is right in percent: the median gap 5.9% vs the stop distance 6.04% (17.42 / 288.41). In ATR units, 2.93 ATR would be 1.46x the 2-ATR stop. The stop risk is the down half of that distribution: 19% of gaps were <= -2 ATR.
- Caveat: this is a VEEV-specific sample (VEEV's 2015-21 run inflates it) and it ignores trend state; it does not pass any bar. Backtester's quarter is defensible on its T20 numbers; the difference between quarter and half is +$37 EV and -$190 worst gap.

**2. TTEK at full size: no.**
| Plan | n | real R [boot] | $ EV [boot] | P(loss) |
|---|---|---|---|---|
| TTEK 130 sh, all | 84 | +0.28 [-0.02,+0.56] | $+119 [-8,+237] | 0.54 |
| TTEK 130 sh, 2022+ | 29 | -0.19 [-0.61,+0.28] | **$-81 [-258,+119]** | 0.69 |
| VEEV 8 sh, all | 83 | +0.33 [+0.00,+0.63] | $+46 [+0,+88] | 0.53 |
| VEEV 8 sh, 2022+ | 22 | +0.10 [-0.59,+0.70] | $+14 [-82,+98] | 0.59 |

- TTEK's edge is all 2015-21; since 2022 it is -0.19R real with a 69% loss rate, fresh 2022+ 0.00R, and Holm .060 fails. "No events" is true (earnings s47) but it is extended +1.36 ATR after a +10% earnings gap. Full size puts $424 on the name with the worst 2022+ record of the top four.
- On our five checks (Holm < .05; 2022+ every-day EV > 0; fresh 2022+ EV > 0; gap-adj EV lower bound > 0; bootstrap lower bound > 0 in 2022+ or fresh), TTEK passes **1 of 5** (gap-adj EV LB +0.05) and VEEV passes 3 of 5 (2022+ +0.23, fresh 2022+ +0.50, gap-adj LB +0.08). I don't have the analyst's rubric, so I can't check its 2/5 directly; by ours TTEK is weaker than that.
- In TTEK's favour: correlation to SPY 0.01 and to the book -0.10. Adding it lowers 60d VaR slightly.

**3. RSKD leverage: does not change the ticket size; it strengthens NO TRADE.**
- Stock legs 2.01x equity. With option deltas (Black-Scholes at implied vol from the snapshot marks, 3 sessions left): RSKD 10C x100 delta 0.37 (IV 0.77) = $36,055 of RSKD exposure; NVDA 155C x2 delta 0.54 = $16,646. **Delta-adjusted gross is 2.52x equity**, and RSKD is about $55k of exposure (53% of equity) once the calls are counted. Gamma is high with 3 sessions left, so that delta can swing quickly.
- Book 1-day 95% VaR (parametric; incremental in parentheses):

| Book | none | VEEV 4 | VEEV 8 | VEEV 17 | TTEK 65 | TTEK 130 |
|---|---|---|---|---|---|---|
| Stock legs, 1y | $8,009 (+0) | $8,014 (+5) | $8,020 (+11) | $8,033 (+24) | $8,016 (+7) | $8,023 (+14) |
| Stock legs, 60d | $9,128 (+0) | $9,135 (+7) | $9,142 (+14) | $9,160 (+32) | $9,120 (-8) | $9,114 (-14) |
| With option deltas, 1y | $9,155 (+0) | $9,163 (+8) | $9,171 (+16) | $9,191 (+36) | $9,159 (+4) | $9,164 (+9) |
| With option deltas, 60d | $11,200 (+0) | $11,210 (+10) | $11,220 (+20) | $11,243 (+43) | $11,184 (-16) | $11,168 (-32) |

- Every candidate ticket moves book VaR by under $45 (0.4% of an $11.2k VaR). Quarter vs half is $8-10 of VaR. Account risk is GRPN plus RSKD with its calls; a $1-5k ticket does not change it. The leverage is a reason for no new risk at all, not a reason to pick quarter over half.

**Rebuttal verdict:** still **NO TRADE**. If forced: **VEEV at HALF, 8 sh, entry 288.41, stop 270.99, target 323.25, $139 risk; hold through 12-03 under the standard plan, with no pre-earnings exit.** Quarter (4 sh, $70) is acceptable if the chair wants agreement with backtester; it costs about $37 of EV. Not TTEK at full size. Predictions unchanged.

## Related Pages
- [[quant-debate-2026-11-17]] -- previous day's log (same model; five repeat names)
- [[quant-debate-2026-11-11]] -- earlier APPF look (falling SMA200 flag)
- [[quant-debate-2026-11-13]] -- origin of the stop-gap column and splits
- [[quant-2026-11-17-clean-rerun-review]] -- book gate fails; SPY buy-and-hold is the default
- [[event-definitions]] -- WS rule vs trend template

---

*Last compiled: 2026-11-18*
