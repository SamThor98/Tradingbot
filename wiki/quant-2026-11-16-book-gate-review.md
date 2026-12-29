---
source: n/a (quant agent independent review; repo HEAD 8cf9d5d; experiments/backtester/strategy_search_2026_11_16/; schwab_skill/validation_artifacts/multi_era_chunks/{stage2_only_aug,stage2_pts52w_cap37}; fast_slope/price_cache; read-only Python on DESKTOP-B7O4H9H, no files written except this page and its index line)
created: 2026-11-16
updated: 2026-11-16
title: "Quant review 2026-11-16: backtester book-gate finalists (cap37, F1, F2, F3)"
type: review
tags: [quant, book-gate, review, multiple-testing, lookahead, portfolio-replay, pts_52w, holdout, sortino]
---

# Quant review: book-gate finalists (2026-11-16)

> **Nothing passes.** I agree with all four of backtester's claims. I also found two issues: the stored engine eras are truncated, and the book-vs-SPY windows don't match. Both make the stage2/F3 numbers look better than they are. Book gate: net PF mean of 5 eras >= 1.20 and worst era >= 1.00. Review of [[bt-2026-11-16-strategy-search-book-gate]].

Read-only throughout. No orders and no code edits. The Sep 4 sp1500_full returns came from the over-allocating replay and stay invalid.

Caveats on every number below:
- SPY is price-only, so it is understated by about 1.5%/yr.
- The universe is today's SP1500, so survivorship bias applies.
- "Book" means my daily mark-to-market replay: 10 slots at 10% of equity, gross <= 100%, random order within each day, 12 seeds, next-open entry.

## Verdict table

| Finalist | Verdict | Clean OOS holdout | Multiple testing / overfit | Trade count | EV / Sortino | Drawdown fit (Sam 20%+) | Costs + valid replay |
|---|---|---|---|---|---|---|---|
| cap37 (`stage2_pts52w_cap37`, engine) | **FAIL** | No. The cap was chosen on all 5 eras (`weak_era_bare_signal_gap_20260718.json`). | In-sample knob. Passes only with same-close fills: next open gives 1.1925 / 1.0973. | OK (2.4k-4.5k per era) | PF 1.19 at next open; book trails SPY | Book MDD -13% to -30% | Costs yes (0.33% RT). The helper's book numbers are invalid (claim 2). |
| F1 pick: E3 pullback, breadth50, 2.5 ATR, 1/3 at 3R, SMA50 trail, 40 bars | **FAIL** | Pick clean, but the grid was partly shaped by full-period work (pts<=37 knob, regime/exit studies). An 8% smoke run printed holdout numbers. | 165 variants. Best five-era mean 1.18 < 1.20, so the reality check is moot. | OK (n 7,535 holdout) | +0.94%/trade, +0.12R; trade Sortino 0.16. Holdout book CAGR 0.3% vs SPY 11% | MDD -26% holdout: at or past the line | Costs yes. Own MTM book, not the helper. |
| F2 post hoc: E1 vol + nh + SPY200 | **FAIL** | Post hoc, so no | Selected after the search | OK | Holdout 0.98 / 0.92 | MDD -31.5%: over the line | Costs yes |
| F3 near miss: stage2_only_aug trades, pts_52w <= 30, next open | **FAIL** | Partly. Cap 30 is the train-only pick, but only on an 8-cap grid where it is the lowest cap. Holdout eras are truncated (below). | Boundary optimum. On a 15-40 grid, the train rule picks 15. Reality check over 26 caps: deflated lower bound 0.84, p 0.13. | OK overall (3,896); CR only 502 | +0.92%/trade net, +0.115R; trade Sortino 0.17. Book Sortino trails SPY 5 of 5 eras | Book MDD -12% to -23% mean, worst seed -28% | Costs yes (0.33% RT). Filter on stored trades, not an engine rerun |

## Backtester's claims

### 1. cap37 same-bar fill: AGREE (I treat it as a lookahead-equivalent bias)

