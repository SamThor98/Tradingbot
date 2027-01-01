"""Catch-up rules for exact-minute close jobs."""

from __future__ import annotations

from datetime import date, datetime
from zoneinfo import ZoneInfo

from core.scheduler_catchup import daily_slot_missed, hourly_slot_missed

NY = ZoneInfo("America/New_York")


def _ny(h: int, m: int, day: int = 31) -> datetime:
    return datetime(2026, 12, day, h, m, tzinfo=NY)


def test_daily_slot_caught_up_after_busy_period() -> None:
    started = _ny(9, 0)
    assert daily_slot_missed(_ny(16, 25), 16, 0, process_started=started, last_run_day=None)


def test_daily_slot_not_caught_up_during_its_own_minute_or_before() -> None:
    started = _ny(9, 0)
    assert not daily_slot_missed(_ny(16, 0), 16, 0, process_started=started, last_run_day=None)
    assert not daily_slot_missed(_ny(15, 59), 16, 0, process_started=started, last_run_day=None)


def test_daily_slot_runs_once_per_day() -> None:
    started = _ny(9, 0)
    assert not daily_slot_missed(
        _ny(17, 30), 16, 0, process_started=started, last_run_day=date(2026, 12, 31)
    )
    # Yesterday's run does not block today's catch-up.
    assert daily_slot_missed(
        _ny(17, 30), 16, 0, process_started=started, last_run_day=date(2026, 12, 30)
    )


def test_restart_after_slot_does_not_replay() -> None:
    restarted = _ny(18, 46)
    assert not daily_slot_missed(_ny(19, 0), 16, 0, process_started=restarted, last_run_day=None)


def test_weekend_skipped_when_weekdays_only() -> None:
    saturday = datetime(2027, 1, 2, 17, 0, tzinfo=NY)
    started = datetime(2027, 1, 2, 9, 0, tzinfo=NY)
    assert not daily_slot_missed(
        saturday, 16, 30, process_started=started, last_run_day=None, weekdays_only=True
    )


def test_hourly_slot_caught_up_once_within_the_hour() -> None:
    started = _ny(9, 0)
    missed, key = hourly_slot_missed(_ny(16, 20), 5, process_started=started, last_run_key=None)
    assert missed
    assert key == 31 * 10000 + 16 * 60 + 5
    again, _ = hourly_slot_missed(_ny(16, 40), 5, process_started=started, last_run_key=key)
    assert not again


def test_hourly_slot_not_before_slot_and_not_after_restart() -> None:
    started = _ny(9, 0)
    assert not hourly_slot_missed(_ny(16, 5), 5, process_started=started, last_run_key=None)[0]
    assert not hourly_slot_missed(_ny(16, 3), 5, process_started=started, last_run_key=None)[0]
    restarted = _ny(16, 10)
    assert not hourly_slot_missed(_ny(16, 30), 5, process_started=restarted, last_run_key=None)[0]
    # Next hour's slot, with the process alive through it, is eligible again.
    assert hourly_slot_missed(_ny(17, 12), 5, process_started=restarted, last_run_key=None)[0]
