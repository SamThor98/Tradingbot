---
source: experiments/backtester/debate_2026_12_02.py
created: 2026-12-02
updated: 2026-12-02
title: "Backtest 2026-12-02: debate candidates PAYC, TMO, GME, MCK, COKE, COST, USPH, ZBH (OPCH remains dropped as cash-deal merger-arb), on the clean Schwab cache plus a Yahoo extend through the 12-01 close"
date: 2026-12-02
type: backtest
tags: [backtest, weekly_swing, debate, late-entry, sortino, scale-out, costs, event-definition, clean-cache, merger-arb, regime]
---
# Debate candidates 2026-12-02

> No name beats the WS pool on the long side after Holm. The only Holm hit is USPH STATE, and it is *below* the pool: shrunk -4.01%, CI -16.78..-4.53, raw p .0003, Holm .006, 0/7 beat SPY. OPCH stays dropped as a cash-deal merger-arb (CD&R/McKesson, $32.05/share; 12-01 close 31.57, 1.50% below the deal). No cash deal was found for TMO, MCK, USPH or ZBH. Among the eight names, MCK has the best usable OOS record (n=18-20, T20 +1.69% shrunk, book Sortino 1.53 vs SPY -0.01, 14/20 beat, portfolio CAGR +12.5% vs SPY +9.5%) but is not significant after Holm (T20 Holm .93, book Holm .68), the 2.5% bootstrap lower bound is below 0 (T20 LB -0.22%), it is late 15-30, SMA150<SMA200, and the IS book flips (IS T20 -1.79%, book Sortino -0.47). COST is still modestly positive on T20 (+0.37% shrunk) but late 1-14, earnings land 12-10 inside the first 10 sessions, and book x SPY is still -0.19%. PAYC and TMO are already below SMA50 at the 12-01 close. GME is late 15-30 with OOS n=1 (no Holm p) and earnings 12-08. Verdict: **no trade**. If forced, take MCK at quarter size (minimum tilt; no earnings inside the first 10 sessions). The WS book still nets about 0R, unchanged from 12-01: gross +0.037R, cost 0.052R, net about -0.015R. Book Sortino is -0.015 against 0.15 for SPY on the same dates. Portfolio CAGR +0.4% vs SPY +9.3% through 11-30.

Script `experiments/backtester/debate_2026_12_02.py`; results `results_debate_2026-12-02.json`; pool tables `pool_ws_fresh_2026-12-02.parquet`, `pool_ws_late_2026-12-02.parquet`; Yahoo log `debate_2026_12_02_fetch_log.txt` (fetch 08:54:43-08:57:46 CT). Scan job 34baa76912 ([[scan-quality-2026-12-02]]), confirmed completed-bar WS only, week ending 11-27, priced at the 12-01 close. OPCH is on the official 43-row scan but is already dropped. Definitions follow [[event-definitions]] v1.1. The script reuses [[bt-2026-12-01-debate-candidates]] unchanged except for the items listed below. Context: [[bt-2026-11-17-clean-book-gate-rerun]], [[rulebook-2026-11-17]].

