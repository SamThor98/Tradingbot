---
source: experiments/backtester/insider_2026_11_18/
created: 2026-11-18
updated: 2026-11-18
title: "Backtest 2026-11-18: insider open-market buy clusters (SEC Form 4) - results"
type: backtest
tags: [backtest, insider, form-4, sec, event-study, holdout, verdict]
---
# Insider buying clusters: results (2026-11-18)

> **Verdict: dead. No edge over SPY.** The one finalist (2+ officer/director buyers in 30 days, $100k+, close > SMA200, scale-out) failed every holdout leg: PF 0.91 mean / 0.71 worst, Sortino **0.26 vs SPY TR 0.99**, CAGR 1.3% vs 11.0%. Raw signal: pooled 20-day excess vs SPY is about zero in-sample and **-0.4%** in the holdout. Written 2026-11-18 00:17:58 Central Standard Time.

Pre-registration: [[bt-2026-11-18-insider-clusters-preregistration]] (~~frozen 2026-11-18 00:13:52 CST~~ `preregistration.json` written 00:12:36 CST; 00:13:52 is the prereg wiki page time, prereg sha256 `b63714fa...2380`, script `66ca8a90...523a`). Related: [[quant-2026-11-18-insider-clusters-review]], [[scan-confidence]] (earlier Sharadar insider features: ~0 IC; same answer), [[bt-2026-11-17-edge-search]], [[bt-2026-11-17-alloc-search]], [[rulebook-2026-11-17]] (unchanged: SPY buy-and-hold TR).

## Hypothesis
Open-market buying by 2+ insiders in 30 days, or by the CEO/CFO, predicts excess returns over 1-8 weeks. Dated by the filing date.

## Setup
SEC DERA insider data sets 2014q1-2026q3 (free, 51 zips, fetched 00:02:51-00:04:27 CST; `FETCH_LOG.md`). Form 4, code P/A, officer or director, mapped to the clean Schwab cache: 34,058 of 260,795 rows (13%). Entry 2 sessions after the filing date at the open. Liquidity: 20-session median $ volume >= $5M. 10 variants, 10 slots, 0.34% costs, idle cash in BIL. IS 2015-21 ran 00:13:57-00:14:59 CST. Holdout ran once, 00:15:33-00:16:33 CST.

## Pooled event study (IS 2015-21 unless marked; excess from entry open)
| event set | h | n | vs SPY mean | 95% CI | shrunk | n sector | vs sector | 95% CI |
|---|---|---|---|---|---|---|---|---|
| C2_100 + none | 5d | 1185 | +0.03% | -0.85%..+0.81% | +0.03% | 208 | +0.28% | -0.75%..+1.38% |
| C2_100 + none | 20d | 1167 | +0.27% | -0.94%..+1.46% | +0.27% | 206 | +0.75% | -0.60%..+2.08% |
| C2_100 + none | 40d | 1154 | +0.44% | -1.00%..+1.78% | +0.44% | 204 | +0.01% | -2.15%..+1.97% |
| C2_100 + T200 | 5d | 261 | +0.59% | +0.01%..+1.21% | +0.57% | 41 | -0.13% | -1.74%..+1.38% |
| C2_100 + T200 | 20d | 255 | +0.87% | -0.28%..+2.12% | +0.84% | 40 | +0.82% | -1.70%..+3.43% |
| C2_100 + T200 | 40d | 251 | +1.33% | -0.13%..+2.78% | +1.28% | 39 | +0.56% | -3.13%..+4.02% |
| C3_100 + none | 5d | 554 | +0.33% | -1.08%..+1.75% | +0.33% | 99 | +0.09% | -0.85%..+1.13% |
| C3_100 + none | 20d | 544 | +0.55% | -1.31%..+2.06% | +0.54% | 97 | +0.24% | -1.82%..+2.28% |
| C3_100 + none | 40d | 540 | +0.70% | -1.46%..+2.56% | +0.68% | 97 | -1.43% | -4.49%..+1.60% |
| C2_500 + none | 5d | 635 | -0.31% | -1.53%..+0.69% | -0.31% | 108 | +0.95% | -1.04%..+3.17% |
| C2_500 + none | 20d | 622 | -0.32% | -1.51%..+0.82% | -0.31% | 107 | +1.08% | -0.81%..+3.08% |
| C2_500 + none | 40d | 617 | -0.01% | -1.60%..+1.51% | -0.01% | 105 | +1.69% | -0.75%..+4.21% |
| EX100 + none | 5d | 846 | +0.06% | -0.91%..+0.90% | +0.06% | 154 | +0.21% | -0.84%..+1.40% |
| EX100 + none | 20d | 829 | -0.00% | -1.20%..+1.07% | -0.00% | 151 | -0.57% | -2.10%..+1.06% |
| EX100 + none | 40d | 815 | +0.34% | -1.06%..+1.76% | +0.34% | 152 | -0.24% | -2.40%..+1.84% |
| **holdout** C2_100+T200 | 5d | 197 | +0.16% | -0.39%..+0.72% | +0.16% | 35 | +0.59% | -0.44%..+1.70% |
| **holdout** C2_100+T200 | 20d | 197 | -0.44% | -1.57%..+0.74% | -0.42% | 35 | +1.95% | +0.18%..+3.81% |
| **holdout** C2_100+T200 | 40d | 197 | -0.75% | -2.62%..+1.02% | -0.71% | 35 | +3.24% | -0.31%..+6.75% |

