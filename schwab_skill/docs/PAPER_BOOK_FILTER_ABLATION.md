# Paper book filter ablation

**Not investment-edge evidence.** This 2026-12-09 study uses same-close fills, a current-membership universe, and auto-adjusted prices. It is retained as a historical research artifact only. Do not promote its profit-factor or expectancy figures into live strategy conclusions. Corrected execution results, when published, are separately versioned.

Historical replay of the locked conviction book and the locked swing book.
One gate is removed at a time. The live rule files, order path, and sizing code are unchanged.

- Calendar: 1993-01-29 through 2026-12-08 (8523 sessions, 1707 Fridays).
- Universe: 1489 current S&P 1500 names, 1489 with usable bars, 1489 with a Wikipedia GICS sector ETF.
- Prices: yfinance auto-adjusted daily bars, cached from 1990-01-01 through the latest session in the file.
- Membership file: absent.

## Gates that are not in these books

The locked spec has no fundamentals check, no earnings-distance rule, and no SPY regime gate.
Swing rank uses the stock's own 126-day return. This study does not search a SPY-relative price rule.
Earnings text on a conviction alert is a display line, not a filter.

## How a cell was judged

R is P/L divided by planned risk (entry-to-stop times opening shares: 1 for conviction, 3 for swing).
A swing partial is one trade. Closed mean R uses only names the book's own exit has flattened.
The conviction exit closes a loser at max pain or at the 60-day 'never worked' cut.
A name that stays above that original cut is still open, so the closed-trade win rate cannot show those gains.
Marked mean R gives every entry one number: the closed R, or the last mark if it is still open.
The delta, the 95% block-bootstrap interval, and the helpful / harmful reading use marked mean R.
Win rate in the table is the closed-trade win rate. Marked win rate counts an open gain as a win.
Median hold is calendar days for closed trades only. Max drawdown marks every open name every session,
and the running peak starts at 0.
The interval is a circular block bootstrap of mean(variant) minus mean(baseline), block length about sqrt(n),
2000 draws, seed 20261130.
A difference with fewer than 30 entries on either side is thin and is not called helpful or harmful.
On a removal, helpful means the book without that gate has a lower marked mean and the interval sits entirely below zero.
Harmful means the book without that gate has a higher marked mean and the interval sits entirely above zero.
On a leave-one-in row the same words are about the gate versus the bare book: helpful means adding it back raised marked mean R.
Anything else, including an interval that crosses zero, is unclear.

## Findings

Conviction: 2024 closed, 381 still open, closed win rate 0.0%, closed mean R -1.093, marked mean R 12.613, median marked R -1.065.
Removal rows whose marked-mean interval excludes zero: no_max_pain_exit (harmful)
Gates that do not change the trade list: no_parabolic_breakdown

Swing: 1082 closed, 4 still open, closed win rate 47.0%, closed mean R 0.072, marked mean R 0.073, median marked R -0.091.
Removal rows whose marked-mean interval excludes zero: no_time_stop (harmful)
Gates that do not change the trade list: no_min_bars, no_above_sma, no_tight_base, no_base_max_days

A marked mean far above the median is a few large open marks, not the typical entry. Conviction's closed win rate stays at zero because a winner is not closed until it falls back through the original max-pain cut.

## Conviction book

Gates removed, one at a time:

- `min_bars` (entry): At least 252 daily sessions before a label is computed.
- `price_floor` (entry): Signal close at least $3.
- `liquidity` (entry): 50-session average dollar volume, including the signal day, at least $5M.
- `parabolic_breakdown` (entry): Hard reject after a 100% run into the 52-week closing high, about 38% under that high, a -25% month, and a close under the 50-day.
- `setup_breakout` (entry): Breakout-at-the-highs branch. First match in the locked order.
- `setup_running` (entry): Already-running branch. With the story gate on, these charts still occupy a round-robin slot and do not enter.
- `setup_pullback` (entry): Leader-pullback branch.
- `setup_turn` (entry): Turn-off-the-lows branch.
- `running_story` (entry): Running charts are not paper entries unless the story file has an explicit line. The historical study has no story file, so the full book never enters this branch.
- `trend_sma` (entry): The 50-day and 200-day side-of-average checks inside each setup. The parabolic reject still uses the 50-day.
- `name_cap` (selection): At most 5 new names a session, round robin by archetype, then dollar volume.
- `cut_cooldown` (selection): No re-entry for 30 calendar days after a paper cut.
- `max_pain_exit` (exit): Exit when the close is through the archetype max-pain cut from the first buy.
- `never_worked_exit` (exit): Exit after 60 calendar days if the best close never reached +8% and the position is red.

