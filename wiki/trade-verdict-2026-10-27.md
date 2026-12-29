---
source: scan desk handoff 2026-10-27 (job 6089c1d034); no /raw doc
created: 2026-10-27
updated: 2026-11-11
tags: [trade-verdict, debate, no-trade]
---

# Trade Verdict - 2026-10-27

**Verdict:** No trade today. Conviction 4/5.

## Candidates (scan desk job 6089c1d034)
PAYX (WS), ADUS (WS), FBNC (BOTH), CRM (WS), CACI (WS), TTEK (WS), NTNX (BOTH), BDX (WS), RLI (WS), PKG (BOTH). No pending cash deals (research analyst, EDGAR check). Scan prices were Oct 26 closes.

## Evidence
- Backtester: no name has a supporting record; NTNX, CRM, ADUS vetoed; PKG not a both entry (TB 8/4, WS 10/23), n=3 OOS. Correction: the pooled both-signals edge (+0.38) from 10-22 is likely a lookahead artifact; lookahead-free both is no better than WS alone. Note: bt-2026-10-27-debate-candidates.md
- Quant: best PKG at half size (live 253.88 / 243.54 / 274.55, p 0.42, EV +0.27R, CI -0.04 to +0.60), then downgraded to pass in rebuttal. Log: quant-debate-2026-10-27.md
- Research: top pick PKG (medium); bear case: Q4 guide $2.81 vs Q3 $3.04, interest expense $32.3M vs $19.3M, 7% above 50d, no catalyst in hold.

## Bear side
Research analyst (assigned; rotated from backtester on 10-23): stand aside or wait for a pullback to the 50d or the Q4 report.

## Strongest for
PKG: best fundamentals, clean cash flow, only executable live trigger.

## Strongest against
No tested edge; PKG CI includes 0 and 10 names were tested at once.

## Dissent
None material. If anything is taken: PKG tracking size, entry ~253.88, stop 243.54, target 274.55, 19 shares ($5k per-ticker cap), conviction 1/5.

## Correction note
The 10-22 and 10-23 verdicts cited the pooled both-signals edge. That edge is unproven (lookahead). Both verdicts were no-trade, so conclusions stand.

## Outcome check (due 2026-11-03)
PKG from 253.88 (stop 243.54 / target 274.55).

## Correction (2026-10-27)
The pooled both-signals edge (+0.38% vs SPY) cited in earlier verdicts was a lookahead artifact (about +0.7pp premium). Backtester's lookahead-free rerun (OOS 2022-26, n~4,000, vs SPY): T20 -0.23% (CI -0.86 to +0.43), STATE_TB -0.32%, STATE_WS -0.90%. Both minus WS-only on T20 is +0.13pp (CI -0.32 to +0.60), not different from zero. There is no both-signals edge. This verdict was no-trade, so the conclusion stands. See bt-2026-10-27-both-lookahead-free.md.

## Outcome (scored 2026-11-11; yfinance unadjusted daily OHLC through the 11-10 close)
Due date was 2026-11-03; this check is late. Entry at the 10-26 close (scan price). A gap through a level fills at the open. The 11-11 bar is partial and was not used.

| Ticker | Entry / Stop / Target | Result | Exit | Return % / R | vs SPY |
|---|---|---|---|---|---|
| PKG | 253.88 / 243.54 / 274.55 | STOP 11-05 (open 259.86 was above the stop, low 242.11, fill at 243.54) | 243.54 | -4.07% / -1.00R | +0.16pp |

SPY from the 10-26 close (765.37) to the 11-05 exit (733.00) was -4.23%, so the stop roughly matched the market. The dissent (PKG tracking size, 19 shares) would have been stopped on the 11-05 selloff. No-trade avoided a -1.00R hit. After the stop the stock recovered (11-10 close 254.23, near entry), but the model exits at the stop.
