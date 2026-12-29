---
source: n/a (quant agent analysis; debate chair entries 2026-12-04, scan job 68d9beb8df, values at the 2026-12-03 close; yfinance adjusted daily OHLCV through 2026-12-03, unadjusted SPY for the regime check, yfinance earnings dates; box scripts /workspace/q/d1204/run.py, page.py, res.json)
created: 2026-12-04
updated: 2026-12-04
tags: [quant, debate, predictions, CAKE, SWKS, UFPT, MCK, JKHY, ATR, COST, BSY, COKE, weekly-swing, scan-stop, excess-vs-spy, multiple-testing, stop-gap, earnings, regime]
---

# Quant debate log 2026-12-04

> Nine WS longs at the 12-03 close. The backtester has the bear side. **No name clears the bar** (excess-vs-SPY bootstrap lower bound > 0 on T20 or 60 sessions). MCK is again the only name whose absolute bracket survives multiplicity (scan stop: 15/21, binomial Holm(9) .0036). Its T20 excess LB is -0.37% and its 60-session LB is -1.96%. **Verdict: NO TRADE, conviction 2/5.** Forced: MCK QUARTER, 1 sh, entry ref the 12-04 open (1054.86 at the 12-03 close), stop 994.25 (scan), target 1176.08, $61 risk. SPY's 12-03 close is 739.18, above SMA200 on both bases (734.43 unadjusted, matching the chair; 732.18 adjusted).

Same code as [[quant-debate-2026-12-03]] (including its rebuttal round, where the scan stop was conceded) and [[quant-debate-2026-12-02]].
- **Model:** the scan stop is the stop. Its distance in ATR14 (simple 14-day mean of true range at 12-03) is the multiple m. History is re-run on each name at that name's own m: stop = entry - m x ATR, target = entry + 2 x m x ATR (2R), 60-session max hold. P(+2R first) counts target hits only. EV (gap-adj) = 2p - (1-p) x mean realised stop loss in R, with p = target first or a positive 60-session close (the 3p-1 convention). Realised R is the mean actual R, which counts timeouts at their real value.
- **Sample:** weekly WS fresh onsets (W-FRI close > SMA10w > SMA30w, SMA30w rising over 8 weeks, close >= 0.85 x 52-week high), entry at the next open. The 2022+ sample decides; 2015-21 and the pooled result are shown. No daily-template counts. The age is sessions from the onset entry to a 12-04 entry.
- **Thin samples:** "own bucket" is the name's late weekly rows in the same age bucket (2022+). "WS pool bucket" is the same over a 50-name cached universe, at the name's m. The shrunk P(+2R) = (targets + 10 x pool-bucket rate) / (n + 10); the shrunk EV uses the same k=10 on the win rate.
- **Excess vs SPY:** stock return from the entry open minus SPY, at the 20th and 60th session close. Quarter-block bootstrap, 4,000 draws, 95% lower bound shown. Multiplicity: Holm across the 9, and Sidak best-of-9.
- **Sizing:** shares = min($5k / close, 0.5% x $88,003 / scan-stop distance); halve for earnings in the first 10 sessions. Regime is not adverse.