| Variant | Closed | Open | Thin | Closed win | Closed mean R | Marked mean R | Avg closed return | Median hold | Max DD $ | Max DD R | Delta marked R | 95% CI | Reading |
|---|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| full | 2024 | 381 | no | 0.0% | -1.093 | 12.613 | -15.1% | 62.0 | 16861 | 7119.62 | — | — | baseline |
| no_min_bars | 2028 | 386 | no | 0.0% | -1.093 | 13.028 | -15.1% | 62.0 | 16998 | 7255.19 | 0.415 | [-15.398, 16.453] | unclear |
| no_price_floor | 2010 | 382 | no | 0.0% | -1.096 | 30.358 | -15.1% | 62.0 | 16249 | 13864.92 | 17.745 | [-11.608, 61.552] | unclear |
| no_liquidity | 2407 | 447 | no | 0.0% | -1.105 | 16.044 | -15.2% | 62.0 | 18253 | 10874.49 | 3.430 | [-13.577, 22.635] | unclear |
| no_parabolic_breakdown | 2024 | 381 | no | 0.0% | -1.093 | 12.613 | -15.1% | 62.0 | 16861 | 7119.62 | 0.000 | [-15.483, 15.806] | unclear |
| no_setup_breakout | 1905 | 395 | no | 0.0% | -1.077 | 12.215 | -16.1% | 62.0 | 15113 | 6333.36 | -0.398 | [-15.520, 16.079] | unclear |
| no_setup_running | 2167 | 402 | no | 0.0% | -1.091 | 12.265 | -14.9% | 62.0 | 17452 | 7812.94 | -0.348 | [-16.420, 16.446] | unclear |
| no_setup_pullback | 1382 | 220 | no | 0.0% | -1.146 | 11.282 | -14.0% | 62.0 | 11782 | 4317.16 | -1.332 | [-17.509, 16.068] | unclear |
| no_setup_turn | 2002 | 373 | no | 0.0% | -1.091 | 12.331 | -15.0% | 62.0 | 16848 | 7155.61 | -0.282 | [-16.118, 15.545] | unclear |
| no_running_story | 2032 | 429 | no | 0.0% | -1.052 | 12.397 | -16.1% | 63.0 | 18035 | 7057.97 | -0.216 | [-15.915, 16.106] | unclear |
| no_trend_sma | 2437 | 431 | no | 0.0% | -1.117 | 11.997 | -15.7% | 61.0 | 15745 | 8498.42 | -0.616 | [-16.591, 14.572] | unclear |
| no_name_cap | 3394 | 833 | no | 0.0% | -1.071 | 11.445 | -14.8% | 63.0 | 27057 | 11079.39 | -1.169 | [-16.507, 13.121] | unclear |
| no_cut_cooldown | 2107 | 395 | no | 0.0% | -1.093 | 12.975 | -15.2% | 62.0 | 17653 | 7705.87 | 0.362 | [-15.987, 18.010] | unclear |
| no_max_pain_exit | 413 | 783 | no | 0.0% | -1.057 | 46.142 | -14.4% | 61.0 | 24595 | 12127.76 | 33.528 | [10.921, 57.641] | harmful |
| no_never_worked_exit | 1941 | 400 | no | 0.0% | -1.200 | 13.797 | -16.5% | 85.0 | 17290 | 7329.04 | 1.183 | [-15.589, 17.760] | unclear |

Full-book median marked R is -1.065. Median closed R is -1.096. A mean far from the median is a few large marks, not a typical trade.

Full book by entry year, marked R, not a tuned split:

- 2000-2009: n=811, mean R=19.470, win rate=12.9%
- 2010-2019: n=671, mean R=13.039, win rate=17.4%
- 2020-2029: n=627, mean R=2.604, win rate=21.7%

## Swing book

Gates removed, one at a time:

- `min_bars` (entry): At least 252 daily sessions, and a bar on the Friday pass date.
- `price_floor` (entry): Signal close at least $3.
- `liquidity` (entry): Average dollar volume of the 50 sessions before the signal day at least $5M.
- `sector_map` (entry): The name must map to a sector ETF. Unmapped names are skipped.
- `sector_strength` (entry): That ETF must be scored and sit in the top 3 by the average of its 63-day and 126-day returns.
- `near_high` (entry): Close within 5% of the 252-session high.
- `above_sma` (entry): Close strictly above the 50-day and the 200-day average.
- `sma_rising` (entry): Both averages strictly higher than they were 20 sessions earlier.
- `tight_base` (entry): Some 15- to 40-session window before the signal has a range of 15% or less.
- `above_base` (entry): Signal close strictly above that base high.
- `volume_multiple` (entry): Signal volume at least 1.5 times the prior 50-session average.
- `base_min_days` (entry): Base window at least 15 sessions. Removing it allows a 5-session window.
- `base_max_days` (entry): Base window at most 40 sessions. Removing it allows an 80-session window.
- `stop_max` (entry): Skip the name when the base-low stop is more than 10% under the close.
- `stop_min` (entry): If the base-low stop is tighter than 7%, lift it to a 7% floor.
- `name_cap` (selection): At most 3 new names each Friday.
- `partial_2r` (exit): Sell 1 of 3 shares at +2R. The 21-day trail arms only after that partial.
- `sma21_trail` (exit): After the partial, exit the rest on a close under the 21-day average.
- `time_stop` (exit): Before a partial, exit after 56 calendar days if no close reached +1R.

