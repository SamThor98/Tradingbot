---
source: n/a (quant agent independent review; repo HEAD 7ec302d; experiments/backtester/clean_rerun_2026_11_17/ chunk trades, f1_trades.parquet, f1_closes.parquet, price_cache/SPY.parquet; read-only Python piped over stdin on DESKTOP-B7O4H9H, nothing written except this page and its index line)
created: 2026-11-17
updated: 2026-11-17
title: "Quant review 2026-11-17: clean book-gate rerun (base, cap20, cap25, cap30, F1)"
type: review
tags: [quant, book-gate, review, multiple-testing, lookahead, portfolio-replay, pts_52w, holdout, sortino, regime]
---

# Quant review: clean book-gate rerun (2026-11-17)

> **Nothing passes. All 5 variants FAIL both legs of the gate** (net PF mean of the 6 untouched windows >= 1.20 and worst >= 1.00). I recomputed every window PF from the per-trade files and they match backtester's to 4 decimals. All four fixes landed. I agree with every numeric claim. One wording point and one nuance: the "highest upper CI 1.11" depends on block length (4-week blocks give 1.23-1.31, but the worst-window leg still fails with P = 0). **One substantive addition to the conclusion:** a regime exit is necessary but not sufficient. Post-2026-06-29 lost money with SPY above its SMA200 and SMA50 > SMA200 on every day. Even a perfect oracle that went flat in both Jan-Oct 2022 and post-0629 leaves the mean at 1.03-1.07. Review of [[bt-2026-11-17-clean-book-gate-rerun]].

Read-only throughout. No orders and no code edits. Prior review: [[quant-2026-11-16-book-gate-review]]. Related: [[bt-2026-11-16-strategy-search-book-gate]], [[event-definitions]], [[backtest]].

Caveats on every number below:
- SPY is price-only (Schwab cache), so it is understated by about 1.5%/yr.
- The universe is today's SP1500 (survivorship biased up).
- "Book" means my own daily mark-to-market replay: 10 slots at 10% of equity, gross <= 100%, same-day order by signal_score then ticker, next-open entry, run over the 20-session scale-out trade paths.

## Verdict table

| Variant | Verdict | Untouched PF mean / worst (gate 1.20 / 1.00) | Multiple testing | Trade count | EV / Sortino (20-day scale-out) | Drawdown (Sam 20%) | Costs + valid replay |
|---|---|---|---|---|---|---|---|
| base (uncapped) | **FAIL** | 0.87 / 0.44 (F22). Week-block mean CI [0.75, 1.05], P(gate) 0.000 | Holm 1.0 | OK: 437-1,693 per window | F22 -2.82%/trade (-0.42R), F26 -1.61%. Scale-out book Sortino beats SPY in 2/6 windows and 0/5 eras | Worst window MDD -24%, era -32% | 0.33% RT; at 0.34% 0.87/0.44, at 0.10% 0.94/0.47. Replay valid |
| cap20 | **FAIL** | 0.92 / 0.46 (F22). CI [0.79, 1.10], P(gate) 0.000 | Best of 5; deflated LB 0.71 | OK: 234-1,224 | F22 -3.17% (-0.39R), F26 -1.65%. Book beats SPY 1/6, 0/5 | -30% window, **-42% era (bear)** | 0.34%: 0.92/0.46; 0.10%: 0.98/0.48 |
| cap25 | **FAIL** | 0.90 / 0.43 (F22). CI [0.77, 1.08], P(gate) 0.000 | Holm 1.0 | OK: 318-1,506 | F22 -3.12%, F26 -1.77%. Book beats SPY 1/6, 0/5 | -21% window, -36% era | 0.34%: 0.90/0.43; 0.10%: 0.97/0.46 |
| cap30 | **FAIL** | 0.89 / 0.35 (F22). CI [0.76, 1.07], P(gate) 0.000 | Holm 1.0; post hoc cap from the truncated eras | OK: 369-1,615 | F22 -3.62% (-0.47R), F26 -1.40%. Book beats SPY 3/6, 0/5 | -23% window, -29% era | 0.34%: 0.89/0.35; 0.10%: 0.96/0.37 |
| F1 (harness, E3 pullback) | **FAIL** | 0.80 / 0.20 (F22). CI [0.67, 1.02], P(gate) 0.000 | Train pick of 165-173 variants; Holm 1.0 | F22 n=87 (< 100, >= 30); others 578-2,157 | F22 -5.64% (-0.85R), 7% wins; F26 -4.07%. Book beats SPY 1/6, 0/5 | -20% window, -32% era | 0.32% RT; 0.34%: 0.80/0.20; 0.10%: 0.85/0.21 |

