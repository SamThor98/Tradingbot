---
source: n/a (quant agent independent review; repo HEAD 7ec302d; experiments/backtester/edge_search_2026_11_17/; read-only Python piped over stdin on DESKTOP-B7O4H9H; independent SPY rebuild on the quant box (/workspace/edge_audit: engine.py, long.py, boot.py) from yfinance SPY OHLC + dividends 1993-01-29..2026-11-16 and ^IRX 13-week T-bill; nothing written on the PC except this page and its index line)
created: 2026-11-17
updated: 2026-11-17
title: "Quant review 2026-11-17: alt-edge search (56 variants) + timed-SPY fallback holdout + rulebook"
type: review
tags: [quant, review, edge-search, holdout, pre-registration, trend-timing, sma200, drawdown, multiple-testing, deflated-sharpe, bootstrap, rulebook, spy]
---

# Quant review: alt-edge search, timed-SPY fallback and rulebook (2026-11-17)

> **Search: verified. Fallback gate: FAIL, verified. Rulebook: procedurally clean, but the criterion is too weak to mean anything and the page understates the risk.** The freeze order is clean: both pre-registration JSONs, including the drawdown criterion, were hashed before the IS run, and the config was frozen 81 s before the one holdout run. I rebuilt the timed-SPY rule from scratch on independent data. All 19 holdout trades match backtester's to the cent, and so do the book stats (CAGR 7.06%, Sortino 0.848, MDD -20.75%). There is no lookahead. **But the -20.7% vs -25.4% drawdown edge is inside the noise:** the 63-day block bootstrap gives +4.3 pts, 95% CI [-6.9, +15.0], P(>0) 0.76. Every one of 27 parameter neighbours "passes" the same criterion, so passing it says nothing about this rule. On 1994-2026 history the overlay is real (MDD -36% vs -55%), but **its worst drawdown is -36% (TR + T-bill) to -41% (price-only) in 2000-03, not the "about 20%" the rulebook promises.** Two of the rulebook's own invalidation triggers already fired inside the holdout. Review of [[bt-2026-11-17-edge-search]] and [[rulebook-2026-11-17]].

Read-only throughout. No orders and no code edits. Prior reviews: [[quant-2026-11-17-mom126-holdout-review]], [[quant-2026-11-17-clean-rerun-review]].

Caveats on every number below:
- Backtester's book is price-only with cash at 0%. My rebuild uses yfinance SPY (split-adjusted OHLC, with actual dividends credited on the ex-date open) and ^IRX for cash. Price-only runs reproduce backtester exactly; "TR + cash" runs are my additions.
- Costs are 0.05% round trip (0.025% per side) unless noted.
- Holdout = 2022-01-03..2026-11-16, starting flat with the first decision at the 2021-12-31 close. IS = 2015-01-02..2021-12-31.

## Verdict table

