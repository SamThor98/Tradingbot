---
source: experiments/backtester/debate_2026_11_13.py
created: 2026-11-13
updated: 2026-11-13
title: "Backtest 2026-11-13: debate candidates BIO, MRK, ANF, DHR, TOST, GME, MDT (WS) + WS-pool splits (SMA200 slope, SMA50 stretch) + quant event reconciliation"
date: 2026-11-13
type: backtest
tags: [backtest, weekly_swing, debate, sma200, stretch, event-definition, quant]
---
# Debate candidates 2026-11-13

> No name clearly beats the WS pool. Top name: none. Only BIO and TOST are fresh WS events, and they test worst. The SMA200 and stretch splits show nothing that survives Holm. Quant's INSW n=65 and DHR n=79 come from re-entering on every trend-template day across the full sample; see [[event-definitions]].

Script `experiments/backtester/debate_2026_11_13.py`; results `results_debate_2026-11-13.json`; log `d1113.log`. Prices are yfinance adjusted, completed bars through the 11-12 close. Scan job 85de6a1465, see [[scan-quality-2026-11-13]]. Method as [[bt-2026-11-11-debate-candidates]]: next-open entry, 0.34% RT, IS 2015-2021 / OOS 2022+, EB shrink toward the WS pool (w = n/(n+kappa), kappa >= 10), week-block bootstrap.

## Signal check (completed W-FRI bars; last completed week 11-06)
The repo `evaluate_weekly_swing` says triggered (decision_bar completed_week) for all 7. But only BIO and TOST are new events.

| Name | Event week | Weeks since start | Fresh? | Stretch vs SMA50 now / at onset | SMA200 20d slope now / at onset | Buckets (onset) |
|---|---|---|---|---|---|---|
| BIO | 11-06 | 0 | yes (entry 11-09 open) | -0.8% / +2.1% | +1.94% / +1.79% | rising, <3% |
| MRK | 10-30 | 1 | no, running | +0.6% / +2.0% | +3.24% / +3.35% | rising, <3% |
| ANF | 09-04 | 9 | no, running | +1.5% / +39.3% | +4.73% / +5.73% | rising, >=9% |
| DHR | 10-09 | 4 | no, running | +4.6% / +4.3% | -0.13% / -0.40% | not rising (flat band), 3-6% |
| TOST | 11-06 | 0 | yes (entry 11-09 open) | +5.2% / +8.9% | -0.48% / -0.94% | not rising, 6-9% |
| GME | 10-23 | 2 | no, running | +6.2% / +11.0% | +1.50% / +1.86% | rising, >=9% |
| MDT | 10-30 | 1 | no, running | +8.2% / +5.7% | +0.21% / -0.25% | not rising (flat band), 3-6% |

