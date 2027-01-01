"""Catch-up decisions for exact-minute scheduler close jobs.

The scheduler loop is single-threaded. A long job that starts before an
exact-minute slot (the 16:00 ET close set, the Book YTD export, the hourly
liquid-positioning collect at :05) can finish after that minute, and the
exact-minute check then never fires for the day.

These helpers decide whether a missed slot should run later the same day.
They are pure: the caller owns the once-per-slot bookkeeping, so a job runs at
most once per slot and never posts to Discord twice.

A slot is only caught up when this scheduler process was already running when
the slot passed. A process started later (an evening restart or deploy) does
not replay earlier slots, which keeps restarts from re-running finished jobs.
"""

from __future__ import annotations

from datetime import datetime, timedelta


def _slot_time(now: datetime, hour: int, minute: int) -> datetime:
    return now.replace(hour=hour, minute=minute, second=0, microsecond=0)


def daily_slot_missed(
    now: datetime,
    hour: int,
    minute: int,
    *,
    process_started: datetime,
    last_run_day: object | None,
    weekdays_only: bool = False,
) -> bool:
    """True when today's daily slot passed while this process was busy.

    The exact scheduled minute itself is left to the existing on-time check.
    """
    if weekdays_only and now.weekday() >= 5:
        return False
    if last_run_day == now.date():
        return False
    slot = _slot_time(now, hour, minute)
    if now < slot + timedelta(minutes=1):
        return False
    return process_started <= slot


def hourly_slot_missed(
    now: datetime,
    minute: int,
    *,
    process_started: datetime,
    last_run_key: int | None,
) -> tuple[bool, int]:
    """Return (missed, slot key) for the current hour's slot.

    The key matches the scheduler's day * 10000 + hour * 60 + minute key of
    the slot, so recording it marks that hourly slot done.
    """
    slot = _slot_time(now, now.hour, minute)
    key = now.day * 10000 + now.hour * 60 + minute
    if last_run_key == key:
        return False, key
    if now < slot + timedelta(minutes=1):
        return False, key
    if process_started > slot:
        return False, key
    return True, key
