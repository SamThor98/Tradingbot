"""Verified NYSE/NYSE Arca session clock tests. No weekday guesses."""

from __future__ import annotations

from datetime import date, datetime
from zoneinfo import ZoneInfo

from nyse_session_clock import (
    expected_latest_completed_session,
    is_session,
    load_verified_calendar,
    session_close,
    unverified_calendar,
)

ET = ZoneInfo("America/New_York")


def _et(stamp: str) -> datetime:
    return datetime.fromisoformat(stamp).replace(tzinfo=ET)


def test_receipts_pin_official_calendar() -> None:
    cal = load_verified_calendar()
    assert cal["verified"] is True
    assert cal["source"] == "nyse_nyse_arca_cash_equity_2026_2027"
    assert is_session(date(2026, 12, 25), cal) is False
    assert is_session(date(2026, 12, 24), cal) is True
    assert session_close(date(2026, 12, 24), cal).isoformat() == "13:00:00"
    assert session_close(date(2026, 12, 30), cal).isoformat() == "16:00:00"
    assert is_session(date(2026, 12, 26), cal) is False
    assert is_session(date(2027, 12, 24), cal) is False
    assert session_close(date(2027, 11, 26), cal).isoformat() == "13:00:00"


def test_dec30_preopen_intraday_after_close() -> None:
    preopen = expected_latest_completed_session(_et("2026-12-30T07:50:00"))
    intra = expected_latest_completed_session(_et("2026-12-30T12:15:00"))
    after = expected_latest_completed_session(_et("2026-12-30T16:00:00"))
    assert preopen["verified"] is True
    assert preopen["expected_latest_completed_session"] == "2026-12-29"
    assert intra["expected_latest_completed_session"] == "2026-12-29"
    assert after["expected_latest_completed_session"] == "2026-12-30"
    assert preopen["as_of_wall"] == "2026-12-30"


def test_christmas_early_close_and_weekend() -> None:
    before_early = expected_latest_completed_session(_et("2026-12-24T12:59:00"))
    at_early = expected_latest_completed_session(_et("2026-12-24T13:00:00"))
    christmas = expected_latest_completed_session(_et("2026-12-25T10:00:00"))
    saturday = expected_latest_completed_session(_et("2026-12-26T11:00:00"))
    sunday = expected_latest_completed_session(_et("2026-12-27T18:00:00"))
    assert before_early["expected_latest_completed_session"] == "2026-12-23"
    assert at_early["expected_latest_completed_session"] == "2026-12-24"
    assert christmas["expected_latest_completed_session"] == "2026-12-24"
    assert saturday["expected_latest_completed_session"] == "2026-12-24"
    assert sunday["expected_latest_completed_session"] == "2026-12-24"


def test_outside_range_is_unverified() -> None:
    out = expected_latest_completed_session(_et("2028-01-03T10:00:00"))
    assert out["verified"] is False
    assert out["expected_latest_completed_session"] is None
    broken = expected_latest_completed_session(
        _et("2026-12-30T07:50:00"),
        calendar=unverified_calendar("malformed"),
    )
    assert broken["verified"] is False
    assert broken["expected_latest_completed_session"] is None
