---
source: experiments/backtester/multiasset_2026_11_18/
created: 2026-11-18
updated: 2026-11-18
title: "Backtest 2026-11-18: multi-asset diversification + trend results (FAIL)"
type: backtest
tags: [backtest, allocation, multi-asset, trend, risk-parity, dual-momentum, holdout]
---
# Multi-asset diversification + trend results (2026-11-18)

> **FAIL. Nothing replaces SPY buy-and-hold TR.** 1 of 7 variants (V1 60/40 SPY/IEF) cleared train. On the single 2022+ holdout it lost to SPY TR (Sortino 0.81 vs 0.97) and to a plain 60/40 SPY/T-bill mix (1.18). P(beats mix) 0.02: in 2022+ bonds were worse than cash. The trend-filtered books (V4/V5/V7) were excellent in 2008 but lost to the matched mix in 2015-21, so they are crisis insurance, not edge.

Pre-registration: [[bt-2026-11-18-multiasset-preregistration]] (`preregistration.json` sha256 `113bfa92b166a9f9bc24777fe5e3080ec9e6c5c4ede0b802c22f3b615b7d8683`, 00:25:06 CST). Context: [[quant-2026-11-18-multiasset-review]], [[bt-2026-11-17-alloc-search]], [[quant-2026-11-17-alloc-search-review]], [[rulebook-2026-11-17]].

## Timeline (actual, CST, 2026-11-18)
- 00:20:37-00:20:41: 10 free Yahoo pulls (`FETCH_LOG.md`)
- 00:23:51: sanity check (data + SPY TR reproduction only)
- 00:25:06: pre-registration frozen; wiki page and index entry written
- 00:25:15-00:25:16: train run; finalist frozen ~~00:25:16-00:25:18~~ **00:25:16 by the run clock** (00:25:18 is the 2-s-rounded file mtime) (`frozen_V1_6040.json` 20286324..., manifest 9a7f8f37...)
- 00:25:28-00:25:29: single holdout run (no crashes, no reruns)
- 00:25:30-00:25:31: 2007-14 diagnostic (after the freeze; not used for selection)

## Hypothesis
Holding several low-correlation assets, optionally with a trend exit, beats SPY TR on Sortino and also beats a constant SPY/BIL mix at the same equity exposure.

## Setup
Yahoo raw daily TR, 2005-2026, built the same way for every asset; it reproduces the cache SPY TR (1.209 / 0.993). Signals use month-end closes, and trades fill at the next open. Costs are 0.05% of traded notional (stress 0.17%). Selection used train only: Sortino > SPY TR AND > the exposure-matched mix.

## Train 2015-21 (base cost)
| Book | CAGR | Sortino | Sharpe | Max DD | Worst yr | Turnover/yr | Avg equity | Exposure-matched SPY/BIL Sortino |
|---|---|---|---|---|---|---|---|---|
| SPY TR | 14.8% | 1.21 | 0.87 | -33.7% | 2018 -4.6% | 0.00 | 100% | - |
| V1_6040 **(finalist)** | 10.3% | 1.47 | 1.05 | -18.9% | 2018 -2.0% | 0.26 | 60% | 1.24 |
| V2_EW7 | 6.8% | 1.06 | 0.78 | -18.4% | 2015 -7.5% | 0.30 | 43% | 1.28 |
| V3_RP7 | 5.5% | 1.12 | 0.82 | -14.9% | 2015 -6.2% | 0.61 | 33% | 1.32 |
| V4_EW7_TF | 4.7% | 1.13 | 0.81 | -7.2% | 2015 -4.5% | 1.85 | 31% | 1.34 |
| V5_RP7_TF | 4.3% | 1.24 | 0.88 | -6.9% | 2015 -3.8% | 2.15 | 25% | 1.38 |
| V6_DUALMOM | 6.3% | 0.61 | 0.45 | -33.7% | 2015 -8.2% | 1.57 | 92% | 1.21 |
| V7_TOP3_TF | 7.2% | 0.96 | 0.70 | -16.8% | 2015 -11.4% | 3.00 | 50% | 1.26 |

- Eligible: V1_6040 only (1.47 vs SPY 1.21 and mix 1.24). V5_RP7_TF beat SPY (1.24) but not its 25% mix (1.38). That is exactly quant's exposure trap. Stress cost leaves the ranking unchanged.
- Train deflated Sharpe of excess vs SPY (N=333) is at most 0.004 for every variant: none beats SPY on excess.

