"""Pinned public BLS CPI-U SA prints from recovered original receipt bytes.

Read-only. Latest vintage after cutoff, not PIT. Never normalize CRLF on load.
Units are index; base period is unknown. Missing October 2025 stays missing.
Not a promotion, causal, or alpha claim.
"""

from __future__ import annotations

import hashlib
import json
import stat
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path
from typing import Any

PREVIEW_ROOT = Path(__file__).resolve().parent
DATA_ROOT = PREVIEW_ROOT / "data" / "bls"
CUTOFF = "2026-12-29"
SCHEMA_ID = "research_inflation_cpi_v1"
FILE_ATTRIBUTE_REPARSE_POINT = 0x400
MAX_READ = 16_384
RETRIEVAL_UTC = "2026-12-30T19:05:29.185434Z"
ATTEMPT_STARTED_UTC = "2026-12-30T19:05:28.833198Z"
ENDPOINT = "https://api.bls.gov/publicAPI/v2/timeseries/data/"
REQUEST_BODY_SHA256 = "00e1f5bacc2f71a8ec042e47090c9634ea5c0d70e52d5420200b867e927c1034"
MISSING_PERIOD = "2025-10"
LATEST_PERIOD = "2026-11"
PRIOR_MONTH = "2026-10"
YEAR_AGO = "2025-11"
LAPSE_TEXT = "Data unavailable due to the 2025 lapse in appropriations"
SERIES_ALL = "CUSR0000SA0"
SERIES_CORE = "CUSR0000SA0L1E"
OFFICIAL_LINKS = (
    "https://www.bls.gov/cpi/",
    "https://data.bls.gov/timeseries/CUSR0000SA0",
    "https://data.bls.gov/timeseries/CUSR0000SA0L1E",
)

RECOVERED_PINS = {
    "receipt/recovered/bls_timeseries_raw.bin": (
        "7374f5a7db1b6f3120fa54718b8f43a6cedd7f992c24ca6365264a9c3412a1fa",
        6503,
    ),
    "receipt/recovered/attempt_start.json": (
        "ac634eb3780bd6b11387ea1ce89492e65e8104b0a172afe7afebca682154c5e1",
        683,
    ),
    "receipt/recovered/receipt.json": (
        "7a1f5067502c4ea4ce1a17ffd2fd3116f0c63d057dd2236e8f8223740f4dc151",
        1276,
    ),
}
TRANSPORTED_PINS = {
    "receipt/transported/bls_timeseries_raw.bin": (
        "c18174666bc7657d5218fa52ff59f168e6e167c8cf44766ff3e7e7a9f6061682",
        6507,
    ),
    "receipt/transported/attempt_start.json": (
        "07c30d7036118daa2aa840bb9c4a0af3d5cdcf86b51c4f4b6be1422e779d034c",
        703,
    ),
    "receipt/transported/receipt.json": (
        "cb6a6430e1ffca378188ff41eb47b51036b16f13ba0fb1d402bac1e1b36f9023",
        1312,
    ),
}
TRANSPORT_RECOVERY_PIN = (
    "receipt/transport_recovery.json",
    "08ce2f6171d493ebc8074c7020e33b69f97bcf9f4f342513d088def563d63547",
    2656,
)
TRANSFER_META_PINS = {
    "report.md": (
        "2f969eabaf322a8aab3677a62794ac9c4c054df66cd6b41b47528894ad64d6d0",
        2995,
    ),
    "manifest.json": (
        "0e20433f6471849c34c18cb73cbab2021d337464f4f35f7449e39c8d309691ed",
        1766,
    ),
    "seal.json": (
        "5d9d48da55ab5fe8d8276b2c191a1e5dca6c33ac5886f718df4305de3e9835db",
        2085,
    ),
}
ZIP_PIN = (
    "b1740db2c0643bc856d4d1454c0465840101e8fcd24c64f11bd9bc54f3e9e498",
    22935,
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
        "series": [],
        "months": [],
    }