## Per-name table
| # | Ticker | Close / ATR14 | Scan stop (dist, ATR) / 2R target (vs 52w high) | Weekly onset; age at 12-04 (bucket) | 2022+ fresh: targets/n, P(+2R first) [Wilson] | EV (gap-adj, 3p-1) / realised R | T20 excess % [Q LB] | 60s excess % [Q LB] | 2015-21: tgt/n, EV | Pooled: tgt/n, EV [Q LB] | Own bucket 2022+: tgt/n, EV, T20x | WS pool bucket 2022+: P(tgt), EV, T20x [LB] | Shrunk P(+2R) / EV | Binom p / Holm(9); T20x p / Holm | Stopped / first 8 sess / gap-through | Earnings (session) | Shares ($ risk) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | CAKE | 106.89 / 4.43 | 94.06 (12.83, 2.9) / 132.55 (+9.7%) | 2026-11-13; 14 (1-14) | 5/15, 0.33 [0.15, 0.58] | -0.00 / +0.07 | -0.65 [-3.72] | +5.67 [-4.67] | 4/17, +0.77 | 9/32, +0.41 [-0.16] | 11/34, +0.14, +1.90 | 0.278, +0.21, -0.81 [-1.68] | 0.31 / +0.09 | 0.5959 / 1.000; 0.632 / 1.00 | 0.53 / 0.13 / 0/8 | 2027-02-18 (s51) | 34 ($436) |
| 2 | SWKS | 81.94 / 5.15 | 72.11 (9.83, 1.91) / 101.6 (+9.0%) | 2026-11-27; 5 (1-14) | 0/13, 0.00 [0.00, 0.23] | -1.17 / -1.17 | -5.84 [-9.89] | -14.54 [-20.43] | 7/20, +0.20 | 7/33, -0.34 [-0.68] | 0/19, -1.23, -5.54 | 0.338, +0.04, -0.68 [-1.62] | 0.15 / -0.53 | 1.0000 / 1.000; 0.988 / 1.00 | 1.00 / 0.77 / 3/13 | 2027-02-03 (s41) | 44 ($432) |
| 3 | UFPT | 297.03 / 11.76 | 268.53 (28.5, 2.42) / 354.03 (+3.5%) | 2026-11-27; 5 (1-14) | 10/19, 0.53 [0.32, 0.73] | +0.74 / +0.68 | +1.75 [-6.67] | +5.72 [-10.02] | 10/25, +0.80 | 20/44, +0.77 [+0.24] | 18/44, +0.36, +0.04 | 0.309, +0.12, -0.74 [-1.64] | 0.45 / +0.53 | 0.0241 / 0.169; 0.324 / 1.00 | 0.42 / 0.21 / 0/8 | 2027-02-24 (s55) | 15 ($428) |
| 4 | MCK | 1054.86 / 24.23 | 994.25 (60.61, 2.5) / 1176.08 (+5.0%) | 2026-10-30; 24 (15-30) | 15/21, 0.71 [0.50, 0.86] | +1.12 / +1.17 | +3.28 [-0.37] | +3.79 [-1.96] | 3/25, -0.16 | 18/46, +0.43 [-0.03] | 15/30, +1.00, +1.28 | 0.343, +0.21, +0.02 [-0.83] | 0.59 / +0.85 | 0.0004 / 0.004; 0.038 / 0.34 | 0.24 / 0.05 / 1/5 | 2027-02-04 (s42) | 4 ($242) |
| 5 | JKHY | 172.65 / 5.03 | 157.56 (15.09, 3.0) / 202.83 (+6.1%) | 2026-11-20; 9 (1-14) | 2/12, 0.17 [0.05, 0.45] | -0.25 / -0.31 | -2.26 [-5.00] | -7.14 [-13.45] | 9/24, +1.00 | 11/36, +0.58 [+0.08] | 4/24, -0.12, -1.07 | 0.270, +0.23, -0.83 [-1.71] | 0.21 / -0.02 | 0.8189 / 1.000; 0.920 / 1.00 | 0.67 / 0.08 / 0/8 | 2027-02-03 (s41) | 28 ($422) |
| 6 | ATR | 142.23 / 3.02 | 133.16 (9.07, 3.0) / 160.37 (+8.3%) | 2026-11-13; 14 (1-14) | 4/12, 0.33 [0.14, 0.61] | +1.00 / +0.53 | -0.13 [-1.86] | +0.66 [-4.79] | 5/27, +0.43 | 9/39, +0.61 [+0.09] | 11/34, +0.59, -0.70 | 0.270, +0.23, -0.83 [-1.71] | 0.30 / +0.66 | 0.0188 / 0.150; 0.559 / 1.00 | 0.25 / 0.08 / 0/3 | 2027-02-05 (s43) | 35 ($317) |
| 7 | COST | 1095.26 / 17.28 | 1040.5 (54.76, 3.17) / 1204.78 (+8.8%) | 2026-11-20; 9 (1-14) | 6/16, 0.38 [0.18, 0.61] | +0.31 / +0.31 | +0.91 [-2.17] | -2.41 [-9.10] | 13/25, +1.15 | 19/41, +0.82 [+0.29] | 14/40, +0.26, +0.53 | 0.265, +0.26, -0.87 [-1.76] | 0.33 / +0.30 | 0.2626 / 1.000; 0.285 / 1.00 | 0.44 / 0.12 / 1/7 | 2026-12-11 (s6) HALF | 2 ($110) |
| 8 | BSY | 42.43 / 1.37 | 39.0 (3.43, 2.51) / 49.29 (+2.5%) | 2026-11-06; 19 (15-30) | 2/11, 0.18 [0.05, 0.48] | +0.08 / -0.12 | -2.43 [-5.64] | -10.85 [-21.32] | 0/1, -1.00 | 2/12, -0.01 [-0.77] | 5/13, +0.15, -0.79 | 0.341, +0.21, +0.02 [-0.84] | 0.26 / +0.16 | 0.5274 / 1.000; 0.898 / 1.00 | 0.64 / 0.27 / 1/7 | 2027-02-25 (s56) | 117 ($401) |
| 9 | COKE | 221.18 / 8.74 | 201.5 (19.68, 2.25) / 260.54 (+16.8%) | 2026-11-27; 5 (1-14) | 6/19, 0.32 [0.15, 0.54] | +0.10 / +0.08 | +1.68 [-4.63] | +2.50 [-5.34] | 10/17, +0.94 | 16/36, +0.50 [-0.09] | 12/41, +0.24, +0.14 | 0.315, +0.09, -0.72 [-1.67] | 0.32 / +0.11 | 0.4569 / 1.000; 0.315 / 1.00 | 0.63 / 0.37 / 0/12 | 2027-02-18 (s51) | 22 ($433) |

