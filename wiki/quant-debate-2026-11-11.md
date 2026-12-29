---
source: n/a (quant agent analysis; debate chair entries 2026-11-11, scan job 59ca39fb2e, values at the 2026-11-10 close; yfinance adjusted daily OHLC through 2026-11-10; webapp.db portfolio_equity_snapshots 2026-11-10)
created: 2026-11-11
updated: 2026-11-11
tags: [quant, debate, predictions, APPF, DHR, multiple-testing, sma200-slope]
---

# Quant debate log 2026-11-11

Two weekly_swing longs. Same model as [[quant-debate-2026-11-04]]. Entry = debate chair's 11-10 close. ATR14 = simple 14-day mean of true range, and my own calculation matches the chair's exactly (APPF 10.88, DHR 6.97). Stop = entry - 2 x ATR14, target = entry + 4 x ATR14 (2R), 60-session max hold. p = per-ticker in-sample win rate since 2015 (close > SMA50 > SMA200, non-overlapping, a bar touching both levels = stop, 60-day timeout scored by sign of P&L), Wilson 95% CI, EV = 3p - 1 R, Kelly = (3p-1)/2. Holm = one-sided binomial test across the 2 names. No orders.

Equity base: $114,863.59 (2026-11-10 snapshot, source schwab). 1% risk = $1,149. That is down from $148,935 on 11-04 and $201,729 on 10-26. Book for correlation (60d, market-value weighted stock legs, from the same snapshot): GRPN $62.5k (5,000 sh, up from 1,000 on 11-06), INTC $35.5k, RRX $27.1k, LSAK $26.5k, JAKK $25.5k, ESTA $13.4k, ATEX $7.5k. Stock legs total $198k, about 1.7x equity. Option legs are excluded.

Earnings rule: APPF reports 01-28-27 (about session 53) and DHR reports 01-27-27 (about session 52). Both are outside the first 10 sessions, so both are full size. Both fall inside the 60-session hold near the end, so a position still open in late January carries an earnings gap.

## Numbers (ranked by EV)
| # | Ticker | Sig | Entry | ATR14 (%) | Stop / Target | n (W/L, timeouts) | p [95% CI] | EV R [95% CI] | Kelly / half | sh @1% $114.9k (risk $) / per $100k | cap sh (risk $) | Ext vs 50d (ATRs) | SMA200 slope 20d / 60d | corr SPY / book (60d) | % 20d ADV (cap) | Holm vs 1/3 / vs .384 | Earnings | Size |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | DHR | WS | 236.11 | 6.97 (2.95%) | 222.17 / 263.99 | 79 (35/44, 8) | 0.443 [0.34-0.55] | +0.33 [+0.02,+0.66] | 0.165 / 0.082 | 82 ($1,143) / 71 | 21 ($293) | +6.9% (+2.18) | -0.16% / -0.86% | 0.45 / 0.38 | 0.0005% ($992M ADV) | 0.055 / 0.34 | 01-27-27 (~s52) | full |
| 2 | APPF | WS | 224.76 | 10.88 (4.84%) | 203.00 / 268.28 | 71 (30/41, 4) | 0.423 [0.32-0.54] | +0.27 [-0.06,+0.62] | 0.134 / 0.067 | 52 ($1,132) / 45 | 22 ($479) | +5.9% (+1.15) | -0.39% / -3.06% | 0.09 / 0.01 | 0.005% ($93M ADV) | 0.073 / 0.34 | 01-28-27 (~s53) | full |

Correlations (60d daily returns): APPF vs DHR 0.19 (0.21 over 1y). The book vs SPY is 0.81. APPF's biggest single-name pair is INTC at -0.35. DHR runs 0.32-0.37 with LSAK, JAKK and ESTA. Betas to SPY (60d): DHR 0.93, APPF 0.28.

Setup check: both pass close > SMA50 > SMA200 at the 11-10 close (APPF SMA50 212.29 / SMA200 183.82; DHR 220.91 / 200.30).

## Setup-quality flags
- APPF SMA200 is falling: -0.39% over 20 sessions and -3.06% over 60. The close is 22% above a declining 200-day and 12.7% below the 52-week high (257.57). In APPF's own history the 10 setups taken with a non-rising SMA200 went 3/10, p .30 [.11-.60], EV -0.10R, versus 27/61 (.44, EV +0.33R) with a rising one. That is too small to veto on, but it points the wrong way. APPF has also closed lower 5 sessions in a row (236.85 on 11-05 to 224.76).
- DHR's SMA200 is also flat-to-down (-0.16% / -0.86%), but its non-rising subset is 4/9 (.44), the same as the full sample. DHR is stretched +6.9% / +2.18 ATR above its 50-day, which is more than on 11-04 (+1.53). Historically, stretch above 2 ATR did not hurt DHR: 17/39, p .44, EV +0.31R.
- DHR repeat of the 11-04 watch: the 11-05 close was 226.34, and the intraday low since 11-04 is 222.96. Today's stop at 222.17 sits only 0.79 below that low, so a retest of the 11-05 low stops the trade out. The 11-04 page's stop (216.36) was not hit. DHR has been flat to up since then: 230.11 on 11-03 to 236.11, +2.6%.
- DHR's in-sample record is unchanged from 11-04 (79 setups, 35/44). No new trade has completed, and I reproduced the 11-04 numbers exactly.

