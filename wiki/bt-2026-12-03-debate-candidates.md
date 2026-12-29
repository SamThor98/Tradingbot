---
source: experiments/backtester/debate_2026_12_03.py
created: 2026-12-03
updated: 2026-12-03
title: "Backtest 2026-12-03: debate candidates WS MCK, COST, COKE and TB HAE, FDS (OPCH dropped as cash-deal merger-arb), clean Schwab cache plus a Yahoo extend through the 12-02 close"
date: 2026-12-03
type: backtest
tags: [backtest, weekly_swing, trend_breakout, debate, late-entry, sortino, scale-out, costs, event-definition, clean-cache, merger-arb, regime]
---
# Debate candidates 2026-12-03

> No name beats its plugin pool on the long side after Holm. The only Holm hit is FDS TB STATE, and it is *below* the pool on n=3 (raw -3.73%, 0/3 beat, Holm .0045; three week-blocks, so the p is mechanical, not evidence). MCK is unchanged from 12-02 because no new week has completed: T20 +1.69% shrunk (raw +3.32, 14/20), LB **-0.22%**, Holm .63 (was .93; the family shrank from 21 to 15 tests, not new data). In its current 15-30 age bucket MCK's own OOS history has T20 +0.04% shrunk (LB -2.38) and STATE -2.79% shrunk (CI -5.94..-1.42). HAE is the best TB name but still noise: T20 +0.23% shrunk, LB -3.45, n=14. The new TB pool loses to SPY: OOS 2022+ n=21,525 onsets, T20 -0.42% and STATE -0.46% vs SPY, portfolio CAGR +0.7% vs SPY +9.4%. Engine regime gate is open: SPY 12-02 close **738.86 > SMA200 734.17** (+0.64%). Verdict: **no trade**, conviction 4/5. If forced: MCK at quarter size (scan stop 995.11, 5.70% below the 1055.26 close). COST at most eighth size (earnings 12-10, session 6). No COKE, no FDS, HAE at most quarter.

Script `experiments/backtester/debate_2026_12_03.py` (built by `_build_debate_2026_12_03.py` + `_tb_block_2026_12_03.py` from the 12-02 script; written 09:01 CT); run 09:01:22-09:08:06 CT; log `debate_2026_12_03_run.log`; results `results_debate_2026-12-03.json`; pool tables `pool_ws_fresh/late_2026-12-03.parquet`, `pool_tb_fresh/late_2026-12-03.parquet`; Yahoo log `debate_2026_12_03_fetch_log.txt` (fetch 09:01:54-09:05:15 CT). This note and its index entry were written 09:13 CT (index backed up to `index_backup_2026-12-03.md` first). Scan job 3264ea59b4, 12-02 closes. Definitions follow [[event-definitions]] v1.1. WS legs reuse [[bt-2026-12-02-debate-candidates]] unchanged. TB core follows [[bt-2026-10-22-trend-breakout-vs-weekly-swing]]. Bear side: [[quant-debate-2026-12-03]]. Context: [[bt-2026-11-17-clean-book-gate-rerun]], [[rulebook-2026-11-17]].

## Changes vs 12-02
- **Names.** WS MCK, COST, COKE (all tested 12-02). TB HAE, FDS (new, trend_breakout plugin). OPCH dropped: 12-02 close 31.54, 1.59% below the $32.05 CD&R/McKesson cash price, ATR14 0.10.
- **Prices.** Same Schwab `clean_rerun_2026_11_17` cache through 11-16 plus a free Yahoo extend through the 12-02 close (`CUT=2026-12-03`). Volume is now kept (cache volume; raw Yahoo volume for the appended sessions) because the TB VCP leg needs it. Yahoo-missing: ACA, ASTH, BKH, BLFS, INDV, MSGS, PSKY, QRVO, TCBI, WBD. No Schwab call.
- **Earnings added.** FDS 12-17 (session 11 from a 12-03 entry: outside the first 10, inside T20), HAE 2027-02-04, MCK 2027-02-03. COST 12-10 is session 6, so the halving rule applies. Macro inside every T20 hold: FOMC 12-09, CPI 12-10, CR expiry 12-11.
- **Sectors.** From `.sector_map_cache.json`: MCK/HAE XLV, COST/COKE XLP, FDS XLF. No peer lists; peer legs omitted.
- **New diagnostic.** `now_bucket_OOS`: each name's own OOS entries in its current onset-age bucket, shrunk toward the plugin pool's bucket mean. Not in the Holm family.

