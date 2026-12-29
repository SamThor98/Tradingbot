---
source: n/a (quant agent analysis; debate chair entries 2026-12-03, scan job 3264ea59b4, values at the 2026-12-02 close; yfinance adjusted daily OHLCV through 2026-12-02, unadjusted SPY for the regime check, yfinance earnings dates; box scripts /workspace/q/d1203/run.py, tab.py, res.json)
created: 2026-12-03
updated: 2026-12-03
tags: [quant, debate, bear, predictions, MCK, COST, COKE, HAE, FDS, weekly-swing, trend-breakout, excess-vs-spy, multiple-testing, stop-gap, earnings, regime]
---

# Quant debate log 2026-12-03 (BEAR side)

> Five longs at the 12-02 close: WS MCK / COST / COKE and TB HAE / FDS (OPCH dropped, cash deal). **No name clears the long bar** (excess-vs-SPY bootstrap lower bound > 0 on T20 and 60 sessions). MCK is the only name whose absolute bracket survives selection (binomial Holm(5) .034). Its T20 excess LB is -0.43% and its 60-session excess LB is -1.73%, and the current run's own onset trade (11-02) already hit 2R on 11-05. **Verdict: NO TRADE.** Forced: MCK quarter, 1 sh, $48 risk, conviction 2/5. SPY's completed 12-02 close is above SMA200 on both bases (738.86 vs 734.17 unadjusted, 731.88 adjusted), so the regime gate is open and there is no regime haircut.

Same model and code as [[quant-debate-2026-12-02]] (rebuttal section) and [[quant-debate-2026-12-01]]. The bars are the ones agreed on 12-02 (workstream rule: for WS calls, use only the matched weekly WS fresh-start sample; daily close>SMA50>SMA200 template counts are invalid).
- **Model:** ATR14 = simple 14-day mean of true range at the 12-02 close. Stop = entry - 2 x ATR14, target = entry + 4 x ATR14 (2R), 60-session max hold. A "win" is target first, or a positive close at 60 sessions (EV = 3p - 1). Gap-adjusted EV = 2p - (1-p) x mean realised stop loss in R.
- **WS sample (MCK/COST/COKE):** weekly_swing fresh onsets (W-FRI close > SMA10w > SMA30w, SMA30w rising over 8 weeks, close >= 0.85 x 52-week high; first week on), entry at the next open after the Friday. 2022+ is the decision sample; 2015-21 and the pool are shown separately. The age bucket is sessions from the onset entry to a 12-03 entry.
- **TB sample (HAE/FDS):** the harness trend_breakout core from [[bt-2026-10-22-trend-breakout-vs-weekly-swing]] and [[bt-2026-11-13-wmg-tb]]: Stage 2 (close > SMA50 > SMA150 > SMA200, SMA200 up over 19 days, close >= 0.85 x 52-week high) AND 4-day volume dry-up (each of the last 4 volumes < 50-day average). Fresh onsets, entry at the next open. Small n (3-14) is a size tilt only.
- **Excess vs SPY:** stock return from the entry open minus SPY over the same window: T20 = 20th-session close; 60 = 60th-session close. 95% bounds are a quarter-block bootstrap (4,000 draws; week-block bootstrap in res.json).
- **Multiplicity:** Holm across the 5-name slate; Sidak best-of-5 for "pick the top name". Binomial p is one-sided vs 1/3.
- **Sizing:** shares = min($5k / entry, 0.5% x $88,003 / (2 x ATR)); halve for earnings within the first 10 sessions; halve again for an adverse regime (not adverse today).
- **Entry ref** is the 12-02 close. At a 12-03 or 12-04 open, keep the same distances: stop = open - 2 x ATR, target = open + 4 x ATR.

