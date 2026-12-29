---
source: n/a (quant agent analysis; debate chair entries 2026-11-16, scan job cd09477fcb, values at the 2026-11-13 close; yfinance adjusted daily OHLCV through 2026-11-13; webapp/webapp.db portfolio_equity_snapshots 2026-11-13)
created: 2026-11-16
updated: 2026-11-16
tags: [quant, debate, predictions, CACI, DHR, GME, TTEK, WMG, multiple-testing, stop-gap, fresh-start, oos-split]
---

# Quant debate log 2026-11-16

Four weekly_swing-only longs from scan job cd09477fcb. Same model as [[quant-debate-2026-11-13]], including its rebuttal-round splits. Entry = 11-13 close. ATR14 = simple 14-day mean of true range; my own values match the chair's (CACI 26.25, DHR 6.47, GME 0.92, TTEK 1.59). Stop = entry - 2 x ATR14, target = entry + 4 x ATR14 (2R), 60-session max hold. Trend template = close > SMA50 > SMA200.
- **Every day:** re-enter the session after an exit while the template stays on.
- **Fresh:** enter only at an onset after at least 5 sessions off (n at 1 session off is also shown).
- **CIs:** Wilson, plus a quarter-block bootstrap of 3p-1 (4,000 draws).
- **Real R:** timeouts at fractional R, stops at the gap fill (min(open, stop)).
- **Gap-adj EV** = 2p - (1-p) x avg stop loss in R.
- **Holm:** one-sided binomial vs 1/3 on the every-day sample, across the 4.
- No orders. Script `run.py` (box `/workspace/q/d1116`).

Equity base: **$114,599.46** (webapp.db snapshot 2026-11-13, source schwab; created 18:51 UTC = 12:51 CT, so possibly intraday). 1% risk = $1,146. GRPN 5,000 sh = $62.1k = **54.1%** of equity. New stock leg since 11-12: RSKD 1,000 sh ($9.3k). Book for correlation (60d, market-value weighted stock legs): GRPN, INTC $36.1k, RRX $26.6k, JAKK $25.2k, LSAK $24.9k, ESTA $14.2k, RSKD $9.3k, ATEX $8.0k; total $206k, about 1.8x equity. Option legs excluded. Book vs SPY 0.82.

Earnings: CACI 01-20 (session 44), DHR 01-27 (s49), GME 12-08 (s16), TTEK 01-27 (s49; just reported 11-11). All are inside the 60-session hold and none is in the first 10 sessions, so all are full size.

