# Conviction entry v3

Research replay only. The locked rule file, the live scanner, and order placement are unchanged. The envelope stays off in the live config. It is on inside this replay at 0.75% risk, ATR sizing, 6% heat, and the regime kill switch.

Finalist: `v3`. Sector 6-month relative strength vs SPY is positive and the sector is above its 50-day average. Revenue growth must be above 0%, the latest quarter must not be shrinking, and share count growth must be at most 5%. The locked chart must trigger, and the close must not be more than 15% above the 50-day average.

Exit is conviction v2: sell one third at +2R of the fill-to-initial-stop risk, then trail the rest under the 50-day average. The initial stop stays until that partial fills. Fills are the next open. Dollar volume is the prior 50 sessions excluding the signal day and must be at least $10M. Slippage is 15 bps per side. Open names are liquidated at the window's last close.

## Fundamentals coverage

Hugging Face dataset ZanderL1337/financial-fundamentals (facts.parquet and companies.parquet, built from SEC EDGAR XBRL). This host gets HTTP 403 from sec.gov and data.sec.gov, so the replay uses that extract. Every metric still requires a filed date on or before the signal date. CIK and entity checks match the live alert identity rule.

Of 503 current S&P 500 names, 489 match a CIK and 485 have a usable revenue and share-count comparison. 18 are excluded because the facts are missing. The first usable state is filed 2009-04-29. SEC XBRL is thin before about 2009, so early years can be empty even though the price cache starts in 2004.

Sector is today's GICS mapped to the sector SPDR. There is no point-in-time sector assignment and no equal-weight historical sector basket. XLRE starts 2015-10-08 and XLC starts 2018-06-18, so names in those sectors cannot pass the tailwind test before the ETF has a 50-day average and a 3- or 6-month return.

Widening to the S&P 400 or 600 needs point-in-time membership that includes delistings, price bars for those names, and a CIK map. This cache has current S&P 500 survivors only. Nothing was purchased.

## Development versus holdout

2020-2026 was already scored once with the old entry (conviction v2). The v2 rows below are a same-engine control, not a new discovery. The v3 holdout is the one 2020-2026 check, on the simplest rule. The other thresholds were scored on 2004-2019 only.

| Window | Book | Trades | Expectancy R | Profit factor | Max DD | Median hold (days) | Top-5 share of net R |
|---|---|---:|---:|---:|---:|---:|---:|
| 2004-2019 | v3 | 29 | 0.781 | 2.663 | 5.93% | 194.0 | 65.9% |
| 2004-2019 | v2 | 147 | 0.552 | 2.002 | 7.48% | 118.0 | 26.0% |
| 2020-2026 | v3 | 90 | 0.250 | 1.341 | 9.09% | 72.5 | 115.1% |
| 2020-2026 | v2 | 132 | 0.203 | 1.247 | 7.13% | 82.0 | 89.9% |

Development 2x slippage: v3 0.762R, v2 0.542R. Holdout 2x slippage: v3 0.167R, v2 0.172R.

A top-5 share above 100% means the five largest winners are bigger than the book's net R. The other trades lost enough to shrink the net below those five wins.

Development Monte Carlo, v3: bootstrap expectancy p5 0.249R, p50 0.761R, p95 1.321R; permuted drawdown p95 5.991R.

Holdout Monte Carlo, v3: bootstrap expectancy p5 -0.068R, p50 0.246R, p95 0.600R; permuted drawdown p95 17.673R.

Numeric development pass: **no**. Numeric holdout pass: **no**.

DEPLOY_READY is false. The price cache is still survivorship-biased.

### v3 entries by year, development

| Year | Entries | Expectancy R |
|---|---:|---:|
| 2004 | 0 | n/a |
| 2005 | 0 | n/a |
| 2006 | 0 | n/a |
| 2007 | 0 | n/a |
| 2008 | 0 | n/a |
| 2009 | 0 | n/a |
| 2010 | 3 | 0.784 |
| 2011 | 3 | -1.127 |
| 2012 | 5 | 0.005 |
| 2013 | 2 | 2.602 |
| 2014 | 2 | 2.382 |
| 2015 | 1 | -1.245 |
| 2016 | 2 | 2.618 |
| 2017 | 5 | 2.098 |
| 2018 | 3 | -1.005 |
| 2019 | 3 | 0.738 |

### v3 entries by year, holdout

| Year | Entries | Expectancy R |
|---|---:|---:|
| 2020 | 13 | 0.521 |
| 2021 | 12 | 0.858 |
| 2022 | 1 | -1.280 |
| 2023 | 12 | 0.602 |
| 2024 | 7 | -0.319 |
| 2025 | 22 | 0.115 |
| 2026 | 23 | -0.035 |

## Chart candidates the fundamental filter removed

Development chart candidates 3430. Failed the extension cap 632. Failed the sector test 1642. Missing fundamentals 855. Failed the revenue or dilution test 258. Passed 43.

Holdout chart candidates 6029. Failed the extension cap 1389. Failed the sector test 2901. Missing fundamentals 504. Failed fundamentals 858. Passed 377.

## Variants tried on 2004-2019

| Order | Name | Trades | Expectancy R | Profit factor | 2x slippage R | Numeric pass |
|---:|---|---:|---:|---:|---:|---|
| 1 | v3 | 29 | 0.781 | 2.663 | 0.762 | no |
| 2 | rs_63 | 25 | 0.636 | 2.187 | 0.621 | no |
| 3 | dilution_3 | 22 | 0.810 | 2.655 | 0.787 | no |
| 4 | revenue_gt_10 | 23 | 0.581 | 2.086 | 0.560 | no |
| 5 | rs_both | 23 | 0.804 | 2.751 | 0.789 | no |
| 6 | extension_10 | 23 | 0.610 | 2.065 | 0.590 | no |
| 7 | ttm_required | 22 | 0.663 | 2.327 | 0.642 | no |
| 8 | revenue_10_dilution_3 | 16 | 0.533 | 1.879 | 0.504 | no |

Registered variants: 8. Variants actually run: 8. No variant cleared the development gate. The 2020-2026 check is the simplest rule only.

## Verdict

No pre-registered entry threshold clears 0.3R, a 1.4 profit factor, and 100 closed trades on 2004-2019. The one 2020-2026 check used the simplest rule. It was not used to pick a variant. Usable XBRL states start on 2009-04-29, and the first v3 entry is in 2010, so 2004-2009 are empty. From 2010 on, the trade count is limited by the sector, extension, and fundamental filters together. There is no point-in-time technology or moat score in this replay.