Every IS CI straddles zero except base + SMA200 at 5 days (+0.6%, CI +0.01%..+1.2%; one of 30 cells). The same set is +0.9% at 20 days (p 0.07, n=255). It flips to -0.4% in the holdout. The stop rule did not fire: means were slightly positive and CI upper bounds were above +0.5%. The sector-relative holdout number (+2.0%, n=35) is the only positive CI, but it's a subset of 35 with the sector map covering ~18% of events, so treat it as noise.

## IS 2015-21 books (SPY TR: CAGR +14.8%, Sortino 1.21, max DD -34%, worst year 2018 -4.6%)
| variant | n | PF eras (bull/chop/crash) | CAGR | Sharpe | Sortino | MDD | win | trades | exposure | worst year | Sortino @0.10% / 0.60% | Sortino p / Holm | DSR |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| V01_C2_100_none_SO | 1168 | 1.50 / 1.08 / 1.64 | +6.8% | 0.43 | **0.60** | -49% | 44% | 474 | 67% | 2018 -11.4% | 0.70 / 0.48 | 0.92 / 1.00 | 0.003 |
| V02_C2_100_none_H40 | 1137 | 1.64 / 1.37 / 2.29 | +7.2% | 0.42 | **0.60** | -43% | 57% | 327 | 71% | 2015 -16.2% | 0.71 / 0.53 | 0.95 / 1.00 | 0.005 |
| V03_C2_100_T200_SO | 258 | 1.33 / 1.29 / 2.23 | +7.0% | 0.89 | **1.32** | -13% | 46% | 248 | 36% | 2018 -8.3% | 1.49 / 1.14 | 0.44 / 1.00 | 0.002 |
| V04_C2_100_T200_H40 | 254 | 1.46 / 1.61 / 2.61 | +9.2% | 0.71 | **1.00** | -29% | 53% | 228 | 49% | 2018 -10.2% | 1.09 / 0.92 | 0.69 / 1.00 | 0.003 |
| V05_C3_100_none_SO | 550 | 1.49 / 0.95 / 2.42 | +4.6% | 0.32 | **0.45** | -43% | 44% | 368 | 52% | 2018 -16.4% | 0.55 / 0.35 | 0.96 / 1.00 | 0.002 |
| V06_C3_100_none_H40 | 538 | 1.19 / 1.17 / 3.39 | +0.3% | 0.12 | **0.17** | -54% | 51% | 284 | 62% | 2015 -25.7% | 0.24 / 0.10 | 0.99 / 1.00 | 0.000 |
| V07_C2_500_none_SO | 628 | 1.28 / 0.87 / 1.64 | +1.8% | 0.19 | **0.27** | -39% | 43% | 400 | 56% | 2018 -17.2% | 0.35 / 0.16 | 0.99 / 1.00 | 0.000 |
| V08_C2_500_none_H40 | 617 | 1.37 / 1.09 / 2.92 | +1.4% | 0.17 | **0.24** | -47% | 55% | 294 | 64% | 2015 -26.5% | 0.31 / 0.17 | 0.99 / 1.00 | 0.000 |
| V09_EX100_none_SO | 836 | 1.35 / 0.93 / 1.71 | +1.8% | 0.19 | **0.27** | -48% | 40% | 483 | 65% | 2015 -16.1% | 0.40 / 0.14 | 0.99 / 1.00 | 0.000 |
| V10_EX100_none_H40 | 823 | 1.37 / 1.10 / 2.27 | +3.0% | 0.25 | **0.35** | -51% | 52% | 337 | 74% | 2015 -19.9% | 0.42 / 0.27 | 1.00 / 1.00 | 0.000 |

