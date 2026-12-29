#!/usr/bin/env python3
"""Run the weekday weekly scan desk once. Does not place orders."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL_DIR))

from core.ops_automation import run_weekly_scan_desk  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-notify", action="store_true")
    args = parser.parse_args()
    result = run_weekly_scan_desk(SKILL_DIR, notify=not args.no_notify)
    print(json.dumps({k: v for k, v in result.items() if k != "artifact"}, default=str, indent=2))
    if result.get("skipped"):
        return 0
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
