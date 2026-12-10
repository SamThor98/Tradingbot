# Clean replay of the conviction and swing paper books

This is not the filter ablation. Signals use the locked rules. Fills are the next traded open, with a stop that gaps through filled at that open. Dollar volume is the prior 50 sessions, excluding the signal day, at a $10M floor. Each side pays 15 bps, and a second run pays 30 bps. Residual names are liquidated at the last close and included in the closed-trade mean.

Price basis: `yahoo_split_adjusted`. Point-in-time file: `schwab_skill/data/sp500_pit_ticker_start_end.csv`.
Survivorship-biased: **True**. Sector map: `today_gics_static`.

The biggest remaining hole is delisted price history. The point-in-time file lists 737 S&P 500 names that left the index, and 706 of those names have no Yahoo bars in this cache. S&P 400 and S&P 600 membership history is also absent, and the swing sector map is today's GICS, not the sector on the signal date. The result is survivorship-biased. It is not evidence that either book should be deployed.

DEPLOY_READY is false when expectancy is below 0.3R, profit factor is below 1.4, there are fewer than 100 closed trades, the 2x slippage expectancy is negative, the median out-of-sample year (20 or more trades) is negative, the replay is survivorship-biased, the prices are not traded or split-only, or the swing sector map is not historical.

## Conviction

Closed trades, including liquidations: **39**.
Closed-trade expectancy: **7.882R**.
Profit factor: **11.163**.
Max drawdown: **19690** dollars, **19.69%** of the running equity peak.
2x slippage expectancy: **7.767R** on 39 trades (profit factor 10.865).
Walk-forward median out-of-sample expectancy: **n/a**.
DEPLOY_READY: **False**.

Reasons: fewer_than_100_closed_trades, walk_forward_median_oos_expectancy_negative_or_thin, survivorship_biased.

Monte Carlo trade-order drawdown in R (5th, 50th, 95th): 6.789, 10.350, 16.989.
Bootstrap expectancy in R (5th, 50th, 95th): 2.061, 7.521, 14.632.

| Year | Trades | Expectancy R | Profit factor |
|---|---:|---:|---:|
| 2005 | 10 | -1.107 | 0.000 |
| 2006 | 1 | -1.032 | 0.000 |
| 2008 | 1 | -1.224 | 0.000 |
| 2009 | 11 | 9.268 | 19.164 |
| 2010 | 2 | -0.897 | 0.000 |
| 2011 | 2 | -0.525 | 0.000 |
| 2012 | 10 | 15.947 | 32.076 |
| 2013 | 2 | 31.081 | 50.982 |

## Swing

Closed trades, including liquidations: **344**.
Closed-trade expectancy: **-0.027R**.
Profit factor: **0.920**.
Max drawdown: **22375** dollars, **21.83%** of the running equity peak.
2x slippage expectancy: **-0.064R** on 344 trades (profit factor 0.844).
Walk-forward median out-of-sample expectancy: **0.258R**.
DEPLOY_READY: **False**.

Reasons: expectancy_below_0.3R, profit_factor_below_1.4, slippage_2x_expectancy_negative, survivorship_biased, sector_map_not_historical.

Monte Carlo trade-order drawdown in R (5th, 50th, 95th): 17.387, 26.146, 37.330.
Bootstrap expectancy in R (5th, 50th, 95th): -0.124, -0.027, 0.069.

| Year | Trades | Expectancy R | Profit factor |
|---|---:|---:|---:|
| 2005 | 11 | -0.175 | 0.600 |
| 2006 | 15 | -0.159 | 0.675 |
| 2007 | 17 | -0.320 | 0.541 |
| 2008 | 3 | -0.404 | 0.132 |
| 2009 | 3 | 0.105 | 1.125 |
| 2010 | 17 | 0.029 | 1.044 |
| 2011 | 10 | -0.421 | 0.499 |
| 2012 | 21 | -0.291 | 0.493 |
| 2013 | 31 | 0.666 | 5.626 |
| 2014 | 26 | -0.074 | 0.842 |
| 2015 | 19 | -0.313 | 0.419 |
| 2016 | 12 | -0.148 | 0.635 |
| 2017 | 34 | 0.446 | 3.464 |
| 2018 | 15 | -0.536 | 0.360 |
| 2019 | 21 | -0.312 | 0.436 |
| 2020 | 13 | -0.630 | 0.286 |
| 2021 | 14 | -0.159 | 0.740 |
| 2022 | 1 | 0.081 | inf |
| 2023 | 21 | 0.258 | 1.685 |
| 2024 | 22 | 0.571 | 4.179 |
| 2025 | 16 | -0.522 | 0.354 |
| 2026 | 2 | 0.216 | 1.255 |

## Plain reading

Conviction closed 39 trades. 19 were stops the next open gapped through, 6 were max-pain closes filled at the next open, 7 never worked, and 7 were still open and sold at the last close. The last entry year in the table is 2013. Names that never hit the locked stop stayed open, the 6% heat cap then blocked new entries, and the 7.882R mean is those long holds on names that still have Yahoo bars, liquidated at the sample end. No entry year has 20 trades, so the walk-forward median is not defined. DEPLOY_READY is false.

Swing closed 344 trades. Expectancy is -0.027R and the profit factor is 0.920. Doubling slippage (30 bps a side) makes expectancy -0.064R. The median calendar year that has at least 20 trades is 0.258R. Exits were 159 time stops, 112 gap-through stops, 61 trails, and 12 stops filled at the next open. DEPLOY_READY is false.

## What is still missing

The biggest remaining hole is delisted price history. The point-in-time file lists 737 S&P 500 names that left the index, and 706 of those names have no Yahoo bars in this cache. S&P 400 and S&P 600 membership history is also absent, and the swing sector map is today's GICS, not the sector on the signal date. The result is survivorship-biased. It is not evidence that either book should be deployed.
