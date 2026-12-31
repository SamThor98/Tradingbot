"""Guarded file-only AMD tagged cash-scope loader for the Research Desk webapp.

Research-only. Reads the hash-pinned reviewed AMD tagged cash-scope evidence
from core.cio_evidence_paths (with fallback to the bundled repo preview output),
never trusts caller-supplied paths, and fails closed on any hash or scope error.
"""

from __future__ import annotations

import hashlib
import json
import stat
from pathlib import Path
from typing import Any

from core.cio_evidence_paths import SKILL_DIR, evidence_dir

AS_OF = "2026-12-29"
TICKER = "AMD"
CIK = "0000002488"
PAYLOAD_SHA256 = "e4427a5beeb43c7d0bf63067156b88358b23d5f9aa3fd0e735057bd06ba585ec"
PAYLOAD_BYTES = 16895
PAYLOAD_DIGEST = "8af3aea7522d08b9ef48e48ef8afe02c0a128897497edca75d8be23a314e762f"
FACTS_SHA256 = "dcde3491321ccee802ee64ede0c7253ea4f7e4708709122b685ba2a1d7488be8"
FACTS_BYTES = 3733700
SUB_SHA256 = "52cdbe2a661456d66d72c69bee5104e7ca19bf1317044cf8924f715686827874"
SUB_BYTES = 162078
FILE_ATTRIBUTE_REPARSE_POINT = 0x400
ALLOWED_QUERY_KEYS = frozenset({"ticker", "as_of"})
EXPECTED_ENDS = ("2025-03-29", "2025-06-28", "2025-09-27", "2025-12-27")
EXPECTED_LABELS = (
    "Q1 YTD cumulative",
    "H1 YTD cumulative",
    "9-month YTD cumulative",
    "FY annual cumulative",
)


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _evidence_out_dir() -> Path:
    configured = evidence_dir("amd_tagged_cash_scopes")
    if (configured / "out" / "amd_tagged_cash_scopes.json").is_file():
        return configured / "out"
    if (configured / "amd_tagged_cash_scopes.json").is_file():
        return configured
    return SKILL_DIR / "cio_preview" / "out"


def closed(reason: str) -> dict[str, Any]:
    return {
        "schema_id": "amd_tagged_cash_scopes_v1",
        "ticker": None,
        "as_of": AS_OF,
        "status": "unavailable",
        "ok": False,
        "reason": reason,
        "periods": [],
        "official_candidate_ocf": None,
        "official_reconciliation": False,
        "pit_certified": False,
        "pit_eligible": False,
        "backtest_eligible": False,
        "promotion": False,
        "alpha": None,
    }


def unexpected_query(query: dict[str, Any] | None) -> bool:
    if query is None:
        return False
    keys = list(query.keys())
    unique = set(keys)
    if not unique.issubset(ALLOWED_QUERY_KEYS) or len(keys) != len(unique):
        return True
    return any(isinstance(query[key], (list, tuple)) for key in unique)


def _regular(path: Path) -> None:
    if path.resolve() != path.absolute():
        raise ValueError("noncanonical_path")
    for item in (path, *path.parents):
        info = item.lstat()
        if (
            stat.S_ISLNK(info.st_mode)
            or getattr(info, "st_file_attributes", 0) & FILE_ATTRIBUTE_REPARSE_POINT
        ):
            raise ValueError("reparse_or_symlink")
    if not stat.S_ISREG(path.stat().st_mode):
        raise ValueError("not_regular_file")


def _verified_bytes(path: Path, expected_sha: str, expected_bytes: int) -> bytes:
    _regular(path)
    size = path.stat().st_size
    if size == 0 or expected_bytes == 0 or size != expected_bytes:
        raise ValueError("pinned_size_mismatch")
    with path.open("rb") as handle:
        raw = handle.read(expected_bytes + 1)
    if len(raw) != expected_bytes or _sha(raw) != expected_sha:
        raise ValueError("pinned_source_mismatch")
    return raw


def load_amd_tagged_cash_scopes(
    *,
    ticker: str | None = None,
    as_of: str | None = None,
    operator_authorized: bool = False,
) -> dict[str, Any]:
    if not operator_authorized:
        return closed("operator_authorization_required")
    if ticker != TICKER or as_of != AS_OF:
        return closed("scope_not_reviewed")
    out_dir = _evidence_out_dir()
    payload_path = out_dir / "amd_tagged_cash_scopes.json"
    if not payload_path.is_file():
        return closed("pinned_payload_missing")
    try:
        raw = _verified_bytes(payload_path, PAYLOAD_SHA256, PAYLOAD_BYTES)
        data = json.loads(raw.decode("utf-8"))
        if not isinstance(data, dict) or data.get("ticker") != TICKER or data.get("as_of") != AS_OF:
            return closed("payload_scope_mismatch")
        if data.get("payload_sha256") and data["payload_sha256"] != PAYLOAD_DIGEST:
            return closed("payload_digest_mismatch")
        facts_path = out_dir / "companyfacts" / f"CIK{CIK}.json"
        if facts_path.is_file():
            _verified_bytes(facts_path, FACTS_SHA256, FACTS_BYTES)
        sub_path = out_dir / "sec_submissions" / f"CIK{CIK}.json"
        if sub_path.is_file():
            _verified_bytes(sub_path, SUB_SHA256, SUB_BYTES)
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        return closed(str(exc) or "pinned_source_mismatch")
    return data