def _canonical_rel(rel: str) -> Path | None:
    if not rel or rel.startswith("/") or "\\" in rel or ".." in Path(rel).parts:
        return None
    if ":" in rel.split("/")[0]:
        return None
    candidate = DATA_ROOT / rel
    try:
        if is_reparse(DATA_ROOT) or is_reparse(candidate):
            return None
        resolved = candidate.resolve()
        resolved.relative_to(DATA_ROOT.resolve())
    except (OSError, ValueError):
        return None
    return candidate


def read_pinned(rel: str, digest: str, size: int) -> bytes | None:
    path = _canonical_rel(rel)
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
    loaded: dict[str, bytes] = {}
    groups = [RECOVERED_PINS, TRANSPORTED_PINS, TRANSFER_META_PINS]
    for group in groups:
        for rel, (digest, size) in group.items():
            data = read_pinned(rel, digest, size)
            if data is None:
                return None
            loaded[rel] = data
    rel, digest, size = TRANSPORT_RECOVERY_PIN
    data = read_pinned(rel, digest, size)
    if data is None:
        return None
    loaded[rel] = data
    recovered_raw = loaded["receipt/recovered/bls_timeseries_raw.bin"]
    transported_raw = loaded["receipt/transported/bls_timeseries_raw.bin"]
    if b"\r" in recovered_raw:
        return None
    if recovered_raw == transported_raw:
        return None
    if transported_raw.replace(b"\r\n", b"\n") != recovered_raw:
        return None
    return loaded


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
    quantized = pct.quantize(Decimal("0.00000000001"), rounding=ROUND_HALF_UP)
    text = f"{quantized:.11f}"
    if quantized > 0:
        return f"+{text}"
    return text


def parse_recovered_raw(raw: bytes) -> dict[str, Any] | None:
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
        if series_id not in {SERIES_ALL, SERIES_CORE} or series_id in parsed:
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
            by_period[key] = {
                "period": key,
                "period_name": row.get("periodName"),
                "year": str(row.get("year")),
                "bls_period": str(row.get("period")),
                "raw_value": row.get("value"),
                "latest": row.get("latest") == "true",
                "footnotes": footnotes,
            }
        parsed[str(series_id)] = by_period
    if set(parsed) != {SERIES_ALL, SERIES_CORE}:
        return None
    months = sorted(parsed[SERIES_ALL])
    if months != sorted(parsed[SERIES_CORE]) or len(months) != 35:
        return None
    if months[0] != "2024-01" or months[-1] != LATEST_PERIOD:
        return None
    if MISSING_PERIOD not in months:
        return None
    return {"months": months, "series": parsed}


def _month_rows(parsed: dict[str, Any]) -> list[dict[str, Any]] | None:
    months: list[str] = parsed["months"]
    series = parsed["series"]
    rows: list[dict[str, Any]] = []
    valid = 0
    for period in months:
        all_row = series[SERIES_ALL][period]
        core_row = series[SERIES_CORE][period]
        all_index = _finite_index(all_row["raw_value"])
        core_index = _finite_index(core_row["raw_value"])
        missing = all_index is None or core_index is None
        if missing:
            if period != MISSING_PERIOD:
                return None
            if all_row["raw_value"] != "-" or core_row["raw_value"] != "-":
                return None
            all_notes = all_row["footnotes"]
            core_notes = core_row["footnotes"]
            if not all_notes or not core_notes:
                return None
            if all_notes[0].get("code") != "X" or core_notes[0].get("code") != "X":
                return None
            if LAPSE_TEXT not in str(all_notes[0].get("text") or ""):
                return None
            if LAPSE_TEXT not in str(core_notes[0].get("text") or ""):
                return None
        else:
            valid += 1
        rows.append(
            {
                "period": period,
                "all_items_index": None if all_index is None else format(all_index, "f"),
                "core_index": None if core_index is None else format(core_index, "f"),
                "all_items_raw": all_row["raw_value"],
                "core_raw": core_row["raw_value"],
                "missing": missing,
                "missing_reason": LAPSE_TEXT if missing else None,
                "unit": "index",
            }
        )
    if valid != 34:
        return None
    return rows


def _index_map(rows: list[dict[str, Any]], field: str) -> dict[str, Decimal | None]:
    out: dict[str, Decimal | None] = {}
    for row in rows:
        raw = row[field]
        out[row["period"]] = None if raw is None else Decimal(str(raw))
    return out


