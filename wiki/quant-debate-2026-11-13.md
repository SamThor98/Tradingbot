---
source: n/a (quant agent analysis; debate chair entries 2026-11-13, scan desk job 85de6a1465, values at the 2026-11-12 close; yfinance adjusted daily OHLCV through 2026-11-12; webapp/webapp.db portfolio_equity_snapshots 2026-11-12)
created: 2026-11-13
updated: 2026-11-13
tags: [quant, debate, predictions, BIO, MRK, ANF, DHR, TOST, GME, MDT, multiple-testing, stop-gap, sma200-slope]
---

# Quant debate log 2026-11-13

Seven weekly_swing-only longs from scan desk job 85de6a1465 (regime_v2 70.45). Same model as [[quant-debate-2026-11-11]]. Entry = 11-12 close. ATR14 = simple 14-day mean of true range; my own values match the chair's to the cent for all 7. Stop = entry - 2 x ATR14, target = entry + 4 x ATR14 (2R), 60-session max hold. p = per-ticker in-sample win rate since 2015 (close > SMA50 > SMA200, non-overlapping, a bar touching both levels = stop, 60-day timeout scored by sign of P&L), Wilson 95% CI, EV = 3p - 1 R, half-Kelly = (3p-1)/4. Holm = one-sided binomial across the 7 names. No orders.

