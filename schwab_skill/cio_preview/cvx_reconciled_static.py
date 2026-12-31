"""Bounded static CVX reconciled-history loader.

Reads only the hardcoded allowlisted canonical JSON. Hash and byte pins
are independent of any mutable manifest. Dynamic companyfacts archive
reading is not mounted.
"""

from __future__ import annotations

import hashlib
import json
import stat
from pathlib import Path
from types import MappingProxyType
from typing import Any

PREVIEW_ROOT = Path(__file__).resolve().parent
ALLOWLIST_ROOT = PREVIEW_ROOT / "out" / "cvx"
PIN_NAME = "cvx_reconciled_result.json"
PIN_SHA256 = "2840c86ef68be7a99435f94cc3c7aa8e3bda8b1e936924e6752c9ded4388b027"
PIN_BYTES = 167111
CUTOFF = "2026-12-29"
TICKER = "CVX"
CIK = "0000093410"
SCHEMA_ID = "research_cvx_reconciled_operating_history_v1"
REVIEWED_HISTORY_SHA256 = (
    "38dfc550e9c6d221d0a58e88cb6271ab46a2cf64d07c13c439c07f9eb179e275"
)
FILE_ATTRIBUTE_REPARSE_POINT = 0x400
MAX_READ_BYTES = 200_000
DISK_READS = 0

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
EXPECTED_PERIODS = (
    "Q3",
    "Q2",
    "Q1",
    "Q4",
    "Q3",
    "Q2",
    "Q1",
    "Q4",
    "Q3",
    "Q2",
    "Q1",
    "Q4",
)
EXPECTED_REVENUES = (
    67798000000,
    70055000000,
    48607000000,
    46873000000,
    49726000000,
    44822000000,
    47610000000,
    52226000000,
    50669000000,
    51181000000,
    48716000000,
    47180000000,
)
EXPECTED_CONTRACT = (
    65237000000,
    67199000000,
    47556000000,
    45787000000,
    48169000000,
    44375000000,
    46101000000,
    48334000000,
    48926000000,
    49574000000,
    46580000000,
    48933000000,
)
TOP_KEYS = frozenset(
    {
        "alpha_claim",
        "as_of",
        "audience",
        "authorized",
        "backtest_eligible",
        "base_receipt_count",
        "caveats",
        "identity",
        "issuer_face_caption_blocker",
        "issuer_face_captions_available",
        "latest_yoy",
        "mapping_basis",
        "new_receipt_count",
        "ok",
        "operating_income_policy",
        "pit_certified",
        "pit_eligible",
        "promotion",
        "provenance",
        "quarter_count",
        "quarters",
        "read_only",
        "reason",
        "receipt_count",
        "receipts",
        "research_only",
        "reviewed_history_sha256",
        "reviewed_revenue_status",
        "schema_id",
        "status",
        "ticker",
        "trace_12q",
        "vintage",
    }
)
LINE_SPECS = {
    "us_gaap_revenues": {
        "tag": "Revenues",
        "taxonomy_label": "Revenues",
    },
    "us_gaap_contract_revenue_excluding_assessed_tax": {
        "tag": "RevenueFromContractWithCustomerExcludingAssessedTax",
        "taxonomy_label": "Revenue from Contract with Customer, Excluding Assessed Tax",
    },
}
PATH_MARKERS = (
    "D:/",
    "D:\\",
    "TradingBot",
    "companyfacts.zip",
    "schwab_skill",
    ":\\",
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
        "quarters": [],
        "trace_12q": [],
        "receipts": [],
        "receipt_count": 0,
        "alpha_claim": False,
        "pit_certified": False,
        "trading_eligible": False,
        "production_integration": False,
        "abspath_omitted": True,
        "original_base_route": "Unknown",
        "label": "CVX distinct tagged revenue measures",
    }


def canonical_allowlisted() -> Path | None:
    name = PIN_NAME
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
    global DISK_READS
    if expected_bytes <= 0 or expected_bytes > MAX_READ_BYTES:
        return None
    try:
        with path.open("rb") as handle:
            DISK_READS += 1
            data = handle.read(expected_bytes + 1)
    except OSError:
        return None
    if len(data) != expected_bytes:
        return None
    return data


def contains_path_leak(value: Any) -> bool:
    if isinstance(value, dict):
        return any(contains_path_leak(item) for item in value.values())
    if isinstance(value, list):
        return any(contains_path_leak(item) for item in value)
    if isinstance(value, str):
        return any(marker in value for marker in PATH_MARKERS)
    return False


def deep_freeze(value: Any) -> Any:
    if isinstance(value, dict):
        return MappingProxyType({key: deep_freeze(item) for key, item in value.items()})
    if isinstance(value, list):
        return tuple(deep_freeze(item) for item in value)
    return value