| # | Backtester claim | My check | Result |
|---|---|---|---|
| 1 | 56 variants on 2015-21, 0 finalists | `search_results_IS.json`: n_variants 56, finalists [], every family's fold-2 pick fails at least 1 check; TIM has no pick (n floor) | **PASS** |
| 2 | Best deflated Sharpe 0.32 at N=288 | Max dsr_N288 = 0.325 (`TIM|QQQ|ABS6`); SR0 = 1.166 annualized | **PASS** |
| 3 | Frozen as f209025b...adee at 11:18:46, prereg 11:19:54, run 11:20:07 | Config sha256 verifies (full hash below); mtime 11:18:46. Outputs mtime 11:20:10. **11:19:54 is the mtime of `is_table_all56.csv`, not of the wiki:** the wiki page file was created 11:20:01 and last modified 11:21:40 (section 4 appended) | **PASS** (timestamp mislabel, minor) |
| 4 | Drawdown criterion pre-registered | In `preregistration_addendum_rulebook.json` (sha e0ba1693...c5a6, 11:14:24), **before** the IS run (11:17:52). The binding prereg is the hashed JSON, not the wiki | **PASS** |
| 5 | Timed SPY was one of the 56 and picked on IS only | `TIM|inst=SPY|rule=SMA200` is in the 56. The pick code (edge.py lines 438-440) uses only IS fields: eligible {MA10M, SMA200, SMA200B2}, highest IS Sortino 1.106 | **PASS** (family choice not blind, as disclosed) |
| 6 | Rule: SMA200 or 20d-high rebound, exit below 10d low, next-open fills, no lookahead | Code read: SMA200 and the 20d high include close t; the 10d low uses t-10..t-1; the book applies W[d-1] intraday and W[d-2] overnight. Independent rebuild: 19/19 trades, same entry/exit opens, gross returns equal on all 18 closed trades | **PASS** |
| 7 | Holdout PF legs 5.75 / 1.50 on 16 and 3 round trips | The arithmetic is right, but **the number is an artifact.** recent_current = 10.0 is the cap: 3 trades, 1 loser, uncapped 17.7. bear_rates 1.50 is carried by the 2023-11-02 entry (+29%), which earned mostly in 2024. Jan-Oct 2022 PF 0.18 | **Correct number, not evidence** (meaningless at n=3) |
| 8 | Sortino 0.85 vs SPY 0.88 price-only / about 1.00 TR, gate FAILS | Reproduced 0.848 vs 0.880. Actual-dividend SPY TR = 0.993 (the 1.4% estimate is fine). With T-bill cash credited and dividends on both sides: **1.03 vs 0.99**, but bootstrap P(dSortino > 0) = 0.52, a coin flip | **PASS** (gate FAIL stands) |
| 9 | Max DD -20.7% vs -25.4% | Reproduced -20.75% vs -25.36% (TR + cash: -20.2% vs -24.5%) | **PASS** numerically / **FAIL** as "meaningful": inside noise (section 4d) |
| 10 | IS max DD -20% vs -34%, Sortino 1.11 vs 1.05-1.17 | Price-only: -20.2% vs -34.1%, 1.13 vs 1.05. TR + cash: 1.32 vs 1.21 | **PASS** |
| 11 | Holdout shot #2 today; Holm 0.28 SMA200 / 0.40 MOM126 on pooled PF | Shot count right (MOM126 #1). The pooled-PF p is trade-PF on 19 trades; on time-series metrics the Holm-adjusted p for the drawdown edge is about 0.47 (section 1) | **PASS** (wrong metric to correct) |
| 12 | Rulebook entry justified under the pre-registered criterion | Met as written, on both samples | **PASS** (procedure) |
| 13 | That criterion is sound | Uses OR with no magnitude, no CI and no cost cap. 27/27 grid neighbours pass on the holdout and 3/6 SPY timers pass on IS. It can't separate this rule from any trend filter | **FAIL** |
| 14 | Rulebook R5: "expect about a 20% max drawdown" | 1994-2026: -35.9% (TR + cash) / -40.9% (price-only), peak 1999-07-16, trough 2003-04-21 | **FAIL** |
| 15 | R7: ">8 round trips in 12 months = more whipsaw than either sample" | The holdout itself hit **10** in the 365 days to 2023-01-24. The 24-month "trails SPY TR by >10 pts" trigger was true on 160 holdout days, and on 27% of all days since 1995 | **FAIL** (triggers already breached) |

## (1) Freeze order and multiple testing

File mtimes (CST), with sha256 verified today:

| Time | File | sha256 |
|---|---|---|
| 11:13:52 | `preregistration_edge_search.json` | 6fd1e3303dcda0e007689c22d3bf5dc92d9eddfa0f048c5ad2272621821914b0 |
| 11:14:24 | `preregistration_addendum_rulebook.json` (SPY fallback rule + rulebook criterion) | e0ba169374cbbc22cc73ae843b42568c3fa9234cb3111f26f8a00bbeb738c5a6 |
| 11:16:54 | `edge.py` (same hash in the IS summary and the holdout results, so it was unchanged between runs) | 94e84d8a45d4540dfe21532a02e120bc96cd2a5ae2fe20cea137542d0e8f7b7d |
| 11:17:52 | `search_results_IS.json`, `search_is.log`, `trades_IS.parquet` | |
| 11:18:46 | `frozen_TIM_SPY_SMA200.json` | f209025b9922b1aa9fc52e22eb3a222db021d0372e08fc772bae4de74c60adee |
| 11:19:54 | `is_table_all56.csv` | |
| 11:20:01 | wiki `bt-2026-11-17-edge-search.md` created (last modified 11:21:40) | |
| 11:20:10 | `holdout_TIM_SPY_SMA200.{json,log,parquet}` (log says run 0.3 s) | |