## Holdout 2022-01-03..2026-11-17 (V1_6040, run once)
| Book | CAGR | Sortino | Sharpe | Max DD | Worst yr | Turnover/yr | Avg equity | Exposure-matched SPY/BIL Sortino |
|---|---|---|---|---|---|---|---|---|
| SPY TR, holdout_2022plus | 10.8% | 0.97 | 0.68 | -24.5% | 2022 -18.2% | 0.00 | 100% | - |
| V1_6040, holdout_2022plus | 5.8% | 0.81 | 0.56 | -20.9% | 2022 -16.6% | 0.30 | 60% | 1.17 |
| SPY/BIL 60/40 mix, holdout_2022plus | 8.2% | 1.17 | 0.81 | -14.9% | 2022 -10.5% | 0.22 | 60% | - |
| SPY TR, bear_rates_2022_23 | 1.6% | 0.26 | 0.18 | -24.5% | 2022 -18.2% | 0.00 | 100% | - |
| V1_6040, bear_rates_2022_23 | -1.3% | -0.05 | -0.04 | -20.9% | 2022 -16.6% | 0.61 | 60% | 0.39 |
| SPY/BIL 60/40 mix, bear_rates_2022_23 | 2.6% | 0.39 | 0.28 | -14.9% | 2022 -10.5% | 0.43 | 60% | - |
| SPY TR, recent_current_2024plus | 17.6% | 1.63 | 1.11 | -18.8% | 2026 8.2% | 0.00 | 100% | - |
| V1_6040, recent_current_2024plus | 11.1% | 1.66 | 1.12 | -10.6% | 2026 3.9% | 0.08 | 60% | 1.89 |
| SPY/BIL 60/40 mix, recent_current_2024plus | 12.3% | 1.89 | 1.29 | -11.4% | 2026 6.4% | 0.08 | 60% | - |

- Bootstrap, 10k circular blocks: P(Sortino > SPY TR) 0.18 (1-week) / 0.17 (4-week). P(> matched mix) 0.022 / 0.023, so the CI sits entirely below 0. Holm (1 finalist): p 0.83 vs SPY, 0.98 vs mix. DSR of excess vs SPY 0.002.
- The CAGR gap vs the equity-matched mix is 0.4 × (IEF − BIL), about −2.3 pts/yr in 2022+ (IEF −1.8%/yr vs BIL +3.9%/yr). Beta- and vol-matched mixes set from train (54% / 55% SPY) score Sortino 1.24 / 1.22, with P(V1 beats) ≈ 0.01.
- The holdout mix weight used holdout-realized equity exposure (~60%), which is harmless for this fixed 60/40. For dynamic rules, set the weight from train data or match the daily exposure path.
- Gate: point FAIL on both legs and significance FAIL, at base and stress cost.
- SPY holdout Sortino is 0.974 through 11-17; the 0.99 figure ran through 11-16.

## Diagnostic 2007-14 (pre-registered, never used for selection)
**pre2015_full_2007_07_to_2014** (2007-07-02..2014-12-31)

| Book | CAGR | Sortino | Max DD | Worst yr | Avg equity | Matched-mix Sortino / DD |
|---|---|---|---|---|---|---|
| SPY TR | 6.5% | 0.55 | -55.2% | 2008 -36.8% | 100% | - |
| V1_6040 | 7.1% | 0.89 | -32.5% | 2008 -17.9% | 60% | 0.55 / -36.8% |
| V2_EW7 | 4.9% | 0.61 | -33.3% | 2008 -17.3% | 43% | 0.56 / -27.1% |
| V3_RP7 | 6.4% | 1.13 | -19.8% | 2008 -2.5% | 31% | 0.59 / -19.8% |
| V4_EW7_TF | 4.4% | 0.82 | -9.7% | 2012 -3.7% | 28% | 0.60 / -18.1% |
| V5_RP7_TF | 5.3% | 1.17 | -7.6% | 2012 -2.6% | 22% | 0.63 / -13.8% |
| V6_DUALMOM | 6.0% | 0.61 | -20.1% | 2009 -1.3% | 77% | 0.54 / -45.1% |
| V7_TOP3_TF | 9.8% | 1.04 | -15.9% | 2014 3.9% | 48% | 0.56 / -30.1% |

**gfc_2007_10_to_2009_12** (2007-10-01..2009-12-31)

