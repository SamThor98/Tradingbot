"""Exact static CVX annual cash evidence. Additive preview module only."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
from typing import Any
from alphabet_issuer_static import bounded_read, is_reparse, path_chain_plain

ROOT = Path(__file__).resolve().parent
ALLOWLIST_ROOT = ROOT / "out"
NAME = "cvx_annual_cash.json"
SHA = "4bf311ae8ee0cfc6374d432e6e08437d7e5f0e8b1a1e28872e594be3086eeeb2"
SIZE = 11523
DIGEST = "22c312deff773d576fd72a9558e205ab9bb64b433b95da9b74037c61121dae55"
CUTOFF = "2026-12-29"
SCHEMA = "research_cvx_annual_cash_tagged_candidate_v1"


def closed(status: str, reason: str) -> dict[str, Any]:
    return {"schema_id": SCHEMA, "ticker": "CVX", "as_of": CUTOFF,
            "status": status, "reason": reason, "read_only": True,
            "research_only": True, "promotion": False, "qualification": False,
            "alpha_claim": False, "pit_certified": False, "rows": [],
            "receipts": [], "receipt_count": 0, "abspath_omitted": True}


def allowlisted(name: str) -> Path | None:
    if name != NAME or name != Path(name).name or "/" in name or "\\" in name:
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


def load() -> dict[str, Any] | None:
    target = allowlisted(NAME)
    if target is None:
        return None
    data = bounded_read(target, SIZE)
    if data is None or hashlib.sha256(data).hexdigest() != SHA:
        return None
    try:
        d = json.loads(data.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError):
        return None
    if not isinstance(d, dict) or d.get("schema_id") != SCHEMA or d.get("ticker") != "CVX" or d.get("as_of") != CUTOFF:
        return None
    if d.get("payload_digest") != DIGEST or d.get("receipt_count") != 12 or len(d.get("receipts", [])) != 12:
        return None
    if len(d.get("rows", [])) != 2 or d.get("promotion") is not False or d.get("pit_certified") is not False:
        return None
    return d


def assemble(ticker: str | None = None, as_of: str | None = None) -> dict[str, Any]:
    if as_of != CUTOFF:
        return closed("invalid", "cutoff_mismatch")
    if ticker != "CVX":
        return closed("unavailable", "ticker_outside_scope")
    payload = load()
    return payload if payload is not None else closed("unavailable", "unavailable")