- The order is right: prereg, then addendum, then IS, then freeze, then holdout. The holdout JSON records the frozen and script hashes, and the script refuses on a hash mismatch or an existing results file.
- The wiki pre-registration existed only 6 s before the run, and I can't byte-verify that sections 1-3 are unchanged after the 11:21:40 edit. That doesn't matter much, because the criterion lives in the hashed JSON.
- `edge.py` was last written after the prereg JSONs (11:16:54 vs 11:14:24). The prereg allows mechanical fixes, and the IS log shows none.
- Lookahead check: `lookahead_total` 0 across all 56 (truncation invariance).

Trial count:
- Today: 53 (entry search) + 1 (MOM126 holdout) + 56 (edge search) + 1 (SPY holdout) = **111**.
- Backtester's cumulative N = 173 + 5 + 53 + 1 + 56 = **288** adds the 11-16 work. That's the right deflator; with the fallback holdout it's 289.
- Holdout shots today: 2.

Corrections applied to the fallback holdout book (Sharpe 0.60 annualized):

| Test | Value |
|---|---|
| PSR vs 0 | 0.91 |
| Deflated Sharpe, N=289 (SR0 1.17) | **0.11** |
| Deflated Sharpe, N=111 (today only) | 0.17 |
| Deflated Sharpe, N=6 (the SPY-timer pick set only) | 0.57 |
| Drawdown edge, one-sided bootstrap p (63-day blocks) | 0.24; Holm x2 shots = **0.47** |
| Sortino vs SPY TR, P(timed <= SPY) | 0.58-0.61 (backtester) / 0.48-0.52 (mine, with cash and dividends) |

Nothing survives correction, even at the smallest defensible N. In the IS search, only `ROT|L=126|K=3|abs=off` has Holm < .05 (0.011). It wasn't the walk-forward pick, and its book loses to SPY (Sortino 0.89 vs 1.17). So it's not a finalist, as backtester reported.

## (2) Re-entry lookahead and trade match

Code (edge.py `rb_state`, `timing_base`, `etf_book`):
- `hh = c[t] >= max(c[t-19..t])` (includes t). `ll = c[t] < min(c[t-10..t-1])` (prior 10 only). SMA200 = `rolling(200).mean()` (includes t). All are known at close t.
- RB can only switch on if the position at close t-1 was flat, so it can't fire on the same close that base turns off. RB resets when base turns on.
- The book uses `W[d-1]` for the open-to-close leg and `W[d-2]` for the prior-close-to-open leg, so each change fills at the open of t+1. Cost is |dw| x 0.05%/2 per side.
- **No lookahead.**

Independent rebuild (my own loop on yfinance OHLC, same timing):

| | Backtester | Mine |
|---|---|---|
| Holdout round trips | 19 (18 closed, 1 open at end) | 19 |
| First entries | 2022-01-03 @476.30, 02-01 @450.68, 02-16 @443.93, 03-18 @438.00 | identical |
| Gross per trade | e.g. -2.3875%, -1.4867%, +1.8128%, ..., +16.2520% | identical on all 18 closed |
| Book CAGR / Sortino / MDD | 7.0646% / 0.84837 / -20.746% | 7.0647% / 0.84839 / -20.747% |

**Cash yield:** backtester credited 0% (disclosed; no T-bill data in the cache). Crediting ^IRX while out adds about 0.5 pts/yr over 1994-2026. In the holdout, T-bills plus real dividends lift the timed Sortino from 0.85 to 1.03, against 0.99 for SPY TR. The gate's Sortino leg is therefore a coin flip under correct accounting, not a clear fail. The bootstrap gives P(dSortino > 0) = 0.52, CI [-0.58, +0.69].

## (3) PF on 3 round trips

