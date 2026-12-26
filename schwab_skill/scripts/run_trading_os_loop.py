#!/usr/bin/env python3
"""Run the TradingBot OS research loop. Does not place orders.

Start:  python scripts/run_trading_os_loop.py
Smoke:  python scripts/run_trading_os_loop.py --smoke --once
Stop:   python scripts/run_trading_os_loop.py --stop
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[1]
if str(SKILL_DIR) not in sys.path:
    sys.path.insert(0, str(SKILL_DIR))

from config import bootstrap_dotenv_into_environ  # noqa: E402

bootstrap_dotenv_into_environ()

import webapp.models  # noqa: E402, F401
from core.trading_os.local_db import SessionLocal, ensure_os_schema  # noqa: E402
from core.trading_os.loop import request_stop, run_loop  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="TradingBot OS autonomous research loop.")
    parser.add_argument("--smoke", action="store_true", help="Use synthetic bars. No market-data calls.")
    parser.add_argument("--once", action="store_true", help="Run one queued job and exit.")
    parser.add_argument("--max-jobs", type=int, default=None)
    parser.add_argument("--stop", action="store_true", help="Ask a running loop to stop after the current job.")
    args = parser.parse_args()

    if args.stop:
        path = request_stop(SKILL_DIR)
        print(f"Stop requested: {path}")
        return 0

    ensure_os_schema()
    result = run_loop(
        SessionLocal,
        skill_dir=SKILL_DIR,
        smoke=args.smoke,
        once=args.once,
        max_jobs=args.max_jobs,
    )
    print(json.dumps(result, indent=2))
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
