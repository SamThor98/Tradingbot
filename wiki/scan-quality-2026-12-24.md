---
source: /api/scan/status job d4e0239ded (scan_id f546676c57e2, weekly, sp1500, strategy_ids_requested trend_breakout + weekly_swing); webapp.db scan_results (42 rows) and feature_store; yfinance daily bars through 2026-12-23
created: 2026-12-24
updated: 2026-12-24
tags: [scan-quality, ranking, data-quality, tracking]
---
# Scan Quality 2026-12-24

Premarket weekly run. Regime gate open. Ranked from the weekly job that had already finished before this routine fired. Nothing was approved, rejected, restarted, edited, or re-scanned.

## Job d4e0239ded

Health ok at 07:58 CST (uptime 85685 s). A weekly sp1500 job with trend_breakout + weekly_swing had already started at 07:00:41 CST and finished at 07:47:17 CST (3462 s), so scan desk did not POST a second scan. Status: completed, signals_found 42, scan_blocked 0, regime_bullish true. last_scan (updated 07:47:17 CST) is this same job; scan_results has 42 rows for it. Shortlist 59: 42 kept, 12 filtered_quality_gates, 5 filtered_rank_v2.

Stage 2 ran: stage2_fail 1254, watchlist 1502. strategy_trend_breakout_triggered 7, strategy_weekly_swing_triggered 47 (plugin counters; the shortlist carries 19 trend_breakout triggers, 17 of them dropped before the final list).

## Gate note

Scanner gate: SPY 12-23 close 734.44 vs SMA200 732.49, bullish. That SMA matches yfinance auto-adjusted closes (732.49), which back-adjust history for the 12-18 SPY dividend (2.337). On unadjusted closes the same 734.44 is below SMA200 736.72 (-0.31%). Earlier blocked days matched the unadjusted SMA (12-16: 696.15 vs 735.48; 12-17: 719.14 vs 735.65; 12-21: 731.48 vs 736.18). So the gate opened on the dividend-adjusted basis while the raw-price basis is still just under the 200-day. Not bypassed, not rerun. Worth Sam's decision on which basis the gate should use.

## Ranked (sorted by lowest stretch vs SMA50, completed 12-23 bars)

Filters: stretch <= ~8%, announced merger targets excluded. setup_confidence shown but treated as neutral; signal_score treated as no edge. Stop = 12-23 close x (1 - stop_pct). SMA50/SMA200 are from yfinance completed bars (scan SMA50 differs on several names, e.g. COST 1034.27 vs 1051.12 (~1.6%) and URI 1093.51 vs 1094.25). "both" is a plain hit type, no edge claim.

Scanner Altman and Beneish values are null on every row today, so the Altman < 1.81 and Beneish exclusions could not be applied from scanner data. Diagnostics report forensic_altman_flags 0 and forensic_beneish_flags 0.

