---
source: n/a (quant agent analysis; debate chair entries 2026-12-02, scan job 34baa76912, values at the 2026-12-01 close; yfinance adjusted daily OHLCV through 2026-12-01, unadjusted SPY for the regime check, and yfinance earnings dates; schwab_skill/webapp/webapp.db portfolio_equity_snapshots through 2026-11-27; regime gate from sector_strength.py / market_data.py)
created: 2026-12-02
updated: 2026-12-02
tags: [quant, debate, predictions, PAYC, TMO, GME, MCK, COKE, COST, USPH, ZBH, multiple-testing, stop-gap, fresh-start, oos-split, regime, coke-reconciliation]
---

# Quant debate log 2026-12-02

> Eight WS longs at the 12-01 close (OPCH dropped). SPY's completed 12-01 close finished above SMA200 on both unadjusted and adjusted data, so yesterday's conditional COKE half would have been live and the engine gate allows a 12-02 next-open entry. **MCK clears both bars** (Holm .042, 2022+ bootstrap LB +0.23). Ticket: 4 sh, stop 997.79, target 1138.45, $188 risk. COKE still fails the bootstrap; its n=93 / Holm .007 should not be cited as a WS or OOS result.

Eight weekly_swing longs from scan job 34baa76912, priced at the 12-01 close. OPCH dropped (CD&R/McKesson $32.05 cash deal). Research has the bear side. Same model and code as [[quant-debate-2026-12-01]] / [[quant-debate-2026-11-18]]. ATR14 = simple 14-day mean of true range. Stop = entry - 2 x ATR14, target = entry + 4 x ATR14 (2R), 60-session max hold. Trend template = close > SMA50 > SMA200.
- **Entry:** the 12-01 close is the entry proxy. 12-02 opens are shown (the next-open fill if taken today). 12-02 last prints are in-session as of about 08:50 CT and are not used in the history.
- **Every day / Fresh / CIs / Gap-adj EV / Holm / Bar:** same definitions as 12-01. Holm is across the 8 vs 1/3. Bar = Holm < .05 AND bootstrap LB > 0 in 2022+ every-day, fresh all, or fresh 2022+. P(EV>0) is the share of 4,000 quarter-block bootstrap draws with mean EV > 0.
- No orders. Scripts `dl.py`, `run.py`, `page.py` (box `/workspace/q/d1202`). Weekly WS match in the same `run.py` / `ws.json`.

