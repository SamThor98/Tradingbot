---
source: experiments/backtester/debate_2026_12_01.py
created: 2026-12-01
updated: 2026-12-01
title: "Backtest 2026-12-01: debate candidates PAYC, GME, COR, TOST, COKE, COST (OPCH dropped as cash-deal merger-arb), on the clean Schwab cache plus a Yahoo extend through the 11-30 close"
date: 2026-12-01
type: backtest
tags: [backtest, weekly_swing, debate, late-entry, sortino, scale-out, costs, event-definition, clean-cache, merger-arb, regime]
---
# Debate candidates 2026-12-01

> No name beats the WS pool after Holm. Nothing is significant. OPCH is a cash-deal merger-arb and is dropped (CD&R/McKesson, $32.05/share, announced 2026-10-05; 11-30 close 31.63, 1.31% below the deal; post-announce range 31.00-31.85; ATR14 0.10 is deal compression, not a bad print). Among the six remaining names, TOST is the only raw hit and it is *below* the pool: T20 shrunk -2.12%, CI -10.67..-0.45, raw p .044, Holm .66, no IS history. COST has the best usable OOS record (n=17-18, T20 +0.37% shrunk, book Sortino 0.91 vs SPY 0.67, win 71%) but is not above the pool after shrink (book x SPY -0.19%), is late 1-14, SMA150<SMA200, and earnings land 12-10 inside the first 10 sessions. PAYC, TOST and COKE are fresh on the week ending 11-27, but all three are gap=5 re-triggers, PAYC's 11-30 close is already below SMA50, and COKE is stretched >7% at onset with SMA150<SMA200. GME is late 15-30 with OOS n=1 (no Holm p) and earnings 12-08. Verdict: **no trade**. If forced, take COST at eighth size (quarter tilt, then half for earnings in the first 10 sessions). The WS book still nets about 0R, a bit worse than on 11-18: gross +0.037R, cost 0.052R, net about -0.015R. Book Sortino is -0.015 against 0.15 for SPY on the same dates. Portfolio CAGR +0.4% vs SPY +9.3% through 11-30.

Script `experiments/backtester/debate_2026_12_01.py`; results `results_debate_2026-12-01.json`; pool tables `pool_ws_fresh_2026-12-01.parquet`, `pool_ws_late_2026-12-01.parquet`; Yahoo log `debate_2026_12_01_fetch_log.txt`. Scan job 5ceb26544f ([[scan-quality-2026-12-01]]), confirmed completed-bar WS only, week ending 11-27, priced at the 11-30 close. AZTA, KNTK, and unconfirmed 12-01 TB bars are not used. Definitions follow [[event-definitions]] v1.1. The script reuses [[bt-2026-11-18-debate-candidates]] unchanged except for the items listed below. Context: [[bt-2026-11-17-clean-book-gate-rerun]], [[rulebook-2026-11-17]].

