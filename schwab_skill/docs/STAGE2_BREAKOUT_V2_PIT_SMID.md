# Stage 2 breakout v2 — PIT S&P 400/600 replay (research only)

Branch `research/stage2-breakout-v2`, off stage2 `498ca59`. Rules were locked in commit
`b54b3e5` before the holdout was scored. Code: `research/stage2_breakout_v2.py`,
`scripts/run_stage2_breakout_v2.py`. Engine change: `entry_signals` can carry a
`{"stop", "fraction", "addon_date"}` dict (tranche B add-on at the next open, one stop,
R on the combined position). Full numbers: `docs/stage2_breakout_v2_pit_smid.json`.

Data, membership, fundamentals, liquidity, sizing, 15 bps slippage (2x = 30), exit (a third
at +2R, the rest trailed under the 50-day) and delisted-at-last-close are unchanged from stage2.
Windows: development entries 2012-04-01 to 2019-12-31, holdout 2020-01-01 to the last bar.
Pass bar: avg R >= 0.3, PF >= 1.4, >= 100 trades, 2x-slippage avg R not negative.

## Locked rules (new in v2)

* **Health:** breakout day closes in the top 25% of its high-low range, volume >= 1.5x the
  prior-50 average and above the prior session's volume.
* **Volume profile:** prior 504 sessions, 100 price bins, each day's volume spread evenly over
  its range. HVN = bin above its lower neighbour, at least its upper neighbour, and >= the 70th
  percentile of bins. Support = highest HVN below the base high and above the stop. Next level
  = lowest HVN above the breakout close (reported, not a filter).
* **Tranches:** A = half size at the next open. B = other half at the next open after the
  first session within 15 that trades within 2% of the base high (or HVN support) while the
  close holds above it on below-average volume. A close below the base high first cancels B.
  Stop = tighter of 10% under the signal close and 0.5% under the base low.
* **Tailwind (OR):** sector ETF in Stage 2 (above a 150-day SMA that is above its value 20 days
  earlier), or SIC industry group in Stage 2. Groups: SIC-3, falling back to SIC-2 when SIC-3
  has fewer than 5 members that day. Group index = equal-weight daily returns of S&P 1500 PIT
  members with that SIC (returns clipped to +-50%, distribution-drop days dropped), compounded.
  Names with neither a sector ETF nor a group are dropped and counted.
* **Data error:** one-day drops over 70% within 3 days of a dividend >= half the prior close:
  ELME 2026-01-08, PNK 2016-04-29, RBCN 2022-08-30. Trades open across one are excluded:
  ELME 2025-11-28 -> 2026-01-08 (-13.18R, holdout). No PNK or RBCN trade occurred.

## Results (main variant)

| window | trades | B filled | avg R | PF | top-5 share | max DD R | median hold | 2x avg R | pass |
|---|---|---|---|---|---|---|---|---|---|
| development | 72 | 33 | 0.566 | 1.98 | 75% | 14.7 | 129.5 d | 0.540 | fail (trade count) |
| holdout | 89 | 43 | 0.092 | 1.20 | 239% | 15.2 | 70 d | 0.035 | fail (avg R, PF, count) |

## Funnel (development / holdout)

| step | dev | holdout |
|---|---|---|
| breakouts (stage 2 + base + 1.5x volume + member) | 1334 | 1085 |
| liquidity | -584 | -224 |
| >15% over 50-day | -84 | -213 |
| close not in top 25% (new) | -223 | -218 |
| volume not above prior day (new) | -22 | -38 |
| no sector and no group (new) | -14 | -2 |
| neither tailwind in Stage 2 (new) | -22 | -29 |
| missing fundamentals | -160 | -103 |
| failed fundamentals | -75 | -106 |
| signals | 150 | 152 |
| tailwind path: sector only / group only / both | 18 / 15 / 117 | 26 / 21 / 105 |
| B retest signal / cancelled / no retest | 61 / 53 / 36 | 72 / 59 / 21 |

Every B retest came off the base high; the HVN-support level never fired on its own (it sits
below the base high, so the base-high test always triggers first). Only 6 / 4 signals had an
HVN above the breakout.

## Declared sensitivity (reported, not chosen from)

| variant | dev n / avg R / PF | holdout n / avg R / PF / 2x |
|---|---|---|
| tranche A only | 73 / 0.607 / 1.77 | 91 / 0.070 / 1.08 / 0.063 |
| tranche B only | 48 / 0.795 / 2.49 | 52 / -0.144 / 0.82 / -0.165 |
| no sector rule | 76 / 0.680 / 2.19 | 95 / -0.032 / 1.01 / -0.095 |
| sector ETF only | 69 / 0.485 / 1.90 | 86 / -0.169 / 0.81 / -0.175 |

All fail. Every variant is under 100 trades in both windows.

## Caveats

* Under 100 trades per window, so no number here is significant. Holdout net R is 8.2, so
  the top 5 trades carry more than all of it.
* SIC codes are today's SEC codes applied back in time, and the group index uses S&P 1500
  members, not only 400/600.
* Heat for tranche B is reserved at A's entry. If B never fills, the position runs at half
  size and still holds full heat.
* The SKS dev trade (-3.68R) exited on stale zero-volume bars after its 2013 buyout. It is a
  data error, not a distribution, and is not excluded. Dev avg R without it is 0.625.
