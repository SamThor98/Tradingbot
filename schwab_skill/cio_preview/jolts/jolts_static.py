"""Exact static JOLTS reader. Query and operator checks happen before disk I/O."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
ALLOWLIST_ROOT = ROOT / "out"
NAME = "jolts.json"
SHA = "8f13840728ade394626c4706c5805d89f1d73fc7de93315201a62d601ee49215"
SIZE = 89421
DIGEST = "30485e45326c7583fe03f843f42989960e38a5a3d26fb047a48bc59553583779"
RAW_NAME = "raw_bls_jolts_response.json"
RAW_SHA = "532a9c4f788cce6425b1ef1eff43da81ce511079a23932f70e6e082fb962d2c3"
RAW_SIZE = 18271
CUTOFF = "2026-12-29"
SCHEMA = "research_jolts_v1"
MAX_READ = 120000


def closed(status: str, reason: str) -> dict[str, Any]:
    return {
        "schema_id": SCHEMA,
        "as_of": CUTOFF,
        "status": status,
        "reason": reason,
        "authorized": False,
        "audience": "operator",
        "read_only": True,
        "research_only": True,
        "promotion": False,
        "qualification": False,
        "alpha_claim": False,
        "pit_certified": False,
        "series": [],
        "latest": [],
        "catalog_warnings": [],
        "abspath_omitted": True,
    }


def is_reparse(path: Path) -> bool:
    try:
        return path.is_symlink() or bool(getattr(path, "is_junction", lambda: False)())
    except OSError:
        return True


def path_chain_plain(path: Path) -> bool:
    current = path
    for _ in range(8):
        if is_reparse(current):
            return False
        if current.parent == current:
            return True
        current = current.parent
    return False


def bounded_read(path: Path, size: int) -> bytes | None:
    if size < 0 or size > MAX_READ:
        return None
    try:
        stated = path.stat().st_size
    except OSError:
        return None
    if stated > MAX_READ or stated != size:
        return None
    try:
        with path.open("rb") as handle:
            data = handle.read(MAX_READ + 1)
    except OSError:
        return None
    if len(data) != size or len(data) > MAX_READ:
        return None
    return data


def allowlisted(name: str) -> Path | None:
    if name not in {NAME, RAW_NAME} or name != Path(name).name or "/" in name or "\\" in name:
        return None
    root = ALLOWLIST_ROOT
    target = root / name
    if not path_chain_plain(root) or not path_chain_plain(target):
        return None
    try:
        resolved_root = root.resolve()
        resolved = target.resolve()
        resolved.relative_to(resolved_root)
    except (OSError, ValueError, RuntimeError):
        return None
    if resolved.parent != resolved_root or not resolved.is_file() or is_reparse(resolved):
        return None
    return resolved


def load_raw() -> bytes | None:
    target = allowlisted(RAW_NAME)
    if target is None:
        return None
    data = bounded_read(target, RAW_SIZE)
    if data is None or hashlib.sha256(data).hexdigest() != RAW_SHA:
        return None
    return data


def load() -> dict[str, Any] | None:
    if load_raw() is None:
        return None
    target = allowlisted(NAME)
    if target is None:
        return None
    data = bounded_read(target, SIZE)
    if data is None or hashlib.sha256(data).hexdigest() != SHA:
        return None
    try:
        payload = json.loads(data.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError):
        return None
    if not isinstance(payload, dict):
        return None
    if payload.get("schema_id") != SCHEMA or payload.get("as_of") != CUTOFF:
        return None
    if payload.get("payload_digest") != DIGEST or payload.get("authorized") is not True:
        return None
    if payload.get("audience") != "operator" or payload.get("raw_values") != 204:
        return None
    if payload.get("derived_comparisons") != 330 or payload.get("promotion") is not False:
        return None
    if payload.get("pit_certified") is not False or len(payload.get("series", [])) != 6:
        return None
    if payload.get("catalog_warnings") != [
        "Unable to get Catalog Data for series JTS000000000000000JOL",
        "Unable to get Catalog Data for series JTS000000000000000JOR",
        "Unable to get Catalog Data for series JTS000000000000000HIL",
        "Unable to get Catalog Data for series JTS000000000000000HIR",
        "Unable to get Catalog Data for series JTS000000000000000QUL",
        "Unable to get Catalog Data for series JTS000000000000000QUR",
    ]:
        return None
    return payload


def assemble(as_of: str | None = None, authorized: object = None, audience: object = None) -> dict[str, Any]:
    if authorized is not True:
        return closed("invalid", "operator_authorization_required")
    if audience != "operator":
        if audience == "tenant":
            return closed("invalid", "tenant_forbidden")
        return closed("invalid", "audience_forbidden")
    if as_of != CUTOFF:
        return closed("invalid", "cutoff_mismatch")
    payload = load()
    return payload if payload is not None else closed("unavailable", "unavailable")
