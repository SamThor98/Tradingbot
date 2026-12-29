---
source: n/a (quant agent independent review; repo HEAD 7ec302d; experiments/backtester/mom126_holdout_2026_11_17/ and experiments/backtester/entry_search_2026_11_17/; read-only Python piped over stdin on DESKTOP-B7O4H9H, nothing written except this page and its index line)
created: 2026-11-17
updated: 2026-11-17
title: "Quant review 2026-11-17: MOM126 top-10% R0 single-shot holdout + entry-search audit"
type: review
tags: [quant, book-gate, review, holdout, pre-registration, momentum, multiple-testing, deflated-sharpe, slot-subset, regime, sortino]
---

# Quant review: MOM126 top-10% R0 holdout and the 11-17 entry search (2026-11-17)

> **FAIL on every gate leg, and the fail is robust.** I re-ran the frozen holdout model in memory and every number matches backtester's (PF 0.8557 / 1.1305, Sortino 0.656 vs 0.880, MDD -43.7%, the saved trade file is identical). The freeze is clean: the config hash verifies, the as-frozen script hash verifies by reconstruction (only the one bug-fix line differs), and nothing 2022+ for this config existed before 10:00 CST. The fix changes no trade. **The 0.86 bear_rates PF is not a slot-luck draw:** the gate PF uses all 761 candidate trades, and the 150 the book took were a *lucky* subset (PF 1.21, 94th percentile of 1,000 random admission orders; random median 0.95). Under random admission the book beats SPY's Sortino in only 3% of orders over 2022-26. Multiple testing: Holm 1.0, deflated Sharpe 0.47 at N=54. **Entry-search audit:** hash, count of 53, best Holm 0.15, untouched holdout and the regime-block numbers all verify. **One error: the best DSR in the search is 0.85 (this exact config), not 0.72** (0.72 is the q=5% twin). Review of [[bt-2026-11-17-mom126-holdout-preregistration]] and [[bt-2026-11-17-entry-search-preregistration]].

Read-only throughout. No orders and no code edits. Prior review: [[quant-2026-11-17-clean-rerun-review]]. Related: [[bt-2026-11-17-clean-book-gate-rerun]], [[event-definitions]], [[backtest]].

Caveats on every number below:
- SPY is price-only (Schwab cache). The total-return line is backtester's 1.4%/yr estimate; no dividend data was fetched.
- The universe is today's SP1500 (survivorship biased up), so true results are likely worse.
- "Book" is the pre-registered replay: 10 slots x 10% of equity, gross <= 100%, cash 0%, same-day admission by mom descending then ticker, next-open entry, 40-session max hold with half off at 2R and a 3-ATR chandelier trail.

## Verdict table

| Gate leg | Bar | Holdout value (my recompute) | Result |
|---|---|---|---|
| PF mean, bear_rates + recent_current, net 0.34% | >= 1.20 | 0.993 (0.856, 1.130). At 0.10%: 1.034 | **FAIL** |
| PF worst era | >= 1.00 | 0.856 (bear_rates). At 0.10%: 0.893 | **FAIL** |
| Book Sortino 2022-01-03..2026-11-16 vs SPY | > SPY | 0.656 vs 0.880 price-only, vs 0.999 TR estimate | **FAIL** |
| Multiple testing (53 search variants + this holdout) | Holm < .05 / DSR > 0.95 | Holdout one-sided p(PF <= 1) 0.39-0.40, Holm 1.0. DSR 0.47 (N=54, SR0 0.51); 0.38 (N=232, all trials since 11-16) | **FAIL** |
| (Guardrail, not gating) Book MDD | Sam's 20% | -43.7% (recent_current) | Breach |

Bootstrap of the PF legs, my own seed (5,000 reps, week blocks): P(PF legs pass) 0.090 (1-week) and 0.091 (4-week). Mean CI 0.73-1.37, worst CI 0.49-1.23. Backtester: 0.089 / 0.091. Agree.

## (1) Pre-2022 freeze