## Multiple testing (2 names)
- Holm vs 1/3: DHR raw .0275, Holm .055. APPF raw .073, Holm .073. Nothing below .05, but DHR misses by .005.
- Holm vs .384 (the generic-uptrend baseline): both .34. Neither beats a generic large-cap uptrend.
- For comparison, on 11-04 DHR was the best of 4 but did not survive Holm (.110). It is the same p-value, corrected over fewer names.

## Caveats
- Backtester: the pooled weekly-swing out-of-sample excess vs SPY is slightly negative, -0.36% at T20, CI [-0.76,+0.06] (-1.05% with the state exit). The per-ticker p here is in-sample and overlaps the period the signal was built on.
- Timeouts are scored by the sign of P&L (DHR 8, APPF 4). Fractional R on timeouts would pull EV toward 0.
- Holm over only 2 names is a weak correction. The desk has tested DHR on 11-02, 11-04 and now 11-11, so the effective number of looks is larger than 2.
- Book correlation uses the 11-10 stock legs. GRPN is now 54% of equity, so the book factor is mostly GRPN plus INTC.

## Verdict input
Ranking: 1) DHR, 2) none.
- DHR is the stronger of the two. Its EV lower bound is above 0 (+0.02R) and its Holm p is .055, but it still doesn't clear .05, and it is no better than the .384 baseline. If the chair takes it: 21 sh at the cap, $293 risk (0.26% of equity), stop 222.17, target 263.99. The downsides are a +2.2 ATR stretch, a stop just under the 11-05 low, and the highest correlation to the book (0.38).
- APPF: EV +0.27R [-0.06,+0.62], Holm .073. Its falling SMA200 and 5-day slide are setup-quality problems, and its cap risk is larger ($479, a 4.8% ATR). Its one plus is diversification: corr 0.01 to the book and 0.09 to SPY. Watch it; don't take it.
- Lean: no trade on statistical grounds, with DHR at the cap as the only acceptable trade if the chair wants one.

## Predictions (score by about 2027-02-05, 60 sessions)
- DHR: P(hit 263.99 before 222.17 within 60 sessions) = .44 [.34-.55].
- APPF: P(hit 268.28 before 203.00 within 60 sessions) = .42 [.32-.54].
- APPF (setup quality): with the SMA200 falling, I expect APPF to do worse than its full-history p. Score it as a miss if the stop is hit first.

## Rebuttal round (2026-11-11)
Data: yfinance daily (auto-adjusted) through the 11-10 close. Same exits as above (2 x ATR14 simple stop, 2R target, 60-session hold, non-overlapping, timeouts scored by sign).

Late vs fresh entries. "Turned on" = the first day close > SMA50 > SMA200 after at least 5 days off. Age = sessions since that onset, with the setup still on.
- DHR's own history since 2015: fresh (age 0-5) n=34, 15/34, p .441 [.29-.61], EV +0.32R [-0.13,+0.82]. Late (15-30) n=12, 7/12, p .583 [.32-.81], EV +0.75R [-0.04,+1.42]. Age 31-60: n=15, p .467, EV +0.40R [-0.26,+1.10].
- DHR today: the setup has been on since 2026-09-14, so 11-10 is age 41 on this definition. It is 22 sessions after the backtester's 10-09 weekly-swing trigger.
- Pooled across 53 large caps: fresh n=1760, p .435 [.412-.458], EV +0.30R [+0.24,+0.37]. Late 15-30: n=925, p .451 [.419-.483], EV +0.35R [+0.26,+0.45]. The late-minus-fresh difference is +.016 [-.023,+.056], p=.42. Age 31-60: n=805, p .415 [.381-.449], EV +0.24R [+0.14,+0.35], a difference of -.020 [-.061,+.021], p=.35.
- Universe: I couldn't find the original 53-name baseline list, so I rebuilt one from today's mega caps: AAPL MSFT AMZN GOOGL META NVDA JPM JNJ V PG UNH HD MA XOM CVX PFE MRK ABBV KO PEP COST WMT DIS CSCO INTC ORCL ADBE CRM NFLX TMO DHR ABT MCD NKE LIN HON UNP UPS CAT BA GS MS BAC WFC AMGN MDT LLY TXN QCOM IBM MMM LOW SBUX. It is survivorship-biased: across all setups since 2015-10 it gives p .425, against the original .384. Treat the levels as inflated and only the fresh-vs-late difference as informative.
- Read: entering late does not measurably cost edge in the pool, and doesn't add any either. DHR's own late-entry advantage rests on n=12 and isn't significant.

11-05 dip vs market (60-day beta 0.93, estimated through 11-04):
- From the 11-04 close: DHR fell 3.66% to the 11-05 close and 3.86% to the 11-05 low (225.86). SPY fell 4.41% (close) and 4.45% (low).
- The beta-implied move was -4.08% to the close and -4.12% to the low. That leaves residuals of +0.43% (z +0.25) and +0.26% (z +0.15). With a 1-year beta of 0.48 the close residual is -1.54% (z about -0.9). Either way the dip was market-driven and not idiosyncratic.
- Since then, from 11-04 to 11-10, DHR is +0.50% and SPY is -2.20%: about +2.7% of relative strength.
- Correction to the section above: the 222.96 low came on 11-06 (it opened at its low), not 11-05. The 11-05 low was 225.86. The 222.17 stop is still only 0.79 below the 11-06 low.

Rebuttal-round call: NO TRADE (unchanged). The late-entry test is neutral rather than supportive, and the bar for overriding no trade is clear support.
