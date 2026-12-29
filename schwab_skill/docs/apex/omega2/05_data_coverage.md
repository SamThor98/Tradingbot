# 05 — Historical data completeness

Date: 2026-12-28. Machine-readable output: `validation_artifacts/omega2/data_coverage.json`.

## Status

**Partially resolved.** `validate_data_integrity` now runs on real inputs and passes. Sharadar data fills most membership-price gaps from 2016-12-28 onward, but only in a sidecar store that no backtest reads yet. History before 2009 and the full-history gaps remain external blockers.

The largest exposure is in `backtest.py`. Its configured cache holds 132 tickers, and Schwab returned no bars for any of 40 sampled delisted members. On that basis, the default S&P 1500 replay is estimated to see 80.7% of member-sessions since 2016-12-28.

## Evidence

Commands run from `schwab_skill/`:

- `python scripts/report_data_coverage.py --recover-pm --probe-schwab --recover-sharadar --no-report`
- `python scripts/report_data_coverage.py --recover-pm --topup-sharadar --no-report`
- `python scripts/validate_data_integrity.py --start-date 2025-12-28 --end-date 2026-12-28 --output-prefix data_integrity_omega2 --allow-skip`
- `python scripts/report_data_coverage.py`

Artifacts:

- `validation_artifacts/omega2/data_coverage.json`
- `validation_artifacts/data_integrity_omega2_20261228T222032Z.json`
- `validation_artifacts/omega2/data_integrity_inputs/` (universe, Polymarket snapshots, manifest)
- `validation_artifacts/omega2/recovered/sharadar/` (security master, S&P 500 events, corporate actions, fundamentals, prices, us_all tail)
- `validation_artifacts/omega2/recovered/schwab_delisted_probe.json`

Coverage is measured in member-sessions: trading sessions on which a security belongs to the index. A spell counts as fully covered at 98% or more of its sessions. Each spell uses the single best local series; series are not spliced.

## Data integrity gate

The only local PM file, `experiments/pm_historical_snapshots_seeded_from_provider.json`, contains 14,620 generated rows with `synth_` event ids. It was rejected. A replacement was built from public Polymarket data for the existing 20-ticker frozen universe.

| Check | Result | Threshold |
|---|---|---|
| History coverage | 20/20 (100%), all Schwab | 95% |
| PM coverage | 367/840 (43.69%) | 25% |
| Synthetic PM rows | 0 | 0 |
| Silent fallbacks | 0 | 0 |

Outcome: **passed**, exit 0, window 2025-10-30 to 2026-12-24.

This pass is narrow. The seven mega-cap technology names supply 287 of the 367 matches. The other twelve names outside JPM match on only 2 to 7 of 42 sampled sessions each. 351 matches are within 24 hours of the sample time. Equity prediction markets on Polymarket start around late 2025, so this gate says nothing about earlier eras.

Changes to `scripts/validate_data_integrity.py`:

- A skipped run now records `passed: false` and `status: "skipped"`. `--allow-skip` still exits 0 so `validate_all` stays non-fatal.
- When no inputs are given, the validator loads the recovered bundle. `--no-default-inputs` disables this.
- The implicit 365-day window from `validate_all` cannot hold the required 260 trading bars. For the recovered bundle, that implicit window is replaced by the bundle's 420-day window. Explicit inputs and configured dates keep their original behavior.
- Generated PM rows now fail the gate with `synthetic_pm_inputs`.

## Availability matrix

| Dataset | Local source | Measured coverage | State |
|---|---|---|---|
| S&P 500 PIT prices, 2015 onward | all local stores, exact ticker | 98.09% of 1,518,917 member-sessions | partial |
| S&P 500 PIT prices, 2000 onward | same | 66.14%; about 6–8% per year before 2009 | incomplete |
| S&P 1500 prices, 2015 onward | all local stores, exact ticker | 98.61% of 4,542,947 member-sessions | partial |
| S&P 1500 prices in `compact/eod` only | `data/eodhd/compact/eod` | 94.12% | partial |
| Configured backtest cache | `price_cache` (132 tickers, yfinance adjusted, ends 2026-11-17) | 6.81% of S&P 1500 member-sessions | sparse |
| us_all daily bars | `data/eodhd/us_all/compact` | 16,129 codes, 2009-01-01 to 2026-12-18 | partial and stale |
| Security identifiers | `ticker_map.parquet`, `cik_map.csv` | no permanent id or validity dates | partial |
| Corporate actions | inferred splits; dividend subset | no event tables | incomplete |
| Fundamentals | `data/sec/*.parquet` | SEC XBRL from 2009; weak for delisted names | partial |
| Russell 3000 membership | `membership_russell3000.csv` | forward-only from 2026-12-09 | no history |
| Sharadar recovery | sidecar under `validation_artifacts/omega2/recovered/sharadar` | 99.88% S&P 500 and 99.90% S&P 1500 from 2016-12-28 | recovered, not wired |

