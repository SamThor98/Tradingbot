#!/usr/bin/env python3
"""Idempotently seed discretionary calls from the catalyst journal CSV.

Does not invent scores, confidences, entry prices, or stop tiers.
Never writes the live CSV. Observation only.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[1]
if str(SKILL_DIR) not in sys.path:
    sys.path.insert(0, str(SKILL_DIR))

from core.discretionary_calls import DiscretionaryCallError, seed_from_journal  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Seed discretionary calls from the catalyst journal.")
    parser.add_argument("--csv", default=r"C:\TB_data\forward_ledger\inputs\catalyst_journal.csv")
    parser.add_argument("--calls", default=r"C:\TB_data\forward_ledger\discretionary_calls.jsonl")
    args = parser.parse_args()
    try:
        result = seed_from_journal(csv_path=Path(args.csv), calls_path=Path(args.calls))
    except DiscretionaryCallError as exc:
        print(json.dumps({"ok": False, "error": str(exc)}))
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