## Per-name table (2022+ matched sample unless stated)
| Ticker (arm) | Close 12-02 / ATR14 | 2xATR stop / 2R target | Scan stop (ATR, x 2ATR) | Onset, age at 12-03 entry (bucket) | 2022+ matched W/n, p [Wilson] | EV [Wilson EV] / quarter-block [LB,UB], P>0 | Gap-adj EV [CI] | T20 excess vs SPY % mean, beat, Q-block [LB,UB] | 60-session excess % mean, beat, Q-block [LB,UB] | 2015-21 W/n, EV, T20x | Pooled 2015-26 W/n, EV [Q LB] | Binom p vs 1/3 / Holm(5) | Stops gapped / worst R; gap-thru-stop in 8 sess | Earnings (session from 12-03 / 12-04) | Shares full / sized ($ risk) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| MCK (WS) | 1055.26 / 23.84 | 1007.57 / 1150.64 | 995.11 (2.52, 1.26x) | wk onset 2026-10-30 (entry 2026-11-02), 23 sess (15-30) | 13/21, .619 [0.41, 0.79] | +0.86 [+0.23, +1.38] / [+0.20, +1.55], 0.994 | +0.86 [+0.23, +1.38] | +3.28, 15/21, [-0.43, +7.13] | +3.79, 14/20, [-1.73, +9.65] | 6/25, -0.28, -1.62% | 19/46, +0.24 [-0.19] | 0.0068 / 0.034 | 0/7, -1.0; 0.000 | 2027-02-03 (43 / 42) | 4 / 4 ($191) |
| COST (WS) | 1090.29 / 16.68 | 1056.93 / 1157.01 | 1035.78 (3.27, 1.63x) | wk onset 2026-11-20 (entry 2026-11-23), 8 sess (1-14) | 7/16, .438 [0.23, 0.67] | +0.31 [-0.31, +1.00] / [-0.37, +1.08], 0.770 | +0.31 [-0.31, +1.00] | +0.91, 11/16, [-2.21, +4.17] | -2.41, 8/16, [-9.08, +4.71] | 16/25, +0.92, +0.72% | 23/41, +0.68 [+0.19] | 0.2626 / 1.000 | 1/8, -1.06; 0.375 | 2026-12-10 (7 / 6) | 4 / 2 ($67) |
| COKE (WS) | 220.32 / 8.81 | 202.7 / 255.55 | 200.49 (2.25, 1.13x) | wk onset 2026-11-27 (entry 2026-11-30), 4 sess (1-14) | 6/19, .316 [0.15, 0.54] | -0.05 [-0.54, +0.62] / [-0.64, +0.80], 0.418 | -0.05 [-0.54, +0.62] | +1.68, 9/19, [-4.66, +9.53] | +2.50, 11/17, [-5.33, +11.32] | 11/17, +0.94, +3.50% | 17/36, +0.42 [-0.15] | 0.6481 / 1.000 | 0/13, -1.0; 0.316 | 2027-02-17 (51 / 50) | 22 / 22 ($388) |
| HAE (TB) | 124.72 / 3.53 | 117.66 / 138.83 | 115.86 (2.51, 1.26x) | TB onset 2026-11-23, 8 sess (1-14); Stage 2 since 2026-09-23 | 7/18, .389 [0.20, 0.61] | +0.17 [-0.39, +0.84] / [-0.42, +1.14], 0.643 | +0.17 [-0.39, +0.84] | +1.31, 11/18, [-2.81, +5.56] | -0.72, 7/17, [-6.49, +8.95] | 19/41, +0.39, +1.26% | 26/59, +0.32 [-0.12] | 0.3915 / 1.000 | 0/10, -1.0; 0.111 | 2027-02-04 (43 / 42) | 40 / 40 ($282) |
| FDS (TB) | 329.48 / 8.56 | 312.35 / 363.73 | 308.06 (2.5, 1.25x) | TB onset 2026-11-16, 13 sess (1-14); Stage 2 since 2026-10-22 | 1/7, .143 [0.03, 0.51] | -0.57 [-0.92, +0.54] / [-1.00, +0.50], 0.146 | -0.60 [-0.95, +0.53] | -4.15, 0/7, [-5.66, -3.48] | -9.79, 0/7, [-13.14, -3.03] | 13/38, +0.03, +0.55% | 14/45, -0.07 [-0.49] | 0.9415 / 1.000 | 2/6, -1.1; 0.286 | 2026-12-17 (11 / 10) | 15 / 15 ($257) |

