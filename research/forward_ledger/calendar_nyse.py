"""NYSE session calendar for the forward ledger. Research only."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")
UTC = timezone.utc

# Full-day NYSE closures. Early closes are still sessions.
NYSE_HOLIDAYS = {
    # 2025
    date(2025, 1, 1), date(2025, 1, 9), date(2025, 1, 20), date(2025, 2, 17),
    date(2025, 4, 18), date(2025, 5, 26), date(2025, 6, 19), date(2025, 7, 4),
    date(2025, 9, 1), date(2025, 11, 27), date(2025, 12, 25),
    # 2026
    date(2026, 1, 1), date(2026, 1, 19), date(2026, 2, 16), date(2026, 4, 3),
    date(2026, 5, 25), date(2026, 6, 19), date(2026, 7, 3), date(2026, 9, 7),
    date(2026, 11, 26), date(2026, 12, 25),
    # 2027
    date(2027, 1, 1), date(2027, 1, 18), date(2027, 2, 15), date(2027, 3, 26),
    date(2027, 5, 31), date(2027, 6, 18), date(2027, 7, 5), date(2027, 9, 6),
    date(2027, 11, 25), date(2027, 12, 24),
    # 2028
    date(2028, 1, 17), date(2028, 2, 21), date(2028, 4, 14), date(2028, 5, 29),
    date(2028, 6, 19), date(2028, 7, 4), date(2028, 9, 4), date(2028, 11, 23),
    date(2028, 12, 25),
    # 2029
    date(2029, 1, 1), date(2029, 1, 15), date(2029, 2, 19), date(2029, 3, 30),
    date(2029, 5, 28), date(2029, 6, 19), date(2029, 7, 4), date(2029, 9, 3),
    date(2029, 11, 22), date(2029, 12, 25),
    # 2030
    date(2030, 1, 1), date(2030, 1, 21), date(2030, 2, 18), date(2030, 4, 19),
    date(2030, 5, 27), date(2030, 6, 19), date(2030, 7, 4), date(2030, 9, 2),
    date(2030, 11, 28), date(2030, 12, 25),
}


def is_session(d: date) -> bool:
    return d.weekday() < 5 and d not in NYSE_HOLIDAYS


def next_session_on_or_after(d: date) -> date:
    cur = d
    for _ in range(15):
        if is_session(cur):
            return cur
        cur += timedelta(days=1)
    raise RuntimeError(f"no session found on or after {d}")


def next_session_after(d: date) -> date:
    return next_session_on_or_after(d + timedelta(days=1))


def session_open_utc(d: date) -> datetime:
    return datetime.combine(d, time(9, 30), ET).astimezone(UTC)


def parse_utc(value: str) -> datetime:
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    dt = datetime.fromisoformat(text)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def decision_session_for(generated_at_utc: datetime) -> date:
    """First session whose 09:30 ET open is strictly after generated_at.

    The reference price is that session's open, recorded later. A signal stamped
    before the open on a session day uses that day's open. A signal stamped at or
    after the open uses the next session's open.
    """
    if generated_at_utc.tzinfo is None:
        raise ValueError("generated_at must be timezone-aware")
    generated_at_utc = generated_at_utc.astimezone(UTC)
    local_day = generated_at_utc.astimezone(ET).date()
    candidate = next_session_on_or_after(local_day)
    if session_open_utc(candidate) <= generated_at_utc:
        candidate = next_session_after(candidate)
    if session_open_utc(candidate) <= generated_at_utc:
        raise RuntimeError("decision session open is not after generated_at")
    return candidate


def add_sessions(start: date, n: int) -> date:
    """Session that is n sessions after start, counting start as session 0."""
    if n < 0:
        raise ValueError("n must be >= 0")
    cur = start
    left = n
    while left:
        cur += timedelta(days=1)
        if is_session(cur):
            left -= 1
    return cur


def horizon_exit_session(decision: date, horizon: int) -> date:
    """Close session for a horizon. Decision session counts as session 1."""
    if horizon < 1:
        raise ValueError("horizon must be >= 1")
    return add_sessions(decision, horizon - 1)
