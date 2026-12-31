"""Pinned BLS labor macro from the laptop public transfer.

Read-only. Latest vintage, not PIT. No forward fill. No predictive or alpha claim.
Independently parses official LNS14000000 and LNS11300000 from pinned raw bytes.
"""

from __future__ import annotations

import hashlib
import json
import stat
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

PREVIEW_ROOT = Path(__file__).resolve().parent
DATA_ROOT = PREVIEW_ROOT / "data" / "labor_macro"
CUTOFF = "2026-12-29"
FILE_ATTRIBUTE_REPARSE_POINT = 0x400
SCHEMA_ID = "research_labor_macro_v1"
RAW_NAME = "raw_response.bin"
ATTEMPT_NAME = "attempt.json"
RAW_SHA256 = "685ca8bdef48ec91a8bde839ce51ac4d6a45b1385bb3e6d3c136e5e3a51fa4e5"
RAW_BYTES = 4562
ATTEMPT_SHA256 = "7875f2bae06677a53eb8fc719ccd1a4a4aaf6e0650a9f313e8a0fa9844ba0c14"
ATTEMPT_BYTES = 967
RETRIEVAL_UTC = "2026-12-30T18:52:36.396Z"
REQUEST_SHA256 = "ef09c70c8c2207603da8956cafc185e8407e98b1c498f397f1bb98f4c14c2e0d"
REQUEST_BYTES = 78
ENDPOINT = "https://api.bls.gov/publicAPI/v2/timeseries/data/"
SERIES_UNEMPLOYMENT = "LNS14000000"
SERIES_PARTICIPATION = "LNS11300000"
SERIES_IDS = (SERIES_UNEMPLOYMENT, SERIES_PARTICIPATION)
MAX_READ = 8_192
OCT25_FOOTNOTE = "Data unavailable due to the 2025 lapse in appropriations."
JAN26_FOOTNOTE = (
    "January 2026 estimates were revised to incorporate updated population controls. "
    "For more information, see www.bls.gov/cps/documentation.htm#pop."
)
PERIOD_NAMES = {
    "M01": "January",
    "M02": "February",
    "M03": "March",
    "M04": "April",
    "M05": "May",
    "M06": "June",
    "M07": "July",
    "M08": "August",
    "M09": "September",
    "M10": "October",
    "M11": "November",
    "M12": "December",
}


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
        "predictive_claim": False,
        "alpha_claim": False,
        "read_only": True,
        "research_only": True,
        "latest_vintage_not_pit": True,
        "point_in_time": False,
        "as_known_at_cutoff": False,
        "forward_fill": False,
        "publication_clock": "unknown",
        "revision_clock": "unknown",
        "release_clock": "unknown",
        "latest_revision": "unknown",
        "unemployment_pct": None,
        "participation_pct": None,
        "signed_unemployment_mom_pp": "Unknown",
        "signed_unemployment_yoy_pp": "Unknown",
        "signed_participation_mom_pp": "Unknown",
        "signed_participation_yoy_pp": "Unknown",
        "rows": [],
        "abspath_omitted": True,
    }


def canonical_file(name: str) -> Path | None:
    if name not in {RAW_NAME, ATTEMPT_NAME}:
        return None
    if "/" in name or "\\" in name or name != Path(name).name:
        return None
    root = DATA_ROOT
    candidate = root / name
    try:
        if is_reparse(root) or is_reparse(candidate):
            return None
        resolved_root = root.resolve()
        resolved = candidate.resolve()
        resolved.relative_to(resolved_root)
    except (OSError, ValueError):
        return None
    if (
        resolved.parent != resolved_root
        or not resolved.is_file()
        or is_reparse(resolved)
    ):
        return None
    return resolved


def bounded_read(path: Path, expected_bytes: int) -> bytes | None:
    if expected_bytes <= 0 or expected_bytes > MAX_READ:
        return None
    try:
        with path.open("rb") as handle:
            data = handle.read(expected_bytes + 1)
    except OSError:
        return None
    if len(data) != expected_bytes:
        return None
    return data


def load_pinned(name: str, sha256: str, expected_bytes: int) -> bytes | None:
    path = canonical_file(name)
    if path is None:
        return None
    data = bounded_read(path, expected_bytes)
    if data is None or sha256_bytes(data) != sha256:
        return None
    return data


def expected_periods() -> list[tuple[str, str, str]]:
    out: list[tuple[str, str, str]] = []
    for year in ("2025", "2026"):
        last_month = 12 if year == "2025" else 11
        for month in range(1, last_month + 1):
            code = f"M{month:02d}"
            out.append((year, code, f"{year}-{month:02d}"))
    return out