New column (chair's lesson after INSW gapped through its stop on 11-10): **stop-gap**. For every historical stopped trade the fill is min(open, stop), so a gap-through counts at its real loss. Avg stop loss in R and gap-adjusted EV = 2p - (1-p) x avg stop loss. The CI uses the Wilson bounds on p with the same avg loss.

Equity base: $115,963.85 (2026-11-12 snapshot, source schwab; the chair's $114.9k is the 11-10 value). 1% risk = $1,160. Every name is capped by the $5k per-ticker cap, so the equity change does not move any share count. Book for correlation (60d, market-value weighted stock legs, 11-12 snapshot): GRPN $61.1k (52.6% of equity), INTC $37.4k, RRX $27.2k, JAKK $25.3k, LSAK $24.9k, ESTA $13.7k, ATEX $8.3k. Stock legs total $198k, about 1.7x equity. Option legs (new 2x NVDA 11-20 155C $3.0k, SECZ, GRPN calls) are excluded. Book vs SPY 0.82.

Earnings rule: ANF and MDT report 11-24 (session 8) = HALF size. GME 12-08 (s17), DHR 01-27 (s50) and MRK 02-02 (s54) report inside the 60-session hold. BIO and TOST report 02-11 = session 61, one session after the hold ends (inside it if the hold slips a day).

## Numbers (ranked by gap-adjusted EV)
| # | Ticker | Entry | ATR14 (%) | Stop / Target | Scan stop (ATRs; vs 2xATR) | n (W, timeouts) | p [95% CI] | EV R [95% CI] | Avg stop loss R (gapped / stops; worst) | Gap-adj EV [CI] | Half-Kelly | Holm vs 1/3 / vs .384 | SMA200 slope 20d / 60d | Ext vs 50d (ATRs) | Shares (size) / $risk | % 20d ADV | corr SPY / book / GRPN (60d) | Earnings |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | ANF | 150.49 | 7.85 (5.2%) | 134.79 / 181.89 | 129.41 (2.69; 5.38 lower) | 52 (25, 2) | .481 [.35-.61] | +0.44 [+0.05,+0.84] | 1.11 (6/27; -2.19) | +0.38 [-0.02,+0.80] | .111 | .116 / .69 | +4.7% / +14.9% | +1.5% (+0.28) | 16 (HALF) / $251 | 0.002% | .24 / .19 / .14 | 11-24 (s8) HALF |
| 2 | BIO | 370.48 | 13.65 (3.7%) | 343.18 / 425.08 | 333.71 (2.69; 9.47 lower) | 71 (33, 4) | .465 [.35-.58] | +0.39 [+0.06,+0.74] | 1.02 (3/38; -1.55) | +0.38 [+0.05,+0.73] | .099 | .102 / .69 | +1.9% / +6.4% | **-0.8% (-0.21), below SMA50** | 13 (full) / $355 | 0.005% | .39 / .46 / .25 | 02-11 (s61, just after hold) |
| 3 | DHR | 232.16 | 6.45 (2.8%) | 219.26 / 257.96 | 215.30 (2.61; 3.96 lower) | 79 (35, 8) | .443 [.34-.55] | +0.33 [+0.02,+0.66] | 1.03 (4/42; -1.48) | +0.32 [0.00,+0.65] | .082 | .137 / .84 | **-0.13% / -0.79%** | +4.6% (+1.59) | 21 (full) / $271 | 0.0005% | .46 / .41 / .23 | 01-27 (s50) in hold |
| 4 | GME | 25.62 | 0.946 (3.7%) | 23.73 / 29.40 | 23.95 (1.77; 0.22 tighter) | 41 (16, 3) | .390 [.26-.54] | +0.17 [-0.23,+0.63] | 1.15 (11/24; -2.16) | +0.08 [-0.34,+0.56] | .043 | 1.0 / 1.0 | +1.5% / +1.9% | +6.2% (+1.59) | 195 (full) / $369 | 0.003% | .26 / .23 / .18 | 12-08 (s17) in hold |
| 5 | MRK | 146.95 | 4.46 (3.0%) | 138.03 / 164.79 | 136.25 (2.40; 1.78 lower) | 92 (31, 2) | .337 [.25-.44] | +0.01 [-0.25,+0.32] | 1.03 (6/60; -1.64) | -0.01 [-0.28,+0.30] | .003 | 1.0 / 1.0 | +3.2% / +12.8% | +0.6% (+0.19) | 34 (full) / $303 | 0.0003% | .22 / .06 / .11 | 02-02 (s54) in hold |
| 6 | MDT | 100.99 | 2.56 (2.5%) | 95.87 / 111.23 | 97.07 (1.53; 1.20 tighter) | 70 (22, 4) | .314 [.22-.43] | -0.06 [-0.35,+0.29] | 1.08 (10/47; -3.24) | -0.11 [-0.41,+0.25] | neg | 1.0 / 1.0 | +0.21% / **-0.85%** | +8.2% (+3.00) | 24 (HALF) / $123 | 0.0002% | .07 / .03 / .25 | 11-24 (s8) HALF |
| 7 | TOST | 33.52 | 1.43 (4.3%) | 30.66 / 39.24 | 31.45 (1.45; 0.79 tighter) | 27 (7, 0) | .259 [.13-.45] | -0.22 [-0.60,+0.34] | 1.03 (2/20; -1.54) | -0.24 [-0.63,+0.33] | neg | 1.0 / 1.0 | **-0.48% / -2.72%** | +5.2% (+1.17) | 149 (full) / $426 | 0.0015% | .17 / .09 / .24 | 02-11 (s61, just after hold) |

Shares = min($5k cap / entry, $1,160 / (2 x ATR)), halved for ANF and MDT. The 1%-risk count is far larger for every name (BIO 42, MRK 130, ANF 73, DHR 89, TOST 405, GME 612, MDT 226), so the cap binds for all 7.

Setup check at the 11-12 close: 6 of 7 pass close > SMA50 > SMA200. **BIO fails**: 370.48 vs SMA50 373.38 (SMA200 316.63). This is the same state INSW was in on 11-02.

Correlations between candidates (60d): BIO-DHR 0.71 (same life-science-tools trade), TOST-MDT 0.50, others below 0.35. DHR (0.41) and BIO (0.46) carry the most book correlation. MDT (0.03) and MRK (0.06) carry the least.

## Falling-SMA200 check (chair flagged DHR, TOST, MDT)
- DHR: confirmed, flat-to-down (-0.13% over 20 sessions, -0.79% over 60). Its own non-rising subset is 4/9, p .44 [.19-.73], EV +0.33R, the same as the rising subset (31/70, +0.33R). No penalty in DHR's history (as on 11-11).
- TOST: confirmed, falling (-0.48% / -2.72%). Non-rising subset 1/6, p .17 [.03-.56], EV -0.50R; rising subset 6/21, EV -0.14R. TOST is negative either way.
- MDT: only partly. The 20-session slope has turned up (+0.21%), but the 60-session slope is still down (-0.85%). By my 20d rule it is NOT falling today. MDT's non-rising subset is 6/15, p .40 [.20-.64], EV +0.20R, better than its rising subset (16/55, EV -0.13R). Small samples, no veto either way.
- The other four have rising SMA200s (BIO +1.9%, MRK +3.2%, ANF +4.7%, GME +1.5% over 20d).

## Stop-gap (gap-through) and earnings gaps
- Avg stop loss runs 1.02-1.15R. Gap-through is a small haircut for BIO, DHR, MRK and TOST (2-6 of their stops gapped, avg <= 1.03R). It is material for GME (11/24 stops gapped, avg 1.15R, worst -2.16R) and ANF (6/27, 1.11R, worst -2.19R). MDT has the single worst historical stop (-3.24R).
- Earnings-reaction gaps since about 2014 (yfinance earnings dates, 49 reports each; open vs prior close in ATR14 units): ANF mean |gap| 2.47 ATR, 29% of reports gapped down >= 2 ATR (that alone is through a 2xATR stop if price is still near entry), and 39% traded >= 2 ATR below the prior close that day. MDT: 1.39 ATR, 14% / 29%. GME: 2.12 ATR, 33% / 43%. So ANF's half size is warranted: an 11-24 gap could cost it about 1.4R (the 2024-08 reaction was -2.8 ATR at the open).
- Gap-adjusted ranking moves GME down most (+0.17 -> +0.08R). It doesn't change the top three, and no CI lower bound clears 0 except BIO's (+0.05R), and BIO fails the setup check.

## Multiple testing (7 names)
- Holm vs 1/3: BIO raw .015 -> Holm .102, ANF raw .019 -> .116, DHR raw .028 -> .137, everything else 1.0. Nothing below .05.
- Holm vs .384 (generic large-cap uptrend baseline): best .69. None beats a generic uptrend.
- DHR has now been tested on 11-02, 11-04, 11-11 and 11-13. Its raw p is unchanged (.0275); only the number of names it is corrected over changes. The effective number of looks is much larger than 7.

## INSW count reconciliation (11-02: mine n=65 vs backtester n=14)
The two counts measure different events. Mine is every daily bar since 2015 where close > SMA50 > SMA200, taking the next trade only after the previous one closes (stop, target or 60-day timeout). INSW (first bar 2016-11-16) spent 939 days in that state, which gives 65 trades as of 11-02 (66 on today's re-download after dividend re-adjustment; 17 in 2016-21, 49 in 2022 on). The backtester's n is weekly_swing trigger events, a completed W-FRI week where the trigger turns on (weekly close > 10w SMA > 30w SMA, 30w rising over 8 weeks, close >= 85% of the 52w high). Recomputed with the repo's evaluate_weekly_swing definition, INSW has 21 events since 2015-10-16: 7 IS and 14 OOS (2022 on), last one 2026-07-03. That matches the backtester's 14 OOS / IS n=7 and its 07-03 stale-event note exactly. So my p is a per-ticker trend-state win rate with about 3x the sample, and it is not a test of the WS trigger itself.

## Caveats
- Backtester: pooled weekly-swing OOS excess vs SPY is slightly negative, -0.36% at T20, CI [-0.76, +0.06]. The per-ticker p here is in-sample and overlaps the period the signal was built on. On 11-02 the backtester also found DHR's STATE exit significantly negative vs SPY (0/5).
- Timeouts are scored by the sign of P&L. Realized mean R (fractional timeouts, gap fills) is lower: ANF +0.34, BIO +0.33, DHR +0.24, GME +0.01, MRK -0.01, MDT -0.14, TOST -0.24.
- The scan stops differ from 2xATR: BIO, ANF, DHR and MRK scan stops are 2.4-2.7 ATR (wider, so smaller size per $ risk and a lower 2R hit rate), and TOST, GME and MDT are 1.45-1.8 ATR (tighter, more stop-outs). The p values above are only valid for the 2xATR stop/target. I did not re-run them at the scan stops.
- Book correlation uses the 11-12 stock legs. GRPN is 52.6% of equity, so the book factor is mostly GRPN + INTC. Any new long adds to a book already at 1.7x equity in stock.

## Verdict input
Ranking: 1) ANF (half), 2) BIO (fails setup), 3) DHR. Nothing clears the bar (Holm < .05 vs 1/3 and EV CI lower bound > 0).
- Lean: NO TRADE.
- If the chair forces one: **DHR at the cap**, 21 sh, entry 232.16, stop 219.26, target 257.96, $271 risk (0.23% of equity). It has a valid setup, the fewest gapped stops (4/42), no event until session 50, and EV +0.33R [+0.02,+0.66] (gap-adj +0.32R). The downsides are a flat-to-falling SMA200 (no historical penalty for DHR), the 4th look, and a 0.41 book correlation.
- ANF has the best gap-adjusted point EV and the cleanest trend (SMA200 +4.7%, only 0.28 ATR stretch, book corr 0.19). But it reports in 8 sessions, and its earnings reactions gap 2+ ATR down 29% of the time. At half size (16 sh, $251) it is a coin flip on 11-24. It's the alternative if the chair prefers trend quality over event risk.
- BIO has the best raw stats, and its gap-adjusted CI lower bound is above 0. But it is below SMA50 (the exact INSW 11-02 situation), 0.71 correlated to DHR, and has the highest book correlation (0.46). Don't take both BIO and DHR.
- GME, MRK, MDT and TOST: point EV at or below about 0 after gaps. Pass.

