from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

FINAL = Path(r"D:/TradingBot_cio_operator_brief_mobile_final_20261230")
PARENT = Path(r"D:/TradingBot_cio_operator_brief_combined_20261230")
DENS = Path(r"D:/TradingBot_cio_mobile_density_20261230")
DENS_FIXED = Path(r"D:/TradingBot_cio_mobile_density_fixed_20261230")
LEDGER = Path(r"D:/TradingBot/schwab_skill/signal_edge_ledger.json")
GATE = Path(r"D:/TradingBot/schwab_skill/phase1_progress_signal_gate.json")


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    inherited = FINAL / "RELEASE_REPORT.md.sha256"
    backup = FINAL / "PARENT_BRIEF_COMBINED_RELEASE_REPORT.md.sha256"
    if not backup.exists():
        shutil.copy2(inherited, backup)
    report_hash = sha(FINAL / "RELEASE_REPORT.md")
    report_bytes = (FINAL / "RELEASE_REPORT.md").stat().st_size
    inherited.write_text(f"{report_hash}  RELEASE_REPORT.md\n", encoding="utf-8")

    manifest_path = FINAL / "SOURCE_MANIFEST.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    checks = []

    def expect(label: str, actual: str, claimed: str) -> None:
        ok = actual == claimed
        checks.append((label, ok, actual, claimed))
        if not ok:
            raise SystemExit(f"mismatch {label}: disk {actual} manifest {claimed}")

    expect("parent_release", sha(PARENT / "RELEASE_REPORT.md"), manifest["brief_parent_release"])
    if (PARENT / "RELEASE_REPORT.md").stat().st_size != manifest["brief_parent_release_bytes"]:
        raise SystemExit("parent release bytes mismatch")
    expect("density_candidate_release", sha(DENS / "RELEASE_REPORT.md"), manifest["density_candidate_release"])
    expect("ledger", sha(LEDGER), manifest["ledger"])
    expect("gate", sha(GATE), manifest["gate"])
    expect("brief_delta", sha(FINAL / "preview.mobile-density.delta.css"), manifest["brief_delta"])
    expect("density_delta", sha(DENS_FIXED / "preview.mobile-density.delta.css"), manifest["density_delta"])
    expect("brief_report", sha(FINAL / "out" / "mobile_hold_fix" / "hold_fix_report.json"), manifest["brief_report"])
    expect("density_report", sha(DENS_FIXED / "out" / "mobile_hold_fix" / "hold_fix_report.json"), manifest["density_report"])
    expect("brief_pixels", sha(FINAL / "out" / "mobile_hold_fix" / "pixel_fill_contrast.json"), manifest["brief_pixels"])
    expect("density_pixels", sha(DENS_FIXED / "out" / "mobile_hold_fix" / "pixel_fill_contrast.json"), manifest["density_pixels"])

    for name, row in manifest["brief_final"].items():
        expect(f"brief_parent.{name}", sha(PARENT / name), row["parent"])
        expect(f"brief_final.{name}", sha(FINAL / name), row["child"])
        if (FINAL / name).stat().st_size != row["bytes"]:
            raise SystemExit(f"bytes mismatch {name}")
        if (sha(PARENT / name) == sha(FINAL / name)) != row["identical"]:
            raise SystemExit(f"identical flag mismatch {name}")

    parent_sidecar = (PARENT / "RELEASE_REPORT.md.sha256").read_text(encoding="utf-8").strip()
    backup_text = backup.read_text(encoding="utf-8").strip()
    if parent_sidecar != backup_text:
        raise SystemExit("backup sidecar does not match parent sidecar")
    if not parent_sidecar.startswith(manifest["brief_parent_release"]):
        raise SystemExit("parent sidecar hash mismatch")

    manifest_hash = sha(manifest_path)
    (FINAL / "SOURCE_MANIFEST.json.sha256").write_text(
        f"{manifest_hash}  SOURCE_MANIFEST.json\n",
        encoding="utf-8",
    )

    print("report", report_hash, report_bytes)
    print("sidecar", inherited.read_text(encoding="utf-8").strip())
    print("backup", backup.name, backup_text)
    print("manifest", manifest_hash, manifest_path.stat().st_size)
    print("manifest_sidecar", (FINAL / "SOURCE_MANIFEST.json.sha256").read_text(encoding="utf-8").strip())
    print("parent_release", sha(PARENT / "RELEASE_REPORT.md"), (PARENT / "RELEASE_REPORT.md").stat().st_size)
    print("parent_css", sha(PARENT / "preview.css"))
    print("final_css", sha(FINAL / "preview.css"))
    print("checks", len(checks), "ok")


if __name__ == "__main__":
    main()
