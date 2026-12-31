"""Seal the joint-26 final candidate. No activation."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PARENT = Path(r"D:/TradingBot_cio_registry23_nav_combined_20261230")
STAGED = Path(r"D:/TradingBot_cio_registry26_joint_candidate_20261230")


def sha(path: Path) -> dict[str, int | str]:
    data = path.read_bytes()
    return {"sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}


RUNTIME = [
    "preview.js",
    "preview_app.py",
    "index.html",
    "preview.css",
    "launch_preview.py",
    "researchSourceRegistry.js",
    "sourceRegistryCanonical.js",
    "source_registry_route.py",
    "source_registry_static.py",
    "out/source_registry.json",
    "researchBeaGdp.mjs",
    "researchEci.mjs",
    "researchG19.mjs",
    "REGISTRY26_JOINT_ASGI.json",
    "out/registry26_joint_ui_aggregate.json",
    "out/registry26_joint_ui_shards.json",
    "out/registry26_joint_ui_w0/ui_report.json",
    "out/registry26_joint_ui_w1/ui_report.json",
    "out/registry26_joint_ui_w2/ui_report.json",
]


def main() -> None:
    if sha(STAGED / "RELEASE_REPORT.md") != {
        "sha256": "13cb2a913ccf2d3db1d3be7d4d322c6f72dbe5262e765c0aa25f6fd21770b1b0",
        "bytes": 4761,
    }:
        raise SystemExit("staged seal drifted")
    if sha(PARENT / "preview.js") != {
        "sha256": "ad4e3f8b4afd8593e4702fbe2995d3f5d832b33d85e96bb6c3ec59ab806dab7a",
        "bytes": 215351,
    }:
        raise SystemExit("parent JS drifted")
    pins = {rel: sha(ROOT / rel) for rel in RUNTIME}
    asgi = json.loads((ROOT / "REGISTRY26_JOINT_ASGI.json").read_text(encoding="utf-8"))
    shards = json.loads((ROOT / "out" / "registry26_joint_ui_shards.json").read_text(encoding="utf-8"))
    aggregate = json.loads((ROOT / "out" / "registry26_joint_ui_aggregate.json").read_text(encoding="utf-8"))
    report = f"""# Isolated registry26 joint final candidate

Date: 2026-12-30. Status: **HOLD FOR INDEPENDENT REVIEW**. No activation. Root only.

Sibling: `D:/TradingBot_cio_registry26_joint_final_20261230`.

Staged source preserved: `D:/TradingBot_cio_registry26_joint_candidate_20261230` report `13cb2a913ccf2d3db1d3be7d4d322c6f72dbe5262e765c0aa25f6fd21770b1b0` / 4761 manifest `4c079a311ca0f83fc2c758f33da3fd5b76e4cba997c60c83fe7d8b1f313d2a8e` / 5565.

Final parent: `D:/TradingBot_cio_registry23_nav_combined_20261230` report `2300e80216120c2a75c68e051f6dab21d1d9138c84403965f47af8e8b2474ccf` / 5502 manifest `f1bee17abc72f110699797d63886e53d3fbdc4518e1cab3383037b1399a3dbd6` / 13245. JS `ad4e3f8b4afd8593e4702fbe2995d3f5d832b33d85e96bb6c3ec59ab806dab7a` / 215351. Backend `c144ea5c9bd6bd5b273e5b31a80100a6372166cde1450a48c58e4c426b71d8cf` / 57831. Three-way stale-focus delta equals that parent.

## Metadata

Only verified current23 status changed: `current23_deployment_verified` true. `activation_approved` false. `promotion` false. `present_on_deployed_parent` false. All 23 prior descriptors and catalog16 preserved.

## Runtime

- `preview.js` `{pins['preview.js']['sha256']}` / {pins['preview.js']['bytes']}
- `preview_app.py` `{pins['preview_app.py']['sha256']}` / {pins['preview_app.py']['bytes']}
- registry `{pins['out/source_registry.json']['sha256']}` / {pins['out/source_registry.json']['bytes']} digest `{asgi['registry_digest']}`

Final-sibling JS repairs after the first failed shard run: ECI remount restores host focus instead of the inner source link; G19 ready/load needle uses the displayed `5,224.4`. Backend pins unchanged from the independently approved staged assets.

## ASGI

Direct ASGI, no live bind. 55 unchanged prior semantic matches, intended registry expansion, previous 61 except that expansion, plus 3 exact routes. {asgi['prior_and_new_negative_checks']} negatives, {asgi['registry_negative_checks']} registry guards, {asgi['security_guards']} bounded pins.

## Browser

Three Chromium shards, unique ephemeral ports/profiles/out. Wall `{shards['elapsed_sec']}` s. Each shard process exit 0, fatal absent, zero errors. Aggregate requires the exact canonical source-ID × six variant set, all 150 noncatalog returns matching the exact source ID, focus/load, exact raw screenshot filename set plus sha256/bytes pins ({len(aggregate['screenshot_pins'])} files), and global stale/overlay/tamper. Catalog stays Sources. Catalog hostInView remained false; catalog offscreen visibility is not claimed.

Ports: {aggregate['ports']}

## Ledger / gate

- `signal_edge_ledger.json` `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`; plugin LIVE `regime_v2_only`
- `phase1_progress_signal_gate.json` `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f`; control_legacy PF mean 1.089 / worst era 0.903

No live 8182/8183 calls, restart, or activation by this wave. No production, repo, git, `.env`, Schwab, orders, or spend.
"""
    (ROOT / "RELEASE_REPORT.md").write_text(report, encoding="utf-8")
    files = {rel: sha(ROOT / rel) for rel in RUNTIME + ["RELEASE_REPORT.md"]}
    manifest = {
        "schema": "registry26_joint_final_manifest_v1",
        "status": "HOLD_FOR_INDEPENDENT_REVIEW",
        "activation_approved": False,
        "files": files,
        "parent": {
            "report": sha(PARENT / "REGISTRY23_NAV_COMBINED.md"),
            "manifest": sha(PARENT / "REGISTRY23_NAV_COMBINED_MANIFEST.json"),
            "preview_js": sha(PARENT / "preview.js"),
            "preview_app.py": sha(PARENT / "preview_app.py"),
        },
        "staged": {
            "report": sha(STAGED / "RELEASE_REPORT.md"),
            "manifest": sha(STAGED / "SOURCE_MANIFEST.json"),
        },
    }
    (ROOT / "SOURCE_MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    for name in ("RELEASE_REPORT.md", "SOURCE_MANIFEST.json"):
        digest = sha(ROOT / name)
        (ROOT / f"{name}.sha256").write_text(f"{digest['sha256']}  {digest['bytes']}\n", encoding="utf-8")
    print(json.dumps({"report": sha(ROOT / "RELEASE_REPORT.md"), "manifest": sha(ROOT / "SOURCE_MANIFEST.json")}))


if __name__ == "__main__":
    main()
