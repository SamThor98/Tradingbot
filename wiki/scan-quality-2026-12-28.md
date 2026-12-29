---
source: /api/scan/status job f836fb5b54 (scan_id 7e455768bfe9, weekly, sp1500, strategy_ids_requested trend_breakout + weekly_swing); webapp/webapp.db scan_results (43 rows) and feature_store (1590 rows); yfinance daily bars through 2026-12-24
created: 2026-12-28
updated: 2026-12-28
tags: [scan-quality, ranking, data-quality, tracking]
---
# Scan Quality 2026-12-28

Premarket weekly run on Monday 2026-12-28. US cash market was closed Friday 2026-12-25 (Christmas) and over the weekend, so the last completed session is still the 2026-12-24 half day. Regime gate open. Ranked from the weekly job that had already finished before this routine fired. Nothing was approved, rejected, restarted, edited, or re-scanned.

## Job f836fb5b54

Health ok at 08:01 CST. A weekly sp1500 job with trend_breakout + weekly_swing had already started at 07:00:25 CST and finished at 07:44:43 CST (about 3690 s), so scan desk did not POST a second scan. Status: completed, signals_found 43, scan_blocked 0, regime_bullish true. last_scan and last_scan_weekly in schwab_skill/webapp/webapp.db (updated 07:44:44 CST / 13:44:44 UTC) are this same job; scan_results has 43 rows for it. Shortlist 58: 43 kept, 6 filtered_quality_gates, 9 filtered_rank_v2.

Stage 2 ran: stage2_fail 1250, watchlist_size 1501 (feature_store stage2_pass 107, df_empty 7, too_few_candles 3, bars_stale 3). strategy_trend_breakout_triggered 12, strategy_weekly_swing_triggered 48.

## Gate note

Scanner gate: SPY 12-24 close 740.23 vs SMA200 737.04 (+0.43%), bullish. Today the scanner SMA matches the unadjusted 200-day SMA (737.04), not the dividend-adjusted 732.85 reported as the scanner SMA on 12-25. On dividend-adjusted closes the same 740.23 is also above SMA200 732.85 (+1.01%). Both bases agree the gate is open. Sam still has not chosen which SMA basis the gate should standardize on. Not bypassed, not rerun.

## Ranked (sorted by lowest stretch vs SMA50, completed 12-24 bars)

Filters: stretch <= ~8%, announced cash-buyout/merger targets excluded. setup_confidence shown but treated as neutral; signal_score treated as no edge. Stop = 12-24 close x (1 - stop_pct). SMA50/SMA200/ATR14 are from yfinance dividend-adjusted completed 12-24 bars, matching the 12-25 desk page. Scan prices match yfinance completed 12-24 closes on every shortlist name. Scan SMA50 matches unadjusted SMA50 on most names; COST scan SMA50 1035.71 matches adjusted 1036.23. "both" is a plain hit type, no edge claim (lookahead-free both split showed no edge; see [[bt-2026-10-22-trend-breakout-vs-weekly-swing]]).

Scanner Altman and Beneish values are null on every shortlist row and null across all 1590 feature_store rows for scan 7e455768bfe9, so the Altman < 1.81 and Beneish exclusions could not be applied from scanner data. Diagnostics report forensic_altman_flags 0 and forensic_beneish_flags 0 (forensic_sloan_flags 6).