## 0. Regime
- **Completed 12-01 close is ABOVE SMA200 on both bases.** Unadjusted: SPY **739.05 vs SMA200 733.89** (+0.70%). Adjusted: **739.05 vs 731.58** (+1.02%). (Yesterday's in-session print was 737.88 / 738.95; the official close is 739.05.)
- **Yesterday's conditional COKE HALF would have been live.** The condition was a completed 12-01 close above SMA200. It was, on both series.
- **A 12-02 next-open entry is allowed by `SCAN_ALLOW_BEAR_REGIME=false`.** The gate (`config.py:1108`, `.env` line 40, `signal_scanner.py:4515`) calls `is_market_regime_bullish` in `sector_strength.py`. Primary history is **Schwab vendor daily** (`history_price_basis = schwab_vendor_daily`), which tracks unadjusted/raw closes: the 12-01 scan printed SPY 738.95 vs SMA200 733.89, matching unadjusted Yahoo to the cent. Fallback is yfinance `auto_adjust=True`. Using the completed 12-01 close, 739.05 > 733.89, so the gate passes. The 12-02 in-session print (740.31 vs 734.17 unadjusted) is also above, but that bar is not complete.

## 1. COKE n=93 / Holm .007 vs backtester OOS n=20

These are different samples and different metrics. Citing one as if it were the other overstates the case.

| | Quant n=93, Holm .007 (12-01, 7 names; today 8 names: Holm .008) | Backtester OOS n=20 |
|---|---|---|
| Setup | Daily trend template: close > SMA50 > SMA200, **every** on-day, non-overlapping | Weekly WS rule on completed W-FRI bars: close > SMA10w > SMA30w, SMA30w rising 8 weeks, close >= 85% of the 52-week high; **fresh** onsets |
| Window | Since 2015 (includes 2015-21) | Since 2022 (OOS) |
| Entry / outcome | Close, then 2 x ATR / 2R / 60 sessions, **absolute** R | Next open, excess vs SPY (T20 / STATE), shrunk; also a bracket |
| Result | 46/93, p .495, EV +0.48 [+0.16,+0.79] | T20 raw / shrunk +0.59 / +0.20; STATE -0.65 / -0.73; bracket about -0.33R (n=18) |

A **matched sample** — weekly WS fresh starts since 2022, my 2 x ATR / 2R / 60 absolute outcome, next open after the Friday close — has **20 onsets** (same count as the backtester) and **6/19 completed trades** (the 11-27 onset is still open, matching their 20 vs 19 incomplete note): p .32 [.15,.54], **EV -0.05 [-0.64,+0.80], P(EV>0) .41, real R -0.05**. The all-years weekly match is 17/36, +0.42, but that is 11/17, +0.94 in 2015-21 and 6/19, -0.05 since 2022.

**Which number to cite going forward:** for a WS debate, cite the weekly fresh 2022+ result (6/19, EV about 0, CI crosses 0), not n=93 / Holm .007. Holm .007 is a valid multiple-testing correction **only** for the all-years daily-template test among the 12-01 names. It is not an OOS claim and not a WS-signal claim. 2015-21 inflates it (every-day 28/53, EV +0.58 vs 2022+ 18/40, +0.35, bootstrap LB -0.25). Among today's 8, 2022+ Holm for COKE is .582. I overstated yesterday when I led with Holm .007 without this match.

## 2-3. Numbers (ranked by raw binomial p)
| # | Ticker | Entry (12-02 open) | Stop / Target (2xATR) | Every day all: W/n, p [Wilson], EV [boot], P(EV>0) | 2015-21 EV | 2022+: W/n, EV [boot], P(EV>0), real R | Fresh all | Fresh 2022+ | Avg stop R (gapped/stops; worst) | Gap-adj EV [CI] | raw p / Holm (2022+ Holm) | Template / on since (bucket) | Ext vs SMA50 % adj (raw; ATR) | Shares / $risk | corr SPY / book | Earnings |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | COKE | 214.3 (217.0) | 197.12 / 248.66 | 46/93, p 0.49 [0.40,0.59], EV +0.48 [+0.16,+0.79], P 0.999 | +0.58 | 18/40, p 0.45 [0.31,0.60], EV +0.35 [-0.25,+0.88], P 0.866, real +0.33 | 17/35, +0.46 [-0.03,+1.03], P 0.965 | 8/18, +0.33 [-0.33,+1.14], P 0.8 | 1.007 (2/44; -1.23) | +0.48 [+0.18,+0.78] | 0.0009 / 0.008 (0.582) | yes / 2026-11-23 (s6; 1-14: 29/52, +0.67) | +5.30% (+5.25; +1.26) | 23 / $395 | -0.08 / 0.00 | 02-17 (s52) |
| 2 | MCK | 1044.68 (1048.11) | 997.79 / 1138.45 | 40/85, p 0.47 [0.37,0.58], EV +0.41 [+0.10,+0.71], P 0.993 | +0.18 | 25/47, p 0.53 [0.39,0.67], EV +0.60 [+0.23,+0.96], P 0.999, real +0.54 | 15/30, +0.50 [-0.04,+1.04], P 0.958 | 8/13, +0.85 [+0.07,+1.54], P 0.979 | 1.022 (5/45; -1.76) | +0.40 [+0.09,+0.72] | 0.0059 / 0.042 (0.031) | yes / 2026-10-01 (s43; 31-60: 6/12, +0.50) | +5.02% (+4.93; +2.13) | 4 / $188 | -0.01 / 0.13 | 02-03 (s43) |
| 3 | COST | 1077.06 (1081.0) | 1042.54 / 1146.1 | 47/105, p 0.45 [0.36,0.54], EV +0.34 [+0.07,+0.62], P 0.994 | +0.36 | 17/39, p 0.44 [0.29,0.59], EV +0.31 [-0.07,+0.66], P 0.94, real +0.28 | 19/36, +0.58 [+0.11,+1.06], P 0.99 | 8/15, +0.60 [+0.00,+1.25], P 0.974 | 1.07 (9/56; -2.4) | +0.30 [+0.02,+0.60] | 0.0097 / 0.058 (0.710) | yes / 2026-11-18 (s9; 1-14: 29/56, +0.55) | +9.46% (+6.71; +5.40) | 2 / $69 (HALF of 4 / $138) | -0.12 / -0.13 | 12-10 (s7; **HALF**) |
| 4 | PAYC | 237.42 (240.68) | 221.14 / 269.97 | 31/74, p 0.42 [0.31,0.53], EV +0.26 [-0.10,+0.59], P 0.918 | +0.40 | 2/12, p 0.17 [0.05,0.45], EV -0.50 [-1.00,+0.15], P 0.056, real -0.52 | 11/29, +0.14 [-0.36,+0.71], P 0.67 | 1/8, -0.62 [-1.00,+0.29], P 0.052 | 1.047 (7/43; -2.54) | +0.23 [-0.09,+0.58] | 0.0769 / 0.384 (1.000) | **NO** (close < SMA50) | -2.29% (-2.43; -0.68) | 21 / $342 | 0.14 / 0.19 | 02-10 (s48) |
| 5 | TMO | 676.96 (676.0) | 642.06 / 746.77 | 35/85, p 0.41 [0.31,0.52], EV +0.24 [-0.06,+0.52], P 0.94 | +0.24 | 7/17, p 0.41 [0.22,0.64], EV +0.24 [-0.36,+0.71], P 0.758, real +0.14 | 15/32, +0.41 [-0.06,+0.94], P 0.945 | 3/7, +0.29 [-0.67,+1.50], P 0.642 | 1.026 (11/50; -1.35) | +0.22 [-0.08,+0.54] | 0.0796 / 0.384 (1.000) | **NO** (close < SMA50) | -0.94% (-0.94; -0.37) | 7 / $244 | 0.52 / 0.54 | 01-28 (s39) |
| 6 | USPH | 96.07 (96.23) | 90.18 / 107.85 | 28/67, p 0.42 [0.31,0.54], EV +0.25 [-0.13,+0.64], P 0.898 | +0.34 | 7/20, p 0.35 [0.18,0.57], EV +0.05 [-0.60,+0.89], P 0.528, real -0.08 | 12/26, +0.38 [-0.19,+1.00], P 0.885 | 5/10, +0.50 [-0.40,+1.40], P 0.827 | 1.129 (8/39; -2.79) | +0.18 [-0.17,+0.55] | 0.0918 / 0.384 (1.000) | yes / 2026-08-28 (s66; 60+: 3/7, +0.29) | +7.15% (+6.77; +2.18) | 52 / $306 | -0.17 / 0.03 | 02-24 (s57) |
| 7 | GME | 25.61 (25.5) | 23.66 / 29.52 | 16/41, p 0.39 [0.26,0.54], EV +0.17 [-0.31,+0.56], P 0.758 | +0.29 | 4/13, p 0.31 [0.13,0.58], EV -0.08 [-0.70,+0.50], P 0.331, real -0.30 | 6/20, -0.10 [-0.68,+0.58], P 0.344 | 3/8, +0.12 [-0.62,+1.14], P 0.563 | 1.148 (11/24; -2.16) | +0.08 [-0.34,+0.56] | 0.2682 / 0.536 (1.000) | yes / 2026-10-28 (s24; 15-30: 4/6, +1.00) | +0.81% (+0.81; +0.21) | 97 / $189 (HALF of 195 / $381) | 0.22 / 0.32 | 12-08 (s5; **HALF**) |
| 8 | ZBH | 105.37 (105.94) | 98.69 / 118.74 | 18/53, p 0.34 [0.23,0.47], EV +0.02 [-0.36,+0.42], P 0.51 | +0.02 | 4/12, p 0.33 [0.14,0.61], EV +0.00 [-0.62,+0.50], P 0.424, real -0.13 | 8/24, +0.00 [-0.54,+0.62], P 0.462 | 2/6, +0.00 [-1.00,+1.00], P 0.318 | 1.177 (9/34; -2.48) | -0.10 [-0.46,+0.33] | 0.5128 / 0.536 (1.000) | yes / 2026-11-02 (s21; 15-30: 4/9, +0.33) | +7.58% (+7.55; +2.22) | 47 / $314 | 0.35 / 0.41 | 02-10 (s48) |

Bar check (Holm < .05; LBs for 2022+ every-day / fresh all / fresh 2022+; P(EV>0) all / 22+ / fresh / fresh 22+):
- COKE: Holm 0.008 (2022+ Holm 0.582); LBs -0.25, -0.03, -0.33; P(EV>0) 0.999/0.866/0.965/0.8 -> fail
- MCK: Holm 0.042 (2022+ Holm 0.031); LBs +0.23, -0.04, +0.07; P(EV>0) 0.993/0.999/0.958/0.979 -> **PASS**
- COST: Holm 0.058 (2022+ Holm 0.710); LBs -0.07, +0.11, +0.00; P(EV>0) 0.994/0.94/0.99/0.974 -> fail
- PAYC: Holm 0.384 (2022+ Holm 1.000); LBs -1.00, -0.36, -1.00; P(EV>0) 0.918/0.056/0.67/0.052 -> fail
- TMO: Holm 0.384 (2022+ Holm 1.000); LBs -0.36, -0.06, -0.67; P(EV>0) 0.94/0.758/0.945/0.642 -> fail
- USPH: Holm 0.384 (2022+ Holm 1.000); LBs -0.60, -0.19, -0.40; P(EV>0) 0.898/0.528/0.885/0.827 -> fail
- GME: Holm 0.536 (2022+ Holm 1.000); LBs -0.70, -0.68, -0.62; P(EV>0) 0.758/0.331/0.344/0.563 -> fail
- ZBH: Holm 0.536 (2022+ Holm 1.000); LBs -0.62, -0.54, -1.00; P(EV>0) 0.51/0.424/0.462/0.318 -> fail

Data check vs the chair: all eight 12-01 closes match to the cent on both adjusted and unadjusted series. No scan stops were provided; every number uses the 2 x ATR stop. 12-02 opens are within 1.4% of the close (PAYC +1.4%, COKE +1.3%; others <=0.4%).

Notes:
- **COKE:** On since 11-23 after 1 session off (not fresh). 52-week high 222.98 (11-25); room now 0.51R (25% of the 2R target), more than yesterday because the close dropped $3.35. Weekly WS 2022+ (matched to backtester) is 6/19, EV -0.05 [-0.64,+0.80], P(EV>0) .41 — see reconciliation.
- **MCK:** **Clears the bar.** On since 10-01 (s43; 5 off before, so that onset was fresh). Late 31-60; name's own 31-60 is 6/12, +0.50 [-0.14,+1.18]. 2022+ is the strong period (25/47, +0.60; by year 2022-25 all positive, 2026 2/6 flat). Weekly WS 2022+ is also strong: 13/21, +0.86 [+0.20,+1.55], P(EV>0) .994; 2015-21 weekly was weak (6/25, -0.28). 52-week high 1120.52 (11-05), room 1.62R. SMA200 +2.37% over 20d. McKesson is the acquirer in the OPCH cash deal (context only). $5k cap binds (4 vs 9 by risk).
- **COST:** Adjusted stretch +9.46% (5.4 ATR) vs unadjusted +6.71%. ATR 17.26. Fresh all bootstrap LB +0.11, but Holm .058 misses. Earnings 12-10 after the close (s7; HALF).
- **PAYC:** Close below SMA50 (242.99): template OFF, pullback state. 2022+ every-day 2/12, EV -0.50.
- **TMO:** Close below SMA50 (683.40): template OFF. Highest 60d book correlation (0.54) and SPY beta among the eight (cSPY 0.52).
- **USPH:** On since 08-28 (s66), already past a 60-session hold from onset. 2022+ every-day 7/20, +0.05; weekly WS 2022+ 1/8, EV -0.62, P(EV>0) .006.
- **GME:** On since 10-28 (s24), 118 off before. Earnings 12-08 before the open (s5; HALF). Small 2022+ sample (4/13).
- **ZBH:** On since 11-02 (s21) after 1 session off (not fresh). Every-day EV ~0 in every split. No edge.

Weekly WS fresh starts, same 2 x ATR / 2R / 60 outcome (for comparison; not the Holm sample):
| Ticker | WS all: W/n, EV [boot], P(EV>0) | WS 2022+ | WS 2015-21 | On at week ending 11-27 |
|---|---|---|---|---|
| COKE | 17/36, +0.42 [-0.15,+1.03], P 0.908 | 6/19, -0.05 [-0.64,+0.80], P 0.41 | 11/17, +0.94 [+0.07,+1.65], P 0.981 | True |
| MCK | 19/46, +0.24 [-0.19,+0.70], P 0.85 | 13/21, +0.86 [+0.20,+1.55], P 0.994 | 6/25, -0.28 [-0.75,+0.25], P 0.119 | True |
| COST | 23/41, +0.68 [+0.19,+1.19], P 0.996 | 7/16, +0.31 [-0.37,+1.08], P 0.799 | 16/25, +0.92 [+0.26,+1.59], P 0.995 | True |
| PAYC | 13/30, +0.30 [-0.25,+0.86], P 0.846 | 2/7, -0.14 [-1.00,+1.00], P 0.321 | 11/23, +0.43 [-0.18,+1.05], P 0.904 | True |
| TMO | 22/42, +0.57 [+0.10,+1.05], P 0.988 | 4/9, +0.33 [-0.70,+1.45], P 0.663 | 18/33, +0.64 [+0.12,+1.16], P 0.993 | True |
| USPH | 9/19, +0.42 [-0.21,+1.05], P 0.881 | 1/8, -0.62 [-1.00,+0.00], P 0.006 | 8/11, +1.18 [+0.36,+2.00], P 0.998 | True |
| GME | 1/6, -0.50 [-1.00,+1.25], P 0.137 | n=0 | 1/6, -0.50 [-1.00,+1.25], P 0.152 | True |
| ZBH | 12/26, +0.38 [-0.14,+0.96], P 0.902 | 3/7, +0.29 [-0.57,+1.40], P 0.692 | 9/19, +0.42 [-0.25,+1.12], P 0.874 | True |

Sessions-since-onset buckets (pool of the 8, every-day trades):
| Bucket | all: W/n, EV [boot] | 2022+: W/n, EV [boot], P(EV>0) |
|---|---|---|
| 1-14 | 165/354, +0.40 [+0.22,+0.58] | 56/122, +0.38 [+0.13,+0.62], P 0.998 |
| 15-30 | 33/87, +0.14 [-0.13,+0.41] | 12/32, +0.12 [-0.25,+0.45], P 0.729 |
| 31-60 | 41/107, +0.15 [-0.21,+0.51] | 10/31, -0.03 [-0.50,+0.44], P 0.414 |
| 60+ | 22/55, +0.20 [-0.19,+0.56] | 6/15, +0.20 [-0.59,+1.14], P 0.658 |
MCK is in the 31-60 bucket. In this 8-name pool, 31-60 since 2022 is about 0R (10/31, -0.03). That is a size tilt, not a veto (a sample of 3-14 is never a hard veto; 6/12 on MCK itself is in that range).

Candidate correlations (60d): MCK-ZBH 0.53, MCK-COST 0.48, PAYC-MCK 0.44; TMO-COST -0.33. Book (LSAK, RSKD, JAKK, ESTA, ATEX at 11-27 shares, 12-01 marks) vs SPY 0.68. Highest book correlation: TMO 0.54, ZBH 0.41, GME 0.32; lowest COST -0.13, COKE 0.00, USPH 0.03, MCK 0.13.

## Account check
- **Equity still $88,003.00** (latest webapp.db snapshot is 2026-11-27, source schwab; cash $1,263). No 11-30, 12-01, or 12-02 snapshot. Marked at the 12-01 close (options at 11-27 marks) the book is about $88,696. **-73.3% from the $329,386.83 peak (07-22)**. 0.5% risk = $440. The $5k cap and 0.5% rule are unchanged.
- **Holdings (11-27 quantities):** LSAK 6,000, RSKD 2,000, JAKK 700, ESTA 200, ATEX 100; GRPN 01-15-27 35C x40 ($200), SECZ 03-19-27 15C x9 ($315). GRPN stock still gone. Stock legs at 12-01 marks $86,918 = about 0.99x the 11-27 equity. RSKD about 23.7%, JAKK 25.5%, LSAK 21.3%, ESTA 16.3%, ATEX 11.9% (ATEX 105.03 at the 12-01 close).
- **Expiring / reporting:** nothing expires within 6 weeks. First holding report is LSAK 02-03. VEEV reports today after the close (12-03); it was never held.
- **Open orders:** not visible (no new snapshot; Schwab API had 401 errors on 11-30).

## Verdict
**MCK clears both bars. That is the pick, not merely a forced ticket.** Holm .042 (raw p .0059) across the 8, and the 2022+ every-day bootstrap LB is +0.23 (P(EV>0) .999). Fresh 2022+ LB is +0.07 (8/13, P(EV>0) .979). 2022+ Holm is .031. Unlike COKE, the edge is in the OOS window (2015-21 was weaker: every-day +0.18, weekly WS -0.28). The weekly WS match agrees: 13/21, +0.86 [+0.20,+1.55].

Caveats, not vetoes: (1) today is session 43, and the 8-name 31-60 bucket since 2022 is about 0R; MCK's own 31-60 is 6/12, +0.50, with a bootstrap LB just below 0. (2) 2026 every-day is 2/6, flat. (3) Holm .042 is close to .05. (4) Equity is still the 11-27 snapshot. Late entry is a size tilt under the standing rule; the $5k cap already cuts the ticket from 9 sh (risk) to 4 sh.

**Ticket: MCK, 4 sh, entry 1044.68 (12-02 open 1048.11), stop 997.79 (2 x ATR 23.443), target 1138.45, $188 risk (0.21% of equity).** No earnings half (02-03 is s43). No regime half (12-01 close above SMA200). If filled at the open, the same 2 x ATR stop/target would be 1001.22 / 1141.88. Correlation to SPY -0.01 and to the book 0.13.

Everyone else fails the bar. COKE still has the best all-years Holm (.008) but 2022+/fresh LBs are negative, and the WS-matched OOS sample is 6/19, -0.05. COST misses Holm (.058). PAYC and TMO are off template. GME is half size into 12-08. USPH is s66. ZBH is about 0R.

If the chair rejects MCK because it is late, there is **no second name that clears the bar**. A fallback forced pick would be COKE at yesterday's HALF, 11 sh, entry 214.30, stop 197.12, target 248.66, $189 risk (cap would allow 23; half is the conservative size given the reconciliation). I would not take it.

Sizing convention (same as 11-18 / 12-01): shares = min($5,000 / entry, 0.5% x equity / (2 x ATR14)), halved if earnings fall in the first 10 sessions. Regime no longer halves the ticket. 0.5% x $88,003 = $440.

## Predictions (score by about 2027-03-01, the 60th session after the 12-01 entry)
- COKE: P(hit 248.66 before 197.12 within 60 sessions) = 0.45 [0.31-0.60] (2022+ every-day 18/40) -- WS-matched 2022+ is 6/19, not the daily n=93.
- MCK: P(hit 1138.45 before 997.79 within 60 sessions) = 0.53 [0.39-0.67] (2022+ every-day 25/47) -- clears the bar; late s43.
- COST: P(hit 1146.1 before 1042.54 within 60 sessions) = 0.44 [0.29-0.59] (2022+ every-day 17/39) -- half size, earnings s7.
- PAYC: P(hit 269.97 before 221.14 within 60 sessions) = 0.17 [0.05-0.45] (2022+ every-day 2/12) -- template off today.
- TMO: P(hit 746.77 before 642.06 within 60 sessions) = 0.41 [0.22-0.64] (2022+ every-day 7/17) -- template off today.
- USPH: P(hit 107.85 before 90.18 within 60 sessions) = 0.35 [0.18-0.57] (2022+ every-day 7/20) -- s66, past a 60-session hold from onset.
- GME: P(hit 29.52 before 23.66 within 60 sessions) = 0.31 [0.13-0.58] (2022+ every-day 4/13) -- half size, earnings s5.
- ZBH: P(hit 118.74 before 98.69 within 60 sessions) = 0.33 [0.14-0.61] (2022+ every-day 4/12).
- 12-01 carry-over: the conditional COKE half (11 sh @ 217.65, stop 200.20) would have been live on the 12-01 close; I do not know whether it was taken. COKE closed 214.30 on 12-01 (below that entry, still above 200.20) and the 12-02 open was 217.00.

## Related Pages
- [[quant-debate-2026-12-01]] -- prior debate and rebuttal (conditional COKE half; OPCH dropped; regime gate)
- [[quant-debate-2026-11-18]] -- same model
- [[bt-2026-12-01-debate-candidates]] -- backtester T20/STATE n=20 for COKE, reconciled above
- [[event-definitions]] -- WS weekly rule vs daily trend template
- [[quant-2026-11-17-clean-rerun-review]] -- SCAN_ALLOW_BEAR_REGIME=false

---

*Last compiled: 2026-12-02*

## Rebuttal round (2026-12-02)
The chair asked why my weekly WS 2022+ 13/21, P(EV>0) .994, should beat the backtester's excess-vs-SPY Holm .93 / LB < 0; how s43 relates to the 15-30 bucket; and whether the 12-01 sympathy drop and the macro stack change size. Script `reb.py` (output `reb.json`). I am willing to concede if the numbers say so; they do. **Revised call: NO TRADE.** If forced: MCK at **quarter, 1 share, $47 risk.** Conviction 3.

**a. Absolute EV and excess vs SPY are different claims. Excess is the one that should decide a trade vs holding SPY, and it does not clear. After selection, neither claim survives.**

Backtester's Holm .93 is not a single-test p. It is Holm over **21 name-level tests** (7 names x T20 / STATE / book; GME OOS n=1 is excluded). MCK's raw T20 p is .049; that is what dies under 21 tests. The T20 LB of -0.22% is a week-block bootstrap on the raw mean excess, not vs the pool.

I recomputed MCK weekly WS fresh onsets since 2022 (next open after the Friday close; 21 onsets, all complete on the 2 x ATR / 2R / 60 rule). CPI dates are from the BLS archive filenames in `/workspace/q/d1118/cpi.htm`, plus the scheduled 2026-12-10 release. FOMC dates are from `/workspace/q/d1118/fomc.txt`, plus the 2026-12-09 meeting, which that file had not yet listed.

| Metric (MCK weekly WS, 2022+) | n | Mean | Beat | Quarter-block 95% [LB, UB], P(>0) | Week-block [LB, UB], P(>0) |
|---|---|---|---|---|---|
| (i) Absolute 2 x ATR / 2R / 60 (EV = 3p-1) | 13/21 | +0.86R (real R +0.90) | 13/21 | **[+0.23, +1.60], .997** | [+0.14, +1.43], .994 |
| (ii) 20-session excess vs SPY, % | 21 | +3.28% | 15/21 | **[-0.36, +7.19], .960** | [-0.17, +6.68], .967 |
| (iii) 60-session close excess vs SPY, % | 20 | +3.79% | 14/20 | **[-1.83, +9.81], .902** | [-1.48, +8.80], .926 |
| Trade-exit excess vs SPY, % | 21 | +3.10% | 13/21 | [-0.23, +6.59], .967 | [+0.15, +5.96], .980 |

My T20 excess (+3.28%, 15/21, week-block LB -0.17%) matches the backtester's raw +3.32%, 14/20, LB -0.22% within sampling and a 20-vs-19 complete-trade difference. I was not using a better sample. I was using a different target: "did the bracket make money?" vs "did it beat SPY?" Event-definitions already warned that a 2R bracket in a rising market rewards beta. On the question that matters for a trade versus the default (SPY buy-and-hold), the bootstrap lower bound is below 0 on T20 and on 60-session excess. I should not have said P(EV>0) .994 beats Holm .93 / LB < 0.

The 2022+ absolute result is also a selected slice. 2015-21 on the same weekly rule is **6/25, EV -0.28 [-0.74, +0.25], P(EV>0) .12** (real R -0.41; T20 excess -1.62%, P .09). The **2015-2026 pool is 19/46, EV +0.24, quarter-block LB -0.19, P(EV>0) .85** — it does **not** clear LB > 0. The IS book flip the backtester reported (IS T20 -1.79%) is real in my numbers too.

Multiplicity, treating 1 - P(EV>0) as a one-sided p across the 8 names on the 2022+ weekly sample:

| Test | MCK raw p | Holm over 8 | Bonferroni over 8 | Times 333 desk trials |
|---|---|---|---|---|
| Absolute EV > 0 | .008 | **.064** | .064 | 1.0 |
| T20 excess > 0 | .039 | .312 | .312 | 1.0 |

**.064 misses .05.** After the cumulative trial count of 333, nothing survives. The claim that survived yesterday was "MCK clears the usual debate bar on the daily template and the weekly 2022+ absolute bracket is strong." That bar did not include 8-name selection on the weekly sample, did not include excess vs SPY, and did not include the 333-trial ledger. Under those corrections, **no confirmatory claim survives.** The 13/21, +0.86R figure can still be reported as a description of the best name on the slate. It is not a license to call a trade.

**b. Session count: the relevant age is 21 sessions, late 15-30, not s43.**

The weekly WS onset of the current run is **Friday 2026-10-30**, after 5 weeks off (a fresh start under the 5-off rule). The next open was **2026-11-02**. Trading sessions from that open through the 11-27 week are **19**, which is exactly the backtester's "onset 10-30, 19 s." Through the 12-01 close it is **21**. Both are the **15-30** bucket. My s43 was the daily close > SMA50 > SMA200 template, on since 2026-10-01. That is a different setup than the scanned WS signal. SMA150 < SMA200 is true: 876.29 vs 881.78 at the 12-01 close (873.20 vs 880.40 at 11-27).

EV by late bucket, 2022+, on a consistent weekly-WS definition (each later on-week is a new next-open entry; these overlap, so the p-values are optimistic):

| Bucket | MCK abs: W/n, EV [Q boot], P(EV>0) | MCK T20 x SPY | 44-name pool abs | 8-name slate abs | Slate T20 x SPY |
|---|---|---|---|---|---|
| 1-14 | 31/50, +0.86 [+0.24, +1.47], .997 | +2.55% [LB -0.62] | 487/1285, +0.14 [LB -0.02] | 96/210, +0.37 [+0.15, +0.62] | +0.24% |
| **15-30 (today)** | **16/30, +0.60 [-0.17, +1.28], .937** | **+1.28% [LB -2.70]** | 302/819, +0.11 [LB -0.05] | 48/139, +0.04 [-0.37, +0.41] | **-2.52% [LB -4.92], P .014** |
| 31-60 | 14/32, +0.31 [-0.44, +1.25], .764 | +0.11% [LB -3.55] | 223/631, +0.06 [LB -0.17] | 32/89, +0.08 | -0.41% |
| 60+ | 13/33, +0.18 [-0.81, +1.22], .619 | +3.49% | 161/367, +0.32 [+0.07, +0.57] | 21/54, +0.17 | +1.40% |

MCK's own 15-30 is weaker than its 1-14, and its 15-30 absolute LB is below 0. The rest of this slate is worse than that in 15-30 (T20 excess significantly negative). Late is a real haircut, not just a label. It is not a hard veto (n=30 is not small), but it is not the window that produced the +0.86R fresh-onset number I led with.

**c. The 12-01 drop is real; the macro stack is not a historical penalty; neither is a new hard veto. Size still comes down.**

- **12-01 move, confirmed:** MCK **-2.97% raw / -2.88% adjusted**, CAH **-5.53%**, COR -1.30%, XLV -1.37%, SPY **+0.84%**. It was a peer/sector move, not a market drop. Research's "about half a stop" is about half the scan-stop R ($58.58); vs the 2 x ATR stop (R $46.89) it is about 0.64R. The 52-week high 1120.52 (11-05) is **1.62R** above 1044.68 on the 2 x ATR stop and **1.29R** on the scan stop (research said +1.31R).
- **Prior-day drops of -2.5% to -4%:** MCK weekly fresh history has **n=1** in that band (a loss). No 2022+ MCK onset also had CAH <= -3% the prior day (n=0). The 44-name pool, 2022+, n=13 in the -4% to -2.5% band: 5/13, EV +0.15 [-1.00, +1.06], P(EV>0) .54, versus +0.16 for all other 2022+ fresh entries. No clear penalty, and not enough MCK-specific evidence to act on.
- **FOMC / CPI in the first 10 sessions, 2022+:** this is the usual case, not a rare shock. MCK: 16 of 21 onsets had one or both (10/16, EV +0.88 vs 3/5, +0.80 without; Fisher 1.0). Pool: 379 with vs 174 without; with is **better** (154/365, EV +0.27 vs 50/166, -0.10, Fisher .009). I would not read that as a reason to prefer event weeks — the split is confounded — but it is not a reason to cut size for FOMC 12-09 (s6) or CPI 12-10 (s7). Jobs 12-04 (s3) and the CR expiry 12-11 (s8) were not tested as a set.
- **Event-day beta (2022+):** MCK vs SPY is **0.17** on all days, **0.21** on FOMC days (n=40), **-0.12** on CPI days (n=58), and **0.00** on FOMC or CPI combined. Mean |MCK move| is 1.28% on event days vs 1.08% otherwise. MCK is not a high-beta name on these prints.
- **Gap through the 2 x ATR stop in the first 8 sessions:** MCK 2022+ **0/21** opening gaps and 3/21 (14%) stops of any kind. MCK since 2015: 4/46 (9%) gaps, 10/46 (22%) stops. Pool 2022+: 90/553 (16%) gaps, 137/553 (25%) stops. Historical gap risk for MCK over an 8-session window is low. It does not, by itself, change size.

**Final call: NO TRADE.** I am retracting yesterday's "MCK clears the bar; that is the pick." The absolute 2022+ bracket is the best description on this slate, but it is a selected window, it fails Holm over the 8 names (.064), it fails the 2015-2026 pool LB, and the excess-vs-SPY lower bounds are below 0. The live trade would also be a late 15-30 entry, not a fresh onset.

**If forced: MCK QUARTER, 1 share, entry 1044.68 (12-02 open 1048.11), stop 997.79 (2 x ATR 23.443, tighter than the 986.10 scan stop), target 1138.45, $47 risk (0.05% of the $88,003 equity snapshot).** No earnings half (02-03 is s43). No regime half (12-01 close was above SMA200). Half (2 sh, $94) would match research's 3/5 compromise; I would not go back to 4 sh. COST eighth remains unfillable (0.5 sh). Predictions unchanged; the MCK prediction is now a no-trade call with a quarter-size forced ticket.

Conviction **3/5** on no-trade: the 13/21 record is real and still the least-bad name, but it was the wrong bar for a trade call.
