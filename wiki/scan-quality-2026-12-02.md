---
source: webapp.db job 34baa76912 (weekly, sp1500), yfinance daily bars through 2026-12-01
created: 2026-12-02
updated: 2026-12-02
tags: [scan-quality, ranking]
---
# Scan Quality 2026-12-02
Weekly job 34baa76912 completed in 2638s, 43 signals, not gate-blocked, stage2_fail=1204, watchlist 1502, df_empty 11, bars_stale 5. Premarket so 12-01 is the last completed bar.
Completed-bar TB recheck: only XHR, TPC, KNTK pass; all stretched >8% (11.2, 14.5, 8.9) and KNTK is Altman distress, so excluded. No TB/both names confirmed.
Confirmed WS-only (stretch<=8%, Altman ok): PAYC -2.43%, TMO -0.94%, MCK +4.93%, COKE +5.25%, OPCH +6.05%, USPH +6.77%, COST +6.71%, ZBH +7.55%, GME +0.81% (Beneish flag).
Excluded Altman distress: HCA, HNI, DXC, PRGO, BRO, NWL, KNTK. Executable: VCTR, XHR, TPC, KNTK (not approved by scan desk). Past-pick tracking not done this run.