def parse_tenths(raw: str) -> int | None:
    if not isinstance(raw, str) or raw.count(".") != 1:
        return None
    whole, frac = raw.split(".", 1)
    if not whole.isdigit() or len(frac) != 1 or not frac.isdigit():
        return None
    try:
        value = Decimal(raw)
    except InvalidOperation:
        return None
    tenths = int(value * 10)
    if Decimal(tenths) / Decimal(10) != value:
        return None
    return tenths


def pct_text(tenths: int) -> str:
    sign = "-" if tenths < 0 else ""
    whole, frac = divmod(abs(tenths), 10)
    return f"{sign}{whole}.{frac}"


def signed_pp(delta_tenths: int) -> str:
    if delta_tenths > 0:
        return f"+{pct_text(delta_tenths)} pp"
    if delta_tenths < 0:
        return f"-{pct_text(abs(delta_tenths))} pp"
    return "0.0 pp"


def footnote_ok(row: dict[str, Any], period: str) -> tuple[str | None, str | None]:
    notes = row.get("footnotes")
    if not isinstance(notes, list) or not notes:
        return None, None
    if period == "2025-10":
        if len(notes) != 1 or not isinstance(notes[0], dict):
            return None, None
        if notes[0].get("code") != "9" or notes[0].get("text") != OCT25_FOOTNOTE:
            return None, None
        return "9", OCT25_FOOTNOTE
    if period == "2026-01":
        if len(notes) != 1 or not isinstance(notes[0], dict):
            return None, None
        if notes[0].get("code") != "12" or notes[0].get("text") != JAN26_FOOTNOTE:
            return None, None
        return "12", JAN26_FOOTNOTE
    if notes != [{}]:
        return None, None
    return "", ""


def parse_series(block: Any, series_id: str) -> dict[str, dict[str, Any]] | None:
    if not isinstance(block, dict) or block.get("seriesID") != series_id:
        return None
    data = block.get("data")
    if not isinstance(data, list) or len(data) != 23:
        return None
    expected = expected_periods()
    newest_first = list(reversed(expected))
    parsed: dict[str, dict[str, Any]] = {}
    for index, row in enumerate(data):
        if not isinstance(row, dict):
            return None
        year, code, period = newest_first[index]
        if (
            row.get("year") != year
            or row.get("period") != code
            or row.get("periodName") != PERIOD_NAMES[code]
        ):
            return None
        latest = row.get("latest")
        if period == "2026-11":
            if latest != "true":
                return None
        elif latest not in {None, ""}:
            return None
        code_fn, text_fn = footnote_ok(row, period)
        if code_fn is None:
            return None
        raw_value = row.get("value")
        missing = period == "2025-10"
        if missing:
            if raw_value != "-":
                return None
            tenths = None
        else:
            tenths = parse_tenths(str(raw_value) if raw_value is not None else "")
            if tenths is None:
                return None
        parsed[period] = {
            "period": period,
            "year": year,
            "period_code": code,
            "period_name": PERIOD_NAMES[code],
            "missing": missing,
            "value_tenths": tenths,
            "value_pct": None if tenths is None else pct_text(tenths),
            "footnote_code": code_fn or None,
            "footnote_text": text_fn or None,
            "latest": period == "2026-11",
        }
    if "2026-12" in parsed or len(parsed) != 23:
        return None
    return parsed


def parse_raw(raw: bytes) -> dict[str, dict[str, dict[str, Any]]] | None:
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError):
        return None
    if not isinstance(payload, dict):
        return None
    if payload.get("status") != "REQUEST_SUCCEEDED":
        return None
    if payload.get("message") != []:
        return None
    results = payload.get("Results")
    if not isinstance(results, dict):
        return None
    series = results.get("series")
    if not isinstance(series, list) or len(series) != 2:
        return None
    unemployment = parse_series(series[0], SERIES_UNEMPLOYMENT)
    participation = parse_series(series[1], SERIES_PARTICIPATION)
    if unemployment is None or participation is None:
        return None
    return {
        SERIES_UNEMPLOYMENT: unemployment,
        SERIES_PARTICIPATION: participation,
    }