## Changes vs 12-01
- **Names.** Confirmed WS slate at the 12-01 close: PAYC, TMO, GME, MCK, COKE, COST, USPH, ZBH. OPCH remains dropped as cash-deal merger-arb (see below). PAYC, GME, COKE and COST were tested yesterday. TMO, MCK, USPH and ZBH are new.
- **Prices.** Same Schwab `clean_rerun_2026_11_17` cache through 2026-11-16, plus a free Yahoo (yfinance, auto_adjust) extend through the 12-01 close for the WS pool, names, peers, sector ETFs and SPY. Unfinished 12-02 bars are dropped (`CUT=2026-12-02`). Logged in `debate_2026_12_02_fetch_log.txt`. No Schwab call. Cache last bar is 2026-12-01 for SPY and all eight names. Yahoo-missing: ACA, ASTH, BKH, BLFS, INDV, MSGS, PSKY, QRVO, TCBI, WBD. Same quality drops as 12-01, plus a handful of Yahoo empty/delisted warnings (DV, HZO, KVUE, RAMP) that were already off the clean set or failed the quality screen.
- **Earnings.** Still `earnings_dates_2026-10-29.json`, plus scan dates that fall inside a T20 hold from a 12-02 entry: GME 12-08, COST 12-10 (already in the JSON as 2026-12-10T15:00:00). No listed earnings date inside a T20 hold for PAYC (last 2026-08-05), TMO (last 2026-10-21), MCK (last 2026-08-05), COKE (last 2026-11-04), USPH (last 2026-08-06) or ZBH (last 2026-08-05). Macro inside every T20 hold: FOMC 12-09, CPI 12-10, CR expiry 12-11.
- **Peers and sector.** PAYC = TYL, GWRE, MANH, PCTY, APPF (the [[bt-2026-11-11-debate-candidates]] APPF basket with PAYC swapped for APPF). GME = BBY, DKS, ULTA, WSM, BBWI. TMO = DHR, A, WAT, MTD, IQV (the 11-11 DHR basket with TMO swapped for DHR). MCK, COKE, COST, USPH and ZBH have no prior peer list; peer legs are omitted. Sectors from the cache: PAYC XLK, TMO/MCK/USPH/ZBH XLV, GME XLY, COKE/COST XLP. Missing alt ETFs were not fetched, same as 12-01.
- **Completed weeks.** WS state is still on completed W-FRI weeks. The last completed week is 11-27. The 12-01 bar does not set any state; it only updates the current close, stretch and SMAs. Session counts and late buckets in the "now" column are as of that completed week, same as 12-01. Counting through the 12-01 close would add two sessions (11-30 and 12-01) and would move ZBH from 1-14 to 15-30 and USPH from 15-30 to 31-60; no other name changes bucket.

## OPCH (dropped)
Cash merger: CD&R and McKesson, $32.05/share, as documented in [[bt-2026-12-01-debate-candidates]] (agreement dated 2026-10-05). Pre-announce close 2026-10-02 was 22.64. From 2026-10-06 through 12-01, closes ran 31.00-31.85. 12-01 close 31.57 is 1.50% below the deal price. ATR14 on our series is 0.10, post-deal compression, not a data error. Not ranked and not a forced pick. No cash-deal target was found for TMO, MCK, USPH or ZBH: USPH is an acquirer of clinics, MCK is the buyer in the OPCH deal, and TMO and ZBH look like going concerns.

## Regime and admission
Completed-bar check on the extended SPY series (Yahoo, unadjusted): 12-01 close **739.05 vs SMA200 733.89** (+5.16 / +0.70%), so `close > SMA200` is true. On the adjusted series the same close sits above SMA200 731.58 (+7.47). Both bases are above, so the adjust choice does not change the call. For reference, the 11-30 unadjusted close was under SMA200 (732.92 vs 733.60); that is no longer true.

The live 12-02 premarket scan (job 34baa76912) already recorded the same completed 12-01 bar and was not gate-blocked: `diagnostics.regime_bullish=True`, `spy_price=739.05`, `spy_sma_200=733.89`, `regime_history_provider=schwab`, `scan_allow_bear_regime=False`, `scan_blocked=0`, `bar_last_date=2026-12-01` (`last_scan` in `webapp.db`, updated 08:47:10 CT).

Would the engine accept a 12-02 next-open entry? **Yes.** `is_market_regime_bullish` is `price = df["close"].iloc[-1] > sma_200` (`sector_strength.py` 419-487, decision at 472-487). `SCAN_ALLOW_BEAR_REGIME` defaults to false (`config.py` 1107-1108). The scanner blocks only when the regime is not bullish and bear-regime is not allowed (`signal_scanner.py` 4512-4548, reason `bear_regime_spy_below_200sma`). The live BUY gate calls the same function and returns `"REGIME GATE: ... No new BUY orders in bear regime."` when it is not bullish (`execution.py` 2034-2046). That BUY path does not consult `SCAN_ALLOW_BEAR_REGIME`. The exception path at 2047-2048 is fail-open (warn only). Because the completed 12-01 close is above SMA200, neither the scan gate nor the live BUY gate would refuse a next-open entry on the regime rule. This does not make the slate a trade: no name clears Holm, and every name's T20 lower bound is at or below 0.

