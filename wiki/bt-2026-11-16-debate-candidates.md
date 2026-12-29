---
source: experiments/backtester/debate_2026_11_16.py
created: 2026-11-16
updated: 2026-11-16
title: "Backtest 2026-11-16: debate candidates CACI, DHR, GME, TTEK (WS, bear side) + late-entry buckets, Sam's-book Sortino, onset5, SMA150<SMA200, PIT Beneish, post-earnings stretch splits"
date: 2026-11-16
type: backtest
tags: [backtest, weekly_swing, debate, bear-case, late-entry, sortino, scale-out, beneish, sma150, stretch, earnings, costs, event-definition]
---
# Debate candidates 2026-11-16 (bear side)

> No name beats the WS pool after Holm. The best-looking name is CACI, the only fresh event: OOS T20 shrunk +0.23 vs SPY but STATE -1.17, and its IS record is negative on both exits. The WS book on Sam's objective (20-day scale-out) has an OOS per-trade Sortino of 0.005, against 0.24 for SPY on the same dates. As a portfolio it returns +1.4% CAGR with a -24% max DD, so it fails the 20% guardrail. Late entries (DHR, GME, TTEK) test no better than fresh ones, and in IS they test worse. Verdict: **no trade**. If the desk must trade: CACI at quarter size.

Script `experiments/backtester/debate_2026_11_16.py`; results `results_debate_2026-11-16.json`; log `d1116.log`; pool tables `pool_ws_fresh_2026-11-16.parquet`, `pool_ws_late_2026-11-16.parquet`. Scan job cd09477fcb ([[scan-quality-2026-11-16]]). Names use yfinance adjusted bars, completed through the 11-13 close. The pool uses the local price cache (1,479 SP1500-now tickers, bars to 2026-09-21). Definitions follow [[event-definitions]] v1.1, agreed with quant on 11-13: onset5, late-entry buckets, Sam's-book Sortino as co-primary, and costs in R.

## Method changes this run
- **Sam's book** is a co-primary metric. It replicates `core/outcome_backfill.simulate_scale_out` and `core/tab_agent_objective`.
  - Stop = clamp(2.5 x ATR14 / entry, x1.2 if the 20d trend < -3%, x0.9 if > +6%, 5-12%). It uses bars through the signal day.
  - Half off at 2R; the rest trails 1R under the high. 20 sessions, including the entry day. Stop first on a bar that hits both.
  - Per-trade Sortino = mean / sqrt(mean(min(r,0)^2)). Cash scores 0%. A book is blocked past a 20% max DD.
  - Comparator: SPY run through the same rule on the same entry dates.
- **Onset5 on weekly bars.** A single off week is 4-5 sessions, so onset5 only drops re-triggers after a 4-session holiday off-week. Gap >= 10 (2 off-weeks) is shown as well.
- **Fixed a STATE benchmark error in the pool parquet.** It used the SPY *close* on the exit day while the stock exits at the *open*. With matched fills, pool OOS STATE is **-0.86** (was -1.02). Same 16,888 events; T20 is unchanged at -0.33.
- **Excess vs SPY is cost-neutral by construction.** 0.34% is charged on both legs. Against SPY *held* (cost on the trade only), every excess number is 0.34 pp lower.

## Pool (WS fresh onsets) and costs
| | OOS 2022+ | IS 2015-21 |
|---|---|---|
| n onsets (onset1 / onset5 / gap>=10) | 17,120 / 15,945 / 12,023 | 23,153 / 22,066 / 15,298 |
| T20 vs SPY / vs sector | -0.33 / -0.06 | +0.19 / +0.19 |
| STATE vs SPY / vs sector | -0.86 / -0.35 | +0.04 / +0.17 |
| T20 vs SPY held (0.34% / 0.10% RT) | -0.67 / -0.43 | -0.15 / +0.09 |
| Sam's book: mean per trade, Sortino (SPY same dates) | +0.02%, **0.005** (0.238) | +0.31%, 0.070 (0.182) |
| Book Sortino at 0.10% RT | 0.055 | 0.128 |
| Book vs SPY (T20 window), win rate (>0.5%), scaled out | -0.69, 42.4%, 13.6% | -0.03, 46.4%, 10.5% |
| Book mean R gross, cost in R (median stop 6.4%) | +0.054R, 0.052R -> net ~0.00R | +0.089R, 0.055R |
| R-bracket (2/4 ATR, 60 s): p, mean R gross, cost in R | .347, +0.07R, 0.067R | .400, +0.15R, 0.077R |