| Variant | Closed | Open | Thin | Closed win | Closed mean R | Marked mean R | Avg closed return | Median hold | Max DD $ | Max DD R | Delta marked R | 95% CI | Reading |
|---|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| full | 1082 | 4 | no | 47.0% | 0.072 | 0.073 | 0.6% | 56.0 | 3483 | 61.03 | — | — | baseline |
| no_min_bars | 1082 | 4 | no | 47.0% | 0.072 | 0.073 | 0.6% | 56.0 | 3483 | 61.03 | 0.000 | [-0.163, 0.181] | unclear |
| no_price_floor | 1084 | 4 | no | 47.1% | 0.075 | 0.076 | 0.6% | 56.0 | 3483 | 61.03 | 0.003 | [-0.163, 0.183] | unclear |
| no_liquidity | 1284 | 4 | no | 48.8% | 0.166 | 0.167 | 1.3% | 56.0 | 3482 | 45.33 | 0.094 | [-0.074, 0.267] | unclear |
| no_sector_map | 2189 | 9 | no | 50.7% | 0.201 | 0.201 | 1.5% | 56.0 | 2832 | 67.76 | 0.128 | [-0.047, 0.300] | unclear |
| no_sector_strength | 1926 | 9 | no | 49.9% | 0.160 | 0.160 | 1.2% | 56.0 | 2832 | 67.76 | 0.087 | [-0.082, 0.254] | unclear |
| no_near_high | 1159 | 4 | no | 46.7% | 0.078 | 0.079 | 0.6% | 56.0 | 3526 | 67.20 | 0.006 | [-0.157, 0.181] | unclear |
| no_above_sma | 1082 | 4 | no | 47.0% | 0.072 | 0.073 | 0.6% | 56.0 | 3483 | 61.03 | -0.000 | [-0.163, 0.181] | unclear |
| no_sma_rising | 1186 | 4 | no | 46.7% | 0.064 | 0.065 | 0.5% | 56.0 | 3805 | 60.50 | -0.008 | [-0.165, 0.161] | unclear |
| no_tight_base | 1082 | 4 | no | 47.0% | 0.072 | 0.073 | 0.6% | 56.0 | 3483 | 61.03 | 0.000 | [-0.163, 0.181] | unclear |
| no_above_base | 2390 | 16 | no | 47.9% | 0.173 | 0.176 | 1.2% | 56.0 | 2796 | 80.97 | 0.102 | [-0.067, 0.261] | unclear |
| no_volume_multiple | 2437 | 15 | no | 50.2% | 0.198 | 0.198 | 1.4% | 56.0 | 4783 | 79.52 | 0.125 | [-0.042, 0.287] | unclear |
| no_base_min_days | 1802 | 5 | no | 45.8% | 0.151 | 0.152 | 1.1% | 56.0 | 3828 | 65.30 | 0.079 | [-0.099, 0.250] | unclear |
| no_base_max_days | 1082 | 4 | no | 47.0% | 0.072 | 0.073 | 0.6% | 56.0 | 3483 | 61.03 | 0.000 | [-0.163, 0.181] | unclear |
| no_stop_max | 1705 | 7 | no | 48.4% | 0.131 | 0.133 | 1.5% | 56.0 | 3990 | 72.26 | 0.060 | [-0.100, 0.208] | unclear |
| no_stop_min | 1087 | 3 | no | 45.8% | 0.072 | 0.074 | 0.5% | 56.0 | 3419 | 53.42 | 0.001 | [-0.182, 0.182] | unclear |
| no_name_cap | 1586 | 4 | no | 47.5% | 0.096 | 0.097 | 0.7% | 56.0 | 3538 | 66.39 | 0.023 | [-0.136, 0.183] | unclear |
| no_partial_2r | 914 | 105 | no | 28.7% | -0.599 | 6.231 | -4.6% | 56.0 | 15576 | 1698.57 | 6.157 | [-0.305, 15.209] | unclear |
| no_sma21_trail | 914 | 105 | no | 30.9% | -0.451 | 4.182 | -3.5% | 56.0 | 10884 | 1140.47 | 4.109 | [-0.259, 10.193] | unclear |
| no_time_stop | 1058 | 6 | no | 47.3% | 0.368 | 0.371 | 2.9% | 102.0 | 4206 | 93.29 | 0.297 | [0.056, 0.551] | harmful |