| # | ticker | setup | conf | close 12-23 | SMA50 | SMA200 | stop | stretch | ATR14 | earnings | why |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | DXC | WS | 71.88 | 14.11 | 14.76 | 11.74 | 12.42 | -4.40% | 0.68 | 2027-01-28 | WS only; below SMA50. kept in final 42 |
| 2 | IPAR | WS | 57.65 | 125.04 | 129.13 | 111.17 | 111.71 | -3.17% | 4.51 | 2027-02-23 | WS only; below SMA50. kept in final 42 |
| 3 | PVH | WS | 63.14 | 89.01 | 91.53 | 82.78 | 78.33 | -2.75% | 3.84 | 2027-03-30 | WS only; below SMA50. kept in final 42 |
| 4 | RL | WS | 85.99 | 379.07 | 388.79 | 372.35 | 339.22 | -2.50% | 13.32 | 2027-02-04 | WS only; below SMA50. kept in final 42 |
| 5 | CERT | WS | 64.31 | 10.59 | 10.86 | 7.88 | 9.32 | -2.49% | 0.44 | 2027-02-25 | WS only; below SMA50. kept in final 42 |
| 6 | CNXN | WS | 74.51 | 82.87 | 84.02 | 76.40 | 76.36 | -1.37% | 2.60 | 2027-02-03 | WS only; below SMA50. kept in final 42 |
| 7 | ABM | WS | 71.67 | 53.01 | 53.68 | 46.49 | 47.66 | -1.25% | 1.78 | 2027-03-10 | WS only; below SMA50. kept in final 42 |
| 8 | TGT | WS | 45.0 | 160.39 | 162.40 | 143.78 | 145.55 | -1.24% | 4.95 | 2027-03-03 | WS only; below SMA50. kept in final 42. sec risk high |
| 9 | SAIC | WS | 45.76 | 147.92 | 149.26 | 121.07 | 133.12 | -0.90% | 5.92 | 2027-03-15 | WS only; below SMA50. kept in final 42 |
| 10 | RCL | WS | 79.16 | 309.61 | 312.29 | 288.67 | 283.11 | -0.86% | 10.60 | 2027-01-26 | WS only; below SMA50. kept in final 42 |
| 11 | AMG | WS | 70.63 | 381.52 | 384.62 | 346.05 | 346.84 | -0.81% | 13.87 | 2027-02-11 | WS only; below SMA50. kept in final 42 |
| 12 | HURN | WS | 61.59 | 178.24 | 179.34 | 142.70 | 164.02 | -0.61% | 5.69 | 2027-03-01 | WS only; below SMA50. kept in final 42 |
| 13 | EXEL | WS | 58.62 | 67.13 | 67.47 | 55.58 | 63.04 | -0.50% | 1.64 | 2027-02-09 | WS only; below SMA50. kept in final 42 |
| 14 | COST | WS | 74.15 | 1046.57 | 1051.12 | 986.62 | 989.36 | -0.43% | 19.07 | 2027-03-04 | WS only; below SMA50. kept in final 42 |
| 15 | CNK | TB | 68.51 | 39.25 | 39.22 | 33.82 | 35.61 | +0.08% | 1.46 | 2027-02-18 | TB; passes completed-bar TB recheck. scanner dropped: quality gates (low_signal_score, weak_breakout_volume) |
| 16 | WAB | TB | 85.78 | 289.51 | 287.66 | 275.87 | 273.19 | +0.64% | 6.53 | 2027-02-10 | TB; passes completed-bar TB recheck. scanner dropped: quality gates (low_signal_score, weak_breakout_volume) |
| 17 | RMD | WS | 45.0 | 241.81 | 240.00 | 221.33 | 226.90 | +0.75% | 5.96 | 2027-01-28 | WS only. kept in final 42. sec risk high |
| 18 | KR | WS | 83.39 | 68.28 | 67.58 | 63.93 | 63.69 | +1.04% | 1.84 | 2027-03-04 | WS only. kept in final 42 |
| 19 | EMR | both | 82.61 | 164.40 | 162.31 | 149.39 | 153.73 | +1.29% | 4.27 | 2027-02-02 | both; passes completed-bar TB recheck. scanner dropped: rank_v2 |
| 20 | CLX | WS | 76.49 | 103.70 | 102.01 | 97.76 | 96.46 | +1.66% | 2.90 | 2027-02-02 | WS only. kept in final 42 |
| 21 | CUZ | TB | 69.38 | 29.77 | 29.20 | 27.90 | 28.27 | +1.95% | 0.60 | 2027-02-04 | TB; passes completed-bar TB recheck. scanner dropped: quality gates (low_signal_score, weak_breakout_volume) |
| 22 | TOST | TB | 68.47 | 34.05 | 33.32 | 30.13 | 30.76 | +2.19% | 1.32 | 2027-02-11 | TB; passes completed-bar TB recheck. scanner dropped: quality gates (low_signal_score, weak_breakout_volume) |
| 23 | AWI | WS | 81.21 | 178.15 | 173.76 | 167.68 | 165.95 | +2.53% | 4.88 | 2027-02-23 | WS only. kept in final 42 |
| 24 | ZBH | both | 68.75 | 106.03 | 102.89 | 94.02 | 99.68 | +3.05% | 2.54 | 2027-02-10 | both; passes completed-bar TB recheck. scanner dropped: quality gates (low_signal_score, weak_breakout_volume) |
| 25 | YUM | WS | 72.37 | 165.73 | 160.79 | 154.28 | 157.44 | +3.07% | 3.13 | 2027-02-03 | WS only. kept in final 42. flag sloan_high |
| 26 | URI | both | 45.0 | 1131.42 | 1094.25 | 1012.69 | 1035.89 | +3.40% | 42.46 | 2027-01-27 | both; passes completed-bar TB recheck. kept in final 42. sec risk high |
| 27 | CME | WS | 72.26 | 319.65 | 309.01 | 282.48 | 303.67 | +3.44% | 4.97 | 2027-02-03 | WS only. kept in final 42 |
| 28 | KMI | WS | 83.72 | 33.58 | 32.37 | 32.18 | 31.90 | +3.74% | 0.69 | 2027-01-27 | WS only. kept in final 42 |
| 29 | DG | WS | 77.38 | 140.65 | 135.38 | 123.51 | 130.67 | +3.89% | 3.99 | 2027-03-11 | WS only. kept in final 42 |
| 30 | LMT | WS | 76.7 | 620.56 | 597.08 | 562.73 | 589.53 | +3.93% | 12.92 | 2027-01-26 | WS only. kept in final 42 |
| 31 | TDY | WS | 80.65 | 669.94 | 643.78 | 634.23 | 636.44 | +4.06% | 14.73 | 2027-01-20 | WS only. kept in final 42 |
| 32 | COR | WS | 74.48 | 360.89 | 346.60 | 315.59 | 341.24 | +4.12% | 7.86 | 2027-02-03 | WS only. kept in final 42 |
| 33 | XNCR | WS | 24.7 | 35.98 | 34.53 | 21.63 | 31.66 | +4.20% | 2.10 | 2027-02-24 | WS only. kept in final 42 |
| 34 | INSW | both | 49.72 | 108.83 | 104.02 | 92.64 | 99.38 | +4.62% | 4.55 | 2027-02-25 | both; passes completed-bar TB recheck. scanner dropped: quality gates (low_signal_score, weak_breakout_volume) |
| 35 | ICE | WS | 66.23 | 180.26 | 172.11 | 156.62 | 171.25 | +4.74% | 3.08 | 2027-02-04 | WS only. kept in final 42 |
| 36 | CCI | WS | 74.86 | 90.51 | 85.87 | 82.16 | 85.77 | +5.40% | 2.12 | 2027-02-03 | WS only. kept in final 42 |
| 37 | CBOE | WS | 56.34 | 373.10 | 353.41 | 308.08 | 348.28 | +5.57% | 9.93 | 2027-02-05 | WS only. kept in final 42 |
| 38 | MSA | WS | 78.19 | 190.29 | 179.80 | 176.14 | 180.62 | +5.83% | 4.30 | 2027-02-11 | WS only. kept in final 42 |
| 39 | CCL | WS | 76.03 | 30.40 | 28.72 | 26.88 | 28.17 | +5.85% | 0.99 | 2027-03-29 | WS only. kept in final 42 |
| 40 | NUE | both | 56.69 | 274.08 | 258.73 | 238.27 | 254.59 | +5.93% | 8.66 | 2027-01-27 | both; passes completed-bar TB recheck. scanner dropped: rank_v2 |
| 41 | HCA | WS | 84.04 | 509.41 | 480.30 | 439.59 | 477.47 | +6.06% | 12.84 | 2027-01-26 | WS only. kept in final 42 |
| 42 | FLS | WS | 75.44 | 84.51 | 79.56 | 76.29 | 78.11 | +6.22% | 2.56 | 2027-02-04 | WS only. kept in final 42 |
| 43 | FCN | WS | 53.07 | 205.61 | 192.80 | 166.39 | 194.01 | +6.64% | 4.64 | 2027-02-25 | WS only. kept in final 42 |
| 44 | VNT | WS | 63.13 | 43.89 | 40.95 | 34.44 | 40.76 | +7.18% | 1.25 | 2027-02-11 | WS only. kept in final 42 |
| 45 | ROIV | both | 32.26 | 43.24 | 40.26 | 34.49 | 39.60 | +7.40% | 1.46 | 2027-02-04 | both; passes completed-bar TB recheck. scanner dropped: quality gates (low_signal_score, weak_breakout_volume) |
| 46 | ENSG | WS | 73.35 | 199.05 | 184.96 | 180.00 | 188.21 | +7.62% | 4.82 | 2027-02-04 | WS only. kept in final 42 |

