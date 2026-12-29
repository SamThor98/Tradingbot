---
source: webapp.db job 3264ea59b4 (weekly, sp1500), yfinance daily bars through 2026-12-02
created: 2026-12-03
updated: 2026-12-03
tags: [scan-quality, ranking]
---
# Scan Quality 2026-12-03
Weekly job 3264ea59b4 completed in 2841s, 44 signals, not gate-blocked, data_quality ok, stage2_fail=1191, watchlist 1502, df_empty 11, bars_stale 5, unresolved sectors 994. Premarket so 12-02 is the last completed bar. Scan prices match last close.
Stage2-family (TB) signals: FDS, CRL, HAE, CPAY, NWL. Completed-bar TB recheck passed all 5, but CRL (+11.5%) and CPAY (+10.1%) are stretched, NWL (+22.6%) stretched and Altman distress. Confirmed TB: FDS (+6.9%), HAE (+6.5%). 'both' not determinable from the one-row-per-ticker payload.
Confirmed WS-only: MCK, OPCH, COST (earnings 12-10), COKE; with flags: GME (Beneish, earnings 12-08), LFST and SWKS (signal_score 0, SWKS below 50d), JJSF and COR (Altman unavailable).
Excluded Altman <1.81: THC, TDC, HNI, CAKE, HCA, SBH, DXC, BRO, ICE, CPAY, NWL, ITRI, GEHC, BCO, VFC. Stretched >8%: most of the rest.
Past-pick tracking (first-seen scan price to 12-02 close, 198 names, 12 scan dates): stage2 n=31 mean -3.0% (excess -2.8%, win 42%); horizon n=165 mean +0.7% (excess +2.2%, win 53%); age 21-60d mean -0.75%. Short window, descriptive only.
