---
source: n/a (quant agent independent review; experiments/backtester/alloc_search_2026_11_17/ (alloc.py sha256 01dfe5fd...bb9dbe); read-only Python/PowerShell on DESKTOP-B7O4H9H; independent rebuild on the quant box (/workspace/alloc_audit: eng.py, main.py, part2.py, part3.py, part4.py) from yfinance SPY OHLC + dividends, BIL close + distributions, and ^IRX 13-week T-bill; nothing written on the PC except this page and its index line)
created: 2026-11-17
updated: 2026-11-17
title: "Quant review 2026-11-17: allocation search (17 variants), VT20_10 vol-target holdout"
type: review
tags: [quant, review, allocation, vol-target, holdout, pre-registration, drawdown, multiple-testing, deflated-sharpe, bootstrap, sortino, spy, t-bills]
---

# Quant review: allocation search, VT20_10 vol-target (2026-11-17)

> **Book gate: FAIL. Freeze order, rebuild and lookahead: all clean.** My own engine on independent yfinance data reproduces VT20_10 to the 4th decimal: holdout 2022+ CAGR 9.46%, Sortino 1.253, MDD -12.59%; stress 9.15% / 1.215 / -12.67%. The drawdown cut is real (+11.9 pts, 95% CI +3.0..+19.2). **The Sortino win is not significant:** P(beat SPY) 0.88 (4-wk blocks) / 0.85 (1-wk), so p is 0.12 / 0.15 and the lower bound is below 0. **Most of the edge is lower exposure.** Zero-MAR Sortino rises whenever you hold cash that yields 3.9%/yr. A constant SPY/BIL mix at the same 72% average weight gets 1.107, and a beta-matched 60% mix gets 1.195. Against T-bills, the edge shrinks to +0.08 (P 0.64). **The -20% cap does not hold:** on 1993-2026 history (approximate), VT20_10 drew down -26.7% in 2000-02 and -24.1% in 2008. Recommendation: **do not adopt it as the default.** SPY buy-and-hold TR stays the default. It is acceptable as an optional overlay only if Sam wants roughly half of SPY's drawdown and accepts about 1.5-2 pts/yr of CAGR cost.

Reviewed: [[bt-2026-11-17-alloc-search]], [[bt-2026-11-17-alloc-search-preregistration]]. Context: [[quant-2026-11-17-edge-search-review]], [[quant-2026-11-17-mom126-holdout-review]], [[rulebook-2026-11-17]].

## 1. Freeze order: PASS
- SHA-256 values match the claims: `preregistration.json` f14556d5...ab26d, `frozen_VT20_10.json` 75208e60...1eac, `finalists_manifest.json` 75b06b49...1dcd. `alloc.py` 01dfe5fd...bb9dbe is the script hash recorded in the prereg, and every log asserts it.
- Order by run clock: sanity 17:07:07, prereg 17:07:56, train and freeze 17:08:00, holdout 17:08:15-16. Each log has exactly one start line, so there were no re-runs. alloc.py refuses to run if holdout_results.json or train_results.json already exists, or if any hash differs.
- The 2 s run-clock vs mtime gap is immaterial. D: is exFAT (Crucial X9), and all 13 file mtimes in the folder are even seconds, which fits 2-second timestamps rounded up. The ordering holds on either clock: the 13 s from freeze to holdout is much larger than the 2 s gap.
- The prereg names the selection rule before any results: F2 picks the highest train Sortino with train MDD >= -20%. It also names the success bar and the stats.
- Only one earlier output touched 2022+ data: the sanity run. It computed SPY TR and the already-frozen timed rule on 2022+, but no allocation variant. No other holdout-touching outputs are in the folder or anywhere under experiments/backtester after 16:30.
- Caveats:
  - The prereg's success bar (Sortino >= SPY, MDD >= -20%) has no significance leg, so "PASS" there is not a book-gate pass.
  - The researcher already knew 2022 was a high-vol grind, a known best case for vol targeting. That is soft contamination that no hash can remove.

