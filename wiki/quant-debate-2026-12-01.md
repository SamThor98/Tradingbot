---
source: n/a (quant agent analysis; debate chair entries 2026-12-01, scan job 5ceb26544f, values at the 2026-11-30 close; yfinance adjusted daily OHLCV through 2026-11-30 and yfinance earnings dates; schwab_skill/webapp/webapp.db portfolio_equity_snapshots 2026-11-17 to 2026-11-27)
created: 2026-12-01
updated: 2026-12-01
tags: [quant, debate, predictions, PAYC, GME, COR, TOST, OPCH, COKE, COST, multiple-testing, stop-gap, fresh-start, oos-split, account-check]
---

# Quant debate log 2026-12-01

> Seven WS longs at the 11-30 close. No name passes both Holm < .05 and bootstrap LB > 0 (2022+ or fresh): COKE passes Holm (.007) but not the bootstrap; COST passes the fresh bootstrap (+0.11) but Holm is .058. NO TRADE. Forced pick: COKE, 22 sh, $384 risk. GRPN is gone and stock leverage is about 1.0x; VEEV never filled.

Seven weekly_swing longs from scan job 5ceb26544f (week ending 11-27), priced at the 11-30 close. AZTA, KNTK and unconfirmed 12-01 TB bars excluded. Same model and code as [[quant-debate-2026-11-18]]. ATR14 = simple 14-day mean of true range. Stop = entry - 2 x ATR14, target = entry + 4 x ATR14 (2R), 60-session max hold. Trend template = close > SMA50 > SMA200.
- **Entry:** the 11-30 close is used as the entry proxy. 12-01 opens shown for reference (all within 1.1% of the close).
- **Every day:** p = per-ticker template win rate since 2015, non-overlapping trades. EV = 3p - 1. **Fresh:** onset after at least 5 sessions off.
- **CIs:** Wilson on p; quarter-block bootstrap of 3p-1 (4,000 draws). **Gap-adj EV** = 2p - (1-p) x avg realized stop loss in R (stops filled at min(open, stop)).
- **Holm:** one-sided binomial vs 1/3 on the every-day sample, across the 7. **Bar:** Holm < .05 AND bootstrap LB > 0 in 2022+ every-day, fresh all, or fresh 2022+.
- **Scan-stop variant:** same simulation with the stop at the scan stop's ATR multiple for that name and a 2R target on that distance.
- No orders. Scripts `dl.py`, `run.py`, `extra.py`, `page.py` (box `/workspace/q/d1201`).

## Regime
- SPY 11-30 close 732.92 vs SMA200 733.6 (unadjusted): **below by 0.09%**, which confirms the chair. On dividend-adjusted data the SMA200 is 731.27, so SPY is above it. The cross is within rounding of the adjustment method.
- 12-01 in-session (about 11:05 CT): SPY 737.88 vs 733.88, above. Not a completed bar.