Onset5 makes the pool slightly *worse*. OOS T20 goes -0.33 -> -0.42, book -0.69 -> -0.79, Sortino 0.005 -> -0.013. The 1,162 holiday-week re-triggers it drops did better than the pool: T20 +1.21 [+0.10, +2.16], book +1.39. Neither survives Holm.

**Portfolio, OOS (2022-01-03..2026-09-21; equal weight across open positions; cash 0%):**
| Book | CAGR | Sharpe | Sortino | Max DD | Exposure | Avg pos | Trades | Win | 20% guardrail |
|---|---|---|---|---|---|---|---|---|---|
| T20, 0.34% | +4.5% | 0.34 | 0.49 | -24.0% | 99.6% | 288 | 16,939 | 49.5% | blocked |
| T20, 0.10% | +7.4% | 0.51 | 0.73 | -21.2% | 99.6% | 288 | 16,939 | 49.5% | blocked |
| Sam's book, 0.34% | +1.4% | 0.17 | 0.24 | -24.4% | 99.6% | 218 | 16,939 | 44.4% | blocked |
| Sam's book, 0.10% | +5.1% | 0.40 | 0.57 | -19.9% | 99.6% | 218 | 16,939 | 44.4% | passes (barely) |
| Sam's book, 0.34%, stop trading at -20% | -3.5% | -0.41 | -0.55 | -21.8% | 16% | - | - | - | tripped 2022-09-23 |
| **SPY** | **+12.5%** | **0.76** | **1.11** | **-24.5%** | 100% | | | | |

The T20 row matches [[bt-2026-11-02-debate-candidates]] (+4.4% / 0.34 / -24%). The window now ends at the last pool exit (09-21) instead of 10-30.

## Late / running entries (pool, by sessions since onset; diff vs fresh, week-block bootstrap)
| Bucket | OOS n | T20 vs SPY (diff, p) | STATE vs SPY (diff, p) | Book vs SPY (diff, p) | Book Sortino (SPY) | IS: diffs T20 / STATE / book |
|---|---|---|---|---|---|---|
| fresh | 17,120 | -0.33 | -0.86 | -0.69 | 0.005 (0.238) | - |
| 1-14 | 28,214 | -0.58 (-0.25, .20) | -1.01 (-0.15, .47) | -0.77 (-0.08, .63) | -0.028 (0.194) | -0.23 / -0.10 / -0.19, n.s. |
| 15-30 | 24,157 | -0.44 (-0.10, .63) | -1.03 (-0.17, .40) | -0.73 (-0.04, .83) | -0.050 (0.156) | **-0.53 (p .003)** / -0.29 (.06) / **-0.50 (.004)** |
| 31-60 | 19,284 | -0.21 (+0.12, .56) | -0.99 (-0.13, .56) | -0.51 (+0.18, .37) | +0.010 (0.156) | -0.08 / -0.12 / -0.20, n.s. |
| 60+ | 9,543 | -0.57 (-0.23, .33) | -1.29 (-0.43, .04) | -0.91 (-0.22, .29) | -0.112 (0.092) | **-0.58 (.007)** / **-0.59 (.0005)** / -0.48 (.03) |

Each later on-week of a run is one entry (next open), so late entries from the same run overlap. Week blocks don't remove that dependence, so treat these p-values as optimistic. OOS: no bucket beats fresh, and none survives Holm. IS: 15-30 (T20, book) and 60+ (STATE) survive Holm within the 12 IS late tests, all on the *worse* side. **DHR, GME and TTEK all sit in 15-30.**

