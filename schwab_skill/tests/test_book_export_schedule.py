"""Book YTD export schedule: catch-up window after a long earlier job."""

from __future__ import annotations

from datetime import date, datetime
from zoneinfo import ZoneInfo

from core.book_export import book_ytd_export_due

NY = ZoneInfo("America/New_York")


def _at(day: int, hour: int, minute: int) -> datetime:
    # December 2026: the 14th is a Monday, the 15th a Tuesday, the 19th a Saturday.
    return datetime(2026, 12, day, hour, minute, tzinfo=NY)


def test_due_at_scheduled_minute() -> None:
    assert book_ytd_export_due(_at(15, 16, 30), 16, 30, None)


def test_not_due_before_scheduled_minute() -> None:
    assert not book_ytd_export_due(_at(15, 16, 29), 16, 30, None)


def test_catch_up_after_long_conviction_scan() -> None:
    # Conviction paper starts 16:25 ET and has finished around 16:38-16:44 ET.
    assert book_ytd_export_due(_at(15, 16, 39), 16, 30, None)
    assert book_ytd_export_due(_at(15, 16, 45), 16, 30, None)


def test_window_closes() -> None:
    assert not book_ytd_export_due(_at(15, 17, 15), 16, 30, None)
    assert not book_ytd_export_due(_at(15, 20, 0), 16, 30, None)


def test_once_per_day() -> None:
    assert not book_ytd_export_due(_at(15, 16, 40), 16, 30, date(2026, 12, 15))
    assert book_ytd_export_due(_at(15, 16, 40), 16, 30, date(2026, 12, 14))


def test_weekend_skipped() -> None:
    assert not book_ytd_export_due(_at(19, 16, 35), 16, 30, None)


def test_main_uses_catch_up_check() -> None:
    from pathlib import Path

    src = (Path(__file__).resolve().parents[1] / "main.py").read_text(encoding="utf-8")
    assert "book_ytd_export_due(now, hour, minute, _last_book_ytd_export_day)" in src
    assert "now.hour == hour and now.minute == minute and key != _last_book_ytd_export_minute" not in src