## 2. Independent rebuild: PASS (exact)
I wrote my own engine: overnight leg (open + ex-div)/prev close, BIL full-day return, trade at the open, intraday leg at the new weight, cost |dw| x cost/2. Cash is BIL (Close+Div)/prev Close, net of fee.

| 2022-01-03..2026-11-16 | CAGR | Sortino | MDD | claimed |
|---|---|---|---|---|
| VT20_10 base 0.05% | 9.46% | 1.2527 | -12.59% | 9.46 / 1.2527 / -12.59 |
| VT20_10 stress 0.34% | 9.15% | 1.2151 | -12.67% | 9.15 / 1.2151 / -12.67 |
| SPY TR | 11.01% | 0.9927 | -24.50% | 11.01 / 0.9927 / -24.50 |
| Train 2015-21 VT20_10 | 8.64% | 1.0463 | -19.91% | 8.64 / 1.0460 / -19.91 |
| Train 2015-21 SPY TR | 14.85% | 1.2093 | -33.70% | 14.85 / 1.2095 / -33.70 |

All deltas are 0.0003 Sortino or less. All 16 non-combo variants' train MDDs match the train log to 0.1 pt. I did not rebuild COMBO_TIM_VT60_12; its logged train MDD is -18.0%.

## 3. Lookahead: PASS (none)
- `sim()` sets w = min(1, tgt / VOL[d-2]). VOL[t] is the 20-return close-to-close stdev ending at close t, so the trade at the open of day d uses closes through d-2.
- The overnight leg uses the old weight and the intraday leg uses the new one, so alignment is correct. The rebalance day's close is never used.
- d-2 is one session more conservative than needed, since the d-1 close is known before the open.

| VOL lag | Train MDD | Train Sortino | Holdout Sortino | Holdout MDD |
|---|---|---|---|---|
| close d (cheat) | -17.3% | 1.113 | 1.275 | -12.5% |
| d-1 | -18.7% | 1.068 | 1.256 | -12.5% |
| **d-2 (as run)** | **-19.9%** | **1.046** | **1.253** | **-12.6%** |
| d-3 | **-22.2%** | 0.996 | 1.195 | -12.8% |

Cheating adds only +0.02 Sortino in the holdout, so no hidden-lookahead edge exists. But a d-3 lag would have pushed train MDD past the cap and left no finalist.

## 4. Edge-of-cap fragility: holdout surface smooth, selection fragile
Sweep: target 8-14% in 0.5-pt steps x window 10/15/20/30/60, at base cost. The full grid is in sweep.csv on the quant box.

| Target (n=20) | 9.0% | 9.5% | **10.0%** | 10.5% | 11.0% | 12.0% |
|---|---|---|---|---|---|---|
| Train MDD | -18.0% | -19.0% | **-19.9%** | -20.8% | -21.3% | -22.1% |
| Holdout Sortino | 1.329 | 1.295 | **1.253** | 1.228 | 1.209 | 1.184 |
| Holdout MDD | -11.3% | -12.0% | **-12.6%** | -13.2% | -13.8% | -15.1% |

- The holdout surface is smooth: no spike at VT20_10. But it is **monotone in exposure**. Lower target means higher holdout Sortino, up to 1.47 at 8%/15-day. Every window from 10 to 60 days shows the same slope.
- The selection is effectively "the least-exposed variant that clears the cap." Within F2 the cap forced the choice, since only one F2 variant passed.
- The cap pass is fragile:
  - A 10.5% target fails at -20.8%.
  - A d-3 lag fails at -22.2%.
  - FX60_ANN missed by 0.5 pt (-20.5%), with a higher train Sortino (1.255 vs 1.046).
- The holdout result is not specific to VT20_10. All 6 vol-target variants beat SPY's holdout Sortino (1.10-1.25). So do 8 of 10 fixed mixes, all but FX100: FX60_ANN reaches 1.215, nearly as high as VT20_10.

## 5. Adoption: gate FAIL; as drawdown insurance, optional at best
**Significance.** I ran a joint circular block bootstrap with 10k reps on the 2022+ holdout.

