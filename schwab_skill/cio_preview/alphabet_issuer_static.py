"""Bounded static Alphabet issuer candidate loader.

Reads only hardcoded allowlisted files under a canonical root. Hash and byte
pins are independent of any mutable manifest. Dynamic raw-source reading is
not mounted.
"""

from __future__ import annotations

import hashlib
import json
import stat
from pathlib import Path
from typing import Any

PREVIEW_ROOT = Path(__file__).resolve().parent
ALLOWLIST_ROOT = PREVIEW_ROOT / "out" / "alphabet"
CUTOFF = "2026-12-29"
CIK = "0001652044"
SCHEMA_ID = "research_alphabet_issuer_supplement_candidate_v1"
ISSUER_SCHEMA_ID = "public_alphabet_issuer_supplement_v1"
FILE_ATTRIBUTE_REPARSE_POINT = 0x400
MAX_READ_BYTES = 200_000
OLDER_UNKNOWN_ENDS = ("2024-09-30", "2024-06-30", "2024-03-31", "2023-12-31")
EXPECTED_ENDS = (
    "2026-09-30",
    "2026-06-30",
    "2026-03-31",
    "2025-12-31",
    "2025-09-30",
    "2025-06-30",
    "2025-03-31",
    "2024-12-31",
    "2024-09-30",
    "2024-06-30",
    "2024-03-31",
    "2023-12-31",
)
IDENTITY = {
    "GOOG": {
        "ticker": "GOOG",
        "share_class": "Class C",
        "class_label": "Alphabet Class C",
        "cik": CIK,
        "paired_ticker": "GOOGL",
    },
    "GOOGL": {
        "ticker": "GOOGL",
        "share_class": "Class A",
        "class_label": "Alphabet Class A",
        "cik": CIK,
        "paired_ticker": "GOOG",
    },
}
CANDIDATE_PINS = {
    "GOOG": {
        "name": "candidate-GOOG.json",
        "sha256": "3cb39f1cfdcdfd1caa6d679b3719b05284dd852dfe84cf31dd06be9428fb1212",
        "bytes": 105606,
    },
    "GOOGL": {
        "name": "candidate-GOOGL.json",
        "sha256": "e6ede68fdacdade9f523388ff11ad62a66271c97bcfeb89166e22761f1ac89d4",
        "bytes": 105607,
    },
}
ISSUER_PIN = {
    "name": "alphabet_issuer_supplement.json",
    "sha256": "7cabcd32e89fefca98e6f4cac0eaa94104eee84eb776bb41d506f7c8a095b4fe",
    "bytes": 124174,
}
SUPPLEMENT_REPORT_SHA256 = (
    "37e0ecb92c503c7d1825fe13425e98990bef7506b2e718373a4716d543d87364"
)
SUPPLEMENT_REPORT_BYTES = 6355
SUPPLEMENT_MANIFEST_SHA256 = (
    "109bd1178a86928efb147845ed02b8d815b01ae289c9076f56c4fa9f480ab481"
)
SUPPLEMENT_MANIFEST_BYTES = 3832
REQUIRED_TOP = (
    "schema_id",
    "read_only",
    "research_only",
    "promotion",
    "qualification",
    "status",
    "reason",
    "ticker",
    "as_of",
    "identity",
    "issuer_financials_shared",
    "paired_ticker",
    "rows",
    "quarters",
    "measured",
    "receipt_count",
    "debt_definition",
    "alpha",
    "consensus",
    "price",
    "trading_eligible",
    "production_integration",
    "pit_certified",
    "compatible_schemas",
    "mounted",
)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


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
        if current.parent == current:
            break
        current = current.parent
    return True


def closed_payload(
    *,
    ticker: str | None,
    as_of: str | None,
    status: str,
    reason: str,
) -> dict[str, Any]:
    return {
        "schema_id": SCHEMA_ID,
        "read_only": True,
        "research_only": True,
        "promotion": False,
        "qualification": False,
        "status": status,
        "reason": reason,
        "ticker": ticker or "",
        "as_of": as_of,
        "rows": [],
        "quarters": [],
        "alpha": None,
        "consensus": None,
        "price": None,
        "trading_eligible": False,
        "production_integration": False,
        "pit_certified": False,
        "abspath_omitted": True,
        "label": "Alphabet issuer direct reconciled candidate",
    }


def canonical_allowlisted(name: str) -> Path | None:
    if name not in {
        CANDIDATE_PINS["GOOG"]["name"],
        CANDIDATE_PINS["GOOGL"]["name"],
        ISSUER_PIN["name"],
    }:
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


def bounded_read(path: Path, expected_bytes: int) -> bytes | None:
    if expected_bytes <= 0 or expected_bytes > MAX_READ_BYTES:
        return None
    try:
        with path.open("rb") as handle:
            data = handle.read(expected_bytes + 1)
    except OSError:
        return None
    if len(data) != expected_bytes:
        return None
    return data


def load_pinned(pin: dict[str, Any]) -> dict[str, Any] | None:
    path = canonical_allowlisted(str(pin["name"]))
    if path is None:
        return None
    data = bounded_read(path, int(pin["bytes"]))
    if data is None or sha256_bytes(data) != pin["sha256"]:
        return None
    try:
        payload = json.loads(data.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError):
        return None
    if not isinstance(payload, dict):
        return None
    return payload