## Numbers (ranked by raw binomial p)
| # | Ticker | Entry (12-01 open) | Stop / Target (2xATR) | Scan stop (ATRs; R; vs 2xATR) | Every day all: W/n, p [Wilson], EV [boot] | 2015-21 EV | 2022+: W/n, p [Wilson], EV [boot], real R | Fresh all | Fresh 2022+ | Scan-stop variant all / 22+ EV | Avg stop R (gapped/stops; worst) | Gap-adj EV [CI] | raw p / Holm | Template / on since (bucket: name W/n, EV) | Ext vs SMA50 % (ATR) | Shares / $risk | corr SPY / book | Earnings |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | COKE | 217.65 (217.52) | 200.2 / 252.56 | 196.57 (2.42; 1.21R; 3.63 lower) | 46/93, p 0.49 [0.40,0.59], EV +0.48 [+0.16,+0.78] | +0.58 | 18/40, p 0.45 [0.31,0.60], EV +0.35 [-0.25,+0.87], real +0.33 | 17/35, +0.46 [-0.03,+1.03] | 8/18, +0.33 [-0.32,+1.14] | +0.48 / +0.32 | 1.01 (2/44; -1.23) | +0.48 [+0.18,+0.78] | 0.0009 / 0.007 | yes / 2026-11-23 (s5; 1-14: 29/52, +0.67) | +7.21% (+1.68) | 22 / $384 | -0.06 / 0.03 | 2027-02-17 (s53) |
| 2 | COST | 1079.73 (1076.0) | 1045.18 / 1148.82 | 1025.74 (3.13; 1.56R; 19.44 lower) | 47/105, p 0.45 [0.36,0.54], EV +0.34 [+0.08,+0.61] | +0.36 | 17/39, p 0.44 [0.29,0.59], EV +0.31 [-0.09,+0.65], real +0.28 | 19/36, +0.58 [+0.11,+1.06] | 8/15, +0.60 [+0.00,+1.20] | +0.45 / +0.43 | 1.07 (9/56; -2.4) | +0.30 [+0.02,+0.60] | 0.0097 / 0.058 | yes / 2026-11-18 (s8; 1-14: 29/56, +0.55) | +10.19% (+5.78) | 2 / $69 (HALF of 4 / $138) | -0.11 / -0.10 | 2026-12-10 (s8; **HALF**) |
| 3 | COR | 348.85 (349.26) | 332.73 / 381.09 | 328.87 (2.48; 1.24R; 3.86 lower) | 35/80, p 0.44 [0.33,0.55], EV +0.31 [-0.05,+0.68] | +0.15 | 20/41, p 0.49 [0.34,0.64], EV +0.46 [-0.05,+0.92], real +0.44 | 14/36, +0.17 [-0.27,+0.62] | 6/15, +0.20 [-0.44,+0.88] | +0.35 / +0.58 | 1.02 (4/44; -1.36) | +0.30 [-0.01,+0.63] | 0.0335 / 0.167 | yes / 2026-10-08 (s37; 31-60: 6/10, +0.80) | +5.03% (+2.07) | 14 / $226 | 0.33 / 0.28 | 2027-02-03 (s44) |
| 4 | PAYC | 239.51 (238.47) | 223.13 / 272.27 | 215.19 (2.97; 1.48R; 7.94 lower) | 31/74, p 0.42 [0.31,0.53], EV +0.26 [-0.10,+0.59] | +0.40 | 2/12, p 0.17 [0.05,0.45], EV -0.50 [-1.00,+0.15], real -0.52 | 11/29, +0.14 [-0.36,+0.71] | 1/8, -0.62 [-1.00,+0.29] | +0.24 / -0.40 | 1.05 (7/43; -2.54) | +0.23 [-0.09,+0.58] | 0.0769 / 0.307 | **NO** (close < SMA50) | -1.34% (-0.40) | 20 / $328 | 0.15 / 0.21 | 2027-02-10 (s49) |
| 5 | GME | 25.57 (25.74) | 23.65 / 29.41 | 23.44 (2.22; 1.11R; 0.21 lower) | 16/41, p 0.39 [0.26,0.54], EV +0.17 [-0.31,+0.56] | +0.29 | 4/13, p 0.31 [0.13,0.58], EV -0.08 [-0.70,+0.50], real -0.30 | 6/20, -0.10 [-0.68,+0.57] | 3/8, +0.12 [-0.62,+1.00] | +0.11 / -0.25 | 1.15 (11/24; -2.16) | +0.08 [-0.34,+0.56] | 0.2682 / 0.804 | yes / 2026-10-28 (s23; 15-30: 4/6, +1.00) | +0.88% (+0.23) | 97 / $186 (HALF of 195 / $374) | 0.22 / 0.32 | 2026-12-08 (s6; **HALF**) |
| 6 | TOST | 34.26 (33.97) | 31.45 / 39.88 | 30.78 (2.48; 1.24R; 0.67 lower) | 7/27, p 0.26 [0.13,0.45], EV -0.22 [-0.64,+0.25] | n/a | 7/27, p 0.26 [0.13,0.45], EV -0.22 [-0.65,+0.27], real -0.24 | 4/14, -0.14 [-0.79,+0.62] | 4/14, -0.14 [-0.79,+0.62] | +0.05 / +0.05 | 1.03 (2/20; -1.54) | -0.24 [-0.63,+0.33] | 0.8466 / 1.000 | yes / 2026-11-23 (s5; 1-14: 6/20, -0.10) | +6.55% (+1.50) | 145 / $407 | 0.30 / 0.38 | 2027-02-11 (s50) |
| 7 | OPCH | 31.63 (31.67) | 31.42 / 32.04 | 30.05 (15.36; 7.68R; 1.37 lower) | 14/53, p 0.26 [0.16,0.40], EV -0.21 [-0.50,+0.09] | -0.12 | 4/19, p 0.21 [0.09,0.43], EV -0.37 [-0.83,+0.17], real -0.67 | 8/32, -0.25 [-0.65,+0.20] | 3/14, -0.36 [-1.00,+0.38] | +0.07 / +0.09 | 1.18 (4/38; -5.75) | -0.34 [-0.65,+0.08] | 0.8895 / 1.000 | yes / 2026-10-29 (s22; 15-30: 1/4, -0.25) | +6.80% (+19.58) | 158 / $33 | 0.08 / -0.01 | 2027-02-23 (s57) |

