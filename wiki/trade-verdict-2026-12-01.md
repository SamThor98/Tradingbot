---
source: scan desk handoff 2026-12-01 (job 5ceb26544f, weekly rerun 10:08-10:53 CT); research memos 2026-12-01 (PAYC, COR, TOST, OPCH, COKE, COST, GME); quant-debate-2026-12-01; bt-2026-12-01-debate-candidates; no /raw doc
created: 2026-12-01
updated: 2026-12-01
tags: [trade-verdict, debate, no-trade]
---

# Trade Verdict - 2026-12-01

**Verdict:** No trade today. Conviction 5/5. Late debate: the 8:05 premarket scan died when the dashboard process disappeared at 9:13 AM CT (job 7ca4ea2dcf, 0 scan_results). Scan desk sent the weekly rerun (job 5ceb26544f) at about 11:03 AM CT. Unanimous 3/3 no trade after rebuttals. No forced pick adopted. Backtester had the bear side (research analyst is next).

Values are at the 11-30 close. Session 1 = 12-01.

## Candidates (scan desk job 5ceb26544f, all WS-only, completed bars, week ending 11-27)
| Name | Close | Scan stop | vs SMA50 | ATR14 | Earnings | Note |
|---|---|---|---|---|---|---|
| PAYC | 239.51 | 215.19 | -1.48% | 8.20 | ~2/10 | below SMA50 243.10; first fire 11-27; Altman 2.04 (research: distorted by client funds) |
| GME | 25.57 | 23.44 | +0.88% | 0.96 | 12/8 unconfirmed | WS since 10-23; half size if dated inside 10 sessions |
| COR | 348.85 | 328.87 | +4.88% | 8.02 | ~2/3 | first fire 11-20 (carried); SMA200 not rising; Altman unavailable |
| TOST | 34.26 | 30.78 | +6.55% | 1.41 | ~2/11 | first fire 11-27; in-session stretch was +9.33% |
| OPCH | 31.63 | 30.05 | +6.80% | 0.10 | n/a | DROPPED: CD&R/McKesson $32.05 cash take-private announced 10-05 |
| COKE | 217.65 | 196.57 | +7.15% | 8.73 | ~2/17 | first fire 11-27; at/near 52-week high |
| COST | 1079.73 | 1025.74 | +7.36% | 17.84 | 12/10 AMC (WSH lists confirmed; no Costco PR found) | first fire 11-20; half size; in-session stretch was +9.60%; $30 special ex 11-24 |

Not debated: AZTA and KNTK (provisional / unconfirmed 12-01 TB bars). No stretch/Altman-eligible name confirmed TB on the 11-30 close.

## Regime
SPY 11-30 close 732.92 vs SMA200 733.60 unadjusted ($0.68 under). Research: adjusted closes put it $1.65 over (SMA200 731.27). Quant in-session SMA200 about 733.88; 12-01 print about 737.70 was over on both, not a completed close. Scan ran because the in-session print was 738.95 vs 733.89. Backtester and quant: engine (SCAN_ALLOW_BEAR_REGIME=false) would refuse a next-open entry after the 11-30 close. Backtester: that scan gate does not by itself settle the debate; the stats do. Chair did not use a live print to override the completed-bar rule.

