from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MOBILE = Path(r"D:/TradingBot_cio_operator_brief_mobile_final_20261230")
CLOCK = Path(r"D:/TradingBot_cio_source_session_clock_final_20261230")
COUNT = Path(r"D:/TradingBot_cio_prospective_count_integrity_20261230")
LEDGER = Path(r"D:/TradingBot/schwab_skill/research/out/prospective/evidence_ledger.json")
EDGE = Path(r"D:/TradingBot/schwab_skill/signal_edge_ledger.json")
GATE = Path(r"D:/TradingBot/schwab_skill/phase1_progress_signal_gate.json")
REPO_ROUTE = Path(r"D:/TradingBot/schwab_skill/webapp/routes/research_desk.py")

PATCH_FILES = [
    "preview.css",
    "preview_app.py",
    "operatorBrief.js",
    "researchSourceCoverage.js",
    "nyse_session_clock.py",
    "research_source_coverage_session.py",
    "official_nyse_calendar_2026_2027.json",
    "prospective_count_integrity.py",
    "researchEvidenceAuditCards.js",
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


def new_file_diff(path: Path, name: str) -> str:
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    body = "".join("+" + line + "\n" for line in lines)
    return (
        f"diff --git a/{name} b/{name}\n"
        f"new file mode 100644\n"
        f"--- /dev/null\n"
        f"+++ b/{name}\n"
        f"@@ -0,0 +1,{len(lines)} @@\n"
        f"{body}"
    )


def main() -> None:
    chunks = []
    for name in PATCH_FILES:
        child = ROOT / name
        parent = MOBILE / name
        if parent.exists():
            chunks.append(git_diff(parent, child))
        else:
            chunks.append(new_file_diff(child, name))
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
        "nyse_session_clock.py",
        "research_source_coverage_session.py",
        "official_nyse_calendar_2026_2027.json",
        "company_recompute_memo.py",
        "semicap_history_route.py",
    ]:
        row = {
            "sha256": sha(ROOT / name),
            "bytes": (ROOT / name).stat().st_size,
        }
        if (CLOCK / name).exists():
            row["clock"] = sha(CLOCK / name)
            row["identical_clock"] = row["clock"] == row["sha256"]
        if (COUNT / name).exists():
            row["count"] = sha(COUNT / name)
            row["identical_count"] = row["count"] == row["sha256"]
        if (MOBILE / name).exists():
            row["mobile"] = sha(MOBILE / name)
            row["identical_mobile"] = row["mobile"] == row["sha256"]
        runtime[name] = row

    shots = {}
    smoke = ROOT / "out" / "combined_smoke"
    for path in sorted(smoke.glob("*.png")):
        shots[path.name] = {"sha256": sha(path), "bytes": path.stat().st_size}

    manifest = {
        "sibling": "D:/TradingBot_cio_evidence_clock_combined_20261230",
        "status": "STAGED_ONLY",
        "rollback_mobile_final_release": sha(MOBILE / "RELEASE_REPORT.md"),
        "rollback_mobile_final_bytes": (MOBILE / "RELEASE_REPORT.md").stat().st_size,
        "clock_final_release": sha(CLOCK / "RELEASE_REPORT.md"),
        "clock_final_release_bytes": (CLOCK / "RELEASE_REPORT.md").stat().st_size,
        "clock_final_manifest": sha(CLOCK / "SOURCE_MANIFEST.json"),
        "clock_final_manifest_bytes": (CLOCK / "SOURCE_MANIFEST.json").stat().st_size,
        "count_integrity_release": sha(COUNT / "RELEASE_REPORT.md"),
        "count_integrity_release_bytes": (COUNT / "RELEASE_REPORT.md").stat().st_size,
        "count_integrity_manifest": sha(COUNT / "SOURCE_MANIFEST.json"),
        "count_integrity_manifest_bytes": (COUNT / "SOURCE_MANIFEST.json").stat().st_size,
        "ledger": sha(LEDGER),
        "edge_ledger": sha(EDGE),
        "gate": sha(GATE),
        "runtime": runtime,
        "conflict_map": sha(ROOT / "PARENT_CONFLICT_MAP.md"),
        "release_report": sha(ROOT / "RELEASE_REPORT.md"),
        "release_report_bytes": (ROOT / "RELEASE_REPORT.md").stat().st_size,
        "merge_patch": sha(patch),
        "verify": sha(ROOT / "out" / "combined_merge" / "verify.json"),
        "ui_report": sha(ROOT / "out" / "combined_smoke" / "ui_report.json"),
        "shots": shots,
        "historical_receipts": {
            "PARENT_CLOCK_FINAL_RELEASE_REPORT.md": sha(ROOT / "PARENT_CLOCK_FINAL_RELEASE_REPORT.md"),
            "PARENT_CLOCK_FINAL_SOURCE_MANIFEST.json": sha(ROOT / "PARENT_CLOCK_FINAL_SOURCE_MANIFEST.json"),
            "PARENT_COUNT_INTEGRITY_RELEASE_REPORT.md": sha(ROOT / "PARENT_COUNT_INTEGRITY_RELEASE_REPORT.md"),
            "PARENT_COUNT_INTEGRITY_SOURCE_MANIFEST.json": sha(ROOT / "PARENT_COUNT_INTEGRITY_SOURCE_MANIFEST.json"),
            "PARENT_MOBILE_FINAL_RELEASE_REPORT.md.sha256": (ROOT / "PARENT_MOBILE_FINAL_RELEASE_REPORT.md.sha256").read_text(encoding="utf-8").strip(),
        },
    }
    man_path = ROOT / "SOURCE_MANIFEST.json"
    man_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    assert sha(CLOCK / "RELEASE_REPORT.md") == "5f627e36e95368df241123b5c87efab65de2d2b5bcff58a0853203f4906dd3c0"
    assert sha(COUNT / "RELEASE_REPORT.md") == "65095f77abb8ba3fab4452a93949bb096188672be122f3b945655af2240191ac"
    assert sha(MOBILE / "RELEASE_REPORT.md") == "f4790e3fa9101771edff55f98d59ca1cfaf85a5668514c4dcac7c8c7b4bfb636"
    assert sha(LEDGER) == "79169a8356043047cf41ec8bf787ab783754bb5cacdee68d3fdcaba9c0ef0780"
    assert 'cleaned["n_legacy_snapshots"] = cleaned.get("n_consensus_snapshots")' in REPO_ROUTE.read_text(encoding="utf-8")
    print("patch", sha(patch), patch.stat().st_size)
    print("manifest", sha(man_path), man_path.stat().st_size)
    print("preview_app", runtime["preview_app.py"])
    print("operatorBrief", runtime["operatorBrief.js"])


if __name__ == "__main__":
    main()
