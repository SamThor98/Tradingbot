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

## Known limits

- Universe is the S&P 1500, not all US stocks. Many O'Neil/Minervini leaders are smaller or
  newer names outside the index; this test cannot see them.
- Sector map is not point-in-time. Institutional sponsorship (O'Neil's I) has no data and is not used.
- Derived Q4 EPS is approximate when the share count moved during the year.