**Meaningless.** recent_current has 3 trades, one of them still open at the end, and its 10.0 is the no-loser cap (uncapped 17.7). The joint PF bootstrap (P(pass) 0.58-0.60, worst-era CI 0.0-6.5) mostly measures the cap. bear_rates is 1.50 only because PF is bucketed by entry date: the 2023-11-02 entry booked +29%, mostly in 2024. Inside 2022, PF was 0.18 on 8 trades. Judge a 0/100% timer on time-series metrics only:

| Holdout 2022-26 | Timed (price, cash 0%) | SPY B&H price | Timed (TR + T-bill) | SPY TR (actual divs) |
|---|---|---|---|---|
| CAGR | 7.1% | 9.4-9.6% | 8.8% | 11.0% |
| Max DD | -20.7% | -25.4% | -20.2% | -24.5% |
| Sortino | 0.85 | 0.88 | 1.03 | 0.99 |
| Calmar | 0.34 | 0.37 | 0.43 | 0.44 |
| Time in market | 82% | 100% | 82% | 100% |

63-day circular block bootstrap of the difference (timed minus B&H, 3,000 reps):

| Window | dMDD (pts), 95% CI | P(dMDD > 0) | dSortino, 95% CI | P(dSortino > 0) | dCAGR, 95% CI |
|---|---|---|---|---|---|
| Holdout, price, cash 0% | +4.3 [-6.9, +15.0] | 0.76 | -0.02 [-0.61, +0.63] | 0.48 | -2.2 [-8.4, +4.0] |
| Holdout, TR + cash | +4.4 [-6.4, +15.0] | 0.77 | +0.02 [-0.58, +0.69] | 0.52 | -2.2 [-8.4, +4.1] |
| Holdout, 21-day blocks | +4.3 [-7.3, +19.0] | 0.78 | -0.02 [-0.76, +0.77] | 0.48 | |
| IS 2015-21, TR + cash | +9.0 [-3.1, +17.6] | 0.91 | +0.04 [-0.38, +0.48] | 0.57 | -2.6 [-7.8, +1.5] |
| 1994-2026, TR + cash | +13.8 [-3.0, +34.5] | 0.95 | +0.14 [-0.19, +0.51] | 0.80 | -1.4 [-5.0, +2.7] |
| 1994-2026, 252-day blocks | +21.1 [-1.5, +42.3] | 0.965 | +0.12 [-0.21, +0.51] | 0.76 | |

Point estimates use the actual path; the bootstrap medians differ.

## (4) Drawdown robustness

### (a) Long history (SPY 1993-01-29..2026-11-16; rule live from 1993-12 after warm-up)

Full period, TR + T-bill: timed CAGR 9.4% vs 10.7%, **MDD -35.9% vs -55.2%**, Sortino 1.06 vs 0.91, Calmar 0.26 vs 0.19, 80% time in market. Price-only, cash 0%: 7.3% vs 8.8%, -40.9% vs -56.5%, Sortino 0.85 vs 0.77.

| Window (TR + cash) | Timed MDD | B&H MDD | Timed Sortino | B&H Sortino | Timed CAGR | B&H CAGR | Time in |
|---|---|---|---|---|---|---|---|
| 1994-99 | -14.5% | -19.0% | 1.75 | 2.00 | 18.0% | 23.2% | 89% |
| 2000-09 | -32.6% | -55.2% | 0.38 | 0.10 | 2.7% | -1.0% | 64% |
| 2010-19 | -18.0% | -19.3% | 1.15 | 1.31 | 9.4% | 13.5% | 88% |
| 2020-26 | -20.2% | -33.7% | 1.24 | 1.10 | 12.1% | 14.5% | 85% |
| Dot-com 2000-03..2003-03 | -28.0% | -47.5% | -1.16 | -1.04 | -10.3% | -18.5% | 35% |
| GFC 2007-10..2009-06 | -17.7% | -55.2% | 0.15 | -0.80 | 0.5% | -24.3% | 37% |
| 2011 (Apr-Dec) | -15.3% | -18.6% | **-2.12** | -0.30 | -21.5% | -9.1% | 52% |
| 2015-16 | -11.2% | -13.0% | **-0.37** | 0.19 | -3.2% | 0.9% | 68% |
| 2018 Q4 (Sep 18..Apr 19) | -12.6% | -19.3% | **-0.20** | 0.44 | -2.2% | 4.1% | 61% |
| COVID 2020 (Feb..Aug) | -20.2% | -33.7% | **0.16** | 0.57 | 0.3% | 9.1% | 77% |
| 2022 bear (Jan 22..Jun 23) | -20.2% | -24.5% | -0.28 | -0.05 | -3.6% | -3.0% | 55% |
| 2025 | -10.4% | -18.8% | 1.84 | 1.42 | 15.4% | 17.9% | 86% |