## Signal state at the 11-13 close (completed W-FRI week)
| Name | Onset week | Sessions since onset (bucket) | Off-gap before onset | Stretch vs SMA50 now / at onset | SMA150 < SMA200 | Earnings | Book stop (2R) |
|---|---|---|---|---|---|---|---|
| CACI | 11-13 | **0 (fresh; entry 11-16 open)** | 5 sessions (off only wk 11-06). Passes onset5 at the edge; 3rd onset since 09-11 | +2.3% / +2.3% | yes (561.21 < 568.88) | 01-20 AMC (outside T20) | 10.2% (+20.4%) |
| DHR | 10-09 | 25 (15-30) | 174 | +4.8% / +4.3% | no now (200.52 vs 200.43); yes at onset | 01-27 | 7.0% (+13.9%) |
| GME | 10-23 | 15 (15-30) | 1,458 (first since 2020) | +6.6% / +11.0% | yes (22.51 < 22.81) | **12-08 BMO, session 16 of a 20-day hold** | 10.7% (+21.4%) |
| TTEK | 10-23 | 15 (15-30) | 169 | **+7.7%** / +4.9% | yes (32.80 < 33.13) | reported 11-11 (scan) / 11-12 BMO (yfinance): inside prior 5 sessions; next 01-27 | 9.2% (+18.4%) |

Sector map: **CACI is XLK in the cache but GICS Industrials, so I used XLI as the sector ETF and XLK as the alt** ([[sector-map-mismatches]]). DHR is XLV/IHI, GME XLY/XRT, TTEK XLI/PHO. Peers (current names): CACI = LDOS, SAIC, BAH, PSN, KBR; DHR = TMO, A, WAT, MTD, IQV; GME = BBY, DKS, ULTA, WSM, BBWI; TTEK = ACM, J, FLR, KBR, STN.

## Names (excess %, raw -> shrunk toward the WS pool, 95% week-block CI of raw, beats SPY)
Pool prior OOS: T20 -0.33 (kappa 14.9) / STATE -0.86 (kappa 12.0) / book -0.69 (kappa 49). Alt-ETF and peer columns are raw.
| Name | Exit | Period | n | vs SPY raw -> shrunk [CI] | beat | vs sector | vs alt | vs peers |
|---|---|---|---|---|---|---|---|---|
| CACI | T20 | OOS | 19 | +0.67 -> **+0.23** [-1.79, +3.06] | 11/19 | +0.68 (XLI) | -0.06 (XLK) | +0.39 |
| CACI | STATE | OOS | 20 | -1.35 -> **-1.17** [-3.15, +0.47] | 8/20 | -1.83 | -1.19 | +0.48 |
| CACI | T20 | IS | 21 | -0.80 -> -0.48 [-3.10, +1.61] | 10/21 | -0.47 | -1.13 | +0.23 |
| CACI | STATE | IS | 21 | -0.96 -> -0.43 [-3.22, +1.80] | 4/21 | +0.02 | -2.65 | -0.72 |
| DHR | T20 | OOS | 6 | +0.15 -> -0.19 [-5.74, +5.08] | 4/6 | -1.06 (XLV) | -2.64 (IHI) | +0.66 |
| DHR | STATE | OOS | 5 | -5.74 -> **-2.30** [-7.61, -3.97] | **0/5** | -2.11 | -2.92 | -0.57 |
| DHR | T20 | IS | 27 | +1.55 -> +1.19 [-0.01, +3.09] | 19/27 | +1.54 | +1.24 | +0.94 |
| DHR | STATE | IS | 27 | +2.70 -> +1.46 [-1.29, +8.61] | 11/27 | +3.77 | +2.71 | +3.21 |
| GME | both | OOS | 0 | pool prior (-0.33 / -0.86) | - | - | - | - |
| GME | T20 | IS | 4 | +154.7 -> +44.3 [-6.7, +446.5] | 3/4 | +154.5 | +148.3 | +153.5 |
| GME | STATE | IS | 4 | -14.1 -> -2.0 [-24.1, -5.2] | 0/4 | -14.2 | -13.2 | -12.2 |
| TTEK | T20 | OOS | 9 | -0.99 -> -0.58 [-4.62, +3.05] | 4/9 | -2.08 (XLI) | -1.02 (PHO) | -0.84 |
| TTEK | STATE | OOS | 9 | -0.61 -> -0.75 [-3.37, +3.21] | 3/9 | -1.42 | +0.86 | -0.94 |
| TTEK | T20 | IS | 24 | -0.16 -> -0.06 [-2.82, +2.24] | 14/24 | +0.48 | -0.35 | +1.47 |
| TTEK | STATE | IS | 24 | +2.12 -> +1.09 [-1.43, +6.29] | 9/24 | +2.44 | +2.26 | +0.85 |

