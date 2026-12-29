---
source: n/a (quant agent analysis; debate chair entries 2026-11-04; yfinance adjusted daily OHLC through 2026-11-04 early session; webapp.db portfolio_equity_snapshots 2026-11-03)
created: 2026-11-04
updated: 2026-11-04
tags: [quant, debate, predictions, OKTA, PTEN, DHR, RAL, earnings-rule, multiple-testing]
---

# Quant debate log 2026-11-04

Four names. Same model as [[quant-debate-2026-11-02]], except I computed ATR14 myself (simple 14-day mean of true range, yfinance). Entries are debate chair's numbers, which match the 11-03 closes. Stop = entry - 2 x ATR14, target = entry + 4 x ATR14 (2R), 60-session max hold. p = per-ticker in-sample win rate since 2015 (close > SMA50 > SMA200, non-overlapping, a bar touching both levels = stop, 60-day timeout scored by sign of P&L), Wilson 95% CI, EV = 3p - 1 R, Kelly = (3p-1)/2. No orders.

Equity base: $146,322.50 (2026-11-03 snapshot). 1% risk = $1,463. Book for correlation (60d, market-value weighted stock legs): LSAK, LSCC, RRX, JAKK, ATEX, GRPN, INTC, ESTA.

Earnings rule: none of the 4 reports in the first 10 sessions, so all are full size. OKTA 12-01 is about session 19. PTEN reported 10-28, DHR reports 01-27 near the end of the hold, and RAL reported today.

## Numbers (ranked by EV)
| # | Ticker | Sig | Entry | ATR14 (%) | Stop / Target | n (W/L) | p [95% CI] | EV R [95% CI] | Kelly / half | sh @1% $146k (per $100k) | cap sh (risk $) | Ext vs 50d (ATRs) | corr SPY / book | % 20d ADV | Holm vs 1/3 / vs .384 | Earnings | Size |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | DHR | WS | 230.11 | 6.88 (3.0%) | 216.36 / 257.61 | 79 (35/44) | 0.443 [0.34-0.55] | +0.33 [+0.02,+0.66] | 0.165 / 0.083 | 106 (72) | 21 ($289) | +4.8% (+1.53) | 0.35 / 0.22 | 0.0005% | 0.110 / 0.67 | 01-27 (late in hold) | full |
| 2 | OKTA | WS | 189.68 | 14.52 (7.7%) | 160.63 / 247.77 | 67 (27/40) | 0.403 [0.29-0.52] | +0.21 [-0.12,+0.57] | 0.104 / 0.052 | 50 (34) | 26 ($755) | -3.2% (-0.44) | 0.33 / 0.34 | 0.0005% | 0.422 / 1.00 | 12-01 (~session 19) | full |
| 3 | PTEN | WS | 11.75 | 0.65 (5.6%) | 10.44 / 14.36 | 51 (20/31) | 0.392 [0.27-0.53] | +0.18 [-0.19,+0.59] | 0.088 / 0.044 | 1120 (769) | 425 ($555) | -0.9% (-0.17) | -0.19 / -0.03 | 0.006% | 0.453 / 1.00 | reported 10-28 | full |
| 4 | RAL | TB | 71.31 | 3.32 (4.7%) | 64.67 / 84.58 | 3 (1/2) | 0.333 [0.06-0.79] | +0.00 [-0.82,+1.38] | 0.000 | 220 (150) | 70 ($464) | +4.9% (+1.01) | 0.32 / 0.61 | 0.006% | 0.704 / 1.00 | reported 11-04 | full (no edge) |

Setup check: OKTA (-3.2%) and PTEN (-0.9%) are BELOW their SMA50 at debate chair's entries, so they fail close > SMA50. DHR and RAL pass, and all 4 have SMA50 > SMA200. Live early-session prints (yfinance, about 8:45 AM CT): OKTA 184.96, PTEN 11.17, DHR 236.18, RAL 66.83. OKTA and PTEN are now further below their 50-days, and DHR is +7.6% above.

## RAL stretch (SMA50 67.97, ATR14 3.32)
- At 71.31: +4.9%, +1.01 ATR.
- At 71.31 x 1.05 = 74.88: +10.2%, +2.08 ATR. That is a stretched gap chase: the stop sits about 2 ATR below, close to the 50-day, so a fade back to the mean costs about -1R.
- Live: yfinance shows the 11-04 open at 67.90 and the last price at 66.83 (-6.3% vs 71.31), which is -1.7% / -0.34 ATR, below the 50-day. The "+5% premarket" did not hold into the open, or the early yfinance bar is wrong. Re-check before acting.
- History: RAL has traded since 2025-06-25 (spun off from Fortive), so there are only n=3 setups. The CI [0.06-0.79] tells us nothing, which means no veto and no edge. RAL has the highest correlation to the book (0.61).

## Multiple testing (4 names)
- Holm vs 1/3: DHR raw .027, Holm .110. OKTA .422, PTEN .453, RAL .704. Nothing below .05.
- Holm vs .384: everything is .67 or higher.
- DHR is the only name whose EV lower bound is above 0 (+0.02R), and it does not survive Holm.

## Caveats
- Backtester: the pooled weekly-swing out-of-sample excess vs SPY is slightly negative (-0.36% at T20, CI [-0.76,+0.06]; -1.05% with the state exit).
- p is in-sample per ticker. Timeouts are scored by sign. ATR is my own simple-mean calculation. Today's bar is partial.
- Book correlation is dominated by INTC (58% of equity).

## Bear case (no trade)
1. No name survives Holm (best is DHR at .110), and the pooled WS out-of-sample excess vs SPY is negative (-0.36% [-0.76,+0.06]).
2. OKTA and PTEN fail the setup's own close > SMA50 rule at entry, and both are lower again this morning.
3. DHR's EV lower bound of +0.02R is a 1-in-4 multiple-testing survivor, and the stock is now +7.6% above its 50-day, so a chase adds risk.
4. RAL has n=3 (EV CI -0.82 to +1.38). At +5% it is 2.1 ATR stretched, the gap is already failing (66.83 live), and its 0.61 correlation to the book adds to INTC-heavy beta.
5. The book is about 30% off its 10-26 equity and runs on margin, so a 0.11R edge at half-Kelly isn't worth adding gross.

## Verdict input
Lean: NO TRADE. If the chair wants one, take DHR at the cap: 21 sh, $289 risk, EV +0.33R [+0.02,+0.66]. Enter on a pullback toward 230, not at 236. Ranks 2 and 3 are none: OKTA and PTEN fail the setup check and RAL has no measurable edge.

## Predictions (score by about 2027-01-29, 60 sessions)
- DHR: P(hit 257.61 before 216.36) = .44 [.34-.55].
- OKTA: P(hit 247.77 before 160.63) = .40 [.29-.52].
- PTEN: P(hit 14.36 before 10.44) = .39 [.27-.53].
- RAL: P(hit 84.58 before 64.67) = .33 [.06-.79], uninformative.