def _change(values: dict[str, Decimal | None], current: str, prior: str) -> str | None:
    left = values.get(current)
    right = values.get(prior)
    if left is None or right is None:
        return None
    return signed_pct(left, right)


def digest_payload(payload: dict[str, Any]) -> str:
    body = {key: value for key, value in payload.items() if key != "payload_digest"}
    blob = json.dumps(body, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return sha256_bytes(blob)


def assemble_inflation_cpi(as_of: str) -> dict[str, Any]:
    if as_of != CUTOFF:
        return closed_payload(status="invalid", reason="cutoff_mismatch", as_of=as_of)
    loaded = load_all_pins()
    if loaded is None:
        return closed_payload(status="unavailable", reason="pin_mismatch", as_of=as_of)
    receipt = json.loads(loaded["receipt/recovered/receipt.json"].decode("utf-8"))
    attempt = json.loads(loaded["receipt/recovered/attempt_start.json"].decode("utf-8"))
    recovery = json.loads(loaded["receipt/transport_recovery.json"].decode("utf-8"))
    if receipt.get("http_status") != 200 or receipt.get("method") != "POST":
        return closed_payload(status="unavailable", reason="receipt_mismatch", as_of=as_of)
    if receipt.get("retrieval_utc") != RETRIEVAL_UTC:
        return closed_payload(status="unavailable", reason="receipt_mismatch", as_of=as_of)
    if receipt.get("observation_cutoff") != CUTOFF:
        return closed_payload(status="unavailable", reason="receipt_mismatch", as_of=as_of)
    if receipt.get("endpoint") != ENDPOINT:
        return closed_payload(status="unavailable", reason="receipt_mismatch", as_of=as_of)
    if receipt.get("raw_sha256") != RECOVERED_PINS["receipt/recovered/bls_timeseries_raw.bin"][0]:
        return closed_payload(status="unavailable", reason="receipt_mismatch", as_of=as_of)
    if receipt.get("request_body_sha256") != REQUEST_BODY_SHA256:
        return closed_payload(status="unavailable", reason="receipt_mismatch", as_of=as_of)
    if attempt.get("request_body_sha256") != REQUEST_BODY_SHA256:
        return closed_payload(status="unavailable", reason="receipt_mismatch", as_of=as_of)
    if recovery.get("label") != "transport_recovery":
        return closed_payload(status="unavailable", reason="receipt_mismatch", as_of=as_of)
    parsed = parse_recovered_raw(loaded["receipt/recovered/bls_timeseries_raw.bin"])
    if parsed is None:
        return closed_payload(status="unavailable", reason="parse_failed", as_of=as_of)
    rows = _month_rows(parsed)
    if rows is None:
        return closed_payload(status="unavailable", reason="parse_failed", as_of=as_of)
    all_values = _index_map(rows, "all_items_index")
    core_values = _index_map(rows, "core_index")
    latest_all = all_values[LATEST_PERIOD]
    latest_core = core_values[LATEST_PERIOD]
    prior_all = all_values[PRIOR_MONTH]
    prior_core = core_values[PRIOR_MONTH]
    year_all = all_values[YEAR_AGO]
    year_core = core_values[YEAR_AGO]
    if None in {latest_all, latest_core, prior_all, prior_core, year_all, year_core}:
        return closed_payload(status="unavailable", reason="parse_failed", as_of=as_of)
    assert latest_all is not None and latest_core is not None
    assert prior_all is not None and prior_core is not None
    assert year_all is not None and year_core is not None
    all_indexes = [value for value in all_values.values() if value is not None]
    core_indexes = [value for value in core_values.values() if value is not None]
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
        "publication_revision": "unverified",
        "seasonal_adjustment": "seasonally_adjusted",
        "unit": "index",
        "base_period": "unknown",
        "forward_fill": False,
        "normalize_on_load": False,
        "network": False,
        "http_status": 200,
        "method": "POST",
        "endpoint": ENDPOINT,
        "retrieval_utc": RETRIEVAL_UTC,
        "attempt_started_utc": ATTEMPT_STARTED_UTC,
        "observation_cutoff": CUTOFF,
        "observation_period_latest": LATEST_PERIOD,
        "request_body_sha256": REQUEST_BODY_SHA256,
        "series_ids": [SERIES_ALL, SERIES_CORE],
        "matched_periods": 35,
        "valid_paired_months": 34,
        "missing_periods": [MISSING_PERIOD],
        "missing_reason": LAPSE_TEXT,
        "official_links": list(OFFICIAL_LINKS),
        "source_pins": {
            "zip": {"sha256": ZIP_PIN[0], "bytes": ZIP_PIN[1]},
            "recovered_raw": {
                "sha256": RECOVERED_PINS["receipt/recovered/bls_timeseries_raw.bin"][0],
                "bytes": RECOVERED_PINS["receipt/recovered/bls_timeseries_raw.bin"][1],
            },
            "recovered_attempt": {
                "sha256": RECOVERED_PINS["receipt/recovered/attempt_start.json"][0],
                "bytes": RECOVERED_PINS["receipt/recovered/attempt_start.json"][1],
            },
            "recovered_receipt": {
                "sha256": RECOVERED_PINS["receipt/recovered/receipt.json"][0],
                "bytes": RECOVERED_PINS["receipt/recovered/receipt.json"][1],
            },
            "transported_raw": {
                "sha256": TRANSPORTED_PINS["receipt/transported/bls_timeseries_raw.bin"][0],
                "bytes": TRANSPORTED_PINS["receipt/transported/bls_timeseries_raw.bin"][1],
            },
            "transported_attempt": {
                "sha256": TRANSPORTED_PINS["receipt/transported/attempt_start.json"][0],
                "bytes": TRANSPORTED_PINS["receipt/transported/attempt_start.json"][1],
            },
            "transported_receipt": {
                "sha256": TRANSPORTED_PINS["receipt/transported/receipt.json"][0],
                "bytes": TRANSPORTED_PINS["receipt/transported/receipt.json"][1],
            },
            "transport_recovery": {
                "sha256": TRANSPORT_RECOVERY_PIN[1],
                "bytes": TRANSPORT_RECOVERY_PIN[2],
            },
        },
        "latest": {
            "period": LATEST_PERIOD,
            "all_items_index": format(latest_all, "f"),
            "core_index": format(latest_core, "f"),
            "prior_period": PRIOR_MONTH,
            "prior_all_items_index": format(prior_all, "f"),
            "prior_core_index": format(prior_core, "f"),
            "year_ago_period": YEAR_AGO,
            "year_ago_all_items_index": format(year_all, "f"),
            "year_ago_core_index": format(year_core, "f"),
            "all_items_mom_pct": _change(all_values, LATEST_PERIOD, PRIOR_MONTH),
            "core_mom_pct": _change(core_values, LATEST_PERIOD, PRIOR_MONTH),
            "all_items_yoy_pct": _change(all_values, LATEST_PERIOD, YEAR_AGO),
            "core_yoy_pct": _change(core_values, LATEST_PERIOD, YEAR_AGO),
            "unit": "index",
            "change_unit": "percent",
        },
        "unknown_changes": {
            "oct_2026_all_items_yoy": None,
            "oct_2026_core_yoy": None,
            "nov_2025_all_items_mom": None,
            "nov_2025_core_mom": None,
            "reason": "October 2025 source-missing; no fill",
        },
        "chart": {
            "months": [row["period"] for row in rows],
            "all_items_y_min": format(min(all_indexes), "f"),
            "all_items_y_max": format(max(all_indexes), "f"),
            "core_y_min": format(min(core_indexes), "f"),
            "core_y_max": format(max(core_indexes), "f"),
            "y_unit": "index",
            "gap_period": MISSING_PERIOD,
        },
        "months": rows,
        "label": "Descriptive BLS CPI-U seasonally adjusted index prints",
        "caveats": [
            "Latest vintage retrieved after cutoff 2026-12-29; not PIT or as-known-at-cutoff.",
            "Publication and revision clocks are unverified.",
            "Index base period is unknown in the pinned payload.",
            "October 2025 is source-missing due to the 2025 lapse in appropriations.",
            "Not a promotion, causal, predictive, or alpha claim.",
        ],
        "abspath_omitted": True,
        "payload_digest": None,
    }
    payload["payload_digest"] = digest_payload(payload)
    return payload
