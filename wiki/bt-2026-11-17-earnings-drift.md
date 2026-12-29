---
source: experiments/backtester/earnings_drift_2026_11_17/
created: 2026-11-18
updated: 2026-11-18
title: "Backtest 2026-11-17: earnings-surprise drift (SUE, earnings-day gap/volume) - IS 2015-21, no finalist, no holdout"
type: backtest
tags: [backtest, earnings, pead, sue, in-sample, no-holdout]
---
# Earnings-surprise drift results (run 2026-11-18 00:08 CST)

> **Verdict: FAIL in-sample. 0 of 10 finalists. Stop rule hit, holdout NOT run (0 holdout shots used).** Best book Sortino 0.93 (SUE2, GV) vs SPY TR 1.21 over 2015-21. Cached data only, 0 fetches. No app, config or order code touched.

Pre-registration: [[bt-2026-11-17-earnings-drift-preregistration]] (sha256 `6fb9de352288234ee06a364008dc02fb54d568c09e7f8c10af6d89bd8546b13b`, frozen 2026-11-18 00:05:42 CST, before any result). Related: [[bt-2026-11-17-edge-search]] (failed 11-17 PEAD family), [[pead]], [[quant-2026-11-17-edge-search-review]].

## IS table, 2015-01-02..2021-12-31, net 0.34% round trip, idle cash in BIL
SPY TR same window: CAGR 14.8%, Sharpe 0.87, Sortino **1.21**, max DD -33.7%, worst year 2018 -4.6%.

| Variant | Fold PF (15-17/18-19/20-21) | PF mean / worst | CAGR | Sharpe | Sortino | Sortino @0.10% | Max DD | Win | Book trades | Exposure | Worst year | P(So > SPY) 4w | Holm p | DSR edge (N=316) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| SUE1 | 1.18/0.97/1.48 | 1.21 / 0.97 | 5.1% | 0.42 | **0.60** | 0.80 | -22.2% | 44% | 573 | 81% | 2018 -7.5% | 0.02 | 1.00 | 0.000 |
| SUE1_T | 1.05/0.98/1.24 | 1.09 / 0.98 | 2.6% | 0.30 | **0.41** | 0.65 | -14.0% | 43% | 517 | 72% | 2018 -9.6% | 0.03 | 1.00 | 0.000 |
| SUE2 | 1.26/1.05/1.59 | 1.30 / 1.05 | 7.3% | 0.64 | **0.93** | 1.12 | -17.7% | 44% | 503 | 71% | 2018 -12.7% | 0.21 | 1.00 | 0.002 |
| SUE2_T | 1.15/0.97/1.24 | 1.12 / 0.97 | 1.5% | 0.20 | **0.27** | 0.46 | -15.4% | 43% | 456 | 63% | 2018 -11.6% | 0.02 | 1.00 | 0.000 |
| GV | 1.28/1.05/1.31 | 1.21 / 1.05 | 9.5% | 0.64 | **0.93** | 1.11 | -21.1% | 47% | 548 | 80% | 2018 -16.4% | 0.21 | 1.00 | 0.013 |
| GV_T | 1.20/1.15/1.27 | 1.21 / 1.15 | 5.3% | 0.48 | **0.67** | 0.88 | -21.4% | 47% | 511 | 76% | 2018 -18.3% | 0.11 | 1.00 | 0.002 |
| SUE1_GV | 1.33/1.03/1.41 | 1.26 / 1.03 | 4.9% | 0.48 | **0.68** | 0.87 | -16.0% | 46% | 481 | 70% | 2018 -8.0% | 0.12 | 1.00 | 0.001 |
| SUE1_GV_T | 1.15/1.08/1.40 | 1.21 / 1.08 | 2.3% | 0.27 | **0.37** | 0.58 | -20.9% | 45% | 460 | 66% | 2018 -7.1% | 0.03 | 1.00 | 0.000 |
| S10 | 1.11/0.89/1.46 | 1.15 / 0.89 | 6.4% | 0.48 | **0.69** | 0.88 | -30.8% | 43% | 586 | 80% | 2018 -22.1% | 0.09 | 1.00 | 0.003 |
| S10_T | 1.08/0.93/1.23 | 1.08 / 0.93 | 2.5% | 0.26 | **0.37** | 0.59 | -23.9% | 44% | 528 | 72% | 2018 -9.3% | 0.05 | 1.00 | 0.000 |