## Membership-period price coverage

The prior headline reproduces exactly: 551 of 737 ended S&P 500 tickers have an exact-name local file and 186 do not. 179 of those 186 spells ended before 2016-12-28. File presence overstates usability: since 2000, 178 S&P 500 spells have a file whose bars never overlap the membership period.

| Era | S&P 500 PIT, local | S&P 1500, local | S&P 1500, estimated `backtest.py` |
|---|---|---|---|
| late_bull 2015–2017 | 95.19% | 96.58% | 65.95% (2017 only) |
| volatility_chop 2018–2019 | 98.09% | 98.17% | 70.35% |
| crash_recovery 2020–2021 | 99.20% | 99.22% | 77.48% |
| bear_rates 2022–2023 | 99.33% | 99.69% | 83.93% |
| recent_current 2024– | 99.42% | 99.81% | 92.81% |

The `backtest.py` column is an estimate. It counts a spell as available when the cache has it or when the same security still trades under that ticker. The assumption rests on the Schwab probe, where 0 of 40 delisted members returned bars while an AAPL control over the same kind of window returned a full year.

- **Membership status.** S&P 500 ended spells are 93.55% covered against 99.27% for open spells. The 101 spells dropped at compact build time (`excluded_spells.csv`) are 13.47% covered locally.
- **Exit year.** S&P 500 spells ending in 2015–2019 are 68–83% covered; those ending from 2020 are mostly above 95%.
- **Market regime.** Coverage is nearly identical above and below SPY's 200-day average (98.08% vs 98.11% for S&P 500; 98.60% vs 98.67% for S&P 1500).
- **Index.** sp500 99.46%, sp600 98.32%, sp400 97.97% within the S&P 1500 file.
- **Warmup.** 366 S&P 1500 spells and 71 S&P 500 spells have fewer than 252 bars before their evaluation start.
- **Membership file quality.** 1,110 S&P 1500 spells have a blank start, 15 rows are inverted, and 67 of 136 weekly-check changes are dated by detection. Some blank-start spells such as RXO begin years before the security traded. The S&P 500 PIT file's latest exit is 2026-08-18.
- **Reconciliation.** On 2016-12-31, 502 of 505 Sharadar S&P 500 members match the PIT file and all 505 match the compact file.

## us_all coverage

| Stage | Active | Delisted |
|---|---|---|
| Candidates | 5,865 | 16,731 |
| Empty pull | 0 | 5,053 |
| Dropped in cleaning | 1 | 196 |
| Duplicate listing dropped | 24 | 1,193 |
| Built | 5,840 | 10,289 |

- Bars stop at 2026-12-18. `scripts/update_us_all_session.py` resumes after the last SPY bar in the ETF cache, which the nightly Schwab refresh has already advanced, so us_all is never caught up. `EODHD_API_KEY` is also absent.
- 1,729 codes lost 361,139 bars to the gap-cut rule, which keeps only the latest long segment.
- 3,156 codes still show a one-day move above 3x, and 653 codes look like warrants, units, rights, or preferreds.
- `build_summary.json` and `cik_map.csv` still list the 1,217 dropped duplicate codes.
- Mid-year breadth is close to or above the Sharadar common-stock count in every year from 2009, so the main us_all weakness is identity and fundamentals rather than raw price count.

## Identifiers, corporate actions, fundamentals

**Identifiers.** No local permanent security id exists. `ticker_map.parquet` has one undated row per code and an ISIN for 2,383 of 2,743. CIK coverage is 98.0% for active us_all codes and 46.1% for delisted ones. Several excluded spells carry the name of a later company that reused the ticker (EMC, MON, S, STI).

