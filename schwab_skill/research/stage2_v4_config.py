"""Stage 2 v4 rule config for the forward paper tracker. LOCKED before anything runs (Sam, 2026-12-10).

v4 = v3 (``scripts/run_stage2_breakout_v3_us_all.py``) minus the clean-base rule (no close-to-close move over 12%
inside the base): big up-days inside the base are allowed. Nothing else changes:

* base 63 sessions, depth at most 60%, base high at least 10 sessions old, base low above the 150-day SMA at base start
* stock Stage 2 (close above a rising 150-day SMA), no extension cap above the 50-day
* breakout close above the base high on volume >= 1.5x the prior-50 average, close in the top 25% of the range, volume
  above the prior session's
* catalyst stand-in: within the 20 sessions up to and including the breakout day, a day that opened 5%+ above the prior
  close or closed 8%+ above it on volume >= 3x the prior-50 average
* tailwind: sector ETF Stage 2 OR SIC industry-group Stage 2; filed-date fundamentals filter (missing data dropped)
* universe: US common stocks, prior-50 dollar volume >= $10M, price >= $3, 252 bars; no market-cap filter
* two tranches (half at the next open after the breakout day, half at the next open after a retest within 15 sessions),
  one stop (tighter of 10% under the signal close and 0.5% under the base low), exit a third at +2R then trail under the
  50-day, engine 5 new names a day ranked by dollar volume
* fills at the NEXT OPEN, as in every backtest. The tracker runs after the close, so a close fill is not reachable.

The forward record starts with the first session after the lock: 2026-12-11. Never scored on development or holdout.
"""

from __future__ import annotations

from datetime import date

from research.stage2_breakout_v2 import Stage2V2Spec

FORWARD_START = date(2026, 12, 11)

STAGE2_V4 = Stage2V2Spec(
    name="stage2_v4",
    max_depth=0.60,
    max_daily_move=None,
    max_extension=None,
    catalyst_days=20,
    catalyst_gap=0.05,
    catalyst_close=0.08,
    catalyst_volume=3.0,
)
