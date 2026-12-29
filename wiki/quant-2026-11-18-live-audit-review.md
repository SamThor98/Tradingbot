---
source: n/a (quant agent independent review of [[bt-2026-11-18-live-audit]]; experiments/backtester/live_audit_2026_11_18/ (audit_v2.py, results_v2.json, cursor_prompt_tab_scoring_fixes.md); schwab_skill/decision_packets.json, .tab_agent_replay.jsonl, .tab_agent_attributions.jsonl, .trade_outcomes.json, .tab_agent_registry.json, .tab_agent_digest/2026-11-17.md, core/tab_agent_objective.py, core/system_tab_agent.py, core/tab_agent.py; daily bars from experiments/backtester/clean_rerun_2026_11_17/price_cache; SPY TR from multiasset_2026_11_18/raw. Read-only Python piped over stdin on DESKTOP-B7O4H9H; scripts kept on the quant box /workspace/live_audit (01_replicate.py, 02_book_dups_power.py, 03_selection_system_power.py, 04_daily_book.py). Nothing written on the PC except this page and its index line.)
created: 2026-11-18
updated: 2026-11-18
title: "Quant review 2026-11-18: live/paper audit, evaluate_book Sortino, fixtures, 12-03 gate"
type: review
tags: [quant, review, audit, tab-agent, scanner, metrics, sortino, drawdown, fixtures, duplicates, calibration, power, process]
---

# Quant review: live/paper audit (2026-11-18)

> **Verdict: the audit's main conclusions hold, and the scorer is worse than it says.** I rebuilt every key number from the raw files with my own code and matched them: 421 clean signals, pool excess +4.335% net, the digest Sortinos/max DDs (0.095/0.256/0.173/0.114/-0.066; -0.478/-0.162/-0.413), the SPY-same-rows scores (-0.70/-0.41/-0.80/-0.06/-0.26), and system -0.229. **evaluate_book is not a portfolio metric and is not a usable relative ranking either.** A daily equal-weight book on the same rows has a max DD of about -2%, not -41% to -66%. **New problem backtester missed:** the 10-06 cases are in the replay twice (11-03 and 11-09 runs, with different returns), so 41 of 286 rows per today prompt are duplicates. **The proposed 12-03 gate cannot work as written:** live attributions record no long/skip decision, and they span 3 ISO weeks against an 8-week rule. My two past tab-agent verdicts (both reject) do not flip.

## 1. Replication: PASS (exact), with one data flaw
- **Fills:** .trade_outcomes.json has 5 rows. 3 carry a fill price (MGY buy 154 at 32.36 on 03-30; SNA buy and sell 8 at 409.75 on 07-06), so that is 2 tickers but 3 real rows. 2 are test rows (ORDER123 and O1, AAPL, no fill). The audit table's "2 real + 3 test rows" should read "3 real rows (2 tickers) + 2 test rows". No closed real trade has a P/L, so the "no live track record" conclusion stands.
- **Packets:** 1,419 packets, 432 resolved at 20 days. 11 are before October (10 AAPL approve-flow rows from 05-28/05-29, 8 of them on 05-29; 1 SNA from 07-06), and 421 are clean (scans 10-06..10-20, 10 dates, 3 ISO weeks). The clean set has no duplicate (ticker, day), no weekend dates, provenance "computed" on every row, no |ret| > 30%. The 8 rows at exactly -5.0% are legitimate stop exits. Exits: 190 horizon, 156 stop, 75 trail.
- **Pool:** mean +1.802% gross, +1.462% net; SPY 20-day -2.873%; excess **+4.335% net**. Day-CR1 CI 2.79..5.88; week CI 3.51..5.17 (3 clusters); day-cluster bootstrap 3.10..5.69. SPY 10-05 to 11-17: -5.47%.
- **Per-tab selection vs the same-day pool** reproduces exactly as scored: institutional_trend -0.841 (day CI -1.90..+0.22), retail_fomo -0.454 (-1.21..+0.30), mean_reversion +1.558 (-0.15..+3.26), debate/combination -3.066 (-12.9..+6.8). The audit used analytic cluster-robust t CIs, not a bootstrap.
- **Duplicate flaw (missed by the audit):** the 10-06 cases were scored by the 11-03 replay run and again by the 11-09 run. That is 41 duplicates each in institutional_trend, retail_fomo and verdict_rules, and 33 in mean_reversion (156 rows in total). The two copies disagree: 35 of 41 11-03 copies differ from the current packet label. The 11-09 rows also differ from the packets on 160 of 245 rows, by up to 11.3 points, so replay returns are not the current labels. **Deduped (keeping the 11-09 copy):**

