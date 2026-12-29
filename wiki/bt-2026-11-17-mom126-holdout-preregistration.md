---
source: experiments/backtester/mom126_holdout_2026_11_17/
created: 2026-11-17
updated: 2026-11-17
title: "Backtest 2026-11-17: MOM126 top-10% single-hypothesis holdout (pre-registration + result)"
date: 2026-11-17
type: backtest
tags: [backtest, book-gate, momentum, holdout, pre-registration, post-hoc, sortino, survivorship]
---
# MOM126 top 10%: single-hypothesis holdout

Related: [[bt-2026-11-17-entry-search-preregistration]] (source search), [[bt-2026-11-17-clean-book-gate-rerun]], [[quant-2026-11-17-clean-rerun-review]], [[event-definitions]], [[backtest]]. Approved by Sam via Grok Bot (11-17). Repo HEAD `7ec302d`. Local cache only: 0 fetches and 0 Schwab calls.

## FROZEN PRE-REGISTRATION (frozen 2026-11-17 09:59 CST, before any 2022+ bar was loaded into a computation)
Frozen config: `experiments/backtester/mom126_holdout_2026_11_17/frozen_config.json`, **sha256 `9f3170aea5fe282e79a7c5461820a0ffd8493558d30d0c468147a344718a8360`**. Holdout script: `holdout.py`, sha256 `3c98e1e521cdbd3e43637c47369a416f83567c7832e644d3965968c8f1fd4714`. The script refuses to run if the config hash differs or a results file already exists.

- **Hypothesis.** `A_MOM|L=126|q=0.1|R0` from the 11-17 entry search. It is a **post-hoc pick** from 53 variants and was not the walk-forward pick.
- **Rank window.** mom = close[s-21] / close[s-126] - 1: the 6-month return, skipping the latest month.
- **Eligibility.** All of: close >= $5; 20-session mean dollar volume >= **$20M**; >= 252 bars of own history; close > SMA200; SMA50 > SMA200.
- **Cut.** Top **10%** of mom among eligible names on the signal date.
- **Rebalance and entry.** The signal is taken on the last session of each month, on the completed bar. The fill is at the next session's **open**. One position per ticker; a new signal while the name is held is ignored. **No regime filter (R0).**
- **Exits.**
  - 1R = 2.0 x ATR14 at the signal. The initial stop is entry - 1R; a gap through the stop fills at min(open, stop).
  - Half comes off at +2R. Then the stop moves to breakeven, and the rest trails: a close below the highest close since entry minus 3 x ATR14 exits at the next open.
  - Max hold is 40 sessions. Trades still open at the last cached bar are marked at its close.
- **Costs.** 0.34% round trip (gate); 0.10% round trip as a sensitivity.
- **Sizing.** 10% of prior-close equity per new position, **max 10 positions**, cash earns 0%, gross <= 100%. Same-day admission by signal_score (mom) descending, then ticker. No exit-field sort.
- **Universe.** Engine SP1500 list intersected with the clean cache, minus ETFs, minus the PR #69 `screen_price_quality` exclusions.
- **Warm-up.** Full cached history from 2013 feeds the indicators (>= 420 calendar days and 252 sessions). The 2021-12-31 month-end signal is the first one considered. Only fills on or after 2022-01-01 count, and each window's book starts flat.
- **Holdout windows (each scored once):**

  | Window | Dates | Role |
  |---|---|---|
  | bear_rates | 2022-01-01..2023-12-31 | **Gate era** |
  | recent_current | 2024-01-01..2026-11-16 (last cached bar) | **Gate era** |
  | F22_JanOct | 2022-01-01..2022-10-17 | Diagnostic |
  | F26_post0629 | 2026-06-30..2026-11-16 | Diagnostic |
  | holdout_overall | 2022-01-01..2026-11-16 | Sortino leg |

  The era dates come from `run_multi_era_backtest_schwab_only.py` ERAS; the diagnostic windows come from `clean_rerun_2026_11_17/score_rerun.py`.
- **Pass rule.** PASS requires all three legs:
  - mean PF over bear_rates and recent_current >= **1.20**;
  - worst of the two >= **1.00**, net of 0.34%;
  - scale-out book **Sortino over 2022-01-01..2026-11-16 > SPY buy-and-hold Sortino** over the same dates (price-only, from the cache).

  Reported but not gating: per-era Sortino, total-return SPY (an estimate at a 1.4%/yr dividend yield; there is no dividend data in the repo or cache, and none was fetched) and the 0.10% case.
