---
source: experiments/backtester/alloc_search_2026_11_17/
created: 2026-11-17
updated: 2026-11-17
title: "Backtest 2026-11-17: allocation search results (VT20_10 vol-target, book gate FAIL)"
type: backtest
tags: [backtest, allocation, spy, t-bills, vol-target, holdout, rulebook]
---
# Allocation search results (2026-11-17)

> 17 pre-registered SPY/T-bill allocation variants. One finalist, VT20_10 (20-day vol, 10% target). It ~~**passes** the single 2022+ holdout~~ **fails the book gate**. Sortino 1.25 vs SPY 0.99, max DD -12.6% vs -24.5%, CAGR 9.5% vs 11.0%. The drawdown cut is statistically solid; the Sortino win is not (~~Holm p 0.085~~ **P(Sortino > SPY) 0.877 / 0.855 with 4-week / 1-week circular blocks, 10k reps, so p = 0.12 / 0.15; the lower bound is below 0; Holm over 16 variants = 1.0**). **VT20_10 is an optional drawdown overlay only, not adopted. The default stays SPY buy-and-hold TR.** Review: [[quant-2026-11-17-alloc-search-review]].

Pre-registration: [[bt-2026-11-17-alloc-search-preregistration]] (`preregistration.json` sha256 f14556d5...ab26d, 17:07:56 CST). Context: [[bt-2026-11-17-edge-search]], [[rulebook-2026-11-17]], [[quant-2026-11-17-edge-search-review]].

## Timeline (actual, CST)
- 17:07:07 sanity check: SPY TR reproduced (train 14.85% / 1.209 / -33.7%; 2022+ 11.01% / 0.993 / -24.5%), and the timed book reproduced exactly
- 17:07:56 pre-registration frozen
- 17:08:00 train run; finalist frozen (`frozen_VT20_10.json` sha256 75208e60...1eac; manifest 75b06b49...1dcd). D: shows mtime 17:08:02 because the drive stores times at 2-second resolution.
- 17:08:15-17:08:16 single holdout run (no crashes, no re-runs)

## Train 2015-21, base cost (SPY TR: 14.8% / Sortino 1.21 / MDD -33.7%)
| Variant | CAGR | Sortino | MDD | Turnover/yr | Rebal |
|---|---|---|---|---|---|
| FX100 (both rules) | 14.8% | 1.20 | -33.7% | 0.14 | 1 |
| FX90 ANN / BAND5 | 13.4 / 13.6% | 1.21 / 1.20 | -30.5 / -31.7% | 0.14 | 7 / 2 |
| FX80 ANN / BAND5 | 12.1 / 12.1% | 1.22 / 1.22 | -27.2 / -27.9% | 0.13 | 7 / 3 |
| FX70 ANN / BAND5 | 10.7 / 10.8% | 1.24 / 1.23 | -23.8 / -24.4% | 0.12-0.14 | 7 / 6 |
| FX60 ANN / BAND5 | 9.3 / 9.4% | 1.26 / 1.24 | -20.5 / -21.4% | 0.11-0.13 | 7 |
| **VT20_10** | 8.6% | 1.05 | **-19.9%** | 2.15 | 66 |
| VT20_12 / VT20_15 | 9.7 / 11.2% | 1.08 / 1.15 | -22.2 / -24.8% | 1.7 / 1.2 | 50 / 36 |
| VT60_10 / 12 / 15 | 7.8 / 9.1 / 9.9% | 0.94 / 0.96 / 0.94 | -24.9 / -27.5 / -31.5% | 0.8-1.2 | 38-66 |
| COMBO_TIM_VT60_12 | 8.3% | 1.11 | -18.0% | 5.08 | 89 |

