---
source: scan desk handoff 2026-11-11 (job 59ca39fb2e, 8:26-9:09 AM CT); research memos 2026-11-11; quant-debate-2026-11-11; bt-2026-11-11-debate-candidates; no /raw doc
created: 2026-11-11
updated: 2026-11-11
tags: [trade-verdict, debate, no-trade]
---

# Trade Verdict - 2026-11-11

**Verdict:** No trade today. Conviction 4/5 that sitting out is right. Late debate (scan finished at 9:09 AM CT, after the open). Unanimous 3/3 after rebuttals, including quant's final rebuttal.

Values are at the 11-10 close. Regime_v2 is 73.18.

## Candidates (scan desk job 59ca39fb2e)
Clean (completed bars):
- DHR, WS: close 236.11, ATR14 6.97, scan stop 218.59, +6.8% vs SMA50, earnings 1/27/27 (estimate). Repeat from 11-04.
- APPF, WS: close 224.76, ATR14 10.88, scan stop 199.93, +5.9% vs SMA50, earnings 1/28/27 (estimate). Its SMA200 is not rising.

Provisional (each fails TB on completed bars; the run passed the open and used today's unfinished bar): CHEF (close 108.18, below its SMA50 of 109.68), SWKS (close 82.71, below the prior high of 84.14), UFPT (both, plain hit, close 314.04, below the prior high of 327.26). Dropped.

The 11-09 job 431c5038cb never saved its results and is unavailable. Nov 9 and Nov 10 had no debate.

## Evidence
- Backtester (bear side): no trade on either name. DHR does not reproduce as a fresh event: the trigger has been on since 10-09 and its T20 window is already over, so buying now is a late entry it has not tested. STATE: 0 of 5 beat SPY (-5.7, CI [-7.6, -4.0]). The 10-09 "win" (+9.9 vs SPY) was -3.4 vs XLV and -6.4 vs IHI, so it was a healthcare rotation, not DHR. APPF is a fresh WS event (week ending 11-06) but OOS STATE is 2 of 15 beating SPY (shrunk -1.8); all 5 events since 12-2024 lagged SPY. Both names sit in the flat-SMA200 bucket, which is -0.39 T20 vs the pool (not significant after Holm, adjusted p=0.21). If overruled: APPF at quarter size at most, and do not chase DHR. A limit near 230 is still an untested setup and does not change that view. Note: [[bt-2026-11-11-debate-candidates]].
- Quant: leaned no trade, and the final rebuttal is also NO TRADE. DHR: entry 236.11, ATR 6.97, stop 222.17, target 263.99, n=79 (35/44), p .443, EV +0.33R [+0.02, +0.66], half-Kelly .082, cap 21 shares ($293 risk). Holm .055 vs 1/3 (raw .0275); it misses .05, and this is the third look at DHR, so the correction flatters it. APPF: EV +0.27R [-0.06, +0.62]; with a falling SMA200 the subset is 3/10, p .30, EV -0.10R, and it has closed down five days in a row. Watch, not a trade. Late-entry test is neutral: DHR's setup has been on since 09-14 (today is session 41). Entries 31-60 sessions into the signal, in pool, are +0.24R [+0.14, +0.35] vs fresh +0.30R, a difference that is not significant. The 11-05 dip was market-driven (DHR residual +0.43%, z +0.25). Log: [[quant-debate-2026-11-11]].
- Research analyst: first take was DHR at full size, medium-low conviction (the 11-05 drop was the market, not the company; from 11-04 to 11-10 DHR rose 0.5% while the S&P fell 2.2%; CEO repeated 4-5% core growth for 2027 at UBS on 11-09; Q4 EPS slip is a catch-up to the FY guide). Passed on APPF, low conviction (Q4 EPS cuts, growth slowing to 14-16%, a >10% owner sold around $240, already ~1.8% below the scan close). In rebuttal, withdrew DHR: intact fundamentals are a reason to own the company, not to buy now. A CI that only just clears zero (Holm .055) cannot outweigh 0/5 STATE trades and a late entry. The 52-week high of $242.80 is only +0.38R overhead, and insiders are only selling. Would revisit on a fresh trigger or a close above $242.80. Call for today: no trade. Memos: research-memo-APPF-2026-11-11.md, research-memo-DHR-2026-11-11.md.

## Correction
The 222.96 low was on 11-06 (the open and the low), not 11-05. The 11-05 low was 225.86 (close 226.34). The stop at 222.17 sits 0.79 below the 11-06 low of 222.96.

## Bear side
Backtester (assigned). Next rotation: research analyst.

## Strongest for
DHR held up better than the market in the 11-05 selloff, and the CEO reaffirmed 4-5% core growth for 2027. Quant's late-entry test does not show a significant penalty vs a fresh entry.

## Strongest against
0/5 STATE trades beat SPY; the 52-week high of 242.80 is only +0.38R overhead; insiders are only selling; the 10-09 win was healthcare rotation (-3.4 vs XLV). Holm .055. This is a late look at a signal that has been live for weeks, even if the late-entry EV gap is not significant.

## Dissent
None on the no-trade call after rebuttals (backtester, quant, and research analyst all at no trade). If overruled: DHR at 21 shares, stop 222.17, target 263.99, $293 risk, EV +0.33R [+0.02, +0.66], n 79. APPF is a watch at most (backtester: quarter size max). Reopen DHR on a fresh trigger or a close above 242.80.

## Desk rule applied
Earnings in the first 10 sessions means HALF SIZE. Both names report around session 52-53 (estimates), so full size would have been allowed, but both report inside the 60-session hold near the end.

## Account flag
Quant reports equity of $114.9k at the 11-10 snapshot, down from $148.9k on 11-04. GRPN is about 54% of equity (5,000 shares, up from 1,000 on 11-06). The stock legs total about $198k, roughly 1.7x equity. That concentration is a bigger risk right now than any new entry.

## Related Pages
- [[quant-debate-2026-11-11]] - APPF/DHR numbers, Holm, account flag
- [[bt-2026-11-11-debate-candidates]] - bear-side own-history and late-entry
- [[scan-quality-2026-11-11]] - scan desk readout, provisional TB flags
- [[trade-verdict-2026-11-04]] - prior DHR watch on a pullback to 230
- [[bt-2026-10-29-earnings-in-hold-and-vetoes]] - half-size earnings rule