- Walk-forward: fold 1 picked V02_C2_100_none_H40 (OOS 1.37); fold 2 picked V04_C2_100_T200_H40 (OOS 2.61). Mean 1.99, worst 1.37, so the family passed.
- High trade PFs are mostly **beta in a bull market**: books without the trend filter had max DD -39% to -54% and Sortino 0.17-0.60 (insiders often buy into falling markets).
- Only V03 cleared the IS legs, with Sortino 1.32 vs 1.21. That came from 36% exposure plus T-bill cash (7.0% CAGR vs 14.8%), not stock picking. It beat SPY's Sortino only in crash_recovery (2.08 vs 1.32); it trailed in late_bull (0.81 vs 1.34) and vol_chop (1.00 vs 1.13). ~~Sortino p 0.44, Holm 1.0, DSR 0.002.~~ **Raw p 0.44, Holm 1.0, deflated Sharpe 0.002: not significant in-sample.** It was frozen anyway because the pre-registered legs were met: `frozen_V03_C2_100_T200_SO.json` sha256 `f9a32863139ca4dba6a0e43fc54e0c9ac6a1ca8b512157e1c76511da8ec709aa`, 00:15:26 CST.
- Random admission doesn't matter here: the book is rarely full (IS Sortino percentile 0.86, 5-95% range 1.318-1.322).

## Holdout (once): V03_C2_100_T200_SO
| window | dates | n | PF | CAGR | Sharpe | Sortino | MDD | win | exposure | SPY TR CAGR / Sortino / MDD |
|---|---|---|---|---|---|---|---|---|---|---|
| bear_rates | 2022-01-03..2023-12-29 | 61 | 0.71 | -2.4% | -0.23 | -0.32 | -13.0% | 34% | 29% | +1.6% / 0.26 / -24.5% |
| recent_current | 2024-01-02..2026-11-16 | 134 | 1.12 | +4.0% | 0.45 | 0.64 | -8.4% | 40% | 44% | +18.0% / 1.67 / -18.8% |
| holdout_overall | 2022-01-03..2026-11-16 | 195 | 0.97 | +1.3% | 0.19 | 0.26 | -14.7% | 38% | 38% | +11.0% / 0.99 / -24.5% |
| F22_JanOct | 2022-01-03..2022-10-17 | 25 | 0.50 | -9.6% | -1.08 | -1.42 | -11.9% | 20% | 26% | -26.8% / -1.53 / -24.5% |
| F26_post0629 | 2026-06-30..2026-11-16 | 15 | 0.30 | -8.3% | -1.04 | -1.33 | -8.0% | 21% | 41% | +0.3% / 0.12 / -5.9% |

Gate legs: PF mean 0.91 (need 1.20) FAIL; worst era 0.71 (need 1.00) FAIL; Sortino 0.26 vs 0.99 FAIL; one-sided Sortino bootstrap p 0.87 (5d) / 0.88 (20d) FAIL; DSR 0.003 at N=326; Sortino-edge 95% CI (20d blocks) about -1.98..+0.51, so the bootstrap lower bound is not above 0 (FAIL; this leg was not in the prereg and should be standard going forward). P(PF gate) 0.035 (1-week blocks) / 0.064 (4-week). Costs: Sortino 0.41 at 0.10%, 0.11 at 0.60%. Turnover 3.9x/yr. Holdout max DD -14.7% vs SPY -24.5%, but only because exposure was 38%.

Price-quality screen dropped four holdout events that would otherwise have traded: KDP (2022-05-06), SLVM (2023-03-15), and TPL (2024-04-10 and 2025-02-28). Including them makes the result worse: PF mean 0.89, Sortino 0.21, CAGR 0.9%.