**Sam's book and the R-bracket per name** (Sortino on the name's own trades; "SPY" = SPY under the same rule on the same dates; seq DD = trades compounded in order, as `evaluate_book` does):
| Name | Period | n | Mean/trade | Sortino (SPY) | Book vs SPY raw -> shrunk | Seq max DD | Bracket p, mean R (cost R) |
|---|---|---|---|---|---|---|---|
| CACI | OOS | 19 | +0.53% | 0.13 (-0.04) | +0.49 -> -0.36 | **-26.8%** | .39, +0.17R (0.078) |
| CACI | IS | 21 | +0.83% | 0.24 (0.96) | -0.76 -> -0.28 | -21.2% | .52, +0.47R |
| DHR | OOS | 6 | +2.15% | 0.96 (0.02) | +0.86 -> -0.52 | -6.6% | .80 (n=5), +1.00R (0.076) |
| DHR | IS | 27 | +1.71% | 0.66 (0.09) | +1.74 -> +0.69 | -10.4% | .56, +0.54R (0.106) |
| GME | IS | 4 | -2.1% | -0.20 (0.61) | -5.66 -> -0.55 | -32.6% | .25, -0.25R |
| TTEK | OOS | 9 | +2.61% | 0.66 (0.25) | +0.36 -> -0.53 | -8.2% | .33, 0.00R (0.074) |
| TTEK | IS | 24 | -0.29% | -0.07 (-0.18) | +0.49 -> +0.16 | -25.5% | .50, +0.51R |

Holm across 4 names x 3 OOS metrics vs the pool: **only DHR STATE is significant (p .0003 -> Holm .003), and it is below the pool.** All others: Holm 1.0. Raw p for CACI T20 = .42 and book = .42.

