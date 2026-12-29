---
source: experiments/backtester/debate_2026_11_11.py
created: 2026-11-11
updated: 2026-11-11
title: "Backtest 2026-11-11: debate candidates APPF, DHR (WS) + WS-pool conditionals (flat SMA200, re-trigger)"
date: 2026-11-11
type: backtest
tags: [backtest, weekly_swing, debate, sma200, retrigger]
---
# Debate candidates 2026-11-11 (bear side)

Script `experiments/backtester/debate_2026_11_11.py`; results `results_debate_2026-11-11.json`. Prices are completed bars through the 11-10 close (yfinance). Scan job 59ca39fb2e, see [[scan-quality-2026-11-11]]. Method as [[bt-2026-11-04-debate-candidates]] and [[bt-2026-11-02-debate-candidates]]: next-open entry, 0.34% RT, IS 2015-2021 / OOS 2022+, EB shrink toward the WS pool (kappa >= 10), week-block bootstrap.

## Signal check (completed bars as of 11-10)
- **APPF:** reproduces. A fresh WS event on the week ending 11-06 (the trigger had been off for 11 weeks). The repo `evaluate_weekly_swing` says triggered. Close 224.76, ATR14 10.88, SMA50 212.29, SMA200 183.82 all match the scan. SMA200 20-day slope is -0.39% (10-day +0.12%), so "not rising" is correct; it is flat. The next-open entry after the signal was 11-09, so a fill now is 2-3 sessions late, and the price is 2.6% below the 11-06 weekly close of 230.74.
- **DHR:** the trigger is on, but this is **not a new WS event**. The event week was 10-09, and the trigger has stayed on for 5 weeks. The T20 window of that event has already closed: +4.0% raw and +9.9 vs SPY, but -3.4 vs XLV, -6.4 vs IHI, and -1.3 vs peers. SPY fell 5.6% in that window (11-05 -4.4% day), so the win is the healthcare/defensive rotation, not DHR. The 11-05 dip below 230 was intraweek, and the weekly trigger never turned off, so this is not a re-trigger under the repo rule. Close 236.11 and ATR14 6.97 match. SMA200 20-day slope is -0.16% (flat). A late entry into a running event is not what the pool tests.

## Names (excess vs SPY, %, raw -> shrunk, 95% CI)
| Name | Exit | Period | n | raw -> shrunk | CI | beat SPY | vs sector | vs alt ETF | vs peers |
|---|---|---|---|---|---|---|---|---|---|
| APPF | T20 | OOS | 15 | -2.1 -> -1.2 | [-6.5, +2.3] | 6/15 | -3.0 (XLK) | -2.3 (IGV) | -1.4 |
| APPF | STATE | OOS | 15 | -2.4 -> -1.8 | [-6.2, +2.8] | 2/15 | -2.7 | -2.4 | -2.0 |
| APPF | T20 | IS | 12 | -0.1 -> 0.0 | [-5.3, +4.5] | 6/12 | -0.7 | -0.5 | +0.8 |
| APPF | STATE | IS | 12 | +7.5 -> +2.5 | [-5.0, +25.5] | 5/12 | +5.4 | +5.1 | +6.0 |
| DHR | T20 | OOS | 6 | +0.2 -> -0.2 | [-5.7, +5.1] | 4/6 | -1.1 (XLV) | -2.6 (IHI) | +0.7 |
| DHR | STATE | OOS | 5 | -5.7 -> -2.4 | [-7.6, -4.0] | 0/5 | -2.1 | -2.9 | -0.6 |
| DHR | T20 | IS | 27 | +1.6 -> +1.2 | [0.0, +3.1] | 19/27 | +1.5 | +1.2 | +0.9 |
| DHR | STATE | IS | 27 | +2.7 -> +1.4 | [-1.3, +8.6] | 11/27 | +3.8 | +2.7 | +3.2 |

WS pool vs SPY: OOS T20 -0.33 / STATE -1.02 (n=16,939 / 16,888); IS +0.19 / -0.06.
Peers: APPF = TYL, GWRE, MANH, PCTY, PAYC; DHR = TMO, A, WAT, MTD, IQV (current names). Peer and alt-ETF excess are shrunk toward 0.
- APPF: the sector map XLK is correct (GICS application software); IGV is the tighter benchmark and gives the same answer. STATE flips sign from IS to OOS (+7.5 to -2.4), and the IS figure rests on one +37% 2023 trend. Since 2024-12 there have been five events; all five STATE trades lagged SPY, mostly on 10-17 day holds (a choppy trigger). Two T20 trades lost 16-18% (2025-01 and 2025-09 events).
- DHR: STATE OOS lost to SPY 0/5, and the CI excludes 0. OOS T20 is flat (n=6, CI spans 0). Per [[bt-2026-10-29-earnings-in-hold-and-vetoes]], this is a size tilt, not a veto. The IS positive (T20 +1.6, 19/27) did not carry into OOS.

