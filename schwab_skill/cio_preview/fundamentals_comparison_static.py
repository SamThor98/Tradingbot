"""Static TTM comparison loader. Serves only the sealed canonical artifact.

No dynamic source rebuild. Bounded allowlisted read, reparse-chain checks,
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
ALLOWLIST_NAME = "fundamentals_comparison.json"
CUTOFF = "2026-12-29"
SCHEMA_ID = "research_cio_fundamentals_comparison_v1"
PAYLOAD_SHA256 = "dd52bdabf06c3abf08f719ec8519fc7bdd3f6381d0ee53d5f783ea0337022977"
PAYLOAD_BYTES = 122149
PAYLOAD_DIGEST = "ab9203c2411a1da3f4732c794ab40b6bfa69dc90d7624e125c10bb0c9cd0c08a"
RECEIPT_COUNT = 135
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
        "valuation": False,
        "recommendation": False,
        "read_only": True,
        "research_only": True,
        "issuer_count": 0,
        "ticker_class_count": 0,
        "rows": [],
        "receipts": [],
        "receipt_count": 0,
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
    if payload.get("receipt_count") != RECEIPT_COUNT:
        return None
    if payload.get("status") != "ok" or payload.get("issuer_count") != 3:
        return None
    return payload


def assemble_fundamentals_comparison(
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