Closes match the chair's (MCK 1055.26, COST 1090.29, COKE 220.32, HAE 124.72, FDS 329.48). Every scan stop is wider than the 2 x ATR stop (1.13x-1.63x). Using the scan stop as risk would move the 2R target further out and lower p.

Context:
- Extension vs SMA50: MCK 2.40 ATR, COST **6.12 ATR**, COKE 1.84, HAE 2.15, FDS 2.61.
- Distance from the 52-week high: MCK 94.2% (high 1120.52, the 11-05 earnings spike), COST 99.0%, COKE 98.8%, HAE 94.5%, FDS 95.0%.
- Open trades: COST (11-23 onset), COKE (11-30) and HAE (11-17, 11-24) each have 1-2 open onset trades from the current run, excluded from the counts. FDS has 2.

**Pools (2022+, 46 names in the cached universe, same code):**
- WS fresh: 213/558, p .382, EV +0.15 [Q-block -0.04, +0.32]. T20 excess +0.10% [-1.00, +1.27]; 60-session excess -1.43% [-3.68, +1.12]. 2015-21: 348/846, EV +0.23 [+0.10, +0.36].
- WS by age bucket, 2022+: 1-14 sessions, EV +0.12 [-0.03, +0.28], T20 excess -0.67% [-1.75, +0.41]. 15-30 sessions, 311/846, EV +0.10 [-0.05, +0.25], T20 excess -0.05% [-1.06, +0.98].
- TB fresh: 374/968, p .386, EV +0.16 [+0.01, +0.28]. T20 excess -0.27% [-0.99, +0.46]; 60-session excess -0.25% [-2.59, +2.19]. Confirmed close only: 143/361, EV +0.19 [-0.03, +0.38]. For reference, the backtester's 1,479-name TB pool OOS T20 vs SPY is -0.42% [-0.82, -0.03].

**Multiplicity across the 5 (2022+):**

| | MCK | COST | COKE | HAE | FDS |
|---|---|---|---|---|---|
| Binomial vs 1/3, raw / Holm | .0068 / **.034** | .263 / 1 | .648 / 1 | .392 / 1 | .942 / 1 |
| Abs EV bootstrap 1-P(>0), raw / Holm | .006 / .030 | .23 / .92 | .58 / 1 | .36 / 1 | .85 / 1 |
| T20 excess 1-P(>0), raw / Holm | .040 / **.20** | .28 / .95 | .31 / .95 | .24 / .95 | 1 / 1 |
| 60-session excess, raw / Holm | .091 / .455 | .74 / 1 | .27 / 1 | .58 / 1 | 1 / 1 |

Best-of-5 (Sidak): binomial .034; T20 excess .185. MCK's raw .0068 does not survive the book gate's deflation at 333+ trials.

**Earnings:**
- **COST** 12-10 reports after the close, so the reaction is 12-11: session 7 from a 12-03 entry, session 6 from 12-04. **HALF**.
- **FDS** 12-17 reports before the open, so the reaction is 12-17 itself.
  - 12-03 entry: session 11. Outside the first 10, so full size, but it is inside the hold.
  - 12-04 entry: session 10. **Inside, so HALF (7 sh, $120).**
- MCK (02-03 after close; reaction 02-04, session 43), HAE (02-04, session 43) and COKE (02-17 per yfinance, session 51) all report inside the 60-session hold. None of them falls in the first 10 sessions.