def parse_attempt(raw: bytes) -> dict[str, Any] | None:
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError):
        return None
    if not isinstance(payload, dict):
        return None
    request_body = payload.get("request_body_utf8")
    if not isinstance(request_body, str):
        return None
    request_bytes = request_body.encode("utf-8")
    if (
        payload.get("kind") != "actual_source_attempt"
        or payload.get("endpoint") != ENDPOINT
        or payload.get("method") != "POST"
        or payload.get("series_ids") != list(SERIES_IDS)
        or payload.get("startyear") != "2025"
        or payload.get("endyear") != "2026"
        or payload.get("registration_key") is not None
        or payload.get("timeout_ms") != 20000
        or payload.get("redirects_followed") is not False
        or payload.get("retries") != 0
        or payload.get("attempt_count") != 1
        or payload.get("request_sha256") != REQUEST_SHA256
        or payload.get("request_bytes") != REQUEST_BYTES
        or len(request_bytes) != REQUEST_BYTES
        or sha256_bytes(request_bytes) != REQUEST_SHA256
        or payload.get("status") != "received"
        or payload.get("http_status") != 200
        or payload.get("retrieval_utc") != RETRIEVAL_UTC
        or payload.get("attempt_finished_utc") != RETRIEVAL_UTC
        or payload.get("error") is not None
        or payload.get("raw_response_path") != "data/raw_response.bin"
        or payload.get("raw_response_bytes") != RAW_BYTES
        or payload.get("raw_response_sha256") != RAW_SHA256
    ):
        return None
    return payload


def series_summary(
    rows: dict[str, dict[str, Any]],
    *,
    series_id: str,
    label: str,
) -> dict[str, Any] | None:
    current = rows.get("2026-11")
    prior = rows.get("2026-10")
    lag12 = rows.get("2025-11")
    if (
        current is None
        or prior is None
        or lag12 is None
        or current["missing"]
        or prior["missing"]
        or lag12["missing"]
        or current["value_tenths"] is None
        or prior["value_tenths"] is None
        or lag12["value_tenths"] is None
    ):
        return None
    mom = int(current["value_tenths"]) - int(prior["value_tenths"])
    yoy = int(current["value_tenths"]) - int(lag12["value_tenths"])
    return {
        "series_id": series_id,
        "label": label,
        "units": "percent",
        "seasonal_adjustment": "seasonally adjusted",
        "current_period": "2026-11",
        "current_value_tenths": current["value_tenths"],
        "current_value_pct": current["value_pct"],
        "prior_period": "2026-10",
        "prior_value_tenths": prior["value_tenths"],
        "prior_value_pct": prior["value_pct"],
        "mom_change_tenths": mom,
        "signed_mom_pp": signed_pp(mom),
        "lag12_period": "2025-11",
        "lag12_value_tenths": lag12["value_tenths"],
        "lag12_value_pct": lag12["value_pct"],
        "yoy_change_tenths": yoy,
        "signed_yoy_pp": signed_pp(yoy),
        "publication_clock": "unknown",
        "revision_clock": "unknown",
    }


def canonical_bytes(payload: dict[str, Any]) -> bytes:
    body = {key: value for key, value in payload.items() if key != "payload_digest"}
    return json.dumps(
        body, sort_keys=True, separators=(",", ":"), ensure_ascii=True
    ).encode("utf-8")