No pre-registered 11-18 / quant *debate* rule auto-drops or auto-admits a slate from this gate, so the eight names are still ranked. Same-day admission order does not apply: this run is per-name tests plus an equal-weight WS-pool book, the same as 12-01.

## COKE n=20 vs quant n=93
Quant's n=93 is full-sample 2015+ every-day non-overlapping trades on the daily close>SMA50>SMA200 template (46/93 wins in [[quant-debate-2026-12-01]]), not weekly-swing plugin onsets. Quant's own 2022+ every-day count is 40 and fresh 2022+ is 8/18; this desk's OOS 2022+ weekly-onset n is 20 (18 with gap>=5). Same split as [[event-definitions]]: quant re-enters every template-on day and pools 2015+ as in-sample.

## Per name (OOS 2022+, fresh onsets; excess vs SPY in %, shrunk w = n/(n+kappa), kappa >= 10 per metric)

LB is the 2.5% week-block bootstrap lower bound on that name's raw mean (not vs the pool). Holm is over the 21 name-level tests (7 names x T20/STATE/book; GME OOS n=1 is excluded). 4-week block p-values are in the notes where they differ.

| Name | Bucket (completed wk 11-27) | OOS n (gap>=5) | T20 shrunk (CI, Holm, LB) | STATE shrunk (CI, Holm, LB) | Events in a T20 hold | Book Sortino (SPY same dates) | Book x SPY shrunk | IS n, T20 / STATE raw |
|---|---|---|---|---|---|---|---|---|
| MCK | late 15-30 (onset 10-30, 19 s), stretch +5.02% (chair/raw close 1044.68; TR 1045.59), SMA150<SMA200 | 20 (18) | **+1.69** (raw +3.32; 14/20 beat; CI -0.22..+6.85; p .049; Holm .93; LB **-0.22**; 4w p .098, CI -0.88..+7.53) | **-0.39** (raw -0.07; 8/19; CI -2.61..+2.75; p .58; Holm 1.0; LB -2.61) | Macro only (FOMC 12-09, CPI 12-10, CR 12-11). JSON last earnings 2026-08-05; none listed inside the hold. | 1.53 (-0.01) | +0.24 (raw +2.80; p .034; Holm .68; LB -0.32) | 22, -1.79 / -0.21 (IS/OOS flip) |
| COST | late 1-14 (onset 11-20, 4 s), earnings 12-10 inside first 10 sessions; SMA150<SMA200; raw close 1077.06, stretch +6.71% scan-quality / TR close 1107.32, stretch +9.38% | 18 (18) | **+0.37** (raw +0.97; 12/17 beat; CI -1.74..+3.40; p .36; Holm 1.0; LB -1.74) | **-0.50** (raw -0.24; 10/17; CI -2.88..+2.32; p .69; Holm 1.0; LB -2.88) | Earnings 12-10, plus the same macro. Half size by rule if taken. | 0.91 (0.67) | -0.19 | 23, +0.82 / +2.27 (STATE raw p .021 vs pool, IS only) |
| GME | late 15-30 (onset 10-23, 24 s), stretch +0.81%, SMA150<SMA200; scan Beneish 2.07 (PIT unavailable here) | 1 (1) | **+0.72** (raw +16.92; n=1, no CI / no Holm p) | pool only (STATE n=0; shrunk -0.83) | Earnings 12-08 inside first 10 sessions, plus the same macro. Half size by rule if taken. | n/a (n=1) | -0.27 (raw +16.92, w=0.015) | 5, +118.0 / -14.8 (2020-21 meme; STATE IS p .0003) |
| ZBH | late 1-14 (onset 11-06, 14 s; would be 15-30 if counted through 12-01), stretch +7.55%, SMA150<SMA200, PIT Beneish -2.59 | 8 (8) | **+0.33** (raw +1.70; 4/7 beat; CI -2.22..+6.28; p .39; Holm 1.0; LB -2.22) | **-1.74** (raw -3.57; 1/7; CI -6.69..-0.48, below 0; p .082; Holm 1.0; LB -6.69) | Macro only. JSON last earnings 2026-08-05; none listed inside the hold. | 0.27 (-0.18) | -0.35 | 16, +0.90 / -1.70 |
| COKE | fresh (11-27, gap 5), stretch +5.25% now / +8.57% at onset, SMA150<SMA200 | 20 (18) | **+0.20** (raw +0.59; 8/19 beat; CI -5.66..+7.40; p .80; Holm 1.0; LB -5.66) | **-0.73** (raw -0.65; 8/19; CI -6.48..+6.32; p .99; Holm 1.0; LB -6.48) | Macro only. JSON last 2026-11-04, already past; 2023-26 earn5 still gapped. | -0.01 (0.93) | -0.80 | 14, +1.91 / +5.14 (book IS/OOS flip) |
| PAYC | fresh (11-27, gap 5), 12-01 close already below SMA50 (chair/raw 237.42, stretch -2.43%; TR 237.79, stretch -2.29%; at onset +1.26%) | 9 (9) | **-0.38** (raw -0.74; 4/7 beat; CI -8.36..+6.31; p .92; Holm 1.0; LB -8.36) | **-0.90** (raw -1.03; 4/8; CI -7.51..+5.32; p .92; Holm 1.0; LB -7.51) | Macro only. JSON last earnings 2026-08-05; none listed inside the hold. | -0.17 (-0.36) | -0.37 | 20, +0.77 / +1.65 |
| TMO | fresh (11-27, gap 5), 12-01 close already below SMA50 (676.96, stretch -0.94%; at onset +0.11%) | 10 (9) | **-0.75** (raw -1.72; 4/9 beat; CI -5.94..+2.29; p .48; Holm 1.0; LB -5.94) | **-1.04** (raw -1.38; 2/9; CI -5.05..+3.73; p .74; Holm 1.0; LB -5.05) | Macro only. JSON last earnings 2026-10-21; none listed inside the hold. | 0.31 (0.85) | -0.59 | 30, +1.42 / +0.19 (IS T20 raw p .045, IS only) |
| USPH | late 15-30 (onset 10-16, 29 s; would be 31-60 if counted through 12-01), stretch +6.77%, SMA150<SMA200 | 8 (8) | **-0.94** (raw -2.41; 3/8 beat; CI -9.84..+5.81; p .57; Holm 1.0; LB -9.84) | **-4.01** (raw -10.32; 0/7 beat; CI -16.78..-4.53, below 0; p .0003; **Holm .006**; LB -16.78) | Macro only. JSON last earnings 2026-08-06; none listed inside the hold. | -0.53 (1.37) | -0.98 | 10, +1.05 / +3.56 (IS/OOS flip on STATE) |

