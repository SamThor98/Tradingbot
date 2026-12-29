---
source: experiments/backtester/strategy_search_2026_11_16/
created: 2026-11-16
updated: 2026-11-16
title: "Backtest 2026-11-16: book-gate strategy search (PF mean >= 1.20, worst era >= 1.00) + stage2_pts52w_cap37 verification"
date: 2026-11-16
type: backtest
tags: [backtest, book-gate, stage2, pts_52w, pullback, weekly, scale-out, walk-forward, reality-check, portfolio-replay, lookahead]
---
# Book-gate strategy search (2026-11-16)

> **Nothing clears yet.** The claimed `stage2_pts52w_cap37` pass (1.2137 / 1.1054) reproduces from the stored trades, but only with entry at the signal bar's own close. With next-open entry it is **1.1925 / 1.0973 and fails the mean**. The cap was chosen on the same five eras it is scored on. Out of 173 pre-registered variants, the train-era pick fails holdout (bear_rates PF 0.74). None of the 165 search variants passes either the holdout gate or the full five-era gate. Best-of-N deflated five-era PF mean is 0.96. Separately, the "fixed" portfolio replay (PR #68) is **still biased**: it breaks same-day ties by exit date, so a full book keeps taking the fastest stop-outs.

Repo HEAD `8cf9d5d` (PR #68 merged). Offline and read-only: no fetches, no orders, no Schwab calls, no app or config edits. Related: [[backtest]], [[signal-quality-rollout]], [[stage-2-analysis]], [[promotion-playbook]], [[event-definitions]], [[bt-2026-10-20-exits-holding-period]], [[bt-2026-10-20-spy-200d-regime-filter]], [[pit-research-platform]].

## Step 1: verifying stage2_pts52w_cap37

The engine can't be rerun without Schwab history fetches, so I re-scored the stored chunk trades (15,994) with the repo's PF code (`scripts/phase2_common`) and the fixed `backtest._simulate_portfolio_equity`.

| Era | PF stored (signal close) | PF next open | n | Win (NO) | Book CAGR | Sharpe | MDD | Exposure | SPY CAGR / Sharpe / MDD |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| late_bull | 1.252 | 1.236 | 4,476 | 51.1% | 13.2% | 0.96 | -14.8% | 73% | 9.1% / 0.77 / -14.4% |
| volatility_chop | 1.219 | 1.190 | 2,416 | 53.6% | 0.8% | 0.13 | -17.5% | 59% | 9.5% / 0.68 / -20.2% |
| crash_recovery | 1.385 | 1.339 | 2,732 | 50.8% | 6.0% | 0.41 | -13.4% | 60% | 21.0% / 0.87 / -34.1% |
| bear_rates | 1.105 | 1.100 | 2,508 | 49.2% | -1.2% | -0.01 | -20.9% | 59% | -0.3% / 0.09 / -25.4% |
| recent_current | 1.108 | 1.097 | 3,862 | 47.9% | -5.1% | -0.19 | -29.6% | 66% | 20.7% / 1.28 / -19.0% |
| **mean / worst** | **1.214 / 1.105** | **1.193 / 1.097** | | | | | | | |

The book is a daily mark-to-market replay: 10% of equity per trade, at most 10 open, gross exposure at most 100%, same-day order random, seed 0. A single seed moves era CAGR by up to about 8 points, so treat book numbers as rough. SPY comes from the local Schwab parquet: price only, no dividends, last bar 2026-08-12.

**Flags**
- **Lookahead (fails).** `backtest.py` computes the signal on bar `idx` and fills at `df["close"].iloc[idx]`, the same close. Next-open entry costs about 0.02 PF and drops the mean below 1.20.
- **Survivorship.** The universe is SP1500 constituents as of today (1,506). On the PIT S&P 500 subset with next-open entry: 1.183 / 1.091.
- **Overfitting.** The cap came from a "weak-era diagnosis" sweep run on all five eras (`weak_era_bare_signal_gap_20260718.json`). If the cap is chosen on 2015-2021 only, the sweep picks **30**, not 37. Cap 30 holds out at 1.124 / 1.105, below a 1.20 mean.
- **The cap run is not the cap alone.** Against `stage2_only_aug`, only 19-33% of (ticker, date) trades are shared per era. Shared trades have identical returns only 35-80% of the time, which points to Schwab data revisions between the 07-09 and 07-18 fetches. Blocked names also re-enter later, so the trade count drops just 3% (the counterfactual filter would drop 46%). The +0.05 lift mixes the cap with data drift.
- **Costs.** About 0.32% round trip is included per trade (0.30% slippage plus fees). Fine.
- **Portfolio replay is still broken after PR #68.** Same trades, engine-default sizing:

| Era | `_simulate_portfolio_equity` as is (ret / DD / $PF) | Same, random within-day order | Mean net of first trade per day in exit-date order |
|---|---|---|---:|
| late_bull | -81.8% / -81.8% / 0.29 | +21.2% / -11.1% / 1.23 | -4.6% (all trades +0.6%) |
| volatility_chop | -53.6% / -55.1% / 0.41 | +2.4% / -14.4% / 1.05 | -4.6% |
| crash_recovery | -62.6% / -63.9% / 0.42 | +19.7% / -8.8% / 1.28 | -5.5% |
| bear_rates | -64.3% / -67.3% / 0.37 | +14.4% / -11.4% / 1.26 | -5.6% |
| recent_current | -83.6% / -83.7% / 0.33 | +8.0% / -22.5% / 1.09 | -6.9% |

`parsed.sort(key=(entry_date, exit_date))`, plus the same sort in `run_multi_era_backtest_schwab_only.py`, means that on a full book the freed slot goes to the trade that exits soonest, which is usually a stop-out. That uses exit-date information the strategy wouldn't have. PR #68's gross cap is correct but didn't fix this. Every `total_return` / `max_dd` from this helper is still invalid. The bias runs negative, not positive.

**Verdict on cap37:** not verified as a gate pass. It passes only with same-close fills. The parameter is in-sample. With next-open entry: 1.193 / 1.097. As a book it lags SPY in 4 of 5 eras.

## Step 2: search design (pre-registered, fixed before any holdout look)

- **Data.** `fast_slope/price_cache`: 1,479 SP1500-now tickers, adjusted OHLCV, 2014-06 to 2026-09-22. Entries 2015-01-01 to 2026-08-12. Completed bars only, entry at the next open, one open position per ticker. Liquidity filter: close >= $5 and 20-day dollar volume >= $5M.
- **Split.** Train on late_bull, volatility_chop and crash_recovery. Hold out bear_rates and recent_current. Repo `ERA_BOUNDS`, repo PF definition.
- **Grid.** Stage A tests 72 entries under a baseline exit. Families: E1 daily Stage 2 plus 20-day breakout; E2 weekly Stage 2 plus 10-week breakout on the completed week; E3 pullback to the 10-week line plus a reversal day. Each family crosses volume confirmation (on/off), extension cap of SMA50 + 10% (on/off), the pts_52w <= 37 analog (on/off), and regime (none / SPY > 200d / breadth >= 50%). The top 3 entries then go through Stage B, 32 exits: stop 1.5 or 2.5 ATR, target 2R or 3R, scale 1/3 or 1/2, trail of chandelier 3 ATR or close < SMA50, max hold 25 or 40 bars. 165 variants in total. Another 8 are pts_52w caps on the engine book, so **173 variants overall**.
- **Selection.** Maximize train PF mean, subject to train worst era >= 1.00 and train n >= 300. The #1 is the pick. The verdict rests only on the pick: holdout mean >= 1.20, holdout worst >= 1.00, holdout n >= 100, and the repo's five-era gate.
- **Costs.** 0.32% round trip, with sensitivity at 0.34% and 0.50%. Multiple-testing checks: week-block bootstrap of the pick's holdout, White reality check on the best five-era PF mean, and leave-one-era-out as a secondary check.
- **Change made after the smoke run.** An 8% smoke subsample tested the code. After it, I added an n >= 50 per-era floor to the secondary leave-one-era-out check and the reality check, because PFs on 5 trades were winning. The pick rule didn't change.

## Results

- **Stage A.** Train ranks E3 pullbacks first, but every family's holdout is weak. Median holdout PF mean: E1 0.96, E2 0.90, E3 1.00. Best holdout worst era in each family: 0.92 / 0.91 / 0.85.
- **Gate counts.** 0 of 165 pass the five-era gate. 0 of 165 pass the holdout gate.
- **Reality check.** The best five-era PF mean is 1.182, from the pick itself. The 95% best-of-N inflation is 0.22, so the deflated value is **0.96**. p = 0.98 that the best variant beats 1.20.
- **Leave-one-era-out (secondary).** Mean 1.037, worst 0.721.

| Finalist | Per-era PF (LB / VC / CR / BR / RC) | n per era | Holdout mean / worst | Five-era mean / worst | Holdout book CAGR / Sharpe / MDD / exposure | SPY holdout |
|---|---|---|---|---|---|---|
| F1 pick: E3 pullback | 1.25 / 1.27 / 1.34 / **0.74** / 1.30 | 3,658 / 2,908 / 4,403 / 1,789 / 5,746 | 1.02 / 0.74 | 1.18 / 0.74 | 0.3% / 0.10 / -26.2% / 78% | 11.0% / 0.69 / -25.4% |
| F2 post hoc: E1 vol + nh + SPY200 | 1.24 / 1.02 / 1.08 / 0.92 / 1.04 | 1,917 / 1,292 / 1,947 / 838 / 2,666 | 0.98 / 0.92 | 1.06 / 0.92 | -0.7% / 0.04 / -31.5% / 73% | same |
| F3 near miss: engine book, pts_52w <= 30 (counterfactual), next open | 1.35 / 1.21 / 2.21 / 1.10 / 1.14 | 796 / 630 / 502 / 937 / 1,031 | **1.12** / 1.10 | **1.40 / 1.10** | BR 3.2% / 0.29 / -17.3% / 54%; RC 9.5% / 0.61 / -21.3% / 59% | BR -0.3%, RC 20.7% |

**F1 per era** (book CAGR / Sharpe / MDD / exposure / win, vs SPY CAGR):

| Era | Book | SPY CAGR |
|---|---|---:|
| late_bull | 7.0% / 0.56 / -18.5% / 75% / win 43% | 9.1% |
| volatility_chop | 7.1% / 0.50 / -19.0% / 86% / win 46% | 9.5% |
| crash_recovery | 19.7% / 1.04 / -13.9% / 82% / win 43% | 21.0% |
| bear_rates | -6.8% / -0.43 / -21.3% / 61% / win 32% | -0.3% |
| recent_current | 10.4% / 0.63 / -21.0% / 90% / win 42% | 20.7% |

Other F1 checks:
- **Bootstrap.** P(holdout mean >= 1.20) = 0.03. Holdout worst era 90% CI [0.56, 0.98].
- **PIT S&P 500 subset.** Holdout 0.95 / 0.62.
- **Costs.** At 0.50%: five-era 1.13 / 0.71.

F1's #2 and #3 are near-copies (holdout 1.02 / 0.72 and 1.02 / 0.74).

**F3** passes the repo's five-era gate, but crash_recovery at 2.21 carries the mean. The holdout mean is 1.12, so it fails my pre-registered bar. Checks:
- **Bootstrap.** P(holdout mean >= 1.20) = 0.30. P(holdout worst >= 1.00) = 0.60.
- **Costs.** At 0.50%: 1.34 / 1.05.
- **Not an engine run.** It's a filter on stored trades. A real engine run at the cap re-admits names later (see Step 1), so the trade set would change by about half.
- **The book still lags SPY** in 4 of 5 eras on CAGR.

## Verdict

**Nothing clears yet.**
- The best near miss is F3, which would need an engine rerun at `PTS_52W_CAP_MAX=30`. That needs new Schwab history fetches, so Sam's OK.
- With next-open entry and the replay tie-break fixed, the PF gate would then have to hold on 2022+ alone.
- No variant beats SPY buy-and-hold on CAGR or Sharpe in the holdout.
- PF at the trade level keeps rewarding long holds in bull eras. The gate can pass while the book loses to SPY.

## Proposed code changes (not made; Sam decides)

Cursor prompt: "In `schwab_skill/backtest.py::_simulate_portfolio_equity` and `scripts/run_multi_era_backtest_schwab_only.py`, stop breaking same-day ties by `exit_date`. Sort by `(entry_date, -signal_score, ticker)` (or a seeded shuffle), never by any exit field. Add a test where two same-day trades differ only in exit date and outcome, and assert the taken trade doesn't depend on the exit date. Add an optional `BACKTEST_ENTRY_FILL=next_open` that fills at `df['open'].iloc[idx+1]`, and report PF under both fills in phase2 audits."

## Files

`experiments/backtester/strategy_search_2026_11_16/`:
- Scripts: `verify_cap37.py`, `replay_order_check.py`, `replay_sizing_check.py`, `replay_tiebreak_check.py`, `search.py`, `analyze.py`, `detail_posthoc.py`, `cap_sweep_next_open.py`, `cap30_detail.py`
- Results: `verify_cap37.json`, `replay_*.json`, `search_results.json`, `finalists.json`, `posthoc_nearmiss_detail.json`, `cap_sweep_next_open.json`, `cap30_nearmiss_detail.json`
- Smoke run: `smoke/`

---

*Last compiled: 2026-11-16*
