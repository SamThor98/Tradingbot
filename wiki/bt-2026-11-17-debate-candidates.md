---
source: experiments/backtester/debate_2026_11_17.py
created: 2026-11-17
updated: 2026-11-17
title: "Backtest 2026-11-17: debate candidates ANF, RVTY, SIG, SDGR, DHR, GME, EL, GILD (WS), on the clean Schwab cache"
date: 2026-11-17
type: backtest
tags: [backtest, weekly_swing, debate, late-entry, sortino, scale-out, costs, event-definition, clean-cache]
---
# Debate candidates 2026-11-17

> No name beats the WS pool after Holm. The only Holm hits are *below* the pool: RVTY on all three metrics and DHR on STATE. Both rest on n=4-5 events that all lost, so the bootstrap p is too small to trust. Treat them as direction, not proof. 7 of 8 names are late entries. The only recent onset is SDGR (11-06 onset, 5 sessions, 1-14 bucket). The best record belongs to GILD (OOS n=14, T20 +0.69% / STATE +1.31% shrunk, n.s.), but its IS record is negative, so the OOS edge is a flip. Scan desk's SIG has the worst shrunk OOS STATE (-2.57%, raw p .04, Holm .69), with book Sortino -0.25 and a -40% sequential DD. Verdict: **no trade**. If forced, take GILD at quarter size. The WS book still nets about 0R: gross +0.04R, cost 0.05R, net about -0.01R. Book Sortino is -0.01 against 0.18 for SPY on the same dates. Today's slate doesn't change that.

Script `experiments/backtester/debate_2026_11_17.py`; results `results_debate_2026-11-17.json`; pool tables `pool_ws_fresh_2026-11-17.parquet`, `pool_ws_late_2026-11-17.parquet`; log `C:\tb_clean_rerun_2026_11_17\debate_1117\run.log`. Scan job 26b1386fac ([[scan-quality-2026-11-17]]), priced at the 11-16 close. Definitions follow [[event-definitions]] v1.1. The script reuses [[bt-2026-11-16-debate-candidates]] unchanged except for the items listed below. Context: [[bt-2026-11-17-clean-book-gate-rerun]] and [[quant-2026-11-17-clean-rerun-review]]. On clean windows the book gate failed for every variant, and the book trailed SPY in 24 of 25 variant-eras. See also [[quant-debate-2026-11-17]].

## Changes vs 11-16
- **One data basis, no network.** Names, peers, sector ETFs and the whole WS pool come from the Schwab `clean_rerun_2026_11_17/price_cache`, with bars through 11-16 (read from a C: copy for speed). No yfinance, no Schwab call, no earnings refresh. Earnings come from `earnings_dates_2026-10-29.json`, plus ANF on 11-24 from the scan. FETCH_LOG says not to mix this cache with fast_slope, so the pool was rebuilt on the same basis: 1,479 tickers, minus the drops below.
- **PR #69 price-quality screen, re-implemented in the script.** A ticker is dropped for any non-positive OHLC or for 2 or more reversing >50% spikes. That drops 18 tickers: AFG, ASTH, BCC, DVN, FIZZ, GEN, HCC, INSW, IVT, KDP, LAUR, LPG, PIPR, SEZL, SLVM, SUPN, TDG, TPL. A pre-listing trim also restarts a series after its last hole of more than 30 calendar days. That hit 11 tickers. SDGR lost 136 recycled-symbol bars from before its 2020-02-06 IPO.
- **Bootstrap at 1-week and 4-week blocks.** For these names each event sits in its own block, so the 4-week p equals the 1-week p almost everywhere.
- **New per-name outputs.** n at onset gap >= 1 and >= 5 sessions, and an OOS mini-portfolio for each name: CAGR, Sharpe, DD, exposure, and SPY over the same window.
- **The WS state uses completed W-FRI weeks only.** The last completed week is 11-13, so the 11-16 bar does not set any state.

