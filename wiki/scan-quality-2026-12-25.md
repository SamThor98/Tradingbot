---
source: /api/scan/status job e24c8bc08a (scan_id 8035a406f439, weekly, sp1500, strategy_ids_requested trend_breakout + weekly_swing); webapp/webapp.db scan_results (44 rows) and feature_store (1591 rows); yfinance daily bars through 2026-12-24
created: 2026-12-25
updated: 2026-12-25
tags: [scan-quality, ranking, data-quality, tracking]
---
# Scan Quality 2026-12-25

Premarket weekly run on Christmas Day (US cash market closed today; last completed session is the 2026-12-24 half day). Regime gate open. Ranked from the weekly job that had already finished before this routine fired. Nothing was approved, rejected, restarted, edited, or re-scanned.

## Job e24c8bc08a

Health ok at 07:59 CST. A weekly sp1500 job with trend_breakout + weekly_swing had already started at 07:01:18 CST and finished at 07:48:47 CST (3506 s), so scan desk did not POST a second scan. Status: completed, signals_found 44, scan_blocked 0, regime_bullish true. last_scan in schwab_skill/webapp/webapp.db (updated 07:48:48 CST / 13:48:48 UTC) is this same job; scan_results has 44 rows for it. Shortlist 62: 44 kept, 5 filtered_quality_gates, 13 filtered_rank_v2.

Stage 2 ran: stage2_fail 1224, watchlist_size 1501 (stage2_pass 259, df_empty 16, too_few_candles 2). strategy_trend_breakout_triggered 17, strategy_weekly_swing_triggered 49 (plugin counters; the shortlist carries 22 trend_breakout/both triggers, 18 of them dropped before the final list: 5 by quality gates before rank_v2, 13 by rank_v2).

## Gate note

Scanner gate: SPY 12-24 close 740.23 vs SMA200 732.85 (+1.01%), bullish. That SMA matches yfinance auto-adjusted closes (732.85), which back-adjust history for the 12-18 SPY dividend. On unadjusted closes, the same 740.23 is also above SMA200 737.04 (+0.43%). Unlike yesterday (when 734.44 was above adjusted 732.49 but below unadjusted 736.72), both bases now agree the gate is open. Still worth Sam's decision on which SMA basis the gate should standardize on. Not bypassed, not rerun.

## Ranked (sorted by lowest stretch vs SMA50, completed 12-24 bars)

Filters: stretch <= ~8%, announced cash-buyout/merger targets excluded. setup_confidence shown but treated as neutral; signal_score treated as no edge. Stop = 12-24 close x (1 - stop_pct). SMA50/SMA200/ATR14 are from yfinance completed 12-24 bars (scan prices and scan SMA50 match yfinance completed 12-24 bars within 0.02% on every name). "both" is a plain hit type, no edge claim.

Scanner Altman and Beneish values are null on every row today (and null across all 1591 rows of feature_store for scan 8035a406f439), so the Altman < 1.81 and Beneish exclusions could not be applied from scanner data. Diagnostics report forensic_altman_flags 0 and forensic_beneish_flags 0 (forensic_sloan_flags 6).

