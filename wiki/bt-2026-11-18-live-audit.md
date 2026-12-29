---
source: experiments/backtester/live_audit_2026_11_18/
created: 2026-11-18
updated: 2026-11-18
title: "Live/paper audit 2026-11-18: does the TradingBot system beat SPY on its own records?"
type: backtest
tags: [backtester, audit, tab-agent, scanner, debate, live, metrics, process]
---
# Live/paper audit (2026-11-18)

> **No verdict possible. There is no live track record.** Real fills: 2 (MGY buy 2026-03-30, no recorded exit; SNA buy+sell 2026-07-06 at the same price). Everything else is labeled paper outcomes from ONE signal window (scans 2026-10-06..10-20, 10 days, 3 weeks), in which SPY fell (20-session mean -2.9%; 10-05 to 11-17 -5.5%). Per signal, the scan beat SPY by +4.3% net, but that is one down-market regime with overlapping trades. The tab layer subtracts value vs simply buying every scan: institutional_trend, retail_fomo, and debate picked the worse half. Only mean_reversion selected better. Nothing is significant at the week level, because there are only 2-3 week clusters. The digest Sortinos are not comparable to SPY's 0.99.

Read-only. No app, config, or order code was touched, and there were no network calls. Data: schwab_skill/decision_packets.json (resolved 20-day scale-out labels), .tab_agent_replay.jsonl, .tab_agent_attributions.jsonl, .trade_outcomes.json, .tab_agent_digest/2026-11-17.md, and local SPY (experiments/backtester/multiasset_2026_11_18/raw, fetched 11-18). The benchmark is SPY adjusted close from the prior close to session 20, matched to each signal date. Costs: 0.34% round trip subtracted (the labels have none). Shrinkage is toward the scan pool (net excess +4.34%), with w = n/(n+10).

## Per component vs SPY (clean window 2026-10-01+, net 0.34%)
| Component | n (days/wks) | mean net | win | SPY 20d | excess net | CI week / day | shrunk | selection vs same-day pool (day CI) |
|---|---|---|---|---|---|---|---|---|
| Scanner, every signal | 421 (10/3) | +1.46% | 57% | -2.87% | +4.34% | 3.5..5.2 / 2.8..5.9 | +4.34 | n/a (it is the pool) |
| scanner trend_breakout | 359 (9/3) | +1.06% | 55% | -2.77% | +3.84% | 3.3..4.4 / 2.3..5.4 | +3.85 | |
| scanner breakout_confirm | 28 (4/1) | +4.72% | 68% | -3.64% | +8.36% | - / -3.2..19.9 | +7.30 | |
| scanner weekly_swing | 24 (1/1) | +4.38% | 75% | -3.46% | +7.85% | - / - | +6.81 | |
| scanner gap_and_go / breakout / range_exp | 2 / 0* / 8 | -10.4% / - / +2.1% | | | | small n | | |
| today/institutional_trend longs | 168 of 286 (5/2) | +0.12% | 47% | -3.21% | +3.32% | -4.2..10.9 / 0.4..6.3 | +3.38 | **-0.84%** (-1.90..+0.22); its skips made +2.83% |
| today/mean_reversion longs | 60 of 278 (5/2) | +2.76% | 62% | -3.11% | +5.87% | 1.0..10.7 / 3.5..8.3 | +5.65 | **+1.56%** (-0.15..+3.26) |
| today/retail_fomo longs | 223 of 286 (5/2) | +0.63% | 51% | -3.34% | +3.96% | -8.3..16.3 / 0.7..7.2 | +3.98 | **-0.45%** (-1.21..+0.30); its skips made +3.10% |
| debate/combination longs | 20 of 244 (5/2) | -1.83% | 40% | -3.17% | +1.34% | -2.7..5.4 / -7.3..9.9 | +2.34 | **-3.07%** (-12.9..+6.8) |
| research/verdict_rules longs | 1 of 286 | -8.21% | 0% | -2.93% | -5.27% | - | +3.46 | 5 of the digest's 6 longs were AAPL fixtures |
| system/confidence_wording | 0 of 420 | cash | - | - | - | - | - | never trades (p_up stated 0.18-0.33, realized 0.47-0.80) |
| Real fills (.trade_outcomes.json) | 2 real + 3 test rows | - | - | - | - | - | - | no closed real trade with P/L |