def assemble_labor_macro(as_of: str | None = CUTOFF) -> dict[str, Any]:
    cutoff = CUTOFF if as_of in {None, ""} else str(as_of)
    if cutoff != CUTOFF:
        return closed_payload(status="invalid", reason="cutoff_mismatch", as_of=cutoff)
    raw = load_pinned(RAW_NAME, RAW_SHA256, RAW_BYTES)
    attempt_raw = load_pinned(ATTEMPT_NAME, ATTEMPT_SHA256, ATTEMPT_BYTES)
    if raw is None or attempt_raw is None:
        return closed_payload(status="unavailable", reason="unavailable", as_of=CUTOFF)
    attempt = parse_attempt(attempt_raw)
    parsed = parse_raw(raw)
    if attempt is None or parsed is None:
        return closed_payload(status="unavailable", reason="unavailable", as_of=CUTOFF)
    unemployment = parsed[SERIES_UNEMPLOYMENT]
    participation = parsed[SERIES_PARTICIPATION]
    u_sum = series_summary(
        unemployment, series_id=SERIES_UNEMPLOYMENT, label="Unemployment rate"
    )
    p_sum = series_summary(
        participation,
        series_id=SERIES_PARTICIPATION,
        label="Labor force participation rate",
    )
    if u_sum is None or p_sum is None:
        return closed_payload(status="unavailable", reason="unavailable", as_of=CUTOFF)
    if (
        u_sum["current_value_pct"] != "4.0"
        or u_sum["prior_value_pct"] != "4.1"
        or u_sum["lag12_value_pct"] != "4.5"
        or u_sum["signed_mom_pp"] != "-0.1 pp"
        or u_sum["signed_yoy_pp"] != "-0.5 pp"
        or p_sum["current_value_pct"] != "61.8"
        or p_sum["prior_value_pct"] != "61.9"
        or p_sum["lag12_value_pct"] != "62.5"
        or p_sum["signed_mom_pp"] != "-0.1 pp"
        or p_sum["signed_yoy_pp"] != "-0.7 pp"
    ):
        return closed_payload(status="unavailable", reason="unavailable", as_of=CUTOFF)
    rows: list[dict[str, Any]] = []
    paired = 0
    footnotes: list[dict[str, Any]] = []
    for _year, _code, period in expected_periods():
        u_row = unemployment[period]
        p_row = participation[period]
        paired_numeric = (not u_row["missing"]) and (not p_row["missing"])
        if paired_numeric:
            paired += 1
        if u_row["missing"] != p_row["missing"]:
            return closed_payload(
                status="unavailable", reason="unavailable", as_of=CUTOFF
            )
        rows.append(
            {
                "period": period,
                "unemployment_missing": u_row["missing"],
                "unemployment_pct": u_row["value_pct"],
                "unemployment_tenths": u_row["value_tenths"],
                "participation_missing": p_row["missing"],
                "participation_pct": p_row["value_pct"],
                "participation_tenths": p_row["value_tenths"],
                "paired_numeric": paired_numeric,
                "unemployment_footnote_code": u_row["footnote_code"],
                "participation_footnote_code": p_row["footnote_code"],
            }
        )
        for series_id, item in (
            (SERIES_UNEMPLOYMENT, u_row),
            (SERIES_PARTICIPATION, p_row),
        ):
            if item["footnote_code"]:
                footnotes.append(
                    {
                        "series_id": series_id,
                        "period": period,
                        "code": item["footnote_code"],
                        "text": item["footnote_text"],
                    }
                )
    if paired != 22 or len(rows) != 23:
        return closed_payload(status="unavailable", reason="unavailable", as_of=CUTOFF)
    oct_row = next(row for row in rows if row["period"] == "2025-10")
    if (
        not oct_row["unemployment_missing"]
        or not oct_row["participation_missing"]
        or oct_row["unemployment_pct"] is not None
        or oct_row["participation_pct"] is not None
    ):
        return closed_payload(status="unavailable", reason="unavailable", as_of=CUTOFF)
    payload: dict[str, Any] = {
        "schema_id": SCHEMA_ID,
        "status": "ok",
        "reason": None,
        "as_of": CUTOFF,
        "authorized": True,
        "promotion": False,
        "predictive_claim": False,
        "alpha_claim": False,
        "read_only": True,
        "research_only": True,
        "latest_vintage_not_pit": True,
        "point_in_time": False,
        "as_known_at_cutoff": False,
        "forward_fill": False,
        "retrieved_after_observation_cutoff": True,
        "retrieval_utc": RETRIEVAL_UTC,
        "publication_clock": "unknown",
        "revision_clock": "unknown",
        "release_clock": "unknown",
        "latest_revision": "unknown",
        "observation_cutoff": CUTOFF,
        "vintage": "latest-vintage",
        "current_period": "2026-11",
        "paired_numeric_months": 22,
        "observed_eligible_months": 23,
        "october_2025_missing_both": True,
        "december_2026_absent": True,
        "units": "percent",
        "seasonal_adjustment": "seasonally adjusted",
        "source_label": "BLS public API v2 LNS14000000 and LNS11300000",
        "endpoint": ENDPOINT,
        "series": {
            SERIES_UNEMPLOYMENT: u_sum,
            SERIES_PARTICIPATION: p_sum,
        },
        "unemployment_pct": u_sum["current_value_pct"],
        "participation_pct": p_sum["current_value_pct"],
        "signed_unemployment_mom_pp": u_sum["signed_mom_pp"],
        "signed_unemployment_yoy_pp": u_sum["signed_yoy_pp"],
        "signed_participation_mom_pp": p_sum["signed_mom_pp"],
        "signed_participation_yoy_pp": p_sum["signed_yoy_pp"],
        "pins": {
            "raw_sha256": RAW_SHA256,
            "raw_bytes": RAW_BYTES,
            "attempt_sha256": ATTEMPT_SHA256,
            "attempt_bytes": ATTEMPT_BYTES,
            "retrieval_utc": RETRIEVAL_UTC,
        },
        "footnotes": footnotes,
        "rows": rows,
        "caveats": [
            "Official BLS seasonally adjusted unemployment and participation rates, percent.",
            "Latest vintage retrieved after the observation cutoff. Not point-in-time.",
            "Publication and revision clocks are unknown.",
            "October 2025 is missing for both series because of the 2025 lapse in appropriations.",
            "January 2026 estimates carry the BLS population-control revision footnote.",
            "December 2026 is absent. Missing months stay missing. No forward fill.",
            "Descriptive labor prints only. Not a predictive or alpha claim.",
        ],
        "abspath_omitted": True,
    }
    payload["payload_digest"] = sha256_bytes(canonical_bytes(payload))
    return payload