## WS-pool conditionals (diff vs pool, x_spy, %, joint week-block bootstrap)
Definitions (signal-close data only; no lookahead):
- **a1:** SMA200d 20-session slope <= 0. **a2:** slope <= +0.5%. **a3:** |slope| <= 0.5% (flat band only).
- **b (re-trigger after a failed break):** the repo WS has no pullback level, so I used the repo's own state. A prior WS event no more than N weeks before the current event means the trigger turned off in between (the break failed). b1 = any such re-trigger. b2 = b1 and the prior STATE trade lost. b3 = b1 and a daily close fell below the prior event's entry open. N = 4 and 8.

| Test | OOS n | OOS T20 diff [CI] | OOS STATE diff [CI] | IS T20 diff | IS STATE diff |
|---|---|---|---|---|---|
| a1 slope<=0 | 2,279 | -0.25 [-0.75, +0.25] | -0.18 [-0.75, +0.37] | -0.18 | **+0.90** [+0.27, +1.47] |
| a2 slope<=+0.5% | 4,030 | -0.25 [-0.64, +0.12] | -0.34 [-0.76, +0.04] | -0.24 | +0.62 [+0.16, +1.05] |
| a3 flat band | 2,945 | **-0.39** [-0.77, -0.03] | **-0.48** [-0.87, -0.12] | -0.41 [-0.89, -0.02] | +0.20 |
| b1 N=4 | 3,317 | 0.00 | +0.16 | +0.20 | +0.09 |
| b2 N=4 | 3,083 | -0.02 | +0.12 | +0.22 | +0.05 |
| b3 N=4 | 3,261 | +0.01 | +0.15 | +0.20 | +0.05 |
| b1 N=8 | 6,734 | +0.22 [-0.05, +0.45] | **+0.29** [+0.02, +0.56] | +0.07 | -0.03 |
| b2 N=8 | 6,011 | +0.18 | +0.24 | +0.05 | -0.03 |
| b3 N=8 | 6,554 | +0.19 | +0.24 | +0.04 | -0.06 |

Holm across 18 OOS tests: none significant. The best is a3 STATE, adj p = 0.21. Holm across 18 IS tests: none (a1 STATE, adj p = 0.14).
- Flat SMA200 (a3) is the only consistent sign: T20 is about -0.4 in both IS and OOS (ALL p = 0.005 unadjusted). It is weak, and it does not survive correction. A declining SMA200 (a1) is not worse; in IS it was better on STATE. Read this as "flat is a mild negative", not "not rising is bad".
- Re-triggers are not worse; at N=8 they are slightly better OOS. The "failed break" story has no support as a negative.
- Where today's names sit: APPF is in a1 and a3 (flat/declining) and is not a re-trigger (prior event 2025-09-19). DHR is in a1 and a3, and is not an event at all.

## Pool portfolio context (unchanged from [[bt-2026-11-02-debate-candidates]]; same pool file)
WS T20 OOS 2022-01-03..2026-10-30: CAGR +4.4%, Sharpe 0.34, max DD -24.0%, win rate 50.0%, 16,939 trades, exposure 97%. SPY: +11.6% / 0.72 / -24.5%.

## Flags
- **Lookahead:** none in the features (slope and prior-event state are known at the signal close). The DHR entry today is a late continuation, not a tested event entry. APPF is 2-3 sessions late.
- **Survivorship:** the pool and peers are current SP1500 names; delisted names are missing. The pool signals end 2026-09-11 (cache).
- **Small n:** APPF n=15/12, DHR OOS n=5-6. Per-name CIs span 0 except DHR STATE OOS.
- **Overfitting:** 9 conditions x 2 exits x 2 periods were tested, with thresholds chosen ad hoc (0.5% band, N=4/8). Nothing survives Holm. The a3 sign agreement between IS and OOS is the only thing worth a shadow look.
- **Costs:** 0.34% RT, no extra slippage. APPF is mid-cap software with wider spreads on earnings gaps.