- **Source.** `backtest.py:2303` sets `entry_price = float(df["close"].iloc[idx])`. The signal stack is built from `df.iloc[: idx + 1]` (lines 1885, 1982, 2339), so it includes bar idx's own close, high and volume.
- **Stored trades.** 96.6% of the cap37 stored entries equal `ohlc_path[0].close` on the signal date.
- **Reproduced.** Signal close: 1.2517 / 1.2190 / 1.3847 / 1.1054 / 1.1076, giving 1.2137 / 1.1054. Next open: 1.2362 / 1.1903 / 1.3385 / 1.1002 / 1.0973, giving **1.1925 / 1.0973**, which fails.
- **Why I count it as a bias.** It is not lookahead in the strict sense, because nothing after bar idx is used. But it can't be executed. A MOC order has to go in before the close is known, and these signals turn on the exact close (close > SMA, close above the prior high, completed-day volume). Sam's live flow scans after the close and debates the next day, so the earliest real fill is the next open. Next open should be the gate standard.
- **Cap leakage confirmed.** `weak_era_bare_signal_gap_20260718.json` records `preferred_cf: pts_52w <= 37` from a five-era PF mean of 1.259, so it was in-sample on the holdout eras.
- **On "train-only picks 30".** That is true only on the 8-cap grid (30-40), where 30 is the lowest cap. On a 15-40 grid the same train rule picks 15 (see F3).

### 2. Replay tie-break: AGREE. PR #68 did not touch it.

- **Source.** `backtest.py:1288` has `parsed.sort(key=lambda t: (t["entry_date"], t["exit_date"]))`, and `scripts/run_multi_era_backtest_schwab_only.py:237` sorts the same way before calling the helper.
- **What PR #68 changed.** `git show ac90273` adds the open-notional reserve and gross cap, plus `profit_factor_dollar` and `profit_factor_basis` fields. Neither sort line changed.
- **Not affected.** The engine's own in-loop book ranks candidates by `_candidate_rank_key` (line 2371), so it is a different path. Equal-weight PF doesn't depend on the order, so the PF gate numbers stand.
- **My replay** (helper, engine-default sizing, cap37 trades):

| Era | Same-day entries (median) | As is: ret / DD | Random order, 10 seeds: ret range | DD range | Longest-hold-first |
|---|---:|---|---|---|---|
| late_bull | 7 | -81.8% / -81.8% | -10.5% to +32.8% | -23.4% to -9.1% | +109.9% / -4.2% |
| bear_rates | 8 | -64.3% / -67.3% | -0.0% to +15.0% | -21.2% to -9.5% | +37.6% / -3.7% |

- **Conclusion.** Every `total_return` / `max_dd` from the helper and from the multi-era runner is invalid. Ordering dominates the book result: the sort swings it from -82% to +110% on the same trades.
- **Correction to backtester's write-up.** Its first check, `replay_order_check.json`, shuffled the trades but didn't fix anything, because the helper re-sorts internally, so random order still came out at -55% to -84%. The +2% to +21% figures come from `replay_tiebreak_check.json`, a 5-seed mean, and the spread per seed is about ±20 points.
- **The fix** needs an exit-blind rank, for example `-signal_score` and then ticker, and many seeds whenever the order is random.

### 3. Search of 173 variants: AGREE on the verdict. Two caveats on the method.

- **Count checks out.** 72 Stage-A entries, plus 3 x 32 Stage-B exits, minus the 3 duplicated baseline exits, gives 165. The 8 cap variants bring it to 173.
- **Reality check math.** It is White-style. Week-block bootstrap, statistic = max over variants of (bootstrap five-era mean - observed). "Deflated" = best observed - q95 of that max (0.22), which is 0.96. That is a 95% simultaneous **lower bound**, not a point estimate. The p-value is P(max dev >= best - 1.20). Since the best variant (1.18) is already under 1.20, the test can't come out any other way. Week blocks understate dependence for trades held up to 40 bars, but that doesn't matter here: nothing passes even before deflation.
- **Holdout cleanliness.** The pick rule only saw train eras. But:
  - the `nh` flag is the pts<=37 knob, which was chosen on all 5 eras;
  - the regime and exit families come from earlier full-period studies (bt-2026-10-20 regime and exit pages);
  - the 8% smoke run printed FINALIST blocks (which include holdout PFs) and a reality check before the full run. The pick rule didn't change after that; only an n>=50 floor was added to the secondary checks.
  So the holdout is pick-clean but design-touched. Any leak biases upward, so the failure stands.
