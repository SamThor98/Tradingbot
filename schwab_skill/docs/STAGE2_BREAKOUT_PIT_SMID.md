# Stage 2 breakout on the survivorship-free S&P 400/600 universe

Research replay only. No orders, no change to the locked rule file, nothing promoted. Rules are Sam's, written in `research/stage2_breakout.py` and locked before the holdout was run. Exit is conviction v2 (a third at +2R, trail under the 50-day, initial stop on a close below it). Data, membership, CIK mapping, liquidity floor, sizing envelope (0.75% risk, 6% heat, regime kill switch, 5 new names a day max), 15 bps a side and next-open fills are the same as `CONVICTION_V3_PIT_SMID.md`.

Windows: development entries 2012-04-01 to 2019-12-31, holdout 2020-01-01 to 2026-12-09. Pass bar: ≥ 0.3R, PF ≥ 1.4, ≥ 100 trades, 2x-slippage R not negative.

| Variant | Window | Trades | Avg R | PF | Top-5 share | Max DD (R) | Later-delisted trades | Median hold (d) | 2x slip R | Pass |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| stage2 | development | 88 | 0.774 | 2.227 | 35.3% | 8.2 | 30 | 146.5 | 0.768 | no |
| stage2 | holdout | 109 | -0.152 | 0.911 | n/a (net R ≤ 0) | 25.2 | 13 | 71.0 | -0.171 | no |
| base_6m | development | 64 | 0.578 | 2.265 | 58.4% | 8.9 | 18 | 145.0 | 0.545 | no |
| base_6m | holdout | 65 | 0.033 | 1.024 | 702.4% | 12.1 | 7 | 97.0 | -0.049 | no |
| volume_2x | development | 82 | 0.398 | 1.608 | 74.1% | 17.8 | 30 | 110.5 | 0.579 | no |
| volume_2x | holdout | 89 | -0.419 | 0.656 | n/a (net R ≤ 0) | 47.7 | 11 | 71.0 | -0.460 | no |
| no_volume_profile | development | 88 | 0.774 | 2.227 | 35.3% | 8.2 | 30 | 146.5 | 0.768 | no |
| no_volume_profile | holdout | 109 | -0.152 | 0.911 | n/a (net R ≤ 0) | 25.2 | 13 | 71.0 | -0.171 | no |
| no_fundamentals | development | 116 | 0.693 | 2.164 | 39.8% | 7.4 | 40 | 110.5 | 0.615 | yes |
| no_fundamentals | holdout | 116 | 0.050 | 1.044 | 335.2% | 16.2 | 11 | 89.5 | 0.062 | no |

`stage2` is the locked rule set. The other four were declared before any holdout run and are reported, not chosen from.

## Signal funnel (stage2)

- development: {'breakouts': 1334, 'failed_liquidity': 584, 'failed_extension': 84, 'failed_poc': 0, 'failed_overhead': 0, 'poc_only_removed': 0, 'overhead_only_removed': 0, 'missing_fundamentals': 268, 'failed_fundamentals': 124, 'passed': 274}
- holdout: {'breakouts': 1085, 'failed_liquidity': 224, 'failed_extension': 213, 'failed_poc': 0, 'failed_overhead': 2, 'poc_only_removed': 0, 'overhead_only_removed': 2, 'missing_fundamentals': 177, 'failed_fundamentals': 191, 'passed': 278}

Breakouts are member-day signals that passed Stage 2, base, breakout and volume. Each volume-profile rule removed almost nothing: the point-of-control rule is redundant by construction (the breakout close is above the base high, so it is above every base price bin), and with Stage 2 plus a ≤35% base the share of the prior year's volume above the breakout close rarely nears 20% (max about 17% in a sample of 506 breakouts). Missing fundamentals are counted as drops, never passes.

## Data caveats

- ELME (Elme Communities) holdout trade shows -13.0R: a liquidating distribution on 2026-01-08 dropped the price from $17.33 to $2.77, and EODHD's adjusted close does not add the cash back. Without that trade the holdout is 108 trades, -0.033R, PF 0.95: still a fail.
- Sector tailwind is not part of Sam's Stage 2 definition and is not applied here. Fundamentals use dilution up to 10% (v3 used 5%).
- The base is the fixed 63 (or 126) sessions before the signal day, and its high must be at least 10 sessions old. Clean = no close-to-close move over 12% in the base, and the base low above the 150-day SMA at the base start.
- Same residual survivorship and sector notes as the v3 PIT replay.
