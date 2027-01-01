"""Nightly research pass: log signals, resolve matured outcomes, anchor. Never trades."""

from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from anchor import anchor
from nightly_logger import LEDGER_PATH, log_once
from resolve_outcomes import resolve_once


def main() -> int:
    logged = log_once(LEDGER_PATH)
    resolved = resolve_once(LEDGER_PATH)
    anchored = anchor(LEDGER_PATH, push=True)
    print(json.dumps({"logger": logged, "resolver": resolved, "anchor": anchored}, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