*The 10 "breakout" packets were before October or are not in the clean window. Replay rows only cover 5 dates (10-06..10-12). Exit mix (scanner): 190 horizon, 156 stop, 75 trail.

## How the digest Sortino is computed (core/tab_agent_objective.py evaluate_book)
- **Per row, not a book.** It takes mean / downside deviation of each row's 20-day scale-out % return. It is not annualized, and cash rows (0%) count in n.
- **Max DD is serial compounding.** Rows are sorted by date and compounded one after another at weight 0.5 (replay_weight). About 170 concurrent October trades become a chain, so -47.8% / -41.3% are artifacts, not portfolio drawdowns. Compounding all 421 scan signals serially gives -66%.
- **No costs.** realized_slippage_bps is null on every packet. Entry is the scan quote (about 08:28 CT, roughly the prior close), not the next open. Stops fill at the stop price even on gap-downs (optimistic). The same-bar stop-before-target rule is conservative.
- **Replication.** I reproduced the digest exactly (0.095 / 0.256 / 0.173 / 0.114 / -0.066; DD -0.478 / -0.162 / -0.413). Ex-fixtures they are 0.055 / 0.274 / 0.141 / -0.059 / -0.067. The **same formula on SPY's 20-day return for the same rows gives -0.70 / -0.41 / -0.80 / -0.06 / -0.26**. Under a like-for-like metric the tabs "beat" SPY in this window only because SPY fell. **They are not comparable to SPY TR Sortino 0.99**, which is an annualized daily book.
- **System -0.229 is not a return.** A low-confidence skip contributes the NEGATIVE of the name's return to the ratio (the separation penalty). With 0 longs, a rising pool scores negative. See [[backtester-tab-review-2026-11-16]], which found the same scorer issue.
- **Every tab's edge_vs_baseline in the digest is negative** (-0.05 to -0.75). The system's own numbers say buying every scan beats every tab filter.

## Flags
- **Small n / overlap.** 421 signals but 10 dates in 3 weeks, and the replay covers 5 dates in 2 weeks. Week-clustered CIs use t(1-2 df) and are uninformative. Day-clustered CIs understate the error, because days in one week are correlated. Effective sample: about one regime.
- **Fixture contamination.** Each 306-row replay prompt includes 18 AAPL + 2 SNA test rows dated 05-28..09-03 (AAPL "20-day" returns of +36..+54% on weekend dates). The packets hold 11 more (AAPL duplicated 8x). These feed the digest and the buy-every-scan baseline. An earlier pass here (results.json, contaminated) showed institutional_trend selection CI fully below 0 only because of those weeks. It is discarded.
- **Lookahead.** The labels themselves are clean: bars stop at the horizon, and the stop is derived from bars up to entry. But the tab prompts were written 2026-11-03 and replayed 11-03/11-09 on 10-06..10-12 cases, after most of those outcomes were visible. The debate quality sweep was tuned on the same window. Treat the replay as in-sample.
- **Survivorship.** Low for the scanner (scan-time universe), but cases with missing history are silently dropped by scale_out_return.
- **Costs.** None in any recorded outcome.
- **Not yet scored.** 2,355 live today-tab attributions (2026-11-04..11-17) join 0 resolved packets. The first 20-day outcomes land about 2026-12-03. That is the first real out-of-sample test.

## Biggest drags
1. **Tab selection.** institutional_trend (-0.84%/signal vs same-day pool, 168 longs) and retail_fomo (-0.45%, 223 longs) took the worse names. Neither is significant (day CI upper +0.22 / +0.30, and only 2 week clusters).
2. **Debate.** -3.07%/signal vs pool on 20 longs. It is mostly a cash filter (8% long). Noise-level.
3. **The scorer itself.** It is fixture-contaminated, serially compounded, and cost-free. It cannot rank versions or compare to SPY, so the lab and review gates are optimizing a broken number.

