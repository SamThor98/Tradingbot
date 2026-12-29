---
source: experiments/backtester/debate_2026_11_18.py
created: 2026-11-18
updated: 2026-11-18
title: "Backtest 2026-11-18: debate candidates SDGR, SIG, ANF, RVTY, VEEV, APPF, EL, TTEK, on the clean Schwab cache plus a Yahoo 11-17 close"
date: 2026-11-18
type: backtest
tags: [backtest, weekly_swing, debate, late-entry, sortino, scale-out, costs, event-definition, clean-cache]
---
# Debate candidates 2026-11-18

> No name beats the WS pool after Holm. The only Holm hit is *below* the pool: RVTY on all three metrics, resting on n=4-5 events that all lost, so the bootstrap p is too small to trust. Treat it as direction, not proof. All eight names are late entries. The only 1-14 names are SDGR (11-06 onset, 5 sessions, now -5.6% vs SMA50) and APPF (11-06 onset, 5 sessions). VEEV has the best usable record (OOS n=11, T20 +0.52% shrunk, n.s.) but STATE is -1.22% shrunk, its current 31-60 bucket is -4.8% T20, the onset gap was only 9 sessions, and earnings land 12-03 inside a T20 hold. APPF is negative on both exits (T20 -1.09 / STATE -1.63 shrunk) with an IS/OOS STATE flip. SIG has the worst STATE among the larger-n names (-2.57% shrunk, raw p .04, Holm .85), book Sortino -0.25 and a -40% sequential DD; earnings 12-02. Verdict: **no trade**. If forced, take VEEV at quarter size. The WS book still nets about 0R: gross +0.04R, cost 0.05R, net about -0.01R. Book Sortino is -0.012 against 0.18 for SPY on the same dates. Today's slate doesn't change that.

Script `experiments/backtester/debate_2026_11_18.py`; results `results_debate_2026-11-18.json`; pool tables `pool_ws_fresh_2026-11-18.parquet`, `pool_ws_late_2026-11-18.parquet`; Yahoo log `debate_2026_11_18_fetch_log.txt`. Scan job daefef4143 ([[scan-quality-2026-11-18]]), priced at the 11-17 close. Definitions follow [[event-definitions]] v1.1. The script reuses [[bt-2026-11-17-debate-candidates]] unchanged except for the items listed below. Context: [[bt-2026-11-17-clean-book-gate-rerun]], [[rulebook-2026-11-17]].

## Changes vs 11-17
- **Names.** Today's confirmed WS slate: SDGR, SIG, ANF, RVTY, VEEV (new; on the WS list since 09-25), APPF (new to this run; also an 11-11 qualifier), EL, TTEK (new to this run; was on [[bt-2026-11-16-debate-candidates]]). DHR, GME and GILD are not in job daefef4143.
- **One added session, logged.** History and the WS pool still come from the Schwab `clean_rerun_2026_11_17/price_cache` (C: copy), bars through 11-16, with the same PR #69 quality screen and pre-listing trim (SDGR still loses 136 pre-IPO bars). A free Yahoo (yfinance, auto_adjust) pull added the 11-17 close for names, peers, sector ETFs and SPY by applying Yahoo's 11-16->11-17 return to the cache level. On every overlapping ticker the 11-16 closes already matched (scale 1.0), so the appended 11-17 closes equal the Yahoo prints (SDGR 25.66, SIG 104.18, ANF 142.88, RVTY 147.79, VEEV 288.41, APPF 211.98, EL 104.52, TTEK 38.40, SPY 732.44). STN, a TTEK peer missing from the cache, was loaded from Yahoo only (2012-12-31..2026-11-17, 3,492 bars; peer use, not the pool). No Schwab call. Fetch log: `debate_2026_11_18_fetch_log.txt`.
- **Earnings.** Still `earnings_dates_2026-10-29.json`, plus scan dates that fall inside a T20 hold from an 11-17 entry: ANF 11-24, SIG 12-02, VEEV 12-03.
- **Peers.** APPF = TYL, GWRE, MANH, PCTY, PAYC ([[bt-2026-11-11-debate-candidates]]). TTEK = ACM, J, FLR, KBR, STN ([[bt-2026-11-16-debate-candidates]]). VEEV has no prior list; basket is the 11-17 SDGR basket minus VEEV (CERT, IQV, ILMN), flagged as thin. Missing alt ETFs (IGV, PHO, IHI, XRT, XBI, IBB) were not fetched.
- **Completed weeks unchanged.** WS state is still on completed W-FRI weeks. The last completed week is 11-13, so the 11-17 bar does not set any state; it only updates the current close, stretch and SMAs. Pool event counts match the 11-17 run.

