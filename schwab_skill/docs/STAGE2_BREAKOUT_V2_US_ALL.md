# Stage 2 breakout v2 — all liquid US common stocks (research only)

Rules: `research/stage2_breakout_v2.py`, unchanged since 5a5f4d5. Runner: `scripts/run_stage2_breakout_v2_us_all.py`.
Data scripts: `scripts/eodhd_us_all/` (cache at /workspace/eodhd-data/us_all/). Numbers: `docs/stage2_breakout_v2_us_all.json`.

## Universe and data
* EODHD US symbol list, active and delisted: 20,722 common stocks on NASDAQ/NYSE/NYSE MKT/AMEX/BATS/ARCA
  (OTC, pink, ETFs, funds, warrants, units, preferreds, rights and notes dropped). 15,696 had bars from 2009 on.
  About 20.8k EODHD calls on the 100k/day plan.
* Same split adjustment and bad-print screen as v2. New stale-bar screen: runs of 5+ zero-volume bars dropped
  (1.32M bars, 4,411 names), and trading gaps over 60 days split the series (latest 252+-bar segment kept;
  346k bars, 1,591 names). 952 duplicate listings with identical bars and 1,789 same-CIK duplicate listings
  dropped (e.g. MNMD kept as DFTX). 12,781 codes remain.
* Sector/group: SEC SIC through EDGAR (9,919 codes). Unknown SIC kept as unknown: 2,737 delisted and 125 active.
  Group index members = names in this universe that day (prior-50 dollar volume >= $10M, close >= $3).
* Distribution drops (>70% one-day drop with a dividend >= half the prior close): 22 events. Trades open across
  one are excluded (ELME 2025-11-28, -13.18R, holdout).
* Universe gate = v2's own liquidity rule on the signal day ($10M prior-50 dollar volume, $3, 252 bars). Slippage
  stays flat 15 bps a side (30 at 2x) as in v2, with no liquidity scaling.

## Results (main)
| window | trades (B filled) | avg R | PF | top-5 share | max DD R | median hold | 2x avg R | outside S&P 1500 | pass |
|---|---|---|---|---|---|---|---|---|---|
| development | 105 (49) | 0.405 | 1.68 | 48% | 17.4 | 122 d | 0.382 | 31 | pass |
| holdout | 119 (52) | -0.067 | 0.95 | n/a (net -8.0R) | 19.6 | 83 d | -0.053 | 28 | fail |

Declared sensitivity: floor_20m dev 100 / 0.506 / 1.89, holdout 119 / -0.178 / 0.81; no_tailwind dev 115 / 0.453 /
2.11, holdout 127 / -0.074 / 0.93. All holdouts fail.

## Notes
* The engine takes at most 5 new names a day, ranked by dollar volume, under a 6% heat cap. Only 105 of 526 dev
  signals and 119 of 369 holdout signals became trades, and the ranking favours large caps.
* DFTX, ATEX and PL never qualified in 2025–26. Their breakouts came from bases 39–61% deep (rule: under 35%),
  15–80% above the 50-day (rule: at most 15%), with base highs under 10 sessions old. DFTX and PL also have no
  usable filed-date fundamentals in the SEC dataset.