def issuer_closure_ok(payload: dict[str, Any]) -> bool:
    if payload.get("schema_id") != ISSUER_SCHEMA_ID:
        return False
    if payload.get("cik") != CIK or payload.get("as_of") != CUTOFF:
        return False
    if payload.get("receipt_count") != 78:
        return False
    if payload.get("measured") != {
        "revenue": 12,
        "operating_income": 12,
        "net_income": 12,
        "cash": 12,
        "debt": 8,
    }:
        return False
    if (
        payload.get("promotion") is not False
        or payload.get("pit_certified") is not False
    ):
        return False
    identities = payload.get("share_identities")
    if not isinstance(identities, list) or len(identities) != 2:
        return False
    by_ticker = {
        str(item.get("ticker")): item for item in identities if isinstance(item, dict)
    }
    if by_ticker.get("GOOGL", {}).get("share_class") != "Class A":
        return False
    return by_ticker.get("GOOG", {}).get("share_class") == "Class C"


def candidate_schema_ok(payload: dict[str, Any], ticker: str) -> bool:
    if any(key not in payload for key in REQUIRED_TOP):
        return False
    expected = IDENTITY[ticker]
    identity = payload.get("identity")
    if not isinstance(identity, dict):
        return False
    if payload.get("schema_id") != SCHEMA_ID:
        return False
    if payload.get("ticker") != ticker:
        return False
    if payload.get("as_of") != CUTOFF:
        return False
    if identity.get("ticker") != ticker:
        return False
    if identity.get("cik") != CIK:
        return False
    if identity.get("share_class") != expected["share_class"]:
        return False
    if identity.get("class_label") != expected["class_label"]:
        return False
    if payload.get("paired_ticker") != expected["paired_ticker"]:
        return False
    if payload.get("issuer_financials_shared") is not True:
        return False
    if payload.get("read_only") is not True or payload.get("research_only") is not True:
        return False
    if (
        payload.get("promotion") is not False
        or payload.get("qualification") is not False
    ):
        return False
    if payload.get("pit_certified") is not False:
        return False
    if payload.get("trading_eligible") is not False:
        return False
    if payload.get("production_integration") is not False:
        return False
    if payload.get("alpha") is not None or payload.get("price") is not None:
        return False
    if payload.get("consensus") is not None:
        return False
    if payload.get("receipt_count") != 78:
        return False
    if payload.get("measured") != {
        "revenue": 12,
        "operating_income": 12,
        "net_income": 12,
        "cash": 12,
        "debt": 8,
    }:
        return False
    if payload.get("status") != "partial":
        return False
    rows = payload.get("rows")
    quarters = payload.get("quarters")
    if not isinstance(rows, list) or not isinstance(quarters, list):
        return False
    if len(rows) != 12 or len(quarters) != 12:
        return False
    if [row.get("period_end") for row in rows] != list(EXPECTED_ENDS):
        return False
    if [row.get("end") for row in quarters] != list(EXPECTED_ENDS):
        return False
    q4 = next(row for row in rows if row.get("period_end") == "2025-12-31")
    receipts = (q4.get("receipts") or {}).get("revenue_usd") or []
    if q4.get("revenue_usd") != 113828000000:
        return False
    if not receipts or receipts[0].get("receipt_type") != "issuer_8k_ex99_1_unaudited":
        return False
    if receipts[0].get("audited") is not False:
        return False
    unknown = 0
    measured_debt = 0
    for row in rows:
        if row.get("debt_status") == "unknown":
            if row.get("debt_usd") is not None:
                return False
            unknown += 1
        elif row.get("debt_status") == "measured":
            measured_debt += 1
        else:
            return False
        if row.get("revenue_status") != "measured" or row.get("revenue_usd") is None:
            return False
    if unknown != 4 or measured_debt != 8:
        return False
    if [
        row.get("period_end") for row in rows if row.get("debt_status") == "unknown"
    ] != [
        "2024-09-30",
        "2024-06-30",
        "2024-03-31",
        "2023-12-31",
    ]:
        return False
    definition = str(payload.get("debt_definition") or "")
    if "excluding finance leases" not in definition:
        return False
    return "commercial paper" in definition


def build_alphabet_issuer(ticker: str, as_of: str | None = None) -> dict[str, Any]:
    cutoff = CUTOFF if as_of in {None, ""} else str(as_of)
    symbol = str(ticker or "").strip().upper()
    if symbol not in CANDIDATE_PINS:
        return closed_payload(
            ticker=None,
            as_of=cutoff,
            status="invalid",
            reason="ticker_not_reviewed",
        )
    if cutoff != CUTOFF:
        return closed_payload(
            ticker=symbol,
            as_of=cutoff,
            status="invalid",
            reason="cutoff_mismatch",
        )
    issuer = load_pinned(ISSUER_PIN)
    if issuer is None or not issuer_closure_ok(issuer):
        return closed_payload(
            ticker=symbol,
            as_of=CUTOFF,
            status="unavailable",
            reason="unavailable",
        )
    payload = load_pinned(CANDIDATE_PINS[symbol])
    if payload is None or not candidate_schema_ok(payload, symbol):
        return closed_payload(
            ticker=symbol,
            as_of=CUTOFF,
            status="unavailable",
            reason="unavailable",
        )
    served = json.loads(json.dumps(payload))
    served["label"] = "Alphabet issuer direct reconciled candidate"
    served["existing_googl_partial_route_replaced"] = False
    served["abspath_omitted"] = True
    return served
