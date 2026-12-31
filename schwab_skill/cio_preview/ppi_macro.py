"""Pinned BLS PPI final-demand prints from original raw and sanitized receipt.

Read-only. Series bases differ; never compare level spreads.
Computed SA YoY is not published NSA YoY. Latest vintage after cutoff, not PIT.
Sanitized receipt does not reconstruct original retries.
"""

from __future__ import annotations

import hashlib
import json
import stat
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path
from typing import Any

PREVIEW_ROOT = Path(__file__).resolve().parent
DATA_ROOT = PREVIEW_ROOT / "data" / "bls_ppi"
CUTOFF = "2026-12-29"
SCHEMA_ID = "research_ppi_macro_v1"
FILE_ATTRIBUTE_REPARSE_POINT = 0x400
MAX_READ = 16_384
RETRIEVAL_UTC = "2026-12-30T19:52:55.719Z"
RELEASE_OBSERVED_UTC = "2026-12-15T13:30:00Z"
ENDPOINT = "https://api.bls.gov/publicAPI/v2/timeseries/data/"
REQUEST_BODY = '{"seriesid":["WPSFD4","WPSFD49116"],"startyear":"2024","endyear":"2026"}'
REQUEST_BODY_SHA256 = "a3e44ea9c720c5bf278a4445fd116e23ac19637696881c37e4097a4390b10e90"
RAW_SHA256 = "6aa9b8091356283cdfab60666bd9ac6639e2273be8eebbf17949312a64c47879"
RAW_BYTES = 7338
RECEIPT_SHA256 = "ca1184e6b682374c340044f174f3517d0d3a74c0183593b0a776f8412a0513a6"
RECEIPT_BYTES = 1634
ZIP_SHA256 = "5c64a3932feaffeb069031b16e5acac0065b48354504d33dae39cf3d25327597"
ZIP_BYTES = 2034
OPAQUE_ORIGINAL_RECEIPT_SHA256 = "6cfbd627d802721b07525ed0c0efba3b9abef4e1137700567da27b7b9fd34815"
OPAQUE_ORIGINAL_RECEIPT_BYTES = 2293
SERIES_FD = "WPSFD4"
SERIES_CORE = "WPSFD49116"
LATEST_PERIOD = "2026-11"
PRIOR_MONTH = "2026-10"
YEAR_AGO = "2025-11"
PRELIM_PERIODS = ("2026-08", "2026-09", "2026-10", "2026-11")
SOURCE_URL = "https://www.bls.gov/ppi/"
METADATA_URL = "https://www.bls.gov/web/ppi/ppi-fdidsf.htm"
SERIES_FD_URL = "https://data.bls.gov/timeseries/WPSFD4"
SERIES_CORE_URL = "https://data.bls.gov/timeseries/WPSFD49116"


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
    if name not in {"bls_timeseries_raw.bin", "PUBLIC_RECEIPT.json"}:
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
    raw = read_pinned("bls_timeseries_raw.bin", RAW_SHA256, RAW_BYTES)
    receipt = read_pinned("PUBLIC_RECEIPT.json", RECEIPT_SHA256, RECEIPT_BYTES)
    if raw is None or receipt is None:
        return None
    return {"bls_timeseries_raw.bin": raw, "PUBLIC_RECEIPT.json": receipt}


def _period_key(year: str, period: str) -> str | None:
    if not period.startswith("M") or len(period) != 3:
        return None
    month = period[1:]
    if not year.isdigit() or not month.isdigit():
        return None
    return f"{year}-{month}"


def _finite_index(value: Any) -> Decimal | None:
    if not isinstance(value, str) or value in {"", "-"}:
        return None
    try:
        number = Decimal(value)
    except (InvalidOperation, ValueError):
        return None
    if not number.is_finite() or number <= 0:
        return None
    return number


def signed_pct(numer: Decimal, denom: Decimal) -> str:
    pct = ((numer / denom) - Decimal(1)) * Decimal(100)
    quantized = pct.quantize(Decimal("0.00000001"), rounding=ROUND_HALF_UP)
    text = f"{quantized:.8f}"
    if quantized > 0:
        return f"+{text}"
    return text