## Numbers (ranked by 2022+ real R, per the 11-13 rebuttal lesson)
| # | Ticker | Entry | Stop / Target | Scan stop (ATRs; vs 2xATR) | Every day all: W/n, EV [Wilson] [boot] | 2015-21: W/n, EV | 2022+: W/n, EV [boot], real R | Fresh (5 off) all: W/n, EV [boot] | Fresh 2022+: W/n, EV [boot] | Fresh n (1 off) all / 22+ | Avg stop R (gapped/stops; worst) | Gap-adj EV [CI] | Holm vs 1/3 | Setup / on since (session) / SMA200 20d, 60d | Ext (ATR) | Shares / $risk | corr SPY / book | % ADV | Earnings |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | CACI | 642.22 | 589.72 / 747.22 | 576.59 (2.50; 13.13 lower) | 37/82, +0.35 [+0.04,+0.68] [+0.07,+0.62] | 21/46, +0.37 | 16/36, +0.33 [-0.09,+0.75], +0.22 | 16/35, +0.37 [-0.09,+0.88] | 7/17, +0.24 [-0.37,+0.93] | 45 / 17 | 1.08 (8/45; -2.53) | +0.31 [-0.01,+0.64] | .052 | yes / 11-09 (s5; only 2 sessions off before) / +0.64%, +1.98% | +0.55 | 7 / $368 | .20 / .14 | 0.003% | 01-20 (s44) |
| 2 | DHR | 233.02 | 220.08 / 258.90 | 216.83 (2.50; 3.25 lower) | 35/79, +0.33 [+0.02,+0.66] [-0.03,+0.70] | 30/64, +0.41 | 5/15, 0.00 [-0.60,+0.69], -0.14 | 15/34, +0.32 [-0.16,+0.85] | 4/10, +0.20 [-0.70,+1.33] | 46 / 12 | 1.03 (4/42; -1.48) | +0.32 [0.00,+0.65] | .055 | yes / 09-14 (s45) / **-0.09%, -0.76%** | +1.64 | 21 / $272 | .48 / .44 | 0.0005% | 01-27 (s49) |
| 3 | TTEK | 38.83 | 35.65 / 45.19 | 35.31 (2.21; 0.34 lower) | 39/84, +0.39 [+0.08,+0.71] [+0.09,+0.70] | 30/55, +0.64 | 9/29, -0.07 [-0.50,+0.44], -0.19 | 15/34, +0.32 [-0.17,+0.82] | 5/15, 0.00 [-0.60,+0.60] | 46 / 19 | 1.06 (9/45; -1.74) | +0.36 [+0.05,+0.69] | **.034** | yes / 10-22 (s17) / +0.72%, +1.48% | +1.74 | 128 / $407 | .01 / -.06 | 0.004% | 01-27 (s49) |
| 4 | GME | 25.85 | 24.01 / 29.53 | 23.14 (2.95; 0.87 lower) | 16/41, +0.17 [-0.23,+0.63] [-0.33,+0.56] | 12/28, +0.29 | 4/13, -0.08 [-0.70,+0.50], -0.30 | 6/20, -0.10 [-0.68,+0.58] | 3/8, +0.12 [-0.62,+1.00] | 22 / 8 | 1.15 (11/24; -2.16) | +0.08 [-0.34,+0.56] | .268 | yes / 10-28 (s13) / +1.42%, +2.09% | +1.74 | 193 / $355 | .25 / .24 | 0.003% | 12-08 (s16) |

Shares = min($5k cap / entry, $1,146 / (2 x ATR)). The cap binds for all four (1%-risk counts: CACI 21, DHR 88, GME 622, TTEK 360). CACI's $368 risk at only 7 shares comes from a 4.1% ATR on a $642 stock.

Daily template onset vs the chair's WS dates: the daily template turned on CACI 11-09, DHR 09-14, GME 10-28, TTEK 10-22. The chair's WS dates are CACI week ending 11-13 (fresh), DHR 10-09, GME 10-23, TTEK 10-23. CACI was off for only 2 sessions before 11-09, so it is a fresh start under the 1-session rule but NOT under the 5-session rule. TTEK (20 off) and GME (118 off) are valid 5-off onsets, now carried 17 and 13 sessions. CACI's SMA150 is 561.21, below its SMA200 568.88 (confirmed). The SMA200 is still rising (+0.64% over 20d).

Correlations between candidates (60d) are all |r| <= 0.33 (DHR-GME 0.33). TTEK is uncorrelated with SPY (0.01) and the book (-0.06). DHR carries the most book correlation (0.44).

## Sessions-since-onset buckets (pooled across the 4, every-day trades, age since any onset)
| Bucket | All: W/n, EV [boot] | 2022+: W/n, EV [boot], real R | Names now |
|---|---|---|---|
| 1-14 | 79/176, +0.35 [+0.10,+0.58] | 24/66, +0.09 [-0.30,+0.48], -0.09 | CACI (s5), GME (s13) |
| 15-30 | 18/42, +0.29 [-0.13,+0.69] | 4/11, +0.09 [-0.67,+0.91], +0.05 | TTEK (s17) |
| 31-60 | 21/46, +0.37 [-0.08,+0.77] | 2/6, 0.00 [-1.00,+1.00], 0.00 | DHR (s45) |
| 60+ | 9/22, +0.23 [-0.31,+0.90] | 4/10, +0.20 [-0.25,+1.00], +0.20 | - |
The age of the setup doesn't separate outcomes. Every bucket is roughly break-even since 2022.