| Prompt | longs (as scored -> dedup) | selection as scored | selection dedup | day CR1 CI (5 days) | week CR1 (2 wks) | day-cluster bootstrap |
|---|---|---|---|---|---|---|
| institutional_trend | 168 -> 127 | -0.84 | **-1.12** | -2.60..+0.35 | -1.70..-0.55 | -1.98..-0.06 |
| retail_fomo | 223 -> 188 | -0.45 | **-0.49** | -1.44..+0.46 | -2.27..+1.29 | -1.17..+0.06 |
| mean_reversion | 60 -> 59 | +1.56 | **+1.83** | -0.15..+3.80 | -6.7..+10.4 | +0.36..+3.20 |
| debate/combination | 20 -> 20 | -3.07 | -3.07 | -12.9..+6.8 | -16.2..+10.1 | -8.2..+2.8 |

With 5 day clusters and 2 weeks, no interval here can be trusted. The conservative t(4) day-CR1 includes 0 for every tab, so "none significant" stands. But "nothing is significant at the week level" no longer holds literally after dedup: the 2-cluster interval for institutional_trend excludes 0, which is an artifact of having only 2 clusters.
- **Calibration:** p_up_calibrated ranges only **0.160-0.485** across the 421 signals, and none is ever above 0.70. Per bin for trend_breakout: stated 0.183 vs realized 0.461 (n=256), 0.219 vs 0.745 (n=98), 0.335 vs 0.80 (n=5). Overall Brier is **0.373**, against **0.247** for always predicting the 55.6% base rate, so the calibration is worse than having no model. The digest's 0.4727 for the first bin is close; it uses a slightly different win definition.
- **System tab -0.229:** reproduced (n=420, 2 abstain, mean of the negated returns -1.83%). It is skip-scoring by design: system_tab_agent.py credits the negative of a skipped name's return. Because no confidence ever reaches 0.70, the book can never go long, so the "Sortino" is just minus the pool's separation. Its true return is 0%.

## 2. Chaining claim: CONFIRMED; the metric is not usable even for ranking
**What evaluate_book does (core/tab_agent_objective.py, about lines 333-430):** it sorts rows by date only (a stable sort, so same-day rows stay in file order). Sortino = mean / sqrt(mean(min(r,0)^2)) over all rows, with cash rows counted as 0 and no annualization. The equity path is prod(1 + w x r) with w = replay_weight 0.5, one row after another; 170+ trades opened over 5 days become a chain. No costs, and entry is at the scan quote.

| Same rows | serial-chain max DD | daily equal-weight book, net 0.34% (max DD / total) | SPY TR same dates (max DD / total) |
|---|---|---|---|
| Scanner, 421 signals (10-06..11-16) | **-66.0%** | **-2.20% / +1.37%** (gross -2.03% / +2.74%) | -5.92% / -4.50% |
| institutional_trend longs (dup / dedup) | -47.8% / -43.1% | -2.05% / -1.96%; total +2.32% / +1.81% | -5.92% / -5.10% |
| retail_fomo longs (dup / dedup) | -41.3% / -40.1% | -1.72%; total +1.40% / +1.29% | same |
| mean_reversion longs (dedup) | -16.2% | -2.79% / +5.78% | same |
| combination longs | -29.4% | -4.95% / -3.74% | -5.92% / -5.40% |
| buy every row (replay days) | -38.3% | -1.58% / +1.90% | -5.92% / -5.10% |