Completed-bar TB/both confirmed and inside the stretch line: CNK, WAB, EMR, CUZ, TOST, ZBH, URI, INSW, NUE, ROIV. Only URI is in the final 42; the scanner dropped the other nine (quality gates on low_signal_score / weak_breakout_volume, or rank_v2). Because signal_score is treated as no edge, they are kept in the desk ranking and flagged with the scanner's drop reason.

## Provisional (information only)

- R (TB, -0.11%): fails price > SMA50 > SMA150 > SMA200 (close 275.42 < SMA50 275.73).
- REXR (TB, +0.65%): SMA200 not rising (36.09 vs 36.19 twenty sessions earlier).
- HR (both, +7.49%): fails the SMA stack (SMA50 19.35 < SMA150 19.52).

## Excluded

- NSC (TB, +0.62%, passes the completed-bar recheck): announced merger target. Union Pacific and Norfolk Southern revised merger application is before the STB; STB accepted responsive applications on 2026-12-11 (FD 36873).
- Stretched > ~8%: DPZ +9.05%, VZ +9.26%, CLF +9.76% (TB), BCO +11.08%, ENOV +13.53%, ANF +13.73% (both), OKTA +13.95% (both, executable), TLN +20.34% (both), P +20.49% (TB).
- Merger screen for the other names was a web search plus the SEC cache, which holds only part of the universe, so it is not exhaustive. No announced deal found for the other ranked names.