Reading:
- The overlay wins big in slow, grinding bears (2000-02, 2008).
- In V-shaped or choppy selloffs (2011, 2015-16, 2018 Q4, 2020) it gives a modestly shallower MDD but a worse Sortino.
- 2022 was a choppy bear: about 4 pts of MDD, worse Sortino.
- The holdout's one bear path is the overlay's *weak* case, not its strong one.

**The rebound re-entry (RB) deepens bear-market drawdowns.** I proposed RB (event-definitions pushback b), so this one is on me. Pure SMA200 without RB, same timing, cost 0:

| | With RB | Pure SMA200 |
|---|---|---|
| Full 1994-2026, MDD / Sortino | -35.9% / 1.06 | **-24.1%** / 1.07 |
| Dot-com MDD | -28.0% | -16.7% |
| GFC MDD | -17.7% | -9.4% |
| 2022 bear MDD | -20.2% | -20.2% |
| Holdout Sortino (price) | 0.85 | 0.76 |

RB buys back into bear-market rallies (14 entries in the 365 days to 2000-09-29) and gives up about 8-12 pts of MDD in the 2000-02 and 2008 bears. This is a sensitivity check, not a re-pick. Swapping it in now would be another look at 2022+ data and would need its own pre-registration.

### (b) Bootstrap
See the table in section 3. The full-history drawdown edge is likely real: P 0.95-0.97, median +14 to +21 pts, though the 95% CI still touches 0. The holdout edge of +4 pts is not distinguishable from 0. The Sortino edge is not significant in any window.

### (c) Whipsaw and parameter sensitivity

Whipsaw: 133 round trips since 1994 (4.0/yr); **72 (54%) were losing exits within 20 sessions.** Rolling 365-day entry count above 8 in 1995, 2000, 2001, 2002, 2008 and **2023** (10 by 2023-01-24).

Parameter grid, 27 variants (SMA 150/200/250 x high 15/20/30 x low 5/10/15), TR + cash full history and price-only holdout:

| | Range across 27 | Base (200/20/10) |
|---|---|---|
| Full-history MDD (B&H -55%) | -26.9% to -40.9% | -35.9% |
| Full-history Sortino (B&H 0.90) | 0.87 to 1.06 | 1.05 |
| Holdout MDD (B&H -25.4%) | -14.7% to -22.7%: **27/27 shallower** | -20.5% |
| Holdout Sortino (B&H price 0.88) | 0.60 to 1.16; 16/27 above B&H | 0.88 |
| Round trips 1994-2026 | 114 to 202 | 133 |

- The drawdown benefit is **not knife-edge**: every variant cuts MDD. But because every variant passes, the criterion selects nothing.
- Sortino is **knife-edge on the SMA length.** All 9 SMA150 variants beat B&H in the holdout (1.03-1.16), and all 9 SMA250 variants lose (0.60-0.75). The base sits on the boundary.

### (d) Is -20.7% vs -25.4% meaningful?
**No.** It's +4.6 pts on one path, with a bootstrap 95% CI of [-6.9, +15.0] pts and P(>0) 0.76. Holm across the 2 holdout shots gives p of about 0.47. It's the direction long history predicts, but this sample can't confirm it.

## (5) Rulebook and the criterion