All 5 fail the worst-window leg in every bootstrap replicate (P(worst >= 1.00) = 0.000 with 1-week and 4-week blocks). No cost assumption, block length or survivorship correction changes a verdict.

## (1) Recompute of the gate

Method: I loaded every `chunk_*.json` trade for the 4 engine runs (20,919 / 12,446 / 16,409 / 19,007 trades) and `f1_trades.parquet` (17,949). PF = equal-weight sum of positive net returns / sum of negative net returns, with trades assigned to windows by entry date.

| Variant | F15 | F18 | F20 | F22 | F24 | F26 | Mean / worst | Max abs diff vs backtester |
|---|---|---|---|---|---|---|---|---|
| base | 0.959 | 0.973 | 0.905 | 0.438 | 1.368 | 0.582 | 0.871 / 0.438 | PF 0.0000, n 0 |
| cap20 | 0.930 | 1.060 | 1.015 | 0.458 | 1.414 | 0.654 | 0.922 / 0.458 | 0.0000, 0 |
| cap25 | 0.976 | 1.008 | 0.980 | 0.431 | 1.415 | 0.602 | 0.902 / 0.431 | 0.0000, 0 |
| cap30 | 0.871 | 0.977 | 1.041 | 0.353 | 1.451 | 0.655 | 0.891 / 0.353 | 0.0000, 0 |
| F1 | 0.775 | 1.045 | 0.730 | 0.197 | 1.723 | 0.350 | 0.803 / 0.197 | 0.0000, 0 |

Full-era PFs also match exactly: means 1.068 / 1.074 / 1.073 / 1.081 / 1.107, and bear_rates is the worst era for every variant (0.839 / 0.688 / 0.747 / 0.761 / 0.652).

**Bootstrap (my own code: a joint resample of the same calendar blocks across all 5 variants, 3,000 reps):**