| # | ticker | setup | conf | close 12-24 | SMA50 | SMA200 | stop | stretch | ATR14 | earnings | why |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | IPAR | WS | 59.66 | 124.57 | 128.70 | 109.99 | 111.77 | -3.21% | 4.27 | 2027-02-23 | WS only; below SMA50. kept in final 44 |
| 2 | PVH | WS | 64.58 | 88.75 | 91.65 | 82.86 | 78.12 | -3.17% | 3.54 | 2027-03-30 | WS only; below SMA50. kept in final 44 |
| 3 | DXC | WS | 72.06 | 14.36 | 14.79 | 11.75 | 12.64 | -2.92% | 0.65 | 2027-01-28 | WS only; below SMA50. kept in final 44 |
| 4 | TGT | WS | 45.0 | 157.95 | 162.06 | 142.40 | 143.40 | -2.53% | 4.85 | 2027-03-03 | WS only; below SMA50. kept in final 44. sec risk high |
| 5 | H | WS | 77.26 | 179.75 | 184.31 | 174.29 | 162.80 | -2.48% | 5.65 | 2027-02-11 | WS only; below SMA50. kept in final 44 |
| 6 | RL | WS | 86.63 | 380.82 | 387.91 | 370.50 | 341.88 | -1.83% | 12.98 | 2027-02-04 | WS only; below SMA50. kept in final 44 |
| 7 | CNXN | WS | 74.16 | 82.77 | 83.77 | 76.23 | 76.59 | -1.19% | 2.47 | 2027-02-03 | WS only; below SMA50. kept in final 44 |
| 8 | SAIC | WS | 46.21 | 147.86 | 149.59 | 120.95 | 134.40 | -1.15% | 5.38 | 2027-03-15 | WS only; below SMA50. kept in final 44 |
| 9 | ALRM | WS | 61.41 | 64.47 | 65.19 | 53.53 | 60.35 | -1.11% | 1.65 | 2027-02-18 | WS only; below SMA50. kept in final 44 |
| 10 | CERT | WS | 64.95 | 10.80 | 10.89 | 7.90 | 9.71 | -0.83% | 0.43 | 2027-02-25 | WS only; below SMA50. kept in final 44 |
| 11 | ABM | WS | 72.43 | 53.36 | 53.73 | 46.25 | 48.22 | -0.69% | 1.71 | 2027-03-10 | WS only; below SMA50. kept in final 44 |
| 12 | RCL | WS | 78.75 | 309.44 | 311.51 | 285.92 | 283.58 | -0.66% | 10.35 | 2027-01-26 | WS only; below SMA50. kept in final 44 |
| 13 | IEX | WS | 87.58 | 231.42 | 231.85 | 220.51 | 219.85 | -0.19% | 4.23 | 2027-02-03 | WS only; below SMA50. kept in final 44 |
| 14 | AMG | WS | 70.97 | 384.26 | 384.86 | 346.54 | 350.59 | -0.16% | 13.47 | 2027-02-11 | WS only; below SMA50. kept in final 44 |
| 15 | EXEL | WS | 58.34 | 67.57 | 67.60 | 55.71 | 63.63 | -0.04% | 1.58 | 2027-02-09 | WS only; below SMA50. kept in final 44 |
| 16 | SJM | TB | 73.27 | 129.93 | 129.68 | 113.92 | 121.39 | +0.19% | 3.42 | 2027-02-25 | TB; passes completed-bar TB recheck. scanner dropped: rank_v2 |
| 17 | PYPL | TB | 77.55 | 57.17 | 57.01 | 51.64 | 53.44 | +0.28% | 1.49 | 2027-02-02 | TB; passes completed-bar TB recheck. scanner dropped: rank_v2 |
| 18 | KHC | TB | 81.88 | 24.57 | 24.35 | 23.33 | 22.47 | +0.91% | 0.70 | 2027-02-10 | TB; passes completed-bar TB recheck. scanner dropped: quality gates (low_signal_score, weak_breakout_volume) |
| 19 | GRMN | TB | 80.58 | 285.71 | 281.92 | 263.04 | 267.85 | +1.34% | 7.14 | 2027-02-17 | TB; passes completed-bar TB recheck. kept in final 44 |
| 20 | RMD | WS | 45.0 | 243.21 | 239.89 | 220.36 | 229.64 | +1.39% | 5.43 | 2027-01-28 | WS only. kept in final 44. sec risk high |
| 21 | COST | WS | 74.69 | 1051.81 | 1036.23 | 961.08 | 998.17 | +1.50% | 17.88 | 2027-03-04 | WS only. kept in final 44 |
| 22 | SPNT | TB | 76.24 | 26.41 | 25.99 | 24.09 | 24.33 | +1.61% | 0.83 | 2027-02-25 | TB; passes completed-bar TB recheck. scanner dropped: rank_v2 |
| 23 | CNK | TB | 67.17 | 39.92 | 39.20 | 33.76 | 36.38 | +1.84% | 1.41 | 2027-02-18 | TB; passes completed-bar TB recheck. scanner dropped: rank_v2 |
| 24 | BRO | TB | 72.58 | 74.20 | 72.58 | 66.59 | 69.43 | +2.23% | 1.59 | 2027-01-25 | TB; passes completed-bar TB recheck. scanner dropped: quality gates (low_signal_score, weak_breakout_volume) |
| 25 | KR | WS | 81.34 | 69.17 | 67.54 | 63.30 | 65.18 | +2.42% | 1.60 | 2027-03-04 | WS only. kept in final 44 |
| 26 | DG | WS | 78.32 | 139.51 | 135.57 | 122.78 | 130.12 | +2.90% | 3.76 | 2027-03-11 | WS only. kept in final 44 |
| 27 | MTCH | both | 59.02 | 43.28 | 42.04 | 38.27 | 40.14 | +2.95% | 1.25 | 2027-02-02 | both; passes completed-bar TB recheck. scanner dropped: quality gates (low_signal_score, weak_breakout_volume) |
| 28 | TDY | WS | 81.19 | 667.25 | 644.95 | 634.29 | 633.89 | +3.46% | 14.81 | 2027-01-20 | WS only. kept in final 44 |
| 29 | CLX | WS | 74.81 | 105.84 | 102.20 | 95.88 | 97.15 | +3.56% | 2.90 | 2027-02-02 | WS only. kept in final 44 |
| 30 | EPR | TB | 77.41 | 60.78 | 58.63 | 56.68 | 57.74 | +3.67% | 1.06 | 2027-02-24 | TB; passes completed-bar TB recheck. scanner dropped: rank_v2 |
| 31 | MRSH | both | 45.0 | 214.29 | 205.60 | 181.34 | 203.58 | +4.23% | 3.94 | 2027-01-28 | both; passes completed-bar TB recheck. scanner dropped: rank_v2. sec risk high |
| 32 | CME | WS | 72.12 | 321.96 | 308.74 | 280.24 | 305.86 | +4.28% | 4.64 | 2027-02-03 | WS only. kept in final 44 |
| 33 | YUM | WS | 70.42 | 167.88 | 160.79 | 153.05 | 159.49 | +4.41% | 3.09 | 2027-02-03 | WS only. kept in final 44. flag sloan_high |
| 34 | IQV | both | 61.5 | 276.67 | 264.92 | 222.30 | 262.84 | +4.43% | 6.12 | 2027-02-11 | both; passes completed-bar TB recheck. kept in final 44 |
| 35 | LTC | TB | 45.0 | 45.12 | 43.12 | 39.63 | 42.74 | +4.64% | 0.95 | 2027-02-23 | TB; passes completed-bar TB recheck. scanner dropped: rank_v2. sec risk high. flag sloan_high |
| 36 | LMT | WS | 75.81 | 624.79 | 596.89 | 556.57 | 593.21 | +4.67% | 12.63 | 2027-01-26 | WS only. kept in final 44 |
| 37 | COR | WS | 74.21 | 363.28 | 346.87 | 314.69 | 344.25 | +4.73% | 7.61 | 2027-02-03 | WS only. kept in final 44 |
| 38 | CBOE | WS | 57.25 | 373.37 | 354.35 | 307.20 | 351.73 | +5.37% | 9.62 | 2027-02-05 | WS only. kept in final 44 |
| 39 | OKE | TB | 74.55 | 94.90 | 90.03 | 88.57 | 89.37 | +5.41% | 2.46 | 2027-02-22 | TB; passes completed-bar TB recheck. scanner dropped: rank_v2 |
| 40 | KMI | WS | 81.0 | 34.06 | 32.31 | 31.76 | 32.36 | +5.41% | 0.70 | 2027-01-27 | WS only. kept in final 44 |
| 41 | XNCR | WS | 24.82 | 36.72 | 34.79 | 21.75 | 32.31 | +5.54% | 2.09 | 2027-02-24 | WS only. kept in final 44 |
| 42 | ICE | WS | 66.0 | 181.88 | 172.21 | 155.78 | 172.79 | +5.62% | 2.93 | 2027-02-04 | WS only. kept in final 44 |
| 43 | OMC | both | 61.53 | 91.25 | 86.23 | 78.86 | 85.39 | +5.83% | 2.35 | 2027-02-17 | both; passes completed-bar TB recheck. scanner dropped: rank_v2 |
| 44 | CCL | WS | 75.21 | 30.51 | 28.76 | 26.69 | 28.31 | +6.07% | 0.98 | 2027-03-29 | WS only. kept in final 44 |
| 45 | MSA | WS | 77.64 | 190.66 | 179.75 | 175.34 | 181.13 | +6.07% | 4.18 | 2027-02-11 | WS only. kept in final 44 |
| 46 | FLS | WS | 75.62 | 84.65 | 79.65 | 75.88 | 78.44 | +6.28% | 2.48 | 2027-02-04 | WS only. kept in final 44 |
| 47 | VRSK | both | 67.82 | 215.45 | 202.00 | 186.33 | 201.40 | +6.66% | 5.62 | 2027-02-17 | both; passes completed-bar TB recheck. scanner dropped: rank_v2 |
| 48 | FCN | WS | 54.02 | 207.39 | 194.15 | 166.61 | 196.78 | +6.82% | 4.24 | 2027-02-25 | WS only. kept in final 44 |
| 49 | EAT | TB | 50.4 | 219.72 | 205.16 | 184.36 | 196.49 | +7.10% | 10.33 | 2027-01-27 | TB; passes completed-bar TB recheck. scanner dropped: quality gates (low_signal_score, weak_breakout_volume) |
| 50 | HCA | WS | 82.45 | 515.47 | 480.54 | 437.99 | 483.95 | +7.27% | 12.61 | 2027-01-26 | WS only. kept in final 44 |
| 51 | CCI | WS | 71.93 | 91.89 | 85.23 | 80.14 | 87.30 | +7.82% | 1.99 | 2027-02-03 | WS only. kept in final 44 |

