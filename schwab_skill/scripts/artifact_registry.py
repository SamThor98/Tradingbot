#!/usr/bin/env python3
"""Build, inspect, and revalidate the research artifact methodology registry.

    python scripts/artifact_registry.py build
    python scripts/artifact_registry.py show control_legacy_aug
    python scripts/artifact_registry.py revalidate control_legacy_aug
    python scripts/artifact_registry.py revalidate control_legacy_aug --execute

Originals are read only. Revalidation writes into a new directory under
validation_artifacts/omega2/revalidations/.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL_DIR))

from core import artifact_registry as registry_mod  # noqa: E402


def _summary(registry: dict) -> dict:
    keys = (
        "schema",
        "generated_at",
        "total",
        "counts_by_class",
        "counts_by_source",
        "off_podium_dashboard_books",
        "ranking_eligible",
        "promotion_consideration_eligible",
        "skipped",
    )
    return {k: registry.get(k) for k in keys}


def _build(root: Path, args: argparse.Namespace) -> dict:
    registry = registry_mod.build_registry(
        root,
        db_path=Path(args.db) if args.db else None,
        current_methodology_id=registry_mod.current_backtest_methodology_id(),
        include_dashboard=not args.skip_dashboard,
    )
    path = registry_mod.write_registry(registry, root, Path(args.registry) if args.registry else None)
    print(f"Wrote {path}")
    return registry


def _load(root: Path, args: argparse.Namespace) -> dict:
    registry = registry_mod.load_registry(root, Path(args.registry) if args.registry else None)
    if not registry:
        raise SystemExit("Registry not found. Run: python scripts/artifact_registry.py build")
    return registry


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", default=str(SKILL_DIR))
    parser.add_argument("--registry", default="", help="Registry path (default validation_artifacts/omega2).")
    parser.add_argument("--db", default="", help="Dashboard SQLite path (read only).")
    parser.add_argument("--skip-dashboard", action="store_true")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("build", help="Classify artifacts and write the sidecar registry.")
    sub.add_parser("summary", help="Print class counts.")
    show = sub.add_parser("show", help="Print one artifact entry.")
    show.add_argument("ref")
    listing = sub.add_parser("list", help="List artifacts.")
    listing.add_argument("--class", dest="cls", choices=registry_mod.CLASSES)
    listing.add_argument("--source")
    listing.add_argument("--limit", type=int, default=50)
    sub.add_parser("verify", help="Confirm every registered original still matches its hash.")
    reval = sub.add_parser("revalidate", help="Plan, or with --execute run, a stamped rerun.")
    reval.add_argument("ref", nargs="+", help="Content hash, location, or run_id.")
    reval.add_argument("--entry-fill", choices=("next_open", "same_close"), default="next_open")
    reval.add_argument("--universe-methodology", choices=("pit_membership", "fixed_watchlist"))
    reval.add_argument("--universe-preset")
    reval.add_argument("--price-source", choices=("default", "research_local"))
    reval.add_argument("--ticker-limit", type=int, default=0)
    reval.add_argument("--execute", action="store_true", help="Run the rerun. Default only prints the plan.")
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()

    if args.command == "build":
        print(json.dumps(_summary(_build(root, args)), indent=2))
        return 0
    registry = _load(root, args)
    if args.command == "summary":
        print(json.dumps(_summary(registry), indent=2))
        return 0
    if args.command == "show":
        print(json.dumps(registry_mod.find_artifact(registry, args.ref), indent=2))
        return 0
    if args.command == "list":
        rows = [
            a
            for a in registry["artifacts"].values()
            if (not args.cls or a["class"] == args.cls) and (not args.source or a["source"] == args.source)
        ]
        for a in rows[: args.limit]:
            print(f"{a['content_hash'][:12]}  {a['class']:<27} {a['locations'][0]}")
        print(f"{len(rows)} matching")
        return 0
    db_path = Path(args.db) if args.db else None
    if args.command == "verify":
        changed = [
            a["locations"][0]
            for a in registry["artifacts"].values()
            if not registry_mod.verify_original(root, a, db_path)
        ]
        print(json.dumps({"checked": len(registry["artifacts"]), "changed": changed}, indent=2))
        return 1 if changed else 0

    status = 0
    for ref in args.ref:
        try:
            entry = registry_mod.find_artifact(registry, ref)
            plan = registry_mod.plan_revalidation(
                root,
                entry,
                entry_fill=args.entry_fill,
                universe_methodology=args.universe_methodology,
                price_source=args.price_source,
                universe_preset=args.universe_preset,
                ticker_limit=args.ticker_limit,
                db_path=db_path,
            )
        except (LookupError, ValueError) as exc:
            print(f"{ref}: {exc}", file=sys.stderr)
            status = 2
            continue
        if not args.execute:
            print(json.dumps(plan, indent=2))
            continue
        manifest = registry_mod.execute_revalidation(root, entry, plan, db_path=db_path)
        print(json.dumps(manifest, indent=2))
        if manifest["status"] != "completed":
            status = 1
    if args.execute:
        _build(root, args)
    return status


if __name__ == "__main__":
    raise SystemExit(main())