## Predictions (score by about 2027-02-10, 60 sessions)
- ANF: P(hit 181.89 before 134.79 within 60 sessions) = .48 [.35-.61]. Earnings risk: P(11-24 reaction low <= 134.79) about .3.
- BIO: P(hit 425.08 before 343.18) = .47 [.35-.58]. Expect worse than this, because it fails close > SMA50.
- DHR: P(hit 257.96 before 219.26) = .44 [.34-.55].
- GME: P(hit 29.40 before 23.73) = .39 [.26-.54]. If stopped, expect a fill below 23.73 (gap) more often than for the other names.
- MRK: .34 [.25-.44]. MDT: .31 [.22-.43]. TOST: .26 [.13-.45]. I expect TOST to be the worst of the 7.

## Rebuttal round (2026-11-13)
Debate chair asked whether DHR holds as the forced pick or the fallback switches to ANF at half size (or none). Backtester's critiques: my n re-enters on every day the trend template is on, so the trades are correlated and the Wilson CIs too narrow; DHR went 3/12 since 2022; its WS STATE exit beat SPY 0/5. Scan desk: DHR's trigger is carried from 10-09, not fresh. Research analyst: bear, withdrawal stands below 242.80. Script `reb.py` (box `/workspace/q/d1113`), same bracket as above. "Fresh" = enter only on the first day close > SMA50 > SMA200 turns on, no re-entry while it stays on. Bootstrap = quarter-block bootstrap of 3p-1 (4,000 draws). Real R = timeouts at fractional R, stops at the gap fill.