| Book | CAGR | Sortino | Max DD | Worst yr | Avg equity | Matched-mix Sortino / DD |
|---|---|---|---|---|---|---|
| SPY TR | -11.0% | -0.26 | -55.2% | 2008 -36.8% | 100% | - |
| V1_6040 | -3.4% | -0.15 | -32.5% | 2008 -17.9% | 60% | -0.28 / -36.7% |
| V2_EW7 | 1.0% | 0.21 | -33.3% | 2008 -17.3% | 43% | -0.27 / -27.0% |
| V3_RP7 | 5.4% | 0.79 | -19.8% | 2008 -2.5% | 27% | -0.22 / -17.4% |
| V4_EW7_TF | 9.5% | 1.52 | -6.6% | 2007 4.9% | 18% | -0.11 / -10.7% |
| V5_RP7_TF | 10.0% | 1.84 | -7.1% | 2009 3.1% | 12% | 0.05 / -6.8% |
| V6_DUALMOM | 0.6% | 0.16 | -17.5% | 2007 -2.6% | 26% | -0.21 / -16.6% |
| V7_TOP3_TF | 15.7% | 1.33 | -15.9% | 2007 8.5% | 30% | -0.23 / -19.0% |

- Trend filtering (V4/V5/V7) held drawdowns to 7-16% in 2008 against SPY's -55%. The same rules trailed their matched mix in 2015-21. They pay off in long bears and cost money in V-shaped markets.
- V6 dual momentum: SPY's 12-month return before 2008-05-30 is compared with SHY's 12-month return as the cash proxy (11 month-ends).

## Verdict
No variant passes. The rulebook is unchanged: SPY buy-and-hold TR. No plan to act on. 60/40 with IEF lost to 60/40 with T-bills in 2022+, so ~~swapping bonds for T-bills is the cheaper way to cut drawdown~~ **in 2022+ bonds were worse than cash**. That is one rate regime: in train, IEF beat BIL and V1 beat the T-bill mix. If Sam wants 2008-style crash protection, ~~the only candidate the data supports is V5_RP7_TF, as an explicit insurance sleeve. It is unvalidated: it failed train vs its mix, and in 2015-21 it returned 4.3%/yr against SPY's 14.8%.~~ **V5_RP7_TF is an unvalidated insurance option, not a supported edge.** It lost to its mix in train (1.24 vs 1.38) and again in 2022+ (1.25 vs 1.87, post hoc). Its 2007-26 Sortino edge is almost entirely from 2008. VT20_10 and SMA200 have longer evidence.

## Flags
- Lookahead: none. Signals use month-end closes and fill at the next open. Vol and SMA are computed through the decision close.
- Survivorship: a fixed ETF list with hindsight-chosen asset classes (standard literature set). Mild.
- Overfitting: low. There were 7 literature rules with no parameter search; cumulative N is 333.
- Small n: about 59 holdout months, and one rate-shock regime dominates 2022-23. The 2007-14 window has a single crisis.
- Costs: negligible for V1 (0.3x/yr turnover); up to 3x/yr for V7.
- Data: Yahoo raw OHLC with distributions on ex-dates. Holdout SPY runs through 11-17.

## Correction after quant review (2026-11-18 00:42 CST)

From [[quant-2026-11-18-multiasset-review]]. Freeze order, hashes, lookahead, and the rebuild (all 7 train rows, V1 holdout, 2008 diagnostic) were verified. The changes above are wording and benchmark detail, not a rerun.

- **Matched-mix weight:** the holdout weight used holdout-realized equity exposure. Harmless for this fixed 60/40. For dynamic rules, set the weight from train data or match the daily exposure path.
- **Bonds vs T-bills:** "swapping bonds for T-bills is the cheaper way to cut drawdown" is struck. It is one rate regime; in 2022+ bonds were worse than cash, but in train IEF beat BIL and V1 beat the T-bill mix.
- **V5:** "the only candidate the data supports" is struck. V5 lost to its mix in train (1.24 vs 1.38) and again in 2022+ (1.25 vs 1.87, post hoc). Its 2007-26 edge is almost entirely 2008.
- **Freeze time:** 00:25:16 by the run clock; 00:25:18 is the 2-s-rounded file mtime.
- **Gap vs the mix:** 0.4 × (IEF − BIL), about −2.3 pts/yr in 2022+. Beta- and vol-matched mixes set from train (54% / 55% SPY) score Sortino 1.24 / 1.22, with P(V1 beats) ≈ 0.01.
- Verdict unchanged: FAIL. Default stays SPY buy-and-hold TR.

## Related Pages
- [[bt-2026-11-18-multiasset-preregistration]] - frozen plan
- [[quant-2026-11-18-multiasset-review]] - quant review (FAIL confirmed; mix fair; V5 overstated)
- [[bt-2026-11-17-alloc-search]] - SPY/BIL and vol-target search
- [[quant-2026-11-17-alloc-search-review]] - exposure-matched benchmark lesson
- [[rulebook-2026-11-17]] - current plan (unchanged)

---

*Last compiled: 2026-11-18 00:42 CST*
