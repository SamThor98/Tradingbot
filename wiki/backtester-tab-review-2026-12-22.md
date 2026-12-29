---
source: schwab_skill/.tab_agent_reviews/backtest-0388716e179a.backtester-notes.md
created: 2026-12-22
updated: 2026-12-22
tags: [backtest, tab-agent, review, strategy_chat]
---

# Backtester Tab-Agent Review: backtest-0388716e179a (2026-12-22)

**Hypothesis:** Overnight lab candidate `backtest-0388716e179a` (`backtest-g1-c4-crossover`, operator `crossover`, parent `9149099c62d3`) for `backtest / strategy_chat` improves 20-trading-day scale-out Sortino over live while respecting the -20% max drawdown guardrail.

**Setup:** Second review under Sam's tab-agent review duty. Quant already wrote `backtest-0388716e179a.verdict.json` (reject), so independent notes were written to `D:\TradingBot\schwab_skill\.tab_agent_reviews\backtest-0388716e179a.backtester-notes.md` without overwriting quant's verdict. Evaluated on the archived `2026-12-19.json` overnight lab report (20-trading-day scale-out book, long only, cash = 0%, 34 bps round-trip friction) against SPY price return (`eod_extra/SPY.parquet`) over the exact train and holdout windows.

**Result:**
- Live shadow sample: **0** rows in `.tab_agent_attributions.jsonl` for `backtest` / `0388716e179a` / `9149099c62d3` (out of 2,532 total rows).
- Train (2015-10-16 to 2026-09-02, 40 cases = 30 pre-cutoff + 10 post-cutoff): shadow took **12** longs (30.0% case exposure; daily curve not archived after `state.json` rolled to `2026-12-21`), lab-adjusted Sortino **-0.284**, max DD -17.71%, smoothness 0.011, win rate 41.7% (5/12), avg trade +0.19% vs live 14 longs (10.3% day exposure), -2.64% CAGR, Sharpe -1.77, Sortino -2.060, max DD -24.97%, smoothness 0.691, win rate 21.4% (3/14), avg trade -0.54%. SPY (price return, same window): +13.00% CAGR, Sharpe +0.78, Sortino +1.09, max DD -34.10%.
- Holdout (2026-10-09 to 2026-12-18, 50 trading days, 40 live cases): shadow took **8** longs (20.0% case exposure), lab-adjusted Sortino **-7.129**, max DD -3.63%, smoothness 0.301, win rate 37.5% (3/8), avg trade -0.43% vs live 9 longs (60.0% day exposure), -16.86% ann. CAGR, Sharpe -7.65, Sortino -7.699, max DD -4.85%, smoothness 0.497, win rate 33.3% (3/9), avg trade -0.73%. SPY (price return, same window): -6.57% total (-29.51% ann. CAGR), Sharpe -1.30, Sortino -1.76, max DD -11.56%.
- Flags: small n (12 train / 8 holdout longs, both < 30; 0 live attributions), M = 16 multiple-testing selection bias across 2 generations (15 failed gates), 30/40 train cases pre-LLM cutoff, negative Sortino on both splits, sharp smoothness degradation, missing archived candidate daily-MTM curve, and broken prompt text leaking raw LLM meta-prefix (`"Failure mode: ... Revised prompt: ..."`) while hardcoding `max 8 positions` against `max_names_unlimited = true`.

**Verdict:** reject (agrees with quant). Not significant; negative Sortino on both splits and malformed prompt. Compare [[backtester-tab-review-2026-12-18]], [[backtester-tab-review-2026-11-16]], and [[backtester-tab-review-2026-11-09]].
