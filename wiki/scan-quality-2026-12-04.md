---
source: webapp.db scan_results job 68d9beb8df (scan_id 79132fc6227b, weekly, sp1500, 42 rows); yfinance daily bars through 2026-12-03; git log, process start times, temp launcher logs for the restart finding
created: 2026-12-04
updated: 2026-12-04
tags: [scan-quality, ranking, data-quality, dashboard-restart]
---
# Scan Quality 2026-12-04

Weekly job 68d9beb8df (scan_id 79132fc6227b) ran 08:03:59-08:52:20 CST, 42 signals, not gate-blocked, data_quality ok. The routine's session was cut off before ranking, so scan desk ranked it afterwards. scan_results has 42 rows for this job_id (written 08:52:20 CST) and last_scan is the same job, so the 08:53 dashboard restart did not lose results. Nothing was posted, approved, rejected, restarted or edited by scan desk.

## Gate and bars

Premarket run: the last completed bar is 12-03 (bar_age_calendar_days 1, SPY last_daily_close 739.18, quote 735.59). Gate used SPY 739.18 vs SMA200 734.43, above. yfinance agrees: SPY 12-03 close 739.18, SMA200 734.43 (+0.65%), SMA50 754.68. No in-session bar was used. Universe 1502, stage2_fail 1186, Stage A candidates 127, shortlisted 67, horizon_admitted 100.

## Ranked: confirmed on 12-03 completed bars

All 42 payload rows carry top_live trend_breakout, but 41 hit weekly_swing only; PANW is trend-breakout only. Completed-bar TB (price>SMA50>SMA150>SMA200, SMA200 rising, >=85% of 252d high, close >= prior high) passed only PLUS, CVLT, PANW, all stretched. So the confirmed names are WS only (weekly trigger on the week ending 11-27). Stop = 12-03 close x (1 - stop_pct). Sorted by lowest stretch vs SMA50. Filters: stretch <= ~8%, Altman >= 1.81, no flags, no announced merger target.

| ticker | setup | conf | close 12-03 | SMA50 | SMA200 | stop | stretch | ATR14 | earnings | WS first fire | why |
|---|---|---|---|---|---|---|---|---|---|---|---|
| CAKE | WS | 57.38 | 106.89 | 110.15 | 85.47 | 94.06 | -2.96% | 4.43 | 2027-02-17 | wk 11-13 | Below SMA50. Altman 1.83, barely over the line |
| SWKS | WS | 68.88 | 81.94 | 83.12 | 70.38 | 72.11 | -1.42% | 5.15 | 2027-02-02 | wk 11-27 (fresh) | Below SMA50. Altman 4.48. Acquirer in the closed Qorvo deal |
| UFPT | WS | 70.89 | 297.03 | 298.89 | 254.80 | 268.53 | -0.62% | 11.76 | 2027-02-23 | wk 11-27 (fresh) | Altman 8.59 |
| MCK | WS | 55.70 | 1054.86 | 1002.34 | 884.61 | 994.25 | +5.24% | 24.24 | 2027-02-03 | wk 10-30 | Altman 2.32. Holds the 49% minority in the OPCH buyout |
| JKHY | WS | 65.69 | 172.65 | 162.60 | 154.43 | 157.56 | +6.18% | 5.03 | 2027-02-02 | wk 11-20 | Altman 8.91 |
| ATR | WS | 57.41 | 142.23 | 132.77 | 128.43 | 133.16 | +7.12% | 3.02 | 2027-02-04 | wk 11-13 | Altman 3.37 |
| COST | WS | 51.50 | 1095.26 | 1016.95 | 982.71 | 1040.50 | +7.70% | 17.74 | 2026-12-10 | wk 11-20 | Earnings in 4 trading days. Altman 7.20 |
| BSY | WS | 46.69 | 42.43 | 39.30 | 35.24 | 39.00 | +7.96% | 1.37 | 2027-02-25 | wk 11-06 | At the stretch line. Altman 3.56 |
| COKE | WS | 58.59 | 221.18 | 204.88 | 193.36 | 201.50 | +7.96% | 8.74 | 2027-02-17 | wk 11-27 (fresh) | At the stretch line. Altman 2.36 |

