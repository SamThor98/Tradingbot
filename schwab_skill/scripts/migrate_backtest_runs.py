#!/usr/bin/env python3
"""Sort scattered backtest files into strategies/<strategy>/<date>_<id>/ and the catalog.

Default is a dry run: it only prints what it would copy. Pass --apply to write.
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
from core.trading_os.migrate import migrate  # noqa: E402
from webapp.db import Base, SessionLocal, engine  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Migrate scattered backtests into the TradingBot OS catalog.")
    parser.add_argument("--apply", action="store_true", help="Write folders and database rows. Default is dry-run.")
    parser.add_argument("--scan-root", action="append", default=[], help="Extra folder to search (repeatable).")
    parser.add_argument("--skip-dashboard-db", action="store_true", help="Do not import dashboard backtest_runs.")
    args = parser.parse_args()

    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        result = migrate(
            db,
            skill_dir=SKILL_DIR,
            extra_roots=[Path(p) for p in args.scan_root],
            dry_run=not args.apply,
            include_dashboard_db=not args.skip_dashboard_db,
        )
    finally:
        db.close()
    print(json.dumps({k: result[k] for k in ("dry_run", "found", "written")}, indent=2))
    if result["dry_run"]:
        print("Dry run only. Re-run with --apply after you have read the planned list.")
        for item in result["planned"][:50]:
            print(f"  {item.get('kind')}: {item.get('path')} -> {item.get('strategy')} / {item.get('run_id')}")
        if len(result["planned"]) > 50:
            print(f"  ... {len(result['planned']) - 50} more")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
