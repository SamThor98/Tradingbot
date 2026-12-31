"""Update only verified current23 status metadata. No promotion or activation."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PARENT = Path(r"D:/TradingBot_cio_registry23_nav_combined_20261230")
STAGED = Path(r"D:/TradingBot_cio_registry26_joint_candidate_20261230")


def canonical_bytes(payload: dict) -> bytes:
    return json.dumps(
        {k: v for k, v in payload.items() if k != "payload_digest"},
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    ).encode()


def main() -> None:
    staged = json.loads((STAGED / "out" / "source_registry.json").read_text(encoding="utf-8"))
    parent23 = json.loads((PARENT / "out" / "source_registry.json").read_text(encoding="utf-8"))
    payload = json.loads((ROOT / "out" / "source_registry.json").read_text(encoding="utf-8"))
    if payload["sources"] != staged["sources"]:
        raise SystemExit("copied sources drifted from staged seal")
    if payload["sources"][:23] != parent23["sources"]:
        raise SystemExit("prior 23 descriptors drifted")
    if payload["existing_catalog_sources"] != 16:
        raise SystemExit("catalog16")
    payload["current23_deployment_verified"] = True
    payload["activation_approved"] = False
    payload["promotion"] = False
    payload["present_on_deployed_parent"] = False
    payload["staged_until_root_activates"] = True
    caveats = list(payload["caveats"])
    old = (
        "23 prior registry row objects and existing 16-source catalog are preserved exactly. "
        "Three independently reviewed additional products are staged in this joint candidate, "
        "not asserted present on deployed preview. Current23 final seal and independent 26 acceptance remain pending. "
        "No additive receipt-count inflation."
    )
    new = (
        "23 prior registry row objects and existing 16-source catalog are preserved exactly. "
        "Three independently reviewed additional products are staged in this joint candidate, "
        "not asserted present on deployed preview. Current23 isolated deployment is independently verified. "
        "This 26 candidate remains staged until root activates. No additive receipt-count inflation."
    )
    if old not in caveats:
        raise SystemExit("expected pending current23 caveat missing")
    payload["caveats"] = [new if item == old else item for item in caveats]
    payload["payload_digest"] = hashlib.sha256(canonical_bytes(payload)).hexdigest()
    raw = json.dumps(payload, indent=2, ensure_ascii=True) + "\n"
    (ROOT / "out" / "source_registry.json").write_text(raw, encoding="utf-8")
    digest = payload["payload_digest"]
    file_bytes = (ROOT / "out" / "source_registry.json").read_bytes()
    sha256 = hashlib.sha256(file_bytes).hexdigest()
    size = len(file_bytes)
    static = (ROOT / "source_registry_static.py").read_text(encoding="utf-8")
    static = static.replace(
        "SHA='0c42d4ce78f310ba4de859f75ebaba1dd246ed7f96c29ed46a83ba4d1a1556a2'",
        f"SHA={sha256!r}",
    )
    static = static.replace("SIZE=40814", f"SIZE={size}")
    static = static.replace(
        "DIGEST='88eddfc1cb9f756d84709888ef4bddb2de9908137117d5f2feedfeab110c4f5b'",
        f"DIGEST={digest!r}",
    )
    (ROOT / "source_registry_static.py").write_text(static, encoding="utf-8")
    original = (ROOT / "sourceRegistryCanonical.js").read_text(encoding="utf-8")
    prefix = original.split("export const SOURCE_REGISTRY_CANONICAL", 1)[0]
    helper = original[original.index("function deepFreeze") :]
    (ROOT / "sourceRegistryCanonical.js").write_text(
        prefix.replace("88eddfc1cb9f756d84709888ef4bddb2de9908137117d5f2feedfeab110c4f5b", digest)
        + "export const SOURCE_REGISTRY_CANONICAL = deepFreeze("
        + json.dumps(payload, indent=2, ensure_ascii=True)
        + ");\n\n"
        + helper,
        encoding="utf-8",
    )
    print(json.dumps({"ok": True, "digest": digest, "sha256": sha256, "bytes": size}))


if __name__ == "__main__":
    main()
