---
source: experiments/backtester/alloc_search_2026_11_17/
created: 2026-11-17
updated: 2026-11-17
title: "Backtest 2026-11-17: allocation search pre-registration (SPY/T-bill splits, vol-target, timed+vol)"
type: backtest
tags: [backtest, allocation, spy, t-bills, vol-target, pre-registration, holdout]
---
# Allocation search pre-registration (2026-11-17)

> Pre-registered before any variant result was computed. Sam approved the overnight push via Grok Bot. Cached data only, 0 fetches. No app, config or order code touched.

Related: [[bt-2026-11-17-edge-search]] (no signal edge; timed SPY fallback), [[rulebook-2026-11-17]] (current plan: SPY buy-and-hold TR), [[quant-2026-11-17-edge-search-review]] (long-history DD warning), [[quant-2026-11-17-alloc-search-review]] (holdout review; book gate FAIL).

## Hypothesis
A static or vol-scaled SPY/T-bill (BIL) mix can match SPY total-return Sortino with ~~max DD of -20% or better~~ **a shallower drawdown than SPY**. Prior: fixed splits cut DD mechanically and give up CAGR. That is the cost of insurance, not edge. **The "hard 20% cap" framing is withdrawn after quant review: on 1993-2026 history (approximate) VT20_10 drew down -26.7% (2000-02) and -24.1% (2008).**

## Setup
- Data: clean Schwab SPY cache (2012-12-31..2026-11-16), SPY dividends and BIL from fetch_1123 (start 2013). Cash = BIL price + distributions, as in `rerun_tr_1123.py`.
- Sanity first (`sanity_results.json`, 2026-11-17 17:07:07 CST): SPY TR train 14.85% / 1.209 / -33.7% and holdout 11.01% / 0.993 / -24.5% reproduced. The new simulator matches the old timed book exactly.
- Execution: decide on close d-1, trade at open d. Costs: base 0.05% round trip, stress 0.34%, on traded SPY notional.
- Eras: train 2015-01-01..2021-12-31 (selection only). Holdout 2022-01-03..2026-11-16, also split into bear_rates 2022-23 and recent_current 2024+.
- ~~**2008 diagnostic: not runnable.** The SPY cache, BIL and dividend data all start in 2012-13. A -20% cap has not been tested on a 2008-like bear.~~ **2008 was not in the local cache used for this run.** Quant's out-of-cache 1993-2026 approximation (yfinance SPY TR, ^IRX cash) shows VT20_10 max DD **-26.7% in 2000-02 and -24.1% in 2008**, so a 20% cap does not hold in a real bear.

## Variants (17)
- **F1, fixed split (10):** SPY 100/90/80/70/60%, rest BIL. Rebalance either annually (first trading day) or on a 5-pt band (checked at the close, traded at the next open).
- **F2, vol target (6):** 20d or 60d realized vol; targets 10/12/15%. w = min(1, target/vol). Rebalance monthly at the open, using vol through the close 2 sessions earlier.
- **F3, combo (1):** frozen timed-SPY filter (sha256 f209025b...adee). When the filter is ON, hold the 60d/12% vol weight; when OFF, hold 100% BIL.

## Selection (train only, base cost)
- F1: highest CAGR with MDD >= -20%; tie-break fewer rebalances.
- F2: highest Sortino with MDD >= -20%.
- F3: a finalist only if MDD >= -20% and Sortino >= SPY's 1.209.
- Finalists are frozen and hashed before the single holdout run.
- Train is 2015-21. After the run: F1 had no finalist (FX60 ANN missed at -20.5%). F2's only cap-clearing variant was VT20_10 (−19.9%). **COMBO_TIM_VT60_12 was also under the cap (−18.0%); it failed only on the Sortino leg (1.11 < 1.21), so F3 had no finalist.** The cap itself is fragile: a d-3 lag or a 10.5% target would have failed it.

## Success bar
Holdout 2022+ Sortino >= SPY TR (about 0.993) AND max DD >= -20%.

**This frozen bar has no significance requirement and is not the book gate.** VT20_10 met this bar; the book gate (Sortino > SPY with Holm < .05 and bootstrap lower bound > 0) is **FAIL**. P(Sortino > SPY) 0.877 / 0.855 (4-week / 1-week, 10k circular reps), so p = 0.12 / 0.15 and the lower bound is below 0. Holm over 16 variants = 1.0. With one finalist, "Holm" is just the raw p. See [[bt-2026-11-17-alloc-search]] and [[quant-2026-11-17-alloc-search-review]].

## Stats
- Per window: CAGR, Sortino, Sharpe, MDD, worst year, turnover, rebalances, exposure, and consistency (share of years and rolling 12-month windows that are positive and that beat SPY).
- Paired 5- and 20-session block bootstrap vs SPY. Holm across finalists. **With one finalist this is the raw p, not a multiplicity correction.**
- Deflated Sharpe with N = 306 (289 earlier trials + 17 here). **This should be computed on the edge over SPY (quant: 0.13-0.18), not on absolute Sharpe (0.93).**

## Freeze
`preregistration.json` sha256 `f14556d59ce7b41f26d437affe2d7431235be54c7f0c621d1714b7d2e79ab26d`, written 2026-11-17 17:07:56 CST. `alloc.py` sha256 `01dfe5fd27a04f32ce37b80237d78845f1b471cb4ee12485a093fbf584bb9dbe`.

## Results
Results are on [[bt-2026-11-17-alloc-search]], added 2026-11-17 17:09:15 CST after the single holdout run. This page's plan text is unchanged except for the struck "hard 20% cap" framing and the correction below.

## Correction after quant review (2026-11-17 23:56 CST)

From [[quant-2026-11-17-alloc-search-review]]. The frozen plan, hashes, and run order are unchanged and were verified.

- **Book gate: FAIL** (see success-bar note above).
- Most of the holdout Sortino edge is lower exposure plus ~4% cash yield (constant 72% mix 1.107; 60% mix 1.195; vs T-bills +0.08).
- Fragility: a d-3 lag or a 10.5% target fails the train cap. COMBO was also under the cap (−18.0%) and failed only on Sortino.
- Long-history max DD -26.7% / -24.1% (2000 / 2008). Every "hard 20% cap" claim is struck. Train is 2015-21.
- **Status:** VT20_10 is an optional drawdown overlay only, not adopted. The default stays SPY buy-and-hold TR.

## Related Pages
- [[bt-2026-11-17-alloc-search]] - results of the single holdout run
- [[quant-2026-11-17-alloc-search-review]] - quant review (book gate FAIL)
- [[bt-2026-11-17-edge-search]] - prior search; source of the frozen timed-SPY filter
- [[rulebook-2026-11-17]] - current plan (SPY buy-and-hold TR)
- [[quant-2026-11-17-edge-search-review]] - review that flagged the long-history drawdown

---

*Last compiled: 2026-11-17 23:56 CST*
