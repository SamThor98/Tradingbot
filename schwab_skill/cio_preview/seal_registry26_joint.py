"""Seal the staged joint-26 candidate. No activation."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PARENT = Path(r"D:/TradingBot_cio_registry23_nav_combined_20261230")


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
    "researchSourceRegistry.css",
    "out/source_registry.json",
    "researchBeaGdp.mjs",
    "beaGdpCanonical.mjs",
    "researchBeaGdp.css",
    "researchEci.mjs",
    "eciCanonical.mjs",
    "researchEci.css",
    "researchG19.mjs",
    "g19Canonical.mjs",
    "researchG19.css",
    "data/bea_gdp_payload.json",
    "eci_evidence/data/eci_payload.json",
    "g19_evidence/data/g19_payload.json",
    "pins/snapshot_preview.js",
    "REGISTRY26_JOINT_ASGI.json",
    "verify_registry26_joint_asgi.py",
    "test_registry26_joint_ui.mjs",
    "run_registry26_ui_shards.py",
    "aggregate_registry26_ui.py",
    "merge_joint26.py",
    "apply_parent_js_delta.py",
]


def main() -> None:
    parent_js = sha(PARENT / "preview.js")
    parent_app = sha(PARENT / "preview_app.py")
    if parent_js != {
        "sha256": "ad4e3f8b4afd8593e4702fbe2995d3f5d832b33d85e96bb6c3ec59ab806dab7a",
        "bytes": 215351,
    }:
        raise SystemExit("current23 preview.js changed further")
    if parent_app != {
        "sha256": "c144ea5c9bd6bd5b273e5b31a80100a6372166cde1450a48c58e4c426b71d8cf",
        "bytes": 57831,
    }:
        raise SystemExit("current23 backend changed")
    if (PARENT / "RELEASE_REPORT.md").exists():
        raise SystemExit("current23 unexpectedly sealed; rebase only after independent acceptance")

    pins = {rel: sha(ROOT / rel) for rel in RUNTIME}
    (ROOT / "out" / "runtime_pins_after.json").write_text(
        json.dumps(
            {
                "parent_js": parent_js,
                "parent_backend": parent_app,
                "candidate": pins,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    asgi = json.loads((ROOT / "REGISTRY26_JOINT_ASGI.json").read_text(encoding="utf-8"))
    report = f"""# Isolated registry26 joint candidate

Date: 2026-12-30. Status: **STAGED HOLD**. No activation. No source-count claim. No bind of 8182/8183/8000.

Sibling: `D:/TradingBot_cio_registry26_joint_candidate_20261230`.

Current23 final native browser rerun is still in progress. This sibling is pending the final23 seal of the same runtime and independent acceptance. If current23 changes further, rebase only after that exact parent is accepted.

## Parent pins

Preserved initial copy snapshot, read only:

- `pins/snapshot_preview.js` `1f143ce72fbeb03116cb9dcb73c227b0c6b2cbd07ce4a4334aede57c4ee9aadc` / 215225
- copied backend `c144ea5c9bd6bd5b273e5b31a80100a6372166cde1450a48c58e4c426b71d8cf` / 57831

Latest current23 runtime, read only and unchanged by this wave:

- `D:/TradingBot_cio_registry23_nav_combined_20261230` `preview.js` `ad4e3f8b4afd8593e4702fbe2995d3f5d832b33d85e96bb6c3ec59ab806dab7a` / 215351
- `preview_app.py` `c144ea5c9bd6bd5b273e5b31a80100a6372166cde1450a48c58e4c426b71d8cf` / 57831
- no `RELEASE_REPORT.md`

The only parent JS delta versus the preserved snapshot is the stale-focus guard: a focused research-tab button that is not the destination tab finishes without stealing focus. That exact hunk was applied three-way onto the merged candidate.

## Approved incremental sources

- GDP host `D:/TradingBot_cio_bea_gdp_host_20261230` report `e2bfff67a258c972774ca802bd2a913e2e7bc6a14c41a377dcad74a0f533b5cd` / 4861 manifest `f3d7e1168aad4748f9ea342269773d295afb52cc990eab26b7a22ff00c119887` / 138477
- ECI host `D:/TradingBot_cio_eci_host_20261230` report `5d3aa8f50a876230cff99856d0150ee6a000d441b8592782693309caff874c73` / 3851 manifest `03e14af045e8c437f447e671ab085b9520f924086d0a1e3a9c6cc7e89788a2b1` / 28565
- G19 host `D:/TradingBot_cio_g19_host_20261230` report `77b633de02e837738c17922ff66a4c089e5bd36cbbb36037ce7dff3a0ec0c6e9` / 4223 manifest `12d43814ed68a8b911a87126989a1f2ec4ef63c169153a19660160ca5b7e9512` / 27893
- Provisional registry26 `D:/TradingBot_cio_registry26_provisional_20261230` report `7d583614101b1f2220e284428b5a33b89a64acf0f19d5dccd693316768b32c36` / 4287 manifest `db1e070eb88acc7af6deb17a8813e8359e5f44e71a0a874aa52ec67431d643b7` / 8435