- **Config hash: verified.** `frozen_config.json` sha256 = `9f3170aea5fe282e79a7c5461820a0ffd8493558d30d0c468147a344718a8360`, and the same hash is embedded in `holdout_results.json`.
- **As-frozen script hash: verified by reconstruction.** The as-run `holdout.py` hashes to `8a263972...e462a` as logged. Putting back the one original line from the crash traceback (`i_start = DATES.searchsorted(pd.Timestamp(CFG["holdout"]["first_entry_signal_date"]))`) reproduces the frozen hash `3c98e1e5...4714` exactly. So the fix is the only change.
- **Timeline (file mtimes, CST; `experiments/` is gitignored, so there is no git trail):**

  | Time | File |
  |---|---|
  | 09:36:36 | entry-search `preregistration_search.json` |
  | 09:42:18 | entry-search `search_results_IS.json` (IS only, last bar 2021-12-31) |
  | 09:44:32 | `finalists.json` (empty) |
  | 10:00:02 | `frozen_config.json` (the JSON says "frozen 09:59"; the 1-3 minute label gap doesn't matter) |
  | 10:00:50 | `holdout_crash1.log` (crashed before any metric) |
  | 10:00:58 | `holdout.py` (bug fix) |
  | 10:01:36 | `holdout_results.json`, `holdout_trades.parquet`, `holdout.log` |
  | 10:02:24 | wiki prereg page (frozen text and result written together) |

- **No sign of a prior holdout look.** A search of `experiments/` for A_MOM / mom126 finds only the entry-search files (IS only, truncation asserted at load) and this folder. No other file was written after 09:00 under `experiments/` or the C: runtime copy.
- **Note:** the wiki page's "frozen" section was written at 10:02:24, after the result. The real pre-result artifact is the JSON config, and its content matches the wiki text.
- **How it was chosen.** `A_MOM|L=126|q=0.1|R0` is row 1 of the 53 pre-registered variants (A_MOM grid L {126, 252} x q {10%, 5%} x {R0, RQ, RQX}). It was not a finalist and not the walk-forward pick (the fold-2 pick was the q=5% RQ twin). It had the highest IS book Sortino of all 53 (1.34) and the highest DSR (0.85). It was picked post hoc from IS results only. One researcher degree of freedom: `finalists.json` lists the q=5% R0 twin as the A_MOM near miss, but the holdout used q=10%, and the selection criterion switched from walk-forward PF to best IS Sortino. That is IS-only and doesn't leak 2022+ data, but it is a post-hoc choice.
- **Desk-level contamination (already flagged by backtester):** the desk had seen 2022+ results for other families, which is why bear tapes were expected to hurt.

## (2) The crash fix

- The frozen config has no `first_entry_signal_date` key. The fix hard-codes `2021-12-01`. That is not literally the pre-registered "2021-12-31 month-end signal", but signals exist only on month-ends, and the only December 2021 month-end is 2021-12-31.
- **Proof of no economic change:** re-running the simulation with `i_start = 2021-12-31` gives an identical trade list (same tickers, signal, entry and exit indices, and net returns). The first signal used is 2021-12-31 and the first fill is 2022-01-03. 0 pre-2022 fills were dropped. My in-memory rerun also matches the saved `holdout_trades.parquet` exactly.

## (3) Slot-subset effect

PF and EV are equal-weight net per trade, by entry date. "Taken" means the 10-slot book admitted the trade.

| Window | All candidates: n / PF / EV (R) | Taken: n / PF / EV (R) | Not taken: PF / EV (R) |
|---|---|---|---|
| bear_rates | 761 / **0.856** / -0.175 | 150 / 1.207 / +0.031 | 0.749 / -0.226 |
| recent_current | 1,773 / 1.130 / +0.076 | 223 / 1.305 / +0.168 | 1.094 / +0.063 |
| holdout overall | 2,534 / 1.047 / +0.001 | 373 / 1.269 / +0.113 | 0.996 / -0.019 |
| F22 Jan-Oct 2022 | 251 / 0.737 / -0.288 | 70 / 1.065 / -0.086 | 0.597 / -0.366 |
| F26 post-06-29 | 264 / 0.667 / -0.256 | 38 / 0.569 / -0.403 | 0.690 / -0.232 |

**Random admission (1,000 random same-day orders, same 10-slot / 10% / cash rules; 5th / median / 95th percentile):**

| Window | Taken PF | Taken EV (R) | Book Sortino | Book CAGR | Book MDD | Actual book percentile (PF / Sortino / MDD) | P(Sortino > SPY price / TR) |
|---|---|---|---|---|---|---|---|
| bear_rates | 0.72 / 0.95 / 1.21 | -0.28 / -0.13 / +0.04 | -0.95 / -0.15 / 0.62 | -15% / -4% / +8% | -36% / -25% / -20% | 94th / 93rd / 58th | 0.25 / 0.18 |
| recent_current | 0.97 / 1.23 / 1.54 | -0.04 / +0.13 / +0.29 | -0.10 / 0.62 / 1.37 | -4% / +8% / +20% | -36% / -26% / -20% | 67th / 58th / **0.2nd** | 0.02 / 0.01 |
| holdout overall | 0.93 / 1.11 / 1.31 | -0.09 / +0.02 / +0.13 | -0.21 / 0.31 / 0.82 | -6% / +3% / +11% | -45% / -31% / -23% | 91st / 86th / 8th | 0.03 / 0.01 |

Reading:
- **0.86 is representative, not bad luck.** The PF legs are scored on all 761 candidates, so slot admission doesn't affect them at all. The 150-trade book subset was the lucky part: PF 1.21 vs a random-order median of 0.95, and in 26% of random orders the taken PF is at or below 0.86.
- **The book Sortino leg is also flattered, not hurt, by the mom-first order.** The actual 0.66 sits at the 86th percentile of random orders, whose median is 0.31. A fair draw fails the SPY comparison in 97% of orders.
- **The -44% drawdown is order-specific.** It is worse than 99.8% of random orders in recent_current. Admitting the highest-momentum names first concentrates the book in the same hot cluster, and that cluster crashed together. Expect about -26% under a neutral order, which still breaches the 20% guardrail.

## (4) Recompute of the legs, Sortino, drawdown and multiple testing

- **PF legs:** recomputed to 4 decimals from the re-simulated trades, which match the parquet: bear_rates 0.8557, recent_current 1.1305, mean 0.9931, worst 0.8557. At 0.10%: 1.0342 / 0.8929. F22 0.7373 and F26 0.6671. Agree.
- **Book vs SPY:**

  | Window | Book CAGR / Sortino / MDD | SPY price CAGR / Sortino / MDD | SPY TR est Sortino |
  |---|---|---|---|
  | bear_rates | 7.8% / 0.58 / -24.4% | 0.0% / 0.14 / -25.4% | 0.24 |
  | recent_current | 12.1% / 0.70 / **-43.7%** | 16.7% / 1.56 / -19.0% | 1.69 |
  | holdout overall | 10.3% / 0.66 / -43.7% | 9.6% / 0.88 / -25.4% | 1.00 |

- **Sortino bootstrap** (circular day blocks, 2,000 reps): P(book Sortino > SPY) = 0.35 (5-day) and 0.33 (20-day) price-only; 0.29 and 0.27 vs the TR estimate. Backtester: 0.35-0.38 and 0.29-0.30. Agree within Monte Carlo noise.
- **Multiple testing:**
  - Holdout p for H0 "overall PF <= 1" is 0.39-0.40 by week-block bootstrap. It fails even as a single pre-registered test; Holm across 54 gives 1.0.
  - Deflated Sharpe of the holdout book (annual Sharpe 0.48, daily skew and kurtosis included): SR0 = 0.509 for N=54, using the variance of the 53 IS book Sharpes; my N=53 SR0 of 0.5077 matches the search's 0.5077 exactly. DSR = **0.47**. Counting all trials since 11-16 (173 + 5 + 53 + 1 = 232): SR0 0.62, DSR 0.38. The undeflated PSR vs 0 is 0.85.

## (5) IS -> OOS decay

Same config, IS 2015-21 vs holdout 2022-26:
- PF mean / worst: 1.25 / 1.13 -> 0.99 / 0.86.
- Book Sortino: 1.34 (vs SPY 1.05) -> 0.66 (vs 0.88).
- MDD: -28% -> -44%. Win rate: 42% -> 36%.

This is what overfitting looks like. It was the best of 53 on IS Sortino, its IS PF CI (0.99-1.65) already touched 1.0, and its Holm p was 1.00. The expected maximum Sharpe from 53 noise trials (0.51) is about what it delivered out of sample (0.48). Regression to the mean, plus a harder tape, fully explains the decay. There is no evidence of an edge.

## (B) Entry-search audit (light)

- **Prereg hash: verified.** `preregistration_search.json` sha256 `5459a1b77eb2f1a338ee8f75b40e88d8371831909dbe0379ed0f89774283be05`, which matches the wiki, `finalists.json` and the results summary. Its mtime (09:36:36) predates `search.py` (09:40:52, the logged pandas bug fix; no crash log was kept) and the results (09:42:18). The `search.py` hash `53d9f4ad...85c9` matches the results and the holdout config.
- **Count: 53 verified.** The grid is 12 + 9 + 12 + 12 + 8 = 53; `search_results_IS.json` holds 53 variants and the log prints 53 rows.
- **Best Holm: 0.148 verified.** That is B_PULL RSI2<5 RQ (raw p4 0.0028). I recomputed Holm from the raw p4 values and it matches every reported value.
- **Best DSR: discrepancy.** The best is **0.846, for `A_MOM|L=126|q=0.1|R0`** (next: B_PULL RSI2<5 RQX 0.82, RSI2<10 RQX 0.80). The 0.72 in the wiki summary is `A_MOM|L=126|q=0.05|R0`. Verdict unchanged (0.85 < 0.95), but the wiki line should read 0.85.
- **Holdout untouched: verified.** `search.py` cuts every frame at 2021-12-31 right after load and asserts it (`d.index.max() <= IS_END`, `DATES.max() <= IS_END`). The results show last_date 2021-12-31, and the truncation-invariance test logged 0 mismatches.
- **Regime-block numbers: verified** from `search.log`:
  - gap drift `D_GAP|g=0.07|m=2.0`: R0 0.84 -> RQ 0.38, RQX 0.27;
  - momentum `A_MOM|L=126|q=0.1`: R0 1.34 -> RQ 0.56, RQX 0.31.
- **Why the blocks hurt in 2015-21: they cut the rebound entries.** I compared each R0 trade list with its RQ twin (same ticker and signal bar):

  | Variant | R0 n / PF | Blocked by RQ: n / PF / EV | Kept: n / PF | Share of blocked net return from rebound windows* |
  |---|---|---|---|---|
  | A_MOM L126 q10% | 3,031 / 1.28 | 883 / **1.64** / +2.75% | 2,148 / 1.13 | 97% (197 trades, PF 4.9) |
  | D_GAP g7% m2 | 676 / 1.60 | 186 / **1.96** / +3.97% | 490 / 1.46 | 66% (63 trades, PF 3.5) |

  \*Rebound windows: 2016-02-15..06-30, 2019 Q1 and 2020-04..12. The best blocked quarters are 2020 Q4 (PF 6.0), 2020 Q2 (5.9) and 2018 Q2 (8.6). The blocks did help in 2015 Q3, 2018 Q4 and 2020 Q1, but missing the recoveries cost more.
  - The RQ rules ("8% off the 63-day high", "vol > 1.5x median" and especially "20 sessions after SPY regains SMA200") are on exactly when V-shaped recoveries begin.
  - This is the same mechanism as the earlier finding that SMA filters dropped the 2020 recovery winners.
  - With one real bear in the IS (2020), this says nothing about whether a block helps in a 2022-style grind. Any regime exit should be judged on 2022 / post-0629 without giving up the rebound legs.

## Discrepancies and flags

1. **Entry search, best DSR is 0.85, not 0.72** (wiki summary). Not a verdict changer.
2. The `frozen_config.json` mtime (10:00:02) is later than its "09:59" label. It still precedes the crash (10:00:50) and the results (10:01:36). Experiments are gitignored, so mtimes and the embedded hashes are the only audit trail.
3. The wiki "frozen" section was written together with the result (10:02:24). Only the JSON is a true pre-result artifact; its content matches.
4. The bug fix literal is 2021-12-01, not 2021-12-31. It is economically identical (verified: identical trade list).
5. Wiki "Reading" says the 150-trade subset "did better". True, but 0.86 isn't a slot artifact: the gate PF is slot-independent and the book subset was lucky (94th percentile).
6. The -44% MDD is order-specific (0.2nd percentile of random orders). A neutral order gives about -26%; still a breach.
7. The holdout universe screen kept 1,475 names (screen on full frames) vs 1,405 in the IS search (screen on frames truncated at 2021). Names like DVN, KDP, TDG and INSW were excluded in IS as non_positive_price but kept in the holdout. That is a mild full-frame look in the universe; direction unclear, not a verdict changer.
8. The F22 end date is 2022-10-17 in the holdout vs 2022-10-15 in the entry-search plan (Saturday vs Monday, one extra session). Trivial.
9. The selection switched from the pre-registered rule (walk-forward PF) to best IS Sortino, and from the named q=5% near miss to q=10%. IS-only, but a post-hoc degree of freedom, which is already priced in by the Holm 1.0 / DSR deflation.

## Note for the next search

- Momentum, pullback, gap and pts_52w now all fail on holdout or IS book-vs-SPY. Before more variants, consider whether a 10-slot 10% book can beat SPY's Sortino at all over 2022-26 with this universe. The SPY benchmark itself is the binding leg.
- If a regime exit is tried, pre-register it with a rebound re-entry rule, because the RQ blocks cost most of their value in the recoveries.
- Pre-register the same-day admission order too, and report random-admission percentiles for the book metrics: mom-first ordering moved Sortino from about 0.31 to 0.66 and MDD from about -26% to -44%.

## Assumptions

- PF is equal-weight net % per trade, by entry date. EV in R = net / stop_pct.
- Random admission keeps every frozen book rule and replaces only the same-day order with a uniform random key (seed 42, 1,000 orders per window).
- PF bootstrap: week blocks (1 and 4 weeks), 5,000 reps, eras resampled independently, seed 9. Sortino bootstrap: circular day blocks (5 and 20), 2,000 reps.
- DSR uses Bailey and Lopez de Prado with the variance of the 53 IS book Sharpes as the trial variance. N=232 also counts the 11-16 173-variant search and the 5-variant clean rerun.
- The analysis ran by exec'ing the as-run `holdout.py` model code in memory, with the results-file and argv guards bypassed and no file writes. A copy of the script is on the quant box at `/workspace/mom_audit/audit.py`.

---

*Last compiled: 2026-11-17*