## trend_breakout leg (new)
`core/scan_catalog.py`: `trend_breakout` = "Stage 2 / VCP breakout", the live book. Gates in `stage_analysis.py`.
- **Event.** Daily. Stage 2 = close > SMA50 > SMA150 > SMA200, SMA200 above its value 18 sessions earlier, close >= 0.85 x 252-session high. VCP = each of the last 4 sessions' volume below the 50-session average. Onset = first session both hold, with at least 5 consecutive non-trigger sessions before it (gap>=5).
- **Exits.** T20 = 20th-session close from the next-open entry. STATE = next open after the first close with Stage 2 false, capped at 40 sessions (median hold 14).
- **Late entries.** Every 5 sessions inside the episode (onset to the first Stage 2 failure or the next onset), bucketed 1-14 / 15-30 / 31-60 / 60+.
- **Not replicated.** Breakout buffer, quality gates, rank, adaptive stops, 15/40 grace, MiroFish. The scan's TB list is narrower than these onsets.
- **How TB differs from WS.** WS is weekly (W-FRI close > SMA10w > SMA30w, SMA30w rising over 8 weeks, close >= 0.85 x 52-week high); a weekly flip already implies gap>=5. TB is daily and the VCP leg flickers, so the same session-count gap rule bites: OOS raw flips 28,331, gap>=5 onsets 21,534 (24% removed); IS 43,090 to 32,563.

**TB pool, OOS 2022+ fresh onsets (1,457 tickers, n=21,525; 0.34% RT):** T20 x SPY -0.42% (hit 44.4%), STATE x SPY -0.46%, T20 x sector -0.18%. Absolute win rate T20 47.5%, STATE 28.0%. Book (scale-out) mean -0.28%, x SPY -0.67%, Sortino -0.055 vs SPY 0.082 on the same dates. IS (2015-10-16..2021): T20 +0.03%, STATE -0.09%, n=32,563. Kappa: T20 10.0, STATE 15.0, book 31.9.
TB minus WS pool, OOS: T20 -0.18% (CI -0.54..+0.17), STATE +0.36% (CI -0.00..+0.72). Neither plugin beats SPY.
TB late buckets vs fresh (OOS T20 / STATE x SPY): fresh -0.42 / -0.46; 1-14 -0.39 / -0.44 (n=25,544); 15-30 -0.31 / -0.35 (n=13,387); 31-60 -0.08 / -0.56 (n=1,600); 60+ n=57. No bucket differs from fresh (p >= .30).

## Pool portfolios (OOS, daily equal weight across open positions, cash 0%)
| Book | CAGR | Sharpe | Sortino | maxDD | Win | Trades | Exposure | SPY same window (CAGR / Sharpe / Sortino / maxDD) |
|---|---|---|---|---|---|---|---|---|
| TB T20, 0.34% | +0.7% | 0.13 | 0.17 | -26.7% | 47.5% | 21,182 | 99.9% | +9.4% / 0.60 / 0.87 / -25.4% (to 12-02) |
| TB T20, 0.10% | +3.9% | 0.31 | 0.43 | -23.8% | 47.5% | 21,182 | 99.9% | same |
| TB book, 0.34% | -2.1% | -0.06 | -0.09 | -27.3% | 42.5% | 21,182 | 99.9% | same |
| WS T20, 0.34% | +3.1% | 0.26 | 0.38 | -25.5% | 48.0% | 16,560 | 99.6% | +9.3% / 0.59 / 0.85 / -25.4% (to 11-30) |
| WS book, 0.34% | +0.4% | 0.11 | 0.15 | -25.1% | 43.1% | 16,560 | 99.6% | same |

## Regime and admission
SPY 12-02 close (cache level, Yahoo-extended) **738.86 vs SMA200 734.17**: +4.69, +0.64% (12-01: +5.16, +0.70%). Matches [[quant-debate-2026-12-03]] (738.86 / 734.17 unadjusted).
Would the engine accept a 12-03 next-open entry? **Yes, on the regime rule.**
- `is_market_regime_bullish` (`sector_strength.py` 472-487) returns `close > sma_200`, which is true.
- `SCAN_ALLOW_BEAR_REGIME` defaults to false (`config.py` 1107-1108). The `.env` key also reads false. It is irrelevant while the regime is bullish.
- The scanner blocks only when the regime is not bullish, bear regime is not allowed, and no counter-trend bypass applies (`signal_scanner.py` 4512-4548).
- The live BUY gate calls the same function (`execution.py` 2034-2046). It is fail-open on exception (2047-2048).
- The next gate is the sector filter (`execution.py` 2050-2064, `SECTOR_FILTER_ENABLED` default true, fail-closed). It was not evaluated here.
- Margin is thin. If the live SPY history includes a partial 12-03 bar, an intraday drop of about 0.64% would flip the BUY gate.