## Per name (OOS 2022+, fresh onsets; excess vs SPY in %, shrunk w = n/(n+kappa), kappa >= 10 per metric)
| Name | State now (completed wk 11-13) | OOS n (gap>=5) | T20 raw / shrunk | STATE raw / shrunk | Book Sortino (SPY same dates) | Book x SPY shrunk | Sig (Holm, 21 tests) | IS n, T20 / STATE raw |
|---|---|---|---|---|---|---|---|---|
| GILD | late 31-60 (onset 09-04, 49 s), stretch +7.8%, SMA150<200 | 14 (14) | +2.03 / **+0.69** | +3.49 / **+1.31** | 0.35 (0.34) | -0.46 | n.s. (1.0) | 12, -2.73 / -3.22 (book below pool IS, p .0003) |
| ANF | late 31-60 (09-04, 49 s), earnings 11-24 inside T20 | 5 (5) | +2.09 / +0.19 | +63.7 / +14.3 (one 2023 run of +252%; ex-it +0.8) | 0.30 (0.96) | -0.47 | n.s. (1.0) | 15, +0.06 / +3.46 |
| SDGR | late 1-14 (11-06, 5 s; gap 20) | 6 (5) | +10.6 / +2.00 | +0.62 / -0.45 | 0.77 (n tiny) | -0.38 | n.s. (1.0) | 1, n/a |
| DHR | late 15-30 (10-09, 25 s) | 6 (6) | -0.48 / -0.36 | -5.66 / -2.20 (0/5 beat) | 0.96 (-0.12) | -0.48 | STATE below pool, Holm .006 (n=5) | 28, +1.54 / +0.75 |
| GME | late 15-30 (10-23, 15 s; SMA150<200) | 1 (1), none complete | = pool | = pool | n/a | = pool | not testable | 5, +118 / -14.8 (squeeze; ex-2020-21 n=2, -28.8 T20) |
| SIG | late 15-30 (10-09, 25 s; this run's T20 already +16.6) | 14 (13) | -0.94 / -0.59 | -4.28 / **-2.57** (raw p .04) | -0.25 (-0.03), seq DD -40% | -0.86 | n.s. (.69) | 8, -4.73 / -1.63 |
| EL | late 15-30 (10-23, 15 s), stretch +6.6%, SMA150<200 | 6 (6) | -4.99 / -1.32 | -5.01 / -2.02 | -0.22 (-0.10) | -0.66 | n.s. (1.0) | 18, +0.96 / +0.43 |
| RVTY | late 60+ (06-26, 98 s) | 5 (4) | -5.84 / -1.50 (0/5 beat) | -7.10 / -2.33 | -0.83 (-0.18) | -1.03 | below pool on all 3, Holm .006 (n=5) | 0 (history starts 2023-01) |

Pool OOS: T20 -0.33, STATE -0.87, book x SPY -0.62. The sector and peer legs agree in sign with SPY except on T20 vs peers for DHR (+0.63) and EL (+1.85). ANF's T20 is +4.7% vs peers. SDGR's T20 is +12.8% vs XLV and +6.2% vs peers, but its peer basket is weak. GILD vs XLV is +0.97 on T20 and +3.78 on STATE. Bracket mean R (2/4 ATR, 60 sessions): GILD +0.54, ANF +0.50, DHR +1.00 (n=5), SDGR 0.0, SIG -0.50, EL -0.40, RVTY -1.00. Costs in R: about 0.03R on a 12% book stop (ANF, SIG, SDGR, RVTY), 0.05R on 7% (GILD, DHR), and 0.03-0.08R on the bracket. At 0.10% round-trip cost every book Sortino moves up by about 0.01-0.17 and no ranking changes.

Per-name OOS mini-portfolios, one position, cash 0%:

| Name | T20 CAGR / Sharpe / maxDD / exposure | Book CAGR | SPY CAGR, Sharpe, maxDD (same window) |
|---|---|---|---|
| GILD | +6.2% / 0.49 / -24% / 23% | +2.9% | +10.9%, 0.68, -25% |
| SDGR | +6.3% / 0.37 / -31% / 7% | +4.5% | +10.5%, 0.66, -25% |
| ANF | +1.3% / 0.16 / -34% / 8% | +1.3% | +10.9%, 0.68, -25% |
| DHR | +0.1% / 0.05 / -19% / 10% | +2.6% | +9.5%, 0.61, -25% |
| SIG | -1.0% / 0.05 / -31% / 22% | -4.3% (DD -44%) | +9.5%, 0.61, -25% |
| RVTY | -5.3% / -0.54 / -26% / 9% | -6.3% | +10.2%, 0.64, -25% |
| EL | -7.6% / -0.61 / -32% / 9% | -2.4% | +7.7%, 0.51, -25% |

Win rates (T20 > 0, OOS): GILD 50%, SIG 50%, DHR 67%, ANF 40%, SDGR 40%, EL 40%, RVTY 0%.

Late entries, from each name's own OOS T20 by bucket (n overlaps): GILD 1-14 +3.3 (28), 15-30 +2.1 (26), 31-60 -0.1 (25); ANF 31-60 +9.1 (14), 60+ +13.1 (27) (the 2023-24 run); SIG 1-14 -7.5 (13), 15-30 -0.7 (12), 31-60 -6.9 (10); SDGR 1-14 -0.9 (9); DHR 15-30 -1.6 (17); EL 15-30 -1.2 (8); RVTY 60+ +5.4 (8).

## Setup overall (WS pool, OOS 2022+)
| | Fresh | Late 1-14 | 15-30 | 31-60 | 60+ |
|---|---|---|---|---|---|
| n | 16,461 | 26,935 | 22,685 | 17,491 | 8,417 |
| T20 x SPY | -0.33 | -0.63 | -0.50 | -0.26 | -0.47 |
| STATE x SPY | -0.87 | -1.02 | -1.01 | -0.91 | -1.09 |
| Book x SPY | -0.62 | -0.76 | -0.74 | -0.53 | -0.79 |
| Book Sortino (SPY same dates) | -0.012 (0.18) | -0.052 (0.14) | -0.076 (0.10) | -0.018 (0.09) | -0.119 (0.01) |

- Onsets: onset1 16,461; onset5 15,397; gap >= 10 11,691. Onset5 is slightly *worse*: T20 -0.43, book Sortino -0.031. Re-triggers after fewer than 5 sessions off score +1.4 better on T20 (p .012, not Holm).
- IS 2015-21: n 21,759, T20 +0.21, STATE +0.07, book Sortino 0.046 (SPY 0.11).
- Book in R: gross mean +0.04R, cost 0.052R, so net about -0.01R. 2/4-ATR bracket: +0.036R gross, cost 0.067R.
- Pool portfolio OOS, 2022-01-03 to 11-13, equal weight, cash 0%, exposure 99.6%, 16,129 trades:
  - T20: CAGR +3.0%, Sharpe 0.26, DD -26%, win 48%. At 0.10% cost: +5.9%.
  - Book: +0.7%, Sharpe 0.12, DD -25.5%, win 43%. At 0.10% cost: +4.4%.
  - Book with the 20% DD stop: breached on 2022-09-22, CAGR -3.7%.
  - SPY: +10.0%, Sharpe 0.64, DD -25%.
- 11-16 run on the fast_slope basis, to 09-21: book Sortino +0.005, +0.054R gross. The 11-17 run on the Schwab basis to 11-16 gives -0.012 and +0.04R. Same verdict.
- Split Holm (OOS, 33 tests): nothing significant. IS: only "stretch>7% OR earn5" on STATE.

## Ranking, pick, verdict
1. **GILD**: largest OOS n and positive on both exits, but n.s., an IS flip, and book Sortino equal to SPY's.
2. ANF: rests on one outlier, and the 11-24 earnings fall inside the window.
3. SDGR: the scan-desk lean and the only recent onset, but n=6, data-quality flags, a negative STATE, and its 1-14 late bucket is -0.9.
4. DHR: STATE below the pool.
5. GME: no OOS information.
6. SIG: the scan-desk lean, but negative on every metric.
7. EL.
8. RVTY.

**Forced pick: GILD at quarter size.** Small n is a size tilt, not a veto. It is late in the 31-60 bucket and stretched +7.8%. If the desk insists on its SDGR lean, take it at eighth size at most. No SIG.

**0R verdict unchanged.** The slate adds no evidence against it: no name is above the pool after Holm, and every name is a late entry, where pool late buckets are no better than fresh. It is consistent with the 11-17 clean rerun: the book gate failed on untouched windows, and the book trailed SPY in 24 of 25 variant-eras.

## Flags
- **Lookahead:** Entry is at the next open after a completed W-FRI week. The book stop uses bars through the signal day. The sector map is today's static map.
- **Survivorship:** The pool is today's SP1500 (the 10-22 pool tickers). 28 delisted symbols are absent, and 18 quality-dropped tickers are excluded.
- **Small n:**
  - Every name has OOS n of 14 or fewer. RVTY, DHR, SDGR, ANF and EL have 5-6, and GME has 0 complete.
  - The bootstrap p for an all-same-sign n=5 series is anti-conservative, so the RVTY and DHR Holm hits are directional only.
- **Overfitting:** Nothing was tuned this run. The names come from today's scan, a selection on recent strength. 21 name tests were Holm-corrected and 33 split tests per period.
- **Costs:** 0.34% round trip on both legs, so excess is cost-neutral. Against SPY *held*, T20 is 0.34 pp lower. A 0.10% sensitivity is shown above.

## Data gaps (dropped, not fetched)
- **Alt ETFs:** XRT, IHI, XBI, IBB and PHO are not in the cache. Only EL has an alt (XLY).
- **Peers:** RXRX and ABCL are missing. KVUE is stale (last bar 10-30) and is not used. SDGR's basket (CERT, VEEV, IQV, ILMN) is a weak match.
- **RVTY:** The cache starts at 2023-01-03, with no PKI history, so there is no IS record. Its OOS onsets start in 2024-07.
- **SDGR:** Pre-IPO bars were trimmed. FETCH_LOG lists SDGR among the tickers with missing sessions.
- **GME:** The 10-23 onset has not completed T20 yet.
- **Earnings:** Not refreshed. The 10-29 JSON is used, plus the scan's ANF 11-24 date.
