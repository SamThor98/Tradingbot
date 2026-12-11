#!/usr/bin/env python3
"""Stage 2 breakout v3 on every liquid US common stock (research only). Rules locked before any scoring.

v3 = v2 (``research/stage2_breakout_v2.py``) with Sam's 2026-12-10 answers applied, nothing else changed:

* Base depth at most 60% (v2: under 35%).
* No extension cap above the 50-day (v2: 15%). Stock Stage 2 (close above a rising 150-day SMA) is unchanged.
* Base-high recency kept as in v2 (base high at least 10 sessions old). It is not a side effect of depth: it
  separates a base from a stock printing new highs. Not tuned.
* Catalyst stand-in (main variant requires it): in the 20 sessions up to and including the breakout day, at least
  one day opened 5%+ above the prior close or closed 8%+ above it, on volume >= 3x the prior-50 average.
* Kept from v2: 1.5x breakout volume, close in the top 25% on rising volume, 63-session base, clean-base rule (no
  close-to-close move over 12%), base low above the 150-day SMA at base start, two tranches, stop (tighter of 10%
  under the close and 0.5% under the base low), exit (a third at +2R, trail under the 50-day), sector-or-group
  tailwind, fundamentals filter, $10M / $3 / 252-bar liquidity, 5 new names a day ranked by dollar volume.

Declared sensitivity, never picked from: ``no_catalyst`` and ``extension_cap_50``.

    python scripts/run_stage2_breakout_v3_us_all.py --data-dir /workspace/eodhd-data/us_all --out us_all_v3.json
"""

from __future__ import annotations

import sys
from dataclasses import replace
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
if str(SKILL_DIR) not in sys.path:
    sys.path.insert(0, str(SKILL_DIR))

from research.stage2_breakout_v2 import Stage2V2Spec  # noqa: E402
from scripts.run_stage2_breakout_v2_us_all import main  # noqa: E402

MAIN = Stage2V2Spec(
    name="stage2_v3_us_all",
    max_depth=0.60,
    max_extension=None,
    catalyst_days=20,
    catalyst_gap=0.05,
    catalyst_close=0.08,
    catalyst_volume=3.0,
)
SENSITIVITY = (
    replace(MAIN, name="v3_no_catalyst", catalyst_days=0),
    replace(MAIN, name="v3_extension_cap_50", max_extension=0.50),
)

if __name__ == "__main__":
    main(MAIN, SENSITIVITY, universe="us_all_common_liquid_v3")
