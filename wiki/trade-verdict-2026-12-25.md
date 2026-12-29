---
source: scan desk handoff 2026-12-25 (job e24c8bc08a, 51 completed-bar names on 12-24 close, yfinance fallback, degraded); /workspace/memos/quant-2026-12-25.md; /workspace/memos/bt-2026-12-25.md; /workspace/memos/research-2026-12-25.md; no /raw doc
created: 2026-12-25
updated: 2026-12-25
tags: [trade-verdict, debate, no-trade]
---

# Trade Verdict - 2026-12-25

**Verdict:** No trade for the Mon 12-28 open. Conviction 5/5. Unanimous 3/3 after rebuttals. Research analyst had the bear side; quant argued the bull case for AMG in rebuttal. Quant is next on the bear side.

Values are at the 12-24 close (holiday half-day; market closed 12-25). Session 1 = 12-28; the 60-session hold ends about 2027-03-24.

## Regime

The gate was closed from the 12-04 close through 12-22 (blocked scans 12-07 to 12-22; 12-23 no scan, dashboard down; 12-24 held over adjusted-vs-unadjusted basis). On 12-24, SPY closed at 740.23, above its unadjusted SMA200 of 737.04 (+0.43%; first close above on this basis after 14 below) and its adjusted SMA200 of 732.85. IWM was 268.07, below its SMA200 of 280.38. Quant: since 1993, thin crosses (<1%) fell back below within 10 sessions 73% of the time [62, 82]; candidate trades entered at <1% cushion had EV -0.38R vs -0.06R.

## Candidates

51 names (36 WS, 10 TB, 5 both); full table in /workspace/memos/scan-2026-12-25.md. Excluded by scan desk: TXNM (cash buyout) and 10 names stretched more than 8%. No earnings inside 10 sessions (TDY is the earliest, at s16). 49 of 51 report inside the hold.

| Ticker | Setup | Close | Scan stop | Earnings | Outcome |
|---|---|---|---|---|---|
| AMG | WS | 384.26 | 350.59 | ~02-11 est. | Forced pick, 1 sh |
| CME | WS | 321.96 | 305.86 | 02-03 confirmed | Research's forced pick; 60s excess LB -10.70 |
| EAT | TB | 219.72 | 196.49 | ~01-27 est. | Backtester's opening forced pick, withdrawn; STATE LB +2.12 raw, Holm .78, 2024-driven |
| RCL | WS | 309.44 | 283.58 | ~01-26 est. | Quant backup; LB -9.01 |
| LTC | TB | 45.12 | 42.74 | ~02-23 est. | Quant backup; active ATM (research caution) |
| ICE | WS | 181.88 | 172.79 | ~02-04 est. | Research most-wanted; 3/12, -0.38R since 2015 |
| LMT | WS | 624.79 | 593.21 | ~01-26 est. | Research most-wanted; 3/13; typical earnings move 6.30% > 5.1% stop |
| PVH, DXC, H, SJM, KHC, MTCH, CCI | - | - | - | - | Research DISQUALIFY: shrinking latest-quarter revenue |

Backtester flags: KHC/SPNT/CNK/EPR/VRSK TB labels did not reproduce. Holm hits (PVH, CLX, CCI) are all below the pool.

## Forced pick (not recommended)

AMG long, 1 sh @ 12-28 open (384.26 ref, same distances), stop 350.59 (scan stop), target 451.60 (2R), about $34 risk. Chair sized to backtester's quarter, given the thin SMA200 cushion and IWM below its 200-day.

## Strongest reason for

AMG has the best 60-session excess LB of the 51 (-0.87%) and the best shrunk EV (+0.19R; P(+2R) .40, 6/13). Earnings fall at about s32. Fundamentals are clean: Q3 revenue +12.7%, record AUM $973.9B, a director bought 2,500 sh at $400 on 11-12, no insider sales, $775M of buybacks YTD.

## Strongest reason against

Nothing clears the bar (0/51 with an excess-over-SPY LB above 0; pooled 222/841, EV -0.21R). The regime is a 0.43% cushion set on a holiday half-day, with median volume at 0.32x. AMG ranks 20/51 for backtester: T20 shrunk -0.02, LB -2.87, sign flip vs in-sample, below SMA50 (no WS edge there), the partial week closed 0.19% above the 10-week, 12-24 volume 0.48x, beta 1.03. Regime re-entry shows no edge (6 OOS events). Data was degraded and Altman/Beneish null.

## Dissent

None on the call. Forced size split: quant 3 sh ($101, 0.11% of $88,003 equity), backtester 1 sh ($34, 1/5), chair took 1 sh. Research would force CME at half size instead (confirmed 02-03 earnings, typical move 1.46% inside a 5.0% stop, beta about -0.06, tokenization dates) but rates it worse than no trade.

## Debate notes

- Research flip conditions: SPY at least 1% above SMA200 (~744.41+) for 3 sessions on normal volume from 01-04; a breakout or retest on above-average volume; CME/CBOE earnings without stop gaps; appropriations or a new CR before 03-19; no adverse filings.
- Quant rule proposal: half size until SPY closes at least 1% above its SMA200 or holds above it for 5+ sessions.
- IWM<SMA200 pause (v2.1 / K0): forward paper tracking only, not a live rule; noted, not applied.
- Backtester rebuilt its method on the box (Sam's PC offline); reproduces 12-04 within about 0.1 pp.

## To score

By about 2027-03-24, quant P(+2R first): AMG .40, RCL .44, LTC .41, EAT .39, COR .38, ALRM .48. Score AMG 1 sh against 350.59 / 451.60, and CME against 305.86 / 354.16 (2R) as research's alternative.

No orders placed, staged or cancelled. Sam executes.