All closes match the chair's. Every earnings date falls inside the 60-session hold. Timing is from yfinance: AMC (after the close) reports are counted at the next session and BMO (before the open) at the same day. BSY 02-25 is 08:00 BMO; UFPT 02-23 is 16:00 AMC, so its reaction is 02-24.
- **COST:** 12-10 AMC, reaction 12-11 = session 6 (12-10 itself is session 5). Either way it is inside the first 10, so **HALF**: 2 sh, $110.
- **Earnings later in the hold:** SWKS s41, JKHY s41, MCK s42, ATR s43, CAKE s51, COKE s51, UFPT s55, BSY s56.

**Multiplicity (2022+):**
- **Binomial vs 1/3:** MCK raw .0004, Holm(9) **.0036**. UFPT .024 (Holm .17) and ATR .019 (Holm .15) fail. Best-of-9 Sidak on the binomial: .0036.
- **T20 excess:** MCK raw .038, Holm(9) .34; best-of-9 Sidak .29. Every other name has raw p >= .28.
- **60-session excess:** MCK .091, Holm .82.

**The bar:** no name has a T20 or 60-session excess LB > 0.
- MCK is closest: T20 +3.28% [LB -0.37]; 60 sessions +3.79% [LB -1.96].
- SWKS (T20 [-9.89, -0.78], 60s [-20.43, -7.76]), JKHY (60s [-13.45, -0.80]) and BSY (60s [-21.32, -1.00]) have significantly negative excess: their whole 95% interval is below 0.
- The WS pool age bucket's T20 excess is negative at every m (-0.68% to -0.87% for 1-14; +0.02% for 15-30).

**Notes by name:**
- **MCK** (consistent with 12-03):
  - Age is 24 sessions (15-30). The scan stop is 994.25 (2.50 ATR).
  - The current run's 11-02 onset trade already hit 2R, and it is in the 15/21.
  - Own 15-30 bucket: 15/30 targets, EV +1.00, T20 excess +1.28%, 60-session -0.73%.
  - 2015-21: 3/25 targets, EV -0.16. Pooled 18/46, EV +0.43, LB -0.03.
  - Shrunk P(+2R) .60 toward the 15-30 pool rate .343. On 12-03 it was .55 toward the fresh pool .312; same data, different pool.
- **UFPT** is second by absolute value: 10/19 targets, EV +0.74, LB -0.12. T20 LB -6.67, 60-session LB -10.02. Binomial Holm .17. Pooled 20/44, EV +0.77, LB +0.24. Age is 5 sessions.
- **ATR:** its 2022+ EV of +1.00 is mostly timeouts. Targets are 4/12, realised R +0.53, T20 excess -0.13%.
- **SWKS:** the scan stop is tight (1.91 ATR), and 2022+ went 0/13, all stopped, 77% within 8 sessions. Do not use it.
- **COKE:** the target is 16.8% above the 52-week high. 2022+ is 6/19 targets, EV +0.11.

