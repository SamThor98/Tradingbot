from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACKEND = Path(r"D:/TradingBot_cio_earnings_calendar_backend_final_20261230")
UI = Path(r"D:/TradingBot_cio_earnings_calendar_ui_final_20261230")
DRIVER = Path(r"D:/TradingBot_cio_driver_coverage_expansion_20261230")
COUNT = Path(r"D:/TradingBot_cio_evidence_clock_combined_final_20261230")
LEDGER = Path(r"D:/TradingBot/schwab_skill/research/out/prospective/evidence_ledger.json")
EDGE = Path(r"D:/TradingBot/schwab_skill/signal_edge_ledger.json")
GATE = Path(r"D:/TradingBot/schwab_skill/phase1_progress_signal_gate.json")
PATCH_FILES = [
    "earnings_calendar.py",
    "test_earnings_calendar.py",
    "preview_app.py",
    "preview.js",
    "preview.css",
    "operatorBrief.js",
    "researchOperatorNavigation.js",
    "researchEarningsCalendar.js",
    "driverStudies.js",
    "driver_coverage_gaps.py",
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
    patch = ROOT / "MERGE_PATCH.diff"
    chunks = []
    empty = ROOT / "out" / "empty_patch_base"
    empty.write_text("", encoding="utf-8")
    for name in PATCH_FILES:
        left = BACKEND / name if (BACKEND / name).exists() else empty
        chunks.append(git_diff(left, ROOT / name))
    patch.write_text("".join(chunks), encoding="utf-8")
    runtime = {}
    for name in [
        *PATCH_FILES,
        "index.html",
        "researchEarningsCalendar.css",
        "researchSourceCoverage.js",
        "prospective_count_integrity.py",
        "earnings_calendar_route.py",
    ]:
        runtime[name] = {
            "sha256": sha(ROOT / name),
            "bytes": (ROOT / name).stat().st_size,
        }
    manifest = {
        "sibling": "D:/TradingBot_cio_calendar_driver_final_20261230",
        "status": "STAGED_ONLY",
        "rollback_count_final_release": sha(COUNT / "RELEASE_REPORT.md"),
        "rollback_count_final_bytes": (COUNT / "RELEASE_REPORT.md").stat().st_size,
        "rollback_count_final_manifest": sha(COUNT / "SOURCE_MANIFEST.json"),
        "backend_parent_release": sha(BACKEND / "RELEASE_REPORT.md"),
        "backend_parent_bytes": (BACKEND / "RELEASE_REPORT.md").stat().st_size,
        "backend_parent_manifest": sha(BACKEND / "SOURCE_MANIFEST.json"),
        "ui_parent_release": sha(UI / "RELEASE_REPORT.md"),
        "ui_parent_bytes": (UI / "RELEASE_REPORT.md").stat().st_size,
        "ui_parent_manifest": sha(UI / "SOURCE_MANIFEST.json"),
        "driver_parent_release": sha(DRIVER / "RELEASE_REPORT.md"),
        "driver_parent_bytes": (DRIVER / "RELEASE_REPORT.md").stat().st_size,
        "driver_parent_manifest": sha(DRIVER / "SOURCE_MANIFEST.json"),
        "ledger": sha(LEDGER),
        "edge_ledger": sha(EDGE),
        "gate": sha(GATE),
        "runtime": runtime,
        "conflict_map": sha(ROOT / "PARENT_CONFLICT_MAP.md"),
        "merge_patch": sha(patch),
        "verify": sha(ROOT / "out" / "calendar_driver_final" / "verify.json"),
        "smoke": sha(ROOT / "out" / "calendar_driver_smoke" / "ui_report.json"),
        "historical_receipts": {
            "PARENT_BACKEND_FINAL_RELEASE_REPORT.md": sha(ROOT / "PARENT_BACKEND_FINAL_RELEASE_REPORT.md"),
            "PARENT_BACKEND_FINAL_SOURCE_MANIFEST.json": sha(ROOT / "PARENT_BACKEND_FINAL_SOURCE_MANIFEST.json"),
            "PARENT_UI_FINAL_RELEASE_REPORT.md": sha(ROOT / "PARENT_UI_FINAL_RELEASE_REPORT.md"),
            "PARENT_UI_FINAL_SOURCE_MANIFEST.json": sha(ROOT / "PARENT_UI_FINAL_SOURCE_MANIFEST.json"),
            "PARENT_DRIVER_RELEASE_REPORT.md": sha(ROOT / "PARENT_DRIVER_RELEASE_REPORT.md"),
            "PARENT_DRIVER_SOURCE_MANIFEST.json": sha(ROOT / "PARENT_DRIVER_SOURCE_MANIFEST.json"),
            "PARENT_COUNT_FINAL_RELEASE_REPORT.md": sha(ROOT / "PARENT_COUNT_FINAL_RELEASE_REPORT.md"),
            "PARENT_COUNT_FINAL_SOURCE_MANIFEST.json": sha(ROOT / "PARENT_COUNT_FINAL_SOURCE_MANIFEST.json"),
            "DCOILWTICO": "1b4db0c0625f92c0de1962c032c6eb731e10eaf769d8448a936f136dbb9c77ff",
            "DGS10": "015e86dde480d11c47e969556da4707e626f0f81b47e75a96b80008bc17b6531",
            "DTWEXBGS": "ad8ee2432a4d5b1c81def1b571d2d7707114e5469ac6ec082214f98d9067fff1",
        },
    }
    if (ROOT / "RELEASE_REPORT.md").exists():
        manifest["release_report"] = sha(ROOT / "RELEASE_REPORT.md")
        manifest["release_report_bytes"] = (ROOT / "RELEASE_REPORT.md").stat().st_size
    man_path = ROOT / "SOURCE_MANIFEST.json"
    man_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    assert sha(BACKEND / "RELEASE_REPORT.md") == "7ad004dcab10a9f991fdfa4a676579cfa24aa91fe2c5cd23017e02875bda5973"
    assert sha(UI / "RELEASE_REPORT.md") == "c1abb60660b083925d360e412ec39cd9b2c35a4e0152b4a9a9238f470206e711"
    assert sha(DRIVER / "RELEASE_REPORT.md") == "044e6018d7d8f4765bc401e8ae144d51a40df8aa38cb3b6667a575c7076c1fa0"
    assert sha(COUNT / "RELEASE_REPORT.md") == "6317f51b517117de0ec614cafbc87c3b7f0c12f10cb1f0dc7bb0be596b2de281"
    print("patch", sha(patch), patch.stat().st_size)
    print("manifest", sha(man_path), man_path.stat().st_size)
    print("verify", manifest["verify"])
    print("smoke", manifest["smoke"])


if __name__ == "__main__":
    main()