def parse_raw(raw: bytes) -> dict[str, Any] | None:
    if b"\r" in raw:
        return None
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None
    if not isinstance(payload, dict) or payload.get("status") != "REQUEST_SUCCEEDED":
        return None
    results = payload.get("Results")
    if not isinstance(results, dict):
        return None
    series_rows = results.get("series")
    if not isinstance(series_rows, list) or len(series_rows) != 2:
        return None
    parsed: dict[str, dict[str, dict[str, Any]]] = {}
    for item in series_rows:
        if not isinstance(item, dict):
            return None
        series_id = item.get("seriesID")
        if series_id not in {SERIES_FD, SERIES_CORE} or series_id in parsed:
            return None
        data = item.get("data")
        if not isinstance(data, list) or len(data) != 35:
            return None
        by_period: dict[str, dict[str, Any]] = {}
        for row in data:
            if not isinstance(row, dict):
                return None
            key = _period_key(str(row.get("year") or ""), str(row.get("period") or ""))
            if key is None or key in by_period:
                return None
            footnotes = row.get("footnotes")
            if not isinstance(footnotes, list):
                return None
            codes = [note.get("code") for note in footnotes if isinstance(note, dict)]
            index = _finite_index(row.get("value"))
            if index is None:
                return None
            preliminary = "P" in codes
            if preliminary != (key in PRELIM_PERIODS):
                return None
            by_period[key] = {
                "period": key,
                "index": format(index, "f"),
                "preliminary": preliminary,
                "latest": row.get("latest") == "true",
            }
        parsed[str(series_id)] = by_period
    if set(parsed) != {SERIES_FD, SERIES_CORE}:
        return None
    months = sorted(parsed[SERIES_FD])
    if months != sorted(parsed[SERIES_CORE]) or len(months) != 35:
        return None
    if months[0] != "2024-01" or months[-1] != LATEST_PERIOD:
        return None
    return {"months": months, "series": parsed}