def thaw(value: Any) -> Any:
    if isinstance(value, MappingProxyType):
        return {key: thaw(item) for key, item in value.items()}
    if isinstance(value, tuple):
        return [thaw(item) for item in value]
    return value


def line_ok(row: Any, line_id: str, expected_raw: int, end: str) -> bool:
    if not isinstance(row, dict):
        return False
    spec = LINE_SPECS[line_id]
    if row.get("line_id") != line_id:
        return False
    if row.get("tag") != spec["tag"] or row.get("taxonomy_label") != spec["taxonomy_label"]:
        return False
    if row.get("issuer_face_caption") is not None:
        return False
    if row.get("status") != "measured" or row.get("raw") != expected_raw:
        return False
    if row.get("end") != end or row.get("raw_unit") != "USD":
        return False
    millions = expected_raw // 1_000_000
    if row.get("usd_millions") != str(millions):
        return False
    provenance = row.get("provenance")
    if not isinstance(provenance, dict):
        return False
    return provenance.get("tag") == spec["tag"]


def quarter_ok(row: Any, index: int) -> bool:
    if not isinstance(row, dict):
        return False
    end = EXPECTED_ENDS[index]
    period = EXPECTED_PERIODS[index]
    if row.get("end") != end or row.get("fiscal_period") != period:
        return False
    derived = period == "Q4"
    if row.get("derived") is not derived:
        return False
    lines = row.get("revenue_lines")
    if not isinstance(lines, dict) or set(lines) != set(LINE_SPECS):
        return False
    if not line_ok(lines["us_gaap_revenues"], "us_gaap_revenues", EXPECTED_REVENUES[index], end):
        return False
    if not line_ok(
        lines["us_gaap_contract_revenue_excluding_assessed_tax"],
        "us_gaap_contract_revenue_excluding_assessed_tax",
        EXPECTED_CONTRACT[index],
        end,
    ):
        return False
    revenue = row.get("revenue")
    if not line_ok(revenue, "us_gaap_revenues", EXPECTED_REVENUES[index], end):
        return False
    operating_income = row.get("operating_income")
    operating_margin = row.get("operating_margin")
    if not isinstance(operating_income, dict) or not isinstance(operating_margin, dict):
        return False
    expected_oi_reason = (
        "q4_derivation_unavailable" if derived else "original_quarterly_fact_unavailable"
    )
    if operating_income.get("status") != "unmeasured":
        return False
    if operating_income.get("raw") is not None or operating_income.get("value") is not None:
        return False
    if operating_income.get("reason") != expected_oi_reason:
        return False
    if operating_margin.get("status") != "unmeasured":
        return False
    if operating_margin.get("raw") is not None or operating_margin.get("value") is not None:
        return False
    return operating_margin.get("reason") == "operating_margin_unavailable"


def receipt_ok(row: Any) -> bool:
    if not isinstance(row, dict):
        return False
    for key in ("accn", "tag", "filed"):
        if not isinstance(row.get(key), str) or not row.get(key):
            return False
    accepted = row.get("accepted_at")
    if accepted is not None and not isinstance(accepted, str):
        return False
    return row.get("pit_eligible") is False


