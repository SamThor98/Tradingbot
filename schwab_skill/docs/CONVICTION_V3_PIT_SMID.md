# Conviction v3 on a survivorship-free S&P 400/600 universe

Research replay only. No orders, no change to the locked rule file, no tuning. Entry is the locked v3 spec (`SEARCH_ORDER[0]` in `run_conviction_entry_search.py`), exit is conviction v2 (sell a third at +2R, trail the rest under the 50-day). Same engine, sizing envelope, $10M dollar-volume floor, next-open fills and 15 bps per side as PR #103.

Universe: EODHD point-in-time S&P 400 and S&P 600 membership (history starts 2012-04), delisted names included. A name can enter only on dates it was an index member. A held name whose bars stop is closed at its last close (`close_on_last_bar`).

Windows: development entries 2012-04-01 to 2019-12-31 (open names liquidated at that close); holdout entries 2020-01-01 to the last bar (2026-12-09).

Pass bar (PR #102/#103): expectancy ≥ 0.3R, profit factor ≥ 1.4, ≥ 100 closed trades, 2x-slippage expectancy not negative.

## Results

| Universe | Window | Trades | Avg R | PF | Top-5 share of net R | Max DD (R) | Trades in later-delisted names | 2x slip R | Numeric pass |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| S&P 400+600 PIT (main) | 2012-04–2019 | 116 | -0.052 | 0.920 | n/a (net R ≤ 0) | 19.3 | 48 | -0.058 | no |
| S&P 400+600 PIT (main) | 2020–2026 | 137 | 0.203 | 1.212 | 117.9% | 29.7 | 22 | 0.174 | no |
| S&P 400+600, SIC sectors for all | 2012-04–2019 | 119 | -0.057 | 0.917 | n/a (net R ≤ 0) | 22.5 | 50 | -0.064 | no |
| S&P 400+600, SIC sectors for all | 2020–2026 | 142 | -0.032 | 0.892 | n/a (net R ≤ 0) | 39.0 | 20 | 0.002 | no |
| S&P 400+600, price-jump names dropped | 2012-04–2019 | 114 | -0.046 | 0.945 | n/a (net R ≤ 0) | 18.6 | 42 | -0.026 | no |
| S&P 400+600, price-jump names dropped | 2020–2026 | 137 | 0.203 | 1.212 | 117.9% | 29.7 | 22 | 0.132 | no |
| S&P 500 PIT with delisted (EODHD) | 2012-04–2019 | 30 | 0.696 | 2.372 | 71.4% | 7.6 | 4 | 0.673 | no |
| S&P 500 PIT with delisted (EODHD) | 2020–2026 | 97 | 0.178 | 1.263 | 128.1% | 15.6 | 9 | 0.163 | no |
| S&P 1500 PIT with delisted | 2012-04–2019 | 114 | 0.142 | 1.198 | 144.7% | 19.1 | 39 | 0.129 | no |
| S&P 1500 PIT with delisted | 2020–2026 | 152 | 0.013 | 0.952 | 1564.3% | 37.7 | 18 | -0.030 | no |
| Old: S&P 500 survivors (Yahoo, PR #103) | 2004–2019 | 29 | 0.781 | 2.663 | 65.9% | 8.1 | n/a | 0.762 | no |
| Old: S&P 500 survivors (Yahoo, PR #103) | 2012-04–2019 | 23 | 1.027 | 3.707 | 63.0% | 4.0 | n/a | 1.002 | no |
| Old: S&P 500 survivors (Yahoo, PR #103) | 2020–2026 | 90 | 0.249 | 1.339 | 115.4% | 15.2 | n/a | 0.166 | no |

Max DD (R) is the peak-to-trough of cumulative closed-trade R in exit-date order. The old run reproduces PR #103 on this host (development 29 trades, 0.781R; holdout 90 trades, 0.249R; the holdout differs from 0.250R in the third decimal because Yahoo bars were refreshed).

## Entry funnel, main run

- development: chart candidates 8286, failed extension 1965, failed sector 3966 (of which no sector mapping 288), **dropped for missing fundamentals 1084**, failed revenue/dilution 878, passed 393. Exits: {'gap_stop': 65, 'delisted_last_close': 2, 'trailed_out': 34, 'max_pain': 7, 'liquidate_at_end': 8}.
- holdout: chart candidates 27816, failed extension 7098, failed sector 14037 (of which no sector mapping 310), **dropped for missing fundamentals 1815**, failed revenue/dilution 2875, passed 1991. Exits: {'max_pain': 12, 'gap_stop': 70, 'trailed_out': 48, 'delisted_last_close': 2, 'liquidate_at_end': 5}.

Fundamentals: 2160 priced 400/600 tickers, 2081 matched to an SEC CIK, 2044 with a usable filed-date state, 116 with none. A candidate with no state on the signal date is rejected and counted as missing, never passed.

## Data notes

- Prices: EODHD raw OHLC rescaled by split events derived from EODHD's own adjusted close (split-adjusted, not dividend-adjusted, like the Yahoo basis); EODHD volume is already split-adjusted. Single-bar >3x prints that revert the next bar were dropped.
- Excluded: every S&P 400/600 spell in EODHD's coverage-gap and ticker-reuse lists (77 spells), plus spells where EODHD's bars belong to a later company that reused the ticker. Delisted names' bars are trimmed 12 months after their last index exit.
- CIKs: SEC symbol plus name check, else exact normalized name match (current and former SEC names) with filing-period overlap. Ambiguous matches are left unmatched.
- Sector: today's GICS (Wikipedia lists) for current members; SEC SIC mapped to the sector SPDR for everyone else. SIC agrees with GICS on about 81% of current names. A SIC-only run is shown above.
- Benchmarks and sector SPDRs are the Yahoo cache used by PR #103, cut at the stock data's last bar.

DEPLOY_READY stays false: the sector map is not point-in-time and nothing here promotes a strategy.