**Gap-through-stop:**
- Stops filled worse than -1R (2022+): MCK 0/7, COST 1/8 (worst -1.06), COKE 0/13, HAE 0/10, FDS 2/6 (worst -1.10).
- FDS all years: 6/31, worst -3.01R.
- Share of trades with any open at or below the stop level within the first 8 sessions (12-02 definition; counted whether or not the stop already triggered): MCK .000, COST .375, COKE .316, HAE .111, FDS .286.
- Gap-adjusted EV is therefore about equal to EV everywhere except FDS (-0.60).

## SPY regime check (completed 12-02 bar)
- Unadjusted close 738.86 vs SMA200 734.17: **above by +0.64%**. This is the basis the scanner gate uses (Schwab daily first). It is the 2nd straight close above (11-30 was 732.92 < 733.60).
- Adjusted close 738.86 vs SMA200 731.88: above by +0.95%.
- Unadjusted SMA50 is 755.25, so SPY is still below its SMA50.
- `SCAN_ALLOW_BEAR_REGIME=false` does not block, and there is no adverse-regime halving.

## Bear case (numbers only)
**MCK (the best name on every metric; the bull case rests on it):**
1. **It fails the agreed long bar on excess.**
   - T20 excess +3.28%, LB **-0.43%**; 60-session excess +3.79%, LB **-1.73%**.
   - Holm(5) on T20 excess is .20; best-of-5 is .185.
   - Only the absolute bracket clears (13/21, Holm .034). That is the "beta in a rising market" claim retracted on 12-02.
2. **The sample is a selected regime slice.** 2015-21 is 6/25, EV -0.28, T20 excess -1.62%. The pooled 2015-26 result is 19/46, EV +0.24, Q-block LB **-0.19**. The 2022+ edge sits inside an all-years result that does not clear zero.
3. **This is not a fresh start.** The weekly onset was 10-30, with entry 11-02, and that trade **already hit 2R on 11-05** (1083.95, on the 11-04 earnings gap). It is counted in the 13/21. A 12-03 entry is 23 sessions in, bucket 15-30:
   - MCK's own 2022+ late entries in this bucket: 16/30, EV +0.60, LB **-0.18**; 60-session excess -0.73% [-11.1, +8.5].
   - Pool 15-30 bucket: p .368, EV +0.10 [-0.05, +0.25], T20 excess -0.05%.
4. **Price is drifting down from the spike.** It is 5.8% below the 11-05 high of 1120.52 and has not exceeded the 11-16 high of 1117.03 since. It closed 1044.68 on 12-01, below the 11-23 low. The 2R target of 1150.64 is 2.7% above the 52-week high.
5. **Shrinkage.** With k=10 toward the WS pool (p_tgt .351), P(target first) is .53, not .62. Using EV = 3p - 1 with the win rate shrunk the same way (p .543), EV is about +0.63, but the excess-vs-SPY expectation is not shown to be > 0.

**COST (second by absolute EV among the WS names):**
1. 2022+ is 7/16, EV +0.31 [Q-block -0.37, +1.08]. Binomial p .263, Holm 1.
2. 60-session excess is **-2.41%** (8/16 beat) [-9.08, +4.71], and the T20 excess LB is -2.21%.
3. 2015-21 was 16/25 (EV +0.92). The rule has decayed: 2022+ is down 0.61 EV.
4. Price is extended **6.12 ATR above SMA50**, at 99.0% of the 52-week high.
5. 6 of 16 2022+ onsets (.375) were stopped within 8 sessions (MCK .143).
6. Earnings 12-10 fall in session 7, so it is HALF size: 2 sh, $67.
7. Its own 1-14 bucket 2022+ (late entries) is 19/40, LB -0.19, 60-session excess -2.28%.

**HAE (best TB name):** 7/18, EV +0.17 [-0.42, +1.14], binomial p .39. T20 excess +1.31% (LB -2.81); 60-session excess -0.72%. It is in the middle of the TB pool (EV +0.16), not above it. **FDS:** 1/7 (size tilt only), 0/7 beat SPY at T20 (-4.15%, whole bootstrap range < 0) and at 60 sessions (-9.79%), plus earnings 12-17 in session 10 or 11. It is the weakest name.