## Per name (OOS 2022+, fresh onsets; excess vs SPY in %, shrunk w = n/(n+kappa), kappa >= 10 per metric)
| Name | State now (completed wk 11-13) | OOS n (gap>=5) | T20 raw / shrunk | STATE raw / shrunk | Book Sortino (SPY same dates) | Book x SPY shrunk | Sig (Holm, 24 tests) | IS n, T20 / STATE raw |
|---|---|---|---|---|---|---|---|---|
| VEEV | late 31-60 (onset 09-25, 35 s; gap 9), earnings 12-03 inside T20 | 11 (10) | +1.93 / **+0.52** | -1.68 / **-1.22** (2/10 beat) | 1.01 (0.23) | -0.20 | n.s. (1.0) | 21, -0.72 / +4.14 (STATE IS/OOS flip) |
| TTEK | late 15-30 (10-23, 15 s), stretch +6.2%, SMA150<200 | 9 (9) | -0.52 / -0.39 | -0.51 / -0.73 | 0.73 (0.07) | -0.46 | n.s. (1.0) | 24, -0.11 / +2.26 |
| SDGR | late 1-14 (11-06, 5 s; gap 20), close -5.6% vs SMA50 | 6 (5) | +10.55 / **+2.00** | +0.62 / -0.45 | 0.77 (n tiny) | -0.38 | n.s. (1.0) | 1, n/a |
| ANF | late 31-60 (09-04, 49 s), earnings 11-24 inside T20 | 5 (5) | +2.09 / +0.19 | +63.71 / +14.32 (one 2023 run of +252%; ex-it about +0.8) | 0.30 (0.96) | -0.47 | n.s. (1.0) | 15, +0.06 / +3.46 |
| APPF | late 1-14 (11-06, 5 s; gap 280) | 16 (15) | -2.02 / **-1.09** | -2.30 / **-1.63** (2/15 beat) | -0.06 (0.57) | -0.77 | n.s. (1.0) | 12, -0.01 / +7.89 (STATE IS/OOS flip) |
| EL | late 15-30 (10-23, 15 s), stretch +2.5%, SMA150<200 | 6 (6) | -4.99 / -1.32 | -5.01 / -2.02 | -0.22 (-0.10) | -0.66 | n.s. (1.0) | 18, +0.96 / +0.43 |
| SIG | late 15-30 (10-09, 25 s), earnings 12-02 inside T20 | 14 (13) | -0.94 / -0.59 | -4.28 / **-2.57** (raw p .04; CI -7.7..-1.0) | -0.25 (-0.03), seq DD -40% | -0.86 | n.s. (.85) | 8, -4.73 / -1.63 |
| RVTY | late 60+ (06-26, 98 s) | 5 (4) | -5.84 / -1.50 (0/5 beat) | -7.10 / -2.33 (0/4 beat) | -0.83 (-0.18) | -1.03 | below pool on all 3, Holm .007 (n=4-5) | 0 (history starts 2023-01) |

Pool OOS: T20 -0.33, STATE -0.87, book x SPY -0.62. The sector and peer legs agree in sign with SPY except T20 vs peers for EL (+1.85) and ANF (+4.72). VEEV vs XLV is +2.24 on T20 and -1.89 on STATE; vs its thin peer basket +1.90 / +1.77. APPF vs XLK is -2.95 T20 / -2.68 STATE; vs peers -1.35 / -2.00. TTEK vs XLI is -2.13 / -1.37. SDGR's T20 is +12.84 vs XLV and +6.16 vs peers, but the peer basket is still a weak match. Bracket mean R (2/4 ATR, 60 sessions): VEEV 0.0 (n=9), TTEK +0.13 (n=8), SDGR 0.0 (n=3), ANF +0.50 (n=4), APPF -0.13 (n=15), EL -0.40, SIG -0.50, RVTY -1.00. Costs in R: about 0.03-0.07R on the book stop and 0.03-0.07R on the bracket. At 0.10% round-trip cost no ranking changes.