## SPY regime check (completed 12-03 bar)
- Unadjusted 739.18 vs SMA200 734.43: above by +0.65%. This matches the chair and is the Schwab-first gate basis. It is the 3rd straight close above.
- Adjusted 739.18 vs SMA200 732.18: above by +0.96%.
- The gate is open, with no regime haircut.

## Verdict and forced ticket
**NO TRADE, conviction 2/5.** No excess-vs-SPY lower bound > 0. Only MCK survives multiplicity, and only on the absolute bracket. That claim is time-selected (2015-21 negative), and this run's onset trade has already paid.

Forced: **MCK QUARTER, 1 share.**
- Entry ref the 12-04 open (1054.86 at the 12-03 close).
- Stop **994.25** (open - 60.61).
- Target **1176.08** (open + 121.22).
- **$61 risk**.

Full would be 4 sh ($242; the $5k cap binds), and half 2 sh ($121). The backup forced name is UFPT quarter: 3 sh, stop 268.53, target 354.03, $86.

## Predictions (P(+2R target before the scan stop within 60 sessions), entry 12-04; score by about 2027-03-03)
Shrunk with k=10 toward the WS pool age-bucket rate at each name's m:

| CAKE | SWKS | UFPT | MCK | JKHY | ATR | COST | BSY | COKE |
|---|---|---|---|---|---|---|---|---|
| .31 | .15 | .45 | .60 | .21 | .31 | .33 | .26 | .32 |

Related: [[quant-debate-2026-12-03]], [[quant-debate-2026-12-02]], [[bt-2026-10-22-trend-breakout-vs-weekly-swing]].

## Rebuttal round (2026-12-04)
Research asked for a forced JKHY HALF (14 sh, stop 157.56, target 200.68 = 1.86R, about $211, conviction 2/5), citing low gap and earnings risk, upward FY27/28 revisions, and a P/E in the lower third of its range. It flagged SMA150 < SMA200, a -4.5% day on 12-03, ex-div 12-08, and FOMC at session 4. The backtester stayed at NO TRADE 4/5, forced MCK quarter, citing an in-sample to out-of-sample sign flip (IS T20 -1.79), a 15-30 bucket STATE of -2.79 with a CI below 0, and a WS pool that is about 0 net of costs versus SPY. Script `reb.py` (output `reb.json`) in `/workspace/q/d1204/`. **Revised call: still NO TRADE, conviction 2/5. Forced ticket unchanged: MCK QUARTER, 1 sh, stop 994.25, target 1176.08, $61 risk.** I reject JKHY.

**1. JKHY: nothing in research's ticket beats 2/12.**
Re-ran the matched weekly WS sample with the same scan stop (157.56, 3.00 ATR) and research's target of 200.68 (1.86R, not 2R).

| Sample | Targets/n, P(target first) [Wilson] | EV (realised R) [Q-block] | T20 excess % [LB] | 60-session excess % [LB] |
|---|---|---|---|---|
| 2022+ fresh | **2/12, .167 [.05, .45]** | **-0.33** [-0.85, +0.32] | -2.26 [-4.99] | **-7.14 [-13.48]** |
| 2015-21 | 10/24, .417 [.25, .61] | +0.70 [+0.19, +1.21] | +0.98 [-1.75] | +2.05 [-2.71] |
| Pooled 2015-26 | 12/36, .333 [.20, .50] | +0.35 [-0.08, +0.81] | -0.10 [-2.29] | -1.01 [-5.30] |
| Own 1-14 bucket, 2022+ | 4/24, .167 [.07, .36] | -0.22 [-0.79, +0.25] | -1.07 [-3.94] | -4.62 [-10.58] |

The closer target does not pick up a single extra 2022+ hit versus the 2R target of 202.83 (still 2/12). Wins pay 1.86R instead of 2R, so EV is worse (-0.33 vs -0.25). The 60-session excess interval is entirely below 0. 2015-21 was fine (10/24, one more hit than at 2R); the 2022+ decay is the problem. I reject HALF (14 sh, $211).