def digest_payload(payload: dict[str, Any]) -> str:
    body = {key: value for key, value in payload.items() if key != "payload_digest"}
    blob = json.dumps(body, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return sha256_bytes(blob)


def assemble_ppi_macro(as_of: str) -> dict[str, Any]:
    if as_of != CUTOFF:
        return closed_payload(status="invalid", reason="cutoff_mismatch", as_of=as_of)
    loaded = load_all_pins()
    if loaded is None:
        return closed_payload(status="unavailable", reason="pin_mismatch", as_of=as_of)
    try:
        receipt = json.loads(loaded["PUBLIC_RECEIPT.json"].decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return closed_payload(status="unavailable", reason="receipt_mismatch", as_of=as_of)
    if receipt.get("http_status") != 200:
        return closed_payload(status="unavailable", reason="receipt_mismatch", as_of=as_of)
    if receipt.get("retrieval_utc") != RETRIEVAL_UTC:
        return closed_payload(status="unavailable", reason="receipt_mismatch", as_of=as_of)
    request = receipt.get("request") if isinstance(receipt.get("request"), dict) else {}
    if request.get("method") != "POST" or request.get("url") != ENDPOINT:
        return closed_payload(status="unavailable", reason="receipt_mismatch", as_of=as_of)
    if request.get("body_sha256") != REQUEST_BODY_SHA256 or request.get("body_utf8") != REQUEST_BODY:
        return closed_payload(status="unavailable", reason="receipt_mismatch", as_of=as_of)
    if receipt.get("raw_sha256") != RAW_SHA256 or receipt.get("raw_length") != RAW_BYTES:
        return closed_payload(status="unavailable", reason="receipt_mismatch", as_of=as_of)
    redaction = receipt.get("redaction") if isinstance(receipt.get("redaction"), dict) else {}
    if redaction.get("source_original_receipt_sha256") != OPAQUE_ORIGINAL_RECEIPT_SHA256:
        return closed_payload(status="unavailable", reason="receipt_mismatch", as_of=as_of)
    parsed = parse_raw(loaded["bls_timeseries_raw.bin"])
    if parsed is None:
        return closed_payload(status="unavailable", reason="parse_failed", as_of=as_of)
    months = []
    for period in parsed["months"]:
        fd = parsed["series"][SERIES_FD][period]
        core = parsed["series"][SERIES_CORE][period]
        months.append(
            {
                "period": period,
                "final_demand_index": fd["index"],
                "core_index": core["index"],
                "final_demand_preliminary": fd["preliminary"],
                "core_preliminary": core["preliminary"],
                "unit": "index",
            }
        )
    by_period = {row["period"]: row for row in months}
    latest = by_period[LATEST_PERIOD]
    prior = by_period[PRIOR_MONTH]
    year_ago = by_period[YEAR_AGO]
    fd_latest = Decimal(latest["final_demand_index"])
    core_latest = Decimal(latest["core_index"])
    fd_prior = Decimal(prior["final_demand_index"])
    core_prior = Decimal(prior["core_index"])
    fd_year = Decimal(year_ago["final_demand_index"])
    core_year = Decimal(year_ago["core_index"])
    fd_values = [Decimal(row["final_demand_index"]) for row in months]
    core_values = [Decimal(row["core_index"]) for row in months]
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
        "historical_point_publication_revision": "unknown",
        "retries_reconstructed_from_sanitized_receipt": False,
        "original_receipt_transferred": False,
        "opaque_original_receipt_sha256": OPAQUE_ORIGINAL_RECEIPT_SHA256,
        "opaque_original_receipt_bytes": OPAQUE_ORIGINAL_RECEIPT_BYTES,
        "seasonal_adjustment": "seasonally_adjusted",
        "unit": "index",
        "bases_differ": True,
        "level_spread_comparable": False,
        "computed_sa_yoy_not_published_nsa_yoy": True,
        "forward_fill": False,
        "network": False,
        "http_status": 200,
        "method": "POST",
        "endpoint": ENDPOINT,
        "retrieval_utc": RETRIEVAL_UTC,
        "official_release_observed_utc": RELEASE_OBSERVED_UTC,
        "observation_cutoff": CUTOFF,
        "observation_period_latest": LATEST_PERIOD,
        "request_body_sha256": REQUEST_BODY_SHA256,
        "series": [
            {
                "id": SERIES_FD,
                "label": "PPI final demand",
                "seasonal_adjustment": "seasonally_adjusted",
                "base": "Nov 2009=100",
                "unit": "index",
            },
            {
                "id": SERIES_CORE,
                "label": "PPI final demand less foods, energy, and trade services",
                "seasonal_adjustment": "seasonally_adjusted",
                "base": "Aug 2013=100",
                "unit": "index",
            },
        ],
        "matched_months": 35,
        "preliminary_periods": list(PRELIM_PERIODS),
        "official_links": [SOURCE_URL, METADATA_URL, SERIES_FD_URL, SERIES_CORE_URL],
        "source_pins": {
            "zip": {"sha256": ZIP_SHA256, "bytes": ZIP_BYTES},
            "raw": {"sha256": RAW_SHA256, "bytes": RAW_BYTES},
            "sanitized_receipt": {"sha256": RECEIPT_SHA256, "bytes": RECEIPT_BYTES},
        },
        "latest": {
            "period": LATEST_PERIOD,
            "final_demand_index": latest["final_demand_index"],
            "core_index": latest["core_index"],
            "final_demand_preliminary": True,
            "core_preliminary": True,
            "prior_period": PRIOR_MONTH,
            "prior_final_demand_index": prior["final_demand_index"],
            "prior_core_index": prior["core_index"],
            "year_ago_period": YEAR_AGO,
            "year_ago_final_demand_index": year_ago["final_demand_index"],
            "year_ago_core_index": year_ago["core_index"],
            "final_demand_mom_pct": signed_pct(fd_latest, fd_prior),
            "core_mom_pct": signed_pct(core_latest, core_prior),
            "final_demand_sa_yoy_pct": signed_pct(fd_latest, fd_year),
            "core_sa_yoy_pct": signed_pct(core_latest, core_year),
            "mom_denominator_period": PRIOR_MONTH,
            "yoy_denominator_period": YEAR_AGO,
            "unit": "index",
            "change_unit": "percent",
        },
        "chart": {
            "months": [row["period"] for row in months],
            "final_demand_y_min": format(min(fd_values), "f"),
            "final_demand_y_max": format(max(fd_values), "f"),
            "core_y_min": format(min(core_values), "f"),
            "core_y_max": format(max(core_values), "f"),
            "y_unit": "index",
            "final_demand_base": "Nov 2009=100",
            "core_base": "Aug 2013=100",
        },
        "months": months,
        "label": "Descriptive BLS PPI final-demand seasonally adjusted index prints",
        "caveats": [
            "WPSFD4 base Nov 2009=100 and WPSFD49116 base Aug 2013=100; never compare level spread.",
            "Computed SA YoY is not published NSA YoY.",
            "August-November 2026 prints are preliminary.",
            "Official release separately observed 2026-12-15T13:30:00Z; API retrieval is latest vintage after cutoff.",
            "Publication and revision of each historical point are unknown; not PIT.",
            "Sanitized receipt does not reconstruct original retries.",
            "Not a promotion, causal, predictive, or alpha claim.",
        ],
        "abspath_omitted": True,
        "payload_digest": None,
    }
    payload["payload_digest"] = digest_payload(payload)
    return payload