def canonical_object_ok(payload: dict[str, Any]) -> bool:
    if set(payload) != TOP_KEYS:
        return False
    if payload.get("schema_id") != SCHEMA_ID:
        return False
    if payload.get("ticker") != TICKER or payload.get("as_of") != CUTOFF:
        return False
    if payload.get("status") != "ok" or payload.get("reason") is not None:
        return False
    if payload.get("ok") is not True or payload.get("authorized") is not True:
        return False
    if payload.get("audience") != "operator":
        return False
    if payload.get("read_only") is not True or payload.get("research_only") is not True:
        return False
    if payload.get("promotion") is not False or payload.get("alpha_claim") is not False:
        return False
    if payload.get("pit_certified") is not False or payload.get("pit_eligible") is not False:
        return False
    if payload.get("backtest_eligible") is not False:
        return False
    if payload.get("issuer_face_captions_available") is not False:
        return False
    if payload.get("issuer_face_caption_blocker") != (
        "original_cvx_html_filings_not_in_local_cache"
    ):
        return False
    if payload.get("mapping_basis") != "original_companyfacts_tag_and_taxonomy_label":
        return False
    if payload.get("operating_income_policy") != (
        "unknown_no_issuer_operating_income_concept"
    ):
        return False
    if payload.get("reviewed_history_sha256") != REVIEWED_HISTORY_SHA256:
        return False
    if payload.get("reviewed_revenue_status") != "alias_same_period_conflict":
        return False
    if payload.get("vintage") != "latest_vintage_non_pit":
        return False
    identity = payload.get("identity")
    if not isinstance(identity, dict):
        return False
    if identity.get("ticker") != TICKER or identity.get("cik") != CIK:
        return False
    if identity.get("entity_name") != "Chevron Corp":
        return False
    if identity.get("status") != "measured":
        return False
    provenance = payload.get("provenance")
    if not isinstance(provenance, dict) or provenance.get("abspath_omitted") is not True:
        return False
    if provenance.get("reviewed_cvx_sha256") != REVIEWED_HISTORY_SHA256:
        return False
    if payload.get("quarter_count") != 12 or payload.get("receipt_count") != 75:
        return False
    if payload.get("base_receipt_count") != 45 or payload.get("new_receipt_count") != 30:
        return False
    quarters = payload.get("quarters")
    if not isinstance(quarters, list) or len(quarters) != 12:
        return False
    if not all(quarter_ok(row, index) for index, row in enumerate(quarters)):
        return False
    inversion = quarters[11]
    revenues = inversion["revenue_lines"]["us_gaap_revenues"]["raw"]
    contract = inversion["revenue_lines"][
        "us_gaap_contract_revenue_excluding_assessed_tax"
    ]["raw"]
    if not (revenues == 47180000000 and contract == 48933000000 and revenues < contract):
        return False
    trace = payload.get("trace_12q")
    if not isinstance(trace, list) or len(trace) != 12:
        return False
    for index, row in enumerate(trace):
        if not isinstance(row, dict):
            return False
        if row.get("end") != EXPECTED_ENDS[index]:
            return False
        if row.get("fiscal_period") != EXPECTED_PERIODS[index]:
            return False
        if row.get("us_gaap_revenues") != EXPECTED_REVENUES[index]:
            return False
        if row.get("us_gaap_contract_revenue_excluding_assessed_tax") != EXPECTED_CONTRACT[index]:
            return False
        if row.get("operating_income") is not None:
            return False
    latest_yoy = payload.get("latest_yoy")
    if not isinstance(latest_yoy, dict):
        return False
    if latest_yoy.get("current_end") != "2026-09-30":
        return False
    if latest_yoy.get("prior_end") != "2025-09-30":
        return False
    revenues_yoy = latest_yoy.get("us_gaap_revenues")
    contract_yoy = latest_yoy.get("us_gaap_contract_revenue_excluding_assessed_tax")
    if not isinstance(revenues_yoy, dict) or not isinstance(contract_yoy, dict):
        return False
    if revenues_yoy.get("current_raw") != 67798000000:
        return False
    if revenues_yoy.get("prior_raw") != 49726000000:
        return False
    if revenues_yoy.get("ratio") != "0.3634316051964766922736596549":
        return False
    if contract_yoy.get("current_raw") != 65237000000:
        return False
    if contract_yoy.get("prior_raw") != 48169000000:
        return False
    if contract_yoy.get("ratio") != "0.3543357761215719653719196994":
        return False
    receipts = payload.get("receipts")
    if not isinstance(receipts, list) or len(receipts) != 75:
        return False
    if not all(receipt_ok(row) for row in receipts):
        return False
    latest_receipt = receipts[0]
    if latest_receipt.get("accn") != "0000093410-26-000200":
        return False
    if latest_receipt.get("filed") != "2026-11-05":
        return False
    if latest_receipt.get("accepted_at") != "2026-11-05T16:20:55.000Z":
        return False
    caveats = payload.get("caveats")
    if not isinstance(caveats, list) or len(caveats) != 7:
        return False
    if "distinct tagged measures" not in str(caveats[2]):
        return False
    return not contains_path_leak(payload)


def load_canonical() -> Any | None:
    path = canonical_allowlisted()
    if path is None:
        return None
    data = bounded_read(path, PIN_BYTES)
    if data is None or sha256_bytes(data) != PIN_SHA256:
        return None
    try:
        payload = json.loads(data.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError):
        return None
    if not isinstance(payload, dict) or not canonical_object_ok(payload):
        return None
    return deep_freeze(payload)


def assemble_cvx_reconciled(ticker: str, as_of: str) -> dict[str, Any]:
    symbol = str(ticker or "").strip().upper()
    cutoff = str(as_of or "").strip()
    if symbol != TICKER:
        return closed_payload(
            ticker=symbol or None,
            as_of=cutoff or None,
            status="unavailable",
            reason="ticker_not_reviewed",
        )
    if cutoff != CUTOFF:
        return closed_payload(
            ticker=TICKER,
            as_of=cutoff or None,
            status="unavailable",
            reason="as_of_must_be_fixed_cutoff",
        )
    frozen = load_canonical()
    if frozen is None:
        return closed_payload(
            ticker=TICKER,
            as_of=CUTOFF,
            status="unavailable",
            reason="canonical_static_unavailable",
        )
    return thaw(frozen)
