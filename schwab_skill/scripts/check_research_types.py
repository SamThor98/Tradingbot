#!/usr/bin/env python3
"""Fail when a CIO or research module gains mypy errors.

``pyproject.toml`` type-checks the tests and a few webapp files, so the CIO and
research modules are not covered there. They still carry known errors. This
check stores the error count per file and fails when any file goes above it.

Run ``--update`` after fixing errors to lower the stored counts.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
BASELINE = SKILL_DIR / ".quality" / "mypy_research_baseline.json"

MODULE_GLOBS = (
    "core/decision_evidence.py",
    "core/decision_inbox.py",
    "core/driver_*.py",
    "core/filing_intel/*.py",
    "core/industry_total_return_evidence.py",
    "core/market_terrain.py",
    "core/prospective_*.py",
    "core/research_*.py",
    "core/valuation_workbook_sources.py",
    "webapp/routes/filing_intel.py",
    "webapp/routes/research*.py",
    "webapp/routes/tenant_research_desk.py",
)

_ERROR_LINE = re.compile(r"^(?P<path>.+?\.py):\d+(?::\d+)?: error: ")


def module_paths(root: Path = SKILL_DIR) -> list[str]:
    found: set[str] = set()
    for pattern in MODULE_GLOBS:
        matches = [path.relative_to(root).as_posix() for path in root.glob(pattern)]
        if not matches:
            raise SystemExit(f"FAIL: no files match {pattern}; update MODULE_GLOBS")
        found.update(matches)
    return sorted(found)


def count_errors(output: str) -> dict[str, int]:
    counts: Counter[str] = Counter()
    for line in output.splitlines():
        match = _ERROR_LINE.match(line)
        if match:
            counts[match["path"].replace("\\", "/")] += 1
    return dict(sorted(counts.items()))


def regressions(current: dict[str, int], allowed: dict[str, int]) -> list[str]:
    return [
        f"{path}: {count} errors, {allowed.get(path, 0)} allowed"
        for path, count in sorted(current.items())
        if count > allowed.get(path, 0)
    ]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--update", action="store_true", help="store the current counts as the new baseline")
    args = parser.parse_args(argv)

    paths = module_paths()
    proc = subprocess.run(
        [sys.executable, "-m", "mypy", *paths],
        cwd=str(SKILL_DIR),
        capture_output=True,
        text=True,
        check=False,
    )
    current = count_errors(proc.stdout)
    # mypy exits 1 for type errors and 2 when it could not run.
    if proc.returncode not in (0, 1) or (proc.returncode == 1 and not current):
        print(proc.stdout + proc.stderr)
        print("FAIL: mypy did not complete")
        return 2

    if args.update:
        BASELINE.write_text(json.dumps({"errors_by_file": current}, indent=2) + "\n", encoding="utf-8")
        print(f"Stored {sum(current.values())} known errors in {BASELINE.name}")
        return 0

    allowed: dict[str, int] = json.loads(BASELINE.read_text(encoding="utf-8"))["errors_by_file"]
    failed = regressions(current, allowed)
    print(
        f"research_types: files={len(paths)} current_errors={sum(current.values())} "
        f"baseline_errors={sum(allowed.values())}"
    )
    if failed:
        print(proc.stdout)
        print("FAIL: these files have more mypy errors than the baseline allows")
        for line in failed:
            print(f"  {line}")
        return 1
    if current != allowed:
        print("Some files improved. Run scripts/check_research_types.py --update to lock that in.")
    print("PASS: no file is above its baseline")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
