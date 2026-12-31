"""Pinned Census MARTS retail and food services sales from original raw bytes.

Read-only. Parse only the first sales section. Seasonal factors are excluded.
Raw header does not state seasonal adjustment or units. Labels follow
independently verified official Census parent-table semantics.
Latest vintage after cutoff, not PIT. Not a promotion or causal claim.
"""

from __future__ import annotations

import hashlib
import json
import stat
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path
from typing import Any

PREVIEW_ROOT = Path(__file__).resolve().parent
DATA_ROOT = PREVIEW_ROOT / "data" / "census_retail"
CUTOFF = "2026-12-29"
SCHEMA_ID = "research_retail_sales_v1"
FILE_ATTRIBUTE_REPARSE_POINT = 0x400
MAX_READ = 16_384
RETRIEVAL_UTC = "2026-12-30T19:27:18.433Z"
ATTEMPT_STARTED_UTC = "2026-12-30T19:27:18.008Z"
SOURCE_URL = "https://www.census.gov/retail/marts/www/adv44X72.txt"
PARENT_TABLE_URL = "https://www.census.gov/retail/marts/www/timeseries.html"
MARTS_URL = "https://www.census.gov/retail/index.html"
RAW_SHA256 = "99d36a31d52401e0da311bdf780155db0680f11228031b1552673ae90f596eec"
RAW_BYTES = 9345
ATTEMPT_SHA256 = "3a23a3c4212dc9e39295a2ee91e3e4a12a16d5856b7bda68bd6b2c929e4946c0"
ATTEMPT_BYTES = 444
RECEIPT_SHA256 = "d8219a541245875eb9dfda9be57e605266bf6206e0a4897d12443cdd5df41816"
RECEIPT_BYTES = 635
ZIP_SHA256 = "ee8d5ae30c1294fb5d5b48b6e89d07cf800be3d8055763b43892599ac818a17d"
ZIP_BYTES = 16524
MONTHS = ("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC")
MONTH_NUM = {name: f"{index:02d}" for index, name in enumerate(MONTHS, start=1)}
LATEST_PERIOD = "2026-11"
PRIOR_MONTH = "2026-10"
YEAR_AGO = "2025-11"
WINDOW_START = "2024-01"
OMITTED_SYNTHETIC_FIXTURES = (
    "fixtures/synthetic_ambiguous.txt",
    "fixtures/synthetic_dup_year.txt",
    "fixtures/synthetic_interior_gap.txt",
    "fixtures/synthetic_ok.txt",
    "fixtures/synthetic_seasonal_only.txt",
)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def is_reparse(path: Path) -> bool:
    try:
        info = path.lstat()
    except OSError:
        return True
    if path.is_symlink() or stat.S_ISLNK(info.st_mode):
        return True
    attrs = int(getattr(info, "st_file_attributes", 0) or 0)
    return bool(attrs & FILE_ATTRIBUTE_REPARSE_POINT)


def closed_payload(*, status: str, reason: str, as_of: str | None) -> dict[str, Any]:
    return {
        "schema_id": SCHEMA_ID,
        "status": status,
        "reason": reason,
        "as_of": as_of,
        "authorized": False,
        "promotion": False,
        "qualification": False,
        "causal_claim": False,
        "predictive_claim": False,
        "alpha_claim": False,
        "read_only": True,
        "research_only": True,
        "pit_certified": False,
        "latest_vintage_not_pit": True,
        "publication_clock_verified": False,
        "revision_clock_verified": False,
        "abspath_omitted": True,
        "months": [],
    }


def _canonical_name(name: str) -> Path | None:
    if name not in {"adv44X72.raw.bin", "attempt.marker.json", "receipt.json"}:
        return None
    if "/" in name or "\\" in name or name != Path(name).name:
        return None
    candidate = DATA_ROOT / name
    try:
        if is_reparse(DATA_ROOT) or is_reparse(candidate):
            return None
        candidate.resolve().relative_to(DATA_ROOT.resolve())
    except (OSError, ValueError):
        return None
    return candidate


def read_pinned(name: str, digest: str, size: int) -> bytes | None:
    path = _canonical_name(name)
    if path is None:
        return None
    try:
        data = path.read_bytes()
    except OSError:
        return None
    if len(data) != size or len(data) > MAX_READ:
        return None
    if sha256_bytes(data) != digest:
        return None
    return data


def load_all_pins() -> dict[str, bytes] | None:
    raw = read_pinned("adv44X72.raw.bin", RAW_SHA256, RAW_BYTES)
    attempt = read_pinned("attempt.marker.json", ATTEMPT_SHA256, ATTEMPT_BYTES)
    receipt = read_pinned("receipt.json", RECEIPT_SHA256, RECEIPT_BYTES)
    if raw is None or attempt is None or receipt is None:
        return None
    return {
        "adv44X72.raw.bin": raw,
        "attempt.marker.json": attempt,
        "receipt.json": receipt,
    }


