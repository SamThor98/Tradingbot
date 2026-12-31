"""Verified NYSE/NYSE Arca cash-equity session clock for 2026-2027.

Calendar JSON and the three official receipts are pinned in code. Tampered
calendar bytes or matching altered receipts fail closed. Naive datetimes
are rejected. This module does not guess weekdays or read a SPY cache.
"""

from __future__ import annotations

import hashlib
import json
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent
CALENDAR_NAME = "official_nyse_calendar_2026_2027.json"
PINNED_CALENDAR_SHA256 = (
    "7c274411714d4e448908d3200e4d0ccf429eb27946003166accf4f96bbebe9de"
)
PINNED_CALENDAR_BYTES = 1977
PINNED_RECEIPTS: tuple[tuple[str, str, int], ...] = (
    (
        "receipts/ice_nyse_holiday_calendar_2026_2028.html",
        "6e21ae9d3f823a539c021cb835b78239a33db2a76a4703e64f94c7f4294deb00",
        78160,
    ),
    (
        "receipts/nyse_hours_calendars.html",
        "c7f175cb6e98194f4cfda014d7f655dd376fac5ece1c568ceef9733e0faf07d2",
        170399,
    ),
    (
        "receipts/nyse_2026_yearly_trading_calendar.pdf",
        "70f5577eb43e60a9dbbecaae3cec23d0f02028c05c7f175013bb3e97816d394f",
        232670,
    ),
)
EXPECTED_HOLIDAYS = {
    "2026": (
        "2026-01-01",
        "2026-01-19",
        "2026-02-16",
        "2026-04-03",
        "2026-05-25",
        "2026-06-19",
        "2026-07-03",
        "2026-09-07",
        "2026-11-26",
        "2026-12-25",
    ),
    "2027": (
        "2027-01-01",
        "2027-01-18",
        "2027-02-15",
        "2027-03-26",
        "2027-05-31",
        "2027-06-18",
        "2027-07-05",
        "2027-09-06",
        "2027-11-25",
        "2027-12-24",
    ),
}
EXPECTED_EARLY_CLOSES = {
    "2026": ("2026-11-27", "2026-12-24"),
    "2027": ("2027-11-26",),
}
ET = ZoneInfo("America/New_York")
EXACT_DATE_LEN = 10
_DATE_CHARS = frozenset("0123456789-")


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def parse_exact_date(value: Any) -> date | None:
    if not isinstance(value, str) or len(value) != EXACT_DATE_LEN:
        return None
    if any(char not in _DATE_CHARS for char in value):
        return None
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        return None
    if parsed.isoformat() != value:
        return None
    return parsed


def _require_aware_et(now: datetime | None) -> datetime:
    if now is None:
        return datetime.now(ET)
    if now.tzinfo is None or now.tzinfo.utcoffset(now) is None:
        raise ValueError("naive_time_rejected")
    return now.astimezone(ET)


def _validate_schema(raw: dict[str, Any]) -> None:
    required = {
        "calendar_id",
        "version",
        "timezone",
        "verified_start",
        "verified_end",
        "regular_open",
        "regular_close",
        "early_close",
        "weekend_closed",
        "sources",
        "holidays",
        "early_closes",
    }
    if set(raw) != required:
        raise ValueError("calendar_schema_keys")
    if raw["calendar_id"] != "nyse_nyse_arca_cash_equity_2026_2027":
        raise ValueError("calendar_id")
    if raw["version"] != "ice_2025-12-23_nyse_hours":
        raise ValueError("calendar_version")
    if raw["timezone"] != "America/New_York":
        raise ValueError("calendar_timezone")
    if raw["verified_start"] != "2026-01-01" or raw["verified_end"] != "2027-12-31":
        raise ValueError("calendar_range")
    if raw["regular_open"] != "09:30" or raw["regular_close"] != "16:00":
        raise ValueError("calendar_regular_close")
    if raw["early_close"] != "13:00":
        raise ValueError("calendar_early_close")
    if raw["weekend_closed"] is not True:
        raise ValueError("calendar_weekend")
    sources = raw["sources"]
    if not isinstance(sources, list) or len(sources) != 3:
        raise ValueError("calendar_receipts_count")
    for source, pinned in zip(sources, PINNED_RECEIPTS, strict=True):
        if not isinstance(source, dict):
            raise TypeError("calendar_receipt_row")
        receipt, digest, size = pinned
        if (
            source.get("receipt") != receipt
            or source.get("sha256") != digest
            or source.get("bytes") != size
        ):
            raise ValueError("calendar_receipt_pin")
    holidays = raw["holidays"]
    early = raw["early_closes"]
    if not isinstance(holidays, dict) or not isinstance(early, dict):
        raise TypeError("calendar_holiday_map")
    if set(holidays) != {"2026", "2027"} or set(early) != {"2026", "2027"}:
        raise ValueError("calendar_year_keys")
    for year in ("2026", "2027"):
        if tuple(holidays[year]) != EXPECTED_HOLIDAYS[year]:
            raise ValueError("calendar_holidays")
        if tuple(early[year]) != EXPECTED_EARLY_CLOSES[year]:
            raise ValueError("calendar_early_closes")
        for day in holidays[year] + early[year]:
            parsed = parse_exact_date(day)
            if parsed is None or parsed.year != int(year):
                raise ValueError("calendar_date_malformed")
            if parsed.weekday() >= 5:
                raise ValueError("calendar_weekend_marked")
        overlap = set(holidays[year]) & set(early[year])
        if overlap:
            raise ValueError("calendar_holiday_early_overlap")