Per-name OOS mini-portfolios, one position, cash 0%:

| Name | T20 CAGR / Sharpe / maxDD / exposure | Book CAGR | SPY CAGR, Sharpe, maxDD (same window) |
|---|---|---|---|
| VEEV | +4.2% / 0.35 / -16% / 18% | +6.0% (DD -12%) | +10.3%, 0.65, -25% |
| TTEK | +0.6% / 0.11 / -23% / 15% | +3.6% | +9.3%, 0.59, -25% |
| SDGR | +6.3% / 0.37 / -31% / 7% | +4.5% | +10.5%, 0.66, -25% |
| ANF | +1.3% / 0.16 / -34% / 8% | +1.3% | +10.9%, 0.68, -25% |
| SIG | -1.0% / 0.05 / -31% / 22% | -4.3% (DD -44%) | +9.5%, 0.61, -25% |
| RVTY | -5.3% / -0.54 / -26% / 9% | -6.3% | +10.2%, 0.64, -25% |
| EL | -7.6% / -0.61 / -32% / 9% | -2.4% | +7.7%, 0.51, -25% |
| APPF | -8.3% / -0.34 / -44% / 29% | -4.0% | +9.3%, 0.58, -25% |

Win rates (T20 > 0, OOS): VEEV 64%, APPF 60%, SIG 50%, TTEK 50%, ANF 40%, SDGR 40%, EL 40%, RVTY 0%.

Late entries, from each name's own OOS T20 by bucket (n overlaps): VEEV 1-14 +1.9 (20), 15-30 -3.9 (22), 31-60 -4.8 (12); APPF 1-14 -4.2 (25), 15-30 -1.5 (10); SDGR 1-14 -0.9 (9); TTEK 1-14 -3.8 (15), 15-30 +0.5 (11); SIG 1-14 -7.5 (13), 15-30 -0.7 (12), 31-60 -6.9 (10); ANF 31-60 +9.1 (14), 60+ +13.1 (27) (the 2023-24 run); EL 15-30 -1.2 (8); RVTY 60+ +5.4 (8).

## Setup overall (WS pool, OOS 2022+)
| | Fresh | Late 1-14 | 15-30 | 31-60 | 60+ |
|---|---|---|---|---|---|
| n | 16,461 | 26,935 | 22,685 | 17,491 | 8,417 |
| T20 x SPY | -0.33 | -0.63 | -0.50 | -0.26 | -0.47 |
| STATE x SPY | -0.87 | -1.02 | -1.01 | -0.91 | -1.09 |
| Book x SPY | -0.62 | -0.76 | -0.74 | -0.53 | -0.79 |
| Book Sortino (SPY same dates) | -0.012 (0.18) | -0.052 (0.14) | -0.076 (0.10) | -0.018 (0.09) | -0.119 (0.01) |

- Onsets: onset1 16,461; onset5 15,397; re-triggers after fewer than 5 sessions off score +1.4 better on T20 (p .012, not Holm; 48-test split Holm, nothing significant).
- IS 2015-21: n 21,759, T20 +0.21, STATE +0.07, book Sortino 0.046 (SPY 0.11).
- Book in R: gross mean +0.04R, cost 0.052R, so net about -0.01R. 2/4-ATR bracket: +0.036R gross, cost 0.067R.
- Pool portfolio OOS, 2022-01-03 to 11-13, equal weight, cash 0%, exposure 99.6%, 16,129 trades:
  - T20: CAGR +3.0%, Sharpe 0.26, DD -26%, win 48%. At 0.10% cost: +5.9%.
  - Book: +0.7%, Sharpe 0.12, DD -25.5%, win 43%. At 0.10% cost: +4.4%.
  - Book with the 20% DD stop: breached on 2022-09-22, CAGR -3.7%.
  - SPY: +10.0%, Sharpe 0.64, DD -25%.
- Same pool verdict as 11-17. The extra 11-17 session does not create a new completed week.