| # | ticker | setup | conf | close 12-24 | SMA50 | SMA200 | stop | stretch | ATR14 | earnings | why |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | IPAR | WS | 61.31 | 124.57 | 128.70 | 109.99 | 111.57 | -3.21% | 4.27 | 2027-02-23 | WS only. below SMA50. kept in final 43 |
| 2 | PVH | WS | 64.78 | 88.75 | 91.65 | 82.86 | 78.12 | -3.17% | 3.54 | 2027-03-30 | WS only. below SMA50. kept in final 43 |
| 3 | DXC | WS | 72.06 | 14.36 | 14.79 | 11.75 | 12.64 | -2.92% | 0.65 | 2027-01-28 | WS only. below SMA50. kept in final 43 |
| 4 | TGT | WS | 45.0 | 157.95 | 162.06 | 142.40 | 143.40 | -2.53% | 4.85 | 2027-03-03 | WS only. below SMA50. kept in final 43. sec risk high |
| 5 | H | WS | 77.65 | 179.75 | 184.31 | 174.29 | 162.81 | -2.48% | 5.65 | 2027-02-11 | WS only. below SMA50. kept in final 43 |
| 6 | RL | WS | 87.65 | 380.82 | 387.91 | 370.50 | 341.79 | -1.83% | 12.98 | 2027-02-04 | WS only. below SMA50. kept in final 43 |
| 7 | CNXN | WS | 74.95 | 82.77 | 83.77 | 76.23 | 76.59 | -1.19% | 2.47 | 2027-02-03 | WS only. below SMA50. kept in final 43 |
| 8 | SAIC | WS | 46.53 | 147.86 | 149.59 | 120.95 | 134.40 | -1.15% | 5.38 | 2027-03-15 | WS only. below SMA50. kept in final 43 |
| 9 | ALRM | WS | 61.41 | 64.47 | 65.19 | 53.53 | 60.35 | -1.11% | 1.65 | 2027-02-18 | WS only. below SMA50. kept in final 43 |
| 10 | CERT | WS | 64.95 | 10.80 | 10.89 | 7.90 | 9.71 | -0.83% | 0.43 | 2027-02-25 | WS only. below SMA50. kept in final 43 |
| 11 | ABM | WS | 73.77 | 53.36 | 53.73 | 46.25 | 48.21 | -0.69% | 1.71 | 2027-03-10 | WS only. below SMA50. kept in final 43 |
| 12 | RCL | WS | 80.7 | 309.44 | 311.51 | 285.92 | 283.45 | -0.66% | 10.35 | 2027-01-26 | WS only. below SMA50. kept in final 43 |
| 13 | IEX | WS | 88.04 | 231.42 | 231.85 | 220.51 | 219.85 | -0.19% | 4.23 | 2027-02-03 | WS only. below SMA50. kept in final 43 |
| 14 | AMG | WS | 70.98 | 384.26 | 384.86 | 346.54 | 350.59 | -0.16% | 13.47 | 2027-02-11 | WS only. below SMA50. kept in final 43 |
| 15 | EXEL | WS | 58.34 | 67.57 | 67.60 | 55.71 | 63.63 | -0.04% | 1.58 | 2027-02-09 | WS only. below SMA50. kept in final 43 |
| 16 | PYPL | TB | 78.71 | 57.17 | 57.01 | 51.64 | 53.44 | +0.28% | 1.49 | 2027-02-02 | TB. passes completed-bar TB recheck. scanner dropped: quality gates (low_signal_score, weak_breakout_volume) |
| 17 | GRMN | TB | 82.57 | 285.71 | 281.92 | 263.04 | 267.83 | +1.34% | 7.14 | 2027-02-17 | TB. passes completed-bar TB recheck. scanner dropped: quality gates (low_signal_score, weak_breakout_volume) |
| 18 | RMD | WS | 45.0 | 243.21 | 239.89 | 220.36 | 229.64 | +1.39% | 5.43 | 2027-01-28 | WS only. kept in final 43. sec risk high |
| 19 | COST | WS | 74.63 | 1051.81 | 1036.23 | 961.08 | 998.17 | +1.50% | 17.88 | 2027-03-04 | WS only. kept in final 43 |
| 20 | SPNT | TB | 76.24 | 26.41 | 25.99 | 24.09 | 24.34 | +1.61% | 0.83 | 2027-02-25 | TB. passes completed-bar TB recheck. scanner dropped: rank_v2 |
| 21 | CNK | TB | 68.22 | 39.92 | 39.20 | 33.76 | 36.39 | +1.84% | 1.41 | 2027-02-18 | TB. passes completed-bar TB recheck. scanner dropped: rank_v2 |
| 22 | BRO | TB | 73.26 | 74.20 | 72.58 | 66.59 | 69.43 | +2.23% | 1.59 | 2027-01-25 | TB. passes completed-bar TB recheck. scanner dropped: quality gates (low_signal_score, weak_breakout_volume) |
| 23 | KR | WS | 85.39 | 69.17 | 67.54 | 63.30 | 65.17 | +2.42% | 1.60 | 2027-03-04 | WS only. kept in final 43 |
| 24 | DG | WS | 78.64 | 139.51 | 135.57 | 122.78 | 130.12 | +2.90% | 3.76 | 2027-03-11 | WS only. kept in final 43 |
| 25 | MTCH | both | 60.05 | 43.28 | 42.04 | 38.27 | 40.14 | +2.95% | 1.25 | 2027-02-02 | both. passes completed-bar TB recheck. scanner dropped: quality gates (low_signal_score, weak_breakout_volume) |
| 26 | AWI | WS | 81.41 | 179.36 | 173.98 | 167.22 | 167.03 | +3.09% | 4.93 | 2027-02-23 | WS only. kept in final 43 |
| 27 | TDY | WS | 81.19 | 667.25 | 644.95 | 634.29 | 633.89 | +3.46% | 14.81 | 2027-01-20 | WS only. kept in final 43 |
| 28 | MRSH | both | 45.0 | 214.29 | 205.60 | 181.34 | 203.58 | +4.23% | 3.94 | 2027-01-28 | both. passes completed-bar TB recheck. scanner dropped: rank_v2. sec risk high |
| 29 | CME | WS | 75.18 | 321.96 | 308.74 | 280.24 | 305.86 | +4.28% | 4.64 | 2027-02-03 | WS only. kept in final 43 |
| 30 | YUM | WS | 72.85 | 167.88 | 160.79 | 153.05 | 159.49 | +4.41% | 3.09 | 2027-02-03 | WS only. kept in final 43. flag sloan_high |
| 31 | IQV | both | 61.5 | 276.67 | 264.92 | 222.30 | 262.84 | +4.43% | 6.12 | 2027-02-11 | both. passes completed-bar TB recheck. kept in final 43 |
| 32 | LTC | TB | 45.0 | 45.12 | 43.12 | 39.63 | 42.73 | +4.64% | 0.95 | 2027-02-23 | TB. passes completed-bar TB recheck. scanner dropped: rank_v2. sec risk high. flag sloan_high |
| 33 | LMT | WS | 76.98 | 624.79 | 596.89 | 556.57 | 593.21 | +4.67% | 12.63 | 2027-01-26 | WS only. kept in final 43 |
| 34 | COR | WS | 74.57 | 363.28 | 346.87 | 314.69 | 344.25 | +4.73% | 7.61 | 2027-02-03 | WS only. kept in final 43 |
| 35 | CBOE | WS | 58.14 | 373.37 | 354.35 | 307.20 | 351.73 | +5.37% | 9.62 | 2027-02-05 | WS only. kept in final 43 |
| 36 | XNCR | WS | 24.82 | 36.72 | 34.79 | 21.75 | 32.31 | +5.54% | 2.09 | 2027-02-24 | WS only. kept in final 43 |
| 37 | ICE | WS | 67.09 | 181.88 | 172.21 | 155.78 | 172.79 | +5.62% | 2.93 | 2027-02-04 | WS only. kept in final 43 |
| 38 | OMC | TB | 64.68 | 91.25 | 86.23 | 78.86 | 85.43 | +5.83% | 2.35 | 2027-02-17 | TB. passes completed-bar TB recheck. scanner dropped: rank_v2 |
| 39 | UPS | WS | 74.66 | 115.13 | 108.68 | 102.12 | 108.75 | +5.93% | 2.55 | 2027-01-26 | WS only. kept in final 43 |
| 40 | CCL | WS | 75.65 | 30.51 | 28.76 | 26.69 | 28.31 | +6.07% | 0.98 | 2027-03-29 | WS only. kept in final 43 |
| 41 | MSA | WS | 78.62 | 190.66 | 179.75 | 175.34 | 181.13 | +6.07% | 4.18 | 2027-02-11 | WS only. kept in final 43 |
| 42 | FLS | WS | 76.02 | 84.65 | 79.65 | 75.88 | 78.43 | +6.28% | 2.48 | 2027-02-04 | WS only. kept in final 43 |
| 43 | VRSK | both | 68.77 | 215.45 | 202.00 | 186.33 | 201.38 | +6.66% | 5.62 | 2027-02-17 | both. passes completed-bar TB recheck. scanner dropped: rank_v2 |
| 44 | FCN | WS | 54.02 | 207.39 | 194.15 | 166.61 | 196.78 | +6.82% | 4.24 | 2027-02-25 | WS only. kept in final 43 |
| 45 | EAT | TB | 50.4 | 219.72 | 205.16 | 184.36 | 196.49 | +7.10% | 10.33 | 2027-01-27 | TB. passes completed-bar TB recheck. scanner dropped: quality gates (low_signal_score, weak_breakout_volume) |
| 46 | HCA | WS | 82.77 | 515.47 | 480.54 | 437.99 | 483.79 | +7.27% | 12.61 | 2027-01-26 | WS only. kept in final 43 |
| 47 | VNT | WS | 64.96 | 44.19 | 41.18 | 34.43 | 41.14 | +7.32% | 1.22 | 2027-02-11 | WS only. kept in final 43 |