Comparing local and Sharadar daily returns found 2 disagreements in 336 checked S&P 500 spells and 28 in 1,993 S&P 1500 spells. Examples include COR before 2022 (dated ticker history points to CoreSite), WTW in 2018–2019 (Weight Watchers), and BBT (BB&T, now Truist). These need review before any merge.

**Corporate actions.** Splits are inferred only when raw and adjusted closes diverge by more than 25%. No split, dividend, merger, spin-off, or delisting table is stored locally. us_all dividends exist for 2,274 codes, 323 of them non-empty, and failed fetches were saved as empty lists. 61 compact codes retain 3x jumps.

**Fundamentals.** SEC facts carry filing dates and are usable point in time from 2009.

| Group | EPS known at spell start | Balance facts known at spell start |
|---|---|---|
| S&P 1500, not delisted | 87.93% | 92.58% |
| S&P 1500, delisted | 81.92% | 86.79% |
| S&P 1500, excluded at build | 11.25% | 16.25% |

In us_all, 52.35% of active codes and 16.96% of delisted codes have EPS facts in the cache.

## Survivorship assessment

Ended spells inside the Sharadar window were classified with Sharadar delisting and corporate-action records.

| Comparison | Group | Spells | Bankruptcy or regulatory delisting | Acquired or merged | Still listed |
|---|---|---|---|---|---|
| S&P 1500, all local stores | covered | 1,549 | 6.3% | 37.3% | 55.8% |
| S&P 1500, all local stores | omitted | 88 | 26.1% | 58.0% | 15.9% |
| S&P 1500, `compact/eod` | covered | 1,408 | 6.5% | 40.0% | 52.8% |
| S&P 1500, `compact/eod` | omitted | 229 | 12.7% | 28.4% | 59.0% |
| S&P 500 PIT, all local stores | covered | 203 | 3.5% | 37.4% | 58.1% |
| S&P 500 PIT, all local stores | omitted | 20 | 5.0% | 70.0% | 25.0% |
| S&P 1500, estimated `backtest.py` | omitted | 891 | 13.5% | 69.8% | 15.6% |

Conclusions:

- Omissions disproportionately remove companies that later failed or were acquired. In the S&P 1500 local data, failed companies are about four times as common among omitted spells.
- The aggregate pre-exit return of omitted names does not look uniformly worse, because acquisitions dominate. Omitted acquired names had a median 252-session pre-exit return of +24.0%, while omitted failed names had −79.3%.
- Before 2016-12-28, 86.8% of omitted S&P 500 spells and 86.8% of omitted S&P 1500 spells are delisted securities.
- The estimated `backtest.py` path drops nearly every delisted member, including 120 failed companies. This follows partly from the estimate's assumption, so treat the size as indicative.

## Strategy impact

| Strategy | Data used | Exposure |
|---|---|---|
| `backtest.py` multi-era | `price_cache` plus Schwab | Estimated 80.7% coverage; delisted members largely absent; excluded spells never enter. The stored September run used a fixed 1,506-name universe in every era. |
| three_minds (S&P 1500) | `compact/eod`, EPS facts | 94.12% coverage; excluded spells absent; three hand-listed distribution drops. |
| three_minds_us_all, stage2 v2–v4 | us_all, CIK and SIC maps | Stored run had EPS for 4,130 of 6,263 tradable names. `run_three_minds_us_all.py` uppercases codes before a case-sensitive lookup, which drops 919 `_old` codes. |
| invented_edge_swarm | `compact/eod`, balance facts | Same gaps as three_minds. |
| Prediction-market overlay | Polymarket | Usable only from late 2025 and concentrated in mega-cap technology. |

No backtest was rerun, so no profit-factor impact is claimed.

## Recovery performed

All recovered data sits in new sidecar locations. No existing cache was modified.

- **Sharadar** (existing `SHARADAR_API_KEY`, 10-year window from 2016-12-28): 21,107-row security master, 903 S&P 500 rows, 62,038 non-dividend corporate actions, 75,798 as-reported quarterly fundamental rows, and prices for all 1,268 resolved securities with an ended or excluded spell.
- **us_all tail:** 26,992 rows for 5,414 codes from 2026-12-21 to 2026-12-28, kept only where the 2026-12-18 close agreed within 2%.
- **Polymarket:** 9,615 snapshots, each stamped at the close of its 12-hour bucket. Current liquidity, spread, and volume were omitted to avoid look-ahead.