def _positive_millions(value: str) -> Decimal | None:
    try:
        number = Decimal(value)
    except (InvalidOperation, ValueError):
        return None
    if not number.is_finite() or number <= 0:
        return None
    if number != number.to_integral_value():
        return None
    return number


def billions_text(millions: Decimal) -> str:
    return f"{(millions / Decimal(1000)):.3f}"


def signed_pct(numer: Decimal, denom: Decimal) -> str:
    pct = ((numer / denom) - Decimal(1)) * Decimal(100)
    quantized = pct.quantize(Decimal("0.00000001"), rounding=ROUND_HALF_UP)
    text = f"{quantized:.8f}"
    if quantized > 0:
        return f"+{text}"
    return text


def parse_sales_section(raw: bytes) -> dict[str, Any] | None:
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        return None
    lines = text.splitlines()
    if not lines or lines[0].strip() != "RETAIL & FOOD SERVICES":
        return None
    header: list[str] | None = None
    sales: dict[tuple[str, str], str] = {}
    saw_seasonal = False
    for line in lines[1:]:
        stripped = line.strip()
        if stripped == "SEASONAL FACTORS":
            saw_seasonal = True
            break
        parts = stripped.split()
        if not parts:
            continue
        if parts[0] == "YEAR":
            if header is not None or tuple(parts[1:]) != MONTHS:
                return None
            header = parts[1:]
            continue
        if header is None:
            continue
        year = parts[0]
        if not year.isdigit() or len(year) != 4:
            return None
        values = parts[1:]
        if year == "2026":
            if len(values) != 11:
                return None
        elif len(values) != 12:
            return None
        for month, value in zip(header, values, strict=False):
            key = (year, month)
            if key in sales:
                return None
            if _positive_millions(value) is None:
                return None
            sales[key] = value
    if not saw_seasonal or header is None:
        return None
    if ("2026", "DEC") in sales:
        return None
    window: list[dict[str, Any]] = []
    for year in ("2024", "2025", "2026"):
        for month in MONTHS:
            if year == "2026" and month == "DEC":
                continue
            raw_value = sales.get((year, month))
            if raw_value is None:
                return None
            millions = _positive_millions(raw_value)
            if millions is None:
                return None
            window.append(
                {
                    "period": f"{year}-{MONTH_NUM[month]}",
                    "year": year,
                    "month": month,
                    "sales_millions_usd": int(millions),
                    "sales_billions_usd": billions_text(millions),
                    "unit_raw": "millions_usd",
                    "unit_display": "USD billions",
                }
            )
    if len(window) != 35 or window[0]["period"] != WINDOW_START or window[-1]["period"] != LATEST_PERIOD:
        return None
    return {"months": window, "december_2026_present": False, "seasonal_factors_parsed": False}


