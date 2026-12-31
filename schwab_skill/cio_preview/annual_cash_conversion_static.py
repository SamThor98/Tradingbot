"""Static annual cash-conversion loader. Serves only the sealed canonical artifact.

No dynamic ZIP rebuild. Bounded allowlisted read, reparse-chain checks,
exact size and SHA, parse only after the pin matches.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from alphabet_issuer_static import bounded_read, is_reparse, path_chain_plain

PREVIEW_ROOT = Path(__file__).resolve().parent
ALLOWLIST_ROOT = PREVIEW_ROOT / "out"
ALLOWLIST_NAME = "annual_cash_conversion.json"
CUTOFF = "2026-12-29"
SCHEMA_ID = "research_cio_annual_cash_conversion_v1"
PAYLOAD_SHA256 = "716fb63dec57495dbc1dd7118c408d5425ba2a6202c043c777fcb119e365674c"
PAYLOAD_BYTES = 15550
PAYLOAD_DIGEST = "eeee01fae70dfdc9f456568338b07d809dcd7ad56bd6fabf71afaea115155b85"
SCOPE_TICKERS = frozenset({"AAPL", "NVDA", "GOOG", "GOOGL"})


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def closed_payload(*, as_of: str | None, status: str, reason: str) -> dict[str, Any]:
    return {
        "schema_id": SCHEMA_ID,
        "status": status,
        "reason": reason,
        "as_of": as_of,
        "authorized": False,
        "promotion": False,
        "qualification": False,
        "alpha_claim": False,
        "recommendation": False,
        "read_only": True,
        "research_only": True,
        "pit_certified": False,
        "issuers": [],
        "payload_digest": None,
        "abspath_omitted": True,
    }


def canonical_allowlisted(name: str) -> Path | None:
    if name != ALLOWLIST_NAME:
        return None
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


def load_canonical_payload() -> dict[str, Any] | None:
    path = canonical_allowlisted(ALLOWLIST_NAME)
    if path is None:
        return None
    raw = bounded_read(path, PAYLOAD_BYTES)
    if raw is None or sha256_bytes(raw) != PAYLOAD_SHA256:
        return None
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError):
        return None
    if not isinstance(payload, dict):
        return None
    if payload.get("schema_id") != SCHEMA_ID or payload.get("as_of") != CUTOFF:
        return None
    if payload.get("payload_digest") != PAYLOAD_DIGEST:
        return None
    if payload.get("status") != "ok" or not isinstance(payload.get("issuers"), list):
        return None
    if len(payload["issuers"]) != 3:
        return None
    return payload


def assemble_annual_cash_conversion(
    ticker: str | None = None,
    as_of: str | None = None,
) -> dict[str, Any]:
    cutoff = CUTOFF if as_of in {None, ""} else str(as_of)
    if cutoff != CUTOFF:
        return closed_payload(as_of=cutoff, status="invalid", reason="as_of_must_be_fixed_cutoff")
    symbol = str(ticker or "").strip().upper()
    if symbol and symbol not in SCOPE_TICKERS:
        payload = closed_payload(as_of=CUTOFF, status="unavailable", reason="ticker_outside_scope")
        payload["outside_scope_label"] = "Unknown"
        payload["ticker"] = symbol
        return payload
    payload = load_canonical_payload()
    if payload is None:
        return closed_payload(as_of=CUTOFF, status="unavailable", reason="unavailable")
    return payload