## Multiple testing and the bar
- Holm vs 1/3 (every-day, full sample): TTEK raw .0086 -> **Holm .034**, CACI .017 -> .052, DHR .028 -> .055, GME .27 -> .27.
- Bar = Holm < .05 AND bootstrap lower bound > 0 in 2022+ or under fresh starts. **Nothing clears.** TTEK passes Holm on the full sample, but all of its edge is 2015-21 (30/55, +0.64R). Since 2022 it is 9/29, EV -0.07R [-0.50,+0.44], real R -0.19, and fresh 2022+ is 5/15, 0.00R. This is the same pattern that sank DHR on 11-13.
- DHR refreshed: 2022+ is still 5/15, 0.00R (real -0.14R); fresh (5-off) 2022+ is 4/10, +0.20R [-0.70,+1.33]. Unchanged conclusion, and this is the 5th look.

## WMG check (11-13 bear section)
| Date | High | Low | Close |
|---|---|---|---|
| 11-10 | 31.89 | 31.13 | 31.84 |
| 11-11 | 31.92 | 31.50 | 31.85 |
| 11-12 | 32.17 | 31.59 | 31.67 |
| 11-13 | 32.74 | 31.94 | **32.30** |
- **Confirmed** on the chair's 32.17 level (and 31.92) at the 11-13 close. It is still below the prior 20-day high of 33.17 (11-05), so it is not a 20-day breakout.
- Updated levels at 32.30: ATR14 0.896, stop 30.51, target 35.88. Earnings 11-19 premarket = session 4, so **HALF size: 77 sh (cap 154), $138 risk**.
- WMG's history on 11-13 still applies: breakout-held 3/9, EV 0.00R; template 2022+ 2/20, -0.70R. Confirmation moves it to about break-even, not to an edge. Bear verdict unchanged (pass into earnings).

## Caveats
- Backtester: the pooled weekly-swing OOS excess vs SPY is -0.36% at T20, CI [-0.76, +0.06].
- The trend template is not the WS rule (see [[event-definitions]]). My p describes the daily template population. Both rules and the 2022+ split are shown because of that.
- GME Beneish flag (chair) and TTEK's 11-11 report are fundamentals, research analyst's area. Price-wise, GME's stops gap through most often (11/24), and its earnings reactions opened >= 2 ATR down 33% of the time (11-13 page).
- Equity is a midday-stamped 11-13 snapshot. This doesn't affect shares, because the cap binds for every name.

## Verdict input
- Lean: **NO TRADE**. No name clears the bar.
- Fallback if forced: **CACI at the cap**, 7 sh, entry 642.22, stop 589.72, target 747.22, $368 risk (0.32% of equity). It is the only name with positive 2022+ EV under both rules (every day 16/36, +0.33R, real +0.22R; fresh 7/17, +0.24R). It has the lowest stretch (+0.55 ATR), book corr 0.14, earnings at s44, and Holm .052. Against it: SMA150 < SMA200, not fresh under the 5-off rule, and the worst gap stop in history is -2.53R.
- TTEK: passes Holm on old data only. 2022+ is negative. It's not the fallback despite a 0.01 SPY correlation.
- DHR: no again (2022+ 0.00R, 5th look). GME: weakest (2022+ real -0.30R, frequent gap-through stops).

## Predictions (score by about 2027-02-12, 60 sessions)
- CACI: P(hit 747.22 before 589.72 within 60 sessions) = .44 [.30-.60] (2022+ every-day rate 16/36).
- TTEK: P(hit 45.19 before 35.65) = .31 [.17-.49] (2022+ 9/29). I expect it to underperform its full-sample .46.
- DHR: P(hit 258.90 before 220.08) = .33 [.15-.58] (2022+ 5/15).
- GME: P(hit 29.53 before 24.01) = .31 [.13-.58] (2022+ 4/13).
- WMG (confirmed 11-13): P(hit 35.88 before 30.51) = .33 [.12-.65] (breakout-held 3/9). The 11-19 earnings is the first test.