- **Justified as pre-registered: yes.** The addendum fixed the rule (Sortino > SPY TR **or** MDD shallower, on both IS and holdout) before the IS run, and the SMA200 pick met it on both through drawdown.
- **Is the criterion sound: no.**
  1. The OR gives two shots per sample, and IS eligibility used the same OR.
  2. "Shallower" has no minimum size and no confidence requirement. A 0.1 pt edge would pass.
  3. Every trend filter passes it whenever a bear is in the sample (27/27 here), so it carries no information about this rule.
  4. There's no cap on the cost: CAGR gives up 1.4-2.6 pts/yr.

  A sound version would read: "MDD at least 5 pts shallower with a block-bootstrap lower bound > 0 on long history, CAGR give-up <= 2 pts/yr, and Sortino not worse than B&H by more than 0.1."
- **Rulebook text that needs fixing (my recommendation; backtester owns the page):**
  - R5 "expect about a 20% max drawdown": the long-history worst is -36% (TR + T-bill) to -41% (price-only), in 2000-03. In the 2000-09 decade it's -32.6%.
  - R7 invalidation triggers are already breached in-sample. The holdout had 10 round trips in 12 months, and "trails SPY TR by >10 pts over 24 months" held on 160 holdout days and 27% of all days. -25% was crossed in 2000-03. As written, these triggers would have stopped the rule in its own test.
  - R1: add that cash should sit in T-bills or a money-market fund (about +0.5 pts/yr historically). With it, the holdout Sortino ties SPY TR.
  - It's no longer true that the rebound re-entry "helps" (R6): it deepens 2000-02 and 2008 drawdowns by 8-12 pts.

## Recommendation

**Risk overlay, not an alpha strategy.** No edge cleared the gate, and timed SPY has no risk-adjusted excess that survives a bootstrap in any sample. What it does offer, on 33 years of data, is a likely cut in worst-case drawdown: about -36% vs -55%, P about 0.95-0.97. The price is about 1.4 pts/yr of CAGR (TR + cash) and a 54% whipsaw rate. Use it only if Sam values a shallower tail more than about 1.5-2.5 pts/yr of return, and with corrected expectations: a -35% to -40% drawdown is possible, and invalidation thresholds should be re-set from long history. The pts_52w, MOM126 and this search's families stay dead. No retests in tweaked form.

## Discrepancies found

1. "Wiki prereg 11:19:54": that's the `is_table_all56.csv` mtime. The wiki page was created at 11:20:01 (6 s before the run) and modified at 11:21:40. The binding prereg is the 11:14:24 JSON, so this is harmless.
2. PF "5.75" is the mean of 1.50 and a **capped** 10.0. Uncapped, recent_current is 17.7 on 3 trades. Report it as "n/a (n<10)".
3. The Holm figures in the wiki (0.28 / 0.40) are on trade PF. On time-series metrics the drawdown p is about 0.47 after Holm.
4. The Sortino gate is a coin flip, not a clear fail, once dividends and T-bill cash are credited (1.03 vs 0.99, P 0.52). The verdict doesn't change.
5. The rulebook's expected max DD (about 20%) and its R7 invalidation triggers conflict with long history and with the holdout itself.

## TR rerun check (2026-11-17)

Check of backtester's total-return rerun (`rerun_tr_1123.py`, results 11:43:20 CST, run once; `FETCH_LOG_1123.md` shows only the two Sam-approved Yahoo pulls, BIL and SPY dividends, at 11:42:01). Read-only; recomputed on the quant box from independent yfinance SPY + BIL.

