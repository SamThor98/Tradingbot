"""Guarded file-only AMD tagged cash-scope loader. No caller trust."""

from __future__ import annotations

import hashlib
import json
import stat
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
AS_OF = "2026-12-29"
TICKER = "AMD"
CIK = "0000002488"
PAYLOAD = ROOT / "out" / "amd_tagged_cash_scopes.json"
FACTS = ROOT / "out" / "companyfacts" / "CIK0000002488.json"
SUB = ROOT / "out" / "sec_submissions" / "CIK0000002488.json"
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


def _signed_raw(raw: int) -> str:
    if raw == 0:
        return "0"
    return f"+{raw}" if raw > 0 else str(raw)


def _nested_ok(data: dict[str, Any]) -> None:
    identity = data["identity"]
    if (
        identity["ticker"] != TICKER
        or identity["cik"] != CIK
        or identity["sec_name"] != "ADVANCED MICRO DEVICES INC"
        or identity["facts_entity"] != "ADVANCED MICRO DEVICES INC"
        or identity["historical_pit"] is not False
    ):
        raise ValueError("identity_mismatch")
    if data["ticker"] != TICKER or data["cik"] != CIK:
        raise ValueError("scope_mismatch")
    if data["as_of"] != AS_OF:
        raise ValueError("stale_request")
    if data["status"] != "descriptive" or data["official_reconciliation"] is not False:
        raise ValueError("payload_mutated")
    if data.get("payload_digest") != PAYLOAD_DIGEST:
        raise ValueError("digest_mismatch")
    body = {key: value for key, value in data.items() if key != "payload_digest"}
    digest = hashlib.sha256(
        json.dumps(body, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    if digest != PAYLOAD_DIGEST:
        raise ValueError("digest_mismatch")
    if data["official_candidate_ocf"] is not None or data["chosen_alias"] is not None:
        raise ValueError("official_or_alias_claimed")
    if (
        data["face_captions_present"] is not False
        or data["conventional_fcf"] is not None
    ):
        raise ValueError("face_or_fcf_claimed")
    if (
        data["pit_certified"] is not False
        or data["pit_eligible"] is not False
        or data["backtest_eligible"] is not False
        or data["promotion"] is not False
        or data["alpha"] is not None
    ):
        raise ValueError("eligibility_mismatch")
    periods = data["periods"]
    if len(periods) != 4:
        raise ValueError("period_count_mismatch")
    ends = [period["end"] for period in periods]
    if len(set(ends)) != 4:
        raise ValueError("duplicate_period_rows")
    if tuple(ends) != EXPECTED_ENDS:
        raise ValueError("period_scope_mismatch")
    q1 = periods[0]
    if q1["scopes"]["continuing"]["raw"] is not None:
        raise ValueError("q1_scope_inferred")
    if q1["scopes"]["discontinued"]["raw"] is not None:
        raise ValueError("q1_scope_inferred")
    if (
        q1["scopes"]["continuing"]["status"] != "unknown"
        or q1["scopes"]["discontinued"]["status"] != "unknown"
    ):
        raise ValueError("q1_scope_inferred")
    for index, period in enumerate(periods):
        if period["label"] != EXPECTED_LABELS[index]:
            raise ValueError("period_scope_mismatch")
        if period["single_quarter"] is not False or period["ttm"] is not False:
            raise ValueError("interval_or_ttm_claimed")
        if period["official_candidate_ocf"] is not None:
            raise ValueError("official_value_claimed")
        for scope_name in ("total", "continuing", "discontinued"):
            scope = period["scopes"][scope_name]
            if scope["status"] == "unknown":
                if scope["raw"] is not None:
                    raise ValueError("unknown_scope_measured")
                continue
            raw = scope["raw"]
            if type(raw) is not int:
                raise ValueError("signed_scope_tamper")
            if scope["signed_raw"] != _signed_raw(raw):
                raise ValueError("signed_scope_tamper")
            if raw < 0 and scope["signed_raw"] != str(raw):
                raise ValueError("signed_scope_tamper")
            if scope["single_quarter"] is not False or scope["ttm"] is not False:
                raise ValueError("interval_or_ttm_claimed")


def load_scopes(
    ticker: object,
    as_of: object = AS_OF,
    *,
    operator: object = False,
    audience: object = "operator",
    query: dict[str, Any] | None = None,
    path: object = None,
    tenant: object = None,
) -> dict[str, Any]:
    if path is not None or tenant is not None:
        return closed("caller_path_or_tenant_rejected")
    if unexpected_query(query):
        return closed("unexpected_query_parameter")
    if operator is not True or audience != "operator":
        return closed("operator_only")
    if type(ticker) is not str or ticker != TICKER or as_of != AS_OF:
        return closed("scope_not_reviewed")
    if query is not None and (
        query.get("ticker", TICKER) != TICKER or query.get("as_of", AS_OF) != AS_OF
    ):
        return closed("scope_not_reviewed")
    try:
        raw = _verified_bytes(PAYLOAD, PAYLOAD_SHA256, PAYLOAD_BYTES)
        _verified_bytes(FACTS, FACTS_SHA256, FACTS_BYTES)
        _verified_bytes(SUB, SUB_SHA256, SUB_BYTES)
        data = json.loads(raw.decode("utf-8"))
        _nested_ok(data)
        return data
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError):
        return closed("pinned_snapshot_unavailable")