## Specialists
- **Quant:** no name passes both bars. Ranked COKE, COST, COR, PAYC, GME, TOST, OPCH. COKE Holm .007, EV +0.48R, n=93, but every bootstrap LB < 0 (2022+ -0.25, fresh -0.03, fresh 2022+ -0.32). COST fresh LB +0.11, Holm .058. Opening forced pick COKE full (22 sh @ 217.65, stop 200.20, target 252.56, $384). Rebuttal: still no trade; COKE HALF, 11 sh, $192, only if the 12-01 SPY close finishes above SMA200; else no ticket. High is not a ceiling (pool near-high +0.15R vs +0.26R). P(EV>0) COKE all .997 / 2022+ .87 / fresh .96 / fresh 2022+ .81. Shrunk COKE 2022+ +0.28 vs pool +0.18. Gap-5 re-trigger in sample, no penalty. COR about 0R on fresh starts; strength is late (today s37 on daily definition). COST: half by earnings rule then halved for regime = 1 sh, $35; an eighth is 0.5 sh and cannot be filled. COST earnings since 2015: open gapped through the 2xATR stop 11% of the time. WS entries with SPY under SMA200 since 2022: +0.02R vs +0.21R above (Fisher .12), not significant. Caveat: quant EV is absolute 2xATR/2R/60s; backtester T20/STATE is excess vs SPY.
- **Backtester (bear):** nothing significant after Holm (15 tests). Ranked T20/STATE shrunk, OOS n: COST +0.37 / -0.50 n=18 (late 1-14); COKE +0.20 / -0.73 n=20 (fresh, gap-5 re-trigger); PAYC -0.38 / -0.90 n=9; COR -1.20 / -0.78 n=17; GME +0.72 n=1 no CI; TOST -2.12 / -1.81 n=12, T20 CI below 0, below the pool. Opening forced pick COST at eighth; COKE eighth at most. Rebuttal: still no trade. Quant COKE LBs all < 0 fail the pre-registered LB > 0 bar; quant n=93 / Holm .007 does not match backtester OOS n=20, Holm 1.0, CI -5.66 to +7.40, and should be reconciled before citing. +0.25R to the high is leftover stretch. No COR. Engine refusal is not what settles it. WS book still about 0R and slightly worse than 11-18: Sortino -0.015 vs SPY 0.15, CAGR +0.4% vs +9.3%, Sharpe 0.11, max DD -25.1%, net about -0.015R, 16,560 trades.
- **Research analyst (bull):** DROP OPCH (CD&R ~51% / McKesson ~49%, $32.05 cash, PR and 8-K 10-06, DEFM14A 11-09, special meeting 12-15; upside $0.42 = 0.27R; break to 10-05 close 23.37 would be about -5.2R). Opening best COR 3/5 full; COKE 1/5; COST 1/5; PAYC 2/5 only at half after reclaim of 243.10; TOST 2/5 half, do not chase; GME 1/5. Rebuttal: concede COR to 1/5, stand aside (business case holds: cheapest wholesaler 15.9x fwd P/E vs MCK 20.1 / CAH 18.9; mean target +1.97R; but T20/STATE -1.20 / -0.78, price still falling, 05-06 print -17.38% = 3.0x the stop). COKE 1/5, not at full or eighth: 11-30 close 217.65 vs 52-week intraday high 222.98 = +0.25R on the scan stop (+0.31R on 2xATR); closing high 219.99 = +0.11R; yfinance has no current analyst targets; no-news squeeze 11-24/11-25; last two May prints -15.63% and -12.00%. COST not at any size it would defend: mean target +0.15R; stretch +7.36% raw / +10.19% adjusted; trailing P/E 52.0x vs 45.8x median; typical earnings move 52% of the scan stop, worst of last 8 -6.07% = 121%; event stack FOMC 12-09 (s7), CPI and COST report 12-10 (s8), CR expiry 12-11 (s9), possible shutdown effects from 12-14 (s10). No PAYC or TOST as replacement. Macro inside every hold: FOMC 12-09, CPI 12-10, CR P.L. 119-103 expires 12-11 11:59 pm ET; as of 12-01 none of the 12 FY27 bills enacted and no new CR text.

## Forced pick (chair)
None. No trade. Quant's conditional COKE half is recorded under Dissent and was not adopted.

## Strongest reason for (best of a weak list)
COKE is the only name that passed quant's Holm bar (.007), point-estimate EV +0.48R, no earnings until about 2-17. Quant: sitting near a 52-week high has cost the pool only about 0.1R historically.

## Strongest reason against
Every COKE bootstrap LB is below 0, so it fails the desk bar. Backtester OOS since 2022 is T20 +0.20% (CI crosses 0) and STATE -0.73. COKE is on the high (0.25R to 0.31R of room); quant's $252.56 target is not an analyst number. COST has +0.15R to the mean target and a stacked FOMC / CPI / earnings / CR calendar. COR was conceded. Monday SPY close still under SMA200 on unadjusted data.

## Dissent
No dissent on no-trade. Split on the hypothetical ticket: quant would write COKE half (11 sh @ 217.65, stop 200.20, target 252.56, $192) only if the 12-01 SPY close finishes above SMA200, or COST 1 sh @ 1079.73 / 1045.18 / 1148.82, $35, if the chair preferred COST. Backtester keeps COST at eighth (quant: 0.5 sh, cannot be filled) and COKE at eighth at most. Research analyst would not take COKE or COST at any size. Chair: no trade, and would not treat the conditional COKE ticket as a go even if SPY closes above SMA200 today.

## Dropped
OPCH (cash deal). COR (conceded). GME (12-08 date unconfirmed; every path inside the hold). PAYC (below SMA50; 2 of 12 since 2022). TOST (T20 CI below 0 and below the pool).

## Account
Quant, 11-27 Schwab snapshot (Schwab API 401 on 11-30; fills and open orders not verified). Equity $88,003, about $88.9k at 11-30 closes. -14.9% since 11-17. -73.3% from the $329.4k peak (cash flows unknown). Stock legs 0.98x equity (was 2.01x). GRPN stock gone; only the 01-15-27 35C x40 at $200 remains. Concentrations: JAKK 26.5%, RSKD 2,000 sh = $20.9k (23.8%), LSAK 22.0% (6,000 sh), ESTA 16.2%, ATEX 9.5%. Nothing expires within 6 weeks; LSAK reports 02-03 first. VEEV from the 11-18 forced pick was never held (not in any snapshot 11-18 to 11-27, no order in the logs). Had it filled, quant says it would have stopped at 270.99 on 11-19.

## Strategy flag
WS book still about 0R after costs (backtester net about -0.015R, Sortino -0.015 vs SPY 0.15). Unchanged from 11-16 through 11-18.

## Outcome
To be scored. No-trade call; also score whether a 12-01 SPY close above SMA200 would have made quant's conditional COKE half the right exception.