- **Statistics.**
  - PF: week-block bootstrap with 1- and 4-week blocks, 5,000 reps, giving the PF mean and worst CIs and P(pass PF legs).
  - Sortino: block bootstrap with 5- and 20-day blocks of book-minus-SPY Sortino.
- **IS reference for this exact config (2015-21, from `search_results_IS.json`):**

  | Era | n | PF net | @0.10% | Book CAGR / Sharpe / Sortino / MDD | Exposure / book trades / win | SPY CAGR / Sortino |
  |---|---|---|---|---|---|---|
  | late_bull 2015-17 | 1,135 | 1.13 | 1.20 | 9.1% / 0.59 / 0.85 / -24% | 62% / 214 / 41% | 9.1% / 1.08 |
  | volatility_chop 2018-19 | 851 | 1.19 | 1.26 | 19.4% / 0.94 / 1.36 / -24% | 65% / 155 / 43% | 9.8% / 0.95 |
  | crash_recovery 2020-21 | 1,045 | 1.44 | 1.50 | 34.3% / 1.13 / 1.80 / -29% | 65% / 151 / 43% | 21.4% / 1.23 |
  | 2015-21 | 3,031 | mean 1.25 / worst 1.13 | 1.32 | 19.3% / 0.89 / **1.34** / -28% | 64% / 516 / 42% | 12.7% / 1.05 |

  In-sample statistics: 4-week CI of the PF mean is 0.99-1.65; raw p4 is 0.033; Holm across 53 gives 1.00; DSR 0.85.
- **Known caveats, stated before the run:**
  - **Post-hoc selection** after seeing 2015-21 results (best IS Sortino among 53, not the walk-forward pick), so a pass is weak evidence.
  - **Survivorship:** today's SP1500, with delisted names missing.
  - **The desk has already seen 2022+ results** for stage-2, F1 and the WS pool, and knew that bear tapes hurt.
  - **SPY is price-only**, which understates SPY by about 1.3-1.6%/yr.
  - The price-quality screen looks at each name's full cached frame, as the engine does.

## RESULT (appended 2026-11-17 10:01 CST; frozen section above unchanged)
> **FAIL on all three legs.** The gate-era PF mean is **0.99** (needs 1.20) and the worst is **0.86** (bear_rates; needs 1.00). The book Sortino over 2022-01-03..2026-11-16 is **0.66 vs SPY 0.88** (price-only) and about 1.00 for SPY total return (estimate). At 0.10% costs the PF is 1.03 / 0.89, which still fails. The joint bootstrap gives P(PF legs pass) = 0.09 at both block lengths, and P(book Sortino > SPY) = 0.35-0.38 (price) and 0.29-0.30 (total-return estimate). Run once. No reruns, no tweaks.

Run log:
- **First launch:** crashed before any metric. The script read a config key that doesn't exist (`first_entry_signal_date`), and there was no results file.
- **Fix:** pure bug fix. The line was hard-coded to 2021-12-01, which matches the frozen text ("the 2021-12-31 month-end signal is the first one considered"). No definition changed, and the config hash is unchanged.
- **Script hashes:** frozen `3c98e1e5...4714`; as run `8a263972d837c096f66f64ef0cddffc23918e34cb7e04bcb342961f9f45e462a`. The crash log is `holdout_crash1.log`.
- **Second launch:** completed. The results file confirms config sha256 `9f3170ae...8360`.
- **Data:** universe 1,475 of 1,502 kept (27 have no data or were screened); last bar 2026-11-16.

| Window | n | PF net | @0.10% | PF 95% CI (1w / 4w) | Win | EV (R) | Book CAGR / Sharpe / Sortino / MDD | Expo / book trades / book win | SPY price CAGR / Sharpe / Sortino / MDD | SPY TR est CAGR / Sortino |
|---|---|---|---|---|---|---|---|---|---|---|
| **bear_rates** 2022-01-03..2023-12-29 | 761 | **0.86** | 0.89 | 0.49-1.36 / 0.50-1.36 | 31% | -0.18 | 7.8% / 0.42 / 0.58 / -24% | 64% / 150 / 35% | 0.0% / 0.10 / 0.14 / -25% | 1.4% / 0.24 |
| **recent_current** 2024-01-02..2026-11-16 | 1,773 | **1.13** | 1.18 | 0.76-1.66 / 0.74-1.65 | 38% | +0.08 | 12.1% / 0.51 / 0.70 / **-44%** | 63% / 223 / 38% | 16.7% / 1.06 / 1.56 / -19% | 18.4% / 1.69 |
| F22 Jan-Oct 2022 (diag) | 251 | 0.74 | 0.77 | 0.25-1.46 / 0.28-1.45 | 28% | -0.29 | -1.9% / 0.10 / 0.13 / -24% | 66% / 70 / 34% | -27.9% / -1.21 / -1.61 / -25% | -26.9% / -1.53 |
| F26 post-06-29 (diag) | 264 | 0.67 | 0.69 | 0.11-1.57 / 0.18-1.53 | 33% | -0.26 | -40.4% / -1.08 / -1.35 / -21% | 61% / 38 / 26% | -0.4% / 0.04 / 0.06 / -6% | 1.0% / 0.19 |
| **Holdout overall** 2022-01-03..2026-11-16 | 2,534 | 1.05 | 1.09 | 0.76-1.42 / 0.75-1.43 | 36% | 0.00 | 10.3% / 0.48 / **0.66** / **-44%** | 63% / 373 / 37% | 9.6% / 0.61 / **0.88** / -25% | 11.1% / 1.00 |