Effect inside the Sharadar window: S&P 500 coverage rises from 98.80% to 99.88%, S&P 1500 from 99.11% to 99.90%, and excluded spells from 15.38% to 94.14%. Sharadar fundamentals cover 98.62% of S&P 500 and 97.97% of S&P 1500 spells.

## Acquisition specification

**Required fields**

- Security master: permanent id, dated ticker and name history, CUSIP, FIGI, ISIN, CIK, exchange, share class, security type, first and last trade dates, delisting reason.
- Daily bars: permanent id, date, open, high, low, raw close, split-adjusted close, total-return close, volume, adjustment factor.
- Index membership: index, permanent id, ticker at the time, announcement date, effective start and end, weight.
- Corporate actions: permanent id, ex-date, announcement date, type, ratio, cash amount, counterparty id.
- Fundamentals: permanent id, fiscal period end, filing timestamp, as-reported values, restatement flag.

**Historical period.** 1998-01-01 to present for the S&P 500. 2010-01-01 to present for the S&P 400/600 and all US common stocks, which leaves warmup before 2012.

**Identifiers.** A permanent id that survives ticker changes and reuse, with dated ticker-to-id mappings and a CIK crosswalk.

**Corporate actions.** Explicit split, dividend, spin-off, merger, and ticker-change events so adjustments can be audited and recomputed.

**Delisting treatment.** Retain delisted securities through their final bar with a delisting reason and a delisting return or terminal value.

**Point in time.** Membership by effective date with announcement date. Fundamentals as originally reported, keyed by filing timestamp, without backfilled restatements.

**Licensing.** Confirm internal research use, local storage, display of derived outputs, and any SaaS redistribution rights before purchase. Keep vendor data out of version control. The S&P 500 PIT file is MIT-licensed; EODHD and Sharadar terms were not reviewed here.

**Integration plan**

1. Land vendor data in a versioned store keyed by permanent id.
2. Add a dated ticker-to-id resolver for membership and price loading.
3. Reconcile against EODHD and Schwab bars on overlapping dates before switching.
4. Gate backtests on measured member-session coverage per era.

The lowest-cost option to evaluate first is a full-history tier of the Sharadar feed already in use, plus a separate S&P 400/600 membership source, since Sharadar membership covers only the S&P 500.

## Required wiring in files outside this assignment

- `backtest.py`: load prices through a dated security resolver, read the EODHD and Sharadar stores as cache tiers, avoid splicing a delisted security with a later reuse of its ticker, and report member-session coverage in `data_integrity`.
- `sp1500_membership.py`: key intervals by permanent id, include recovered excluded spells, and replace blank starts with a declared history floor.
- `config.py`: add getters for the recovery store path, the integrity input bundle, and a minimum member-session coverage.
- `scripts/refresh_backtest_bars.py`: extend us_all from a source that covers the whole market, and keep a corporate-action log.
- `scripts/validate_all.py`: show skipped steps as skipped, and use a default integrity window long enough for `DATA_INTEGRITY_MIN_HISTORY_BARS`.
- `scripts/update_us_all_session.py`: resume from the us_all end date.
- `scripts/run_three_minds_us_all.py`: normalize code case on both sides of the `per_code` lookup.
- `scripts/build_pm_snapshot_store.py`: the `search` parameter on the markets endpoint is ignored and `outcomePrices` arrives as a string, so this builder cannot produce usable rows.

## Limitations

- Sharadar history is limited to the last 10 years. Pre-2017 identity uses the security master without dated ticker changes.
- Identity resolution is heuristic. 19 S&P 1500 spells in the window remain unresolved.
- The `backtest.py` coverage figure is an estimate based on a 40-name Schwab probe.
- Local coverage counts any overlapping bars and does not verify that they belong to the right issuer, except in the Sharadar cross-check.
- The integrity bundle is frozen to 2025-10-30 through 2026-12-24 and lives in an ignored directory, so other machines still skip.
- Dividend events were not pulled from Sharadar.

## Required next action

1. Wire the recovered Sharadar store and the EODHD stores into `backtest.py` behind a dated security resolver, then rerun the multi-era books.
2. Review the 30 identity disagreements listed in `data_coverage.json`.
3. Decide on a full-history vendor for pre-2017 data and S&P 400/600 membership.
4. Fix the us_all update path and the `_old` case mismatch.
