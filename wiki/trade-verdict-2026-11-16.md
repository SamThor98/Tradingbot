---
source: scan desk handoff 2026-11-16 (job cd09477fcb, rescan after dashboard restart); research memos 2026-11-16 (CACI, TTEK, DHR, GME); quant-debate-2026-11-16; bt-2026-11-16-debate-candidates; no /raw doc
created: 2026-11-16
updated: 2026-11-16
tags: [trade-verdict, debate, no-trade]
---

# Trade Verdict - 2026-11-16

**Verdict:** No trade today. Conviction 4/5. Late debate (rescan after the dashboard restart; scan desk replied 9:04 AM CT). Unanimous 3/3; all three name CACI as the forced pick. Backtester had the bear side (research analyst is next).

Values are at the 11-13 close.

## Candidates (scan desk job cd09477fcb, all WS-only, completed bars)
| Name | Close | Scan stop | vs SMA50 | ATR14 | Earnings | Trigger |
|---|---|---|---|---|---|---|
| CACI | 642.22 | 576.59 | +2.3% | 26.25 | 1/20 (est.) | fresh, week ending 11-13; SMA150 < SMA200 |
| DHR | 233.02 | 216.83 | +4.7% | 6.47 | 1/27 | carried since 10-09 |
| GME | 25.85 | 23.14 | +6.6% | 0.92 | 12/8 (half size) | carried since 10-23; Beneish flag, z 2.35 |
| TTEK | 38.83 | 35.31 | +7.7% | 1.59 | 1/27 | carried since 10-23; reported 11-11 |

Excluded by scan desk: ABNB (TB confirmed, +10.4% stretched), CHRD (z 1.34), HNI (z 1.35). Provisional list empty.

## Specialists
- **Quant:** nothing clears (Holm < .05 plus bootstrap lower bound > 0 in 2022+ or fresh). TTEK Holm .034 but 2022+ 9/29, EV -0.07R; fresh 5/15, 0.00R. DHR 2022+ 5/15, 0.00R (5th look, falling SMA200). GME weakest (real R -0.30, 11/24 stops gapped). CACI only name positive since 2022 on both counts (16/36 +0.33R; fresh 7/17 +0.24R), Holm .052. Forced: CACI 7 sh, 642.22 / 589.72 / 747.22, $368 risk.
- **Backtester (bear):** WS pool OOS fresh T20 -0.33, STATE -0.86; Sam's 20-day scale-out book ~0.00R net, CAGR +1.4%, trips 20% DD stop 2022-09-23 vs SPY +12.5%. Late-entry buckets all negative; none of 48 OOS tests survive Holm. CACI T20 +0.23 shrunk (n 19), STATE -1.17 (8/20), own-book max DD -26.8%. TTEK -0.58/-0.75; GME pool prior; DHR STATE -2.30, 0/5, below pool after Holm. Forced: CACI quarter size.
- **Research analyst (bull conviction):** CACI 3, TTEK 2, DHR 2, GME 1. Stopgap funding expires Fri 12-11 (session 19), ~50% shutdown odds (Capital Alpha via Breaking Defense 11-05); hits CACI/TTEK hardest - exit by 12-11 close if no extension. CACI Q1 beat-and-raise (book-to-bill 2.0x, FY27 EPS guide $33.18-34.08) but 16.7x fwd, net debt ~3.6x EBITDA, -11% on 11-04/05 with no news. TTEK 4th straight post-earnings fade, wait for reclaim of pre-print close. DHR withdrawal stands.

## Strongest reason for
CACI: the only fresh trigger and the only name positive since 2022 under both counting rules, with a fundamental beat-and-raise.

## Strongest reason against
No significant edge anywhere; CACI's STATE excess is negative, its own book fails the 20% drawdown guardrail, and a possible shutdown lands at session 19.

## Dissent
None on no-trade. Size split on the forced pick: quant full cap (7 sh), backtester quarter size, research analyst bull 3/5 with a 12-11 exit plan.

## WMG watch (from 11-13)
Confirmed: closed 32.30 on 11-13 (>= 32.17), below 20-day high 33.17. At 32.30: stop 30.51, target 35.88, half size 77 sh, $138 risk. Earnings 11-19 (session 4). Quant passes into earnings; backtester passed ahead of earnings on 11-13. No trade before 11-19.

## Strategy flag for Sam
Backtester: the WS book on Sam's objective is ~cash after costs and far worse than SPY since 2022; question whether WS should keep feeding the debate.

## Account
Equity $114.6k (11-13 snapshot), GRPN 54.1%, new RSKD 1,000 sh, book correlation to SPY .82.

## Outcome
To be scored.