Gate legs:

| Leg | Value | Bar | Result |
|---|---|---|---|
| PF mean (bear_rates, recent_current) | 0.99 | >= 1.20 | **FAIL** |
| PF worst | 0.86 (bear_rates) | >= 1.00 | **FAIL** |
| Book Sortino 2022-26 vs SPY price-only | 0.66 vs 0.88 | > | **FAIL** (also fails vs the TR estimate, 1.00) |

Bootstrap of the gate eras:

| Blocks | PF mean CI | Worst CI | P(mean >= 1.20) | P(worst >= 1.00) | P(PF pass) |
|---|---|---|---|---|---|
| 1-week | 0.72-1.36 | 0.49-1.22 | 0.13 | 0.19 | 0.09 |
| 4-week | 0.73-1.35 | 0.51-1.22 | 0.13 | 0.19 | 0.09 |

**IS vs holdout for this exact config:**

| Measure | IS 2015-21 | Holdout 2022-26 |
|---|---|---|
| PF mean / worst | 1.25 / 1.13 | 0.99 / 0.86 |
| Book Sortino vs SPY | 1.34 vs 1.05 | 0.66 vs 0.88 |
| Book CAGR vs SPY | 19.3% vs 12.7% | 10.3% vs 9.6% |
| Book MDD | -28% | -44% |
| Win rate (trades) | 42% | 36% |

**Reading:**
- The book beat SPY on return in bear_rates: +7.8% vs 0.0% CAGR, and Sortino 0.58 vs 0.14. Even so, the full trade list lost money there (PF 0.86, 31% wins). The 10-slot book took only 150 of the 761 trades, and that subset did better.
- In recent_current it trailed SPY badly (Sortino 0.70 vs 1.56) and drew down 44%, more than twice Sam's 20% guardrail.
- Post-06-29 is deeply negative again (PF 0.67, book -40% annualized), the same pattern as the stage-2 family.
- IS edge (PF 1.25) shrank to about 1.0. That is consistent with a post-hoc pick regressing to the mean.

## Flags
- **Post-hoc selection.** This config was picked after seeing 2015-21 results: the best IS Sortino of 53 variants, not the walk-forward pick, with Holm p 1.00. A pass would have been weak evidence; the fail is informative.
- **Survivorship.** The universe is today's SP1500 with delisted names missing, which biases results up. The fail is robust to it.
- **Holdout not pristine.** The desk had already seen 2022+ results for stage-2, F1 and the WS pool.
- **SPY is price-only** from the cache. Total-return SPY is an **estimate** at a 1.4%/yr dividend yield; no dividend data exists locally and none was fetched. Using it makes the Sortino leg worse (1.00).
- **Lookahead.** Completed-bar month-end signals, next-open fills, indicators from pre-2022 warm-up only. The price-quality screen uses each name's full frame, as the engine does.
- **Small n.** The diagnostic windows have 251 and 264 trades, but only 70 and 38 book trades. The gate eras have 761 and 1,773 trades.
- **Costs.** 0.34% round trip; at 0.10% the verdict doesn't change.

**Verdict:** MOM126 top 10% is dead on holdout. It goes in the dead list with the stage-2/pts_52w family and F1. Do not rerun or tweak it.

Files: `experiments/backtester/mom126_holdout_2026_11_17/`: `frozen_config.json`, `holdout.py`, `holdout.log`, `holdout_crash1.log`, `holdout_results.json`, `holdout_trades.parquet`.

---

*Last compiled: 2026-11-17*
