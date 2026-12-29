---
source: experiments/backtester/entry_search_2026_11_17/
created: 2026-11-17
updated: 2026-11-17
title: "Backtest 2026-11-17: new entry-strategy search, in-sample 2015-2021 only, pre-registration (no finalists)"
date: 2026-11-17
type: backtest
tags: [backtest, book-gate, entry-search, pre-registration, walk-forward, momentum, pullback, breakout, gap, relative-strength, regime, holm, deflated-sharpe, survivorship]
---
# New entry-strategy search: pre-registration (2026-11-17)

> **None qualified. No finalists, so nothing is frozen for the holdout.** 53 pre-registered variants across 5 new families were scored on 2015-2021 only. Each family's walk-forward pick fails at least one rule. The binding legs are (1) **book Sortino vs SPY buy-and-hold** (SPY 1.05 over 2015-21, price-only) and (2) **multiple testing**: the smallest Holm p is 0.15 (needs < 0.05), and the best deflated Sharpe probability is 0.72. D_GAP passes every PF and walk-forward leg (WF 1.43 / 1.18) but its book Sortino is 0.77. No 2022+ bar was loaded into any computation. Per the pre-registration, I did not loosen any threshold.

Repo HEAD `7ec302d` (PR #69). Offline and read-only: price cache only, 0 fetches, 0 Schwab calls, no app, dashboard or config edits. Ran from the C: copy (`C:\tb_clean_rerun_2026_11_17`) for code and venv; the cache was read from `experiments/backtester/clean_rerun_2026_11_17/price_cache`. Review: pending (quant). Related: [[bt-2026-11-17-clean-book-gate-rerun]], [[quant-2026-11-17-clean-rerun-review]], [[bt-2026-11-16-strategy-search-book-gate]], [[quant-2026-11-16-book-gate-review]], [[bt-2026-11-17-debate-candidates]], [[event-definitions]], [[backtest]].

## Pre-registration (written before any run)
`preregistration_search.json`, sha256 `5459a1b77eb2f1a338ee8f75b40e88d8371831909dbe0379ed0f89774283be05` (the hash was identical on the PC before the run).
- **In sample:** signals and every metric 2015-01-01 to 2021-12-31. Each frame is cut at 2021-12-31 right after load, before the PR #69 price-quality screen, indicators and trades. **Holdout:** 2022-01-01 onward, untouched.
- **Clean setup:** next-open fills; warm-up from 2013-01 (more than 420 calendar days and 252 sessions; a name also needs 252 bars of its own); PR #69 `screen_price_quality`; same-day book admission by signal_score, then ticker; no exit-field sort.
- **Universe:** the engine's SP1500 list intersected with the cache, minus ETFs and screen exclusions: 1,405 of 1,502 names (97 excluded: not listed by 2021, or screened). **Liquidity floor:** close >= $5 and 20-day average dollar volume >= **$20M**.
- **Fixed exit (all variants, Sam's style):**
  - Stop at 2.0x ATR14 (= 1R). Half off at +2R.
  - After the half is off, the stop moves to breakeven and the rest trails at the highest close minus 3x ATR (exit at the next open).
  - Max hold 40 sessions. Realized median hold is 20-36 sessions.
- **Costs:** 0.34% round trip (0.10% sensitivity shown).
- **Regime options** (quant's blocks): `R0` none. `RQ` blocks entries when any of these holds: SPY more than 8% below its 63-day high; SPY 20-day vol above 1.5x its 252-day median; SPY below a falling SMA50; within 20 sessions after SPY regains its SMA200. `RQX` is RQ plus an exit at the next open on any RQ day.
- **Families and grids, 53 variants (hard cap 60):**

  | Family | Definition | Grid | Variants |
  |---|---|---|---|
  | A_MOM | Month-end momentum, skip month (C[t-21]/C[t-L]), top q, in trend | L {126, 252} x q {10%, 5%} x regime {R0, RQ, RQX} | 12 |
  | B_PULL | Pullback in trend (C > SMA200, SMA50 > SMA200) | trigger {RSI2<5, RSI2<10, 3-day <= -6%} x {R0, RQ, RQX} | 9 |
  | C_VCB | Tight 20-day range, then a close above the 20-day high on volume | range W {10%, 15%} x volume m {1.5, 2.0} x {R0, RQ, RQX} | 12 |
  | D_GAP | Gap up, high volume, holds into the close (C >= O, upper half of the day's range), C > SMA200 | gap g {4%, 7%} x volume m {2, 3} x {R0, RQ, RQX} | 12 |
  | E_RSX | Weekly: return minus own sector ETF return (L), top q, stock and ETF in trend | L {63, 126} x q {10%, 5%} x {RQ, RQX} | 8 |

- **Walk-forward inside IS:**
  - Fold 1: pick by late_bull (2015-17) PF, then score on volatility_chop (2018-19).
  - Fold 2: pick by the LB+VC mean, then score on crash_recovery (2020-21).
- **Finalist rule (all required):**
  - Family WF PF mean >= 1.20 and worst >= 1.00.
  - The pick's 3-era PF mean >= 1.20 and worst >= 1.00.
  - Book Sortino above SPY buy-and-hold over 2015-21.
  - n >= 100 per sub-era.
  - At least half of its one-step grid neighbours have mean >= 1.10 and worst >= 0.95.
  - Holm (across 53) one-sided 4-week-block bootstrap p < 0.05 for pooled PF <= 1.
  - At most 4 finalists, 1 per family.

## Result: walk-forward and finalist checks
| Family | Fold-1 pick (by LB) -> VC PF | Fold-2 pick (by LB+VC) -> CR PF | WF mean / worst | Failed checks (fold-2 pick) |
|---|---|---|---|---|
| A_MOM | `A_MOM|L=126|q=0.05|RQ` -> 1.33 | `A_MOM|L=126|q=0.05|RQ` -> 1.05 | 1.19 / 1.05 | wf_mean>=1.20, book_sortino>spy, holm_p4<0.05 |
| B_PULL | `B_PULL|trigger=RSI2<5|RQ` -> 0.91 | `B_PULL|trigger=RSI2<5|RQ` -> 1.54 | 1.23 / 0.91 | wf_worst>=1.00, pf_worst>=1.00, book_sortino>spy, stable_neighbours, holm_p4<0.05 |
| C_VCB | `C_VCB|W=0.1|m=2.0|RQ` -> 0.93 | `C_VCB|W=0.15|m=2.0|RQ` -> 0.95 | 0.94 / 0.93 | wf_mean>=1.20, wf_worst>=1.00, pf_mean>=1.20, pf_worst>=1.00, book_sortino>spy, stable_neighbours, holm_p4<0.05 |
| D_GAP | `D_GAP|g=0.04|m=3.0|RQ` -> 1.18 | `D_GAP|g=0.07|m=3.0|R0` -> 1.68 | 1.43 / 1.18 | book_sortino>spy, holm_p4<0.05 |
| E_RSX | `E_RSX|L=126|q=0.05|RQ` -> 1.18 | `E_RSX|L=126|q=0.05|RQ` -> 1.07 | 1.12 / 1.07 | wf_mean>=1.20, pf_mean>=1.20, holm_p4<0.05 |

## Top 10 by IS 3-era PF mean (net 0.34%; book = 10 slots x 10%, 2015-21; SPY 12.7% CAGR / Sharpe 0.76 / Sortino 1.05 / MDD -34%)
| # | Variant | PF LB / VC / CR (n) | Mean / worst | @0.10% | 4wk CI mean | p1 / p4 | Holm | DSR | Book CAGR / Sharpe / Sortino / MDD | Win / trades / expo |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | `D_GAP|g=0.07|m=2.0|R0` | 1.10 / 1.33 / 2.13 (217/192/267) | 1.52 / 1.10 | 1.60 | 1.07-2.09 | 0.003 / 0.010 | 0.49 | 0.57 | 9.3% / 0.57 / 0.84 / -28% | 47% / 423 / 60% |
| 2 | `D_GAP|g=0.07|m=3.0|R0` | 1.14 / 1.40 / 1.68 (200/170/199) | 1.41 / 1.14 | 1.48 | 1.04-1.92 | 0.007 / 0.019 | 0.88 | 0.52 | 8.2% / 0.53 / 0.77 / -28% | 47% / 404 / 57% |
| 3 | `D_GAP|g=0.07|m=2.0|RQ` | 1.15 / 1.17 / 1.85 (166/117/209) | 1.39 / 1.15 | 1.46 | 0.89-2.03 | 0.055 / 0.082 | 1.00 | 0.25 | 3.0% / 0.26 / 0.38 / -29% | 46% / 314 / 45% |
| 4 | `B_PULL|trigger=ret3<=-6%|RQ` | 1.34 / 0.94 / 1.78 (1230/1047/3358) | 1.35 / 0.94 | 1.43 | 1.10-1.69 | 0.000 / 0.005 | 0.24 | 0.60 | 9.7% / 0.60 / 0.88 / -23% | 46% / 444 / 66% |
| 5 | `D_GAP|g=0.07|m=2.0|RQX` | 0.98 / 1.12 / 1.93 (166/117/209) | 1.34 / 0.98 | 1.42 | 0.83-1.99 | 0.091 / 0.130 | 1.00 | 0.19 | 1.7% / 0.18 / 0.27 / -28% | 45% / 321 / 37% |
| 6 | `B_PULL|trigger=ret3<=-6%|R0` | 1.33 / 0.99 / 1.65 (1911/2134/4544) | 1.32 / 0.99 | 1.39 | 1.06-1.77 | 0.007 / 0.035 | 1.00 | 0.53 | 10.5% / 0.54 / 0.75 / -42% | 42% / 640 / 88% |
| 7 | `A_MOM|L=126|q=0.05|R0` | 1.15 / 1.42 / 1.39 (566/422/531) | 1.32 / 1.15 | 1.38 | 1.02-1.76 | 0.025 / 0.025 | 1.00 | 0.72 | 14.8% / 0.73 / 1.09 / -30% | 41% / 512 / 62% |
| 8 | `D_GAP|g=0.07|m=3.0|RQ` | 1.18 / 1.35 / 1.36 (154/103/153) | 1.30 / 1.18 | 1.37 | 0.91-1.83 | 0.079 / 0.119 | 1.00 | 0.21 | 2.1% / 0.21 / 0.31 / -28% | 45% / 299 / 42% |
| 9 | `B_PULL|trigger=RSI2<5|RQ` | 1.43 / 0.91 / 1.54 (4244/2942/4831) | 1.30 / 0.91 | 1.40 | 1.08-1.56 | 0.001 / 0.003 | 0.15 | 0.54 | 6.0% / 0.54 / 0.78 / -14% | 45% / 492 / 65% |
| 10 | `D_GAP|g=0.04|m=3.0|R0` | 1.17 / 1.20 / 1.51 (406/316/322) | 1.29 / 1.17 | 1.37 | 0.98-1.70 | 0.008 / 0.037 | 1.00 | 0.32 | 4.7% / 0.33 / 0.51 / -34% | 44% / 513 / 71% |

Per-era book vs SPY (same dates) for the same 10:

| Variant | Book Sortino LB / VC / CR | SPY Sortino LB / VC / CR | Book CAGR LB / VC / CR | SPY CAGR LB / VC / CR |
|---|---|---|---|---|
| `D_GAP|g=0.07|m=2.0|R0` | 0.48 / 0.55 / 1.44 | 1.08 / 0.95 / 1.23 | 3.3% / 4.0% / 27.2% | 9.1% / 9.8% / 21.4% |
| `D_GAP|g=0.07|m=3.0|R0` | 0.59 / 0.99 / 1.02 | 1.08 / 0.95 / 1.23 | 4.1% / 7.5% / 16.8% | 9.1% / 9.8% / 21.4% |
| `D_GAP|g=0.07|m=2.0|RQ` | 0.42 / 0.65 / 0.47 | 1.08 / 0.95 / 1.23 | 2.4% / 3.6% / 5.1% | 9.1% / 9.8% / 21.4% |
| `B_PULL|trigger=ret3<=-6%|RQ` | 0.78 / 0.26 / 1.25 | 1.08 / 0.95 / 1.23 | 7.6% / 1.8% / 17.6% | 9.1% / 9.8% / 21.4% |
| `D_GAP|g=0.07|m=2.0|RQX` | -0.05 / 0.02 / 0.65 | 1.08 / 0.95 / 1.23 | -0.7% / -0.1% / 8.7% | 9.1% / 9.8% / 21.4% |
| `B_PULL|trigger=ret3<=-6%|R0` | 0.66 / 1.28 / 0.61 | 1.08 / 0.95 / 1.23 | 7.2% / 17.3% / 9.6% | 9.1% / 9.8% / 21.4% |
| `A_MOM|L=126|q=0.05|R0` | 0.44 / 1.37 / 1.49 | 1.08 / 0.95 / 1.23 | 3.9% / 19.1% / 26.7% | 9.1% / 9.8% / 21.4% |
| `D_GAP|g=0.07|m=3.0|RQ` | 0.59 / 0.97 / 0.11 | 1.08 / 0.95 / 1.23 | 3.4% / 5.2% / -1.7% | 9.1% / 9.8% / 21.4% |
| `B_PULL|trigger=RSI2<5|RQ` | 0.15 / 0.64 / 1.29 | 1.08 / 0.95 / 1.23 | 0.6% / 4.3% / 13.6% | 9.1% / 9.8% / 21.4% |
| `D_GAP|g=0.04|m=3.0|R0` | 0.05 / -0.34 / 1.25 | 1.08 / 0.95 / 1.23 | -0.2% / -3.5% / 22.1% | 9.1% / 9.8% / 21.4% |

By family:

| Family | Variants | IS PF mean range | Best book Sortino (SPY 1.05) | Min Holm p |
|---|---|---|---|---|
| A_MOM | 12 | 1.03-1.32 | 1.34 | 1.00 |
| B_PULL | 9 | 1.12-1.35 | 1.26 | 0.15 |
| C_VCB | 12 | 0.90-1.08 | 0.80 | 1.00 |
| D_GAP | 12 | 1.20-1.52 | 0.84 | 0.49 |
| E_RSX | 8 | 1.09-1.20 | 1.17 | 1.00 |

All 53 variants: `is_table_all53.csv`.

## What the numbers say
- **Trade-level PF is not the problem; the book is.** 21 of 53 variants have an IS PF mean >= 1.20. Only 7 have a book Sortino above SPY's 1.05, and none of those 7 is a family's walk-forward pick that passes the rest. Win rates are 41-47%. With 10 slots the book takes 300-700 of thousands of signals, and it lags SPY in late_bull for every top-10 variant.
- **Regime blocks cost more than they save in 2015-21.** RQ/RQX cut D_GAP's book Sortino from 0.84 to 0.27-0.38 and A_MOM's from 1.34 to 0.31-0.56. The blocks sit out the V-shaped recoveries. (Expected: the IS has one real bear, 2020. This is not evidence about 2022.)
- **Best near misses (NOT finalists):**
  - `A_MOM|L=126|q=0.05|R0`: 1.15 / 1.42 / 1.39, book Sortino 1.09 vs 1.05. It lost the fold-2 pick to its RQ twin by 0.005 PF. Raw p4 0.025, Holm 1.00.
  - `A_MOM|L=126|q=0.1|R0`: 1.25 / 1.13, Sortino 1.34. Not a pick.
  - `D_GAP|g=0.07|m=3.0|R0`: WF pick, all PF legs pass, Sortino 0.77, Holm 0.88.
  - Promoting any of these would be choosing after seeing IS, which the pre-registration forbids.
- **C_VCB (volatility-contraction breakout) is dead in IS:** PF mean 0.90-1.08 and worst era 0.72-0.97.

## Flags
- **Holdout not pristine.** The desk has already seen 2022+ results for the stage-2 family, F1 and the WS pool ([[bt-2026-11-17-clean-book-gate-rerun]], the debates). Knowing that bear tapes hurt leaked mildly into the choice of families and regime blocks. Moot here, since there are no finalists.
- **Lookahead.**
  - Signals use completed bars; fills are at the next open (40/40 sampled entries equal the cache open on the entry date).
  - Truncation-invariance test: masks rebuilt on data cut at 2018-11-30 match the full-IS masks on every date through 2018-10-31, with **0 mismatches across all 53**.
  - The sector proxy and the regime are point in time.
  - Up to 355 trades per variant (B_PULL RSI2<10; under 2% of its trades) were still open on 2021-12-31 and are marked at that close.
- **Survivorship.** The universe is today's SP1500; delisted names are missing. This biases IS upward, which makes the fail stronger.
- **Multiple testing.** 53 variants, Holm and DSR (N=53, SR0 = 0.51 annualized) applied. The 173-variant 11-16 search and 5-variant clean rerun are not counted, so the real haircut is larger.
- **Small n.** Every variant has n >= 100 per sub-era except D_GAP g=7% with RQ/RQX: VC 103-117, close to the floor. Book trade counts are 300-700 over 7 years.
- **Costs.** 0.34% round trip. At 0.10%, PF means rise by 0.05-0.11. That changes no check, because the failures are Sortino and Holm.
- **Data.**
  - SPY and stocks are price-only (Schwab, split- but not dividend-adjusted), so SPY is understated by about 1.5-2% a year. A total-return SPY makes the Sortino leg harder.
  - The repo's `.sector_map_cache.json` resolves only 274 of about 1,500 names, so E_RSX uses a trailing-252-day max-correlation sector-ETF proxy (assigned on 89% of name-days).
  - There are no earnings dates, so D_GAP mixes earnings and non-earnings gaps.
  - **No fetch needed.** Nothing essential was missing.
- **Bug log.** The first launch crashed in signal construction (a pandas 3 read-only array) before any trade or metric was computed. The fix was mechanical (copy the array) and applies to all 53; no definitions changed.

## Holdout plan
None is pre-registered, because no finalist qualified. If any are frozen in a future round, the plan in the pre-registration applies: bear_rates (2022-23), recent_current (2024-), F22 (2022-01-01..10-15) and F26 (2026-06-30..11-16), each scored once. The gate is PF mean >= 1.20 and worst >= 1.00 net of 0.34% (with 0.10% sensitivity), plus book Sortino above SPY buy-and-hold on the same dates.

## Files
`experiments/backtester/entry_search_2026_11_17/`: `preregistration_search.json`, `search.py` (sha256 `53d9f4ad...85c9`), `search.log`, `search_results_IS.json`, `trades_IS.parquet` (IS trades only), `is_table_all53.csv`, `finalists.json` (empty list, with hashes).

---

*Last compiled: 2026-11-17*

## Correction (2026-11-17 11:17 CST)

Per [[quant-2026-11-17-mom126-holdout-review]]: the best deflated-Sharpe probability in this search was **0.85**, from `A_MOM|L=126|q=0.1|R0`, not 0.72 as stated above. The 0.72 belongs to the q=5% twin (`A_MOM|L=126|q=0.05|R0`). Every verdict above stands: 0.85 is still below 0.95, and no variant qualified. The original text is left unchanged.