## Per name (OOS 2022+, fresh onsets; excess vs SPY in %, shrunk w = n/(n+kappa) toward the plugin pool)
LB is the 2.5% week-block bootstrap lower bound on the name's raw mean. Holm is over 15 name tests (5 names x T20/STATE/book).

| Name | Plugin, bucket | OOS n | T20 shrunk (raw, beat, CI, Holm) | STATE shrunk (raw, beat, CI, Holm) | Current bucket, own OOS (T20 / STATE shrunk, n, T20 LB) | Book Sortino (SPY same dates) | T20 portfolio CAGR / Sharpe / maxDD / exp (SPY) | IS n, T20 / STATE raw | Earnings in first 10 s |
|---|---|---|---|---|---|---|---|---|---|
| MCK | WS, late 15-30 (onset 10-30; 19 s at wk 11-27, 22 s through 12-02); stretch +5.74%; SMA150<SMA200 | 20 (18 gap>=5) | **+1.69** (+3.32, 14/20, -0.22..+6.85, .63) | -0.39 (-0.07, 8/19, -2.61..+2.75, 1.0) | +0.04 / **-2.79** (n=27; LB -2.38; STATE CI -5.94..-1.42) | 1.53 (-0.01) | +13.8% / 0.93 / -14.8% / 30% (SPY +9.3%) | 22, -1.79 / -0.21 (flip) | No (02-03) |
| COST | WS, late 1-14 (onset 11-20, 4 s); stretch +10.24%; SMA150<SMA200 | 18 (18) | +0.37 (+0.97, 12/17, -1.74..+3.40, 1.0) | -0.50 (-0.24, 10/17, -2.88..+2.32, 1.0) | +0.10 / -0.51 (n=28; LB -1.65) | 0.91 (0.67) | +7.9% / 0.77 / -17.2% / 27% (SPY +10.7%) | 23, +0.82 / +2.27 | **Yes, 12-10 (s6): halve** |
| COKE | WS, fresh (11-27, gap 5); stretch +7.89%; SMA150<SMA200; ATR 4.0% | 20 (18) | +0.20 (+0.59, 8/19, -5.66..+7.40, 1.0) | -0.73 (-0.65, 8/19, -6.48..+6.32, 1.0) | = fresh row | -0.01 (0.93) | +7.3% / 0.43 / -26.1% / 30% (SPY +10.1%); book CAGR +0.2%, maxDD -32% | 14, +1.91 / +5.14 (flip) | No |
| HAE | TB, 1-14 (onset 11-16, 11 s, gap 27); stretch +6.49%; 94.5% of 52w high; trigger on 12-02 | 15 (T20 14) | +0.23 (+0.70, 7/14, -3.45..+4.71, 1.0) | -0.28 (-0.09, 4/14, -3.53..+4.21, 1.0) | +0.53 / -0.62 (n=16; LB -5.94) | 0.11 (-0.04) | +0.6% / 0.11 / -27.4% / 19% (SPY +10.4%) | 22, +1.10 / +5.12 | No (02-04) |
| FDS | TB, 1-14 (onset 11-16, 11 s, gap 11); stretch +7.28%; 95.0% of 52w high; trigger on 12-02 | 5 (T20 4, STATE 3) | -0.36 (-0.22, 1/4, -5.31..+6.59, 1.0) | **-1.00** (-3.73, 0/3, -5.58..-0.63, **.0045**, n=3) | -1.67 / -1.31 (n=5, 0/5 beat; LB -5.84) | -0.05 (0.45) | +0.4% / 0.10 / -10.4% / 7% (SPY +8.8%) | 22, +1.01 / +1.19 | No (12-17 = s11, inside T20) |

