#!/usr/bin/env python3
"""Append matured discretionary-call outcomes. Never edits call rows."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[1]
if str(SKILL_DIR) not in sys.path:
    sys.path.insert(0, str(SKILL_DIR))

from core.discretionary_call_resolve import resolve_once  # noqa: E402
from core.discretionary_calls import sidecar_head  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Resolve discretionary call outcomes.")
    parser.add_argument("--calls", default=None)
    args = parser.parse_args()
    path = Path(args.calls) if args.calls else None
    result = resolve_once(path)
    result["head"] = sidecar_head(path)
    print(json.dumps(result, indent=2, default=str))
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
