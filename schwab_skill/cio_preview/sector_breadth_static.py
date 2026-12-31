"""Static current-sector breadth loader. Serves only the sealed canonical artifact.

Bounded allowlisted read, reparse-chain checks, exact size and SHA, parse only
after the pin matches, then full canonical equality. Caller trusted flags are
ignored.
"""

from __future__ import annotations

import hashlib
import json
import stat
from pathlib import Path
from typing import Any

PREVIEW_ROOT = Path(__file__).resolve().parent
ALLOWLIST_ROOT = PREVIEW_ROOT / "out"
ALLOWLIST_NAME = "sector_breadth.json"
CUTOFF = "2026-12-29"
AUDIENCE = "operator"
SCHEMA_ID = "research_current_sector_breadth_v1"
PAYLOAD_SHA256 = "45a3e9b2fb290ddc233842aa59ed5eeaceeb495ac33b55d6f31e91789e38cea7"
PAYLOAD_BYTES = 26954
PAYLOAD_DIGEST = "c3ddecb95fc72e04c6ffe188b4f90bb8ce77f30ce06e080ad158b30a459245f3"
CLASSIFIED_ROWS = 1452
UNKNOWN_SECTOR_ROWS = 17
ACCEPTED_ROWS = 1469
FILE_ATTRIBUTE_REPARSE_POINT = 0x400
SECTOR_IDS = (
    "XLC",
    "XLY",
    "XLP",
    "XLE",
    "XLF",
    "XLV",
    "XLI",
    "XLK",
    "XLB",
    "XLRE",
    "XLU",
    "UNKNOWN",
)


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
    if size != expected_bytes or size <= 0 or size > 200_000:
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
        "as_of": CUTOFF,
        "audience": AUDIENCE,
        "authorized": False,
        "promotion": False,
        "qualification": False,
        "alpha_claim": False,
        "research_only": True,
        "read_only": True,
        "network": False,
        "sectors": [],
        "classified_rows": 0,
        "unknown_sector_rows": 0,
        "accepted_rows": 0,
        "abspath_omitted": True,
        "payload_digest": None,
    }


def canonical_allowlisted() -> Path | None:
    name = ALLOWLIST_NAME
    if "/" in name or "\\" in name or name != Path(name).name:
        return None
    root = ALLOWLIST_ROOT
    candidate = root / name
    if not path_chain_plain(root) or not path_chain_plain(candidate):
        return None
    try:
        resolved_root = root.resolve()
        resolved = candidate.resolve()
        resolved.relative_to(resolved_root)
    except (OSError, ValueError):
        return None
    if resolved.parent != resolved_root:
        return None
    if not resolved.is_file() or is_reparse(resolved):
        return None
    return resolved


def payload_matches(payload: dict[str, Any]) -> bool:
    if payload.get("schema_id") != SCHEMA_ID or payload.get("as_of") != CUTOFF:
        return False
    if payload.get("audience") != AUDIENCE:
        return False
    if payload.get("authorized") is not True:
        return False
    if payload.get("promotion") is not False or payload.get("qualification") is not False:
        return False
    if payload.get("alpha_claim") is not False or payload.get("backtest") is not False:
        return False
    if payload.get("sic_blended") is not False or payload.get("historical_gics_inferred") is not False:
        return False
    if payload.get("classification_source") != "gics_today":
        return False
    if not isinstance(payload.get("parent"), dict) or payload["parent"].get("source_id") != "cio_final_registry_complete_20261230" or "sibling" in payload["parent"]:
        return False
    if payload.get("classification_time") != "Unknown":
        return False
    if payload.get("accepted_rows") != ACCEPTED_ROWS:
        return False
    if payload.get("classified_rows") != CLASSIFIED_ROWS:
        return False
    if payload.get("unknown_sector_rows") != UNKNOWN_SECTOR_ROWS:
        return False
    if payload.get("payload_digest") != PAYLOAD_DIGEST:
        return False
    if sha256_bytes(canonical_bytes(payload)) != PAYLOAD_DIGEST:
        return False
    sectors = payload.get("sectors")
    if not isinstance(sectors, list) or len(sectors) != len(SECTOR_IDS):
        return False
    ids = tuple(row.get("sector") for row in sectors if isinstance(row, dict))
    if ids != SECTOR_IDS:
        return False
    unknown = sectors[-1]
    if unknown.get("n") != UNKNOWN_SECTOR_ROWS:
        return False
    metric_coverage = payload.get("metric_coverage")
    if not isinstance(metric_coverage, dict):
        return False
    if metric_coverage.get("ret_20_measured") != 1469 or metric_coverage.get("ret_63_measured") != 1467:
        return False
    return payload.get("current_membership_only") is True


def read_canonical_bytes(*, audience: str = "tenant", as_of: str | None = None, trusted: object = None) -> bytes | None:
    del trusted
    # Auth and exact cutoff MUST precede every filesystem operation.
    if audience != AUDIENCE or as_of != CUTOFF:
        return None
    path = canonical_allowlisted()
    if path is None:
        return None
    raw = bounded_read(path, PAYLOAD_BYTES)
    if raw is None or len(raw) != PAYLOAD_BYTES or sha256_bytes(raw) != PAYLOAD_SHA256:
        return None
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError):
        return None
    if not isinstance(payload, dict) or not payload_matches(payload):
        return None
    return raw


def load_canonical_payload(*, audience: str = "tenant", as_of: str | None = None, trusted: object = None) -> dict[str, Any] | None:
    raw = read_canonical_bytes(audience=audience, as_of=as_of, trusted=trusted)
    return json.loads(raw.decode("utf-8")) if raw is not None else None


def assemble_sector_breadth(*, audience: str = "tenant", as_of: str | None = None, trusted: object = None, incoming: object = None) -> dict[str, Any]:
    del incoming
    payload = load_canonical_payload(audience=audience, as_of=as_of, trusted=trusted)
    if payload is None:
        result = closed_payload(status="unavailable", reason="tenant_local_reads_forbidden" if audience != AUDIENCE else "unavailable")
        result["audience"] = "tenant" if audience != AUDIENCE else AUDIENCE
        return result
    return payload
