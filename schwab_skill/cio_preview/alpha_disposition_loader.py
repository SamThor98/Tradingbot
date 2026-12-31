"""Fixed-root loader for the signed report123 alpha-disposition envelope.

Read-only. Loads the approved static JSON once after exact bounded hash
verification. Does not assemble, accept caller roots or pins, or expose
arbitrary filesystem access. No network, no .env, no broker, no mount.
"""

from __future__ import annotations

import copy
import hashlib
import json
import logging
import stat
from pathlib import Path
from typing import Any

LOG = logging.getLogger(__name__)

from core.cio_evidence_paths import evidence_dir as _evidence_dir
SIGNED_ROOT = _evidence_dir("alpha_disposition")
SIGNED_OUT = SIGNED_ROOT / "out"
SIGNED_ENVELOPE = SIGNED_OUT / "alpha_disposition.json"
SIGNED_REPORT = SIGNED_ROOT / "report123_alpha_disposition.md"
SIGNED_ASSEMBLER = SIGNED_ROOT / "alpha_disposition.py"

ENVELOPE_SHA256 = "d98cafb9a9334585509e9af5d090fc5362aaa1dc90efbccb98fad05041cfb733"
ENVELOPE_BYTES = 70740
REPORT123_SHA256 = "2da115d4420543512c6990511f9673c169f61120a9f5e05b4a7d93245ab57790"
REPORT123_BYTES = 10715
ASSEMBLER_SHA256 = "c6a8129b3774a6e49abbd773c5d0f13644dc25d8a51d37e99fb33199d7db933b"
ASSEMBLER_BYTES = 53582

MAX_ENVELOPE_BYTES = 1_000_000
MAX_REPORT_BYTES = 1_000_000
MAX_ASSEMBLER_BYTES = 1_000_000

SCHEMA_ID = "alpha_disposition_v1"
ENGINE_ID = "alpha_disposition_v1"
FILE_ATTRIBUTE_REPARSE_POINT = 0x400
EXPECTED_COUNTS = {
    "rejected": 18,
    "data_blocked": 3,
    "future_unmeasured": 8,
    "diagnostic_not_actionable": 4,
    "unknown": 1,
}
EXPECTED_ITEM_COUNT = 34
EXPECTED_SOURCE_COUNT = 20
FROZEN_SNAPSHOT_COUNT = 56
FROZEN_EVENT_COUNT = 0

FIXED_ROOTS: tuple[Path, ...] = (
    SIGNED_ROOT,
    SIGNED_OUT,
    SIGNED_ENVELOPE,
    SIGNED_REPORT,
    SIGNED_ASSEMBLER,
)

_CACHED_ENVELOPE: dict[str, Any] | None = None
_CACHED_SHA256: str | None = None


def _sha256_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _is_reparse_or_symlink(path: Path) -> bool:
    try:
        if path.is_symlink():
            return True
        info = path.lstat()
    except OSError:
        return True
    attributes = int(getattr(info, "st_file_attributes", 0) or 0)
    return bool(attributes & FILE_ATTRIBUTE_REPARSE_POINT)


def _has_reparse_ancestor(path: Path) -> bool:
    current = path
    for _ in range(64):
        try:
            present = current.exists() or current.is_symlink()
        except OSError:
            return True
        if present and _is_reparse_or_symlink(current):
            return True
        parent = current.parent
        if parent == current:
            return False
        current = parent
    return True


def _plain_file(path: Path, root: Path) -> bool:
    if not path.is_absolute() or not root.is_absolute():
        return False
    if ".." in path.parts or ".." in root.parts:
        return False
    if _has_reparse_ancestor(path) or _has_reparse_ancestor(root):
        return False
    try:
        path.resolve().relative_to(root.resolve())
    except (OSError, ValueError):
        return False
    try:
        info = path.lstat()
    except OSError:
        return False
    if not stat.S_ISREG(info.st_mode):
        return False
    return not path.is_symlink()


def verify_fixed_roots() -> str | None:
    """Fail closed when any signed root or out/ ancestor is a reparse point."""
    for path in FIXED_ROOTS:
        if not path.is_absolute() or ".." in path.parts:
            return "signed_envelope_root_unverified"
        if _has_reparse_ancestor(path):
            LOG.warning("Alpha disposition loader rejected a reparse ancestor")
            return "signed_envelope_root_unverified"
    if not SIGNED_ROOT.is_dir() or not SIGNED_OUT.is_dir():
        return "signed_envelope_root_unverified"
    return None