Ranking by T20 shrunk: MCK, COST, HAE, COKE, FDS. Nothing is long-significant after Holm. Every T20 LB is below 0, so nothing clears the bootstrap-LB > 0 bar.
TB trade detail: HAE's last two closed onsets carry the record (2026-07-10 T20 +13.4%, 2026-09-24 +10.5%). The 2022-23 cluster is mostly negative, and 2025-12-26 was -16.6%. FDS's 2026-10-28 onset is +10.4% on T20 but still open on STATE, so FDS STATE n=3 (all 2023-24) leaves out its only live winner.

## MCK: what one more day changed (12-02 run vs 12-03 run)
| Item | 12-02 (12-01 close) | 12-03 (12-02 close) |
|---|---|---|
| Close (chair raw / cache TR) | 1044.68 / 1045.59 | 1055.26 / 1056.18 (+1.0%) |
| Onset age, bucket | 19 s at wk 11-27 (21 through 12-01), 15-30 | 19 s at wk 11-27 (22 through 12-02), 15-30 |
| Stretch vs SMA50 | +5.02% | +5.74% |
| T20 shrunk / raw / LB / p | +1.69 / +3.32 / -0.22 / .049 | same (no new completed week) |
| T20 Holm | .93 (21 tests) | .63 (15 tests) |
| STATE shrunk / Holm | -0.39 / 1.0 | same |
| Book x SPY shrunk / Holm | +0.24 / .68 | +0.24 / .47 |
| 15-30 bucket (own OOS) | T20 +0.35% raw, LB -2.30 | T20 +0.35% raw, shrunk +0.04, LB -2.38; STATE -2.79 shrunk, CI below 0 |
| Scan stop / distance | 986.10 / 5.61% | 995.11 / 5.70% |
| Book stop % / ATR14 % | 5.61 / 2.24 | 5.65 / 2.26 |
| SPY over SMA200 | +0.70% | +0.64% |
Net: one more up day raised the price, the stop and the stretch. It moved no test. The lower Holm value comes from the smaller test family, not from new evidence.

## Verdict
**No trade.** Conviction 4/5.
If forced: **MCK, quarter size.** Earnings 02-03, outside the hold.
- Stop: scan 995.11, 5.70% below 1055.26. Book stop 5.65%.
- Cost is about 0.06R (0.34% / 5.7%).

Why MCK, by mechanism:
- It is the only name with a positive fresh-onset T20 drift that survives shrinkage (+1.69%).
- Low volatility (ATR 2.26%) keeps cost per R small.
- No event risk falls inside the first 10 sessions.

Why only quarter size:
- The fresh-onset drift is mostly spent by the 15-30 bucket. The name's own late T20 is about 0, and its STATE is negative with the CI below 0.
- IS and OOS disagree (IS T20 -1.79).
- LB < 0, and Holm is n.s.

The others:
- COST: earnings fall at session 6, so halving takes it to eighth size at most. T20 LB -1.74.
- HAE: quarter at most. Its TB pool loses to SPY, and its name record is n=14 with LB -3.45 and recency-driven.
- COKE: no. Book Sortino -0.01, sequential maxDD -33%, and the T20 CI is wide.
- FDS: no. n=5, and STATE is below the pool.

## Flags
- **Lookahead.** Entries are at the next open after a completed bar. WS state uses completed weeks only. TB uses daily closes and volumes known at the signal close. The STATE exit uses the next open after the failure close. Earnings dates are scan-published dates. The PIT Beneish lag is 90 days.
- **Survivorship.** The pool is the current WS pool ticker list (1,457 tickers with OOS TB onsets). Delisted names are missing, which biases both pools upward. Yahoo-missing names were dropped.
- **Overfitting.** TB parameters are the live config defaults (0.85, 18, 4) and were not tuned. Gap>=5 and the 5-session late step were chosen today to mirror WS. Fifteen name tests were Holm-corrected. `now_bucket` and the pool-difference tests are diagnostics outside Holm. The TB definition follows the 10-22 precedent; it was not invented after seeing results.
- **Small n.** FDS n=3-5 (its Holm .0045 comes from three week-blocks). HAE n=14-16. MCK/COST/COKE n=17-20. Treat n as a size tilt, not a veto.
- **Costs.** Results are net of 0.34% round-trip. At 0.10%, TB T20 CAGR goes +0.7% to +3.9%, still below SPY's +9.4%. The book cost is about 0.05-0.07R per trade against near-zero gross.
- **Data.** Appended Yahoo volume is raw, not cache-scaled; it only affects VCP on the last 12 sessions. Cache-level closes differ slightly from chair raw closes (dividend scaling). The TB replica is not the live scan: no quality gates or buffer.