Full-book median marked R is -0.091. Median closed R is -0.095. A mean far from the median is a few large marks, not a typical trade.

Full book by entry year, marked R, not a tuned split:

- 2000-2009: n=232, mean R=-0.022, win rate=42.7%
- 2010-2019: n=632, mean R=0.146, win rate=51.1%
- 2020-2029: n=219, mean R=-0.034, win rate=40.6%

## Pairs and leave-one-in

The two or three gates whose removal moved marked mean R the most, among samples of at least 30 entries, are checked in pairs (versus the full book) and one at a time on a bare book (versus that bare book).
The bare book turns the discretionary entry gates off and leaves the setup branches, the exits, and the 252-bar floor on.
A leave-one-in setup keeps only that branch.

### Conviction

Gates: max_pain_exit, price_floor, liquidity

| Variant | Closed | Open | Thin | Closed win | Closed mean R | Marked mean R | Avg closed return | Median hold | Max DD $ | Max DD R | Delta marked R | 95% CI | Reading |
|---|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| bare | 4281 | 1279 | no | 0.0% | -1.129 | 75.028 | -17.1% | 60.0 | 35833 | 111333.05 | — | — | baseline |
| no_max_pain_exit_and_price_floor | 411 | 773 | no | 0.0% | -1.047 | 89.975 | -14.3% | 61.0 | 23863 | 23951.03 | 77.361 | [28.180, 137.643] | harmful |
| no_max_pain_exit_and_liquidity | 497 | 869 | no | 0.0% | -0.979 | 61.232 | -13.3% | 61.0 | 26531 | 18622.71 | 48.619 | [22.298, 75.898] | harmful |
| no_price_floor_and_liquidity | 2346 | 471 | no | 0.0% | -1.113 | 46.501 | -15.3% | 62.0 | 18359 | 27988.80 | 33.887 | [-5.411, 87.156] | unclear |
| only_price_floor | 4370 | 1250 | no | 0.0% | -1.108 | 22.598 | -17.0% | 61.0 | 35713 | 29635.36 | -52.430 | [-117.372, -0.324] | harmful |
| only_liquidity | 3880 | 1151 | no | 0.0% | -1.094 | 27.579 | -16.6% | 61.0 | 33437 | 30024.70 | -47.449 | [-117.678, 9.867] | unclear |

### Swing

Gates: partial_2r, sma21_trail, time_stop

| Variant | Closed | Open | Thin | Closed win | Closed mean R | Marked mean R | Avg closed return | Median hold | Max DD $ | Max DD R | Delta marked R | 95% CI | Reading |
|---|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| bare | 369109 | 1245 | no | 44.0% | 0.567 | 0.569 | 1.4% | 14.0 | 89581 | 21848.16 | — | — | baseline |
| no_partial_2r_and_sma21_trail | 914 | 105 | no | 28.7% | -0.599 | 6.231 | -4.6% | 56.0 | 15576 | 1698.57 | 6.157 | [-0.305, 15.209] | unclear |
| no_partial_2r_and_time_stop | 714 | 205 | no | 0.0% | -1.252 | 14.106 | -9.8% | 95.0 | 32935 | 3483.95 | 14.032 | [3.689, 26.750] | harmful |
| no_sma21_trail_and_time_stop | 714 | 205 | no | 5.0% | -0.867 | 9.539 | -6.8% | 95.0 | 22552 | 2331.79 | 9.466 | [2.529, 18.025] | harmful |

## Bias that remains

- The universe is the current S&P 500, 400, and 600 from Wikipedia on the day the cache was built. Names that left the index, were acquired, or went to zero are absent. That is survivorship bias, and it tilts both books toward companies that lasted.
- schwab_skill/data/sp1500_membership.csv is absent, so tickers_as_of returns None and every current name is eligible on every date it has bars.
- Sector ETFs are today's GICS sector for each current constituent, not the sector on the signal date. XLRE and XLC do not exist for the whole sample, so those sectors cannot rank in the top 3 before they have a 63- or 126-day return.
- Bars are split- and dividend-adjusted. A session with no print is skipped. The live conviction job can reread the prior close on a later as-of date; this replay does not.
- There is no operator story file, so the full conviction book never enters an 'already running' chart. Those charts can still take a round-robin slot.
- Removing the swing +2R partial also leaves the 21-day trail unarmed, because the live rule trails only after the partial.
- Closed-trade expectancy ignores positions still open on the last session. A gate that delays exits can look better or worse only because fewer trades have closed.
- Symbols with no cached bars: VYLR, ACA, BLFS, DV, HLX, HZO, INDV, LXP, PCRX, QRVO, RAMP.

## What this does not change

signal_edge_ledger.json says plugin_live is regime_v2_only as of 2026-10-08. This replay is not a promotion. No ledger row was signed, and neither paper book is a measured row in phase1_progress_signal_gate.json.