Ranking by OOS T20 shrunk, excluding the n=1 GME row for any size decision: MCK, COST, ZBH, COKE, PAYC, TMO, USPH. Nothing is long-significant after Holm. Every reported T20 LB is at or below 0, so nothing clears the bootstrap-LB>0 bar agreed with quant.

## OOS portfolios (0.34% RT; SPY total return on the same window)

| Name | T20 CAGR / Sharpe / maxDD / exposure | Book CAGR | SPY on that window |
|---|---|---|---|
| MCK | +13.8% / 0.93 / -15% / 30% (n=20) | +12.5% | +9.5%, Sortino 0.87, -25% |
| COST | +7.9% / 0.77 / -17% / 27% (n=17) | +8.0% | +10.7%, 0.96, -25% |
| COKE | +7.3% / 0.43 / -26% / 30% (n=19; 20% DD guardrail binds) | +0.2% | +10.1%, 0.93, -25% |
| ZBH | +1.5% / 0.20 / -14% / 11% (n=7) | +0.9% | +8.0%, 0.75, -25% |
| TMO | +0.2% / 0.07 / -20% / 15% (n=9; T20 guardrail binds) | +1.6% | +11.0%, 1.00, -25% |
| GME | +1.4% / 0.32 / -6% / 2% (n=1) | +1.4% | +8.0%, 0.75, -25% |
| PAYC | -4.2% / -0.19 / -40% / 12% (n=7; guardrail binds) | -2.1% | +10.6%, 0.96, -25% |
| USPH | -0.9% / 0.00 / -32% / 12% (n=8; guardrail binds) | -4.5% | +10.0%, 0.92, -25% |