- F1: **no finalist**. Every split failed the -20% cap; FX60 ANN missed it at -20.5%.
- F2: **VT20_10** is the only F2 variant at -20% or better.
- F3: **no finalist**. DD was under the cap (COMBO -18.0%); it failed only on Sortino (1.11 < SPY's 1.21).

## Holdout, VT20_10 vs SPY TR (base cost; stress 0.34% in brackets)
| Era | CAGR | Sortino | MDD | Worst yr | SPY CAGR / Sortino / MDD |
|---|---|---|---|---|---|
| 2022+ | 9.5% (9.2) | **1.25** (1.22) | **-12.6%** (-12.7) | 2022 -9.2% | 11.0% / 0.99 / -24.5% |
| bear_rates 2022-23 | 3.6% | 0.57 | -12.6% | 2022 -9.2% | 1.6% / 0.26 / -24.5% |
| recent_current 2024+ | 13.7% | 1.67 | -12.0% | 2026 +5.8% | 18.0% / 1.67 / -18.8% |

Exposure averaged 72% SPY, with turnover of 1.9x/yr over 57 rebalances.

- ~~Success bar: **PASS** at both base and stress cost.~~ **The pre-registered bar had no significance leg and is not a book-gate pass. Book gate: FAIL.**
- Bootstrap vs SPY, 2022+:
  - ~~P(Sortino higher) is 0.875 (1-week blocks) and 0.915 (4-week); Holm p is 0.125 and 0.085.~~ **Quant's 10k circular-block bootstrap: P(Sortino > SPY) 0.877 (4-week) / 0.855 (1-week), so p = 0.12 / 0.15. The 95% CI lower bound is below 0 (−0.20 / −0.22). With one finalist, "Holm" equals the raw p. Holm over all 16 rebuilt variants is 1.0.** The earlier 0.915 / 0.875 and p 0.085 / 0.125 used 2,000 reps with block starts restricted to [0, n-L).
  - MDD difference: +3.0 to +20.9 pts with 1-week blocks, +3.0 to +18.7 with 4-week; P > 0 is 0.999 to 1.0. (Quant: +11.9 pts, 95% CI +3.0..+19.2.)
- ~~Deflated Sharpe (N = 306): 0.93 on holdout and 0.93 on train. This is inflated, because the variance across 17 near-identical allocation books is tiny.~~ **Deflated Sharpe should be computed on the edge over SPY, not on absolute Sharpe. Against SPY the DSR is 0.18 / 0.14 / 0.13 at N = 17 / 127 / 306. The 0.93 figure tests absolute Sharpe against a zero-return null, which is the wrong test.**
- Train for reference (2015-21): P(Sortino higher) is only 0.20 to 0.26. VT20_10 trailed SPY on a risk-adjusted basis in 2015-21.
- Consistency vs SPY:
  - It beat SPY in 1 of 5 holdout years and in 12% of rolling 12-month windows (train: 1 of 7 years, 23% of windows).
  - Its rolling 12-month return was positive 92% of the time in the holdout (SPY 91%) and 75% in train (SPY 91%).

## Why it works
~~Big losses come in clusters, and high recent volatility predicts more of it. Cutting SPY when 20-day vol is high moves money to T-bills before most of a slow bear like 2022, where exposure averaged about 60%. When vol is low the book is near 100% SPY, so it keeps most of the calm upside. It wins by losing less. It does not beat SPY year to year, and in calm bull years it lags.~~

**Most of the 2022+ Sortino edge is lower exposure plus ~4% cash yield, not timing.** A constant 72% SPY/BIL mix scores Sortino 1.107, and a beta-matched 60% mix scores 1.195 (vs VT20_10's 1.253). Against T-bills the timing edge shrinks to +0.08 and is not significant (P 0.64). In train 2015-21, vol timing lost to an exposure-matched mix (constant 78.8% Sortino 1.220 vs VT20_10's 1.046): the 2018 and 2020 V-shaped rebounds came while it was underweight.

## Caveats
- ~~2008 is untested: no cached data before 2013. The -20% cap rests on train -19.9% (the 2020 crash got through the monthly lag almost to the cap) and holdout -12.6%.~~ **There is no hard 20% drawdown cap.** On 1993-2026 history (approximate, out of cache; yfinance SPY TR with ^IRX cash), VT20_10's max DD is **-26.7% (2000-02) and -24.1% (2008)**. Train MDD sat at -19.9% only by 0.1 pt. The 2020 crash got through the monthly lag and hit -20.0%.
- **Fragility:** a d-3 vol lag fails the train cap (−22.2%), as does a 10.5% target (−20.8%).
- Monthly rebalancing with a 1-day lag means a gap crash like Feb-Mar 2020 can hit at full weight.
- The holdout is short (4.9 years) and contains a single bear. The Sortino edge is not significant, and it reversed on train 2015-21.
- The fixed-split DD ratios are near-mechanical. Survivorship does not apply to SPY.
- Trials: 17 here, 306 cumulative. Holdout shots today: 3.

## Plan (draft for Sam)
~~If a hard 20% drawdown cap matters more than the last 1.5-6 points of CAGR, run **VT20_10**.~~ **Do not adopt VT20_10 as the default.** The default stays SPY buy-and-hold TR. VT20_10 is acceptable only as an optional drawdown overlay if Sam wants roughly half of SPY's drawdown and will accept about 1.5-2 pts/yr of CAGR cost, with an honest expectation of **-25% to -27% in a 2000/2008-type bear**, not a 20% cap.

The rule, if used as that overlay: on the first trading day of each month, compute SPY's 20-day realized vol (stdev of the last 20 daily close-to-close log returns × sqrt(252)), using closes through two sessions before that day. Set SPY = min(100%, 10% / vol) of the account and put the rest in BIL or T-bills. Trade at that day's open and make no other trades that month. Expected cost vs buy-and-hold: about -1.5 pts/yr CAGR in 2022+ and -6.2 pts/yr in 2015-21. Turnover is about 2x/yr; at 0.34% costs the holdout figures still stand, but the book gate still fails. As of the 11-16 close, 20-day vol is 23%, so if it stays there the 12-01 weight would be about 43% SPY (November was 99%; the rule actually uses the 11-26 close). If Sam wants maximum long-run return and can sit through SPY's own drawdowns, stay with buy-and-hold. Sam decides; rulebook not edited.

## Correction after quant review (2026-11-17 23:56 CST)

From [[quant-2026-11-17-alloc-search-review]]. Freeze order, hashes, lookahead, and the holdout figures themselves were verified (rebuild matches to the 4th decimal). The changes above are wording and inference, not a rerun.

- **Book gate: FAIL.** P(Sortino > SPY) 0.877 / 0.855 (4-week / 1-week, 10k circular reps), so p = 0.12 / 0.15 and the lower bound is below 0. Holm over the 16 variants = 1.0. With one finalist, the earlier "Holm p 0.085 / 0.125" is just the raw p from 2,000 restricted-start reps.
- **Most of the edge is exposure plus ~4% cash yield:** constant 72% SPY/BIL mix Sortino 1.107; 60% mix 1.195; vs T-bills the timing edge is +0.08.
- **Fragility:** a d-3 lag or a 10.5% target fails the train cap.
- **Long history:** 1993-2026 max DD -26.7% (2000) / -24.1% (2008). Every "hard 20% cap" claim is struck.
- COMBO_TIM_VT60_12 was also under the train cap (−18.0%); it failed only on Sortino. The F2 line was already correct ("only F2 variant").
- Deflated Sharpe on the edge over SPY is 0.13-0.18, not the 0.93 absolute-Sharpe figure. Train is 2015-21.
- **Status:** VT20_10 is an optional drawdown overlay only, not adopted. The default stays SPY buy-and-hold TR.

## Related Pages
- [[bt-2026-11-17-alloc-search-preregistration]] - frozen plan for this run
- [[quant-2026-11-17-alloc-search-review]] - quant review (book gate FAIL; long-history DD; exposure/cash decomposition)
- [[bt-2026-11-17-edge-search]] - signal search that came up empty
- [[rulebook-2026-11-17]] - current plan (SPY buy-and-hold TR)
- [[quant-2026-11-17-edge-search-review]] - long-history DD warning

---

*Last compiled: 2026-11-17 23:56 CST*
