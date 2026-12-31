"""Guarded static loader for the sealed qualification digest."""

from __future__ import annotations

import hashlib
import json
import stat
from pathlib import Path
from typing import Any

PREVIEW_ROOT = Path(__file__).resolve().parent
ALLOWLIST_ROOT = PREVIEW_ROOT / "out"
ALLOWLIST_NAME = "qualification_digest.json"
SCHEMA_ID = "cio_alpha_qualification_digest_v1"
AUDIENCE = "operator"
PAYLOAD_SHA256 = "ac36fc46d3e1e38886f900f0db1e94ab46fe14606f0cbac79a9a3f16fd7e50a0"
PAYLOAD_BYTES = 6492
PAYLOAD_DIGEST = "d1f0d9b0a74d99b1c9669d0fcea31dd5a55e195236f8df6c4275d05a7d973e27"
FILE_ATTRIBUTE_REPARSE_POINT = 0x400


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical_bytes(payload: dict[str, Any]) -> bytes:
    body = {key: value for key, value in payload.items() if key != "payload_digest"}
    return json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")


def is_reparse(path: Path) -> bool:
    try:
        info = path.lstat()
    except OSError:
        return True
    if stat.S_ISLNK(info.st_mode):
        return True
    attrs = int(getattr(info, "st_file_attributes", 0) or 0)
    return bool(attrs & FILE_ATTRIBUTE_REPARSE_POINT)


def path_chain_plain(path: Path) -> bool:
    current = path
    seen: set[Path] = set()
    while current not in seen:
        seen.add(current)
        if current.exists() and is_reparse(current):
            return False
        parent = current.parent
        if parent == current:
            break
        current = parent
    return True


def bounded_read(path: Path, expected_bytes: int) -> bytes | None:
    try:
        size = path.stat().st_size
    except OSError:
        return None
    if size != expected_bytes or size <= 0 or size > 20_000:
        return None
    try:
        with path.open("rb") as handle:
            data = handle.read(expected_bytes + 1)
    except OSError:
        return None
    if len(data) != expected_bytes:
        return None
    return data


def closed_payload(*, status: str, reason: str) -> dict[str, Any]:
    return {
        "schema_id": SCHEMA_ID,
        "status": status,
        "reason": reason,
        "audience": AUDIENCE,
        "authorized": False,
        "promotion": False,
        "qualification": False,
        "alpha_claim": False,
        "read_only": True,
        "count_increment": 0,
        "payload_digest": None,
    }


def canonical_allowlisted() -> Path | None:
    if "/" in ALLOWLIST_NAME or "\\" in ALLOWLIST_NAME or ALLOWLIST_NAME != Path(ALLOWLIST_NAME).name:
        return None
    candidate = ALLOWLIST_ROOT / ALLOWLIST_NAME
    if not path_chain_plain(ALLOWLIST_ROOT) or not path_chain_plain(candidate):
        return None
    try:
        resolved_root = ALLOWLIST_ROOT.resolve()
        resolved = candidate.resolve()
        resolved.relative_to(resolved_root)
    except (OSError, ValueError):
        return None
    if resolved.parent != resolved_root or not resolved.is_file() or is_reparse(resolved):
        return None
    return resolved


def payload_matches(payload: dict[str, Any]) -> bool:
    if payload.get("schema_id") != SCHEMA_ID or payload.get("audience") != AUDIENCE:
        return False
    if payload.get("authorized") is not True:
        return False
    if payload.get("promotion") is not False or payload.get("qualification") is not False:
        return False
    if payload.get("alpha_claim") is not False or payload.get("forecast") is not False:
        return False
    if payload.get("plugin_live") != "regime_v2_only":
        return False
    if payload.get("count_increment") != 0 or payload.get("future_only") is not True:
        return False
    if payload.get("payload_digest") != PAYLOAD_DIGEST:
        return False
    if payload.get("headline") != "No alpha is qualified.":
        return False
    digest = hashlib.sha256(canonical_bytes(payload)).hexdigest()
    return digest == PAYLOAD_DIGEST


def qualification_digest_get(
    *,
    audience: str | None = None,
    tenant: str | None = None,
    path: str | None = None,
    query: dict[str, str] | None = None,
) -> tuple[int, dict[str, Any] | bytes]:
    if tenant:
        return 404, closed_payload(status="rejected", reason="tenant_fail_closed")
    if path:
        return 404, closed_payload(status="rejected", reason="caller_path_rejected")
    if query:
        return 400, closed_payload(status="rejected", reason="query_rejected")
    if audience != AUDIENCE:
        return 403, closed_payload(status="rejected", reason="audience_required")
    resolved = canonical_allowlisted()
    if resolved is None:
        return 404, closed_payload(status="unavailable", reason="allowlist_unavailable")
    raw = bounded_read(resolved, PAYLOAD_BYTES)
    if raw is None or sha256_bytes(raw) != PAYLOAD_SHA256:
        return 409, closed_payload(status="rejected", reason="digest_mismatch")
    payload = json.loads(raw.decode("utf-8"))
    if not payload_matches(payload):
        return 409, closed_payload(status="rejected", reason="canonical_mismatch")
    return 200, raw
