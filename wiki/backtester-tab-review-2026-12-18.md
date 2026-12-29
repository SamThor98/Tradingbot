---
source: schwab_skill/.tab_agent_reviews (tab-agent review request)
created: 2026-12-18
updated: 2026-12-18
tags: [backtester, tab-agent-review, verdict]
---
# Tab-agent review: backtest-af46217c36e5 (2026-12-18)

**Hypothesis:** the shadow `strategy_chat` prompt (`af46217c36e5`, overnight lab `backtest-g0-c4-tighten_cash`) beats live `9149099c62d3` on the Sortino of the 20-day scale-out book (long only, cash = 0%, block past -20% max DD).

**Setup:** review request in `.tab_agent_reviews/backtest-af46217c36e5.json`. Quant already wrote a `reject` verdict, so I left `backtest-af46217c36e5.verdict.json` untouched and added `backtest-af46217c36e5.backtester-notes.md`. Independently verified `.tab_agent_attributions.jsonl`, `.tab_agent_lab/state.json` daily-MTM curves (34 bps round-trip cost, `next_open` entry), and SPY over the exact same train and holdout windows.

**Result:**
- Live shadow sample: **0** rows in `.tab_agent_attributions.jsonl` for `backtest` / `af46217c36e5` / `9149099c62d3`. All figures come from the overnight lab's 40-case train / 40-case holdout subsample.
- Train (2015-10-16 to 2026-09-02, 40 cases): shadow took 20 longs (14.8% time exposure), +1.26% CAGR, Sharpe +0.91, Sortino +1.52 raw / +0.701 lab-penalized, max DD -10.78%, win rate 45.0% (9/20) vs live 16 longs (11.9% exposure), -0.91% CAGR, Sharpe -0.57, Sortino -0.747, max DD -17.95%, win rate 37.5% (6/16). SPY over the same window: +14.85% CAGR, Sharpe +0.87, Sortino +1.23, max DD -33.72%. Shadow's train Sortino was driven by 3 post-cutoff longs (Sortino +13.29); on the 30 pre-cutoff cases its lab Sortino was -0.515.
- Holdout (2026-10-08 to 2026-12-17, 50 trading days, 40 cases): shadow took 11 longs (60.0% exposure), -2.07% total (-10.00% ann. CAGR), Sharpe -5.52, Sortino -6.30 raw / -7.118 lab-penalized, max DD -2.33%, win rate 27.3% (3/11) vs live 11 longs, -3.04% total (-14.42% ann. CAGR), Sharpe -9.91, Sortino -8.689, max DD -3.22%, win rate 27.3% (3/11). SPY over the same window: -7.08% total, Sortino -1.92, max DD -11.56%.
- Flags: small n (20 train / 11 holdout longs, both < 30), M = 8 candidate selection bias, 30/40 train cases pre-LLM cutoff, negative `selection_vs_pool` (-0.34%) after costs, and a broken prompt that leaks raw LLM meta-prefix (`"Failure mode: ... Revised prompt: ..."`) into `strategy_chat`.

**Verdict:** reject (agrees with quant). Not significant; holdout collapses to -7.12 Sortino and prompt text is malformed. Compare [[backtester-tab-review-2026-11-16]] and [[backtester-tab-review-2026-11-09]]. See [[index]].