## Flags
- **Survivorship:** high. Quote coverage as row and issuer counts, not dollar totals: 34,058 of 260,795 officer/director buy rows (13%) map to today's cache (1,390 of 8,145 issuers). C2_100 clusters: 14,823 across all issuers (IS 8,571; 2022+ 5,092), of which 2,810 mapped (1,561 / 1,104), so about 81% of clusters were unmapped. Delisted and small-cap names, where the published insider effect lives, are missing and untested. The result covers the large/mid-cap survivor slice only. Survivorship usually *flatters* a long book, so the true large-cap number is probably no better. Do not use `data_stats.json` `value_total_usd` (~$517T): that figure is a unit error in unmapped rows.
- **Filing-date lag:** none used. Median trade-to-filing lag 1 day (p90 4). Entry is the open 2 sessions after filing (acceptance time not in data). Same-day entry would catch about one more day of drift. The 5-day IS excess is ~0, so that day isn't hiding an edge.
- **Small n:** holdout 195 trades (61 bear_rates); sector-relative n 35-41.
- **Costs:** 0.34% base. The holdout fails even at 0.10%.
- **Overfitting:** 10 variants, cumulative N=326. The finalist was the trend-filtered base (the only Sortino > SPY), and that Sortino came from low exposure.
- **Data window:** the latest SEC quarter ends 2026-09-30, so no events after that. post-06-29 has n=15.
- **Prior evidence agrees:** [[scan-confidence]] found ~0 IC for Sharadar Form 4 features.

## Deviations from the brief
- $ bought as a share of market value was skipped (no shares-outstanding data on disk).
- Entry always used the conservative filing date +1 session +1 open (acceptance time is not in the data sets).
- Idle cash earns BIL (pre-registered; no-BIL books also in `results_IS.json`).
- Holm was reported but not required in IS (pre-registered). Holdout Holm over 1 finalist equals the raw p.
- Code smoke test on 2014 warm-up data before the freeze (disclosed on the pre-registration page).
- Sector-ETF excess uses `.sector_map_cache.json`, which covers ~18% of events.
- SEC rate: <= 1 request/s (brief allowed 5/s).

## Files (experiments/backtester/insider_2026_11_18/)
`FETCH_LOG.md`, `fetch_log.json`, `raw/` (51 zips + readme), `data_stats.json`, `insider_rows.parquet`, `preregistration.json`, `insider.py`, `smoke_results.json`, `results_IS.json` (`dfde242a...fc8a`), `trades_IS.parquet`, `frozen_V03_C2_100_T200_SO.json`, `holdout_V03_C2_100_T200_SO.json` (`f12cd574...9ca6`), `holdout_trades_V03_C2_100_T200_SO.parquet`, logs.

## Correction after quant review (2026-11-18 00:42 CST)

From [[quant-2026-11-18-insider-clusters-review]]. Freeze order, hashes, filing-date timing, and the 195-trade holdout rebuild were verified. The changes above are wording and scope, not a rerun.

- **Freeze time:** `preregistration.json` was written at 00:12:36 CST. 00:13:52 is the prereg wiki page time, not the JSON freeze.
- **In-sample significance:** quote together: raw p 0.44, Holm 1.0, deflated Sharpe 0.002. The finalist was not significant in-sample.
- **Future holdout gates** add a leg: the bootstrap 2.5% lower bound on the Sortino edge must be above 0. It was omitted from this prereg (moot here: 20d CI about -1.98..+0.51).
- **Screened-out holdout names:** KDP (2022-05-06), SLVM (2023-03-15), TPL (2024-04-10 and 2025-02-28). Including them gives PF mean 0.89 and Sortino 0.21, which is worse.
- **Coverage:** this page never carried the $517T buy-value total. That number is a unit error in `data_stats.json` and must not be used. Quote coverage as row and issuer counts (34,058 of 260,795 rows, 13%; 1,390 of 8,145 issuers) and cluster counts (C2_100: 14,823 clusters, 2,810 mapped, about 81% unmapped). Small caps are untested.
- Verdict unchanged: FAIL. Default stays SPY buy-and-hold TR.

## Related Pages
- [[bt-2026-11-18-insider-clusters-preregistration]] - frozen plan
- [[quant-2026-11-18-insider-clusters-review]] - quant review (FAIL confirmed; freeze and timing clean)
- [[scan-confidence]] - earlier Sharadar insider features, ~0 IC
- [[rulebook-2026-11-17]] - current plan (SPY buy-and-hold TR)
