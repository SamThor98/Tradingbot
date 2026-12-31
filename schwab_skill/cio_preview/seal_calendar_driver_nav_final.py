from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PARENT = Path(r"D:/TradingBot_cio_calendar_driver_final_20261230")
COUNT = Path(r"D:/TradingBot_cio_evidence_clock_combined_final_20261230")
LEDGER = Path(r"D:/TradingBot/schwab_skill/research/out/prospective/evidence_ledger.json")
EDGE = Path(r"D:/TradingBot/schwab_skill/signal_edge_ledger.json")
GATE = Path(r"D:/TradingBot/schwab_skill/phase1_progress_signal_gate.json")


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def git_diff(left: Path, right: Path) -> str:
    proc = subprocess.run(
        ["git", "diff", "--no-index", "--", str(left), str(right)],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    return proc.stdout


def main() -> None:
    patch = ROOT / "MERGE_PATCH.diff"
    patch.write_text(git_diff(PARENT / "preview.js", ROOT / "preview.js"), encoding="utf-8")
    runtime = {}
    for name in [
        "preview.js",
        "preview_app.py",
        "operatorBrief.js",
        "index.html",
        "preview.css",
        "researchOperatorNavigation.js",
        "researchEarningsCalendar.js",
        "researchEarningsCalendar.css",
        "driverStudies.js",
        "driver_coverage_gaps.py",
        "earnings_calendar.py",
        "earnings_calendar_route.py",
        "prospective_count_integrity.py",
        "researchSourceCoverage.js",
        "test_earnings_calendar.py",
    ]:
        runtime[name] = {
            "sha256": sha(ROOT / name),
            "bytes": (ROOT / name).stat().st_size,
            "parent": sha(PARENT / name),
            "identical_parent": sha(PARENT / name) == sha(ROOT / name),
        }
    manifest = {
        "sibling": "D:/TradingBot_cio_calendar_driver_nav_final_20261230",
        "status": "STAGED_ONLY",
        "rollback_count_final_release": sha(COUNT / "RELEASE_REPORT.md"),
        "rollback_count_final_bytes": (COUNT / "RELEASE_REPORT.md").stat().st_size,
        "rollback_count_final_manifest": sha(COUNT / "SOURCE_MANIFEST.json"),
        "parent_release": sha(PARENT / "RELEASE_REPORT.md"),
        "parent_bytes": (PARENT / "RELEASE_REPORT.md").stat().st_size,
        "parent_manifest": sha(PARENT / "SOURCE_MANIFEST.json"),
        "ledger": sha(LEDGER),
        "edge_ledger": sha(EDGE),
        "gate": sha(GATE),
        "runtime": runtime,
        "conflict_map": sha(ROOT / "PARENT_CONFLICT_MAP.md"),
        "merge_patch": sha(patch),
        "verify": sha(ROOT / "out" / "calendar_driver_nav_final" / "verify.json"),
        "smoke": sha(ROOT / "out" / "calendar_driver_nav_smoke" / "ui_report.json"),
        "historical_receipts": {
            "PARENT_CALENDAR_DRIVER_RELEASE_REPORT.md": sha(ROOT / "PARENT_CALENDAR_DRIVER_RELEASE_REPORT.md"),
            "PARENT_CALENDAR_DRIVER_SOURCE_MANIFEST.json": sha(ROOT / "PARENT_CALENDAR_DRIVER_SOURCE_MANIFEST.json"),
            "PARENT_COUNT_FINAL_RELEASE_REPORT.md": sha(ROOT / "PARENT_COUNT_FINAL_RELEASE_REPORT.md"),
            "PARENT_COUNT_FINAL_SOURCE_MANIFEST.json": sha(ROOT / "PARENT_COUNT_FINAL_SOURCE_MANIFEST.json"),
        },
    }
    if (ROOT / "RELEASE_REPORT.md").exists():
        manifest["release_report"] = sha(ROOT / "RELEASE_REPORT.md")
        manifest["release_report_bytes"] = (ROOT / "RELEASE_REPORT.md").stat().st_size
    man_path = ROOT / "SOURCE_MANIFEST.json"
    man_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    assert sha(PARENT / "RELEASE_REPORT.md") == "b8ca2aec98094e6f3e236403760a18a056b01055da9c90b0f374adab1f1b647d"
    assert sha(COUNT / "RELEASE_REPORT.md") == "6317f51b517117de0ec614cafbc87c3b7f0c12f10cb1f0dc7bb0be596b2de281"
    assert runtime["preview.js"]["identical_parent"] is False
    assert runtime["preview_app.py"]["identical_parent"] is True
    assert runtime["earnings_calendar.py"]["identical_parent"] is True
    assert runtime["driverStudies.js"]["identical_parent"] is True
    print("patch", sha(patch), patch.stat().st_size)
    print("manifest", sha(man_path), man_path.stat().st_size)
    print("preview", runtime["preview.js"])
    print("verify", manifest["verify"])
    print("smoke", manifest["smoke"])


if __name__ == "__main__":
    main()