| Comparison | dSortino | P(>0) 4-wk / 1-wk | 95% CI (4-wk) | dMDD (95% CI, 4-wk) |
|---|---|---|---|---|
| VT20_10 vs SPY TR | +0.260 | 0.877 / 0.855 | -0.20..+0.70 | +11.9 pts (+3.0..+19.2) |
| VT20_10 vs constant mix 71.9% | +0.145 | 0.735 / 0.721 | -0.32..+0.58 | +5.2 pts (-2.2..+9.0) |
| VT20_10 vs SPY, train 2015-21 | -0.163 | 0.211 / 0.245 | -0.70..+0.26 | +13.8 pts (-0.6..+19.6) |
| Excess-of-cash Sortino vs SPY, 2022+ | +0.076 | 0.638 / 0.630 | -0.34..+0.48 | - |

- **Holm.** With one finalist, Holm with m=1 equals the raw p: 0.12 (4-wk) and 0.15 (1-wk). Backtester's 0.085 / 0.125 come from 2,000 reps with block starts restricted to [0, n-L), so the final L days are under-sampled. Across all 16 rebuilt variants on the holdout, VT20_10's Holm p is 1.0.
- **Deflated Sharpe** (V[SR] from the train variants). The holdout DSR on absolute Sharpe is 0.95 / 0.93 / 0.93 at N = 17 / 127 / 306. That only says the Sharpe is above 0.14-0.22. The DSR on the excess return over SPY is 0.18 / 0.14 / 0.13. Over the constant mix it is 0.40 / 0.35 / 0.34.
- Context trials today: 53 entry variants, 56 alt-edge variants, the MOM126 holdout, the timed-SPY holdout, and these 17. Cumulative N is 306 per the prereg.
- **Book gate** (Sortino > SPY with Holm < .05 AND bootstrap lower bound > 0): **FAIL**. p is 0.12, and the lower bound is -0.20 (4-wk) or -0.22 (1-wk).

**Is it just lower beta? Mostly.**
- Holdout beta is 0.59, and the average weight is 0.72. Holdout cash earned 3.88%/yr.
- With zero-MAR Sortino, any de-risking into positive-yield cash raises the ratio.
- A constant mix at the same average weight recovers 44% of the +0.26 edge (1.107). A beta-matched 60% mix recovers 78% (1.195, MDD -14.9%).
- Measured against T-bills, the constant mixes fall below SPY (0.657 vs 0.670), while VT20_10 is at 0.746. The timing part, then, is about +0.08 to +0.09, and not significant.
- In train, vol timing **hurt**: a 78.8% constant mix had Sortino 1.220 vs VT20_10's 1.046. The 2018 and 2020 V-shaped rebounds came while it was underweight.
- **Implication for the gate:** "beats SPY Sortino" with zero MAR is too easy for any allocation overlay in a 4%-cash era. Overlays should be judged on excess-of-cash Sortino or against an exposure-matched mix.

**Plain SMA200 timed SPY** (same engine): holdout 7.0% / 0.902 / -21.1%; train 9.4% / 1.080 / -20.0%. VT20_10 dominates it on 2022+.

**Long history, 1993-04-01..2026-11-16.** OUT-OF-CACHE and APPROXIMATE: yfinance SPY TR, with ^IRX/100/252 as cash instead of BIL. Check: the same proxy on 2022+ gives 9.55% / 1.263 / -12.4%, close to the BIL book.

| 1993-2026 | CAGR | Sortino | Excess-of-cash Sortino | MDD |
|---|---|---|---|---|
| VT20_10 (avg weight 72.8%) | 8.53% | 1.128 | 0.802 | -26.7% |
| SPY TR | 10.63% | 0.907 | 0.713 | -55.2% |
| Constant mix 72.8% | 8.61% | 0.972 | 0.703 | -43.4% |
| SMA200 timed | 8.50% | 1.038 | 0.742 | -24.7% |

