"""Refresh the local macro release snapshot from free public government pages.

This is the only command that downloads BEA GDP, BEA PCE, Fed G.17, BLS ECI and
BLS JOLTS releases. The dashboard reads the saved snapshot and never fetches.

    python scripts/refresh_macro_canonical.py
    python scripts/refresh_macro_canonical.py --source bea_gdp --source bea_pce
    python scripts/refresh_macro_canonical.py --import-brief path/to/MACRO_BRIEF_PUBLIC.json

The snapshot goes to TRADINGBOT_CIO_MACRO_CANONICAL_DIR, or to
data/cio_evidence/macro_canonical under the repo when that is not set.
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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Refresh the local macro release snapshot.")
    parser.add_argument("--source", action="append", choices=sorted(REFRESHERS), help="Refresh only this source.")
    parser.add_argument(
        "--import-brief", type=Path, metavar="FILE", help="Import the reviewed brief file. Downloads nothing."
    )
    args = parser.parse_args(argv)
    evidence_dir = macro_canonical_dir()
    if args.import_brief:
        results = {"macro_brief": import_pinned_brief(args.import_brief, evidence_dir)}
    else:
        results = refresh_macro_canonical(evidence_dir, source_ids=args.source)
    print(f"Snapshot: {evidence_dir}")
    for name, line in results.items():
        print(f"  {name}: {line}")
    return 1 if any(line.startswith("failed") for line in results.values()) else 0


if __name__ == "__main__":
    raise SystemExit(main())
