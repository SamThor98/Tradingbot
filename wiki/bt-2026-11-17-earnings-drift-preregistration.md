---
source: experiments/backtester/earnings_drift_2026_11_17/
created: 2026-11-17
updated: 2026-11-17
title: "Backtest 2026-11-17: earnings-surprise drift pre-registration (SUE, earnings-day gap/volume, 50/200 trend)"
type: backtest
tags: [backtest, earnings, pead, sue, pre-registration, holdout]
---
# Earnings-surprise drift pre-registration (2026-11-17)

> Frozen before any variant result was computed. Sam approved testing earnings-surprise drift (via Grok Bot). Cached data only, 0 fetches. No app, config or order code touched.

Related: [[bt-2026-11-17-edge-search]] (PEAD family, 16 variants, 0 finalists), [[pead]] (live score overlay), [[bt-2026-11-17-entry-search-preregistration]] (D_GAP post-gap drift), [[bt-2026-10-29-earnings-in-hold-and-vetoes]], [[quant-2026-11-17-edge-search-review]]. Results: [[bt-2026-11-17-earnings-drift]].

## Why this is an incremental check, not a new family
The 11-17 alt-edge search already tested true-EPS-surprise PEAD on the same cache and window: walk-forward 1.07 / 0.92, best book Sortino 0.77 vs SPY TR, Holm p 1.0. New here: SUE, the report-day gap and volume ratio, and a 50d + 200d trend filter. Same exit, costs, slots, universe and surprise definition.

## Data (cached; no fetch)
- Earnings: `schwab_skill/.earnings_cache.json`, yfinance rows with actual and estimate EPS. Report timing: `earnings_dates_2026-10-29.json` timestamps for the yfinance-sourced names only.
- Prices: clean Schwab cache `clean_rerun_2026_11_17/price_cache`. SPY dividends and BIL from `edge_search_2026_11_17/fetch_1123` (fetched 11-17 11:42 CST with Sam's OK).
- Universe: current S&P 1500 minus ETFs, PR #69 price-quality screen. **Survivorship-biased** (current tickers only); not fixable without point-in-time membership, which is not approved.

## Timing (no lookahead)
- Known BMO (before 09:30 ET): reaction session D, decide at D close, enter D+1 open.
- Known AMC or intraday: reaction session = next session, decide at its close, enter the open after.
- **Unknown (most names): decide at D+1 close, enter D+2 open.** Reaction session = the higher-volume of D and D+1.
- SUE = surprise / stdev of the prior 8 surprises (past reports only). Gap = close/prior close on the reaction session. Volume ratio = reaction volume / median of the 20 sessions before D.
- Liquidity at the decision close: close >= $5, 20-session median dollar volume >= $20M, >= 252 sessions. T50_200 = close above SMA50 and SMA200.

## Variants (10)
| ID | Entry rule | Admission score |
|---|---|---|
| SUE1 | SUE > 1 | SUE |
| SUE1_T | SUE > 1 and T50_200 | SUE |
| SUE2 | SUE > 2 | SUE |
| SUE2_T | SUE > 2 and T50_200 | SUE |
| GV | gap >= 3% and volume ratio >= 2 | gap |
| GV_T | gap >= 3% and volume ratio >= 2 and T50_200 | gap |
| SUE1_GV | SUE > 1 and gap >= 3% and volume ratio >= 2 | SUE |
| SUE1_GV_T | SUE > 1 and gap >= 3% and volume ratio >= 2 and T50_200 | SUE |
| S10 | surprise % > 10% | surprise % |
| S10_T | surprise % > 10% and T50_200 | surprise % |

## Exit, costs, book
- Exit (edge.py PEAD SO): R = 2 x ATR14; stop entry - R; half off at +2R, stop to entry; trail on close < max close - 3 x ATR14; 40-session cap.
- Costs 0.34% round trip; 0.10% sensitivity.
- Book: 10 slots x 10%, next-open fills, idle cash earns BIL (zero-cash also reported).
- **Same-day admission order:** score descending, then ticker ascending. **Random-admission percentiles:** 1,000 shuffles, seed 20261117, for every finalist and the best-IS-Sortino variant.

## Selection (2015-21 only)
A variant is a finalist only if all hold:
- fold PF mean >= 1.20 and worst fold >= 1.00 (folds = late_bull 2015-17, volatility_chop 2018-19, crash_recovery 2020-21; net 0.34%);
- the search-level expanding walk-forward selection also gives mean >= 1.20 and worst >= 1.00;
- IS book Sortino > SPY TR 2015-21 (1.209);
- Holm-adjusted (10 variants) P(Sortino <= SPY TR) < 0.05, paired circular 20-session block bootstrap, 5,000 reps;
- >= 100 signal trades per era. Max 2 finalists, ranked by IS Sortino.

**Stop rule:** if no variant's 2015-21 book Sortino beats SPY TR's 1.21 AND clears walk-forward PF mean >= 1.20 and worst fold >= 1.00, there are no finalists and **no holdout is run**.

## Holdout (once, finalists only)
2022-01-03..last bar; eras bear_rates (2022-23) and recent_current (2024+). Gate: PF mean >= 1.20 and worst era >= 1.00 net 0.34%; holdout book Sortino > SPY TR (about 0.99); Holm P < 0.05 on 5- and 20-session blocks; 2.5% bound of the Sortino edge > 0.

## Stats and trial count
Deflated Sharpe on daily edge over SPY TR, N = 316 (306 prior + 10). Lookahead check: masks rebuilt on data cut at 2018-11-30 must match through 2018-10-31.

## Changes from the draft (made before any result)
- Every variant decides at the reaction-session close; known BMO enters D+1 open, not D open.
- Unknown timing picks the higher-volume of D and D+1 as the reaction session.
- Idle cash earns BIL (TR-comparable to SPY TR).
- Per-variant WF folds = the 3 eras; search-level selection WF also required.
- Smoke run before freeze: data load, panel counts, SPY TR sanity (1.2095) only.

## Freeze
`preregistration.json` sha256 `6fb9de352288234ee06a364008dc02fb54d568c09e7f8c10af6d89bd8546b13b`, written 2026-11-18 00:05:42 CST. `drift.py` sha256 `fed8de39b7bd900a5eb066306b8665425cc11a58e0d1ec3ae804d64ffe5bd690`.

---

*Last compiled: 2026-11-17*
