#!/usr/bin/env python3
"""Nightly / on-demand Pillar 1 capital-flow universe scan.

Read-only. Uses local daily parquet caches only. Never fetches paid data,
never opens a broker session, and never places orders.

Safe window: after 6:00 PM America/Chicago. The close blackout
3:00-4:45 PM CT is always refused. Pass --allow-anytime for bounded
operator/on-demand runs outside the nightly window (blackout still applies).

Scheduler hook: ``core.capital_flow_scanner.tick_nightly_scan`` is wired
from ``main.py`` on the existing minute clock. It skips weekends, skips
before 18:00 CT, refuses the close blackout, and runs at most once per
Chicago date.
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
    parser = argparse.ArgumentParser(description="Read-only capital-flow universe scan")
    parser.add_argument("--as-of", default=None, help="YYYY-MM-DD cutoff (default: latest cached bar)")
    parser.add_argument("--workers", type=int, default=None, help="Process workers (1 = sequential)")
    parser.add_argument("--top", type=int, default=None, help="Keep only the top N ranked rows")
    parser.add_argument("--compact-dir", default=None, help="Override CAPITAL_FLOW_SCAN_COMPACT_DIR")
    parser.add_argument("--out", default=None, help="Override CAPITAL_FLOW_SCAN_OUTPUT_PATH")
    parser.add_argument("--cache-path", default=None, help="Override CAPITAL_FLOW_SCAN_CACHE_PATH")
    parser.add_argument(
        "--no-disk-cache", action="store_true", help="Recompute every ticker even if parquet mtime/size is unchanged"
    )
    parser.add_argument(
        "--allow-anytime",
        action="store_true",
        help="Allow a run before 6:00 PM CT. The 3:00-4:45 PM CT blackout is still refused.",
    )
    args = parser.parse_args()

    from core.capital_flow_scanner import (
        chicago_now,
        in_close_blackout,
        nightly_window_open,
        parse_iso_as_of,
        run_scan,
    )

    now = chicago_now()
    if in_close_blackout(now):
        print("refused: capital-flow scan does not run during 3:00-4:45 PM CT", file=sys.stderr)
        return 2
    if not args.allow_anytime and not nightly_window_open(now):
        print("refused: nightly capital-flow scan waits until after 6:00 PM CT", file=sys.stderr)
        return 2
    if args.as_of not in (None, "") and parse_iso_as_of(args.as_of) is None:
        print("refused: invalid --as-of (need YYYY-MM-DD)", file=sys.stderr)
        return 2

    snapshot = run_scan(
        as_of=args.as_of,
        workers=args.workers,
        top=args.top,
        compact_dir=args.compact_dir,
        output_path=args.out,
        persist=True,
        cache_path=args.cache_path,
        use_disk_cache=not args.no_disk_cache,
    )
    print(
        json.dumps(
            {
                "status": snapshot.get("status"),
                "scored_count": snapshot.get("scored_count"),
                "as_of": snapshot.get("as_of"),
                "cache_hits": snapshot.get("cache_hits"),
                "cache_misses": snapshot.get("cache_misses"),
                "workers": snapshot.get("workers"),
            }
        )
    )
    return 0 if snapshot.get("status") in {"ok", "empty"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