- **Gap risk:** JKHY's 2022+ gap-through is 0/8, and 8.3% were stopped in the first 8 sessions. That is low, but it is not unique (CAKE, UFPT, ATR and COKE also have 0 gap-throughs; MCK's early stop-out is 4.8%). Overnight gaps in stop units, every 2022+ session, median |gap|: COKE 0.015R, CAKE 0.018, MCK 0.026, **JKHY 0.035**, COST 0.039, UFPT 0.034, ATR 0.051, SWKS 0.060, BSY 0.061. JKHY is mid-pack, not the tightest. The 5th percentile overnight gap is -0.10R; the worst since 2022 is -0.97R (almost a full stop, once). I did not re-estimate the "typical move 49% of the stop" earnings figure.
- **Ex-div 12-08:** the last four JKHY dividends were $0.61 (before that $0.58). That is **0.040 of the $15.09 stop**, or 0.35% of the 172.65 price. Session 3 if session 1 is 12-04. Mechanical, and not material to the stop.
- **SMA150 < SMA200:** true today (152.43 vs 153.78). In JKHY's own 2022+ onsets it is grim and thin: **0/4, EV -1.0**, T20 -5.17 (all below 0), 60-session -15.8 (all below 0). In the WS 1-14 pool at this 1.86R multiple the inversion is not a penalty: 110/380, p .289, EV +0.05 versus 327/1,119, p .292, EV +0.08.
- **Prior-5-session drop <= -4%:** it never occurs in JKHY's own 2022+ fresh sample (0 of 12), so that sample cannot speak to the 12-03 -4.47% day. In the 1-14 pool it is not adverse: 21/63, p .333, EV +0.24, T20 +0.26 [LB -1.70], versus 416/1,436, p .290, EV +0.07 without the drop.
- Revisions and the P/E range are not in the sample. They would have to overturn a 60-session excess lower bound of -13.5%, which is a much larger gap than MCK's -0.4% to -2.0% shortfall, and I do not have a grounded revision prior that large.

**2. MCK: the sign flip is real; it does not change .60 or the forced pick.**
- In-sample (2015-21) vs 2022+, same scan-stop 2R rule: T20 excess **-1.62%** [LB -4.14, P(>0) .09] versus **+3.28%** [LB -0.39]; 60-session **-2.10%** [LB -6.14] versus **+3.79%** [LB -1.80]. The backtester's IS T20 of -1.79 is close to mine. The flip is why the pooled 46-trade T20 excess is only +0.62% [LB -1.57] and why I already refused to go above quarter.
- **SMA150 < SMA200 is true today** (879.47 vs 882.90, a 0.4% inversion). Research is right on the fact. It does not cut the target-first rate. MCK's own inverted 2022+ fresh sample is 1/1 (the 11-02 onset trade that already hit 2R), so it is not usable. The WS 15-30 pool on inverted bars is 60/146, p .411, EV +0.29, T20 +1.53 [LB -0.63]  - if anything, a bit better than the uninverted 264/799, p .330.
- **P(+2R first), k=10 shrink, 15/21 hits:** toward the 15-30 pool rate .343 is **.60**; toward the fresh 2022+ pool .310 is **.58**; toward 1/3 (zero EV if non-hits are -1R, the "near-zero-edge" prior) is **.59**; toward the inverted 15-30 pool .411 is **.62**. The .60 holds as a target-first rate. It is already a shrink toward a pool whose T20 excess is +0.02% [LB -0.85], which is the backtester's "shrinking toward nothing." It is not P(beat SPY).
- The 15-30 STATE result was already in the 12-03 rebuttal: **-1.34%** [-4.01, +1.21], same sign as their -2.79 [-5.94, -1.42], not significant in my numbers. That, plus the IS sign flip, is why size stays at quarter.

**3. Final call.**
- **NO TRADE, conviction 2/5.** No excess-vs-SPY lower bound > 0.
- **Forced: MCK QUARTER, 1 share.** Entry ref the 12-04 open (1054.86 at the 12-03 close). Stop **994.25**. Target **1176.08**. **$61 risk.**
- Backup unchanged: UFPT quarter, 3 sh, stop 268.53, target 354.03, $86.
- I reject research's JKHY HALF.

**Predictions** (P(target first within 60 sessions), score by about 2027-03-03), unchanged at the 2R scan-stop targets except JKHY if scored on 200.68: CAKE .31, SWKS .15, UFPT .45, MCK **.60**, JKHY **.21** (2R) / **.22** (1.86R; (2 + 10 x .292) / 22), ATR .31, COST .33, BSY .26, COKE .32.