Bar check (Holm < .05; LBs for 2022+ every-day / fresh all / fresh 2022+):
- COKE: Holm 0.007; LBs -0.25, -0.03, -0.32 -> fail
- COST: Holm 0.058; LBs -0.09, +0.11, +0.00 -> fail
- COR: Holm 0.167; LBs -0.05, -0.27, -0.44 -> fail
- PAYC: Holm 0.307; LBs -1.00, -0.36, -1.00 -> fail
- GME: Holm 0.804; LBs -0.70, -0.68, -0.62 -> fail
- TOST: Holm 1.000; LBs -0.65, -0.79, -0.79 -> fail
- OPCH: Holm 1.000; LBs -0.83, -0.65, -1.00 -> fail

Data check vs the chair: closes match. ATR14s match within 0.06 except COST (17.27 vs 17.84). Stretch vs SMA50 matches the chair on unadjusted data for all 7; on adjusted data it differs only for COST (+10.19% vs +7.36%; a dividend adjustment). **All 7 scan stops are wider than the 2 x ATR stop** (1.11-1.56R; OPCH 7.68R because its ATR is pinned). Every number above uses the 2 x ATR stop; the scan-stop variant column shows the result is not sensitive to that choice except for OPCH.

Notes:
- **COKE:** Template on since 11-23 after 1 session off (not a fresh start).
- **COST:** Adjusted vs raw: yfinance dividend-adjusted SMA50 979.85 gives +10.2% stretch (5.8 ATR); the chair's +7.36% matches unadjusted SMA50 1005.75. ATR 17.27 here vs 17.84.
- **COR:** SMA200 -0.17% over 20 sessions (not rising), as the chair says.
- **PAYC:** Close below SMA50 (242.76 adj): template OFF, pullback state. 2022+ every-day 2/12.
- **GME:** On since 10-28 (s23), 118 off before, so 10-28 was a fresh start; today is not.
- **TOST:** Listed 2021-09; no 2015-21 sample. Template on only since 11-23 (2 sessions off before, not fresh).
- **OPCH:** ATR14 0.10 (0.33%) is real in the data: +32.6% jump on 10-06 (23.37 -> 31.00), then pinned 31.59-31.71 with a 1.2% 20-day range. Looks like a pending cash deal (not verified). The 2xATR stop is 0.21 below entry and the scan stop is 7.7R, so the trade model does not apply. Not tradeable as a swing.

Sessions-since-onset buckets (pool of the 7, every-day trades):
| Bucket | all: W/n, EV [boot] | 2022+: W/n, EV [boot] |
|---|---|---|
| 1-14 | 121/292, +0.24 [+0.03,+0.44] | 44/123, +0.07 [-0.24,+0.39] |
| 15-30 | 26/65, +0.20 [-0.18,+0.57] | 12/27, +0.33 [-0.25,+1.00] |
| 31-60 | 32/77, +0.25 [-0.10,+0.60] | 11/28, +0.18 [-0.19,+0.55] |
| 60+ | 17/39, +0.31 [-0.18,+0.74] | 5/13, +0.15 [-0.73,+0.91] |
No bucket is reliably better; 1-14 is the weakest since 2022 (+0.07).