## Executable signals

Final signals marked executable: URI (both, +3.40%, kept) and OKTA (both, +13.95%, stretched out). The 17 dropped trend_breakout shortlist names are also marked executable in the payload. pending_trades has only the old failed UTL row from 10-23; orders table empty. Scan desk did not approve, reject, or post.

## Data problems

- data_quality degraded, reason quote_unavailable. All 1502 names came from the fallback provider (data_provider_fallback_count 1502, primary 0); fallback_reason "HTTPError|yfinance_ok". Scan prices match the 12-23 completed closes for every checked name.
- forensic_altman and forensic_beneish null on all signals and shortlist rows, and null in feature_store for this scan. Altman/Beneish screens not applied.
- unresolved_sector_symbols 926. df_empty 10, too_few_candles 2, bars_stale 0.
- Most trend_breakout triggers were removed before the final list: 12 by quality gates, 5 by rank_v2. The final 42 are 2 stage2 (URI, OKTA) and 40 weekly_swing horizon names.
- Gate SMA basis differs from unadjusted prices after the 12-18 dividend (see Gate note).
- SEC cache written 07:41 CST today, not stale; not refreshed.

## Past picks vs SPY through the 12-23 close

Entry = entry-date close. Cohorts are the confirmed lists from the 12-01 to 12-04 scan pages. OPCH excluded (cash buyout).

| entry | cohort | type | n | SPY | mean return | mean excess | beat SPY |
|---|---|---|---|---|---|---|---|
| 11-30 | 12-01 page | WS | 6 | +0.21% | -1.95% | -2.16% | 3/6 |
| 12-01 | 12-02 page | WS | 8 | -0.62% | +0.04% | +0.66% | 6/8 |
| 12-02 | 12-03 page | TB | 2 | -0.60% | -0.32% | +0.28% | 1/2 |
| 12-02 | 12-03 page | WS | 8 | -0.60% | +0.39% | +0.99% | 5/8 |
| 12-03 | 12-04 page | WS | 9 | -0.64% | -4.25% | -3.60% | 3/9 |

Pooled WS n=31 mean -1.50%, excess -1.04%. TB n=2 mean -0.32%, excess +0.28%.

Detail to 12-23: 11-30 WS COR +3.45, PAYC +2.07, COKE +2.78, COST -3.07, TOST -0.61, GME -16.31. 12-01 WS TMO +6.33, PAYC +2.97, USPH +1.28, COKE +4.39, ZBH +0.63, MCK +4.00, COST -2.83, GME -16.44. 12-02 TB HAE +7.36, FDS -8.00. 12-02 WS LFST +16.15, SWKS +1.06, COR +3.44, JJSF -1.33, MCK +2.96, COKE +1.53, COST -4.01, GME -16.70. 12-03 WS CAKE -12.68, SWKS -4.66, UFPT +7.25, MCK +3.00, JKHY -9.67, ATR -4.90, COST -4.45, BSY -13.25, COKE +1.14.

The 12-04 cohort is the weak one (CAKE, BSY, JKHY down 9-13%). GME is still the drag on the earlier cohorts. Small overlapping samples; no ranking change.

## Related Pages

- [[scan-quality-2026-12-18]]
- [[bt-2026-10-22-trend-breakout-vs-weekly-swing]]
- [[signal-ranking]]
- [[quality-gates]]

---

*Last compiled: 2026-12-24*
