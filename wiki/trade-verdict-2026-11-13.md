---
source: scan desk handoff 2026-11-13 (job 85de6a1465, 9:28-10:08 AM CT on-demand rerun after dashboard restart); research memos 2026-11-13 (MRK, BIO, ANF, DHR, BEAR-SUMMARY); quant-debate-2026-11-13; backtester WS history 2026-11-13; no /raw doc
created: 2026-11-13
updated: 2026-11-13
tags: [trade-verdict, debate, no-trade]
---

# Trade Verdict - 2026-11-13

**Verdict:** No trade today. Conviction 5/5 that sitting out is right. Late debate (scan finished 10:08 AM CT, after the open). Unanimous 3/3 after rebuttals; fallback is none (no consensus name).

Values are at the 11-12 close. Regime_v2 is 70.45. Research analyst had the bear side (quant is next).

## Candidates (scan desk job 85de6a1465, all WS-only, completed bars)
| Name | Close | Scan stop | vs SMA50 | ATR14 | Earnings | Trigger onset (weekly) |
|---|---|---|---|---|---|---|
| BIO | 370.48 | 333.71 | -0.8% | 13.65 | 2/11 | fresh, week ending 11-06 |
| MRK | 146.95 | 136.25 | +0.5% | 4.46 | 2/2 | week ending 10-30 (2 weeks old) |
| ANF | 150.49 | 129.41 | +1.5% | 7.85 | 11/24 | carried (session 68 per quant) |
| DHR | 232.16 | 215.30 | +4.5% | 6.45 | 1/27 | carried since week ending 10-09 |
| TOST | 33.52 | 31.45 | +5.2% | 1.43 | 2/11 | fresh |
| GME | 25.62 | 23.95 | +6.2% | 0.946 | 12/8 | - |
| MDT | 100.99 | 97.07 | +8.0% | 2.56 | 11/24 | - |

Provisional (excluded): WMG TB/both, failed completed-bar check, Altman z 1.06.
Scanner oddity: BIO and MRK did not appear in the 11-11/11-12 weekly jobs although the 11-06 week was complete (scan desk investigating).

## Specialists
- **Quant:** gap-adjusted EV ANF +0.38 [-0.02,+0.80] Holm .116; BIO +0.38 [+0.05,+0.73] Holm .102 but fails close > SMA50 (370.48 vs 373.38); DHR +0.32 Holm .137; GME +0.08, MRK -0.01, MDT -0.11, TOST -0.24. Nothing clears. After rebuttal: with block bootstrap and fresh-starts only, nothing clears; DHR 2022+ EV 0.00R (fresh 4/12), dropped as forced pick. If forced: ANF half size, 16 sh, 150.49 / 134.79 / 181.89, $251 risk. Never BIO + DHR together (corr .71).
- **Backtester (OOS 2022+, shrunk excess vs SPY, T20/STATE; pool -0.3/-1.0):** MRK -0.8/+0.2 (8/16), ANF +0.2/+14.9 (n 5/4, one 2023 run), GME pool prior only, DHR -0.2/-2.4 (0/5), MDT -1.6/-2.2, TOST -2.4/-1.9, BIO -1.8/-3.4 (1/7). SMA200-not-rising and stretch splits not significant. Forced pick MRK at quarter size at most; still passes.
- **Research analyst (bear):** MRK 3, BIO 4, ANF 5, DHR 4, TOST 3, GME 4 (disqualifying: deal/meme flows), MDT 3. Against MRK: FY27 EPS est. -6% in 60 days (16 cuts in 7 days), no FDA catalyst until 3-22-27, EVP $8.6M sale filed 11-12, 8/16 OOS is a coin flip. Macro: 10y 5.10% (high, not a new shock vs 5.2-5.3% early Oct); Fed hiked in Sept, held 10-28 (10-2), ~80% Dec hike priced; NVDA CEO resigned 11-12 (CFO interim), NVDA reports 11-17; Thanksgiving week (ANF/MDT 11-24, GDP/PCE 11-25, close 11-26).

## Strongest reason for
MRK: largest OOS sample (n 16), only name not below pool on STATE, rising SMA200, low stretch, lowest gap risk.

## Strongest reason against
Nothing beats the pool on fresh OOS events; most signals are carried (DHR, ANF); the fresh one (BIO) fails close > SMA50 and is 1/7 OOS.

## Dissent
No dissent on no-trade. Fallback split: backtester MRK quarter size; research analyst MRK over DHR/BIO but stand aside; quant ANF half size, not DHR.

## Watch
MRK on a fresh weekly trigger; BIO on a close back above SMA50 (373.38). DHR reopen rule from 11-11 (fresh trigger or close > 242.80) still stands.

## Account
Equity $115.96k (11-12), GRPN 52.6% of equity, book correlation to SPY .82.

## Process notes
- Quant and backtester reconciled event definitions: quant's n (INSW 65, DHR 79) is a daily re-entry trend template; fresh starts give 20 and 30, near backtester's 21 and 33. Proposed shared definition in [[event-definitions]] (quant objects to Sortino as primary metric; wants late setups bucketed by sessions since onset).
- Backtester cache maps TOST to XLK; should be XLF.

## Addendum - WMG (Sam's request, 11:31 AM CT)
**Verdict:** No trade. Conviction 4/5. Quant (bear) PASS, backtester no trade, research analyst bull 3/5 but prefers a fresh trigger after earnings.
- Setup: provisional TB/both, failed completed-bar check (11-12 close 31.67 < 11-11 high 31.92). Backtester: no TB event on completed bars; confirmation needs close >= 32.17. Earnings Thu 11-19 (session 4-5, half size), ex-div $0.20 11-20.
- Quant: ATR14 0.879; at 31.67 stop 29.91, target 35.18, half size 78 sh, $137 risk. Own trend setup 2022+ 2/20, EV -0.70R; today's shape 2/17; confirmed breakouts 3/9, EV 0.00R. 44% of earnings days traded >= 2 ATR lower intraday. Correlation to book 0.04, beta 0.40.
- Backtester: WMG own TB OOS T20 vs SPY -3.93% (n=6), shrunk -1.74; pool confirmed -0.24 vs provisional -0.48; Altman z split not significant. Scanner z uses a single quarter of EBIT/sales, reads low. Note [[bt-2026-11-13-wmg-tb]].
- Research analyst: z mostly an artifact ($3.0B accrued royalties, -$1.07B buyout deficit); BBB-/Ba1, net debt ~2.4x OIBDA, no maturities before 2028; CFO seat vacant, former CFO Form 144 sales. Memo research-memo-WMG-2026-11-13.
- Strongest for: fundamentals beat the z-score; diversifier. Strongest against: poor own-name record, no confirmed breakout, earnings inside the hold.
- If it confirms (close >= 32.17) before 11-19: quant half size (~78 sh, stop ~30.17, target ~35.44); backtester quarter at most and still passes.

## Outcome
To be scored.