Completed-bar TB/both confirmed and inside the stretch line (16 names): SJM, PYPL, KHC, GRMN, SPNT, CNK, BRO, MTCH, EPR, MRSH, IQV, LTC, OKE, OMC, VRSK, EAT. Only GRMN and IQV are in the final 44; the scanner dropped the other 14 (4 by quality gates on low_signal_score / weak_breakout_volume, 10 by rank_v2). Because signal_score is treated as no edge, they are kept in the desk ranking and flagged with the scanner's drop reason.

## Provisional (information only)

None. Every TB/both signal in the shortlist (all 16 within 8% stretch and all 6 above 8%) passed the completed-bar recheck (close > SMA50 > SMA150 > SMA200, SMA200 rising vs 20 sessions earlier, close >= 85% of 252-day high, and close >= prior day's high).

## Excluded

- TXNM (WS, +0.88%, kept in final 44): announced cash-buyout target. Blackstone Infrastructure's $11.5B ($61.25/sh) acquisition of TXNM Energy remains pending regulatory review in New Mexico (deadline extended; stock pinned near $59.31 with $0.27 ATR14).
- Yesterday's merger exclusion NSC is not in today's shortlist.
- Stretched > ~8% (10 names): SIRI +8.50% (both), MOH +8.51% (both), ENSG +8.76%, PTGX +9.80% (both), VZ +9.86%, HPQ +9.97% (TB), DPZ +10.90%, CDW +11.56% (both, executable), ENOV +12.54%, TENB +18.74% (both, executable).
- Merger screen for the other ranked names was a web search plus .sec_cache.json, so it is not exhaustive. No announced buyout/merger target deal found for the other 51 ranked names.

## Executable signals

Final signals marked executable (4): GRMN (TB, +1.34%, kept), IQV (both, +4.43%, kept), CDW (both, +11.56%, stretched out), and TENB (both, +18.74%, stretched out). All 18 dropped TB/both shortlist names are also marked executable in the payload. pending_trades has only the old failed UTL row from 2026-10-23; orders table is empty. Scan desk did not approve, reject, or post.

## Data problems

- data_quality degraded, reason quote_unavailable. All 1501 names came from the fallback provider (data_provider_fallback_count 1501, primary 0); fallback_reason "HTTPError|yfinance_ok". Scan prices match 12-24 completed closes on all 62 shortlist names.
- forensic_altman and forensic_beneish null on all signals, shortlist rows, and all 1591 feature_store rows for 8035a406f439. Altman/Beneish screens could not be applied.
- unresolved_sector_symbols 922 (unresolved_sector_symbols_cache 935). df_empty 16, too_few_candles 2, bars_stale 0.
- Most trend_breakout triggers were removed before the final list: 5 by quality gates, 13 by rank_v2. The final 44 are 4 stage2 (GRMN, IQV, CDW, TENB) and 40 weekly_swing horizon names.
- Gate SMA basis still uses dividend-adjusted yfinance closes (732.85) vs unadjusted (737.04), though both are now bullish (see Gate note).
- .sec_cache.json written 07:40:48 CST today (<48h old), not stale; not refreshed.

## Past picks vs SPY through the 12-24 close

Entry = entry-date close (matching prior pages: premarket page date uses the prior completed session's close as entry). Cohorts are the confirmed lists from the 12-01 to 12-04 scan pages plus the 12-24 page's 10-name confirmed TB/both debate list. OPCH excluded (cash buyout).

| entry | cohort | type | n | SPY | mean return | mean excess | beat SPY |
|---|---|---|---|---|---|---|---|
| 11-30 | 12-01 page | WS | 6 | +1.33% | -0.76% | -2.09% | 3/6 |
| 12-01 | 12-02 page | WS | 8 | +0.49% | +1.11% | +0.62% | 6/8 |
| 12-02 | 12-03 page | TB | 2 | +0.51% | +1.09% | +0.58% | 1/2 |
| 12-02 | 12-03 page | WS | 8 | +0.51% | +1.33% | +0.82% | 5/8 |
| 12-03 | 12-04 page | WS | 9 | +0.47% | -3.33% | -3.80% | 3/9 |
| 12-23 | 12-24 page | TB/both | 10 | +0.79% | +0.72% | -0.07% | 4/10 |

Pooled WS (12-01..12-04) n=31 mean -0.49%, excess -1.14%. Pooled TB (12-03) n=2 mean +1.09%, excess +0.58%. 12-24 TB/both (1 session, 12-23 close to 12-24 close) n=10 mean +0.72%, excess -0.07% (if measured from 12-24 close, 0 sessions elapsed).

Detail to 12-24:
- 11-30 WS: COR +4.14, PAYC +2.53, COKE +4.14, COST -2.59, TOST +0.32, GME -13.10.
- 12-01 WS: TMO +7.65, PAYC +3.43, USPH +1.77, COKE +5.77, ZBH +1.20, MCK +4.61, COST -2.34, GME -13.24.
- 12-02 TB: HAE +7.96, FDS -5.78.
- 12-02 WS: LFST +15.30, SWKS +1.47, COR +4.12, JJSF +0.35, MCK +3.56, COKE +2.88, COST -3.53, GME -13.51.
- 12-03 WS: CAKE -11.79, SWKS -4.27, UFPT +8.49, MCK +3.60, JKHY -7.68, ATR -4.07, COST -3.97, BSY -12.77, COKE +2.48.
- 12-23 TB/both (12-24 page): CNK +1.71, WAB +0.46, EMR -0.01, CUZ +0.94, TOST +0.94, ZBH +0.57, URI +0.70, INSW +0.44, NUE +0.61, ROIV +0.88.

The 12-04 cohort remains the drag (CAKE, BSY, JKHY down 7-13%), and GME remains the drag on the earlier WS cohorts. Small overlapping samples; no ranking change.

## Related Pages

- [[scan-quality-2026-12-24]]
- [[bt-2026-10-22-trend-breakout-vs-weekly-swing]]
- [[signal-ranking]]
- [[quality-gates]]

---

*Last compiled: 2026-12-25*