| Ticker | Rule | 2015-21: W/n, EV [Wilson] | 2022+: W/n, EV [Wilson] | All: EV [Wilson] / [block boot] | Real R all / 22+ |
|---|---|---|---|---|---|
| DHR | every day | 30/64, +0.41 [+0.06,+0.77] | 5/15, 0.00 [-0.54,+0.75] | +0.33 [+0.02,+0.66] / [-0.02,+0.70] | +0.24 / -0.14 |
| DHR | fresh | 15/34, +0.32 [-0.13,+0.82] | 4/12, 0.00 [-0.59,+0.83] | +0.24 [-0.15,+0.67] / [-0.22,+0.72] | +0.17 / -0.14 |
| ANF | every day | 12/26, +0.38 [-0.14,+0.94] | 13/26, +0.50 [-0.04,+1.04] | +0.44 [+0.05,+0.84] / [0.00,+0.86] | +0.34 / +0.45 |
| ANF | fresh | 5/12, +0.25 [-0.42,+1.04] | 2/9, -0.33 [-0.81,+0.64] | 0.00 [-0.48,+0.64] / [-0.56,+0.63] | -0.15 / -0.49 |
| BIO | every day | 29/60, +0.45 [+0.09,+0.82] | 4/11, +0.09 [-0.55,+0.94] | +0.39 [+0.06,+0.74] / [+0.08,+0.71] | +0.33 / -0.06 |
| BIO | fresh | 14/29, +0.45 [-0.06,+0.97] | 3/8, +0.12 [-0.59,+1.08] | +0.38 [-0.07,+0.85] / [-0.17,+0.97] | +0.38 / +0.12 |
| MDT | every day | 15/47, -0.04 [-0.39,+0.39] | 7/23, -0.09 [-0.53,+0.53] | -0.06 [-0.35,+0.29] / [-0.35,+0.24] | -0.14 / -0.12 |
| MDT | fresh | 8/27, -0.11 [-0.52,+0.45] | 6/17, +0.06 [-0.48,+0.76] | -0.05 [-0.40,+0.40] / [-0.43,+0.42] | -0.14 / +0.03 |