## Ranking, pick, verdict
1. **VEEV**: largest usable n among names that are not clearly worse than the pool, and the only one with a positive T20 shrunk that is not an n=5 lottery (SDGR) or an earnings-window outlier (ANF). STATE is negative, the current 31-60 bucket is -4.8%, the onset gap was 9 sessions, and 12-03 earnings fall inside T20. Book Sortino 1.01 vs SPY 0.23 on the same dates, but book x SPY shrunk is still -0.20. IS STATE was +4.1%, so the OOS STATE is a flip.
2. TTEK: near flat on both exits (n=8-9), book Sortino 0.73 vs 0.07, but both shrunk excesses are negative, it is late 15-30, stretched +6.2%, and SMA150 is below SMA200.
3. SDGR: the best T20 shrunk (+2.00) and one of two 1-14 names, but n=5, STATE is negative, the 1-14 late bucket is -0.9, and the close is now 5.6% below SMA50. Data-quality flags remain.
4. ANF: STATE rests on one 2023 outlier, and the 11-24 earnings fall inside the window.
5. APPF: the other 1-14 name and the second-largest OOS n (15-16), but negative on both exits, the current 1-14 bucket is -4.2%, and STATE flips from IS +7.9 to OOS -2.3.
6. EL.
7. SIG: negative on every metric; earnings 12-02.
8. RVTY.

**Forced pick: VEEV at quarter size.** Nothing is significant, so this is the minimum tilt, not a recommendation to trade. It is late in the 31-60 bucket, and 12-03 earnings sit inside a T20 hold. If the desk insists on a 1-14 name, take SDGR at eighth size at most; do not size up APPF. No SIG, no RVTY.

**0R verdict unchanged.** The slate adds no evidence against it: no name is above the pool after Holm, and every name is a late entry, where pool late buckets are no better than fresh.

## Flags
- **Lookahead:** Entry is at the next open after a completed W-FRI week. The book stop uses bars through the signal day. The sector map is today's static map. Yahoo was used only to append the already-completed 11-17 session.
- **Survivorship:** The pool is today's SP1500 (the 10-22 pool tickers). 28 delisted symbols are absent, and 18 quality-dropped tickers are excluded.
- **Small n:** Every name has OOS n of 16 or fewer. RVTY, ANF, SDGR and EL have 5-6. The bootstrap p for an all-same-sign n=5 series is anti-conservative, so the RVTY Holm hit is directional only.
- **Overfitting:** Nothing was tuned this run. The names come from today's scan, a selection on recent strength. 24 name tests were Holm-corrected and 48 split tests on the OOS pool.
- **Costs:** 0.34% round trip on both legs, so excess is cost-neutral. Against SPY *held*, T20 is 0.34 pp lower. A 0.10% sensitivity does not change the ranking.
- **Earnings inside a T20 hold from an 11-17 entry:** ANF 11-24, SIG 12-02, VEEV 12-03. These dates were added from the scan; the 10-29 JSON was not refreshed.

## Data gaps
- **Alt ETFs:** IGV, PHO, IHI, XRT, XBI and IBB are not in the cache and were not fetched. Only EL has an alt (XLY).
- **Peers:** VEEV's basket (CERT, IQV, ILMN) has only three names and was reused from the SDGR list; it is a thin match. STN (TTEK peer) comes from Yahoo, not the Schwab cache.
- **RVTY:** The cache starts at 2023-01-03, with no PKI history, so there is no IS record.
- **SDGR:** Pre-IPO bars were trimmed. FETCH_LOG from the clean rerun still lists SDGR among tickers with missing sessions.
- **Current events:** SDGR and APPF (11-06 onsets) have not completed T20 yet. Those incomplete trades are in n but not in the T20 means.

## Related Pages
- [[bt-2026-11-17-debate-candidates]] — yesterday's slate and the script this run reused
- [[bt-2026-12-01-debate-candidates]] — next confirmed WS slate (12-01)
- [[scan-quality-2026-11-18]] — scan job daefef4143 readout
- [[bt-2026-11-11-debate-candidates]] — prior APPF test
- [[bt-2026-11-16-debate-candidates]] — prior TTEK test
- [[event-definitions]] — v1.1 event rules
- [[rulebook-2026-11-17]] — money plan: SPY buy-and-hold TR
- [[index]]

---

*Last compiled: 2026-11-18*