The daily book holds each position from the scan quote, marked to market on daily closes, until the label's exit. The exit day is inferred: the first low at or below the stop for stops, the touch of the runner-exit price for trails, and session 20 otherwise. The exit-day value is the label's return, with 0.34% charged at exit. Annualized Sortinos over 24-30 sessions are meaningless (SPY's is -2.3 to -3.2), so I report only drawdown and total return.

**SPY-same-rows check:** reproduced. The formula scores SPY at -0.70 / -0.41 / -0.80 / -0.06 / -0.26. That is true, but it is close to tautological in a window where SPY fell 5%.

**Is it usable as a relative ranking between prompt versions on the same rows? No, for four reasons:**
1. **Participation confound.** With n fixed, the score is sum(long returns) / sqrt(n x sum(negative returns^2)), so it grows with sqrt(number of longs) whenever the pool is rising. Random picks from the institutional_trend rows, with zero skill, score a median of 0.054 / 0.104 / 0.184 / 0.264 at k = 10 / 30 / 120 / 245 longs. A version that just goes long more often "wins".
2. **The drawdown guardrail measures how many longs a book takes, not risk.** compare_books blocks any book with a chained DD deeper than -20%. Any version long on about 100+ names gets -40% or worse while its real DD is about -2%, so the guardrail punishes breadth.
3. **Rankings flip.** On evaluate_book, retail_fomo (0.141) beats institutional_trend (0.055). On the daily book, institutional_trend (+1.8% to +2.3%) beats retail_fomo (+1.3% to +1.4%). Only mean_reversion first and combination last are stable.
4. **Duplicates and fixtures move the score:** institutional_trend scores 0.095 with fixtures, 0.055 clean, and 0.043 deduped; mean_reversion 0.256 / 0.274 / 0.326.

## 3. Test rows: CONFIRMED, with two wording errors and one bad filter
- **Replay:** each of institutional_trend, retail_fomo, mean_reversion and verdict_rules has exactly **20 pre-October rows: 18 AAPL + 2 SNA** (combination 3, the other prompts 17). They run from 05-28 to 09-03. AAPL 05-28 and 05-29 appear twice (once per run), 3 dates fall on weekends (05-30, 06-27, 06-28), and SNA 07-06 matches the flat test round trip in .trade_outcomes.
- **Wording errors:** these replay fixture returns range **-5.31% to +20.28%**, not "+36..+54%". The +36..+54% figures are in the quarantined AAPL approve-flow packets (for example, +51.9% at 20 days). Only 3 of the 18 AAPL dates are weekends, not all of them.
- **Packets:** the 11 pre-October packets (10 AAPL + 1 SNA). **None of them is in decision_packets.fixture_quarantine.json**, which holds 64 other AAPL packets ("approve-flow fixture: AAPL entry 185.5 order_ref ORD123"). **So step 1 of the Cursor prompt, which excludes rows whose (ticker, as_of) is in the quarantine file, would not catch these 11.** A date floor (as_of >= 2026-10-01), or an explicit list of these packet_ids, is needed.
- **Baseline before/after:** digest Sortinos with fixtures, clean, and clean+dedup: institutional_trend 0.095 / 0.055 / 0.043; mean_reversion 0.256 / 0.274 / 0.326; retail_fomo 0.173 / 0.141 / 0.155; verdict_rules 0.114 / -0.059 / 0.000 (its only clean long exists only in the stale 11-03 copy). The buy-every-row score goes from 0.271 to 0.242 (clean) to 0.264 (dedup). Max DDs are unchanged by fixtures but move with dedup.
- **Other rows:** 9 attribution names dated 2026-11-07 (a Saturday), plus 1 Saturday packet. These are minor and not in any scored set yet.

## 4. In-sample replay and my past verdicts
- **Partly overstated.** All today/research prompt versions were registered 11-03 at 17:55 UTC (11:55 AM CST) and never changed. At that moment only the **10-06** labels existed: they were resolved at 11:37 AM CST the same day. The 10-07, 10-08, 10-09 and 10-12 labels resolved 11-04, 11-05, 11-06 and 11-09. So about 17% of the unique replay cases had visible outcomes when the prompts were written. Price paths for the rest were 16-19 of 20 sessions along. The 11-03 replay run only covered 10-06. Treating the replay as "not out-of-sample" is right; "after most outcomes were visible" is too strong. The debate quality sweep is truly in-sample: it was tuned before 10-08, inside the same window.
- **backtest-1fb6151c5509 (reviewer backtester):** n = 0, rejected for missing evidence and for breaking the tool's role. It does not use the metric and stands.
- **system-21fcfa1ea666 (reviewer quant, reject):** the conclusion stands. Shadow equals live because the system tab reads confidence from packet p_up_calibrated or stated_confidence, not from the wording. Only the HIGH/LOW thresholds come from the text, and they were unchanged. Under a corrected calibration score (Brier), the candidate is still identical to live, so there is still no separation, still 0 longs, and the guardrail is still weakened. **One sentence of my note was wrong:** "an all-cash book should be 0%, not -1.59% ... the scorer is not evaluating this candidate's decisions." The -1.59% is the intended skip-scoring (the negated missed return), not a failure to score. An addendum would fix this; I did not edit the verdict file.
- **Going forward,** I will not judge prompt changes on evaluate_book primary_score. I will use deduped selection vs the same-day pool and a daily book until the scorer is rebuilt.

## 5. Recommendations
- **Rebuild scoring (rec 1): sound.** Add to it: (a) dedup on (prompt, ticker, as_of) across replay runs; the overnight lab already removes 1,631 duplicates, but the digest does not. (b) Exclude fixtures with a date floor or an explicit packet list, not the quarantine file. (c) Report selection vs the same-day pool and the number of longs next to any Sortino. (d) Drop the chained-DD guardrail.
- **Size tilt (rec 2): too generous.** mean_reversion's +1.8% per pick comes from 5 days in 2 weeks of one falling market, in a quasi-in-sample replay, and its CI includes 0 under the conservative test. It fails our gate (Holm < .05 and bootstrap lower bound > 0 out-of-sample). Since the money plan is SPY buy-and-hold ([[rulebook-2026-11-17]]), the tilt is moot. I'd write "no tilt; hypothesis for OOS" instead of "up to quarter size".
- **12-03 gate (rec 3): unworkable as written.** (i) .tab_agent_attributions.jsonl rows have **no decision field**. The three today prompts were attributed the **identical** ticker set every day (729 unique names each), and the live scorer in core/tab_agent.py treats every attributed name as a long (decision falls back to role = "live"). Live selection is therefore unmeasurable, and all three prompts get the same live book. (ii) The log spans 11-04..11-17: 11 dates, 3 ISO weeks (W45-W47), short of the gate's ≥ 8 weeks, so the gate fails by construction. (iii) Only 352 of 729 names per prompt have a packet that can resolve. (iv) Outcomes land from 12-02/12-03 for the 11-04 cohort through **12-15/12-16** for the 11-17 cohort (NYSE closed 11-26). (v) **Power:** using the replay's day-level SD of selection, the minimum detectable effect (80% power, two-sided .05) with 10 / 20 / 40 day clusters is institutional_trend 1.22 / 0.81 / 0.56 points per pick, retail_fomo 0.79 / 0.53 / 0.36, and mean_reversion 2.40 / 1.59 / 1.10. Observed effects are -1.12, -0.49 and +1.83, so at 10 days only institutional_trend's effect reaches the detectable level. mean_reversion needs about 20-40 day clusters. **Fix first:** log long/skip per prompt per name, then pre-register a gate over at least 8 weeks of decisions (picks through about mid-January, resolving about mid-February).

## Related Pages
- [[bt-2026-11-18-live-audit]] - the audit reviewed here
- [[backtester-tab-review-2026-11-16]] - earlier scorer issue (skip-scoring)
- [[backtester-tab-review-2026-11-09]] - earlier tab review
- [[agent-intelligence]] - tab-agent system
- [[rulebook-2026-11-17]] - money plan: SPY buy-and-hold TR
- [[quant-2026-11-18-multiasset-review]] - previous quant review
- [[index]]

---

*Last compiled: 2026-11-18*
