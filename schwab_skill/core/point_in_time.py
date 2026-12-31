"""Cut research inputs to what was public by a cutoff.

Cutoffs are New York calendar days, because EDGAR filing dates, exchange
sessions, and US macro releases are all dated in New York.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from datetime import date, datetime, timezone
from typing import Any
from zoneinfo import ZoneInfo

NEW_YORK = ZoneInfo("America/New_York")
_DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")


def market_today() -> str:
    """Today's New York date. The cutoff for every view without an ``as_of``."""
    return datetime.now(NEW_YORK).date().isoformat()


def knowable_day(value: Any) -> str | None:
    """New York day of a stored clock, or None when it proves nothing.

    A naive ``datetime`` is a database timestamp, which this app stores in UTC.
    A naive string has no known zone, so it is not accepted.
    """
    if isinstance(value, datetime):
        stamp = value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)
        return stamp.astimezone(NEW_YORK).date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    text = str(value or "").strip()
    try:
        if _DATE_RE.fullmatch(text):
            return date.fromisoformat(text).isoformat()
        stamp = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    return stamp.astimezone(NEW_YORK).date().isoformat() if stamp.tzinfo is not None else None


def known_by(row: Mapping[str, Any], cutoff: str, *keys: str) -> bool:
    """True when every clock present under ``keys`` is on or before ``cutoff``.

    A row with no clock, or with an unreadable one, is not known.
    """
    days = [knowable_day(row[key]) for key in keys if row.get(key) not in (None, "")]
    return bool(days) and all(day is not None and day <= cutoff for day in days)


def rows_known_by(rows: Iterable[Any] | None, cutoff: str, *keys: str) -> list[dict[str, Any]]:
    return [row for row in rows or [] if isinstance(row, dict) and known_by(row, cutoff, *keys)]


def accepted_after(value: Any, cutoff: str) -> bool:
    """True when a payload cites any filing accepted after ``cutoff``."""
    if isinstance(value, dict):
        if value.get("accepted_at") and not known_by(value, cutoff, "accepted_at"):
            return True
        return any(accepted_after(item, cutoff) for item in value.values())
    return isinstance(value, list) and any(accepted_after(item, cutoff) for item in value)


def clip_bars(bars: Any, cutoff: str) -> Any:
    """Drop price bars dated after ``cutoff``. Expects a date-indexed frame."""
    if bars is None or getattr(bars, "empty", True):
        return bars
    index = getattr(bars, "index", None)
    if index is None:
        return bars
    return bars[[str(stamp)[:10] <= cutoff for stamp in index]]
