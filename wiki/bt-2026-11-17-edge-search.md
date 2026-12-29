---
source: experiments/backtester/edge_search_2026_11_17/
created: 2026-11-17
updated: 2026-11-17
title: "Backtest 2026-11-17: alternative-edge search (sector rotation, SPY/QQQ timing, large-cap mean reversion, earnings drift) + SPY fallback + Rulebook"
date: 2026-11-17
type: backtest
tags: [backtest, book-gate, edge-search, sector-rotation, trend-timing, mean-reversion, pead, pre-registration, holdout, rulebook, spy]
---
# Alternative-edge search (2026-11-17)

Approved by Sam via Grok Bot. Repo HEAD `7ec302d`. Local cache only: 0 fetches, 0 Schwab calls, no app, config or order changes. Related: [[bt-2026-11-17-entry-search-preregistration]], [[bt-2026-11-17-mom126-holdout-preregistration]], [[quant-2026-11-17-mom126-holdout-review]], [[bt-2026-11-17-clean-book-gate-rerun]], [[rulebook-2026-11-17]], [[backtest]].

Sections are appended in time order, and each is timestamped from the file's actual write time (CST). Earlier sections are not edited.

## 1. Pre-registration (files written before any run)

| File | sha256 | Written (file mtime) |
|---|---|---|
| `preregistration_edge_search.json` | `6fd1e3303dcda0e007689c22d3bf5dc92d9eddfa0f048c5ad2272621821914b0` | 2026-11-17 11:13:52 CST |
| `preregistration_addendum_rulebook.json` (Sam's "figure it out" scope: running holdout count, SPY fallback, rulebook) | `e0ba169374cbbc22cc73ae843b42568c3fa9234cb3111f26f8a00bbeb738c5a6` | 2026-11-17 11:14:24 CST |

The IS search ran after both files existed: `search_results_IS.json`, written 11:17:52 CST.

- **Data inventory** (cache only):
  - ETFs present: SPY, QQQ, IWM, RSP and XLK/XLF/XLE/XLV/XLI/XLY/XLP/XLU/XLB, all from 2012-12-31; XLRE from 2015-10-08; XLC from 2018-06-19.
  - **Missing:** every T-bill or bond ETF (BIL, SHY, IEF, TLT, AGG), plus GLD, DIA and the factor ETFs. Cash is therefore modelled at 0%.
  - Earnings: `schwab_skill/.earnings_cache.json` has yfinance announcement-date rows with actual and estimated EPS: 30,207 rows across 1,206 names in 2015-21. That is enough, so family 4 runs. I used only those rows; rows from other sources carry period-end dates and were excluded.
  - No dividends for any symbol.
- **Families, 56 variants (cap 60):**

  | Family | Grid | Variants |
  |---|---|---|
  | ROT | Sector SPDRs + SPY, month-end rank by L-return, top K equal weight; L {63, 126, 252} x K {1, 3} x abs {off, on} (dual momentum, with cash) | 12 |
  | TIM | SPY / QQQ x rule {MA10M, SMA200, SMA200 with a +/-2% band, ABS12, ABS6, SMA50>SMA200}, all with RB | 12 |
  | MR (**outside Sam's 2-8 week style**) | Top 300 by 63-day $ volume, close > SMA200, RSI2 < x {5, 10}, exit {close > SMA5, RSI2 > 70}, max hold H {5, 10}, regime {none, SPY > SMA200 or RB} | 16 |
  | PEAD | Surprise > s {0, 5%} x 2-day reaction >= g {0, 3%} x trend {none, close > SMA200} x exit {scale-out 40d, 20-day time stop}; signal at the D+1 close, entry at the D+2 open | 16 |

- **Rebound re-entry RB (quant b),** paired with every cash rule: when flat, re-enter on a 20-session closing high; drop back out on a close below the prior 10-session low.
- **Same-day admission (quant a):**
  - MR: lowest RSI2 first. PEAD: largest surprise first. Ties go by ticker.
  - ETF books have no slot competition.
  - Random-admission percentiles (1,000 orders) were pre-registered for stock-family finalists.
- **Costs:** stocks 0.34% round trip (0.10% sensitivity); ETFs 0.05% (0.34% stress).
- **Walk-forward, finalist rule and statistics:** the same rules as [[bt-2026-11-17-entry-search-preregistration]] (fold 1 picks on LB and scores VC; fold 2 picks on LB+VC and scores CR). Two changes:
  - **n floor:** 100 trades per sub-era for stock families; **10 round trips per sub-era for ETF families**. Below that, PF is unreliable and can't qualify.
  - **Sortino leg:** vs SPY total-return estimate (+1.4%/yr).
- **Multiple-testing context:** Holm across 56. The deflated Sharpe uses the true trial count today, N = 173 + 5 + 53 + 1 + 56 = **288**, which puts the 95% bar at SR0 = 1.17 annualized.
- **Lookahead:** decisions and masks rebuilt on data cut at 2018-11-30 match the full run through 2018-10-31, with **0 mismatches across all 56**. (The PEAD event panel uses only C[D-1] and C[D+1], so the check is weak for that family.)

## 2. In-sample result (2015-21; from `search_results_IS.json`, written 11:17:52 CST. This section was written before any holdout run.)

**No finalist qualified.** Each family failed for these reasons:
- **ROT:** its walk-forward PF looks great (1.91 / 1.39), but trade PF flatters rotation. The book is 100% invested in 1-3 sector ETFs and never beats SPY: Sortino 0.50-0.89 vs 1.17, max drawdown -21% to -37%.
- **TIM:** can't be picked, because no variant has 10 round trips in an era. All six QQQ timers beat the SPY Sortino (1.17-1.38), but **QQQ buy-and-hold itself had 1.44**, with a 21.3% CAGR and -29% max drawdown. Their edge over SPY is QQQ's 2015-21 run, not the timing.
- **MR** is dead: books are negative to flat (Sortino -0.72 to 0.29) with max drawdowns of -31% to -63%.
- **PEAD** is weak: WF 1.07 / 0.92, best book Sortino 0.77.

Walk-forward and checks:

| Family | Fold-1 pick -> VC PF | Fold-2 pick -> CR PF | WF mean / worst | Failed checks |
|---|---|---|---|---|
| ROT | `ROT|L=126|K=3|abs=off` -> 1.39 | `ROT|L=252|K=3|abs=off` -> 2.42 | 1.91 / 1.39 | book_sortino>spy_tr, holm_p4<0.05 |
| TIM | none | none | n/a | No variant has >= 10 round trips in both late_bull and volatility_chop (n floor), so it can't be picked |
| MR | `MR|x=5|exit=RSI70|H=10|regime=R0` -> 0.92 | `MR|x=5|exit=RSI70|H=10|regime=R0` -> 1.25 | 1.08 / 0.92 | wf_mean>=1.20, wf_worst>=1.00, pf_mean>=1.20, pf_worst>=1.00, book_sortino>spy_tr, stable_neighbours, holm_p4<0.05 |
| PEAD | `PEAD|s=0.0|g=0.03|trend=T200|exit=T20` -> 0.92 | `PEAD|s=0.05|g=0.03|trend=T200|exit=SO` -> 1.22 | 1.07 / 0.92 | wf_mean>=1.20, wf_worst>=1.00, pf_mean>=1.20, book_sortino>spy_tr, holm_p4<0.05 |

Top 12 by IS book Sortino (⚠ = an era with fewer than 10 round trips, so PF is unreliable; PF is capped at 10 when there are no losers):

| # | Variant | Round trips LB / VC / CR | PF LB / VC / CR | Book CAGR / Sharpe / Sortino / MDD | Expo | Holm | DSR (N=288) |
|---|---|---|---|---|---|---|---|
| 1 | `TIM|inst=QQQ|rule=ABS6` | 6 / 2 / 0 ⚠ | 8.18 / 10.00 / n/a | 19.4% / 0.99 / 1.38 / -29% | 93% | 1.00 | 0.32 |
| 2 | `TIM|inst=QQQ|rule=X50_200` | 6 / 2 / 1 ⚠ | 4.91 / 10.00 / 10.00 | 19.0% / 0.97 / 1.35 / -29% | 95% | 1.00 | 0.30 |
| 3 | `TIM|inst=QQQ|rule=ABS12` | 4 / 1 / 0 ⚠ | 10.00 / 10.00 / n/a | 18.7% / 0.93 / 1.30 / -29% | 97% | 1.00 | 0.27 |
| 4 | `TIM|inst=QQQ|rule=MA10M` | 6 / 2 / 1 ⚠ | 6.99 / 10.00 / 10.00 | 16.8% / 0.90 / 1.24 / -29% | 92% | 1.00 | 0.24 |
| 5 | `TIM|inst=QQQ|rule=SMA200` | 9 / 6 / 2 ⚠ | 3.66 / 2.02 / 10.00 | 15.1% / 0.90 / 1.22 / -23% | 90% | 1.00 | 0.25 |
| 6 | `TIM|inst=QQQ|rule=SMA200B2` | 6 / 3 / 2 ⚠ | 3.07 / 7.74 / 10.00 | 14.5% / 0.87 / 1.17 / -24% | 90% | 1.00 | 0.22 |
| 7 | `TIM|inst=SPY|rule=SMA200` | 9 / 8 / 6 ⚠ | 3.21 / 1.24 / 10.00 | 10.1% / 0.82 / 1.11 / -20% | 90% | 1.00 | 0.18 |
| 8 | `TIM|inst=SPY|rule=SMA200B2` | 3 / 2 / 3 ⚠ | 4.14 / 2.60 / 6.31 | 10.0% / 0.78 / 1.04 / -24% | 91% | 1.00 | 0.17 |
| 9 | `TIM|inst=SPY|rule=MA10M` | 3 / 4 / 2 ⚠ | 5.73 / 0.48 / 10.00 | 9.8% / 0.76 / 1.03 / -26% | 93% | 1.00 | 0.15 |
| 10 | `TIM|inst=SPY|rule=X50_200` | 4 / 2 / 3 ⚠ | 4.48 / 0.82 / 10.00 | 10.3% / 0.68 / 0.93 / -34% | 92% | 1.00 | 0.11 |
| 11 | `ROT|L=126|K=3|abs=off` | 30 / 26 / 19 | 3.45 / 1.39 / 5.47 | 10.5% / 0.64 / 0.89 / -31% | 100% | 0.01 | 0.08 |
| 12 | `ROT|L=63|K=3|abs=off` | 47 / 40 / 25 | 1.54 / 1.92 / 2.86 | 10.1% / 0.61 / 0.85 / -32% | 100% | 0.93 | 0.07 |

By family:

| Family | Variants | Book Sortino range (SPY TR est 1.17) | Book MDD range (SPY -34%) | Min Holm |
|---|---|---|---|---|
| ROT | 12 | 0.50 to 0.89 | -37% to -21% | 0.01 |
| TIM | 12 | 0.70 to 1.38 | -34% to -20% | 1.00 |
| MR | 16 | -0.72 to 0.29 | -63% to -31% | 1.00 |
| PEAD | 16 | 0.00 to 0.77 | -47% to -16% | 1.00 |

All 56: `is_table_all56.csv`. Only ROT `L=126|K=3|abs=off` has Holm < 0.05 (0.011) on trade PF. It wasn't the walk-forward pick, and its book loses to SPY (Sortino 0.89 vs 1.17, max drawdown -31%). The best DSR at N=288 is 0.32.

## 3. SPY fallback: frozen before its holdout look (addendum rule)
- **Eligible on IS:** SPY timers whose Sortino beats SPY buy-and-hold (TR estimate) **or** whose max drawdown is shallower. That gives MA10M (-26%), SMA200 (-20%) and SMA200B2 (-24%); none beats the Sortino.
- **Pick:** the highest IS Sortino, **SMA200 + RB** at 1.11 (vs SPY B&H 1.05 price-only and 1.17 TR estimate).
- **Frozen config:** `frozen_TIM_SPY_SMA200.json`, **sha256 `f209025b9922b1aa9fc52e22eb3a222db021d0372e08fc772bae4de74c60adee`**, written **2026-11-17 11:18:46 CST** (file mtime). Script `edge.py` sha256 `94e84d8a45d4540dfe21532a02e120bc96cd2a5ae2fe20cea137542d0e8f7b7d`.
- **Rules:** daily on the close, hold SPY if close > SMA200 **or** RB is on (a 20-session closing high while flat, held until a close below the prior 10-session low). Otherwise hold cash. Trade at the next open. Cost 0.05% round trip.
- **Holdout shot #2 today** (MOM126 was #1).
  - Gate PASS needs PF mean >= 1.20 and worst >= 1.00 over bear_rates and recent_current, **plus** Sortino above SPY buy-and-hold (TR estimate) over 2022-01-03..2026-11-16.
  - **Rulebook criterion:** timed SPY replaces buy-and-hold only if its holdout Sortino beats SPY B&H TR-est **or** its holdout max drawdown is shallower than buy-and-hold's.

IS for the frozen config vs SPY buy-and-hold:

| Window | Round trips | PF net | Win | Timed CAGR / Sharpe / Sortino / MDD | Expo | SPY B&H price CAGR / Sortino / MDD | SPY TR est Sortino |
|---|---|---|---|---|---|---|---|
| late_bull | 9 ⚠ | 3.21 | 44% | 7.4% / 0.80 / 1.15 / -12% | 88% | 9.1% / 1.08 / -14% | 1.25 |
| volatility_chop | 8 ⚠ | 1.24 | 38% | 5.9% / 0.52 / 0.67 / -13% | 87% | 9.8% / 0.95 / -20% | 1.08 |
| crash_recovery | 6 ⚠ | 10.00 | 67% | 18.9% / 1.11 / 1.51 / -20% | 94% | 21.4% / 1.23 / -34% | 1.31 |
| **2015-21** | 23 | pooled 3.98 | | 10.1% / 0.82 / 1.11 / -20% | 90% | 12.7% / 1.05 / -34% | 1.17 |

## 4. Holdout result: SPY SMA200 + RB, shot #2 today (appended 2026-11-17 11:21:39 CST; sections above unchanged)
Run once at 11:20:07 CST on 2022-01-03..2026-11-16. The results file confirms frozen sha256 `f209025b...adee` and script sha256 `94e84d8a...7b7d`. No reruns or tweaks.

| Leg | Value | Bar | Result |
|---|---|---|---|
| PF mean, bear_rates + recent_current (round trips, net 0.05%) | 5.75 (1.50 / 10.0 capped) | >= 1.20 | pass, but **n = 16 and 3 round trips**, so the PF is unreliable |
| PF worst | 1.50 | >= 1.00 | pass (same caveat) |
| Sortino 2022-01-03..2026-11-16 vs SPY B&H | **0.85** vs 1.00 (TR est) and 0.88 (price-only) | > SPY | **FAIL** |
| **Gate** | | | **FAIL** |
| Rulebook criterion (Sortino above SPY TR-est **or** max DD shallower) | max DD **-20.7% vs -25.4%** | shallower | **met**. It was also met in IS (-20% vs -34%), so this criterion holds on both samples |

| Window | Round trips | PF net (0.34% stress) | Win | Timed CAGR / Sharpe / Sortino / MDD | Exposure | SPY B&H price CAGR / Sharpe / Sortino / MDD | SPY TR est CAGR / Sortino |
|---|---|---|---|---|---|---|---|
| bear_rates 2022-23 | 16 | 1.50 (1.32) | 31% | -2.9% / -0.16 / -0.23 / -20.7% | 65% | 0.0% / 0.10 / 0.14 / -25.4% | 1.4% / 0.24 |
| recent_current 2024-26 | 3 ⚠ | 10.0 capped | 67% | 14.6% / 1.16 / 1.64 / -11.1% | 93% | 16.7% / 1.06 / 1.56 / -19.0% | 18.4% / 1.69 |
| F22 Jan-Oct 2022 | 8 ⚠ | 0.18 (0.14) | 25% | -22.5% / -1.99 / -2.37 / -20.7% | 37% | -27.9% / -1.21 / -1.61 / -25.4% | -26.9% / -1.53 |
| F26 post-06-29 | 0 (held throughout) | n/a | n/a | -0.4% / 0.04 / 0.06 / -5.9% | 100% | same as SPY | 1.0% / 0.19 |
| **Holdout 2022-26** | 19 | 2.24 (1.97) | 37% | **7.1% / 0.60 / 0.85 / -20.7%** | 82% | **9.6% / 0.61 / 0.88 / -25.4%** | 11.1% / 1.00 |

- **Statistics:**
  - Bootstrap of the PF legs: P(pass) 0.58-0.60, with CIs 0.35-8.2 at 1-week blocks. That is too few round trips to mean anything.
  - P(holdout pooled PF <= 1) = 0.14 at 4-week blocks.
  - P(timed Sortino <= SPY TR est) = 0.58-0.61 at 5- and 20-day blocks.
- **Holdout tests today: 2** (MOM126, SPY SMA200). **Neither passes the gate**, so there is no pass to Holm-adjust. For the record, Holm-adjusted pooled-PF p is 0.28 for SMA200 and 0.40 for MOM126 (raw 0.14 and about 0.40). The Sortino leg fails outright for both.
- **Why bear_rates PF is 1.50 while its CAGR is -2.9%:** PF is by entry date. The 2023-11 entry, +29%, is booked in bear_rates but earned mostly in 2024. In 2022 itself the rule whipsawed 8 times (PF 0.18).
- **Families exhausted.** Under the pre-registered rules no alternative edge qualified (ROT, TIM, MR, PEAD), and the SPY fallback fails the gate. Nothing is re-tested in tweaked form.

## Rulebook
Choosing a rulebook took no new look at the data. The addendum, frozen before the IS run, set the criterion: Sortino above SPY total return **or** a shallower max drawdown, on both 2015-21 and 2022+. SMA200 + RB met it through drawdown on both. ~~Its Sortino trailed SPY total return on both samples (1.11 vs 1.17, 0.85 vs 1.00) and its CAGR trailed by 2.5-2.6 points a year.~~ (superseded 2026-11-17, see total-return rerun): on total return the Sortino ties (0.99 vs 0.99) and the timed rule costs about 2.6-2.8 pts of CAGR a year. **Bottom line: it gives up return for a shallower drawdown. It is not a better risk-adjusted return than buy-and-hold.** If drawdown doesn't matter to Sam, buy-and-hold SPY is the higher-return, higher-Sortino choice. This is a backtest result, not advice to place orders.

Standalone copy: [[rulebook-2026-11-17]].

**R1. Instrument:** SPY only, long only, no leverage. The rest of the sleeve sits in cash. Cash earned 0% in the test because there is no T-bill data in the cache; a money-market yield would add to returns, untested.

**R2. Signal, on each trading day's close:**
- SMA200 = the simple average of SPY's last 200 daily closes, including today.
- Base ON if today's close > SMA200.
- Rebound re-entry (RB): while flat with base OFF, RB turns ON when today's close is the highest close of the last 20 sessions, including today. RB stays ON until a close below the lowest close of the prior 10 sessions. RB resets once base turns ON.
- Target = 100% SPY if base ON or RB ON; otherwise 0%.

**R3. Execution:** if the target differs from the current position, trade at the **next session's open**. Signals use completed closes only. There is no rebalance day: it is checked every trading day, and nothing happens on most days.

**R4. Position size:** 100% of the sleeve in SPY, or 0%. No partial sizing and no stop beyond the rule itself.

**~~R5. Expected behaviour, from the backtest (price-only):~~** (superseded 2026-11-17, see total-return rerun)

| Measure | IS 2015-21 | Holdout 2022-26 | SPY B&H IS / holdout |
|---|---|---|---|
| Max drawdown | ~~**-20%**~~ | ~~**-20.7%** (2022)~~ | ~~-34% / -25.4%~~ |
| CAGR | ~~10.1%~~ | ~~7.1%~~ | ~~12.7% / 9.6% (TR est 14.3% / 11.1%)~~ |
| Sortino / Sharpe | ~~1.11 / 0.82~~ | ~~0.85 / 0.60~~ | ~~1.05-1.17 / 0.88-1.00~~ |
| Round trips | ~~23 in 7 yrs (3.3/yr)~~ | ~~19 in 4.9 yrs (3.9/yr)~~ | ~~0~~ |
| Win rate (round trips) | ~~48%~~ | ~~37%~~ | ~~n/a~~ |
| Time invested | ~~90%~~ | ~~82%~~ | ~~100%~~ |

- ~~**Expect a max drawdown of about 20%, right at Sam's 20% limit**; the holdout breached it slightly.~~ **Withdrawn 2026-11-17 11:45:01 CST: long-history max DD for this rule is -36% to -41% (2000-03); see section 6.3.** Expect long-run CAGR about 2-3 points a year below SPY.

**R6. Known costs of the rule:**
- **Whipsaws:** 8 round trips in Jan-Oct 2022 alone (PF 0.18), and a 63% losing rate on round trips in 2022-26.
- **Tax drag:** most exits are short-term and a few become long-term gains, versus none for buy-and-hold. This is not modelled.
- **Lag:** the SMA200 exit triggers well after a peak, and the rule re-enters late after V-shaped bottoms. RB re-entry helps but still trails (2020 crash_recovery CAGR 18.9% vs 21.4%).
- **Missed dividends** when out of the market (about 18% of days).

**~~R7. Invalidation:~~** stop and re-review if any of these happens: (superseded 2026-11-17, see total-return rerun)
- ~~A drawdown of **25% or worse** on the timed sleeve (beyond both test samples).~~
- ~~A drawdown episode where the timed sleeve's drawdown is **as deep as SPY buy-and-hold's**, which defeats its only advantage.~~
- ~~More than **8 round trips in any rolling 12 months**, more whipsaw than either sample.~~
- ~~The sleeve trails SPY total return by **more than 10 points over a rolling 24 months**.~~
- ~~Any change to the data or execution assumptions, such as intraday execution or a different moving-average length. That would be a new, untested rule.~~

## Flags
- **Holdout not pristine.** The desk had already seen 2022+ results (stage-2, F1, WS pool, MOM126) and knew 2022 bear tapes hurt. That favoured a cash-capable rule. The criterion and pick were frozen before this run, but the family choice was not blind.
- **Multiple testing.** Today's cumulative trials are 173 + 5 + 53 + 1 + 56 = 288; the best IS DSR in this search is 0.32. Holdout shots today: 2, neither passing the gate.
- **Small n.** Every timing system has fewer than 10 round trips in most eras, so PF isn't meaningful for this family. Sortino and max drawdown are single-path statistics.
- **Survivorship:** applies to the MR and PEAD stock universes (today's SP1500), not to SPY.
- **ETF universe choice:** SPDR sectors + SPY, with XLRE and XLC entering late.
- **Price-only data:** no dividends for any symbol, so the SPY total-return figure is a labelled +1.4%/yr estimate. Sector ETF dividends are missing on both sides. Cash is at 0% because there's no T-bill ETF.
- **Lookahead:** truncation invariance holds (0 mismatches); all fills are at the next open.
- **Costs:** ETFs 0.05% round trip, with the 0.34% stress shown. Stocks 0.34%.
- **Data gaps (not fetched; Sam's OK needed):**
  - BIL or SHY daily history 2013-2026, to model cash yield;
  - SPY dividend history 2013-2026, for a true total-return benchmark and strategy;
  - sector-ETF dividends, if rotation is revisited.

## Files
`experiments/backtester/edge_search_2026_11_17/`:
- Pre-registration: `preregistration_edge_search.json`, `preregistration_addendum_rulebook.json`
- Code and IS run: `edge.py`, `search_is.log`, `search_results_IS.json`, `trades_IS.parquet`, `is_table_all56.csv`
- SPY fallback holdout: `frozen_TIM_SPY_SMA200.json`, `holdout_TIM_SPY_SMA200.json`, `holdout_TIM_SPY_SMA200.log`, `holdout_trades_TIM_SPY_SMA200.parquet`

## 5. Total-return rerun (appended 2026-11-17 11:45:01 CST; sections above unchanged except the strike-through in Rulebook R5, see 6.3)
Sam approved two read-only fetches (11:23 CT). Fetched from Yahoo via yfinance 1.7.0 at 11:42:01 CST; see `FETCH_LOG_1123.md`:
- **BIL:** daily bars 2013-01-02..2026-11-17 with distributions, 3,491 rows.
- **SPY dividends:** 55 ex-dates, 2013-03-15..2026-09-18.

Nothing else was fetched and there were no Schwab calls. The rerun (`rerun_tr_1123.py`, 11:43:18 CST, one run) did three things:
- Re-verified the frozen sha256 `f209025b...adee`.
- **Asserted identical switch dates** against both earlier trade files: 23 IS round trips and 19 holdout round trips.
- Reproduced the old price-only holdout book exactly: CAGR 7.0646%, Sortino 0.8484, MDD -20.75%.

Rules unchanged.

**Books compared:**
- **A:** SPY buy-and-hold, total return (dividends reinvested on the ex-date).
- **B:** timed sleeve with SPY dividends while held, BIL total return while flat overnight, and 0.05% round trip (0.025% per switch). **B 0.34%** is the stress case.
- **C:** timed sleeve with dividends and 0% cash.

| Window | Book | CAGR | Sharpe | Sortino | Max DD | Worst cal. year | Switches (fills) | Invested |
|---|---|---|---|---|---|---|---|---|
| **IS 2015-01-02..2021-12-31** | A SPY TR | 14.8% | 0.87 | 1.21 | -33.7% | 2018 -4.6% | 0 | 100% |
| | B | 12.0% | 0.95 | **1.30** | **-20.2%** | 2015 -7.1% | 45 (23 RT) | 90% |
| | B 0.34% | 11.0% | 0.88 | 1.19 | -20.9% | 2015 -9.0% | 45 | 90% |
| | C cash 0% | 11.9% | 0.95 | 1.29 | -20.3% | 2015 -7.1% | 45 | 90% |
| **Holdout 2022-01-03..2026-11-16** | A SPY TR | 11.0% | 0.69 | **0.99** | -24.5% | 2022 -18.2% | 0 | 100% |
| | B | 8.4% | 0.70 | **0.99** | **-20.7%** | 2022 -13.2% | 37 (19 RT) | 82% |
| | B 0.34% | 7.2% | 0.61 | 0.86 | -22.3% | 2022 -15.5% | 37 | 82% |
| | C cash 0% | 8.0% | 0.67 | 0.94 | -20.7% | 2022 -13.8% | 37 | 82% |
| bear_rates 2022-23 | A SPY TR | 1.6% | 0.18 | 0.26 | -24.5% | 2022 -18.2% | 0 | 100% |
| | B | -1.8% | -0.07 | -0.10 | -20.7% | 2022 -13.2% | 31 | 65% |
| | B 0.34% | -4.0% | -0.25 | -0.34 | -22.3% | 2022 -15.5% | 31 | 65% |
| | C cash 0% | -2.4% | -0.12 | -0.17 | -20.7% | 2022 -13.8% | 31 | 65% |
| recent_current 2024..2026-11-16 | A SPY TR | 18.0% | 1.13 | 1.67 | -18.8% | 2026 YTD +9.4% | 0 | 100% |
| | B | 16.1% | 1.26 | 1.79 | -10.5% | 2026 YTD +6.5% | 6 | 93% |
| | B 0.34% | 15.7% | 1.24 | 1.75 | -11.1% | 2026 YTD +6.2% | 6 | 93% |
| | C cash 0% | 15.8% | 1.24 | 1.76 | -11.1% | 2026 YTD +6.3% | 6 | 93% |

Holdout B Sortino is 0.988 vs A 0.993. **The timed sleeve does not beat SPY total-return Sortino in the holdout.** It is a tie, and the gate's Sortino leg still fails by 0.005.

**Paired block bootstrap, B minus A, 2,000 reps (5-day and 20-day blocks):**

| Window | P(dSortino > 0) | dSortino 95% CI | P(MDD shallower) | dMDD 95% CI (pts) |
|---|---|---|---|---|
| IS | 0.58 / 0.56 | [-0.76, +0.97] | 0.79 / 0.85 | [-7.0, +21.4] |
| Holdout | 0.53 / 0.54 | [-0.84, +0.88] | 0.83 / 0.81 | [-5.5, +20.2] |

**Reconciliation with quant** ([[quant-2026-11-17-edge-search-review]]):
- Quant's holdout Sortino at 0.05% cost with ^IRX is 1.00 vs 0.99, not the earlier 1.03 (that figure was at zero cost). I have 0.99 vs 0.99. SPY TR matches to 3 decimals (0.993).
- Gap decomposition from quant's zero-cost 1.03 to this page's 0.99: flat start -0.007, cost -0.022, cash leg (^IRX to BIL) -0.013. Most of the gap is cost, not cash. BIL (net of its ~0.14%/yr expense ratio) is the investable version; gross ^IRX overstates the cash yield.
- Both say a coin flip: quant P 0.52, mine 0.53-0.54. CAGR give-up with dividends and cash: holdout 2.6 pts/yr, IS 2.8 pts/yr.

**Sanity checks:**
- **SPY dividends:** 4 per year every full year 2013-2025, all quarterly. Yield 1.17-2.17% (2013-16 about 2.0-2.2%, slightly above the 1.2-2% band but consistent with SPY's yield then). 2026 shows 3 so far, with the Dec ex-date not yet reached.
- **BIL total return:** price plus distributions equals Adj Close every year. Annual: 2015 -0.13%, 2016 +0.11%, 2019 +2.03%, 2023 +4.94%, 2024 +5.19%. These match T-bill rates net of the expense ratio.
- **Flag:** 2015 came in at -0.13%, under my 0% floor. That is real: a near-zero T-bill yield minus the 0.14% fee. There is no data error.
- BIL is missing no SPY trading dates, and its price stays in 91.22-91.86.

**Caveats:**
- **One historical path.** Taxes aren't modelled; 19 holdout round trips, mostly short-term gains, would widen the CAGR gap after tax.
- Cash is credited on the overnight leg only. The intraday leg of a switch day is approximately correct.
- 2026 worst-year figures are YTD.

## 6. Corrections after quant review (appended 2026-11-17 11:45:01 CST)
1. **PF legs: n/a.** The "5.75 (1.50 / 10.0)" in section 4 is not evidence. recent_current's 10.0 is the cap on 3 round trips (uncapped 17.7), and bear_rates' 1.50 is carried by one 2023-11 entry. Report the PF legs as **n/a (n < 10)**.
2. **The drawdown edge is noise.** Quant's paired bootstrap of holdout dMDD gives +4.3 pts, CI [-6.9, +15.0], P 0.76, Holm about 0.47 on time-series metrics. My TR rerun agrees: +3.8 pts, CI [-5.5, +20.2], P 0.81-0.83.
3. **Long-history max DD for this exact rule is -36% (TR + T-bill) to -41% (price-only), 1999-07 to 2003-04,** per quant's independent SPY data from 1993. The rule **does not** keep you near a 20% drawdown. The "expect about 20%" claims in section Rulebook R5 and in [[rulebook-2026-11-17]] are struck through and withdrawn.
4. **R7's invalidation triggers already fired in the holdout.**
   - There were 10 round trips in the 365 days to 2023-01-24, over the >8 trigger.
   - "Trails SPY TR by >10 pts over 24 months" was true on 160 holdout days, and on 27% of all days since 1995.
   - So as written, R7 would have stopped the rule inside its own test.
5. **T-bill and dividends folded in** (section 5). Holdout Sortino is 0.99 vs 0.99, a tie, versus quant's 1.00 vs 0.99 at 0.05% cost with ^IRX. Both are coin flips. Gap from quant's earlier 1.03: cost -0.022, flat start -0.007, cash leg -0.013.
6. **The rebound re-entry (RB) deepens 2000-02 and 2008 drawdowns by 8-12 pts vs plain SMA200**, per quant's long history. The rule is not swapped: any change needs a new pre-registration.
7. **Pre-registration time.**
   - 11:19:54 CST is the mtime of `is_table_all56.csv`. This wiki page was created at **11:20:01 CST**, 6 s before the 11:20:07 holdout run, and section 4 was appended at 11:21:39-40.
   - The binding pre-registration is the hashed JSONs at 11:13:52 and 11:14:24.

**Further corrections:**
- **The selection criterion doesn't discriminate.** Sortino above SPY TR or a shallower MDD, with no magnitude or CI, passes 27 of 27 trend-filter neighbours on the holdout. It can't single out this rule.
- **Trial count:** today is **111** (53 + 1 + 56 + 1), and **289** counting 11-16 (section 1 said 288 before the fallback holdout). Holdout deflated Sharpe is **0.11** at N=289 and **0.17** at N=111.

## 7. Revised bottom line (appended 2026-11-17 11:45:01 CST; supersedes the Rulebook choice above)
**Timed SPY is not a validated drawdown control.**
- With dividends and T-bill cash it roughly ties buy-and-hold on risk-adjusted return: holdout Sortino 0.99 vs 0.99, IS 1.30 vs 1.21, neither significant.
- It costs about 2.6-2.8 pts/yr of CAGR, with more trades and tax drag.
- Its holdout drawdown edge (-20.7% vs -24.5%) is inside noise, and over long history it still fell 36-41%.

**Rulebook default: buy-and-hold SPY, total return** (dividends reinvested).
- If Sam needs a hard 20% drawdown cap, the honest lever is **allocation size, not timing**: hold less SPY.
- A static SPY/T-bill mix is an **untested follow-up**. It was not run, and it would need its own pre-registration.
- The frozen SMA200 + RB rules above stay as written for the record. They are not the recommendation.

This is a backtest result, not advice to place orders.

**Correction 2026-11-17 13:12 CST** (from quant's review via [[quant-2026-11-17-edge-search-review]]): struck through the stale price-only Rulebook cost/Sortino claim, the R5 price-only table, and the R7 invalidation list; quant's earlier 1.03 Sortino is corrected to 1.00 at 0.05% cost with ^IRX (gap decomposition: cost -0.022, flat start -0.007, cash leg -0.013).

---

*Last compiled: 2026-11-17*