## Verdict and forced ticket
**NO TRADE.** No name has an excess-vs-SPY lower bound > 0. MCK's only surviving test is the absolute bracket, and that test is selected in time (2015-21 negative) and stale in this run (the onset trade already paid).

Forced (if the chair requires a name): **MCK, QUARTER: 1 share**.
- Entry ref 1055.26 (12-02 close; use the 12-03 open with the same distances).
- Stop **1007.57** (2 x ATR 23.84 = 47.69).
- Target **1150.64**.
- **$48 risk**.
- Conviction **2/5**.

Full size would be 4 sh ($191; the $5k cap binds). The scan stop of 995.11 is 2.52 ATR. Do not go above 1 sh unless the excess LB is waived. No other name merits a forced slot. If a TB name is required, take HAE at quarter: 10 sh, stop 117.66, target 138.83, $71.

## Predictions (P(+2R target before the 2 x ATR stop within 60 sessions), entry 12-03; score by about 2027-03-02)
Computed as the 2022+ matched target-first rate shrunk with k=10 toward its pool (WS .351, TB .356):

| MCK | COST | COKE | HAE | FDS |
|---|---|---|---|---|
| .53 | .37 | .33 | .38 | .27 |

Related: [[quant-debate-2026-12-02]], [[quant-debate-2026-12-01]], [[bt-2026-11-13-wmg-tb]], [[bt-2026-10-22-trend-breakout-vs-weekly-swing]].

## Rebuttal round (2026-12-03)
Research asked for a forced MCK HALF (2 sh, about $120 to the 995.11 scan stop, conviction 3/5), citing FY28 revisions 15 up / 0 down, a CAH-specific CFO comment, the $3.0B term loan pre-funding OPCH, and shutdown odds down from 26.4% to 15.8%. The backtester said NO TRADE 4/5 (MCK T20 +1.69 shrunk, LB -0.22, Holm .63; STATE -0.39; 15-30 bucket STATE -2.79 [-5.94, -1.42]). Scripts `stop.py` (output `stop.json`) and `q23.py` (`q23.json`) in `/workspace/q/d1203/`, same code and samples as the first section. **Revised call: still NO TRADE. If forced: MCK QUARTER, 1 sh, with the scan stop 995.11 (concession on the stop, not on the size). Conviction 2/5.**

**1. Stop choice: the scan stop is the better stop on the numbers (concession).**
Re-ran the 2R / 60-session rule on identical entries with a stop of 2.00 x ATR (47.69 pts, stop 1007.57, target 1150.64) vs 2.52 x ATR (60.15 pts, the scan stop 995.11, target 1175.56). For the pool, the 2.52 x ATR multiple is applied to every name. Samples: weekly WS 2022+; "15-30" is the late weekly rows whose sessions-since-onset fall in 15-30 (MCK: 30 rows from 10 independent runs).

| Sample | Stop | W/n, p [Wilson] | EV (R) | EV (% per trade) | Stopped | Stopped in first 8 sessions | Gap-through (filled worse than -1R / stops) |
|---|---|---|---|---|---|---|---|
| MCK fresh 2022+ | 2.00 ATR | 13/21, .619 [.41, .79] | +0.86 | +3.71 | 33% | 14.3% | 0/7 |
| | 2.52 ATR | 15/21, .714 [.50, .86] | +1.14 | +6.14 | 24% | 4.8% | 1/5 |
| MCK 15-30 bucket 2022+ | 2.00 ATR | 16/30, .533 [.36, .70] | +0.60 | +2.47 | 47% | 23.3% | 0/14 |
| | 2.52 ATR | 20/30, .667 [.49, .81] | +1.00 | +4.52 | 33% | 10.0% | 0/10 |
| WS pool fresh 2022+ | 2.00 ATR | 213/558, .382 [.34, .42] | +0.15 | +0.50 | 60% | 25.8% | 45/335 |
| | 2.52 ATR | 226/552, .409 [.37, .45] | +0.23 | +0.67 | 56% | 17.6% | 46/308 |
| WS pool 15-30 bucket 2022+ | 2.00 ATR | 311/846, .368 [.34, .40] | +0.10 | +0.53 | 63% | 29.0% | 69/532 |
| | 2.52 ATR | 353/842, .419 [.39, .45] | +0.26 | +1.31 | 56% | 18.8% | 70/472 |

