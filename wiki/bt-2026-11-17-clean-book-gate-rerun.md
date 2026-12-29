---
source: experiments/backtester/clean_rerun_2026_11_17/
created: 2026-11-17
updated: 2026-11-17
title: "Backtest 2026-11-17: clean book-gate rerun (PR #69 engine, next-open, era warm-up, untouched windows)"
date: 2026-11-17
type: backtest
tags: [backtest, book-gate, stage2, pts_52w, pullback, next-open, warm-up, untouched-windows, holm, deflation, survivorship]
---
# Clean book-gate rerun (2026-11-17)

> **Nothing clears. All 5 variants fail the book gate on the untouched windows.** Mean PF across the 6 untouched windows is 0.80 to 0.92 and the worst window is 0.20 to 0.46. Jan-Oct 2022 and post-2026-06-29 lose money for every variant. The joint week-block bootstrap gives P(gate) = 0.000 for each one, Holm p = 1.0, and the deflated best-of-5 mean is 0.72. The cap-37/30 near-miss from [[bt-2026-11-16-strategy-search-book-gate]] was a product of the old mid-October era starts plus post-hoc cap choice. Once the engine trades from January 1st with next-open fills, it disappears.

Repo HEAD `7ec302d` (PR #69 merged). The engine ran from a C: copy of the 7ec302d working tree and venv; the copy had no secrets and was used only for speed, because D: is exFAT USB. Reviewed by: pending ([[quant-2026-11-16-book-gate-review]] is the prior review). Related: [[bt-2026-11-16-strategy-search-book-gate]], [[quant-2026-11-16-book-gate-review]], [[backtest]], [[stage-2-analysis]], [[event-definitions]].

## Setup
- Engine: `scripts/run_multi_era_backtest_schwab_only.py`, stage2_only_aug, chunk 120, sp1500 (1,502 names).
- Settings: `BACKTEST_PRICE_CACHE_DIR` = the new clean cache (1,533 Schwab parquet files), `BACKTEST_ENTRY_FILL=next_open`, `BACKTEST_PRICE_QUALITY_ENABLED=true`.
- Variants: base `PTS_52W_CAP_MODE=off`; cap20/25/30 `PTS_52W_CAP_MODE=live`. Env was set per process only. No .env or live-config edits.
- F1 (pre-registered E3 pullback10w, `E3_pullback10w|vol=0|ext=1|nh=1|reg=breadth50||k=2.5|t=3.0|f=0.333|trail=sma50|H=40`) can't be expressed in the engine. It ran through the search harness (`f1_rerun.py`, logic verbatim from search.py) on the same cache. Universe: engine watchlist with the engine's quality exclusions applied, 1,475 names. Cost 0.32% RT.
- Untouched windows: Jan 1 to mid-Oct of 2015, 2018, 2020, 2022 and 2024 (the stretch the old books never traded), plus 2026-06-30 to 2026-11-16.
- Gate: mean PF >= 1.20 and worst >= 1.00, net of costs.
- PF: equal-weight net % per trade by entry date. 95% CIs come from a week-block bootstrap.
- Book: deterministic daily mark-to-market, 10 slots x 10%, gross <= 100%. Same-day order is by signal_score, then ticker; there is no exit_date sort. Also reported: a 50-seed random-order band and the repo's fixed `_simulate_portfolio_equity`, whose admission key is (entry_date, -score, ticker).
- Book CAGR on partial windows is annualized.

## Artifact confirmations (all 4 engine runs)
- `entry_fill=next_open`. Warm-up is 420 calendar days with 252 sessions required, using period type year/20.
- `price_cache_enabled=True`. Cache hit/partial/miss per era (identical across variants):

  | Era | Hit | Partial | Miss |
  |---|---|---|---|
  | recent | 1432 | 61 | 9 |
  | bear | 1373 | 120 | 9 |
  | crash | 1321 | 172 | 9 |
  | chop | 1254 | 239 | 9 |
  | late | 1140 | 353 | 9 |

  The 9 misses are the confirmed no-data names. Partials are pre-listing names.
- Real Schwab HTTP calls from the engine: 0. The guard logged no calls, and the C: runtime had no tokens.
- First entries: 2015-01-05/06, 2018-01-03, 2020-01-03, 2022-01-04 and 2024-01-03, so every era now starts in January.
- Price-quality exclusions per era:
  - recent: SEZL
  - bear: INSW, IVT, LPG, SEZL
  - crash: DVN, GEN, TPL, TDG, AFG, BCC, INSW, IVT, LAUR, LPG, PIPR
  - chop: GEN, KDP, TPL, TDG, BCC, HCC, INSW, LPG
  - late: GEN, KDP, TPL, TDG, AFG, BCC, FIZZ, HCC, INSW, LPG, PIPR, SLVM, SUPN
- `no_data_tickers`: 9 / 44 / 83 / 157 / 214 for recent / bear / crash / chop / late. Nine are always empty (ACA, BKH, BLFS, CWEN.A, HLX, INDV, LEG, QRVO, TCBI); the rest weren't listed yet. The artifact carries a `survivorship_note`. In addition, 27 universe names returned no Schwab data at all.

## Untouched windows: PF net (n), gate
| Variant | F15 | F18 | F20 | F22 | F24 | F26 post-0629 | Mean / worst | @0.34% | P(gate) | Holm |
|---|---|---|---|---|---|---|---|---|---|---|
| base (uncapped) | 0.96 (1309) | 0.97 (1693) | 0.90 (1114) | 0.44 (437) | 1.37 (1673) | 0.58 (841) | 0.87 / 0.44 | 0.87 / 0.44 | 0.000 | 1.0 |
| cap20 | 0.93 (474) | 1.06 (973) | 1.01 (610) | 0.46 (234) | 1.41 (1224) | 0.65 (681) | **0.92** / 0.46 | 0.92 / 0.46 | 0.000 | 1.0 |
| cap25 | 0.98 (905) | 1.01 (1339) | 0.98 (828) | 0.43 (318) | 1.41 (1506) | 0.60 (767) | 0.90 / 0.43 | 0.90 / 0.43 | 0.000 | 1.0 |
| cap30 | 0.87 (1173) | 0.98 (1515) | 1.04 (959) | 0.35 (369) | 1.45 (1615) | 0.65 (805) | 0.89 / 0.35 | 0.89 / 0.35 | 0.000 | 1.0 |
| F1 (harness) | 0.78 (1053) | 1.05 (1434) | 0.73 (578) | 0.20 (87, n<100) | 1.72 (2157) | 0.35 (729) | 0.80 / 0.20 | 0.80 / 0.20 | 0.000 | 1.0 |

Bootstrap 95% CI of the window-mean PF:

| Variant | Mean PF 95% CI |
|---|---|
| base | 0.74-1.04 |
| cap20 | 0.78-1.11 |
| cap25 | 0.77-1.09 |
| cap30 | 0.76-1.08 |
| F1 | 0.66-0.99 |

None of the upper bounds reaches 1.20. Best-of-5 deflation: the best observed mean is 0.92 (cap20), the q95 max deviation is 0.20, and the deflated lower bound is 0.72.

Selected per-window detail (net):
- **F22 (Jan-Oct 2022 bear)**:
  - Win rates: base 28%, cap20 26%, cap30 24%, F1 7%.
  - EV per trade: -2.8% to -5.6%.
  - Book exposure is only about 25%, so the regime filters cut size but not the losses.
  - SPY -28.6% annualized (price-only).
- **F26 (post-2026-06-29)**:
  - EV per trade: -1.4% (cap30) to -4.1% (F1).
  - Deterministic book CAGR: -11% (cap20/30) to -55% (F1).
  - SPY -2.4% annualized, max drawdown -5.9%.
- **F24 (Jan-Oct 2024)** is the only clearly positive window, with PF 1.37-1.72. Even there, book Sharpe is 0.2-1.6 vs SPY's 2.17.
- **F20 (2020 crash)**: deterministic books returned -20% (base), -18% (cap20), -12% (cap25), +10% (cap30) and +3% (F1) CAGR, with max drawdowns of -24% to -28% (F1 -13%). SPY: +9.2% CAGR, -34% max drawdown.

## Full five-era context (fixed method, from Jan 1)
| Variant | Late 15-17 | Chop 18-19 | Crash 20-21 | Bear 22-23 | Recent 24- | Mean / worst |
|---|---|---|---|---|---|---|
| base | 1.19 | 1.01 | 1.25 | 0.84 | 1.06 | 1.07 / 0.84 |
| cap20 | 1.21 | 1.08 | 1.32 | 0.69 | 1.08 | 1.07 / 0.69 |
| cap25 | 1.19 | 1.04 | 1.30 | 0.75 | 1.08 | 1.07 / 0.75 |
| cap30 | 1.17 | 1.06 | 1.28 | 0.76 | 1.14 | 1.08 / 0.76 |
| F1 | 1.19 | 1.23 | 1.31 | 0.65 | 1.16 | 1.11 / 0.65 |

Book CAGR, deterministic: worse than SPY in all 25 variant-eras except chop for F1 (+10.9% vs 9.5%).

| Era | Book CAGR range | SPY CAGR (price-only) |
|---|---|---|
| Bear | -9% to -20% (max DD -29% to -45%) | -0.3% |
| Recent | -4.5% (base) to +14.0% (cap20) | +16.9% |

## Flags
- **Lookahead.** Next-open fills, completed-bar signals and warm-up before era start. The F1 scale-out day is counted in sessions from entry; that's an approximation in the book only, not in the PF. 95 F1 trades are still open at the end and are marked at 11-16 closes.
- **Survivorship.** The universe is today's S&P 1500. 27 names have no Schwab data at all and are delisted or merged. Results are biased upward, which makes the fail stronger.
- **Overfitting.** The caps were chosen post hoc on the old truncated windows, and F1 was the train pick from 173 variants. Here 5 variants were scored: Holm and deflation are applied, and the 173-variant search history is not.
- **Small n.** F1 F22 has n=87, below 100. Every other window is above 100, but week-block CIs are wide (for example, F20 0.53-1.50).
- **Costs.** Engine net is about 0.33% round trip and F1 is 0.32%; at 0.34% nothing changes (deltas of 0.01 or less). SPY comes from the Schwab cache and is price-only, understating it by about 1.3-1.8% a year.
- **Data.** The Schwab cache is split-adjusted, not dividend-adjusted. Special-dividend names are dropped by the PR #69 screen.

## Verdict
No trade config. The stage2 pts_52w family and F1 are dead on clean windows: both regimes the old runs skipped (the 2022 H1 bear and the post-June-2026 tape) are deeply negative. The next search needs a regime exit that actually goes flat in 2022-like tapes. Train it on 2015-2021 Jan-Dec and hold out 2022+ and post-0629.

Files: `experiments/backtester/clean_rerun_2026_11_17/` (`clean_rerun_results.json`, `clean_rerun_results_F1only.json`, `score_rerun.py`, `f1_rerun.py`, `artifacts/multi_era_backtest_schwab_only_clean1117_{base,cap20,cap25,cap30}.json`, `env/`, `logs/`, `FETCH_LOG.md`).