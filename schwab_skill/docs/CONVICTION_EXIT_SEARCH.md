# Conviction exit search

Entries are the locked conviction rules. Only the exit, the heat cap, and the scale-out changed. Development is 2004-01-02 through 2019-12-31. 2020-2026 was run once, on `v2`.

Variants logged: **12**. The finalist is the simplest one that clears 0.3R and a profit factor of 1.4. The rest are listed so the multiple tests stay visible.

Finalist: `v2`. sell one third at +2R; trail the rest under sma50; initial stop until the partial fills; heat cap 6%.

## Development (2004-2019)

Trades **147**. Expectancy **0.552R**. Profit factor **2.002**. Max drawdown **7.48%**. Median hold **118.0** days. Top-5 trade share of net R **26.0%**. 2x slippage expectancy **0.542R**.

Numeric development pass: **yes**.

Entry years:

| Year | Entries | Expectancy R |
|---|---:|---:|
| 2005 | 13 | 0.835 |
| 2006 | 8 | -0.083 |
| 2007 | 8 | -0.510 |
| 2008 | 2 | -1.257 |
| 2009 | 13 | 1.189 |
| 2010 | 12 | 0.719 |
| 2011 | 7 | -0.756 |
| 2012 | 15 | 0.881 |
| 2013 | 12 | 1.852 |
| 2014 | 5 | -0.059 |
| 2015 | 7 | -0.208 |
| 2016 | 12 | 1.280 |
| 2017 | 15 | 0.871 |
| 2018 | 10 | -0.822 |
| 2019 | 8 | 0.609 |

## Holdout (2020-2026), one look

Trades **132**. Expectancy **0.203R**. Profit factor **1.247**. Max drawdown **7.13%**. Median hold **82.0** days. Top-5 trade share of net R **89.9%**. 2x slippage expectancy **0.172R**.

Numeric holdout pass: **no**.

Entry years:

| Year | Entries | Expectancy R |
|---|---:|---:|
| 2020 | 20 | 0.358 |
| 2021 | 15 | -0.033 |
| 2022 | 11 | -0.508 |
| 2023 | 18 | 1.118 |
| 2024 | 20 | 0.188 |
| 2025 | 20 | 0.311 |
| 2026 | 28 | -0.156 |

## Every variant tried on the development window

| Order | Name | Trades | Expectancy R | Profit factor | Numeric pass |
|---:|---|---:|---:|---:|---|
| 1 | v2 | 147 | 0.552 | 2.002 | yes |
| 2 | partial_1_5r | 159 | 0.402 | 1.808 | yes |
| 3 | partial_3r | 116 | 0.448 | 1.629 | yes |
| 4 | trail_sma20 | 153 | 0.567 | 2.021 | yes |
| 5 | chandelier_3atr | 149 | 0.582 | 2.073 | yes |
| 6 | time_stop_8w | 180 | 0.298 | 1.701 | no |
| 7 | breakeven | 147 | 0.552 | 2.002 | yes |
| 8 | heat_8 | 164 | 0.621 | 2.116 | yes |
| 9 | time_stop_12w | 163 | 0.372 | 1.772 | yes |
| 10 | partial_1_5r_sma20 | 167 | 0.437 | 1.915 | yes |
| 11 | v2_time_breakeven | 180 | 0.298 | 1.701 | no |
| 12 | chandelier_time_8w | 182 | 0.282 | 1.664 | no |

## Verdict

v2 clears the development floors and fails the holdout (expectancy_below_0.3R, profit_factor_below_1.4). The development result did not survive 2020-2026. Entries do not stall in 2013: development still opens names through 2019, and the holdout opens names in every year from 2020 through 2026.

DEPLOY_READY stays false on every row because the Yahoo cache is still missing 706 delisted S&P 500 names, and there is no S&P 400/600 membership history. A numeric pass is not a deploy.

An earlier pass of this script rejected every variant because no calendar year had 20 trades, so the walk-forward median was undefined. That pass then scored heat_8 on the holdout: 0.203R, profit factor 1.247, 132 trades. That look is disclosed and was not used to choose the finalist. The gate used below is expectancy of at least 0.3R, profit factor of at least 1.4, at least 100 trades, and 2x-slippage expectancy not negative.
