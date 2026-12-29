---
source: experiments/backtester/debate_2026_11_04.py
created: 2026-11-04
updated: 2026-11-04
title: "Backtest 2026-11-04: debate candidates (PTEN WS, RAL TB) + TB stretch x earnings-gap"
date: 2026-11-04
type: backtest
tags: [backtest, weekly_swing, trend_breakout, debate, earnings, stretch]
---
# Debate candidates 2026-11-04

Script `experiments/backtester/debate_2026_11_04.py`; results `results_debate_2026-11-04.json`. Prices through 2026-11-03 close. Method as [[bt-2026-11-02-debate-candidates]]: next-open entry, 0.34% RT, IS 2015-2021 / OOS 2022+, EB shrink to setup pool (kappa>=10), week-block bootstrap. OKTA/DHR reused from 11-02 (data through 10-30).

## Names (OOS 2022+, excess vs SPY, raw / shrunk, 95% CI)
| Name | Setup | Exit | n | raw | shrunk | CI | vs sector | vs peers |
|---|---|---|---|---|---|---|---|---|
| PTEN | WS | T20 | 8 | +2.4 | +0.6 | [-9.3, +13.7] | +0.2 (XLE) | +0.3 |
| PTEN | WS | STATE | 8 | +2.3 | +0.3 | [-9.3, +15.5] | +1.3 | +1.0 |
| RAL | TB | T20 | 4 | -1.7 | -0.9 | [-6.7, +7.6] | +1.1 (XLK) | -2.1 |
| RAL | TB | STATE | 5 | -2.3 | -1.1 | [-6.0, +1.7] | +2.1 | -3.2 |
| OKTA | WS | T20 | 9 | +2.0 | +0.6 | [-5.8, +10.0] | +0.6 | -0.6 |
| OKTA | WS | STATE | 9 | -3.7 | -2.2 | [-8.3, +1.8] | -3.3 | -5.6 |
| DHR | WS | T20 | 5 | -1.8 | -0.7 | [-7.6, +2.4] | -0.6 | +1.1 |
| DHR | WS | STATE | 5 | -5.7 | -2.4 | [-7.6, -4.0] | -2.1 | -0.6 |

Pools OOS vs SPY: WS T20 -0.33 / STATE -1.02; TB T20 -0.58 / STATE -0.53.
- PTEN: IS T20 +6.7 (n=8), but CIs span zero both periods; peers (HP, NBR, PDS, RIG, VAL) absorb nearly all of it -> drilling beta. Stage 2 off today, last WS week 10-23.
- RAL: Fortive spinoff, first bar 2025-06-25, no IS. n=4-5: too small to judge. Map XLK; XLI alt gives -0.8 T20 / -2.6 STATE. Repo rule reproduces TB event 2026-10-28; stretch over 50d at 11-03 close is +5.1%, not ~10%.
- None clears its pool. DHR STATE 0/5 is a size tilt per [[bt-2026-10-29-earnings-in-hold-and-vetoes]], not a veto.

## Stretch x earnings gap (TB pool, TB-only weeks)
Earnings gap = >=+5% open gap on an earnings reaction day (EDGAR/yf dates, 99.5% event coverage) within the 20 sessions up to and including the signal day. Diff vs pool with week-block CI. OOS 2022+, T20 / STATE (%):
| Subset | n | T20 mean | T20 diff [CI] | STATE diff [CI] |
|---|---|---|---|---|
| stretch 8-12% (all) | 4022 | -0.39 | +0.19 [-0.11, +0.48] | +0.23 [-0.09, +0.57] |
| stretch 8-12% & egap20 | 209 | -0.92 | -0.35 [-1.34, +0.65] | -0.34 [-1.42, +0.70] |
| stretch 8-12% & egap10 | 97 | -1.36 | -0.79 [-2.09, +0.44] | -1.09 [-2.72, +0.35] |
| >=8% & egap20 | 575 | -0.75 | -0.18 [-1.03, +0.67] | -0.51 [-1.33, +0.29] |
| egap20 any stretch | 923 | -0.86 | -0.28 [-0.96, +0.39] | -0.49 [-1.07, +0.09] |
| stretch <5% / 5-8% / >12% | | | -0.07 / -0.08 / +0.16 | +0.01 / -0.06 / -0.20 |
IS 2015-2021: 8-12% & egap20 n=209, T20 +0.95 [+0.10, +1.82] vs pool; 5-8% & egap20 +1.34 -> sign flips OOS. Stretch alone: no effect in either period.

Verdict: a ~10% stretched post-earnings-gap TB entry is no better than the pool; OOS point estimates are worse (-0.3 to -1.1) but not significant. The IS positive is not robust.

Caveats: survivorship (current-constituent universe, delisted names missing); peer baskets are current names; many conditional cells tested, none OOS-significant; no extra slippage for earnings-gap spreads; RAL n too small.