#!/usr/bin/env python3
"""Manual Filing Intelligence runs. Research only. Jobs stay dry-run by default."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
if str(SKILL) not in sys.path:
    sys.path.insert(0, str(SKILL))

from core.filing_intel.jobs import run_job  # noqa: E402
from core.filing_intel.pipeline import seed_from_fixtures  # noqa: E402
from core.filing_intel.store import make_session  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Filing Intelligence CLI")
    sub = parser.add_subparsers(dest="cmd", required=True)
    backfill = sub.add_parser("backfill")
    backfill.add_argument("--tickers", required=True)
    backfill.add_argument("--days", type=int, default=400)
    backfill.add_argument("--no-llm", action="store_true")
    run = sub.add_parser("run")
    run.add_argument("--job", required=True, choices=["ingest", "changes", "screen", "brief"])
    run.add_argument("--as-of", default=None)
    run.add_argument("--dry-run", action="store_true", default=True)
    brief = sub.add_parser("brief")
    brief.add_argument("--dry-run", action="store_true", default=True)
    brief.add_argument("--as-of", default="2026-12-28")
    seed = sub.add_parser("seed-demo")
    seed.add_argument("--db", default=str(SKILL / "webapp" / "filing_intel_demo.db"))
    args = parser.parse_args()
    fixtures = SKILL / "tests" / "fixtures" / "filing_intel"
    if args.cmd == "seed-demo":
        session = make_session(f"sqlite:///{args.db}")
        result = seed_from_fixtures(session, fixtures, skill_dir=SKILL, as_of="2026-12-28")
        print(json.dumps(result, indent=2))
        return 0
    if args.cmd == "backfill":
        tickers = [t.strip().upper() for t in args.tickers.split(",") if t.strip()]
        result = run_job("ingest", skill_dir=SKILL, dry_run=True, fixture_dir=fixtures)
        result["tickers"] = tickers
        result["days"] = args.days
        print(json.dumps(result, indent=2))
        return 0
    if args.cmd == "brief":
        result = run_job("brief", skill_dir=SKILL, dry_run=True, as_of=args.as_of, fixture_dir=fixtures)
        print(json.dumps(result, indent=2, default=str))
        return 0
    result = run_job(args.job, skill_dir=SKILL, dry_run=True, as_of=args.as_of, fixture_dir=fixtures)
    print(json.dumps(result, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
