#!/usr/bin/env python3
"""Move runs that miss the bar into strategies/_purge. Default is dry-run.

Restore with --restore RUN_ID. Hard-delete expired purge folders with --expire --apply.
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
from core.trading_os.purge import expire_purged, purge_below_bar, restore  # noqa: E402
from webapp.db import Base, SessionLocal, engine  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Soft-delete TradingBot OS runs that miss the bar.")
    parser.add_argument("--apply", action="store_true", help="Actually move or delete. Default is dry-run.")
    parser.add_argument("--restore", metavar="RUN_ID", help="Move a purged run back into the library.")
    parser.add_argument("--expire", action="store_true", help="Hard-delete purged runs older than the retention window.")
    args = parser.parse_args()

    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        if args.restore:
            if not args.apply:
                print("Restore is a write. Re-run with --restore RUN_ID --apply.")
                return 2
            print(json.dumps(restore(db, args.restore, skill_dir=SKILL_DIR), indent=2, default=str))
            return 0
        if args.expire:
            result = expire_purged(db, dry_run=not args.apply)
        else:
            result = purge_below_bar(db, dry_run=not args.apply, skill_dir=SKILL_DIR)
    finally:
        db.close()
    print(json.dumps(result, indent=2, default=str))
    if result.get("dry_run"):
        print("Dry run only. Re-run with --apply when the list looks right.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