def _bounded_read(
    path: Path,
    expected_hash: str,
    expected_bytes: int,
    max_bytes: int,
) -> tuple[bytes | None, str | None]:
    if expected_bytes <= 0 or expected_bytes > max_bytes:
        return None, "signed_envelope_unverified"
    if not _plain_file(path, SIGNED_ROOT):
        return None, "signed_envelope_unverified"
    try:
        size = path.lstat().st_size
    except OSError:
        LOG.warning("Alpha disposition loader could not stat a pinned file")
        return None, "signed_envelope_unverified"
    if size != expected_bytes or size > max_bytes:
        return None, "signed_envelope_hash_mismatch"
    try:
        raw = path.read_bytes()
    except OSError:
        LOG.warning("Alpha disposition loader could not read a pinned file")
        return None, "signed_envelope_unverified"
    if len(raw) != expected_bytes or len(raw) > max_bytes:
        return None, "signed_envelope_hash_mismatch"
    if _sha256_bytes(raw) != expected_hash:
        return None, "signed_envelope_hash_mismatch"
    return raw, None


def verify_signed_bytes() -> tuple[bytes | None, str | None]:
    """Return verified envelope bytes, or a fail-closed reason. No parse yet."""
    root_error = verify_fixed_roots()
    if root_error:
        return None, root_error
    envelope_raw, envelope_error = _bounded_read(
        SIGNED_ENVELOPE,
        ENVELOPE_SHA256,
        ENVELOPE_BYTES,
        MAX_ENVELOPE_BYTES,
    )
    if envelope_error or envelope_raw is None:
        return None, envelope_error or "signed_envelope_unverified"
    _report_raw, report_error = _bounded_read(
        SIGNED_REPORT,
        REPORT123_SHA256,
        REPORT123_BYTES,
        MAX_REPORT_BYTES,
    )
    if report_error:
        return None, report_error
    _assembler_raw, assembler_error = _bounded_read(
        SIGNED_ASSEMBLER,
        ASSEMBLER_SHA256,
        ASSEMBLER_BYTES,
        MAX_ASSEMBLER_BYTES,
    )
    if assembler_error:
        return None, assembler_error
    return envelope_raw, None


def _envelope_pins_ok(payload: dict[str, Any]) -> bool:
    if payload.get("schema_id") != SCHEMA_ID or payload.get("engine_id") != ENGINE_ID:
        return False
    if payload.get("status") != "ok" or payload.get("ok") is not True:
        return False
    if payload.get("promotion") is not False:
        return False
    if (
        payload.get("alpha_claim") is not False
        or payload.get("profitability_claim") is not False
    ):
        return False
    if payload.get("cross_strategy_ranking") is not None:
        return False
    if payload.get("no_cross_strategy_ranking") is not True:
        return False
    if payload.get("no_new_performance_computation") is not True:
        return False
    if payload.get("mounted_route") is not False:
        return False
    if payload.get("plugin_live") != "regime_v2_only":
        return False
    items = payload.get("items")
    sources = payload.get("sources")
    counts = payload.get("counts")
    if not isinstance(items, list) or len(items) != EXPECTED_ITEM_COUNT:
        return False
    if not isinstance(sources, list) or len(sources) != EXPECTED_SOURCE_COUNT:
        return False
    if counts != EXPECTED_COUNTS:
        return False
    for item in items:
        if not isinstance(item, dict) or item.get("promotion") is not False:
            return False
    e1 = next(
        (
            item
            for item in items
            if item.get("id") == "prospective:E1_eps_consensus_surprise"
        ),
        None,
    )
    m1 = next(
        (
            item
            for item in items
            if item.get("id") == "prospective:M1_surprise_plus_confirmation"
        ),
        None,
    )
    for item in (e1, m1):
        if not isinstance(item, dict):
            return False
        measured = item.get("measured")
        if not isinstance(measured, dict):
            return False
        if measured.get("snapshot_count") != FROZEN_SNAPSHOT_COUNT:
            return False
        if measured.get("event_count") != FROZEN_EVENT_COUNT:
            return False
        if measured.get("receipt_verified_snapshots") is not None:
            return False
    for source in sources:
        if not isinstance(source, dict):
            return False
        clock = source.get("source_clock")
        if not isinstance(clock, str) or not clock:
            return False
        if "sha256" not in source or "relpath" not in source:
            return False
    return True


def load_signed_envelope() -> tuple[dict[str, Any] | None, str | None]:
    """Load the signed static envelope once after exact bounded hash checks."""
    global _CACHED_ENVELOPE, _CACHED_SHA256
    raw, error = verify_signed_bytes()
    if error or raw is None:
        _CACHED_ENVELOPE = None
        _CACHED_SHA256 = None
        return None, error or "signed_envelope_unverified"
    digest = _sha256_bytes(raw)
    if _CACHED_ENVELOPE is not None and _CACHED_SHA256 == digest:
        return copy.deepcopy(_CACHED_ENVELOPE), None
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        _CACHED_ENVELOPE = None
        _CACHED_SHA256 = None
        return None, "signed_envelope_malformed"
    if not isinstance(payload, dict) or not _envelope_pins_ok(payload):
        _CACHED_ENVELOPE = None
        _CACHED_SHA256 = None
        return None, "signed_envelope_pin_mismatch"
    _CACHED_ENVELOPE = payload
    _CACHED_SHA256 = digest
    return copy.deepcopy(payload), None