Completed-bar TB/both confirmed and inside the stretch line (12 names): PYPL, GRMN, SPNT, CNK, BRO, MTCH, MRSH, IQV, LTC, OMC, VRSK, EAT. Only IQV is in the final 43. The scanner dropped the other 11 (5 by quality gates on low_signal_score / weak_breakout_volume: PYPL, GRMN, BRO, MTCH, EAT; 6 by rank_v2: SPNT, CNK, MRSH, LTC, OMC, VRSK). GRMN was kept in the 12-25 final 44 and is quality-gate dropped today on the same 12-24 bars. Because signal_score is treated as no edge, the dropped names stay in the desk ranking and are flagged with the scanner's drop reason.

Compared with the 12-25 confirmed TB/both list, SJM, KHC, EPR, and OKE are not in today's shortlist.

## Provisional (information only)

None. Every TB/both signal in the shortlist passed the completed-bar recheck (close > SMA50 > SMA150 > SMA200, SMA200 rising vs 20 sessions earlier, close >= 85% of 252-day high, and close >= prior day's high).

## Excluded

- TXNM, the 12-25 cash-buyout exclusion, is not in today's shortlist.
- Stretched > ~8% (11 names): SIRI +8.50% (both, executable), MOH +8.51% (both, executable), ENSG +8.76% (WS), SBRA +9.29% (WS), PTGX +9.80% (both, executable), HPQ +9.97% (TB, executable), DPZ +10.90% (WS), CDW +11.56% (both, executable), ENOV +12.54% (WS), BAH +18.29% (WS), TENB +18.74% (both, executable).
- Merger screen was a web search plus .sec_cache.json item tags, so it is not exhaustive. No announced cash-buyout or merger-target deal was found for the 47 ranked names. YUM has an August 8-K item 2.01, but that filing is Yum China Holdings, not a YUM buyout target, and YUM is not pinned.

## Executable signals

Final signals marked executable (3): IQV (both, +4.43%, kept), CDW (both, +11.56%, stretched out), and TENB (both, +18.74%, stretched out). Dropped TB/both shortlist names are also marked executable in the payload. pending_trades has only the old failed UTL row from 2026-10-23; orders table is empty. Scan desk did not approve, reject, or post.

## Data problems

- data_quality ok, data_quality_reasons empty. Primary provider count 1501, fallback 0. silent_fallback_count 3 and fallback_inconsistent_count 3.
- bars_stale 3: IRDM, OGN, MKTX. df_empty 7: BRK.B, BF.B, MOG.A, DV, ITGR, HLX, HZO. too_few_candles 3: TXCP, MSGR, MSGK. None of these are in the shortlist.
- forensic_altman and forensic_beneish null on all shortlist rows and all 1590 feature_store rows for 7e455768bfe9. Altman/Beneish screens could not be applied.
- unresolved_sector_symbols 921 (cache 935).
- Most trend_breakout triggers were removed before the final list. Of 12 confirmed TB/both names inside 8%, only IQV is kept.
- Gate SMA basis: scanner spy_sma_200 is 737.04 today (unadjusted), while 12-25 recorded the scanner SMA as adjusted 732.85. Both bases are bullish.
- .sec_cache.json written 07:41:08 CST today (<48h old), not stale; not refreshed.
- business_as_of on signals is 2026-12-28, but the last completed bar is 2026-12-24. Prices match that completed close, so this is a date label, not a price mismatch.

## Past picks vs SPY through the 12-24 close

No new completed session since the 12-25 page (Christmas, weekend). Entry = entry-date close. Cohorts are the confirmed lists from the 12-01 to 12-04 scan pages, the 12-24 page's 10-name confirmed TB/both list, and the 12-25 page's 16-name confirmed TB/both list. OPCH excluded (cash buyout).

| entry | cohort | type | n | SPY | mean return | mean excess | beat SPY |
|---|---|---|---|---|---|---|---|
| 11-30 | 12-01 page | WS | 6 | +1.33% | -0.76% | -2.09% | 3/6 |
| 12-01 | 12-02 page | WS | 8 | +0.49% | +1.11% | +0.62% | 6/8 |
| 12-02 | 12-03 page | TB | 2 | +0.51% | +1.09% | +0.58% | 1/2 |
| 12-02 | 12-03 page | WS | 8 | +0.51% | +1.33% | +0.82% | 5/8 |
| 12-03 | 12-04 page | WS | 9 | +0.47% | -3.33% | -3.80% | 3/9 |
| 12-23 | 12-24 page | TB/both | 10 | +0.79% | +0.72% | -0.07% | 4/10 |
| 12-24 | 12-25 page | TB/both | 16 | +0.00% | +0.00% | +0.00% | 0/16 |

Pooled WS (12-01..12-04) n=31 mean -0.49%, excess -1.14%. Pooled TB (12-03) n=2 mean +1.09%, excess +0.58%. 12-24 TB/both n=10 mean +0.72%, excess -0.07%. 12-25 TB/both has 0 sessions elapsed, so returns are 0 and not yet informative.

Detail to 12-24:
- 11-30 WS: COR +4.14, PAYC +2.53, COKE +4.14, COST -2.59, TOST +0.32, GME -13.10.
- 12-01 WS: TMO +7.65, PAYC +3.43, USPH +1.77, COKE +5.77, ZBH +1.20, MCK +4.61, COST -2.34, GME -13.24.
- 12-02 TB: HAE +7.96, FDS -5.78.
- 12-02 WS: LFST +15.30, SWKS +1.47, COR +4.12, JJSF +0.35, MCK +3.56, COKE +2.88, COST -3.53, GME -13.51.
- 12-03 WS: CAKE -11.79, SWKS -4.27, UFPT +8.49, MCK +3.60, JKHY -7.68, ATR -4.07, COST -3.97, BSY -12.77, COKE +2.48.
- 12-23 TB/both (12-24 page): CNK +1.71, WAB +0.46, EMR -0.01, CUZ +0.94, TOST +0.94, ZBH +0.57, URI +0.70, INSW +0.44, NUE +0.61, ROIV +0.88.
- 12-24 TB/both (12-25 page): SJM, PYPL, KHC, GRMN, SPNT, CNK, BRO, MTCH, EPR, MRSH, IQV, LTC, OKE, OMC, VRSK, EAT, all 0.00 through the same close.

The 12-04 cohort remains the drag (CAKE, BSY, JKHY down 7-13%), and GME remains the drag on the earlier WS cohorts. Small overlapping samples; no ranking change.

## Related Pages

- [[scan-quality-2026-12-25]]
- [[bt-2026-10-22-trend-breakout-vs-weekly-swing]]
- [[signal-ranking]]
- [[quality-gates]]

---

*Last compiled: 2026-12-28*