Paired difference (scan stop minus 2 x ATR, same entries, quarter-block 95% [LB, UB]), realised R | % return:
- MCK fresh: +0.24R [-0.30, +0.75] | +2.43% [+0.20, +4.96].
- MCK 15-30: +0.25R [-0.06, +0.64] | +2.05% [+0.24, +4.41].
- Pool fresh: +0.03R [-0.04, +0.10] | +0.21% [-0.33, +0.78].
- Pool 15-30: **+0.11R [+0.04, +0.17] | +0.76% [+0.30, +1.20].**

Sizing, rule min($5k / 1055.26, 0.5% x $88,003 / distance). The $5k cap binds at 4 sh for both stops (the risk cap alone would allow 9 sh at 47.69 and 7 sh at 60.15).
- **2.00 ATR:** quarter 1 sh = $47.7 risk, half 2 sh = $95.4, full 4 sh = $190.8.
- **2.52 ATR (scan):** quarter 1 sh = $60.2, half 2 sh = $120.3, full 4 sh = $240.6.

Per $ risked (EV in R, equivalently % return per % of stop distance), the scan stop is higher on all four samples (MCK fresh 1.16 vs 0.88, MCK 15-30 0.87 vs 0.60, pool 0.10 vs 0.10 fresh, 0.21 vs 0.11 in the 15-30 bucket). It also has fewer early stop-outs. The gap-through rate is about the same (13-15% of stops in the pool). The paired gain is significant only in the pool 15-30 bucket, the bucket MCK is in. It is small elsewhere. Two stops were compared on the same data and neither was pre-registered, so treat it as "not worse and probably better", not as an edge.
- **Headroom:** the target at 1175.56 is 4.91% above the 52-week high of 1120.52 (the 2 x ATR target is 2.69% above). Pool trades 2022+ by target vs trailing-252-day high, P(target first): 2 x ATR stop: <= 0%: .403 (n=313), 0-3%: .361 (599), 3-6%: .376 (1,082), > 6%: .322 (1,214). Scan multiple: .362 (138), .388 (291), .353 (802), .324 (1,951). There is no monotone penalty at 3-6%, so headroom does not argue against the wider stop.

**2. Revisions and shutdown odds: neither can lift the excess lower bound; what they would have to be worth.**
- A bootstrap bound is a property of the 21 trades; news cannot change it. News can only enter as a prior on MCK's true excess return.
- MCK weekly WS 2022+: T20 excess +3.28% (SE about 1.9 from the quarter-block interval; LB -0.43), 60-session +3.79% (SE about 2.9; LB -1.73). Backtester's T20 LB is -0.22. The sampling shortfall is small (0.4-1.9 pts, 0.3-0.7 SE), but closing it needs a prior, not a bit more data.
- Normal-normal posterior, prior mean m0 with sd tau, WS pool T20 +0.10% as the baseline. The prior mean needed for the posterior 95% LB to exceed 0, quarter-block SE:

| Horizon | tau 1% | tau 2% | tau 3% |
|---|---|---|---|
| T20: required prior mean (posterior mean, P(excess > 0) at pool prior) | +1.33% (0.77, .81) | +2.13% (1.75, .90) | +2.95% (2.35, .93) |
| 60 sessions: required prior mean (posterior mean, P > 0) | +1.63% (0.49, .70) | +2.97% (1.29, .78) | +4.41% (2.00, .83) |

  A revision tilt would have to be worth +1.3% to +3.0% of T20 excess (+1.6% to +4.4% over 60 sessions), against the pool's +0.10%. With the week-block SE (1.7) the T20 requirement is +1.2% to +1.8%.
