"""Verify the forward-ledger hash chain. Exit 1 on any edit."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from ledger import verify_file

DEFAULT = Path(r"C:\TB_data\forward_ledger\ledger.jsonl")


def main() -> int:
    parser = argparse.ArgumentParser(description="Recompute the forward-ledger hash chain.")
    parser.add_argument("--ledger", default=str(DEFAULT))
    args = parser.parse_args()
    result = verify_file(Path(args.ledger))
    print(json.dumps(result, indent=2))
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