Host `preview.js` / `preview_app.py` / `index.html` were not copied over the newer 23 runtime. Only host renderers, canonical modules, CSS, routes, and pinned evidence were transplanted.

## Candidate runtime

- `preview.js` `{pins['preview.js']['sha256']}` / {pins['preview.js']['bytes']}
- `preview_app.py` `{pins['preview_app.py']['sha256']}` / {pins['preview_app.py']['bytes']}
- `index.html` `{pins['index.html']['sha256']}` / {pins['index.html']['bytes']}
- registry `out/source_registry.json` `{pins['out/source_registry.json']['sha256']}` / {pins['out/source_registry.json']['bytes']} digest `{asgi['registry_digest']}`

All 23 prior descriptor objects and catalog16 remain byte-semantic exact. Three new rows are measured and truthful: GDP 22/24, ECI 75/80, G19 283/299. Navigation for `researchBeaGdpHost` / `researchEciHost` / `researchG19Host` is enabled only in this staged candidate after those anchors and routes were wired. `activation_approved` remains false. `current23_deployment_verified` remains false.

## ASGI

Direct ASGI, no live bind. Receipt `REGISTRY26_JOINT_ASGI.json`.

- 56 prior cases, 55 unchanged semantic matches, intended registry expansion
- previous 61 except that expansion, plus 3 exact routes: GDP, ECI, G19
- {asgi['prior_and_new_negative_checks']} route negatives, {asgi['registry_negative_checks']} registry guards, {asgi['security_guards']} bounded stat/reparse/hash pins
- query/peer rejection before disk I/O
- auth allowlist not broadened

## Browser sharding path

Prepared, not executed. Full 26x6=156 is held until current23 passed and final26 is independently accepted.

- worker 0: 390 light/dark plus global tamper/stale/overlay
- worker 1: 768 light/dark
- worker 2: 1440 light/dark
- unique ephemeral ports, profiles, and out files
- return/focus/explicit MSFT load, history.pushState/replaceState instrumentation rather than history.length cap 50
- aggregator requires 156 unique opens and no duplicate/drop

`python run_registry26_ui_shards.py` prints the plan and does not launch Chromium. `--execute` is refused in this hold.

## Ledger / gate

Quoted from disk, not recomputed:

- `signal_edge_ledger.json` sha256 `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`; plugin LIVE `regime_v2_only`
- `phase1_progress_signal_gate.json` sha256 `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f`; control_legacy PF mean 1.089 / worst era 0.903

No unrelated performance or clock12 merge. No production repo, git, `.env`, Schwab, orders, network, or spend.
"""
    (ROOT / "RELEASE_REPORT.md").write_text(report, encoding="utf-8")
    files = {rel: sha(ROOT / rel) for rel in RUNTIME + ["out/runtime_pins_after.json", "RELEASE_REPORT.md"]}
    manifest = {
        "schema": "registry26_joint_candidate_manifest_v1",
        "status": "STAGED_HOLD_PENDING_FINAL23",
        "activation_approved": False,
        "browser_156_ran": False,
        "parent": {
            "path": "D:/TradingBot_cio_registry23_nav_combined_20261230",
            "preview_js": parent_js,
            "preview_app.py": parent_app,
            "release_report_present": False,
        },
        "preserved_snapshot_js": {
            "sha256": "1f143ce72fbeb03116cb9dcb73c227b0c6b2cbd07ce4a4334aede57c4ee9aadc",
            "bytes": 215225,
        },
        "files": files,
    }
    (ROOT / "SOURCE_MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    for name in ("RELEASE_REPORT.md", "SOURCE_MANIFEST.json"):
        digest = sha(ROOT / name)
        (ROOT / f"{name}.sha256").write_text(f"{digest['sha256']}  {digest['bytes']}\n", encoding="utf-8")
    print(json.dumps({"report": sha(ROOT / "RELEASE_REPORT.md"), "manifest": sha(ROOT / "SOURCE_MANIFEST.json")}))


if __name__ == "__main__":
    main()
