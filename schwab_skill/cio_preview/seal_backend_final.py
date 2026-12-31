from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
COMBINED = Path(r"D:/TradingBot_cio_earnings_calendar_combined_20261230")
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
    patch.write_text(
        git_diff(COMBINED / "earnings_calendar.py", ROOT / "earnings_calendar.py")
        + git_diff(COMBINED / "test_earnings_calendar.py", ROOT / "test_earnings_calendar.py"),
        encoding="utf-8",
    )
    runtime = {}
    for name in [
        "earnings_calendar.py",
        "test_earnings_calendar.py",
        "earnings_calendar_route.py",
        "preview_app.py",
        "operatorBrief.js",
        "preview.js",
        "index.html",
        "researchOperatorNavigation.js",
        "researchEarningsCalendar.js",
        "researchEarningsCalendar.css",
        "researchSourceCoverage.js",
        "preview.css",
        "prospective_count_integrity.py",
    ]:
        runtime[name] = {
            "sha256": sha(ROOT / name),
            "bytes": (ROOT / name).stat().st_size,
            "combined": sha(COMBINED / name),
            "identical_combined": sha(COMBINED / name) == sha(ROOT / name),
        }
    manifest = {
        "sibling": "D:/TradingBot_cio_earnings_calendar_backend_final_20261230",
        "status": "STAGED_ONLY",
        "rollback_count_final_release": sha(COUNT / "RELEASE_REPORT.md"),
        "rollback_count_final_bytes": (COUNT / "RELEASE_REPORT.md").stat().st_size,
        "rollback_count_final_manifest": sha(COUNT / "SOURCE_MANIFEST.json"),
        "combined_parent_release": sha(COMBINED / "RELEASE_REPORT.md"),
        "combined_parent_bytes": (COMBINED / "RELEASE_REPORT.md").stat().st_size,
        "combined_parent_manifest": sha(COMBINED / "SOURCE_MANIFEST.json"),
        "ledger": sha(LEDGER),
        "edge_ledger": sha(EDGE),
        "gate": sha(GATE),
        "runtime": runtime,
        "conflict_map": sha(ROOT / "PARENT_CONFLICT_MAP.md"),
        "merge_patch": sha(patch),
        "verify": sha(ROOT / "out" / "backend_final" / "verify.json"),
        "historical_receipts": {
            "PARENT_CALENDAR_COMBINED_RELEASE_REPORT.md": sha(ROOT / "PARENT_CALENDAR_COMBINED_RELEASE_REPORT.md"),
            "PARENT_CALENDAR_COMBINED_SOURCE_MANIFEST.json": sha(ROOT / "PARENT_CALENDAR_COMBINED_SOURCE_MANIFEST.json"),
            "PARENT_COUNT_FINAL_RELEASE_REPORT.md": sha(ROOT / "PARENT_COUNT_FINAL_RELEASE_REPORT.md"),
            "PARENT_COUNT_FINAL_SOURCE_MANIFEST.json": sha(ROOT / "PARENT_COUNT_FINAL_SOURCE_MANIFEST.json"),
        },
    }
    if (ROOT / "RELEASE_REPORT.md").exists():
        manifest["release_report"] = sha(ROOT / "RELEASE_REPORT.md")
        manifest["release_report_bytes"] = (ROOT / "RELEASE_REPORT.md").stat().st_size
    man_path = ROOT / "SOURCE_MANIFEST.json"
    man_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    assert sha(COMBINED / "RELEASE_REPORT.md") == "8431d8a0667abda048dfb16d333c700b97c382e225005b08daf70e3471d1e20c"
    assert sha(COUNT / "RELEASE_REPORT.md") == "6317f51b517117de0ec614cafbc87c3b7f0c12f10cb1f0dc7bb0be596b2de281"
    assert sha(LEDGER) == "79169a8356043047cf41ec8bf787ab783754bb5cacdee68d3fdcaba9c0ef0780"
    assert runtime["preview_app.py"]["identical_combined"] is True
    assert runtime["researchEarningsCalendar.js"]["identical_combined"] is True
    print("patch", sha(patch), patch.stat().st_size)
    print("manifest", sha(man_path), man_path.stat().st_size)
    print("calendar", runtime["earnings_calendar.py"])
    print("test", runtime["test_earnings_calendar.py"])
    print("verify", manifest["verify"])


if __name__ == "__main__":
    main()
