from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
COMBINED = Path(r"D:/TradingBot_cio_evidence_clock_combined_20261230")
LABEL = Path(r"D:/TradingBot_cio_source_clock_label_final_20261230")
COUNT = Path(r"D:/TradingBot_cio_prospective_count_integrity_final_20261230")
LEDGER = Path(r"D:/TradingBot/schwab_skill/research/out/prospective/evidence_ledger.json")
EDGE = Path(r"D:/TradingBot/schwab_skill/signal_edge_ledger.json")
GATE = Path(r"D:/TradingBot/schwab_skill/phase1_progress_signal_gate.json")

PATCH_FILES = [
    "researchSourceCoverage.js",
    "prospective_count_integrity.py",
    "test_prospective_count_integrity.py",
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
    chunks = [git_diff(COMBINED / name, ROOT / name) for name in PATCH_FILES]
    patch = ROOT / "MERGE_PATCH.diff"
    patch.write_text("".join(chunks), encoding="utf-8")

    runtime = {}
    for name in [
        "index.html",
        "preview.css",
        "preview.js",
        "preview_app.py",
        "operatorBrief.js",
        "researchSourceCoverage.js",
        "researchEvidenceAuditCards.js",
        "prospective_count_integrity.py",
        "test_prospective_count_integrity.py",
        "nyse_session_clock.py",
        "research_source_coverage_session.py",
        "official_nyse_calendar_2026_2027.json",
    ]:
        runtime[name] = {
            "sha256": sha(ROOT / name),
            "bytes": (ROOT / name).stat().st_size,
            "combined": sha(COMBINED / name) if (COMBINED / name).exists() else None,
            "identical_combined": (COMBINED / name).exists() and sha(COMBINED / name) == sha(ROOT / name),
        }

    shots = {}
    for path in sorted((ROOT / "out" / "combined_smoke").glob("*.png")):
        shots[path.name] = {"sha256": sha(path), "bytes": path.stat().st_size}

    manifest = {
        "sibling": "D:/TradingBot_cio_evidence_clock_combined_final_20261230",
        "status": "STAGED_ONLY",
        "rollback_clock_label_release": sha(LABEL / "RELEASE_REPORT.md"),
        "rollback_clock_label_bytes": (LABEL / "RELEASE_REPORT.md").stat().st_size,
        "rollback_clock_label_manifest": sha(LABEL / "SOURCE_MANIFEST.json"),
        "combined_parent_release": sha(COMBINED / "RELEASE_REPORT.md"),
        "combined_parent_bytes": (COMBINED / "RELEASE_REPORT.md").stat().st_size,
        "combined_parent_manifest": sha(COMBINED / "SOURCE_MANIFEST.json"),
        "count_final_release": sha(COUNT / "RELEASE_REPORT.md"),
        "count_final_manifest": sha(COUNT / "SOURCE_MANIFEST.json"),
        "pending_adapter": sha(COUNT / "prospective_count_integrity.py"),
        "hold_fixed_adapter": sha(ROOT / "prospective_count_integrity.py"),
        "ledger": sha(LEDGER),
        "edge_ledger": sha(EDGE),
        "gate": sha(GATE),
        "runtime": runtime,
        "conflict_map": sha(ROOT / "PARENT_CONFLICT_MAP.md"),
        "merge_patch": sha(patch),
        "verify": sha(ROOT / "out" / "combined_merge" / "verify.json"),
        "ui_report": sha(ROOT / "out" / "combined_smoke" / "ui_report.json"),
        "shots": shots,
        "historical_receipts": {
            "PARENT_COMBINED_RELEASE_REPORT.md": sha(ROOT / "PARENT_COMBINED_RELEASE_REPORT.md"),
            "PARENT_COMBINED_SOURCE_MANIFEST.json": sha(ROOT / "PARENT_COMBINED_SOURCE_MANIFEST.json"),
            "PARENT_CLOCK_LABEL_RELEASE_REPORT.md": sha(ROOT / "PARENT_CLOCK_LABEL_RELEASE_REPORT.md"),
            "PARENT_CLOCK_LABEL_SOURCE_MANIFEST.json": sha(ROOT / "PARENT_CLOCK_LABEL_SOURCE_MANIFEST.json"),
            "PARENT_COUNT_FINAL_RELEASE_REPORT.md": sha(ROOT / "PARENT_COUNT_FINAL_RELEASE_REPORT.md"),
            "PARENT_COUNT_FINAL_SOURCE_MANIFEST.json": sha(ROOT / "PARENT_COUNT_FINAL_SOURCE_MANIFEST.json"),
        },
    }
    if (ROOT / "RELEASE_REPORT.md").exists():
        manifest["release_report"] = sha(ROOT / "RELEASE_REPORT.md")
        manifest["release_report_bytes"] = (ROOT / "RELEASE_REPORT.md").stat().st_size
    man_path = ROOT / "SOURCE_MANIFEST.json"
    man_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    assert sha(COMBINED / "RELEASE_REPORT.md") == "f500c6ba922b8ebaa5d5cc6f6c91653d32fc3bbaeb007513f0fbe0e3ad4d8d3e"
    assert sha(LABEL / "RELEASE_REPORT.md") == "eb8b1d84eb34487588d11b48fd2a80ca45778954d6d7beb17aea918a9efa42a9"
    assert sha(COUNT / "RELEASE_REPORT.md") == "49fdbd1f1a6afa3e77539d57e558662974f2cc022ff3f8693536f0b84a51cd94"
    assert sha(COUNT / "prospective_count_integrity.py") == "d486cf032496f5f74db8c5e3a6d0e0965056f93ef3019ab56da32c8b6505ceee"
    assert sha(LABEL / "researchSourceCoverage.js") == "b533296c1730db1147dd0fbf3de440eab258d96a385141ff37eef548f5224aad"
    assert sha(ROOT / "preview_app.py") == "75f33357c4a4d2120bad87615cbfb65bf7c79388ee5fc2e503ebd8dd67014de9"
    assert sha(ROOT / "operatorBrief.js") == "6eb46b1da7b3b2d23604191f579162e18d47ac033889216eb59668b78202cee5"
    assert sha(LEDGER) == "79169a8356043047cf41ec8bf787ab783754bb5cacdee68d3fdcaba9c0ef0780"
    print("patch", sha(patch), patch.stat().st_size)
    print("manifest", sha(man_path), man_path.stat().st_size)
    print("adapter", runtime["prospective_count_integrity.py"])
    print("js", runtime["researchSourceCoverage.js"])
    print("test", runtime["test_prospective_count_integrity.py"])
    print("verify", manifest["verify"])
    print("ui", manifest["ui_report"])


if __name__ == "__main__":
    main()