| Drawdown window | VT20_10 | SPY TR | Constant mix | SMA200 |
|---|---|---|---|---|
| 2000-02 (2000-01..2003-03) | -26.7% | -47.5% | -35.6% | -20.7% |
| 2008 (2007-07..2009-12) | -24.1% | -55.2% | -43.4% | -12.6% |
| 2020 (calendar) | -20.0% | -33.7% | -25.2% | -20.1% |
| 2022 (calendar) | -12.4% | -24.5% | -17.9% | -15.9% |

- Over 33 years, vol targeting is a genuine risk overlay. Raw Sortino: +0.22, CI +0.01..+0.43 (4-wk blocks), P 0.98. It also beats the exposure-matched mix on drawdown (-27% vs -43%).
- Against T-bills, though, it is +0.09, CI -0.11..+0.29. It beat SPY in only 8 of 34 calendar years.
- **It never stayed inside -20% in a real bear before 2022.** The plan's "hard 20% drawdown cap" is wrong; -25% to -27% is the honest figure.

**As drawdown insurance.** It roughly halves the worst drawdown (-27% vs -55% long run; -12.6% vs -24.5% in 2022+).
- CAGR cost: about 1.5 pts/yr in 2022+, 6.2 in 2015-21 and 2.1 over 1993-2026. That is about 0.07 pts/yr of CAGR per point of drawdown avoided over the long run, and 0.13 in 2022+.
- It needs about 2x/yr turnover and monthly attention. A monthly rebalance with a 2-day lag lets gap crashes through at full weight; 2020 hit -20.0%.
- Sam tolerates drawdowns of 20% or more. For him the insurance buys comfort, not return, and in calm bull years it lags (2023 +18.2% vs +26.2%).

**Recommendation:** do NOT adopt it as the default; SPY buy-and-hold TR stays. It is acceptable as an optional overlay with these caveats: describe it as "about half of SPY's drawdown, expect -25% to -27% in a 2000/2008-type bear," not as a 20% cap, at a cost of about 2 pts/yr. The forecast 12-01 weight of about 43% SPY checks out: 20-day vol was 23.2% at the 11-16 close. The rule actually uses the 11-26 close.

## Errors in backtester's numbers and wording
1. The relayed message says VT20_10 was "the only one of 17 variants under the -20% train drawdown cap." In fact COMBO_TIM_VT60_12 was also under the cap (-18.0%) and failed on the Sortino leg. The wiki page states it correctly: "only F2 variant."
2. "Holm p = 0.085 / 0.125" is not a multiplicity correction, because m = 1. It is 1 - P(boot dSortino > 0). With 10k circular reps it is 0.12 / 0.15. Over the 16 variants it is 1.0.
3. "Deflated Sharpe 0.93" tests absolute Sharpe, not the edge over SPY. Against SPY the DSR is 0.13. The wiki calls it "inflated" because the variance is tiny, but the deeper problem is the wrong null.
4. The plan offers a "hard 20% drawdown cap." Long-history MDD is -26.7% (2000-02) and -24.1% (2008), and train MDD sat at -19.9% only by 0.1 pt.
5. "Why it works" presents a causal story that train contradicts: the timing lost to an exposure-matched mix in 2015-21. On 2022+, most of the Sortino gain is lower exposure plus 4% cash.
6. The prereg success bar ("PASS") has no significance requirement. It should not be read as a book-gate pass.
7. Correct as stated: the hashes, the timeline, the 2-s mtime explanation (exFAT), the holdout and stress figures, the drawdown CI (+3.0..+18.7, vs mine +3.0..+19.2), "1 of 5 years", train P(beat) 0.20-0.26, and the 12-01 weight of about 43%.

## Related Pages
- [[bt-2026-11-17-alloc-search]] - reviewed results page
- [[bt-2026-11-17-alloc-search-preregistration]] - frozen plan, verified by hash
- [[quant-2026-11-17-edge-search-review]] - timed-SPY review; same long-history DD warning
- [[quant-2026-11-17-mom126-holdout-review]] - earlier holdout shot today
- [[rulebook-2026-11-17]] - current plan (SPY buy-and-hold TR)

---

*Last compiled: 2026-11-17*