- A fill now on BIO or TOST is 4-5 sessions late. The other five are late entries into running events, which the pool does not test.
- **MDT basis mismatch:** the scan says SMA200 is not rising, with SMA200 88.25 and SMA50 93.53. On adjusted bars I get 87.12 and 93.30, and a 20-day slope of +0.21% (inside the flat band). The scan's SMA is likely on unadjusted prices, and MDT pays about a 3% dividend. Its stretch is +8.0% on the scan and +8.2% adjusted, so the 6-9% bucket either way. At onset (10-30) the slope was -0.25%, so not rising.
- **Sector map:** BIO, MRK, DHR, MDT -> XLV; ANF, GME -> XLY all match the holdings-based map ([[sector-map-mismatches]], PR #35 branch). **TOST is wrong in the cache.** The cache has XLK; the holdings map has XLF (GICS transaction and payment processing). I used XLF as the sector benchmark and XLK as the alt ETF.

## Names (excess vs SPY, %, raw -> shrunk, 95% CI)
WS pool vs SPY: OOS T20 -0.33 / STATE -1.02 (n=16,939 / 16,888); IS +0.19 / -0.06.

| Name | Exit | Period | n | raw -> shrunk | CI | beat SPY | vs sector | vs alt ETF | vs peers |
|---|---|---|---|---|---|---|---|---|---|
| BIO | T20 | OOS | 7 | -5.0 -> -1.8 | [-8.1, -1.2] | 1/7 | -5.0 (XLV) | -3.1 (IHI) | -3.8 |
| BIO | STATE | OOS | 7 | -7.6 -> -3.4 | [-14.3, -2.2] | 1/7 | -5.6 | -5.2 | -5.5 |
| BIO | T20 | IS | 25 | +2.0 -> +1.5 | [-0.8, +5.0] | 16/25 | +2.2 | +2.2 | +2.0 |
| BIO | STATE | IS | 25 | -0.2 -> -0.1 | [-2.8, +2.5] | 8/25 | +1.1 | +0.2 | +0.2 |
| MRK | T20 | OOS | 16 | -1.2 -> -0.8 | [-4.8, +2.2] | 7/16 | -0.8 (XLV) | -0.7 (IHE) | -1.0 |
| MRK | STATE | OOS | 16 | +1.2 -> +0.2 | [-3.8, +6.7] | 8/16 | +2.3 | +2.0 | +1.4 |
| MRK | T20 | IS | 28 | -2.1 -> -1.5 | [-3.8, -0.5] | 10/28 | -1.7 | -0.6 | -1.3 |
| MRK | STATE | IS | 28 | -2.4 -> -1.3 | [-4.9, +1.0] | 4/28 | -1.4 | -0.5 | -1.8 |
| ANF | T20 | OOS | 5 | +1.9 -> +0.2 | [-13.1, +18.5] | 2/5 | +1.8 (XLY) | +2.8 (XRT) | +1.7 |
| ANF | STATE | OOS | 4 | +63.3 -> +14.9 | [-9.1, +186.9] | 2/4 | +65.4 | +63.3 | +52.9 |
| ANF | T20 | IS | 17 | +3.1 -> +2.0 | [-3.7, +9.4] | 11/17 | +3.3 | +1.2 | +1.8 |
| ANF | STATE | IS | 17 | +1.4 -> +0.6 | [-8.5, +14.2] | 6/17 | +1.6 | +0.6 | +1.3 |
| DHR | T20 | OOS | 6 | +0.2 -> -0.2 | [-5.7, +5.1] | 4/6 | -1.1 (XLV) | -2.6 (IHI) | +0.7 |
| DHR | STATE | OOS | 5 | -5.7 -> -2.4 | [-7.6, -4.0] | 0/5 | -2.1 | -2.9 | -0.6 |
| DHR | T20 | IS | 27 | +1.6 -> +1.2 | [0.0, +3.1] | 19/27 | +1.5 | +1.2 | +0.9 |
| DHR | STATE | IS | 27 | +2.7 -> +1.4 | [-1.3, +8.6] | 11/27 | +3.8 | +2.7 | +3.2 |
| TOST | T20 | OOS | 10 | -5.4 -> -2.4 | [-10.8, -0.5] | 3/10 | -4.6 (XLF) | -7.0 (XLK) | -2.7 |
| TOST | STATE | OOS | 10 | -2.9 -> -1.9 | [-8.3, +6.2] | 1/10 | -2.9 | -2.9 | -0.8 |
| TOST | both | IS | 0 | - | - | - | - | - | - |
| GME | both | OOS | 0 | pool prior | - | - | - | - | - |
| GME | T20 | IS | 4 | +154.7 -> +44.3 | [-6.7, +446.5] | 3/4 | +154.5 | +148.3 | +153.5 |
| GME | STATE | IS | 4 | -14.1 -> -2.1 | [-24.1, -5.2] | 0/4 | -14.2 | -13.2 | -12.2 |
| MDT | T20 | OOS | 12 | -3.1 -> -1.6 | [-5.4, -0.4] | 3/12 | -2.3 (XLV) | -0.5 (IHI) | -1.3 |
| MDT | STATE | OOS | 12 | -3.5 -> -2.2 | [-5.8, -1.0] | 1/12 | -2.1 | -0.7 | -0.9 |
| MDT | T20 | IS | 17 | 0.0 -> +0.1 | [-1.4, +1.3] | 9/17 | +0.1 | -0.1 | -0.5 |
| MDT | STATE | IS | 17 | -0.5 -> -0.2 | [-2.3, +1.5] | 6/17 | -0.6 | -0.8 | -0.4 |

Peers (current names, equal weight): BIO = TMO, A, WAT, MTD, RVTY, TECH; MRK = PFE, BMY, LLY, ABBV, JNJ, AMGN; ANF = AEO, GAP, URBN, TJX, ROST, BURL; DHR = TMO, A, WAT, MTD, IQV; TOST = FISV, GPN, FOUR, XYZ, PYPL (FI has no data under the old ticker); GME = BBY, DKS, ULTA, WSM, BBWI; MDT = ABT, BSX, SYK, BDX, EW, ZBH. Peer and alt-ETF excess are shrunk toward 0.
- **TOST:** IPO 2021-09, and the first WS event needs about 38 weeks of history, so all 10 events are 2022 or later. There is no IS check.
- **GME:** no WS event completed in 2022 or later; the 10-23 event is still inside its T20 window. The 4 IS events are 2020 meme-regime trades: one T20 window caught the Jan 2021 squeeze (+150%+), and all 4 STATE exits lost because the trigger turned off before it. Its own history is uninformative, so it gets the pool prior.
- **ANF:** the OOS STATE mean is one 2023 trend (n=4). The current event started 09-04 at +39% above SMA50. Earnings 11-24 fall inside the first 10 sessions, so half size by the desk rule.
- **MRK:** STATE flips sign from IS -2.4 to OOS +1.2. One-sided p vs the pool is 0.22, not significant. T20 is below the pool in both periods (IS CI excludes 0).
- **BIO, MDT, TOST:** the OOS T20 CIs exclude 0 on the negative side (BIO and MDT STATE too). By [[bt-2026-10-29-earnings-in-hold-and-vetoes]] that is a size tilt, not a veto. MDT reports 11-24, inside the first 10 sessions: half size.

## Ranked view (OOS shrunk vs SPY, T20 / STATE)
1. MRK -0.8 / +0.2 (n=16). The only name not below the pool on STATE, but it has an IS/OOS sign flip and is 1 week late. Not clearly better.
2. ANF +0.2 / +14.9 (n=5/4). One trade drives it, and the event is 9 weeks old. Untested entry.
3. GME: pool prior (-0.3 / -1.0). No OOS history. 2 weeks late.
4. DHR -0.2 / -2.4 (STATE 0/5). 4 weeks late.
5. MDT -1.6 / -2.2 (3/12, 1/12).
6. TOST -2.4 / -1.9 (3/10). Fresh.
7. BIO -1.8 / -3.4 (1/7, 1/7). Fresh.

**Top name: none.**

## WS-pool splits (diff vs pool, x_spy, %, joint week-block bootstrap 2000)
Definitions (signal-close data only, no lookahead): s20 = SMA200d[sig] / SMA200d[sig-20] - 1. Rising is s20 > 0; not rising is s20 <= 0; the flat band is |s20| <= 0.5%. Stretch = close / SMA50d - 1 at the signal close.

| Test | OOS n (T20) | OOS T20 diff [CI] | OOS STATE diff [CI] | IS n | IS T20 diff [CI] | IS STATE diff [CI] |
|---|---|---|---|---|---|---|
| rising | 14,615 | +0.01 [-0.07, +0.09] | 0.00 [-0.08, +0.10] | 20,288 | +0.03 [-0.04, +0.10] | -0.12 [-0.22, -0.04] |
| not rising | 2,279 | -0.25 [-0.75, +0.25] | -0.18 [-0.75, +0.37] | 2,718 | -0.18 [-0.74, +0.30] | +0.90 [+0.27, +1.47] |
| flat band | 2,945 | -0.39 [-0.77, -0.03] | -0.48 [-0.87, -0.12] | 3,346 | -0.41 [-0.89, -0.02] | +0.20 [-0.19, +0.57] |
| rising minus not rising | 14,615 v 2,279 | +0.27 [-0.29, +0.85] | +0.18 [-0.48, +0.83] | | +0.20 [-0.38, +0.80] | -1.02 [-1.71, -0.34] |
| stretch <3% | 7,547 | -0.21 [-0.44, +0.02] | -0.07 [-0.35, +0.20] | 11,559 | -0.19 [-0.41, +0.01] | -0.23 [-0.48, +0.01] |
| stretch 3-6% | 3,662 | +0.35 [-0.01, +0.71] | +0.20 [-0.16, +0.58] | 4,999 | -0.04 [-0.29, +0.23] | -0.13 [-0.43, +0.17] |
| stretch 6-9% | 2,009 | -0.26 [-0.65, +0.16] | -0.33 [-0.92, +0.31] | 2,581 | +0.05 [-0.34, +0.45] | -0.12 [-0.59, +0.36] |
| stretch >=9% | 3,721 | +0.22 [-0.34, +0.79] | +0.12 [-0.46, +0.79] | 4,014 | +0.57 [+0.01, +1.13] | +0.90 [+0.23, +1.64] |
| >=6% minus <6% | 5,730 v 11,209 | +0.08 [-0.50, +0.68] | -0.06 [-0.65, +0.58] | | +0.52 [+0.03, +1.00] | +0.70 [+0.06, +1.29] |

Holm across 18 OOS tests: none significant. The best is flat band STATE (adj p 0.21), then flat band T20 (0.64). Holm across 18 IS tests: none (rising minus not rising STATE, adj p 0.063).
- **SMA200 not rising is not worse than rising OOS** (+0.27 / +0.18 for rising, n.s.). In IS, not rising was *better* on STATE. The flat band is the only stable sign (about -0.4 T20 in both IS and OOS), as on [[bt-2026-11-11-debate-candidates]], and it does not survive Holm. DHR and MDT sit in the flat band; TOST is just below it at onset.
- **Stretch:** no monotone pattern. 6-9% is the weakest OOS bucket (-0.26 / -0.33, n.s.), and >=9% was the best IS bucket. The sign is unstable across periods. MDT at +8% now (5.7% at onset) is not in a bucket that tests clearly worse.

## Event-definition reconciliation with quant (INSW, DHR)
See [[event-definitions]] for the full grid and the proposed shared definition. Short version:
- Quant's model ([[quant-debate-2026-11-11]] and earlier logs; no script on disk) uses every daily setup day. Its setup is close > SMA50 > SMA200, a trend template, not the WS rule. It re-enters right after each exit, enters at that day's close, and scores a 2xATR / 4xATR / 60-session bracket by win rate. It labels the full 2015+ sample "in-sample".
- I recomputed it: INSW n=63 through 11-02 (quant 65), with IS 17 (p .24) / OOS 46 (p .52). DHR n=68-73 (quant 59 / 73 / 79 across its own runs), with IS 56 (p .52) / OOS 12 (3/12, EV -0.25R, T20 vs SPY -3.2%).
- With an onset requirement (5 days off), the counts fall to 20 / 30, close to our WS counts (INSW 21, DHR 33). The count gap is the re-entry rule, plus the period label.

## Pool portfolio context (unchanged, same pool file; see [[bt-2026-11-02-debate-candidates]])
WS T20 OOS 2022-01-03..2026-10-30: CAGR +4.4%, Sharpe 0.34, max DD -24.0%, win rate 50.0%, 16,939 trades, exposure 97%. SPY: +11.6% / 0.72 / -24.5%.

## Flags
- **Lookahead:** none in the features (slope and stretch at the signal close). The five running names would be late entries, which no test covers. BIO and TOST are 4-5 sessions late. Quant's same-day-close entry is tradeable only at the close (MOC).
- **Survivorship:** the pool and peers are current SP1500 names; delisted names are missing. Pool signals end 2026-09-11.
- **Small n:** per-name OOS n is 0-16. TOST has no IS, and GME has no OOS.
- **Overfitting:** 9 splits x 2 exits per period, with ad hoc bucket edges. Nothing survives Holm.
- **Costs:** 0.34% RT, no extra slippage. GME and TOST have high ATR% and gap risk.
- **Data basis:** the scan uses Schwab unadjusted prices; this page uses yfinance adjusted. MDT's SMA200 slope label differs for that reason.

## Related Pages
- [[scan-quality-2026-11-13]] - source scan
- [[event-definitions]] - shared event definition and quant reconciliation
- [[bt-2026-11-11-debate-candidates]] - prior DHR run, flat SMA200 test
- [[quant-debate-2026-11-11]] - quant's model and DHR n=79
- [[sector-map-mismatches]] - TOST XLK vs XLF

---

*Last compiled: 2026-11-13*