Findings:
- Backtester is right that the every-day rule overstates precision. Under the block bootstrap no name's full-sample EV CI clears 0 except BIO (+0.08), which fails close > SMA50. Under fresh starts none clears.
- DHR's edge is all pre-2022. Since 2022 it is EV 0.00R under both rules (real R -0.14). My count is 5/15 vs backtester's 3/12 (different entry and adjustment), but it's the same conclusion. Combined with the STATE 0/5 vs SPY and this being the 4th look, DHR no longer holds as the forced pick.
- ANF's edge exists only under the every-day rule (2022+ 13/26, +0.50R, real +0.45R). Fresh starts are 0.00R overall and 2/9 since 2022. Its current setup is not fresh, so the every-day population (which includes deep-in-trend entries) is the closer reference, but n is small and earnings are 11-24 (29% of past reports opened >= 2 ATR down).
- Current setups (daily template): DHR has been on since 2026-09-14, session 44 at the 11-12 close (after 157 sessions off). It's carried, consistent with the scan desk's 10-09 WS trigger. ANF has been on since 2026-08-10, session 68 (after 81 off). It's carried and later than DHR. MDT has been on since 10-12, session 24. BIO is off (below SMA50). My 11-11 pooled late-entry test (31-60 sessions in: +0.24R [+0.14,+0.35]) says late is not by itself disqualifying, but neither name is fresh.

Revised call: NO TRADE, and fallback = none. If the chair insists on a name, ANF at half size (16 sh, $251) over DHR, because DHR's post-2022 record is zero edge under every definition.

