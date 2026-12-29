# Three minds: Weinstein + Minervini + O'Neil on the point-in-time S&P 1500 (research only)

No orders, no broker calls, no Discord. Rules were written and committed before any
development or holdout score was produced. Code: `research/three_minds.py`,
`research/sec_eps_book.py`, `scripts/run_three_minds.py`. Numbers: `research/out/three_minds.json`.

## Data

- Universe: EODHD point-in-time S&P 500/400/600 membership (`data/eodhd/compact/membership_sp1500.csv`),
  delisted names included. A name can only signal on a day it was an index member.
- Prices: EODHD split-adjusted, not dividend-adjusted. Benchmarks and sector SPDRs from `eod_extra`.
- Earnings: SEC companyfacts bulk archive. A value counts only from its filing date; a restatement
  replaces it only from its own filing date. Fiscal Q4 EPS is the full year minus the 9-month
  year-to-date value (or minus the three reported quarters).
- Sector: today's GICS for current members, SEC SIC mapped to a sector SPDR for everyone else.
  Industry groups: equal-weight point-in-time SIC indices (same builder as stage2 v2).

## Locked rules (main book `three_minds`)

| Source | Rule |
|---|---|
| Liquidity | close >= $10, prior-50-session dollar volume >= $10M, >= 252 bars |
| O'Neil M / Weinstein market | SPY above its 150-day average, and that average above its value 20 sessions earlier |
| Weinstein Stage 2 | close above the 150-day average, which is above its value 20 sessions earlier |
| Minervini trend template | close > 150 and 200-day; 150 > 200; 200-day above its value 21 sessions earlier; 50 > 150 and 200; close > 50; close >= 1.30 x 52-week low; close >= 0.75 x 52-week high |
| O'Neil L / Minervini RS | RS rank >= 80 (weighted 12-month return, 40% latest quarter, percentile among that day's members) |
| Weinstein group | sector SPDR in Stage 2, or SIC industry group in Stage 2 |
| Base (O'Neil) | prior 50 sessions, high-to-low depth <= 35% |
| VCP (Minervini) | last 15 sessions' depth <= 12% and <= half the base depth; mean volume of the last 10 sessions below the prior-50 average; pivot = high of the last 15 sessions, >= 95% of the base high |
| Trigger (O'Neil N, S) | close above the pivot, no more than 5% above it, volume >= 1.5x the prior-50 average, close in the upper half of the day's range |
| Earnings (O'Neil C, A) | latest-quarter EPS > 0 and up >= 25% on the year-ago quarter (a loss turning to a profit counts); trailing-four-quarter EPS > 0 and above the trailing four a year earlier; quarter no older than 200 days |
| Stop | tighter of 8% under the signal close and 0.5% under the tight-area low |
| Exit | a third at +2R, the rest trailed under the 50-day; initial stop until the partial |
| Engine | fill at the next open; a stop gapped through fills at the open; 15 bps per side (stress 30); 0.75% risk per trade; 6% heat cap; at most 5 new names a day, highest RS first; engine SPY/QQQ/VIX kill switch on for every book |

## Declared comparison books (reported, not chosen from)

| Book | Change from main |
|---|---|
| `three_minds_no_fundamentals` | no C/A earnings rule |
| `weinstein_only` | market + Stage 2 + group + 50-session base breakout on volume; no template, RS, VCP or earnings |
| `minervini_only` | template with RS >= 70 + VCP + trigger; no market filter, Stage 2 slope rule, group or earnings |
| `oneil_only` | M + C/A + L (RS >= 80) + base breakout within 5% of the base high on volume; no Stage 2, template, group or VCP |

## Windows and pass bar

Development entries 2012-04-01 to 2019-12-31 (open names liquidated at that close); holdout
entries 2020-01-01 to the last bar. Pass (both windows): average R >= 0.3, profit factor >= 1.4,
>= 100 closed trades, average R at 2x slippage not negative.

## Locked results (2026-12-21, `research/out/three_minds.json`)

2,727 point-in-time tickers (831 later delisted); 2,595 with filed-date EPS history.
Average R and profit factor at 15 bps; "2x slip" is average R at 30 bps.

| Book | Window | Trades | Avg R | PF | Net R | 2x slip | Max DD | Pass |
|---|---|---|---|---|---|---|---|---|
| `three_minds` | development | 125 | 0.207 | 1.26 | 25.9 | 0.181 | 11.4% | no |
| `three_minds` | holdout | 121 | 0.229 | 1.33 | 27.8 | 0.149 | 16.9% | no |
| `three_minds_no_fundamentals` | development | 165 | 0.164 | 1.25 | 27.1 | 0.094 | 12.7% | no |
| `three_minds_no_fundamentals` | holdout | 171 | -0.008 | 0.96 | -1.4 | -0.184 | 26.3% | no |
| `weinstein_only` | development | 147 | 0.124 | 1.22 | 18.2 | 0.395 | 10.7% | no |
| `weinstein_only` | holdout | 198 | 0.110 | 1.11 | 21.7 | 0.186 | 10.1% | no |
| `minervini_only` | development | 180 | 0.022 | 1.05 | 4.0 | 0.045 | 17.5% | no |
| `minervini_only` | holdout | 187 | -0.374 | 0.52 | -70.0 | -0.265 | 43.6% | no |
| `oneil_only` | development | 161 | 0.141 | 1.18 | 22.6 | 0.162 | 8.6% | no |
| `oneil_only` | holdout | 187 | 0.048 | 1.09 | 9.0 | -0.009 | 12.1% | no |

Nothing clears the bar. What the measurement says:

- The combination is the best book in both windows and the only one positive in every
  window by a margin; each single method is weaker, and the pieces are not interchangeable.
- The earnings rule (O'Neil C/A) is what holds the combination up out of sample:
  removing it takes the holdout from +0.229R to -0.008R.
- Minervini's template + VCP without a market or Stage 2 filter loses badly in 2020+
  (-70R). The market and stage filters are doing real work.
- Main book exits: about half leave at the initial stop (`gap_stop` = the next open was at
  or under the stop after a close under it), a third trail out under the 50-day.
- Year by year (development 2012-2019): +0.39, +1.06, +0.27, -0.64, +1.10, -0.32, +0.16, -0.60.
  Holdout 2020-2026: -0.70, -0.04, (no 2022 entries: the bear market failed the filters), +0.62, +0.10, +0.58, +1.17.
  Edge is lumpy and regime-dependent, as expected for breakout trend-following.
- Concentration: in development the top 5 trades are 125% of net R (UTHR +9.5R, JAH +7.4R,
  CNC +6.8R, IRBT +4.6R, FCN +4.2R); in the holdout 96% (EME +6.8R, BTSG, PGTI, AXON, NVDA).
- Trades taken are well under signals (296 signals, 125 trades in development): the 6% heat
  cap with an 82-day median hold (64 in the holdout) binds.
- An EPS filing dated on the signal day counts for that signal; the fill is the next open.

## Development-only search and the single holdout score

Grid and selection rule were committed (`scripts/run_three_minds_search.py`, commit 0ab7dc7)
before any search score; the selection was committed (581f5fb) before the holdout was run.
All 26 configs: `research/out/three_minds_search.json`.

- Exits (locked entry, development): selling a third at +3R beat +2R in every pairing; trailing
  under the 20-day beat the 50-day and the 3xATR chandelier; the 42-day time stop always
  lowered average R. Best: +3R / 20-day, 123 trades, 0.442R, PF 1.45.
- Entries (with that exit, development): every 6% max-stop variant failed (-0.21R to +0.11R).
  The 8% stop is load-bearing. RS 70 and 80 were close (0.482R / 0.442R at 1.5x volume);
  RS 90 thinned and weakened the book.
- Heat 10% took 179 trades at 0.373R; 6% kept 0.482R.

Selected (development): RS >= 70, 8% max stop, 1.5x volume, a third at +3R, trail under the
20-day, 6% heat. 117 trades, 0.482R, PF 1.57, 2x slip 0.335R. Passed the development bar.

Holdout, scored once: 120 trades, **0.152R, PF 1.16**, net 18.3R, 2x slip 0.227R, max DD 37.5R
(26.0%), top 5 = 173% of net R. Fails (`expectancy_below_0.3R`, `profit_factor_below_1.4`).
By year: 2020 -0.75, 2021 -0.54, 2022 (1 trade) -1.04, 2023 +0.69, 2024 +0.29, 2025 +0.84, 2026 +0.56.
The search overfit the development window: the locked book held up better out of sample
(0.229R vs 0.152R). The 2x-slippage run beating the base run is path dependence (different
fills change which signals fit under the heat cap), another sign the edge is thin.

## Verdict

No three-minds variant passes. The locked combination has a small positive edge that
showed up in both windows (about +0.2R per trade, PF about 1.3, positive at 2x slippage),
and it beats each method alone. At 0.75% risk and about 17 trades a year that is about
3% a year before costs of capital: not a deployable edge on the S&P 1500. The holdout is
now spent; further tuning on 2020+ data would be curve fitting.

## All-US results (2026-12-21, `research/out/three_minds_us_all.json`)

Same five books, unchanged. Data rebuilt locally from EODHD (`scripts/eodhd_us_all/rebuild_local.py`):
22,596 listed common-stock candidates, 17,543 with bars from 2009, 16,129 after dropping duplicate
price histories, 14,476 after dropping same-CIK overlaps. 6,263 names ever pass the entry liquidity
rule. Delisted CIK match is incomplete (about 47% of delisted names), so the earnings rule cannot
see every delisted company. 28 liquidating-distribution events were excluded.

| Book | Window | Trades | Avg R | PF | Net R | 2x slip | Max DD | Pass |
|---|---|---|---|---|---|---|---|---|
| `three_minds` | development | 125 | 0.400 | 1.56 | 50.0 | 0.350 | 12.6% | yes |
| `three_minds` | holdout | 122 | 0.235 | 1.29 | 28.7 | 0.156 | 23.1% | no |
| `three_minds_no_fundamentals` | development | 170 | 0.170 | 1.33 | 29.0 | 0.129 | 12.3% | no |
| `three_minds_no_fundamentals` | holdout | 188 | 0.189 | 1.22 | 35.4 | 0.092 | 18.4% | no |
| `weinstein_only` | development | 196 | 0.019 | 1.01 | 3.8 | 0.087 | 12.2% | no |
| `weinstein_only` | holdout | 244 | 0.125 | 1.05 | 30.5 | 0.076 | 20.7% | no |
| `minervini_only` | development | 196 | 0.216 | 1.36 | 42.4 | 0.137 | 12.6% | no |
| `minervini_only` | holdout | 205 | -0.013 | 0.95 | -2.7 | -0.053 | 28.5% | no |
| `oneil_only` | development | 168 | 0.313 | 1.44 | 52.6 | 0.347 | 7.8% | yes |
| `oneil_only` | holdout | 208 | -0.175 | 0.78 | -36.4 | -0.163 | 27.0% | no |

Outside the point-in-time S&P 1500, the combined book made 42 trades at +0.736R in development
and 21 trades at -0.171R in the holdout. No book passes both windows. The combined book is still
the only one positive in both windows, and the holdout miss is the same shape as the S&P 1500
test: about +0.23R, profit factor about 1.3, below the 0.3R / 1.4 bar.

Combined-book years, development: 2012 +0.98, 2013 +0.78, 2014 +0.52, 2015 -0.11, 2016 +0.42,
2017 +0.32, 2018 -0.14, 2019 -0.34. Holdout: 2020 -0.45, 2021 -0.38, 2023 +0.20, 2024 -0.19,
2025 +1.58, 2026 +0.89. Holdout top five (WDC +16.3R, EME, BTSG, PGTI, AXON) are 134% of net R.

## Forward paper

The locked book, not the development-search pick, is tracked from 2026-12-21.
`scripts/update_us_all_session.py` appends completed sessions. `scripts/run_three_minds_paper.py`
writes `research/out/three_minds_paper.json`. The dashboard panel is `#threeMindsPaperSection`.
No orders.

## Known limits

- The all-US rebuild matches delisted tickers to SEC companies by name, and only about half of
  delisted names matched. Names without a CIK cannot pass the earnings rule.
- Sector map is not point-in-time. Institutional sponsorship (O'Neil's I) has no data and is not used.
- Derived Q4 EPS is approximate when the share count moved during the year.
