#!/usr/bin/env python3
"""Daily four-pillar candidate screen.

Read-only. Uses local research briefs, the capital-flow snapshot, and catalyst
tiers. Never fetches paid data, never opens a broker session, never places
orders, and never sends Discord by default.

The close blackout 3:00-4:45 PM America/Chicago is always refused.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
if str(SKILL) not in sys.path:
    sys.path.insert(0, str(SKILL))


def main() -> int:
    parser = argparse.ArgumentParser(description="Read-only four-pillar candidate screen")
    parser.add_argument("--out", default=None, help="Override FOUR_PILLAR_SCREENER_OUTPUT")
    parser.add_argument("--top", type=int, default=None, help="Flow-scan names to merge (default 40)")
    args = parser.parse_args()

    from core.capital_flow_scanner import chicago_now, in_close_blackout
    from core.four_pillar_screener import run_four_pillar_screen

    now = chicago_now()
    if in_close_blackout(now):
        print("refused: four-pillar screen does not run during 3:00-4:45 PM CT", file=sys.stderr)
        return 2

    snapshot = run_four_pillar_screen(
        persist=True,
        output_path=args.out,
        flow_top=args.top if args.top is not None else 40,
        refuse_blackout=True,
        now=now,
    )
    print(
        json.dumps(
            {
                "status": snapshot.get("status"),
                "scored_count": snapshot.get("scored_count"),
                "as_of": snapshot.get("as_of"),
                "discord_hook_enabled": False,
            }
        )
    )
    return 0 if snapshot.get("status") in {"ok", "empty"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