event-definitions.md (backtester's proposal; not edited): I accept onset events, IS/OOS split, block bootstrap, simple ATR, fractional-R timeouts and scripts on disk. Pushback:
1. The primary outcome should match Sam's objective: the Sortino of a long-only, cash-0% 20-trading-day scale-out book (half off at 2R, the rest trailed). Report that per event (mean R, downside deviation, Sortino) alongside excess vs SPY, not below it. Excess vs SPY penalizes beta the book is meant to hold.
2. The "running/late = not scored" rule drops exactly the population the desk trades (DHR s44, ANF s68). Score late entries as a labeled stratum (sessions since onset: 1-14 / 15-30 / 31-60 / 60+) instead of excluding them.
3. 0.34% round-trip cost: fine as a conservative default for small caps, high for $5k positions in mega-caps. State it in R too (0.34% is about 0.06R on DHR's 5.6% stop distance), or scale it by spread/ADV.
4. Onset needs a stated minimum off period (onset1 vs onset5 change n materially), and the shared rule should name which one is primary.

## WMG bear (2026-11-13)
Debate chair asked for a WMG debate (Sam's request); quant has the BEAR side. WMG is a provisional trend_breakout/"both" hit from scan job 85de6a1465, and it failed the completed-bar check (11-12 close 31.67 < 11-11 high 31.92). Altman z 1.06 (given; fundamentals are research analyst's). Script `wmg.py` (box `/workspace/q/d1113`), yfinance adjusted through the 11-12 close. **WMG history starts 2020-06-03 (IPO)**, so the SMA200 is valid only from about 2021-03 and the "2015-21" bucket is really 2021 only.

Model at 31.67: ATR14 0.879 (2.77%). Stop 29.91, target 35.18 (2R). Cap 157 sh vs 659 at 1% of $115,963.85, so the cap binds. **Earnings 2026-11-19 08:00 ET = session 5, so HALF size: 78 sh, $137 risk** (full cap would be $276). Setup: close > SMA50 29.37 > SMA200 28.41. The template has been on since 10-26 (session 14), so this is not a fresh start. Stretch +7.8% / **+2.62 ATR** above the 50-day. SMA200 is flat (+0.48% over 20 sessions, +0.06% over 60).

| Event (bracket 2xATR / 2R / 60 sessions) | W/n | p | EV R [Wilson] | EV [quarter-block bootstrap] | Real R | Binomial vs 1/3 |
|---|---|---|---|---|---|---|
| Template every day, all (2021+) | 5/26 | .19 | -0.42 [-0.74,+0.14] | [-1.00,+0.18] | -0.39 | greater .96 / less .09 |
| Template every day, 2021 only | 3/6 | .50 | +0.50 [-0.44,+1.44] | n/a | +0.65 | .32 |
| Template every day, 2022+ | 2/20 | .10 | -0.70 [-0.92,-0.10] | [-1.00,-0.43] | -0.71 | **less .018** |
| Template fresh, all | 2/19 | .11 | -0.68 [-0.91,-0.06] | [-1.00,-0.28] | -0.65 | less .024 |
| Template fresh, 2022+ | 1/16 | .06 | -0.81 [-0.97,-0.15] | [-1.00,-0.50] | -0.82 | less .014 |
| 20d-high breakout (close > prior 20d high, SMA50 > SMA200), next-open entry | 3/15 | .20 | -0.40 [-0.79,+0.36] | [-0.82,+0.12] | -0.50 | greater .92 |
| ... breakout HELD (next close > level), next-open entry (lookahead) | 3/9 | .33 | 0.00 [-0.64,+0.94] | [-0.73,+0.88] | -0.02 | .62 |
| ... breakout FAILED (next close <= level) | 1/11 | .09 | -0.73 [-0.95,+0.13] | [-1.00,-0.31] | -0.85 | greater .99 |
| Enter at the confirming 20d-breakout close | 3/14 | .21 | -0.36 [-0.77,+0.43] | [-1.00,+0.20] | -0.38 | .90 |
| Poke above 20d high intraday, close back below (today's shape), entry at close | 2/17 | .12 | -0.65 [-0.90,+0.03] | [-1.00,-0.25] | -0.77 | .99 |

The repo's trend_breakout is the live Stage-2 signal score (strategy_plugins.py: `existing_signal_score`); it has no simple standalone rule, so the 20-day-high breakout is my proxy.

Gap risk: template stops 20, 2 gapped through -1R, worst -1.12R, avg loss 1.01R. Gap-adj EV -0.43R. Earnings reactions (25 reports since 2020): open <= -2 ATR 20%, intraday low <= -2 ATR 44%, mean |open gap| 1.28 ATR. The stop is 2 ATR away, so about 2 in 5 earnings sessions have touched a 2xATR stop from the prior close.

Distress proxies (price-based): 1-year max drawdown -28.3%. Close is 9.4% below the 52-week high (34.97). 20-day realized vol 29.5% (42nd percentile of its own history, so not elevated). 60-day beta 0.40, corr SPY 0.20, corr book 0.04 (GRPN 0.19). 20d ADV $62.4M; position 0.008% of ADV.

Breakout levels: 31.92 is only the 11-11 (prior-day) high. The prior 20-day high is **33.17 (11-05)**, so a close above 31.92 is a prior-day-high break, not a 20-day breakout. At 31.93: stop 30.17, target 35.44, still half size (78 sh, $137) for 11-19 earnings. On WMG's history even the "breakout held" case is only break-even (3/9, EV 0.00R, n tiny, and the conditioning uses the next close).

Bear verdict: PASS. WMG's own trend-template record since 2022 is significantly BELOW break-even (2/20, binomial less p .018), the failed-breakout shape is 1/11 to 2/17, and earnings land in session 5 with a 44% chance of a 2-ATR intraday move against. The one bull-side number is diversification (book corr 0.04, beta 0.40).
- Prediction (score by about 2027-02-10): WMG does not reach 35.18 before 29.91 within 60 sessions. P(target first) = .19 [.09-.38] (WMG template every-day rate, all 26 trades).