Candidate correlations (60d): COR-TOST 0.53, PAYC-COR 0.52, COR-COST 0.44; others <= 0.38. Book (LSAK, RSKD, JAKK, ESTA, ATEX at 11-27 weights) vs SPY 0.68. Highest book correlation: TOST 0.38 (JAKK 0.46), GME 0.32; lowest COST -0.10, OPCH -0.01, COKE 0.03.

## Account check
- **Equity $88,003.00** (webapp.db snapshot 2026-11-27, source schwab; cash $1,263). No 11-30 snapshot exists, and trading_bot.log shows Schwab API 401 Unauthorized on 11-30, so the 11-27 snapshot is the latest broker figure. Marked at 11-30 closes (options at 11-27 marks) the book is about $88.9k. **-73.3% from the $329,386.83 peak (07-22)**; down from $103,408.87 on 11-17 (-14.9%).
- **GRPN stock is gone:** 5,000 sh in the 11-19 snapshot, absent from 11-23 on. Only GRPN 01-15-27 35C x40 ($200) remains. RRX and INTC also left between 11-19 and 11-23, and LSAK went from 7,500 to 6,000 sh. I can't see the fills; this is inferred from snapshots.
- **Leverage:** stock legs $86,225 = **0.98x** equity (was 2.01x on 11-17); options $515. RSKD 2,000 sh $20,920 = **23.8%** (its 11-20 10C x100 expired; NVDA 155C x2 expired). Largest line JAKK 26.5%, LSAK 22.0%, ESTA 16.2%, ATEX 9.5% (ATEX closed 95.98 on 11-30, +14.7% that day).
- **Expiring:** nothing within 6 weeks. GRPN 35C 01-15-27 ($200), SECZ 15C 03-19-27 x9 ($315; SECZ 7.01). **Reporting soon:** none of the holdings before 02-03 (LSAK 02-03, ATEX 02-10, JAKK 02-18, ESTA 02-23, RSKD 03-03).
- **Open orders:** webapp `orders` table is empty and `pending_trades` holds only a failed 10-23 UTL request. Broker-side open orders not visible (Schwab API 401).
- **VEEV was not held into 12-03:** it appears in no snapshot from 11-18 to 11-27 and nothing in trading_bot.log or audit.log shows an order. Had the 11-18 pick filled, it would have stopped at 270.99 on 11-19 (low 262.41), about -$139 at 8 sh. VEEV closed 264.85 on 11-30.

## Verdict
**NO TRADE.** No name clears the bar. COKE has the strongest history (Holm .007; gap-adj EV +0.48 [+0.18,+0.78]) but its 2022+ and fresh bootstraps include 0. COST has a positive fresh bootstrap but fails Holm (.058), is 5.8 ATR above its adjusted SMA50, and reports in session 8.

**If forced: COKE, full size (no earnings until 02-17, s53).** 22 sh x entry 217.65 (11-30 close; 12-01 open 217.52) = $4,788. Stop 200.20 (2 x ATR 8.727, tighter than the 196.57 scan stop). Target 252.56. Risk $384 (0.44% of equity). The $5k cap binds (22 vs 25 by risk). Correlation to SPY -0.06 and to the book 0.03. If the chair prefers COST: half size, 2 sh, entry 1079.73, stop 1045.18, target 1148.82, $69 risk; earnings 12-10 after the close (s8; HALF).

Sizing convention (same as 11-18): shares = min($5,000 / entry, 0.5% x equity / (2 x ATR14)), halved if earnings fall in the first 10 sessions. 0.5% x $88,003 = $440.

## Predictions (score by about 2027-02-26, the 60th session after the 11-30 entry)
- COKE: P(hit 252.56 before 200.2 within 60 sessions) = 0.45 [0.31-0.60] (2022+ every-day 18/40).
- COST: P(hit 1148.82 before 1045.18 within 60 sessions) = 0.44 [0.29-0.59] (2022+ every-day 17/39) -- half size, earnings s8.
- COR: P(hit 381.09 before 332.73 within 60 sessions) = 0.49 [0.34-0.64] (2022+ every-day 20/41).
- PAYC: P(hit 272.27 before 223.13 within 60 sessions) = 0.17 [0.05-0.45] (2022+ every-day 2/12) -- template off today.
- GME: P(hit 29.41 before 23.65 within 60 sessions) = 0.31 [0.13-0.58] (2022+ every-day 4/13) -- half size, earnings s6.
- TOST: P(hit 39.88 before 31.45 within 60 sessions) = 0.26 [0.13-0.45] (2022+ every-day 7/27).
- OPCH: P(hit 32.04 before 31.42 within 60 sessions) = 0.21 [0.09-0.43] (2022+ every-day 4/19) -- deal-pinned, model not applicable.
- 11-18 carry-over: VEEV hit its 270.99 stop on 11-19 (prediction .41: resolved as a loss).