Win rates (T20 > 0, OOS): MCK 75%, COST 71%, TMO 56%, ZBH 57%, COKE 53%, PAYC 43%, USPH 38%, GME 100% (n=1).

Late entries, from each name's own OOS T20 by bucket (n overlaps): MCK 1-14 +2.18 (35), 15-30 +0.35 (29) — the current 15-30 bucket is much weaker than MCK's own fresh window. COST 1-14 +0.51 (29), 15-30 -1.14 (28). ZBH 1-14 -2.52 (14), 15-30 -6.47 (10). COKE 1-14 -0.72 (28), 15-30 -3.23 (29). PAYC 1-14 -0.81 (13), 15-30 +2.31 (7). TMO 1-14 -3.08 (16), 15-30 -0.07 (18). USPH 1-14 -7.29 (13), 15-30 -19.39 (10). GME 1-14 +8.89 (2), 15-30 n_t20=0 (3 rows). Current MCK, GME and USPH sit in 15-30; COST and ZBH in 1-14; PAYC, TMO and COKE are fresh.

## Setup overall (WS pool, OOS 2022+)
| | Fresh | Late 1-14 | 15-30 | 31-60 | 60+ |
|---|---|---|---|---|---|
| n | 16,844 | 27,449 | 23,265 | 17,851 | 8,551 |
| T20 x SPY | -0.24 | -0.56 | -0.47 | -0.24 | -0.50 |
| STATE x SPY | -0.83 | -0.98 | -1.00 | -0.92 | -1.14 |
| Book x SPY | -0.53 | -0.69 | -0.69 | -0.51 | -0.80 |
| Book Sortino (SPY same dates) | -0.015 (0.15) | -0.052 (0.11) | -0.073 (0.09) | -0.019 (0.09) | -0.129 (0.00) |

- Onsets are unchanged from 12-01: no new completed week was added (last W-FRI is still 11-27). onset1 16,844. Fresh OOS T20 n 16,560.
- IS 2015-21: n 21,984, T20 +0.20, STATE +0.08, book Sortino 0.045 (SPY 0.11).
- Book in R: gross mean +0.037R, cost 0.052R, so net about -0.015R. 2/4-ATR bracket: +0.035R gross, cost 0.067R.
- Pool portfolio OOS, 2022-01-03 to 11-30, equal weight, cash 0%, exposure 99.6%, 16,560 trades:
  - T20: CAGR +3.1%, Sharpe 0.26, DD -26%, win 48%. At 0.10% cost: +6.0%.
  - Book: +0.4%, Sharpe 0.11, DD -25.1%, win 43%. At 0.10% cost: +4.1%.
  - Book with the 20% DD stop: breached on 2022-09-23, CAGR -3.6%.
  - SPY: +9.3%, Sharpe 0.59, DD -25%.
- **0R verdict unchanged.** The added 12-01 session does not change the completed-week book window (still through 11-30). Book Sortino is still -0.015 vs SPY 0.15 and CAGR +0.4% vs +9.3%, net about -0.015R. Late buckets are still no better than fresh. 48 pool split tests, Holm none significant.

## Forced pick and size
Call is **no trade**. Nothing is significant on the long side, every T20 bootstrap LB is at or below 0, PAYC and TMO are already off the SMA50 template, USPH is significantly worse on STATE, and GME is n=1 with earnings in the first 10 sessions.