## Rebuttal appendix (12-03, written 09:21 CT)
Quick tests for the 12-03 rebuttal (research wants MCK half, quant wants no trade). Script `experiments/backtester/rebuttal_2026_12_03.py`, results `results_rebuttal_2026-12-03.json`, log `rebuttal_2026_12_03_run.log`, rows `rebuttal_rows_2026-12-03.parquet`. Free data only: clean price cache through 11-16, the repo's `.earnings_cache.json` (yfinance EPS actual vs estimate, read-only), and a yfinance pull for MCK. OOS 2022+ WS entries, week-block bootstrap (2,000 draws), excess vs SPY on T20 and STATE, same convention as above (0.34% on both legs, so the benchmark is charged too; vs SPY held, subtract another 0.34 pp).

### 1. Do positive estimate revisions lift late WS setups?
- **Point-in-time revision history: none.** The repo has no estimate-revision history. `.earnings_cache.json` holds actual vs estimate EPS per report; `.finnhub_cache.json` has 4 tickers; `.sharadar_cache.json` has 1; no EODHD data is cached. yfinance exposes only current `eps_revisions` / `eps_trend` snapshots. A revisions test is **untestable without lookahead**. The proxy below is the latest earnings surprise known at the signal date; it is not the same as revisions.
- **MCK snapshot today (yfinance, current only).** FY28 (+1y): 15 up / 0 down in 30 days; FY27 (0y): 7 up / 0 down. This confirms research's 15 / 0. EPS trend: FY27 44.62 to 46.10 and FY28 50.63 to 52.55 over 30 days, but only +0.005% in the last 7 days. The step came with the 11-04 report (beat +8.0%, 2-day reaction +10.1% vs SPY) and the 11-05 high. Price has since fallen 5.8%.
- **Proxy on the late pool (15-30 + 31-60, n=40,354; 73% have a report in the prior 110 days).**

| Late + condition | n | T20 excess (LB) | vs other known: T20 diff (LB) | STATE excess (LB) | STATE diff (LB) |
|---|---|---|---|---|---|
| beat >= 2% | 22,749 | -0.36% (-0.77) | +0.04 pp (-0.25) | -0.82% (-1.12) | +0.42 pp (+0.10) |
| beat >= 5% | 18,952 | -0.23% (-0.65) | **+0.39 pp (+0.14)** | -0.71% (-1.02) | **+0.59 pp (+0.32)** |
| miss / inline (< 2%) | 6,812 | -0.40% (-0.92) | -0.04 pp (-0.31) | -1.24% (-1.69) | -0.42 pp (-0.72) |
| 2-day reaction >= +3% | 14,821 | -0.34% (-0.73) | +0.07 pp (-0.20) | -0.85% (-1.19) | +0.14 pp (-0.15) |
| beat >= 5% and reaction >= +8% (MCK-like) | 5,456 | -0.09% | n/a | -0.84% | n/a |
| beat >= 5%, 2R already hit, dist < -4%, reaction >= +8% | 1,581 | +0.20% | n/a | -0.44% | n/a |

Shrunk equals raw here (kappa 10, w ~ 1). By bucket, beat >= 5% in 15-30 gives T20 diff +0.39 pp (LB +0.06); in 31-60, +0.37 pp (LB +0.03), STATE +0.65 pp (LB +0.27). So a clean beat is worth about +0.4 pp T20 and +0.6 pp STATE: nominal, small, about the 0.34% round-trip cost. Absolute excess stays negative in every cell except the thin MCK-like cell (+0.20% T20, STATE still -0.44%). Verdict: no lift large enough to move MCK from quarter to half. These are 72 uncorrected comparisons (no Holm), so treat the positive LBs as nominal. MCK's own record (fresh T20 +1.69% shrunk) already contains its beats.

### 2. Stop: 995.11 (2.52 ATR, 5.70%) vs 1007.57 (2.0 ATR, 4.52%)
ATR14 now 2.26% (23.85); 995.11 = 2.52 ATR, 1007.57 = 2.00 ATR. Entry at next open, daily-low touch, fill at the stop (gap fills at the open), exit T20 close otherwise, 0.34% costs.