- **F1 on the truncated engine windows** (see "Additional issues"): Oct-of-year-1 onward gives 1.44 / 1.50 / 1.47 / **0.81** / 1.05. The bear_rates failure holds either way. Jan-Oct 2022 alone is 0.28 on n 162.

### 4. F3 near miss: AGREE it fails. My own numbers from the stored trades:

| | late_bull | volatility_chop | crash_recovery | bear_rates | recent_current | mean / worst / median |
|---|---:|---:|---:|---:|---:|---|
| PF (next open, net) | 1.352 | 1.207 | 2.209 | 1.105 | 1.143 | 1.403 / 1.105 / 1.207 |
| n | 796 | 630 | 502 | 937 | 1,031 | 3,896 total (holdout n 1,968, not 3,896) |
| 95% month-block CI | [0.84, 2.19] | [0.73, 2.18] | [1.51, 3.45] | [0.77, 1.56] | [0.71, 1.78] | mean [1.18, 1.80]; worst [0.66, 1.26] |

- **Robustness.**
  - Mean excluding crash_recovery: **1.202** [0.97, 1.58].
  - Holdout mean: 1.124.
  - P(five-era mean >= 1.20) = 0.96, but P(worst >= 1.00) = **0.35** (month blocks; 0.43 with week blocks), and P(holdout mean >= 1.20) = 0.38.
  - The five-era pass rests on crash_recovery.
- **Sensitivity** (mean / worst; holdout mean):

| cap | 20 | 25 | 30 | 35 | 37 | none |
|---|---|---|---|---|---|---|
| mean / worst | 1.49 / 1.18 | 1.41 / 1.20 | 1.40 / 1.11 | 1.30 / 1.08 | 1.25 / 1.07 | 1.15 / 1.04 |
| holdout | 1.20 | 1.20 | 1.12 | 1.11 | 1.10 | 1.06 |
| n total | 1,307 | 2,336 | 3,896 | 6,619 | 8,794 | 16,423 |

- **Thresholds tried.** The evidence shows at least 8 caps in `cap_sweep_next_open.py` (30, 32, 34, 35, 36, 37, 38, 40) and the July five-era sweep that picked 37 next to two other filter families. Cap37 counterfactuals were run on at least 3 books (stage2, control_legacy, pullback). Call it 10 or more looks at this one knob, before this review. Of the caps I tested here, F3's 30 was never a real optimum: PF rises steadily as the cap tightens.
- **Deflation.** A reality check over a 26-cap grid (15-40, era-stratified month blocks, 2,000 reps) gives best = cap 15 at 1.77 and q95 max deviation 0.94. Deflated lower bound **0.84**, p = 0.13. A selection-aware holdout (re-pick by the train rule in each resample) gives a median of 1.35 with 95% [0.88, 2.04]. That is suggestive, not significant. Note that I have now looked at the holdout for every cap, so the tight-cap region (<= 24) is **post hoc** and can't be claimed as an OOS pass.
- **EV.**
  - F3: net +0.92% per trade, median +0.50%, win 52.4%, +0.115R. The unfiltered book is +0.40%.
  - EV by era: +0.98 / +0.63 / **+3.23** / +0.32 / +0.49%.
  - Trade-level Sortino: 0.17.
- **20-session scale-out-ish book.** Half off at 2R (R from the engine stop), breakeven stop after that, the rest out at the close of session 20. If the stored path ends first, the trade exits at the stored price. Trade PF 1.28, +0.82%/trade, +0.105R.

