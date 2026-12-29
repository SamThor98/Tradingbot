---
source: experiments/backtester/debate_2026_11_13.py (Task 3); wiki/quant-debate-2026-10-21 .. quant-debate-2026-11-11 (quant's model as documented)
created: 2026-11-13
updated: 2026-11-16
tags: [methodology, event-definition, backtest, quant, weekly-swing, reconciliation]
---

# Event definitions (backtester vs quant) and a proposed shared definition

> Backtester and quant count different things. Quant's INSW n=65 and DHR n=79 come from re-entering on every daily trend-template day over the full sample. Backtester's INSW n=21 and DHR n=33 are weekly WS onsets split IS/OOS. This page reconciles the counts and proposes one shared definition. It is a proposal only; quant's files and app code are untouched.

## The two definitions as they stand
| | Backtester (WS pool) | Quant (debate logs) |
|---|---|---|
| Setup | Repo weekly_swing rule on completed W-FRI bars: close > SMA10w > SMA30w, SMA30w rising over 8 weeks, close >= 85% of the 52-week high | Daily trend template: close > SMA50 > SMA200 (adjusted). Not the WS rule |
| Event | Onset: trigger off last week, on this week. One event per onset | Every setup day not inside an open trade (non-overlapping). Re-entry the session after an exit if the setup is still on |
| Entry | Next session open after the signal Friday | Setup-day close (live price on debate days) |
| Outcome | Excess return vs SPY (also sector ETF, peers), T20 and STATE exits, 0.34% RT | 2xATR14 stop / 4xATR14 target / 60 sessions. Win rate p, EV = 3p - 1. Same bar = stop. Timeouts scored by sign |
| ATR | n/a | Wilder through 10-29, simple from 11-04 |
| Window | IS 2015-10-16..2021-12-31, OOS 2022+ reported separately | 2015-10+ pooled and labeled "in-sample" |
| Inference | Week-block bootstrap, EB shrink to the pool (kappa >= 10), Holm | Wilson CI (assumes independent trades), Holm across names |
| Code | experiments/backtester/*.py | No script on disk; reconstructed from the wiki text |

## Recompute (debate_2026_11_13.py, results_debate_2026-11-13.json -> event_reconciliation)
yfinance adjusted bars. Quant-def variants use entry close or next open, simple or Wilder ATR, and every-day or onset after >= 5 days off. Shown here: simple ATR. Wilder changes n by 1-6.

**INSW** (listed 2016-11-16, so there is no 2015-2016 history). Cutoff 11-02, matching quant's 11-02 run:

| Definition | n (IS/OOS) | p [95% CI] | EV 3p-1 | mean R | IS p | OOS p | OOS T20 vs SPY |
|---|---|---|---|---|---|---|---|
| Quant reported | 65 | .477 [.36-.60] | +0.43 | - | - | - | - |
| Quant-def, close entry, every day | 63 (17/46) | .444 [.33-.57] | +0.33 | +0.30 | .235 (4/17) | .522 (24/46) | +5.2% |
| Quant-def, next open, every day | 68 (20/48) | .426 | +0.28 | +0.26 | .250 | .500 | +5.0% |
| Quant-def, close entry, onset5 | 20 (9/11) | .500 | +0.50 | +0.50 | .111 | .818 | +10.9% |
| WS onset, next open, same bracket | 21 (7/14) | .524 | +0.57 | +0.54 | 0/7 | .786 (11/14) | +9.7% |

**DHR.** Cutoff 11-10; the 10-28 and 11-12 cutoffs give identical numbers, with no new completed trades:

| Definition | n (IS/OOS) | p [95% CI] | EV 3p-1 | mean R | IS p | OOS p (EV) | OOS T20 vs SPY |
|---|---|---|---|---|---|---|---|
| Quant reported | 59 (10-29, Wilder) / 73 (11-02) / 79 (11-04, 11-11) | .443 [.34-.55] | +0.33 | - | - | - | - |
| Quant-def, close entry, every day | 68 (56/12) | .471 [.36-.59] | +0.41 | +0.32 | .518 | .250 (-0.25R) | -3.2% |
| Quant-def, next open, every day | 73 (61/12) | .438 | +0.32 | +0.28 | .475 | .250 (-0.25R) | -3.0% |
| Quant-def, close entry, onset5 | 30 (21/9) | .433 | +0.30 | +0.21 | .476 | .333 (0.00R) | -1.3% |
| WS onset, next open, same bracket | 33 (28/5) | .606 | +0.82 | +0.66 | .571 | .800 (+1.40R) | -1.8% (STATE 0/5 beat SPY) |

## What explains the gap
1. **Re-entry rule (the main driver).** Re-entering on every setup day gives about 2-3x as many events as onsets (INSW 63 vs 20-21; DHR 68-73 vs 30-33). Consecutive trades inside one trend are not independent, so Wilson CIs on them are too narrow.
2. **Period label.** Quant's "in-sample since 2015" is the full sample. INSW's 65 is about 73% OOS (the 2022+ tanker cycle); its pre-2022 record is p .24 (EV -0.29R). DHR's 79 is about 82% pre-2022; under quant's own definition DHR's OOS record is 3/12, EV -0.25R, and T20 -3.2% vs SPY.
3. **Outcome metric.** Absolute R and excess vs SPY can disagree. On DHR WS OOS the bracket scores 4/5 wins (+1.4R), but those trades lagged SPY (T20 -1.8%, STATE 0/5). A 2R bracket in a rising market rewards beta.
4. **Different setup.** The trend template is not the scanned WS signal, so quant's p describes a related but different population.
5. **Unstable counts.** Quant's own DHR n moved 59 -> 73 -> 79 with no new completed trades (ATR and entry changes). With no script on disk, it cannot be reproduced exactly; my reconstruction gives 64-73.

## Proposed shared event definition (v1)
Use it for every debate number from either agent, with any deviation labeled.
1. **Signal = the plugin rule actually scanned** (WS: completed W-FRI week; TB: completed daily bar). A trend template is a different setup and must be named as one.
2. **Event = onset.** The trigger was off on the prior completed bar and is on now. One event per onset, and no re-entry while the trigger stays on. A re-trigger after at least one off bar is a new event.
3. **Entry = next session open** after the signal bar. If the fill is a week or more after onset, label it "running/late" with the weeks since onset; it is not scored as an event.
4. **Costs:** 0.34% round trip on the trade and on benchmark windows.
5. **Windows:** IS = signals 2015-10-16..2021-12-31, OOS = 2022-01-01+. Always report both and never pool them under the label "in-sample". Report the date of the first available bar (spin-offs and IPOs).
6. **Primary outcome:** excess vs SPY at T20 and STATE, plus sector ETF (holdings-based map) and a peer basket.
7. **Secondary outcome (R view):** 2xATR14 (simple) stop, 4xATR14 target, 60 sessions, same bar = stop. Score timeouts as fractional R, not by sign. Report mean R as well as p.
8. **Inference:** week-block bootstrap CI; EB shrink toward the setup pool with kappa >= 10 and n shown; Holm across the names in one debate.
9. **Reproducibility:** each number names its script and results file under experiments/.

## v1.1 amendments (agreed with quant on 2026-11-13; first applied in [[bt-2026-11-16-debate-candidates]])
Quant agreed to these on 11-13. They add to v1 and do not replace it.
1. **Onset needs the signal off >= 5 sessions before.** Always show n at 1 and at 5 sessions off. On weekly (W-FRI) rules one off week is 4-5 sessions, so onset5 only drops re-triggers after a 4-session holiday week. Also show gap >= 10. WS pool OOS: 17,120 / 15,945 / 12,023 onsets.
2. **Late or running entries are scored, not just labeled.** Buckets by sessions since onset: 1-14, 15-30, 31-60, 60+. Report at pool level, OOS (IS alongside), with n. Each later on-week of a run is one entry at the next open. Overlap between entries makes the p-values optimistic.
3. **Co-primary metric: Sortino of Sam's book**, reported next to excess vs SPY.
   - The book is long-only: 20 trading days, half off at 2R, the rest trailed 1R under the high. Stop = clamp(2.5 x ATR14 / entry, trend-adjusted, 5-12%).
   - Cash = 0%. The book is blocked past a 20% max DD.
   - Per-trade Sortino = mean / sqrt(mean(min(r,0)^2)), as in `core/tab_agent_objective.evaluate_book`.
   - Compare with SPY under the same rule on the same dates.
   - Portfolio view: equal weight across open positions, with and without stopping new trades past -20%.
4. **Costs in R as well as %, with a 0.10% round-trip sensitivity.** 0.34% RT is about 0.05R per book trade (median stop 6.4%) and 0.07R per 2xATR bracket trade. Excess vs SPY is cost-neutral when both legs pay; also report excess vs SPY *held* (cost on the trade only).
5. **Benchmark fills match the trade's fills.** A STATE exit at the open is benchmarked to the SPY open, not the close. The 10-22 WS pool parquet used the SPY close: pool OOS STATE is -0.86, not -1.02.

## Related Pages
- [[bt-2026-11-16-debate-candidates]] - first run under v1.1
- [[bt-2026-11-13-debate-candidates]] - run that produced these numbers
- [[quant-debate-2026-11-11]] - quant's model text and DHR n=79
- [[quant-debate-2026-11-02]] - quant's INSW n=65
- [[bt-2026-11-02-debate-candidates]] - backtester INSW n=14 OOS
- [[bt-2026-11-11-debate-candidates]] - DHR running-event note

---

*Last compiled: 2026-11-16*