- **Assumption, not computed from our data:** we have no revision history in the sample. I assume that a 15 up / 0 down breadth tilt is worth a few tenths of a percent to about 1% of excess over 20 sessions (published long-short revision spreads are of order 1-2% per month; the long leg versus a market index is a fraction of that). That is below the +1.2% to +3.0% needed. It also arrives after the stock rose: MCK closed +1.01% on 12-02 vs SPY -0.03%, and it is 94.2% of its 52-week high.
- **Shutdown odds:** MCK's beta to SPY is -0.21 (252 sessions), -0.03 (60), +0.01 (3 years), correlation -0.10 / -0.02 / +0.01. A macro de-risking moves the SPY leg of an excess-return bet much more than MCK, so easing shutdown odds mostly cancels in the metric the chair set. It does not move the 60-session stop-out rate.
- **Size:** the evidence for HALF would be the posterior probability of positive excess. At the pool prior it is .81-.93 on T20 and .70-.83 on 60 sessions. Risk is doubled ($120 vs $60) for a P(excess > 0) that stays below the .95 level the bar implies. Revisions do not change my size; they keep conviction at 2/5 (not 1/5).

**3. The backtester's 15-30 bucket claim: directionally confirmed, weaker in my numbers.**
- MCK's own late weekly rows in the 15-30 bucket, 2022+ (30 rows, 10 independent runs): absolute 16/30, EV +0.60R, quarter-block LB -0.16 (the first section shows -0.18). T20 excess +1.28% [-2.69, +5.85], week-block [-1.22, +3.91], 16/30 beat. The 10-run cluster mean is +1.79% with 5/9 positive.
- STATE-style exit (daily Stage 2 fails then next open, 40-session cap; mean hold 23.3 sessions, excess vs SPY, no costs): **-1.34%** [-4.01, +1.21] quarter-block, week-block [-3.07, +0.37], 13/30 beat. The sign matches the backtester's -2.79 [-5.94, -1.42], but mine is not significant. The sample differs in rows and their cost handling.
- Shrinking T20 toward the pool 15-30 mean (-0.05%) with k=10 gives +0.94 on 30 rows or +0.61 on 10 runs, vs their +0.04. Bucket vs all MCK: T20 +1.28% vs +3.28%, so the 15-30 bucket gives back most of the edge.
- Conclusion: the 15-30 age lowers T20 and turns the STATE exit negative, with wide intervals. It adds a second reason not to size above quarter.

**4. Final call.**
- **NO TRADE** (headline unchanged: no excess-vs-SPY lower bound > 0 on T20 or 60 sessions; Holm(5) on T20 excess .20; backtester's Holm .63).
- **Forced ticket: MCK QUARTER, 1 share. Entry ref 1055.26 (12-02 close; the 12-03 open with the same distances). Stop 995.11 (scan stop, 2.52 ATR). Target 1175.56. $60 risk. Conviction 2/5.** I concede the stop to research and keep the quarter size. The backtester's quarter size matches. I do not support research's HALF (2 sh, $120): the revisions and the shutdown odds are worth less than the +1.3% to +3.0% of excess needed, and the bucket evidence is negative on STATE.
- If the chair insists on a TB name: HAE quarter, 10 sh, stop 117.66, target 138.83, $71, unchanged from the first section. I have not re-run HAE or FDS in this round. On FDS, I agree 12-17 BMO is session 11 from a 12-03 entry; from a 12-04 entry it is session 10 (HALF).
- Predictions (P(+2R first within 60 sessions), score by about 2027-03-02), unchanged for the 2 x ATR stop: MCK .53, COST .37, COKE .33, HAE .38, FDS .27. If the scan stop is the one traded, MCK's 2R-target-first probability is .55 ((14 targets in 21 + 10 x .312 pool rate) / 31); score MCK against the stop actually used.
