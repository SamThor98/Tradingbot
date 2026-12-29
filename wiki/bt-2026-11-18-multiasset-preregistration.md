---
source: experiments/backtester/multiasset_2026_11_18/
created: 2026-11-18
updated: 2026-11-18
title: "Backtest 2026-11-18: multi-asset diversification + trend pre-registration"
type: backtest
tags: [backtest, allocation, multi-asset, trend, risk-parity, dual-momentum, pre-registration, holdout]
---
# Multi-asset diversification + trend pre-registration (2026-11-18)

> Written before any variant result was computed. Only data checks and the SPY TR reproduction had run. `preregistration.json` sha256 `113bfa92b166a9f9bc24777fe5e3080ec9e6c5c4ede0b802c22f3b615b7d8683` (2026-11-18 00:25:06 CST); `ma.py` sha256 `4e539225cea6f2c38b8b65acbaf8edb52ba8dd5563efba6ec61477f7d2637880`.

Related: [[bt-2026-11-17-alloc-search]] (SPY/T-bill + vol-target; book gate FAIL), [[quant-2026-11-17-alloc-search-review]] (lesson: compare against a constant SPY/BIL mix at the same exposure), [[bt-2026-11-17-edge-search]], [[rulebook-2026-11-17]] (current plan: SPY buy-and-hold TR), [[bt-2026-11-18-insider-clusters]], [[bt-2026-11-17-earnings-drift]].

## Hypothesis
Holding several low-correlation asset classes (US/intl/EM equity, intermediate and long Treasuries, gold, commodities), optionally with a trend exit, gives a better risk-adjusted return than SPY TR, and beats a constant SPY/BIL mix at the same equity exposure (so lower exposure plus T-bill yield is not counted as edge). Prior: 2015-21 was a US-equity-dominant era (SPY Sortino 1.21) and 2022 was a joint stock-bond crash, so the bar is high; diversifiers more plausibly cut drawdowns than beat SPY on Sortino.

## Data
- Cache check: Schwab cache has SPY/QQQ/IWM only. Pulled 10 free Yahoo series (SPY, EFA, EEM, TLT, IEF, SHY, GLD, DBC, VNQ, BIL), 2026-11-18 00:20:37-00:20:41 CST. Log: `FETCH_LOG.md`.
- TR for every asset = (Close + Dividends + Capital Gains)/prior Close - 1, the `rerun_tr_1123.py` convention. Yahoo SPY TR reproduces the cache reference: train 14.85% / Sortino 1.209 / -33.7%; 2022+ 11.01% / 0.993 / -24.5%.
- Checks: no missing days or bad opens; splits handled (largest daily moves are 2008-10-13 crash days); monthly 2015-21 correlation SPY-IEF -0.37, SPY-GLD 0.02, SPY-DBC 0.53, SPY-EFA 0.87.
- 2008 coverage: all 7 assets have 10-month SMA and 12-month history from 2007-02-28; BIL starts 2007-05-30.

## Variants (7; cumulative trial count 326 + 7 = 333)
- **V1_6040**: 60% SPY / 40% IEF, monthly rebalance. Reason: classic stock/bond benchmark; tests whether bonds beat cash as the diversifier.
- **V2_EW7**: 1/7 each of SPY, EFA, EEM, IEF, TLT, GLD, DBC, monthly. Reason: naive diversification across 4 asset classes (equity, duration, gold, commodities).
- **V3_RP7**: Inverse 60-session vol (daily log TR, through month-end close) on the same 7, normalized to 100%, no leverage, monthly. Reason: equalize risk contribution so bonds and gold are not swamped by equity vol.
- **V4_EW7_TF**: V2, but any asset whose month-end TR index <= its 10-month SMA of month-end TR values goes to BIL (Faber GTAA). Reason: documented trend filter that sidestepped 2008.
- **V5_RP7_TF**: V3 weights, then the same per-asset 10-month SMA filter; failing slices go to BIL (no renormalization). Reason: risk balance plus trend exit.
- **V6_DUALMOM**: Monthly: 100% SPY if SPY 12m TR > EFA 12m TR and > BIL 12m TR; else 100% EFA if EFA 12m TR > BIL 12m TR; else 100% IEF (Antonacci-style, rules exactly as briefed). BIL 12m uses SHY 12m TR where BIL lacks 12 months (before 2008-05-30; diagnostic window only).
- **V7_TOP3_TF**: Optional 7th: rank the 7 by mean of 1/3/6/12-month TR; hold the top 3 at 1/3 each, each slice only if above its 10-month SMA, else BIL (Faber GTAA 'aggressive'). Reason: adds cross-asset relative momentum, the main documented return source in multi-asset trend, while keeping the same trend exit.

## Rules
- Signals at each month-end close (last session of the month); trade at the next session's open. Holdings drift between rebalances. Overnight leg: (Open_d + Div_d)/Close_{d-1}; intraday leg: Close_d/Open_d. BIL earns its full-day TR and is the cash leg. Start of each run: 100% BIL, first trade at the first open of the window.
- Costs: base 0.05% of traded notional per non-BIL leg; stress 0.17% (0.34% round trip).
- Metrics per era: CAGR, Sortino, Sharpe, max DD, worst calendar year, turnover, average equity exposure (SPY+EFA+EEM).
- Benchmarks: SPY TR; **exposure-matched SPY/BIL mix** at the variant's average equity exposure in the same window (gate); vol-matched SPY/BIL mix (info).

## Eras
- Train (selection only): 2015-01-02..2021-12-31.
- Holdout, run once: 2022-01-03..2026-11-17, sliced into bear_rates 2022-01-03..2023-12-29 and recent_current 2024-01-02+.
- Diagnostic (never selection, run only after the train freeze): 2007-07-02..2014-12-31 and 2007-10-01..2009-12-31 (GFC).

## Selection and gate
- Train only, base cost. Eligible = Sortino > SPY TR train Sortino (1.209) AND > its eqmatch mix train Sortino. Finalists = top 2 eligible by Sortino. If none eligible: STOP, no holdout run.
- Freeze: `frozen_<id>.json` + `finalists_manifest.json` (sha256) before any holdout code runs.
- Holdout gate: PASS requires, at base cost on 2022-01-03..2026-11-17: Sortino > SPY TR AND > eqmatch mix (point estimates) AND Holm-adjusted one-sided p < 0.05 vs each benchmark (Holm across finalists, per benchmark; p = worse of circular week-block bootstrap L=5 and L=20 sessions, 10,000 reps, seed 20261118). Stress cost reported; a flip at stress is flagged. Deflated Sharpe of daily excess vs SPY reported at cumulative N = 326 + 7 = 333 (SR0 from the train cross-variant variance of excess Sharpe).
- Regime note: 2022 was a joint stock-bond crash (SPY TR -18%, IEF ~-15%, TLT ~-31%); bond-heavy diversifiers are expected to look bad in bear_rates. That is a known prior, not an excuse: the gate is on the full 2022+ window.
- Early stop: nothing eligible on train means no holdout run.

## Permissions and scope
Free read-only Yahoo pulls under Sam's 2026-11-17 23:59 CT approval. No paid data, no .env, no order, execution, app or config code. Results page: [[bt-2026-11-18-multiasset]].

---

*Last compiled: 2026-11-18*
