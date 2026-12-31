#!/usr/bin/env python3
"""Manual Filing Intelligence runs. Research only."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
if str(SKILL) not in sys.path:
    sys.path.insert(0, str(SKILL))


def _llm_config_source(promoted: list[str]) -> str:
    """Report the winning credential's source, never any credential value."""
    from core.llm_endpoint import resolve_llm_endpoint

    endpoint = resolve_llm_endpoint()
    if not endpoint.api_key:
        return "unavailable"
    keys = (
        ("XAI_API_KEY", "MIROFISH_API_KEY")
        if endpoint.provider == "xai"
        else ("MIROFISH_API_KEY", "OPENAI_API_KEY", "OPENAI_KEY", "XAI_API_KEY")
    )
    for key in keys:
        if (os.environ.get(key) or "").strip():
            return "app_dotenv" if key in promoted else "process_env"
    return "unavailable"


def main() -> int:
    parser = argparse.ArgumentParser(description="Filing Intelligence CLI")
    sub = parser.add_subparsers(dest="cmd", required=True)
    backfill = sub.add_parser("backfill")
    backfill.add_argument("--tickers", required=True)
    backfill.add_argument("--days", type=int, default=400)
    backfill.add_argument("--no-llm", action="store_true")
    backfill.add_argument("--full", action="store_true")
    backfill.add_argument("--dry-run", action="store_true")
    backfill.add_argument("--db", default=None)
    run = sub.add_parser("run")
    run.add_argument("--job", required=True, choices=["ingest", "changes", "screen", "brief", "nightly"])
    run.add_argument("--as-of", default=None)
    run.add_argument("--dry-run", action="store_true")
    run.add_argument("--full", action="store_true")
    run.add_argument("--db", default=None)
    nightly = sub.add_parser("run-nightly")
    nightly.add_argument("--as-of", default=None)
    nightly.add_argument("--dry-run", action="store_true")
    nightly.add_argument("--no-llm", action="store_true")
    nightly.add_argument("--full", action="store_true")
    nightly.add_argument("--db", default=None)
    brief = sub.add_parser("brief")
    brief.add_argument("--dry-run", action="store_true")
    brief.add_argument("--send", action="store_true")
    brief.add_argument("--set-baseline", action="store_true")
    brief.add_argument("--as-of", default=None)
    brief.add_argument("--db", default=None)
    seed = sub.add_parser("seed-demo")
    seed.add_argument("--db", default=str(SKILL / "webapp" / "filing_intel_demo.db"))
    retry = sub.add_parser("retry-summaries", help="Recover stored fallback filing summaries")
    retry.add_argument("--dry-run", action="store_true", help="Preview without writing or calling a model")
    retry.add_argument("--db", default=None)
    doctor = sub.add_parser("doctor", help="Read-only configuration, database and summary health")
    doctor.add_argument("--db", default=None)
    args = parser.parse_args()

    # Match dashboard/scheduler bootstrap: app directory, not cwd; preserve
    # nonempty process overrides. Do not read the operator file on CLI import.
    from config import bootstrap_dotenv_into_environ

    promoted = bootstrap_dotenv_into_environ(SKILL)
    from core.filing_intel.jobs import run_brief, run_job, run_nightly, set_baseline
    from core.filing_intel.pipeline import seed_from_fixtures
    from core.filing_intel.store import make_session

    fixtures = SKILL / "tests" / "fixtures" / "filing_intel"
    db_url = f"sqlite:///{args.db}" if getattr(args, "db", None) else None
    if args.cmd == "doctor":
        from core.filing_intel.jobs import doctor_status

        result = doctor_status(skill_dir=SKILL, db_url=db_url)
        source = _llm_config_source(promoted)
        result["llm_config_source"] = source
        result["llm_secret_present"] = "no" if source == "unavailable" else "yes"
        print(json.dumps(result, indent=2, default=str))
        return 0 if result.get("status") in {"ok", "skipped"} else 1
    if args.cmd == "retry-summaries":
        result = run_job("retry-summaries", skill_dir=SKILL, dry_run=bool(args.dry_run), db_url=db_url)
        print(json.dumps(result, indent=2, default=str))
        return 0 if result.get("status") in {"ok", "skipped"} else 1
    if args.cmd == "seed-demo":
        session = make_session(f"sqlite:///{args.db}")
        result = seed_from_fixtures(session, fixtures, skill_dir=SKILL, as_of="2026-12-28")
        print(json.dumps(result, indent=2))
        return 0
    if args.cmd == "backfill":
        tickers = [t.strip().upper() for t in args.tickers.split(",") if t.strip()]
        if args.dry_run:
            result = run_job(
                "backfill",
                skill_dir=SKILL,
                dry_run=True,
                db_url=db_url,
                tickers=tickers,
                days=args.days,
            )
        else:
            ingest = run_job(
                "backfill",
                skill_dir=SKILL,
                dry_run=False,
                db_url=db_url,
                tickers=tickers,
                days=args.days,
                use_llm=not args.no_llm,
                full=bool(args.full),
            )
            changes = run_job(
                "changes",
                skill_dir=SKILL,
                dry_run=False,
                db_url=db_url,
                tickers=tickers,
                use_llm=not args.no_llm,
                full=bool(args.full),
            )
            screen = run_job(
                "screen",
                skill_dir=SKILL,
                dry_run=False,
                db_url=db_url,
                tickers=tickers,
            )
            result = {"status": ingest.get("status"), "ingest": ingest, "changes": changes, "screen": screen}
        result["tickers"] = tickers
        result["days"] = args.days
        print(json.dumps(result, indent=2, default=str))
        return (
            0
            if result.get("status") in {"ok", "skipped"} or result.get("ingest", {}).get("status") in {"ok", "skipped"}
            else 1
        )
    if args.cmd == "run-nightly":
        result = run_nightly(
            skill_dir=SKILL,
            dry_run=bool(args.dry_run),
            as_of=args.as_of,
            db_url=db_url,
            use_llm=not args.no_llm,
            full=bool(args.full),
        )
        print(json.dumps(result, indent=2, default=str))
        return 0 if result.get("status") in {"ok", "skipped"} else 1
    if args.cmd == "brief":
        if args.set_baseline:
            result = set_baseline(skill_dir=SKILL, db_url=db_url, as_of=args.as_of)
            print(json.dumps(result, indent=2, default=str))
            return 0 if result.get("status") == "ok" else 1
        send = bool(args.send) and not args.dry_run
        result = run_brief(
            skill_dir=SKILL,
            dry_run=not send,
            send=send,
            as_of=args.as_of,
            db_url=db_url,
        )
        print(json.dumps(result, indent=2, default=str))
        return 0 if result.get("status") in {"ok", "skipped"} else 1
    result = run_job(
        args.job,
        skill_dir=SKILL,
        dry_run=bool(args.dry_run),
        as_of=args.as_of,
        db_url=db_url,
        send=args.job == "brief",
        full=bool(getattr(args, "full", False)),
    )
    print(json.dumps(result, indent=2, default=str))
    return 0 if result.get("status") in {"ok", "skipped"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
