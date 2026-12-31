from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FINAL = Path(r"D:/TradingBot_cio_evidence_clock_combined_final_20261230")
DATA = Path(r"D:/TradingBot_cio_earnings_calendar_data_20261230")
UI = Path(r"D:/TradingBot_cio_earnings_calendar_ui_20261230")
LABEL = Path(r"D:/TradingBot_cio_source_clock_label_final_20261230")
LEDGER = Path(r"D:/TradingBot/schwab_skill/research/out/prospective/evidence_ledger.json")
EDGE = Path(r"D:/TradingBot/schwab_skill/signal_edge_ledger.json")
GATE = Path(r"D:/TradingBot/schwab_skill/phase1_progress_signal_gate.json")

PATCH_FILES = [
    "earnings_calendar.py",
    "earnings_calendar_route.py",
    "test_earnings_calendar.py",
    "researchEarningsCalendar.js",
    "researchEarningsCalendar.css",
    "preview_app.py",
    "operatorBrief.js",
    "preview.js",
    "index.html",
    "researchOperatorNavigation.js",
]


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
    chunks = []
    for name in PATCH_FILES:
        left = FINAL / name
        right = ROOT / name
        if left.exists():
            chunks.append(git_diff(left, right))
        else:
            chunks.append(git_diff(Path("NUL"), right) if Path("NUL").exists() else right.read_text(encoding="utf-8"))
    patch = ROOT / "MERGE_PATCH.diff"
    patch.write_text("".join(chunks), encoding="utf-8")

    runtime = {}
    for name in [
        "index.html",
        "preview.css",
        "preview.js",
        "preview_app.py",
        "operatorBrief.js",
        "researchOperatorNavigation.js",
        "researchSourceCoverage.js",
        "researchEarningsCalendar.js",
        "researchEarningsCalendar.css",
        "prospective_count_integrity.py",
        "earnings_calendar.py",
        "earnings_calendar_route.py",
        "test_earnings_calendar.py",
    ]:
        runtime[name] = {
            "sha256": sha(ROOT / name),
            "bytes": (ROOT / name).stat().st_size,
            "final": sha(FINAL / name) if (FINAL / name).exists() else None,
            "identical_final": (FINAL / name).exists() and sha(FINAL / name) == sha(ROOT / name),
        }

    shots = {}
    for path in sorted((ROOT / "out" / "calendar_smoke").glob("*.png")):
        shots[path.name] = {"sha256": sha(path), "bytes": path.stat().st_size}

    manifest = {
        "sibling": "D:/TradingBot_cio_earnings_calendar_combined_20261230",
        "status": "STAGED_ONLY",
        "rollback_clock_label_release": sha(LABEL / "RELEASE_REPORT.md"),
        "rollback_clock_label_bytes": (LABEL / "RELEASE_REPORT.md").stat().st_size,
        "rollback_clock_label_manifest": sha(LABEL / "SOURCE_MANIFEST.json"),
        "final_count_release": sha(FINAL / "RELEASE_REPORT.md"),
        "final_count_bytes": (FINAL / "RELEASE_REPORT.md").stat().st_size,
        "final_count_manifest": sha(FINAL / "SOURCE_MANIFEST.json"),
        "calendar_data_release": sha(DATA / "RELEASE_REPORT.md"),
        "calendar_data_manifest": sha(DATA / "SOURCE_MANIFEST.json"),
        "calendar_ui_release": sha(UI / "RELEASE_REPORT.md"),
        "calendar_ui_manifest": sha(UI / "SOURCE_MANIFEST.json"),
        "data_parent_adapter": sha(DATA / "earnings_calendar.py"),
        "hold_fixed_calendar": sha(ROOT / "earnings_calendar.py"),
        "count_adapter": sha(ROOT / "prospective_count_integrity.py"),
        "ledger": sha(LEDGER),
        "edge_ledger": sha(EDGE),
        "gate": sha(GATE),
        "runtime": runtime,
        "conflict_map": sha(ROOT / "PARENT_CONFLICT_MAP.md"),
        "merge_patch": sha(patch),
        "verify": sha(ROOT / "out" / "calendar_merge" / "verify.json"),
        "ui_report": sha(ROOT / "out" / "calendar_smoke" / "ui_report.json"),
        "shots": shots,
        "historical_receipts": {
            "PARENT_COUNT_FINAL_RELEASE_REPORT.md": sha(ROOT / "PARENT_COUNT_FINAL_RELEASE_REPORT.md"),
            "PARENT_COUNT_FINAL_SOURCE_MANIFEST.json": sha(ROOT / "PARENT_COUNT_FINAL_SOURCE_MANIFEST.json"),
            "PARENT_CALENDAR_DATA_RELEASE_REPORT.md": sha(ROOT / "PARENT_CALENDAR_DATA_RELEASE_REPORT.md"),
            "PARENT_CALENDAR_DATA_SOURCE_MANIFEST.json": sha(ROOT / "PARENT_CALENDAR_DATA_SOURCE_MANIFEST.json"),
            "PARENT_CALENDAR_UI_RELEASE_REPORT.md": sha(ROOT / "PARENT_CALENDAR_UI_RELEASE_REPORT.md"),
            "PARENT_CALENDAR_UI_SOURCE_MANIFEST.json": sha(ROOT / "PARENT_CALENDAR_UI_SOURCE_MANIFEST.json"),
            "PARENT_CLOCK_LABEL_RELEASE_REPORT.md": sha(ROOT / "PARENT_CLOCK_LABEL_RELEASE_REPORT.md"),
            "PARENT_CLOCK_LABEL_SOURCE_MANIFEST.json": sha(ROOT / "PARENT_CLOCK_LABEL_SOURCE_MANIFEST.json"),
        },
    }
    if (ROOT / "RELEASE_REPORT.md").exists():
        manifest["release_report"] = sha(ROOT / "RELEASE_REPORT.md")
        manifest["release_report_bytes"] = (ROOT / "RELEASE_REPORT.md").stat().st_size
    man_path = ROOT / "SOURCE_MANIFEST.json"
    man_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    assert sha(FINAL / "RELEASE_REPORT.md") == "6317f51b517117de0ec614cafbc87c3b7f0c12f10cb1f0dc7bb0be596b2de281"
    assert sha(DATA / "RELEASE_REPORT.md") == "7d23ce4347889d8ae4b8be9b80cff5f372770cbb2d99043c19b871c96c2b975b"
    assert sha(UI / "RELEASE_REPORT.md") == "0202c34bb8e4bc8e2014e318f99b4e3d3b2e1a2268cde88c7b97b565de770ec7"
    assert sha(LABEL / "RELEASE_REPORT.md") == "eb8b1d84eb34487588d11b48fd2a80ca45778954d6d7beb17aea918a9efa42a9"
    assert sha(DATA / "earnings_calendar.py") == "9fde5ff635805d357756e6e4841fac09068f7ff9bcb8f1ce242510831b5b3701"
    assert sha(ROOT / "researchEarningsCalendar.js") == "38041bf5c86929bf1358e11930af9b0087ef5f9efc62c3ef138bd78cdaf3c345"
    assert sha(ROOT / "prospective_count_integrity.py") == "dfffea0eeddca98aa2d0b156c42226238988bd9e9b35fb85cc0f455b4f45ff9f"
    assert sha(ROOT / "researchSourceCoverage.js") == "b533296c1730db1147dd0fbf3de440eab258d96a385141ff37eef548f5224aad"
    assert sha(LEDGER) == "79169a8356043047cf41ec8bf787ab783754bb5cacdee68d3fdcaba9c0ef0780"
    print("patch", sha(patch), patch.stat().st_size)
    print("manifest", sha(man_path), man_path.stat().st_size)
    print("calendar", runtime["earnings_calendar.py"])
    print("app", runtime["preview_app.py"])
    print("brief", runtime["operatorBrief.js"])
    print("verify", manifest["verify"])
    print("ui", manifest["ui_report"])


if __name__ == "__main__":
    main()