## Rebuttal round (2026-12-01)
The chair asked about COKE at full size vs backtester's eighth and research's "+0.25R to the high", COR vs backtester's T20 -1.20, and COST at half vs eighth with SPY under SMA200. Scripts `rb.py` (output `rb.json`) plus an inline fresh-mode P(EV>0) check (box `/workspace/q/d1201`). OPCH dropped (CD&R/McKesson $32.05 cash deal). Pool for regime and state tests: 43 names from the 11-17/11-18/12-01 pulls, 2,899 every-day trades since 2015. All EV here is absolute R on the 2 x ATR / 2R / 60-session bracket, **not excess over SPY** (backtester's T20/STATE are excess vs SPY, so the two can differ in sign).

**1. COKE: full size is not justified today, but eighth undersizes the evidence. Half, and only after a completed close above SMA200.**
- 52-week high 222.98 (11-25 intraday; close high 219.99). Adjusted and raw agree: the only adjustments since 2025-10 are $0.25 dividends and the 2025-05-27 10:1 split, which Yahoo applies to both series. Room = 5.33 = **0.31R** on the 2 x ATR stop (R 17.45), **15% of the 2R target**. Research's +0.25R is the same room measured on the 21.08 scan-stop R.
- A 52-week high is not a ceiling in our data. Pool entries within 0.25R of the high: EV +0.15 [+0.03,+0.26] vs +0.26 [+0.16,+0.37] elsewhere (2015+), and +0.10 vs +0.19 since 2022. That's a haircut of about 0.1R, not a veto. COKE's own near-high entries went 9/14 (+0.93).
- Negative bootstrap LBs mean "not proven", not "EV < 0". Bootstrap P(EV > 0): every-day all .997, 2022+ .87; fresh all .96, fresh 2022+ .81. Shrinking toward the pool (prior weight 30): 2022+ p .45 -> .43, EV +0.28 vs the pool's +0.18. So COKE is only slightly above the pool once shrunk.
- Kelly is not the binding limit. Binary Kelly (3p-1)/2 = 0.24 (all), 0.18 (2022+), -0.04 at the 2022+ Wilson low; continuous mean/var on real R 0.21 / 0.15. The full ticket risks 0.44% of equity, about 1/35 of the 2022+ Kelly. What argues for less than full is the regime (point 3) and the fact that COKE fails the bar, not Kelly.
- Gap-5 re-trigger: yes, it's in my sample. Today's run began 11-23 after one session off. COKE had 16 daily onsets in 2026, most after 1-2 sessions off (chop around SMA50). In my every-day sample, re-trigger entries (< 5 off) went 18/36, EV +0.50 [0.00,+0.97] vs 28/57, +0.47 [+0.07,+0.81] for the rest. No penalty. (Backtester's gap is in weekly bars, so the two definitions aren't identical.)
- **Size: HALF = 11 sh** (from 22), entry 217.65, stop 200.20, target 252.56, **$192 risk**. Eighth (2-3 sh, $35-52) is defensible only if you treat the WS pool's negative excess vs SPY as the prior. I don't, because COKE's bracket EV is positive at P .87-.997 and its book correlation is 0.03.

