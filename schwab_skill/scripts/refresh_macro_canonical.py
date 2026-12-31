"""Refresh the local macro release snapshot from free public government pages.

This is the only command that downloads BEA GDP, BEA PCE, Fed G.17, BLS ECI and
BLS JOLTS releases. The dashboard reads the saved snapshot and never fetches.

    python scripts/refresh_macro_canonical.py
    python scripts/refresh_macro_canonical.py --source bea_gdp --source bea_pce
    python scripts/refresh_macro_canonical.py --force
    python scripts/refresh_macro_canonical.py --ttl-hours 12
    python scripts/refresh_macro_canonical.py --import-brief path/to/MACRO_BRIEF_PUBLIC.json
    python scripts/refresh_macro_canonical.py --import-brief

The snapshot goes to TRADINGBOT_CIO_MACRO_CANONICAL_DIR, or to
data/cio_evidence/macro_canonical under the repo when that is not set.
Re-runs inside the cache TTL reuse the saved snapshot unless --force is set.
A full refresh also installs the bundled reviewed public brief when the snapshot
has none. An existing brief is never replaced by a normal refresh.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[1]
if str(SKILL_DIR) not in sys.path:
    sys.path.insert(0, str(SKILL_DIR))

from core.macro_canonical_refresh import REFRESHERS, import_pinned_brief, refresh_macro_canonical
from core.research_macro_canonical import macro_canonical_dir

BUNDLED_BRIEF = SKILL_DIR / "core" / "macro_assets" / "MACRO_BRIEF_PUBLIC.json"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Refresh the local macro release snapshot.")
    parser.add_argument("--source", action="append", choices=sorted(REFRESHERS), help="Refresh only this source.")
    parser.add_argument("--force", action="store_true", help="Ignore the cache TTL and download again.")
    parser.add_argument(
        "--ttl-hours",
        type=float,
        default=None,
        help="Hours a saved snapshot stays fresh. Default: TRADINGBOT_CIO_MACRO_CANONICAL_CACHE_TTL_HOURS or 12.",
    )
    parser.add_argument(
        "--import-brief",
        type=Path,
        nargs="?",
        const=BUNDLED_BRIEF,
        metavar="FILE",
        help="Import the reviewed brief file (default: the bundled reviewed brief). Downloads nothing.",
    )
    args = parser.parse_args(argv)
    evidence_dir = macro_canonical_dir()
    if args.import_brief:
        results = {"macro_brief": import_pinned_brief(args.import_brief, evidence_dir)}
    else:
        results = refresh_macro_canonical(
            evidence_dir, source_ids=args.source, force=args.force, ttl_hours=args.ttl_hours
        )
        stored_brief = evidence_dir / BUNDLED_BRIEF.name
        if not args.source and not stored_brief.exists() and not stored_brief.is_symlink():
            results["macro_brief"] = import_pinned_brief(BUNDLED_BRIEF, evidence_dir)
    print(f"Snapshot: {evidence_dir}")
    for name, line in results.items():
        print(f"  {name}: {line}")
    return 1 if any(line.startswith("failed") for line in results.values()) else 0


if __name__ == "__main__":
    raise SystemExit(main())