## Process recommendations (Sam decides; nothing changed)
1. **Fix the metric before any promotion decision.** Use a time-correct daily book: equal weight across open positions, cash at T-bill, next-open entry, 0.34% costs, gap-aware stops. Compare it to SPY TR over the same dates, plus selection vs the same-day pool with week-clustered CI and shrinkage. Exclude quarantined fixtures. Report the system tab as calibration (Brier), not Sortino. Cursor prompt: experiments/backtester/live_audit_2026_11_18/cursor_prompt_tab_scoring_fixes.md.
2. **Size tilt, not retirement.** No component has a CI fully below 0 under honest clustering, so none is retired. Until the December live attributions resolve, give institutional_trend, retail_fomo and debate picks no size above the buy-every-scan baseline. mean_reversion is the only positive tilt (shrunk +5.65% vs pool +4.34%, selection +1.56%), at quarter size at most.
3. **Pre-register the first real OOS test now.** Score the 2026-11-04..11-17 live attributions when they resolve (about 12-03) with the fixed metric and a frozen gate: selection > 0 with a week-clustered CI excluding 0 over ≥ 8 weeks, and book Sortino ≥ SPY TR. Until a component passes, the money plan stays [[rulebook-2026-11-17]]: SPY buy-and-hold TR.

## Correction after quant review

See [[quant-2026-11-18-live-audit-review]]. The audit's main conclusions hold (no live track record; digest Sortino is not a book metric and is not comparable to SPY; tabs did not beat buy-every-scan under honest clustering). The review adds these corrections.

- **Deduped selection.** The 10-06 replay cases appear twice (11-03 and 11-09 runs). Deduped, keeping the 11-09 copy: institutional_trend **-1.12**, retail_fomo **-0.49**, mean_reversion **+1.83**, debate unchanged at -3.07. None is significant (conservative day-cluster CI includes 0 for every tab; only 5 days / 2 weeks).
- **Fills.** `.trade_outcomes.json` has 5 rows: **3 real rows on 2 tickers** (MGY buy 2026-03-30; SNA buy and sell 2026-07-06) **plus 2 test rows** (ORDER123 and O1, AAPL, no fill). No closed real trade has a P/L. The table above that said "2 real + 3 test rows" was wrong.
- **Fixture returns.** Replay fixture returns run **-5.3% to +20.3%**, not +36% to +54%. The +36% to +54% figures are in the quarantined AAPL approve-flow packets, not in the 18 AAPL + 2 SNA replay test rows. **3 of the 18 AAPL dates are weekends** (05-30, 06-27, 06-28), not all of them.
- **Quarantine file misses the 11 test packets.** Those 11 pre-October packets (10 AAPL + 1 SNA) are not in `decision_packets.fixture_quarantine.json`. A 2026-10-01 date floor or an explicit packet-ID list is required.
- **In-sample wording.** When the prompts were registered (2026-11-03 11:55 AM CST), only the 10-06 labels existed: about **17% of unique replay cases**. Treating the replay as not out-of-sample is right; "after most outcomes were visible" was too strong.
- **Recommendation 2 becomes no tilt.** mean_reversion's +1.83% per pick is 5 days in 2 weeks of one falling market, quasi-in-sample, and its CI includes 0. It is a hypothesis for OOS, not a size tilt. The money plan stays [[rulebook-2026-11-17]]: SPY buy-and-hold TR.
- **Recommendation 3, the 12-03 gate, is not feasible** until a long/skip field is logged on attributions and at least 8 weeks of picks exist (11-04..11-17 is only 3 ISO weeks; the three today prompts were attributed the same names every day). The minimum detectable effect (80% power, two-sided .05, 10 day clusters) is **1.2 / 0.8 / 2.4 points per pick** for institutional_trend / retail_fomo / mean_reversion.

The Cursor prompt at `experiments/backtester/live_audit_2026_11_18/cursor_prompt_tab_scoring_fixes.md` was revised to match.

Files: audit_v2.py, results_v2.json, audit_v2.log (clean); audit.py / results.json (first pass, fixture-contaminated, kept for the record); cursor_prompt_tab_scoring_fixes.md. Related: [[quant-2026-11-18-live-audit-review]], [[backtester-tab-review-2026-11-09]], [[backtester-tab-review-2026-11-16]], [[agent-intelligence]], [[bt-2026-11-17-edge-search]], [[bt-2026-11-18-multiasset]], [[index]].