| Sample | n | Stop-out in 20 s, 2.0 / 2.52 ATR / book % | T20 excess net of stop, 2.0 / 2.52 / book % | No-stop T20 |
|---|---|---|---|---|
| MCK fresh OOS onsets | 19 | 36.8% / 21.1% / 15.8% | +1.70% / +2.60% / +2.98% | +2.88% |
| MCK late 15-60 entries | 56 | 48.2% / 32.1% / 28.6% | -0.52% / +0.03% / +0.17% | +0.43% |
| Late pool, ATR 1.7-2.9% (MCK-like) | 21,777 | 54.0% / 44.3% / 44.8% | -0.79% / -0.76% / -0.77% | -0.61% |
| Late pool, all ATR | 40,354 | 52.5% / 42.5% / 42.3% | -0.65% / -0.56% / -0.62% | -0.37% |

Paired difference (2.52 minus 2.0 ATR), T20 excess: MCK-like late pool +0.03 pp (CI -0.04..+0.11); all late +0.08 pp (CI +0.01..+0.16). Return per unit of stop distance: -0.060 (2.52) vs -0.083 (2.0). Conclusion: the tighter stop does not improve return; it gets hit 10 points more often (54% vs 44%), and MCK's own history is better with the wider stop (n small, in-sample). The only advantage of 1007.57 is $12 less risk per share ($47.69 vs $60.15). Use **995.11** and size by dollar risk. Neither stop makes the setup positive: the late pool is negative under both.

**The 11-05 2R hit.** Confirmed. From the 11-02 open (994.74, adjusted series), ATR 22.30, the 2R target (+4 ATR) was 1083.95 and it first traded through on 11-05; the post-onset high is 1120.52 (11-05), close high 1104.08. The 12-02 close 1055.26 is 5.82% below the intraday high and 4.42% below the close high. So the current ticket is effectively a late re-entry after a completed onset trade, which is exactly what the 15-30 bucket measures. In the late pool 61% of entries (24,647) already hit 2R since onset: T20 -0.25% vs -0.58% for those that had not (diff +0.33 pp, LB -0.04): no penalty. Quant's "target above the 52-week high" is true: 1150.64 is 2.7% above 1120.52 and 9.0% above the 1055.26 entry. I did not test target-above-high; T20 and STATE exits do not use the target.

### 3. Distance from the post-onset high (late 15-60)
| Condition | n | T20 excess | T20 diff vs rest (LB) | STATE excess | STATE diff vs rest (LB) |
|---|---|---|---|---|---|
| more than 5% below the post-onset high | 11,352 | -0.06% | +0.44 pp (-0.02) | -0.70% | +0.34 pp (-0.07) |
| ... within 15-30 | 6,429 | -0.06% | +0.59 pp (+0.11) | -0.67% | +0.42 pp (-0.03) |
| within 2% of the high | 13,676 | -0.61% | -0.35 pp (-0.77) | -1.12% | -0.26 pp (-0.66) |
| 2R hit and more than 5% below | 7,217 | +0.12% | +0.60 pp (+0.06) | -0.71% | +0.28 pp (-0.13) |

Setups more than 5% below the high do slightly better, not worse. This is nominal, with the LB at or just under 0 and the sign consistent with pullback entries not being worse. MCK at -5.82% is in that group. Absolute T20 excess is still about 0. At the high is the worst group (-0.61%).

### Flags
- **Lookahead.** Surprise uses the last report dated before the signal (110-day look-back). Same-day reports are excluded. Entries are at the next open. The 2R-hit and high-distance features use bars up to the signal only.
- **Survivorship.** Pool uses today's tickers, so both samples are optimistic.
- **Overfitting.** About 72 uncorrected pool comparisons plus the stop and distance cuts. The conditioned cells have 231-246 week-blocks but overlapping signals across tickers.
- **Small n.** MCK own n=19 (fresh) and 56 (late). The stop result on MCK is a path-specific in-sample view.
- **Costs and data.** The excess convention charges 0.34% to both legs. The stop fill at the stop price is optimistic on gaps, and daily-low touches may be intraday noise. The price cache ends 11-16, so recent signals without 20 forward sessions are excluded from the pool; MCK's current figures are from yfinance (adjusted).

### Final call
**NO TRADE, conviction 4/5.** If forced: **MCK quarter size, 1 share, stop 995.11** (about $60 risk). Not half: a clean beat adds about +0.4 pp, and the current-state cells still net about 0 after costs. Not quant's 1007.57: it gets hit more and returns no more.