| Claim | Backtester | Mine | Verdict |
|---|---|---|---|
| Switch dates identical to frozen run | Script asserts holdout trades == `holdout_trades_TIM_SPY_SMA200.parquet` and IS entries/exits == `trades_IS.parquet`; frozen sha f209025b...adee re-verified | 19 holdout / 23 IS round trips, same dates; price-only CAGR 7.0646% / Sortino 0.8484 reproduced | **Agree** |
| Holdout SPY TR 11.0% / 0.993 / -24.5% | 11.01% / 0.9927 / -24.50% | 11.01% / 0.9927 / -24.50% | **Agree** |
| Holdout timed 8.4% / 0.988 / -20.7% (BIL cash, 0.05% RT) | 8.39% / 0.9884 / -20.69% | 8.44% / 0.9885 / -20.6% with the same cash crediting | **Agree** |
| At 0.34%: 7.2% / 0.86 | 7.19% / 0.861 | 7.25% / 0.867 | **Agree** |
| IS SPY TR 14.8% / 1.21 / -33.7%; timed 12.0% / 1.30 / -20.2% | 14.85% / 1.2095 / -33.7%; 12.00% / 1.298 / -20.2% | 14.85% / 1.2093 / -33.7%; 11.96% / 1.295 / -20.2% | **Agree** |
| Bootstrap: P(Sortino better) 0.53; P(shallower DD) 0.81-0.83, CI -5.5 to +20.2 | 5-day blocks 0.526 / 0.831, dMDD CI [-5.5, +20.2]; 20-day 0.541 / 0.813 | Same direction as my 63-day blocks (0.52 / 0.77, CI [-6.4, +15.0]); block length explains the spread | **Agree** (still noise) |
| "1.03 vs 0.988 gap is the cash leg" | gross ^IRX vs net BIL | Decomposition below: cash leg is about a third of it | **Partly disagree** |
| All 7 corrections applied; default now SPY buy-and-hold | Sections 5-7 of [[bt-2026-11-17-edge-search]] and the update in [[rulebook-2026-11-17]] (both mtime 11:45:02) | All 7 present in both pages; default B&H TR stated at the top of the rulebook | **Agree** (stale text below) |

**Decomposing my 1.03 vs backtester's 0.988 (holdout Sortino):**

| Step | Sortino | Change |
|---|---|---|
| My section 2/3 figure: continuous position into 2022, ^IRX, **cost 0** | 1.029 | |
| Flat start at the 2021-12-31 decision (as frozen) | 1.023 | -0.007 |
| Add 0.05% round-trip cost | 1.001 | -0.022 |
| Swap gross ^IRX for BIL price + distributions (net of fee), backtester's crediting | 0.9885 | -0.013 |

**Correction to this page:** my "TR + cash" runs in sections 2-4 were at **zero cost**, not 0.05% as the caveat says. That is my error. At 0.05% the holdout Sortino with gross ^IRX is 1.00, not 1.03, and the gap to backtester is mostly cost, not cash. Long-history CAGR is overstated by about 0.2 pts/yr (133 round trips x 0.05% over 32 years); drawdown figures and all conclusions are unchanged. Every version is a coin flip against SPY TR (0.99).

**Cash leg:** BIL (SPDR 1-3 Month T-Bill, expense ratio about 0.135%) is the right choice: it is investable, net of fee and tracks 1-3 month bills. Gross ^IRX overstates what Sam's cash would earn. Annual gap 2015-26: BIL was within -0.6 to +0.1 pts of ^IRX (usually 0.1-0.2 pts behind; largest gap in 2022, 1.40% vs 2.01%, while bill rates were rising), and BIL was slightly negative in 2015 and 2021 when yields were below its fee (backtester's 2015 flag is real, not a data error). Caveat: if Sam's cash sits in the Schwab bank sweep rather than a T-bill fund, the real cash yield is lower still, so BIL is an upper-middle estimate.

**Costs:** in both `edge.py` and the rerun, cost = |change in weight| x cost / 2 per switch, so "0.05%" and "0.34%" are **round-trip** rates (0.025% / 0.17% per side). SPY buy-and-hold was charged nothing (no switches; its one entry fill is ignored, which is negligible). That is fair. 0.34% round trip is a heavy stress for SPY, whose real spread is about 0.01%.

**Stale text still in the pages (minor):**
- Rulebook: the "What it costs" bullet still says "Its Sortino is **below** SPY's"; on TR it ties the holdout (0.99 vs 0.99) and leads IS (1.30 vs 1.21). The cost is now 2.6-2.8 pts/yr, not 2.5.
- Rulebook: the price-only "Expected behaviour" table and the R7 invalidation list are left in place without inline strike-through. Correction 4 covers R7, but a reader of the table alone still sees the 1.4% TR estimate.
- Rulebook: the update heading says "CST CST". The H1 still names the timed rule although the default is now buy-and-hold.

**Net:** the TR rerun is clean and reproduces. With dividends and investable cash, timed SPY ties buy-and-hold on risk-adjusted return and costs about 2.6-2.8 pts/yr of CAGR. Defaulting to SPY buy-and-hold is the right call.

---

*Last compiled: 2026-11-17*