**2. COR: stays third and is not a pick. Backtester's -1.20 is a different metric, not a contradiction.**
- T20 in [[bt-2026-12-01-debate-candidates]] is the 20-session return **in excess of SPY** on 17 weekly fresh onsets since 2022, shrunk. It is not the last 20 trades. Backtester's own bracket for COR is -0.06R (n=16), close to my fresh 2022+ 6/15, +0.20 [-0.44,+0.93], P(EV>0) .69. **On fresh entries both desks agree COR is about 0R.**
- My COR strength comes from in-trend late entries. Last 20 trades (since 2024-02): 11/20, +0.65 [0.00,+1.22]. Sessions 1-14: 19/51, +0.12 (2022+ 8/20, +0.20). Sessions 15+: 16/29, +0.66 [+0.04,+1.22] (2022+ 12/21, +0.71 [+0.17,+1.31]). That is a subgroup found after looking, so it doesn't count toward the bar. Today COR is session 37 on my daily definition (on since 10-08, 147 off before). The "carried from 11-20" label is the weekly WS onset.
- SMA200-not-rising **is inside my trend-state definition** (close > SMA50 > SMA200; slope is not required). COR in that state: 2/7, EV -0.14 [-1.00,+0.80] (n=7, size tilt only). Slate of 6 since 2022: flat SMA200 8/26, -0.08 vs rising 60/146, +0.23 (Fisher .39). The 43-name pool shows no penalty (flat +0.25 vs +0.17 since 2022). SMA150 < SMA200: COR 4/13, -0.08. The evidence leans against COR's current state but is not significant. Holm .167 and fresh LBs -0.29/-0.44 keep it third.

**3. COST: half by rule, but the regime halves it again to 1 share. "Eighth" is 0.5 sh and can't be filled.**
- COST earnings reactions since 2015 (n=47, Yahoo dates; the series is adjusted for the $30 special dividend on 11-24). Today's 2 x ATR stop is 3.20% (scan stop 5.00%). Median |close-to-close move| 1.91% = 0.81R; last 8: 2.92% = **0.91 of the 2 x ATR stop / 0.58 of the scan stop**. Worst of the last 8: -6.07% (2025-03-07) = **1.90x the 2 x ATR stop / 1.21x the scan stop**, so research's 52% and 121% are measured against the scan stop. Worst since 2015: -8.59% close (2018-12-14, -2.75R), -4.83% open gap (-2.08R). The reaction-day low reached the stop distance 13/47 (28%); the open gapped through it 5/47 (11%).
- $ at the worst close move: 4 sh -$371, 2 sh -$185, 1 sh -$93. Half (2 sh, $69 planned risk) is the rule; 1 share = quarter.
- **Regime.** `SCAN_ALLOW_BEAR_REGIME` is real: `config.py:1108` defaults it to False, `.env` line 40 sets `false`, and `signal_scanner.py:4515` / `backtest.py:2358` read it. A next-open entry after the 11-30 close (732.92 < 733.60, unadjusted) would be refused. History (pool every-day entries when SPY closed under SMA200): since 2015, 117/299, EV +0.17 [-0.05,+0.43] vs +0.25 above (Fisher .39); **since 2022, 64/188, EV +0.02 [-0.25,+0.30] vs +0.21 [+0.07,+0.35] (Fisher .12)**. Within 1% of the SMA200 both sides are weak (n 47/54). Not significant, but the 2022+ edge is about 0 under the gate. It doesn't change NO TRADE. It does cut any forced ticket in half and makes it conditional.
- Book Sortino -0.015 vs SPY 0.15 (net about -0.015R): documented in [[bt-2026-12-01-debate-candidates]]; I did not recompute it (needs backtester's pool parquet). It agrees in sign with the 11-18 figure I reviewed.

**Final call: NO TRADE.** If forced: **COKE HALF, 11 sh, entry 217.65 (or the 12-02 open), stop 200.20, target 252.56, $192 risk**, and only if the 12-01 close finishes above SPY's SMA200 (733.88 in session), so the engine gate passes. If it closes below, the forced ticket is none. If the chair wants COST instead: 1 sh, entry 1079.73, stop 1045.18, target 1148.82, $35 risk (half for 12-10 earnings, halved again for regime). Not COR, GME, TOST or PAYC. Predictions unchanged.

## Related Pages
- [[quant-debate-2026-11-18]] -- previous debate (same model; VEEV forced pick, not filled)
- [[quant-debate-2026-11-17]] -- account snapshot with GRPN and the RSKD calls
- [[bt-2026-12-01-debate-candidates]] -- backtester T20/STATE numbers answered in the rebuttal
- [[quant-2026-11-17-clean-rerun-review]] -- book gate fails; SPY buy-and-hold is the default
- [[event-definitions]] -- WS rule vs trend template

---

*Last compiled: 2026-12-01*