| Era (active window) | Book CAGR | Book Sortino (12 seeds: mean [min, max]) | Book MDD | SPY same window: CAGR / Sortino / MDD |
|---|---:|---|---:|---|
| late_bull (from 2015-10-19) | 6.0% | 0.68 [0.27, 1.09] | -21.5% | 13.2% / 1.70 / -13.3% |
| volatility_chop (2018-10-18) | -1.1% | 0.03 [-0.39, 0.52] | -20.4% | 13.5% / 1.28 / -16.6% |
| crash_recovery (2020-10-16) | 31.6% | 2.44 [1.86, 2.84] | -11.3% | 29.6% / 2.92 / -6.0% |
| bear_rates (2022-10-19) | 5.1% | 0.52 [-0.55, 1.07] | -17.0% | 23.8% / 2.34 / -10.3% |
| recent_current (2024-10-18) | 15.3% | 1.18 [0.47, 1.99] | -23.4% | 16.6% / 1.48 / -19.0% |

  The book as stored (engine exits) is similar: CAGR 3.3 / -0.9 / 38.2 / 9.5 / 15.2%, Sortino 0.42 / 0.06 / 2.56 / 0.82 / 1.11. On Sortino, which is Sam's objective, F3 trails SPY in **5 of 5** eras. On CAGR it trails in 4 of 5, beating SPY only in crash_recovery.
- **Costs.** Included. The stored `net_return` equals `return - slippage_pct - fees_pct` exactly (residual 2e-16), with a mean round trip of 0.333%. The next-open reprice reapplies the same cost.
- **Redundancy with WS.** Not redundant with WS's 52-week rule, but it is the same knob that is already live. `pts_52w = 40 x (close/52w-high - 0.85) / 0.15` (`core/scoring_audit_builder.py:48`), so pts <= 30 means the close is at most 96.25% of the 252-day high (at least 3.75% below it). WS (`horizon_strategies.evaluate_weekly_swing`) only puts a *floor* at 85% of the 52-week high, so the cap is the other side of the band (85%-96.25%). It is the same variable as the existing `PTS_52W_CAP_MAX` (env default live / 37) and F1's `nh` flag. Cap 30 tightens an existing filter; it isn't a new signal. 76% of base trades are above pts 30, and their PF is 1.20 / 0.97 / 1.20 / 1.04 / 1.01.
- **Stored-trade filter.** Agreed, it isn't an engine run. A rerun at the cap re-admits names into the freed slots.

## Additional issues

1. **The stored engine eras are truncated by an in-window warm-up.** Every era in `stage2_only_aug` and `stage2_pts52w_cap37` has its first entry in mid-October of year 1: 2015-10-16, 2018-10-17, 2020-10-15, 2022-10-18 and 2024-10-17, even though the chunk `start` says Jan 1. So:
   - crash_recovery contains no 2020 crash;
   - **bear_rates contains none of the 2022 bear** (it is the 2022-Q4 to 2023 recovery);
   - about 40% of every era's calendar is missing.
   F1 and F2 (search.py, full price cache) use full windows, so F3 and F1 aren't comparable era by era. F3's "worst era >= 1.00" never faced a real bear.
2. **The SPY benchmark window doesn't match.** Backtester's books and SPY run over the full era window while the stage2 trades only start in October, so the book sits in cash for about 9.5 months. For bear_rates that compares SPY -0.3% (it includes the 2022 drop) with a book that never traded it. Over the matched window, SPY bear_rates is +23.8% CAGR.
3. **The untouched Jan-Oct windows are the cleanest OOS test available** for any pts-cap rule: 2018, 2020 and 2022 in particular, plus anything after 2026-06-29. An engine rerun with proper pre-window warm-up would score them fresh.
4. **Smaller points.** The next-open reprice keeps the engine's exit price, so a next-open gap through the stop is not modeled (a small upward bias). F1's holdout bootstrap gives P(mean >= 1.20) = 0.03, which agrees.

## Assumptions

- PF is the repo's equal-weight net % per trade, and eras are the repo's ERA_BOUNDS.
- Bootstraps resample entry-month (or entry-week) blocks within each era, 3,000 reps.
- Sortino is annualized: daily mean x 252 / (downside RMS x sqrt 252), with target 0.
- The scale-out book is an approximation from stored paths, which end at the engine's exit.

---

*Last compiled: 2026-11-16*