If the desk is forced to pick, take **MCK at quarter size**. That is the 12-01 minimum-tilt rule (nothing significant -> quarter; earnings inside the first 10 sessions would cut that in half; MCK has no listed earnings in the hold). It is the least-bad OOS name, but the tilt is not an endorsement: late 15-30 (its own 15-30 T20 is only +0.35% vs +2.18% in 1-14), IS/OOS flip, LB below 0, Holm n.s., SMA150<SMA200. COST at eighth remains the less-flipped alternative if the desk wants the 12-01 name at the earnings haircut. Do not size COKE at full, and do not take USPH.

## Caveats
- **Holm / LB:** 21 name-level tests; only USPH STATE is significant, and it is worse than the pool. MCK's raw T20 p .049 and book p .034 do not survive Holm, and both LBs are below 0. 4-week blocks make MCK weaker (T20 p .098, book p .068, Holm 1.0).
- **IS/OOS flips:** MCK's OOS strength is the opposite of a negative IS book. USPH STATE also flips (IS +3.56, OOS -10.32). COKE's book still flips, same as 12-01. TMO's only raw hit is IS T20, not OOS.
- **Late entries:** MCK, GME and USPH are already 15-30 as of the 11-27 week. Counting through 12-01 would also push ZBH into 15-30 and USPH into 31-60.
- **Below SMA50:** PAYC and TMO have already lost the close>SMA50 template at the 12-01 close. A WS onset from 11-27 does not repair that.
- **Earnings and macro:** GME 12-08 and COST 12-10 land inside the first 10 sessions (half size if taken). FOMC 12-09, CPI 12-10 and CR expiry 12-11 sit inside every name's T20.
- **Merger-arb:** OPCH dropped. No cash-deal was found for TMO, MCK, USPH or ZBH. MCK is the buyer in the OPCH deal, not a cash target.
- **Regime:** the 12-01 close is above SMA200 and the engine would accept a next-open entry. That is not a reason to trade; it only removes yesterday's extra caution.
- **COST now-levels:** raw 12-01 close 1077.06 versus TR-extended 1107.32 because of the 11-24 $30 special dividend. Live snapshot uses raw/scan prints; stats use the TR series. State (on, onset 11-20) still matches the scan.
- **Current events:** several current trades have not completed T20/STATE. Incomplete trades are in n but not always in the T20 means (MCK 20 vs 19 STATE, COST 18 vs 17, COKE 20 vs 19, PAYC 9 vs 7, TMO 10 vs 9, ZBH 8 vs 7, GME STATE n=0).
- **GME:** OOS n=1, no Holm p, and the IS mean is the 2020-21 meme split (same warning as 12-01).

## Data gaps
- **Peers:** MCK, COKE, COST, USPH and ZBH have no prior basket, so peer excess is omitted rather than invented.
- **Alt ETFs:** missing alts were not fetched, same as 12-01.
- **COKE earnings:** JSON is gapped from 2022-11-01 to 2026-11-04, so earn5 splits for COKE in 2023-26 are incomplete.
- **Beneish:** GME scan-desk Beneish 2.07 is a manipulator-side flag; PIT Beneish is unavailable on this run (null). ZBH PIT is -2.59 (clean).


## Rebuttal reconciliation
Quant's 12-02 pass for MCK mixes two samples. Holm .042, the 2022+ LB of +0.23 and the fresh 2022+ LB of +0.07 are from the **daily** close>SMA50>SMA200 book (every-day 25/47, fresh 8/13), not from the weekly WS onsets. The weekly 13/21, EV +0.86 [+0.20,+1.55], is a matched comparison in [[quant-debate-2026-12-02]] and is explicitly "not the Holm sample." Session 43 is the same daily-template clock: on since 2026-10-01, 43 trading days through the 12-01 close. The pre-registered debate method uses weekly plugin onsets. That current run began 2026-10-30 (gap 25), so it is **late 15-30**: 19 sessions as of the completed 11-27 week, 21 through the 12-01 close. It does not jump to 31-60.

On the weekly dates the two desks can compare directly:

| | n | Result | Absolute | Excess vs SPY | Shrunk excess | 2.5% LB |
|---|---|---|---|---|---|---|
| Quant 2xATR/2R/60, next open (absolute R) | 21 (13 wins) | EV +0.86R, realR +0.90R | +3.70% (SPY +0.61%) | +3.09% / +0.82R | not shrunk | EV +0.20R |
| Same exit on *our* 20 onsets | 20 (12 wins) | EV +0.80R, realR +0.84R | +3.35% (SPY +0.52%) | +2.83% / +0.78R | not shrunk | EV +0.20R; excess % **-0.28%**; excess R +0.02 |
| Our T20 (official TR cache) | 20 | 14/20 beat SPY | **+3.94%** (SPY +0.62%) | **+3.32%** raw | **+1.69%** | raw excess **−0.22%** (week-block); Holm .93 vs pool |
| Our STATE | 19 | 8/19 beat SPY | **+1.56%** (SPY +1.63%) | **−0.07%** raw | **−0.39%** | −2.61%; Holm 1.0 |

Cause of the apparent gap, in that order:
- **(a) Absolute vs excess, and units.** MCK's 2022+ edge is not mostly SPY beta: SPY took only about +0.5% in the 2R windows. Switching from EV in R to excess *percent* is what flips the lower bound: on our 20 onsets the 2R EV LB stays +0.20R, but the excess-% LB is −0.28%. Our published T20 LB (−0.22%) is that same excess-% test, not a denial of the +0.80R EV.
- **(b) Exit.** T20 and 2R/60 have almost the same mean excess (+3.32% vs +2.83%). They disagree on individual trades (2024-07-26 hit +2R then gave it back, T20 −11%; 2025-09-12 stopped then T20 +8%). STATE is the exit that erases the edge (absolute +1.56% is all SPY). Choosing 2R/60 after seeing it work would be a method switch.
- **(c) Shrinkage.** Raw T20 +3.32% becomes +1.69% after shrink toward the WS pool. Book x SPY shrinks even harder (+2.80% to +0.24%). Quant does not shrink.
- **(d) Event set, 21 vs 20.** The one extra quant onset is 2025-09-26 (entry 2025-09-29) after 1 week off, a +2R win. Our plugin never recorded that Friday as an onset (next one is 2025-10-10, gap 15). Dropping it cuts EV from +0.86R to +0.80R. Small.
- **(e) Holm family.** Quant .042 is raw p .0059 on the daily 2022+ book, corrected across today's 8 names. It is not a Holm p on 13/21. Our .93 is T20 vs the WS pool across 21 name-level tests (7 names x T20/STATE/book). Different hypothesis, different family.

Current-bucket history under *our* method (OOS late marks, T20 excess vs SPY): 15-30 is n=27 completed / 29 signals, **+0.35%**, iid bootstrap LB **−2.30%**. STATE −3.71%, LB −5.96%. MCK's own 1-14 window is the strong one (+2.18%, LB still −0.56%). The 31-60 T20 is +0.50%, LB −1.73% — that is not the current weekly bucket, and it is not quant's daily 6/12 +0.50R.

Call is unchanged: **no trade**. The pre-registered tests still fail (T20 Holm n.s., excess LB below 0, STATE negative, current 15-30 bucket about 0 with LB below 0). If forced, MCK stays at quarter size. Conviction **4/5** for no trade. The raw 2R/60 and raw T20 excess are genuinely positive; that is why this is not a 5. It is not a reason to switch estimands mid-debate or to treat s43 as the weekly clock.

## Related Pages
- [[bt-2026-12-01-debate-candidates]] — prior debate run and the script this run reused
- [[scan-quality-2026-12-02]] — scan job 34baa76912 readout
- [[quant-debate-2026-12-01]] — quant's COKE n=93 every-day full-sample count
- [[event-definitions]] — v1.1 event rules; source of the COKE n split
- [[bt-2026-11-18-debate-candidates]] — method origin
- [[bt-2026-11-11-debate-candidates]] — PAYC and TMO/DHR peer baskets
- [[quant-2026-11-17-clean-rerun-review]] — engine refuses entries when SPY < SMA200
- [[rulebook-2026-11-17]] — money plan: SPY buy-and-hold TR
- [[index]]

---

*Last compiled: 2026-12-02*
