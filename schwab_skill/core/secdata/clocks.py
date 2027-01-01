"""Point-in-time clocks stamped from SEC acceptance datetimes."""

from __future__ import annotations

from datetime import date, datetime, time, timezone
from typing import Any
from zoneinfo import ZoneInfo

NEW_YORK = ZoneInfo("America/New_York")
UTC = timezone.utc


def parse_accepted_at(raw: str | None) -> datetime | None:
    text = str(raw or "").strip()
    if not text:
        return None
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        if len(text) >= 10:
            try:
                day = date.fromisoformat(text[:10])
            except ValueError:
                return None
            return datetime.combine(day, time(23, 59, 59), tzinfo=NEW_YORK).astimezone(UTC)
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=NEW_YORK)
    return parsed.astimezone(UTC)


def parse_as_of(raw: str | None) -> datetime | None:
    text = str(raw or "").strip()
    if not text:
        return None
    if len(text) == 10:
        try:
            day = date.fromisoformat(text)
        except ValueError:
            return None
        return datetime.combine(day, time(23, 59, 59), tzinfo=NEW_YORK).astimezone(UTC)
    return parse_accepted_at(text)


def require_as_of(raw: str | None) -> str | None:
    """Return a cleaned as-of stamp, or raise if the caller sent an unreadable clock."""
    text = str(raw or "").strip()
    if not text:
        return None
    if parse_as_of(text) is None:
        raise ValueError("invalid as_of")
    return text


def available_as_of(accepted_at: str | None, as_of: datetime | None, *, filing_date: str | None = None) -> bool:
    if as_of is None:
        return True
    stamp = parse_accepted_at(accepted_at)
    if stamp is None and filing_date:
        stamp = parse_accepted_at(filing_date)
    if stamp is None:
        return False
    return stamp <= as_of


def iso_utc(stamp: datetime | None) -> str | None:
    if stamp is None:
        return None
    return stamp.astimezone(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def latest_stamp(values: list[str | None]) -> str | None:
    parsed = [parse_accepted_at(value) for value in values]
    aware = [item for item in parsed if item is not None]
    if not aware:
        return None
    return iso_utc(max(aware))


def stamp_block(*, source: str, as_of: str | None, accepted_at: str | None = None) -> dict[str, Any]:
    return {
        "source": source,
        "as_of": as_of,
        "accepted_at": accepted_at or as_of,
        "clock": "acceptance_datetime",
    }


def stores_current_summary(as_of: str | None, *, today: date | None = None) -> bool:
    """Whether a build should write the per-ticker summary cache.

    A missing as_of is a live build. A scheduled refresh passes today's date
    (dataops hands the adapters "now"), which is also a live build and must
    store. Only a genuine historical point-in-time request, dated before
    today, skips the write so it cannot overwrite the current summary.
    An unreadable as_of never stores.
    """
    text = str(as_of or "").strip()
    if not text:
        return True
    cutoff = parse_as_of(text)
    if cutoff is None:
        return False
    current = today or datetime.now(NEW_YORK).date()
    return cutoff.astimezone(NEW_YORK).date() >= current