## Changes vs 11-18
- **Names.** Confirmed WS slate: PAYC, GME, COR, TOST, COKE, COST. OPCH was on the scan desk's confirmed list and is dropped as cash-deal merger-arb (see below). GME and TOST were tested in [[bt-2026-11-13-debate-candidates]] and [[bt-2026-11-16-debate-candidates]] / [[bt-2026-11-17-debate-candidates]].
- **Pool extend, logged.** History still comes from the Schwab `clean_rerun_2026_11_17/price_cache` (C: copy), bars through 11-16, with the same PR #69 quality screen and pre-listing trim. Because two completed W-FRI weeks (11-20, 11-27) have passed, a free Yahoo (yfinance, auto_adjust) pull extended the *whole WS pool* plus names, peers, sector ETFs and SPY through the 11-30 close, by applying Yahoo's return from the last overlapping cache bar onto the cache level. 11-18 only extended the name/peer set because no new completed week had occurred. Unfinished 12-01 bars are dropped (`CUT=2026-12-01`). No Schwab call. Fetch log: `debate_2026_12_01_fetch_log.txt` (1,524 lines). Yahoo-missing pool tickers not loaded: ACA, ASTH, BKH, BLFS, INDV, MSGS, PSKY, QRVO, TCBI, WBD. DV had no Yahoo data in the window.
- **COST special dividend.** COST paid a $30 special dividend on 2026-11-24. The overlap scale was 1.028 (cache 11-16 close 1113.74 vs Yahoo auto-adjusted 1083.31), so the TR-extended 11-30 close is 1110.06 versus the raw/scan print 1079.73. Live snapshot numbers below use the raw 11-30 print and the scan stretch. OOS stats use the TR series, which is the intended treatment. PAYC had a small scale of 1.0016 (raw 11-30 close 239.51 vs TR-extended 239.88). GME, COR, TOST, COKE and SPY had scale 1.0 and match the scan prints exactly (SPY 732.92).
- **Earnings.** Still `earnings_dates_2026-10-29.json`, plus scan dates that fall inside a T20 hold from a 12-01 entry: GME 12-08, COST 12-10 (already in the JSON as 2026-12-10T15:00:00). PAYC / COR / TOST / COKE next reports are in Feb 2027 and fall outside a T20 hold. TOST has no rows in the JSON, so historical earn5 is unavailable. COKE's JSON jumps from 2022-11-01 to 2026-11-04, so 2023-26 earn5 for COKE is incomplete.
- **Peers and sector.** PAYC = TYL, GWRE, MANH, PCTY, APPF (the [[bt-2026-11-11-debate-candidates]] APPF basket with PAYC swapped for APPF). GME = BBY, DKS, ULTA, WSM, BBWI. TOST = FISV, GPN, FOUR, XYZ, PYPL (the 11-13 list minus FI, which is Fiserv's ticker change of FISV already in the list). COR, COKE and COST have no prior peer list; peer legs are omitted. TOST sector is XLF (PR #35 / 11-13 override); the cache still says XLK, used as alt. Missing alt ETFs (XRT etc.) were not fetched, same as 11-18; GME alt remains none.
- **Completed weeks.** WS state is on completed W-FRI weeks. The last completed week is 11-27. The 11-30 bar does not set any state; it only updates the current close, stretch and SMAs.

## OPCH (dropped)
Cash merger: CD&R and McKesson, $32.05/share, agreement dated 2026-10-05, stockholder meeting 2026-12-15, expected close H1 2027. Pre-announce close 2026-10-02 was 22.64, matching the stated premium base. From 2026-10-06 through 11-30, closes ran 31.00-31.85. 11-30 close 31.63 is 1.31% below the deal price. ATR14 on our series is 0.10, which matches the scan desk print; that is post-deal compression, not a data error. First WS fire 11-13 is after the announcement, so the setup is the stock sitting near the deal price with SMA50 lagging. Not ranked and not a forced pick.

## Regime and admission
Completed-bar check on the extended SPY series: 11-30 close **732.92 vs SMA200 733.60** (-0.68 / -0.09%), matching the scan desk's yfinance figures. `close > SMA200` is false. The 12-01 scan ran because the unfinished in-session print was 738.95 vs SMA200 733.89 ([[scan-quality-2026-12-01]]). Scans from 11-19 through 11-27 were gate-blocked or missed.

No pre-registered 11-18 / quant *debate* rule was found that auto-drops a slate when the prior completed close is under SMA200, so the six names are still ranked. Separately, quant's clean-rerun review records that the engine already refuses entries when SPY < SMA200 (`SCAN_ALLOW_BEAR_REGIME=false`; see [[quant-2026-11-17-clean-rerun-review]]). A next-open entry after the 11-30 close would use that prior close and would be refused by that engine rule. Same-day admission order (the 10-slot, score-then-ticker rule from the holdout books) does not apply here: this run is per-name tests plus an equal-weight WS-pool book, the same as 11-18.

## Per name (OOS 2022+, fresh onsets; excess vs SPY in %, shrunk w = n/(n+kappa), kappa >= 10 per metric)

| Name | State now (completed wk 11-27) | OOS n (gap>=5) | T20 raw / shrunk | STATE raw / shrunk | Book Sortino (SPY same dates) | Book x SPY shrunk | Sig (Holm, 15 tests) | IS n, T20 / STATE raw |
|---|---|---|---|---|---|---|---|---|
| COST | late 1-14 (onset 11-20, 4 s), earnings 12-10 inside first 10 sessions; SMA150<SMA200; raw close 1079.73, stretch +7.36% (in-session was +9.60%) | 18 (18) | +0.97 / **+0.37** (12/17 beat) | -0.24 / **-0.50** (10/17) | 0.91 (0.67) | -0.19 | n.s. (1.0) | 23, +0.82 / +2.27 (STATE raw p .021 vs pool, IS only) |
| COKE | fresh (11-27, gap 5), stretch +7.15% now / +8.57% at onset, SMA150<SMA200 | 20 (18) | +0.59 / **+0.20** | -0.65 / **-0.73** | -0.01 (0.93) | -0.80 | n.s. (1.0) | 14, +1.91 / +5.14 (book IS/OOS flip) |
| PAYC | fresh (11-27, gap 5), 11-30 close already below SMA50 (scan 239.51, stretch -1.48%; at onset +1.26%) | 9 (9) | -0.74 / **-0.38** (4/7 beat) | -1.03 / **-0.90** (4/8) | -0.17 (-0.36) | -0.37 | n.s. (1.0) | 20, +0.77 / +1.65 |
| COR | late 1-14 (11-20, 4 s), SMA150<SMA200 (309 vs 316), no peers | 17 (17) | -2.21 / **-1.20** (CI -5.07..+0.60) | -0.75 / **-0.78** | -0.33 (0.30) | -0.81 | n.s. (1.0) | 23, -2.04 / -1.45 (IS also negative) |
| GME | late 15-30 (10-23, 24 s), earnings 12-08 inside first 10 sessions; SMA150<SMA200; stretch now +0.88%, was +11.0% at onset | 1 (1) | +16.92 / +0.72 (n=1, no CI) | n/a (trade still open) | n/a (n=1) | -0.27 | no Holm p (n=1) | 5, +118.0 / -14.79 (STATE 0/5, IS p .0003 vs pool; meme-driven) |
| TOST | fresh (11-27, gap 5), stretch +6.55% now / +8.13% at onset; no IS; no earnings history in the JSON | 12 (12) | -5.29 / **-2.12** (CI -10.67..-0.45; 3/10 beat) | -3.04 / **-1.81** (1/11 beat) | -0.21 (0.90) | -0.87 | raw p .044, Holm .66 (below pool) | 0 (listed 2021-09-22) |

Pool OOS: T20 -0.24, STATE -0.83, book x SPY -0.53. Sector and peer legs agree in sign with SPY where they exist. COST vs XLP is +2.75 T20 / +1.94 STATE. COKE vs XLP is +2.27 / +0.43. TOST vs XLF is -4.46 / -2.96, vs XLK -6.92 / -3.28, vs peers -2.64 / -0.46. PAYC vs XLK is -0.57 / -0.06, vs peers -0.57 / -2.42. COR vs XLV is -1.86 T20 / +1.63 STATE. Bracket mean R (2/4 ATR, 60 sessions): COST +0.36 (n=17), COKE -0.33 (n=18), PAYC -0.14 (n=7), COR -0.06 (n=16), TOST -0.10 (n=10), GME n=0. Costs in R: about 0.03-0.09R on the book stop and 0.03-0.10R on the bracket. At 0.10% round-trip cost no ranking changes.

Per-name OOS mini-portfolios, one position, cash 0%:

| Name | T20 CAGR / Sharpe / maxDD / exposure | Book CAGR | SPY CAGR, Sharpe, maxDD (same window) |
|---|---|---|---|
| COST | +7.9% / 0.77 / -17% / 27% | +8.0% (DD -13%, Sortino 1.26) | +10.7%, 0.66, -25% |
| COKE | +7.3% / 0.43 / -26% / 30% | +0.2% (DD -32%) | +10.1%, 0.65, -25% |
| GME | +1.4% / 0.32 / -6% / 2% (n=1) | +1.4% | +8.0%, 0.53, -25% |
| PAYC | -4.2% / -0.19 / -40% / 12% | -2.1% | +10.6%, 0.67, -25% |
| COR | -5.7% / -0.43 / -33% / 29% | -6.1% | +9.3%, 0.58, -25% |
| TOST | -8.8% / -0.34 / -41% / 20% | -3.3% | +9.4%, 0.58, -25% |

Win rates (T20 > 0, OOS): COST 71%, COKE 53%, PAYC 43%, COR 44%, TOST 30%, GME 100% (n=1).

Late entries, from each name's own OOS T20 by bucket (n overlaps): COST 1-14 +0.5 (29), 15-30 -1.1 (28); COKE 1-14 -0.7 (28), 15-30 -3.2 (29); PAYC 1-14 -0.8 (13), 15-30 +2.3 (7); COR 1-14 +1.9 (24), 15-30 +2.4 (23); TOST 1-14 -1.3 (17), 15-30 +7.6 (10); GME 1-14 +8.9 (2), 15-30 n_t20=0 (3 rows). Current COST and COR sit in 1-14; GME in 15-30.

GME meme split (all fresh onsets 2015+): with_2021 n=6, T20 +101.2% (one 2020-12-24 event at +591%), STATE -14.8%; ex_2020_2021 n=2, T20 -6.0%, STATE -17.6%. The current 10-23 onset is the only OOS event and has not completed STATE.

## Setup overall (WS pool, OOS 2022+)
| | Fresh | Late 1-14 | 15-30 | 31-60 | 60+ |
|---|---|---|---|---|---|
| n | 16,844 | 27,449 | 23,265 | 17,851 | 8,553 |
| T20 x SPY | -0.24 | -0.56 | -0.47 | -0.24 | -0.50 |
| STATE x SPY | -0.83 | -0.98 | -1.00 | -0.92 | -1.14 |
| Book x SPY | -0.53 | -0.69 | -0.69 | -0.51 | -0.80 |
| Book Sortino (SPY same dates) | -0.015 (0.15) | -0.052 (0.11) | -0.073 (0.09) | -0.019 (0.09) | -0.129 (0.00) |

- Onsets: onset1 16,844; onset5 15,765; onset10 11,907. Two more completed weeks added about 383 fresh OOS onsets versus 11-18 (n 16,461).
- IS 2015-21: n 21,984, T20 +0.20, STATE +0.08, book Sortino 0.045 (SPY 0.11).
- Book in R: gross mean +0.037R, cost 0.052R, so net about -0.015R. 2/4-ATR bracket: +0.037R gross, cost 0.067R.
- Pool portfolio OOS, 2022-01-03 to 11-30, equal weight, cash 0%, exposure 99.6%, 16,560 trades:
  - T20: CAGR +3.1%, Sharpe 0.26, DD -26%, win 48%. At 0.10% cost: +6.0%.
  - Book: +0.4%, Sharpe 0.11, DD -25.1%, win 43%. At 0.10% cost: +4.1%.
  - Book with the 20% DD stop: breached on 2022-09-23, CAGR -3.6%.
  - SPY: +9.3%, Sharpe 0.59, DD -25%.
- **0R verdict unchanged, slightly worse.** On 11-18 (through 11-13) book Sortino was -0.012 vs SPY 0.18 and CAGR +0.7% vs SPY +10.0%, net about -0.01R. Through 11-30 it is -0.015 vs 0.15 and +0.4% vs +9.3%, net about -0.015R. Late buckets are still no better than fresh. 48 pool split tests, Holm none significant.

## Ranking, pick, verdict
1. **COST**: the only large-n name with a positive T20 shrunk and a book Sortino above SPY on the same dates (0.91 vs 0.67). Book x SPY shrunk is still -0.19. It is late 1-14, SMA150 is below SMA200, the completed-close stretch is already +7.36% (in-session was +9.60%), and 12-10 earnings sit inside the first 10 sessions, so half size by rule. IS STATE was above the pool (raw p .021); that is in-sample and is not used to pick.
2. COKE: the strongest *fresh* name by n (18-20) and a slightly positive T20 shrunk (+0.20), but STATE is negative, book Sortino is -0.01 against SPY 0.93, onset stretch was +8.57%, SMA150<SMA200, and 2026 shows repeated gap=5 re-triggers (May, June, July, October, November). Book IS/OOS flips (IS Sortino 0.77, OOS -0.01).
3. PAYC: fresh, but the 11-30 close is already below SMA50, OOS is slightly negative, and the OOS portfolio lost money. Gap=5 re-trigger after a week off (on 11-13, off 11-20, on 11-27).
4. COR: late 1-14, negative on both exits and the book (Sortino -0.33 vs SPY 0.30), SMA200 not rising, no peers, IS also negative.
5. GME: OOS n=1, late 15-30, earnings 12-08, SMA150<SMA200. The IS STATE record is 0/5 and significantly worse than the pool, and the T20 mean is the 2020-21 meme event. Half size by the earnings rule if taken, which it should not be.
6. TOST: fresh, and the worst T20 (CI below 0). Same pattern as 11-13. No IS. Holm .66, so this is directional, not a formal below-pool call.

**Forced pick: COST at eighth size.** Nothing is significant, so the base tilt is quarter, as on 11-18. Earnings inside the first 10 sessions cut that in half. This is not a recommendation to trade. If the desk insists on a fresh name with no earnings in the hold, take COKE at eighth at most; do not size up PAYC (already below SMA50) or TOST. No GME, no COR, no OPCH.

**0R verdict unchanged.** The slate adds no evidence against it: no name is above the pool after Holm, the two late 1-14 names are not in a better bucket than fresh, and the one raw T20 hit is TOST below the pool.

## Flags
- **Lookahead:** Entry is at the next open after a completed W-FRI week. The book stop uses bars through the signal day. The sector map is today's static map, except the pre-existing TOST XLF override. Yahoo was used to append already-completed sessions through 11-30; unfinished 12-01 bars are dropped.
- **Survivorship:** The pool is today's SP1500 (the 10-22 pool tickers). 28 delisted symbols are absent, 18 quality-dropped tickers were already excluded, 10 more pool names had no Yahoo extend, and some cache names failed the non-positive / reversal screen (AFG, BCC, DVN, FIZZ, GEN, HCC, INSW, KDP and others). OPCH remains in the price cache but is not in the debate set.
- **Small n:** GME has OOS n=1 (no bootstrap p, excluded from Holm). PAYC has 7-9. TOST has 10-12 and no IS. COST, COKE and COR are the only names with OOS n of 16 or more. Small-sample history is a size tilt, not a hard veto; GME's n=1 is still not a usable record.
- **Overfitting:** Nothing was tuned this run. The names come from today's confirmed scan, a selection on recent strength. 15 name tests were Holm-corrected (GME produced no p) and 48 split tests on the OOS pool; none were significant.
- **Costs:** 0.34% round trip on both legs, so excess is cost-neutral. Against SPY *held*, T20 is 0.34 pp lower. A 0.10% sensitivity does not change the ranking.
- **Earnings inside a T20 hold from a 12-01 entry:** GME 12-08, COST 12-10. Half size by rule if either were taken.
- **Regime:** 11-30 SPY close is under SMA200. See above. Not used as an auto-drop, because no pre-registered debate admission rule says to drop the slate. It is part of the bear case against trading at all.
- **Merger-arb:** OPCH dropped. No cash-deal was found for PAYC, GME, COR, TOST, COKE or COST. COR is an acquirer in other deals, not a cash target.

## Data gaps
- **Peers:** COR, COKE and COST have no prior basket, so peer excess is omitted rather than invented.
- **Alt ETFs:** XRT and other missing alts were not fetched, same as 11-18.
- **TOST earnings:** no historical dates in `earnings_dates_2026-10-29.json`. Next report 2027-02-11 is outside the hold.
- **COKE earnings:** JSON is gapped from 2022-11-01 to 2026-11-04, so earn5 splits for COKE in 2023-26 are incomplete.
- **COST now-levels:** raw 11-30 close 1079.73 versus TR-extended 1110.06 because of the 11-24 $30 special dividend. State (on, onset 11-20) still matches the scan.
- **Current events:** COST, COR, PAYC, TOST, COKE and GME current trades have not all completed T20/STATE. Incomplete trades are in n but not always in the T20 means (COST 18 vs 17, COKE 20 vs 19, PAYC 9 vs 7, TOST 12 vs 10, GME STATE n=0).

## Related Pages
- [[bt-2026-11-18-debate-candidates]] — prior debate run and the script this run reused
- [[bt-2026-12-02-debate-candidates]] — next session, same method through the 12-01 close
- [[scan-quality-2026-12-01]] — scan job 5ceb26544f readout
- [[bt-2026-11-13-debate-candidates]] — prior TOST and GME tests; TOST XLF override
- [[bt-2026-11-17-debate-candidates]] — prior GME test and the 11-17 0R book baseline
- [[bt-2026-11-11-debate-candidates]] — APPF/PAYC peer basket
- [[event-definitions]] — v1.1 event rules
- [[quant-2026-11-17-clean-rerun-review]] — engine already refuses entries when SPY < SMA200
- [[rulebook-2026-11-17]] — money plan: SPY buy-and-hold TR
- [[index]]

---

*Last compiled: 2026-12-01*
