from __future__ import annotations

import hashlib
import json
from pathlib import Path

BRIEF_PARENT = Path(r"D:/TradingBot_cio_operator_brief_combined_20261230")
BRIEF_FINAL = Path(r"D:/TradingBot_cio_operator_brief_mobile_final_20261230")
DENS_PARENT = Path(r"D:/TradingBot_cio_mobile_density_20261230")
DENS_FIXED = Path(r"D:/TradingBot_cio_mobile_density_fixed_20261230")
LEDGER = Path(r"D:/TradingBot/schwab_skill/signal_edge_ledger.json")
GATE = Path(r"D:/TradingBot/schwab_skill/phase1_progress_signal_gate.json")

RUNTIME = [
    "index.html",
    "preview.css",
    "preview.js",
    "preview_app.py",
    "researchOperatorNavigation.js",
    "researchOperatorNavigation.css",
    "operatorBrief.js",
    "operatorBrief.css",
    "operatorBriefContract.js",
    "company_recompute_memo.py",
    "semicap_history_route.py",
]


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def compare(parent: Path, child: Path, names: list[str]) -> dict:
    rows = {}
    for name in names:
        src = parent / name
        dst = child / name
        if not src.exists() or not dst.exists():
            rows[name] = {"present": False}
            continue
        rows[name] = {
            "parent": sha(src),
            "child": sha(dst),
            "bytes": dst.stat().st_size,
            "identical": sha(src) == sha(dst),
        }
    return rows


def main() -> None:
    brief_names = [n for n in RUNTIME if (BRIEF_PARENT / n).exists()]
    dens_names = [n for n in RUNTIME if (DENS_PARENT / n).exists()]
    brief = compare(BRIEF_PARENT, BRIEF_FINAL, brief_names)
    dens = compare(DENS_PARENT, DENS_FIXED, dens_names)
    for name, row in brief.items():
        if name == "preview.css":
            if row["identical"]:
                raise SystemExit("brief preview.css unexpectedly identical")
        elif not row.get("identical"):
            raise SystemExit(f"brief file changed: {name}")
    for name, row in dens.items():
        if name == "preview.css":
            if row["identical"]:
                raise SystemExit("density preview.css unexpectedly identical")
        elif not row.get("identical"):
            raise SystemExit(f"density file changed: {name}")
    parent_css = (BRIEF_PARENT / "preview.css").read_text(encoding="utf-8")
    child_css = (BRIEF_FINAL / "preview.css").read_text(encoding="utf-8")
    if not child_css.startswith(parent_css.rstrip() + "\n") and not child_css.startswith(parent_css):
        raise SystemExit("brief css prefix not preserved")
    manifest = {
        "brief_parent_release": sha(BRIEF_PARENT / "RELEASE_REPORT.md"),
        "brief_parent_release_bytes": (BRIEF_PARENT / "RELEASE_REPORT.md").stat().st_size,
        "density_candidate_release": sha(DENS_PARENT / "RELEASE_REPORT.md"),
        "ledger": sha(LEDGER),
        "gate": sha(GATE),
        "brief_final": brief,
        "density_fixed": dens,
        "brief_delta": sha(BRIEF_FINAL / "preview.mobile-density.delta.css"),
        "density_delta": sha(DENS_FIXED / "preview.mobile-density.delta.css"),
        "brief_report": sha(BRIEF_FINAL / "out" / "mobile_hold_fix" / "hold_fix_report.json"),
        "density_report": sha(DENS_FIXED / "out" / "mobile_hold_fix" / "hold_fix_report.json"),
        "brief_pixels": sha(BRIEF_FINAL / "out" / "mobile_hold_fix" / "pixel_fill_contrast.json"),
        "density_pixels": sha(DENS_FIXED / "out" / "mobile_hold_fix" / "pixel_fill_contrast.json"),
    }
    out = BRIEF_FINAL / "SOURCE_MANIFEST.json"
    out.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    (DENS_FIXED / "SOURCE_MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: manifest[k] for k in ("brief_parent_release", "ledger", "gate")}, indent=2))
    print("brief css", brief["preview.css"])
    print("density css", dens["preview.css"])
    print("manifest", sha(out), out.stat().st_size)


if __name__ == "__main__":
    main()