def load_verified_calendar(root: Path | None = None) -> dict[str, Any]:
    base = root or ROOT
    calendar_path = base / CALENDAR_NAME
    raw_bytes = calendar_path.read_bytes()
    if (
        len(raw_bytes) != PINNED_CALENDAR_BYTES
        or _sha256_bytes(raw_bytes) != PINNED_CALENDAR_SHA256
    ):
        raise ValueError("calendar_sha_mismatch")
    raw = json.loads(raw_bytes.decode("utf-8"))
    if not isinstance(raw, dict):
        raise TypeError("calendar_not_object")
    _validate_schema(raw)
    for receipt, digest, size in PINNED_RECEIPTS:
        path = base / receipt
        data = path.read_bytes()
        if len(data) != size or _sha256_bytes(data) != digest:
            raise ValueError("calendar_receipt_mismatch")
    holidays = {
        parse_exact_date(day)
        for year in ("2026", "2027")
        for day in raw["holidays"][year]
    }
    early = {
        parse_exact_date(day)
        for year in ("2026", "2027")
        for day in raw["early_closes"][year]
    }
    if None in holidays or None in early:
        raise ValueError("calendar_date_malformed")
    return {
        "raw": raw,
        "holidays": holidays,
        "early_closes": early,
        "start": date(2026, 1, 1),
        "end": date(2027, 12, 31),
        "regular_close": time(16, 0),
        "early_close_time": time(13, 0),
        "signature": PINNED_CALENDAR_SHA256,
        "source": raw["calendar_id"],
        "version": raw["version"],
        "verified": True,
    }


def unverified_calendar(reason: str = "calendar_unverified") -> dict[str, Any]:
    return {
        "raw": None,
        "holidays": set(),
        "early_closes": set(),
        "start": date(2026, 1, 1),
        "end": date(2027, 12, 31),
        "regular_close": time(16, 0),
        "early_close_time": time(13, 0),
        "signature": "unverified",
        "source": None,
        "version": None,
        "verified": False,
        "reason": reason,
    }


def load_calendar_or_unverified(root: Path | None = None) -> dict[str, Any]:
    try:
        return load_verified_calendar(root)
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        return unverified_calendar(str(exc) or "calendar_unverified")


def calendar_covers(day: date, calendar: dict[str, Any]) -> bool:
    return calendar["start"] <= day <= calendar["end"]


def is_session(day: date, calendar: dict[str, Any]) -> bool | None:
    if calendar.get("verified") is not True or not calendar_covers(day, calendar):
        return None
    if day.weekday() >= 5:
        return False
    return day not in calendar["holidays"]


def session_close(day: date, calendar: dict[str, Any]) -> time | None:
    session = is_session(day, calendar)
    if session is not True:
        return None
    if day in calendar["early_closes"]:
        return calendar["early_close_time"]
    return calendar["regular_close"]


def previous_session(day: date, calendar: dict[str, Any]) -> date | None:
    cursor = day - timedelta(days=1)
    while cursor >= calendar["start"]:
        session = is_session(cursor, calendar)
        if session is True:
            return cursor
        if session is None:
            return None
        cursor -= timedelta(days=1)
    return None


def expected_latest_completed_session(
    now: datetime | None = None,
    calendar: dict[str, Any] | None = None,
) -> dict[str, Any]:
    cal = calendar or load_calendar_or_unverified()
    try:
        current = _require_aware_et(now)
    except ValueError:
        today = datetime.now(ET).date()
        return {
            "verified": False,
            "reason": "naive_time_rejected",
            "expected_latest_completed_session": None,
            "calendar_source": cal.get("source"),
            "calendar_version": cal.get("version"),
            "calendar_signature": cal.get("signature"),
            "as_of_wall": today.isoformat(),
            "now_et": None,
        }
    today = current.date()
    if cal.get("verified") is not True or not calendar_covers(today, cal):
        return {
            "verified": False,
            "reason": cal.get("reason") or "calendar_unverified",
            "expected_latest_completed_session": None,
            "calendar_source": cal["source"],
            "calendar_version": cal["version"],
            "calendar_signature": cal["signature"],
            "as_of_wall": today.isoformat(),
            "now_et": current.replace(microsecond=0).isoformat(),
        }
    close = session_close(today, cal)
    if close is not None and current.time() >= close:
        expected = today
    else:
        expected = previous_session(today, cal)
    if expected is None:
        return {
            "verified": False,
            "reason": "calendar_unverified",
            "expected_latest_completed_session": None,
            "calendar_source": cal["source"],
            "calendar_version": cal["version"],
            "calendar_signature": cal["signature"],
            "as_of_wall": today.isoformat(),
            "now_et": current.replace(microsecond=0).isoformat(),
        }
    return {
        "verified": True,
        "reason": None,
        "expected_latest_completed_session": expected.isoformat(),
        "calendar_source": cal["source"],
        "calendar_version": cal["version"],
        "calendar_signature": cal["signature"],
        "as_of_wall": today.isoformat(),
        "now_et": current.replace(microsecond=0).isoformat(),
        "today_is_session": is_session(today, cal) is True,
        "today_close_et": close.isoformat() if close else None,
    }