No SMA150-stack pass on any table row, so none is a "both". No row passed the completed-bar TB recheck.

## Excluded or flagged (information only)

- Announced merger targets: OPCH (+4.71%, conf 78.75) is being bought by CD&R and McKesson for $32.05 cash, signed 2026-10-05, close expected 1H 2027. Close 31.50 with ATR14 0.10 is the deal-price pin. It was listed as a confirmed candidate in the 12-01, 12-02 and 12-03 tables and should not have been: the earlier "ATR looks unreliable" note was the pinned price. RRC (+7.70%) agreed on 2026-10-26 to be acquired by EQT in an all-stock deal (0.987 EQT shares), expected to close Q1 2027.
- Beneish flag: GME (-0.12%, earnings 12-08), ASO (+7.66%, earnings 12-08, sec risk high).
- Altman unavailable: COR (+5.24%, SMA200 not rising), JJSF (+8.8%), ERIE (+8.77%), KNSL (+9.62%).
- Altman < 1.81 (11): HCA 1.09, SBH 1.71, HNI 1.37, ICE 0.66, VFC 1.06, BRO 1.43, GEHC 1.41, DXC 0.23, VYX 0.73, BCO 0.96, ITRI 1.80.
- Stretched > ~8%: STE, QNST, TYL, PLUS, CVLT, EL, BMI, MSI, G, CSL, IDXX, FCN, VNT, PANW and the rest of the 24 names over the line.
- Both (completed-bar TB and WS) but stretched: PLUS +9.92% (first fire wk 11-27), CVLT +10.68% (first fire wk 11-27, Altman 1.83). TB only: PANW +25.07%.

## Executable signals

PLUS, CVLT and PANW (live_signal_count 3). Discord may have shown Approve/Reject. All three are excluded by stretch. Scan desk did not Approve, Reject or post.

## Data flags

data_quality ok. unresolved_sector_symbols 991, forensic_filtered 4, forensic_altman_flags 30, quality_gates_filtered 13, df_empty 11, too_few_candles 2, bars_stale 5, pts_52w_cap_blocked 12. Scan prices match 12-03 closes except UFPT (294.76 vs 297.03) and VYX (9.64 vs 9.51). Merger screen was a web and filing search because the Yahoo news feed was down at the time, so it is not exhaustive; no deal found for CAKE, UFPT, JKHY, ATR, COST, BSY, COKE, MCK or SWKS (SWKS is the acquirer).

## Dashboard restart at about 08:53 CST (read-only finding)

The scan finished at 08:52:20.6 and the results were committed at that moment. The old dashboard (uvicorn pid 20580) was then terminated, and a new start_local_dashboard.py --no-pull --no-sync-env (pid 18488) began at 08:52:49 with uvicorn pid 10928 at 08:52:50, with output redirected to Temp\tb_dash_restart.out and .err. The first line of the .out file is "SUCCESS: The process with PID 20580 has been terminated." (taskkill). Its parent pid 11228 is gone. This sits right after PR #89 (chart library fix) merged at 08:52:10 and app.js was rewritten at 08:52:46, with chart-patch scripts in Temp from 08:34-08:41. The launcher is probably the chart-fix work, not the scan routine or the scheduler, but no surviving process or log names who launched it. The scheduler main.py pid 18400 (since 07:55) was untouched; the scheduler wrapper was re-launched at 08:59:04 and 09:04:04 and each time found main.py running and only watched it. The scan had already finished, so no scan was cut off by the restart.

## Not done

Past-pick tracking was not run (ranking only).

## Related Pages

- [[scan-quality-2026-12-03]]
- [[scan-quality-2026-12-02]]
- [[scan-quality-2026-12-01]]
- [[signal-ranking]]

---

*Last compiled: 2026-12-04*