def digest_payload(payload: dict[str, Any]) -> str:
    body = {key: value for key, value in payload.items() if key != "payload_digest"}
    blob = json.dumps(body, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return sha256_bytes(blob)


def assemble_retail_sales(as_of: str) -> dict[str, Any]:
    if as_of != CUTOFF:
        return closed_payload(status="invalid", reason="cutoff_mismatch", as_of=as_of)
    loaded = load_all_pins()
    if loaded is None:
        return closed_payload(status="unavailable", reason="pin_mismatch", as_of=as_of)
    try:
        receipt = json.loads(loaded["receipt.json"].decode("utf-8"))
        attempt = json.loads(loaded["attempt.marker.json"].decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return closed_payload(status="unavailable", reason="receipt_mismatch", as_of=as_of)
    if receipt.get("http_status") != 200 or receipt.get("method") != "GET":
        return closed_payload(status="unavailable", reason="receipt_mismatch", as_of=as_of)
    if receipt.get("retrieval_utc") != RETRIEVAL_UTC or receipt.get("url") != SOURCE_URL:
        return closed_payload(status="unavailable", reason="receipt_mismatch", as_of=as_of)
    if receipt.get("sha256") != RAW_SHA256 or receipt.get("bytes") != RAW_BYTES:
        return closed_payload(status="unavailable", reason="receipt_mismatch", as_of=as_of)
    if attempt.get("url") != SOURCE_URL or attempt.get("method") != "GET":
        return closed_payload(status="unavailable", reason="receipt_mismatch", as_of=as_of)
    parsed = parse_sales_section(loaded["adv44X72.raw.bin"])
    if parsed is None:
        return closed_payload(status="unavailable", reason="parse_failed", as_of=as_of)
    by_period = {row["period"]: row for row in parsed["months"]}
    latest = by_period[LATEST_PERIOD]
    prior = by_period[PRIOR_MONTH]
    year_ago = by_period[YEAR_AGO]
    latest_m = Decimal(latest["sales_millions_usd"])
    prior_m = Decimal(prior["sales_millions_usd"])
    year_m = Decimal(year_ago["sales_millions_usd"])
    billions = [Decimal(row["sales_billions_usd"]) for row in parsed["months"]]
    payload: dict[str, Any] = {
        "schema_id": SCHEMA_ID,
        "status": "ok",
        "reason": None,
        "as_of": CUTOFF,
        "authorized": True,
        "promotion": False,
        "qualification": False,
        "causal_claim": False,
        "predictive_claim": False,
        "alpha_claim": False,
        "read_only": True,
        "research_only": True,
        "pit_certified": False,
        "latest_vintage_not_pit": True,
        "vintage": "latest_retrieved_after_cutoff_not_pit",
        "publication_clock_verified": False,
        "revision_clock_verified": False,
        "publication_revision": "unknown",
        "raw_header_states_sa_or_units": False,
        "parent_table_semantics_verified": True,
        "seasonal_adjustment": "seasonally_adjusted_holiday_trading_day",
        "nominal_not_real": True,
        "real_inflation_adjusted": False,
        "raw_table_unit": "millions_usd",
        "display_unit": "USD billions",
        "change_unit": "percent",
        "forward_fill": False,
        "seasonal_factors_used": False,
        "network": False,
        "http_status": 200,
        "method": "GET",
        "source_url": SOURCE_URL,
        "parent_table_url": PARENT_TABLE_URL,
        "marts_url": MARTS_URL,
        "retrieval_utc": RETRIEVAL_UTC,
        "attempt_started_utc": ATTEMPT_STARTED_UTC,
        "observation_cutoff": CUTOFF,
        "observation_period_latest": LATEST_PERIOD,
        "window_start": WINDOW_START,
        "matched_months": 35,
        "december_2026_present": False,
        "full_transfer_test_bundle_verified": False,
        "omitted_synthetic_fixtures": list(OMITTED_SYNTHETIC_FIXTURES),
        "source_pins": {
            "zip": {"sha256": ZIP_SHA256, "bytes": ZIP_BYTES},
            "raw": {"sha256": RAW_SHA256, "bytes": RAW_BYTES},
            "attempt": {"sha256": ATTEMPT_SHA256, "bytes": ATTEMPT_BYTES},
            "receipt": {"sha256": RECEIPT_SHA256, "bytes": RECEIPT_BYTES},
        },
        "latest": {
            "period": LATEST_PERIOD,
            "sales_millions_usd": latest["sales_millions_usd"],
            "sales_billions_usd": latest["sales_billions_usd"],
            "prior_period": PRIOR_MONTH,
            "prior_sales_millions_usd": prior["sales_millions_usd"],
            "prior_sales_billions_usd": prior["sales_billions_usd"],
            "year_ago_period": YEAR_AGO,
            "year_ago_sales_millions_usd": year_ago["sales_millions_usd"],
            "year_ago_sales_billions_usd": year_ago["sales_billions_usd"],
            "mom_pct": signed_pct(latest_m, prior_m),
            "yoy_pct": signed_pct(latest_m, year_m),
            "mom_denominator_period": PRIOR_MONTH,
            "yoy_denominator_period": YEAR_AGO,
            "mom_denominator_billions_usd": prior["sales_billions_usd"],
            "yoy_denominator_billions_usd": year_ago["sales_billions_usd"],
        },
        "coverage": {
            "window_months_expected": 35,
            "window_months_present": 35,
            "mom_denominator_coverage": "2026-10 present",
            "yoy_denominator_coverage": "2025-11 present",
            "december_2026": "absent",
        },
        "chart": {
            "months": [row["period"] for row in parsed["months"]],
            "y_min_billions_usd": f"{min(billions):.3f}",
            "y_max_billions_usd": f"{max(billions):.3f}",
            "y_unit": "USD billions",
            "x_unit": "month",
        },
        "months": parsed["months"],
        "label": "Descriptive Census retail and food services sales",
        "caveats": [
            "Raw MARTS header does not itself state seasonal adjustment or units.",
            "Official Census parent-table semantics: seasonally adjusted, including holiday and trading-day adjustment; millions of dollars; nominal, not real sales.",
            "Latest vintage retrieved after cutoff 2026-12-29; not PIT or as-known-at-cutoff.",
            "Publication and revision clocks are unknown.",
            "December 2026 is absent from the pinned vintage.",
            "Seasonal-factor section was not parsed.",
            "Transfer manifest lists five synthetic fixtures omitted from the ZIP; full test-bundle verification is not claimed.",
            "Not a promotion, causal, predictive, or alpha claim.",
        ],
        "abspath_omitted": True,
        "payload_digest": None,
    }
    payload["payload_digest"] = digest_payload(payload)
    return payload
