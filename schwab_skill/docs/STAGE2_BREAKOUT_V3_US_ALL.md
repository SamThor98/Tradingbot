# Stage 2 breakout v3 — all liquid US common stocks (research only)

Branch `research/stage2-v3-us-all`, off `research/stage2-v2-us-all` (89ae6e5). Rules locked in commit 1050b88 before any
scoring. Data, cleaning, $10M floor, engine, windows and pass bar are the v2 us_all ones
(`docs/STAGE2_BREAKOUT_V2_US_ALL.md`). Runner: `scripts/run_stage2_breakout_v3_us_all.py`. Numbers: `docs/stage2_breakout_v3_us_all.json`.

## Changes from v2 (Sam, 2026-12-10)
* Base depth at most 60% (was under 35%).
* No cap on extension above the 50-day. Stock Stage 2 (close above a rising 150-day SMA) unchanged.
* Base-high recency kept: the base high must be at least 10 sessions old. It separates a base from a stock printing new
  highs, so it is not a side effect of depth. Not tuned.
* Catalyst stand-in (main variant requires it): within the 20 sessions up to and including the breakout day, at least one
  day opened 5%+ above the prior close or closed 8%+ above it, on volume >= 3x the prior-50 average.
* Kept: 1.5x breakout volume, close in top 25% on rising volume, 63-session base, clean-base rule (no close-to-close move
  over 12%), base low above the 150-day SMA at base start, two tranches, stop, exit, sector-or-group tailwind,
  fundamentals filter, 5 new names a day ranked by dollar volume.
* Declared sensitivity: v3_no_catalyst, v3_extension_cap_50.

## Results
| window | trades (B filled) | avg R | PF | top-5 share | max DD R | median hold | 2x avg R | outside S&P 1500 | pass |
|---|---|---|---|---|---|---|---|---|---|
| development | 80 (25) | 0.324 | 1.50 | 71% | 9.1 | 82.5 d | 0.309 | 28 | fail: 80 trades |
| holdout | 77 (22) | 0.163 | 1.13 | 196% (net 12.6R) | 14.1 | 79 d | 0.133 | 33 | fail: avg R, PF, count |

| sensitivity | dev n / avg R / PF | holdout n / avg R / PF / 2x |
|---|---|---|
| v3 without catalyst | 112 / 0.445 / 1.84 | 131 / -0.021 / 1.04 / -0.058 |
| v3 with 50% extension cap | identical to main (no passing signal was extended more than 50%) | identical |

Gap stops: dev 31 of 80 trades, avg -1.25R, worst -2.23R; holdout 41 of 77, avg -1.19R, worst -1.78R. v2 us_all holdout
had 68 of 119 (57%).

## Funnel (main, dev / holdout)
breakouts 8,342 / 5,396; liquidity -4,863 / -2,761; extension 0 / 0; close not top 25% -1,218 / -878; volume not rising
-146 / -123; catalyst -1,732 / -1,263; tailwind -34+25 no-sector / -36+10; missing fundamentals -144 / -133; failed fundamentals
-64 / -75; signals 116 / 117. Only 2 dev and 6 holdout trades had a base 35% or deeper.

## Sam's winners
DFTX, ATEX and PL do not trigger in 2025-26 (see `scripts/eodhd_us_all/diag_sam_winners_v3.py`). Their breakout days fail on
the base-high-recency rule, the clean-base rule (a daily move over 12%: DFTX 12-13%, ATEX 14-26%, PL 35-48%), base low
below the 150-day SMA at the base start, and, for DFTX and PL, missing filed fundamentals. ATEX also lacks the catalyst
before about May 2026. ATEX 2026-06-11 failed only on base-high recency.

## Caveats
The 2020+ holdout has now been viewed several times; a pass would need forward paper confirmation. Trade counts stay
under 100 per window.