| Variant | 1-week blocks: mean CI | P(mean >= 1.20) | P(gate) | 4-week blocks: mean CI | P(gate) |
|---|---|---|---|---|---|
| base | 0.75-1.05 | 0.000 | 0.000 | 0.72-1.23 | 0.000 |
| cap20 | 0.79-1.10 | 0.002 | 0.000 | 0.75-1.31 | 0.000 |
| cap25 | 0.77-1.08 | 0.000 | 0.000 | 0.74-1.30 | 0.000 |
| cap30 | 0.76-1.07 | 0.001 | 0.000 | 0.73-1.31 | 0.000 |
| F1 | 0.67-1.02 | 0.007 | 0.000 | (degenerate: F22's 87 trades sit in a few weeks) | 0.000 |

- Holm-adjusted p (H1: mean > 1.20) = 1.0 for all 5.
- Best-of-5 deflation with week blocks: best observed mean 0.922 (cap20), q95 of the max deviation 0.208, deflated lower bound **0.714**. Backtester's figures are 0.2025 and 0.72, so we agree.

## (2) Were the fixes applied?

- **Next-open fills: confirmed.**
  - At `8cf9d5d:backtest.py:2303` the entry was `entry_price = float(df["close"].iloc[idx])`, the signal bar's close.
  - In `7ec302d` the entry goes through `resolve_entry_fill` (`backtest.py:222-273`, called at :2817). In `next_open` mode it fills at `df["open"].iloc[idx+1]` and skips the trade when that bar is missing or falls after the era end.
  - All 86,730 trades carry `entry_fill=next_open`. On 100% of trades, day 1 of the stored path is the entry date. The entry price equals that day's open on 98.6% of trades; the other 1.4% differ by at most 0.009%, which is 4-decimal rounding of split-adjusted prices (I spot-checked 40 against the cache).
  - The C: runtime copy's `backtest.py`, `run_multi_era_backtest_schwab_only.py`, `config.py` and `market_data.py` have the same git blob hashes as 7ec302d.
- **No exit_date sort: confirmed.**
  - The old code at `run_multi_era_backtest_schwab_only.py:237` was `trades.sort(key=(entry_date, exit_date))`.
  - The new code at :279 is `trades.sort(key=portfolio_admission_key)`, where the key is (entry, -signal_score, ticker) (`backtest.py:157`). `_simulate_portfolio_equity` uses the same key at :1787.
  - The `ready.sort(key=exit_date)` at :1807 only orders the settlement of positions that are already due. That is chronological and isn't lookahead.
  - Backtester's book is its own replay with the same rule.
- **Warm-up: confirmed.**
  - Chunk metadata shows 420 calendar days with 252 sessions required. History fetches start on 2013-11-07, 2016-11-07, 2018-11-07, 2020-11-07 and 2022-11-07.
  - First entries: 2015-01-05/06, 2018-01-03, 2020-01-03, 2022-01-04, 2024-01-03 (F1: Jan 2-5).
  - There are 0 entries outside their era, 0 duplicate trades and 0 overlapping same-ticker positions.
  - So the 2020 crash and the Jan-Oct 2022 bear are now traded.
- **SPY windows: aligned.**
  - The book and SPY are both measured over the same window dates, and trading starts in January.
  - My SPY CAGRs match the JSON within 0.2 pp. For example, F22 is -28.4% in mine vs -28.6% in the JSON; the gap is the base-day convention.
- **Remaining small optimistic bias (not a verdict changer).** Exits are close-based and fill at the same close that triggers them, and an intraday gap through the stop is not modeled. Both bias results upward, so the fails stand.

## (3) Trade counts

Every engine window has n >= 234. F1 F22 has n=87, below 100 but above my 30-sample floor. Every window clears the 30-sample minimum for a Sortino judgment. The CIs are wide (single-window week-block PF CIs span about 0.6-1.5) but sit entirely below 1.0 for F22 (all variants) and F26 (all variants).

## (4) EV, Sortino and drawdown (20-session scale-out)

Scale-out rule, same as on 11-16:
- Half the position comes off at 2R (R = the engine stop_pct; the F1 R uses its stop_pct).
- After that, the runner's stop moves to breakeven.
- The rest exits at the close of session 20, or at the stored exit if that comes first.
- The trade's own cost is applied.
- F1 paths are close-only, so its triggers are close-based.

| Window | Scale-out EV per trade, range across the 5 variants | Scale-out PF |
|---|---|---|
| F22 | -2.79% to -5.99% | 0.07-0.45 |
| F26 | -1.21% to -3.03% | 0.42-0.70 |
| F24 | +0.90% to +1.27% | 1.36-1.47 |

Per-trade Sortino is negative in F15, F22 and F26 for every variant.

Book CAGR / Sortino / MDD, with SPY over the same window:

| Window | base | cap20 | cap30 | F1 | SPY |
|---|---|---|---|---|---|
| F20 (2020 crash) | -7.1% / -0.36 / -24% | -20.1% / -1.17 / -30% | +19.5% / 1.30 / -23% | +8.7% / 0.80 / -13% | +9.1% / 0.57 / -34% |
| F22 (2022 bear) | -11.0% / -1.58 / -11% | -17.1% / -2.13 / -15% | -12.4% / -1.51 / -14% | -18.2% / -2.59 / -15% | -28.4% / -1.65 / -25% |
| F24 | +3.4% / 0.46 / -13% | +5.6% / 0.54 / -14% | +27.2% / 2.46 / -7% | +25.0% / 2.05 / -12% | +30.1% / 3.21 / -8% |
| F26 | -39.7% / -4.39 / -19% | -8.3% / -0.43 / -9% | -5.8% / -0.34 / -6% | -37.2% / -2.78 / -20% | -2.3% / -0.13 / -6% |

Across all variants and full eras, the book's Sortino trails SPY in **25 of 25** variant-eras. Worst era MDDs run from -29% (cap30) to -42% (cap20); all are past Sam's 20% line. In F22 the book is only about 24% exposed, because the engine's bear gate cuts entries. It loses less than SPY there, but it still loses: the trades it does take lose at PF 0.35-0.46.

## (5) Survivorship

There are 27 universe names with no Schwab data, plus pre-listing no-data names per era (9 are always empty). These are mostly delisted or merged names, so the omission biases PF up. Correcting for it can only lower the PFs, so no FAIL can flip to a PASS. I agree with backtester.

## (6) Regime diagnostic (in-sample, NOT a pass)

These are descriptive splits of the same untouched-window trades. Three SPY definitions were tried and the best one was not selected for, so read them as input to a pre-registered search, not as evidence. The regime is the one known at the signal close (the SPY close before the entry date).

Share of sessions in each window that were risk-off:

| Window | SPY < SMA200 | SMA50 < SMA200 | SPY < SMA50 |
|---|---|---|---|
| F22 | 82% | 76% | 72% |
| F26 | 0% | 0% | 30% |
| F24 | 0% | 0% | 16% |
| F20 | 31% | 35% | 27% |

Findings:
1. **The engine already refuses entries when SPY < SMA200.** 0 of the engine's fresh-window trades were entered with SPY below its SMA200 (`SCAN_ALLOW_BEAR_REGIME=false`); only F1 has any such trades (0.4%). So **an SMA200 entry filter adds nothing**. The 2022 losses came from entries on the ~18% of days when SPY was back above SMA200, i.e. failed bear-market rallies.
2. **Exiting when SPY closes below SMA200 makes things worse.** This variant exits at the next open after the first SPY close below SMA200 once the trade is open. It is too slow, so it locks in losses:

   | Variant | F22 PF (base -> flip exit) | Window mean / worst with flip exit |
   |---|---|---|
   | base | 0.44 -> 0.26 | 0.84 / 0.26 |
   | cap20 | 0.46 -> 0.22 | 0.89 / 0.22 |
   | cap25 | 0.43 -> 0.22 | 0.87 / 0.22 |
   | cap30 | 0.35 -> 0.22 | 0.87 / 0.22 |
   | F1 | 0.20 -> 0.03 | 0.79 / 0.03 |

3. **An SMA50 < SMA200 entry filter** gives mean / worst of base 0.84/0.39, cap20 0.90/0.55, cap25 0.87/0.48, cap30 0.86/0.40 and F1 0.82/0.34.
   - It does help F22: cap20 0.46 -> 0.55, with the kept trades' PF CI at [0.19, 1.21].
   - It also throws away the 2020 recovery winners. The filtered-out F20 trades had PF 1.76-2.87 and EV +2.2% to +4.5%/trade, with week-block CIs of [+0.4, +4.3]% for base and [+1.4, +7.4]% for cap20.
   - For the engine variants, pooled across windows, the trades it drops have a *higher* PF than the ones it keeps: 1.20-1.41 vs 0.91-0.97.
4. **An SPY < SMA50 entry filter** gives mean / worst of 0.80/0.37 (base), 0.83/0.21 (cap20), 0.80/0.26 (cap25), 0.80/0.22 (cap30) and 0.68/0.16 (F1). It is worse than no filter.
   - F22 for cap30: the kept trades have PF 0.22 [0.04, 0.33], and the dropped trades have EV -2.44% [-5.72, -0.31].
   - In F26 the dropped trades lose (EV -1.46% [-2.64, -0.68] for cap30, -2.98% [-5.45, -1.90] for F1), but so do the kept ones (PF 0.34-0.67).
5. **No SPY-trend filter passes.** With an SMA200 or SMA50/200 entry filter, the joint week-block bootstrap still gives P(gate) = 0 for all 5, and the upper CI on the mean is at most 1.10 (F1 under SMA50/200 excluded: degenerate resample, n=54 kept in F22).
6. **Oracle bound.**

   | Variant | Mean / worst if flat in F22 (PF set to 1.00) | Mean / worst if flat in F22 and F26 |
   |---|---|---|
   | base | 0.96 / 0.58 | 1.03 / 0.91 |
   | cap20 | 1.01 / 0.65 | 1.07 / 0.93 |
   | cap25 | 1.00 / 0.60 | 1.06 / 0.98 |
   | cap30 | 1.00 / 0.65 | 1.06 / 0.87 |
   | F1 | 0.94 / 0.35 | 1.05 / 0.73 |

   With both windows flat, reaching a 1.20 mean would need F24 PF of 2.19-2.65, against 1.37-1.72 observed. **Going flat in bad tapes is necessary but not sufficient.** The entry edge in normal tapes (F15, F18, F20 at 0.73-1.06) is too thin.

## Agreement with backtester's claims

| Claim | Quant |
|---|---|
| Untouched PF mean/worst 0.87/0.44, 0.92/0.46, 0.90/0.43, 0.89/0.35, 0.80/0.20 | **Agree, exact** (diff 0.0000) |
| F22 0.20-0.46, F26 0.35-0.65 | **Agree** |
| "Only Jan-Oct 2024 positive" | **Agree with a wording fix.** F24 is the only window that is *clearly* positive (CI lower bound > 1 for cap20, cap30 and F1). cap20 F18 1.06 / F20 1.01, cap25 F18 1.01, cap30 F20 1.04 and F1 F18 1.05 are nominally above 1, within noise. |
| P(gate)=0, Holm 1.0, deflated best-of-5 0.72 | **Agree** (mine 0.714) |
| Highest upper CI on the mean 1.11 | **Agree for 1-week blocks** (mine 1.10). With 4-week blocks it is 1.23-1.31, so the mean leg alone is not excluded at every block length. The worst leg is excluded at both (P = 0), so the FAIL is robust. |
| Full-era means 1.07-1.11; bear_rates worst every time 0.65-0.84 | **Agree, exact** |
| Book trails SPY in 24/25 variant-eras | **Agree** (24/25 on CAGR, from the JSON). My scale-out book trails on **Sortino in 25/25**. |
| Costs at 0.34% no change | **Agree** (delta <= 0.004). At 0.10% the means are 0.85-0.98, which still fail. |
| F1 F22 n=87 | **Agree** (<100, >=30, CI wide but below 1) |
| Survivorship biased up | **Agree**; failures stand |
| pts_52w family dead | **Agree** |
| Next search needs a regime exit that goes flat in 2022-like tapes | **Partly agree.** It is necessary, but (a) SMA200-style trend filters are already in the engine or make things worse, (b) F26 failed in a tape with SPY above its averages, and (c) the oracle bound says flat-in-bad-tapes alone tops out near 1.07. The search also needs a better entry or exit edge in normal tapes. |

## Discrepancies found

None in the numbers. The only notes are the block-length sensitivity of the mean CI, the "only positive" wording, and the minor close-based exit optimism above.

## Suggested spec for the next search (pre-register before running)

- **Train / holdout.** Train on 2015-2021 (Jan-Dec, with warm-up). Hold out 2022+ and post-2026-06-29, untouched, and score it once.
- **Faster regime exit candidates, as a fixed short list (at most 4, Holm across them):**
  - SPY drawdown from its 63-day high > 8%;
  - SPY 20-day realized vol > 1.5x its 252-day median;
  - SP1500 breadth (% of names above SMA50) < 40% and falling;
  - SPY < SMA50 *and* SMA50 slope < 0.

  Each acts as an exit for open positions *and* an entry block. No SMA200 variants: the engine already has one.
- **Rally-failure guard.** In 2022 the losses were entries on days SPY was above SMA200 inside a bear. Test "no new entries for N sessions after SPY regains SMA200 from below" (N fixed at 20).
- **Report the oracle bound alongside every candidate,** so we can see how much of the remaining gap is entry edge.
- **Gate the variant on its normal-tape windows separately:** F15, F18, F20 and F24 each >= 1.00. A regime layer cannot fix those.
- **Keep reporting:**
  - next-open fills;
  - the signal_score tie-break;
  - the joint bootstrap at 1-week and 4-week blocks;
  - the 0.34% and 0.10% cost checks;
  - the scale-out book Sortino vs SPY;
  - MDD against the 20% line.

## Assumptions

- PF is equal-weight net % per trade, by entry date. Windows and eras are taken from `clean_rerun_results.json`.
- The bootstrap resamples whole calendar blocks jointly across variants, 3,000 reps. Resamples with no losing trades are capped at PF 10, which only affects F1 F22 at 4-week blocks.
- Sortino is annualized: daily mean x 252 / (downside RMS x sqrt 252), with target 0.
- The scale-out and regime-exit replays are approximations from stored paths (engine OHLC; F1 close-only).
- The analysis script ran over stdin (read-only). A copy is on the quant box at `/workspace/q1117/review.py`.

---

*Last compiled: 2026-11-17*