Fold PF is signal-level (all qualifying trades), as in the 11-17 searches. Search-level walk-forward selection: fold 1 pick SUE1_GV -> OOF 1.03, fold 2 pick SUE1_GV -> OOF 1.41; mean 1.22, worst 1.03 (passes, barely). Lookahead truncation check: 0 mismatches in all 10.

## Why it fails
- **The trades have an edge; the book does not beat SPY.** Six variants clear fold PF >= 1.20 / 1.00 (SUE2, GV, GV_T, SUE1_GV, SUE1_GV_T, and SUE1 on mean only). None comes close on Sortino: best 0.93 vs 1.21. All 10 fail the Sortino leg; all Holm p = 1.00; best deflated Sharpe on the edge 0.013.
- **One era carries it.** GV (best CAGR) by era, book vs SPY TR (CAGR / Sortino / max DD):

| Era | GV book | SPY TR |
|---|---|---|
| late_bull | 3.3% / 0.49 / -9.1% | 11.4% / 1.33 / -13.0% |
| volatility_chop | 2.4% / 0.34 / -21.1% | 11.9% / 1.13 / -19.3% |
| crash_recovery | 27.6% / 1.72 / -17.3% | 23.4% / 1.32 / -33.7% |

  2015-19 the book made 2-3%/yr vs SPY 11-12%. 2020-21 (+27.6% vs +23.4%) is the only window it wins.
- **Trend filter hurts again.** Every _T variant has a lower Sortino than its unfiltered twin (as with T200 in the 11-17 PEAD test).
- **Costs are not the binding constraint.** At 0.10% the best Sortino is 1.12, still below 1.21.
- **Not slot luck.** GV random admission (1,000 shuffles): actual Sortino 0.93 at the 43rd percentile (p5-p95 0.75-1.18); even p95 is below SPY TR.

## Flags
- **Survivorship:** current S&P 1500 tickers with yfinance history (1,405 kept). Delisted and dropped names are missing, which flatters a long-only book. Even with that tailwind it fails.
- **BMO/AMC unknown for most entries:** 64-68% of book entries used the day+2 rule (timing unknown); known-time names only from the 10-29 file. Late entry may give up some of the drift.
- **Overlap with the failed 11-17 PEAD family:** same cache, universe, exit, slots, costs and surprise definition. SUE, earnings-day gap/volume and the 50/200 filter were the only new legs. The result agrees: PF improves on the tighter cuts, book Sortino does not reach SPY.
- **Lookahead:** none found (truncation invariance 0; SUE uses prior reports only; decision at the reaction-session close, next-open fill).
- **Overfitting / trials:** cumulative N = 316. Holdout kept clean: no 2022+ bar or earnings row was used.
- **Small n:** not an issue; 1,410-6,469 signals and 456-586 book trades per variant.
- **Costs:** 0.34% round trip in every number above; 0.10% shown as sensitivity.
- **Dividends:** stock legs are price-only from the Schwab cache (no stock dividends); SPY is total return. That understates the book by roughly 1-1.5%/yr at 70-80% exposure, not enough to close a 0.28 Sortino gap (GV at +1.5%/yr is still about 1.0).

## Verdict
Earnings-surprise drift, in these 10 forms, does not beat holding SPY on a risk-adjusted basis in 2015-21, so it was not taken to the holdout. Default stays SPY buy-and-hold (total return) per [[rulebook-2026-11-17]]. The family is closed for this setup: 26 PEAD-type variants across two searches, 0 finalists.

## Files
- `experiments/backtester/earnings_drift_2026_11_17/drift.py` sha256 `fed8de39b7bd900a5eb066306b8665425cc11a58e0d1ec3ae804d64ffe5bd690`
- `preregistration.json` sha256 `6fb9de352288234ee06a364008dc02fb54d568c09e7f8c10af6d89bd8546b13b`
- `results_IS.json` sha256 `dae8b07789df1a3a1d5a8ac2fbd86c03fc0332580c0d7ad56ddeeddd52f50e9a` (run finished 2026-11-18 00:08:03 CST), `trades_IS.parquet`, `is.log`, `smoke.log`
- No frozen finalist file, no holdout outputs.

---

*Last compiled: 2026-11-18*