## Name-specific splits (pool, fresh onsets; diff vs pool, 95% CI, p)
| Split (OOS) | n | T20 | STATE | Book | IS read |
|---|---|---|---|---|---|
| SMA150 < SMA200 at onset (CACI) | 3,892 | -0.32 [-0.72, +0.08] .12 | -0.42 [-0.87, +0.04] .07 | -0.19 .29 | T20 -0.04; STATE **+0.43** (.03), sign flips |
| Onset gap < 10 sessions, one-week flicker (CACI) | 5,040 | +0.25 .22 | +0.11 .54 | +0.29 .10 | +0.15 / +0.03 / +0.37, n.s. |
| Beneish M > -1.78, PIT (GME) | 226 | +0.42 .63 | +1.10 .31 | +0.68 .31 | n=348: T20 **+1.45** (.01), STATE +1.61 (.04) |
| flagged minus not flagged | 226 v 4,050 | +0.46 .59 | +0.96 .39 | +0.80 .25 | +1.45 (.02) / +1.73 (.05) |
| stretch > 7% at onset (TTEK) | 4,958 | +0.12 .57 | +0.06 .80 | +0.05 .77 | T20 +0.38 (.06), STATE +0.69 (.006) |
| earnings in prior 5 sessions (TTEK) | 1,961 | -0.23 .40 | -0.59 .09 | -0.20 .42 | n.s. |
| stretch > 7% AND earnings in prior 5 | 867 | -0.22 .58 | -0.97 [-2.10, +0.26] .12 | -0.21 .58 | -0.27 / +0.17 / -0.28, n.s. |
| *Late (<=30 s) & stretch > 7% & earn5 (TTEK's actual state), vs late <=30* | 1,956 | +0.06 .84 | -0.70 [-1.34, 0.00] .05 | -0.43 .22 | IS: -0.12 / +0.06 / +0.02, n.s. |
| *Late (<=30 s) & stretch > 7%, vs late <=30* | 24,066 | **+0.25** [+0.04, +0.46] .02 | +0.17 .14 | +0.06 .45 | n.s. |

Holm across all 48 OOS split, bucket and late tests: **nothing significant** (best adj p .84). Across 27 IS split tests: nothing (best .12).
- **SMA150 < SMA200** is a mild OOS headwind (about -0.3 to -0.4), not significant, and the IS STATE sign flips. A size tilt at most.
- **Beneish (point-in-time).** Uses SEC XBRL frames: the latest annual filing, available at fiscal year-end + 90 days, with all 8 components required as in `forensic_accounting.compute_beneish_m_score`.
  - Coverage is only 25-27% of onsets, biased toward filers that tag every concept.
  - On this pool the flag is *not* bad news: flagged onsets did better in both periods (n.s. OOS).
  - **GME's own M cannot be computed point-in-time** because GME files no AccountsReceivableNetCurrent tag, so DSRI is missing. The scan's flag uses yfinance's latest statements, which is not point-in-time.
- **Post-earnings stretch (TTEK).** No penalty for stretch alone. Stretch + recent earnings costs about -0.7 to -1.0 on STATE in both the fresh and the late form (p .05-.12; not Holm). T20 shows nothing.

## GME meme era (own WS events, T20 / STATE vs SPY, %)
| Event | T20 | STATE | Book |
|---|---|---|---|
| 2020-09-18 | +35.7 | -2.2 | +28.6 |
| 2020-10-16 | -20.8 | -14.2 | -12.3 (stop) |
| 2020-11-27 | +12.5 | -28.2 | -12.3 (stop) |
| 2020-12-24 (T20 window = Jan 2021 squeeze) | **+591.2** | -11.8 | -12.3 (stop before the squeeze) |
| IS mean with / without the 12-24 event | +154.7 / **+9.1** (n=3) | -14.1 / -14.9 | -2.1% / +1.3% |

All 4 IS events start in 2020 and the squeeze lands in the Jan 2021 T20 window, so "without 2021" means dropping the 12-24 event. Without it, GME's record is n=3 and noise. STATE lost on all 4 because the trigger turned off before the squeeze, and the book stopped out of the 12-24 trade. GME has no completed WS event since 2020. The current one is the first in 1,458 sessions and is 15 sessions old. It gets the pool prior.

## Ranking (OOS shrunk vs SPY T20 / STATE; book; state)
1. **CACI** +0.23 / -1.17; book -0.36, Sortino 0.13 (n=19). The only fresh event. Not significant vs the pool (p .42).
2. **TTEK** -0.58 / -0.75; book -0.53, Sortino 0.66 (n=9). Late (15 s), +7.7% stretched, just reported.
3. **GME** pool prior -0.33 / -0.86. No OOS history; late (15 s); earnings 12-08 inside the hold.
4. **DHR** -0.19 / -2.30 (STATE 0/5, Holm .003 below the pool). Late (25 s). 6th look; update only, same conclusion as [[bt-2026-11-13-debate-candidates]].

## Bear case against CACI (best-looking)
1. **No measurable edge.** OOS T20 +0.67 raw has a CI of [-1.8, +3.1] and p .42 vs the pool. STATE is negative: -1.35, 8/20 beat SPY. IS is negative on both exits (-0.80 / -0.96; STATE 4/21). The full sample is T20 -0.10, STATE -1.15. The +0.23 shrunk number is the pool prior pulled up by noise.
2. **It fails Sam's own guardrail on its own record.** Compounding its 19 OOS book trades in order gives a -26.8% max DD (-31.5% on all 40). The book's excess vs SPY shrinks to -0.36.
3. **Wrong volatility for the book.** A 4.1% ATR forces a 10.2% stop, so 2R needs +20.4% inside 20 sessions. The scale-out rarely triggers, which makes this a T20 hold with a 10% stop. Costs take 0.078R per trade, about half the OOS bracket mean (+0.17R gross).
4. **Choppy trigger.** This is the 3rd WS onset since 09-11 (09-11, 10-23, 11-13). The prior two lost: 09-11 T20 -5.5 vs SPY; 10-23 STATE -2.8. Honest caveat: pool-wide, one-week flicker re-triggers are not worse (+0.25, n.s.), so this is n=2 anecdote, not evidence.
5. **SMA150 < SMA200** at onset: about -0.3 T20 / -0.4 STATE in the pool OOS (n.s.; the IS sign flips). It is a headwind, not a veto.
6. **Peers explain it.** Against LDOS, SAIC, BAH, PSN and KBR it is +0.39 / +0.48. That is defense-IT beta, not CACI-specific alpha.

## Bear case against trading at all
- On Sam's objective the WS book is no better than cash and far worse than SPY. OOS per-trade Sortino is 0.005 vs 0.24 for SPY on the same dates.
- The portfolio makes +1.4% CAGR with a -24% max DD, which blocks it at the 20% guardrail. With the stop-at-20% rule it would have stopped out in Sep 2022 (CAGR -3.5%). SPY: +12.5%, Sortino 1.11.
- At 0.10% costs it still trails SPY by 7 pp a year.
- Three of four names are late entries. Pool-wide, late buckets are no better than fresh OOS, and IS 15-30 is significantly worse (Holm).
- The only significant per-name result is negative (DHR STATE). Nothing in 48 OOS split tests survives Holm.

## Verdict
**No trade.** If forced: **CACI at quarter size.** Entry at the 11-16 open; it is fresh this week, so it is the only name inside the tested definition. Stop per the book rule is about 10.2% below entry (about 577 on a 642 fill), 2R about +20.4%, trail 1R. Desk rule: small-sample results are size tilts, not vetoes. DHR's significant STATE deficit and the stretch+earnings result on TTEK only tilt size down. TTEK is the only alternative, at quarter size or less. GME no: no OOS, a late entry, and earnings at session 16. This agrees with quant's fallback name ([[quant-debate-2026-11-16]]) but not its size (at the cap). Quant's TTEK Holm .034 comes from full-sample trend-template trades; on WS OOS, TTEK is -0.58 / -0.75.

## Flags
- **Lookahead:** none found.
  - Features are taken at the signal close.
  - Beneish uses fiscal year-end + 90 days.
  - Earnings dates are historical calendar facts; AMC reports shift to the next session.
  - The sector map is today's, not point-in-time.
  - The scan job spanned the 11-16 open ([[scan-quality-2026-11-16]]). This page uses completed bars through 11-13 only.
- **Survivorship:** the pool and peers are SP1500-now; delisted names are missing, which biases pool numbers up. Pool bars end 2026-09-21.
- **Overfitting:** 48 OOS tests; the 7% stretch and 5-session cutoffs come from the names in front of us. Nothing survives Holm.
- **Small n:** DHR 5-6 OOS, TTEK 9, CACI 19-20, GME 0 (IS 4, one squeeze outlier).
- **Costs:** 0.34% RT is 0.05R per book trade and 0.07-0.08R per bracket trade. That is about all of the pool's gross book edge. Excess vs SPY hides it because both legs pay; vs SPY *held*, subtract 0.34 pp.
- **Data basis:** yfinance adjusted vs the scan's Schwab unadjusted bars. TTEK's report date is 11-11 per the scan and 11-12 BMO per yfinance; both fall inside the prior-5 window.

## Related Pages
- [[event-definitions]] - v1.1 definitions used here (agreed with quant 11-13)
- [[bt-2026-11-13-debate-candidates]] - prior run (DHR, GME, stretch and SMA200 splits)
- [[bt-2026-11-11-debate-candidates]] - DHR running event, flat SMA200
- [[bt-2026-11-04-debate-candidates]] - DHR 230 limit, stretched + earnings-gap entries
- [[bt-2026-11-02-debate-candidates]] - pool portfolio baseline
- [[bt-2026-10-28-ws-only-candidates]] - earlier CACI/TTEK/DHR WS history
- [[bt-2026-10-29-earnings-in-hold-and-vetoes]] - desk rule: small n is a size tilt
- [[sector-map-mismatches]] - CACI XLK -> XLI
- [[quant-debate-2026-11-16]] - quant's numbers for the same four names
- [[scan-quality-2026-11-16]] - source scan cd09477fcb

---

*Last compiled: 2026-11-16*
