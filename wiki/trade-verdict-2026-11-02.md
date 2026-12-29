---
source: scan desk midday rescan 2026-11-02 (job 174805e7cc); research memos 2026-11-02; quant-debate-2026-11-02; no /raw doc
created: 2026-11-02
updated: 2026-11-11
tags: [trade-verdict, debate, no-trade]
---

# Trade Verdict - 2026-11-02

**Verdict:** No trade today. Conviction 5/5. Late debate (scan desk midday rescan). Unanimous.

## Candidates (scan desk job 174805e7cc, 12 names)
INSW (WS), KFY (TB), OKTA (WS), DHR (WS), STBA (both), RGEN (WS), HWC (TB), SEIC (TB), FULT (both), WOR (both), WSBC (TB), BDX (WS). Live Schwab data. HWC and SEIC TB signals were intraday-bar artifacts and fail on completed bars; KFY's TB signal was real.

## Evidence
- Research analyst (bear side): no top pick to take. Withdrew BDX in debate (priced at the 52-week high into a 11-05 guide, Alaris overhang). INSW reports 11-05 (confirmed); the quarter was already pre-released, and spot tanker rates look cyclically peaked. KFY cheap, but no catalyst before a mid-December print (unconfirmed).
- Quant: best is INSW at half size, EV +0.43R [+0.08, +0.79], n=65, entry 106.05, stop 93.97, target 130.21, 23 shares, $278 risk. Nothing survives Holm (INSW best at 0.137). INSW and RGEN are below their 50-day, so they fail the setup's own close > SMA50 check at these entries. Log: [[quant-debate-2026-11-02]].
- Backtester: no setup beats its pool except INSW's T20 (+4.5% shrunk, Holm p=0.007), which is tanker beta (0.91 to the basket, residual -8.3% over 20 days). INSW's last WS event was 07-03, so the signal is stale. DHR STATE is significantly negative. The bank cluster (STBA/FULT/HWC/WSBC) is one bet (rho 0.82, N_eff 1.2). Note: [[bt-2026-11-02-debate-candidates]].

## Bear side
Research analyst (assigned).

## Strongest for
INSW at half size: entry 106.05, stop 93.97, target 130.21, 23 shares, $278 risk, EV +0.43R [+0.08, +0.79]. Earnings 11-05 (session 3) force half size under the 10-29 rule.

## Strongest against
Tanker beta (0.91 to the basket, residual -8.3% over 20 days); stale signal (last WS 07-03); below its 50-day; Holm 0.137. Nothing else survives correction.

## Dissent
None; all three recommended no trade. If overruled, INSW at half size as above. KFY (full cap, EV +0.25R, CI includes 0) was the next name, not a trade.

## Desk rule applied
Earnings in the first 10 sessions means HALF SIZE, not a veto (INSW, BDX on 11-05). RGEN had already reported on 10-27, so full size.

## Outcome check (due around 2026-12-02)
INSW hypothetical from 106.05 (stop 93.97 / target 130.21), half size 23 shares, $278 risk.

## Outcome (scored 2026-11-11; yfinance unadjusted daily OHLC; the 11-11 bar is partial and was not used)
The stop resolved the hypothetical before the 12-02 check. On 2026-11-10 INSW opened at 93.28, already through the 93.97 stop (low 91.15), so the fill is the open at 93.28: -12.04% / -1.06R vs SPY -0.29% (excess -11.75pp). The 11-05 earnings session low was 94.13, $0.16 above the stop. No-trade avoided the stop; the half-size rule would have limited the loss if the name had been taken.

## Related Pages
- [[quant-debate-2026-11-02]] - 12-name EV ranking
- [[bt-2026-11-02-debate-candidates]] - own-history and tanker-beta test
- [[scan-quality-2026-11-02]] - scan desk midday rescan
- [[bt-2026-10-29-earnings-in-hold-and-vetoes]] - half-size earnings rule
- [[trade-verdict-2026-10-29]] - prior verdict
